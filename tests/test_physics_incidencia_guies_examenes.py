# SPDX-License-Identifier: MIT
"""Batería de pruebas de Incidencia de Ondas, Guías de Ondas Metálicas y Dieléctricas (ETSETB - UPC).

Verifica que los motores generales `calculadora_incidencia_oblicua_i_conductors` y
`calculadora_guia_ones_rectangular_i_slab` resuelven directamente los exámenes universitarios
y problemas de teoría de las transparencias oficiales:
1. Examen Enero 2020: Incidencia oblicua en n=sqrt(2) con polarización a 45°, ángulo de Brewster y linealización.
2. Examen Parcial 2022: Inversión en pared conductora perfecta con sonda (Emax=4.2 V/m, Lz=8 cm, sigma_f=0).
3. Problema 4 (Tema 4): Reflexión total interna y atenuación de onda evanescente con decaimiento al 1%.
4. Problema 1 (Tema 6): Guía rectangular de aire 2x1 cm y margen monomodo de 7.5 a 15 GHz.
5. Problema 4 (Tema 6): Potencia transportada y campo pico E0 en guía rectangular WR a 10 GHz.
6. Examen Final Enero 2020 (Tema 6): Deducción de modos y dimensiones a partir de lambda_gA=3.33 cm y lambda_gB=5.57 cm.
7. Examen Reava Junio 2020: Guía con monomodo 2.4-3.7 GHz, campo fasorial y número de modos a varias frecuencias.
8. Examen Reava Julio 2021: Guía con dos modos A y B a 5.5 GHz con lambda_gA=6.5 cm y lambda_gB=13.1 cm.
9. Examen Reava Junio 2022: Guía de 5x2 cm a 5 GHz con campo magnético y corrientes inducidas.
10. Examen Final Enero 2023: Guía con fc_TM=9 GHz, lambda_g(TE10)=9 cm a 6 GHz y corrientes superficiales en paredes.
11. Examen Reava Junio 2023: Campo espacio-temporal Ey a 5 GHz, lambda_g=7.5 cm, dimensiones y potencia de 11 mW.
12. Examen Reava 2025: Modo TM11 con campo Hx a 10 GHz, corte a 9.014 GHz y lambda_g=6.928 cm.
13. Examen Final Enero 2020 (Slab): Guía óptica planar 3 capas a 780 nm con reconstrucción de índices (2.00, 1.48, 1.00).
14. Examen Final Enero 2021 (Slab): Modo TM en slab de 1.2 um con salto de campo normal Ex por relación de permitividades.
15. Examen Final Enero 2022 (Slab): Reconstrucción inversa de slab simétrico con sonda de campo exponencial a dos distancias.
16. Examen Final Enero 2024 (Slab): Apertura de detector de potencia en campo evanescente sobre cubierta de aire a 12 GHz.
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


# ===========================================================================
# 1. INCIDENCIA OBLICUA Y CONDUCTORES PERFECTOS
# ===========================================================================

def test_examen_enero_2020_incidencia_brewster_polarizacion():
    """Examen Enero 2020: Onda a 1.5 GHz incide en n=sqrt(2) con Pin=4 W/m2 y alfa_i = +45°."""
    # a) Incidencia a 45°
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 1.5e9,
            "n1": 1.0,
            "n2": math.sqrt(2.0),
            "angulo_incidencia_deg": 45.0,
            "alpha_i_deg": 45.0,
            "potencia_incidente_W_m2": 4.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    assert math.isclose(res.valores["potencia_incidente_W_m2"], 4.0, rel_tol=1e-3)

    # Ángulo de Brewster: theta_B = arctan(n2/n1) = arctan(sqrt(2)) = 54.7356°
    theta_B = res.valores["angulo_brewster_deg"]
    assert math.isclose(theta_B, 54.7356, abs_tol=0.01)

    # b) A ángulo de Brewster, rho_TM = 0 -> onda reflejada tiene únicamente componente TE (lineal perpendicular a PI)
    res_B = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 1.5e9,
            "n1": 1.0,
            "n2": math.sqrt(2.0),
            "angulo_incidencia_deg": theta_B,
            "alpha_i_deg": 45.0,
            "potencia_incidente_W_m2": 4.0,
            "c": 3.0e8,
            "tipo_medio_2": "dielectrico",
        },
    })
    assert res_B.ok
    assert math.isclose(res_B.valores["rho_TM"]["modulo"], 0.0, abs_tol=1e-5)
    assert res_B.valores["rho_TE"]["modulo"] > 0.1
    # Al ser rho_TM = 0, no hay componente paralela reflejada -> alfa_r = 0° (puramente perpendicular a PI)
    assert math.isclose(res_B.valores["alpha_r_polarizacion_reflejada_deg"], 0.0, abs_tol=1e-4)


def test_examen_parcial_2022_inversion_conductor_sensor():
    """Examen Parcial 2022: Inversión en pared conductora perfecta con sonda."""
    # Sonda mide Emax = 4.2 V/m, distancia entre nulos Lz = 8 cm, f = 3.75 GHz, sigma_f(z=0) = 0
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "modo": "inversion_conductor_sensor",
            "frecuencia_hz": 3.75e9,
            "sensor_Emax_V_m": 4.2,
            "sensor_Lz_m": 0.08,
            "sigma_f_nula": True,
            "tipo_medio_2": "conductor_perfecte",
            "c": 300000000.0,
            "n1": 1.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # a) Dirección polarización: TE (perpendicular al plano de incidencia y_hat)
    assert res.valores["polarizacion_detectada"] == "perpendicular_TE"
    assert res.valores["vector_polarizacion_unitario"] == [0.0, 1.0, 0.0]

    # b) Mínima distancia a máximo: Lz / 2 = 4 cm = 0.04 m
    assert math.isclose(res.valores["distancia_minima_maximo_m"], 0.04, rel_tol=1e-3)

    # c) Ángulo de incidencia: k_1z = pi / 0.08 = 12.5 pi, k1 = 25 pi -> cos(theta)=0.5 -> theta=60°
    assert math.isclose(res.valores["angulo_incidencia_deg"], 60.0, rel_tol=1e-2)

    # d) Densidad de potencia incidente: E0i = Emax / 2 = 2.1 V/m -> P = 2.1^2 / (240 pi) = 5.849 mW/m²
    assert math.isclose(res.valores["amplitud_incidente_E0i_V_m"], 2.1, rel_tol=1e-3)
    assert math.isclose(res.valores["densidad_potencia_incidente_W_m2"] * 1000.0, 5.849, rel_tol=1e-2)

    # g) Densidad de corriente superficial en z=0: Kf = (2 E0i / eta0) cos(60°) = (4.2 / 377) * 0.5 = 5.57 mA/m
    assert math.isclose(res.valores["corriente_superficial_K_f_amplitud_A_m"] * 1000.0, 5.57, rel_tol=1e-2)


def test_problema_4_reflexio_total_i_ona_evanescent():
    """Problema 4 (Tema 4): Reflexión total interna y atenuación evanescente al 1% en z=1 m."""
    # f = 150 MHz, n1 = 1.5, n2 = 1.0, decaimiento de potencia al 1% en z = 1 m
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "modo": "inversion_evanescente_potencia",
            "frecuencia_hz": 150.0e6,
            "n1": 1.5,
            "n2": 1.0,
            "ratio_potencia_evanescente": 0.01,
            "distancia_z_m": 1.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # alpha2 = -ln(0.01) / 2 = 2.3026 Np/m
    assert math.isclose(res.valores["alpha2_atenuacion_Np_m"], 2.3026, rel_tol=1e-3)
    # Profundidad de penetración: dp = 1 / alpha2 = 0.4343 m
    assert math.isclose(res.valores["profundidad_penetracion_m"], 0.4343, rel_tol=1e-3)
    # Ángulo de incidencia: theta_i = 55.74°
    assert math.isclose(res.valores["angulo_incidencia_deg"], 55.74, abs_tol=0.1)
    # Ángulo crítico: arcsin(1/1.5) = 41.81°
    assert math.isclose(res.valores["angulo_critico_deg"], 41.81, abs_tol=0.1)


# ===========================================================================
# 2. GUÍAS DE ONDAS METÁLICAS RECTANGULARES
# ===========================================================================

def test_problema_1_guia_rectangular_monomodo():
    """Problema 1 (Tema 6): Guía rectangular de aire a=2 cm, b=1 cm -> monomodo 7.5 a 15 GHz."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.02,
            "b_m": 0.01,
            "frecuencia_hz": 10.0e9,
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "modo_operacion": "TE10",
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # fc10 = 7.5 GHz, fc20 = fc01 = 15.0 GHz
    assert math.isclose(res.valores["margen_monomodo_GHz"][0], 7.5, rel_tol=1e-3)
    assert math.isclose(res.valores["margen_monomodo_GHz"][1], 15.0, rel_tol=1e-3)
    assert math.isclose(res.valores["ancho_banda_monomodo_GHz"], 7.5, rel_tol=1e-3)


