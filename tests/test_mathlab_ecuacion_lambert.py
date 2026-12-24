"""La incógnita mezclada con su exponencial o su logaritmo: exactas con la W de Lambert, y todas."""

from __future__ import annotations

import random

import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import ecuacion_lambert, mvexpr_evaluacion_especiales, mvexpr_parser
from academic_core.domain.circuits.mathlab.trace import Trace


@pytest.mark.parametrize("equation, expected", [
    ("e^x=2*x", []), ("e^x=e*x", [1]), ("ln(x)=x/e", [2.718281828459045]), ("e^x=x+1", [0]),          # ninguna; tangentes: una
    ("e^x+x=3", [0.792059968431]), ("2^x=x^2", [-0.766664695962, 2, 4]), ("2^x=x+5", [-4.96805022062, 3]),
    ("ln(x)=x-2", [0.158594339563, 3.14619322062]), ("x*ln(x)=3", [2.85739078351]), ("ln(x)/x=1/5", [1.2958555091, 12.7132067889]),
    ("x^2*e^(-x)=1/2", [-0.539835276, 1.487962065, 2.617866613]), ("x^3*e^x=x", [0, 0.703467422]), ("x+log10(x)=3", [2.58717430987]),
])
def test_all_of_them_and_proved(equation, expected):
    s = math_solver.solve("resolver", {"ecuacion": equation})
    left, right = equation.split("=")
    r = ecuacion_lambert.resolver(mvexpr_parser.parse(f"{left}-({right})"), "x", Trace())
    assert [v.valor for v in r.soluciones] == pytest.approx(expected, abs=1e-8)
    assert len(s.rows) == max(1, len(expected)) and s.seal["id"] == "ok"


def test_the_steps():
    s = math_solver.solve("resolver", {"ecuacion": "e^x+x=3"})
    assert [step["title"] for step in s.steps][:3] == ["Se lleva a y·e^y = z", "Cuántas hay", "Se deshace el cambio"]
    assert s.rows[0]["text"] == "x = -W(exp(3)) + 3 ≈ 0,792059968431"                    # la W no está en la calculadora: hace falta el decimal


def test_both_branches_are_written():
    s = math_solver.solve("resolver", {"ecuacion": "x=3*ln(x)"})
    assert all(r["tex"].startswith("x = ") for r in s.rows) and "W}_{-1}" in s.rows[1]["tex"]


@pytest.mark.parametrize("equation", ["e^x+x^2-3", "sin(x)+x-1", "ln(x+1)-x+1/2", "e^x+e^(2*x)+x", "x^2+x-1"])
def test_not_of_these(equation):
    assert ecuacion_lambert.resolver(mvexpr_parser.parse(equation), "x", Trace()) is None


def test_at_random():
    """Todos los cambios de signo de una malla están en la lista, y todo lo de la lista anula la ecuación."""
    rng = random.Random(23)
    numbers = ["1", "2", "-3", "1/2", "-1/4", "5", "pi", "-sqrt(2)"]
    forms = ["({a})*exp(({b})*x)+({c})*x+({d})", "({a})*ln(x)+({c})*x+({d})", "x*exp(({b})*x)-({a})", "x^2*exp(({b})*x)-({a})", "x^3*exp(({b})*x)-({a})",
             "({a})*x*ln(x)+({c})*x+({d})", "2^x-({a})*x^2", "3^x-({a})*x-({d})", "ln(x)-({a})*x", "x^2*ln(x)-({a})"]
    solved = 0
    for k in range(120):
        text = forms[k % len(forms)].format(**{n: rng.choice(numbers) for n in "abcd"})
        f = mvexpr_parser.parse(text)
        r = ecuacion_lambert.resolver(f, "x", Trace())
        if r is None:
            continue
        solved += 1
        values = [mvexpr_evaluacion_especiales.valor_real(f, {"x": i / 50 + 0.0031}) for i in range(-1500, 1500)]
        for i, (u, v) in enumerate(zip(values, values[1:], strict=False), -1500):
            if u is not None and v is not None and u * v < 0:
                assert any(i / 50 <= s.valor <= i / 50 + 0.0262 for s in r.soluciones), (text, i / 50)
        for s in r.soluciones:
            near = [mvexpr_evaluacion_especiales.valor_real(f, {"x": s.valor + d * max(1e-3, abs(s.valor))}) for d in (-1e-5, 0, 1e-5)]
            assert abs(near[1]) <= 1e-9 or abs(near[1]) < 1e-3 * max(abs(y) for y in near if y is not None), (text, s)
    assert solved >= 110
