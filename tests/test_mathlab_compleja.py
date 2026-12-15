# SPDX-License-Identifier: MIT
"""Tests para Variable Compleja Analítica (Residuos, Laurent e Integrales de Contorno)."""

import cmath
import math
from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import analisis_complejo as CP
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V


def test_residuo_polo_simple():
    # f(z) = 1/(z^2+1) en z = i -> Res = -i/2
    res = CP.residuo("1/(z^2+1)", var="z", polo="i", orden=1)
    assert res.sello.verdict in (V.VERIFIED, V.NUMERIC_ONLY)
    val = complex(mx.evaluate(res.residuo, {}))
    assert abs(val - (-0.5j)) < 1e-9


def test_residuo_polo_multiple():
    # f(z) = exp(z)/(z-1)^3 en z = 1 -> Res = e/2
    res = CP.residuo("exp(z)/(z-1)^3", var="z", polo="1", orden=3)
    val = complex(mx.evaluate(res.residuo, {}))
    assert abs(val.real - math.e / 2) < 1e-9
    assert abs(val.imag) < 1e-9


def test_serie_laurent():
    # f(z) = exp(z)/(z-1)^2 en z = 1 -> principal: e/(z-1)^2 + e/(z-1)
    res = CP.serie_laurent("exp(z)/(z-1)^2", var="z", centro="1", orden_neg=2, orden_pos=1)
    assert len(res.parte_principal) >= 1
    # Residuo c_{-1} = e
    val_res = complex(mx.evaluate(res.residuo, {}))
    assert abs(val_res.real - math.e) < 1e-7


def test_integral_contorno_cancelacion():
    # ∮_{|z|=2} 1/(z^2+1) dz = 2πi [Res(i) + Res(-i)] = 2πi [-i/2 + i/2] = 0
    res = CP.integral_contorno("1/(z^2+1)", var="z", centro="0", radio=2.0)
    assert res.sello.verdict == V.VERIFIED
    assert len(res.polos_interiores) == 2
    assert abs(res.integral_num) < 1e-9


def test_integral_contorno_residuo_no_nulo():
    # ∮_{|z|=2} exp(z)/(z-1) dz = 2πi * e
    res = CP.integral_contorno("exp(z)/(z-1)", var="z", centro="0", radio=2.0)
    assert res.sello.verdict == V.VERIFIED
    assert len(res.polos_interiores) == 1
    esperado = 2.0j * math.pi * math.e
    assert abs(res.integral_num - esperado) < 1e-7
