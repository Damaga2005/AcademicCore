# SPDX-License-Identifier: MIT
"""Polinomios con π, e, raíces y logaritmos en los coeficientes: raíces plantadas, y contra las de numpy."""

from __future__ import annotations

import random

import numpy as np
import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import ecuacion_coeficientes as K
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab.trace import Trace

NUMBERS = ["pi", "e", "sqrt(2)", "ln(3)", "2*pi", "(1+sqrt(3))", "(pi-e)", "exp(1/2)", "cbrt(5)", "3", "1", "1/2"]


def _value(text: str) -> float:
    return mvexpr_evaluacion_especiales.valor_real(mx.parse(text), {})


@pytest.mark.parametrize("text,rows", [
    ("x^2 = 100*pi*x", ["x = 0", "x = 100*pi"]),                # daba solo x = 0: la otra cae fuera de −50 a 50
    ("x^2 - 2*pi*x + 1 = 0", ["x = pi - sqrt(pi^2 - 1)", "x = pi + sqrt(pi^2 - 1)"]),
    ("x^2 - 2*sqrt(2)*x + 1 = 0", ["x = sqrt(2) - 1", "x = sqrt(2) + 1"]),
    ("x^2 - (1+sqrt(2))*x + sqrt(2) = 0", ["x = 1", "x = sqrt(2)"]),
    ("x^2 - 2*pi*x + pi^2 = 0", ["x = pi"]),
    ("x^4 - 5*pi*x^2 + 4*pi^2 = 0", ["x = -2*sqrt(pi)", "x = -sqrt(pi)", "x = sqrt(pi)", "x = 2*sqrt(pi)"]),
    ("(x^2 - pi^2)/(x - pi) = 0", ["x = -pi"]),
    ("x/pi = 2", ["x = 2*pi"]),
    ("x^2 + pi*x + 10 = 0", ["sin solución"]),
    ("x^4 + e = 0", ["sin solución"]),
])
def test_exact(text, rows):
    s = math_solver.solve("resolver", {"ecuacion": text})
    assert [r["text"] for r in s.rows] == rows and s.seal["id"] == "ok" and not s.notes
    assert s.steps[0]["rule"].startswith("ecuacion.coeficientes.")


@pytest.mark.parametrize("text", ["x^2 - 2 = 0", "x^3 + x + 1 = 0", "x^5 + pi*x + 1 = 0", "sin(x) = pi", "ln(x) = pi*x", "x^2 + sin(1)*x = 0", "1/(1/(x-pi)) = 0"])
def test_not_from_here(text):
    a, b = text.split("=")
    assert K.resolver(mx.Sub(mx.parse(a), mx.parse(b)), "x", Trace()) is None


def test_planted_roots():
    r = random.Random(7)
    for _ in range(60):
        p, q, k = r.choice(NUMBERS), r.choice(NUMBERS), r.choice(NUMBERS)
        shape = r.choice(["{k}*(x^2 - ({p}+{q})*x + {p}*{q})", "x^2*({p}*x - {q})", "(x-{p})*(x+{q})", "(x-{p})/(x-{q})", "{k}*x - {p}*{q}", "{p}/x - {q}"])
        f = mx.parse(shape.format(p=p, q=q, k=k))
        got = K.resolver(f, "x", Trace())
        if got is None:                                         # con números racionales no es de aquí
            assert {p, q, k} & {"3", "1", "1/2"}, shape
            continue
        a, b, c = map(_value, (p, q, k))
        want = {"{k}*(x": {a, b}, "x^2*({": {0.0, b / a}, "(x-{p}": {a, -b} if "+{q}" in shape else {a} - {b}, "{k}*x ": {a * b / c}, "{p}/x ": {a / b}}[shape[:6]]
        assert len(got.soluciones) == len(want), (shape, p, q, k)
        assert all(abs(s.valor - w) < 1e-9 for s, w in zip(got.soluciones, sorted(want), strict=True)), (shape, p, q, k)


def test_against_numpy():
    r = random.Random(8)
    seen = none = 0
    for _ in range(150):
        cs = [r.choice(NUMBERS) for _ in range(3)]
        signs = [r.choice([1, -1]) for _ in range(3)]
        m = r.choice([1, 1, 2, 3])
        text = " + ".join(f"({s})*{c}*x^{m * n}" if n else f"({s})*{c}" for s, c, n in zip(signs, cs, (2, 1, 0), strict=True))
        got = K.resolver(mx.parse(text), "x", Trace())
        if got is None:
            assert all(c in ("3", "1", "1/2") for c in cs), text
            continue
        ts = np.roots([s * _value(c) for s, c in zip(signs, cs, strict=True)])
        if abs(ts[0] - ts[1]) < 1e-6:
            continue
        want = sorted(x for t in ts if abs(t.imag) < 1e-12 for x in ([np.cbrt(t.real)] if m == 3 else [t.real] if m == 1 else [-t.real ** 0.5, t.real ** 0.5] if t.real > 0 else []))
        assert np.allclose([s.valor for s in got.soluciones], want, atol=1e-9) and len(want) == len(got.soluciones), text
        assert all(abs(mvexpr_evaluacion_especiales.valor_real(s.exacta, {}) - s.valor) < 1e-9 for s in got.soluciones)
        seen, none = seen + 1, none + (not want)
    assert seen > 100 and none > 10
