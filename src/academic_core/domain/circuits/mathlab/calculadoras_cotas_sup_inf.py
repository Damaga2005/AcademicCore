# SPDX-License-Identifier: MIT
"""ML-24: cotas racionales y supremo/ínfimo (MATHLAB-HUECOS-TEORICOS §3).

Spec: MATH_LAB ML-24 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: cotas, sup_inf.
"""
from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.cotas_racionales import compara, enclosure
from academic_core.domain.circuits.mathlab.sup_inf import analiza as analiza_conjunto
from academic_core.domain.circuits.mathlab.trace import Trace

_OPS = r"<=|>=|==|!=|<|>|="
#: tope del refinado automático de ``orden`` (coste de las cotas, no corrección).
_ORDEN_MAX = 18


def _cotas(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict) or "expr" not in e:
        raise C.error("BAD_INPUT", "cotas espera {'expr': 'a < b', 'orden': 6}")
    expr = str(e["expr"])
    fijado = "orden" in e
    orden = int(e.get("orden", 6))
    partes = re.split(f"({_OPS})", expr)
    if len(partes) != 3:
        raise C.error("BAD_INPUT",
                      "la desigualdad necesita un operador: <, <=, >, >=, =, !=")
    izq, op, der = (p.strip() for p in partes)
    op = {"=": "=", "==": "="}.get(op, op)
    try:
        a, b = enclosure(izq, orden), enclosure(der, orden)
    except (ValueError, SyntaxError) as exc:
        raise C.unsupported(f"cotas no sabe acotar {expr}: {exc}") from None
    decision = compara(a, b, op)
    refinado = []
    # 2026-12-07: sin «orden» explícito, una comparación indecisa se reintenta con
    # órdenes mayores (cotas más finas). Con «orden» dado se respeta tal cual.
    while decision is None and not fijado and orden < _ORDEN_MAX:
        refinado.append(orden)
        orden = min(_ORDEN_MAX, orden + 4)
        a, b = enclosure(izq, orden), enclosure(der, orden)
        decision = compara(a, b, op)
    if decision is None:
        raise C.unsupported(
            f"las cotas no deciden {expr}: {izq} en {a.texto()}, {der} en {b.texto()}")

    traza = Trace()
    traza.metodo("cotas.busqueda", "cotas racionales rigurosas para cada lado",
                 why="se acota cada expresión con fracciones exactas y se comparan los intervalos")
    if refinado:
        traza.regla("cotas.refinado",
                    f"órdenes {', '.join(map(str, refinado))} indecisos; decide el orden {orden}",
                    why="los intervalos se solapaban: se afinan las cotas hasta separarlos")
    traza.regla("cotas.izquierda", f"{izq} ∈ {a.texto()}",
                after=f"{izq} ∈ {a.texto()}", latex=f"{izq}\\in{a.texto()}")
    traza.regla("cotas.derecha", f"{der} ∈ {b.texto()}",
                after=f"{der} ∈ {b.texto()}", latex=f"{der}\\in{b.texto()}")
    avisos = []
    if "gamma" in expr:
        avisos.append("La cota de γ es de literatura declarada; no fue derivada por el motor.")
        traza.aviso("cotas.gamma", avisos[-1])
    # Segundo camino: valoración numérica (solo verificación, nunca resultado exacto).
    try:
        na, nb = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(izq), {}), mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(der), {})
        if na is not None and nb is not None:
            traza.verificacion("cotas.numerico",
                               f"comprobación numérica: {izq}≈{na:.12g}, {der}≈{nb:.12g}",
                               after=f"{na:.12g} vs {nb:.12g}")
    except Exception:
        pass
    texto = f"{expr}: {'demostrada' if decision else 'falsa'} con {a.texto()} vs {b.texto()}"
    return _finalizar(peticion, traza, texto,
                      sello=V.Seal(V.VERIFIED, "comparación de cotas exactas",
                                   f"{a.texto()} vs {b.texto()}"),
                      avisos=tuple(avisos))


def _sup_inf(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", "sup_inf espera un diccionario de conjunto")
    datos = analiza_conjunto(e, int(e.get("precision", 6)))
    traza = Trace()
    traza.metodo("supinf.analisis", f"conjunto {datos['forma']}",
                 why="el supremo es la menor cota superior y el ínfimo la mayor cota inferior")
    if "hipotesis" in datos:
        traza.hipotesis("supinf.monotonia", datos["hipotesis"],
                        "monotonía declarada y comprobada por el motor")
    traza.regla("supinf.resultado", f"sup = {datos['sup']}, inf = {datos['inf']}",
                latex=f"\\sup={datos['sup']},\\ \\inf={datos['inf']}")
    texto = (f"sup = {datos['sup']} ({'se alcanza' if datos['sup_alcanzado'] else 'no se alcanza'}); "
             f"inf = {datos['inf']} ({'se alcanza' if datos['inf_alcanzado'] else 'no se alcanza'})")
    return _finalizar(peticion, traza, texto,
                      sello=V.Seal(V.VERIFIED, "cotas y alcance comprobados", datos["forma"]))


C.registrar("cotas", _cotas)
C.registrar("sup_inf", _sup_inf)
