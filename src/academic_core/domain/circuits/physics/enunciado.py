# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: asistente de enunciado (recomendar operacion + borrador de datos).

Determinista y sin red. Puntua las operaciones registradas contra el
texto (identificador, modulo, docstring y claves de la muestra canonica
ponderados por IDF, mas alias curados ES/CA y siglas) y extrae numeros
(digitos, palabras y fracciones) con unidad y contexto, asignandolos a
claves de la muestra solo cuando la unidad o el contexto los identifican
sin ambiguedad. La sugerencia final se elige reordenando las candidatas
por la cobertura de la extraccion. Nunca inventa datos: lo no asignado
vuelve en `sin_asignar` y lo no cubierto en `faltantes`. No interpreta
figuras ni PDF y no es una operacion del registro.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass

from academic_core.domain.circuits.physics.calculadoras import OPERACIONES
from academic_core.domain.circuits.physics.muestras import MUESTRAS

_STOP = {
    "de", "del", "la", "el", "los", "las", "un", "una", "en", "con", "por",
    "para", "que", "se", "su", "al", "es", "sin", "como", "mas", "pero", "sus",
    "les", "els", "amb", "per", "dels",
}

# Frase normalizada y canonizada -> operaciones a las que apunta.
ALIAS: dict[str, tuple[str, ...]] = {
    "cruce del rio": ("cruce_rio_relativo",),
    "cruzar el rio": ("cruce_rio_relativo",),
    "rio": ("cruce_rio_relativo",),
    "barca": ("cruce_rio_relativo",),
    "curva peraltada": ("curva_peraltada_rozamiento",),
    "muro de la muerte": ("curva_peraltada_rozamiento",),
    "pendulo vertical": ("pendulo_vertical_huygens",),
    "pendulo": ("pendulo_vertical_huygens",),
    "cupula esferica": ("despegue_cupula_esferica",),
    "lennard": ("potencial_lennard_jones",),
    "escalera apoyada": ("escalera_apoyada_estatica",),
    "atwood": ("atwood_con_inercia_polea",),
    "polea": ("atwood_con_inercia_polea",),
    "billar": ("rodadura_billar",),
    "centro de masas": ("centro_de_masas_discreto",),
    "steiner": ("teorema_steiner",),
    "viga biapoyada": ("viga_biapoyada_cargas",),
    "elasticidad": ("elasticidad_deformacion",),
    "torsion": ("elasticidad_deformacion",),
    "voladizo": ("elasticidad_deformacion",),
    "exergia": ("exergia_flujo_gas_ideal",),
    "fibra optica": ("fibra_optica_parametros",),
    "banda parabolica": ("banda_parabolica_dos",),
    "densidad de estados": ("banda_parabolica_dos",),
    "rotacion libre": ("precesion_y_rotacion_libre", "rotacion_libre_euler_general"),
    "potencial efectivo": ("potencial_efectivo_orbita",),
    "tension superficial": ("tension_superficial_presion",),
    "circulo de mohr": ("tensor_tensiones_2d",),
    "equilibrio en 3d": ("equilibrio_general_3d",),
    "tensor de inercia": ("tensor_inercia_rotacion_3d",),
    "precesion": ("precesion_y_rotacion_libre",),
    "giroscopio": ("precesion_y_rotacion_libre",),
    "fuerza hidrostatica": ("fuerza_hidrostatica_plana",),
    "perdida de carga": ("perdida_carga_darcy",),
    "coeficiente de poisson": ("elasticidad_poisson_corte",),
    "destruccion de exergia": ("destruccion_exergia_proceso",),
    "osciladores acoplados": ("osciladores_acoplados_modos_normales",),
    "batidos": ("batidos_ondas",),
    "aleta": ("aleta_e_intercambiador_cruzado",),
    "aberracion esferica": ("aberracion_esferica_lente",),
    "potenciales": ("potenciales_gauge",),
    "gauge": ("potenciales_gauge",),
    "regresion lineal": ("regresion_experimental",),
    "calibracion": ("calibracion_instrumento",),
    "rk4": ("integrador_edo_convergencia",),
    "integrador": ("integrador_edo_convergencia",),
    "ecuacion del calor": ("simulacion_calor_1d_explicita",),
    "simulacion numerica": ("simulacion_calor_1d_explicita",),
    "condiciones de contorno": ("verificacion_contorno_interfaz",),
    "campo cercano": ("campo_cercano_lejano_dipolo",),
    "campo lejano": ("campo_cercano_lejano_dipolo",),
    "transmisibilidad": ("transmisibilidad_vibracion",),
    "membrana circular": ("membrana_circular_modos",),
    "membrana rectangular": ("membrana_rectangular_modos",),
    "volumen de control": ("balance_volumen_control",),
    "numeros adimensionales": ("numeros_adimensionales",),
    "tensor de tensiones": ("tensor_tensiones_2d",),
    "von mises": ("tensor_tensiones_2d",),
    "histeresis": ("histeresis_magnetica_puntos",),
    "cristalografia": ("cristalografia_reticular",),
    "difusion": ("difusion_arrhenius",),
    "vacantes": ("vacantes_concentracion",),
    "regla de la palanca": ("fracciones_fase_palanca",),
    "masas efectivas": ("masas_efectivas_dos",),
    "cuasi-fermi": ("cuasi_fermi_no_equilibrio",),
    "litografia": ("litografia_resolucion_dosis",),
    "guia canal": ("guia_canal_efectivo",),
    "niveles atomicos": ("niveles_atomicos_hidrogenoides",),
    "rydberg": ("niveles_atomicos_hidrogenoides",),
    "calor 2d": ("simulacion_calor_2d_explicita",),
    "langevin": ("magnetizacion_langevin_brillouin",),
    "brillouin": ("magnetizacion_langevin_brillouin",),
    "superparamagnetismo": ("magnetizacion_langevin_brillouin",),
    "rotovibracional": ("niveles_moleculares_rotovibracionales",),
    "espectro molecular": ("niveles_moleculares_rotovibracionales",),
    "umbral de produccion": ("umbral_produccion_relativista",),
    "kelvin-voigt": ("viscoelasticidad_kelvin_voigt",),
    "viscoelastic": ("viscoelasticidad_kelvin_voigt",),
    "tensor 3d": ("tensor_tensiones_3d_principales",),
    "tensiones principales": ("tensor_tensiones_3d_principales",),
    "seidel": ("aberraciones_seidel_aplicacion",),
    "coma": ("aberraciones_seidel_aplicacion",),
    "astigmatismo": ("aberraciones_seidel_aplicacion",),
    "oscilador cuantico": ("oscilador_cuantico_armonico",),
    "oscilador cuantico armonico": ("oscilador_cuantico_armonico",),
    "momento angular": ("operadores_momento_angular",),
    "escalera angular": ("operadores_momento_angular",),
    "rotor rigido": ("rotor_rigido_energetico",),
    "caja 3d": ("particula_caja_3d",),
    "particula en una caja": ("particula_caja_3d",),
    "valor esperado hidrogenoide": ("esperanzas_hidrogenoides",),
    "kramers": ("esperanzas_hidrogenoides",),
    "pozo finito": ("pozo_finito_1d_enlazados",),
    "oscilador 3d": ("oscilador_3d_isotropo",),
    "oscilador tridimensional": ("oscilador_3d_isotropo",),
    "acoplamiento de momento angular": ("acoplamiento_momento_angular",),
    "acoplar momentos angulares": ("acoplamiento_momento_angular",),
    "suma de momentos angulares": ("acoplamiento_momento_angular",),
    "superficie conica": ("trazado_optico_conico",),
    "paraboloide": ("trazado_optico_conico",),
    "asferica": ("trazado_optico_conico",),
    "tolerancia optica": ("sensibilidad_tolerancias_optica",),
    "descentrado": ("sensibilidad_tolerancias_optica",),
    "presupuesto de tolerancias": ("presupuesto_tolerancias_optica",),
    "rss optico": ("presupuesto_tolerancias_optica",),
    "covarianza optica": ("presupuesto_tolerancias_correlacionado",),
    "tolerancias correlacionadas": ("presupuesto_tolerancias_correlacionado",),
    "epsilon del stop exacto": ("epsilon_stop_trazado_exacto",),
    "stop exacto": ("epsilon_stop_trazado_exacto",),
    "asferica polinomica": ("trazado_optico_asferico",),
    "coeficientes asfericos": ("trazado_optico_asferico",),
    "rayo skew": ("trazado_optico_skew_3d",),
    "trazado 3d": ("trazado_optico_skew_3d",),
    "choque elastico dinamico": ("colision_relativista_dinamica",),
    "reparto de momentos dinamico": ("colision_relativista_dinamica",),
    "colision inelastica dinamica": ("colision_relativista_dinamica_inelastica",),
    "reparto inelastico": ("colision_relativista_dinamica_inelastica",),
    "cascada de decaimientos": ("decaimiento_cascada_tres_cuerpos",),
    "tres cuerpos dinamico": ("decaimiento_cascada_tres_cuerpos",),
    "dos niveles": ("sistema_dos_estados_cuantico",),
    "sistema de dos estados": ("sistema_dos_estados_cuantico",),
    "rabi": ("sistema_dos_estados_cuantico",),
    "tres niveles": ("sistema_tres_niveles_cuantico",),
    "tercer orden molecular": ("niveles_moleculares_tercer_orden",),
    "z_e dunham": ("niveles_moleculares_tercer_orden",),
    "cuarto orden molecular": ("niveles_moleculares_cuarto_orden",),
    "f_e dunham": ("niveles_moleculares_cuarto_orden",),
    "quinto orden molecular": ("niveles_moleculares_quinto_orden",),
    "g_e dunham": ("niveles_moleculares_quinto_orden",),
    "sexto orden molecular": ("niveles_moleculares_sexto_orden",),
    "h_e dunham": ("niveles_moleculares_sexto_orden",),
    "septimo orden molecular": ("niveles_moleculares_septimo_orden",),
    "i_e dunham": ("niveles_moleculares_septimo_orden",),
    "octavo orden molecular": ("niveles_moleculares_octavo_orden",),
    "j_e dunham": ("niveles_moleculares_octavo_orden",),
    "noveno orden molecular": ("niveles_moleculares_noveno_orden",),
    "k_e dunham": ("niveles_moleculares_noveno_orden",),
    "decimo orden molecular": ("niveles_moleculares_decimo_orden",),
    "l_e dunham": ("niveles_moleculares_decimo_orden",),
    "undecimo orden molecular": ("niveles_moleculares_undecimo_orden",),
    "m_e dunham": ("niveles_moleculares_undecimo_orden",),
    "duodecimo orden molecular": ("niveles_moleculares_duodecimo_orden",),
    "n_e dunham": ("niveles_moleculares_duodecimo_orden",),
    "decimotercer orden molecular": ("niveles_moleculares_decimotercero_orden",),
    "o_e dunham": ("niveles_moleculares_decimotercero_orden",),
    "decimocuarto orden molecular": ("niveles_moleculares_decimocuarto_orden",),
    "p_e dunham": ("niveles_moleculares_decimocuarto_orden",),
    "decimoquinto orden molecular": ("niveles_moleculares_decimoquinto_orden",),
    "q_e dunham": ("niveles_moleculares_decimoquinto_orden",),
    "decimosexto orden molecular": ("niveles_moleculares_decimosexto_orden",),
    "r_e dunham": ("niveles_moleculares_decimosexto_orden",),
    "decimoseptimo orden molecular": ("niveles_moleculares_decimoseptimo_orden",),
    "s_e dunham": ("niveles_moleculares_decimoseptimo_orden",),
    "decimoctavo orden molecular": ("niveles_moleculares_decimoctavo_orden",),
    "t_e dunham": ("niveles_moleculares_decimoctavo_orden",),
    "decimonoveno orden molecular": ("niveles_moleculares_decimonoveno_orden",),
    "u_e dunham": ("niveles_moleculares_decimonoveno_orden",),
    "vigesimo orden molecular": ("niveles_moleculares_vigesimo_orden",),
    "v_e dunham": ("niveles_moleculares_vigesimo_orden",),
    "vigesimoprimer orden molecular": ("niveles_moleculares_vigesimoprimer_orden",),
    "w_e dunham": ("niveles_moleculares_vigesimoprimer_orden",),
    "vigesimosegundo orden molecular": ("niveles_moleculares_vigesimosegundo_orden",),
    "x_e dunham": ("niveles_moleculares_vigesimosegundo_orden",),
    "vigesimotercer orden molecular": ("niveles_moleculares_vigesimotercer_orden",),
    "y_e dunham": ("niveles_moleculares_vigesimotercer_orden",),
    "vigesimocuarto orden molecular": ("niveles_moleculares_vigesimocuarto_orden",),
    "z_e vibracional 25": ("niveles_moleculares_vigesimocuarto_orden",),
    "vigesimoquinto orden molecular": ("niveles_moleculares_vigesimoquinto_orden",),
    "aa_e dunham": ("niveles_moleculares_vigesimoquinto_orden",),
    "vigesimosexto orden molecular": ("niveles_moleculares_vigesimosexto_orden",),
    "ab_e dunham": ("niveles_moleculares_vigesimosexto_orden",),
    "vigesimoseptimo orden molecular": ("niveles_moleculares_vigesimoseptimo_orden"),
    "ac_e dunham": ("niveles_moleculares_vigesimoseptimo_orden"),
    "vigesimoctavo orden molecular": ("niveles_moleculares_vigesimoctavo_orden"),
    "ad_e dunham": ("niveles_moleculares_vigesimoctavo_orden"),
    "vigesimonoveno orden molecular": ("niveles_moleculares_vigesimonoveno_orden"),
    "ae_e dunham": ("niveles_moleculares_vigesimonoveno_orden"),
    "trigesimo orden molecular": ("niveles_moleculares_trigesimo_orden"),
    "af_e dunham": ("niveles_moleculares_trigesimo_orden"),
    "trigesimoprimer orden molecular": ("niveles_moleculares_trigesimoprimer_orden"),
    "ag_e dunham": ("niveles_moleculares_trigesimoprimer_orden"),
    "trigesimosegundo orden molecular": ("niveles_moleculares_trigesimosegundo_orden"),
    "ah_e dunham": ("niveles_moleculares_trigesimosegundo_orden"),
    "trigesimotercer orden molecular": ("niveles_moleculares_trigesimotercer_orden"),
    "ai_e dunham": ("niveles_moleculares_trigesimotercer_orden"),
    "trigesimocuartos orden molecular": ("niveles_moleculares_trigesimocuartos_orden"),
    "aj_e dunham": ("niveles_moleculares_trigesimocuartos_orden"),
    "trigesimoquintos orden molecular": ("niveles_moleculares_trigesimoquintos_orden"),
    "ak_e dunham": ("niveles_moleculares_trigesimoquintos_orden"),
    "trigesimosextos orden molecular": ("niveles_moleculares_trigesimosextos_orden"),
    "al_e dunham": ("niveles_moleculares_trigesimosextos_orden"),
    "trigesimoseptimos orden molecular": ("niveles_moleculares_trigesimoseptimos_orden"),
    "am_e dunham": ("niveles_moleculares_trigesimoseptimos_orden"),
    "trigesimoctavos orden molecular": ("niveles_moleculares_trigesimoctavos_orden"),
    "an_e dunham": ("niveles_moleculares_trigesimoctavos_orden"),
    "trigesimonovenos orden molecular": ("niveles_moleculares_trigesimonovenos_orden"),
    "ao_e dunham": ("niveles_moleculares_trigesimonovenos_orden"),
    "cuadragesimos orden molecular": ("niveles_moleculares_cuadragesimos_orden"),
    "ap_e dunham": ("niveles_moleculares_cuadragesimos_orden"),
    "cuadragesimoprimer orden molecular": ("niveles_moleculares_cuadragesimoprimer_orden"),
    "aq_e dunham": ("niveles_moleculares_cuadragesimoprimer_orden"),
    "cuadragesimosegundos orden molecular": ("niveles_moleculares_cuadragesimosegundos_orden"),
    "ar_e dunham": ("niveles_moleculares_cuadragesimosegundos_orden"),
    "cuadragesimotercer orden molecular": ("niveles_moleculares_cuadragesimotercer_orden"),
    "as_e dunham": ("niveles_moleculares_cuadragesimotercer_orden"),
    "cuadragesimocuartos orden molecular": ("niveles_moleculares_cuadragesimocuartos_orden"),
    "at_e dunham": ("niveles_moleculares_cuadragesimocuartos_orden"),
    "cuadragesimoquintos orden molecular": ("niveles_moleculares_cuadragesimoquintos_orden"),
    "au_e dunham": ("niveles_moleculares_cuadragesimoquintos_orden"),
    "cuadragesimosextos orden molecular": ("niveles_moleculares_cuadragesimosextos_orden"),
    "av_e dunham": ("niveles_moleculares_cuadragesimosextos_orden"),
    "cuadragesimoseptimos orden molecular": ("niveles_moleculares_cuadragesimoseptimos_orden"),
    "aw_e dunham": ("niveles_moleculares_cuadragesimoseptimos_orden"),
    "cuadragesimoctavos orden molecular": ("niveles_moleculares_cuadragesimoctavos_orden"),
    "ax_e dunham": ("niveles_moleculares_cuadragesimoctavos_orden"),
    "cuadragesimonovenos orden molecular": ("niveles_moleculares_cuadragesimonovenos_orden"),
    "ay_e dunham": ("niveles_moleculares_cuadragesimonovenos_orden"),
    "quincuagesimos orden molecular": ("niveles_moleculares_quincuagesimos_orden"),
    "az_e dunham": ("niveles_moleculares_quincuagesimos_orden"),
    "quincuagesimoprimer orden molecular": ("niveles_moleculares_quincuagesimoprimer_orden"),
    "ba_e dunham": ("niveles_moleculares_quincuagesimoprimer_orden"),
    "quincuagesimosegundos orden molecular": ("niveles_moleculares_quincuagesimosegundos_orden"),
    "bb_e dunham": ("niveles_moleculares_quincuagesimosegundos_orden"),
    "quincuagesimotercer orden molecular": ("niveles_moleculares_quincuagesimotercer_orden"),
    "bc_e dunham": ("niveles_moleculares_quincuagesimotercer_orden"),
    "quincuagesimocuartos orden molecular": ("niveles_moleculares_quincuagesimocuartos_orden"),
    "bd_e dunham": ("niveles_moleculares_quincuagesimocuartos_orden"),
    "quincuagesimoquintos orden molecular": ("niveles_moleculares_quincuagesimoquintos_orden"),
    "be_e dunham": ("niveles_moleculares_quincuagesimoquintos_orden"),
    "quincuagesimosextos orden molecular": ("niveles_moleculares_quincuagesimosextos_orden"),
    "bf_e dunham": ("niveles_moleculares_quincuagesimosextos_orden"),
    "quincuagesimoseptimos orden molecular": ("niveles_moleculares_quincuagesimoseptimos_orden"),
    "bg_e dunham": ("niveles_moleculares_quincuagesimoseptimos_orden"),
    "quincuagesimoctavos orden molecular": ("niveles_moleculares_quincuagesimoctavos_orden"),
    "bh_e dunham": ("niveles_moleculares_quincuagesimoctavos_orden"),
    "quincuagesimonovenos orden molecular": ("niveles_moleculares_quincuagesimonovenos_orden"),
    "bi_e dunham": ("niveles_moleculares_quincuagesimonovenos_orden"),
    "sexagesimos orden molecular": ("niveles_moleculares_sexagesimos_orden"),
    "bj_e dunham": ("niveles_moleculares_sexagesimos_orden"),
    "sexagesimoprimer orden molecular": ("niveles_moleculares_sexagesimoprimer_orden"),
    "bk_e dunham": ("niveles_moleculares_sexagesimoprimer_orden"),
    "sexagesimosegundos orden molecular": ("niveles_moleculares_sexagesimosegundos_orden"),
    "bl_e dunham": ("niveles_moleculares_sexagesimosegundos_orden"),
    "sistema de tres estados": ("sistema_tres_niveles_cuantico",),
    "n niveles": ("sistema_n_niveles_cuantico",),
    "sistema de n niveles": ("sistema_n_niveles_cuantico",),
    "creacion de particulas": ("colision_relativista_creacion",),
    "colision inelastica relativista": ("colision_relativista_creacion",),
    "multicuerpo": ("colision_relativista_multicuerpo",),
    "varios cuerpos": ("colision_relativista_multicuerpo",),
    "preisach": ("histeresis_play_preisach_elemental",),
    "histeresis microscopica": ("histeresis_play_preisach_elemental",),
    "acoplamiento vibrot": ("niveles_moleculares_acoplados",),
    "seccion eficaz": ("secciones_eficaces_reaccion",),
    "camino libre medio": ("secciones_eficaces_reaccion",),
    "anarmonicidad": ("niveles_moleculares_anarmonicos",),
    "operadores escalera": ("operadores_escalera_armonico",),
    "conmutador": ("operadores_escalera_armonico",),
    "distorsion centrifuga": ("niveles_moleculares_distorsion_centrifuga",),
    "orden superior molecular": ("niveles_moleculares_orden_superior",),
    "y_e": ("niveles_moleculares_orden_superior",),
    "dinamica inversa": ("dinamica_inversa_fuerza_variable", "dinamica_inversa_analitica"),
    "inversa analitica": ("dinamica_inversa_analitica",),
    "polinomio de posicion": ("dinamica_inversa_analitica",),
    "fuerza variable": ("dinamica_inversa_fuerza_variable",),
    "seidel desde superficies": ("seidel_desde_traza_paraxial",),
    "sumas de seidel": ("seidel_desde_traza_paraxial",),
    "seidel desde geometria": ("seidel_desde_geometria",),
    "stop desplazado": ("seidel_con_stop_desplazado",),
    "correccion de stop": ("seidel_con_stop_desplazado",),
    "posicion del stop": ("seidel_stop_desde_posicion",),
    "epsilon de stop": ("seidel_stop_desde_posicion",),
    "trazado exacto": ("trazado_optico_completo",),
    "rayo marginal": ("trazado_optico_completo",),
    "colision relativista": ("colision_relativista_conservacion",),
    "espectro acustico": ("espectro_ruido_acustico",),
    "espectro de ruido": ("espectro_ruido_acustico",),
    "plasticidad": ("plasticidad_endurecimiento_puntos",),
    "endurecimiento": ("plasticidad_endurecimiento_puntos",),
    "aberracion cromatica": ("aberracion_cromatica_lente",),
    "condiciones de contorno": ("verificacion_contorno_interfaz",),
    "campo cercano": ("campo_cercano_lejano_dipolo",),
    "campo lejano": ("campo_cercano_lejano_dipolo",),
    "transmisibilidad": ("transmisibilidad_vibracion",),
    "membrana circular": ("membrana_circular_modos",),
    "volumen de control": ("balance_volumen_control",),
    "numeros adimensionales": ("numeros_adimensionales",),
    "tensor de tensiones": ("tensor_tensiones_2d",),
    "von mises": ("tensor_tensiones_2d",),
    "coeficiente hall": ("transporte_semiconductor_canonico",),
    "movilidad": ("transporte_semiconductor_canonico",),
    "union pn": ("union_pn_canonica",),
    "heterounion": ("heterounion_bandas",),
    "recombinacion": ("recombinacion_srh",),
    "barrera schottky": ("contacto_metal_semiconductor",),
    "dispersion modal": ("fibra_dispersion_modal",),
    "dispersion cromatica": ("fibra_dispersion_modal",),
    "enlace optico": ("enlace_optico_modulado",),
    "presupuesto de potencia optico": ("enlace_optico_modulado",),
    "equilibrio de particula": ("equilibrio_general_2d",),
    "tensor de inercia": ("tensor_inercia_rotacion_3d",),
    "fuerza hidrostatica": ("fuerza_hidrostatica_plana",),
    "perdida de carga": ("perdida_carga_darcy",),
    "coeficiente de poisson": ("elasticidad_poisson_corte",),
    "destruccion de exergia": ("destruccion_exergia_proceso",),
    "ciclo brayton": ("ciclos_termicos_avanzados",),
    "intercambiador de calor": ("intercambiador_calor_ntu",),
    "dispersion en una viga": ("ondas_dispersion_viga",),
    "potencia acustica": ("acustica_potencia_directividad",),
    "microscopio": ("instrumentos_opticos_aumentos",),
    "telescopio": ("instrumentos_opticos_aumentos",),
    "superconductor": ("superconductor_criticos",),
    "mareas": ("mareas_potencial_efectivo",),
    "calor latente": ("cambio_fase_energia",),
    "radio de giro": ("rotacion_radio_variable",),
    "reduce el radio": ("rotacion_radio_variable",),
    "reduciendo el radio": ("rotacion_radio_variable",),
    "radio variable": ("rotacion_radio_variable",),
    "acerca los brazos": ("rotacion_radio_variable",),
    "momento de inercia": ("momento_inercia_geometrias", "teorema_steiner"),
    "choque elastico": ("colision_dos_cuerpos_1d",),
    "colision elastica": ("colision_dos_cuerpos_1d",),
    "efecto doppler": ("calculadora_doppler_acustic",),
    "doppler": ("calculadora_doppler_acustic",),
    "cuerda vibrante": ("calculadora_ona_mecanica_corda",),
    "tubos sonoros": ("calculadora_ones_estacionaries_tubs",),
    "decibelios": ("calculadora_acustica_i_decibels",),
    "equilibrio termico": ("equilibrio_termico_contacto",),
    "principio cero": ("equilibrio_termico_contacto",),
    "conduccion termica": ("conduccion_termica_fourier",),
    "plano inclinado": ("rodadura_plano_inclinado",),
    "ciclo otto": ("ciclo_otto",),
    "ciclo carnot": ("ciclo_carnot",),
    "ciclo diesel": ("ciclos_termicos_avanzados", "calculadora_termodinamica_processos_cicles_general"),
    "entropia de boltzmann": ("entropia_boltzmann",),
    "entropia": ("variacion_entropia_gas_ideal",),
    "maxwell-boltzmann": ("distribucion_maxwell_boltzmann_velocidades",),
    "atmosfera barometrica": ("atmosfera_barometrica_distribucion",),
    "gas ideal": ("gas_ideal_estado",),
    "ley de los gases": ("gas_ideal_estado",),
    "efecto fotoelectrico": ("calculadora_efecte_fotoelectric_compton",),
    "fotoelectrico": ("calculadora_efecte_fotoelectric_compton",),
    "compton": ("calculadora_efecte_fotoelectric_compton",),
    "cuerpo negro": ("calculadora_radiacio_cos_negre_planck",),
    "stefan-boltzmann": ("radiacion_stefan_boltzmann",),
    "ley de wien": ("ley_desplazamiento_wien",),
    "schrodinger": ("calculadora_schrodinger_pou_i_tunel",),
    "efecto tunel": ("calculadora_schrodinger_pou_i_tunel",),
    "pozo infinito": ("calculadora_schrodinger_pou_i_tunel",),
    "pozo de potencial": ("analisis_pozo_potencial_1d",),
    "semiconductor": ("calculadora_semiconductors_fermi_i_dopatge",),
    "nivel de fermi": ("calculadora_semiconductors_fermi_i_dopatge",),
    "fuerza de lorentz": ("forca_lorentz_particula_i_fil",),
    "selector de velocidades de wien": ("selector_velocitats_wien",),
    "ciclotron": ("ciclotro_energia_i_frequencia",),
    "efecto hall": ("moment_dipolar_magnetic_i_efecte_hall",),
    "ley de faraday": ("llei_faraday_camp_induit_no_conservatiu",),
    "fem inducida": ("llei_faraday_camp_induit_no_conservatiu",),
    "varilla movil": ("fem_moviment_vareta_rails_frenat",),
    "railes": ("fem_moviment_vareta_rails_frenat",),
    "autoinduccion": ("autoinduccio_geometries_canoniques",),
    "inductancia mutua": ("inductancia_mutua_solenoides",),
    "circuito rl": ("transitori_circuit_rl_i_superconductivitat",),
    "corriente de desplazamiento": ("corrent_desplacament_camp_induit_condensador",),
    "vector de poynting": ("vector_poynting_i_intensitat",),
    "presion de radiacion": ("pressio_radiacio_i_propulsio_fotonica",),
    "dipolo": ("dipol_electric_eixos",),
    "condensador": ("capacitat_geometries_fonamentals",),
    "ley de kirchhoff": ("lleis_kirchhoff_malles_nusos",),
    "circuito rc": ("transitori_circuit_rc_carrega_descarrega",),
    "galvanometro": ("adaptacio_galvanometre_amperimetre_voltimetre",),
    "ley de snell": ("calculadora_snell_reflexio_total",),
    "reflexion total": ("calculadora_snell_reflexio_total",),
    "lente delgada": ("calculadora_lents_primes_i_dioptres",),
    "matriz abcd": ("calculadora_optica_matricial_abcd",),
    "experimento de young": ("calculadora_interferencia_young_films",),
    "young": ("calculadora_interferencia_young_films",),
    "difraccion": ("calculadora_difraccio_fraunhofer_i_xarxes",),
    "ley de malus": ("calculadora_polaritzacio_malus_brewster",),
    "brewster": ("calculadora_polaritzacio_malus_brewster",),
    "tiro parabolico": ("calculadora_cinematica_mru_mrua_parabolico",),
    "movimiento circular uniforme": ("calculadora_moviment_circular_mcu_mcua",),
    "maniobra de hohmann": ("calculadora_maniobres_hohmann",),
    "hohmann": ("calculadora_maniobres_hohmann",),
    "kepler": ("calculadora_gravitacio_kepler_orbites",),
    "efecto bernoulli": ("calculadora_hidrodinamica_bernoulli_poiseuille",),
    "principio de arquimedes": ("calculadora_hidrostatica_arquimedes",),
    "dilatacion del tiempo": ("calculadora_fisica_relativista_especial",),
    "relatividad especial": ("calculadora_fisica_relativista_especial",),
    "semidesintegracion": ("calculadora_fisica_nuclear_i_particules",),
    "defecto de masa": ("calculadora_fisica_nuclear_i_particules",),
    "propagacion de errores": ("propagacion_errores",),
    "oscilador armonico": ("oscilador_armonico_simple",),
    "oscilador amortiguado": ("oscilador_amortiguado",),
    "oscilador forzado": ("oscilador_forzado_estacionario",),
    "muelle": ("oscilador_armonico_simple",),
    "spring": ("oscilador_armonico_simple",),
    "friccion viscosa": ("friccion_viscosa_1d",),
    "radar": ("radar_pulsat_abast_atenuacio_i_ambiguitat",),
    "guia de ondas": ("calculadora_guia_ones_rectangular_i_slab",),
    "medios con perdidas": ("calculadora_medis_amb_perdues_general",),
}
# Siglas en mayusculas sobre el texto original (MAS tambien es "mas" en minuscula).
ACRONIMOS: dict[str, tuple[str, ...]] = {
    "MAS": ("oscilador_armonico_simple",),
    "MCU": ("calculadora_moviment_circular_mcu_mcua",),
    "MCUA": ("calculadora_moviment_circular_mcu_mcua",),
    "MRU": ("calculadora_cinematica_mru_mrua_parabolico",),
    "MRUA": ("calculadora_cinematica_mru_mrua_parabolico",),
}

