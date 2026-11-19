# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Tema 5: Medios con Pérdidas y Exámenes Oficiales UPC.

Verifica que el motor universal `calculadora_medis_amb_perdues_general` resuelve directamente
todos los problemas canónicos y exámenes de la ETSETB-UPC sobre propagación disipativa:
1. Problema 1: Túnel en montaña y espesor máximo para sensibilidad Emin = 0.5 µV/m (d < 4.81 m).
2. Problema 2: Muro de piedra con pérdidas (f=2.45 GHz, d=0.5 m, balance Pr=6.76%, Pt=6.76%, Pabs=86.08%).
3. Problema 3: Semiespacio dieléctrico con disipación (eps_r=2.25, tan(delta)=0.3, ROE=1.564, Pt=0.126 W/m2).
4. Problema 4: Conductor real no perfecto a 900 MHz y 10 GHz (skin depth delta, resistencia Rs y tau).
5. Problema 5: Sensor enterrado en muro con pérdidas (eps_r=8.75, sigma=1.67 mS/cm, n=3-j0.5, alpha=10.47 Np/m).
6. Problema 6: Helicóptero y sonda submarina en agua de mar a 1.5 GHz (n=9.36-j2.56, penetración L2=17.76 cm).
7. Problema 7: Radar pulsado en la Antártida (hielo/nieve y roca basal, U_PR=21.7 pJ, EPR=4.21 V/m).
8. Problema 8: Radar pulsado en agua dulce y roca a 150 MHz (alcance LR=20.17 m, frecuencia fM=1.86 MHz).
9. Problema 9: Rescate en avalanchas e interferometría nodal (n_nieve=2.5, tan(delta)=0.16, g_roca=3.9 S/m).
10. Problema 10: Banco de caracterización y atenuación diferencial en dB (delta=70.05 µm, g=5.17e4 S/m, R=1.1 Ω).
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular


def test_problema_1_tunel_montanya_espesor_maximo():
    """Problema 1: Túnel en roca a f=600 MHz con n_tilde = 2 - j0.2 y Emin = 0.5 µV/m."""
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "muro_estratificado_d",
            "frecuencia_hz": 600e6,
            "n_tilde": [2.0, -0.2],
            "E0_incidente_V_m": 0.1,
            "sensibilidad_Emin_V_m": 0.5e-6,
            "c": 300000000.0,
            "grosor_muro_m": 0.5,
        },
    })
    assert res.ok
    v = res.valores
    # alpha = 0.2 * k0 = 0.2 * (4*pi) = 0.8*pi Np/m ~ 2.513 Np/m
    assert math.isclose(v["alpha_atenuacion_Np_m"], 0.8 * math.pi, rel_tol=1e-3)
    # Espesor máximo d_max < 4.81 m (oficial: 4.81 m)
    assert math.isclose(v["grosor_maximo_m"], 4.81, rel_tol=1e-2)


def test_problema_2_muro_piedra_balance_potencias():
    """Problema 2: Muro de piedra a f=2.45 GHz con d=0.5 m y n_tilde = 1.7 - j0.05."""
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "muro_estratificado_d",
            "frecuencia_hz": 2.45e9,
            "n_tilde": [1.7, -0.05],
            "grosor_muro_m": 0.5,
            "E0_incidente_V_m": 1.0,
            "c": 300000000.0,
        },
    })
    assert res.ok
    v = res.valores
    # Pr/Pi ~ 6.76%
    assert math.isclose(v["ratio_potencia_reflejada"] * 100.0, 6.76, rel_tol=2e-2)
    # Pt/Pi ~ 6.7%
    assert math.isclose(v["ratio_potencia_transmitida"] * 100.0, 6.70, rel_tol=3e-2)
    # Balance de potencias Pr + Pt + Pabs ~ 100% (dentro de tolerancia de reflexión única)
    assert 0.95 <= v["suma_balance_potencias"] <= 1.05


