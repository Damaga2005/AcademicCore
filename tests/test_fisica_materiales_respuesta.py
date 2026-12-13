# SPDX-License-Identifier: MIT
"""Tests de respuesta de materiales: magnetizacion, viscoelasticidad e histeresis. Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_langevin_alpha_uno_valor_conocido():
    # alpha = mu*B/(kB*T) = 1 eligiendo mu = kB*T/B
    r = _calc("magnetizacion_langevin_brillouin", {
        "modo": "langevin", "momento_magnetico_medio_J_T": _cte("k_B") * 1.0,
        "B_T": 1.0, "T_K": 1.0, "magnetizacion_saturacion_A_m": 100.0})
    assert r.ok
    # L(1) = coth(1) - 1 = 0.3130352855 (valor tabulado)
    assert r.valores["magnetizacion_relativa_M_sobre_Ms"] == pytest.approx(
        0.3130352854993315, rel=1e-9)
    assert r.valores["magnetizacion_A_m"] == pytest.approx(31.30352855, rel=1e-8)


def test_brillouin_espin_mitad_es_tanh():
    # J=1/2: B_J(x) = tanh(x); x=1 eligiendo B = kB*T/(g*muB*J)
    temp, g_factor, j_val = 1.0, 2.0, 0.5
    campo = _cte("k_B") * temp / (g_factor * _cte("mu_B") * j_val)
    r = _calc("magnetizacion_langevin_brillouin", {
        "modo": "brillouin", "J": j_val, "factor_g": g_factor,
        "B_T": campo, "T_K": temp, "magnetizacion_saturacion_A_m": 100.0})
    assert r.ok
    assert r.valores["argumento_alpha"] == pytest.approx(1.0, rel=1e-12)
    assert r.valores["magnetizacion_relativa_M_sobre_Ms"] == pytest.approx(
        math.tanh(1.0), rel=1e-9)


def test_kelvin_voigt_en_un_tau():
    r = _calc("viscoelasticidad_kelvin_voigt")
    assert r.ok
    assert r.valores["tau_relajacion_s"] == pytest.approx(100.0)
    assert r.valores["deformacion"] == pytest.approx(
        0.01 * (1.0 - math.exp(-1.0)))


def test_preisach_historia_conocida():
    # Historia triangular -0.05 -> +0.05 -> -0.05 -> +0.02 con 3 hysterones
    r = _calc("histeresis_play_preisach_elemental")
    assert r.ok
    # Al final H=0.02: conmutan los de c=0.001/0.005 (0.4+0.35) pero el de
    # c=0.02 no (hace falta H > c estricto) -> M/Ms = 0.75 - 0.25 = 0.5
    assert r.valores["magnetizacion_relativa_final"] == pytest.approx(0.5)
    # Historia corta calculable a mano
    r2 = _calc("histeresis_play_preisach_elemental", {
        "historia_campo_T": [0.006, -0.006, 0.003],
        "anchos_coercitivos_T": [0.005, 0.002],
        "pesos_hysterones": [0.5, 0.5],
        "magnetizacion_saturacion_A_m": 100.0})
    assert r2.ok
    # 0.006: ambos arriba (+1); -0.006: ambos abajo (-1); 0.003: solo el de
    # c=0.002 conmuta arriba -> M/Ms = 0.5*(+1) + 0.5*(-1) = 0
    assert r2.valores["magnetizacion_relativa_final"] == pytest.approx(0.0, abs=1e-15)
    assert r2.valores["numero_conmutaciones"] == 5.0