# Sinonimos ES/CA/EN (token normalizado -> canonico).
_SINONIMOS: dict[str, str] = {
    "massa": "masa", "mass": "masa",
    "velocitat": "velocidad", "velocity": "velocidad", "speed": "velocidad",
    "rapideza": "velocidad",
    "forca": "fuerza", "force": "fuerza",
    "energy": "energia",
    "frequencia": "frecuencia", "frequency": "frecuencia",
    "alcada": "altura", "height": "altura",
    "llargada": "longitud", "length": "longitud",
    "temps": "tiempo", "time": "tiempo",
    "corrent": "corriente", "current": "corriente",
    "carrega": "carga", "charge": "carga",
    "tensio": "tension", "voltage": "tension",
    "ressort": "muelle", "spring": "muelle", "molla": "muelle",
    "pendol": "pendulo", "pendulum": "pendulo",
    "aceleracio": "aceleracion", "acceleration": "aceleracion",
    "gravetat": "gravedad", "gravity": "gravedad",
    "pressio": "presion", "pressure": "presion",
    "volum": "volumen", "volume": "volumen",
    "densitat": "densidad", "density": "densidad",
    "rotacio": "rotacion", "rotation": "rotacion",
    "potencia": "potencia", "power": "potencia",
}

# Palabra de contexto -> fragmentos de clave que puede identificar.
_ALIAS_CLAVE: dict[str, frozenset[str]] = {
    w: frozenset(v.split())
    for w, v in {
        "masa": "m masa", "velocidad": "v v0 velocidad", "rapidez": "v v0",
        "angulo": "angulo theta", "ancho": "ancho", "altura": "altura h v0",
        "nivel": "nivel", "barrera": "barrera v0", "energia": "e energia",
        "particula": "particula", "radio": "radio r", "tiempo": "tiempo t",
        "periodo": "periodo t", "corriente": "i corriente", "carga": "q carga",
        "frecuencia": "frecuencia f", "longitud": "longitud l",
        "densidad": "densidad rho", "temperatura": "temperatura t",
        "maxima": "v0 max", "maximo": "v0 max", "minima": "min",
        "aceleracion": "a a0 aceleracion", "volumen": "volumen v",
        "presion": "presion p", "compresion": "compresion r",
        "rigidez": "k", "constante": "k", "calor": "q calor",
        "gravedad": "g gravedad", "fuerza": "f fuerza",
        "max": "v0 max v", "vmax": "v0", "omega": "omega0 omega",
    }.items()
}

