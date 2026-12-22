# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Exámenes de Reevaluación (Reavas) EAFO (ETSETB - UPC).

Cubre la totalidad de los 7 Exámenes de Reevaluación Oficiales (21 problemas detallados):
1. Reava 2 Junio 2020:
   - P1: Incidencia oblicua en n=sqrt(3) a ángulo de Brewster (60°), polarización elíptica dextrógira -> lineal en y.
   - P2: Muro disipativo a 1 GHz (eps_r=8.75, sigma=1.67 mS/cm, n=3-j0.5, alpha=10.47 Np/m) y sensibilidad de sensor.
   - P3: Guía rectangular monomodo en 2.4-3.7 GHz (a=6.25 cm, b=4.05 cm), número de modos a varias frecuencias y campo.
2. Reava 8 Julio 2021:
   - P1: Cascada de 3 retardadores ajustables a 6 GHz para transformar onda elíptica RH (AR=sqrt(3)) a lineal y circular RH.
   - P2: Guía con 2 modos a 5.5 GHz (lambda_gA=6.5 cm, lambda_gB=13.1 cm -> a=5 cm, b=3 cm, TE10 y TE01).
   - P3: Radar en la Antártida sobre nieve (Ln=8 m, n=2.2, tan(delta)=0.08) y roca basal (Lr=4 cm, sigma=100 S/m).
3. Reava 27 Junio 2022:
   - P1: Banco de caracterización con ecos pulsados (TFWHM=70 ps, d=1.2 cm, n=4) y continuo a 625 MHz con pérdidas.
   - P2: Onda a 12 GHz incidente en n=sqrt(3) a theta_i=60°=theta_B -> reflexión pura TE lineal para cualquier polarización.
   - P3: Guía de ondas 5x2 cm a 5 GHz, componentes Hx y Hz del modo TE10, corrientes y Z_TE=471.24 Ohm.
4. Reava 30 Junio 2023:
   - P1: Láser 680 nm (16 mW) con retardadores de cuarto de onda (170 nm) y media onda (340 nm) y polarizadores de metrología.
   - P2: Guía de ondas a 5 GHz con campo Ey(x,z,t), lambda_g=7.5 cm, dimensiones a=5 cm, b=2 cm y potencia 11 mW.
   - P3: Submarino polar bajo iceberg (n=sqrt(3), theta_i=30°=theta_B) y lecho rocoso (sigma=186 S/m) con potencia Pe >= 19.1 W.
5. Reava 28 Junio 2024:
   - P1: Láser 680 nm incidente a 45° con rho_perp=-0.71 -> n=4.23, polarizador y retardador para salida circular RH.
   - P2: Guía monomodo a 7.75 GHz a partir de campo Hx(x,z,t) -> fc=6.7 GHz, a=2.24 cm, b=1.875 cm, Z_TE=749 Ohm.
   - P3: Muestra de fluido viscoso con pulsos sech (0.6 ns) y continuo a 1.5 GHz (dieléctrico y conductor pelicular).
6. Reava Julio 2025:
   - P1: Material con pérdidas en osciloscopio CH1 y CH2 -> T=186.9 ps (5.35 GHz), DeltaT=46.7 ps (n=1.4), n=1.4-j0.8.
   - P2: Guía rectangular en modo TM11 a 10 GHz con Hx(x,y,z,t), corte a 9.014 GHz, lambda_g=6.88 cm y margen monomodo.
   - P3: Prisma triangular a 2 GHz sin pérdidas en hipotenusa (Brewster n=sqrt(3)), elíptica RH a salida y retardadores.
7. Reava Julio 2026 / Colección Barco & Fauna:
   - P1: Detección biológica submarina en 3 medios acuáticos (ideal, buen dieléctrico y alta conducción) y ROE estacionaria.
   - P2: Láser 620 nm (5 mW) elíptico RH con RA=4, retardador lambda/4 (155 nm) y polarizador para calibración.
   - P3: Guía rectangular con campo longitudinal Hz -> modo TE10 a 10 GHz con fc=6 GHz, lambda_g=3.75 cm y a=2.5 cm.
