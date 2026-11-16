# SPDX-License-Identifier: MIT
"""Regresion (2026-11-16): los verificadores numericos del Math Lab usaban un suelo ABSOLUTO (``max(1.0, |b|)``) en la tolerancia, de modo que cualquier resultado de una funcion
de orden < 1e-9 pasaba por «igual» al valor equivocado: ``integrar(x/10^13, 0..5)`` devolvia 2,5e-12 (el doble) sellado «verificado». Ademas ``1e-13`` se leia como ``e·(…)``.
Hallado al validar 6.012 quiz 2 otono 2005 P4 (``test_circuits_mit_ocw_6012_q2_fall05_motor2.py``)."""
from __future__ import annotations

from fractions import Fraction

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V


@pytest.mark.parametrize("den,esperado", [(10 ** 11, 12.5e-11), (10 ** 12, 12.5e-12), (10 ** 13, 12.5e-13), (10 ** 14, 12.5e-14), (10 ** 16, 12.5e-16)])
def test_integral_de_x_entre_potencias_de_diez_a_escala_diminuta(den, esperado):
    r = ML.calcular(ML.Peticion("integrar", {"expr": f"x/{den}", "var": "x", "a": "0", "b": "5"}))
    assert float(r.aproximado.real) == pytest.approx(esperado, rel=1e-12)


def test_la_concordancia_numerica_distingue_funciones_de_escala_diminuta():
    a, b = mx.parse("x^2/10000000000000"), mx.parse("x^2/20000000000000")
    assert V.numeric_agreement(a, b)[0] is False
    assert V.numeric_agreement(a, mx.parse("x^2/10000000000000"))[0] is True


@pytest.mark.parametrize("texto,valor", [("1e-13", Fraction(1, 10 ** 13)), ("2.5E6", Fraction(2500000)), ("3e2", Fraction(300)), ("1e-13*x", None)])
def test_notacion_cientifica(texto, valor):
    e = mx.parse(texto)
    if valor is not None:
        assert mx.exact_value(e) == valor
    else:
        assert mx.valor_real(e, {"x": 2.0}) == pytest.approx(2e-13)


@pytest.mark.parametrize("texto", ["2e^x", "2e", "e^2"])
def test_la_constante_de_euler_sigue_siendo_e_sin_exponente_numerico(texto):
    assert mx.valor_real(mx.parse(texto), {"x": 1.0}) == pytest.approx({"2e^x": 2 * 2.718281828459045, "2e": 2 * 2.718281828459045, "e^2": 2.718281828459045 ** 2}[texto])


@pytest.mark.parametrize("den", [10 ** 3, 10 ** 9, 10 ** 12, 10 ** 16])
def test_extremos_absolutos_de_una_funcion_de_escala_diminuta(den):
    """Con ``tol = 1e-12 * max(1.0, ...)`` una parabola de altura 1e-16 daba maximo = minimo = 0."""
    r = ML.calcular(ML.Peticion("extremos_absolutos", {"expr": f"x*(2-x)/{den}", "var": "x", "a": "0", "b": "2"}))
    texto = r.exacto
    assert texto.startswith(f"máximo absoluto 1/{den} en x = 1")
    assert "mínimo absoluto 0 en x = 0, 2" in texto
