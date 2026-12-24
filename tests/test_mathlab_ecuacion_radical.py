"""Ecuaciones con una raíz y π, e o radicales en los coeficientes. Antes se perdían esos números y se contestaba «sin solución»."""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import ecuacion_general, mvexpr_evaluacion_especiales, mvexpr_parser, sistemas
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.errors import UnsupportedError


@pytest.mark.parametrize("equation, expected", [
    ("sqrt(pi*x)=2", ["x = 4/pi"]), ("sqrt(x+pi)=x", ["x = sqrt(pi + 1/4) + 1/2"]), ("sqrt(-x+e)=2*x-2", ["x = 1/8*sqrt(16*e - 15) + 7/8"]),
    ("cbrt(x-pi)=2", ["x = pi + 8"]), ("sqrt(x^2-pi)=x-1", ["x = 1/2*pi + 1/2"]), ("x*sqrt(x+pi)=0", ["x = -pi", "x = 0"]),
    ("sqrt(x+pi)=-1", ["sin solución"]), ("sqrt(x^2+pi)=x", ["sin solución"]),
])
def test_exact(equation, expected):
    s = math_solver.solve("resolver", {"ecuacion": equation})
    assert [r["text"] for r in s.rows] == expected and s.seal["id"] == "ok"


def test_the_extra_one_is_told():
    """√(x + π) = x: al elevar aparece otra, 1/2 − √(π + 1/4), que es negativa."""
    s = math_solver.solve("resolver", {"ecuacion": "sqrt(x+pi)=x"})
    titles = [step["title"] for step in s.steps]
    assert titles[:2] == ["Se deja sola la raíz", "Se eleva al cuadrado"] and "Esta no vale" in titles


def test_a_letter_is_never_lost():
    with pytest.raises(UnsupportedError, match="pi"):
        sistemas._a_exp(P.as_poly(mvexpr_parser.parse("pi*x+1")), ["x"])


def test_at_random():
    """Se compara con los cambios de signo de la ecuación escrita, en una malla fina."""
    rng = random.Random(77)
    consts = ["pi", "e", "sqrt(2)", "ln(5)", "-pi", "1/3", "-2", "4"]
    seen = 0
    for _ in range(60):
        a, b, c, d = (rng.choice(consts) for _ in range(4))
        text = f"{rng.choice(['sqrt', 'sqrt', 'cbrt'])}(({a})*x+({b}))-(({c})*x+({d}))"
        f = mvexpr_parser.parse(text)
        r = ecuacion_general.resolver(f, "x")
        for s in r.soluciones:
            v = mvexpr_evaluacion_especiales.valor_real(f, {"x": s.valor})
            assert v is None or abs(v) < 1e-6, text
        xs = [k / 100 + 0.00317 for k in range(-4000, 4000)]
        vs = [mvexpr_evaluacion_especiales.valor_real(f, {"x": x}) for x in xs]
        for x, u, v in zip(xs, vs, vs[1:], strict=False):
            if u is not None and v is not None and u * v < 0:
                assert any(x - 1e-9 <= s.valor <= x + 0.01 + 1e-9 for s in r.soluciones), (text, x)
        seen += r.completo and all(s.exacta is not None for s in r.soluciones) and math.isfinite(sum(s.valor for s in r.soluciones))
    assert seen > 35
