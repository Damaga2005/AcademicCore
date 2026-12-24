# SPDX-License-Identifier: MIT
"""Integrales definidas y hasta el infinito con letras, contra ``math`` y contra una cuadratura escrita aquí.

La cuadratura (punto medio con un cambio de variable) no comparte nada con el motor: ni la primitiva, ni su Simpson, ni su lector.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import impropia_con_letras as I
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser
from academic_core.errors import AcademicCoreError

inf = math.inf


def _area(f, a, b, n=200_000):
    """Punto medio; el infinito se trae a 1 con x = a + t/(1 − t)."""
    if a == -inf:
        return _area(lambda x: f(-x), -b if b != inf else 0.0, inf, n) + (_area(f, 0.0, inf, n) if b == inf else 0.0)
    if b == inf:
        return sum(f(a + t / (1 - t)) / (1 - t) ** 2 for t in ((k + 0.5) / n for k in range(n))) / n
    return sum(f(a + (b - a) * (k + 0.5) / n) for k in range(n)) * (b - a) / n


A, B, W, N = 1.3, 0.8, 1.1, 1.7
CASOS = [
    ("integral de 0 a T de sen²(ωt)", {"T": A, "ω": W}, lambda t: math.sin(W * t) ** 2, 0.0, A), ("integral de 0 a 1 de x^n", {"n": N}, lambda x: x ** N, 0.0, 1.0),
    ("integral de 0 a a de √(a²-x²)", {"a": A}, lambda x: math.sqrt(A * A - x * x), 0.0, A), ("integral de 0 a a de 1/(x²+a²)", {"a": A}, lambda x: 1 / (x * x + A * A), 0.0, A),
    ("integral de 0 a L de sen(πx/L)", {"L": A}, lambda x: math.sin(math.pi * x / A), 0.0, A), ("integral de 0 a L de sen²(πx/L)", {"L": A}, lambda x: math.sin(math.pi * x / A) ** 2, 0.0, A),
    ("integral de 0 a infinito de e^(-ax)", {"a": A}, lambda x: math.exp(-A * x), 0.0, inf), ("integral de 0 a infinito de x²·e^(-ax)", {"a": A}, lambda x: x * x * math.exp(-A * x), 0.0, inf),
    ("integral de 0 a infinito de e^(-ax)·cos(bx)", {"a": A, "b": B}, lambda x: math.exp(-A * x) * math.cos(B * x), 0.0, inf),
    ("integral de 0 a infinito de e^(-ax)·sen(bx)", {"a": A, "b": B}, lambda x: math.exp(-A * x) * math.sin(B * x), 0.0, inf),
    ("integral de -infinito a infinito de 1/(x²+a²)", {"a": A}, lambda x: 1 / (x * x + A * A), -inf, inf), ("integral de -infinito a infinito de e^(-ax²)", {"a": A}, lambda x: math.exp(-A * x * x), -inf, inf),
    ("integral de a a infinito de 1/x²", {"a": A}, lambda x: 1 / x ** 2, A, inf), ("integral de 0 a infinito de x·e^(-ax²)", {"a": A}, lambda x: x * math.exp(-A * x * x), 0.0, inf),
]


@pytest.mark.parametrize(("frase", "letras", "f", "a", "b"), CASOS)
def test_against_the_measured_area(frase, letras, f, a, b):
    g = detect(frase)[0]
    r = C.calcular(C.Peticion(g.op, g.entry))
    assert r.sello.verdict == "verificado"
    v = mvexpr_evaluacion_especiales.valor_real(r.exacto_expr, letras)
    assert v == pytest.approx(_area(f, a, b), rel=2e-5)


@pytest.mark.parametrize(("frase", "sale"), [
    ("integral de 0 a infinito de e^(-ax)", "1/a"), ("integral de 0 a infinito de λ·e^(-λx)", "1"), ("integral de e^(-x²/(2σ²))/(σ√(2π)) de -infinito a infinito", "1"), ("integral de 0 a L de sen²(πx/L)", "L/2"),
    ("integral de 0 a 1 de x^n", "1/(n + 1)"), ("integral de -infinito a infinito de 1/(x²+a²)", "π/a"), ("integral de 0 a infinito de x·e^(-ax²)", "1/(2·a)"),
])
def test_as_in_the_books(frase, sale):
    g = detect(frase)[0]
    assert solve(g.op, g.entry).rows[0]["text"] == sale


@pytest.mark.parametrize("frase", ["integral de 0 a infinito de e^(ax)", "integral de 0 a infinito de cos(ax)"])
def test_what_does_not_settle_is_refused(frase):
    g = detect(frase)[0]
    with pytest.raises(AcademicCoreError):
        solve(g.op, g.entry)


@pytest.mark.parametrize(("f", "a", "b", "v"), [("sqrt(1-x^2)", -1, 1, math.pi / 2), ("x^(7/10)", 0, 1, 1 / 1.7), ("1/sqrt(x)", 0, 4, 4.0)])
def test_the_quadrature_of_the_engine(f, a, b, v):
    assert I.area_entre(mvexpr_parser.parse(f), "x", a, b, {}) == pytest.approx(v, rel=1e-8)
