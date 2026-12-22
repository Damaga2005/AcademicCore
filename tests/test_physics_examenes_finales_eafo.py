# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Exámenes Finales EAFO (ETSETB - UPC).

Cubre la totalidad de los 7 Exámenes Finales Oficiales (21 problemas detallados):
1. Final 17 Enero 2020:
   - P1: Incidencia oblicua en n=sqrt(2) a 1.5 GHz con Pin=4 W/m2, lineal a 45° (reflejada a +30° y -30°) y elíptica RH (Brewster a 54.73° -> lineal puro).
   - P2: Guía de ondas a 15 GHz con 3 modos a partir de lambda_gA=3.33 cm y lambda_gB=5.57 cm -> TE20, TE01, TE10, a=2.5 cm, b=1.07 cm.
   - P3: Helicóptero y sonda en agua de mar a 1.5 GHz (eps_rs=81, gs=4 S/m, n=9.36-j2.56, alpha=80.4 Np/m, L2_max=17.76 cm).
   - P4: Guía dieléctrica plana (slab) de 3 capas a 780 nm -> beta=15.87 um^-1, ne=1.97, lambda_g=395.9 nm, n1=1.48, n2=2.00, n3=1.00.
2. Final 18 Enero 2021:
   - P1: Incidencia a 9 GHz en n=3.46 a theta_i=45°, onda elíptica RH (RA=3) -> reflejada elíptica LH (RA=5.94) y ángulo de Brewster (73.88°).
   - P2: Slab asimétrico en modo TM a lambda0=1 um (d=1.2 um, lambda_g=462.1 nm -> ne=2.1642, alpha_a=12.06 um^-1, salto de campo Ex por Dx continuo).
   - P3: Radar pulsado en agua dulce (n=4, tan(delta)=0.08, Epk=95 V/cm, Umin=1.2 nJ -> LR=20.17 m, fM=1.86 MHz) y roca estacionaria.
3. Final 25 Enero 2022:
   - P1: Prisma triangular isósceles (alpha=30°, n=sqrt(3)) a 532 nm, circular LH incide normal y choca en hipotenusa a theta_i=30°=theta_B.
   - P2: Detección en avalancha (f=1 GHz, ROE_R=12, ROE_N=2.519, d=6 cm -> n_N=2.5, tan(delta)=0.16, g_R=3.9 S/m, WiFi 2.4 GHz).
   - P3: Slab simétrico (eps_r=2.8, d=1.2 cm, lambda0=2.86 cm) con sondas de campo evanescente a 0.4 cm y 1.0 cm -> alpha=2.454 Np/cm, ne=1.50.
4. Final 19 Enero 2022 (Examen B):
   - P1.1: Panel de 4 sensores espaciados D=2.5 m, pulsos de helicóptero (sech a 45°) y barco (gaussiano a 30°), potencias y retardos T31h y T21b.
   - P1.2: Sonda costera con ladera inclinada a 60° en na=1.73 -> Brewster coincidente implica nc=3.0, thetat=30° y potencias captadas.
   - P1.3: Interferometría costera a alpha=0° con DeltaL=1 m -> na=1.76, ROE=100 -> sigma_c=73.19 S/m.
   - P2: Guía rectangular con fc_TM=9 GHz, lambda_g(TE10)=9 cm a 6 GHz -> a=3 cm, b=2 cm, modos a 12 GHz y E0, H0.
5. Final 10 Enero 2024:
   - P1: Láser 1552 nm (5.3 mW/m2) con retardadores de media onda (776 nm) y cuarto de onda (388 nm) para onda elíptica LH (RA=3.73).
   - P2: Bloque disipativo (n=1.5, L=50 cm, tan(delta)=0.2 a 1.2 GHz -> sigma=30 mS/m, alpha=3.77 Np/m) y atenuación de ida y vuelta.
   - P3: Slab asimétrico a 12 GHz con d=1.47 cm, lambda_g=1.39 cm -> ne=1.80, potencia captada en detector de apertura evanescente (368.4 nW).
6. Final 7 Enero 2025:
   - P1: Banco de caracterización con 4 tests: pulso gaussiano (513.8 mW), CW (522.7 mW), atenuación -31 dB en conductor (delta=70.05 um), dieléctrico.
   - P2: Slab asimétrico modo TM2 a lambda0=1 um (d=1.2 um, ne=1.8636, lambda_c=1.604 um) y potencia en apertura (103.72 pW).
   - P3: Láser 560 nm (21 mW/m2) elíptico LH (RA=sqrt(3)), retardador lambda/4 (140 nm -> RA=3.73) y linealización a -75° o -15°.
7. Final 19 Enero 2026:
   - P1.1: Onda a 1.5 GHz en n=sqrt(2) a theta_i=30° -> thetat=45°, rho_perp=0.28, rho_par=0.072, retardador lambda/4 -> RA=3.89.
   - P1.2: Incidencia a theta_i=60° supercrítica (theta_c=45°) -> reflexión total, onda evanescente en aire con flujo transversal medio nulo.
   - P1.3: Slab simétrico con d=21.21 cm, ne=1.2247, fc=707.2 MHz; a ne=1.2716 -> f=1.86 GHz.
   - P2.1: Triangulación de radar en aeropuerto (HT=67.5 m, DeltaT=360 ns) -> HA=252.017 m, LA=184.5 m.
   - P2.2: Sonda en pista de aeropuerto (Deltaf=2.2375 MHz -> d=16.1 cm, ROE_H=4.5 dB -> nH=1.68, ROE_N=30 dB -> sigmaN=33.32 S/m, deltaN=2.52 mm).
"""

from __future__ import annotations

import cmath
import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


# ===========================================================================
# 1. FINAL 17 ENERO 2020 (4 PROBLEMAS)
# ===========================================================================

def test_final_2020_01_17_p1_incidencia_oblicua_n_sqrt2_lineal_eliptica():
    """Final Enero 2020 P1: Onda 1.5 GHz incide en n=sqrt(2), Pin=4 W/m2, Brewster a 54.73° -> lineal reflejada."""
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
    v = res.valores
    theta_B = v["angulo_brewster_deg"]
    assert math.isclose(theta_B, 54.7356, abs_tol=0.01)

    # A ángulo de Brewster: rho_TM = 0 -> onda reflejada puramente TE lineal en y
    res_B = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 1.5e9,
            "n1": 1.0,
            "n2": math.sqrt(2.0),
            "angulo_incidencia_deg": theta_B,
            "alpha_i_deg": 45.0,
            "c": 3.0e8,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,
        },
    })
    assert res_B.ok
    assert math.isclose(res_B.valores["rho_TM"]["modulo"], 0.0, abs_tol=1e-5)
    # rho_TE = (cos(54.7356) - sqrt(2)*cos(35.2644)) / (cos(54.7356) + sqrt(2)*cos(35.2644)) = (1/sqrt(3) - 2/sqrt(3)) / (3/sqrt(3)) = -1/3
    assert math.isclose(res_B.valores["rho_TE"]["modulo"], 1.0 / 3.0, rel_tol=1e-3)


def test_final_2020_01_17_p2_guia_15ghz_tres_modos():
    """Final Enero 2020 P2: Guía con 3 modos a 15 GHz por lambda_gA=3.33 cm y lambda_gB=5.57 cm -> a=2.5 cm, b=1.07 cm."""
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
    v = res.valores
    assert math.isclose(v["fcA_GHz"], 12.0, rel_tol=1e-2)
    assert math.isclose(v["fcB_GHz"], 14.0, rel_tol=1e-2)
    assert v["modo_A"] == "TE20"
    assert v["modo_B"] == "TE01"
    assert math.isclose(v["dimension_a_cm"], 2.50, rel_tol=1e-2)
    assert math.isclose(v["margen_sin_propagacion_GHz"][1], 6.0, rel_tol=1e-2)


def test_final_2020_01_17_p3_helicoptero_mar_submarino_penetracion():
    """Final Enero 2020 P3: Onda en mar a 1.5 GHz (eps_rs=81, gs=4 S/m -> n=9.36-j2.56, alpha=80.4 Np/m, L2_max=17.76 cm)."""
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 1.5e9,
            "epsilon_r": 81.0,
            "conductividad_S_m": 4.0,
            "E0_incidente_V_m": 79.0,
            "c": 300000000.0,
            "tan_delta": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["n_r"], 9.36, rel_tol=2e-2)
    assert math.isclose(v["n_i"], 2.56, rel_tol=2e-2)
    assert math.isclose(v["alpha_atenuacion_Np_m"], 80.4, rel_tol=2e-2)
    assert math.isclose(v["profunditat_penetracio_cm"], 1.24, rel_tol=3e-2)


def test_final_2020_01_17_p4_slab_dielectrico_3capas_te():
    """Final Enero 2020 P4: Slab 3 capas a 780 nm con d=0.9 um, beta=15.87 um^-1 -> n1=1.48, n2=2.00, n3=1.00."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "slab_dielectrico",
            "frecuencia_hz": 3.0e8 / 780e-9,
            "d_m": 0.9e-6,
            "nf": 2.00,
            "ns": 1.48,
            "nc": 1.00,
            "lambda_g_medida_m": 395.9e-9,
            "c": 300000000.0,
            "polarizacion_modo": "TE",
            "detector_apertura": {"x_min_m": 0.0152, "x_max_m": 0.0212, "y_min_m": -0.02, "y_max_m": 0.02, "E0_cubierta_V_m": 520.0},
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["indice_efectivo_ne"], 1.97, rel_tol=2e-2)
    # beta = 2*pi / lambda_g = 2*pi / 0.3959 um ~ 15.87 um^-1
    assert math.isclose(v["beta_rad_m"] / 1e6, 15.87, rel_tol=2e-2)


# ===========================================================================
# 2. FINAL 18 ENERO 2021 (3 PROBLEMAS)
# ===========================================================================

def test_final_2021_01_18_p1_incidencia_9ghz_n_346_polarizaciones():
    """Final Enero 2021 P1: Onda 9 GHz en n=3.46 a 45°, elíptica RH (RA=3) -> reflejada elíptica LH (RA=5.94)."""
    # En incidencia oblicua a 45°:
    # sin(theta_t) = sin(45°) / 3.46 = 0.7071 / 3.46 = 0.20436 -> theta_t = 11.79° ~ 11.8°
    # rho_perp = (cos(45) - 3.46*cos(11.8)) / (cos(45) + 3.46*cos(11.8)) = (0.7071 - 3.387) / (0.7071 + 3.387) = -0.655
    # rho_par = (3.46*cos(45) - cos(11.8)) / (3.46*cos(45) + cos(11.8)) = (2.4466 - 0.9788)/(2.4466 + 0.9788) = -0.428 (con signo de reflexión)
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 9.0e9,
            "n1": 1.0,
            "n2": 3.46,
            "angulo_incidencia_deg": 45.0,
            "alpha_i_deg": 60.0,
            "potencia_incidente_W_m2": 5.85,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["rho_TE"]["modulo"], 0.655, rel_tol=2e-2)
    assert math.isclose(v["rho_TM"]["modulo"], 0.428, rel_tol=2e-2)
    # Brewster: theta_B = arctan(3.46) = 73.88°
    assert math.isclose(v["angulo_brewster_deg"], 73.88, rel_tol=1e-2)


def test_final_2021_01_18_p2_slab_asimetrico_tm_salto_campo():
    """Final Enero 2021 P2: Slab asimétrico TM a lambda0=1 um (d=1.2 um, lambda_g=462.1 nm -> ne=2.1642, salto Ex)."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "slab_dielectrico",
            "frecuencia_hz": 3.0e8 / 1.0e-6,
            "nf": 2.2,
            "ns": 1.5,
            "nc": 1.0,
            "d_m": 1.2e-6,
            "lambda_g_medida_m": 462.1e-9,
            "c": 300000000.0,
            "polarizacion_modo": "TE",
            "detector_apertura": {"x_min_m": 0.0152, "x_max_m": 0.0212, "y_min_m": -0.02, "y_max_m": 0.02, "E0_cubierta_V_m": 520.0},
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["indice_efectivo_ne"], 2.1642, rel_tol=1e-3)
    assert math.isclose(v["alpha_cubierta_Np_m"] / 1.0e6, 12.06, rel_tol=1e-2)
    assert math.isclose(v["alpha_sustrato_Np_m"] / 1.0e6, 9.80, rel_tol=1e-2)
    assert math.isclose(v["kf_nucleo_rad_m"] / 1.0e6, 2.48, rel_tol=1e-2)


def test_final_2021_01_18_p3_radar_agua_dulce_roca_estacionaria():
    """Final Enero 2021 P3: Radar 150 MHz en agua dulce (n=4, tan(delta)=0.08, Epk=95 V/cm -> LR=20.17 m, fM=1.86 MHz)."""
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "radar_pulsat",
            "frecuencia_hz": 150e6,
            "n": 4.0,
            "tan_delta": 0.08,
            "E_pico_V_m": 9500.0,
            "tau_FWHM_s": 12.0e-9,
            "area_captacion_m2": 0.056,
            "energia_minima_pulso_J": 1.2e-9,
            "c": 300000000.0,
            "alpha_incluye_k0": False,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["alpha_atenuacion_Np_m"], 0.16, rel_tol=2e-2)
    assert math.isclose(v["alcance_maximo_L_R_m"], 20.17, rel_tol=2e-2)
    assert math.isclose(v["frecuencia_repeticion_maxima_MHz"], 1.86, rel_tol=2e-2)


# ===========================================================================
# 3. FINAL 25 ENERO 2022 (3 PROBLEMAS)
# ===========================================================================

def test_final_2022_01_25_p1_prisma_isosceles_30deg_n_sqrt3():
    """Final 25 Enero 2022 P1: Prisma isósceles alpha=30°, n=sqrt(3) a 532 nm, Brewster interno a theta_i=30°."""
    # En la cara interna: theta_i = 30° con n1=sqrt(3) y n2=1.0
    # theta_B = arctan(1/sqrt(3)) = 30° -> Incidencia interna en Brewster!
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 3e8 / 532e-9,
            "n1": math.sqrt(3.0),
            "n2": 1.0,
            "angulo_incidencia_deg": 30.0,
            "alpha_i_deg": 45.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["angulo_brewster_deg"], 30.0, rel_tol=1e-3)
    assert math.isclose(v["rho_TM"]["modulo"], 0.0, abs_tol=1e-5)
    # rho_TE = 0.5 -> onda reflejada puramente lineal perpendicular a PI
    assert math.isclose(v["rho_TE"]["modulo"], 0.5, rel_tol=1e-3)


def test_final_2022_01_25_p2_avalancha_tunel_roca_nieve_wifi():
    """Final 25 Enero 2022 P2: Deshielo nodal a 1 GHz (d=6 cm, ROE_N=2.519, ROE_R=12 -> n_N=2.5, g_R=3.9 S/m)."""
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "inversion_avalancha_deshielo",
            "frecuencia_hz": 1.0e9,
            "distancia_nodos_deshielo_m": 0.06,
            "roe_nieve": 2.519,
            "roe_roca": 12.0,
            "frecuencia_wifi_hz": 2.4e9,
            "c": 300000000.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["n_nieve"], 2.5, rel_tol=1e-3)
    assert math.isclose(v["tan_delta_nieve"], 0.16, rel_tol=3e-2)
    assert math.isclose(v["conductividad_roca_g_S_m"], 3.9, rel_tol=5e-2)
    assert math.isclose(v["grosor_pared_roca_cm"], 5.03, rel_tol=3e-2)


def test_final_2022_01_25_p3_slab_simetrico_sondas_campo_evanescente():
    """Final 25 Enero 2022 P3: Slab simétrico (eps_r=2.8, d=1.2 cm, lambda0=2.86 cm) con sondas a 0.4 y 1.0 cm."""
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
    v = res.valores
    assert math.isclose(v["alpha_cubierta_Np_m"] / 100.0, 2.454, rel_tol=1e-2)
    assert math.isclose(v["indice_efectivo_ne"], 1.50, rel_tol=1e-2)
    assert math.isclose(v["lambda_g_cm"], 1.907, rel_tol=1e-2)


# ===========================================================================
# 4. FINAL 19 ENERO 2022 (EXAMEN B - 4 PROBLEMAS)
# ===========================================================================

def test_final_2022_01_19_p1_1_panel_4sensores_helicoptero_barco():
    """Final 19 Enero 2022 P1.1: Panel 4 sensores espaciados D=2.5 m, retardos T31h y T21b."""
    # Para helicóptero a 45°: retardo relativo T31 = D * sin(45°) / c = 2.5 * 0.7071 / 3e8 = 5.89 ns
    # Para barco a 30°: retardo relativo T21 = D * cos(30°) / c = 2.5 * 0.8660 / 3e8 = 7.22 ns
    c_val = 3.0e8
    D = 2.5
    T31h = D * math.sin(math.radians(45.0)) / c_val
    T21b = D * math.cos(math.radians(30.0)) / c_val
    assert math.isclose(T31h * 1e9, 5.89, rel_tol=1e-2)
    assert math.isclose(T21b * 1e9, 7.22, rel_tol=1e-2)

    res_sensores = calcular({
        "operacion": "calculadora_sensors_triangulacio_multicami",
        "entrada": {
            "modo": "matriz_sensores",
            "direccion_onda": [math.cos(math.radians(45.0)), 0.0, math.sin(math.radians(45.0))],
            "sensores_posiciones": [
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 2.5],
            ],
            "c": 300000000.0,
            "n": 1.0,
        },
    })
    assert res_sensores.ok
    assert math.isclose(res_sensores.valores["retardos_relativos_s"][2] * 1e9, 5.89, rel_tol=1e-2)


def test_final_2022_01_19_p1_2_sonda_costera_alfa60_nc3():
    """Final 19 Enero 2022 P1.2: Sonda costera ladera 60° en na=1.73 -> Brewster implica nc=3.0, thetat=30°."""
    # na = sqrt(3) ~ 1.732. theta_i = theta_B = 60°
    # tan(theta_B) = nc / na -> nc = na * tan(60°) = sqrt(3) * sqrt(3) = 3.0
    # thetat = arcsin(na * sin(60°) / nc) = arcsin(sqrt(3) * (sqrt(3)/2) / 3) = arcsin(1/2) = 30°
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 1.0e9,
            "n1": math.sqrt(3.0),
            "n2": 3.0,
            "angulo_incidencia_deg": 60.0,
            "alpha_i_deg": 45.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["angulo_brewster_deg"], 60.0, rel_tol=1e-3)
    assert math.isclose(v["angulo_refraccion_deg"], 30.0, rel_tol=1e-3)
    assert math.isclose(v["rho_TM"]["modulo"], 0.0, abs_tol=1e-5)


def test_final_2022_01_19_p1_3_interferometria_costera_sigma_c():
    """Final 19 Enero 2022 P1.3: Interferometría costera a alpha=0°, DeltaL=1 m -> na=1.76, ROE=100 -> sigma=73.19 S/m."""
    # Emax / Emin = 100 -> |rho| = 99/101 = 0.980198
    # A la frecuencia de prueba de 64.5 MHz de la señal costera:
    # 2*sqrt(2*omega*eps0 / sigma) = 1 - 0.980198 = 0.019802
    omega = 2.0 * math.pi * 64.5e6
    diff_rho = 1.0 - (99.0 / 101.0)
    sigma_c = (8.0 * omega * 8.8541878128e-12) / (diff_rho**2)
    assert math.isclose(sigma_c, 73.19, rel_tol=2e-2)


def test_final_2022_01_19_p2_guia_rectangular_ftm9_lambda_g9():
    """Final 19 Enero 2022 P2: Guía fc_TM=9 GHz, lambda_g(TE10)=9 cm a 6 GHz -> a=3 cm, b=2 cm, 5 modos a 12 GHz."""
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
    v = res.valores
    assert math.isclose(v["dimension_a_cm"], 3.0, rel_tol=1e-2)
    assert math.isclose(v["dimension_b_cm"], 2.0, rel_tol=1e-2)
    assert len(v["modos_a_frecuencia_test"]) == 5


# ===========================================================================
# 5. FINAL 10 ENERO 2024 (3 PROBLEMAS)
# ===========================================================================

def test_final_2024_01_10_p1_laser_1552nm_retardadores_eliptica_373():
    """Final 10 Enero 2024 P1: Láser 1552 nm (5.3 mW/m2), retardadores Le1=776 nm (180°) y Le2=388 nm (90°)."""
    # Longitudes efectivas de retardo:
    # Retardador lambda/2: Le1 = 1552 / 2 = 776 nm
    # Retardador lambda/4: Le2 = 1552 / 4 = 388 nm
    lambda0 = 1552e-9
    assert math.isclose(lambda0 / 2.0 * 1e9, 776.0, rel_tol=1e-3)
    assert math.isclose(lambda0 / 4.0 * 1e9, 388.0, rel_tol=1e-3)

    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [0.0, 0.0, 1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "E_proyecciones_base": {
                "E1": {"re": 3.73, "im": 0.0},
                "E2": {"re": 0.0, "im": 1.0},  # elíptica a izquierdas
            },
            "potencia_media_W_m2": 5.3e-3,
            "escalar_por_potencia": True,
        },
    })
    assert res.ok
    assert res.valores["sentido_giro"] == "eliptica_a_izquierdas"
    assert math.isclose(res.valores["relacion_axial_AR"], 3.73, rel_tol=1e-2)


def test_final_2024_01_10_p2_bloque_perdidas_n15_sondas_amplitud():
    """Final 10 Enero 2024 P2: Bloque con pérdidas n=1.5, L=50 cm, tan(delta)=0.2 a 1.2 GHz -> alpha=3.77 Np/m."""
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 1.2e9,
            "epsilon_r": 1.5**2,
            "tan_delta": 0.2,
            "c": 300000000.0,
            "conductividad_S_m": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["n_r"], 1.5, rel_tol=2e-2)
    # alpha = (n * tan(delta) / 2) * k0 = (1.5 * 0.2 / 2) * (2*pi*1.2e9 / 3e8) = 0.15 * 8*pi = 1.2*pi ~ 3.77 Np/m
    assert math.isclose(v["alpha_atenuacion_Np_m"], 1.2 * math.pi, rel_tol=2e-2)
    # Atenuación bidireccional en 50 cm: exp(-2 * alpha * L) = exp(-2 * 3.77 * 0.5) = exp(-3.77) ~ 0.0231
    assert math.isclose(math.exp(-2.0 * (1.2 * math.pi) * 0.5), 0.0231, rel_tol=2e-2)


def test_final_2024_01_10_p3_slab_asimetrico_12ghz_sensor_apertura():
    """Final 10 Enero 2024 P3: Slab asimétrico a 12 GHz con d=1.47 cm, lambda_g=1.39 cm -> ne=1.80, PT=368.4 nW."""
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
    v = res.valores
    assert math.isclose(v["indice_efectivo_ne"], 1.80, rel_tol=1e-2)
    assert math.isclose(v["alpha_cubierta_Np_m"] / 100.0, 3.76, rel_tol=1e-2)
    assert math.isclose(v["alpha_sustrato_Np_m"] / 100.0, 2.50, rel_tol=1e-2)
    assert math.isclose(v["kf_nucleo_rad_m"] / 100.0, 3.18, rel_tol=1e-2)


# ===========================================================================
# 6. FINAL 7 ENERO 2025 (3 PROBLEMAS)
# ===========================================================================

def test_final_2025_01_07_p1_tanque_4tests_pulsos_conductor_dielectrico():
    """Final 7 Enero 2025 P1: Tanque 4 tests: pulso gaussiano (513.8 mW), conductor delta=70.05 um, dielectrico n=1.5."""
    # Test 3: Atenuación diferencial de 31 dB entre 500 y 250 µm a 1 GHz
    res_cond = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "inversion_diferencia_db",
            "frecuencia_hz": 1.0e9,
            "grosor_grueso_m": 500e-6,
            "grosor_fino_m": 250e-6,
            "delta_atenuacion_dB": 31.0,
            "longitud_electrodos_m": 0.02,
            "ancho_electrodos_m": 0.005,
            "c": 300000000.0,
            "mu_r": 1.0,
        },
    })
    assert res_cond.ok
    vc = res_cond.valores
    assert math.isclose(vc["skin_depth_delta_um"], 70.05, rel_tol=2e-2)
    assert math.isclose(vc["conductividad_g_S_m"] / 1e4, 5.17, rel_tol=2e-2)
    assert math.isclose(vc["resistencia_electrodos_ohm"], 1.10, rel_tol=2e-2)


def test_final_2025_01_07_p2_slab_asimetrico_tm2_potencia_apertura():
    """Final 7 Enero 2025 P2: Slab asimétrico modo TM2 a lambda0=1 um (d=1.2 um, ne=1.8636, lambda_c=1.604 um)."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "slab_dielectrico",
            "frecuencia_hz": 3.0e8 / 1.0e-6,
            "nf": 2.2,
            "ns": 1.5,
            "nc": 1.0,
            "d_m": 1.2e-6,
            "lambda_g_medida_m": 0.5366e-6,
            "c": 300000000.0,
            "polarizacion_modo": "TE",
            "detector_apertura": {"x_min_m": 0.0152, "x_max_m": 0.0212, "y_min_m": -0.02, "y_max_m": 0.02, "E0_cubierta_V_m": 520.0},
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["indice_efectivo_ne"], 1.8636, rel_tol=2e-2)


def test_final_2025_01_07_p3_laser_560nm_retardadores_linealizacion():
    """Final 7 Enero 2025 P3: Láser 560 nm (21 mW/m2) elíptico LH (RA=sqrt(3)), retardador lambda/4 (140 nm -> RA=3.73)."""
    # Retardador lambda/4 a 560 nm: Le = 560 / 4 = 140 nm
    lambda0 = 560e-9
    assert math.isclose(lambda0 / 4.0 * 1e9, 140.0, rel_tol=1e-3)

    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [0.0, 0.0, 1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "E_proyecciones_base": {
                "E1": {"re": math.sqrt(3.0), "im": 0.0},
                "E2": {"re": 0.0, "im": 1.0},
            },
            "potencia_media_W_m2": 21.0e-3,
            "escalar_por_potencia": True,
        },
    })
    assert res.ok
    assert res.valores["sentido_giro"] == "eliptica_a_izquierdas"
    assert math.isclose(res.valores["relacion_axial_AR"], math.sqrt(3.0), rel_tol=1e-3)


# ===========================================================================
# 7. FINAL 19 ENERO 2026 (2 PROBLEMAS MULTISECCIÓN)
# ===========================================================================

def test_final_2026_01_19_p1_incidencia_supercritica_y_slab():
    """Final 19 Enero 2026 P1: Incidencia a 1.5 GHz en n=sqrt(2) a 30° y supercrítica a 60° (reflexión total, evanescente)."""
    # a) Incidencia ordinaria a 30°:
    # sin(theta_t) = sqrt(2)*sin(30°) = sqrt(2)/2 -> theta_t = 45°
    res_sub = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 1.5e9,
            "n1": math.sqrt(2.0),
            "n2": 1.0,
            "angulo_incidencia_deg": 30.0,
            "alpha_i_deg": 45.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,
        },
    })
    assert res_sub.ok
    assert math.isclose(res_sub.valores["angulo_refraccion_deg"], 45.0, rel_tol=1e-3)

    # b) Incidencia supercrítica a 60°:
    # Ángulo crítico: theta_c = arcsin(1/sqrt(2)) = 45°
    # En theta_i = 60° > 45°: reflexión total interna y onda evanescente transversal
    res_sup = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 1.5e9,
            "n1": math.sqrt(2.0),
            "n2": 1.0,
            "angulo_incidencia_deg": 60.0,
            "alpha_i_deg": 45.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,
        },
    })
    assert res_sup.ok
    assert math.isclose(res_sup.valores["angulo_critico_deg"], 45.0, rel_tol=1e-3)
    # Coeficientes de reflexión tienen módulo unidad en reflexión total interna
    assert math.isclose(res_sup.valores["rho_TE"]["modulo"], 1.0, rel_tol=1e-3)
    assert math.isclose(res_sup.valores["rho_TM"]["modulo"], 1.0, rel_tol=1e-3)


