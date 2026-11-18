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
        "v_a": [0.0, 0.0, 0.0],
        "a_a": [0.0, 0.0, 0.0],
        "r_prime": [5.0, 0.0, 0.0],
        "v_rel": [0.0, 0.0, 0.0],
        "a_rel": [0.0, 0.0, 0.0],
        "omega": [0.0, 0.0, 2.0],
        "alpha": [0.0, 0.0, 0.0],
    },
    "cinematica_polar": {
        "d2r_dt2": 0.0,
        "d2phi_dt2": 0.0,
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
        "R_T": 6371000.0,
        "m": 1.0,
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
        "g": 9.81,
        "cilindro_vertical": False,
        "R": 100.0,
        "theta_grados": 20.0,
        "mu_e": 0.30,
    },
    "pendulo_vertical_huygens": {
        "g": 9.81,
        "m": 1.0,
        "R": 1.0,
        "theta0_grados": 90.0,
        "modo": "suelta_con_angulo",
    },
    "despegue_cupula_esferica": {
        "g": 9.81,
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
        "g": 9.8,
        "M_persona": 0.0,
        "L_persona": 0.0,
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
        "g": 9.8,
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
        "regimen": 'desconnectat',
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

    # Part 5: Corriente Continua y Circuitos (Tipler Cap. 25)
    "velocitat_deriva_densitat_corrent": {
        "q": 1.602176634e-19,
        "I": 1.0,
        "radi": 0.815e-3,
        "n": 8.47e28,
        "L": 1.0,
    },
    "resistencia_geometria_temperatura": {
        "geometria": 'fil_longitudinal',
        "L": 1.0,
        "area": 2.08e-6,
        "rho0": 1.7e-8,
        "alpha": 3.93e-3,
        "T": 40.0,
        "T0": 20.0,
        "I": 1.3,
    },
    "balanc_potencia_fem_bateria": {
        "fem": 6.0,
        "r_int": 1.0,
        "R_carrega": 11.0,
        "capacitat_Ah": 150.0,
    },
    "maxima_transferencia_potencia": {
        "fem": 12.0,
        "r_int": 2.0,
    },
    "associacio_resistencies_xarxes": {
        "mode": "paral_lel",
        "resistencies": [4.0, 6.0],
        "V": 12.0,
    },
    "lleis_kirchhoff_malles_nusos": {
        "E1": 12.0,
        "R1": 3.0,
        "E2": 0.0,
        "R2": 4.0,
        "E3": 5.0,
        "R3": 2.0,
    },
    "transitori_circuit_rc_carrega_descarrega": {
        "mode": "carrega",
        "R": 100.0,
        "C": 2.0e-6,
        "fem": 6.0,
        "t": 0.00046,
    },
    "adaptacio_galvanometre_amperimetre_voltimetre": {
        "Rg": 50.0,
        "Ifs": 50.0e-6,
        "tipus": "amperimetre",
        "escala_max": 0.10,
    },

    # Part 6: Campo Magnético y Fuerza de Lorentz (Tipler Cap. 26)
    "forca_lorentz_particula_i_fil": {
        "mode": "particula",
        "q": 1.602176634e-19,
        "v_vec": [0.0, 1.0e7, 0.0],
        "B_vec": [0.0, 0.04 * math.cos(math.radians(70.0)), -0.04 * math.sin(math.radians(70.0))],
    },
    "moviment_carrega_camp_magnetic": {
        "m": 1.67262192369e-27,
        "q": 1.602176634e-19,
        "B": 0.40,
        "v": 8.05e6,
        "theta_deg": 90.0,
    },
    "selector_velocitats_wien": {
        "E": 2.0e5,
        "B": 0.30,
        "q": 1.602176634e-19,
        "v_particula": 2.0e5 / 0.30,
    },
    "experiment_thomson_relacio_qm": {
        "E": 3000.0,
        "B": 1.4e-4,
        "x1": 0.04,
        "x2": 0.30,
        "q": -1.602176634e-19,
        "m": 9.1093837015e-31,
    },
    "espectrometre_masses_separacio_isotops": {
        "Delta_V": 3000.0,
        "B": 0.12,
        "q": 1.602176634e-19,
        "m1": 9.62e-26,
        "m2": 9.62e-26 * (60.0 / 58.0),
    },
    "ciclotro_energia_i_frequencia": {
        "m": 1.67262192369e-27,
        "q": 1.602176634e-19,
        "B": 0.15,
        "R": 0.50,
        "Delta_V_gap": 50000.0,
    },
    "moment_dipolar_magnetic_i_efecte_hall": {
        "mode": "dipol_espira",
        "N": 10.0,
        "I": 3.0,
        "radi": 0.02,
        "B": 0.80,
        "theta_deg": 30.0,
    },

    # Part 7: Fuentes del Campo Magnético y Ley de Ampère (Tipler Cap. 27)
    "biot_savart_carrega_i_element_corrent": {
        "mode": "element_corrent",
        "I": 2.0,
        "dl_vec": [0.0, 0.0, 0.002],
        "r_vec": [3.0, 0.0, 0.0],
    },
    "espira_circular_i_bobina_helmholtz": {
        "R": 0.05,
        "I": 4.0,
        "N": 12.0,
        "z": 0.0,
        "helmholtz": False,
    },
    "camp_fil_rectilini_i_espira_poligonal": {
        "mode": "espira_quadrada",
        "I": 1.5,
        "L": 0.50,
    },
    "forca_entre_fils_paral_lels_i_balanca_corrent": {
        "mode": "dos_fils",
        "I1": 15.0,
        "I2": 15.0,
        "distancia": 0.0015,
        "L": 0.50,
    },
    "llei_ampere_geometries_simetriques": {
        "tipo": "fil_cilindric",
        "I": 10.0,
        "R": 0.02,
        "r": 0.01,
    },
    "solenoide_camp_interior_i_extrems": {
        "N": 600.0,
        "L": 0.20,
        "R": 0.014,
        "I": 4.0,
        "z": 0.0,
    },
    "magnetisme_materia_susceptibilitat_curie": {
        "mode": "solenoide_nucli_ferro",
        "n": 1200.0,
        "I": 0.50,
        "B_total": 1.36,
    },

    # Part 8: Inducción Magnética, Faraday e Inductancia (Tipler Cap. 28)
    "llei_faraday_camp_induit_no_conservatiu": {
        "R_regio": 0.04,
        "dB_dt": 85.0,
        "r": 0.02,
        "N": 1.0,
    },
    "fem_moviment_vareta_rails_frenat": {
        "B": 0.60,
        "l": 0.15,
        "v": 8.0,
        "R": 25.0,
        "m": 0.05,
    },
    "generador_corrent_altern_i_bobina_giratoria": {
        "mode": "generador_ca",
        "N": 250.0,
        "B": 0.40,
        "area": 3.0e-4,
        "frequencia_Hz": 60.0,
    },
    "autoinduccio_geometries_canoniques": {
        "Km": 1.0,
        "tipo": "solenoide",
        "N": 100.0,
        "l": 0.10,
        "area": 5.0e-4,
    },
    "inductancia_mutua_solenoides": {
        "l": 0.25,
        "N1": 300.0,
        "r1": 0.02,
        "N2": 1000.0,
        "r2": 0.05,
    },
    "energia_densitat_magnetica_inductor": {
        "L": 2.0,
        "I": 4.0,
    },
    "transitori_circuit_rl_i_superconductivitat": {
        "mode": "transitori_rl",
        "tipus": "establiment",
        "fem": 12.0,
        "R": 15.0,
        "L": 0.005,
        "t": 0.000333,
    },

    # Part 9: Ecuaciones de Maxwell y Ondas Electromagnéticas (Tipler Cap. 30)
    "corrent_desplacament_camp_induit_condensador": {
        "R_placa": 0.03,
        "I": 2.5,
        "r": 0.02,
    },
    "equacions_maxwell_sistema_integral": {},
    "ona_electromagnetica_plana_relacions": {
        "polaritzacio": 'lineal',
        "E0": 18.0,
        "frequencia_Hz": 1.0e8,
    },
    "vector_poynting_i_intensitat": {
        "I": 100.0,
    },
    "pressio_radiacio_i_propulsio_fotonica": {
        "potencia_W": 1000.0,
        "massa_kg": 95.0,
        "distancia_m": 20.0,
        "superficie": "absorbent",
    },
    "antena_dipol_radiacio_i_espectre": {
        "mode": "deteccio_espira",
        "radi_espira_m": 0.10,
        "E_rms": 0.150,
        "frequencia_Hz": 6.0e5,
    },
    "operadors_diferencials_maxwell": {
        "c": 1.0,
        "camp": ["3*x^2", "0", "0"],
        "a": 2.0,
    },

    # Part 10: Medios Dieléctricos y Magnéticos en la Materia (M. Net Cap. 6, Exámenes UPC)
    "condensador_multicapa_dielectrics": {
        "A": 0.01,
        "d1": 0.001,
        "d2": 0.002,
        "eps_r1": 2.0,
        "eps_r2": 5.0,
        "Q": 1.0e-9,
    },
    "escorca_dielectrica_carrega_puntual": {
        "R1": 0.04,
        "R2": 0.06,
        "eps_r": 3.0,
        "Q": 50.0e-9,
    },
    "condensador_amb_placa_conductora_intermitja": {
        "L": 0.10,
        "d": 0.001,
        "t": 0.0005,
        "V0": 100.0,
        "mode": "desconnectat",
        "x": 0.10,
    },
    "conductor_bimetal_lic_coaxial_paral_lel": {
        "L": 1.0,
        "R1": 0.0001,
        "gruix": 0.00005,
        "sigma1": 1.46e7,
        "sigma2": 5.98e7,
        "Delta_V": 10.0,
        "mode": "paral_lel",
    },
    "cable_coaxial_energia_magnetica_densitat": {
        "a": 0.01,
        "b": 0.03,
        "I": 10.0,
        "L": 1.0,
        "tipus_interior": "massis",
    },
    "cable_coaxial_poynting_dissipacio": {
        "a": 0.02,
        "b": 0.04,
        "sigma": 5.0e6,
        "I": 50.0,
        "L": 1.0,
    },
    "cilindre_corrent_azimutal_faraday_poynting": {
        "R": 0.05,
        "L": 1.0,
        "a": 10.0,
        "t": 2.0,
    },

    # Part 11: Problemas Canónicos de Exámenes UPC (Parciales 2018-2025 y Finales)
    "esferes_conductores_closca_connexio_terra": {
        "R1": 0.02,
        "R2": 0.05,
        "R3": 0.06,
        "Q1": 10.0e-9,
        "Q2": 30.0e-9,
        "accio": "terra_interior",
    },
    "densitat_volum_no_uniforme_esfera_cilindre": {
        "geometria": "esfera",
        "n": 2,
        "a": 1.0,
        "R1": 0.0,
        "R2": 0.10,
        "r_eval_m": 0.05,
    },
    "distribucio_lineal_no_uniforme_arc_varetes": {
        "theta_1": 0.0,
        "theta_2": 3.141592653589793,
        "mode": "arc_sin_theta_4",
        "R": 0.05,
        "a": 1.0e-6,
    },
    "potencial_polinomic_i_flux_cub": {
        "alpha": -3.0,
        "beta": 0.0,
        "gamma": -2.0,
        "a": 0.10,
        "coeficientes": {"y3": 0.0, "z3": 0.0, "x2": 0.0, "z2": 0.0, "xy": 0.0, "yz": 0.0, "xz": 0.0,
                         "x": 0.0, "y": 0.0, "c": 0.0},
        "punto_evaluacion": [0.0, 0.0, 0.0],
    },
    "fil_indefinit_espira_rectangular_forca_i_fem": {
        "dI_dt_A_s": 0.0,
        "I1": 10.0,
        "I2": 2.0,
        "a": 0.02,
        "b": 0.04,
        "c": 0.04,
    },
    "solenoide_amb_espira_giratoria_acoblament": {
        "dI_dt_A_s": 0.0,
        "resistencia_espira_Ohm": 5.0,
        "L": 1.0,
        "N1": 1000.0,
        "N2": 100.0,
        "A": 0.0016,
        "I0": 5.0,
        "omega": 100.0,
        "alpha_deg": 0.0,
    },
    "espira_poligonal_regular_biot_savart": {
        "distancia_eje_z_m": 0.0,
        "n": 6,
        "R": 0.10,
        "I": 5.0,
    },
    "ona_electromagnetica_propagacio_arbitraria": {
        "eps_r": 1.0,
        "mu_r": 1.0,
        "B0": 1.0e-6,
        "E0": 300.0,
        "omega": 2.0 * math.pi * 1.0e7,
    },

    # 22. Electromagnetismo Aplicado, Régimen Pulsado y Fotónica (ETSETB - UPC)
    "transformacio_camps_coordenades_curvilinies": {
        "origen": "cilindric",
        "desti": "cartesia",
        "posicio": {"x": -0.03, "y": 0.05, "z": 0.04},
        "camp": {"As": 0.0, "Aphi": 3.42997e-6, "Az": 0.0},
    },
    "descomposicio_vectorial_i_projeccio": {
        "v": [5.0, -1.0, 0.0],
        "u": [4.0, 2.0, 0.0],
    },
    "ona_pulsada_parametres_i_fwhm": {
        "perfil": "gaussia",
        "T_fwhm": 80e-12,
        "f_rep": 50e6,
        "potencia_mitjana_W": 40e-3,
        "diametre_mm": 2.5,
        "n": 1.4,
    },
    "ona_plana_direccio_arbitraria_i_retards": {
        "u_p": [0.0, -1.0, 1.0],
        "u_e": [1.0, 0.0, 0.0],
        "E0": 1.5,
        "n": 1.0,
        "sensors_pos": [[0.0, 0.0, 0.0], [2.5, 0.0, 0.0], [0.0, 2.5, 0.0], [2.5, 2.5, 0.0]],
    },
    "lamina_corrent_emissio_ones_hertz": {
        "T0_s": 1e-09,
        "costat_lamina_m": 0.40,
        "resistencia_generador_Ohm": 50.0,
        "V_pic_V": 12.0,
        "T_rep_s": 16e-9,
        "z_sensor2_m": 3.0,
        "z_sensor3_m": -1.8,
        "area_sensor_m2": 4e-6,
    },
    "incidencia_normal_dielectric_reflexio_transmissio": {
        "n1": 1.0,
        "n2": 1.5,
        "E_inc_pic": 1.0,
        "z_interficie_m": 0.0,
        "z_sensor_m": -0.15,
    },
    "multiples_reflexions_slab_dielectric": {
        "n0": 1.0,
        "n1": 4.0,
        "grosor_d_m": 0.012,
        "distancia_antenas_m": 0.12,
        "E_in_V": 2.3,
    },
    "radar_pulsat_abast_atenuacio_i_ambiguitat": {
        "c_m_s": 300000000.0,
        "fwhm_en_camp": True,
        "n": 4.0,
        "alpha_Np_m": 0.16,
        "area_rx_m2": 0.056,
        "u_min_J": 1.2e-9,
        "E_pk_V_m": 9500.0,
        "T_fwhm_s": 12e-9,
        "rho_target": 1.0,
    },
    "escalfament_termic_pols_electromagnetic": {
        "calor_especific_J_kg_K": 4184.0,
        "radi_cilindre_m": 1.5e-3,
        "altura_H_m": 3e-3,
        "delta_T_K": 1.0,
        "alpha_espacial_m1": 180.0,
        "fraccio_absorbida": 0.85,
    },
    "triangulacio_radar_directe_i_reflexio_terra": {
        "H_torre_m": 67.5,
        "theta1_deg": 45.0,
        "theta2_deg": 150.0,
        "delta_T_s": 360e-9,
    },

    # Part 23: Análisis Espectral de Ondas Planas y Régimen Continuo CW (ETSETB - UPC Tema 2)
    "conversio_temporal_fasorial_i_poynting": {
        "modo": "fasor_a_temporal",
        "Ex_re": 2.0,
        "Ex_im": 1.0,
        "Ey_re": 0.0,
        "Ey_im": -2.0,
        "Ez_re": 0.0,
        "Ez_im": 0.0,
    },
    "espectre_freq_i_propagacio_medi": {
        "mu_r": 1.0,
        "c": 300000000.0,
        "frecuencia": 440.0e6,
        "epsilon_r": 9.0,
    },
    "ona_plana_1d_harmonico_medi": {
        "c": 300000000.0,
        "direccion": "+z",
        "frecuencia": 100.0e6,
        "H0": 1.0 / math.pi,
        "dir_H": [1.0, 1.0, 0.0],
        "n": 1.0,
    },
    "ona_plana_3d_complexa_transversalitat": {
        "c": 300000000.0,
        "n": 3.0,
        "k_vec": [2.0 * math.pi, math.sqrt(3.0) * math.pi, math.sqrt(2.0) * math.pi],
        "Ey_re": math.sqrt(6.0),
        "Ey_im": math.sqrt(6.0),
        "Ez_re": -3.0,
        "Ez_im": -1.0,
    },
    "inversio_parametres_ona_plana_i_potencia": {
        "c": 300000000.0,
        "frecuencia": 600.0e6,
        "potencia_media": 6.0e-3,
    },
    "ona_plana_medi_permetivitat_i_potencia_ajustada": {
        "c": 300000000.0,
        "epsilon_r": 4.0,
        "k_y": 3.0 * math.pi,
    },
    "ona_plana_triada_ortogonal_camp_i_propagacio": {
        "c": 300000000.0,
        "dir_H": [1.0, 3.0, 0.0],
        "dir_E": [3.0, -1.0, math.sqrt(6.0)],
        "H0": 0.13,
        "frecuencia": 15.0e6,
    },
    "flux_potencia_superficie_finita_apertura": {
        "c": 300000000.0,
        "kx": -2.0 * math.sqrt(2.0) * math.pi,
        "ky": 2.0 * math.sqrt(2.0) * math.pi,
        "kz": 0.0,
        "potencia_total_W": 11.7e-3,
        "area_m2": 0.5,
        "normal_superficie": [-1.0, 0.0, 0.0],
    },
    "reconstruccio_ona_restriccions_geometriches": {
        "c": 300000000.0,
        "frecuencia": 450.0e6,
        "potencia_media": 1.0,
        "angulo_y_rad": math.pi / 3.0,
    },
    "ona_plana_condicions_contorn_fase_i_polaritzacio": {
        "c": 300000000.0,
        "n": 3.0,
        "frecuencia": 300.0e6,
        "E0": 30.0 * math.pi,
        "potencia_media": 60.0 * math.pi,
    },
    "difraccio_obertura_i_criteri_ona_plana": {
        "c": 300000000.0,
        "frecuencia": 1.0e9,
        "diametro_apertura": 1.0,
        "distancia_L": 2.0,
    },
    "calculadora_ona_plana_general": {
        "c": 300000000.0,
        "frecuencia": 1.0e8,
        "epsilon_r": 1.0,
        "mu_r": 1.0,
        "k_vec": [0.0, 0.0, 2.0943951],
        "campo_E": {"Ex": 1.0, "Ey": {"re": 0.0, "im": 1.0}, "Ez": 0.0},
        "superficie_flujo": {"area_m2": 2.0, "normal": [0.0, 0.0, 1.0]},
    },
    "calculadora_polsos_electromagnetics": {
        "c": 300000000.0,
        "n": 1.0,
        "envolvente": "gaussiana",
        "T_fwhm_s": 10.0e-9,
        "energia_pulso_J": 1.0e-3,
        "f_rep_hz": 1000.0,
        "area_m2": 1e-4,
    },
    "calculadora_medis_estratificats_slabs": {
        "c": 300000000.0,
        "n0": 1.0,
        "n1": 1.5,
        "n2": 1.0,
        "grosor_d_m": 0.02,
        "E_incidente_V": 10.0,
    },
    "calculadora_emissio_superficial_corrent": {
        "c": 300000000.0,
        "n": 1.0,
        "K0_A_m": 2.5,
        "direccion_corriente": [0.0, 1.0, 0.0],
        "posiciones_sensores_z_m": [0.5, -0.5],
    },
    "calculadora_sensors_triangulacio_multicami": {
        "c": 300000000.0,
        "n": 1.0,
        "modo": "matriz_sensores",
        "direccion_onda": [0.0, 0.0, 1.0],
        "sensores_posiciones": [[0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
    },
    "calculadora_camps_curvilinis_i_vectors": {
        "modo": "descomposicio_ortogonal",
        "v": [3.0, 4.0, 0.0],
        "u": [1.0, 0.0, 0.0],
    },
    "calculadora_polaritzacio_i_cascada_retardadors": {
        "impedancia_intrinseca_ohm": 376.99111843077515,
        "k_vec": [0.0, 0.0, 1.0],
        "campo_E": {
            "Ex": {"re": 1.0, "im": 0.0},
            "Ey": {"re": 0.0, "im": -2.0},
            "Ez": {"re": 0.0, "im": 0.0},
        },
        "elementos_opticos": [
            {"tipo": "polarizador", "angulo_deg": 30.0},
            {"tipo": "retardador", "eje_rapido_deg": 45.0, "retardo": "lambda/4"},
        ],
    },
    "calculadora_electrostatica_continua_simetries": {
        "simetria": "esferica",
        "radio_exterior_m": 0.1,
        "radio_interior_m": 0.0,
        "perfil": {"n": 2.0, "rho_0": 1.0e-5},
        "r_eval_m": 0.05,
    },
    "calculadora_distribucio_lineal_general": {
        "phi_0": 0.0,
        "tipo": "arco",
        "R": 0.05,
        "a": 1.0e-6,
        "omega": 0.25,
        "theta_1": 0.0,
        "theta_2": math.pi,
    },
    "calculadora_potencial_camp_3d_poisson": {
        "coeficientes": {"x3": 0.0, "y3": 0.0, "z3": 0.0, "x2": 2.0, "y2": -3.0, "z2": 1.0,
                         "xy": 0.5, "yz": 0.0, "xz": 0.0, "x": 10.0, "y": 0.0, "z": 0.0, "c": 0.0},
        "punto_evaluacion": [1.0, 2.0, -1.0],
        "caja_gaussiana": {"x": [0.0, 1.0], "y": [0.0, 1.0], "z": [0.0, 1.0]},
    },
    "calculadora_conductors_i_capacitat_general": {
        "radios_m": [0.02, 0.05, 0.06],
        "carga_Q1_C": 10.0e-9,
        "carga_Q2_C": 30.0e-9,
        "accion_tierra": "tierra_interior",
    },
    "calculadora_magnetostatica_corrents_general": {
        "distancia_eje_z_m": 0.0,
        "tipo": "espira_poligonal_regular",
        "n_lados": 6,
        "radio_circunscrito_m": 0.05,
        "corriente_I_A": 2.0,
    },
    "calculadora_induccio_i_acoblament_general": {
        "L": 1.0,
        "tipo": "espira_giratoria_solenoide",
        "n_espiras_por_metro": 1000.0,
        "I_solenoide_A": 2.0,
        "dI_dt_A_s": 0.0,
        "area_espira_m2": 0.01,
        "N_vueltas_espira": 1,
        "velocidad_angular_rad_s": 100.0 * math.pi,
        "resistencia_espira_Ohm": 5.0,
        "tiempo_s": 0.005,
    },
    "calculadora_poynting_i_medis_general": {
        "tipo": "conductor_cilindrico_poynting",
        "radio_m": 0.001,
        "longitud_m": 1.0,
        "conductividad_S_m": 5.8e7,
        "corriente_A": 10.0,
    },
    "calculadora_cinematica_general_3d": {
        "aceleracion_m_s2": [0.0, 0.0, -9.80665],
        "tipo": "tiro_parabolico",
        "posicion_inicial_m": [0.0, 0.0, 0.0],
        "velocidad_inicial_m_s": [10.0, 0.0, 20.0],
        "tiempo_s": 2.0,
    },
    "calculadora_dinamica_newton_general": {
        "gravedad_m_s2": 9.80665,
        "masa_kg": 5.0,
        "angulo_plano_deg": 30.0,
        "coeficiente_rozamiento_estatico": 0.40,
        "coeficiente_rozamiento_cinetico": 0.25,
        "fuerza_externa_paralela_N": 0.0,
    },
    "calculadora_energia_pozo_potencial_general": {
        "coeficientes_U": {"x4": 0.0, "x3": 0.0, "x2": 20.0, "x1": 0.0, "c": 0.0},
        "masa_kg": 1.0,
        "x_eval_m": 0.5,
        "energia_mecanica_E_J": 10.0,
    },
    "calculadora_sistemes_particules_colisions_general": {
        "modo": "colision_1d",
        "m1_kg": 2.0,
        "m2_kg": 3.0,
        "v1_inicial_m_s": 5.0,
        "v2_inicial_m_s": -2.0,
        "coeficiente_restitucion_e": 0.8,
    },
    "calculadora_solido_rigido_rodadura_general": {
        "gravedad_m_s2": 9.80665,
        "geometria": "esfera_solida",
        "masa_kg": 2.0,
        "radio_m": 0.10,
        "angulo_plano_deg": 25.0,
        "coeficiente_rozamiento_estatico": 0.40,
        "coeficiente_rozamiento_cinetico": 0.30,
        "altura_descenso_m": 1.5,
    },
    "calculadora_termodinamica_processos_cicles_general": {
        "tipo_gas": 'monoatomico',
        "tipo": "ciclo_carnot",
        "temperatura_alta_TH_K": 600.0,
        "temperatura_baja_TC_K": 300.0,
        "volumen_V1_m3": 0.01,
        "volumen_V2_m3": 0.02,
        "moles_n": 1.0,
    },

    # 27. Ondas Mecánicas y Acústica
    "calculadora_ona_mecanica_corda": {
        "tension_T_N": 120.0,
        "densidad_lineal_mu_kg_m": 0.005,
        "frecuencia_hz": 80.0,
        "amplitud_A_m": 0.015,
    },
    "calculadora_acustica_i_decibels": {
        "coeficiente_adiabatico_gamma": 1.4,
        "masa_molar_kg_mol": 0.02897,
        "presion_estatica_Pa": 101325.0,
        "temperatura_K": 293.15,
        "distancia_m": 15.0,
        "potencia_acustica_W": 0.5,
    },
    "calculadora_ones_estacionaries_tubs": {
        "sistema": "tub_obert_obert",
        "longitud_L_m": 0.85,
        "velocidad_propagacion_m_s": 340.0,
        "armonico_n": 3,
    },
    "calculadora_doppler_acustic": {
        "velocidad_sonido_m_s": 343.0,
        "frecuencia_fuente_hz": 1200.0,
        "velocidad_observador_m_s": 15.0,
        "velocidad_fuente_m_s": 25.0,
        "observador_se_acerca": True,
        "fuente_se_acerca": True,
    },

    # 28. Óptica Geométrica y Trazado Matricial ABCD
    "calculadora_snell_reflexio_total": {
        "n1": 1.50,
        "n2": 1.00,
        "angulo_incidencia_deg": 30.0,
    },
    "calculadora_lents_primes_i_dioptres": {
        "tipo": "lente_delgada",
        "distancia_focal_f_m": 0.20,
        "posicion_objeto_s_m": -0.30,
        "altura_objeto_y_m": 0.05,
    },
    "calculadora_optica_matricial_abcd": {
        "elementos": [
            {"tipo": "propagacion", "d": 0.05},
            {"tipo": "lente", "f": 0.10},
            {"tipo": "propagacion", "d": 0.05},
        ],
    },

    # 29. Óptica Ondulatoria, Interferencia, Difracción y Polarización
    "calculadora_interferencia_young_films": {
        "modo": "doble_rendija",
        "longitud_onda_m": 632.8e-9,
        "distancia_pantalla_m": 1.20,
        "separacion_rendijas_d_m": 0.25e-3,
        "posicion_y_m": 0.003,
    },
    "calculadora_difraccio_fraunhofer_i_xarxes": {
        "tipo": "red_difraccion",
        "longitud_onda_m": 589e-9,
        "densidad_lineas_por_mm": 600.0,
        "orden_m": 1,
        "numero_lineas_iluminadas": 1000,
    },
    "calculadora_polaritzacio_malus_brewster": {
        "modo": "brewster",
        "n1": 1.0,
        "n2": 1.5,
    },

    # 30. Física Cuántica y Semiconductores
    "calculadora_radiacio_cos_negre_planck": {
        "temperatura_k": 5800.0,
        "emisividad": 1.0,
        "area_m2": 1.0,
        "lambda_eval_m": 500e-9,
    },
    "calculadora_efecte_fotoelectric_compton": {
        "lambda_incidente_m": 200e-9,
        "trabajo_extraccion_ev": 2.28,
        "angulo_compton_deg": 60.0,
    },
    "calculadora_schrodinger_pou_i_tunel": {
        "ancho_pozo_nm": 1.0,
        "nivel_n": 2,
        "v0_barrera_ev": 4.0,
        "e_particula_ev": 1.5,
        "ancho_barrera_nm": 0.3,
    },
    "calculadora_semiconductors_fermi_i_dopatge": {
        "temperatura_k": 300.0,
        "bandgap_ev": 1.12,
        "nd_donantes_m3": 1e22,
        "na_aceptores_m3": 0.0,
    },

    # 31. Gravitación, Mecánica Orbital y Mecánica de Fluidos
    "calculadora_gravitacio_kepler_orbites": {
        "r_periapsis_m": 6.8e6,
        "r_apoapsis_m": 7.2e6,
        "m_satelite_kg": 500.0,
    },
    "calculadora_maniobres_hohmann": {
        "r_inicial_m": 6.8e6,
        "r_final_m": 42.164e6,
    },
    "calculadora_hidrostatica_arquimedes": {
        "densidad_fluido_kg_m3": 1000.0,
        "profundidad_h_m": 10.0,
        "volumen_cuerpo_m3": 0.02,
        "densidad_cuerpo_kg_m3": 800.0,
    },
    "calculadora_hidrodinamica_bernoulli_poiseuille": {
        "densidad_fluido_kg_m3": 1000.0,
        "viscosidad_dinamica_pa_s": 1.0e-3,
        "diametro_1_m": 0.08,
        "diametro_2_m": 0.04,
        "velocidad_1_m_s": 1.5,
        "presion_1_pa": 150000.0,
    },
    "calculadora_incidencia_oblicua_i_conductors": {
        "c": 300000000.0,
        "tipo_medio_2": 'dielectrico',
        "alpha_i_deg": 45.0,
        "frecuencia_hz": 1.5e9,
        "n1": 1.0,
        "n2": 1.41421356,
        "angulo_incidencia_deg": 45.0,
        "potencia_incidente_W_m2": 4.0,
    },
    "calculadora_guia_ones_rectangular_i_slab": {
        "c": 300000000.0,
        "epsilon_r": 1.0,
        "mu_r": 1.0,
        "modo_operacion": 'TE10',
        "tipo_guia": "rectangular_metalica",
        "a_m": 0.05,
        "b_m": 0.02,
        "frecuencia_hz": 10.0e9,
        "potencia_W": 1.0e-3,
    },
    "calculadora_medis_amb_perdues_general": {
        "c": 300000000.0,
        "modo": 'general',
        "mu_r": 1.0,
        "n1": 1.0,
        "distancia_evaluacion_m": 0.01,
        "distancia_sensor_m": 0.05,
        "frecuencia_hz": 1.0e9,
        "epsilon_r": 4.0,
        "tan_delta": 0.05,
        "conductividad_S_m": 0.01,
        "E0_incidente_V_m": 10.0,
    },
    "calculadora_cinematica_mru_mrua_parabolico": {
        "x0": 0.0,
        "modo": "tiro_parabolico",
        "v0": 20.0,
        "angulo_deg": 45.0,
        "y0": 0.0,
        "g": 9.8,
        "t": 1.0,
    },
    "calculadora_moviment_circular_mcu_mcua": {
        "theta0_deg": 0.0,
        "modo": "mcua",
        "radio_m": 0.5,
        "omega0_rad_s": 2.0,
        "alpha_rad_s2": 1.5,
        "t": 3.0,
    },
    "calculadora_camp_gravitatori_newtonia": {
        "modo": "satelite_orbita",
        "altura_km": 600.0,
        "m_satelite_kg": 1000.0,
    },
    "calculadora_electromagnetisme_canonico_pau": {
        "modo": "particula_en_campos",
        "q_C": 1.602176634e-19,
        "m_kg": 9.1093837e-31,
        "delta_V_acelerador_V": 500.0,
        "B_T": 0.02,
    },
    "calculadora_vibracions_ones_harmonica_optica": {
        "modo": "optica_geometrica",
        "submodo": "lente",
        "focal_imagen_f_prime_m": 0.20,
        "s_objeto_m": -0.40,
        "y_objeto_m": 0.05,
    },
    "calculadora_fisica_relativista_especial": {
        "beta": 0.8,
        "masa_en_reposo_kg": 9.1093837e-31,
        "tiempo_propio_s": 1e-6,
        "longitud_propia_m": 100.0,
    },
    "calculadora_fisica_nuclear_i_particules": {
        "modo": "defecto_masa",
        "Z_protones": 2,
        "A_nucleones": 4,
        "masa_nucleo_u": 4.001506,
    },
}


def audita_laboratorio_fisica() -> dict[str, Any]:
    """Ejecuta todas las operaciones con sus muestras canónicas y valida integridad."""
    from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular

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
