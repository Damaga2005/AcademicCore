# SPDX-License-Identifier: MIT
"""Pruebas unitarias para Funciones Especiales (Legendre, Armónicos Esféricos, Bessel) §17."""

import math
import pytest
from academic_core.domain.engineering.mathlab import especiales as ES
from academic_core.domain.engineering.mathlab import mvexpr as mx
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.calculators import C


def test_legendre_polinomios():
    p0 = ES.legendre_p(0)
    assert mx.pretty(p0.expr) == "1"

    p1 = ES.legendre_p(1)
    assert mx.pretty(p1.expr) == "x"

    p2 = ES.legendre_p(2)
    # P_2(x) = 3/2 x^2 - 1/2
    # Check value at x=1 is 1, at x=0 is -0.5
    assert abs(float(mx.valor_real(p2.expr, {"x": 1.0})) - 1.0) < 1e-9
    assert abs(float(mx.valor_real(p2.expr, {"x": 0.0})) - (-0.5)) < 1e-9

    p3 = ES.legendre_p(3)
    # P_3(1) = 1, P_3(-1) = -1, P_3(0) = 0
    assert abs(float(mx.valor_real(p3.expr, {"x": 1.0})) - 1.0) < 1e-9
    assert abs(float(mx.valor_real(p3.expr, {"x": -1.0})) - (-1.0)) < 1e-9
    assert abs(float(mx.valor_real(p3.expr, {"x": 0.0}))) < 1e-9

    p4 = ES.legendre_p(4)
    assert abs(float(mx.valor_real(p4.expr, {"x": 1.0})) - 1.0) < 1e-9


def test_legendre_ortogonalidad():
    # Integral aproximada de P_2(x) * P_3(x) en [-1, 1] debe ser 0
    p2 = ES.legendre_p(2).expr
    p3 = ES.legendre_p(3).expr
    p2_p2 = ES.legendre_p(2).expr

    N = 1000
    dx = 2.0 / N
    integral_cruzada = 0.0
    integral_norma = 0.0
    for i in range(N):
        xi = -1.0 + (i + 0.5) * dx
        v2 = float(mx.valor_real(p2, {"x": xi}))
        v3 = float(mx.valor_real(p3, {"x": xi}))
        integral_cruzada += v2 * v3 * dx
        integral_norma += v2 * v2 * dx

    assert abs(integral_cruzada) < 1e-6
    # Para n=2, la norma es 2/(2*2+1) = 2/5 = 0.4
    assert abs(integral_norma - 0.4) < 1e-3


def test_legendre_asociado():
    p11 = ES.legendre_asociado(1, 1)
    # P_1^1(x) = -(1 - x^2)^(1/2) * 1
    # At x=0, value is -1
    v0 = float(mx.valor_real(p11.expr, {"x": 0.0}))
    assert abs(v0 - (-1.0)) < 1e-9

    p22 = ES.legendre_asociado(2, 2)
    # P_2^2(x) = 3(1 - x^2)
    # At x=0, value is 3
    v0_22 = float(mx.valor_real(p22.expr, {"x": 0.0}))
    assert abs(v0_22 - 3.0) < 1e-9


def test_armonicos_esfericos():
    y00 = ES.armonico_esferico(0, 0)
    assert y00.sello.verdict == V.VERIFIED
    assert "Y_l^m" in y00.nombre

    y10 = ES.armonico_esferico(1, 0)
    assert y10.parametros == {"l": 1, "m": 0}


def test_bessel_j():
    j0 = ES.bessel_j(0, k_terminos=5)
    # J_0(0) = 1
    v0 = float(mx.valor_real(j0.expr, {"x": 0.0}))
    assert abs(v0 - 1.0) < 1e-9

    j1 = ES.bessel_j(1, k_terminos=5)
    # J_1(0) = 0
    v1 = float(mx.valor_real(j1.expr, {"x": 0.0}))
    assert abs(v1 - 0.0) < 1e-9

    # J_0(1) conocido ~ 0.7651976865
    v_1 = float(mx.valor_real(j0.expr, {"x": 1.0}))
    assert abs(v_1 - 0.765197) < 1e-4


def test_calculadora_especiales_dispatch():
    res1 = C.calcular(C.Peticion(operacion="legendre", entrada={"n": 2}))
    assert res1.sello.verdict == V.VERIFIED
    assert "P_n" in res1.exacto

    res2 = C.calcular(C.Peticion(operacion="armonicos", entrada={"l": 1, "m": 0}))
    assert res2.sello.verdict == V.VERIFIED

    res3 = C.calcular(C.Peticion(operacion="bessel", entrada={"n": 0, "k": 4}))
    assert res3.sello.verdict == V.VERIFIED