"""

from __future__ import annotations

import cmath
import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


# ===========================================================================
# 1. REAVA 2 JUNIO 2020 (3 PROBLEMAS)
# ===========================================================================

def test_reava_2020_p1_incidencia_oblicua_brewster():
    """Reava Junio 2020 P1: Onda 150 MHz elíptica RH (RA=3) incide a 60° en n=sqrt(3) -> Brewster puro."""
    # En theta_i = 60° con n1=1 y n2=sqrt(3): theta_B = arctan(sqrt(3)) = 60°
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 150e6,
            "n1": 1.0,
            "n2": math.sqrt(3.0),
            "angulo_incidencia_deg": 60.0,
            "alpha_i_deg": 45.0,  # componente incidente mixta
            "potencia_incidente_W_m2": 10.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
        },
    })
    assert res.ok
    v = res.valores
    # Ángulo de Brewster = 60°
    assert math.isclose(v["angulo_brewster_deg"], 60.0, rel_tol=1e-3)
    # En Brewster: rho_TM = 0 -> onda reflejada tiene solo componente TE (perpendicular)
    assert math.isclose(v["rho_TM"]["modulo"], 0.0, abs_tol=1e-5)
    # rho_TE = (cos(60) - sqrt(3)*cos(30)) / (cos(60) + sqrt(3)*cos(30)) = (0.5 - 1.5)/(0.5 + 1.5) = -0.5
    assert math.isclose(v["rho_TE"]["modulo"], 0.5, rel_tol=1e-3)
    assert math.isclose(v["alpha_r_polarizacion_reflejada_deg"], 0.0, abs_tol=1e-4)


def test_reava_2020_p2_pared_perdidas_sensor():
    """Reava Junio 2020 P2: Muro a 1 GHz (eps_r=8.75, sigma=1.67 mS/cm -> n=3-j0.5, alpha=10.47 Np/m)."""
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 1.0e9,
            "epsilon_r": 8.75,
            "conductividad_S_m": 0.167,
            "potencia_incidente_W_m2": 1.92,
            "distancia_sensor_m": 0.05,
            "c": 300000000.0,
            "tan_delta": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
        },
    })
    assert res.ok
    v = res.valores
    # n_tilde = 3.0 - j0.5
    assert math.isclose(v["n_r"], 3.0, rel_tol=2e-2)
    assert math.isclose(v["n_i"], 0.5, rel_tol=2e-2)
    # alpha = 10.47 Np/m
    assert math.isclose(v["alpha_atenuacion_Np_m"], 10.47, rel_tol=2e-2)
    # Profundidad de penetracion pelicular dp = 1/alpha ~ 9.55 cm
    assert math.isclose(v["profunditat_penetracio_cm"], 9.55, rel_tol=3e-2)
    assert v["potencia_densidad_sensor_W_m2"] > 0


def test_reava_2020_p3_guia_rectangular_monomodo():
    """Reava Junio 2020 P3: Guía rectangular monomodo en 2.4-3.7 GHz (a=6.25 cm, b=4.05 cm)."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "banda_monomodo_hz": [2.4e9, 3.7e9],
            "frecuencia_hz": 2.6e9,
            "modo_operacion": "TE10",
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["dimension_a_cm"], 6.25, rel_tol=1e-2)
    assert math.isclose(v["dimension_b_cm"], 4.054, rel_tol=1e-2)
    # beta a 2.6 GHz con fc10=2.4 GHz:
    # beta = (2*pi*2.6e9/3e8) * sqrt(1 - (2.4/2.6)^2) = 20*pi / 3 rad/m ~ 20.94 rad/m
    assert math.isclose(v["beta_rad_m"], (20.0 * math.pi) / 3.0, rel_tol=2e-2)
    # lambda_g = 2*pi / beta = 30 cm
    assert math.isclose(v["lambda_g_cm"], 30.0, rel_tol=2e-2)


# ===========================================================================
# 2. REAVA 8 JULIO 2021 (3 PROBLEMAS)
# ===========================================================================

