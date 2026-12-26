# SPDX-License-Identifier: MIT
"""Taylor y la inversa de Laplace con letras. Los coeficientes se comparan con los de la tabla escritos aquí con ``math``; las inversas, con la tabla y con una cuadratura aparte."""

from __future__ import annotations

import math

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import laplace_inversa_con_letras as LL
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser
from academic_core.domain.circuits.mathlab import taylor_con_letras as TC
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_valor = mvexpr_evaluacion_especiales.valor_real


def _binomio(n: float, k: int) -> float:
    return math.prod(n - i for i in range(k)) / math.factorial(k)


@pytest.mark.parametrize(("f", "centro", "tabla"), [
    ("(1+x)^n", "0", lambda k, a: _binomio(a, k)), ("e^(n*x)", "0", lambda k, a: a**k / math.factorial(k)), ("1/(1-n*x)", "0", lambda k, a: a**k),
    ("ln(n+x)", "0", lambda k, a: math.log(a) if k == 0 else (-1) ** (k + 1) / (k * a**k)), ("sqrt(n+x)", "0", lambda k, a: _binomio(0.5, k) * a ** (0.5 - k)),
    ("sin(n*x)", "0", lambda k, a: a**k * math.sin(k * math.pi / 2) / math.factorial(k)), ("cos(x)", "n", lambda k, a: math.cos(a + k * math.pi / 2) / math.factorial(k)),
    ("n^x", "0", lambda k, a: math.log(a) ** k / math.factorial(k)), ("atan(x/n)", "0", lambda k, a: 0 if k % 2 == 0 else (-1) ** (k // 2) / (k * a**k)), ("cosh(n*x)", "0", lambda k, a: 0 if k % 2 else a**k / math.factorial(k)),
])
def test_coefficients_against_the_table(f, centro, tabla):
    _p, cs, _n = TC.polinomio(mvexpr_parser.parse(f), "x", mvexpr_parser.parse(centro), 6)
    assert len(cs) == 7
    for a in (0.6, 1.7, 2.3):
        for k, c in enumerate(cs):
            assert _valor(c, {"n": a}) == pytest.approx(tabla(k, a), rel=1e-11, abs=1e-13), (f, k)


def test_a_wrong_polynomial_is_caught():
    f, cero = mvexpr_parser.parse("(1+x)^n"), mvexpr_parser.parse("0")
    assert TC.comprueba(f, mvexpr_parser.parse("1+n*x+n*(n-1)/2*x^2"), "x", cero, 2)
    assert not TC.comprueba(f, mvexpr_parser.parse("1+n*x+n*(n+1)/2*x^2"), "x", cero, 2)


def test_no_polynomial_where_the_function_is_not_defined():
    g = detect("taylor de a/x en 0 orden 2")[0]
    with pytest.raises(UnsupportedError, match="denominador vale 0"):
        solve(g.op, g.entry)


@pytest.mark.parametrize(("frase", "sale"), [
    ("laplace inversa de 1/(s+a)", "e^(-a·t)"), ("laplace inversa de ω/(s²+ω²)", "sen(ω·t)"), ("laplace inversa de s/(s²+ω²)", "cos(ω·t)"), ("laplace inversa de 1/(s(s+a))", "1/a - 1/a·e^(-a·t)"), ("laplace inversa de 1/(s+a)²", "t·e^(-a·t)"),
    ("laplace inversa de V/(s(Ls+R))", "V/R - V/R·e^(-R/L·t)"), ("laplace inversa de (s+a)/((s+a)²+b²)", "e^(-a·t)·cos(b·t)"), ("laplace inversa de e^(-a*s)/s", "u(t - a)"),
    ("laplace inversa de ω²/(s²+2ζωs+ω²)", "ω/√(1 - ζ²)·e^(-ζ·ω·t)·sen(ω·√(1 - ζ²)·t)"),
])
def test_the_inverse_as_in_the_table(frase, sale):
    g = detect(frase)[0]
    r = solve(g.op, g.entry)
    assert (r.rows[0]["text"], r.seal["id"]) == (sale, "ok")


@pytest.mark.parametrize("F", ["1/((s+a)*(s+b)*(s+c))", "s/((s+a)*(s^2+b^2))", "1/(s^2*(s+a)^2)", "(s+c)/(s^2+2*a*s+a^2+b^2)", "1/(L*C*s^2+1)", "1/(s^3+a*s^2)", "(a*s+b)/(s^2-c^2)", "a/((s+1)^3*(s+b))", "1/((s+a)*(s^2+b*s+c))"])
def test_the_inverse_against_another_quadrature(F):
    e = mvexpr_parser.parse(F)
    f, condiciones = LL.inversa(e, "s", "t", Trace())
    env = {"a": 0.9, "b": 1.6, "c": 2.3, "L": 0.8, "C": 1.4}
    x5 = (0.0, 0.5384693101056831, 0.9061798459386640)
    w5 = (0.5688888888888889, 0.4786286704993665, 0.2369268850561891)
    for s in (5.0, 8.5):                                    # Gauss-Legendre de 5 puntos por trozos
        area, h = 0.0, 0.05
        for i in range(240):
            for x, w in zip(x5, w5):
                for signo in ((1,) if x == 0 else (1, -1)):
                    t = h * (i + 0.5 + signo * x / 2)
                    area += w * h / 2 * _valor(f, {**env, "t": t}) * math.exp(-s * t)
        assert area == pytest.approx(_valor(e, {**env, "s": s}), rel=1e-9), (F, condiciones)


@pytest.mark.parametrize("F", ["K/(s^3+s+1)", "1/(s^2+a^2)^3", "a*s/(s+1)", "a/(s^2-3)", "ln(s+a)"])
def test_what_is_not_done_says_so(F):
    with pytest.raises(UnsupportedError):
        solve("laplace", {"calculo": "inversa", "F": F})