_GRUPOS: dict[str, dict[str, float]] = {
    "longitud": {"m": 1.0, "cm": 0.01, "mm": 0.001, "nm": 1e-9, "um": 1e-6, "µm": 1e-6, "km": 1000.0},
    "masa": {"kg": 1.0, "g": 1e-3, "mg": 1e-6},
    "tiempo": {"s": 1.0, "min": 60.0, "h": 3600.0},
    "velocidad": {"m/s": 1.0, "km/h": 1.0 / 3.6, "cm/s": 0.01},
    "aceleracion": {"m/s2": 1.0, "cm/s2": 0.01},
    "vel_angular": {"rad/s": 1.0, "rpm": 2.0 * math.pi / 60.0, "rev/s": 2.0 * math.pi},
    "acel_angular": {"rad/s2": 1.0},
    "energia": {"j": 1.0, "ev": 1.602176634e-19, "kev": 1.602176634e-16},
    "angulo": {"rad": 1.0, "deg": math.pi / 180.0, "grados": math.pi / 180.0, "grado": math.pi / 180.0},
    "fuerza": {"n": 1.0, "kn": 1000.0},
    "potencia": {"w": 1.0, "kw": 1000.0},
    "presion": {"pa": 1.0, "kpa": 1000.0, "mpa": 1e6, "atm": 101325.0, "bar": 1e5, "mbar": 100.0},
    "volumen": {"m3": 1.0, "l": 1e-3, "ml": 1e-6, "cm3": 1e-6},
    "temperatura": {"k": 1.0},
    "densidad": {"kg/m3": 1.0, "g/cm3": 1000.0},
    "corriente": {"a": 1.0, "ma": 1e-3},
    "carga": {"c": 1.0},
    "frecuencia": {"hz": 1.0, "khz": 1e3, "mhz": 1e6, "ghz": 1e9},
}
_COMPOSITE: dict[str, str] = {
    "m/s": "velocidad", "km/h": "velocidad", "rad/s": "vel_angular",
    "m/s2": "aceleracion", "rad/s2": "acel_angular", "kg/m3": "densidad",
}
_CLAVE_IMPLICITA: dict[str, tuple[str, ...]] = {
    "v": ("volumen", "velocidad"), "t": ("tiempo", "temperatura"),
    "p": ("presion",), "m": ("masa", "longitud"), "f": ("fuerza", "frecuencia"),
    "q": ("carga", "energia"), "a": ("aceleracion",), "g": ("aceleracion",),
    "e": ("energia",), "i": ("corriente",), "n": ("fuerza",),
}
_UNIDAD_ALT = (
    r"km/h|m/s2|m/s\^2|m/s|cm/s2|cm/s|rad/s2|rad/s|rev/s|rpm|kg/m3|g/cm3|"
    r"nm|µm|um|mm|cm3|cm|km|kg|mg|"
    r"kev|ev|kj|kn|kw|kpa|mpa|kv|mhz|khz|mb|mbar|atm|bar|"
    r"sec|segundos?|minutos?|horas?|litros?|metros?|kilogramos?|gramos?|"
    r"grados?\s+cent[ií]grados?|grados?|cent[ií]grados?|kelvin|"
    r"hz|rad|deg|min|°c|°|%|ml|"
    r"pa|atm|bar|"
    r"[a-z]"
)
_NUM_RE = re.compile(
    r"(?<![\w])(?:(?P<fa>\d+)\s*/\s*(?P<fb>\d+)"
    r"|(?P<thou>\d{1,3}(?:\.\d{3})+(?:,\d+)?)"
    r"|(?P<num>[-+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][-+]?\d+)?))"
    r"(?:\s*(?P<unit>" + _UNIDAD_ALT + r")(?![a-záéíóúü]))?",
    re.IGNORECASE,
)
_NUM_WORDS: dict[str, float] = {
    "cero": 0, "uno": 1, "una": 1, "un": 1, "u": 1, "dos": 2, "tres": 3,
    "cuatro": 4, "quatre": 4, "cinco": 5, "cinc": 5, "seis": 6, "sis": 6,
    "siete": 7, "set": 7, "ocho": 8, "vuit": 8, "nueve": 9, "nou": 9,
    "diez": 10, "deu": 10, "once": 11, "doce": 12, "dotze": 12, "catorce": 14,
    "quince": 15, "quinze": 15, "veinte": 20, "vint": 20, "cien": 100,
    "cent": 100, "medio": 0.5, "media": 0.5, "mitja": 0.5, "half": 0.5,
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12,
    "fifteen": 15, "twenty": 20, "hundred": 100,
}
_WORDNUM_RE = re.compile(
    r"\b(" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")\b"
    r"(?:\s*(?P<unit>" + _UNIDAD_ALT + r")(?![a-záéíóúü]))?",
    re.IGNORECASE,
)
_UNIDAD_WORD: dict[str, str] = {
    "segundo": "s", "segundos": "s", "sec": "s",
    "minuto": "min", "minutos": "min", "hora": "h", "horas": "h",
    "litro": "l", "litros": "l", "metro": "m", "metros": "m",
    "kilogramo": "kg", "kilogramos": "kg", "gramo": "g", "gramos": "g",
}
_APARTADO_RE = re.compile(
    r"(?:^|\n|\.\s+)(?:\(\s*([a-d])\s*\)|apartado\s+([a-d])\b|([A-D])\s*[\)\.]|(\d+)\s*[\)\.])\s+",
    re.IGNORECASE,
)
_SELECTOR_FRASES: dict[str, tuple[str, ...]] = {
    "mcua": ("uniformemente acelerado", "aceleracion angular"),
    "mcu": ("movimiento circular uniforme ",),
}
_STEM_SUF = (
    "aciones", "acion", "amiento", "idades", "idad", "mente", "ando", "iendo",
    "ados", "adas", "ado", "ada", "idos", "idas", "ido", "ida",
    "es", "os", "as", "o", "a", "e",
)


