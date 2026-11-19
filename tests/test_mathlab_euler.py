# SPDX-License-Identifier: MIT
"""Sustituciones de Euler (ML-25): tres formas sobre √cuadrática."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_ml25  # noqa: F401
from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import verify as V


def calc(d):
    return C.calcular(C.Peticion("sustitucion_euler", d))


@pytest.mark.parametrize("f,tipo,frag", [
    ("1/sqrt(x^2+1)", 1, "ln"),
    ("1/sqrt(1-x^2)", 2, "arctan"),
    ("1/sqrt(2*x^2-3*x-2)", 3, "ln"),
])
def test_tres_sustituciones(f, tipo, frag):
    r = calc({"f": f})
    assert r.ok, r.como_texto()
    assert r.sello.verdict == V.VERIFIED
    assert r.exacto["tipo"] == tipo
    assert frag in r.exacto["primitiva"]
    assert "puntos coinciden" in r.exacto["comprobacion"]
    assert C.validar_forma(r) == []


@pytest.mark.parametrize("f", [
    "sqrt(x^2+1)", "(x+1)/sqrt(x^2+1)",
    "1/(x+sqrt(x^2+1))", "sqrt(1-x^2)",
])
def test_integranda_racional_en_x_y_raiz(f):
    r = calc({"f": f})
    assert r.ok, r.como_texto()
    assert "puntos coinciden" in r.exacto["comprobacion"]


@pytest.mark.parametrize("f", [
    "1/sqrt(2*x^2+3*x+3)",
    "sqrt(2*x^2+3*x+3)",
    "(x+1)/sqrt(2*x^2+3*x+3)",
    "2/sqrt(3*x^2+5*x+7)",
])
def test_forma_1_con_raiz_irracional(f):
    r = calc({"f": f})
    assert r.ok, r.como_texto()
    assert r.exacto["tipo"] == 1
    assert "puntos coinciden" in r.exacto["comprobacion"]
    assert "\u221a2" in r.exacto["primitiva"] or "\u221a3" in r.exacto["primitiva"]


def test_sin_forma_cualquiera_falla_cerrado():
    # a = −2 < 0, c = 3 no es cuadrado y D = 33 no da raíces racionales
    with pytest.raises(Exception):
        calc({"f": "1/sqrt(-2*x^2+3*x+3)"})


def test_radical_no_cuadratico_falla_cerrado():
    with pytest.raises(Exception):
        calc({"f": "1/sqrt(x^3+1)"})


def test_forma_invalida():
    with pytest.raises(Exception):
        calc({"raro": 1})
