# SPDX-License-Identifier: MIT
"""Qué esquema corresponde a cada operación y cómo obtenerlo.

El dibujo se genera con los datos del enunciado y los resultados del motor; si la operación no tiene
esquema, o sus datos no admiten uno honesto, no se dibuja nada.
"""

from __future__ import annotations

from typing import Any, Callable

from academic_core.domain.circuits.physics import esquemas_sistemas_opticos as sistemas
from academic_core.domain.circuits.physics import esquemas_ondas_em as em
from academic_core.domain.circuits.physics import esquemas_niveles as niveles
from academic_core.domain.circuits.physics import esquemas_electrico as electrico
from academic_core.domain.circuits.physics import esquemas_particulas as particulas
from academic_core.domain.circuits.physics import esquemas_cuerpos as cuerpos
from academic_core.domain.circuits.physics import esquemas_medios as medios
from academic_core.domain.circuits.physics import esquemas_calculo as calculo
from academic_core.domain.circuits.physics import esquemas_circuitos as circuitos
from academic_core.domain.circuits.physics import esquemas_fluidos as fluidos
from academic_core.domain.circuits.physics import esquemas_materia as materia
from academic_core.domain.circuits.physics import esquemas_mecanica as mecanica
from academic_core.domain.circuits.physics import esquemas_movimiento as movimiento
from academic_core.domain.circuits.physics import esquemas_ondas as ondas
from academic_core.domain.circuits.physics import esquemas_optica as optica
from academic_core.domain.circuits.physics import esquemas_orbitas_iman as iman
from academic_core.domain.circuits.physics import esquemas_termo_campos as termo
from academic_core.domain.circuits.physics import esquemas_variacion as variacion
from academic_core.domain.circuits.physics.esquemas_lienzo import Esquema

