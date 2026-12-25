# SPDX-License-Identifier: MIT
"""«Si sen x = 3/5 y x está en el segundo cuadrante, halla cos x y tan x»: todas las razones desde una.

Sin cuadrante hay dos ángulos posibles: lo que sale igual en los dos se da, y lo que no, con sus dos valores.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_walk
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_SIGNOS = {1: (1, 1), 2: (1, -1), 3: (-1, -1), 4: (-1, 1)}
RAZONES = {
    "sen x": lambda s, c: s, "cos x": lambda s, c: c, "tan x": lambda s, c: A.Div(s, c), "cotg x": lambda s, c: A.Div(c, s), "sec x": lambda s, c: A.Div(A.Num(1), c), "cosec x": lambda s, c: A.Div(A.Num(1), s),
    "sen 2x": lambda s, c: A.Mul(A.Num(2), A.Mul(s, c)), "cos 2x": lambda s, c: A.Sub(A.Pow(c, A.Num(2)), A.Pow(s, A.Num(2))), "tan 2x": lambda s, c: A.Div(A.Mul(A.Num(2), A.Mul(s, c)), A.Sub(A.Pow(c, A.Num(2)), A.Pow(s, A.Num(2)))),
}
_DE = {"sen x": math.sin, "cos x": math.cos, "tan x": math.tan, "cotg x": lambda t: 1 / math.tan(t), "sec x": lambda t: 1 / math.cos(t), "cosec x": lambda t: 1 / math.sin(t),
       "sen 2x": lambda t: math.sin(2 * t), "cos 2x": lambda t: math.cos(2 * t), "tan 2x": lambda t: math.tan(2 * t)}


def _simple(e: A.Expr) -> A.Expr:
    r = C.calcular(C.Peticion("simplificar", pres.text(e)))
    v, w = valor_real(e, {}), None if r.exacto_expr is None else valor_real(r.exacto_expr, {})
    return r.exacto_expr if v is not None and w is not None and abs(v - w) < 1e-10 * (1 + abs(v)) else e


def _pareja(dato: str, v: A.Expr, signos: tuple[int, int]) -> tuple[A.Expr, A.Expr] | None:
    """(seno, coseno) con esos signos, o None si el dato no tiene el signo que toca."""
    n = valor_real(v, {}) or 0.0
    uno, dos = A.Num(1), A.Num(2)
    ss, sc = signos
    if dato in ("cosec x", "sec x", "cotg x"):
        v, dato = A.Div(uno, v), {"cosec x": "sen x", "sec x": "cos x", "cotg x": "tan x"}[dato]
        n = 1 / n
    con = lambda e, s: e if s > 0 else A.Neg(e)  # noqa: E731
    if dato in ("sen x", "cos x"):
        otro = _simple(A.Root(2, A.Sub(uno, A.Pow(v, dos))))
        if n * (ss if dato == "sen x" else sc) <= 0:
            return None
        return (v, _simple(con(otro, sc))) if dato == "sen x" else (_simple(con(otro, ss)), v)
    if n * ss * sc <= 0:
        return None
    c = _simple(con(A.Div(uno, A.Root(2, A.Add(uno, A.Pow(v, dos)))), sc))
    return _simple(A.Mul(v, c)), c


def razones(dato: str, vale: object, cuadrante: object, pide: list[str], trace: Trace) -> dict[str, str]:
    v = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(vale)))
    n = valor_real(v, {})
    if dato not in ("sen x", "cos x", "tan x", "cotg x", "sec x", "cosec x") or n is None or mvexpr_walk.variables(v):
        raise C.error("BAD_INPUT", "el dato es sen x, cos x, tan x, cotg x, sec x o cosec x, y vale un número")
    if mal := [p for p in pide if p not in RAZONES]:
        raise C.error("BAD_INPUT", f"no se conoce «{mal[0]}»; se admite: {', '.join(RAZONES)}")
    if dato in ("sen x", "cos x") and abs(n) >= 1 or dato in ("sec x", "cosec x") and abs(n) <= 1 or n == 0:
        raise C.error("BAD_INPUT", f"{dato} no puede valer {pres.pretty(v)}" if dato in ("sen x", "cos x") and abs(n) > 1 or dato in ("sec x", "cosec x") and abs(n) < 1 else "con ese valor el ángulo cae en un eje: no hay cuadrante")
    todos = [int(cuadrante)] if cuadrante not in (None, "") else [1, 2, 3, 4]
    if any(q not in _SIGNOS for q in todos):
        raise C.error("BAD_INPUT", "el cuadrante va del 1 al 4")
    base = "sen²x + cos²x = 1" if dato in ("sen x", "cos x", "sec x", "cosec x") else "1 + tan²x = 1/cos²x"
    trace.metodo("razones.identidad", f"Se usa {base}, y el cuadrante da los signos", why="el seno es positivo en el 1.º y el 2.º; el coseno, en el 1.º y el 4.º")
    casos = {q: p for q in todos if (p := _pareja(dato, v, _SIGNOS[q])) is not None}
    if not casos:
        raise C.error("BAD_INPUT", f"en el cuadrante {todos[0]} {dato} es {'negativo' if n > 0 else 'positivo'}, y el dato es {'positivo' if n > 0 else 'negativo'}")
    out: dict[str, str] = {}
    for nombre in dict.fromkeys([*pide, *([k for k in RAZONES if k != dato] if not pide else [k for k in ("sen x", "cos x", "tan x") if k != dato])]):
        valores = []
        for q, (s, c) in casos.items():
            e = _simple(RAZONES[nombre](s, c)) if not (nombre == "tan 2x" and abs((valor_real(s, {}) or 0) ** 2 - 0.5) < 1e-12) else None
            angulo = math.atan2(valor_real(s, {}), valor_real(c, {}))
            if e is not None and abs(valor_real(e, {}) - _DE[nombre](angulo)) > 1e-9 * (1 + abs(valor_real(e, {}))):
                raise UnsupportedError("al medir el ángulo no sale lo mismo")
            valores.append((q, "no existe" if e is None else pres.pretty(e)))
            trace.regla("razones.valor", f"{nombre} en el cuadrante {q}", after=valores[-1][1])
        distintos = list(dict.fromkeys(t for _q, t in valores))
        out[nombre] = distintos[0] if len(distintos) == 1 else " o ".join(f"{t} (cuadrante {q})" for q, t in valores)
    return out


__all__ = ["RAZONES", "razones"]
