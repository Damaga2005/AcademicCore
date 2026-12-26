# SPDX-License-Identifier: MIT
"""∫ P·√q y ∫ P/√q: cada primitiva se deriva con números y se compara con el integrando."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import primitiva_con_raiz_de_segundo_grado as K
from academic_core.domain.circuits.mathlab.trace import Trace


@pytest.mark.parametrize(("f", "puntos"), [
    ("x^2*sqrt(1+4*x^2)", (-2, 0.3, 1.7)), ("x^4*sqrt(1+4*x^2)", (-1, 0.4, 2)), ("x^2*sqrt(4-x^2)", (-1.5, 0.2, 1.9)), ("x^3*sqrt(3-2*x-x^2)", (-2.5, 0.1, 0.9)), ("x^2*sqrt(x^2-1)", (-3, 1.2, 4)),
    ("x^3/sqrt(x^2+2*x+5)", (-4, 0, 3)), ("(x^4+1)/sqrt(2*x^2+3)", (-1, 0, 2)), ("x^2*sqrt(x^2+x)", (-2, 0.5, 3)), ("(x^3-2*x)*sqrt(5*x^2+x+7)/3", (-1, 0.5, 2)), ("-x^5*sqrt(1+x^2)", (-1, 0.5, 2)),
])
def test_la_derivada_da_el_integrando(f, puntos):
    e = mx.parse(f)
    F = K.primitiva(e, "x", Trace())
    for x in puntos:
        d = (mx.valor_real(F, {"x": x + 1e-5}) - mx.valor_real(F, {"x": x - 1e-5})) / 2e-5
        assert d == pytest.approx(mx.valor_real(e, {"x": x}), rel=1e-6, abs=1e-6)


@pytest.mark.parametrize("f", ["x^2*sqrt(x^2+2*x+1)", "x^2*sqrt(-1-x^2)", "x^2*sqrt(x^3+1)", "x^2*sqrt(1+x)", "sin(x)*sqrt(1+x^2)", "x^2/(1+x)*sqrt(1+x^2)", "x^2*sqrt(1+x^2)*sqrt(2+x^2)"])
def test_las_que_no_son_de_estas_las_deja_pasar(f):
    with pytest.raises(Exception, match="segundo grado"):
        K.primitiva(mx.parse(f), "x", Trace())
