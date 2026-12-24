# SPDX-License-Identifier: MIT
"""La integral doble en un triángulo dado por sus vértices: se recorre con (x, y) = A + u·(B − A) + v·(C − A), u y v de 0 a 1 con u + v ≤ 1, y el jacobiano es el doble del área."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import multiple_iterada_coordenadas, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.errors import ValidationError


def integra(expr: str, vertices: list, trace):
    """El valor (exacto y con decimales) de ∬ f dA."""
    if not isinstance(vertices, list) or len(vertices) != 3 or any(not isinstance(p, (list, tuple)) or len(p) != 2 for p in vertices):
        raise ValidationError("BAD_INPUT: hacen falta los tres vértices, de dos coordenadas cada uno")
    try:
        (ax, ay), (bx, by), (cx, cy) = [[Fraction(str(c).replace(",", ".")) for c in p] for p in vertices]
    except (ValueError, ZeroDivisionError):
        raise ValidationError("BAD_INPUT: las coordenadas de los vértices tienen que ser números") from None
    f = mvexpr_parser.parse(str(expr))
    if sobran := mvexpr_walk.variables(f) - {"x", "y"}:
        raise ValidationError(f"BAD_INPUT: la función tiene que ser de x e y, y lleva {', '.join(sorted(sobran))}")
    jac = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay))
    if not jac:
        raise ValidationError("BAD_INPUT: los tres puntos están en una recta: no hay triángulo")
    trace.metodo("multiple.triangulo", "Se recorre el triángulo con (x, y) = A + u·(B − A) + v·(C − A)", why="así los límites son siempre los mismos, 0 ≤ u ≤ 1 y 0 ≤ v ≤ 1 − u, sea cual sea el triángulo")
    trace.regla("multiple.triangulo_jacobiano", f"El jacobiano es el doble del área: {jac}")

    def en(a: Fraction, b: Fraction, c: Fraction) -> str:
        return f"({a})+({b - a})*u+({c - a})*v"
    # por un nombre de paso: x e y se cambian a la vez
    g = mvexpr_walk.substitute(mvexpr_walk.substitute(f, "x", mvexpr_parser.parse(en(ax, bx, cx))), "y", mvexpr_parser.parse(en(ay, by, cy)))
    g = A.Mul(A.Num(jac), g)
    trace.regla("multiple.triangulo_queda", f"Queda ∫₀¹ ∫₀^(1−u) {mvexpr_presentacion.pretty(g)} dv du")
    return multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(g), [["v", "0", "1-u"], ["u", "0", "1"]], trace)


__all__ = ["integra"]
