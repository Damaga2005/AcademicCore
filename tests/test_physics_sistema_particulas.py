# SPDX-License-Identifier: MIT
"""Unit tests for PHYSICS_LAB (Part 2: B. Física de un sistema de partículas).

Validates all 14 calculators of Part 2 against the theoretical models and exact numerical
exercises from UPC notes (Apuntes Física 22/23 - V. Gomis).
"""

import math
import pytest

from academic_core.domain.circuits.physics import (
    PeticionFisica,
    ResultadoFisica,
    calcular,
)


# ---------------------------------------------------------------------------
# 1. Centro de Masas y Sistemas de Partículas
# ---------------------------------------------------------------------------

def test_ejemplo_1e1_molecula_CO():
    # Ejemplo 1.e1: C (m=12 u en x=0), O (m=16 u en x=113 pm)
    # x_CM = (0*12 + 113*16) / (12 + 16) = 1808 / 28 = 64.57 pm ≈ 64.6 pm
    res = calcular({
        "operacion": "centro_de_masas_discreto",
        "entrada": {
            "particulas": [
                {"m": 12.0, "r": [0.0, 0.0, 0.0]},
                {"m": 16.0, "r": [113.0, 0.0, 0.0]},
            ],
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["r_CM"][0], rel=1e-2) == 64.6
    assert res.valores["r_CM"][1] == 0.0


def test_ejemplo_1e1_molecula_agua_H2O():
    # Ejemplo 1.e1: O (m=16 u en (0,0)), H1 (m=1.01 u en 96.1*(cos 52.9°, sin 52.9°)),
    # H2 (m=1.01 u en 96.1*(cos 52.9°, -sin 52.9°))
    # x_CM = (2 * 1.01 * 96.1 * cos(52.9°)) / (16 + 2*1.01) = (194.122 * 0.6032) / 18.02 = 117.09 / 18.02 ≈ 6.50 pm
    angle_rad = math.radians(52.9)
    d = 96.1
    res = calcular({
        "operacion": "centro_de_masas_discreto",
        "entrada": {
            "particulas": [
                {"m": 16.0, "r": [0.0, 0.0, 0.0]},
                {"m": 1.01, "r": [d * math.cos(angle_rad), d * math.sin(angle_rad), 0.0]},
                {"m": 1.01, "r": [d * math.cos(angle_rad), -d * math.sin(angle_rad), 0.0]},
            ],
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["r_CM"][0], rel=1e-2) == 6.50
    assert pytest.approx(res.valores["r_CM"][1], abs=1e-9) == 0.0


def test_ejemplo_1e2_alambre_semicircular():
    # Ejemplo 1.e2: alambre semicircular continuo de radio R => y_CM = (2/pi)*R ≈ 0.6366 R
    R = 2.0
    res = calcular({
        "operacion": "centro_de_masas_continuo",
        "entrada": {"geometria": "alambre_semicircular", "R": R},
    })
    assert res.ok
    assert pytest.approx(res.valores["y_CM"], rel=1e-4) == (2.0 * R) / math.pi
    assert res.valores["r_CM"][0] == 0.0


def test_ejemplo_2e1_teorema_konig_momento_cinetico():
    # Ejemplo 2.e1: dos masas m en barra 2R rotando a omega_z con CM en r_CM=(0, R, 0), V_CM=(R*omega, 0, 0)
    # L' = 2*m*R^2*omega*k
    # L_CM = (0, R, 0) x (2m * R*omega, 0, 0) = -2*m*R^2*omega*k
    # L_total = L' + L_CM = 0
    m = 2.0
    R = 1.5
    omega = 3.0
    res = calcular({
        "operacion": "momento_cinetico_sistema",
        "entrada": {
            "m_particula": m,
            "R": R,
            "omega_z": omega,
            "r_CM": [0.0, R, 0.0],
            "v_CM": [R * omega, 0.0, 0.0],
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["L_prime_SCM"][2], rel=1e-4) == 2.0 * m * (R ** 2) * omega
    assert pytest.approx(res.valores["L_CM_orbital"][2], rel=1e-4) == -2.0 * m * (R ** 2) * omega
    assert res.valores["es_nulo"] is True


def test_ejemplo_4e1_tierra_luna_masa_reducida():
    # Ejemplo 4.e1: M_T = 5.97e24 kg, m_L = 7.35e22 kg, R = 384000 km
    # R_CM = (m_L * R) / (M_T + m_L) ≈ 4670 km
    # T ≈ 27.3 días
    res = calcular({
        "operacion": "masa_reducida_y_dos_cuerpos",
        "entrada": {
            "modo": "gravitatorio",
            "M1": 5.97e24,
            "m2": 7.35e22,
            "R": 3.84e8,
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["distancia_CM_a_centro1_km"], rel=1e-2) == 4670.0
    assert pytest.approx(res.valores["periodo_dias"], rel=1e-2) == 27.3


def test_ejemplo_4e2_resorte_dos_masas():
    # Ejemplo 4.e2: m1 = m, m2 = 2m, resorte k
    # mu = 2m/3, omega = sqrt(3k / (2m))
    m = 1.0
    k = 300.0
    delta = 0.05
    res = calcular({
        "operacion": "masa_reducida_y_dos_cuerpos",
        "entrada": {
            "modo": "resorte_acoplado",
            "m1": m,
            "m2": 2.0 * m,
            "k": k,
            "delta": delta,
        },
    })
    assert res.ok
    mu_esperada = (2.0 / 3.0) * m
    omega_esperada = math.sqrt((3.0 * k) / (2.0 * m))
    assert pytest.approx(res.valores["masa_reducida_mu"], rel=1e-4) == mu_esperada
    assert pytest.approx(res.valores["frecuencia_angular_omega"], rel=1e-4) == omega_esperada
    assert pytest.approx(res.valores["v1_maxima"], rel=1e-4) == (mu_esperada / m) * (delta * omega_esperada)


# ---------------------------------------------------------------------------
# 2. Sólido Rígido y Rodadura
# ---------------------------------------------------------------------------

def test_ejemplo_2e3_2e4_steiner_barra():
    # Barra uniforme: I_CM = (1/12)*M*L^2, I_extremo = (1/3)*M*L^2
    # Por Steiner: I_extremo = I_CM + M*(L/2)^2 = (1/12 + 1/4)*ML^2 = (1/3)*ML^2
    M = 3.0
    L = 2.0
    res_cm = calcular({
        "operacion": "momento_inercia_geometrias",
        "entrada": {"tipo": "barra_centro", "M": M, "L": L},
    })
    assert res_cm.ok
    assert pytest.approx(res_cm.valores["momento_inercia_I"], rel=1e-4) == (1.0 / 12.0) * M * (L ** 2)

    res_steiner = calcular({
        "operacion": "teorema_steiner",
        "entrada": {"I_CM": res_cm.valores["momento_inercia_I"], "M": M, "d": L / 2.0},
    })
    assert res_steiner.ok
    assert pytest.approx(res_steiner.valores["I_O"], rel=1e-4) == (1.0 / 3.0) * M * (L ** 2)


def test_ejemplo_2e5_rueda_compuesta():
    # Ejemplo 2.e5: anillo M_a, 4 radios M_R
    # I = (M_a + (4/3)*M_R) * R^2
    Ma = 3.0
    Mr = 0.75
    R = 1.0
    res = calcular({
        "operacion": "momento_inercia_compuesto",
        "entrada": {"M_anillo": Ma, "M_radio": Mr, "N_radios": 4, "R": R},
    })
    assert res.ok
    assert pytest.approx(res.valores["I_total"], rel=1e-4) == (Ma + (4.0 / 3.0) * Mr) * (R ** 2)


def test_ejemplo_2e6_rodadura_billar_sweet_spot():
    # Ejemplo 2.e6: bola de billar golpeada a h = 2R/5
    # Fr = ((5h - 2R)/(7R))*F. Si h = 0.4*R => Fr = 0! F_max = inf!
    R = 0.05
    res_sweet = calcular({
        "operacion": "rodadura_billar",
        "entrada": {"M": 0.20, "R": R, "h": 0.40 * R, "F": 15.0, "mu": 0.2, "g": 9.81},
    })
    assert res_sweet.ok
    assert res_sweet.valores["es_punto_dulce"] is True
    assert pytest.approx(res_sweet.valores["fuerza_rozamiento_Fr"], abs=1e-9) == 0.0
    assert math.isinf(res_sweet.valores["fuerza_maxima_sin_deslizar"])


def test_ejemplo_2e7_rodadura_plano_inclinado():
    # Ejemplo 2.e7: esfera maciza rodando por plano inclinado theta
    # a_CM = (5/7)*g*sin(theta), Fr = (2/7)*mg*sin(theta)
    theta_deg = 30.0
    M = 2.0
    R = 0.10
    g = 9.81
    res = calcular({
        "operacion": "rodadura_plano_inclinado",
        "entrada": {"M": M, "R": R, "theta_grados": theta_deg, "g": g, "tipo": "esfera_maciza", "mu": 0.40},
    })
    assert res.ok
    assert pytest.approx(res.valores["aceleracion_CM"], rel=1e-4) == (5.0 / 7.0) * g * math.sin(math.radians(theta_deg))
    assert pytest.approx(res.valores["fuerza_rozamiento_Fr"], rel=1e-4) == (2.0 / 7.0) * M * g * math.sin(math.radians(theta_deg))


# ---------------------------------------------------------------------------
# 3. Energía y Colisiones
# ---------------------------------------------------------------------------

def test_ejemplo_3e1_energia_esfera_rampa():
    # Ejemplo 3.e1: esfera desciende altura h
    # v_CM = sqrt((10/7)*g*h), E_kT = (5/7)*mgh, E_kR = (2/7)*mgh
    m = 1.0
    h = 2.0
    g = 9.81
    R = 0.10
    res = calcular({
        "operacion": "energia_solido_rodante",
        "entrada": {"m": m, "R": R, "h": h, "g": g, "tipo": "esfera_maciza"},
    })
    assert res.ok
    assert pytest.approx(res.valores["v_CM"], rel=1e-4) == math.sqrt((10.0 / 7.0) * g * h)
    assert pytest.approx(res.valores["energia_cinetica_traslacion"], rel=1e-4) == (5.0 / 7.0) * m * g * h
    assert pytest.approx(res.valores["energia_cinetica_rotacion"], rel=1e-4) == (2.0 / 7.0) * m * g * h


def test_ejemplo_3e2_colision_bloques():
    # Ejemplo 3.e2: bloque 1 de masa m1 = 2m con V0 = 1.0 m/s choca elásticamente con bloque 2 de masa m2 = m (en reposo)
    # V_CM = (2/3)*V0 ≈ 0.6667 m/s
    # v1f = (1/3)*V0 ≈ 0.3333 m/s, v2f = (4/3)*V0 ≈ 1.3333 m/s
    res = calcular({
        "operacion": "colision_dos_cuerpos_1d",
        "entrada": {"m1": 2.0, "m2": 1.0, "v1i": 1.0, "v2i": 0.0, "e": 1.0},
    })
    assert res.ok
    assert pytest.approx(res.valores["V_CM"], rel=1e-4) == 2.0 / 3.0
    assert pytest.approx(res.valores["v1f"], rel=1e-4) == 1.0 / 3.0
    assert pytest.approx(res.valores["v2f"], rel=1e-4) == 4.0 / 3.0
    assert pytest.approx(res.valores["variacion_energia_cinetica"], abs=1e-9) == 0.0


def test_colision_slingshot_masa_pesada():
    # Ecs. 3.28 - 3.30: partícula m con v_xi = 10 m/s choca frontalmente contra masa M >> m que se aproxima con V0_x = -5 m/s
    # v_xf = -v_xi + 2*V0_x = -10 + 2*(-5) = -20 m/s
    res = calcular({
        "operacion": "colision_masa_pesada",
        "entrada": {"v_xi": 10.0, "v_yi": 0.0, "V0_x": -5.0, "e": 1.0},
    })
    assert res.ok
    assert pytest.approx(res.valores["v_xf"], rel=1e-4) == -20.0
