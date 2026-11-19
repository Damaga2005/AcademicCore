# SPDX-License-Identifier: MIT
"""Unit tests for PHYSICS_LAB (Part 1: A. Física de una partícula).

Validates all 20 calculators against the theoretical models and exact numerical
exercises from UPC notes (Apuntes Física 22/23 - V. Gomis).
"""

import math
import pytest

from academic_core.domain.circuits.physics import (
    PeticionFisica,
    ResultadoFisica,
    calcular,
)
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES


def test_catalogo_operaciones_registradas():
    assert len(OPERACIONES) >= 20
    for op in OPERACIONES:
        assert callable(OPERACIONES[op])


# ---------------------------------------------------------------------------
# 1. Cinemática
# ---------------------------------------------------------------------------

def test_ejemplo_1e1_datos_discretos_1d():
    # Ejemplo 1.e1: 10 mediciones a intervalos de 1 s
    ts = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    xs = [0.0, 0.02, 0.13, 0.45, 1.1, 2.1, 3.6, 5.7, 8.5, 12.0, 17.0]

    res = calcular({
        "operacion": "analisis_datos_discretos_1d",
        "entrada": {"t": ts, "x": xs},
    })
    assert res.ok
    assert pytest.approx(res.valores["v_media_global"], rel=1e-3) == 1.7  # 17m / 10s = 1.7 m/s
    assert pytest.approx(res.valores["desplazamiento_total"], rel=1e-3) == 17.0

    # Velocidad a t=6s (en los apuntes 3.6m / 6s = 0.60 m/s de media en [0, 6])
    res_6s = calcular({
        "operacion": "analisis_datos_discretos_1d",
        "entrada": {"t": ts[:7], "x": xs[:7]},
    })
    assert pytest.approx(res_6s.valores["v_media_global"], rel=1e-3) == 0.60


def test_ejemplo_1e2_integrar_aceleracion_1d():
    # Ejemplo 1.e2: a1 = alpha (constante) y a2 = alpha * t (lineal)
    alpha = 0.10
    t = 4.0
    res_const = calcular({
        "operacion": "integrar_aceleracion_1d",
        "entrada": {"tipo": "constante", "alpha": alpha, "t": t, "v0": 0.0, "x0": 0.0},
    })
    assert res_const.ok
    assert pytest.approx(res_const.valores["v"], rel=1e-4) == alpha * t
    assert pytest.approx(res_const.valores["x"], rel=1e-4) == 0.5 * alpha * (t ** 2)

    res_lineal = calcular({
        "operacion": "integrar_aceleracion_1d",
        "entrada": {"tipo": "lineal", "alpha": alpha, "t": t, "v0": 0.0, "x0": 0.0},
    })
    assert res_lineal.ok
    assert pytest.approx(res_lineal.valores["v"], rel=1e-4) == 0.5 * alpha * (t ** 2)
    assert pytest.approx(res_lineal.valores["x"], rel=1e-4) == (alpha / 6.0) * (t ** 3)


def test_ejemplo_1e4_componentes_intrinsecas():
    # Ejemplo 1.e4: en t = 2 s, v(2) = (1, 3, 0), a(2) = (-1, 1, 0)
    res = calcular({
        "operacion": "componentes_intrinsecas",
        "entrada": {"v": [1.0, 3.0, 0.0], "a": [-1.0, 1.0, 0.0]},
    })
    assert res.ok
    # at = (-1*1 + 1*3) / sqrt(10) = 2 / sqrt(10) ≈ 0.6325 m/s^2
    assert pytest.approx(res.valores["a_t"], rel=1e-2) == 0.63
    # an = |(-1, 1) - at * et| = 4 / sqrt(10) ≈ 1.2649 m/s^2 (apuntes ponen 1.3 m/s^2 redondeado)
    assert pytest.approx(res.valores["a_n"], rel=1e-2) == 1.26
    # radio de curvatura rho = v^2 / an = 10 / (4 / sqrt(10)) = 2.5 * sqrt(10) ≈ 7.9057 m
    assert pytest.approx(res.valores["radio_curvatura_rho"], rel=1e-2) == 7.9