_GREEK = {
    "Ω": "ohm ", "ω": "omega ", "θ": "theta ", "Θ": "theta ",
    "λ": "lambda ", "Λ": "lambda ", "π": "pi ", "Π": "pi ",
    "Δ": "delta ", "δ": "delta ", "α": "alfa ", "β": "beta ",
    "γ": "gamma ", "μ": "mu ", "ρ": "rho ", "φ": "phi ", "τ": "tau ",
    "²": "2", "³": "3", "¹": "1", "₀": "0", "₁": "1", "₂": "2", "₃": "3",
    "⁻": "-", "−": "-",
}


def _normalizar(texto: str) -> str:
    descomp = unicodedata.normalize("NFKD", texto)
    sin = "".join(c for c in descomp if not unicodedata.combining(c))
    for simbolo, nombre in _GREEK.items():
        sin = sin.replace(simbolo, nombre)
    sin = re.sub(r"(?<=\d)\s*[×x]\s*10\s*\^?\s*(-?\d+)", r"e\1", sin)
    return sin.lower()


def _stem(tok: str) -> str:
    if len(tok) <= 4:
        return tok
    for suf in _STEM_SUF:
        if tok.endswith(suf) and len(tok) - len(suf) >= 3:
            return tok[: -len(suf)]
    return tok