ESQUEMAS: dict[str, Callable[[dict[str, Any], dict[str, Any]], Esquema | None]] = {
    "cuna_sin_rozamiento": mecanica.cuna,
    "rodadura_plano_inclinado": mecanica.rodadura,
    "calculadora_dinamica_newton_general": mecanica.plano_dinamica,
    "colision_dos_cuerpos_1d": mecanica.colision_1d,
    "calculadora_sistemes_particules_colisions_general": mecanica.colision_sistemas,
    "choque_con_muelle_1d": mecanica.choque_muelle,
    "calculadora_cinematica_mru_mrua_parabolico": mecanica.parabola,
    "atwood_con_inercia_polea": mecanica.atwood,
    "viga_biapoyada_cargas": mecanica.viga,
    "escalera_apoyada_estatica": mecanica.escalera,
    "equilibrio_general_2d": mecanica.equilibrio,
    "leyes_newton": mecanica.newton,
    "calculadora_moviment_circular_mcu_mcua": mecanica.circular,
    "calculadora_lents_primes_i_dioptres": optica.lente,
    "calculadora_snell_reflexio_total": optica.snell,
    "incidencia_normal_dielectric_reflexio_transmissio": optica.incidencia_normal,
    "balanc_potencia_fem_bateria": circuitos.bateria,
    "maxima_transferencia_potencia": circuitos.maxima_potencia,
    "associacio_resistencies_xarxes": circuitos.resistencias,
    "associacio_condensadors_circuits": circuitos.condensadores,
    "lleis_kirchhoff_malles_nusos": circuitos.kirchhoff,
    "transitori_circuit_rc_carrega_descarrega": circuitos.rc,
    "transitori_circuit_rl_i_superconductivitat": circuitos.rl,
    "ciclo_carnot": termo.carnot_ts,
    "ciclo_otto": termo.otto,
    "proceso_termodinamico": termo.proceso,
    "conduccion_termica_fourier": termo.pared,
    "potencial_sistema_carregues_puntuals": termo.potencial_cargas,
    "multipolos_cargas_puntuales": termo.multipolos,
    "niveles_atomicos_hidrogenoides": termo.hidrogenoide,
    "calculadora_schrodinger_pou_i_tunel": termo.pozo_infinito,
    "oscilador_armonico_simple": ondas.oscilador,
    "oscilador_amortiguado": ondas.amortiguado,
    "calculadora_ones_estacionaries_tubs": ondas.tubo,
    "calculadora_doppler_acustic": ondas.doppler,
    "calculadora_interferencia_young_films": ondas.young,
    "calculadora_difraccio_fraunhofer_i_xarxes": ondas.red,
    "fibra_optica_parametros": ondas.fibra,
    "calculadora_polaritzacio_malus_brewster": ondas.brewster,
    "calculadora_hidrodinamica_bernoulli_poiseuille": fluidos.venturi,
    "calculadora_hidrostatica_arquimedes": fluidos.flotacion,
    "fuerza_hidrostatica_plana": fluidos.compuerta,
    "vasos_comunicantes_estratificados": fluidos.vasos,
    "intercambiador_calor_ntu": fluidos.intercambiador,
    "curva_peraltada_rozamiento": movimiento.peralte,
    "despegue_cupula_esferica": movimiento.cupula,
    "pendulo_vertical_huygens": movimiento.pendulo,
    "friccion_viscosa_1d": movimiento.frenado,
    "cruce_rio_relativo": movimiento.rio,
    "potencial_lennard_jones": movimiento.lennard_jones,
    "tensor_tensiones_2d": movimiento.mohr,
    "calculadora_maniobres_hohmann": iman.hohmann,
    "calculadora_gravitacio_kepler_orbites": iman.kepler,
    "moviment_carrega_camp_magnetic": iman.carga_en_campo,
    "selector_velocitats_wien": iman.selector,
    "espectrometre_masses_separacio_isotops": iman.espectrometro,
    "forca_entre_fils_paral_lels_i_balanca_corrent": iman.hilos,
    "fem_moviment_vareta_rails_frenat": iman.varilla,
    "calculadora_radiacio_cos_negre_planck": materia.cuerpo_negro,
    "fracciones_fase_palanca": materia.palanca,
    "trazado_optico_completo": sistemas.trazado,
    "trazado_optico_asferico": sistemas.trazado,
    "trazado_optico_conico": sistemas.trazado,
    "trazado_optico_skew_3d": sistemas.trazado,
    "epsilon_stop_trazado_exacto": sistemas.trazado,
    "presupuesto_tolerancias_optica": sistemas.trazado,
    "presupuesto_tolerancias_correlacionado": sistemas.trazado,
    "sensibilidad_tolerancias_optica": sistemas.trazado,
    "seidel_desde_geometria": sistemas.seidel,
    "seidel_con_stop_desplazado": sistemas.seidel,
    "seidel_desde_traza_paraxial": sistemas.seidel,
    "seidel_stop_desde_posicion": sistemas.seidel,
    "calculadora_optica_matricial_abcd": sistemas.abcd,
    "aberracion_cromatica_lente": sistemas.aberracion_cromatica,
    "aberracion_esferica_lente": sistemas.aberracion_esferica,
    "calculadora_vibracions_ones_harmonica_optica": sistemas.lente_de_modo,
    "instrumentos_opticos_aumentos": sistemas.telescopio,
    "multiples_reflexions_slab_dielectric": sistemas.lamina,
    "calculadora_medis_estratificats_slabs": sistemas.lamina,
    "guia_canal_efectivo": sistemas.guia_dielectrica,
    "ona_plana_1d_harmonico_medi": em.onda_plana,
    "ona_plana_3d_complexa_transversalitat": em.onda_plana,
    "ona_plana_triada_ortogonal_camp_i_propagacio": em.onda_plana,
    "ona_plana_direccio_arbitraria_i_retards": em.onda_plana,
    "ona_plana_medi_permetivitat_i_potencia_ajustada": em.onda_plana,
    "ona_plana_condicions_contorn_fase_i_polaritzacio": em.onda_plana,
    "ona_electromagnetica_plana_relacions": em.onda_plana,
    "ona_electromagnetica_propagacio_arbitraria": em.onda_plana,
    "reconstruccio_ona_restriccions_geometriches": em.onda_plana,
    "inversio_parametres_ona_plana_i_potencia": em.onda_plana,
    "flux_potencia_superficie_finita_apertura": em.onda_plana,
    "espectre_freq_i_propagacio_medi": em.onda_plana,
    "calculadora_ona_plana_general": em.onda_plana,
    "vector_poynting_i_intensitat": em.onda_plana,
    "profundidad_penetracion_em": em.onda_con_perdidas,
    "calculadora_medis_amb_perdues_general": em.onda_con_perdidas,
    "calculadora_incidencia_oblicua_i_conductors": em.interfaz_oblicua,
    "calculadora_guia_ones_rectangular_i_slab": em.guia_rectangular,
    "triangulacio_radar_directe_i_reflexio_terra": em.radar,
    "oscilador_cuantico_armonico": niveles.oscilador,
    "rotor_rigido_energetico": niveles.rotor,
    "particula_caja_3d": niveles.caja3d,
    "pozo_finito_1d_enlazados": niveles.pozo_finito,
    "sistema_dos_estados_cuantico": niveles.dos_estados,
    "sistema_tres_niveles_cuantico": niveles.dos_estados,
    "sistema_n_niveles_cuantico": niveles.dos_estados,
    "niveles_moleculares_acoplados": niveles.transicion,
    "niveles_moleculares_anarmonicos": niveles.transicion,
    "niveles_moleculares_cuarto_orden": niveles.transicion,
    "niveles_moleculares_distorsion_centrifuga": niveles.transicion,
    "niveles_moleculares_dunham_completo": niveles.transicion,
    "niveles_moleculares_orden_superior": niveles.transicion,
    "niveles_moleculares_quinto_orden": niveles.transicion,
    "niveles_moleculares_rotovibracionales": niveles.transicion,
    "niveles_moleculares_sexto_orden": niveles.transicion,
    "niveles_moleculares_tercer_orden": niveles.transicion,
    "esperanzas_hidrogenoides": niveles.hidrogenoide,
    "operadores_momento_angular": niveles.momento_angular,
    "operadores_escalera_armonico": niveles.escalones,
    "niveles_poblacion_boltzmann": niveles.boltzmann,
    "calculadora_efecte_fotoelectric_compton": niveles.fotoelectrico,
    "capacitat_geometries_fonamentals": electrico.condensador_placas,
    "condensador_amb_dielectric_polaritzacio": electrico.condensador_placas,
    "energia_densitat_i_forca_condensador": electrico.condensador_placas,
    "condensador_multicapa_dielectrics": electrico.multicapa,
    "esferes_conductores_closca_connexio_terra": electrico.esfera_cargada,
    "ruptura_dielectrica_van_der_graaff": electrico.van_de_graaff,
    "densitat_volum_no_uniforme_esfera_cilindre": electrico.esfera_cargada,
    "escorca_dielectrica_carrega_puntual": electrico.esfera_cargada,
    "calculadora_electrostatica_continua_simetries": electrico.esfera_cargada,
    "equilibri_conductors_esferics_connectats": electrico.conductores_conectados,
    "dipol_electric_eixos": electrico.dipolo,
    "energia_electrostica_sistema_puntual": electrico.cargas_en_el_espacio,
    "solenoide_camp_interior_i_extrems": electrico.solenoide,
    "autoinduccio_geometries_canoniques": electrico.solenoide,
    "inductancia_mutua_solenoides": electrico.solenoide,
    "energia_densitat_magnetica_inductor": electrico.solenoide,
    "solenoide_amb_espira_giratoria_acoblament": electrico.solenoide,
    "calculadora_induccio_i_acoblament_general": electrico.solenoide,
    "espira_circular_i_bobina_helmholtz": electrico.espira,
    "espira_poligonal_regular_biot_savart": electrico.espira,
    "llei_ampere_geometries_simetriques": electrico.hilo_recto,
    "corrent_desplacament_camp_induit_condensador": electrico.desplazamiento,
    "fil_indefinit_espira_rectangular_forca_i_fem": electrico.induccion_hilo_espira,
    "cable_coaxial_energia_magnetica_densitat": electrico.coaxial,
    "cable_coaxial_poynting_dissipacio": electrico.coaxial,
    "generador_corrent_altern_i_bobina_giratoria": electrico.generador,
    "llei_faraday_camp_induit_no_conservatiu": electrico.faraday_region,
    "forca_lorentz_particula_i_fil": electrico.lorentz_vectores,
    "colision_relativista_creacion": particulas.creacion,
    "colision_relativista_multicuerpo": particulas.creacion,
    "umbral_produccion_relativista": particulas.creacion,
    "colision_relativista_dinamica": particulas.nivel_cascada_energias,
    "colision_relativista_dinamica_inelastica": particulas.nivel_cascada_energias,
    "colision_relativista_conservacion": particulas.relativista_1d,
    "decaimiento_cascada_tres_cuerpos": particulas.cascada,
    "calculadora_fisica_nuclear_i_particules": particulas.nuclear,
    "energia_enlace_desde_ame": particulas.nuclear,
    "valor_q_ame": particulas.valor_q,
    "centro_de_masas_discreto": particulas.centro_de_masas,
    "momento_inercia_geometrias": cuerpos.inercia,
    "rodadura_billar": cuerpos.rueda,
    "rodadura_rueda": cuerpos.rueda,
    "cilindro_deslizamiento_a_rodadura": cuerpos.desliza_a_rodadura,
    "frenado_zapata_cilindro": cuerpos.zapata,
    "momento_inercia_compuesto": cuerpos.anillo_radios,
    "teorema_steiner": cuerpos.steiner,
    "rotacion_radio_variable": cuerpos.radio_variable,
    "impulso_y_momento_lineal": cuerpos.impulso,
    "componentes_intrinsecas": cuerpos.intrinsecas,
    "descomposicio_vectorial_i_projeccio": cuerpos.proyeccion,
    "calculadora_camps_curvilinis_i_vectors": cuerpos.proyeccion,
    "movimiento_relativo_rotatorio": cuerpos.relativo,
    "momento_fuerza_y_fuerzas_centrales": cuerpos.momento_fuerza,
    "momento_cinetico_particula": cuerpos.momento_particula,
    "membrana_rectangular_modos": cuerpos.membrana_rectangular,
    "membrana_circular_modos": cuerpos.membrana_circular,
    "osciladores_acoplados_modos_normales": cuerpos.acoplados,
    "oscilador_forzado_estacionario": cuerpos.forzado,
    "cambio_fase_energia": medios.calentamiento,
    "ciclos_termicos_avanzados": medios.diesel,
    "rankine_sobrecalentado": medios.rankine,
    "oscilaciones_piston_gas": medios.piston,
    "gas_ideal_estado": medios.gas,
    "equiparticion_energia_gas": medios.gas,
    "equilibrio_termico_contacto": medios.contacto_termico,
    "conveccion_termica": medios.conveccion,
    "radiacion_stefan_boltzmann": medios.radiacion,
    "aleta_e_intercambiador_cruzado": medios.aleta,
    "union_pn_canonica": medios.bandas,
    "heterounion_bandas": medios.heterounion,
    "cristalografia_reticular": medios.celda,
    "perdida_carga_darcy": medios.perdida_carga,
    "elasticidad_deformacion": medios.elasticidad,
    "tension_superficial_presion": medios.tension_superficial,
}


def esquema(resultado) -> Esquema | None:
    """El dibujo físico de un resultado, o ``None``."""
    if resultado.operacion not in ESQUEMAS:
        return None
    dibuja = ESQUEMAS[resultado.operacion]
    try:
        return dibuja(resultado.entrada, resultado.valores)
    except (KeyError, ValueError, TypeError, ArithmeticError, IndexError):
        return None  # un modo de la operación sin esos datos: se queda sin dibujo


def vistas(resultado) -> list[tuple[str, Callable[[], Esquema | None]]]:
    """Lo que se puede enseñar de un resultado, sin dibujarlo todavía (el mapa y la curva cuestan)."""
    salida: list[tuple[str, Callable[[], Esquema | None]]] = []
    dibujo = esquema(resultado)
    if dibujo is not None:
        salida.append(("Dibujo", lambda: dibujo))
    salida.append(("Mapa del cálculo", lambda: calculo.mapa(resultado)))
    if variacion.datos_variables(resultado) and variacion.resultados_variables(resultado):
        def curva():
            pareja = variacion.pareja_por_defecto(resultado)
            return variacion.variacion(resultado, *pareja) if pareja else None

        salida.append(("Cómo varía", curva))
    return salida