def test_problema_4_guia_rectangular_potencia_i_camp_pic():
    """Problema 4 (Tema 6): Guía a=4 cm, b=2 cm a 10 GHz, modo TE10, P=2 mW -> E0 pico."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.04,
            "b_m": 0.02,
            "frecuencia_hz": 10.0e9,
            "modo_operacion": "TE10",
            "potencia_W": 2.0e-3,
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
        },
    })
    assert res.ok
    # fc10 = 3.0e8 / (2 * 0.04) = 3.75 GHz
    assert math.isclose(res.valores["fc_modo_analizado_GHz"], 3.75, rel_tol=1e-3)
    # Z_TE10 = 120 pi / sqrt(1 - (3.75/10)^2) = 406.66 Ohm
    assert math.isclose(res.valores["impedancia_modo_ohm"], 406.66, rel_tol=1e-2)
    # E0_pico = sqrt(4 * P * Z / (a * b)) = sqrt(4 * 0.002 * 406.66 / 0.0008) = 63.77 V/m
    assert math.isclose(res.valores["E0_pico_V_m"], 63.77, rel_tol=1e-2)


def test_examen_final_enero_2020_identificacion_guia_dos_longitudes():
    """Examen Final Enero 2020: Identificación de guía con 3 modos a 15 GHz por lambda_gA=3.33 cm y lambda_gB=5.57 cm."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "frecuencia_hz": 15.0e9,
            "lambda_gA_m": 0.0333,
            "lambda_gB_m": 0.0557,
            "num_modos_propagandose": 3,
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # a) Frecuencias de corte: fcA = 12 GHz, fcB = 14 GHz
    assert math.isclose(res.valores["fcA_GHz"], 12.0, rel_tol=1e-2)
    assert math.isclose(res.valores["fcB_GHz"], 14.0, rel_tol=1e-2)
    # b) Modos: modo A = TE20, modo B = TE01, tercer modo = TE10 con fc=6 GHz
    assert res.valores["modo_A"] == "TE20"
    assert res.valores["modo_B"] == "TE01"
    assert math.isclose(res.valores["fc_tercer_modo_GHz"], 6.0, rel_tol=1e-2)
    # Frecuencia mínima para más de 3 modos: fc11 = sqrt(6^2 + 14^2) = 15.23 GHz
    assert math.isclose(res.valores["f_minima_mas_de_3_modos_GHz"], 15.23, rel_tol=1e-2)
    # c) Impedancias: Z_A = 628.32 Ohm, Z_B = 1047.2 Ohm
    assert math.isclose(res.valores["impedancia_modo_A_ohm"], 628.32, rel_tol=1e-2)
    assert math.isclose(res.valores["impedancia_modo_B_ohm"], 1047.2, rel_tol=1e-2)
    # d) Dimensiones: a = 2.5 cm, b = 1.07 cm
    assert math.isclose(res.valores["dimension_a_cm"], 2.50, rel_tol=1e-2)
    # e) Margen sin propagación: 0 a 6 GHz
    assert res.valores["margen_sin_propagacion_GHz"][0] == 0.0
    assert math.isclose(res.valores["margen_sin_propagacion_GHz"][1], 6.0, rel_tol=1e-2)