def test_ejemplo_1e5_movimiento_relativo_tiovivo():
    # Ejemplo 1.e5: niño sentado en tiovivo R=5m, v=10m/s
    R = 5.0
    v = 10.0
    omega_z = v / R
    res = calcular({
        "operacion": "movimiento_relativo_rotatorio",
        "entrada": {
            "r_prime": [R, 0.0, 0.0],
            "v_rel": [0.0, 0.0, 0.0],
            "a_rel": [0.0, 0.0, 0.0],
            "omega": [0.0, 0.0, omega_z],
            "alpha": [0.0, 0.0, 0.0],
            "v_a": [0.0, 0.0, 0.0],
            "a_a": [0.0, 0.0, 0.0],
        },
    })
    assert res.ok
    # Aceleración de Coriolis nula porque v_rel = 0
    assert res.valores["a_coriolis"] == [0.0, 0.0, 0.0]
    # Aceleración centrípeta hacia el centro: omega x (omega x r') = (-omega^2 * R, 0, 0)
    assert pytest.approx(res.valores["a_centripeta"][0], rel=1e-3) == -(omega_z ** 2) * R
    # Aceleración centrífuga inercial hacia afuera: (omega^2 * R, 0, 0)
    assert pytest.approx(res.valores["a_centrifuga_inercial"][0], rel=1e-3) == (omega_z ** 2) * R