def _canon_token(tok: str) -> str:
    return _stem(_SINONIMOS[tok] if tok in _SINONIMOS else tok)


_ALIAS_CLAVE_CANON: dict[str, frozenset[str]] = {
    _canon_token(k): frozenset(_canon_token(f) for f in v)
    for k, v in _ALIAS_CLAVE.items()
}


def _tokens(texto: str) -> set[str]:
    return {
        _canon_token(t)
        for t in re.findall(r"[a-z0-9]+", _normalizar(texto))
        if len(t) >= 2 and t not in _STOP
    }


def _texto_canonico(texto: str) -> str:
    normal = _normalizar(texto)
    return re.sub(
        r"[a-z0-9]+",
        lambda m: _SINONIMOS[m.group(0)] if m.group(0) in _SINONIMOS else m.group(0),
        normal,
    )


@dataclass(frozen=True)
class Sugerencia:
    operacion: str
    puntuacion: int
    terminos: tuple[str, ...]


@dataclass(frozen=True)
class Extraccion:
    entrada: dict
    faltantes: tuple[str, ...]
    sin_asignar: tuple[str, ...]
    puntuacion: int = 0


@dataclass(frozen=True)
class BorradorEnunciado:
    candidatos: tuple[Sugerencia, ...]
    operacion: str | None
    entrada_extraida: dict
    faltantes: tuple[str, ...]
    sin_asignar: tuple[str, ...]
    puntuacion_extraccion: int = 0
    apartados: tuple[tuple[str, "Sugerencia | None"], ...] = ()


