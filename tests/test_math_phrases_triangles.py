# SPDX-License-Identifier: MIT
"""«Detectar» con triángulos, rectas y parábolas. Los triángulos, contra el teorema del coseno hecho aquí con decimales."""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve


def _filas(frase: str) -> list[str]:
    g = detect(frase)
    assert g, f"no se entiende «{frase}»"
    r = solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return [(f["label"] + " " + f["text"]).strip() for f in r.rows]


def test_two_sides_and_their_angle_against_the_law_of_cosines():
    rnd = random.Random(3)
    for _ in range(40):
        a, b, w = rnd.randint(1, 20), rnd.randint(1, 20), rnd.randint(5, 170)
        c = math.sqrt(a * a + b * b - 2 * a * b * math.cos(math.radians(w)))
        for frase in (f"teorema del coseno a={a} b={b} C={w}°", f"triángulo de lados {a} y {b} y ángulo de {w} grados"):
            dato = next(f for f in _filas(frase) if f.startswith("c "))
            assert float(dato.split()[-1].replace(",", ".")) == pytest.approx(c, rel=1e-4)


@pytest.mark.parametrize("frase", ["triángulo de lados 3,4,5", "área de un triángulo de lados 3, 4 y 5", "resuelve el triángulo a=3, b=4, c=5"])
def test_three_sides(frase):
    f = _filas(frase)
    assert "C 90°" in " / ".join(f).replace("= ", "") and any("área" in x.lower() and x.endswith("6") for x in f)


def test_radians_or_missing_data_are_not_guessed():
    for frase in ("triángulo a=3 b=4 C=1 rad", "triángulo a=3 b=4", "triángulo A=30° B=60° C=90°"):
        assert not any(g.op == "triangulo" for g in detect(frase)), frase


@pytest.mark.parametrize(("frase", "sale"), [
    ("vértice de x^2-4x+3", "(2, -1)"), ("pendiente de la recta 2x+3y=6", "-2/3·x + 2"), ("intersección de y=x^2 e y=x+2", "x = -1, y = 1"), ("intersección de la recta y=x+2 y la parábola y=x^2", "x = -1, y = 1"),
    ("son perpendiculares (1,2) y (2,-1)", "u·v = 0"), ("son paralelos (1,2) y (2,4)", "linealmente dependientes"), ("son paralelos (1,2) y (2,5)", "linealmente independientes"), ("producto escalar (1,2)·(3,4)", "u·v = 11"),
    ("binomial n=10 p=0.5 k=3", "15/128"), ("binomial n=10 p=0.5 P(X>3)", "53/64"),
])
def test_lines_and_vectors(frase, sale):
    assert any(sale in f for f in _filas(frase)), _filas(frase)
