# SPDX-License-Identifier: MIT
"""Tests para Ecuaciones en Derivadas Parciales (EDP) en 2D."""

import math
import pytest

from academic_core.domain.engineering.mathlab import edp as EDP
from academic_core.domain.engineering.mathlab import verify as V


def test_laplace_rectangulo():
    # Laplace en [0, 1] x [0, 1] con u(x, 1) = sin(pi*x)
    res = EDP.laplace_rectangulo(a=1.0, b=1.0, f_arriba="sin(pi*x)", n_modos=3)
    assert res.sello.verdict == V.VERIFIED
    assert len(res.modos) >= 1
    # Modo 1 debe dominar con A_1 = 1.0
    modo1 = res.modos[0]
    assert modo1.n == 1
    assert abs(modo1.coeficiente - 1.0) < 1e-4


def test_calor_2d():
    # Calor en [0, 1] x [0, 1] con k=1, u0 = sin(pi*x)*sin(pi*y)
    res = EDP.calor_2d(a=1.0, b=1.0, difusividad=1.0, u0_expr="sin(pi*x)*sin(pi*y)", t_val=0.05, n_modos=2, m_modos=2)
    assert res.sello.verdict == V.VERIFIED
    assert len(res.modos) >= 1
    modo11 = res.modos[0]
    assert modo11.n == 1 and modo11.m == 1
    # C_11 = 1.0
    assert abs(modo11.coeficiente - 1.0) < 1e-3
    # λ_11 = 2 pi^2
    lambda_esperado = 2.0 * math.pi * math.pi
    assert abs(modo11.frecuencia_o_tasa - lambda_esperado) < 1e-4


def test_ondas_2d():
    # Membrana con c=1, u0 = sin(pi*x)*sin(pi*y)
    res = EDP.ondas_2d(a=1.0, b=1.0, c=1.0, u0_expr="sin(pi*x)*sin(pi*y)", t_val=0.1, n_modos=2, m_modos=2)
    assert res.sello.verdict == V.VERIFIED
    assert len(res.modos) >= 1
    modo11 = res.modos[0]
    # ω_11 = pi * sqrt(2)
    omega_esperado = math.pi * math.sqrt(2.0)
    assert abs(modo11.frecuencia_o_tasa - omega_esperado) < 1e-4
