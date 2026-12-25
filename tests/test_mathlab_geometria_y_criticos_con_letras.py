# SPDX-License-Identifier: MIT
"""Letras en las coordenadas, en los puntos críticos y en los valores absolutos: contra SymPy y contra cuentas hechas aquí con números."""

from __future__ import annotations

import random
import re

import pytest
import sympy as sp

from academic_core.application import math_detect, math_solver
from academic_core.errors import AcademicCoreError

a, b, c, m, x, y = sp.symbols("a b c m x y", real=True)


def rows(text: str) -> dict[str, str]:
    g = math_detect.detect(text)[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.seal["id"] == "ok"
    return {q["label"]: q["text"] for q in r.rows}


def sym(text: str):
    for old, new in {"²": "**2", "³": "**3", "⁴": "**4", "·": "*"}.items():
        text = text.replace(old, new)
    text = re.sub(r"√(\d+)", r"sqrt(\1)", text).replace("√(", "sqrt(")
    text = re.sub(r"\|([^|]+)\|", r"Abs(\1)", text)
    return sp.sympify(text, locals={"a": a, "b": b, "c": c, "m": m, "x": x, "y": y})


@pytest.mark.parametrize("text, point, line", [
    ("distancia del punto (a,b) a la recta 3x+4y=5", (a, b), 3 * x + 4 * y - 5), ("distancia del punto (1,2) a la recta y=m·x", (1, 2), m * x - y),
    ("distancia del punto (a,1) a la recta a·x+y=c", (a, 1), a * x + y - c)])
def test_distance_to_a_line(text, point, line):
    r = rows(text)
    n = (line.coeff(x), line.coeff(y))
    value = line.subs({x: point[0], y: point[1]}, simultaneous=True)
    assert sp.simplify(sym(r["Distancia"]) ** 2 - value ** 2 / (n[0] ** 2 + n[1] ** 2)) == 0
    foot = sym(r["Proyección"])
    assert all(sp.simplify(f - (p - value * k / (n[0] ** 2 + n[1] ** 2))) == 0 for f, p, k in zip(foot, point, n, strict=True))


def test_a_point_with_letters_is_not_a_line():
    """«(a, 0, 0)» se leía como una recta que no se mueve y salía otra pregunta contestada, con sello verde."""
    assert rows("distancia del punto (a,0,0) al plano x+y+z=1")["Distancia"] == "|a - 1|/√3"
    assert rows("posición de las rectas (1+t,1,0) y (1+s,s,0)")["Posición"] == "se cortan"


@pytest.mark.parametrize("p, q", [((0, a), (b, 0)), ((a, a ** 2), (b, b ** 2)), ((a, 1), (a, 3)), ((a, b), (c, 2))])
def test_line_through_two_points(p, q):
    text = f"recta que pasa por ({p[0]},{p[1]}) y ({q[0]},{q[1]})".replace("**", "^")
    r = rows(text)
    line = sym(r["Ecuación general"].removesuffix(" = 0"))
    assert all(sp.expand(line.subs({x: u, y: v}, simultaneous=True)) == 0 for u, v in (p, q)) and sp.expand(line) != 0
    if "Pendiente" in r:
        assert sp.simplify(sym(r["Pendiente"].split(",")[0]) - sp.S(q[1] - p[1]) / (q[0] - p[0])) == 0
        assert sp.simplify(sym(r["Corte con el eje Y"])[1] - line.subs(x, 0).as_independent(y)[0] / -line.coeff(y)) == 0


@pytest.mark.parametrize("f", ["x²+a·x·y+y²", "x²+y²-2a·x", "a·x²+y²-2b·y", "a·x²+b·y²+x", "x*y-a*x-b*y", "x²+2a·x·y+3a²·y²-4y", "x²-a²·y²", "a·x·y"])
def test_critical_points(f):
    """La clase que toca en cada caso, contra los autovalores de la hessiana con números."""
    r = rows(f"puntos críticos de {f}")
    e = sym(f.replace("2a", "2*a").replace("3a", "3*a").replace("2b", "2*b").replace("4y", "4*y"))
    at = sym(r["Punto crítico"])
    assert all(sp.simplify(sp.diff(e, v).subs({x: at[0], y: at[1]}, simultaneous=True)) == 0 for v in (x, y))
    rng, seen = random.Random(1), 0
    for _ in range(30):
        env = {a: sp.Rational(rng.randint(-9, 9), 2), b: sp.Rational(rng.randint(-9, 9), 2)}
        H = sp.hessian(e, (x, y)).subs(env)
        if H.det() == 0:
            continue
        kind = "punto de silla" if H.det() < 0 else "mínimo relativo" if H[0, 0] > 0 else "máximo relativo"
        said = {v for k, v in r.items() if k == "Clase" or k.startswith("Si ") and all(_holds(q, env) for q in k[3:].split(" y "))}
        assert said == {kind}
        seen += 1
    assert seen > 15


def _holds(condition: str, env: dict) -> bool:
    for sign, test in ((" ≠ ", lambda v: v != 0), (" > ", lambda v: v > 0), (" < ", lambda v: v < 0), (" = ", lambda v: v == 0), (" ≥ ", lambda v: v >= 0)):
        if sign in condition:
            return bool(test(sym(condition.split(sign)[0]).subs(env)))
    raise AssertionError(condition)


@pytest.mark.parametrize("text, left, right", [("a|x|=b", a * sp.Abs(x), b), ("|a*x+b| = c", sp.Abs(a * x + b), c), ("2|x|=b", 2 * sp.Abs(x), b), ("|2a*x|=4", sp.Abs(2 * a * x), sp.S(4)), ("|x|=a^2", sp.Abs(x), a ** 2)])
def test_absolute_values(text, left, right):
    r, rng = rows(text), random.Random(2)
    for _ in range(25):
        env = {v: sp.Rational(rng.choice([-7, -5, -3, -2, 1, 2, 3, 4, 9]), 2) for v in (a, b, c)}
        said = [v for k, v in r.items() if not k or _holds(k[3:], env)]
        assert len(said) == 1
        have = set() if said[0].startswith("no hay") else {sym(s.split(" = ")[1]).subs(env) for s in said[0].split(", ")}
        assert all((left - right).subs(env).subs(x, v) == 0 for v in have)
        k = (right / left.subs(x, 1)).subs(env) if text in ("a|x|=b", "2|x|=b") else right.subs(env)
        assert bool(have) == bool(k >= 0)


@pytest.mark.parametrize("text, expected", [("halla a si a+2=5", ["a = 3"]), ("halla x para que x²=4", ["x = -2", "x = 2"]), ("halla k para que k²-3k+2=0", ["k = 1", "k = 2"])])
def test_find_the_letter(text, expected):
    g = math_detect.detect(text)[0]
    assert [q["text"] for q in math_solver.solve(g.op, g.entry).rows] == expected


@pytest.mark.parametrize("text, expected", [
    ("Una de cada veinte piezas es defectuosa. Se eligen 12. Halla la probabilidad de que ninguna sea defectuosa", 0.95 ** 12),
    ("Uno de cada tres alumnos lleva gafas. Se eligen 5. Halla la probabilidad de que 2 lleven gafas", 80 / 243)])
def test_one_out_of_many(text, expected):
    g = math_detect.detect(text)[0]
    assert float(math_solver.solve(g.op, g.entry).approx.replace(",", ".")) == pytest.approx(expected, rel=1e-8)


def test_two_different_letters_are_refused():
    assert not math_detect.detect("halla a para que a·x=2")
    with pytest.raises(AcademicCoreError, match="el mismo"):
        math_solver.solve("geometria", {"calculo": "dos_puntos", "A": ["a", 1], "B": ["a", 1]})
