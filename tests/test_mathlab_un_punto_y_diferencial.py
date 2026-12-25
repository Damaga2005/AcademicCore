# SPDX-License-Identifier: MIT
"""Continua y derivable en un punto, y la aproximación con la diferencial, contra cuentas con decimales hechas aquí."""

from __future__ import annotations

import math

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.errors import AcademicCoreError


def rows(text: str) -> list[tuple[str, str]]:
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert r.seal["id"] == "ok", (text, r.seal)
    return [(x["label"], x["text"]) for x in r.rows]


@pytest.mark.parametrize("text, smooth, slope", [
    ("¿es continua |x| en 0?", "sí", "no: punto anguloso"),
    ("¿es derivable x*|x| en 0?", "sí", "sí, y la derivada vale 0"),
    ("derivabilidad de cbrt(x) en 0", "sí", "no: tangente vertical"),
    ("continuidad de sen(x)/x en 0", "no: discontinuidad evitable", "no: no es continua"),
    ("¿es continua 1/x en 0?", "no: f no está definida ahí", "no: no es continua"),
    ("¿es continua floor(x) en 1?", "no: el límite no existe: por la derecha 1, por la izquierda 0", "no: no es continua"),
    ("¿es derivable sqrt(x) en 4?", "sí", "sí, y la derivada vale 1/4"),
    ("Sea f(x) = |x-2|. ¿Es derivable en x = 2?", "sí", "no: punto anguloso"),
])
def test_at_one_point(text, smooth, slope):
    (l1, a), (l2, b), *_ = rows(text)
    assert l1.startswith("Continua en x = ") and l2.startswith("Derivable en x = ")
    assert (a, b) == (smooth, slope)


@pytest.mark.parametrize("text, f, a, x", [
    ("sqrt(4.1)", math.sqrt, 4, 4.1), ("sqrt(8.9)", math.sqrt, 9, 8.9), ("cbrt(8.1)", math.cbrt, 8, 8.1), ("ln(1.05)", math.log, 1, 1.05), ("e^0.1", math.exp, 0, 0.1),
    ("2.03^5", lambda t: t**5, 2, 2.03), ("sen(0.1)", math.sin, 0, 0.1), ("1/2.1", lambda t: 1 / t, 2, 2.1), ("sqrt(0.26)", math.sqrt, 0.25, 0.26),
])
def test_differential(text, f, a, x):
    got = dict(rows(f"aproxima {text} con la diferencial"))
    h = 1e-6
    slope = (f(a + h) - f(a - h)) / (2 * h)
    n = lambda t: float(t.strip("≈ ").replace(",", "."))  # noqa: E731
    assert n(got["Con la diferencial"]) == pytest.approx(f(a) + slope * (x - a), abs=1e-7)
    assert n(got["Con la calculadora"]) == pytest.approx(f(x), rel=1e-8)


@pytest.mark.parametrize("expr", ["sqrt(4)", "sqrt(x)", "e^3", "sqrt(2)+sqrt(3)", "ln(7)"])
def test_no_near_point_is_refused(expr):
    with pytest.raises(AcademicCoreError):
        solve("aproximar", {"expr": expr, "con": "diferencial"})


@pytest.mark.parametrize("text, first", [
    ("recta normal a y=x^2 en x=1", ("Recta normal", "y = -1/2·x + 3/2")),
    ("composición f(g(x)) con f(x)=x^2 y g(x)=x+1", ("", "(x + 1)²")),
    ("integral de 1/(x^2-1) por fracciones simples", ("", "-1/2·ln|x + 1| + 1/2·ln|x - 1|")),
    ("crecimiento y decrecimiento de x^3-3x", ("Crece en", "(−∞, -1) ∪ (1, +∞)")),
])
def test_asked_with_words(text, first):
    assert rows(text)[0] == first


def test_rules_of_integration_with_the_interval_in_brackets():
    for text, want in (("regla del trapecio de x^2 en [0,2] con 4 subintervalos", "2,75"), ("regla de Simpson de e^x en [0,1] con n=4", "1,7183")):
        g = detect(text)[0]
        assert want in solve(g.op, g.entry).rows[0]["text"]
