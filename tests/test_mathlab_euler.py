# SPDX-License-Identifier: MIT
"""Sustituciones de Euler (ML-25): tres formas sobre √cuadrática."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_euler_grandes_numeros  # noqa: F401
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import euler as EU
from academic_core.domain.circuits.mathlab import euler_torres as ET
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V


def calc(d):
    return C.calcular(C.Peticion("sustitucion_euler", d))


def forma_irracional(fuente, forma, var="x"):
    """Fuerza una forma concreta del motor irracional (ML-27)."""
    f = mx.parse(fuente)
    q, a, b, c = EU._forma(f, var)
    return ET.integra_irracional(f, var, a, b, c, q, forma=forma)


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


@pytest.mark.parametrize("fuente,forma,frag", [
    # a = 2, c = 5, D = −31: √5 y √2 irracionales (forma 2)
    ("1/sqrt(2*x^2+3*x+5)", 2, "\u221a5"),
    # a = 5, c = 2, D = 41: √41 y √5 irracionales (forma 3)
    ("1/sqrt(5*x^2+9*x+2)", 3, "\u221a41"),
])
def test_formas_2_y_3_con_raiz_irracional(fuente, forma, frag):
    r = forma_irracional(fuente, forma)
    assert r["tipo"] == forma
    assert "puntos coinciden" in r["comprobacion"]
    assert frag in r["primitiva"]


@pytest.mark.parametrize("fuente,forma", [
    ("(x+1)/sqrt(2*x^2+3*x+5)", 2),   # P polinómico, √Q en el denominador
    ("sqrt(5*x^2+9*x+2)", 3),          # P polinómico, √Q en el numerador
])
def test_formas_irracionales_con_polinomio(fuente, forma):
    r = forma_irracional(fuente, forma)
    assert r["tipo"] == forma
    assert "puntos coinciden" in r["comprobacion"]


@pytest.mark.parametrize("fuente", [
    "1/sqrt(2*x^2+3*x+5)", "1/sqrt(5*x^2+9*x+2)",
    "(x+1)/sqrt(2*x^2+3*x+5)", "sqrt(5*x^2+9*x+2)",
])
def test_rutas_irracionales_integradas_de_extremo_a_extremo(fuente):
    # Con a > 0 la prioridad del enrutador elige la forma 1; las pruebas de arriba
    # ejercitan directamente las formas 2 y 3 del mismo motor.
    r = calc({"f": fuente})
    assert r.ok, r.como_texto()
    assert "puntos coinciden" in r.exacto["comprobacion"]


def test_forma_2_irracional_con_a_negativo_falla_cerrado():
    # a = −2: √a no existe en ℝ y (t²−a) no se factoriza en la torre
    with pytest.raises(Exception):
        forma_irracional("1/sqrt(-2*x^2+3*x+3)", 2)


@pytest.mark.parametrize("f,forma", [
    ("1/sqrt(2*x^2+3*x+5)", 2),
    ("1/sqrt(5*x^2+9*x+2)", 3),
])
def test_forma_forzada_desde_la_calculadora(f, forma):
    r = calc({"f": f, "forma": forma})
    assert r.ok, r.como_texto()
    assert r.exacto["tipo"] == forma
    assert "puntos coinciden" in r.exacto["comprobacion"]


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
