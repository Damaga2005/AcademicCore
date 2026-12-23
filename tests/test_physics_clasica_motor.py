# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Motores Universales de Mecánica Clásica y Termodinámica.

Verifica los 6 motores físicos generales parametrizables:
1. calculadora_cinematica_general_3d
2. calculadora_dinamica_newton_general
3. calculadora_energia_pozo_potencial_general
4. calculadora_sistemes_particules_colisions_general
5. calculadora_solido_rigido_rodadura_general
6. calculadora_termodinamica_processos_cicles_general
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


def test_motor_cinematica_3d_tiro_parabolico_e_intrinsecas():
    """Valida tiro parabólico 3D, aceleración tangencial/normal y radio de curvatura."""
    res = calcular({
        "operacion": "calculadora_cinematica_general_3d",
        "entrada": {
            "tipo": "tiro_parabolico",
            "posicion_inicial_m": [0.0, 0.0, 0.0],
            "velocidad_inicial_m_s": [10.0, 0.0, 20.0],
            "aceleracion_m_s2": [0.0, 0.0, -9.8],
            "tiempo_s": 2.0,  # En t=2s, vz = 20 - 9.8*2 = 0.4 m/s (cerca del vértice)
        },
    })
    assert res.ok
    v = res.valores
    # vx se mantiene constante = 10 m/s
    assert math.isclose(v["velocidad_v_m_s"][0], 10.0, rel_tol=1e-4)
    assert math.isclose(v["velocidad_v_m_s"][2], 0.4, rel_tol=1e-3)
    # Identidad de componentes intrínsecas: a^2 == a_t^2 + a_n^2
    a_mod = v["aceleracion_modulo_m_s2"]
    at = v["aceleracion_tangencial_m_s2"]
    an = v["aceleracion_normal_m_s2"]
    assert math.isclose(a_mod**2, at**2 + an**2, rel_tol=1e-4)
    assert v["radio_curvatura_m"] > 0
    assert res.sello.verdict == VERIFIED


def test_motor_dinamica_newton_rampa_con_friccion():
    """Valida umbral estático de Coulomb y movimiento acelerado con fricción cinética."""
    # Caso 1: Rampa de 15° con mu_s = 0.50 -> permanece en reposo
    res_estatico = calcular({
        "operacion": "calculadora_dinamica_newton_general",
        "entrada": {
            "masa_kg": 10.0,
            "angulo_plano_deg": 15.0,
            "coeficiente_rozamiento_estatico": 0.50,
            "coeficiente_rozamiento_cinetico": 0.40,
            "gravedad_m_s2": 9.80665,
            "fuerza_externa_paralela_N": 0.0,
        },
    })
    assert res_estatico.ok
    assert not res_estatico.valores["en_movimiento"]
    assert math.isclose(res_estatico.valores["aceleracion_m_s2"], 0.0, abs_tol=1e-12)
    assert res_estatico.sello.verdict == "solo_numerico"

    # Caso 2: Rampa de 45° con mu_s = 0.20 -> desliza acelerando hacia abajo
    res_mov = calcular({
        "operacion": "calculadora_dinamica_newton_general",
        "entrada": {
            "masa_kg": 10.0,
            "angulo_plano_deg": 45.0,
            "coeficiente_rozamiento_estatico": 0.20,
            "coeficiente_rozamiento_cinetico": 0.15,
            "gravedad_m_s2": 9.80665,
            "fuerza_externa_paralela_N": 0.0,
        },
    })
    assert res_mov.ok
    assert res_mov.valores["en_movimiento"]
    assert res_mov.valores["aceleracion_m_s2"] > 0
    # a = g(sin 45° - mu_k cos 45°) = 9.80665 * (sqrt(2)/2) * (1 - 0.15) ~ 5.894 m/s2
    a_esperada = 9.80665 * (math.sqrt(2.0) / 2.0) * (1.0 - 0.15)
    assert math.isclose(res_mov.valores["aceleracion_m_s2"], a_esperada, rel_tol=1e-3)
    assert res_mov.sello.verdict == "solo_numerico"


def test_motor_energia_pozo_potencial_y_oscilaciones():
    """Valida análisis de pozos de potencial, puntos de equilibrio y frecuencia armónica."""
    # Pozo armónico U(x) = 20 x^2 (k = 40 N/m, m = 2 kg => omega = sqrt(40/2) = sqrt(20) ~ 4.472 rad/s)
    res = calcular({
        "operacion": "calculadora_energia_pozo_potencial_general",
        "entrada": {
            "coeficientes_U": {"x4": 0.0, "x3": 0.0, "x2": 20.0, "x1": 0.0, "c": 0.0},
            "masa_kg": 2.0,
            "x_eval_m": 0.0,  # En el fondo del pozo
            "energia_mecanica_E_J": 10.0,
        },
    })
    assert res.ok
    v = res.valores
    assert v["es_punto_equilibrio"]
    assert v["tipo_estabilidad"] == "estable"
    assert math.isclose(v["frecuencia_angular_pequenas_osc_rad_s"], math.sqrt(20.0), rel_tol=1e-4)
    # En x=0, U=0 => toda la energía es cinética: 1/2 m v^2 = E => v = sqrt(2 * 10 / 2) = sqrt(10) ~ 3.162 m/s
    assert math.isclose(v["velocidad_m_s"], math.sqrt(10.0), rel_tol=1e-4)
    assert res.sello.verdict == "solo_numerico"