_INDICE: dict[str, tuple[set[str], set[str], set[str], set[str]]] | None = None
_DF: dict[str, int] = {}


def _indice() -> dict[str, tuple[set[str], set[str], set[str], set[str]]]:
    global _INDICE, _DF
    if _INDICE is not None:
        return _INDICE
    indice = {}
    df: dict[str, int] = {}
    for op, fn in OPERACIONES.items():
        id_tok = {_canon_token(t) for t in op.split("_")}
        mod_tok = {_canon_token(t) for t in fn.__module__.rsplit(".", 1)[-1].split("_")}
        doc_tok = {t for t in _tokens(fn.__doc__ or "") if len(t) >= 4}
        plantilla = MUESTRAS[op] if op in MUESTRAS else {}
        key_tok = {_canon_token(t) for clave in plantilla for t in clave.lower().split("_")}
        indice[op] = (id_tok, mod_tok, doc_tok, key_tok)
        for tok in id_tok | mod_tok | doc_tok | key_tok:
            df[tok] = df[tok] + 1 if tok in df else 1
    _INDICE = indice
    _DF = df
    return indice


def _factor_idf(tok: str) -> float:
    n = _DF[tok] if tok in _DF else 0
    if n <= 3:
        return 1.5
    if n <= 10:
        return 1.0
    if n <= 40:
        return 0.6
    if n <= 100:
        return 0.35
    return 0.15


