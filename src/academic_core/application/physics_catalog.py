# SPDX-License-Identifier: MIT
"""Las operaciones de Física por bloques, con su nombre, y el buscador."""

from __future__ import annotations

from functools import lru_cache

from academic_core.application.physics_detect import fold
from academic_core.application.physics_titles import TITLES
from academic_core.domain.circuits.physics.variantes import casos

BLOQUES_FISICA: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("01 · Cinemática 1D/3D y Relativa", (
        "analisis_datos_discretos_1d", "integrar_aceleracion_1d", "componentes_intrinsecas",
        "movimiento_relativo_rotatorio", "cinematica_polar", "hodografa_trayectoria", "cruce_rio_relativo",
        "calculadora_cinematica_general_3d", "calculadora_cinematica_mru_mrua_parabolico", "calculadora_moviment_circular_mcu_mcua",
        "calculadora_fisica_relativista_especial",
    )),
    ("02 · Dinámica de Newton y Rozamiento", (
        "leyes_newton", "masa_variable_general", "dinamica_inversa_fuerza_variable", "dinamica_inversa_analitica", "gravedad_efectiva", "cuna_sin_rozamiento",
        "friccion_viscosa_1d", "impulso_y_momento_lineal", "calculadora_dinamica_newton_general",
        "curva_peraltada_rozamiento", "escalera_apoyada_estatica",
        "viga_biapoyada_cargas",
        "equilibrio_general_2d",
        "equilibrio_general_3d",
    )),
    ("03 · Trabajo, Energía y Conservación", (
        "calculadora_energia_pozo_potencial_general", "trabajo_y_potencia", "trabajo_circulacion_poligonal",
        "analisis_pozo_potencial_1d", "pendulo_vertical_huygens", "periodo_oscilacion_cuadratura", "despegue_cupula_esferica",
        "potencial_lennard_jones", "talud_cilindrico_despegue",
    )),
    ("04 · Sistemas de Partículas y Colisiones", (
        "centro_de_masas_discreto", "calculadora_sistemes_particules_colisions_general", "centro_de_masas_continuo",
        "momento_cinetico_sistema", "masa_reducida_y_dos_cuerpos", "centro_masas_barra_no_uniforme",
        "teorema_konig_energia", "energia_solido_rodante", "colision_dos_cuerpos_1d",
        "colision_masa_pesada", "choque_con_muelle_1d",
    )),
    ("05 · Rotación y Sólido Rígido", (
        "calculadora_solido_rigido_rodadura_general",
        "tensor_inercia_rotacion_3d",
        "rotacion_libre_euler_general",
        "precesion_y_rotacion_libre", "momento_cinetico_particula", "momento_fuerza_y_fuerzas_centrales",
        "rotacion_radio_variable", "momento_inercia_geometrias", "teorema_steiner",
        "momento_inercia_compuesto", "rodadura_rueda", "rodadura_billar",
        "rodadura_plano_inclinado", "frenado_zapata_cilindro", "atwood_con_inercia_polea",
        "cilindro_deslizamiento_a_rodadura",
    )),
    ("06 · Oscilaciones y Ondas Mecánicas", (
        "oscilador_armonico_simple", "oscilador_amortiguado", "calculadora_ona_mecanica_corda",
        "calculadora_ones_estacionaries_tubs",
        "ondas_dispersion_viga",
        "oscilador_forzado_estacionario",
        "osciladores_acoplados_modos_normales", "aislamiento_vibraciones_transmisibilidad",
        "transmisibilidad_vibracion", "membrana_circular_modos", "membrana_rectangular_modos",
        "calculadora_vibracions_ones_harmonica_optica",
    )),
    ("07 · Acústica y Efecto Doppler", (
        "calculadora_acustica_i_decibels", "calculadora_doppler_acustic",
        "acustica_potencia_directividad", "batidos_ondas",
        "espectro_ruido_acustico",
    )),
    ("08 · Termodinámica y Transferencia de Calor", (
        "radiacion_stefan_boltzmann", "calculadora_termodinamica_processos_cicles_general", "equilibrio_termico_contacto",
        "conduccion_termica_fourier", "conduccion_cilindrica_transitorio", "ley_desplazamiento_wien",
        "conveccion_termica", "gas_ideal_estado", "equiparticion_energia_gas",
        "proceso_termodinamico", "ciclo_carnot", "ciclo_otto",
        "oscilaciones_piston_gas", "variacion_entropia_gas_ideal", "entropia_boltzmann",
        "distribucion_maxwell_boltzmann_velocidades", "distribucion_maxwell_boltzmann_energias", "atmosfera_barometrica_distribucion",
        "niveles_poblacion_boltzmann",
        "exergia_flujo_gas_ideal",
        "destruccion_exergia_proceso", "balance_volumen_control_abierto", "ciclos_termicos_avanzados", "propiedades_saturacion_agua", "propiedades_sobrecalentado_agua", "rankine_sobrecalentado",
        "intercambiador_calor_ntu",
        "balance_volumen_control", "numeros_adimensionales",
        "aleta_e_intercambiador_cruzado", "cambio_fase_energia",
    )),
    ("09 · Gravitación, Órbitas y Mecánica de Fluidos", (
        "calculadora_gravitacio_kepler_orbites", "calculadora_maniobres_hohmann", "calculadora_hidrostatica_arquimedes", "navier_stokes_canal_2d",
        "calculadora_hidrodinamica_bernoulli_poiseuille", "calculadora_camp_gravitatori_newtonia",
        "elasticidad_deformacion",
        "elasticidad_poisson_corte",
        "tensor_tensiones_2d", "tensor_tensiones_3d_principales", "histeresis_magnetica_puntos", "plasticidad_endurecimiento_puntos",
        "fuerza_hidrostatica_plana", "vasos_comunicantes_estratificados",
        "tension_superficial_presion",
        "perdida_carga_darcy", "mareas_potencial_efectivo",
        "potencial_efectivo_orbita",
    )),
    ("10 · Electrostática y Potencial", (
        "calculadora_electrostatica_continua_simetries", "calculadora_potencial_camp_3d_poisson", "canvi_base_cilindriques_esferiques",
        "dipol_electric_eixos", "potencial_sistema_carregues_puntuals", "multipolos_cargas_puntuales", "singularidades_campos_electrostaticos", "energia_electrostica_sistema_puntual",
        "potencial_distribucions_continues_canoniques", "calculadora_distribucio_lineal_general", "calculadora_electromagnetisme_canonico_pau",
    )),
    ("11 · Conductores, Capacidad y Dieléctricos", (
        "calculadora_conductors_i_capacitat_general", "condensador_multicapa_dielectrics", "escorca_dielectrica_carrega_puntual",
        "condensador_amb_placa_conductora_intermitja", "equilibri_conductors_esferics_connectats", "ruptura_dielectrica_van_der_graaff",
        "capacitat_geometries_fonamentals", "energia_densitat_i_forca_condensador", "associacio_condensadors_circuits",
        "reconnexio_condensadors_dissipacio", "condensador_amb_dielectric_polaritzacio", "indicador_capacitiu_combustible",
    )),
    ("12 · Corriente Continua y Conducción", (
        "conductor_bimetal_lic_coaxial_paral_lel", "velocitat_deriva_densitat_corrent", "resistencia_geometria_temperatura",
        "balanc_potencia_fem_bateria", "maxima_transferencia_potencia", "associacio_resistencies_xarxes",
        "lleis_kirchhoff_malles_nusos", "transitori_circuit_rc_carrega_descarrega", "adaptacio_galvanometre_amperimetre_voltimetre",
    )),
    ("13 · Magnetostática y Fuentes de Campo", (
        "espira_poligonal_regular_biot_savart", "calculadora_magnetostatica_corrents_general", "forca_lorentz_particula_i_fil",
        "moviment_carrega_camp_magnetic", "selector_velocitats_wien", "experiment_thomson_relacio_qm",
        "espectrometre_masses_separacio_isotops", "ciclotro_energia_i_frequencia", "moment_dipolar_magnetic_i_efecte_hall",
        "biot_savart_carrega_i_element_corrent", "espira_circular_i_bobina_helmholtz", "camp_fil_rectilini_i_espira_poligonal",
        "forca_entre_fils_paral_lels_i_balanca_corrent", "llei_ampere_geometries_simetriques", "solenoide_camp_interior_i_extrems",
        "magnetisme_materia_susceptibilitat_curie",
    )),
    ("14 · Inducción Electromagnética y Energía", (
        "cable_coaxial_energia_magnetica_densitat", "cable_coaxial_poynting_dissipacio", "cilindre_corrent_azimutal_faraday_poynting",
        "calculadora_induccio_i_acoblament_general", "llei_faraday_camp_induit_no_conservatiu", "fem_moviment_vareta_rails_frenat",
        "generador_corrent_altern_i_bobina_giratoria", "autoinduccio_geometries_canoniques", "inductancia_mutua_solenoides",
        "energia_densitat_magnetica_inductor", "transitori_circuit_rl_i_superconductivitat",
    )),
    ("15 · Maxwell, Ondas EM y Fotónica", (
        "calculadora_ona_plana_general",
        "potenciales_gauge",
        "verificacion_contorno_interfaz", "campo_cercano_lejano_dipolo",
        "calculadora_polsos_electromagnetics", "calculadora_medis_estratificats_slabs",
        "calculadora_poynting_i_medis_general", "calculadora_sensors_triangulacio_multicami", "calculadora_camps_curvilinis_i_vectors",
        "enlace_optico_modulado",
        "calculadora_polaritzacio_i_cascada_retardadors", "corrent_desplacament_camp_induit_condensador", "equacions_maxwell_sistema_integral",
        "ona_electromagnetica_plana_relacions", "profundidad_penetracion_em", "vector_poynting_i_intensitat", "pressio_radiacio_i_propulsio_fotonica",
        "antena_dipol_radiacio_i_espectre", "operadors_diferencials_maxwell", "ona_pulsada_parametres_i_fwhm",
        "ona_plana_direccio_arbitraria_i_retards", "lamina_corrent_emissio_ones_hertz", "transformacio_camps_coordenades_curvilinies",
        "descomposicio_vectorial_i_projeccio", "conversio_temporal_fasorial_i_poynting", "espectre_freq_i_propagacio_medi",
        "ona_plana_1d_harmonico_medi", "ona_plana_3d_complexa_transversalitat", "inversio_parametres_ona_plana_i_potencia",
        "ona_plana_medi_permetivitat_i_potencia_ajustada", "ona_plana_triada_ortogonal_camp_i_propagacio", "flux_potencia_superficie_finita_apertura",
        "reconstruccio_ona_restriccions_geometriches", "ona_plana_condicions_contorn_fase_i_polaritzacio", "condiciones_contorno_em_general", "calculadora_emissio_superficial_corrent",
    )),
    ("16 · Óptica Geométrica y Matricial ABCD", (
        "calculadora_snell_reflexio_total", "calculadora_lents_primes_i_dioptres", "calculadora_optica_matricial_abcd",
        "instrumentos_opticos_aumentos", "aberracion_esferica_lente",
        "aberracion_cromatica_lente", "dispersion_vidrio_catalogo", "aberraciones_seidel_aplicacion", "seidel_desde_traza_paraxial", "seidel_desde_geometria", "seidel_con_stop_desplazado", "seidel_stop_desde_posicion", "trazado_optico_completo", "trazado_optico_conico", "sensibilidad_tolerancias_optica", "presupuesto_tolerancias_optica", "presupuesto_tolerancias_correlacionado", "epsilon_stop_trazado_exacto", "trazado_optico_asferico", "trazado_optico_skew_3d",
    )),
    ("17 · Óptica Ondulatoria y Polarización", (
        "calculadora_interferencia_young_films", "calculadora_difraccio_fraunhofer_i_xarxes", "calculadora_polaritzacio_malus_brewster", "actividad_optica",
        "difraccio_obertura_i_criteri_ona_plana",
    )),
    ("18 · Física Cuántica y Semiconductores", (
        "calculadora_radiacio_cos_negre_planck", "calculadora_efecte_fotoelectric_compton", "calculadora_schrodinger_pou_i_tunel",
        "calculadora_semiconductors_fermi_i_dopatge", "calculadora_fisica_nuclear_i_particules", "secciones_eficaces_reaccion",
        "semiconductor_canonico", "banda_parabolica_dos",
        "transporte_semiconductor_canonico", "union_pn_canonica", "heterounion_bandas",
        "recombinacion_srh", "contacto_metal_semiconductor",
        "superconductor_criticos",
        "cristalografia_reticular", "difusion_arrhenius", "vacantes_concentracion",
        "magnetizacion_langevin_brillouin", "viscoelasticidad_kelvin_voigt", "histeresis_play_preisach_elemental", "histeresis_preisach_campo_medio",
        "fracciones_fase_palanca", "masas_efectivas_dos", "cuasi_fermi_no_equilibrio",
        "niveles_atomicos_hidrogenoides", "colision_relativista_conservacion",
        "niveles_moleculares_rotovibracionales", "niveles_moleculares_acoplados", "niveles_moleculares_anarmonicos", "niveles_moleculares_distorsion_centrifuga", "niveles_moleculares_orden_superior", "niveles_moleculares_tercer_orden", "niveles_moleculares_cuarto_orden", "niveles_moleculares_quinto_orden", "niveles_moleculares_dunham_completo", "niveles_moleculares_sexto_orden", "umbral_produccion_relativista",
        "oscilador_cuantico_armonico", "operadores_escalera_armonico", "operadores_momento_angular", "rotor_rigido_energetico", "particula_caja_3d", "degeneracion_sistema_cuantico", "esperanzas_hidrogenoides", "pozo_finito_1d_enlazados", "oscilador_3d_isotropo", "acoplamiento_momento_angular", "colision_relativista_creacion",
        "colision_relativista_multicuerpo", "colision_relativista_multicuerpo_laboratorio", "energia_enlace_desde_ame", "valor_q_ame", "secciones_eficaces_235u_evaluadas", "colision_relativista_dinamica", "colision_relativista_dinamica_inelastica", "decaimiento_cascada_tres_cuerpos", "sistema_dos_estados_cuantico", "sistema_tres_niveles_cuantico", "sistema_n_niveles_cuantico",
    )),
    ("19 · Problemas Canónicos de Exámenes UPC", (
        "esferes_conductores_closca_connexio_terra", "densitat_volum_no_uniforme_esfera_cilindre", "distribucio_lineal_no_uniforme_arc_varetes",
        "potencial_polinomic_i_flux_cub", "fil_indefinit_espira_rectangular_forca_i_fem", "solenoide_amb_espira_giratoria_acoblament",
        "ona_electromagnetica_propagacio_arbitraria",
    )),
    ("20 · Incidencia, Contornos, Guías y Medios con Pérdidas", (
        "calculadora_incidencia_oblicua_i_conductors", "calculadora_guia_ones_rectangular_i_slab", "calculadora_medis_amb_perdues_general",
        "incidencia_normal_dielectric_reflexio_transmissio", "multiples_reflexions_slab_dielectric", "radar_pulsat_abast_atenuacio_i_ambiguitat",
        "triangulacio_radar_directe_i_reflexio_terra", "escalfament_termic_pols_electromagnetic",
        "fibra_optica_parametros",
        "litografia_resolucion_dosis", "guia_canal_efectivo",
        "fibra_dispersion_modal",
    )),
    ("21 · Metrología Experimental y Errores", (
        "propagacion_errores", "estadistica_experimental",
        "regresion_experimental", "calibracion_instrumento",
        "integrador_edo_convergencia", "simulacion_calor_1d_explicita", "simulacion_calor_2d_explicita",
    )),
)