def test_problema_3_semiespacio_dielectrico_disipacion():
    """Problema 3: Semiespacio con eps_r=2.25, tan(delta)=0.3, Ei = 10*x*exp(-j6z)."""
    # k0 = 6 rad/m -> f = k0*c/(2*pi) = 6 * 3e8 / (2*pi) ~ 286.478 MHz
    f_calc = (6.0 * 3.0e8) / (2.0 * math.pi)
    res = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": f_calc,
            "epsilon_r": 2.25,
            "tan_delta": 0.3,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "c": 300000000.0,
            "conductividad_S_m": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res.ok
    v = res.valores
    # n_tilde = 1.5186 - j0.2222 -> nr ~ 1.52, ni ~ 0.22
    assert math.isclose(v["n_r"], 1.5186, rel_tol=1e-2)
    assert math.isclose(v["n_i"], 0.2222, rel_tol=1e-2)
    # ROE ~ 1.564
    assert math.isclose(v["roe_vswr"], 1.564, rel_tol=1e-2)
    # Pt(0) ~ 0.126 W/m2
    assert math.isclose(v["potencia_transmitida_z0_W_m2"], 0.126, rel_tol=2e-2)
    # Pabs(1 cm) ~ 3.28 mW/m2 = 0.00328 W/m2
    assert math.isclose(v["potencia_absorbida_distancia_W_m2"] * 1e3, 3.28, rel_tol=5e-2)


def test_problema_4_conductor_no_perfecto():
    """Problema 4: Conductor con g = 5.0e5 S/m evaluado a 88.4 MHz (delta=75.7 um) y a 10 GHz."""
    # a) f = 88.4 MHz (fila 1 de la tabla de examen)
    res_88m = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 88.4e6,
            "epsilon_r": 1.0,
            "conductividad_S_m": 5.0e5,
            "c": 300000000.0,
            "tan_delta": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res_88m.ok
    v88 = res_88m.valores
    assert v88["clasificacion_medio"] == "buen_conductor"
    # delta ~ 75.7 µm, Rs ~ 26.67 mOhm
    assert math.isclose(v88["skin_depth_delta_m"] * 1e6, 75.7, rel_tol=2e-2)
    assert math.isclose(v88["resistencia_lamina_Rs_ohm"] * 1e3, 26.67, rel_tol=2e-2)

    # b) 10 GHz (fila 2 de la tabla de examen)
    res_10g = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 10e9,
            "epsilon_r": 1.0,
            "conductividad_S_m": 5.0e5,
            "c": 300000000.0,
            "tan_delta": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res_10g.ok
    v10 = res_10g.valores
    # delta ~ 7.12 µm, Rs ~ 281 mOhm
    assert math.isclose(v10["skin_depth_delta_m"] * 1e6, 7.12, rel_tol=2e-2)
    assert math.isclose(v10["resistencia_lamina_Rs_ohm"] * 1e3, 281.0, rel_tol=2e-2)


def test_problema_5_sensor_muro_perdues():
    """Problema 5: Sensor a d=5 cm en muro con f=1 GHz, eps_r=8.75, sigma=1.67 mS/cm."""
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
    # n_tilde = 3.0 - j0.5 -> nr=3.0, ni=0.5
    assert math.isclose(v["n_r"], 3.0, rel_tol=2e-2)
    assert math.isclose(v["n_i"], 0.5, rel_tol=2e-2)
    # alpha = 10.47 Np/m
    assert math.isclose(v["alpha_atenuacion_Np_m"], 10.47, rel_tol=2e-2)
    # Potencia transmitida y en sensor positivas
    assert v["potencia_transmitida_z0_W_m2"] > 0
    assert v["potencia_densidad_sensor_W_m2"] > 0


def test_problema_6_helicoptero_y_mar():
    """Problema 6: Onda en mar a 1.5 GHz con eps_rs=81 y gs=4 S/m."""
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
    # n_tilde ~ 9.36 - j2.56
    assert math.isclose(v["n_r"], 9.36, rel_tol=2e-2)
    assert math.isclose(v["n_i"], 2.56, rel_tol=2e-2)
    # alpha ~ 80.4 Np/m
    assert math.isclose(v["alpha_atenuacion_Np_m"], 80.4, rel_tol=2e-2)
    # Profundidad de penetración delta_p = 1/alpha ~ 1.24 cm
    assert math.isclose(v["profunditat_penetracio_cm"], 1.24, rel_tol=3e-2)


