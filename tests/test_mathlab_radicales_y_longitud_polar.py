# SPDX-License-Identifier: MIT
"""√(A) = B con letras, contra una búsqueda que no eleva al cuadrado; y longitud de curvas en polares, contra una poligonal."""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real


def _raices(f):
    """Cambios de signo de f en [−30, 30], afinados por bisección; f da None donde la raíz no existe."""
    out, antes = [], None
    for i in range(-15000, 15001):
        z = i * 0.002 + 0.00037
        v = f(z)
        if v is not None and antes is not None and v * antes[1] < 0:
            a, b, fa = antes[0], z, antes[1]
            for _ in range(60):
                m = (a + b) / 2
                w = f(m)
                a, b = (m, b) if (w > 0) == (fa > 0) else (a, m)
            out.append(a)
        antes = None if v is None else (z, v)
    return out


def _raiz(u):
    return math.sqrt(u) if u >= 0 else None


@pytest.mark.parametrize(("ecuacion", "f"), [
    ("√(x+a) = x", lambda x, a: None if x + a < 0 else _raiz(x + a) - x),
    ("√(x+1) = x + a", lambda x, a: None if x + 1 < 0 else _raiz(x + 1) - x - a),
    ("√(x²+a) = x + 1", lambda x, a: None if x * x + a < 0 else _raiz(x * x + a) - x - 1),
    ("2√(x+a) = x - a", lambda x, a: None if x + a < 0 else 2 * _raiz(x + a) - x + a),
])
def test_radical_con_letra(ecuacion, f):
    r = math_solver.solve("resolver", ecuacion)
    assert r.seal["id"] == "ok"
    azar = random.Random(7)
    for _ in range(5):
        a = round(azar.uniform(-3, 3), 2) + 0.003
        salen = []
        for fila in r.rows:
            if fila["label"]:
                condicion = valor_real(mx.parse(fila["label"].removeprefix("Si ").removesuffix(" ≥ 0")), {"a": a})
                if condicion is None or condicion < 0:
                    continue
            salen += [v for t in fila["text"].split("; ") if (v := valor_real(mx.parse(t.split("=")[1]), {"a": a})) is not None]
        assert sorted(salen) == pytest.approx(_raices(lambda x, a=a: f(x, a)), abs=1e-6), a


def test_una_condicion_que_se_cumple_siempre_no_se_escribe():
    assert [f["label"] for f in math_solver.solve("resolver", "√(x+a) = x").rows][0] == ""


@pytest.mark.parametrize(("texto", "r", "hasta", "sale"), [
    ("longitud de la cardioide r = 1 + cos(θ)", lambda t: 1 + math.cos(t), 2 * math.pi, "8"),
    ("longitud de r = 2cos(θ)", lambda t: 2 * math.cos(t), math.pi, "2·π"),
    ("longitud de la espiral r = θ entre 0 y 2π", lambda t: t, 2 * math.pi, "1/2·ln(2·π + √(4·π² + 1)) + π·√(4·π² + 1)"),
    ("longitud de la rosa r = cos(2θ)", lambda t: math.cos(2 * t), 2 * math.pi, "≈ 9,6884482"),
])
def test_longitud_en_polares(texto, r, hasta, sale):
    g = math_detect.detect(texto)[0]
    s = math_solver.solve(g.op, g.entry)
    n = 40000
    puntos = [(r(hasta * i / n) * math.cos(hasta * i / n), r(hasta * i / n) * math.sin(hasta * i / n)) for i in range(n + 1)]
    assert s.rows[0]["text"] == sale and s.seal["id"] == ("warn" if "≈" in sale else "ok")
    assert float((s.approx or s.rows[0]["text"]).replace(",", ".").replace("≈", "")) == pytest.approx(sum(math.dist(p, q) for p, q in zip(puntos, puntos[1:])), rel=1e-6)


def test_longitud_en_polares_con_letra():
    g = math_detect.detect("longitud de la cardioide r = a(1 - sen θ)")[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.rows[0]["text"] == "8·a" and r.notes == ["a > 0"]
