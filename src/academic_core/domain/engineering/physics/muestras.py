# SPDX-License-Identifier: MIT
"""Muestras canónicas para la auditoría y certificación de PHYSICS_LAB."""

from __future__ import annotations

import math
from typing import Any

MUESTRAS: dict[str, dict[str, Any]] = {
    "analisis_datos_discretos_1d": {
        "t": [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        "x": [0.0, 0.02, 0.13, 0.45, 1.1, 2.1, 3.6, 5.7, 8.5, 12.0, 17.0],
    },
    "integrar_aceleracion_1d": {
        "tipo": "lineal",
        "alpha": 0.10,
        "v0": 0.0,
        "x0": 0.0,
        "t": 4.0,
    },
    "componentes_intrinsecas": {
        "v": [1.0, 3.0, 0.0],
        "a": [-1.0, 1.0, 0.0],
    },
    "movimiento_relativo_rotatorio": {
        "r_prime": [5.0, 0.0, 0.0],
        "v_rel": [0.0, 0.0, 0.0],
        "a_rel": [0.0, 0.0, 0.0],
        "omega": [0.0, 0.0, 2.0],
        "alpha": [0.0, 0.0, 0.0],
    },
    "cinematica_polar": {
        "r": 4.0,
        "phi": math.pi / 2.0,
        "dr_dt": -6.0,
        "dphi_dt": -2.0,
    },
    "leyes_newton": {
        "m": 2.0,
        "fuerzas": [[10.0, 0.0, 0.0], [-2.0, 5.0, 0.0]],
    },
    "gravedad_efectiva": {
        "h": 10000.0,
        "g0": 9.81,
    },
    "cuna_sin_rozamiento": {
        "alpha_grados": 30.0,
        "m": 2.0,
        "g": 9.81,
    },
    "friccion_viscosa_1d": {
        "m": 1.0,
        "b": 0.10,
        "v0": 10.0,
        "t": 10.0,
    },
    "impulso_y_momento_lineal": {
        "m": 2.0,
        "v_inicial": [1.0, 0.0, 0.0],
        "v_final": [5.0, 0.0, 0.0],
        "delta_t": 0.5,
    },
    "momento_cinetico_particula": {
        "m": 2.0,
        "r": [-2.2, 3.0, 0.0],
        "v": [1.2, -1.0, 0.0],
    },
    "momento_fuerza_y_fuerzas_centrales": {
        "m": 1.0,
        "r": [2.0, 0.0, 0.0],
        "v": [0.0, 3.0, 0.0],
        "F": [-5.0, 0.0, 0.0],
    },
    "rotacion_radio_variable": {
        "m": 3.0,
        "R1": 1.0,
        "R2": 0.5,
        "omega1": 3.1415926535,
    },
    "trabajo_y_potencia": {
        "modo": "trayectoria_cuadratica",
        "m": 0.50,
        "cx2": 1.0, "cx1": 3.0,
        "cy2": 2.0, "cy1": 0.0,
        "t1": 0.0, "t2": 2.0,
    },
    "trabajo_circulacion_poligonal": {
        "c": 2.0,
        "a": 1.5,
    },
    "analisis_pozo_potencial_1d": {
        "tipo": "racional_upc",
        "m": 0.020,
        "E": -0.98,
    },
    "oscilador_armonico_simple": {
        "m": 0.300,
        "v0": 0.808,
        "a0": 6.53,
    },
    "oscilador_amortiguado": {
        "m": 0.20,
        "k": 5.0,
        "b": 0.80,
    },
    "oscilador_forzado_estacionario": {
        "m": 1.0,
        "k": 169.0,
        "b": 1.0,
        "F0": 2.0,
        "omega": 13.0,
    },
    "propagacion_errores": {
        "operacion": "producto",
        "a": 10.0, "delta_a": 0.1,
        "b": 5.0, "delta_b": 0.1,
    },
    "estadistica_experimental": {
        "muestras": [0.02, 0.11, 0.32, 0.65, 1.00, 1.50, 2.10, 2.80, 3.50],
    },

    # Part 2: Sistemas de Partículas y Sólido Rígido
    "centro_de_masas_discreto": {
        "particulas": [
            {"m": 12.0, "r": [0.0, 0.0, 0.0], "v": [0.0, 0.0, 0.0]},
            {"m": 16.0, "r": [113.0, 0.0, 0.0], "v": [0.0, 0.0, 0.0]},
        ],
    },
    "centro_de_masas_continuo": {
        "geometria": "alambre_semicircular",
        "R": 1.0,
    },
    "momento_cinetico_sistema": {
        "m_particula": 1.0,
        "R": 1.0,
        "omega_z": 2.0,
        "r_CM": [0.0, 1.0, 0.0],
        "v_CM": [2.0, 0.0, 0.0],
    },
    "masa_reducida_y_dos_cuerpos": {
        "modo": "resorte_acoplado",
        "m1": 1.0,
        "m2": 2.0,
        "k": 300.0,
        "delta": 0.05,
    },
    "momento_inercia_geometrias": {
        "tipo": "esfera_maciza",
        "M": 2.0,
        "R": 0.10,
    },
    "teorema_steiner": {
        "I_CM": 1.0,
        "M": 2.0,
        "d": 0.5,
    },
    "momento_inercia_compuesto": {
        "M_anillo": 2.0,
        "M_radio": 0.5,
        "N_radios": 4,
        "R": 1.0,
    },
    "rodadura_rueda": {
        "M": 2.0,
        "R": 0.5,
        "mu": 0.30,
        "g": 9.81,
        "tipo_rueda": "anillo",
    },
    "rodadura_billar": {
        "M": 0.20,
        "R": 0.030,
        "h": 0.012,
        "F": 10.0,
        "mu": 0.20,
    },
    "rodadura_plano_inclinado": {
        "M": 1.0,
        "R": 0.20,
        "theta_grados": 20.0,
        "mu": 0.25,
        "tipo": "esfera_maciza",
    },
    "teorema_konig_energia": {
        "particulas": [
            {"m": 1.0, "v": [1.0, 2.0, 0.0]},
            {"m": 3.0, "v": [-1.0, 0.0, 0.0]},
        ],
    },
    "energia_solido_rodante": {
        "m": 1.0,
        "R": 0.10,
        "h": 1.0,
        "tipo": "esfera_maciza",
    },
    "colision_dos_cuerpos_1d": {
        "m1": 2.0,
        "m2": 1.0,
        "v1i": 1.0,
        "v2i": 0.0,
        "e": 1.0,
    },
    "colision_masa_pesada": {
        "v_xi": 10.0,
        "v_yi": 5.0,
        "V0_x": 0.0,
        "e": 1.0,
    },

    # Part 3: Termodinámica y Mecánica Estadística (UPC Temas C.1 - C.6)
    "equilibrio_termico_contacto": {
        "C_A": 350.0,
        "T_A": 27.0,
        "C_B": 50.0,
        "T_B": 83.0,
        "en_kelvin": False,
    },
    "conduccion_termica_fourier": {
        "S": 18.0,
        "delta_T": 23.0,
        "espesor": 0.30,
        "conductividad": 0.13,
    },
    "conduccion_cilindrica_transitorio": {
        "R1": 0.040,
        "R2": 0.042,
        "L": 0.150,
        "conductividad": 0.70,
        "T_inicial": 5.0,
        "T_exterior": 25.0,
    },
    "radiacion_stefan_boltzmann": {
        "T_H": 200.0,
        "T_C": 25.0,
        "r": 0.20,
        "l": 0.40,
        "emisividad": 0.90,
        "en_kelvin": False,
    },
    "ley_desplazamiento_wien": {
        "T": 309.65,
    },
    "conveccion_termica": {
        "h": 10.0,
        "S": 2.0,
        "T_H": 60.0,
        "T_0": 20.0,
    },
    "gas_ideal_estado": {
        "p": 101325.0,
        "V": 0.024,
        "T": 293.15,
    },
    "equiparticion_energia_gas": {
        "tipo": "diatomico",
        "n": 1.0,
        "T": 293.15,
    },
    "proceso_termodinamico": {
        "proceso": "isotermo",
        "n": 1.0,
        "p1": 100000.0,
        "V1": 0.024,
        "V2": 0.048,
    },
    "ciclo_carnot": {
        "T_H": 600.0,
        "T_C": 300.0,
        "n": 1.0,
        "razon_expansion": 2.0,
    },
    "variacion_entropia_gas_ideal": {
        "n": 1.0,
        "T1": 300.0,
        "V1": 0.010,
        "T2": 400.0,
        "V2": 0.020,
        "grados_libertad": 5,
    },
    "entropia_boltzmann": {
        "modo": "expansion_volumen",
        "n": 1.0,
        "V1": 0.010,
        "V2": 0.020,
    },
    "distribucion_maxwell_boltzmann_velocidades": {
        "T": 293.15,
        "M_mol": 0.032,
        "v": 478.0,
    },
    "distribucion_maxwell_boltzmann_energias": {
        "T": 300.0,
        "U0": 0.050,
        "unidades_energia": "eV",
    },

    # Problemas avanzados de exámenes y ejercicios UPC (A.1, A.2, A.3, B.1-B.3, C1-C7)
    "cruce_rio_relativo": {
        "ancho": 300.0,
        "v_rio": 2.8,
        "v_barca": 5.6,
        "en_kmh": True,
    },
    "curva_peraltada_rozamiento": {
        "R": 100.0,
        "theta_grados": 20.0,
        "mu_e": 0.30,
    },
    "pendulo_vertical_huygens": {
        "m": 1.0,
        "R": 1.0,
        "theta0_grados": 90.0,
        "modo": "suelta_con_angulo",
    },
    "despegue_cupula_esferica": {
        "m": 80.0,
        "R": 100.0,
    },
    "centro_masas_barra_no_uniforme": {
        "L": 1.0,
        "M": 3.0,
    },
    "frenado_zapata_cilindro": {
        "M": 200.0,
        "R": 1.0,
        "rpm": 300.0,
        "mu": 0.20,
        "F": 1000.0,
    },
    "choque_con_muelle_1d": {
        "m1": 2.0,
        "m2": 5.0,
        "v1i": 10.0,
        "v2i": 3.0,
        "k": 1120.0,
    },
    "ciclo_otto": {
        "Va": 5.0e-4,
        "Pa": 100000.0,
        "Ta": 293.15,
        "r": 8.0,
        "Tc": 1023.15,
    },
    "oscilaciones_piston_gas": {
        "h": 3.0,
        "A": 2.0e-4,
        "m": 10.0,
        "gamma": 1.40,
    },
    "atmosfera_barometrica_distribucion": {
        "z": 10000.0,
        "rho_0": 1.30,
        "T": 27.0,
        "en_kelvin": False,
    },
    "niveles_poblacion_boltzmann": {
        "delta_E_eV": 0.50,
        "T": 350.0,
        "N1": 1.0e10,
    },
    "escalera_apoyada_estatica": {
        "L": 3.0,
        "M": 20.0,
        "alpha_grados": 60.0,
        "mu": 0.30,
    },
    "potencial_lennard_jones": {
        "U0": 1.0,
        "x0": 1.0,
        "m": 2.0,
        "x": 1.4,
        "v": -2.0,
    },
    "talud_cilindrico_despegue": {
        "r": 2.5,
        "m": 2.0,
        "v0": 0.0,
    },
    "atwood_con_inercia_polea": {
        "m1": 1.0,
        "m2": 2.0,
        "M_polea": 4.0,
        "R": 0.10,
        "h": 0.70,
    },
    "cilindro_deslizamiento_a_rodadura": {
        "v0": 10.0,
        "mu": 0.30,
        "R": 0.20,
        "M": 2.0,
        "tipo": "cilindro_macizo",
    },

    # 13. Electrostática y Potencial Eléctrico (UPC / Tipler Cap. 23)
    "canvi_base_cilindriques_esferiques": {
        "sistema_origen": "cartesiana",
        "sistema_destino": "esferica",
        "vector": [1.0, 2.0, 3.0],
        "posicion": [1.0, 1.0, 1.0],
    },
    "dipol_electric_eixos": {
        "Q": 1.0e-9,
        "a": 0.05,
        "punto": [0.0, 0.0, 0.50],
    },
    "potencial_sistema_carregues_puntuals": {
        "cargas": [
            {"q": 5.0e-9, "pos": [0.0, 0.0, 0.0]},
            {"q": 5.0e-9, "pos": [0.08, 0.0, 0.0]},
        ],
        "punto": [0.04, 0.0, 0.0],
    },
    "energia_electrostica_sistema_puntual": {
        "cargas": [
            {"q": 2.0e-6, "pos": [0.0, 0.0, 0.0]},
            {"q": 2.0e-6, "pos": [4.0, 0.0, 0.0]},
            {"q": 2.0e-6, "pos": [4.0, 4.0, 0.0]},
            {"q": 2.0e-6, "pos": [0.0, 4.0, 0.0]},
        ],
    },
    "potencial_distribucions_continues_canoniques": {
        "geometria": "anell",
        "radio": 0.04,
        "Q": 8.0e-9,
        "distancia": 0.03,
    },
    "equilibri_conductors_esferics_connectats": {
        "R1": 0.06,
        "R2": 0.02,
        "Q_total": 8.0e-8,
    },
    "ruptura_dielectrica_van_der_graaff": {
        "R": 0.30,
        "E_max": 3.0e6,
    },

    # 14. Capacidad, Condensadores y Dieléctricos (UPC / Tipler Cap. 24)
    "capacitat_geometries_fonamentals": {
        "tipo": "plaques_paraleles",
        "area": 0.01,
        "d": 0.001,
    },
    "energia_densitat_i_forca_condensador": {
        "area": 0.0196,
        "d0": 0.002,
        "v0": 12.0,
        "d_final": 0.0035,
    },
    "associacio_condensadors_circuits": {
        "conexion": "paral-lel",
        "capacidades_uF": [6.0, 12.0],
        "V_total": 12.0,
    },
    "reconnexio_condensadors_dissipacio": {
        "C1_uF": 6.0,
        "C2_uF": 12.0,
        "Q1_uC": 48.0,
        "Q2_uC": 48.0,
        "polaridad_invertida": False,
    },
    "condensador_amb_dielectric_polaritzacio": {
        "regimen": "bateria_desconnectada",
        "C0_pF": 88.5,
        "V0": 12.0,
        "area_m2": 0.01,
        "d_m": 0.001,
        "kappa": 2.0,
    },
    "indicador_capacitiu_combustible": {
        "kappa": 2.0,
        "C_medida_pF": 60.0,
        "C_mitad_pF": 75.0,
    },
}


def audita_laboratorio_fisica() -> dict[str, Any]:
    """Ejecuta todas las operaciones con sus muestras canónicas y valida integridad."""
    from academic_core.domain.engineering.physics.calculadoras import OPERACIONES, calcular

    total = len(OPERACIONES)
    comprobadas = 0
    fallos = []

    for op, muestra in MUESTRAS.items():
        if op not in OPERACIONES:
            fallos.append(f"{op}: no está registrada en OPERACIONES")
            continue
        try:
            res = calcular({"operacion": op, "entrada": muestra})
            if not res.ok:
                fallos.append(f"{op}: veredicto no verificado ({res.sello.as_text()})")
            else:
                comprobadas += 1
        except Exception as exc:
            fallos.append(f"{op}: excepción inesperada {exc}")

    sin_muestra = [op for op in OPERACIONES if op not in MUESTRAS]

    return {
        "total_operaciones": total,
        "comprobadas": comprobadas,
        "sin_muestra": sin_muestra,
        "fallos": fallos,
        "certifica": comprobadas == total and not fallos,
    }
