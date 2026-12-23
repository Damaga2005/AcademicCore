# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Motores Universales de Ondas Electromagnéticas y Fotónica.

Verifica los 6 motores físicos generales parametrizables:
1. calculadora_ona_plana_general
2. calculadora_polsos_electromagnetics
3. calculadora_medis_estratificats_slabs
4. calculadora_emissio_superficial_corrent
5. calculadora_sensors_triangulacio_multicami
6. calculadora_camps_curvilinis_i_vectors
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


def test_motor_ona_plana_3d_polarizacion_y_flujo():
    """Valida motor de onda plana 3D con transversales de Maxwell, polarización y flujo en apertura."""
    # Onda en medio n=1.5 propagándose oblicuamente
    res = calcular({
        "operacion": "calculadora_ona_plana_general",
        "entrada": {
            "c": 3.0e8,
            "frecuencia": 2.0e8,  # 200 MHz
            "n": 1.5,
            "mu_r": 1.0,
            "k_vec": [1.0, 2.0, 2.0],  # k_mod = 3 (se normaliza en el motor a omega/v)
            "campo_E": {
                "Ex": 0.0,
                "Ey": {"re": 10.0, "im": 0.0},
                "Ez": {"re": 0.0, "im": 10.0},
            },
            "despejar_componente_E": "Ex",
            "superficie_flujo": {
                "area_m2": 0.5,
                "normal": [1.0, 2.0, 2.0],  # paralela a la dirección de propagación
            },
        },
    })
    assert res.ok
    v = res.valores
    # Verificar transversality k · E = 0
    # u_k = [1/3, 2/3, 2/3]. Ex = - (2/3 * Ey + 2/3 * Ez) / (1/3) = -2 (Ey + Ez)
    assert math.isclose(v["Ex_re"], -20.0, rel_tol=1e-3)
    assert math.isclose(v["Ex_im"], -20.0, rel_tol=1e-3)
    assert v["flujo_potencia_W"] > 0
    assert res.sello.verdict == VERIFIED


def test_motor_polsos_envolventes_y_balances():
    """Valida metrología de pulsos para diversas envolventes analíticas y balances calorimétricos."""
    # Pulso sech^2
    res_sech2 = calcular({
        "operacion": "calculadora_polsos_electromagnetics",
        "entrada": {
            "envolvente": "sech2",
            "T_fwhm_s": 20.0e-12,  # 20 ps
            "potencia_pico_W": 1.0e6,  # 1 MW
            "f_rep_hz": 1.0e5,  # 100 kHz
            "area_m2": 1.0e-6,
            "masa_kg": 0.001,
            "calor_especifico_J_kg_K": 4184.0,
            "fraccion_absorbida": 0.8,
            "c": 300000000.0,
            "n": 1.0,
        },
    })
    assert res_sech2.ok
    v2 = res_sech2.valores
    assert v2["energia_pulso_J"] > 0
    assert v2["potencia_media_W"] == pytest.approx(v2["energia_pulso_J"] * 1.0e5, rel=1e-4)
    assert v2["incremento_termico_K"] > 0
    assert res_sech2.sello.verdict == "solo_numerico"


def test_motor_medis_estratificats_fresnel_y_ecos():
    """Valida interfaces dieléctricas, conservación de energía R+T=1 y ecos múltiples."""
    res = calcular({
        "operacion": "calculadora_medis_estratificats_slabs",
        "entrada": {
            "n0": 1.0,
            "n1": 2.0,  # Slab con n=2
            "n2": 1.5,
            "grosor_d_m": 0.05,  # 5 cm
            "E_incidente_V": 100.0,
            "c": 300000000.0,
        },
    })
    assert res.ok
    v = res.valores
    # rho_01 = (1 - 2)/(1 + 2) = -1/3 ~ -0.3333
    assert math.isclose(v["rho_01"], -1.0 / 3.0, rel_tol=1e-3)
    # R + T == 1
    assert math.isclose(v["reflectancia_R01"] + v["transmitancia_T01"], 1.0, rel_tol=1e-4)
    # E_r1 = rho_01 * E_in = -33.33 V
    assert math.isclose(v["amplitud_eco_r1_V"], -100.0 / 3.0, rel_tol=1e-3)
    assert res.sello.verdict == VERIFIED


