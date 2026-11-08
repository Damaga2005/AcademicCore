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

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, declara,
)
from academic_core.domain.circuits.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.circuits.circuits.pasos import Sello, Traza
from academic_core.domain.circuits.ac.phasors import (
    magnitude, phase, rms_from_peak,
)
from academic_core.domain.circuits.ac.power import analyze_power
from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.ac.solution import ACStatus
from academic_core.domain.circuits.math.linsolve.problem import NumericMode
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity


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
        ma, mb = magnitude(a.phasor), magnitude(b.phasor)
        if ma == 0 and mb == 0:
            continue
        if abs(ma - mb) / max(abs(ma), abs(mb)) > D("1e-9"):
            malos.append(a.node)
    if malos:
        raise InvarianteRota(
            f"EXACT discrepa de HIGH_PRECISION en {malos}")
    return f"{len(hp.node_voltages)} nudos coinciden"


__all__ = ["InformeFasorial", "InformeMultifrecuencia", "solve_fasorial", "solve_fasorial_multi"]


# --------------------------------------------------------------------------- #
# Varias frecuencias a la vez (2026-11-08, L2): superposición automática
# --------------------------------------------------------------------------- #

@dataclass
class InformeMultifrecuencia:
    """Una resolución por frecuencia, con las demás fuentes anuladas, y la suma.

    `por_frecuencia[f]` es el `InformeFasorial` de esa frecuencia (o, en 0 Hz, el
    DC con las C abiertas y las L en corto, como fasores de fase 0). La respuesta
    en el tiempo es la suma; la potencia media y el valor eficaz también se suman
    (por cuadrados) porque las frecuencias son distintas (ortogonales en un
    periodo común o en media temporal)."""

    frecuencias: tuple = ()            # Decimal en Hz, ordenadas
    por_frecuencia: dict = field(default_factory=dict)
    fuentes: dict = field(default_factory=dict)    # f -> refs de las fuentes
    amplitud: str = "pico"
    traza: Traza = field(default_factory=Traza)

    def _pico(self, m):
        from decimal import Decimal
        return m * Decimal(2).sqrt() if self.amplitud in ("eficaz", "rms") else m

    def _suma(self, clave, cual, t):
        from decimal import Decimal
        from academic_core.domain.circuits.circuits.contrato import con_precision
        from academic_core.domain.circuits.math.trig import decimal_cos, decimal_pi, make_context
        with con_precision():
            ctx = make_context()
            t = Decimal(t) if not isinstance(t, Decimal) else t
            total = Decimal(0)
            for f in self.frecuencias:
                tabla = getattr(self.por_frecuencia[f], cual)
                if clave not in tabla:
                    continue
                m, p = tabla[clave]
                total += self._pico(m) * decimal_cos(2 * decimal_pi(ctx) * f * t + p, ctx)
            return total

    def tension(self, nodo: str, t) -> "Decimal":
        """v(nodo, t) = Σ_f M_f·cos(2πf·t + φ_f) (M de pico)."""
        return self._suma(nodo, "tensiones", t)

    def corriente(self, ref: str, t) -> "Decimal":
        return self._suma(ref.upper(), "corrientes", t)

    def eficaz(self, nodo: str) -> "Decimal":
        """√(Σ_f V_ef,f²): el valor eficaz de la suma (frecuencias distintas)."""
        from decimal import Decimal
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():
            s = Decimal(0)
            for f in self.frecuencias:
                tab = self.por_frecuencia[f].tensiones
                if nodo in tab:
                    m = self._pico(tab[nodo][0])
                    s += m * m if f == 0 else m * m / 2
            return s.sqrt()

    def potencia_media(self, ref: str) -> "Decimal":
        """P = Σ_f P_f (las de frecuencias distintas no se cruzan en media)."""
        from decimal import Decimal
        return sum((Decimal(self.por_frecuencia[f].potencias.get(ref.upper(), (0, 0))[0])
                    for f in self.frecuencias), Decimal(0))