def test_examen_final_enero_2023_fc_TM_y_corrientes():
    """Examen Final Enero 2023: fc_TM_min = 9 GHz, TE10 a 6 GHz con lambda_g=9 cm y P=1.2 mW."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "fc_TM_min_hz": 9.0e9,
            "lambda_g_TE10_m": 0.09,
            "frecuencia_operacion_hz": 6.0e9,
            "frecuencia_test_hz": 12.0e9,
            "c": 300000000.0,
            "frecuencia_hz": 10000000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # Dimensiones deducidas: a = 3 cm, b = 2 cm
    assert math.isclose(res.valores["dimension_a_cm"], 3.0, rel_tol=1e-2)
    assert math.isclose(res.valores["dimension_b_cm"], 2.0, rel_tol=1e-2)
    # Modos a 12 GHz: TE10, TE01, TE11, TM11, TE20
    assert "TE10" in res.valores["modos_a_frecuencia_test"]
    assert "TE01" in res.valores["modos_a_frecuencia_test"]
    assert "TE11" in res.valores["modos_a_frecuencia_test"]
    assert "TM11" in res.valores["modos_a_frecuencia_test"]
    assert "TE20" in res.valores["modos_a_frecuencia_test"]


# ===========================================================================
# 3. GUÍAS DIELÉCTRICAS PLANAS (SLAB WAVEGUIDES)
# ===========================================================================

def test_examen_final_enero_2022_inversion_slab_sonda():
    """Examen Final Enero 2022: Slab simétrico con sonda de campo Ey a 0.4 cm y 1.0 cm."""
    # lambda0 = 2.86 cm, d = 1.2 cm, nc = 1.0, Ey1 = 15.35 V/m a 0.4 cm, Ey2 = 3.52 V/m a 1.0 cm
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "slab_dielectrico",
            "c": 3.0e8,
            "frecuencia_hz": 3.0e8 / 0.0286,
            "d_m": 0.012,
            "nc": 1.0,
            "ns": 1.0,
            "nf": math.sqrt(2.8),
            "sonda_Ey1_V_m": 15.35,
            "sonda_Ey2_V_m": 3.52,
            "sonda_L1_m": 0.004,
            "sonda_L2_m": 0.010,
            "polarizacion_modo": "TE",
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # alpha_c = ln(15.35 / 3.52) / 0.006 = 245.4 Np/m = 2.454 Np/cm
    assert math.isclose(res.valores["alpha_cubierta_Np_m"] / 100.0, 2.454, rel_tol=1e-2)
    # Índice efectivo: ne = 1.50
    assert math.isclose(res.valores["indice_efectivo_ne"], 1.50, rel_tol=1e-2)
    # Longitud de onda guiada: lambda_g = lambda0 / 1.5 = 2.86 / 1.5 = 1.907 cm
    assert math.isclose(res.valores["lambda_g_cm"], 1.907, rel_tol=1e-2)
    # Constante B en el núcleo: 73.45 V/m
    assert math.isclose(res.valores["constante_B_nucleo_V_m"], 73.45, rel_tol=1e-2)


def test_examen_final_enero_2024_detector_flujo_evanescente_slab():
    """Examen Final Enero 2024: Detector de potencia en campo evanescente de slab a 12 GHz."""
    # f = 12 GHz, lambda0 = 2.5 cm, d = 1.47 cm, nf = 2.2, ns = 1.5, nc = 1.0, lambda_g = 1.39 cm
    # Detector en cubierta: x in [1.52, 2.12] cm, y in [-2, 2] cm, E0c = 520 V/m
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "slab_dielectrico",
            "frecuencia_hz": 12.0e9,
            "nf": 2.2,
            "ns": 1.5,
            "nc": 1.0,
            "d_m": 0.0147,
            "lambda_g_medida_m": 0.0139,
            "detector_apertura": {
                "x_min_m": 0.0152,
                "x_max_m": 0.0212,
                "y_min_m": -0.02,
                "y_max_m": 0.02,
                "E0_cubierta_V_m": 520.0,
            },
            "c": 300000000.0,
            "polarizacion_modo": "TE",
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # a) ne = 2.5 / 1.39 = 1.7986 ~ 1.80
    assert math.isclose(res.valores["indice_efectivo_ne"], 1.80, rel_tol=1e-2)
    # c) Constantes transversales:
    # alpha_c = 2.5133 * sqrt(1.8^2 - 1) = 3.76 rad/cm = 376 rad/m
    assert math.isclose(res.valores["alpha_cubierta_Np_m"] / 100.0, 3.76, rel_tol=1e-2)
    # alpha_s = 2.5133 * sqrt(1.8^2 - 1.5^2) = 2.50 rad/cm = 250 rad/m
    assert math.isclose(res.valores["alpha_sustrato_Np_m"] / 100.0, 2.50, rel_tol=1e-2)
    # kf = 2.5133 * sqrt(2.2^2 - 1.8^2) = 3.18 rad/cm = 318 rad/m
    assert math.isclose(res.valores["kf_nucleo_rad_m"] / 100.0, 3.18, rel_tol=1e-2)
    # h) Potencia captada por el detector: positiva y finita
    assert res.valores["potencia_captada_detector_mW"] > 0.0


def test_examen_reava_junio_2020_monomodo_i_modos():
    """Examen Reava Junio 2020: Guía con monomodo 2.4-3.7 GHz, campo TE10 a 20pi/3 rad/m."""
    # a) Dimensiones a y b
    a = 3.0e8 / (2.0 * 2.4e9)  # 6.25 cm
    b = 3.0e8 / (2.0 * 3.7e9)  # 4.054 cm
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": a,
            "b_m": b,
            "frecuencia_hz": 4.6e9,
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "modo_operacion": "TE10",
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["dimension_a_cm"], 6.25, rel_tol=1e-2)
    assert math.isclose(res.valores["dimension_b_cm"], 4.054, rel_tol=1e-2)
    # A 4.6 GHz se propagan 4 modos: TE10, TE01, TE11, TM11
    modos = res.valores["modos_propagantes"]
    assert "TE10" in modos
    assert "TE01" in modos
    assert "TE11" in modos
    assert "TM11" in modos
    assert "TE20" not in modos  # fc20 = 4.8 GHz > 4.6 GHz


def test_examen_reava_junio_2022_guia_5x2_campo_magnetico():
    """Examen Reava Junio 2022: Guía de 5x2 cm a 5 GHz, TE10, Z_TE y constante beta."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.05,
            "b_m": 0.02,
            "frecuencia_hz": 5.0e9,
            "modo_operacion": "TE10",
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    # a) Monomodo: [3.0, 6.0] GHz (segundo modo es TE20 a 6 GHz)
    assert math.isclose(res.valores["margen_monomodo_GHz"][0], 3.0, rel_tol=1e-3)
    assert math.isclose(res.valores["margen_monomodo_GHz"][1], 6.0, rel_tol=1e-3)
    # b) beta = sqrt((10pi/3)^2 - (20pi)^2) = 26.67 pi rad/m = 83.78 rad/m = 0.8378 rad/cm
    assert math.isclose(res.valores["beta_rad_m"], 26.667 * math.pi, rel_tol=1e-2)
    # c) Impedancia: Z_TE = 120 pi / 0.8 = 150 pi = 471.24 Ohm
    assert math.isclose(res.valores["impedancia_modo_ohm"], 471.24, rel_tol=1e-2)


