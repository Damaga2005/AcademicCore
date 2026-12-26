# SPDX-License-Identifier: MIT
"""Matemáticas contra un segundo camino que no comparte código: sympy y mpmath.

Funciones sorteadas (con semilla fija) y familias de manual. No prueba que todo salga bien: prueba estas cuentas, y que ninguna sale mal en silencio.
"""

import random

import pytest

from academic_core.application import math_solver

sp = pytest.importorskip("sympy")
mp = pytest.importorskip("mpmath")
x = sp.symbols("x", real=True)


def _sympy(t: str):
    rules = (*sp.parsing.sympy_parser.standard_transformations, sp.parsing.sympy_parser.implicit_multiplication)
    names = {"ln": sp.log, "e": sp.E, "x": x, "arcsin": sp.asin, "abs": sp.Abs, "raiz": lambda a, n: sp.Pow(a, sp.Rational(1, n))}
    return sp.parse_expr(t.replace("^", "**"), local_dict=names, transformations=rules)


def _primitive(t: str):
    s = math_solver.solve("primitiva", {"expr": t, "var": "x"})
    return s, _sympy(s.send)


def _derives_back(F, f, points=(0.13, 0.37, 0.71, 1.23, 1.9, 2.71, -0.4, -1.3)) -> int:
    d, g, good = sp.lambdify(x, sp.diff(F, x), "mpmath"), sp.lambdify(x, f, "mpmath"), 0
    for p in points:
        try:
            u, v = mp.mpc(d(p)), mp.mpc(g(p))
        except (ZeroDivisionError, ValueError, TypeError):
            continue
        if abs(u.imag) > 1e-9 or abs(v.imag) > 1e-9 or not mp.isfinite(v):
            continue
        assert abs(u - v) < 1e-7 * max(1, abs(v)), (p, u, v)
        good += 1
    return good


@pytest.mark.parametrize("t", [
    "x^2*(sin(x)+atan(x))", "x*(e^x+atan(x))", "x*asin(x)+x*e^x", "ln(x)^2+x*atan(x)",                       # cada sumando, con su método
    "1/(sqrt(x)+x^(1/3))", "sqrt((1+x)/(3-x))", "sqrt((1-x)/(1+x))", "sqrt(x)/(1+x^(1/3))",                  # raíces de lo mismo
    "x*asin(x)", "x^2/sqrt(1-x^2)", "x^2/sqrt(4-x^2)", "sqrt(1-x^2)/x^2", "x*sqrt(2x-x^2)", "x*acos(x)"])
def test_primitives_that_used_to_be_refused_or_jumped(t):
    s, F = _primitive(t)
    assert _derives_back(F, _sympy(t)) >= 2
    assert s.seal["name"] == "Verificado"


@pytest.mark.parametrize("t", ["x*asin(x)", "x^2/sqrt(1-x^2)", "x^2/sqrt(4-x^2)", "x*acos(x)", "x*atan(x)", "x*sqrt(4-x^2)"])
def test_the_primitive_of_a_continuous_function_does_not_jump(t):
    """Antes: 1/4·arctan(√(1 − x²)/x), que pasa de −π/8 a π/8 en el 0 y daría mal cualquier área que lo cruce."""
    F = sp.lambdify(x, _primitive(t)[1], "mpmath")
    assert abs(F(mp.mpf("1e-7")) - F(mp.mpf("-1e-7"))) < 1e-5


@pytest.mark.parametrize("t", ["x*asin(2x)", "sqrt(4-9x^2)/x^2", "ln(x-20)", "1/sqrt(1-400x^2)"])
def test_a_function_that_lives_in_a_small_place_is_not_called_wrong(t):
    """Con el dominio en |x| < 1/2 caían pocos puntos de prueba dentro, y se decía «Discrepa» de una primitiva buena."""
    assert math_solver.solve("primitiva", {"expr": t, "var": "x"}).seal["name"] == "Verificado"


def _piece(r):
    a, b = r.randint(1, 4), r.randint(0, 5)
    return r.choice([x**a, sp.sin(a * x), sp.cos(a * x), sp.exp(-a * x), sp.log(x + b + 1), a * x + b, sp.sqrt(x + b + 1), 1 / (x + b + 1), 1 / (x**2 + a**2), sp.atan(x)])


def _written(e) -> str:
    return str(e).replace("**", "^").replace("log(", "ln(").replace("exp(", "e^(")


@pytest.mark.parametrize("seed", range(12))
def test_drawn_functions(seed):
    r = random.Random(seed)
    f = r.choice([lambda p, q: p * q, lambda p, q: p + q])(_piece(r), _piece(r))
    t = _written(f)
    d = math_solver.solve("derivar", {"expr": t, "var": "x"})
    assert _derives_back(f, _sympy(d.send), (0.37, 1.23, 2.71)) == 3
    area = math_solver.solve("integrar", {"expr": t, "var": "x", "a": "0", "b": "2"})
    want = float(mp.quad(sp.lambdify(x, f, "mpmath"), mp.linspace(0, 2, 9)))
    shown = (area.approx or area.rows[0]["text"]).replace("−", "-").replace(",", ".").split("±")[0].strip()
    got = float(sp.N(_sympy(area.send))) if area.send else float(shown) if "·10" not in shown else None
    assert got is None or got == pytest.approx(want, rel=1e-6, abs=1e-8)


@pytest.mark.parametrize("A", [[[2, -3, 4], [0, -3, -1], [-2, 2, 4]], [[2, 1, -1], [-1, -3, 2], [4, -2, 2]], [[30, 1, 0], [2, 7, 1], [0, 3, -9]], [[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1], [-1, -1, 0, 0]]])
def test_the_exponential_of_a_matrix_without_exact_eigenvalues(A):
    linalg = pytest.importorskip("scipy.linalg")
    s = math_solver.solve("lineal", {"calculo": "exponencial", "matriz": A, "t": "1"})
    got = [[float(c.replace("−", "-").replace(",", ".").replace("·10^", "e")) for c in f.split()] for f in s.rows[0]["text"].strip("[]").split(";")]
    want = linalg.expm([[float(v) for v in f] for f in A])
    top = abs(want).max()
    assert all(abs(g - w) < 1e-8 * top for f, h in zip(got, want, strict=True) for g, w in zip(f, h, strict=True))
    assert s.seal["name"] == "Solo numérico"