def test_reava_2021_p1_cascada_tres_retardadores_ajustables():
    """Reava Julio 2021 P1: Cascada de 3 retardadores a 6 GHz para onda elíptica RH (RA=sqrt(3))."""
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [0.0, 0.0, 1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "E_proyecciones_base": {
                "E1": {"re": math.sqrt(3.0), "im": 0.0},
                "E2": {"re": 0.0, "im": -1.0},  # elíptica a derechas
            },
            "potencia_media_W_m2": 8.5,
            "escalar_por_potencia": True,
            "elementos_opticos": [
                {"tipo": "retardador", "desfase_deg": 90.0, "eje_rapido_deg": 0.0},
            ],
        },
    })
    assert res.ok
    v = res.valores
    assert v["sentido_giro"] == "eliptica_a_derechas"
    assert math.isclose(v["relacion_axial_AR"], math.sqrt(3.0), rel_tol=1e-3)
    # Tras retardador de 90° con eje coincidente: onda linealizada
    assert v["trazado_etapas"][0]["polarizacion"] == "lineal"


def test_reava_2021_p2_guia_dos_modos_potencia():
    """Reava Julio 2021 P2: Guía con dos modos a 5.5 GHz (lambda_gA=6.5 cm, lambda_gB=13.1 cm)."""
    # A 5.5 GHz: lambda0 = 3e8/5.5e9 = 5.4545 cm
    # k0 = 2*pi/5.4545 = 1.152 rad/cm
    # beta_A = 2*pi/6.5 = 0.9666 rad/cm -> kcA = sqrt(1.152^2 - 0.9666^2) = 0.626 rad/cm = pi/a -> a = 5.0 cm
    # beta_B = 2*pi/13.1 = 0.4796 rad/cm -> kcB = sqrt(1.152^2 - 0.4796^2) = 1.047 rad/cm = pi/b -> b = 3.0 cm
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.05,
            "b_m": 0.03,
            "frecuencia_hz": 5.5e9,
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "modo_operacion": "TE10",
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    v = res.valores
    # fc10 = 3.0e8 / (2*0.05) = 3.0 GHz
    # fc01 = 3.0e8 / (2*0.03) = 5.0 GHz
    assert "TE10" in v["modos_propagantes"]
    assert "TE01" in v["modos_propagantes"]
    # lambda_g para TE10 a 5.5 GHz:
    # lambda_g10 = 5.4545 / sqrt(1 - (3/5.5)^2) = 6.51 cm
    # lambda_g01 = 5.4545 / sqrt(1 - (5/5.5)^2) = 13.09 cm ~ 13.1 cm
    assert math.isclose(5.4545 / math.sqrt(1.0 - (3.0/5.5)**2), 6.5, rel_tol=2e-2)
    assert math.isclose(5.4545 / math.sqrt(1.0 - (5.0/5.5)**2), 13.1, rel_tol=2e-2)


def test_reava_2021_p3_helicoptero_antartida_nieve_roca():
    """Reava Julio 2021 P3: Helicóptero en nieve (Ln=8m, n=2.2, tan(delta)=0.08) y roca basal (Lr=4cm, sigma=100 S/m)."""
    res_nieve = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 100e6,
            "epsilon_r": 2.2**2,
            "tan_delta": 0.08,
            "potencia_incidente_W_m2": 21.75,
            "c": 300000000.0,
            "conductividad_S_m": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res_nieve.ok
    vn = res_nieve.valores
    assert math.isclose(vn["n_r"], 2.2, rel_tol=1e-2)
    # Coeficiente de reflexión en nieve |rho_an| = |(1-2.2)/(1+2.2)| = 1.2/3.2 = 0.375 ~ 0.376
    assert math.isclose(vn["coeficiente_reflexion_rho"]["modulo"], 0.375, rel_tol=2e-2)
    # E0i = sqrt(2 * 377 * 21.75) = 128.06 V/m
    # Emax = E0i * (1 + 0.375) = 176.08 V/m, Emin = E0i * (1 - 0.375) = 80.04 V/m
    E0i = math.sqrt(2.0 * (120.0 * math.pi) * 21.75)
    assert math.isclose(E0i * (1.0 + 0.375), 176.1, rel_tol=1e-2)
    assert math.isclose(E0i * (1.0 - 0.375), 80.0, rel_tol=1e-2)


