# SPDX-License-Identifier: MIT
"""Oleada 7 (cierre de huecos de la matriz): calor 2D, magnetizacion de
solidos Langevin/Brillouin, niveles moleculares rotovibracionales,
umbral relativista de produccion y fluencia Kelvin-Voigt."""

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


def test_calor_2d_centro_y_convergencia():
    r = _calc("simulacion_calor_2d_explicita")
    assert r.ok
    # Bordes 350/250/300/300: el centro estacionario es la media de bordes
    assert r.valores["T_centro_K"] == pytest.approx(300.0, abs=2.0)
    assert r.valores["diferencia_convergencia_K"] < 1.0
    assert r.valores["T_min_K"] >= 250.0 and r.valores["T_max_K"] <= 350.0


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


def test_niveles_moleculares_rama_r():
    r = _calc("niveles_moleculares_rotovibracionales")
    assert r.ok
    delta_esp = _cte("h") * (6e13 + 2 * 3e9)  # vib + rot J=0->1 (2*B)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp)
    assert r.valores["numero_onda_cm1"] == pytest.approx(
        delta_esp / (_cte("h") * _cte("c") * 100.0))
    assert r.valores["lambda_m"] == pytest.approx(
        _cte("h") * _cte("c") / delta_esp)


def test_umbral_cuatro_protones():
    r = _calc("umbral_produccion_relativista")
    assert r.ok
    mp = 1.67262192369e-27
    e_esperada_ev = 6.0 * mp * _cte("c") ** 2 / _cte("e")  # kinetica umbral = 6 mp c^2
    assert r.valores["E_umbral_cinetica_eV"] == pytest.approx(e_esperada_ev, rel=1e-9)
    assert r.valores["E_umbral_total_eV"] == pytest.approx(
        7.0 * mp * _cte("c") ** 2 / _cte("e"), rel=1e-9)


def test_kelvin_voigt_en_un_tau():
    r = _calc("viscoelasticidad_kelvin_voigt")
    assert r.ok
    assert r.valores["tau_relajacion_s"] == pytest.approx(100.0)
    assert r.valores["deformacion"] == pytest.approx(
        0.01 * (1.0 - math.exp(-1.0)))


@pytest.mark.parametrize("texto,esperado", [
    ("Calcula la magnetizacion superparamagnetica usando la funcion de "
     "Langevin para las particulas.", "magnetizacion_langevin_brillouin"),
    ("Calcula el umbral de produccion relativista para protones sobre "
     "blanco fijo.", "umbral_produccion_relativista"),
])
def test_enunciado_recomienda_oleada7(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado