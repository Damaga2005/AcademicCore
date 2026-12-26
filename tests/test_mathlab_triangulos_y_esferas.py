# SPDX-License-Identifier: MIT
"""Incentro, alturas, medianas y esfera, contra las cuentas hechas con decimales por otro camino."""

from __future__ import annotations

import math
import random
import re

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.errors import AcademicCoreError


def rows(text: str) -> list[tuple[str, str]]:
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert r.seal["id"] == "ok", text
    return [(x["label"], x["text"]) for x in r.rows]


def _n(t: str) -> float:
    t = t.split("≈")[-1].replace(",", ".").strip(" ()")
    a, _, b = t.partition("/")
    return float(a) / float(b or 1)


@pytest.mark.parametrize("dim", [2, 3])
def test_incentre_heights_and_medians_against_floats(dim):
    rnd = random.Random(dim)
    done = 0
    while done < 25:
        a, b, c = ([rnd.randint(-5, 5) for _ in range(dim)] for _ in "abc")
        la, lb, lc = math.dist(b, c), math.dist(c, a), math.dist(a, b)
        s = (la + lb + lc) / 2
        area = math.sqrt(max(0.0, s * (s - la) * (s - lb) * (s - lc)))      # Herón: la calculadora usa el producto vectorial
        if area < 0.4:
            continue
        done += 1
        r = {x["label"]: x["text"] for x in solve("geometria", {"calculo": "tres_puntos", "A": a, "B": b, "C": c}).rows}
        sep = ";" if "≈" in r["Incentro"] else ","
        centre = [_n(x) for x in r["Incentro"].strip("≈ ()").split(sep)]
        assert centre == pytest.approx([(la * x + lb * y + lc * z) / (2 * s) for x, y, z in zip(a, b, c)], abs=1e-6)
        assert _n(r["Radio de la inscrita"]) == pytest.approx(area / s, rel=1e-8)
        heights = [_n(re.sub(r"^\s*desde \w ", "", h)) for h in r["Alturas"].split(";")]
        assert heights == pytest.approx([2 * area / x for x in (la, lb, lc)], rel=1e-8)
        medians = [_n(re.sub(r"^\s*desde \w ", "", h)) for h in r["Medianas"].split(";")]
        assert medians == pytest.approx([math.sqrt(2 * lb**2 + 2 * lc**2 - la**2) / 2, math.sqrt(2 * la**2 + 2 * lc**2 - lb**2) / 2, math.sqrt(2 * la**2 + 2 * lb**2 - lc**2) / 2], rel=1e-8)


@pytest.mark.parametrize("text, label, value", [
    ("incentro del triángulo (0,0), (4,0), (0,3)", "Incentro", "(1, 1)"),
    ("radio de la circunferencia inscrita en el triángulo (0,0), (4,0), (0,3)", "Radio de la inscrita", "1"),
    ("foco y directriz de y^2=8x", "Foco", "(2, 0)"),
    ("asíntotas de la hipérbola x^2/4-y^2/9=1", "Asíntotas", "y = -3/2·x, y = 3/2·x"),
    ("recta perpendicular a y=2x+1 por (0,0)", "Perpendicular por el punto", "x + 2·y = 0"),
    ("simétrico del punto (1,2) respecto a la recta x+y=0", "Simétrico", "(-2, -1)"),
    ("esfera de centro (1,0,0) que pasa por (1,2,2)", "Esfera", "(x - 1)² + y² + z² = 8"),
])
def test_what_is_asked_comes_first(text, label, value):
    got = rows(text)
    assert got[0] == (label, value)


def test_a_sphere():
    r = dict(rows("esfera de centro (0,0,0) y radio 2"))
    assert _n(r["Superficie"]) == pytest.approx(16 * math.pi) and _n(r["Volumen"]) == pytest.approx(32 * math.pi / 3)
    with pytest.raises(AcademicCoreError):
        solve("geometria", {"calculo": "centro_radio", "O": [1, 2, 3], "P": [1, 2]})