def solve_fasorial_multi(circuito: Circuit, frecuencias: dict,
                         amplitud: str = "pico", traza: Traza | None = None
                         ) -> InformeMultifrecuencia:
    """RPS con fuentes de frecuencias distintas (antes: una sola ω por resolución,
    a superponer a mano). `frecuencias`: ref de cada fuente independiente → su
    frecuencia (texto, «50 Hz»; «0 Hz» es DC). Las de la misma frecuencia se
    resuelven juntas; en cada resolución las demás se anulan (V en corto, I
    abierta), que es la superposición de una red lineal."""
    from decimal import Decimal
    import dataclasses
    traza = Traza() if traza is None else traza
    fuentes = [c for c in circuito.components if c.type.upper() in ("V", "I")]
    faltan = [c.ref for c in fuentes if c.ref not in frecuencias
              and c.ref.upper() not in {k.upper() for k in frecuencias}]
    if faltan:
        raise EntradaInvalida(f"sin frecuencia para {', '.join(faltan)}")
    hz = parse_quantity("1 Hz").dimension
    grupos: dict = {}
    mapa = {k.upper(): v for k, v in frecuencias.items()}
    for c in fuentes:
        f = parse_quantity(mapa[c.ref.upper()])
        if f.dimension != hz:
            raise EntradaInvalida(f"{c.ref}: {mapa[c.ref.upper()]!r} no es una frecuencia")
        fb = f.to_base()
        if fb < 0:
            raise EntradaInvalida(f"{c.ref}: frecuencia negativa")
        grupos.setdefault(fb, []).append(c.ref.upper())
    out = InformeMultifrecuencia(tuple(sorted(grupos)), {}, {}, amplitud, traza)
    traza.anade("CLASSIFY", "FASOR", f"{len(grupos)} frecuencia(s): superposición",
                despues=", ".join(f"{f} Hz: {', '.join(r)}" for f, r in sorted(grupos.items())),
                motivo="red lineal: una resolución por frecuencia con las demás fuentes "
                       "anuladas, y la respuesta es la suma")
    for f, refs in sorted(grupos.items()):
        sub = Circuit(f"{circuito.name} [{f} Hz]")
        for c in circuito.components:
            if c.type.upper() in ("V", "I") and c.ref.upper() not in refs:
                c = dataclasses.replace(c, value=dataclasses.replace(c.value, value=Decimal(0)))
            sub.add(c)
        sub.nets.update(circuito.nets)
        out.fuentes[f] = refs
        if f == 0:
            out.por_frecuencia[f] = _dc_como_fasores(sub, amplitud, traza)
        else:
            out.por_frecuencia[f] = solve_fasorial(sub, f"{f} Hz", amplitud, Traza())
            traza.anade("SOLVE", "FASOR", f"{f} Hz con {', '.join(refs)}",
                        despues=out.por_frecuencia[f].sello.veredicto
                        if out.por_frecuencia[f].sello else "",
                        motivo="las demás fuentes anuladas")
    return out


def _dc_como_fasores(circuito: Circuit, amplitud: str, traza: Traza) -> InformeFasorial:
    """0 Hz: C abiertas, L en corto (una V de 0 V), DC exacto; como fasores de fase
    0 (con signo: fase π si es negativo) para sumarse con los demás."""
    from decimal import Decimal
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.units import Quantity, parse_unit
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    dc = Circuit(f"{circuito.name} [DC]")
    cortos = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            continue
        if t == "L":
            v = f"V{c.ref.upper()}_DC"
            cortos[v] = c.ref.upper()
            dc.add(Component(v, "V", Quantity(Decimal(0), parse_unit("V")),
                             {"+": c.pins["1"], "-": c.pins["2"]}))
            continue
        dc.add(c)
    dc.nets.update(circuito.nets)
    sol = resolver_dc(dc).solucion
    pi = decimal_pi(make_context())

    def fasor(x):
        x = Decimal(x.numerator) / Decimal(x.denominator) if hasattr(x, "numerator") else Decimal(x)
        m, p = (abs(x), Decimal(0) if x >= 0 else pi)
        return (rms_from_peak(m) if amplitud in ("eficaz", "rms") else m), p
    tensiones = {n: fasor(v) for n, v in sol.tensiones.items()}
    corrientes = {}
    for r, i in sol.corrientes.items():
        corrientes[cortos.get(r.upper(), r.upper())] = fasor(i)
    for c in circuito.components:
        if c.type.upper() == "C":
            corrientes[c.ref.upper()] = (Decimal(0), Decimal(0))
    potencias = {}
    for c in circuito.components:
        r = c.ref.upper()
        if c.type.upper() == "R":
            i = sol.corrientes.get(r) or sol.corrientes.get(c.ref)
            if i is not None:
                potencias[r] = (Decimal(i.numerator) / Decimal(i.denominator)) ** 2 * c.value.to_base() \
                    if hasattr(i, "numerator") else Decimal(i) ** 2 * c.value.to_base()
                potencias[r] = (potencias[r], Decimal(0))
    traza.anade("SOLVE", "FASOR", "0 Hz: DC exacto", motivo="C abiertas, L en corto")
    return InformeFasorial("0 Hz", {}, tensiones, corrientes, potencias,
                           Sello("verificado", "DC exacto", "resolver_dc"), Traza(), "")