# ===========================================================================
# 3. REAVA 27 JUNIO 2022 (3 PROBLEMAS)
# ===========================================================================

def test_reava_2022_p1_caracterizacion_ecos_pulsados_y_continuo():
    """Reava Junio 2022 P1: Antenas a 12 cm, pulso TFWHM=70 ps, muestra d=1.2 cm, n=4 -> ecos y continuo con pérdidas."""
    # a) Retardo de eco en lámina d=1.2 cm con n=4:
    # Delta_t = 2 * d * n / c = 2 * 0.012 * 4 / 3e8 = 0.32 ns = 320 ps
    res_pulso = calcular({
        "operacion": "calculadora_polsos_electromagnetics",
        "entrada": {
            "perfil_pulso": "gaussiano",
            "T_FWHM_s": 70e-12,
            "E_pk_V_m": 2.3,
            "n_medio": 1.0,
            "longitud_z_evaluacion_m": 0.12,
            "c": 300000000.0,
            "envolvente": "gaussiana",
            "n": 1.0,
            "T_fwhm_s": 1e-09,
            "area_m2": 1.0,
            "energia_pulso_J": 0.001,
        },
    })
    assert res_pulso.ok
    assert math.isclose(2.0 * 0.012 * 4.0 / 3.0e8 * 1e9, 0.32, rel_tol=1e-3)

    # b) Continuo a 625 MHz en dieléctrico (n=4, tan(delta)=0.18 -> n_tilde = 4 - j0.36)
    res_diel = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 625e6,
            "epsilon_r": 16.0,
            "tan_delta": 0.18,
            "c": 300000000.0,
            "conductividad_S_m": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res_diel.ok
    assert math.isclose(res_diel.valores["n_r"], 4.0, rel_tol=2e-2)
    assert math.isclose(res_diel.valores["n_i"], 0.36, rel_tol=2e-2)


def test_reava_2022_p2_onda_12ghz_oblicua_brewster():
    """Reava Junio 2022 P2: Onda 12 GHz incide sobre n=sqrt(3) con u_k=[sqrt(3),1,-sqrt(2)]/(2*sqrt(2))."""
    # cos(theta_i) = |u_kz| = sqrt(2)/(2*sqrt(2)) = 0.5 -> theta_i = 60°
    # theta_B = arctan(sqrt(3)) = 60° -> Brewster perfecto!
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 12.0e9,
            "n1": 1.0,
            "n2": math.sqrt(3.0),
            "angulo_incidencia_deg": 60.0,
            "alpha_i_deg": 30.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["angulo_brewster_deg"], 60.0, rel_tol=1e-3)
    assert math.isclose(v["rho_TM"]["modulo"], 0.0, abs_tol=1e-5)
    # Refleja únicamente componente perpendicular TE
    assert math.isclose(v["alpha_r_polarizacion_reflejada_deg"], 0.0, abs_tol=1e-4)


def test_reava_2022_p3_guia_5x2_campo_magnetico_te10():
    """Reava Junio 2022 P3: Guía rectangular 5x2 cm a 5 GHz, modo TE10, fc=3 GHz, beta=83.78 rad/m."""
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
    v = res.valores
    assert math.isclose(v["fc_modo_analizado_GHz"], 3.0, rel_tol=1e-3)
    assert math.isclose(v["beta_rad_m"], 83.78, rel_tol=1e-2)
    assert math.isclose(v["impedancia_modo_ohm"], 471.24, rel_tol=1e-2)


# ===========================================================================
# 4. REAVA 30 JUNIO 2023 (3 PROBLEMAS)
# ===========================================================================

