# SPDX-License-Identifier: MIT
"""Los otros casos que resuelve cada operación, con datos realistas para probarlos.

``MUESTRAS`` trae un ejemplo por operación; muchas resuelven varios casos distintos (caída libre, tiro vertical, MRU…) que se
eligen con una palabra en un dato, el *selector* («» si lo marcan los datos que se dan). Aquí está cada caso con su nombre y sus datos.

``None`` como datos: los mismos de la muestra. Un diccionario: los datos de ese caso, sin los de la muestra.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.physics.datos_vidrios import VIDRIOS
from academic_core.domain.circuits.physics.despeje_de_formulas import ejemplo
from academic_core.domain.circuits.physics.formulas_por_tema import temas
from academic_core.domain.circuits.physics.materiales import CATALOGO_MATERIALES
from academic_core.domain.circuits.physics.muestras import MUESTRAS

Datos = dict[str, Any]
_R1, _R2 = {"L": 0.5}, {"R1": 0.03, "R2": 0.05}
_BOLAS = {"esfera_maciza": ("Esfera maciza", None), "cilindro_macizo": ("Cilindro macizo", None)}

#: operación → (selector, {valor: (nombre del caso, datos)}). El primero es el de la muestra.
VARIANTES: dict[str, tuple[str, dict[str, tuple[str, Datos | None]]]] = {
    # Sin selector: el caso lo marcan los datos que se conocen.
    "gas_ideal_estado": ("", {
        "moles": ("Hallar la cantidad de gas", None),
        "presion": ("Hallar la presión", {"n": 1.0, "V": 0.024, "T": 293.15}),
        "volumen": ("Hallar el volumen", {"n": 1.0, "p": 101325.0, "T": 293.15}),
        "temperatura": ("Hallar la temperatura", {"n": 1.0, "p": 101325.0, "V": 0.024}),
    }),
    "oscilador_armonico_simple": ("", {
        "maximos": ("Conocidas la velocidad y la aceleración máximas", None),
        "muelle": ("Conocidos el muelle y la amplitud", {"m": 0.5, "k": 200.0, "A": 0.1}),
        "pulsacion": ("Conocidas la pulsación y la amplitud", {"m": 0.5, "omega0": 20.0, "A": 0.1}),
    }),
    "ley_desplazamiento_wien": ("", {
        "temperatura": ("Conocida la temperatura", None),
        "longitud_onda": ("Conocida la longitud de onda del máximo", {"lambda_max": 5.02e-7}),
    }),
    "equilibrio_termico_contacto": ("", {
        "capacidades": ("Conocidas las capacidades caloríficas", None),
        "masas": ("Conocidas las masas y los calores específicos", {"masa_A_kg": 0.2, "calor_especifico_A_J_kgK": 4186.0, "T_A": 80.0, "masa_B_kg": 0.3, "calor_especifico_B_J_kgK": 4186.0, "T_B": 20.0, "en_kelvin": False}),
    }),
    "calculadora_snell_reflexio_total": ("", {
        "superficie": ("Cambio de medio", None),
        "prisma": ("Prisma", {"n1": 1.0, "n2": 1.5, "angulo_incidencia_deg": 45.0, "angulo_vertice_prisma_deg": 60.0}),
    }),
    "integrar_aceleracion_1d": ("tipo", {
        "lineal": ("Aceleración que crece con el tiempo", None),
        "constante": ("Aceleración constante", {"alpha": 2.0, "v0": 5.0, "x0": 0.0, "t": 4.0}),
    }),
    "calculadora_cinematica_mru_mrua_parabolico": ("modo", {
        "tiro_parabolico": ("Tiro parabólico", None),
        "mru": ("Velocidad constante (MRU)", {"x0": 0.0, "v": 20.0, "t": 12.0}),
        "mrua": ("Aceleración constante (MRUA)", {"x0": 0.0, "v0": 5.0, "a": 2.0, "t": 6.0}),
        "caida_libre": ("Caída libre", {"y0": 45.0, "v0": 0.0, "g": 9.8, "t": 1.0}),
        "tiro_vertical": ("Tiro vertical", {"v0": 20.0, "y0": 1.5, "g": 9.8, "t": 1.0}),
    }),
    "despeje_de_formulas": ("tema", {"mrua": (temas()["mrua"].titulo, None), **{k: (t.titulo, ejemplo(k)) for k, t in temas().items() if k != "mrua"}}),
    "calculadora_moviment_circular_mcu_mcua": ("modo", {
        "mcua": ("Con aceleración angular (MCUA)", None),
        "mcu": ("Velocidad angular constante (MCU)", {"theta0_deg": 0.0, "radio_m": 0.5, "omega_rad_s": 4.0, "t": 3.0}),
    }),
    "calculadora_cinematica_general_3d": ("tipo", {
        "tiro_parabolico": ("Aceleración constante", None),
        "aceleracion_potencial": ("Aceleración α·tⁿ", {"alpha": [0.5, 0.0, 0.2], "exponente_n": 1.0, "posicion_inicial_m": [0.0, 0.0, 0.0],
                                                        "velocidad_inicial_m_s": [1.0, 0.0, 0.0], "tiempo_s": 2.0}),
        "armonica": ("Círculo o hélice", {"amplitud_m": 0.2, "omega_rad_s": 6.0,
                                                "posicion_inicial_m": [0.0, 0.0, 0.0], "velocidad_inicial_m_s": [0.0, 0.0, 0.5], "tiempo_s": 0.4}),
    }),
    "trabajo_y_potencia": ("modo", {
        "trayectoria_cuadratica": ("Desde la posición x(t), y(t)", None),
        "fuerza_constante": ("Fuerza constante", {"F": [10.0, 5.0, 0.0], "r_inicial": [0.0, 0.0, 0.0], "r_final": [4.0, 0.0, 0.0]}),
    }),
    "propagacion_errores": ("operacion", {
        "producto": ("Producto a·b", None), "cociente": ("Cociente a/b", None), "suma": ("Suma a + b", None), "resta": ("Resta a − b", None),
        "potencia": ("Potencia aⁿ", {"a": 10.0, "delta_a": 0.1, "n": 2.0}),
    }),
    "centro_de_masas_continuo": ("geometria", {
        "alambre_semicircular": ("Alambre semicircular", None), "placa_semicircular": ("Placa semicircular", None),
    }),
    "masa_reducida_y_dos_cuerpos": ("modo", {
        "resorte_acoplado": ("Unidos por un muelle", None),
        "gravitatorio": ("Atraídos por la gravedad", {"M1": 5.9722e24, "m2": 7.342e22, "R": 3.844e8}),
    }),
    "momento_inercia_geometrias": ("tipo", {
        "esfera_maciza": ("Esfera maciza", None), "esfera_hueca": ("Esfera hueca", None),
        "cilindro_macizo_eje": ("Cilindro macizo, por su eje", None), "disco_eje": ("Disco, por su eje", None), "disco_diametro": ("Disco, por un diámetro", None),
        "cilindro_macizo_transversal": ("Cilindro macizo, de lado", {"M": 2.0, "R": 0.1, "L": 0.5}),
        "corteza_cilindrica": ("Corteza cilíndrica o aro", None),
        "cilindro_hueco": ("Cilindro hueco", {"M": 2.0, "R1": 0.08, "R2": 0.1}),
        "barra_centro": ("Barra, por el centro", {"M": 2.0, "L": 0.5}), "barra_extremo": ("Barra, por un extremo", {"M": 2.0, "L": 0.5}),
        "lamina_delgada": ("Lámina rectangular", {"M": 2.0, "a": 0.3, "b": 0.2}), "cono_eje": ("Cono, por su eje", None),
    }),
    "rodadura_rueda": ("tipo_rueda", {"anillo": ("Anillo", None), "cilindro_macizo": ("Cilindro macizo", None)}),
    "rodadura_plano_inclinado": ("tipo", {**_BOLAS, "aro_o_corteza": ("Aro o corteza", None), "esfera_hueca": ("Esfera hueca", None)}),
    "energia_solido_rodante": ("tipo", {**_BOLAS, "anillo": ("Anillo", None), "esfera_hueca": ("Esfera hueca", None)}),
    "cilindro_deslizamiento_a_rodadura": ("tipo", {
        "cilindro_macizo": ("Cilindro macizo", None), "esfera_maciza": ("Esfera maciza", None), "esfera_hueca": ("Esfera hueca", None), "anillo": ("Anillo", None),
    }),
    "calculadora_solido_rigido_rodadura_general": ("geometria", {
        "esfera_solida": ("Esfera maciza", None), "esfera_hueca": ("Esfera hueca", None), "cilindro_solido": ("Cilindro macizo", None),
        "aro": ("Aro o cilindro hueco", None),
        "otro": ("Otro cuerpo, con su factor I/(M·R²)", {**{k: v for k, v in MUESTRAS["calculadora_solido_rigido_rodadura_general"].items() if k != "geometria"},
                                                         "factor_inercia_beta": 0.8}),
    }),
    "equiparticion_energia_gas": ("tipo", {
        "diatomico": ("Diatómico", None), "monoatomico": ("Monoatómico", None), "poliatomico": ("Poliatómico", None),
    }),
    "proceso_termodinamico": ("proceso", {
        "isotermo": ("Isotermo", None), "isobaro": ("Isobaro", None),
        "isocoro": ("Isocoro", {"grados_libertad": 5, "n": 1.0, "p1": 1.0e5, "V1": 0.024, "p2": 2.0e5}),
        "adiabatico": ("Adiabático", None),
        "politropico": ("Politrópico", {"grados_libertad": 5, "n": 1.0, "p1": 1.0e5, "V1": 0.024, "V2": 0.048, "indice_politropico": 1.2}),
    }),
    "entropia_boltzmann": ("modo", {
        "expansion_volumen": ("Expansión de un gas", None), "microestados": ("Número de microestados", {"Omega": 1.0e20}),
        "particion_dos_estados": ("Partículas en dos estados", {"N": 100, "n1": 50}),
    }),
    "distribucion_maxwell_boltzmann_energias": ("unidades_energia", {
        "eV": ("Barrera en eV", None), "J": ("Barrera en julios", {"T": 300.0, "U0": 8.0e-21}),
    }),
    "calculadora_termodinamica_processos_cicles_general": ("tipo", {
        "ciclo_carnot": ("Ciclo de Carnot", None),
        "proceso_politropico": ("Proceso politrópico", {"tipo_gas": "diatomico", "presion_P1_Pa": 1.0e5, "volumen_V1_m3": 0.024, "volumen_V2_m3": 0.012,
                                                        "exponente_politropico_m": 1.3, "moles_n": 1.0}),
    }),
    "ciclos_termicos_avanzados": ("modo", {
        "diesel": ("Ciclo Diesel", None),
        "brayton": ("Ciclo Brayton (turbina de gas)", {"T1_K": 300.0, "relacion_presiones": 10.0, "T3_K": 1400.0, "gamma": 1.4, "cp_J_kgK": 1005.0}),
        "stirling": ("Ciclo Stirling", {"T_caliente_K": 900.0, "T_fria_K": 300.0, "Q_caliente_J": 1000.0}),
        "rankine": ("Ciclo Rankine, con entalpías", {"h1_turbina_entrada_J_kg": 3.23e6, "h2_turbina_salida_J_kg": 2.05e6,
                                                     "h3_bomba_entrada_J_kg": 1.74e5, "h4_bomba_salida_J_kg": 1.78e5}),
    }),
    "intercambiador_calor_ntu": ("tipo_flujo", {"contracorriente": ("A contracorriente", None), "paralelo": ("En paralelo", None)}),
    "aleta_e_intercambiador_cruzado": ("modo", {
        "aleta": ("Aleta de refrigeración", None),
        "ntu_cruzado": ("Intercambiador de flujo cruzado", {"m_caliente_kg_s": 1.0, "cp_caliente_J_kgK": 4180.0, "m_frio_kg_s": 1.5, "cp_frio_J_kgK": 4180.0,
                                                            "UA_WK": 5000.0, "T_caliente_in_K": 350.0, "T_frio_in_K": 300.0}),
    }),
    "pendulo_vertical_huygens": ("modo", {
        "suelta_con_angulo": ("Se suelta desde un ángulo", None), "vuelta_completa": ("Que dé la vuelta entera", {"g": 9.81, "m": 1.0, "R": 1.0}),
    }),
    "precesion_y_rotacion_libre": ("modo", {
        "libre": ("Sólido libre", None),
        "peon": ("Peonza o giróscopo", {"masa_kg": 0.5, "distancia_cm_m": 0.04, "I3_kg_m2": 4.0e-4, "omega_spin_rad_s": 200.0, "g_m_s2": 9.81}),
    }),
    "calculadora_sistemes_particules_colisions_general": ("modo", {
        "colision_1d": ("Choque de dos cuerpos", None),
        "sistema_particulas": ("Varias partículas", {"particulas": [{"m": 2.0, "r": [0.0, 0.0, 0.0], "v": [1.0, 0.0, 0.0]},
                                                                    {"m": 3.0, "r": [1.0, 2.0, 0.0], "v": [0.0, -1.0, 0.0]}]}),
    }),
    "elasticidad_deformacion": ("modo", {
        "traccion": ("Barra que se estira", None),
        "torsion": ("Eje a torsión", {"torque_N_m": 500.0, "L_m": 2.0, "G_Pa": 8.0e10, "radio_m": 0.02}),
        "voladizo": ("Viga en voladizo", {"F_N": 1000.0, "L_m": 2.0, "E_Pa": 2.0e11, "I_m4": 1.0e-6, "c_m": 0.05}),
    }),
    "tension_superficial_presion": ("modo", {
        "gota": ("Gota", None), "burbuja_jabon": ("Pompa de jabón", None), "chorro_cilindrico": ("Chorro", None),
    }),
    "perdida_carga_darcy": ("modo", {
        "laminar": ("Flujo laminar", None),
        "turbulento": ("Flujo turbulento, con su factor de fricción", {"diametro_m": 0.1, "longitud_m": 50.0, "velocidad_m_s": 2.0, "densidad_kg_m3": 1000.0,
                                                                       "viscosidad_dinamica_pa_s": 0.001, "g_m_s2": 9.81, "factor_friccion": 0.018}),
    }),
    "navier_stokes_canal_2d": ("modo", {
        "couette": ("Pared que se mueve (Couette)", None),
        "poiseuille": ("Diferencia de presión (Poiseuille)", {**{k: v for k, v in MUESTRAS["navier_stokes_canal_2d"].items() if k not in ("modo", "velocidad_pared_superior_m_s")},
                                                               "gradiente_presion_Pa_m": 1000.0}),
    }),
    "calculadora_camp_gravitatori_newtonia": ("modo", {
        "satelite_orbita": ("Satélite a una altura", None),
        "geoestacionario": ("Órbita geoestacionaria", {"G": 6.6743e-11, "M_central_kg": 5.9722e24, "R_cuerpo_m": 6.371e6, "periodo_sideral_s": 86164.0, "m_satelite_kg": 1000.0}),
        "superposicion_masas": ("Campo de varias masas", {"G": 6.6743e-11, "masas": [{"m_kg": 5.0, "pos": [0.0, 0.0, 0.0]}, {"m_kg": 8.0, "pos": [3.0, 0.0, 0.0]}],
                                                          "punto_eval": [0.0, 4.0, 0.0]}),
    }),
    "singularidades_campos_electrostaticos": ("tipo", {
        "punto": ("Carga puntual", None), "esfera": ("Esfera cargada", {"carga_total_C": 1.0e-6, "radio_esfera_m": 0.1, "radio_campo_m": 0.05}),
    }),
    "potencial_distribucions_continues_canoniques": ("geometria", {
        "anell": ("Anillo", None), "disc": ("Disco", None), "escorca_esferica": ("Corteza esférica", None), "esfera_uniforme": ("Esfera uniforme", None),
        "pla_infinit": ("Plano infinito", {"sigma": 1.0e-8, "V0": 0.0, "distancia": 0.03}),
        "linia_infinita": ("Hilo infinito", {"lambda": 1.0e-9, "R_ref": 1.0, "distancia": 0.03}),
    }),
    "calculadora_electrostatica_continua_simetries": ("simetria", {
        "esferica": ("Esfera", None),
        "cilindrica": ("Cilindro", {"radio_exterior_m": 0.1, "radio_interior_m": 0.0, "perfil": {"n": 2.0, "rho_0": 1.0e-5}, "r_eval_m": 0.05, "longitud_L_m": 1.0}),
        "plana": ("Placa", {"radio_exterior_m": 0.1, "radio_interior_m": 0.0, "perfil": {"n": 2.0, "rho_0": 1.0e-5}, "r_eval_m": 0.05, "area_m2": 0.01}),
    }),
    "calculadora_distribucio_lineal_general": ("tipo", {
        "arco": ("Arco", None),
        "anell_eix": ("Anillo, en su eje", {"R": 0.05, "Q": 1.0e-9, "x": 0.04}),
        "varetes_u": ("Varillas en U", {"l": 0.1, "Q": 1.0e-9, "carga_prueba_q": 1.0e-9}),
    }),
    "calculadora_electromagnetisme_canonico_pau": ("modo", {
        "particula_en_campos": ("Partícula acelerada en un campo B", None),
        "electrostatica": ("Campo de cargas puntuales", {"Ke": 8.9875517923e9, "cargas": [{"q": 2.0e-9, "pos": [0.0, 0.0, 0.0]}, {"q": -3.0e-9, "pos": [0.3, 0.0, 0.0]}],
                                                          "punto_eval": [0.15, 0.2, 0.0]}),
        "hilos_corrientes": ("Dos hilos con corriente", {"I1_A": 5.0, "I2_A": 8.0, "distancia_d_m": 0.1, "mismo_sentido": True}),
    }),
    "calculadora_conductors_i_capacitat_general": ("accion_tierra", {
        "tierra_interior": ("Esfera interior a tierra", None), "tierra_exterior": ("Corteza a tierra", None), "aislados": ("Aisladas", None),
    }),
    "esferes_conductores_closca_connexio_terra": ("accio", {
        "terra_interior": ("Esfera interior a tierra", None), "terra_exterior": ("Corteza a tierra", None), "aislados": ("Aisladas", None),
    }),
    "capacitat_geometries_fonamentals": ("tipo", {
        "plaques_paraleles": ("Placas paralelas", None), "cilindric": ("Cilíndrico", {**_R1, **_R2}), "esferic": ("Esférico", dict(_R2)),
        "esfera_aillada": ("Esfera aislada", {"R": 6.371e6}),
    }),
    "energia_densitat_i_forca_condensador": ("regimen", {
        "desconnectat": ("Desconectado: carga constante", None), "connectat": ("Conectado: tensión constante", None),
    }),
    "condensador_amb_dielectric_polaritzacio": ("regimen", {
        "bateria_desconnectada": ("Batería desconectada", None), "bateria_connectada": ("Batería conectada", None),
    }),
    "condensador_amb_placa_conductora_intermitja": ("mode", {
        "desconnectat": ("Batería desconectada", None), "connectat": ("Batería conectada", None),
    }),
    "associacio_condensadors_circuits": ("conexion", {"paral-lel": ("En paralelo", None), "serie": ("En serie", None)}),
    "resistencia_geometria_temperatura": ("geometria", {
        "fil_longitudinal": ("Cable", None),
        "cilindrica_radial": ("Entre dos cilindros", {"rho0": 1.0e10, "alpha": 0.0, "T": 20.0, "T0": 20.0, "I": 1.0e-6, "R1": 0.001, "R2": 0.004, "h": 10.0}),
        "esferica_radial": ("Entre dos esferas", {"rho0": 1.0e10, "alpha": 0.0, "T": 20.0, "T0": 20.0, "I": 1.0e-6, "R1": 0.02, "R2": 0.05}),
    }),
    "associacio_resistencies_xarxes": ("mode", {
        "paral_lel": ("En paralelo", None), "serie": ("En serie", None),
        "divisor_tensio": ("Divisor de tensión", {"Vin": 12.0, "R1": 1000.0, "R2": 2000.0}),
        "escala_infinita": ("Escalera infinita", {"R1": 100.0, "R2": 200.0}),
    }),
    "transitori_circuit_rc_carrega_descarrega": ("mode", {
        "carrega": ("Carga", None), "descarrega": ("Descarga", {"R": 100.0, "C": 2.0e-6, "V0": 6.0, "t": 0.0002}),
    }),
    "adaptacio_galvanometre_amperimetre_voltimetre": ("tipus", {
        "amperimetre": ("Amperímetro", None), "voltimetre": ("Voltímetro", {"Rg": 50.0, "Ifs": 5.0e-5, "escala_max": 10.0}),
    }),
    "conductor_bimetal_lic_coaxial_paral_lel": ("mode", {
        "paral_lel": ("Capas en paralelo", None), "serie": ("Tramos en serie", {"l": 0.4, "R1": 1.0e-4, "R2": 2.0e-4, "sigma": 5.0e6, "I": 1.0}),
    }),
    "forca_lorentz_particula_i_fil": ("mode", {
        "particula": ("Partícula", None), "fil": ("Hilo con corriente", {"I": 5.0, "L": 0.2, "B": 0.5, "theta_deg": 90.0}),
        "particula_con_masa": ("Partícula con su masa: fuerza, giro y aceleración", {"q": 1.602176634e-19, "m_kg": 1.67262192369e-27, "v_vec": [2.0e5, 0.0, 0.0], "B_vec": [0.0, 0.0, 0.1], "E_vec": [0.0, 0.0, 0.0]}),
    }),
    "moment_dipolar_magnetic_i_efecte_hall": ("mode", {
        "dipol_espira": ("Par sobre una espira", None),
        "efecte_hall": ("Efecto Hall", {"I": 20.0, "B": 2.0, "gruix_t": 0.001, "amplada_w": 0.02, "q": 1.602176634e-19, "n": 8.47e28}),
    }),
    "biot_savart_carrega_i_element_corrent": ("mode", {
        "element_corrent": ("Elemento de corriente", None),
        "carrega_mobil": ("Carga en movimiento", {"q": 1.602176634e-19, "v_vec": [0.0, 1.0e6, 0.0], "r_vec": [0.01, 0.0, 0.0]}),
    }),
    "camp_fil_rectilini_i_espira_poligonal": ("mode", {
        "espira_quadrada": ("Espira cuadrada", None), "fil_infinit": ("Hilo infinito", {"I": 1.5, "R": 0.05}),
        "segment": ("Tramo de hilo", {"I": 1.5, "R": 0.05, "theta1_deg": -45.0, "theta2_deg": 45.0}),
        "poligon_regular": ("Polígono regular", {"I": 1.5, "N": 6, "R": 0.05}),
    }),
    "forca_entre_fils_paral_lels_i_balanca_corrent": ("mode", {
        "dos_fils": ("Dos hilos", None), "balanca_corrent": ("Balanza de corriente", {"I": 10.0, "L": 0.5, "distancia": 0.002, "g": 9.81}),
    }),
    "llei_ampere_geometries_simetriques": ("tipo", {
        "fil_cilindric": ("Hilo grueso", None), "toroide": ("Toroide", {"N": 500.0, "I": 2.0, "a": 0.1, "b": 0.14, "r": 0.12}),
        "lamina_plana": ("Lámina de corriente", {"js": 100.0}),
    }),
    "calculadora_magnetostatica_corrents_general": ("tipo", {
        "espira_poligonal_regular": ("Espira poligonal", None),
        "hilo_espira_rectangular": ("Hilo y espira rectangular", {"I1": 10.0, "I2": 2.0, "dI_dt_A_s": 0.0, "a": 0.02, "b": 0.04, "c": 0.04}),
    }),
    "magnetisme_materia_susceptibilitat_curie": ("mode", {
        "solenoide_nucli_ferro": ("Solenoide con núcleo de hierro", None),
        "curie_paramagnetisme": ("Paramagnetismo (Curie)", {"T": 300.0, "B_app": 1.0, "mu_atom": 9.274e-24, "n_atom": 6.0e28}),
        "superconductor_meissner": ("Superconductor (Meissner)", {}),
    }),
    "calculadora_induccio_i_acoblament_general": ("tipo", {
        "espira_giratoria_solenoide": ("Espira que gira en un solenoide", None),
        "transitorio_rl": ("Transitorio RL", {"fem_V": 12.0, "resistencia_Ohm": 15.0, "autoinductancia_H": 0.005, "I_inicial_A": 0.0, "tiempo_s": 3.33e-4}),
    }),
    "generador_corrent_altern_i_bobina_giratoria": ("mode", {
        "generador_ca": ("Generador", None),
        "bobina_giratoria": ("Bobina que se gira: carga que pasa", {"N": 250.0, "B": 0.4, "area": 0.0003, "R_circuit": 100.0, "angle_deg": 180.0}),
    }),
    "autoinduccio_geometries_canoniques": ("tipo", {
        "solenoide": ("Solenoide", None), "toroide_rectangular": ("Toroide rectangular", {"N": 500.0, "a": 0.1, "b": 0.14, "H": 0.02}),
        "cable_coaxial": ("Cable coaxial", {"r1": 0.001, "r2": 0.004}),
    }),
    "transitori_circuit_rl_i_superconductivitat": ("mode", {
        "transitori_rl": ("Conexión de un circuito RL", None), "fluxo_superconductor": ("Flujo cuantizado en un anillo superconductor", {"n": 1}),
    }),
    "pressio_radiacio_i_propulsio_fotonica": ("superficie", {"absorbent": ("Superficie absorbente", None), "reflectant": ("Superficie reflectante", None)}),
    "antena_dipol_radiacio_i_espectre": ("mode", {
        "deteccio_espira": ("Espira que recibe", None),
        "patro_angular_dipol": ("Dipolo que emite", {"theta_deg": 60.0, "distancia_m": 20.0, "I_max_1m": 1.0}),
    }),
    "cable_coaxial_energia_magnetica_densitat": ("tipus_interior", {"massis": ("Interior macizo", None), "buit": ("Interior hueco", None)}),
    "ona_pulsada_parametres_i_fwhm": ("perfil", {"gaussia": ("Pulso gaussiano", None), "sech2": ("Pulso sech²", None)}),
    "calculadora_polsos_electromagnetics": ("envolvente", {
        "gaussiana": ("Gaussiana", None), "sech": ("Secante hiperbólica", None), "sech2": ("sech²", None), "rectangular": ("Rectangular", None),
    }),
    "conversio_temporal_fasorial_i_poynting": ("modo", {
        "fasor_a_temporal": ("Del fasor al tiempo", None),
        "temporal_a_fasor": ("Del tiempo al fasor", {"terminos": [{"amplitud": 2.0, "fase": 0.5, "es_seno": False},
                                                                  {"amplitud": 1.0, "fase": 0.0, "es_seno": True}]}),
    }),
    "calculadora_poynting_i_medis_general": ("tipo", {
        "conductor_cilindrico_poynting": ("Hilo con corriente", None),
        "conductor_bimetal_lic": ("Hilo de dos metales", {"R1_m": 1.0e-4, "R2_m": 1.5e-4, "sigma1_S_m": 1.46e7, "sigma2_S_m": 5.98e7, "corriente_total_A": 1.0, "longitud_m": 1.0}),
        "onda_electromagnetica_plana": ("Onda plana", {"B0": 1.0e-6, "omega": 6.28e7, "eps_r": 1.0, "mu_r": 1.0}),
    }),
    "calculadora_incidencia_oblicua_i_conductors": ("tipo_medio_2", {
        "dielectrico": ("Sobre un dieléctrico", None), "conductor_perfecte": ("Sobre un conductor perfecto", {k: v for k, v in MUESTRAS["calculadora_incidencia_oblicua_i_conductors"].items() if k not in ("n2", "tipo_medio_2")}),
    }),
    "calculadora_guia_ones_rectangular_i_slab": ("modo_operacion", {
        "TE10": ("Modo TE₁₀", None), "TE20": ("Modo TE₂₀", None), "TE01": ("Modo TE₀₁", None), "TE11": ("Modo TE₁₁", None), "TM11": ("Modo TM₁₁", None),
    }),
    "calculadora_medis_amb_perdues_general": ("modo", {
        "general": ("Onda que entra en el medio", None),
        "muro_estratificado_d": ("Atravesar un muro", {"c": 3.0e8, "frecuencia_hz": 1.0e9, "epsilon_r": 4.0, "tan_delta": 0.05,
                                                      "conductividad_S_m": 0.01, "E0_incidente_V_m": 10.0, "grosor_muro_m": 0.2}),
        "inversion_diferencia_db": ("Conductividad desde dos grosores", {"mu_r": 1.0, "frecuencia_hz": 1.0e9, "grosor_grueso_m": 2.0e-5, "grosor_fino_m": 1.0e-5,
                                                                         "delta_atenuacion_dB": 20.0, "longitud_electrodos_m": 0.01, "ancho_electrodos_m": 0.01}),
    }),
    "calculadora_ones_estacionaries_tubs": ("sistema", {
        "tub_obert_obert": ("Tubo abierto por los dos lados", None), "tub_obert_tancat": ("Tubo cerrado por un lado", None),
        "corda_fixa_fixa": ("Cuerda fija por los dos extremos", None),
        "corda_tensada": ("Cuerda fija, con su tensión y su masa", {"longitud_L_m": 0.65, "tension_N": 70.0, "masa_cuerda_kg": 0.0025, "armonico_n": 1}),
    }),
    "cuerpos_en_el_plano": ("modo", {
        "cargas": ("Cargas: campo, fuerza y trabajo desde muy lejos", None),
        "cargas_camino": ("Cargas: llevar otra de un punto a otro", {"cargas": [{"q": -3.0e-6, "pos": [-2.0, 0.0, 0.0]}, {"q": 2.0e-6, "pos": [3.0, 0.0, 0.0]}], "punto": [0.0, 0.0, 0.0], "punto_inicial": [0.0, 4.0, 0.0], "carga_prueba_C": 4.0e-6, "masa_prueba_kg": 1.0e-3, "velocidad_inicial_m_s": 0.0}),
        "masas": ("Masas: campo, fuerza y trabajo desde muy lejos", {"masas": [{"m_kg": 5.0, "pos": [0.0, 0.0, 0.0]}, {"m_kg": 20.0, "pos": [6.0, 0.0, 0.0]}], "punto": [1.0, 0.0, 0.0], "masa_prueba_kg": 0.1}),
        "masas_camino": ("Masas: llevar otra de un punto a otro", {"masas": [{"m_kg": 5.0, "pos": [0.0, 0.0, 0.0]}, {"m_kg": 20.0, "pos": [6.0, 0.0, 0.0]}], "punto": [2.0, 0.0, 0.0], "punto_inicial": [1.0, 0.0, 0.0], "masa_prueba_kg": 0.1}),
        "equilibrio_cargas": ("Dónde se anula el campo de dos cargas", {"cargas": [{"q": -3.0e-6, "pos": [-2.0, 0.0, 0.0]}, {"q": 2.0e-6, "pos": [3.0, 0.0, 0.0]}]}),
        "equilibrio_masas": ("Dónde se compensan dos masas", {"masas": [{"m_kg": 5.0, "pos": [0.0, 0.0, 0.0]}, {"m_kg": 20.0, "pos": [6.0, 0.0, 0.0]}]}),
        "componente_nula": ("Qué carga deja el campo con una sola componente", {"cargas": [{"q": 1.0e-6, "pos": [-2.0, 0.0, 0.0]}], "posicion_desconocida": [4.0, 0.0, 0.0], "punto": [0.0, 2.0, 0.0], "componente_nula": "y"}),
        "alejarse": ("Hasta dónde se aleja algo de una masa", {"masas": [{"m_kg": 5.0e4, "pos": [0.06, 0.08, 0.0]}], "punto": [0.0, 0.0, 0.0], "velocidad_inicial_m_s": 5.0e-3}),
    }),
    "ecuacion_de_onda": ("", {
        "f_lam": ("Se sabe la frecuencia y la longitud de onda", None),
        "T_lam": ("Se sabe el periodo y la longitud de onda", {"sentido": "+x", "amplitud_m": 0.02, "periodo_s": 0.02, "longitud_onda_m": 0.5, "x0_m": 0.0, "t0_s": 0.0, "elongacion_0_m": 0.01, "se_mueve": "sube", "x_posicion_m": 0.3, "t_tiempo_s": 0.012}),
        "f_v": ("Se sabe la frecuencia y la velocidad", {"sentido": "+x", "amplitud_m": 0.02, "frecuencia_hz": 50.0, "velocidad_propagacion_m_s": 25.0, "x0_m": 0.0, "t0_s": 0.0, "elongacion_0_m": 0.01, "se_mueve": "sube", "x_posicion_m": 0.3, "t_tiempo_s": 0.012}),
        "lam_v": ("Se sabe la longitud de onda y la velocidad", {"sentido": "+x", "amplitud_m": 0.02, "longitud_onda_m": 0.5, "velocidad_propagacion_m_s": 25.0, "x0_m": 0.0, "t0_s": 0.0, "elongacion_0_m": 0.01, "se_mueve": "sube", "x_posicion_m": 0.3, "t_tiempo_s": 0.012}),
        "w_v": ("Se sabe la frecuencia angular y la velocidad", {"sentido": "+x", "amplitud_m": 0.02, "frecuencia_angular_omega_rad_s": 314.0, "velocidad_propagacion_m_s": 25.0, "x0_m": 0.0, "t0_s": 0.0, "elongacion_0_m": 0.01, "se_mueve": "sube", "x_posicion_m": 0.3, "t_tiempo_s": 0.012}),
        "vmax": ("Se sabe la velocidad máxima de un punto, no la amplitud", {"sentido": "+x", "velocidad_transversal_maxima_m_s": 6.28, "frecuencia_hz": 50.0, "longitud_onda_m": 0.5, "x0_m": 0.0, "t0_s": 0.0, "elongacion_0_m": 0.01, "se_mueve": "sube", "x_posicion_m": 0.3, "t_tiempo_s": 0.012}),
        "escrita": ("Se tiene la ecuación ya escrita", {"ecuacion": "0,02·sen(100πt − 4πx + π/6)", "unidad_y": "m", "unidad_x": "m", "unidad_t": "s", "x_posicion_m": 0.3, "t_tiempo_s": 0.5}),
    }),
    "calculadora_vibracions_ones_harmonica_optica": ("", {
        "lente": ("Lente", None),
        "espejo": ("Espejo", {"modo": "optica_geometrica", "submodo": "espejo", "radio_curvatura_R_m": -0.4, "s_objeto_m": -0.6, "y_objeto_m": 0.05}),
        "pendulo": ("Péndulo simple", {"modo": "mas", "longitud_pendulo_L_m": 1.0, "g_m_s2": 9.80665, "amplitud_m": 0.05, "t_s": 0.5, "fase_inicial_deg": 0.0}),
        "muelle": ("Muelle: posición y velocidad en un instante", {"modo": "mas", "constante_elastica_k_N_m": 200.0, "masa_m_kg": 0.5, "amplitud_m": 0.05, "t_s": 0.1, "fase_inicial_deg": 0.0}),
        "periodo": ("Vibración de periodo conocido", {"modo": "mas", "periodo_s": 2.0, "amplitud_m": 0.05, "t_s": 0.5, "fase_inicial_deg": 0.0}),
        "frecuencia": ("Vibración de frecuencia conocida", {"modo": "mas", "frecuencia_hz": 5.0, "amplitud_m": 0.05, "t_s": 0.02, "fase_inicial_deg": 0.0}),
        "onda": ("Onda viajera: velocidad y longitud de onda", {"modo": "onda_armonica", "sentido": "+x", "amplitud_m": 0.02, "velocidad_propagacion_m_s": 340.0, "longitud_onda_m": 0.68, "x_posicion_m": 0.1, "t_tiempo_s": 0.01, "fase_inicial_deg": 0.0}),
        "onda_f": ("Onda viajera: frecuencia y longitud de onda", {"modo": "onda_armonica", "sentido": "+x", "amplitud_m": 0.02, "frecuencia_hz": 500.0, "longitud_onda_m": 0.68, "x_posicion_m": 0.1, "t_tiempo_s": 0.01, "fase_inicial_deg": 0.0}),
        "onda_wk": ("Onda viajera: ω y k de su ecuación", {"modo": "onda_armonica", "sentido": "+x", "amplitud_m": 0.02, "omega_rad_s": 20.0, "k_rad_m": 4.0, "x_posicion_m": 0.1, "t_tiempo_s": 0.1, "fase_inicial_deg": 0.0}),
    }),
    "calculadora_lents_primes_i_dioptres": ("tipo", {
        "lente_delgada": ("Lente delgada", None),
        "dioptrio_esferico": ("Dioptrio esférico", {"n1": 1.0, "n2": 1.5, "radio_curvatura_R_m": 0.1, "posicion_objeto_s_m": -0.5}),
    }),
    "instrumentos_opticos_aumentos": ("modo", {
        "telescopio": ("Telescopio", None), "lupa": ("Lupa", {"focal_m": 0.05, "distancia_observacion_m": 0.25}),
        "microscopio": ("Microscopio", {"focal_objetivo_m": 0.004, "focal_ocular_m": 0.025, "distancia_tubo_m": 0.16, "distancia_observacion_m": 0.25}),
    }),
    "calculadora_interferencia_young_films": ("modo", {
        "doble_rendija": ("Doble rendija", None),
        "pelicula_delgada": ("Película delgada", {"longitud_onda_m": 5.5e-7, "n_medio_exterior": 1.0, "n_pelicula": 1.38, "n_substrato": 1.52}),
    }),
    "calculadora_difraccio_fraunhofer_i_xarxes": ("tipo", {
        "red_difraccion": ("Red de difracción", None), "rendija_simple": ("Una rendija", {"longitud_onda_m": 6.328e-7, "ancho_rendija_a_m": 1.0e-4, "distancia_pantalla_D_m": 2.0}),
        "abertura_circular": ("Abertura circular", {"longitud_onda_m": 5.5e-7, "diametro_apertura_D_m": 0.1}),
    }),
    "calculadora_polaritzacio_malus_brewster": ("modo", {
        "brewster": ("Ángulo de Brewster", None),
        "ley_malus": ("Varios polarizadores (Malus)", {"intensidad_incidente_W_m2": 100.0, "angulos_polarizadores_deg": [0.0, 30.0, 60.0], "haz_inicial_no_polarizado": True}),
    }),
    "calculadora_fisica_nuclear_i_particules": ("modo", {
        "defecto_masa": ("Defecto de masa y energía de enlace", None), "bohr": ("Átomo de Bohr", {"n1": 2, "n2": 3}),
        "reaccion_nuclear": ("Energía de una reacción", {"masas_reactivos_u": [2.014102, 3.016049], "masas_productos_u": [4.002602, 1.008665]}),
        "radiactividad": ("Desintegración radiactiva", {"t_tiempo_s": 3600.0, "periodo_semidesintegracion_s": 21600.0, "N0_nucleos_iniciales": 1.0e20}),
    }),
    "contacto_metal_semiconductor": ("tipo", {"n": ("Semiconductor tipo n", None), "p": ("Semiconductor tipo p", None)}),
    "magnetizacion_langevin_brillouin": ("modo", {
        "langevin": ("Langevin (clásico)", None),
        "brillouin": ("Brillouin (cuántico)", {"J": 3.5, "factor_g": 2.0, "B_T": 2.0, "T_K": 4.0, "magnetizacion_saturacion_A_m": 4.0e5}),
    }),
    "degeneracion_sistema_cuantico": ("sistema", {
        "hidrogenoide": ("Átomo de hidrógeno", None), "hidrogenoide_con_espin": ("Hidrógeno, con espín", None),
        "oscilador_3d_isotropo": ("Oscilador en 3D", {"orden_total_N": 2}), "rotor_rigido": ("Rotor rígido", {"l": 2}),
        "caja_3d_cubica": ("Caja cúbica", {"nx": 1, "ny": 2, "nz": 3}),
    }),
    "integrador_edo_convergencia": ("modo", {
        "oscilador_armonico": ("Oscilador armónico", None),
        "decaimiento_exponencial": ("Decaimiento exponencial", {"metodo": "rk4", "k_1_s": 1.0, "x0": 1.0, "t_final_s": 1.0, "n_pasos": 100}),
    }),
}

_RAMAS = (("R", "Rama R: J sube 1"), ("P", "Rama P: J baja 1"))
_MATERIALES = tuple((k, k) for k in CATALOGO_MATERIALES)

#: (operación, dato) → valores entre los que se elige, con su nombre. No cambian los demás datos.
OPCIONES: dict[tuple[str, str], tuple[tuple[str, str], ...]] = {
    ("analisis_pozo_potencial_1d", "tipo"): (("racional_upc", "U(x) = −x / (x² + 1/4)"),),
    ("canvi_base_cilindriques_esferiques", "sistema_origen"): (("cartesiana", "Cartesianas"), ("cilindrica", "Cilíndricas"), ("esferica", "Esféricas")),
    ("canvi_base_cilindriques_esferiques", "sistema_destino"): (("esferica", "Esféricas"), ("cilindrica", "Cilíndricas"), ("cartesiana", "Cartesianas")),
    ("transformacio_camps_coordenades_curvilinies", "origen"): (("cilindric", "Cilíndricas"),),
    ("transformacio_camps_coordenades_curvilinies", "desti"): (("cartesia", "Cartesianas"), ("cilindric", "Cilíndricas"), ("esferic", "Esféricas")),
    ("transitori_circuit_rl_i_superconductivitat", "tipus"): (("establiment", "Se conecta la fuente"),),
    ("ona_electromagnetica_plana_relacions", "polaritzacio"): (("lineal", "Lineal"),),
    ("ona_plana_1d_harmonico_medi", "direccion"): (("+z", "+z"), ("-z", "−z")),
    ("calculadora_sensors_triangulacio_multicami", "modo"): (("matriz_sensores", "Varios sensores"),),
    ("calculadora_camps_curvilinis_i_vectors", "modo"): (("descomposicio_ortogonal", "Paralela y perpendicular"),),
    ("distribucio_lineal_no_uniforme_arc_varetes", "mode"): (("arc_sin_theta_4", "λ = a·sen(θ/4)"), ("arc_sin_theta_2", "λ = a·sen(θ/2)"), ("arc_uniform", "λ constante")),
    ("densitat_volum_no_uniforme_esfera_cilindre", "geometria"): (("esfera", "Esfera"),),
    ("calculadora_termodinamica_processos_cicles_general", "tipo_gas"): (("monoatomico", "Monoatómico"), ("diatomico", "Diatómico")),
    ("calculadora_guia_ones_rectangular_i_slab", "tipo_guia"): (("rectangular_metalica", "Rectangular metálica"),),
    ("cuerpos_en_el_plano", "componente_nula"): (("x", "La horizontal (x)"), ("y", "La vertical (y)")),
    ("ecuacion_de_onda", "sentido"): (("+x", "Hacia +x"), ("-x", "Hacia −x")),
    **{("ecuacion_de_onda", f"unidad_{c}"): (("m", "metros"), ("cm", "centímetros"), ("mm", "milímetros")) for c in "yx"},
    ("ecuacion_de_onda", "unidad_t"): (("s", "segundos"), ("ms", "milisegundos")),
    ("ecuacion_de_onda", "se_mueve"): (("sube", "Hacia arriba"), ("baja", "Hacia abajo")),
    ("calculadora_vibracions_ones_harmonica_optica", "sentido"): (("+x", "Hacia +x"), ("-x", "Hacia −x")),
    ("integrador_edo_convergencia", "metodo"): (("rk4", "Runge-Kutta 4"), ("euler", "Euler")),
    ("cristalografia_reticular", "estructura"): (("fcc", "Cúbica centrada en las caras"), ("bcc", "Cúbica centrada en el cuerpo"), ("sc", "Cúbica simple"), ("diamante", "Diamante")),
    ("dispersion_vidrio_catalogo", "vidrio"): tuple((v, v) for v in VIDRIOS),
    ("secciones_eficaces_235u_evaluadas", "reaccion"): (("fision", "Fisión"), ("captura", "Captura"), ("total", "Total")),
    ("semiconductor_canonico", "material_id"): _MATERIALES,
    ("transporte_semiconductor_canonico", "material_id"): _MATERIALES,
    ("union_pn_canonica", "material_id"): _MATERIALES,
    ("heterounion_bandas", "material1_id"): _MATERIALES,
    ("heterounion_bandas", "material2_id"): _MATERIALES,
    **{(op, "rama"): _RAMAS for op, m in MUESTRAS.items() if "rama" in m},
}


def casos(operacion: str) -> tuple[tuple[str, str], ...]:
    """(valor, nombre) de los casos de una operación; vacío si solo hay uno."""
    return tuple((v, nombre) for v, (nombre, _d) in VARIANTES[operacion][1].items()) if operacion in VARIANTES else ()


def datos(operacion: str, caso: str = "") -> Datos:
    """Los datos de ejemplo de un caso (sin él, los de la muestra)."""
    muestra = MUESTRAS[operacion]
    if not caso or operacion not in VARIANTES:
        return dict(muestra)
    selector, lista = VARIANTES[operacion]
    propios = lista[caso][1]
    marca = {selector: caso} if selector else {}
    return {**marca, **({k: v for k, v in muestra.items() if k != selector} if propios is None else propios)}


__all__ = ["OPCIONES", "VARIANTES", "casos", "datos"]
