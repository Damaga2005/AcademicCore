# SPDX-License-Identifier: MIT
"""La derivada (primera, segunda…) en un punto cuando la función lleva una letra, y para qué valores de la letra es positiva, negativa o vale algo.

Se deriva, se pone el punto y queda una expresión solo con la letra; la condición se resuelve con la calculadora de ecuaciones o la de
desigualdades. Cada valor o tramo que sale se comprueba midiendo la derivada con diferencias, sin usar la fórmula de la derivada.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv, mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.valores_de_una_letra import _soluciones, por_potencias
from academic_core.errors import UnsupportedError

_p, _t = mvexpr_presentacion.pretty, mvexpr_presentacion.text
_valor = mvexpr_evaluacion_especiales.valor_real
_SIGNOS = {">": lambda a, b: a > b, "<": lambda a, b: a < b, ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}
MAX_ORDEN = 4


def _medida(f: A.Expr, x: str, c: float, env: dict[str, float], orden: int, paso: float = 1.0) -> float | None:
    """La derivada de orden n por diferencias centradas."""
    h = {1: 1e-5, 2: 1e-3, 3: 4e-3, 4: 1e-2}[orden] * max(1.0, abs(c)) * paso
    coef = {1: ((1, .5), (-1, -.5)), 2: ((1, 1), (0, -2), (-1, 1)), 3: ((2, .5), (1, -1), (-1, 1), (-2, -.5)), 4: ((2, 1), (1, -4), (0, 6), (-1, -4), (-2, 1))}[orden]
    vals = [(_valor(f, {**env, x: c + k * h}), w) for k, w in coef]
    return None if any(v is None for v, _w in vals) else sum(v * w for v, w in vals) / h ** orden


def en_el_punto(f: A.Expr, x: str, punto: A.Expr, orden: int, trace: Trace) -> A.Expr:
    if not 1 <= orden <= MAX_ORDEN:
        raise C.error("BAD_INPUT", f"el orden de la derivada va de 1 a {MAX_ORDEN}")
    d = f
    for i in range(orden):
        d = derive_mv.differentiate(d, x)
        trace.regla("derivada.orden", f"f{'′' * (i + 1)}({x}) = {_p(d)}")
    r = C.calcular(C.Peticion("simplificar", _t(mvexpr_walk.substitute(d, x, punto))))
    if r.exacto_expr is None or x in mvexpr_walk.variables(r.exacto_expr):
        raise UnsupportedError("la derivada no se puede calcular en ese punto")
    e = r.exacto_expr
    letras = sorted(mvexpr_walk.variables(e))
    e = por_potencias(e, letras[0]) if len(letras) == 1 else e
    trace.regla("derivada.punto", f"f{'′' * orden}({_p(punto)}) = {_p(e)}")
    return e


def para_que(f: A.Expr, x: str, punto: A.Expr, orden: int, condicion: str, letra: str, trace: Trace) -> tuple[A.Expr, dict[str, str]]:
    """``condicion``: «> 0», «<= 3», «= 2»."""
    m = re.fullmatch(r"\s*(<=|>=|<|>|=)\s*(.+?)\s*", condicion.replace("≤", "<=").replace("≥", ">="))
    if not m:
        raise C.error("BAD_INPUT", "la condición se escribe como «> 0», «<= 3» o «= 2»")
    e = en_el_punto(f, x, punto, orden, trace)
    libres = mvexpr_walk.variables(e)
    if libres - {letra}:
        raise C.error("BAD_INPUT", f"además de {letra} aparece otra letra")
    c = _valor(punto, {})
    if c is None:
        raise C.error("BAD_INPUT", "el punto tiene que ser un número")
    if not libres:
        raise UnsupportedError(f"la derivada en ese punto vale {_p(e)}, sin que importe {letra}")
    signo, lado = m[1], m[2]
    trace.regla("derivada.condicion", f"Se pide {_p(e)} {signo.replace('<=', '≤').replace('>=', '≥')} {lado}")
    if signo == "=":
        out = _soluciones({"ecuacion": f"{_t(e)} = {lado}", "var": letra})
        for s in out:
            v = _valor(_lee(s.split(" = ")[-1]), {})
            _exige(f, x, c, {letra: v}, orden, _valor(_lee(lado), {}), _valor(e, {letra: v}))
        return e, {letra: " o ".join(s.split(" = ")[-1] for s in out) or "ningún valor"}
    r = C.calcular(C.Peticion("resolver_inequidad", f"{_t(e)} {signo} {lado}"))
    if r.sello.verdict != V.VERIFIED or r.exacto is None:
        raise UnsupportedError("la desigualdad que queda para la letra no me sale exacta")
    quiere = _valor(_lee(lado), {})
    medidos = 0
    for k in range(-24, 25):                                 # la derivada medida tiene que tener el signo que dice la fórmula
        v = k * 0.37 + 0.05
        medida, dice = _medida(f, x, c, {letra: v}, orden), _valor(e, {letra: v})
        if medida is None or dice is None or abs(dice - quiere) < 1e-2:
            continue
        if _SIGNOS[signo](medida, quiere) != _SIGNOS[signo](dice, quiere):
            raise UnsupportedError("la derivada medida no concuerda con la calculada")
        medidos += 1
    if medidos < 3:
        raise UnsupportedError("no se ha podido comprobar con números en la letra")
    return e, {letra: str(r.exacto)}


def _lee(texto: str) -> A.Expr:
    from academic_core.domain.circuits.mathlab import mvexpr_parser

    return mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto))


def _exige(f, x, c, env, orden, quiere, dice) -> None:
    medida = _medida(f, x, c, env, orden)
    if medida is None or abs(medida - quiere) > 1e-3 * max(1.0, abs(quiere)) or abs(dice - quiere) > 1e-8 * max(1.0, abs(quiere)):
        raise UnsupportedError("la derivada medida con el valor que sale no da lo que se pide")


__all__ = ["en_el_punto", "para_que"]