def recomendar_operaciones(texto: str, limite: int = 5) -> tuple[Sugerencia, ...]:
    """Operaciones que mejor casan con el texto, de mayor a menor puntuacion."""
    if not texto or not texto.strip() or limite <= 0:
        return ()
    canon = _texto_canonico(texto)
    consulta = _tokens(texto)
    puntuaciones: dict[str, float] = {}
    terminos: dict[str, set[str]] = {}

    def suma(op: str, puntos: float, termino: str) -> None:
        if op in OPERACIONES:
            puntuaciones[op] = puntuaciones[op] + puntos if op in puntuaciones else puntos
            terminos.setdefault(op, set()).add(termino)

    for frase, ops in ALIAS.items():
        if re.search(r"\b" + re.escape(frase) + r"\b", canon):
            for op in ops:
                suma(op, 10 + 2 * len(frase.split()), frase)
    for sigla, ops in ACRONIMOS.items():
        if re.search(r"\b" + sigla + r"\b", texto):
            for op in ops:
                suma(op, 16, sigla)

    indice = _indice()
    for op, (id_tok, mod_tok, doc_tok, key_tok) in indice.items():
        total = 0.0
        ganadores: set[str] = set()
        for tok in consulta:
            peso = 0.0
            if tok in id_tok:
                peso = 3.0
            elif tok in mod_tok or tok in key_tok:
                peso = 2.0
            elif tok in doc_tok:
                peso = 1.0
            if peso:
                total += peso * _factor_idf(tok)
                ganadores.add(tok)
        if total:
            suma(op, total, " ".join(sorted(ganadores)))

    ordenadas = sorted(puntuaciones.items(), key=lambda kv: (-kv[1], kv[0]))
    return tuple(
        Sugerencia(op, int(round(pts)), tuple(sorted(terminos[op])))
        for op, pts in ordenadas[:limite]
    )


def recomendar_por_apartados(texto: str) -> tuple[tuple[str, "Sugerencia | None"], ...]:
    """Sugerencia por apartado (a)/(b)/(c)...; () si no hay marcas claras."""
    if not texto:
        return ()
    marcas = list(_APARTADO_RE.finditer(texto))
    if len(marcas) < 2:
        return ()
    salida = []
    for i, m in enumerate(marcas):
        etiqueta = (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "").lower()
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        seg = texto[m.end():fin]
        sug = recomendar_operaciones(seg, limite=1)
        salida.append((etiqueta, sug[0] if sug else None))
    return tuple(salida)


def _unidad_clave(clave: str) -> tuple[str, str, int] | None:
    """(unidad, grupo, n_trozos) de la unidad de una clave, o None."""
    partes = clave.lower().split("_")
    if len(partes) >= 2:
        compuesta = partes[-2] + "/" + partes[-1]
        if compuesta in _COMPOSITE:
            return compuesta, _COMPOSITE[compuesta], 2
    if len(partes) >= 2:
        suf = partes[-1]
        for grupo, unidades in _GRUPOS.items():
            if suf in unidades:
                return suf, grupo, 1
    return None


def _expandir(tokens: set[str]) -> set[str]:
    expandido = set(tokens)
    for tok in tokens:
        pref = re.match(r"[a-z]+", tok)
        if pref and pref.group(0) != tok:
            expandido.add(pref.group(0))
    return expandido


def _nivel_contexto(clave: str, contexto: set[str]) -> int:
    """2 = todos los tokens de la clave en el contexto; 1 = alias parcial; 0 = nada."""
    info = _unidad_clave(clave)
    trozos = {_canon_token(t) for t in clave.lower().split("_")}
    if info:
        for t in clave.lower().split("_")[-info[2]:]:
            trozos.discard(_canon_token(t))
    ctx = _expandir({_canon_token(p) for p in contexto})
    if trozos and trozos <= ctx:
        return 2
    for palabra in ctx:
        fragmentos = _ALIAS_CLAVE_CANON[palabra] if palabra in _ALIAS_CLAVE_CANON else ()
        for frag in fragmentos:
            cfrag = _canon_token(frag)
            if cfrag == clave.lower() or cfrag in trozos or clave.lower().startswith(cfrag + "_"):
                return 1
    return 0


@dataclass
class _Candidato:
    texto: str
    valor: float
    unidad: str
    contexto: set[str]
    palabras: tuple[str, ...]
    inicio: int = 0


def _normaliza_unidad(unidad_raw: str) -> str:
    u = unidad_raw.strip().lower().replace("^", "").replace("²", "2")
    if u in ("°c", "centigrados", "centigrado", "celsius") or u.startswith("grados cent"):
        return "°c"
    if u in _UNIDAD_WORD:
        return _UNIDAD_WORD[u]
    if u in ("um", "µm", "micrometro", "micrometros"):
        return "um"
    if u in ("°", "grado", "grados"):
        return "deg"
    if u == "litro" or u.startswith("litro"):
        return "l"
    return u


def _contexto_de(texto: str, inicio: int) -> tuple[set[str], tuple[str, ...]]:
    palabras = tuple(re.findall(r"[a-z0-9]+", _normalizar(texto[:inicio])))
    ctx = {p for p in palabras[-10:] if p not in _STOP}
    return ctx, palabras[-6:]


