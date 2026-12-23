# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Ondas Electromagnéticas, Régimen Pulsado y Fotónica (ETSETB - UPC).

Cubre:
- Revisión de sistemas de coordenadas curvilíneos y cálculo vectorial (Ejercicios 1 a 5).
- Parámetros de pulsos (Gaussiano, Sech, Sech^2), FWHM, potencia de pico, potencia media y fluencia.
- Propagación de ondas planas 3D en dirección arbitraria y retardos en matrices de sensores.
- Generación de ondas por lámina de corriente superficial (Hertz) y osciloscopio multicanal (P1.1.1).
- Radar pulsado con atenuación y alcance máximo no ambiguo (P1.1.2).
- Calentamiento térmico por pulso electromagnético (P1.1.4).
- Fluencia energética y campos en fuentes pulsadas biomédicas (P1.1.6).
- Múltiples reflexiones en láminas dieléctricas y trenes de pulsos (P1.1.7).
- Incidencia normal en frontera dieléctrica, coeficientes Fresnel y deducción de índice (P1.1.8, P1.1.9).
- Triangulación radar por multicamino directo y reflejado en el suelo (P1.1.12).
"""

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular


def test_exercici_1_fil_indefinit_cilindric_a_cartesia():
    """Ejercicio 1: Hilo infinito con I=1 A, B = (mu0 I / (2 pi s)) phi_hat en (-3, 5, 4) cm."""
    # En (-0.03, 0.05, 0.04), s = sqrt(0.0034) ~ 0.05831 m.
    # B_phi = mu0 * 1 / (2 pi * s) ~ 3.42997e-6 T.
    res = calcular({
        "operacion": "transformacio_camps_coordenades_curvilinies",
        "entrada": {
            "origen": "cilindric",
            "desti": "cartesia",
            "posicio": {"x": -0.03, "y": 0.05, "z": 0.04},
            "camp": {"As": 0.0, "Aphi": 3.42997e-6, "Az": 0.0},
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial: Bx = -2.94e-6 T, By = -1.76e-6 T
    assert math.isclose(v["Ax"], -2.94e-6, rel_tol=1e-2)
    assert math.isclose(v["Ay"], -1.76e-6, rel_tol=1e-2)
    assert math.isclose(v["Az"], 0.0, abs_tol=1e-12)


def test_exercici_2_camp_esferic_a_cartesia():
    """Ejercicio 2: Campo esférico Ar=5.00, Atheta=4.33, Aphi=0 en (0, -3.46, 2.00)."""
    res = calcular({
        "operacion": "transformacio_camps_coordenades_curvilinies",
        "entrada": {
            "origen": "esferic",
            "desti": "cartesia",
            "posicio": {"x": 0.0, "y": -3.46, "z": 2.00},
            "camp": {"Ar": 5.00, "Atheta": 4.33, "Aphi": 0.0},
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial: Ax = 0, Ay = -6.5, Az = -1.25
    assert math.isclose(v["Ax"], 0.0, abs_tol=1e-4)
    assert math.isclose(v["Ay"], -6.50, rel_tol=1e-2)
    assert math.isclose(v["Az"], -1.25, rel_tol=1e-2)


def test_exercici_3_camp_cilindric_a_cartesia():
    """Ejercicio 3: Campo cilíndrico A = 3 cos(phi) s_hat - 2 s phi_hat + z z_hat en (2, 2*sqrt(3), 5)."""
    # En (2, 2*sqrt(3), 5), s = 4, phi = 60° (pi/3). As = 3 * 0.5 = 1.5, Aphi = -2 * 4 = -8, Az = 5.
    res = calcular({
        "operacion": "transformacio_camps_coordenades_curvilinies",
        "entrada": {
            "origen": "cilindric",
            "desti": "cartesia",
            "posicio": {"x": 2.0, "y": 2.0 * math.sqrt(3.0), "z": 5.0},
            "camp": {"As": 1.5, "Aphi": -8.0, "Az": 5.0},
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial: Ax = 7.68, Ay = -2.70, Az = 5
    assert math.isclose(v["Ax"], 7.68, rel_tol=1e-2)
    assert math.isclose(v["Ay"], -2.70, rel_tol=1e-2)
    assert math.isclose(v["Az"], 5.0, abs_tol=1e-9)


def test_exercici_4_descomposicio_vectorial():
    """Ejercicio 4: Descomponer v = 5 x_hat - y_hat respecto a u = 4 x_hat + 2 y_hat."""
    res = calcular({
        "operacion": "descomposicio_vectorial_i_projeccio",
        "entrada": {
            "v": [5.0, -1.0, 0.0],
            "u": [4.0, 2.0, 0.0],
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial: p = (18 x_hat + 9 y_hat) / 5 = [3.6, 1.8], q = (7 x_hat - 14 y_hat) / 5 = [1.4, -2.8]
    assert math.isclose(v["p_paral_lel"][0], 3.6, rel_tol=1e-5)
    assert math.isclose(v["p_paral_lel"][1], 1.8, rel_tol=1e-5)
    assert math.isclose(v["q_ortogonal"][0], 1.4, rel_tol=1e-5)
    assert math.isclose(v["q_ortogonal"][1], -2.8, rel_tol=1e-5)
    assert math.isclose(v["producte_escalar_pq"], 0.0, abs_tol=1e-12)


def test_problema_1_1_1_lamina_corrent_hertz():
    """P1.1.1 (Parcial 20/11/2024): Lámina de corriente 40x40 cm alimentada con V(t) = 12 sum sech."""
    res = calcular({
        "operacion": "lamina_corrent_emissio_ones_hertz",
        "entrada": {
            "costat_lamina_m": 0.40,
            "resistencia_generador_Ohm": 50.0,
            "V_pic_V": 12.0,
            "T_fwhm_s": 2.62e-9,
            "T_rep_s": 16e-9,
            "z_sensor2_m": 3.0,
            "z_sensor3_m": -1.8,
            "area_sensor_m2": 4e-6,
            "T0_s": 1e-09,
        },
    })
    assert res.ok
    v = res.valores
    # K_pic = 12 / (50 * 0.4) = 0.6 A/m
    assert math.isclose(v["K_pic_A_m"], 0.60, rel_tol=1e-5)
    # H(0+) = 0.3 A/m (oficial: 0.3 sum sech A/m)
    assert math.isclose(v["H_pic_0_A_m"], 0.30, rel_tol=1e-5)
    # E(0+) = 120 pi * 0.3 ~ 113.1 V/m (oficial: 113.1 V/m)
    assert math.isclose(v["E_pic_0_V_m"], 113.097, rel_tol=1e-2)
    # Poynting = 120 pi * 0.3^2 ~ 33.93 W/m^2 (oficial: 33.93 W/m^2)
    assert math.isclose(v["poynting_pic_0_W_m2"], 33.929, rel_tol=1e-2)
    # Retardos en CH2 (z=3 m) y CH3 (z=-1.8 m):
    # tau_CH2 = 3 / (3e8) = 10 ns, tau_CH3 = 1.8 / (3e8) = 6 ns
    assert math.isclose(v["tau_retard_sensor2_ns"], 10.0, rel_tol=1e-2)
    assert math.isclose(v["tau_retard_sensor3_ns"], 6.0, rel_tol=1e-2)
    # Potencia promedio detectada en sensor: ~17 microW (oficial: 17 uW)
    assert math.isclose(v["potencia_promig_sensor_W"] * 1e6, 16.96, rel_tol=1e-2)


def test_problema_1_1_2_radar_submari_atenuacio():
    """P1.1.2: Radar submarino pulsado con atenuación alpha=0.16 Np/m en agua n=4."""
    res = calcular({
        "operacion": "radar_pulsat_abast_atenuacio_i_ambiguitat",
        "entrada": {
            "n": 4.0,
            "alpha_Np_m": 0.16,
            "area_rx_m2": 0.056,
            "u_min_J": 1.2e-9,
            "E_pk_V_m": 9500.0,
            "T_fwhm_s": 12e-9,
            "rho_target": 1.0,
            "c_m_s": 300000000.0,
            "fwhm_en_camp": True,
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial: L < 20.17 m
    assert math.isclose(v["L_max_m"], 20.17, rel_tol=1e-2)
    # Tiempo de ida y vuelta: Tf = 537.8 ns
    assert math.isclose(v["T_vol_max_ns"], 537.8, rel_tol=1e-2)
    # Frecuencia máxima no ambigua: f < 1.86 MHz
    assert math.isclose(v["f_rep_max_MHz"], 1.859, rel_tol=1e-2)


def test_problema_1_1_4_escalfament_cilindre_aigua():
    """P1.1.4: Pulso magnético sech calentando cilindro de agua R=1.5 mm, H=3 mm en 1 °C."""
    res = calcular({
        "operacion": "escalfament_termic_pols_electromagnetic",
        "entrada": {
            "radi_cilindre_m": 1.5e-3,
            "altura_H_m": 3e-3,
            "delta_T_K": 1.0,
            "alpha_espacial_m1": 180.0,
            "fraccio_absorbida": 0.85,
            "calor_especific_J_kg_K": 4184.0,
        },
    })
    assert res.ok
    v = res.valores
    # En el SI estricto: H0 ~ 1.028e6 A/m = 1028.0 A/mm
    # (El apunte manuscrito de examen anota ~10 A/mm por tomar H en cm dentro del radicando SI)
    assert math.isclose(v["H0_A_mm"], 1028.0, rel_tol=1e-2)
    assert math.isclose(v["H0_A_m"] * 1e-6, 1.028, rel_tol=1e-2)


def test_problema_1_1_6_laser_depilacio_fluencia():
    """P1.1.6: Fuente de luz pulsada para depilación con fluencia 9 J/cm2 y FWHM 1.5 ms en piel n=1.4."""
    res = calcular({
        "operacion": "ona_pulsada_parametres_i_fwhm",
        "entrada": {
            "perfil": "gaussia",
            "T_fwhm": 1.5e-3,
            "fluencia_J_m2": 9.0e4,   # 9 J/cm^2 = 9e4 J/m^2
            "area_m2": 1.0,           # normalizado
            "n": 1.4,
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial: P_pk = 5.64 kW/cm^2 = 5.64e7 W/m^2
    assert math.isclose(v["densitat_poynting_pic_W_m2"] * 1e-7, 5.64, rel_tol=1e-2)
    # E_pk = 1.23 kV/cm = 1.23e5 V/m (oficial: 1.23 kV/cm)
    assert math.isclose(v["E_pic_V_m"] * 1e-5, 1.23, rel_tol=1e-2)
    # H_pk = 4.58 A/cm = 458 A/m (oficial: 4.58 A/cm)
    assert math.isclose(v["H_pic_A_m"] * 1e-2, 4.58, rel_tol=1e-2)


def test_problema_1_1_7_multiples_reflexions_slab():
    """P1.1.7 (REAVA 2022): Lámina dieléctrica de grosor d=1.2 cm, n=4 entre antenas a L=12 cm."""
    res = calcular({
        "operacion": "multiples_reflexions_slab_dielectric",
        "entrada": {
            "n0": 1.0,
            "n1": 4.0,
            "grosor_d_m": 0.012,
            "distancia_antenas_m": 0.12,
            "E_in_V": 2.3,
        },
    })
    assert res.ok
    v = res.valores
    # rho_01 = (1-4)/(1+4) = -0.6
    assert math.isclose(v["rho_01"], -0.60, rel_tol=1e-5)
    # tau_01 = 2/5 = 0.4, tau_10 = 8/5 = 1.6
    assert math.isclose(v["tau_01"], 0.40, rel_tol=1e-5)
    assert math.isclose(v["tau_10"], 1.60, rel_tol=1e-5)
    # Tiempo de tránsito en muestra: Tm = 0.16 ns
    assert math.isclose(v["t_transito_muestra_ns"], 0.16, rel_tol=1e-2)
    # Primer eco reflejado: E_r1 = -0.6 * 2.3 = -1.38 V (oficial: -1.38 V)
    assert math.isclose(v["ecos_reflexio_CH1_V"][0], -1.38, rel_tol=1e-5)
    # Primer eco transmitido: E_t1 = 0.4 * 1.6 * 2.3 = 1.472 V (oficial: 1.472 V)
    assert math.isclose(v["ecos_transmissio_CH2_V"][0], 1.472, rel_tol=1e-5)
    # Segundo eco reflejado: E_r2 = 0.4 * 0.6 * 1.6 * 2.3 = 0.8832 V (oficial: 0.8832 V)
    assert math.isclose(v["ecos_reflexio_CH1_V"][1], 0.8832, rel_tol=1e-5)


def test_problema_1_1_9_reflexio_liquida_i_retard():
    """P1.1.9 (Parcial Noviembre 2025): Onda incidiendo normalmente en líquido n=1.5 con sensor en z=-15 cm."""
    res = calcular({
        "operacion": "incidencia_normal_dielectric_reflexio_transmissio",
        "entrada": {
            "n1": 1.0,
            "n2": 1.5,
            "E_inc_pic": 1.0,
            "z_interficie_m": 0.0,
            "z_sensor_m": -0.15,
        },
    })
    assert res.ok
    v = res.valores
    # rho = (1 - 1.5)/(1 + 1.5) = -0.2 (oficial: -0.2)
    assert math.isclose(v["rho_reflexio"], -0.20, rel_tol=1e-5)
    # tau = 2 / 2.5 = 0.8 (oficial: 0.8)
    assert math.isclose(v["tau_transmissio"], 0.80, rel_tol=1e-5)
    # Retardo eco en z=-15 cm: 2 * 0.15 / 3e8 = 1.0 ns (oficial: 1 ns)
    assert math.isclose(v["retard_eco_ns"], 1.0, rel_tol=1e-2)


def test_problema_1_1_11_matriu_sensors_retards():
    """P1.1.11 (Final 13/01/2022): Ondas de helicóptero (45°) y barco (30°) en panel 4 sensores D=2.5 m."""
    res_h = calcular({
        "operacion": "ona_plana_direccio_arbitraria_i_retards",
        "entrada": {
            "u_p": [0.0, -math.sin(math.radians(45.0)), -math.cos(math.radians(45.0))],
            "u_e": [1.0, 0.0, 0.0],
            "E0": 1.5,
            "sensors_pos": [
                [0.0, 0.0, 0.0],
                [2.5, 0.0, 0.0],
                [0.0, 2.5, 0.0],
                [2.5, 2.5, 0.0],
            ],
            "n": 1.0,
        },
    })
    assert res_h.ok
    retards_ns = res_h.valores["retards_sensors_ns"]
    # T21 = 0, T31 = -5.89 ns o 5.89 ns según proyección
    assert math.isclose(abs(retards_ns[2]), 5.89, rel_tol=1e-2)


def test_problema_1_1_12_triangulacio_aeronau_radar():
    """P1.1.12 (Final Enero 2026): Triangulación radar de avión con rayo directo y reflejado en suelo."""
    res = calcular({
        "operacion": "triangulacio_radar_directe_i_reflexio_terra",
        "entrada": {
            "H_torre_m": 67.5,
            "theta1_deg": 45.0,
            "theta2_deg": 150.0,
            "delta_T_s": 360e-9,
            "c_m_s": 3.0e8,
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial: H_A = 252.017 m ~ 252.0 m, L_A = 184.5 m
    assert math.isclose(v["H_avio_m"], 252.017, rel_tol=1e-5)
    assert math.isclose(v["L_distancia_horitzontal_m"], 184.5, rel_tol=1e-3)


def test_triangulacio_radar_respeta_los_angulos_de_entrada():
    """Los ángulos de entrada se usan (antes 45°/60° estaban fijados en el código)."""
    def h_avio(t1, t2):
        res = calcular({
            "operacion": "triangulacio_radar_directe_i_reflexio_terra",
            "entrada": {"H_torre_m": 67.5, "theta1_deg": t1, "theta2_deg": t2, "delta_T_s": 360e-9, "c_m_s": 3.0e8},
        })
        assert res.ok
        return res.valores["H_avio_m"]

    assert not math.isclose(h_avio(45.0, 150.0), h_avio(40.0, 150.0), rel_tol=1e-3)
    assert not math.isclose(h_avio(45.0, 150.0), h_avio(45.0, 155.0), rel_tol=1e-3)
    from academic_core.errors import ValidationError
    with pytest.raises(ValidationError, match="theta2"):
        calcular({
            "operacion": "triangulacio_radar_directe_i_reflexio_terra",
            "entrada": {"theta2_deg": 60.0, "H_torre_m": 67.5, "theta1_deg": 45.0, "delta_T_s": 3.6e-07, "c_m_s": 3.0e8},
        })
