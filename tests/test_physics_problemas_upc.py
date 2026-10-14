# SPDX-License-Identifier: MIT
"""Validación cruzada contra la colección oficial de problemas de Física UPC (Curso 2020-21 a 2022-23)."""

from __future__ import annotations

import math
import pytest

from academic_core.domain.engineering.physics import calcular


def test_problema_1_19_cruce_rio_ebro():
    """Problema 1.19: Barca cruzando el río Ebro (ancho=300m, v_rio=2.8 km/h, v_barca=5.6 km/h)."""
    res = calcular({
        "operacion": "cruce_rio_relativo",
        "entrada": {
            "ancho": 300.0,
            "v_rio": 2.8,
            "v_barca": 5.6,
            "en_kmh": True,
        },
    })
    assert res.ok
    v = res.valores
    # a) Menor tiempo: t1 = 3.2 min
    assert math.isclose(v["menor_tiempo"]["tiempo_minutos"], 3.2, rel_tol=0.02)
    # b) Cruce enfrente: phi = 0.52 rad aguas arriba, t2 = 3.7 min
    assert math.isclose(v["cruce_enfrente"]["angulo_aguas_arriba_rad"], 0.52, rel_tol=0.02)
    assert math.isclose(v["cruce_enfrente"]["tiempo_minutos"], 3.7, rel_tol=0.02)


def test_problema_1_24_y_1_27_curva_peraltada_y_muro_muerte():
    """Problemas 1.24 y 1.27: Curva peraltada y moto en cilindro vertical (muro de la muerte)."""
    # 1.27: R = 4.0 m, mu_e = 0.8 => v_min = 7.0 m/s
    res_muro = calcular({
        "operacion": "curva_peraltada_rozamiento",
        "entrada": {
            "R": 4.0,
            "mu_e": 0.80,
            "cilindro_vertical": True,
            "g": 9.80,
        },
    })
    assert res_muro.ok
    assert math.isclose(res_muro.valores["velocidad_minima_m_s"], 7.0, rel_tol=0.01)

    # 1.24: pista plana (theta=0), omega_max^2 = g*mu_e / R
    res_plana = calcular({
        "operacion": "curva_peraltada_rozamiento",
        "entrada": {
            "R": 10.0,
            "theta_grados": 0.0,
            "mu_e": 0.40,
            "g": 9.81,
        },
    })
    assert res_plana.ok
    assert math.isclose(res_plana.valores["velocidad_maxima_m_s"], math.sqrt(9.81 * 10.0 * 0.40), rel_tol=1e-4)


def test_problema_3_29_y_P3_P4_pendulo_huygens():
    """Problemas 3.29, P.3, P.4: Proposición de Huygens (T=3mg a 90°, T=1.27mg a 30°, TB-TA=6mg)."""
    # Huygens suelta a 90°
    res_90 = calcular({
        "operacion": "pendulo_vertical_huygens",
        "entrada": {"m": 2.0, "R": 1.5, "theta0_grados": 90.0, "modo": "suelta_con_angulo"},
    })
    assert res_90.ok
    assert math.isclose(res_90.valores["tension_fondo_en_mg"], 3.0, abs_tol=1e-5)

    # Suelta a 30°: T = 1.27 mg
    res_30 = calcular({
        "operacion": "pendulo_vertical_huygens",
        "entrada": {"m": 1.0, "R": 1.0, "theta0_grados": 30.0, "modo": "suelta_con_angulo"},
    })
    assert res_30.ok
    assert math.isclose(res_30.valores["tension_fondo_en_mg"], 1.268, rel_tol=0.01)

    # Vuelta completa: TB - TA = 6mg
    res_giro = calcular({
        "operacion": "pendulo_vertical_huygens",
        "entrada": {"m": 3.0, "R": 2.0, "modo": "vuelta_completa"},
    })
    assert res_giro.ok
    assert math.isclose(res_giro.valores["diferencia_tension_en_mg"], 6.0, abs_tol=1e-5)


