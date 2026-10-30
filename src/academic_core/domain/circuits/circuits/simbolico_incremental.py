# SPDX-License-Identifier: MIT
"""CI-2 (límites): la Z(s) y la H(s) del **circuito incremental**.

El MNA simbólico (§4.11) cubre un circuito **lineal**: R, L, C, fuentes y
dependientes ✓. Un diodo no es lineal ✓ —no tiene impedancia— ✓, pero su
**modelo incremental** en el punto de trabajo sí lo es: en el punto de
operación el diodo es una resistencia ``rd = 1/gd`` ✓.

Este módulo cose las tres piezas, **sin motor propio** ✓:

1. el **circuito en continua** (``mna.analysis.dc_equivalent``: los
   condensadores abiertos, las bobinas en cortocircuito ✓ — la misma
   transformación que usa el camino certificado ✓);
2. el **punto de trabajo** (``mna.nonlinear.solve_nonlinear_dc`` ✓);
3. el **MNA simbólico** sobre el circuito incremental ✓ (§4.11) ✓.

El **segundo camino** (§4.12) se mantiene: el MNA simbólico contrasta su
resultado con el motor exacto sobre el **mismo** circuito incremental ✓ — así
la comprobación sigue siendo independiente y no ajusta nada ✓.

**Lo que no entra, y por qué**:

* el **BJT, el MOSFET y el JFET**: su modelo incremental es el híbrido-π ✓,
  que lleva un transconductador ``gm·v_be`` entre dos nodos ✓ — un control
  **diferencial** ✗, y el MNA simbólico solo admite el control por fuente de
  tensión ✓. Lo cubre el análisis de **pequeña señal en alterna** ya
  certificado (``ac.small_signal`` ✓), que es donde lo piden los ejercicios ✓
  → trabajo de **CI-9** ✓.
* el **op-amp con saturación**: su modelo incremental (ganancia finita y
  ``R_o``) es de **CI-9** ✓.
* un punto de trabajo que **no converge** ✓, o un circuito con un dispositivo
  fuera del dominio del motor no lineal ✓: se **declara** ✓.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.simbolico import (
    InformeSimbolico,
    Paso,
    equivalente_simbolico,
    funcion_transferencia,
)
from academic_core.domain.engineering.math.trig import make_context
from academic_core.domain.engineering.mna.analysis import dc_equivalent
from academic_core.domain.engineering.mna.diode import (
    extract_diode_params,
    shockley_conductance,
)
from academic_core.domain.engineering.mna.nonlinear import (
    NonlinearStatus,
    solve_nonlinear_dc,
)
from academic_core.domain.engineering.units import Quantity, parse_quantity

#: Los dispositivos cuyo modelo incremental construye este módulo.
_DISPOSITIVOS = ("D",)


@dataclass(frozen=True)
class ResultadoIncremental:
    """El circuito incremental y cómo se llegó a él."""

    circuito: Circuit | None = None
    estado: str = "SOLVED"          # SOLVED | UNSUPPORTED | INVALID_INPUT
    motivo: str = ""
    resistencias: dict = field(default_factory=dict)   # ref del diodo -> rd (ohm)
    punto: dict = field(default_factory=dict)           # nodo -> tensión (V)

    @property
    def ok(self) -> bool:
        return self.estado == "SOLVED" and self.circuito is not None


def _siguiente_ref_resistencia(circuito: Circuit) -> str:
    """El siguiente ``R`` libre del circuito (para las resistencias internas)."""
    numeros = []
    for c in circuito.components:
        if c.type.upper() == "R":
            digitos = "".join(ch for ch in c.ref if ch.isdigit())
            if digitos:
                numeros.append(int(digitos))
    return f"R{max(numeros + [0]) + 1}"


def circuito_incremental(circuito: Circuit) -> ResultadoIncremental:
    """El circuito incremental: cada diodo por su ``rd`` en el punto de trabajo.

    El punto de trabajo se calcula sobre el **circuito en continua** ✓ (los
    condensadores abiertos y las bobinas en cortocircuito ✓) con el motor no
    lineal certificado ✓; si no converge, se declara ✓.
    """
    for c in circuito.components:
        if c.type.upper() in ("Q", "M", "J"):
            return ResultadoIncremental(
                None, "UNSUPPORTED",
                f"{c.ref}: el modelo incremental del transistor necesita un control "
                "diferencial (gm·v_be) que el MNA simbólico no admite; lo cubre el "
                "análisis de pequeña señal en alterna (CI-9)")
    dispositivos = [c for c in circuito.components
                    if c.type.upper() in _DISPOSITIVOS]
    if not dispositivos:
        # Nada que linealizar: el circuito ya es incremental ✓.
        return ResultadoIncremental(circuito, "SOLVED", "")

    try:
        dc = dc_equivalent(circuito)
    except Exception as exc:  # noqa: BLE001 — el motor explica su error
        return ResultadoIncremental(None, "INVALID_INPUT", str(exc))

    resolucion = solve_nonlinear_dc(dc)
    if resolucion.status != NonlinearStatus.CONVERGED:
        return ResultadoIncremental(
            None, "UNSUPPORTED",
            f"el punto de trabajo no converge: {resolucion.status.value}")

    punto = {nv.node: nv.voltage.to_base() for nv in resolucion.node_voltages}
    ctx = make_context()
    nuevo = Circuit(f"{circuito.name}·incremental")
    resistencias: dict = {}
    ref_r = _siguiente_ref_resistencia(circuito)
    for c in circuito.components:
        if c.type.upper() not in _DISPOSITIVOS:
            nuevo.add(c)
            continue
        try:
            parametros = extract_diode_params(c)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return ResultadoIncremental(None, "INVALID_INPUT", str(exc))
        va = punto.get(c.pins["A"], Decimal(0))
        vk = punto.get(c.pins["K"], Decimal(0))
        vd = ctx.subtract(va, vk)
        gd = shockley_conductance(vd, parametros, ctx)
        if not gd.is_finite() or gd <= 0:
            return ResultadoIncremental(
                None, "UNSUPPORTED",
                f"{c.ref}: la conductancia en el punto de trabajo no es válida "
                f"(gd = {gd})")
        rd = ctx.divide(Decimal(1), gd)
        resistencias[c.ref] = rd
        nuevo.add(Component(
            ref_r, "R",
            Quantity(rd, parse_quantity("1 ohm").unit),
            {"1": c.pins["A"], "2": c.pins["K"]}))
        ref_r = f"R{int(ref_r[1:]) + 1}"
    return ResultadoIncremental(nuevo, "SOLVED", "", resistencias, punto)


def _simbolos(circuito: Circuit, extra: dict | None = None) -> dict:
    """Cada elemento lineal lleva su propio símbolo: ``R1`` → ``R1``."""
    simbolos = {c.ref: c.ref for c in circuito.components
                 if c.type.upper() in ("R", "L", "C", "E", "G", "H", "F")
                 and c.value is not None}
    if extra:
        simbolos.update({k: v for k, v in extra.items() if v})
    return simbolos


def _explicacion(resultado: ResultadoIncremental) -> str:
    """La frase que dice en qué punto se evaluó (para el informe)."""
    if not resultado.resistencias:
        return "el circuito ya era lineal"
    partes = [f"{ref} → {rd} Ω" for ref, rd in sorted(resultado.resistencias.items())]
    return "punto de trabajo → circuito incremental (" + ", ".join(partes) + ")"


def equivalente_simbolico_incremental(
    circuito: Circuit,
    positivo: str,
    negativo: str,
    simbolos: dict | None = None,
) -> InformeSimbolico:
    """La impedancia equivalente **en el punto de operación**, en símbolos."""
    resultado = circuito_incremental(circuito)
    if not resultado.ok:
        return InformeSimbolico(resultado.estado, None, resultado.motivo, ())
    informe = equivalente_simbolico(resultado.circuito, positivo, negativo,
                                    _simbolos(resultado.circuito, simbolos))
    if informe.estado != "SOLVED":
        return informe
    pasos = (Paso("pequena señal", _explicacion(resultado)),) + tuple(informe.pasos)
    comprobacion = (f"sobre el circuito incremental; {informe.comprobacion}"
                    if informe.comprobacion else informe.comprobacion)
    return InformeSimbolico(informe.estado, informe.expresion, informe.texto,
                             pasos, comprobacion, informe.valor)


def funcion_transferencia_incremental(
    circuito: Circuit,
    entrada: str,
    salida: str,
    comun: str,
    simbolos: dict | None = None,
) -> InformeSimbolico:
    """La ``H(s)`` del circuito **incremental** (modelo pequeño señal)."""
    resultado = circuito_incremental(circuito)
    if not resultado.ok:
        return InformeSimbolico(resultado.estado, None, resultado.motivo, ())
    informe = funcion_transferencia(resultado.circuito, entrada, salida, comun,
                                    _simbolos(resultado.circuito, simbolos))
    if informe.estado != "SOLVED":
        return informe
    pasos = (Paso("pequeña señal", _explicacion(resultado)),) + tuple(informe.pasos)
    comprobacion = (f"sobre el circuito incremental; {informe.comprobacion}"
                    if informe.comprobacion else informe.comprobacion)
    return InformeSimbolico(informe.estado, informe.expresion, informe.texto,
                             pasos, comprobacion, informe.valor)
