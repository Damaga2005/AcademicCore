# SPDX-License-Identifier: MIT
"""Recta tangente a una curva F(x, y) = 0: contra la secante por dos puntos de la curva hallados por bisección, que no usa derivadas."""

from __future__ import annotations

import random

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.errors import AcademicCoreError


def _rectas(frase: str) -> dict[str, str]:
    g = detect(frase)
    assert g, f"no se entiende «{frase}»"
    r = solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return {f["label"]: f["text"] for f in r.rows}


def _altura(F, x: float, y0: float) -> float:
    a, b = y0 - 0.05, y0 + 0.05
    assert F(x, a) * F(x, b) < 0
    for _ in range(80):
        m = (a + b) / 2
        a, b = (a, m) if F(x, a) * F(x, m) <= 0 else (m, b)
    return (a + b) / 2


def test_the_slope_is_the_one_of_a_very_short_chord():
    rnd = random.Random(12)
    hechas = 0
    while hechas < 40:
        a, b, c, x0, y0 = (rnd.randint(-3, 3) for _ in range(5))
        if abs(c * x0 + 2 * b * y0) < 2:                    # casi vertical: la cuerda no sirve
            continue
        k = a * x0 * x0 + b * y0 * y0 + c * x0 * y0
        F = lambda x, y, a=a, b=b, c=c, k=k: a * x * x + b * y * y + c * x * y - k  # noqa: E731
        r = solve("multivar", {"calculo": "tangente_implicita", "expr": f"{a}*x^2+({b})*y^2+({c})*x*y-({k})", "punto": [x0, y0]})
        m = next(f["text"] for f in r.rows if f["label"] == "Pendiente")
        num, _, den = m.partition("/")
        h = 1e-4
        assert int(num) / int(den or 1) == pytest.approx((_altura(F, x0 + h, y0) - _altura(F, x0 - h, y0)) / (2 * h), abs=1e-5)
        hechas += 1


@pytest.mark.parametrize(("frase", "tangente", "normal"), [
    ("recta tangente a x²+y²=25 en (3,4)", "y = -3/4·x + 25/4", "y = 4/3·x"), ("recta tangente a x^2+y^2=25 en (5,0)", "x = 5", "y = 0"), ("recta tangente a x^2 en (1,1)", "y = 2·x - 1", "y = -1/2·x + 3/2"),
    ("tangente a la elipse x²/4+y²=1 en (√2, √2/2)", "y = -1/2·x + √2", "y = 2·x - 3/2·√2"), ("tangente a x³+y³=6xy en (3,3)", "y = -x + 6", "y = x"), ("recta tangente a f(x)=ln(x) en (1,0)", "y = x - 1", "y = -x + 1"),
])
def test_known_ones(frase, tangente, normal):
    r = _rectas(frase)
    assert (r["Recta tangente"], r["Recta normal"]) == (tangente, normal)


@pytest.mark.parametrize(("frase", "dice"), [("recta tangente a x²+y²=25 en (1,1)", "no está en la curva"), ("tangente a x³+y³=6xy en (0,0)", "gradiente es 0")])
def test_when_there_is_none_it_is_said(frase, dice):
    g = detect(frase)[0]
    with pytest.raises(AcademicCoreError, match=dice):
        solve(g.op, g.entry)
