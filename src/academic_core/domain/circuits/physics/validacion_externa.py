# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: validación externa del motor (oleada 6, regla 11 de AGENTS.md).

Catálogo trazable de casos con respuesta oficial o referencia externa:
cada caso transcribe el enunciado (datos en las unidades de la clave de
entrada del motor) y la respuesta oficial publicada; el motor —no el
test— produce el valor comparado. Los casos cuya entrada exigiría
reparametrizar el enunciado fuera del motor se listan como parciales/no
soportados y nunca cuentan como resueltos. Las tolerancias se fijan por
el redondeo de la respuesta oficial (p. ej. 3 cifras -> rel 1e-2) y se
declaran por caso.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.validacion_examenes_mit import CASOS as CASOS_MIT
from academic_core.domain.circuits.physics.validacion_examenes_dispositivos import CASOS as CASOS_DE
from academic_core.domain.circuits.physics.validacion_examenes_ntnu import CASOS as CASOS_NTNU
from academic_core.domain.circuits.physics.validacion_examenes_lmu import CASOS as CASOS_LMU
from academic_core.domain.circuits.physics.validacion_examenes_usask import CASOS as CASOS_USASK
from academic_core.domain.circuits.physics.validacion_examenes_upc import CASOS as CASOS_UPC
from academic_core.domain.circuits.physics.validacion_openstax import EJEMPLOS, SIN_RESOLVER


@dataclass(frozen=True)
class CasoValidacion:
    """Un caso externo: fuente, transcripción del enunciado y respuesta esperada."""

    id: str
    fuente: str
    tipo: str  # oficial | analitico | experimental
    operacion: str
    entrada: dict[str, Any]
    cantidad: str
    esperado: float
    unidad: str
    tol_rel: float
    tol_abs: float
    nota_tolerancia: str