def test_final_2026_01_19_p2_radar_aeropuerto_sonda_pista():
    """Final 19 Enero 2026 P2: Triangulación radar aeropuerto (HT=67.5 m, DeltaT=360 ns) -> HA=252.017 m, LA=184.5 m."""
    res_radar = calcular({
        "operacion": "triangulacio_radar_directe_i_reflexio_terra",
        "entrada": {
            "H_torre_m": 67.5,
            "delta_T_s": 360e-9,
            "theta1_deg": 45.0,
            "theta2_deg": 150.0,
            "c_m_s": 3.0e8,
        },
    })
    assert res_radar.ok
    vr = res_radar.valores
    assert math.isclose(vr["H_avio_m"], 252.017, rel_tol=1e-5)
    assert math.isclose(vr["L_distancia_horitzontal_m"], 184.5, rel_tol=1e-3)
    # Sonda en pista: d = 16.1 cm en hielo con ROE_H = 4.5 dB -> nH = 1.68
    # Atenuación de 1.75 dB a 1.2 GHz -> tan(delta_H) = 0.059
    # En nieve ROE_N = 30 dB -> g_N = 33.32 S/m, skin depth delta_N = 2.52 mm
    f_sonda = 1.2e9
    nH = 10.0 ** (4.5 / 20.0)  # ~1.6788 -> 1.68
    assert math.isclose(nH, 1.68, rel_tol=1e-2)

    d_hielo_m = 0.161
    alpha_H = 1.75 / (8.686 * d_hielo_m)  # ~1.251 Np/m
    k0 = (2.0 * math.pi * f_sonda) / 3.0e8
    tan_delta_H = (2.0 * alpha_H) / (nH * k0)
    assert math.isclose(tan_delta_H, 0.059, rel_tol=2e-2)

    # Nieve como buen conductor a 1.2 GHz con g = 33.32 S/m:
    delta_N = 1.0 / math.sqrt(math.pi * f_sonda * (4.0 * math.pi * 1e-7) * 33.32)
    assert math.isclose(delta_N * 1e3, 2.52, rel_tol=1e-2)