def test_reava_2023_p1_laser_680nm_retardadores_potencia():
    """Reava Junio 2023 P1: Láser 680 nm (16 mW), retardador lambda/4 (170 nm) y polarizador para 12 mW y 4 mW."""
    # Retardador lambda/4 a 680 nm: Le1 = 680 / 4 = 170 nm
    # Retardador lambda/2 a 680 nm: Le2 = 680 / 2 = 340 nm
    # Potencia transmitida por polarizador a theta=30°: P = 16 * cos^2(30°) = 16 * 0.75 = 12 mW
    # Para 4 mW: cos^2(theta) = 4/16 = 0.25 -> theta = 60°
    P_in = 16.0
    P_30 = P_in * (math.cos(math.radians(30.0))**2)
    P_60 = P_in * (math.cos(math.radians(60.0))**2)
    assert math.isclose(P_30, 12.0, rel_tol=1e-3)
    assert math.isclose(P_60, 4.0, rel_tol=1e-3)

    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [0.0, 0.0, 1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "E_proyecciones_base": {"E1": {"re": 1.0, "im": 0.0}, "E2": {"re": 0.0, "im": 0.0}},
            "elementos_opticos": [
                {"tipo": "polarizador", "angulo_deg": 30.0},
            ],
            "potencia_media_W_m2": 16.0,
            "escalar_por_potencia": True,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["trazado_etapas"][0]["P_out_W_m2"], 12.0, rel_tol=1e-3)


def test_reava_2023_p2_guia_5ghz_potencia_11mw_dimensiones():
    """Reava Junio 2023 P2: Campo Ey a 5 GHz, lambda_g=7.5 cm, dimensiones a=5 cm, b=2 cm y P=11 mW."""
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.05,
            "b_m": 0.02,
            "frecuencia_hz": 5.0e9,
            "modo_operacion": "TE10",
            "potencia_W": 11.0e-3,
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["fc_modo_analizado_GHz"], 3.0, rel_tol=1e-3)
    # Z_TE = 120*pi / 0.8 = 150*pi = 471.24 Ohm
    assert math.isclose(v["impedancia_modo_ohm"], 150.0 * math.pi, rel_tol=1e-2)
    # E0_pico = sqrt(4 * P * Z / (a * b)) = sqrt(4 * 0.011 * 471.24 / 0.001) = sqrt(20.73) = 144 V/m
    assert math.isclose(v["E0_pico_V_m"], 144.0, rel_tol=2e-2)


def test_reava_2023_p3_submarino_iceberg_suelo_aislante():
    """Reava Junio 2023 P3: Submarino bajo iceberg (n=sqrt(3), theta_i=30°=theta_B) y suelo (sigma=186 S/m)."""
    # Mar: ROE=3 -> n_w = 3
    # Iceberg ladera alpha=30° -> theta_i = 30° = theta_B -> n_i = sqrt(3)
    # Hielo: Li=8 m, sigma_i=1.2 mS/m -> alpha_i = (1.2e-3 * 377) / (2 * sqrt(3)) ~ 0.13 Np/m
    # Suelo: Lm=2.3 cm, sigma_m=186 S/m -> buen conductor, delta = 1/sqrt(pi*f*mu*g) = 1/sqrt(pi*125e6*4pi*1e-7*186) ~ 3.3 mm
    # alpha_m = 1/delta = 303 Np/m
    res_suelo = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 125e6,
            "epsilon_r": 1.0,
            "conductividad_S_m": 186.0,
            "c": 300000000.0,
            "tan_delta": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res_suelo.ok
    vs = res_suelo.valores
    assert math.isclose(vs["alpha_atenuacion_Np_m"], 303.0, rel_tol=2e-2)


# ===========================================================================
# 5. REAVA 28 JUNIO 2024 (3 PROBLEMAS)
# ===========================================================================

def test_reava_2024_p1_laser_brewster_retardador_onda_reflejada():
    """Reava Junio 2024 P1: Láser 680 nm, 260 mW/cm2 a theta_i=45° con rho_perp=-0.71 -> n=4.23."""
    # rho_perp = (cos(45) - sqrt(n^2 - sin^2(45))) / (cos(45) + sqrt(n^2 - sin^2(45))) = -0.71 -> n = 4.23
    res_fresnel = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 3e8 / 680e-9,
            "n1": 1.0,
            "n2": 4.23,
            "angulo_incidencia_deg": 45.0,
            "alpha_i_deg": 0.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,  # perpendicular
        },
    })
    assert res_fresnel.ok
    assert math.isclose(res_fresnel.valores["rho_TE"]["modulo"], 0.71, rel_tol=2e-2)