CASOS_VALIDACION: tuple[CasoValidacion, ...] = (
    CasoValidacion(
        id="V01", fuente="UPC Final 29/05/2024 P1 (esferas concéntricas, tierra interior)",
        tipo="oficial", operacion="calculadora_conductors_i_capacitat_general",
        entrada={"radios_m": [0.02, 0.05, 0.06], "carga_Q1_C": 10.0e-9,
                 "carga_Q2_C": 30.0e-9, "accion_tierra": "tierra_interior"},
        cantidad="Q1_final_C", esperado=-10.714e-9, unidad="C",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial a 4 cifras (nC)"),
    CasoValidacion(
        id="V02", fuente="UPC Final 13/06/2023 P2 (espira hexagonal regular, Biot-Savart)",
        tipo="oficial", operacion="calculadora_magnetostatica_corrents_general",
        entrada={"tipo": "espira_poligonal_regular", "n_lados": 6,
                 "radio_circunscrito_m": 0.10, "corriente_I_A": 10.0,
                 "distancia_eje_z_m": 0.0},
        cantidad="campo_B_centro_T", esperado=6.928e-5, unidad="T",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial a 4 cifras"),
    CasoValidacion(
        id="V03", fuente="UPC Final 13/06/2023 P4 (hilo indefinido y espira rectangular)",
        tipo="oficial", operacion="calculadora_magnetostatica_corrents_general",
        entrada={"tipo": "fil_indefinit_espira_rectangular", "I_hilo_A": 10.0,
                 "distancia_d_m": 0.02, "ancho_w_m": 0.04, "longitud_h_m": 0.03,
                 "I_espira_A": 1.0, "dI_dt_A_s": 0.0},
        cantidad="inductancia_mutua_H", esperado=6.6e-9, unidad="H",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial a 2 cifras (6.6 nH)"),
    CasoValidacion(
        id="V04", fuente="UPC Final 29/05/2024 P4 (solenoide con espira interior giratoria)",
        tipo="oficial", operacion="calculadora_induccio_i_acoblament_general",
        entrada={"tipo": "espira_giratoria_solenoide", "n_espiras_por_metro": 1000.0,
                 "I_solenoide_A": 2.0, "dI_dt_A_s": 0.0, "area_espira_m2": 0.01,
                 "N_vueltas_espira": 1, "velocidad_angular_rad_s": 314.1592653589793,
                 "resistencia_espira_Ohm": 5.0, "tiempo_s": 0.005, "L": 1.0},
        cantidad="inductancia_mutua_maxima_H", esperado=1.257e-5, unidad="H",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial a 4 cifras"),
    CasoValidacion(
        id="V05", fuente="UPC Parcial 04/04/2022 P3 (potencial 3D V=x^2+y^2, caja de Gauss)",
        tipo="oficial", operacion="calculadora_potencial_camp_3d_poisson",
        entrada={"coeficientes": {"x3": 0.0, "y3": 0.0, "z3": 0.0, "x2": 1.0, "y2": 1.0,
                                  "z2": 0.0, "xy": 0.0, "yz": 0.0, "xz": 0.0, "x": 0.0,
                                  "y": 0.0, "z": 0.0, "c": 0.0},
                 "punto_evaluacion": [0.0, 0.0, 0.0],
                 "caja_gaussiana": {"x": [0.0, 0.10], "y": [0.0, 0.10], "z": [0.0, 0.10]}},
        cantidad="flujo_electrico_total_V_m", esperado=-4.0e-3, unidad="V m",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="valor exacto del enunciado (-4*a^3)"),
    CasoValidacion(
        id="V06", fuente="UPC ETSETB P1.1.1 (lámina de corriente superficial de Hertz)",
        tipo="oficial", operacion="calculadora_emissio_superficial_corrent",
        entrada={"V_generador_V": 20.0, "resistencia_generador_Ohm": 50.0,
                 "ancho_lamina_m": 0.10, "n": 1.0, "posiciones_sensores_z_m": [1.5],
                 "c": 300000000.0, "direccion_corriente": [0.0, 1.0, 0.0]},
        cantidad="E_pico_V_m", esperado=753.98, unidad="V/m",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial a 5 cifras"),
    CasoValidacion(
        id="V07", fuente="UPC ETSETB P1.1.7 (reflexiones múltiples en slab dieléctrico)",
        tipo="oficial", operacion="calculadora_medis_estratificats_slabs",
        entrada={"n0": 1.0, "n1": 1.5, "n2": 1.0, "grosor_d_m": 0.02,
                 "E_incidente_V": 10.0, "c": 300000000.0},
        cantidad="amplitud_transmision_t1_V", esperado=9.6, unidad="V",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="valor exacto del enunciado"),
    CasoValidacion(
        id="V08", fuente="UPC ETSETB P2.11 (onda plana 3D, flujo por apertura finita)",
        tipo="oficial", operacion="calculadora_ona_plana_general",
        entrada={"c": 3.0e8, "frecuencia": 1.0e8, "epsilon_r": 1.0, "mu_r": 1.0,
                 "k_vec": [-8.885765876316732, 8.885765876316732, 0.0],
                 "potencia_media_W_m2": 23.4e-3,
                 "campo_E": {"Ex": 0.0, "Ey": 0.0, "Ez": 1.0},
                 "escalar_por_potencia": True,
                 "superficie_flujo": {"area_m2": 0.5, "normal": [-1.0, 0.0, 0.0]}},
        cantidad="flujo_potencia_W", esperado=8.27e-3, unidad="W",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial a 3 cifras (8.27 mW)"),
    CasoValidacion(
        id="V09", fuente="UPC Final 29/05/2024 P3 (identidad de Poynting en conductor: flujo entrante = I^2*R)",
        tipo="analitico", operacion="calculadora_poynting_i_medis_general",
        entrada={"tipo": "conductor_cilindrico_poynting", "radio_m": 0.0015,
                 "longitud_m": 2.0, "conductividad_S_m": 4.0e6, "corriente_A": 40.0},
        cantidad="potencia_poynting_entrante_W", esperado=113.17684842090337, unidad="W",
        tol_rel=1e-9, tol_abs=0.0,
        nota_tolerancia="oráculo analítico independiente: I^2*L/(sigma*pi*R^2)"),
    CasoValidacion(
        id="V10", fuente="Referencia experimental: año juliano y órbita terrestre (1 UA, masa solar)",
        tipo="experimental", operacion="calculadora_gravitacio_kepler_orbites",
        entrada={"masa_central_kg": 1.989e30, "masa_satelite_kg": 5.972e24,
                 "r_eval_m": 1.496e11, "r_periapsis_m": 1.496e11, "r_apoapsis_m": 1.496e11},
        cantidad="periodo_orbital_s", esperado=31557600.0, unidad="s",
        tol_rel=1e-2, tol_abs=0.0,
        nota_tolerancia="año juliano 365.25 d; el motor usa G, M y a publicados"),
    CasoValidacion(
        id="V11", fuente="Referencia experimental: pico del espectro solar (~500 nm a 5800 K)",
        tipo="experimental", operacion="ley_desplazamiento_wien",
        entrada={"T": 5800.0},
        cantidad="lambda_max_metros", esperado=5.0e-7, unidad="m",
        tol_rel=1e-2, tol_abs=0.0,
        nota_tolerancia="referencia publicada redonda (~500 nm); T efectiva solar de entrada"),
    CasoValidacion(
        id="V12", fuente="UPC Parcial 03/04/2019 P2 (esfera con densidad rho(r)=a*r^2, a=5, R=8 cm)",
        tipo="oficial", operacion="calculadora_electrostatica_continua_simetries",
        entrada={"simetria": "esferica", "radio_exterior_m": 0.08,
                 "radio_interior_m": 0.0,
                 "perfil": {"tipo": "potencia", "n": 2.0, "a": 5.0},
                 "r_eval_m": 0.08},
        cantidad="carga_total_Q", esperado=4.1177e-5, unidad="C",
        tol_rel=1e-3, tol_abs=0.0,
        nota_tolerancia="oficial a 5 cifras; el motor acepta «a» dentro de perfil (rho=a·r^n)"),
    CasoValidacion(
        id="V13", fuente="UPC EAFO Final 17/01/2020 P2 (guía rectangular, 3 modos a 15 GHz)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "frecuencia_hz": 15.0e9,
                 "lambda_gA_m": 0.0333, "lambda_gB_m": 0.0557,
                 "num_modos_propagandose": 3, "c": 300000000.0,
                 "epsilon_r": 1.0, "mu_r": 1.0},
        cantidad="dimension_a_cm", esperado=2.50, unidad="cm",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO a 3 cifras"),
    CasoValidacion(
        id="V14", fuente="UPC EAFO Final 17/01/2020 P3 (penetración en mar, eps=81, sigma=4 S/m)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 1.5e9,
                 "epsilon_r": 81.0, "conductividad_S_m": 4.0,
                 "E0_incidente_V_m": 79.0, "c": 300000000.0, "tan_delta": 0.0,
                 "mu_r": 1.0, "n1": 1.0, "distancia_evaluacion_m": 0.01,
                 "distancia_sensor_m": 0.05},
        cantidad="alpha_atenuacion_Np_m", esperado=80.4, unidad="Np/m",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO a 3 cifras"),
    CasoValidacion(
        id="V15", fuente="UPC EAFO Final 17/01/2020 P1 (incidencia oblicua n=sqrt(2), Brewster)",
        tipo="oficial", operacion="calculadora_incidencia_oblicua_i_conductors",
        entrada={"frecuencia_hz": 1.5e9, "n1": 1.0, "n2": 1.4142135623730951,
                 "angulo_incidencia_deg": 45.0, "alpha_i_deg": 45.0,
                 "potencia_incidente_W_m2": 4.0, "c": 300000000.0,
                 "tipo_medio_2": "dielectrico"},
        cantidad="angulo_brewster_deg", esperado=54.7356, unidad="deg",
        tol_rel=0.0, tol_abs=0.01, nota_tolerancia="oficial EAFO (atan(n2/n1))"),
    CasoValidacion(
        id="V16", fuente="PAU (bachillerato) modelo de Bohr: transición 3→2 (H-alfa)",
        tipo="experimental", operacion="calculadora_fisica_nuclear_i_particules",
        entrada={"modo": "bohr_atomo", "n_inicial": 3, "n_final": 2},
        cantidad="longitud_onda_foton_nm", esperado=656.3, unidad="nm",
        tol_rel=1e-2, tol_abs=0.0,
        nota_tolerancia="longitud publicada de H-alfa (~656.3 nm)"),
    CasoValidacion(
        id="V17", fuente="PAU (bachillerato) satélite geoestacionario",
        tipo="experimental", operacion="calculadora_camp_gravitatori_newtonia",
        entrada={"modo": "geoestacionario", "m_satelite_kg": 2000.0,
                 "G": 6.6743e-11, "M_central_kg": 5.9722e+24,
                 "R_cuerpo_m": 6371000.0, "periodo_sideral_s": 86164.09},
        cantidad="altura_geoestacionaria_km", esperado=35786.0, unidad="km",
        tol_rel=2e-2, tol_abs=0.0,
        nota_tolerancia="altura GEO publicada (~35786 km)"),
    CasoValidacion(
        id="V18", fuente="PAU (bachillerato) tiro parabólico 45° (v0=20 m/s, g=9.8)",
        tipo="analitico", operacion="calculadora_cinematica_mru_mrua_parabolico",
        entrada={"modo": "tiro_parabolico", "v0": 20.0, "angulo_deg": 45.0,
                 "x0": 0.0, "y0": 0.0, "g": 9.8, "t": 1.444},
        cantidad="alcance_maximo_x_max_m", esperado=40.816326530612244, unidad="m",
        tol_rel=1e-3, tol_abs=0.0,
        nota_tolerancia="oráculo analítico de manual: v0²·sin(2θ)/g"),
    CasoValidacion(
        id="V19", fuente="UPC Parcial EAFO 20/12/2019 (onda plana 3D en n=2, k=π(x+2y−z))",
        tipo="oficial", operacion="calculadora_ona_plana_general",
        entrada={"n": 2.0,
                 "k_vec": [3.141592653589793, 6.283185307179586, -3.141592653589793],
                 "campo_E": {"Ex": {"re": 3.0, "im": 1.7320508075688772},
                             "Ey": {"re": -1.0, "im": -1.7320508075688772},
                             "Ez": {"re": 1.0, "im": -1.7320508075688772}},
                 "c": 300000000.0, "mu_r": 1.0},
        cantidad="frecuencia_MHz", esperado=183.71, unidad="MHz",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO a 5 cifras"),
    CasoValidacion(
        id="V20", fuente="UPC Parcial EAFO 05/12/2019 (elíptica a derechas, AR=3, n=1.5)",
        tipo="oficial", operacion="calculadora_polaritzacio_i_cascada_retardadors",
        entrada={"k_vec": [1.0, 2.0, 0.0],
                 "impedancia_intrinseca_ohm": 251.32741228718342,
                 "base_polarizacion": {"e1": [0.0, 0.0, 1.0],
                                       "e2": [-0.8944271909999159, 0.4472135954999579, 0.0]},
                 "E_proyecciones_base": {"E1": {"re": 3.0, "im": 0.0},
                                         "E2": {"re": 0.0, "im": -1.0}},
                 "potencia_media_W_m2": 2.0, "escalar_por_potencia": True},
        cantidad="relacion_axial_AR", esperado=3.0, unidad="1",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="valor exacto del enunciado (AR=3)"),
    CasoValidacion(
        id="V21", fuente="UPC Problemes de medis amb pèrdues, Problema 2 (muro de piedra 2.45 GHz)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "muro_estratificado_d", "frecuencia_hz": 2.45e9,
                 "n_tilde": [1.7, -0.05], "grosor_muro_m": 0.5,
                 "E0_incidente_V_m": 1.0, "c": 300000000.0},
        cantidad="ratio_potencia_reflejada", esperado=0.0676, unidad="1",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial (Pr/Pi ~ 6.76 %)"),
    CasoValidacion(
        id="V22", fuente="UPC Problemes de medis amb pèrdues, Problema 3 (semiespacio eps=2.25, tanδ=0.3)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 286478897.5654116,
                 "epsilon_r": 2.25, "tan_delta": 0.3, "E0_incidente_V_m": 10.0,
                 "distancia_evaluacion_m": 0.01, "c": 300000000.0,
                 "conductividad_S_m": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "distancia_sensor_m": 0.05},
        cantidad="n_r", esperado=1.5186, unidad="1",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial a 5 cifras"),
    CasoValidacion(
        id="V23", fuente="UPC Parcial EAFO 13/11/2019 (elíptica a izquierdas, RA=3, n=2, 300 MHz)",
        tipo="oficial", operacion="calculadora_polaritzacio_i_cascada_retardadors",
        entrada={"frecuencia_hz": 300e6, "u_k": [1.0, 0.0, 0.0],
                 "impedancia_intrinseca_ohm": 188.49555921538757,
                 "base_polarizacion": {"e1": [0.0, 1.0, 0.0], "e2": [0.0, 0.0, 1.0]},
                 "E_proyecciones_base": {"E1": {"re": 1.0, "im": 0.0},
                                         "E2": {"re": 0.0, "im": 3.0}},
                 "potencia_media_W_m2": 3.7699111843077517, "escalar_por_potencia": True},
        cantidad="relacion_axial_AR", esperado=3.0, unidad="1",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial EAFO (relación axial 3)"),
    CasoValidacion(
        id="V24", fuente="UPC Evaluación continua EAFO 03/11/2020 (onda en −z, n=1.54, 5 GHz)",
        tipo="oficial", operacion="calculadora_ona_plana_general",
        entrada={"n": 1.54, "frecuencia": 5.0e9, "direccion_k": "-z",
                 "campo_H": {"Hx": 12.5e-3, "Hy": 12.5e-3, "Hz": 0.0},
                 "c": 300000000.0, "mu_r": 1.0},
        cantidad="k_modulo_rad_m", esperado=161.27, unidad="rad/m",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO a 5 cifras"),
    CasoValidacion(
        id="V25", fuente="UPC Problemes de medis amb pèrdues P1 (túnel en roca, 600 MHz)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "muro_estratificado_d", "frecuencia_hz": 600e6,
                 "n_tilde": [2.0, -0.2], "E0_incidente_V_m": 0.1,
                 "sensibilidad_Emin_V_m": 0.5e-6, "c": 300000000.0,
                 "grosor_muro_m": 0.5},
        cantidad="grosor_maximo_m", esperado=4.81, unidad="m",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial (d_max < 4.81 m)"),
    CasoValidacion(
        id="V26", fuente="UPC Problemes de medis amb pèrdues P4 (conductor no perfecto, 88.4 MHz)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 88.4e6,
                 "epsilon_r": 1.0, "conductividad_S_m": 5.0e5,
                 "c": 300000000.0, "tan_delta": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "E0_incidente_V_m": 10.0, "distancia_evaluacion_m": 0.01,
                 "distancia_sensor_m": 0.05},
        cantidad="skin_depth_delta_m", esperado=75.7e-6, unidad="m",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial (δ ≈ 75.7 µm a 88.4 MHz)"),
    CasoValidacion(
        id="V27", fuente="UPC Problemes d'incidència i guies, Problema 4 (guía TE10 4×2 cm, 10 GHz, 2 mW)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.04, "b_m": 0.02,
                 "frecuencia_hz": 10.0e9, "modo_operacion": "TE10", "potencia_W": 2.0e-3,
                 "c": 300000000.0, "epsilon_r": 1.0, "mu_r": 1.0},
        cantidad="E0_pico_V_m", esperado=63.77, unidad="V/m",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial (E0 pico TE10)"),
    CasoValidacion(
        id="V28", fuente="UPC Problemes d'incidència i guies, Problema 1 (guía monomodo 2×1 cm)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.02, "b_m": 0.01,
                 "frecuencia_hz": 10.0e9, "c": 300000000.0, "epsilon_r": 1.0,
                 "mu_r": 1.0, "modo_operacion": "TE10", "potencia_W": 0.001},
        cantidad="ancho_banda_monomodo_GHz", esperado=7.5, unidad="GHz",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial (monomodo 7.5–15 GHz)"),
    CasoValidacion(
        id="V29", fuente="UPC Reevaluación EAFO Junio 2020 P2 (muro con pérdidas, sensor)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 1.0e9,
                 "epsilon_r": 8.75, "conductividad_S_m": 0.167,
                 "potencia_incidente_W_m2": 1.92, "distancia_sensor_m": 0.05,
                 "c": 300000000.0, "tan_delta": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "E0_incidente_V_m": 10.0, "distancia_evaluacion_m": 0.01},
        cantidad="alpha_atenuacion_Np_m", esperado=10.47, unidad="Np/m",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (α ≈ 10.47 Np/m)"),
    CasoValidacion(
        id="V30", fuente="UPC Reevaluación EAFO Junio 2020 P3 (guía monomodo 2.4–3.7 GHz, a 2.6 GHz)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.0625,
                 "b_m": 0.04054054054054054, "frecuencia_hz": 2.6e9,
                 "modo_operacion": "TE10", "c": 300000000.0, "epsilon_r": 1.0,
                 "mu_r": 1.0, "potencia_W": 0.001},
        cantidad="lambda_g_cm", esperado=30.0, unidad="cm",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (λg = 30 cm a 2.6 GHz)"),
    CasoValidacion(
        id="V31", fuente="UPC Reevaluación EAFO Julio 2021 P3 (nieve, n=2.2, tanδ=0.08)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 100e6,
                 "epsilon_r": 4.84, "tan_delta": 0.08, "potencia_incidente_W_m2": 21.75,
                 "c": 300000000.0, "conductividad_S_m": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "E0_incidente_V_m": 10.0, "distancia_evaluacion_m": 0.01,
                 "distancia_sensor_m": 0.05},
        cantidad="n_r", esperado=2.2, unidad="1",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (n_tilde=2.2-j·)"),
    CasoValidacion(
        id="V32", fuente="UPC Reevaluación EAFO Junio 2023 P2 (guía 5×2 cm, 5 GHz, 11 mW)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.05, "b_m": 0.02,
                 "frecuencia_hz": 5.0e9, "modo_operacion": "TE10", "potencia_W": 11.0e-3,
                 "c": 300000000.0, "epsilon_r": 1.0, "mu_r": 1.0},
        cantidad="E0_pico_V_m", esperado=144.0, unidad="V/m",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (E0 pico TE10)"),
    CasoValidacion(
        id="V33", fuente="UPC Reevaluación EAFO Junio 2023 P3 (suelo aislante, sigma=186 S/m, 125 MHz)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 125e6,
                 "epsilon_r": 1.0, "conductividad_S_m": 186.0, "c": 300000000.0,
                 "tan_delta": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "E0_incidente_V_m": 10.0, "distancia_evaluacion_m": 0.01,
                 "distancia_sensor_m": 0.05},
        cantidad="alpha_atenuacion_Np_m", esperado=303.0, unidad="Np/m",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (α ≈ 303 Np/m)"),
    CasoValidacion(
        id="V34", fuente="UPC Reevaluación EAFO Julio 2021 P2 (guía dos modos 5×3 cm a 5.5 GHz, TE10)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.05, "b_m": 0.03,
                 "frecuencia_hz": 5.5e9, "c": 300000000.0, "epsilon_r": 1.0,
                 "mu_r": 1.0, "modo_operacion": "TE10", "potencia_W": 0.001},
        cantidad="lambda_g_cm", esperado=6.51, unidad="cm",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (λg TE10 ≈ 6.51 cm)"),
    CasoValidacion(
        id="V35", fuente="UPC Reevaluación EAFO Julio 2021 P1 (cascada de retardadores, elíptica RH)",
        tipo="oficial", operacion="calculadora_polaritzacio_i_cascada_retardadors",
        entrada={"k_vec": [0.0, 0.0, 1.0], "impedancia_intrinseca_ohm": 376.99111843077515,
                 "E_proyecciones_base": {"E1": {"re": 1.7320508075688772, "im": 0.0},
                                         "E2": {"re": 0.0, "im": -1.0}},
                 "potencia_media_W_m2": 8.5, "escalar_por_potencia": True,
                 "elementos_opticos": [{"tipo": "retardador", "desfase_deg": 90.0,
                                        "eje_rapido_deg": 0.0}]},
        cantidad="relacion_axial_AR", esperado=1.7320508075688772, unidad="1",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial EAFO (AR=√3)"),
    CasoValidacion(
        id="V36", fuente="UPC Reevaluación EAFO Junio 2022 P2 (onda 12 GHz sobre n=√3, Brewster)",
        tipo="oficial", operacion="calculadora_incidencia_oblicua_i_conductors",
        entrada={"frecuencia_hz": 12.0e9, "n1": 1.0, "n2": 1.7320508075688772,
                 "angulo_incidencia_deg": 60.0, "alpha_i_deg": 30.0, "c": 300000000.0,
                 "tipo_medio_2": "dielectrico", "potencia_incidente_W_m2": 1.0},
        cantidad="angulo_brewster_deg", esperado=60.0, unidad="deg",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial EAFO (θB=60°)"),
    CasoValidacion(
        id="V37", fuente="UPC Reevaluación EAFO Junio 2022 P3 (guía 5×2 cm TE10 a 5 GHz)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.05, "b_m": 0.02,
                 "frecuencia_hz": 5.0e9, "modo_operacion": "TE10", "c": 300000000.0,
                 "epsilon_r": 1.0, "mu_r": 1.0, "potencia_W": 0.001},
        cantidad="beta_rad_m", esperado=83.78, unidad="rad/m",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (β TE10)"),
    CasoValidacion(
        id="V38", fuente="UPC Reevaluación EAFO Julio 2025 P2 (guía TM11 4×1.83 cm a 10 GHz)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.04, "b_m": 0.0183,
                 "frecuencia_hz": 10.0e9, "modo_operacion": "TM11", "c": 300000000.0,
                 "epsilon_r": 1.0, "mu_r": 1.0, "potencia_W": 0.001},
        cantidad="lambda_g_cm", esperado=6.88, unidad="cm",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (λg TM11 ≈ 6.88 cm)"),
    CasoValidacion(
        id="V39", fuente="UPC Reevaluación EAFO Junio 2022 P1b (continuo 625 MHz, dieléctrico n=4)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 625e6,
                 "epsilon_r": 16.0, "tan_delta": 0.18, "c": 300000000.0,
                 "conductividad_S_m": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "E0_incidente_V_m": 10.0, "distancia_evaluacion_m": 0.01,
                 "distancia_sensor_m": 0.05},
        cantidad="n_i", esperado=0.36, unidad="1",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (n_tilde=4-j0.36)"),
    CasoValidacion(
        id="V40", fuente="UPC Reevaluación EAFO Junio 2023 P1 (láser 680 nm, polarizador a 30°)",
        tipo="oficial", operacion="calculadora_polaritzacio_i_cascada_retardadors",
        entrada={"k_vec": [0.0, 0.0, 1.0], "impedancia_intrinseca_ohm": 376.99111843077515,
                 "E_proyecciones_base": {"E1": {"re": 1.0, "im": 0.0}, "E2": {"re": 0.0, "im": 0.0}},
                 "elementos_opticos": [{"tipo": "polarizador", "angulo_deg": 30.0}],
                 "potencia_media_W_m2": 16.0, "escalar_por_potencia": True},
        cantidad="potencia_final_W_m2", esperado=12.0, unidad="W/m2",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial EAFO (16·cos²30° = 12 mW)"),
    CasoValidacion(
        id="V41", fuente="UPC Reevaluación EAFO Junio 2024 P1 (láser 680 nm 45°, rho_perp=-0.71)",
        tipo="oficial", operacion="calculadora_incidencia_oblicua_i_conductors",
        entrada={"frecuencia_hz": 441176470588235.3, "n1": 1.0, "n2": 4.23,
                 "angulo_incidencia_deg": 45.0, "alpha_i_deg": 0.0, "c": 300000000.0,
                 "tipo_medio_2": "dielectrico", "potencia_incidente_W_m2": 1.0},
        cantidad="rho_TE.modulo", esperado=0.71, unidad="1",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (|rho_perp| = 0.71)"),
    CasoValidacion(
        id="V42", fuente="UPC Reevaluación EAFO Julio 2026 P3 (guía TE10, λg=3.75 cm a 10 GHz)",
        tipo="oficial", operacion="calculadora_guia_ones_rectangular_i_slab",
        entrada={"tipo_guia": "rectangular_metalica", "a_m": 0.025, "b_m": 0.0125,
                 "frecuencia_hz": 10.0e9, "modo_operacion": "TE10", "c": 300000000.0,
                 "epsilon_r": 1.0, "mu_r": 1.0, "potencia_W": 0.001},
        cantidad="lambda_g_cm", esperado=3.75, unidad="cm",
        tol_rel=1e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (λg TE10 = 3.75 cm)"),
    CasoValidacion(
        id="V43", fuente="UPC Reevaluación EAFO Julio 2025 P1 (material con pérdidas, sensores CH1/CH2)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 5.35e9,
                 "epsilon_r": 1.32, "tan_delta": 1.6969696969696972,
                 "E0_incidente_V_m": 3838.0, "c": 300000000.0,
                 "conductividad_S_m": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "distancia_evaluacion_m": 0.01, "distancia_sensor_m": 0.05},
        cantidad="n_i", esperado=0.8, unidad="1",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (n_tilde=1.4-j0.8)"),
    CasoValidacion(
        id="V44", fuente="UPC Reevaluación EAFO Julio 2025 P3 (prisma triangular, Brewster interno)",
        tipo="oficial", operacion="calculadora_incidencia_oblicua_i_conductors",
        entrada={"frecuencia_hz": 2.0e9, "n1": 1.7320508075688772, "n2": 1.0,
                 "angulo_incidencia_deg": 30.0, "alpha_i_deg": 45.0, "c": 300000000.0,
                 "tipo_medio_2": "dielectrico", "potencia_incidente_W_m2": 1.0},
        cantidad="angulo_brewster_deg", esperado=30.0, unidad="deg",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial EAFO (Brewster interno 30°)"),
    CasoValidacion(
        id="V45", fuente="UPC Reevaluación EAFO Julio 2026 P1 (barco, entorno acuático 2: eps=64)",
        tipo="oficial", operacion="calculadora_medis_amb_perdues_general",
        entrada={"modo": "general_semiespacio", "frecuencia_hz": 100e6,
                 "epsilon_r": 64.0, "tan_delta": 0.07, "c": 300000000.0,
                 "conductividad_S_m": 0.0, "mu_r": 1.0, "n1": 1.0,
                 "E0_incidente_V_m": 10.0, "distancia_evaluacion_m": 0.01,
                 "distancia_sensor_m": 0.05},
        cantidad="n_i", esperado=0.28, unidad="1",
        tol_rel=2e-2, tol_abs=0.0, nota_tolerancia="oficial EAFO (ni = nr·tanδ/2 = 0.28)"),
    CasoValidacion(
        id="V46", fuente="UPC Reevaluación EAFO Julio 2026 P2 (láser 620 nm, elíptica RH AR=4)",
        tipo="oficial", operacion="calculadora_polaritzacio_i_cascada_retardadors",
        entrada={"k_vec": [0.0, 0.0, 1.0], "impedancia_intrinseca_ohm": 376.99111843077515,
                 "E_proyecciones_base": {"E1": {"re": 4.0, "im": 0.0}, "E2": {"re": 0.0, "im": -1.0}},
                 "potencia_media_W_m2": 1964.8758406406835, "escalar_por_potencia": True},
        cantidad="relacion_axial_AR", esperado=4.0, unidad="1",
        tol_rel=1e-3, tol_abs=0.0, nota_tolerancia="oficial EAFO (relación axial 4)"),
)

# Casos conocidos que el motor NO resuelve directamente desde el enunciado.
# Se cuentan aparte y nunca como resueltos (regla 11).
CASOS_NO_SOPORTADOS: tuple[dict[str, str], ...] = tuple(
    {"id": f"OpenStax {ejemplo}", "motivo": f"SIN SOPORTE: {motivo}"} for ejemplo, motivo in SIN_RESOLVER)


def _casos_openstax() -> tuple[CasoValidacion, ...]:
    return tuple(
        CasoValidacion(
            id=f"{ident}-{i}", fuente=f"OpenStax University Physics, ejemplo {ejemplo}", tipo="oficial",
            operacion=op, entrada=entrada, cantidad=cantidad, esperado=esperado, unidad=unidad,
            tol_rel=tol, tol_abs=0.0, nota_tolerancia="redondeo de la respuesta impresa")
        for ident, ejemplo, op, entrada, _relleno, respuestas, tol in EJEMPLOS
        for i, (cantidad, esperado, unidad) in enumerate(respuestas, 1))


CASOS_VALIDACION += _casos_openstax()


def _casos_upc() -> tuple[CasoValidacion, ...]:
    return tuple(
        CasoValidacion(
            id=f"{ident}-{i}", fuente=fuente, tipo="oficial", operacion=op, entrada=entrada,
            cantidad=cantidad, esperado=esperado, unidad=unidad, tol_rel=tol, tol_abs=0.0, nota_tolerancia=nota)
        for ident, fuente, op, entrada, respuestas, nota in CASOS_UPC + CASOS_MIT + CASOS_USASK + CASOS_LMU + CASOS_NTNU + CASOS_DE
        for i, (cantidad, esperado, unidad, tol) in enumerate(respuestas, 1))


CASOS_VALIDACION += _casos_upc()


def ejecutar_validacion_externa() -> dict[str, Any]:
    """Ejecuta el catálogo a través del motor y devuelve el informe trazable.

    Devuelve conteos separados (en alcance, resueltos/coinciden, difieren,
    sin valor) más el detalle por caso y los no soportados declarados.
    """
    detalle: list[dict[str, Any]] = []
    coinciden = 0
    for caso in CASOS_VALIDACION:
        fila: dict[str, Any] = {
            "id": caso.id, "fuente": caso.fuente, "tipo": caso.tipo,
            "operacion": caso.operacion, "cantidad": caso.cantidad,
            "unidad": caso.unidad, "esperado": caso.esperado,
            "tol_rel": caso.tol_rel, "tol_abs": caso.tol_abs,
            "nota_tolerancia": caso.nota_tolerancia,
            "motor": None, "dif_rel": None, "estado": "sin_valor",
        }
        try:
            res = calcular({"operacion": caso.operacion,
                            "entrada": dict(caso.entrada)})
        except Exception as exc:  # el informe registra el fallo, no lo oculta
            fila["estado"] = "error_motor"
            fila["detalle_error"] = f"{type(exc).__name__}: {exc}"
            detalle.append(fila)
            continue
        if not res.ok:
            fila["estado"] = "sin_valor"
            fila["detalle_error"] = "resultado no ok del motor"
            detalle.append(fila)
            continue
        # `cantidad` admite rutas punteadas ("rho_TE.modulo", "r_CM.1") sobre dicts y vectores
        motor = res.valores
        for parte in caso.cantidad.split("."):
            if isinstance(motor, (list, tuple)) and parte.isdigit():
                motor = motor[int(parte)] if int(parte) < len(motor) else None
            else:
                motor = motor.get(parte) if isinstance(motor, dict) else None
            if motor is None:
                break
        if caso.unidad == "sí/no" and isinstance(motor, bool):
            motor = float(motor)  # respuestas «se conserva / no se conserva»
        if not isinstance(motor, (int, float)) or isinstance(motor, bool):
            fila["estado"] = "sin_valor"
            detalle.append(fila)
            continue
        fila["motor"] = float(motor)
        escala = max(abs(caso.esperado), caso.tol_abs, 1e-300)
        fila["dif_rel"] = abs(float(motor) - caso.esperado) / escala
        if math.isclose(float(motor), caso.esperado,
                        rel_tol=caso.tol_rel, abs_tol=caso.tol_abs):
            fila["estado"] = "coincide"
            coinciden += 1
        else:
            fila["estado"] = "difiere"
        detalle.append(fila)
    return {
        "en_alcance": len(CASOS_VALIDACION),
        "coinciden": coinciden,
        "difieren": sum(1 for f in detalle if f["estado"] == "difiere"),
        "sin_valor_o_error": sum(
            1 for f in detalle if f["estado"] in ("sin_valor", "error_motor")),
        "no_soportados": len(CASOS_NO_SOPORTADOS),
        "detalle": detalle,
        "casos_no_soportados": list(CASOS_NO_SOPORTADOS),
    }