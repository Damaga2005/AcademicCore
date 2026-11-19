# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Motores Universales de Electromagnetismo Básico e Intermedio.

Verifica los 6 motores físicos generales parametrizables:
1. calculadora_electrostatica_continua_simetries
2. calculadora_potencial_camp_3d_poisson
3. calculadora_conductors_i_capacitat_general
4. calculadora_magnetostatica_corrents_general
5. calculadora_induccio_i_acoblament_general
6. calculadora_poynting_i_medis_general
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


def test_motor_electrostatica_continua_gauss():
    """Valida Gauss para distribución esférica no uniforme con rho(r) = rho0 (r/R)^2."""
    res = calcular({
        "operacion": "calculadora_electrostatica_continua_simetries",
        "entrada": {
            "simetria": "esferica",
            "radio_exterior_m": 0.20,  # 20 cm
            "radio_interior_m": 0.0,
            "perfil": {"tipo": "potencia", "n": 2.0, "rho_0": 5.0e-5},
            "r_eval_m": 0.10,  # Dentro de la esfera
        },
    })
    assert res.ok
    v = res.valores
    # Q_tot = 4 pi rho0 / 5 * R^3 = 4 * pi * 5e-5 / 5 * 0.2^3 = 4 pi * 1e-5 * 0.008 ~ 1.0053e-6 C
    assert v["carga_total_Q"] > 0
    assert v["E_eval_V_m"] > 0
    assert v["V_eval_V"] > v["V_superficie_V"]  # El potencial decrece hacia el exterior
    assert v["energia_electrostatica_J"] > 0
    assert res.sello.verdict == VERIFIED


