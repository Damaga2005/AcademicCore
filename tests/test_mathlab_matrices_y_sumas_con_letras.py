# SPDX-License-Identifier: MIT
"""Matrices, sumas, polinomios, osciladores y valores medios con letras. Se comparan con NumPy, con sumar uno a uno, con integrar la ecuación paso a paso y con cuadraturas escritas aquí."""

from __future__ import annotations

import math
import random

import numpy as np
import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import matrices_con_letras as ML
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, oscilador_con_letras
from academic_core.domain.circuits.mathlab import suma_con_letras as SL
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_valor = mvexpr_evaluacion_especiales.valor_real
_ENV = {"a": 1.3, "b": -0.7, "c": 2.1, "d": 0.4}


def _di(frase: str):
    g = detect(frase)[0]
    return solve(g.op, g.entry)


def _con_i(e, env) -> complex:
    return complex(eval(mvexpr_presentacion.text(e).replace("^", "**").replace("sqrt", "_r").replace("i", "1j"), {"_r": lambda x: complex(x) ** 0.5, **env}))      # noqa: S307 - lo escribe esta prueba


def test_random_matrices_against_numpy():
    rnd = random.Random(8)
    hechas = 0
    for _ in range(60):
        n = rnd.choice([2, 2, 3])
        m = [[rnd.choice(["a", "b", "0", "1", "-2", "a+b", "c", "2*a"]) for _ in range(n)] for _ in range(n)]
        a = np.array([[eval(x, dict(_ENV)) for x in f] for f in m], dtype=float)      # noqa: S307
        e = ML.lee(m)
        cubo = np.array([[_valor(x, _ENV) for x in f] for f in ML.potencia(e, 3)], dtype=float)
        assert np.allclose(cubo, np.linalg.matrix_power(a, 3)), m
        try:
            vals, _c = ML.autovalores(e, Trace())
        except UnsupportedError:
            continue
        salen = sorted((_con_i(v, _ENV) for v, k in vals for _ in range(k)), key=lambda z: (round(z.real, 5), round(z.imag, 5)))
        deben = sorted(np.linalg.eigvals(a), key=lambda z: (round(z.real, 5), round(z.imag, 5)))
        assert np.allclose(salen, deben, atol=1e-5), (m, salen, deben)
        hechas += 1
    assert hechas > 25


@pytest.mark.parametrize(("frase", "sale"), [
    ("autovalores de [a b; b a]", "λ = a + b, a - b"), ("autovalores de [0 -w; w 0]", "λ = w·i, -w·i"), ("[a b; c d]·[x; y]", "[a·x + b·y; c·x + d·y]"), ("completa el cuadrado ax²+bx+c", "a·(x + b/(2·a))² + (4·a·c - b²)/(4·a)"),
    ("suma de r^k de 0 a n", "(r^(n + 1) - 1)/(r - 1)"), ("suma de a·r^n de 0 a infinito", "a/(1 - r)"), ("suma de a·k de 1 a 10", "55·a"), ("suma de x^n/n! de 0 a infinito", "exp(x)"), ("suma a/b + c/d", "(a·d + b·c)/(b·d)"),
    ("resuelve 1/f=1/a+1/b para b", "b = a·f/(a - f)"), ("sistema ax+by=e; cx+dy=f", "x = ((d·e - b·f)/(a·d - b·c), (a·f - c·e)/(a·d - b·c))"), ("valor eficaz de A·sen(ωt)", "A/√2"), ("valor eficaz de 5·sen(100πt)", "5/√2"),
    ("valor eficaz de 3 + 4·sen(t) entre 0 y 2π", "√17"), ("valor medio de A·sen(ωt) entre 0 y π/ω", "2·A/π"), ("valor medio de x² en [a, b]", "(a² + a·b + b²)/3"),
])
def test_as_in_class(frase, sale):
    r = _di(frase)
    assert (r.rows[0]["text"], r.seal["id"]) == (sale, "ok")


def test_a_matrix_without_enough_eigenvectors_says_so():
    assert _di("diagonaliza [a 1; 0 a]").rows[0]["text"] == "No es diagonalizable, le faltan autovectores"


