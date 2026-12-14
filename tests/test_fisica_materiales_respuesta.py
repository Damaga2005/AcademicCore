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


def test_campo_medio_cero_reproduce_elemental():
    # Oraculo cruzado entre operaciones: con lambda = 0 la op con campo
    # medio debe reproducir exactamente la elemental (mismo enunciado).
    entrada = {"historia_campo_T": [0.5, 0.0, -0.25, -0.35, 0.2],
               "anchos_coercitivos_T": [0.05, 0.2], "pesos_hysterones": [2.0, 1.0],
               "magnetizacion_saturacion_A_m": 100.0}
    r_elem = _calc("histeresis_play_preisach_elemental", dict(entrada))
    r_cm = _calc("histeresis_preisach_campo_medio",
                 dict(entrada, acoplamiento_campo_medio_T_por_A_m=0.0))
    assert r_elem.ok and r_cm.ok
    assert r_cm.valores["magnetizacion_final_A_m"] == r_elem.valores["magnetizacion_final_A_m"]
    assert r_cm.valores["trabajo_neto_historia_J_m3"] == r_elem.valores["trabajo_neto_historia_J_m3"]
    assert r_cm.valores["numero_conmutaciones"] == r_elem.valores["numero_conmutaciones"]


def test_campo_medio_positivo_retrasa_la_conmutacion():
    # Un relay c=0.1, Ms=10, lambda=0.02: en saturacion positiva el campo
    # efectivo es H+0.2, asi que no conmuta abajo hasta H < -0.3 aplicado.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    base = {"anchos_coercitivos_T": [0.1], "pesos_hysterones": [1.0],
            "magnetizacion_saturacion_A_m": 10.0}
    corta = dict(base, historia_campo_T=[0.5, 0.0, -0.25],
                 acoplamiento_campo_medio_T_por_A_m=0.02)
    r_cm = _calc("histeresis_preisach_campo_medio", corta)
    r_elem = _calc("histeresis_play_preisach_elemental",
                   {k: v for k, v in corta.items() if "acoplamiento" not in k})
    assert r_cm.ok and r_cm.sello.verdict == VERIFIED
    assert r_cm.valores["magnetizacion_final_A_m"] == pytest.approx(10.0)  # sigue arriba
    assert r_elem.valores["magnetizacion_final_A_m"] == pytest.approx(-10.0)  # sin acoplar conmuta
    larga = dict(corta, historia_campo_T=[0.5, 0.0, -0.25, -0.35])
    r_cm2 = _calc("histeresis_preisach_campo_medio", larga)
    r_elem2 = _calc("histeresis_play_preisach_elemental",
                    dict(base, historia_campo_T=[0.5, 0.0, -0.25, -0.35]))
    # Trabajo sobre el campo aplicado: con acople conmuta abajo en -0.35
    # (trabajo 10 + 7 = 17); sin acople en -0.25 (10 + 5 = 15).
    assert r_cm2.valores["trabajo_neto_historia_J_m3"] == pytest.approx(17.0, abs=1e-9)
    assert r_elem2.valores["trabajo_neto_historia_J_m3"] == pytest.approx(15.0, abs=1e-9)


def test_campo_medio_negativo_ciclo_sin_punto_fijo_falla_cerrado():
    base = {"anchos_coercitivos_T": [0.1], "pesos_hysterones": [1.0],
            "magnetizacion_saturacion_A_m": 10.0,
            "acoplamiento_campo_medio_T_por_A_m": -0.005}
    # H=0.08: ningun estado es punto fijo (u alterna) -> rechazo declarado.
    with pytest.raises(Exception):
        _calc("histeresis_preisach_campo_medio", dict(base, historia_campo_T=[0.08]))
    # H=0.2: el punto fijo arriba existe (u=0.15 > c) y converge.
    r = _calc("histeresis_preisach_campo_medio", dict(base, historia_campo_T=[0.2]))
    assert r.ok
    assert r.valores["magnetizacion_final_A_m"] == pytest.approx(10.0)