def test_motor_potencial_3d_poisson_y_divergencia():
    """Valida campo eléctrico, laplaciano y flujo de Gauss en prisma 3D."""
    # V(x,y,z) = 3 x^2 + 4 y^2 + 5 z^2
    # Laplaciano = 2(3) + 2(4) + 2(5) = 6 + 8 + 10 = 24 V/m2
    # rho = -eps0 * 24 C/m3
    res = calcular({
        "operacion": "calculadora_potencial_camp_3d_poisson",
        "entrada": {
            "coeficientes": {"x3": 0.0, "y3": 0.0, "z3": 0.0, "x2": 3.0, "y2": 4.0, "z2": 5.0, "xy": 0.0, "yz": 0.0, "xz": 0.0, "x": 0.0, "y": 0.0, "z": 0.0, "c": 0.0},
            "punto_evaluacion": [1.0, 1.0, 1.0],
            "caja_gaussiana": {"x": [-0.5, 0.5], "y": [-0.5, 0.5], "z": [-0.5, 0.5]},
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["laplaciano_V"], 24.0, rel_tol=1e-5)
    # Ex = -6x = -6 V/m, Ey = -8y = -8 V/m, Ez = -10z = -10 V/m
    assert v["campo_E_vector"] == [-6.0, -8.0, -10.0]
    # Flujo total debe coincidir con Q_enc / eps0 por teorema de la divergencia
    assert math.isclose(v["flujo_electrico_total_V_m"], v["flujo_electrico_gauss_V_m"], rel_tol=1e-4)
    assert res.sello.verdict == VERIFIED


def test_motor_conductores_esferas_tierra():
    """Valida redistribución de carga y energía en corteza con conexión a tierra."""
    # Final UPC 29/05/2024 P1: R1=2cm, R2=5cm, R3=6cm, Q1=10nC, Q2=30nC
    res_tierra_in = calcular({
        "operacion": "calculadora_conductors_i_capacitat_general",
        "entrada": {
            "radios_m": [0.02, 0.05, 0.06],
            "carga_Q1_C": 10.0e-9,
            "carga_Q2_C": 30.0e-9,
            "accion_tierra": "tierra_interior",
        },
    })
    assert res_tierra_in.ok
    v = res_tierra_in.valores
    # Al conectar interior a tierra, V1 = 0
    assert math.isclose(v["V1_final_V"], 0.0, abs_tol=1e-12)
    # Q1' inducida debe ser negativa para compensar Q2 exterior
    assert v["Q1_final_C"] < 0
    assert math.isclose(v["Q2_final_C"], 30.0e-9, rel_tol=1e-4)
    assert v["energia_final_J"] < v["energia_inicial_J"]  # Se disipa energía al conectar a tierra
    assert res_tierra_in.sello.verdict == VERIFIED


def test_motor_magnetostatica_poligonal_y_limite_circular():
    """Valida espira regular de N lados y convergencia continua a la espira circular."""
    R = 0.10
    I = 5.0
    # N=4 (cuadrado)
    res_cuad = calcular({
        "operacion": "calculadora_magnetostatica_corrents_general",
        "entrada": {
            "tipo": "espira_poligonal_regular",
            "n_lados": 4,
            "radio_circunscrito_m": R,
            "corriente_I_A": I,
            "distancia_eje_z_m": 0.0,
        },
    })
    assert res_cuad.ok
    # B_cuad = (mu0 4 I / (2 pi R)) * tan(pi/4) = 2 mu0 I / (pi R)
    b_cuad_teorico = 2.0 * (4.0 * math.pi * 1e-7) * I / (math.pi * R)
    assert math.isclose(res_cuad.valores["campo_B_centro_T"], b_cuad_teorico, rel_tol=1e-4)

    # N=1000 (límite circular)
    res_circ = calcular({
        "operacion": "calculadora_magnetostatica_corrents_general",
        "entrada": {
            "tipo": "espira_poligonal_regular",
            "n_lados": 1000,
            "radio_circunscrito_m": R,
            "corriente_I_A": I,
            "distancia_eje_z_m": 0.0,
        },
    })
    assert res_circ.ok
    assert math.isclose(res_circ.valores["campo_B_centro_T"], res_circ.valores["campo_B_limite_circular_T"], rel_tol=1e-3)
    assert res_circ.sello.verdict == VERIFIED


def test_motor_induccio_espira_giratoria_solenoide():
    """Valida inducción de Faraday, fem y balance electromecánico P_mec == P_elec."""
    res = calcular({
        "operacion": "calculadora_induccio_i_acoblament_general",
        "entrada": {
            "tipo": "espira_giratoria_solenoide",
            "n_espiras_por_metro": 2000.0,
            "I_solenoide_A": 3.0,
            "dI_dt_A_s": 0.0,
            "area_espira_m2": 0.02,
            "N_vueltas_espira": 5,
            "velocidad_angular_rad_s": 50.0 * math.pi,
            "resistencia_espira_Ohm": 2.0,
            "tiempo_s": 0.005,
            "L": 1.0,  # sin(omega t) != 0
        },
    })
    assert res.ok
    v = res.valores
    assert v["fem_inducida_total_V"] != 0.0
    assert v["corriente_inducida_A"] != 0.0
    assert v["par_mecanico_N_m"] > 0
    # Potencia mecánica entregada por el eje externo coincide exactamente con la disipación Joule en la espira
    assert math.isclose(v["potencia_mecanica_W"], v["potencia_joule_W"], rel_tol=1e-3)
    assert res.sello.verdict == VERIFIED


def test_motor_poynting_conductor_cilindrico():
    """Valida teorema de Poynting: el flujo radial entrante coincide exactamente con I^2 R."""
    res = calcular({
        "operacion": "calculadora_poynting_i_medis_general",
        "entrada": {
            "tipo": "conductor_cilindrico_poynting",
            "radio_m": 0.002,     # 2 mm
            "longitud_m": 2.5,    # 2.5 m
            "conductividad_S_m": 5.8e7,
            "corriente_A": 25.0,  # 25 A
        },
    })
    assert res.ok
    v = res.valores
    # P_in == P_joule
    assert math.isclose(v["potencia_poynting_entrante_W"], v["potencia_joule_disipada_W"], rel_tol=1e-5)
    assert v["resistencia_conductor_Ohm"] > 0
    assert res.sello.verdict == VERIFIED