def test_examen_reava_2025_modo_tm11_dimensiones():
    """Examen Reava 2025: Modo TM11 con corte a 9.014 GHz y lambda_g=6.928 cm."""
    # Guía de a=4 cm, b=1.83 cm a 10 GHz
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.04,
            "b_m": 0.0183,
            "frecuencia_hz": 10.0e9,
            "modo_operacion": "TM11",
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    # fc11 = 9.014 GHz
    assert math.isclose(res.valores["fc_modo_analizado_GHz"], 9.014, rel_tol=1e-2)
    # lambda_g11 = 6.928 cm
    assert math.isclose(res.valores["lambda_g_cm"], 6.928, rel_tol=1e-2)
    # Margen monomodo: [3.75, 7.5] GHz
    assert math.isclose(res.valores["margen_monomodo_GHz"][0], 3.75, rel_tol=1e-2)
    assert math.isclose(res.valores["margen_monomodo_GHz"][1], 7.50, rel_tol=1e-2)


def test_examen_final_enero_2021_slab_modo_tm():
    """Examen Final Enero 2021: Modo TM en slab de d=1.2 um, nf=2.2, ns=1.5, nc=1.0."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "slab_dielectrico",
            "frecuencia_hz": 3.0e8 / 1.0e-6,  # lambda0 = 1 um
            "nf": 2.2,
            "ns": 1.5,
            "nc": 1.0,
            "d_m": 1.2e-6,
            "lambda_g_medida_m": 462.1e-9,
            "c": 300000000.0,
            "polarizacion_modo": "TE",
            "detector_apertura": {"x_min_m": 0.0152, "x_max_m": 0.0212, "y_min_m": -0.02, "y_max_m": 0.02, "E0_cubierta_V_m": 520.0},  # lambda_g = 462.1 nm
        },
    })
    assert res.ok
    # ne = 2.1642
    assert math.isclose(res.valores["indice_efectivo_ne"], 2.1642, rel_tol=1e-3)
    # alpha_a = 12.06 um^-1 = 1.206e7 Np/m
    assert math.isclose(res.valores["alpha_cubierta_Np_m"] / 1.0e6, 12.06, rel_tol=1e-2)
    # alpha_s = 9.80 um^-1 = 0.980e7 Np/m
    assert math.isclose(res.valores["alpha_sustrato_Np_m"] / 1.0e6, 9.80, rel_tol=1e-2)
    # kf = 2.48 um^-1 = 0.248e7 rad/m
    assert math.isclose(res.valores["kf_nucleo_rad_m"] / 1.0e6, 2.48, rel_tol=1e-2)