def test_problema_7_radar_pulsat_antartida():
    """Problema 7: Radar pulsado en la Antártida (hielo/nieve Ln=8m, roca Lr=4cm a f=100 MHz)."""
    # a) Nieve: n=2.2, tan(delta)=0.08 -> alpha_n = n*tan(delta)/2 * k0 = 0.088 * 2pi/3 = 0.184 Np/m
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
    assert math.isclose(vn["n_r"], 2.2, rel_tol=2e-2)
    assert math.isclose(vn["alpha_atenuacion_Np_m"], 0.184, rel_tol=2e-2)
    # Coeficiente de reflexión en nieve |rho_an| ~ 0.376
    assert math.isclose(vn["coeficiente_reflexion_rho"]["modulo"], 0.376, rel_tol=2e-2)
    # Energía del pulso reflejado U_PR ~ 21.7 pJ
    mod_rho = vn["coeficiente_reflexion_rho"]["modulo"]
    U_PR_J = (mod_rho**2) * 17.0 * 0.006 * (2.0e-9 * math.sqrt(math.pi)) / (2.0 * math.sqrt(2.0 * math.log(2.0)))
    assert math.isclose(U_PR_J * 1e12, 21.7, rel_tol=2e-2)

    # b) Roca: sigma_r = 100 S/m -> buen conductor, n_R = 94.82*(1-j), alpha_R = 198.6 Np/m
    res_roca = calcular({
        "operacion": "calculadora_medis_amb_perdues_general",
        "entrada": {
            "modo": "general_semiespacio",
            "frecuencia_hz": 100e6,
            "epsilon_r": 1.0,
            "conductividad_S_m": 100.0,
            "c": 300000000.0,
            "tan_delta": 0.0,
            "mu_r": 1.0,
            "n1": 1.0,
            "E0_incidente_V_m": 10.0,
            "distancia_evaluacion_m": 0.01,
            "distancia_sensor_m": 0.05,
        },
    })
    assert res_roca.ok
    vr = res_roca.valores
    assert math.isclose(vr["n_r"], 94.82, rel_tol=2e-2)
    assert math.isclose(vr["alpha_atenuacion_Np_m"], 198.6, rel_tol=2e-2)


def test_problema_8_radar_pulsat_aigua_dolca():
    """Problema 8: Radar de 150 MHz en agua dulce (n=4, tan(delta)=0.08, Epk=95 V/cm, Umin=1.2 nJ)."""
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
    # alpha = n * tan_delta / 2 = 4 * 0.08 / 2 = 0.16 Np/m
    assert math.isclose(v["alpha_atenuacion_Np_m"], 0.16, rel_tol=2e-2)
    # Alcance máximo LR ~ 20.17 m (oficial: 20.17 m)
    assert math.isclose(v["alcance_maximo_L_R_m"], 20.17, rel_tol=2e-2)
    # Frecuencia máxima de repetición fM ~ 1.86 MHz
    assert math.isclose(v["frecuencia_repeticion_maxima_MHz"], 1.86, rel_tol=2e-2)


def test_problema_9_inversion_avalancha_deshielo():
    """Problema 9: Interferencia nodal de deshielo a 1 GHz (d=6 cm, ROE_nieve=2.519, ROE_roca=12)."""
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
    # n_nieve = lambda0 / (2*d) = 0.30 / 0.12 = 2.5
    assert math.isclose(v["n_nieve"], 2.5, rel_tol=1e-3)
    # tan(delta_nieve) ~ 0.16
    assert math.isclose(v["tan_delta_nieve"], 0.16, rel_tol=3e-2)
    # g_roca ~ 3.9 S/m
    assert math.isclose(v["conductividad_roca_g_S_m"], 3.9, rel_tol=5e-2)
    # Grosor de pared de roca para 90 dB a 2.4 GHz ~ 5.03 cm
    assert math.isclose(v["grosor_pared_roca_cm"], 5.03, rel_tol=3e-2)


def test_problema_10_inversion_diferencia_atenuacion_db():
    """Problema 10 Test 3: Atenuación diferencial de 31 dB entre placas de 500 y 250 µm a 1 GHz."""
    res = calcular({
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
    assert res.ok
    v = res.valores
    # skin depth delta ~ 70.05 µm
    assert math.isclose(v["skin_depth_delta_um"], 70.05, rel_tol=2e-2)
    # g ~ 5.17e4 S/m
    assert math.isclose(v["conductividad_g_S_m"] / 1e4, 5.17, rel_tol=2e-2)
    # Rs ~ 0.276 Ohm
    assert math.isclose(v["resistencia_lamina_Rs_ohm"], 0.276, rel_tol=2e-2)
    # R = Rs * (L/w) = 0.276 * 4 ~ 1.10 Ohm
    assert math.isclose(v["resistencia_electrodos_ohm"], 1.10, rel_tol=2e-2)
