# SPDX-License-Identifier: MIT
"""Batería de pruebas rigurosas para Física Cuántica, Semiconductores, Gravitación y Fluidos."""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


def test_cos_negre_planck_i_wien():
    # Radiación solar: T = 5778 K
    res = calcular({
        "operacion": "calculadora_radiacio_cos_negre_planck",
        "entrada": {
            "temperatura_k": 5778.0,
            "emisividad": 1.0,
            "area_m2": 2.0,
            "lambda_eval_m": 500e-9,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # Wien: lambda_max = 2.89777e-3 / 5778 ~ 501.5 nm
    assert math.isclose(res.valores["lambda_max_nm"], 501.5, rel_tol=1e-2)
    # Stefan-Boltzmann: I = sigma * T^4 ~ 5.67037e-8 * (5778^4) ~ 6.316e7 W/m2
    assert math.isclose(res.valores["intensidad_total_w_m2"], 6.316e7, rel_tol=1e-2)
    assert math.isclose(res.valores["potencia_total_w"], 2.0 * res.valores["intensidad_total_w_m2"], rel_tol=1e-4)


def test_fotoelectric_compton_i_de_broglie():
    # Luz UV lambda = 200 nm sobre metal con Phi = 2.0 eV
    # E_fot = 1240 / 200 = 6.20 eV -> K_max = 4.20 eV -> Vs = 4.20 V
    res = calcular({
        "operacion": "calculadora_efecte_fotoelectric_compton",
        "entrada": {
            "lambda_incidente_m": 200e-9,
            "trabajo_extraccion_ev": 2.0,
            "angulo_compton_deg": 90.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    assert res.valores["hay_emision"] is True
    assert math.isclose(res.valores["potencial_frenado_v"], 4.199, rel_tol=1e-2)
    assert res.valores["lambda_de_broglie_nm"] > 0
    # Compton a 90°: Delta_lambda = lambda_C * (1 - cos 90°) = lambda_C ~ 2.426 pm
    assert math.isclose(res.valores["delta_lambda_compton_pm"], 2.426, rel_tol=1e-2)


def test_schrodinger_pozo_i_tunel():
    # Pozo 1D infinito L = 1.0 nm, electrón, niveles n=1 y n=2
    # E_n = n^2 * h^2 / (8 m L^2) -> E1 ~ 0.376 eV, E2 ~ 1.504 eV
    res = calcular({
        "operacion": "calculadora_schrodinger_pou_i_tunel",
        "entrada": {
            "ancho_pozo_nm": 1.0,
            "nivel_n": 2,
            "v0_barrera_ev": 5.0,
            "e_particula_ev": 2.0,
            "ancho_barrera_nm": 0.5,
            "masa_particula_kg": 9.1093837015e-31,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    assert math.isclose(res.valores["energia_nivel_ev"], 1.505, rel_tol=1e-2)
    # Transmisión túnel debe estar en (0, 1) y R + T == 1
    assert 0.0 < res.valores["coeficiente_transmision_tunel"] < 1.0
    assert math.isclose(res.valores["coeficiente_transmision_tunel"] + res.valores["coeficiente_reflexion"], 1.0, rel_tol=1e-5)


def test_semiconductores_fermi_i_dopatge():
    # Silicio dopado tipo n con Nd = 1e22 m^-3 (1e16 cm^-3) a 300 K
    res = calcular({
        "operacion": "calculadora_semiconductors_fermi_i_dopatge",
        "entrada": {
            "temperatura_k": 300.0,
            "bandgap_ev": 1.12,
            "nd_donantes_m3": 1.0e22,
            "na_aceptores_m3": 0.0,
            "nc_efectivo_m3": 2.8e+25,
            "nv_efectivo_m3": 1.04e+25,
            "mu_n_movilidad": 0.14,
            "mu_p_movilidad": 0.045,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    assert res.valores["concentracion_electrones_m3"] >= 1.0e22
    # Ley de acción de masas: n * p = ni^2 -> p = ni^2 / n << n
    assert res.valores["concentracion_huecos_m3"] < res.valores["concentracion_intrinseca_m3"]
    # Desplazamiento de Fermi positivo (hacia la banda de conducción)
    assert res.valores["delta_ef_respecto_ei_ev"] > 0.0
    assert res.valores["conductividad_s_m"] > 0.0


def test_gravitacio_kepler_orbites_vis_viva():
    # Satélite en órbita terrestre: periapsis a 6.8e6 m (~430 km), apoapsis a 7.2e6 m (~830 km)
    res = calcular({
        "operacion": "calculadora_gravitacio_kepler_orbites",
        "entrada": {
            "r_periapsis_m": 6.8e6,
            "r_apoapsis_m": 7.2e6,
            "m_satelite_kg": 1000.0,
            "masa_central_kg": 5.9722e+24,
            "masa_satelite_kg": 1000.0,
            "r_eval_m": 6800000.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # Semieje mayor a = 7000 km
    assert math.isclose(res.valores["semieje_mayor_km"], 7000.0, rel_tol=1e-4)
    # Excentricidad e = (7.2 - 6.8) / (7.2 + 6.8) = 0.4 / 14.0 ~ 0.02857
    assert math.isclose(res.valores["excentricidad"], 0.02857, rel_tol=1e-2)
    # En periapsis la velocidad debe ser mayor que en apoapsis: vp > va
    assert res.valores["v_periapsis_m_s"] > res.valores["v_apoapsis_m_s"]
    # Velocidad de escape en periapsis v_esc ~ 10.8 km/s
    assert 10000.0 <= res.valores["v_escape_eval_m_s"] <= 11500.0


def test_maniobres_hohmann_transfer():
    # Transferencia LEO (r=6.8e6 m) a GEO (r=42.164e6 m)
    res = calcular({
        "operacion": "calculadora_maniobres_hohmann",
        "entrada": {
            "r_inicial_m": 6.8e6,
            "r_final_m": 42.164e6,
            "masa_central_kg": 5.9722e+24,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # Delta-v1 ~ 2.45 km/s, Delta-v2 ~ 1.47 km/s, Total ~ 3.92 km/s
    assert 2300.0 <= res.valores["delta_v1_m_s"] <= 2600.0
    assert 1350.0 <= res.valores["delta_v2_m_s"] <= 1600.0
    assert 3700.0 <= res.valores["delta_v_total_m_s"] <= 4100.0
    # Tiempo de transferencia medio periodo ~ 5.2 horas
    assert 5.0 <= res.valores["tiempo_transferencia_h"] <= 5.5


def test_hidrostatica_arquimedes_pascal():
    # Cuerpo sumergido en agua dulce (rho = 1000 kg/m3)
    # V = 0.04 m3, rho_cuerpo = 750 kg/m3 (flota)
    res_flota = calcular({
        "operacion": "calculadora_hidrostatica_arquimedes",
        "entrada": {
            "densidad_fluido_kg_m3": 1000.0,
            "profundidad_h_m": 5.0,
            "volumen_cuerpo_m3": 0.04,
            "densidad_cuerpo_kg_m3": 750.0,
            "area_embolo_1_m2": 0.02,
            "area_embolo_2_m2": 0.20,
            "fuerza_aplicada_f1_n": 100.0,
            "presion_superficie_pa": 101325.0,
            "gravedad_g_m_s2": 9.80665,
        },
    })
    assert res_flota.ok
    assert res_flota.sello.verdict == "solo_numerico"
    # Prensa: F2 = 100 * (0.20 / 0.02) = 1000 N
    assert math.isclose(res_flota.valores["fuerza_prensa_f2_n"], 1000.0, rel_tol=1e-4)
    # Fracción sumergida = 75%
    assert math.isclose(res_flota.valores["fraccion_sumergida_pct"], 75.0, rel_tol=1e-4)
    # Flota en equilibrio: peso aparente = 0
    assert res_flota.valores["peso_aparente_n"] == 0.0


def test_hidrodinamica_bernoulli_poiseuille_reynolds():
    # Tubería D1 = 0.10 m, D2 = 0.05 m, v1 = 2.0 m/s
    # Continuidad: A1 v1 = A2 v2 => v2 = 2.0 * (0.10/0.05)^2 = 8.0 m/s
    res = calcular({
        "operacion": "calculadora_hidrodinamica_bernoulli_poiseuille",
        "entrada": {
            "densidad_fluido_kg_m3": 1000.0,
            "viscosidad_dinamica_pa_s": 1.0e-3,
            "diametro_1_m": 0.10,
            "diametro_2_m": 0.05,
            "velocidad_1_m_s": 2.0,
            "presion_1_pa": 250000.0,
            "gravedad_g_m_s2": 9.80665,
            "altura_1_m": 0.0,
            "altura_2_m": 0.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    assert math.isclose(res.valores["velocidad_2_m_s"], 8.0, rel_tol=1e-4)
    # Por Bernoulli (tubo horizontal): p2 = p1 - 1/2 rho (v2^2 - v1^2) = 250000 - 0.5 * 1000 * (64 - 4) = 250000 - 30000 = 220000 Pa = 220 kPa
    assert math.isclose(res.valores["presion_2_kpa"], 220.0, rel_tol=1e-3)
    # Reynolds Re = rho * v * D / eta = 1000 * 2 * 0.1 / 1e-3 = 200,000 (turbulento)
    assert res.valores["numero_reynolds_1"] > 4000
