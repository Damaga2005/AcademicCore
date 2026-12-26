# SPDX-License-Identifier: MIT
"""Rectas y planos que se piden por condiciones: cada condición se mira aquí con productos escalares hechos aparte."""

from __future__ import annotations

import random
import re
from fractions import Fraction

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import rectas_y_planos_pedidos as R
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def rows(text: str) -> dict[str, str]:
    g = math_detect.detect(text)
    assert g, f"no se ha entendido «{text}»"
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok", s.seal
    return {r["label"]: r["text"] for r in s.rows}


def dot(u, v) -> Fraction:
    return sum((Fraction(a) * b for a, b in zip(u, v, strict=True)), Fraction(0))


def nums(text: str) -> tuple[Fraction, ...]:
    return tuple(Fraction(v) for v in re.findall(r"-?\d+(?:/\d+)?", text))


@pytest.mark.parametrize("text, plane", [
    ("ecuación del plano que contiene a la recta (1+t,1,0) y pasa por (0,0,0)", "z = 0"), ("plano que pasa por (1,2,3) y es perpendicular a la recta x=1+t, y=2, z=3t", "x + 3·z - 10 = 0"),
    ("plano paralelo a x+y+z=1 que pasa por (1,2,3)", "x + y + z - 6 = 0"), ("plano que pasa por (1,0,0) y (0,1,0) y es perpendicular al plano x+y+z=1", "x + y - 2·z - 1 = 0"),
    ("plano que contiene a la recta x-1=y=z y es perpendicular al plano x+y-z=0", "x - y - 1 = 0"), ("plano que contiene a la recta (t,0,0) y a la recta (0,t,0)", "z = 0"),
    ("plano que pasa por (1,2,3) y es perpendicular al vector (1,0,1)", "x + z - 4 = 0")])
def test_planes(text, plane):
    assert rows(text)["Plano"] == plane


@pytest.mark.parametrize("text, line, way", [
    ("halla la ecuación de la recta que pasa por (1,2,3) y es perpendicular al plano x+y+z=1", "x = 1 + t, y = 2 + t, z = 3 + t", "(1, 1, 1)"),
    ("recta que pasa por el origen y es perpendicular a las rectas (t,0,0) y (0,t,1)", "x = 0, y = 0, z = t", "(0, 0, 1)"),
    ("recta que pasa por el punto P(1,0,2) y es paralela a los planos x+y=0 y x-z=1", "x = 1 + t, y = -t, z = 2 + t", "(1, -1, 1)"),
    ("recta que pasa por (1,2,3) y corta perpendicularmente a la recta (t,0,0)", "x = 1, y = 2 + 2·t, z = 3 + 3·t", "(0, 2, 3)")])
def test_lines(text, line, way):
    out = rows(text)
    assert out["Paramétricas"] == line and out["Vector director"] == way


def test_random_planes_keep_every_condition():
    rng = random.Random(12)
    seen = 0
    for _ in range(80):
        p, a, v, m = ([rng.randint(-4, 4) for _ in range(3)] for _ in range(4))
        if not any(v) or not any(m):
            continue
        line = "(" + ", ".join(f"{x}+({k})*t" for x, k in zip(a, v, strict=True)) + ")"
        plane = " + ".join(f"({k})*{x}" for k, x in zip(m, "xyz", strict=True)) + " = 1"
        try:
            out = R.construye({"que": "plano", "pasa": [p], "paralelo": [line], "perpendicular": [plane]}, Trace())
        except AcademicCoreError:
            cross = [v[1] * m[2] - v[2] * m[1], v[2] * m[0] - v[0] * m[2], v[0] * m[1] - v[1] * m[0]]
            assert not any(cross)                                # solo falta un dato si la recta va en la dirección de la normal
            continue
        n = nums(out["Vector normal"])
        c = -dot(n, p)
        got = math_solver.solve("geometria", {"calculo": "punto_plano", "P": p, "plano": out["Plano"]})
        assert dot(n, v) == 0 == dot(n, m) and any("0" == r["text"] or "está en" in r["text"] for r in got.rows), (out, c)
        out = R.construye({"que": "recta", "pasa": [p], "perpendicular": [line], "paralelo": [plane]}, Trace())
        u = nums(out["Vector director"])
        assert dot(u, v) == 0 == dot(u, m) and any(u)
        seen += 1
    assert seen > 40


def test_conditions_that_cannot_all_hold():
    out = rows("plano que contiene a la recta (t,0,0) y es perpendicular a la recta (t,t,0)")
    assert list(out) == ["Ningún plano cumple todo"]
    assert list(rows("plano que contiene a las rectas (t,0,0) y (0,t,1)")) == ["Ningún plano cumple todo"]


def test_missing_conditions_are_said():
    with pytest.raises(AcademicCoreError, match="infinitos planos"):
        R.construye({"que": "plano", "pasa": [[1, 2, 3]]}, Trace())
    with pytest.raises(AcademicCoreError, match="infinitas rectas"):
        R.construye({"que": "recta", "pasa": [[1, 2, 3]], "perpendicular": ["(t, 0, 0)"]}, Trace())
    with pytest.raises(AcademicCoreError, match="infinitas perpendiculares"):
        R.construye({"que": "recta", "pasa": [[1, 0, 0]], "corta": ["(t, 0, 0)"]}, Trace())


@pytest.mark.parametrize("text, label, value", [
    ("halla el punto de la recta (1+t,2t,t) más cercano al origen", "Proyección", "(5/6, -1/3, -1/6)"), ("punto simétrico de (1,2,3) respecto del plano x+y+z=0", "Simétrico", "(-3, -2, -1)"),
    ("recta que pasa por (1,2) y es paralela a y=3x", "Paralela por el punto", "3·x - y - 1 = 0"), ("calcula el producto mixto de (1,2,3),(0,1,1),(2,0,1)", "[u, v, w]", "-1"),
    ("área del paralelogramo de lados (1,2,3) y (0,1,1)", "área", "√3")])
def test_other_sentences(text, label, value):
    out = rows(text)
    assert (out.get(label) or next(iter(out.values()))).endswith(value)


@pytest.mark.parametrize("text, line", [
    ("f(x) = x² si x<1, 2x-1 si x≥1, calcula la recta tangente en x=1", "y = 2·x - 1"), ("f(x) = x² si x<1, 2x-1 si x≥1, calcula la recta tangente en x=-3", "y = -6·x - 9"),
    ("f(x) = x² si x<1, 3x-2 si x≥1, calcula la recta tangente en x=1", "no hay: ahí no es derivable"),
    ("f(x) = ln(x²+1)/x si x≠0, 0 si x=0. Determinar si f(x) es derivable en el punto x=0 y, si existe, calcular la ecuación de la recta tangente a la gráfica de f(x) para x=0", "y = x")])
def test_tangent_to_a_function_by_pieces(text, line):
    assert next(v for k, v in rows(text).items() if k.startswith("Recta tangente")) == line
