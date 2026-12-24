# SPDX-License-Identifier: MIT
"""Cómo se escriben las transformadas de Laplace y Z: orden, coeficientes enteros, potencias y parámetros."""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import cociente_ordenado as CO
from academic_core.domain.circuits.mathlab import laplace_directa
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import transformada_z as TZ


@pytest.mark.parametrize("f,F", [
    ("sin(3*t)", "3/(s^2 + 9)"), ("t^2*e^(-t)", "2/(s + 1)^3"), ("sinh(2t)", "2/(s^2 - 4)"), ("t/2", "1/(2*s^2)"), ("t*sin(3t)", "6*s/(s^2 + 9)^2"),
    ("(sin(t))^2", "2/(s*(s^2 + 4))"), ("cos(t)+t", "s/(s^2 + 1) + 1/s^2"), ("t*u(t-1)", "exp(-s)/s^2 + exp(-s)/s"), ("u(t)-u(t-2)", "1/s - exp(-2*s)/s"),
    ("sin(a*t)", "a/(s^2 + a^2)"), ("t*sin(a*t)", "2*a*s/(s^2 + a^2)^2"), ("t*e^(-a*t)", "1/(s + a)^2"), ("1-e^(-a*t)", "1/s - 1/(s + a)"),
])
def test_laplace_as_in_a_book(f, F):
    assert mx.text(laplace_directa.transformada(f).expr()) == F


@pytest.mark.parametrize("x,X,where", [
    ("n*(1/3)^n", "3*z/(3*z - 1)^2", "|z| > 1/3"), ("sin(pi*n/3)", "sqrt(3)*z/(2*(z^2 - z + 1))", "|z| > 1"), ("a^n", "z/(z - a)", "|z| > |a|"), ("n*a^n", "a*z/(z - a)^2", "|z| > |a|"),
    ("a^(2n)", "z/(z - a^2)", "|z| > |a^2|"), ("2^n+3^n", "(2*z^2 - 5*z)/((z - 2)*(z - 3))", "|z| > 3"), ("n+a^n", "(z^3 - z^2 + (1 - a)*z)/((z - 1)^2*(z - a))", "|z| > máx(1, |a|)"), ("cos(b*n)", "(z^2 - cos(b)*z)/(z^2 - 2*cos(b)*z + 1)", "|z| > 1"), ("1+a^n", "(2*z^2 - (a + 1)*z)/((z - 1)*(z - a))", "|z| > máx(1, |a|)"),
])
def test_z_with_and_without_parameters(x, X, where):
    r = TZ.transformada(x)
    assert mx.text(r.expr()) == X and r.radio_txt == where
    assert "zqrt" not in r.texto()                          # «sqrt» llegó a salir así


@pytest.mark.parametrize("D,shown", [
    ((6, -5, 1), "(s - 2)*(s - 3)"), ((2, 3, 1), "(s + 1)*(s + 2)"), ((12, -10, 2), "2*(s - 2)*(s - 3)"), ((-4, 0, 1), "s^2 - 4"), ((5, 2, 1), "s^2 + 2*s + 5"), ((-8, 0, 0, 1), "(s - 2)*(s^2 + 2*s + 4)"),
    ((-1, 1, -2, 2, -1, 1), "(s - 1)*(s^2 + 1)^2"), ((0, 0, 2, 3, 1), "s^2*(s + 1)*(s + 2)"), ((-2, 0, 1), "s^2 - 2"), ((-1, 1, 1), "s^2 + s - 1"), ((-1, 0, 4), "4*s^2 - 1"), ((-2, 5, -4, 1), "(s - 1)^2*(s - 2)"), ((5,), "5"),
])
def test_a_denominator_in_factors(D, shown):
    assert mx.text(CO.denominador([Fraction(c) for c in D], "s")) == shown


