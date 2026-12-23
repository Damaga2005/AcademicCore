# SPDX-License-Identifier: MIT
"""Pruebas unitarias para PHYSICS_LAB - Parte 3: Termodinámica y Mecánica Estadística."""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics import calcular


def test_equilibrio_termico_ejemplo_2_e1():
    """Valida el Ejemplo 2.e1 de los apuntes de la UPC:
    C_A = 350 J/K a 27 °C, C_B = 50 J/K a 83 °C => T_eq = 34 °C.
    """
    res = calcular({
        "operacion": "equilibrio_termico_contacto",
        "entrada": {
            "C_A": 350.0,
            "T_A": 27.0,
            "C_B": 50.0,
            "T_B": 83.0,
            "en_kelvin": False,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["temperatura_equilibrio_C"], 34.0, abs_tol=1e-4)
    calores = v["calores_transferidos_J"]
    assert math.isclose(calores["A"], 2450.0, rel_tol=1e-3)
    assert math.isclose(calores["B"], -2450.0, rel_tol=1e-3)
    assert v["variacion_entropia_universo"] > 0.0


def test_conduccion_termica_fourier_ejemplo_2_e2():
    """Valida la conducción 1D en pared simple de madera (Ejemplo 2.e2 UPC):
    S = 18 m^2, Delta_T = 23 K, e = 0.30 m, kappa = 0.13 W/(m K).
    """
    res = calcular({
        "operacion": "conduccion_termica_fourier",
        "entrada": {
            "S": 18.0,
            "delta_T": 23.0,
            "espesor": 0.30,
            "conductividad": 0.13,
        },
    })
    assert res.ok
    v = res.valores
    # R_term = 0.30 / (0.13 * 18) = 0.1282 K/W
    assert math.isclose(v["resistencia_termica_total"], 0.1282, rel_tol=1e-2)
    # I = 23 / 0.1282 = 179.4 W
    assert math.isclose(v["corriente_termica_I_W"], 179.4, rel_tol=1e-2)


def test_conduccion_cilindrica_transitorio_ejemplo_2_e3():
    """Valida la constante de tiempo tau en cilindro de vidrio con agua (Ejemplo 2.e3 UPC):
    tau ≈ 230 s (≈ 3.8 min).
    """
    res = calcular({
        "operacion": "conduccion_cilindrica_transitorio",
        "entrada": {
            "R1": 0.040,
            "R2": 0.042,
            "L": 0.150,
            "conductividad": 0.70,
            "T_inicial": 5.0,
            "T_exterior": 25.0,
            "densidad_fluido": 1000.0,
            "calor_especifico_fluido": 4185.6,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["constante_tiempo_tau_s"], 230.0, rel_tol=0.05)
    assert math.isclose(v["constante_tiempo_minutos"], 3.83, rel_tol=0.05)


def test_radiacion_stefan_boltzmann_ejemplo_2_e4():
    """Valida la radiación neta de una estufa cilíndrica (Ejemplo 2.e4 UPC):
    r = 0.20 m, l = 0.40 m, alfa = 0.90, T_H = 200 °C, T_C = 25 °C.
    Q_neta ≈ 1600 W (1.6 kW).
    """
    res = calcular({
        "operacion": "radiacion_stefan_boltzmann",
        "entrada": {
            "T_H": 200.0,
            "T_C": 25.0,
            "r": 0.20,
            "l": 0.40,
            "emisividad": 0.90,
            "en_kelvin": False,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["potencia_neta_radiada_W"], 1600.0, rel_tol=0.05)


def test_ley_desplazamiento_wien():
    """Valida la longitud de onda de emisión máxima para el cuerpo humano (T = 36.5 °C).
    lambda_max ≈ 9.36 um.
    """
    res = calcular({
        "operacion": "ley_desplazamiento_wien",
        "entrada": {"T": 36.5 + 273.15},
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["lambda_max_micrometros"], 9.36, rel_tol=1e-2)


def test_conveccion_termica():
    """Valida el flujo convectivo de Newton con resistencia electrotérmica."""
    res = calcular({
        "operacion": "conveccion_termica",
        "entrada": {
            "h": 15.0,
            "S": 2.0,
            "T_H": 70.0,
            "T_0": 20.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["potencia_convectiva_W"], 15.0 * 2.0 * 50.0, rel_tol=1e-5)


def test_gas_ideal_estado():
    """Valida la ecuación de estado p*V = n*R*T con comprobación macro/microscópica."""
    res = calcular({
        "operacion": "gas_ideal_estado",
        "entrada": {
            "p": 101325.0,
            "V": 0.024,
            "T": 293.15,
        },
    })
    assert res.ok
    v = res.valores
    assert v["moles_n"] > 0
    assert math.isclose(v["presion_Pa"] * v["volumen_m3"], v["moles_n"] * 8.3144626 * v["temperatura_K"], rel_tol=1e-4)


def test_equiparticion_energia_gas():
    """Valida los calores específicos de un gas diatómico (f=5): cv=2.5R, cp=3.5R, gamma=1.4."""
    res = calcular({
        "operacion": "equiparticion_energia_gas",
        "entrada": {
            "tipo": "diatomico",
            "n": 2.0,
            "T": 300.0,
        },
    })
    assert res.ok
    v = res.valores
    assert v["grados_libertad_f"] == 5
    assert math.isclose(v["coeficiente_adiabatico_gamma"], 1.4, rel_tol=1e-4)
    assert math.isclose(v["cp_molar"] - v["cv_molar"], 8.3144626, rel_tol=1e-4)


def test_proceso_termodinamico_isotermo_y_adiabatico():
    """Valida procesos cuasiestáticos bajo el Primer Principio IUPAC (Delta U = Q + W)."""
    # Isotermo: Delta(U) = 0, W = -Q
    res_iso = calcular({
        "operacion": "proceso_termodinamico",
        "entrada": {
            "proceso": "isotermo",
            "n": 1.0,
            "p1": 100000.0,
            "V1": 0.020,
            "V2": 0.040,
            "grados_libertad": 5,
        },
    })
    assert res_iso.ok
    v_iso = res_iso.valores
    assert math.isclose(v_iso["variacion_energia_interna_Delta_U_J"], 0.0, abs_tol=1e-6)
    assert math.isclose(v_iso["calor_Q_J"], -v_iso["trabajo_W_IUPAC_J"], rel_tol=1e-5)

    # Adiabático: Q = 0, W = Delta(U)
    res_adi = calcular({
        "operacion": "proceso_termodinamico",
        "entrada": {
            "proceso": "adiabatico",
            "n": 1.0,
            "p1": 100000.0,
            "V1": 0.020,
            "V2": 0.040,
            "grados_libertad": 5,
        },
    })
    assert res_adi.ok
    v_adi = res_adi.valores
    assert math.isclose(v_adi["calor_Q_J"], 0.0, abs_tol=1e-9)
    assert math.isclose(v_adi["trabajo_W_IUPAC_J"], v_adi["variacion_energia_interna_Delta_U_J"], rel_tol=1e-5)


def test_ciclo_carnot():
    """Valida la máquina térmica de Carnot (rendimiento eta = 1 - TC/TH e igualdad de Clausius)."""
    res = calcular({
        "operacion": "ciclo_carnot",
        "entrada": {
            "T_H": 600.0,
            "T_C": 300.0,
            "n": 1.0,
            "razon_expansion": 2.0,
            "en_kelvin": True,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["rendimiento_carnot"], 0.50, rel_tol=1e-5)
    assert math.isclose(v["integral_clausius"], 0.0, abs_tol=1e-9)
    assert math.isclose(v["COP_refrigerador"], 1.0, rel_tol=1e-5)
    assert math.isclose(v["COP_bomba_calor"], 2.0, rel_tol=1e-5)


def test_variacion_entropia_gas_ideal():
    """Valida la variación de entropía por dual path (TV vs Tp) y en expansión libre de Joule."""
    res = calcular({
        "operacion": "variacion_entropia_gas_ideal",
        "entrada": {
            "n": 1.0,
            "T1": 300.0,
            "V1": 0.010,
            "T2": 450.0,
            "V2": 0.030,
            "grados_libertad": 5,
            "expansion_libre": False,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["delta_S_J_K"], v["delta_S_camino_Tp"], rel_tol=1e-5)

    # Expansión libre de Joule: Delta(S_U) > 0
    res_joule = calcular({
        "operacion": "variacion_entropia_gas_ideal",
        "entrada": {
            "expansion_libre": True,
            "V1": 0.010,
            "V2": 0.020,
            "n": 1.0,
        },
    })
    assert res_joule.ok
    assert res_joule.valores["delta_S_universo"] > 0


def test_entropia_boltzmann():
    """Valida la relación microscópica S = k_B * ln(Omega) y su equivalencia macroscópica."""
    res = calcular({
        "operacion": "entropia_boltzmann",
        "entrada": {
            "modo": "expansion_volumen",
            "n": 1.0,
            "V1": 0.010,
            "V2": 0.020,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["delta_S_J_K"], v["delta_S_macro_J_K"], rel_tol=1e-5)


def test_maxwell_boltzmann_velocidades_ejemplo_1_e1():
    """Valida el Ejemplo 1.e1 UPC: rapideces RMS para O2 (≈478 m/s) y N2 (≈511 m/s) a 20 °C."""
    res_o2 = calcular({
        "operacion": "distribucion_maxwell_boltzmann_velocidades",
        "entrada": {
            "T": 293.15,
            "M_mol": 0.032,
            "en_kelvin": True,
        },
    })
    assert res_o2.ok
    v_o2 = res_o2.valores
    assert math.isclose(v_o2["rapidez_rms_m_s"], 478.0, rel_tol=0.01)

    res_n2 = calcular({
        "operacion": "distribucion_maxwell_boltzmann_velocidades",
        "entrada": {
            "T": 293.15,
            "M_mol": 0.028,
            "en_kelvin": True,
        },
    })
    assert res_n2.ok
    v_n2 = res_n2.valores
    assert math.isclose(v_n2["rapidez_rms_m_s"], 511.0, rel_tol=0.01)

    # Razón característica 1 : 1.128 : 1.225
    assert math.isclose(v_o2["razon_media_sobre_probable"], math.sqrt(4.0 / math.pi), rel_tol=1e-4)
    assert math.isclose(v_o2["razon_rms_sobre_probable"], math.sqrt(1.5), rel_tol=1e-4)


def test_maxwell_boltzmann_energias_ejemplo_6_e1():
    """Valida el Ejemplo 6.e1 UPC: paso sobre barrera U0 = 50 meV a 100 K y 300 K."""
    res_100k = calcular({
        "operacion": "distribucion_maxwell_boltzmann_energias",
        "entrada": {
            "T": 100.0,
            "U0": 0.050,
            "unidades_energia": "eV",
        },
    })
    assert res_100k.ok
    v_100k = res_100k.valores
    # A 100 K: kB*T ≈ 8.62 meV, x ≈ 5.80, P(eps > U0) ≈ 0.8%
    assert math.isclose(v_100k["k_B_T_meV"], 8.617, rel_tol=1e-2)
    assert math.isclose(v_100k["probabilidad_superar_barrera"], 0.0082, rel_tol=0.15)

    res_300k = calcular({
        "operacion": "distribucion_maxwell_boltzmann_energias",
        "entrada": {
            "T": 300.0,
            "U0": 0.050,
            "unidades_energia": "eV",
        },
    })
    assert res_300k.ok
    v_300k = res_300k.valores
    # A 300 K: kB*T ≈ 25.85 meV, x ≈ 1.93, P_asintotica ≈ 22.7%, P_exacta ≈ 27.6%
    assert math.isclose(v_300k["k_B_T_meV"], 25.85, rel_tol=1e-2)
    assert math.isclose(v_300k["probabilidad_asintotica"], 0.227, rel_tol=0.05)
    assert math.isclose(v_300k["probabilidad_superar_barrera"], 0.276, rel_tol=0.05)
