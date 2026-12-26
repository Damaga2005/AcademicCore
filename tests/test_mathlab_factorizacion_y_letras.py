# SPDX-License-Identifier: MIT
"""Factorizar con varias letras o grado alto, primitivas de tabla con letras y la variable que elige «Detectar».

Los factores se comprueban por dos lados: el producto vuelve a dar el polinomio, y nunca salen menos factores de los que se pusieron.
Las primitivas, dando números a las letras y comparando el salto F(b) − F(a) con la regla de Simpson, que no deriva ni usa la tabla.
"""

from __future__ import annotations

import math
import random
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import factorizacion_enteros as FE
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser
from academic_core.errors import AcademicCoreError


def _pregunta(frase: str):
    g = detect(frase)
    assert g, f"no se entiende «{frase}»"
    return g[0], solve(g[0].op, g[0].entry)


def test_products_made_on_purpose_are_split_again():
    rnd = random.Random(1)
    hechos = 0
    for _ in range(150):
        n = rnd.randint(1, 3)
        puestos = []
        for _k in range(rnd.randint(1, 3)):
            g: dict = {}
            while len(g) < 2:
                g[tuple(rnd.randint(0, 2 if n < 3 else 1) for _ in range(n))] = rnd.choice([-3, -2, -1, 1, 2, 3])
            puestos.append((g, rnd.randint(1, 2)))
        _k, limpio = FE.en_enteros({m: Fraction(c) for m, c in FE.multiplicado(puestos).items()})
        try:
            out = FE.varias(limpio)
        except AcademicCoreError:                           # demasiado grande: lo dice
            continue
        hechos += 1
        assert FE.multiplicado(out) == limpio
        assert sum(m for _g, m in out) >= sum(m for _g, m in puestos), puestos
    assert hechos > 100


def test_two_cubics_without_roots_are_found():
    out = FE.una([3, 3, -1, 3, 1, -1, 1])                  # (x³ + x + 1)·(x³ − x² + 3)
    assert sorted(f for f, _m in out) == [[1, 1, 0, 1], [3, 0, -1, 1]]


@pytest.mark.parametrize(("coefs", "por_que"), [([1, 0, 0, 0, 1], "x⁴ + 1"), ([1, 0, -10, 0, 1], "x⁴ − 10x² + 1, que se parte módulo cualquier primo"), ([1, 1, 1, 1, 1, 1, 1], "ciclotómico de 7"), ([-2, 0, 0, 0, 0, 1], "x⁵ − 2, Eisenstein")])
def test_known_irreducibles_stay_whole(coefs, por_que):
    assert FE.una(coefs) == [(coefs, 1)], por_que


@pytest.mark.parametrize(("frase", "sale"), [
    ("factoriza xy^2-x", "x·(y - 1)·(y + 1)"), ("factoriza a²-b²", "(a - b)·(a + b)"), ("factoriza x²+2xy+y²", "(x + y)²"), ("factoriza 6a²b-9ab²", "3·a·b·(2·a - 3·b)"),
    ("factoriza x^2/4 - y^2", "1/4·(x - 2·y)·(x + 2·y)"), ("factoriza x²+y²", "x² + y²"), ("ab(a+b)", "a·b·(a + b)"), ("xy^2 cuando x=1 y=3", "9"), ("f = ma despeja a", "a = f/m"),
    ("derivada de secx", "tan(x)/cos(x)"), ("integral de sec²x", "tan(x)"), ("integral de 1/(ax+b)", "ln|a·x + b|/a"), ("integral de (ax+b)^5", "(x·a + b)⁶/(6·a)"), ("derivada de mv²/2", "m·v"),
])
def test_phrases(frase, sale):
    _g, r = _pregunta(frase)
    assert r.seal["id"] == "ok"
    assert r.rows[0]["text"] == sale


def test_two_cubics_through_the_app():
    r = solve("factorizar", {"expr": "(3)*x^0 + (3)*x^1 + (-1)*x^2 + (3)*x^3 + (1)*x^4 + (-1)*x^5 + (1)*x^6", "var": "x"})
    assert set(r.rows[0]["text"].split(")·(")) == {"(x³ - x² + 3", "x³ + x + 1)"} or set(r.rows[0]["text"].split(")·(")) == {"(x³ + x + 1", "x³ - x² + 3)"}


LETRAS = {"a": 1.7, "b": 0.6, "k": 1.3, "n": 2.3, "ω": 0.9}


@pytest.mark.parametrize("f", [
    "x^n", "(a*x+b)^n", "x^n*ln(x)", "1/(x^2+a^2)", "1/(x^2+k)", "1/(b^2*x^2+a^2)", "5/(x^2-a^2)", "1/(a^2-x^2)", "-1/(-x^2-a^2)", "1/(2*x^2+k)", "1/sqrt(a^2-x^2)", "3/sqrt(9-k^2*x^2)", "1/sqrt(x^2+a^2)",
    "1/sqrt(b^2*x^2+k)", "sqrt(a^2-x^2)", "sqrt(x^2+a^2)", "sqrt(k-x^2)", "b*sqrt(x^2+k)", "exp(a*x)*cos(b*x)", "e^(-a*x)*sin(ω*x)", "k*exp(2*x)*sin(b*x)", "1/(x^2+a^2+b^2)", "sqrt(x^2-b^2)", "1/sqrt(x^2-b^2)",
])
def test_primitives_with_letters_against_simpson(f):
    r = solve("primitiva", {"expr": f, "var": "x"})
    assert r.seal["id"] == "ok"
    g = mvexpr_parser.parse(f)
    F = C.calcular(C.Peticion("primitiva", {"expr": f, "var": "x"})).exacto_expr
    a, b, n = 0.8, 1.1, 200
    valor = lambda e, x: mvexpr_evaluacion_especiales.valor_real(e, LETRAS | {"x": x})  # noqa: E731
    h = (b - a) / n
    simpson = h / 3 * sum((1 if i in (0, n) else 4 if i % 2 else 2) * valor(g, a + i * h) for i in range(n + 1))
    assert math.isclose(valor(F, b) - valor(F, a), simpson, rel_tol=1e-9, abs_tol=1e-10)


@pytest.mark.parametrize(("f", "dice"), [("1/(a*x+b)", "Si a ≠ 0"), ("1/sqrt(a^2-x^2)", "Si a > 0"), ("1/(x^2+k)", "Si k > 0"), ("x^n", "Si n + 1 ≠ 0")])
def test_the_condition_is_written(f, dice):
    assert any(n.startswith(dice) for n in solve("primitiva", {"expr": f, "var": "x"}).notes)


@pytest.mark.parametrize(("frase", "var"), [("integral de ax+b", "x"), ("integral de at²+bt", "t"), ("derivada de kq/r", "r"), ("integral de cos(ωt+φ)", "t"), ("derivada de abx", "x")])
def test_the_variable_is_not_one_of_the_data(frase, var):
    assert detect(frase)[0].entry["var"] == var
