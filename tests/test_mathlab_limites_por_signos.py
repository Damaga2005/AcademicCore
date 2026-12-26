# SPDX-License-Identifier: MIT
"""Límites que dependen del signo de las letras. Lo esperado, a mano."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver


def _filas(texto):
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    return {f["label"]: f["text"] for f in r.rows}, r.seal["id"]


@pytest.mark.parametrize(("texto", "filas"), [
    ("lim x->inf a*x+b", {"Si a > 0": "+∞", "Si a < 0": "−∞"}), ("lim x->-inf a*x^3+b", {"Si a > 0": "−∞", "Si a < 0": "+∞"}),
    ("limite de exp(-a*x)*b cuando x tiende a infinito", {"Si a > 0": "0", "Si a < 0 y b > 0": "+∞", "Si a < 0 y b < 0": "−∞"}),
    ("lim x->0+ a/x+b", {"Si a > 0": "+∞", "Si a < 0": "−∞"}), ("lim x->inf ln(x)*a-b*x", {"Si b > 0": "−∞", "Si b < 0": "+∞"}),
])
def test_segun_el_signo(texto, filas):
    assert _filas(texto) == (filas, "warn")                            # se dice que no es una demostración


def test_si_no_depende_solo_del_signo_no_se_da():
    """e^(ax) − e^(bx) depende de cuál es mayor, no de los signos."""
    with pytest.raises(Exception, match="UNSUPPORTED"):
        math_solver.solve("limite", {"expr": "exp(a*x)-exp(b*x)", "var": "x", "punto": "oo"})


def test_una_potencia_que_crece_despacio_no_discrepa():
    assert _filas("lim x->inf x^a")[1] == "warn"                       # con x^0,3 la comprobación decía «discrepa»; el barrido en a no es una demostración


def test_y_una_que_se_queda_en_una_asintota_si():
    from academic_core.domain.circuits.mathlab import limite_con_letras as L
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    assert L.comprueba(mx.parse("a*x/(x+1)"), "x", "oo", "+∞", ["a"], "", lambda env: env["a"] > 0) is False
