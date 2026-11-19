# SPDX-License-Identifier: MIT
"""ML-24: cotas racionales y supremo/ínfimo (MATHLAB-HUECOS-TEORICOS §3)."""
from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculators import _finalizar
from academic_core.domain.circuits.mathlab.cotas_racionales import compara, enclosure
from academic_core.domain.circuits.mathlab.sup_inf import analiza as analiza_conjunto
from academic_core.domain.circuits.mathlab.trace import Trace

_OPS = r"<=|>=|==|!=|<|>"


def _cotas(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict) or "expr" not in e:
        raise C.error("BAD_INPUT", "cotas espera {'expr': 'a < b', 'orden': 6}")
    expr = str(e["expr"])
    orden = int(e.get("orden", 6))
    partes = re.split(f"({_OPS})", expr)
    if len(partes) != 3:
        raise C.error("BAD_INPUT",
                      "la desigualdad necesita un operador: <, <=, >, >=, =, !=")
    izq, op, der = (p.strip() for p in partes)
    op = {"=": "=", "==": "="}.get(op, op)
    a, b = enclosure(izq, orden), enclosure(der, orden)
    decision = compara(a, b, op)
    if decision is None:
        raise C.unsupported(
            f"las cotas no deciden {expr}: {izq} en {a.texto()}, {der} en {b.texto()}")

    traza = Trace()
    traza.metodo("cotas.busqueda", "cotas racionales rigurosas para cada lado",
                 why="se acota cada expresión con fracciones exactas y se comparan los intervalos")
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
        na, nb = mx.valor_real(mx.parse(izq), {}), mx.valor_real(mx.parse(der), {})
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