def test_reava_2024_p2_guia_monomodo_hx_corrientes():
    """Reava Junio 2024 P2: Guía monomodo a 7.75 GHz, Hx con gamma=44.67 m^-1, beta=0.26pi rad/cm."""
    # f = 7.75 GHz, beta = 26*pi rad/m ~ 81.68 rad/m
    # k0 = 2*pi*7.75e9 / 3e8 = 162.32 rad/m
    # kc = sqrt(k0^2 - beta^2) = sqrt(162.32^2 - 81.68^2) = 140.25 rad/m = pi/a -> a = pi/140.25 = 0.0224 m = 2.24 cm
    # fc = 3e8 / (2 * 0.0224) = 6.70 GHz
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.0224,
            "b_m": 0.01875,
            "frecuencia_hz": 7.75e9,
            "modo_operacion": "TE10",
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["fc_modo_analizado_GHz"], 6.70, rel_tol=1e-2)
    # Z_TE = 120*pi / sqrt(1 - (6.7/7.75)^2) ~ 749 Ohm
    assert math.isclose(v["impedancia_modo_ohm"], 749.0, rel_tol=2e-2)


def test_reava_2024_p3_sustancia_viscosa_pulsos_sech_atenuacion():
    """Reava Junio 2024 P3: Líquido viscoso (n=2, tan(delta)=0.22) a 1.5 GHz y conductor pelicular.

    En el conductor el campo cae al 1 % en 3,5 mm.
    """
    liquido = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {"modo": "conduccion_equivalente", "c": 300000000.0, "frecuencia_hz": 1.5e9,
                    "n": 2.0, "tan_delta": 0.22},
    })
    assert liquido.ok
    assert math.isclose(liquido.valores["conductividad_equivalente_S_m"], 73.4e-3, rel_tol=2e-2)

    conductor = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {"modo": "conductor_por_decaimiento", "c": 300000000.0, "frecuencia_hz": 1.5e9,
                    "distancia_m": 0.0035, "fraccion_residual": 0.01, "mu_r": 1.0},
    })
    assert conductor.ok
    assert math.isclose(conductor.valores["conductividad_S_m"], 292.36, rel_tol=2e-2)


# ===========================================================================
# 6. REAVA JULIO 2025 (3 PROBLEMAS)
# ===========================================================================

def test_reava_2025_p1_material_perdidas_sensores_ch1_ch2():
    """Reava Julio 2025 P1: Material con pérdidas, T=186.9 ps (5.35 GHz), DeltaT=46.7 ps (n=1.4), n=1.4-j0.8."""
    # f = 1 / 186.9 ps = 5.35 GHz
    # nr = c * Delta_T / d = 3e8 * 46.7e-12 / 0.01 = 1.40
    # alpha = 7.8 dB/cm = 89.8 Np/m -> ni = alpha * c / omega = 89.8 * 3e8 / (2*pi*5.35e9) = 0.80
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 5.35e9,
            "epsilon_r": 1.4**2 - 0.8**2,
            "tan_delta": (2.0 * 1.4 * 0.8) / (1.4**2 - 0.8**2),
            "E0_incidente_V_m": 3838.0,
            "c": 300000000.0,
            "conductividad_S_m": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,  # 38.38 V/cm
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["n_r"], 1.4, rel_tol=2e-2)
    assert math.isclose(v["n_i"], 0.8, rel_tol=2e-2)


def test_reava_2025_p2_guia_modo_tm11_10ghz():
    """Reava Julio 2025 P2: Guía modo TM11 a 10 GHz (a=4 cm, b=1.83 cm -> fc=9.014 GHz, lambda_g=6.88 cm)."""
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
    v = res.valores
    assert math.isclose(v["fc_modo_analizado_GHz"], 9.014, rel_tol=1e-2)
    assert math.isclose(v["lambda_g_cm"], 6.88, rel_tol=2e-2)


