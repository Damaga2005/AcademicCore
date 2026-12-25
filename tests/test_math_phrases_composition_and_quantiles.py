# SPDX-License-Identifier: MIT
"""Composición de funciones, percentiles de una normal y otras formas de preguntar lo que ya se sabía hacer."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver


@pytest.mark.parametrize(("texto", "sale"), [
    ("f(g(x)) con f(x)=x^2+1, g(x)=2x", "4·x² + 1"), ("g(f(x)) con f(x)=x^2+1, g(x)=2x", "2·x² + 2"), ("f(g(2)) con f(x)=x^2+1, g(x)=2x", "17"), ("(f∘g)(-1) si f(x)=x^2+1 y g(x)=2x", "5"), ("f(f(x)) con f(x)=x^2+1 y g(x)=2x", None),
    ("g∘f con f(x)=x^2+1 y g(x)=2x", "2·x² + 2"), ("diagonales de un decágono", "35"), ("teorema de Pitágoras: catetos 3 y 4", "5"), ("descomposición en factores primos de 360", "360 = 2^3·3^2·5"),
    ("regla de tres: 3 kg cuestan 12 euros, cuánto cuestan 7 kg", "x = 28"),
])
def test_lo_que_sale(texto, sale):
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry).rows[0]["text"]
    assert r == sale if sale else r.replace(" ", "") in ("(x²+1)²+1", "x⁴+2·x²+2")


@pytest.mark.parametrize(("texto", "vale"), [("percentil 95 de N(100,15)", 124.6728044), ("cuantil 0.95 de N(0,1)", 1.644853627), ("percentil 50 de X~N(7,2)", 7), ("percentil 2,5 de N(0, 1)", -1.959963985)])
def test_percentiles_de_una_normal(texto, vale):
    """Contra la tabla de la normal: z(0,95) = 1,6449 y z(0,025) = −1,9600."""
    g = math_detect.detect(texto)[0]
    assert float(math_solver.solve(g.op, g.entry).rows[0]["text"].replace(",", ".")) == pytest.approx(vale, abs=1e-6)


def test_un_percentil_imposible_no_se_propone():
    assert math_detect.detect("percentil 100 de N(0,1)") == []