def test_motor_sistemas_particulas_colision_1d_con_restitucion():
    """Valida colisiones 1D elásticas y plásticas por teorema de Koenig."""
    # Choque elástico e = 1.0 entre m1=2kg a +4 m/s y m2=2kg en reposo => intercambio de velocidades
    res_elastica = calcular({
        "operacion": "calculadora_sistemes_particules_colisions_general",
        "entrada": {
            "modo": "colision_1d",
            "m1_kg": 2.0,
            "m2_kg": 2.0,
            "v1_inicial_m_s": 4.0,
            "v2_inicial_m_s": 0.0,
            "coeficiente_restitucion_e": 1.0,
        },
    })
    assert res_elastica.ok
    v_el = res_elastica.valores
    assert math.isclose(v_el["v1_final_m_s"], 0.0, abs_tol=1e-12)
    assert math.isclose(v_el["v2_final_m_s"], 4.0, rel_tol=1e-4)
    assert math.isclose(v_el["energia_disipada_choque_J"], 0.0, abs_tol=1e-12)
    assert res_elastica.sello.verdict == VERIFIED

    # Choque completamente plástico e = 0.0 => se mueven juntas a V_cm = (2*4 + 2*0)/4 = 2 m/s
    res_plastica = calcular({
        "operacion": "calculadora_sistemes_particules_colisions_general",
        "entrada": {
            "modo": "colision_1d",
            "m1_kg": 2.0,
            "m2_kg": 2.0,
            "v1_inicial_m_s": 4.0,
            "v2_inicial_m_s": 0.0,
            "coeficiente_restitucion_e": 0.0,
        },
    })
    assert res_plastica.ok
    v_pl = res_plastica.valores
    assert math.isclose(v_pl["v1_final_m_s"], 2.0, rel_tol=1e-4)
    assert math.isclose(v_pl["v2_final_m_s"], 2.0, rel_tol=1e-4)
    assert v_pl["energia_disipada_choque_J"] > 0
    assert res_plastica.sello.verdict == VERIFIED


def test_motor_solido_rigido_rodadura_esfera_vs_cilindro():
    """Valida rodadura pura de esfera sólida vs cilindro sólido en rampa."""
    # Esfera sólida beta = 0.4: a_cm = g sin(theta) / (1 + 0.4) = g sin(theta) / 1.4
    res_esfera = calcular({
        "operacion": "calculadora_solido_rigido_rodadura_general",
        "entrada": {
            "geometria": "esfera_solida",
            "masa_kg": 3.0,
            "radio_m": 0.15,
            "angulo_plano_deg": 30.0,
            "coeficiente_rozamiento_estatico": 0.50,
            "altura_descenso_m": 2.0,
            "coeficiente_rozamiento_cinetico": 0.3,
            "gravedad_m_s2": 9.80665,
        },
    })
    assert res_esfera.ok
    v_esf = res_esfera.valores
    assert not v_esf["desliza"]
    # a_cm = 9.80665 * 0.5 / 1.4 ~ 3.502 m/s2
    assert math.isclose(v_esf["aceleracion_centro_masas_m_s2"], 9.80665 * 0.5 / 1.4, rel_tol=1e-3)
    # v_final = sqrt(2 * g * h / 1.4) = sqrt(4 * 9.80665 / 1.4) ~ 5.293 m/s
    assert math.isclose(v_esf["velocidad_tras_descenso_h_m_s"], math.sqrt(4.0 * 9.80665 / 1.4), rel_tol=1e-3)
    assert res_esfera.sello.verdict == "solo_numerico"


def test_motor_termodinamica_ciclo_carnot():
    """Valida ciclo de Carnot: Primer Principio W_net == Q_in - Q_out y límite de Carnot eta_C."""
    TH = 800.0  # K
    TC = 400.0  # K
    res = calcular({
        "operacion": "calculadora_termodinamica_processos_cicles_general",
        "entrada": {
            "tipo": "ciclo_carnot",
            "temperatura_alta_TH_K": TH,
            "temperatura_baja_TC_K": TC,
            "volumen_V1_m3": 0.01,
            "volumen_V2_m3": 0.03,
            "moles_n": 2.0,
            "tipo_gas": "monoatomico",
        },
    })
    assert res.ok
    v = res.valores
    # eta = 1 - 400/800 = 0.50 (50%)
    assert math.isclose(v["rendimiento_termico"], 0.50, rel_tol=1e-5)
    # W_net == Qin - Qout
    assert math.isclose(v["trabajo_neto_W_J"], v["calor_absorbido_Qin_J"] - v["calor_cedido_Qout_J"], rel_tol=1e-5)
    assert res.sello.verdict == "solo_numerico"