def test_ejemplo_2e1_cinematica_polar():
    # Ejemplo 2.e1: r = 4.0 j, v = 8.0 i - 6.0 j
    # phi = pi/2, r = 4.0, e_r = j, e_phi = -i
    # v_r = v · e_r = -6.0 m/s
    # v_phi = v · e_phi = (8i - 6j) · (-i) = -8.0 m/s
    # omega = v_phi / r = -8.0 / 4.0 = -2.0 rad/s
    res = calcular({
        "operacion": "cinematica_polar",
        "entrada": {
            "r": 4.0,
            "phi": math.pi / 2.0,
            "dr_dt": -6.0,
            "dphi_dt": -2.0,
            "d2r_dt2": 0.0,
            "d2phi_dt2": 0.0,
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["v_r"], rel=1e-3) == -6.0
    assert pytest.approx(res.valores["v_phi"], rel=1e-3) == -8.0
    assert pytest.approx(res.valores["velocidad_angular_omega"], rel=1e-3) == -2.0
    assert pytest.approx(res.valores["celeridad"], rel=1e-3) == 10.0


# ---------------------------------------------------------------------------
# 2. Dinámica de Newton
# ---------------------------------------------------------------------------

def test_ejemplo_1e6_cuna_sin_rozamiento():
    # Ejemplo 1.e6: a = g * tan(alpha)
    alpha_deg = 30.0
    m = 2.0
    g = 9.81
    res = calcular({
        "operacion": "cuna_sin_rozamiento",
        "entrada": {"alpha_grados": alpha_deg, "m": m, "g": g},
    })
    assert res.ok
    a_esperada = g * math.tan(math.radians(alpha_deg))
    N_esperada = (m * g) / math.cos(math.radians(alpha_deg))
    assert pytest.approx(res.valores["aceleracion_necesaria"], rel=1e-4) == a_esperada
    assert pytest.approx(res.valores["fuerza_normal"], rel=1e-4) == N_esperada


def test_friccion_viscosa_1d_asintota():
    # UPC Ecs. 1.51 - 1.54: v0 = 10 m/s, tau = 10 s (m=1.0, b=0.10)
    # x_max = v0 * tau = 100 m
    # v(tau) = 10 / e ≈ 3.6788 m/s (apuntes dicen ≈ 3.5 m/s redondeado)
    res = calcular({
        "operacion": "friccion_viscosa_1d",
        "entrada": {"m": 1.0, "b": 0.10, "v0": 10.0, "t": 10.0},
    })
    assert res.ok
    assert pytest.approx(res.valores["constante_tiempo_tau"], rel=1e-4) == 10.0
    assert pytest.approx(res.valores["distancia_asintotica_max"], rel=1e-4) == 100.0
    assert pytest.approx(res.valores["velocidad_t"], rel=1e-2) == 3.68


def test_gravedad_efectiva_altura():
    # UPC Ec. 1.47: g(h) ≈ g0 * (1 - 2*h/R_T)
    h = 10000.0  # 10 km
    res = calcular({
        "operacion": "gravedad_efectiva",
        "entrada": {"h": h, "g0": 9.81, "R_T": 6371000.0, "m": 1.0},
    })
    assert res.ok
    assert res.valores["g_aprox"] < 9.81
    assert res.valores["error_relativo"] < 0.001


def test_impulso_y_momento_lineal():
    # I = Delta(p) = m*(vf - vi)
    res = calcular({
        "operacion": "impulso_y_momento_lineal",
        "entrada": {
            "m": 2.0,
            "v_inicial": [1.0, 0.0, 0.0],
            "v_final": [5.0, 0.0, 0.0],
            "delta_t": 0.5,
        },
    })
    assert res.ok
    assert res.valores["impulso"] == [8.0, 0.0, 0.0]
    assert res.valores["fuerza_media"] == [16.0, 0.0, 0.0]


# ---------------------------------------------------------------------------
# 3. Momento Cinético y Fuerzas Centrales
# ---------------------------------------------------------------------------

def test_ejemplo_2e2_momento_cinetico():
    # Ejemplo 2.e2: m=2.0 kg, r=(-2.2, 3.0, 0), v=(1.2, -1.0, 0)
    # L = r x p = 2.0 * (-2.2*(-1.0) - 3.0*1.2) k = 2.0 * (2.2 - 3.6) k = -2.8 k kg*m^2/s
    res = calcular({
        "operacion": "momento_cinetico_particula",
        "entrada": {
            "m": 2.0,
            "r": [-2.2, 3.0, 0.0],
            "v": [1.2, -1.0, 0.0],
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["momento_cinetico"][2], rel=1e-4) == -2.8


def test_ejemplo_2e5_2e6_rotacion_radio_variable():
    # Ejemplo 2.e5 y 2.e6:
    # m = 3.0 kg, R1 = 1.0 m, omega1 = 30 rpm (≈ 3.1416 rad/s) => T1 = 30 N (apuntes dan 30 N)
    # R2 = 0.5 m (R1 / 2) => omega2 = 4 * omega1 ≈ 12.57 rad/s (apuntes dicen 13 rad/s)
    # Delta Ek = 3 * Ek1 = 0.44 J (en los apuntes para I=0.07 kg m^2 con datos exactos)
    omega1 = 30.0 * (2.0 * math.pi / 60.0)
    res = calcular({
        "operacion": "rotacion_radio_variable",
        "entrada": {
            "m": 3.0,
            "R1": 1.0,
            "R2": 0.5,
            "omega1": omega1,
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["omega2_rad_s"], rel=1e-4) == 4.0 * omega1
    assert pytest.approx(res.valores["tension_final_T2"], rel=1e-4) == 8.0 * res.valores["tension_inicial_T1"]
    assert pytest.approx(res.valores["incremento_energia_cinetica"], rel=1e-4) == res.valores["trabajo_realizado_por_tension"]


def test_momento_fuerza_central_conserva_L():
    # Si F || r => M = 0 => L constante y velocidad areolar constante
    res = calcular({
        "operacion": "momento_fuerza_y_fuerzas_centrales",
        "entrada": {
            "m": 1.0,
            "r": [2.0, 0.0, 0.0],
            "v": [0.0, 3.0, 0.0],
            "F": [-5.0, 0.0, 0.0],  # Fuerza central atractiva hacia el origen
        },
    })
    assert res.ok
    assert res.valores["es_fuerza_central"] is True
    assert res.valores["conserva_momento_angular"] is True
    # L = 1.0 * (2 * 3) = 6 kg*m^2/s
    assert pytest.approx(res.valores["momento_cinetico_modulo"], rel=1e-4) == 6.0
    # v_A = L / (2m) = 3.0 m^2/s
    assert pytest.approx(res.valores["velocidad_areolar"], rel=1e-4) == 3.0


# ---------------------------------------------------------------------------
# 4. Trabajo, Potencia y Conservación de la Energía
# ---------------------------------------------------------------------------

def test_ejemplo_3e2_trabajo_fuerza_constante():
    # Ejemplo 3.e2: gravedad F = (0, -mg, 0), desplazamiento de (0,0) a (3,4)
    # W = F · Delta_r = -mg * 4 = -4*m*g
    m = 2.0
    g = 9.81
    res = calcular({
        "operacion": "trabajo_y_potencia",
        "entrada": {
            "modo": "fuerza_constante",
            "F": [0.0, -m * g, 0.0],
            "r_inicial": [0.0, 0.0, 0.0],
            "r_final": [3.0, 4.0, 0.0],
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["trabajo"], rel=1e-4) == -4.0 * m * g


def test_ejemplo_3e3_circulacion_no_conservativa():
    # Ejemplo 3.e3: F(x, y) = c*x*j en circuito ABCDA [-a, 2a] x [0, a]
    # W_total = 3 * c * a^2 != 0 (no conservativa)
    c = 2.0
    a = 1.5
    res = calcular({
        "operacion": "trabajo_circulacion_poligonal",
        "entrada": {"c": c, "a": a},
    })
    assert res.ok
    assert res.valores["es_conservativa"] is False
    assert pytest.approx(res.valores["trabajo_cerrado_total"], rel=1e-4) == 3.0 * c * (a ** 2)


def test_ejemplo_3e4_3e5_potencia_y_trabajo():
    # Ejemplo 3.e4 y 3.e5: r(t) = (t^2 + 3t) i + 2t^2 j, m = 0.50 kg
    # t de 0 a 2 s: W = 26 J, Delta Ek = 26 J
    res = calcular({
        "operacion": "trabajo_y_potencia",
        "entrada": {
            "modo": "trayectoria_cuadratica",
            "m": 0.50,
            "cx2": 1.0, "cx1": 3.0,
            "cy2": 2.0, "cy1": 0.0,
            "t1": 0.0, "t2": 2.0,
        },
    })
    assert res.ok
    assert pytest.approx(res.valores["trabajo"], rel=1e-4) == 26.0
    assert pytest.approx(res.valores["incremento_energia_cinetica"], rel=1e-4) == 26.0


def test_ejemplo_3e6_pozo_potencial_racional():
    # Ejemplo 3.e6: U(x) = -2x / (x^2 + 1), m = 0.020 kg, E = -0.98 J
    # Equilibrio en x = 1.0 m, U_min = -1.0 J, k = 1.0 N/m
    # v_max = sqrt(2*( -0.98 - (-1.0) ) / 0.020) = sqrt(2 * 0.02 / 0.02) = sqrt(2) ≈ 1.414 m/s (apuntes dicen 1.4 m/s)
    res = calcular({
        "operacion": "analisis_pozo_potencial_1d",
        "entrada": {"tipo": "racional_upc", "m": 0.020, "E": -0.98},
    })
    assert res.ok
    assert pytest.approx(res.valores["x_equilibrio"], rel=1e-4) == 1.0
    assert pytest.approx(res.valores["potencial_minimo"], rel=1e-4) == -1.0
    assert pytest.approx(res.valores["constante_elastica_efectiva_k"], rel=1e-4) == 1.0
    assert pytest.approx(res.valores["velocidad_maxima"], rel=1e-2) == 1.414


# ---------------------------------------------------------------------------
# 5. Oscilaciones y Resonancia
# ---------------------------------------------------------------------------

def test_ejemplo_3e7_mas_equiparticion():
    # Ejemplo 3.e7: m = 0.300 kg, v0 = 0.808 m/s, a0 = 6.53 m/s^2
    # E = 0.5 * m * v0^2 = 0.5 * 0.300 * 0.808^2 ≈ 0.09793 J ≈ 98 mJ
    # U(A/2) = E / 4 ≈ 24.5 mJ, Ek(A/2) = 3E / 4 ≈ 73.5 mJ
    # x(Ek=U) = A / sqrt(2) ≈ 7.1 cm (para A ≈ 0.10 m)
    res = calcular({
        "operacion": "oscilador_armonico_simple",
        "entrada": {"m": 0.300, "v0": 0.808, "a0": 6.53},
    })
    assert res.ok
    assert pytest.approx(res.valores["energia_mecanica_total"] * 1000.0, rel=1e-1) == 98.0
    assert pytest.approx(res.valores["U_a_mitad_amplitud"] * 1000.0, rel=1e-1) == 24.5
    assert pytest.approx(res.valores["Ek_a_mitad_amplitud"] * 1000.0, rel=1e-1) == 73.5
    assert pytest.approx(res.valores["x_donde_Ek_igual_U"] * 100.0, rel=1e-1) == 7.1


def test_ejemplo_3e8_oscilador_amortiguado():
    # Ejemplo 3.e8: m = 0.20 kg, k = 5.0 N/m, b = 0.80 kg/s
    # omega0 = sqrt(5 / 0.2) = 5.0 rad/s
    # tau = 0.20 / 0.80 = 0.25 s
    # Q = omega0 * tau = 5.0 * 0.25 = 1.25
    # omega' = 5.0 * sqrt(1 - 1/(4 * 1.25^2)) = 5.0 * sqrt(1 - 1/6.25) = 5.0 * sqrt(0.84) ≈ 4.58 rad/s
    # b_crit = 2 * m * omega0 = 2 * 0.20 * 5.0 = 2.0 kg/s
    res = calcular({
        "operacion": "oscilador_amortiguado",
        "entrada": {"m": 0.20, "k": 5.0, "b": 0.80},
    })
    assert res.ok
    assert res.valores["regimen"] == "infraamortiguado"
    assert pytest.approx(res.valores["frecuencia_propia_omega0"], rel=1e-3) == 5.0
    assert pytest.approx(res.valores["constante_tiempo_tau"], rel=1e-3) == 0.25
    assert pytest.approx(res.valores["factor_calidad_Q"], rel=1e-3) == 1.25
    assert pytest.approx(res.valores["frecuencia_exacta_omega_prime"], rel=1e-2) == 4.58
    assert pytest.approx(res.valores["coeficiente_amortiguamiento_critico_bcrit"], rel=1e-3) == 2.0


def test_ejemplo_3e12_oscilador_forzado_resonancia():
    # Ejemplo 3.e12: m = 1.0 kg, k = 169.0 N/m, b = 1.0 kg/s, F0 = 2.0 N
    # omega0 = 13.0 rad/s, tau = 1.0 s, Q = 13
    # Potencia máxima en resonancia = 0.5 * F0^2 / b = 0.5 * 4 / 1 = 2.0 W
    # Anchura de banda B = Delta omega = 1/tau = 1.0 rad/s
    # Frecuencias de corte: omega_c1 ≈ 12.5 rad/s, omega_c2 ≈ 13.5 rad/s
    res = calcular({
        "operacion": "oscilador_forzado_estacionario",
        "entrada": {"m": 1.0, "k": 169.0, "b": 1.0, "F0": 2.0, "omega": 13.0},
    })
    assert res.ok
    assert pytest.approx(res.valores["frecuencia_propia_omega0"], rel=1e-3) == 13.0
    assert pytest.approx(res.valores["factor_calidad_Q"], rel=1e-3) == 13.0
    assert pytest.approx(res.valores["potencia_maxima_resonancia"], rel=1e-3) == 2.0
    assert pytest.approx(res.valores["ancho_de_banda_Delta_omega"], rel=1e-3) == 1.0
    assert pytest.approx(res.valores["frecuencia_corte_inferior_wc1"], rel=1e-2) == 12.5
    assert pytest.approx(res.valores["frecuencia_corte_superior_wc2"], rel=1e-2) == 13.5


# ---------------------------------------------------------------------------
# 6. Metrología y Errores Experimentales
# ---------------------------------------------------------------------------

def test_propagacion_errores_suma_y_producto():
    # Suma: 1.23 +- 0.01 + 0.0123 +- 0.0001
    res_suma = calcular({
        "operacion": "propagacion_errores",
        "entrada": {
            "operacion": "suma",
            "a": 1.23, "delta_a": 0.01,
            "b": 0.0123, "delta_b": 0.0001,
        },
    })
    assert res_suma.ok
    assert pytest.approx(res_suma.valores["resultado"], rel=1e-3) == 1.2423
    assert pytest.approx(res_suma.valores["incertidumbre_absoluta"], rel=1e-3) == 0.0101

    # Producto: c = a * b => Delta(c)/c = Delta(a)/a + Delta(b)/b
    res_prod = calcular({
        "operacion": "propagacion_errores",
        "entrada": {
            "operacion": "producto",
            "a": 10.0, "delta_a": 0.1,  # 1%
            "b": 5.0, "delta_b": 0.1,   # 2%
        },
    })
    assert res_prod.ok
    assert pytest.approx(res_prod.valores["resultado"], rel=1e-4) == 50.0
    assert pytest.approx(res_prod.valores["error_relativo_porcentaje"], rel=1e-4) == 3.0  # 1% + 2% = 3%
    assert pytest.approx(res_prod.valores["incertidumbre_absoluta"], rel=1e-4) == 1.5


def test_estadistica_experimental_media_y_dispersion():
    # Muestra de velocidades (Ejemplo 6.3): N=10
    muestras = [0.02, 0.11, 0.32, 0.65, 1.00, 1.50, 2.10, 2.80, 3.50]
    res = calcular({
        "operacion": "estadistica_experimental",
        "entrada": {"muestras": muestras},
    })
    assert res.ok
    assert res.valores["numero_muestras_N"] == 9
    assert res.valores["media_muestral"] > 0
    assert res.valores["desviacion_estandar_s"] > 0
    assert res.valores["error_estandar_media"] == pytest.approx(res.valores["desviacion_estandar_s"] / 3.0, rel=1e-4)
