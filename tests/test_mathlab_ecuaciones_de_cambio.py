# SPDX-License-Identifier: MIT
"""Problemas que salen de una ecuación diferencial: enfriamiento, poblaciones, sistemas con cada incógnita por su nombre, ecuaciones exactas y el teorema de Green."""

from __future__ import annotations

import itertools
import math
import random
import re

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import enfriamiento_de_newton, solucion_general_de_un_sistema
from academic_core.domain.circuits.mathlab.edo_sistemas import sistema
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def _at(text: str, t: float, c: list[float], names: list[str]) -> float:
    """Lo escrito en pantalla, leído por Python."""
    out = text
    for k, v in enumerate(c):
        out = out.replace(f"C{'₁₂₃'[k]}", f"({v!r})").replace(f"{names[k]}(0)", f"({v!r})")
    out = re.sub(r"√(\d+)", r"sqrt(\1)", out).replace("senh(", "sinh(").replace("sen(", "sin(").replace("e^(", "exp(").replace("e^t", "exp(t)").replace("·", "*").replace("²", "**2").replace("^", "**")
    return eval(out, {"__builtins__": {}, "exp": math.exp, "sin": math.sin, "cos": math.cos, "sqrt": math.sqrt, "sinh": math.sinh, "cosh": math.cosh}, {"t": t})  # noqa: S307


def test_the_written_solution_satisfies_every_small_system():
    rng = random.Random(2)
    systems = [[list(m[:2]), list(m[2:])] for m in itertools.product((-2, -1, 0, 1, 3), repeat=4)]
    systems = rng.sample(systems, 90) + [[[2, 1, 0], [1, 2, 0], [0, 0, 3]], [[0, 0, 0], [0, 0, 0], [0, 0, 0]]]
    for A in systems:
        n = len(A)
        names = ["x", "y", "z"][:n]
        rows = solucion_general_de_un_sistema.escribe(A, sistema(A).exponencial, names, "t", Trace())
        assert list(rows) == [f"{v}(t)" for v in names]
        points = []
        for c in ([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.7, -1.3, 0.4]):
            f = lambda t, c=c[:n]: [_at(rows[f"{v}(t)"], t, c, names) for v in names]  # noqa: E731, B023
            for t in (0.0, 0.6):
                h = 1e-5
                slope, now = [(a - b) / (2 * h) for a, b in zip(f(t + h), f(t - h))], f(t)
                for i in range(n):
                    assert abs(slope[i] - sum(A[i][j] * now[j] for j in range(n))) < 1e-5 * (1 + max(map(abs, now))) * 10, (A, rows)
            points.append(f(0.0))
        # y es la general: las constantes recorren todos los valores iniciales
        assert n == 3 or abs(points[0][0] * points[1][1] - points[0][1] * points[1][0]) > 1e-9, (A, rows)


@pytest.mark.parametrize("text, answer", {
    "ley de enfriamiento de Newton: 90 grados, ambiente 20, a los 10 minutos 60; ¿temperatura a los 20 minutos?": "300/7 ≈ 42,857143",
    "Una taza de café a 90 ºC se enfría en una habitación a 20 ºC. A los 10 minutos está a 60 ºC. ¿Cuánto tardará en llegar a 30 ºC?": "10·ln(1/7)/ln(4/7) ≈ 34,772253",
    "Una población de 5000 habitantes crece un 2% anual. ¿Cuántos habrá dentro de 10 años?": "≈ 6094,9721",
    "población que crece un 3% anual: ¿cuánto tarda en duplicarse?": "ln(2)/ln(1,03) ≈ 23,449772",
    "Un coche de 20000 euros pierde un 15% de su valor cada año. ¿Cuánto valdrá dentro de 3 años?": "12282,5",
    "teorema de Green con P=-y, Q=x en el círculo unidad": "2*pi ≈ 6,28318530718",
    "ecuación diferencial exacta (2xy+3)dx + (x^2-1)dy = 0": "y = (C - 3*x)/(x^2 - 1)",
    "factor integrante de y dx - x dy = 0": "y = C*x",
    "multiplicadores de Lagrange: máximo de xy con x+y=10": "(5, 5): f = 25, máximo relativo",
    "sistema x' = x + 2y, y' = 2x + y": "C₁·e^(3·t) + C₂·e^(-t)",
    "sistema x' = -y, y' = x": "x(0)·cos(t) - y(0)·sen(t)",
    "lim (1+1/n)^n": "e",
    "logaritmo de -1 complejo": "π·i ≈ 0 + 3,141592654·i",
}.items())
def test_the_problem_as_written(text, answer):
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert r.rows[0]["text"] == answer and r.seal["id"] == "ok"


def test_cooling_only_when_it_makes_sense():
    warm = enfriamiento_de_newton.calcula(5, 25, Trace(), 10, 15, tiempo=20)          # una botella fría que se calienta
    assert warm["Temperatura"] == "20"
    assert enfriamiento_de_newton.calcula(100, 20, Trace(), k="0.1", final=60)["Tiempo"].startswith("ln(2)/0,1 ≈ 6,931")
    for bad in ({"momento": 10, "temperatura": 95, "tiempo": 5}, {"momento": 10, "temperatura": 60, "final": 20}, {"momento": 10, "temperatura": 60, "final": 10}, {"tiempo": 5}):
        with pytest.raises(AcademicCoreError):
            enfriamiento_de_newton.calcula(90, 20, Trace(), **bad)


def test_an_unknown_complex_operation_is_refused():
    r = None
    with pytest.raises(Exception, match="cálculo desconocido|BAD_INPUT"):
        r = solve("complejo", {"calculo": "logaritmo", "z": "-1"})
    assert r is None


@pytest.mark.parametrize("A", [[[1, 2], [2, 1]], [[0, -1], [1, 0]], [[1, 1], [0, 1]], [[-1, -5], [5, -1]], [[0, 0], [0, 0]], [[40, 0], [0, -30]]])
def test_the_phase_portrait_stays_near_the_origin_and_follows_the_field(A):
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
    from academic_core.domain.circuits.mathlab.retrato_de_fases import LADO, curvas

    phi = [[Q.a_expr(c, "t") for c in row] for row in sistema(A).exponencial]
    lines = curvas(lambda t: [[float(E.valor_real(c, {"t": t})) for c in row] for row in phi], max(abs(v) for row in A for v in row))
    assert len(lines) == 8
    for line in lines:
        assert all(abs(x) <= LADO + 1e-9 and abs(y) <= LADO + 1e-9 for x, y in line)
        for (x, y), (u, v) in zip(line, line[1:]):          # cada trocito va en la dirección de A·x
            mx, my = (x + u) / 2, (y + v) / 2
            fx, fy = A[0][0] * mx + A[0][1] * my, A[1][0] * mx + A[1][1] * my
            step, field = math.hypot(u - x, v - y), math.hypot(fx, fy)
            if step > 1e-6:
                assert ((u - x) * fx + (v - y) * fy) / (step * field) > 0.999
