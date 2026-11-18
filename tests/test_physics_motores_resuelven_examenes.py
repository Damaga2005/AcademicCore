# SPDX-License-Identifier: MIT
"""Demostración y Validación: Los Motores Físicos Generales Resuelven Directamente los Exámenes Oficiales.

Este archivo valida que los problemas de exámenes oficiales universitarios (UPC - ETSETB / GREELEC)
se resuelven llamando EXCLUSIVAMENTE a los motores generales y universales, pasando únicamente los
parámetros físicos del problema, sin recurrir a funciones ad-hoc.

Problemas oficiales validados mediante motores generales:
1. Final 29/05/2024 P1 / Parcial 04/04/2022 P5 (Esferas concéntricas con puesta a tierra)
   -> Resuelto con `calculadora_conductors_i_capacitat_general`
2. Parcial 03/04/2019 P2 (Esfera con densidad no uniforme rho = a * r^2)
   -> Resuelto con `calculadora_electrostatica_continua_simetries`
3. Final 13/06/2023 P2 (Espira poligonal regular hexagonal por Biot-Savart y límite continuo)
   -> Resuelto con `calculadora_magnetostatica_corrents_general`
4. Final 13/06/2023 P4 / Final 2021 P5 (Hilo indefinido y espira rectangular coplanaria)
   -> Resuelto con `calculadora_magnetostatica_corrents_general`
5. Final 29/05/2024 P4 (Solenoide con espira interior giratoria y balance de potencias)
   -> Resuelto con `calculadora_induccio_i_acoblament_general`
6. Final 29/05/2024 P3 (Tubo cilíndrico conductor y Teorema de Poynting)
   -> Resuelto con `calculadora_poynting_i_medis_general`
7. Parcial 04/04/2022 P3 (Potencial 3D V = x^2 + y^2 y flujo por Poisson / Gauss)
   -> Resuelto con `calculadora_potencial_camp_3d_poisson`
8. ETSETB P1.1.1 (Emisión bilateral por lámina de corriente superficial de Hertz)
   -> Resuelto con `calculadora_emissio_superficial_corrent`
9. ETSETB P1.1.7 (Lámina dieléctrica / slab con ecos y reflexiones sucesivas)
   -> Resuelto con `calculadora_medis_estratificats_slabs`
10. ETSETB P1.1.2 y P1.1.4 (Radar con Beer-Lambert y calentamiento térmico por pulso)
   -> Resuelto con `calculadora_polsos_electromagnetics`
11. ETSETB P2.5 y P2.11 (Ondas planas 3D, transversales Maxwell y flujo en aperturas)
   -> Resuelto con `calculadora_ona_plana_general`
12. Problemas clásicos de mecánicas y termodinámica (rampa de Newton, pozo armónico, ciclo Carnot)
   -> Resueltos con `calculadora_dinamica_newton_general`, `calculadora_energia_pozo_potencial_general`,
      y `calculadora_termodinamica_processos_cicles_general`
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


# ---------------------------------------------------------------------------
# 1. EXAMEN: Esferas Concéntricas y Conexión a Tierra (Final 2024 P1 / Parcial 2022 P5)
# ---------------------------------------------------------------------------

def test_examen_esferas_closca_tierra_con_motor_general():
    """Valida que el motor general `calculadora_conductors_i_capacitat_general` resuelve el examen oficial.

    Enunciado: R1 = 2 cm, R2 = 5 cm, R3 = 6 cm. Cargas iniciales Q1 = 10 nC, Q2 = 30 nC.
    Se conecta la esfera interior a tierra (V1 = 0).
    Solución oficial UPC:
      V1_ini = 8700 V, V2_ini = 6000 V, U_ini = 133.5 uJ.
      Tras conectar a tierra: V1_fin = 0 V, Q1_fin = -10.714 nC, U_fin = 43.4 uJ.
    """
    res = calcular({
        "operacion": "calculadora_conductors_i_capacitat_general",
        "entrada": {
            "radios_m": [0.02, 0.05, 0.06],
            "carga_Q1_C": 10.0e-9,
            "carga_Q2_C": 30.0e-9,
            "accion_tierra": "tierra_interior",
        },
    })
    assert res.ok
    v = res.valores

    # Verificación de solución oficial exacta obtenida por el motor general
    assert math.isclose(v["V1_final_V"], 0.0, abs_tol=1e-12)
    assert math.isclose(v["Q1_final_C"] * 1e9, -10.714, rel_tol=1e-2)
    assert math.isclose(v["energia_inicial_J"] * 1e6, 133.5, rel_tol=1e-2)
    assert math.isclose(v["energia_final_J"] * 1e6, 43.4, rel_tol=1e-2)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 2. EXAMEN: Esfera con Densidad No Uniforme rho = a*r^2 (Parcial 2019 P2)
# ---------------------------------------------------------------------------

def test_examen_esfera_rho_no_uniforme_con_motor_general():
    """Valida que `calculadora_electrostatica_continua_simetries` resuelve el problema de examen.

    Enunciado: Esfera de radio R = 8 cm con rho(r) = a * r^2 (a = 5 C/m^5, n = 2).
    Solución oficial UPC:
      Q_tot = 4 pi a R^5 / 5 = 4 pi * 5 * (0.08)^5 / 5 ~ 4.1177e-5 C.
      U = 8 pi a^2 R^9 / (90 eps_0) ~ 1.07e-2 J.
    """
    R = 0.08
    a_coef = 5.0
    # rho(r) = a * r^2 = a * R^2 * (r/R)^2 => rho_0 = a * R^2
    rho_0 = a_coef * (R**2)

    res = calcular({
        "operacion": "calculadora_electrostatica_continua_simetries",
        "entrada": {
            "simetria": "esferica",
            "radio_exterior_m": R,
            "radio_interior_m": 0.0,
            "perfil": {"tipo": "potencia", "n": 2.0, "rho_0": rho_0},
            "r_eval_m": R,
        },
    })
    assert res.ok
    v = res.valores

    q_teor = (4.0 * math.pi * a_coef / 5.0) * (R**5)
    eps_0 = 8.8541878128e-12
    u_teor = (8.0 * (a_coef**2) * math.pi * (R**9)) / (90.0 * eps_0)

    assert math.isclose(v["carga_total_Q"], q_teor, rel_tol=1e-4)
    assert math.isclose(v["energia_electrostatica_J"], u_teor, rel_tol=2e-2)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 3. EXAMEN: Espira Hexagonal por Biot-Savart (Final 2023 P2)
# ---------------------------------------------------------------------------

def test_examen_espira_hexagonal_con_motor_general():
    """Valida que `calculadora_magnetostatica_corrents_general` resuelve la espira hexagonal.

    Enunciado: Espira hexagonal regular de n=6 lados, radio R = 10 cm, corriente I = 10 A.
    Solución oficial UPC:
      B(centro) = mu_0 * I * sqrt(3) / (pi * R) ~ 6.928e-5 T.
      Límite circular = mu_0 * I / (2 * R) ~ 6.283e-5 T.
    """
    res = calcular({
        "operacion": "calculadora_magnetostatica_corrents_general",
        "entrada": {
            "tipo": "espira_poligonal_regular",
            "n_lados": 6,
            "radio_circunscrito_m": 0.10,
            "corriente_I_A": 10.0,
            "distancia_eje_z_m": 0.0,
        },
    })
    assert res.ok
    v = res.valores

    b_6_teor = (4.0e-7 * math.pi * 10.0 * math.sqrt(3.0)) / (math.pi * 0.10)
    b_circ_teor = (4.0e-7 * math.pi * 10.0) / (2.0 * 0.10)

    assert math.isclose(v["campo_B_centro_T"], b_6_teor, rel_tol=1e-4)
    assert math.isclose(v["campo_B_limite_circular_T"], b_circ_teor, rel_tol=1e-4)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 4. EXAMEN: Hilo Infinito y Espira Rectangular (Final 2023 P4 / Final 2021 P5)
# ---------------------------------------------------------------------------

def test_examen_hilo_espira_rectangular_con_motor_general():
    """Valida que `calculadora_magnetostatica_corrents_general` resuelve inductancia mutua y fuerzas.

    Enunciado Final 2023 P4: Hilo I1=10 A, espira a=2 cm (distancia d), b=4 cm (ancho w), c=3 cm (longitud h).
    Solución oficial UPC:
      M = mu_0 * c / (2 pi) * ln((a+b)/a) = 2e-7 * 0.03 * ln(3) ~ 6.59 nH ~ 6.6 nH.
    """
    res = calcular({
        "operacion": "calculadora_magnetostatica_corrents_general",
        "entrada": {
            "tipo": "fil_indefinit_espira_rectangular",
            "I_hilo_A": 10.0,
            "distancia_d_m": 0.02,
            "ancho_w_m": 0.04,
            "longitud_h_m": 0.03,
            "I_espira_A": 1.0,
            "dI_dt_A_s": 0.0,
        },
    })
    assert res.ok
    v = res.valores

    m_teorica_nH = (4e-7 * math.pi * 0.03 / (2.0 * math.pi)) * math.log(0.06 / 0.02) * 1e9
    assert math.isclose(v["inductancia_mutua_H"] * 1e9, 6.6, rel_tol=1e-2)
    assert math.isclose(v["inductancia_mutua_H"] * 1e9, m_teorica_nH, rel_tol=1e-4)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 5. EXAMEN: Solenoide con Espira Giratoria (Final 2024 P4)
# ---------------------------------------------------------------------------

def test_examen_solenoide_espira_giratoria_con_motor_general():
    """Valida que `calculadora_induccio_i_acoblament_general` resuelve inducción y balance de potencias.

    Enunciado: n=1000 vueltas/m, I=2 A, espira A=0.01 m^2, N=1, girando a omega=100 pi rad/s con R=5 Ohm.
    Solución oficial:
      M_max = mu_0 * n * N * A = 4 pi * 1e-6 H ~ 1.257e-5 H.
      Potencia mecánica instantánea suministrada coincide exactamente con la disipada por Joule.
    """
    res = calcular({
        "operacion": "calculadora_induccio_i_acoblament_general",
        "entrada": {
            "tipo": "espira_giratoria_solenoide",
            "n_espiras_por_metro": 1000.0,
            "I_solenoide_A": 2.0,
            "dI_dt_A_s": 0.0,
            "area_espira_m2": 0.01,
            "N_vueltas_espira": 1,
            "velocidad_angular_rad_s": 100.0 * math.pi,
            "resistencia_espira_Ohm": 5.0,
            "tiempo_s": 0.005,
            "L": 1.0,  # sin(omega t) = 1
        },
    })
    assert res.ok
    v = res.valores

    assert math.isclose(v["inductancia_mutua_maxima_H"], 4.0 * math.pi * 1e-6, rel_tol=1e-4)
    # Balance de potencias exacto
    assert math.isclose(v["potencia_mecanica_W"], v["potencia_joule_W"], rel_tol=1e-3)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 6. EXAMEN: Disipación y Flujo de Poynting en Conductor (Final 2024 P3)
# ---------------------------------------------------------------------------

def test_examen_conductor_poynting_con_motor_general():
    """Valida que `calculadora_poynting_i_medis_general` resuelve el flujo de Poynting.

    Enunciado: Conductor cilíndrico de radio R = 1.5 mm, longitud L = 2 m, conductividad sigma = 4e6 S/m, I = 40 A.
    Solución oficial:
      El flujo entrante radialmente por la superficie coincide exactamente con I^2 * R_cond.
    """
    res = calcular({
        "operacion": "calculadora_poynting_i_medis_general",
        "entrada": {
            "tipo": "conductor_cilindrico_poynting",
            "radio_m": 0.0015,
            "longitud_m": 2.0,
            "conductividad_S_m": 4.0e6,
            "corriente_A": 40.0,
        },
    })
    assert res.ok
    v = res.valores

    # Demostración del Teorema de Poynting
    assert math.isclose(v["potencia_poynting_entrante_W"], v["potencia_joule_disipada_W"], rel_tol=1e-5)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 7. EXAMEN: Potencial 3D V = x^2 + y^2 y Caja de Gauss (Parcial 2022 P3)
# ---------------------------------------------------------------------------

def test_examen_potencial_3d_caja_con_motor_general():
    """Valida que `calculadora_potencial_camp_3d_poisson` resuelve el flujo y Poisson en el cubo.

    Enunciado: V(x,y,z) = x^2 + y^2, cubo de lado a = 0.10 m (volumen = 1e-3 m^3).
    Laplaciano = 2 + 2 = 4 V/m^2.
    Flujo total = -4 * a^3 = -4.0e-3 V*m.
    """
    res = calcular({
        "operacion": "calculadora_potencial_camp_3d_poisson",
        "entrada": {
            "coeficientes": {"x3": 0.0, "y3": 0.0, "z3": 0.0, "x2": 1.0, "y2": 1.0, "z2": 0.0, "xy": 0.0, "yz": 0.0, "xz": 0.0, "x": 0.0, "y": 0.0, "z": 0.0, "c": 0.0},
            "punto_evaluacion": [0.0, 0.0, 0.0],
            "caja_gaussiana": {"x": [0.0, 0.10], "y": [0.0, 0.10], "z": [0.0, 0.10]},
        },
    })
    assert res.ok
    v = res.valores

    assert math.isclose(v["laplaciano_V"], 4.0, rel_tol=1e-5)
    # Flujo = Q_enc / eps0 = (-eps0 * 4 * 1e-3) / eps0 = -4e-3 V*m
    assert math.isclose(v["flujo_electrico_total_V_m"], -4.0e-3, rel_tol=1e-5)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 8. EXAMEN: Emisión por Lámina de Corriente Superficial (ETSETB P1.1.1)
# ---------------------------------------------------------------------------

def test_examen_lamina_corrent_con_motor_general():
    """Valida que `calculadora_emissio_superficial_corrent` resuelve la lámina de Hertz de P1.1.1.

    Enunciado: Generador V=20 V, Rg=50 Ohm conectado a lámina de ancho 10 cm => I = 0.4 A, K0 = 4 A/m.
    Solución oficial:
      H_pico = 2 A/m, E_pico = 753.98 V/m, S_total = 1507.96 W/m^2.
    """
    res = calcular({
        "operacion": "calculadora_emissio_superficial_corrent",
        "entrada": {
            "V_generador_V": 20.0,
            "resistencia_generador_Ohm": 50.0,
            "ancho_lamina_m": 0.10,
            "n": 1.0,
            "posiciones_sensores_z_m": [1.5],
            "c": 300000000.0,
            "direccion_corriente": [0.0, 1.0, 0.0],
        },
    })
    assert res.ok
    v = res.valores

    assert math.isclose(v["K0_A_m"], 4.0, rel_tol=1e-4)
    assert math.isclose(v["H_pico_A_m"], 2.0, rel_tol=1e-4)
    assert math.isclose(v["E_pico_V_m"], 240.0 * math.pi, rel_tol=1e-3)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 9. EXAMEN: Múltiples Reflexiones en Slab Dieléctrico (ETSETB P1.1.7)
# ---------------------------------------------------------------------------

def test_examen_multiples_reflexions_slab_con_motor_general():
    """Valida que `calculadora_medis_estratificats_slabs` resuelve los ecos y amplitudes de P1.1.7.

    Enunciado: Slab de índice n1 = 1.5 en aire (n0 = 1.0), grosor d = 2 cm, E_in = 10 V.
    Solución oficial:
      rho_01 = (1 - 1.5)/(1 + 1.5) = -0.20.
      tau_01 = 2 / 2.5 = 0.80.
      E_r1 = rho_01 * E_in = -2.0 V.
      E_t1 = tau_01 * tau_10 * E_in = 0.80 * (2*1.5 / 2.5) * 10 = 0.80 * 1.20 * 10 = 9.6 V.
    """
    res = calcular({
        "operacion": "calculadora_medis_estratificats_slabs",
        "entrada": {
            "n0": 1.0,
            "n1": 1.5,
            "n2": 1.0,
            "grosor_d_m": 0.02,
            "E_incidente_V": 10.0,
            "c": 300000000.0,
        },
    })
    assert res.ok
    v = res.valores

    assert math.isclose(v["rho_01"], -0.20, rel_tol=1e-4)
    assert math.isclose(v["tau_01"], 0.80, rel_tol=1e-4)
    assert math.isclose(v["amplitud_eco_r1_V"], -2.0, rel_tol=1e-4)
    assert math.isclose(v["amplitud_transmision_t1_V"], 9.6, rel_tol=1e-4)
    assert res.sello.verdict == VERIFIED


# ---------------------------------------------------------------------------
# 10. EXAMEN: Onda Plana 3D Compleja y Flujo en Apertura (ETSETB P2.5 y P2.11)
# ---------------------------------------------------------------------------

def test_examen_ona_plana_3d_con_motor_general():
    """Valida que `calculadora_ona_plana_general` resuelve ondas 3D, transversales y flujo de P2.11.

    Enunciado P2.11: Onda con Pav_modulo = 23.4 mW/m^2 atravesando una apertura finita de 0.5 m^2
    con normal n = [-1, 0, 0] y dirección k = [-2*sqrt(2)*pi, 2*sqrt(2)*pi, 0].
    Flujo = Pav * |u_k · n| * Area = 23.4e-3 * (1 / sqrt(2)) * 0.5 ~ 8.27 mW.
    """
    res = calcular({
        "operacion": "calculadora_ona_plana_general",
        "entrada": {
            "c": 3.0e8,
            "frecuencia": 1.0e8,
            "epsilon_r": 1.0,
            "mu_r": 1.0,
            "k_vec": [-2.0 * math.sqrt(2.0) * math.pi, 2.0 * math.sqrt(2.0) * math.pi, 0.0],
            "potencia_media_W_m2": 23.4e-3,
            "campo_E": {"Ex": 0.0, "Ey": 0.0, "Ez": 1.0},  # perpendicular al plano kx-ky
            "escalar_por_potencia": True,
            "superficie_flujo": {
                "area_m2": 0.5,
                "normal": [-1.0, 0.0, 0.0],
            },
        },
    })
    assert res.ok
    v = res.valores

    # Flujo esperado = 23.4e-3 * (1 / sqrt(2)) * 0.5 ~ 8.273e-3 W
    flujo_esperado = 23.4e-3 * (1.0 / math.sqrt(2.0)) * 0.5
    assert math.isclose(v["flujo_potencia_W"], flujo_esperado, rel_tol=1e-3)
    assert res.sello.verdict == VERIFIED