def test_motor_emissio_superficial_corrent():
    """Valida radiación por lámina de corriente superficial y condición de salto de Ampère."""
    res = calcular({
        "operacion": "calculadora_emissio_superficial_corrent",
        "entrada": {
            "K0_A_m": 4.0,  # 4 A/m
            "n": 1.0,
            "direccion_corriente": [0.0, 1.0, 0.0],
            "posiciones_sensores_z_m": [1.5, -3.0],
            "c": 300000000.0,
        },
    })
    assert res.ok
    v = res.valores
    # H_pk = 0.5 * K0 = 2 A/m
    assert math.isclose(v["H_pico_A_m"], 2.0, rel_tol=1e-4)
    # E_pk = eta0 * H_pk = 120 pi * 2 ~ 753.98 V/m
    assert math.isclose(v["E_pico_V_m"], 240.0 * math.pi, rel_tol=1e-3)
    # Retardo sensor a z=1.5m: 1.5 / 3e8 = 5 ns
    assert math.isclose(v["retardos_sensores_s"]["sensor_z_1.50m"], 5.0e-9, rel_tol=1e-4)
    assert res.sello.verdict == "solo_numerico"


def test_motor_sensors_triangulacio():
    """Valida cálculo cinemático de retardos en matriz de sensores."""
    res = calcular({
        "operacion": "calculadora_sensors_triangulacio_multicami",
        "entrada": {
            "modo": "matriz_sensores",
            "direccion_onda": [0.0, 0.0, 1.0],  # incide a lo largo de +z
            "sensores_posiciones": [
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 0.3],   # 30 cm en +z => delay = 0.3 / 3e8 = 1.0 ns
                [0.0, 0.0, 0.6],   # 60 cm en +z => delay = 2.0 ns
            ],
            "c": 300000000.0,
            "n": 1.0,
        },
    })
    assert res.ok
    retardos = res.valores["retardos_relativos_s"]
    assert math.isclose(retardos[0], 0.0, abs_tol=1e-12)
    assert math.isclose(retardos[1], 1.0e-9, rel_tol=1e-3)
    assert math.isclose(retardos[2], 2.0e-9, rel_tol=1e-3)
    assert res.sello.verdict == "solo_numerico"


def test_motor_camps_curvilinis_i_descomposicio():
    """Valida proyecciones ortogonales Gram-Schmidt y transformaciones esféricas."""
    # Gram-Schmidt
    res_gs = calcular({
        "operacion": "calculadora_camps_curvilinis_i_vectors",
        "entrada": {
            "modo": "descomposicio_ortogonal",
            "v": [3.0, 4.0, 0.0],
            "u": [1.0, 0.0, 0.0],
        },
    })
    assert res_gs.ok
    v_gs = res_gs.valores
    assert v_gs["p_paralelo"] == [3.0, 0.0, 0.0]
    assert v_gs["q_ortogonal"] == [0.0, 4.0, 0.0]
    assert res_gs.sello.verdict == VERIFIED

    # Transformación esférica a cartesiana preservando la norma euclídea
    res_trans = calcular({
        "operacion": "calculadora_camps_curvilinis_i_vectors",
        "entrada": {
            "origen": "esferic",
            "desti": "cartesia",
            "posicio": {"x": 1.0, "y": 1.0, "z": math.sqrt(2.0)},
            "camp": {"Ar": 10.0, "Atheta": 0.0, "Aphi": 0.0},
            "modo": "transformacio_coordenades",
        },
    })
    assert res_trans.ok
    v_t = res_trans.valores
    assert math.isclose(v_t["norma"], 10.0, rel_tol=1e-4)
    assert res_trans.sello.verdict == VERIFIED


def test_ona_plana_rechaza_condicion_de_fase_no_soportada():
    """La condición de anulación instantánea no se aplicaba: ahora se rechaza en vez de ignorarse."""
    from academic_core.errors import ValidationError
    with pytest.raises(ValidationError, match="condicion_anulacion_instantanea"):
        calcular({
        "operacion": "calculadora_ona_plana_general",
        "entrada": {
            "c": 3.0e8,
            "frecuencia": 2.0e8,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "k_vec": [0.0, 0.0, 1.0],
            "campo_E": {"Ex": {"re": 1.0, "im": 0.0}, "Ey": 0.0, "Ez": 0.0},
            "condicion_anulacion_instantanea": {"posicion": [0.0, 0.0, 0.0], "tiempo_s": 0.0},
        },
        })
