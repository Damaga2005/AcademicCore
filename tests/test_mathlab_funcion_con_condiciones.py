# SPDX-License-Identifier: MIT
"""«Halla a y b para que f…», límites que tienen que valer algo, puntos con una pendiente y f a partir de f′: contra SymPy."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver

sp = pytest.importorskip("sympy")
x = sp.Symbol("x", real=True)


def solved(text: str) -> math_solver.Solved:
    g = math_detect.detect(text)
    assert g, f"no se ha entendido «{text}»"
    return math_solver.solve(g[0].op, g[0].entry)


def rows(text: str) -> dict[str, str]:
    s = solved(text)
    assert s.seal["id"] == "ok", s.seal
    return {r["label"]: r["text"] for r in s.rows}


@pytest.mark.parametrize("text, expected", [
    ("halla a y b para que f(x)=x³+ax²+bx tenga un extremo en x=1 y pase por (1,2)", {"a": "-4", "b": "5", "f(x)": "x³ - 4·x² + 5·x"}),
    ("Calcula a, b, c y d para que f(x)=ax³+bx²+cx+d tenga un máximo en (0,4) y un mínimo en (2,0)", {"a": "1", "b": "-3", "c": "0", "d": "4", "f(x)": "x³ - 3·x² + 4"}),
    ("halla los valores de a y b para que la función f(x)=x³+ax²+bx+1 tenga un punto de inflexión en x=1 y la tangente en x=0 sea y=3x+1", {"a": "-3", "b": "3", "f(x)": "x³ - 3·x² + 3·x + 1"}),
    ("Sea f(x)=ax²+bx+c. Halla a, b y c sabiendo que pasa por el origen y tiene un mínimo de valor -4 en x=2", {"a": "1", "b": "-4", "c": "0", "f(x)": "x² - 4·x"}),
    ("f(x)=a·x²+b, halla a y b si f(1)=3 y f'(1)=4", {"a": "2", "b": "1", "f(x)": "2·x² + 1"}),
    ("determina a para que x³+ax tenga un mínimo relativo en x=1", {"a": "-3", "f(x)": "x³ - 3·x"})])
def test_letters_from_conditions(text, expected):
    assert rows(text) == expected


def test_an_extreme_of_the_other_kind_is_not_accepted():
    """f′ = 0 no basta: pasar por (1,0) y (0,3) con f′(2) = 0 da un mínimo."""
    s = solved("halla a, b y c para que ax²+bx+c pase por (1,0), (0,3) y tenga un máximo en x=2")
    assert "Ningún valor" in s.rows[0]["text"] and "hay un mínimo, no un máximo" in " ".join(s.notes)


def test_missing_data_is_said():
    with pytest.raises(Exception, match="falta algún dato"):
        solved("halla a, b y c para que ax²+bx+c tenga un máximo en (1,3)")


@pytest.mark.parametrize("text, values, limit", [
    ("halla el valor de k para que el límite de (e^(kx)-1)/x cuando x→0 sea 3", ["k = 3"], lambda k: sp.limit((sp.exp(k * x) - 1) / x, x, 0)),
    ("halla a para que el límite de (ax²+1)/(2x²-1) cuando x→∞ sea 3", ["a = 6"], lambda a: sp.limit((a * x**2 + 1) / (2 * x**2 - 1), x, sp.oo)),
    ("halla a para que lim x→infinito de ((x+a)/(x-1))^x = e²", ["a = 1"], lambda a: sp.limit(((x + a) / (x - 1)) ** x, x, sp.oo)),
    ("halla a para que el límite de sqrt(x²+ax)-x cuando x→∞ sea 3", ["a = 6"], lambda a: sp.limit(sp.sqrt(x**2 + a * x) - x, x, sp.oo)),
    ("halla a para que el límite de (1-cos(ax))/x² cuando x→0 sea 2", ["a = -2", "a = 2"], lambda a: sp.limit((1 - sp.cos(a * x)) / x**2, x, 0)),
    ("halla a para que el límite de (x²+ax-6)/(x-2) cuando x→2 sea 5", ["a = 1"], lambda a: sp.limit((x**2 + a * x - 6) / (x - 2), x, 2))])
def test_a_limit_with_a_value(text, values, limit):
    s = solved(text)
    assert s.seal["id"] == "ok" and [r["text"] for r in s.rows] == values
    want = {"e²": sp.E**2}.get(text.split("= ")[-1]) or sp.Integer(text.split()[-1])
    assert all(sp.simplify(limit(sp.Integer(v.split("= ")[1])) - want) == 0 for v in values)


def test_a_limit_that_never_gets_there():
    assert solved("halla a para que el límite de (1+a/x)^x cuando x→∞ sea -1").rows[0]["text"] == "Ningún valor de a"
    with pytest.raises(Exception, match="infinitos valores"):
        math_solver.solve("limite", {"expr": "x/(x+a)", "var": "x", "punto": "oo", "vale": "1"})


@pytest.mark.parametrize("entry, value", [("oo", "0"), ("-oo", "+∞")])
def test_root_of_a_square_at_infinity(entry, value):
    """√(x²) − x se quedaba sin respuesta, y con ella el caso a = 0 de √(x² + ax) − x."""
    assert math_solver.solve("limite", {"expr": "sqrt(x^2)-x", "var": "x", "punto": entry}).rows[0]["text"] == value


@pytest.mark.parametrize("text, points", [
    ("halla los puntos de la curva y=x³-3x donde la tangente es horizontal", {"(-1, 2)": "tangente y = 2", "(1, -2)": "tangente y = -2"}),
    ("halla los puntos de la gráfica de f(x)=x³-3x en los que la recta tangente es paralela a la recta y=9x+1", {"(-2, -2)": "tangente y = 9·x + 16", "(2, 2)": "tangente y = 9·x - 16"}),
    ("puntos de y=x² con tangente perpendicular a la recta y=-x/4+3", {"(2, 4)": "tangente y = 4·x - 4"}),
    ("puntos de y=x² donde la tangente tiene pendiente 6", {"(3, 9)": "tangente y = 6·x - 9"})])
def test_points_with_a_slope(text, points):
    assert rows(text) == points


def test_points_outside_the_domain_do_not_count():
    assert math_solver.solve("derivar", {"expr": "ln(x)", "var": "x", "pendiente": "-1"}).rows[0]["text"] == "Ningún punto"


@pytest.mark.parametrize("text, f, data", [
    ("halla f si f'(x)=3x²+1 y f(0)=2", x**3 + x + 2, [(0, 0, 2)]), ("calcula f(x) sabiendo que f''(x)=6x, f(0)=1 y f'(0)=2", x**3 + 2 * x + 1, [(0, 0, 1), (1, 0, 2)]),
    ("primitiva de 2x+1 que pasa por (1,5)", x**2 + x + 3, [(0, 1, 5)]), ("halla la primitiva de x·e^x que vale 1 en x=0", x * sp.exp(x) - sp.exp(x) + 2, [(0, 0, 1)]),
    ("halla la primitiva de cos(x) que se anula en x=0", sp.sin(x), [(0, 0, 0)])])
def test_a_function_from_its_derivative(text, f, data):
    got = sp.sympify(rows(text)["f(x)"].replace("·", "*").replace("³", "**3").replace("²", "**2").replace("sen", "sin"), locals={"x": x})
    assert sp.simplify(got - f) == 0 and all(sp.diff(got, x, k).subs(x, a) == b for k, a, b in data)


def test_a_derivative_needs_its_data():
    with pytest.raises(Exception, match="hacen falta 2 datos"):
        math_solver.solve("primitiva", {"expr": "6x", "datos": "f(0)=1", "orden": 2})


def test_only_one_root():
    assert solved("demuestra que x³+x-1=0 tiene una única solución real").rows[0]["text"].startswith("1 solución")