@pytest.mark.parametrize(("termino", "desde"), [("r^k", 0), ("a*r^k", 2), ("k*r^k", 1), ("(a+b*k)*r^(2*k)", 0), ("a+b*k+c*k^2", 1), ("k^2/r^k", 1), ("r^(k-1)", 1)])
def test_sums_term_by_term(termino, desde):
    e = mvexpr_parser.parse(termino)
    s, _c = SL.suma(e, "k", desde, mvexpr_parser.parse("n"), Trace())
    f = termino.replace("^", "**")
    for r in (0.6, 1.8, -0.5):
        for n in (desde, desde + 1, desde + 7):
            env = {"r": r, "a": 1.7, "b": -0.4, "c": 0.9}
            debe = math.fsum(eval(f, {**env, "k": k}) for k in range(desde, n + 1))      # noqa: S307
            assert _valor(s, {**env, "n": float(n)}) == pytest.approx(debe, rel=1e-10, abs=1e-10), (termino, r, n)


def test_the_three_ways_of_an_oscillator():
    r = _di("mx''+bx'+kx=0")
    assert r.seal["id"] == "ok" and [f["label"] for f in r.rows] == ["Si 4·k·m - b² > 0", "Si 4·k·m - b² = 0", "Si b² - 4·k·m > 0"]


@pytest.mark.parametrize(("m", "b", "k", "f"), [(1.0, 0.5, 4.0, 0.0), (2.0, 1.0, 3.0, 1.5), (1.0, 5.0, 2.0, 0.7), (1.0, 4.0, 4.0, 1.0)])
def test_each_case_against_integrating_step_by_step(m, b, k, f):
    lee = mvexpr_parser.parse
    r = oscilador_con_letras.resuelve(lee("m"), lee("b"), lee("k"), lee("F"), "t", Trace())
    d = 4 * k * m - b * b
    y = r.casos[0 if d > 0 else 1 if d == 0 else 2][1]
    env = {"m": m, "b": b, "k": k, "F": f}
    s = lambda t, c1, c2: _valor(y, {**env, "t": t, "C1": c1, "C2": c2})  # noqa: E731
    h, x, v = 0.001, s(0.0, 0.8, -0.3), (s(1e-5, 0.8, -0.3) - s(-1e-5, 0.8, -0.3)) / 2e-5
    ac = lambda x, v: (f - b * v - k * x) / m  # noqa: E731
    for _ in range(2000):                                   # Runge-Kutta de orden 4 hasta t = 2
        k1, q1 = v, ac(x, v)
        k2, q2 = v + h / 2 * q1, ac(x + h / 2 * k1, v + h / 2 * q1)
        k3, q3 = v + h / 2 * q2, ac(x + h / 2 * k2, v + h / 2 * q2)
        k4, q4 = v + h * q3, ac(x + h * k3, v + h * q3)
        x, v = x + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4), v + h / 6 * (q1 + 2 * q2 + 2 * q3 + q4)
    assert x == pytest.approx(s(2.0, 0.8, -0.3), abs=1e-7)


@pytest.mark.parametrize(("p", "q"), [("x^3-y^3", "x-y"), ("a*x^2+b*x+c", "x-d"), ("x^4+a^2*x^2+a^4", "x^2+a*x+a^2"), ("x^2", "a*x+1")])
def test_division_with_letters(p, q):
    r = solve("polinomios", {"calculo": "dividir", "p": p, "q": q, "var": "x"})
    c, s = (mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(f["text"])) for f in r.rows)
    env = {"x": 1.7, "y": 0.6, "a": 1.1, "b": -0.8, "c": 2.4, "d": 0.3}
    v = lambda t: _valor(mvexpr_parser.parse(t), env)  # noqa: E731
    assert r.seal["id"] == "ok" and _valor(c, env) * v(q) + _valor(s, env) == pytest.approx(v(p))


def test_a_square_with_sines_is_opened_before_integrating():
    r = _di("integral de (3+4sen(t))²")
    assert r.rows[0]["text"] == "-24·cos(t) - 8·cos(t)·sen(t) + 17·t" and r.seal["id"] == "ok"
    assert _di("integral de (1+cos(x))² entre 0 y π").rows[0]["text"] == "3/2·π"
    assert _di("integral de (1+e^x)²").rows[0]["text"] == "2·exp(x) + 1/2·exp(x)² + x"
