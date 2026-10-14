# SPDX-License-Identifier: MIT
"""CI-2 ola 5 (§4.9): régimen sinusoidal permanente con pasos.

El motor `solve_ac` (MNA complejo certificado) resuelve; aquí van la
declaración de convenio, las impedancias por rama, la vuelta al tiempo y
la potencia con balance. Segundo camino: modo EXACT contra HIGH_PRECISION
(racional contra Decimal) más conservación de potencia y residuales
KCL/KVL propios de la solución. Sin no lineales (van a CI-9).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida, declara,
)
from academic_core.domain.engineering.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.engineering.circuits.pasos import Sello, Traza
from academic_core.domain.engineering.ac.phasors import (
    magnitude, phase, rms_from_peak,
)
from academic_core.domain.engineering.ac.power import analyze_power
from academic_core.domain.engineering.ac.solver import solve_ac
from academic_core.domain.engineering.ac.solution import ACStatus
from academic_core.domain.engineering.math.linsolve.problem import NumericMode
from academic_core.domain.engineering.mna.errors import UnsupportedElementError
from academic_core.domain.engineering.units import parse_quantity


@dataclass
class InformeFasorial:
    frecuencia: str
    convenciones: dict = field(default_factory=dict)
    tensiones: dict = field(default_factory=dict)   # nodo -> (mod, fase)
    corrientes: dict = field(default_factory=dict)  # ref -> (mod, fase)
    potencias: dict = field(default_factory=dict)   # ref -> (P, Q)
    sello: Sello | None = None
    traza: Traza = field(default_factory=Traza)
    digest: str = ""


def solve_fasorial(circuito: Circuit, frecuencia: str,
                   amplitud: str = "pico", traza: Traza | None = None
                   ) -> InformeFasorial:
    """RPS a una frecuencia con pasos, convenio declarado y sello."""
    traza = Traza() if traza is None else traza
    for c in circuito.components:
        if c.type.upper() in ("D", "Q", "M", "J"):
            raise UnsupportedElementError(
                f"{c.ref} no lineal en RPS: va por pequeña señal (CI-9)")
    conv = declara(valor_efectivo="V_ef" if amplitud in ("eficaz", "rms")
                   else "pico", exponencial="e^{+jwt}")
    traza.anade("ASSUME", "FASOR",
                f"RPS a {frecuencia}, amplitud {amplitud}, e^(+jωt)",
                motivo="sin convenio declarado no hay número que valga")
    f = parse_quantity(frecuencia)
    if f.dimension != parse_quantity("1 Hz").dimension:
        raise EntradaInvalida(f"{frecuencia!r} no es una frecuencia")
    # impedancias por rama con pasos
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = c.type.upper()
        if t == "R":
            traza.anade("FORMULATE", "FASOR", f"Z({c.ref}) = R",
                        despues=f"Z = {c.value.format()}",
                        motivo="resistencia: sin fase")
        elif t in ("L", "C"):
            traza.anade("FORMULATE", "FASOR",
                        f"Z({c.ref}) = {'jωL' if t == 'L' else '1/(jωC)'}",
                        motivo="convención e^(+jωt)")
    sol_hp = solve_ac(circuito, frecuencia, NumericMode.HIGH_PRECISION)
    if sol_hp.status != ACStatus.SOLVED:
        raise InvarianteRota(
            f"el AC no resuelve: {sol_hp.status} ({sol_hp.diagnostics})")
    sol_ex = solve_ac(circuito, frecuencia, NumericMode.EXACT)
    segundo = None
    if sol_ex.status == ACStatus.SOLVED:
        segundo = _compara(sol_hp, sol_ex)
        traza.anade("VERIFY", "FASOR", "EXACT contra HIGH_PRECISION",
                    despues=segundo,
                    motivo="racional contra Decimal: dos aritméticas")
    ana = analyze_power(sol_hp)
    if not ana.conservation.passed:
        raise InvarianteRota(
            "la potencia compleja no conserva: "
            + "; ".join(ana.conservation.diagnostics))
    traza.anade("VERIFY", "FASOR", "balance de potencia compleja",
                despues=f"ΣS ≈ 0 ({ana.conservation.passed})",
                motivo="Tellegen en fasores")
    tensiones, corrientes, potencias = {}, {}, {}
    for v in sol_hp.node_voltages:
        tensiones[v.node] = _polar(v.phasor, amplitud)
    for b in sol_hp.branch_currents:
        corrientes[b.ref.upper()] = _polar(b.current, amplitud)
    for e in ana.elements:
        potencias[e.ref.upper()] = (e.active, e.reactive)
    traza.anade("RESULT", "FASOR", "vuelta al tiempo",
                despues="; ".join(
                    f"v({k}) = {m}·cos(ωt+{p})"
                    for k, (m, p) in sorted(tensiones.items()) if k != "0"),
                motivo="módulo y fase del fasor")
    sello = Sello("verificado",
                  "EXACT" if segundo else "conservación+residuales",
                  segundo or f"KCL {sol_hp.kcl_max_residual}, "
                             f"KVL {sol_hp.kvl_max_residual}")
    import hashlib
    digest = hashlib.sha256(
        (circuito.to_netlist() + frecuencia + amplitud
         + str(sorted(tensiones.items()))).encode()).hexdigest()[:16]
    return InformeFasorial(frecuencia, conv, tensiones, corrientes,
                           potencias, sello, traza, digest)


def _polar(fasor, amplitud: str):
    m = magnitude(fasor)
    p = phase(fasor)
    if amplitud in ("eficaz", "rms"):
        m = rms_from_peak(m)
    return m, p


def _compara(hp, ex) -> str:
    """EXACT frente a HIGH_PRECISION en módulos (tolerancia 1e-9)."""
    from decimal import Decimal as D
    malos = []
    for a, b in zip(sorted(hp.node_voltages, key=lambda v: v.node),
                    sorted(ex.node_voltages, key=lambda v: v.node)):
        ma, mb = magnitude(a.voltage), magnitude(b.voltage)
        if ma == 0 and mb == 0:
            continue
        if abs(ma - mb) / max(abs(ma), abs(mb)) > D("1e-9"):
            malos.append(a.node)
    if malos:
        raise InvarianteRota(
            f"EXACT discrepa de HIGH_PRECISION en {malos}")
    return f"{len(hp.node_voltages)} nudos coinciden"


__all__ = ["InformeFasorial", "solve_fasorial"]