def _candidatos(texto: str) -> list[_Candidato]:
    normal = _APARTADO_RE.sub("\n", _normalizar(texto))
    salida: list[_Candidato] = []
    for m in _NUM_RE.finditer(normal):
        try:
            if m.group("fa") is not None:
                den = int(m.group("fb"))
                if den == 0:
                    continue
                valor = int(m.group("fa")) / den
            elif m.group("thou") is not None:
                valor = float(m.group("thou").replace(".", "").replace(",", "."))
            else:
                valor = float(m.group("num").replace(",", "."))
        except ValueError:
            continue
        unidad_raw = m.group("unit") or ""
        unidad = "" if unidad_raw.strip() == "a" else _normaliza_unidad(unidad_raw)
        ctx, palabras = _contexto_de(normal, m.start())
        salida.append(_Candidato(m.group(0).strip(), valor, unidad, ctx, palabras, m.start()))
    for m in _WORDNUM_RE.finditer(normal):
        palabra = m.group(1)
        unidad_raw = m.group("unit") or ""
        unidad = "" if unidad_raw.strip() == "a" else _normaliza_unidad(unidad_raw)
        if palabra in ("un", "una", "u") and not unidad:
            continue  # articulo, no numero
        ctx, palabras = _contexto_de(normal, m.start())
        salida.append(_Candidato(m.group(0).strip(), _NUM_WORDS[palabra], unidad, ctx, palabras, m.start()))
    for m in re.finditer(r"\bpi(?:\s*/\s*(\d+))?(?:\s*(?P<unit>" + _UNIDAD_ALT + r")(?![a-z]))?", normal):
        den = int(m.group(1)) if m.group(1) else 1
        if den == 0:
            continue
        unidad_raw = m.group("unit") or ""
        unidad = "" if unidad_raw.strip() == "a" else _normaliza_unidad(unidad_raw)
        ctx, palabras = _contexto_de(normal, m.start())
        salida.append(_Candidato(m.group(0).strip(), math.pi / den, unidad, ctx, palabras, m.start()))
    spans_pi = [(c.inicio, c.inicio + len(c.texto)) for c in salida if c.texto.startswith("pi")]
    if spans_pi:
        salida = [
            c for c in salida
            if c.texto.startswith("pi") or not any(a <= c.inicio < b for a, b in spans_pi)
        ]
    salida.sort(key=lambda c: c.inicio)
    return salida


def extraer_datos(texto: str, operacion: str) -> Extraccion:
    """Asigna numeros del texto a las claves de la muestra de `operacion`."""
    if operacion not in MUESTRAS:
        raise ValueError(f"operacion no registrada o sin muestra: {operacion}")
    plantilla = MUESTRAS[operacion]
    candidatos = _candidatos(texto)
    pares: list[tuple[int, int, str, float]] = []
    for idx, cand in enumerate(candidatos):
        grupo_cand: str | None = None
        factor_cand = 1.0
        if cand.unidad == "°c":
            grupo_cand = "temperatura"
        elif cand.unidad:
            for gid, unidades in _GRUPOS.items():
                if cand.unidad in unidades:
                    grupo_cand = gid
                    factor_cand = unidades[cand.unidad]
                    break
            if grupo_cand is None and cand.unidad not in ("%", "db"):
                continue
        contexto_clave = cand.contexto if cand.unidad else {p for p in cand.palabras[-4:] if p not in _STOP}
        for clave in plantilla:
            nivel = _nivel_contexto(clave, contexto_clave)
            info = _unidad_clave(clave)
            valor = cand.valor
            if cand.unidad:
                if info is not None:
                    unidad_clave, grupo_clave, _n = info
                    if grupo_clave != grupo_cand:
                        continue
                    if cand.unidad == "°c":
                        valor = cand.valor + 273.15
                    else:
                        valor = cand.valor * factor_cand / _GRUPOS[grupo_clave][unidad_clave]
                    puntos = 3 + nivel
                else:
                    implicitos = _CLAVE_IMPLICITA[clave.lower()] if clave.lower() in _CLAVE_IMPLICITA else ()
                    if nivel > 0:
                        puntos = 2 + nivel
                    elif grupo_cand in implicitos:
                        puntos = 3
                    else:
                        continue
                    if grupo_cand in implicitos:
                        if cand.unidad == "°c":
                            valor = cand.valor + 273.15
                        else:
                            valor = cand.valor * factor_cand
            else:
                if nivel == 0:
                    continue
                puntos = 1 + nivel
            digitos = re.findall(r"\d+", clave)
            if digitos and digitos[0] in contexto_clave:
                puntos += 2
            pares.append((puntos, idx, clave, valor))
    pares.sort(key=lambda p: (-p[0], p[1], p[2]))
    entrada: dict[str, float | int] = {}
    usados: set[int] = set()
    puntuacion = 0
    for puntos, idx, clave, valor in pares:
        if idx in usados or clave in entrada:
            continue
        usados.add(idx)
        puntuacion += puntos
        if (clave == "n" or clave.endswith("_n") or "nivel" in clave) and float(valor).is_integer():
            entrada[clave] = int(valor)
        else:
            entrada[clave] = valor
    texto_norm = _normalizar(texto)
    tokens_texto = _tokens(texto)
    for clave, valor_muestra in plantilla.items():
        if clave in entrada or not isinstance(valor_muestra, str):
            continue
        frases = _SELECTOR_FRASES[valor_muestra] if valor_muestra in _SELECTOR_FRASES else ()
        if any(f in texto_norm for f in frases) or all(
            _canon_token(t) in tokens_texto for t in valor_muestra.lower().split("_")
        ):
            entrada[clave] = valor_muestra
            puntuacion += 2
    sin_asignar = tuple(
        f"{c.texto} (contexto: {' '.join(c.palabras)})"
        for i, c in enumerate(candidatos)
        if i not in usados and (c.unidad or c.palabras)
    )
    faltantes = tuple(k for k in plantilla if k not in entrada)
    return Extraccion(entrada, faltantes, sin_asignar, puntuacion)


def proponer_borrador(texto: str, limite: int = 5) -> BorradorEnunciado:
    """Sugerencia elegida reordenando las candidatas por cobertura de extraccion."""
    candidatos = recomendar_operaciones(texto, limite=limite)
    apartados = recomendar_por_apartados(texto)
    if not candidatos:
        return BorradorEnunciado((), None, {}, (), (), 0, apartados)
    mejor: tuple[tuple[int, int, str], str, Extraccion] | None = None
    for sug in candidatos:
        ext = extraer_datos(texto, sug.operacion)
        combinada = sug.puntuacion + ext.puntuacion
        clave_ord = (-combinada, -sug.puntuacion, sug.operacion)
        if mejor is None or clave_ord < mejor[0]:
            mejor = (clave_ord, sug.operacion, ext)
    assert mejor is not None
    ext = mejor[2]
    return BorradorEnunciado(
        candidatos, mejor[1], ext.entrada, ext.faltantes, ext.sin_asignar,
        ext.puntuacion, apartados,
    )


def proponer_borrador_apartados(texto: str) -> tuple[tuple[str, BorradorEnunciado], ...]:
    """Un borrador completo (operacion + datos) por apartado; () si no hay marcas."""
    marcas = list(_APARTADO_RE.finditer(texto))
    if len(marcas) < 2:
        return ()
    salida = []
    for i, m in enumerate(marcas):
        etiqueta = (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "").lower()
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        salida.append((etiqueta, proponer_borrador(texto[m.end():fin])))
    return tuple(salida)