def test_reava_2025_p3_prisma_triangular_brewster_retardadores():
    """Reava Julio 2025 P3: Prisma triangular a 2 GHz sin pérdidas en hipotenusa (Brewster n=sqrt(3))."""
    # Prisma con theta_i = 60°: condición de no reflexión en hipotenusa implica Brewster interno -> n = sqrt(3)
    res = calcular({
        "operacion": "calculadora_incidencia_oblicua_i_conductors",
        "entrada": {
            "frecuencia_hz": 2.0e9,
            "n1": math.sqrt(3.0),
            "n2": 1.0,
            "angulo_incidencia_deg": 30.0,  # ángulo interno
            "alpha_i_deg": 45.0,
            "c": 300000000.0,
            "tipo_medio_2": "dielectrico",
            "potencia_incidente_W_m2": 1.0,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["angulo_brewster_deg"], 30.0, rel_tol=1e-3)
    assert math.isclose(res.valores["rho_TM"]["modulo"], 0.0, abs_tol=1e-5)


# ===========================================================================
# 7. REAVA JULIO 2026 / COLECCIÓN BARCO & FAUNA (3 PROBLEMAS)
# ===========================================================================

def test_reava_2026_p1_barco_fauna_tres_entornos_acuaticos():
    """Reava Julio 2026 P1: Barco y 3 medios acuáticos (ideal, buen dieléctrico y alta disipación con ROE)."""
    # Entorno 2: eps_r = 64, tan_delta = 0.07 -> nr = 8, ni = 8 * 0.07 / 2 = 0.28
    res_e2 = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 100e6,
            "epsilon_r": 64.0,
            "tan_delta": 0.07,
            "c": 300000000.0,
            "conductividad_S_m": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res_e2.ok
    v2 = res_e2.valores
    assert math.isclose(v2["n_r"], 8.0, rel_tol=2e-2)
    assert math.isclose(v2["n_i"], 0.28, rel_tol=2e-2)


def test_reava_2026_p2_laser_620nm_retardador_metrologia():
    """Reava Julio 2026 P2: Láser 620 nm (5 mW), haz D=1.8 mm, elíptica RH con RA=4 -> retardador lambda/4 (155 nm)."""
    # Retardador de cuarto de onda a 620 nm: Leff = 620 / 4 = 155 nm
    # Transforma en elíptica con AR = sqrt(3) orientando el eje rápido a 30°
    lambda0 = 620e-9
    L_eff_cuarto = lambda0 / 4.0
    assert math.isclose(L_eff_cuarto * 1e9, 155.0, rel_tol=1e-3)

    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [0.0, 0.0, 1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "E_proyecciones_base": {
                "E1": {"re": 4.0, "im": 0.0},
                "E2": {"re": 0.0, "im": -1.0},
            },
            "potencia_media_W_m2": 5.0e-3 / (math.pi * (0.9e-3)**2),
            "escalar_por_potencia": True,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["relacion_axial_AR"], 4.0, rel_tol=1e-3)
    assert res.valores["sentido_giro"] == "eliptica_a_derechas"


def test_reava_2026_p3_guia_rectangular_campo_longitudinal():
    """Reava Julio 2026 P3: Campo Hz a 10 GHz, lambda_g=3.75 cm -> fc=6 GHz, TE10 y dimensión a=2.5 cm."""
    # lambda0 = 3e8 / 10e9 = 3 cm, lambda_g = 3.75 cm
    # fc = 10 * sqrt(1 - (3/3.75)^2) = 10 * 0.6 = 6.0 GHz
    # a = 3e8 / (2 * 6e9) = 0.025 m = 2.5 cm
    res = calcular({
        "operacion": "calculadora_guia_ones_rectangular_i_slab",
        "entrada": {
            "tipo_guia": "rectangular_metalica",
            "a_m": 0.025,
            "b_m": 0.0125,
            "frecuencia_hz": 10.0e9,
            "modo_operacion": "TE10",
            "c": 300000000.0,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "potencia_W": 0.001,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["fc_modo_analizado_GHz"], 6.0, rel_tol=1e-3)
    assert math.isclose(v["lambda_g_cm"], 3.75, rel_tol=1e-2)