def test_every_rational_root_comes_out():
    """Se multiplican factores conocidos y tienen que volver; lo que queda, sin raíces enteras a mano."""
    rng = random.Random(3)
    for _ in range(300):
        want: dict = {}
        D = [1]
        for _k in range(rng.randint(1, 4)):
            r = Fraction(rng.randint(-7, 7) or 1, rng.randint(1, 4))
            want[r] = want.get(r, 0) + 1
            D = [(D[i - 1] * r.denominator if i else 0) - (D[i] * r.numerator if i < len(D) else 0) for i in range(len(D) + 1)]
        tail = rng.choice([[1], [1, 0, 1], [5, 2, 1], [-3, 0, 1]])
        D = [sum(D[i] * tail[k - i] for i in range(len(D)) if 0 <= k - i < len(tail)) for k in range(len(D) + len(tail) - 1)]
        if len(D) > 2:
            roots, left = CO._reparte(D)
            assert dict(roots) == want and left == tail


def test_numbers_too_big_are_left_alone():
    D = [Fraction(c) for c in ((10**9 + 7) * (10**9 + 9), -(2 * 10**9 + 16), 1)]
    assert mx.text(CO.denominador(D, "s")).startswith("s^2 - ")


def test_the_text_is_not_ambiguous():
    assert laplace_directa.transformada("t/2").texto().startswith("F(s) = 1/(2·s^2);")
    assert laplace_directa.transformada("u(t)-u(t-2)").texto().startswith("F(s) = 1/s - e^(−2s)·1/s;")
    assert laplace_directa.transformada("1-e^(-a*t)").abscisa_txt == "Re s > máx(0, Re(-a))"


def test_the_shape_changes_and_the_value_does_not():
    """N/D al azar, a veces con potencias, evaluado aparte con fracciones."""
    rng = random.Random(8)

    def at(p, s):
        return sum((c * s ** k for k, c in enumerate(p)), Fraction(0))
    seen = 0
    for _ in range(120):
        N = [Fraction(rng.randint(-6, 6), rng.randint(1, 4)) for _ in range(rng.randint(1, 4))]
        base = [Fraction(rng.randint(-5, 5), rng.randint(1, 3)) for _ in range(rng.randint(1, 2))] + [Fraction(rng.choice([-2, 1, 3]), rng.randint(1, 3))]
        D = [Fraction(1)]
        for _k in range(rng.randint(1, 3)):
            D = [sum((D[i] * base[k - i] for i in range(len(D)) if 0 <= k - i < len(base)), Fraction(0)) for k in range(len(D) + len(base) - 1)]
        D = [Fraction(0)] * rng.randint(0, 2) + D
        shown = CO.cociente([mx.Num(c) if c >= 0 else mx.Neg(mx.Num(-c)) for c in N], D)
        assert mx.text(mx.parse(mx.text(shown))) == mx.text(shown)
        for s in (Fraction(7, 3), Fraction(-11, 5)):
            if at(D, s):
                seen += 1
                assert float(mx.valor_real(shown, {"s": s})) == pytest.approx(float(at(N, s) / at(D, s)), rel=1e-11, abs=1e-11), (N, D, mx.text(shown))
    assert seen > 200


def test_the_result_says_where_it_converges():
    rows = math_solver.solve("laplace", "t^2*e^(-t)").rows
    assert [r["text"] for r in rows] == ["2/(s + 1)³", "Re s > -1"] and rows[1]["label"] == "Región de convergencia"


@pytest.mark.parametrize("pide,sale", [({"f": "sin(x)", "a": 2, "b": 2, "c": 1}, "2*sin(2*(x - 1))"), ({"f": "x^2", "a": -2, "c": 3, "d": 1}, "-2*(x - 3)^2 + 1"),
                                       ({"f": "x^2-4*x", "c": -2}, "x^2 - 4"), ({"f": "exp(x)", "b": -1}, "exp(-x)")])
def test_la_grafica_trasladada_ensena_cada_cambio(pide, sale):
    from academic_core.domain.circuits.mathlab import elemental
    assert elemental.transformacion_grafica(**pide)["g"] == sale


def test_una_constante_se_escribe_sola():
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    for texto in ("2", "z + 2", "z^2 + 3"):
        assert mx.text(P.to_expr(P.as_poly(mx.parse(texto)))) == texto
