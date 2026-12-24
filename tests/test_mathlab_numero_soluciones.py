"""«Soluciones reales»: la cuenta sale del signo en los extremos de cada tramo, y no de lo que se encuentre entre −50 y 50."""

from __future__ import annotations

import random

import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser
from academic_core.domain.circuits.mathlab.estudio_numero_soluciones import numero_de_soluciones


def _count(text: str, **ends):
    s = math_solver.solve("soluciones", {"f": text, "var": "x", **ends})
    (row,) = s.rows
    return row["text"], s.seal["id"]


@pytest.mark.parametrize("text, expected", [
    ("x^3-10^6", "1 solución: 100"), ("ln(x)-10", "1 solución: exp(10)"), ("sqrt(x)-20", "1 solución: 400"), ("1/(x-300)-1", "1 solución: 301"),
    ("abs(x-100)-pi", "2 soluciones: -π + 100, π + 100"), ("x*ln(x)-1000", "1 solución: 1000/W(1000) ≈ 190,4906"), ("(x-100)^2", "1 solución: 100"),
    ("atan(x)-x/1000", "3 soluciones: ≈-1570,159449; 0, ≈1570,159449"), ("exp(x)+x^2", "0 soluciones: —"), ("exp(-x)", "0 soluciones: —"),
])
def test_far_away(text, expected):
    """Las seis primeras contestaban «0 soluciones», verificado."""
    assert _count(text) == (expected, "ok")


def test_with_sines_it_is_not_all():
    text, seal = _count("sin(x)-x/200")
    assert text.startswith("31 soluciones") and seal == "warn"


@pytest.mark.parametrize("f, a, b, expected", [
    ("abs(x-pi)", "0", "100", "mínimo absoluto 0 en x = π"),                                     # ponía |0|
    ("x*exp(-x/pi)", "0", "100", "máximo absoluto exp(-1)·π en x = π"),                          # ponía 2602466630930143/2251799813685248
])
def test_exact_extremes(f, a, b, expected):
    s = math_solver.solve("extremos_absolutos", {"f": f, "a": a, "b": b, "var": "x"})
    assert any(expected in r["text"] for r in s.rows), s.rows


def test_an_approximate_extreme_is_a_decimal():
    s = math_solver.solve("extremos_absolutos", {"f": "x*exp(-x)*sin(x)+x", "a": "0", "b": "3", "var": "x"})
    assert not any("/" in r["text"] for r in s.rows)


def test_planted_at_random():
    """Funciones que solo suben, con la solución puesta cerca o muy lejos."""
    rng = random.Random(5)
    for _ in range(25):
        root = round(rng.choice((1, -1)) * 10 ** rng.uniform(-1, 4), 2)
        a, b = rng.randint(1, 9), rng.randint(1, 9)
        g = rng.choice([f"{a}*x^3+{b}*x", f"{a}*atan(x)+{b}*x", f"{a}*x+{b}*x^5", f"exp(x/{a}000)+{b}*x"])
        value = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(g), {"x": root})
        r = numero_de_soluciones(mvexpr_parser.parse(f"{g}-({value!r})"), "x")
        assert r.numero == 1 and r.completo, (g, root)
        assert r.raices[0].x == pytest.approx(root, rel=1e-6, abs=1e-6), (g, root)


def _study(text: str) -> list[str]:
    return [f"{r['label']}: {r['text']}" for r in math_solver.solve("estudio", {"f": text, "var": "x"}).rows]


def test_no_curvature_out_of_rounding():
    """|x − π| son dos rectas; se le ponían curvaturas en trozos de cinco centésimas."""
    rows = _study("abs(x-pi)")
    assert ": cóncava hacia arriba (∪) en: —" in rows and "Puntos de inflexión: ninguno" in rows


def test_study_with_pi():
    rows = _study("x*exp(-x/pi)")
    assert "Extremos relativos: máximo relativo en (π, exp(-1)·π)" in rows and "Crece en: (−∞, π)" in rows