#: El nombre de cada bloque en pantalla, en el mismo orden.
BLOCKS = ("Cinemática", "Dinámica", "Trabajo y energía", "Sistemas y choques", "Rotación", "Oscilaciones y ondas", "Sonido", "Calor y termodinámica", "Gravitación y fluidos", "Electrostática", "Condensadores y dieléctricos",
          "Corriente continua", "Magnetismo", "Inducción", "Ondas electromagnéticas", "Óptica geométrica", "Óptica ondulatoria", "Física moderna", "Electromagnetismo de examen", "Guías y medios con pérdidas", "Medidas y errores")
#: Otras palabras con las que se busca algo.
_ALSO = {"calculadora_cinematica_mru_mrua_parabolico": "caida libre mru mrua proyectil", "calculadora_dinamica_newton_general": "plano inclinado bloque rozamiento", "transitori_circuit_rc_carrega_descarrega": "rc condensador", "transitori_circuit_rl_i_superconductivitat": "rl bobina",
         "calculadora_snell_reflexio_total": "refraccion angulo limite", "calculadora_efecte_fotoelectric_compton": "fotoelectrico fotones", "calculadora_fisica_nuclear_i_particules": "radiactividad semivida bohr nuclear", "gas_ideal_estado": "pvnrt clapeyron", "calculadora_fisica_relativista_especial": "einstein dilatacion",
         "calculadora_hidrodinamica_bernoulli_poiseuille": "venturi tuberia caudal", "calculadora_hidrostatica_arquimedes": "empuje flotacion presion", "calculadora_lents_primes_i_dioptres": "lente imagen dioptrias", "oscilador_armonico_simple": "muelle mas"}


@lru_cache(maxsize=1)
def _index() -> tuple[tuple[int, str, str], ...]:
    return tuple((i, op, fold(f"{TITLES[op]} {BLOCKS[i]} {_ALSO.get(op, '')} " + " ".join(n for _v, n in casos(op)))) for i, (_name, ops) in enumerate(BLOQUES_FISICA) for op in ops)


def block_of(op: str) -> int:
    return next(i for i, o, _t in _index() if o == op)


def search(text: str) -> list[tuple[int, str]]:
    """(bloque, operación) con todas las palabras; primero las que las llevan en el nombre."""
    words = fold(text).split()
    found = [(i, op, t) for i, op, t in _index() if all(w in t for w in words)]
    if words:
        found.sort(key=lambda r: (not all(w in fold(TITLES[r[1]]) for w in words), r[0]))
    return [(i, op) for i, op, _t in found]


__all__ = ["BLOCKS", "BLOQUES_FISICA", "TITLES", "block_of", "search"]