def test_problema_P17_james_bond_cupula():
    """Problema P.17: Despegue de James Bond en cúpula esférica (theta_0 = 0.84 rad = 48°, W_r = -78.4 kJ)."""
    res = calcular({
        "operacion": "despegue_cupula_esferica",
        "entrada": {
            "m": 80.0,
            "R": 100.0,
            "g": 9.80,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["angulo_despegue_rad"], 0.84, rel_tol=0.02)
    assert math.isclose(v["angulo_despegue_grados"], 48.0, rel_tol=0.02)
    assert math.isclose(v["trabajo_friccion_retencion_kJ"], -78.4, rel_tol=0.01)


def test_problema_B_1_3_barra_no_uniforme():
    """Problema B.1.3: Barra con densidad lambda(x) = lambda_0*(1 + x/L) => lambda_0 = 2M/(3L), x_CM = 0.56*L."""
    res = calcular({
        "operacion": "centro_masas_barra_no_uniforme",
        "entrada": {
            "L": 2.0,
            "M": 6.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["fraccion_L"], 5.0 / 9.0, rel_tol=1e-4)
    assert math.isclose(v["fraccion_L"], 0.56, rel_tol=0.01)
    assert math.isclose(v["coeficiente_2M_sobre_3L"], 1.0, abs_tol=1e-5)


def test_problema_B_2_5_frenado_zapata_cilindro():
    """Problema B.2.5: Frenado de cilindro por zapata: M=200kg, R=1m, 300 rpm, mu=0.2, F=1000 N => t ≈ 16 s."""
    res = calcular({
        "operacion": "frenado_zapata_cilindro",
        "entrada": {
            "M": 200.0,
            "R": 1.0,
            "rpm": 300.0,
            "mu": 0.20,
            "F": 1000.0,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["tiempo_frenado_segundos"], 15.71, rel_tol=0.02)
    assert math.isclose(res.valores["tiempo_frenado_segundos"], 16.0, rel_tol=0.03)


def test_problema_B_3_8_choque_con_muelle():
    """Problema B.3.8: Bloques m1=2kg, v1i=10m/s y m2=5kg, v2i=3m/s con muelle k=1120 N/m."""
    res = calcular({
        "operacion": "choque_con_muelle_1d",
        "entrada": {
            "m1": 2.0,
            "m2": 5.0,
            "v1i": 10.0,
            "v2i": 3.0,
            "k": 1120.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["energia_total_E_J"], 122.5, rel_tol=0.01)
    assert math.isclose(v["energia_cinetica_CM_J"], 87.5, rel_tol=0.01)
    assert math.isclose(v["energia_interna_SCM_J"], 35.0, rel_tol=0.01)
    assert math.isclose(v["compresion_maxima_muelle_m"], 0.25, abs_tol=1e-4)
    assert math.isclose(v["velocidad_u1f_SCM"], -5.0, abs_tol=1e-4)
    assert math.isclose(v["velocidad_u2f_SCM"], 2.0, abs_tol=1e-4)
    assert math.isclose(v["velocidad_v1f_SLAB"], 0.0, abs_tol=1e-4)
    assert math.isclose(v["velocidad_v2f_SLAB"], 7.0, abs_tol=1e-4)


def test_problema_C4_11_ciclo_otto():
    """Problema C4&C5.4.11: Ciclo de Otto (r=8, Va=500cm3, Pa=100kPa, Ta=293K, Tc=1023K)."""
    res = calcular({
        "operacion": "ciclo_otto",
        "entrada": {
            "Va": 500e-6,
            "Pa": 100000.0,
            "Ta": 293.0,
            "r": 8.0,
            "Tc": 1023.0,
        },
    })
    assert res.ok
    v = res.valores
    est = v["estados"]
    assert math.isclose(est["b"]["T_K"], 673.0, rel_tol=0.01)
    assert math.isclose(est["b"]["P_kPa"], 1838.0, rel_tol=0.01)
    assert math.isclose(est["d"]["T_K"], 445.0, rel_tol=0.01)
    assert math.isclose(est["d"]["P_kPa"], 152.0, rel_tol=0.02)
    assert math.isclose(v["trabajo_util_neto_J"], 84.0, rel_tol=0.05)
    assert math.isclose(v["calor_absorbido_Q_in_J"], 149.0, rel_tol=0.05)


def test_problema_C_P3_4_oscilaciones_piston():
    """Problema C.P-3.4: Frecuencias de oscilación de pistón sobre gas (h=3.0 m, gamma=1.4)."""
    res = calcular({
        "operacion": "oscilaciones_piston_gas",
        "entrada": {
            "h": 3.0,
            "g": 9.81,
            "gamma": 1.40,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["frecuencia_angular_isoterma_rad_s"], 1.81, rel_tol=0.01)
    assert math.isclose(v["frecuencia_angular_adiabatica_rad_s"], 2.14, rel_tol=0.01)


def test_problema_C7_3_2_atmosfera_barometrica():
    """Problema C7.3.2: Densidad atmosférica a 10 km de altura (rho_0 = 1.3 kg/m3 => rho = 0.43 kg/m3)."""
    res = calcular({
        "operacion": "atmosfera_barometrica_distribucion",
        "entrada": {
            "z": 10000.0,
            "rho_0": 1.30,
            "T": 27.0,
            "en_kelvin": False,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["densidad_altura_rho_z"], 0.43, rel_tol=0.02)


def test_problemas_C7_1_y_C7_3_poblacion_boltzmann():
    """Problemas C7.7.1 y C7.3.3: Población en niveles discretos (Láser y Semiconductor)."""
    # C7.7.1 Láser: Delta_E = 0.50 eV, T = 350 K, N1 = 10^10 => N2 = 641 electrones
    res_laser = calcular({
        "operacion": "niveles_poblacion_boltzmann",
        "entrada": {
            "delta_E_eV": 0.50,
            "T": 350.0,
            "N1": 1.0e10,
        },
    })
    assert res_laser.ok
    assert math.isclose(res_laser.valores["poblacion_superior_N2"], 641.0, rel_tol=0.02)

    # C7.3.3 Semiconductor: Delta_E = 0.20 eV, T = 20 °C (293.15 K), N_tot = 10^12 => N2 ≈ 3.7e8
    res_semi = calcular({
        "operacion": "niveles_poblacion_boltzmann",
        "entrada": {
            "delta_E_eV": 0.20,
            "T": 20.0,
            "en_kelvin": False,
            "N_total": 1.0e12,
        },
    })
    assert res_semi.ok
    assert math.isclose(res_semi.valores["poblacion_superior_N2"], 3.7e8, rel_tol=0.08)
