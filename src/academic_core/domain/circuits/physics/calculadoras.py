# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Registro central de operaciones y despachador.

Punto de entrada unificado:
  calcular(peticion: PeticionFisica | dict) -> ResultadoFisica
"""

from __future__ import annotations

from typing import Any, Callable

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics import (
    acustica_ones,
    camp_gravitatori,
    camp_magnetic,
    capacitat,
    cinematica,
    cinematica_elemental,
    cobertura_clasica,
    fab_fotonica_moderna,
    huecos_fisica,
    materiales_avanzados,
    oleada2_cierre,
    cobertura_fundamental,
    clasica_motor,
    colisiones,
    corrent_continu,
    cuantica_estat_solid,
    dinamica,
    electrostatica,
    electromagnetisme_canonico,
    electromagnetisme_motor,
    energia,
    errores,
    estadistica_termica,
    estado_solido,
    fotonica,
    examens_upc_electromagnetisme,
    fonts_camp_magnetic,
    gravitacio_i_fluids,
    guies_dones_i_incidencia,
    induccio_magnetica,
    maxwell_ones,
    medis_amb_perdues,
    medis_dielectrics_magnetics,
    momento_cinetico,
    ones_electromagnetiques_cw,
    ones_electromagnetiques_motor,
    ones_electromagnetiques_pulsades,
    optica_geometrica_abcd,
    optica_ondulatoria,
    oscilaciones,
    relativitat_nuclear_particules,
    sistema_particulas,
    simulacion,
    solido_rigido,
    termodinamica,
    transferencia_calor,
    vibracions_ones_optica,
)
from academic_core.domain.circuits.physics.contrato import (
    PeticionFisica,
    ResultadoFisica,
    TIPOS_SOLUCION,
    error,
    normalizar_entradas,
)

OPERACIONES: dict[str, Callable[[dict[str, Any], Trace], dict[str, Any]]] = {
    # 1. Cinemática
    "analisis_datos_discretos_1d": cinematica.analisis_datos_discretos_1d,
    "integrar_aceleracion_1d": cinematica.integrar_aceleracion_1d,
    "componentes_intrinsecas": cinematica.componentes_intrinsecas,
    "movimiento_relativo_rotatorio": cinematica.movimiento_relativo_rotatorio,
    "cinematica_polar": cinematica.cinematica_polar,
    "cruce_rio_relativo": cinematica.cruce_rio_relativo,

    # 2. Dinámica de Newton
    "leyes_newton": dinamica.leyes_newton,
    "gravedad_efectiva": dinamica.gravedad_efectiva,
    "cuna_sin_rozamiento": dinamica.cuna_sin_rozamiento,
    "friccion_viscosa_1d": dinamica.friccion_viscosa_1d,
    "impulso_y_momento_lineal": dinamica.impulso_y_momento_lineal,
    "curva_peraltada_rozamiento": dinamica.curva_peraltada_rozamiento,
    "escalera_apoyada_estatica": dinamica.escalera_apoyada_estatica,
    "viga_biapoyada_cargas": cobertura_fundamental.viga_biapoyada_cargas,
    "equilibrio_general_2d": cobertura_clasica.equilibrio_general_2d,
    "equilibrio_general_3d": oleada2_cierre.equilibrio_general_3d,
    "equilibrio_general_3d": oleada2_cierre.equilibrio_general_3d,
    "equilibrio_general_3d": oleada2_cierre.equilibrio_general_3d,

    # 3. Momento Cinético y Fuerzas Centrales
    "momento_cinetico_particula": momento_cinetico.momento_cinetico_particula,
    "momento_fuerza_y_fuerzas_centrales": momento_cinetico.momento_fuerza_y_fuerzas_centrales,
    "rotacion_radio_variable": momento_cinetico.rotacion_radio_variable,

    # 4. Trabajo, Potencia y Conservación de Energía
    "trabajo_y_potencia": energia.trabajo_y_potencia,
    "trabajo_circulacion_poligonal": energia.trabajo_circulacion_poligonal,
    "analisis_pozo_potencial_1d": energia.analisis_pozo_potencial_1d,
    "pendulo_vertical_huygens": energia.pendulo_vertical_huygens,
    "despegue_cupula_esferica": energia.despegue_cupula_esferica,
    "potencial_lennard_jones": energia.potencial_lennard_jones,
    "talud_cilindrico_despegue": energia.talud_cilindrico_despegue,

    # 5. Oscilaciones y Resonancia
    "oscilador_armonico_simple": oscilaciones.oscilador_armonico_simple,
    "oscilador_amortiguado": oscilaciones.oscilador_amortiguado,
    "oscilador_forzado_estacionario": oscilaciones.oscilador_forzado_estacionario,
    "osciladores_acoplados_modos_normales": oleada2_cierre.osciladores_acoplados_modos_normales,
    "transmisibilidad_vibracion": oleada2_cierre.transmisibilidad_vibracion,
    "membrana_circular_modos": oleada2_cierre.membrana_circular_modos,

    # 6. Metrología y Errores Experimentales
    "propagacion_errores": errores.propagacion_errores,
    "estadistica_experimental": errores.estadistica_experimental,
    "regresion_experimental": errores.regresion_experimental,
    "calibracion_instrumento": errores.calibracion_instrumento,
    "integrador_edo_convergencia": simulacion.integrador_edo_convergencia,
    "simulacion_calor_1d_explicita": simulacion.simulacion_calor_1d_explicita,
    "simulacion_calor_2d_explicita": simulacion.simulacion_calor_2d_explicita,

    # 7. Sistemas de Partículas y Centro de Masas (UPC Tema B.1)
    "centro_de_masas_discreto": sistema_particulas.centro_de_masas_discreto,
    "centro_de_masas_continuo": sistema_particulas.centro_de_masas_continuo,
    "momento_cinetico_sistema": sistema_particulas.momento_cinetico_sistema,
    "masa_reducida_y_dos_cuerpos": sistema_particulas.masa_reducida_y_dos_cuerpos,
    "centro_masas_barra_no_uniforme": sistema_particulas.centro_masas_barra_no_uniforme,

    # 8. Dinámica de Sólido Rígido y Rodadura (UPC Tema B.2)
    "momento_inercia_geometrias": solido_rigido.momento_inercia_geometrias,
    "teorema_steiner": solido_rigido.teorema_steiner,
    "momento_inercia_compuesto": solido_rigido.momento_inercia_compuesto,
    "rodadura_rueda": solido_rigido.rodadura_rueda,
    "rodadura_billar": solido_rigido.rodadura_billar,
    "rodadura_plano_inclinado": solido_rigido.rodadura_plano_inclinado,
    "frenado_zapata_cilindro": solido_rigido.frenado_zapata_cilindro,
    "atwood_con_inercia_polea": solido_rigido.atwood_con_inercia_polea,
    "tensor_inercia_rotacion_3d": cobertura_clasica.tensor_inercia_rotacion_3d,
    "cilindro_deslizamiento_a_rodadura": solido_rigido.cilindro_deslizamiento_a_rodadura,

    # 9. Conservación de Energía y Colisiones (UPC Tema B.3)
    "teorema_konig_energia": colisiones.teorema_konig_energia,
    "energia_solido_rodante": colisiones.energia_solido_rodante,
    "colision_dos_cuerpos_1d": colisiones.colision_dos_cuerpos_1d,
    "colision_masa_pesada": colisiones.colision_masa_pesada,
    "choque_con_muelle_1d": colisiones.choque_con_muelle_1d,

    # 10. Principio Cero y Transferencia de Calor (UPC Tema C.2)
    "equilibrio_termico_contacto": transferencia_calor.equilibrio_termico_contacto,
    "conduccion_termica_fourier": transferencia_calor.conduccion_termica_fourier,
    "conduccion_cilindrica_transitorio": transferencia_calor.conduccion_cilindrica_transitorio,
    "radiacion_stefan_boltzmann": transferencia_calor.radiacion_stefan_boltzmann,
    "ley_desplazamiento_wien": transferencia_calor.ley_desplazamiento_wien,
    "conveccion_termica": transferencia_calor.conveccion_termica,
    "intercambiador_calor_ntu": cobertura_clasica.intercambiador_calor_ntu,
    "balance_volumen_control": oleada2_cierre.balance_volumen_control,
    "numeros_adimensionales": oleada2_cierre.numeros_adimensionales,
    "aleta_e_intercambiador_cruzado": oleada2_cierre.aleta_e_intercambiador_cruzado,

    # 11. Termodinámica Clásica y Procesos de Gases Ideales (UPC Temas C.1, C.3, C.4, C.5)
    "gas_ideal_estado": termodinamica.gas_ideal_estado,
    "equiparticion_energia_gas": termodinamica.equiparticion_energia_gas,
    "proceso_termodinamico": termodinamica.proceso_termodinamico,
    "ciclo_carnot": termodinamica.ciclo_carnot,
    "exergia_flujo_gas_ideal": cobertura_fundamental.exergia_flujo_gas_ideal,
    "destruccion_exergia_proceso": cobertura_clasica.destruccion_exergia_proceso,
    "ciclo_otto": termodinamica.ciclo_otto,
    "ciclos_termicos_avanzados": cobertura_clasica.ciclos_termicos_avanzados,
    "cambio_fase_energia": cobertura_clasica.cambio_fase_energia,
    "oscilaciones_piston_gas": termodinamica.oscilaciones_piston_gas,

    # 12. Entropía y Mecánica Estadística de Maxwell-Boltzmann (UPC Temas C.5, C.6)
    "variacion_entropia_gas_ideal": estadistica_termica.variacion_entropia_gas_ideal,
    "entropia_boltzmann": estadistica_termica.entropia_boltzmann,
    "distribucion_maxwell_boltzmann_velocidades": estadistica_termica.distribucion_maxwell_boltzmann_velocidades,
    "distribucion_maxwell_boltzmann_energias": estadistica_termica.distribucion_maxwell_boltzmann_energias,
    "atmosfera_barometrica_distribucion": estadistica_termica.atmosfera_barometrica_distribucion,
    "niveles_poblacion_boltzmann": estadistica_termica.niveles_poblacion_boltzmann,

    # 13. Electrostática y Potencial Eléctrico (UPC / Tipler Cap. 23)
    "canvi_base_cilindriques_esferiques": electrostatica.canvi_base_cilindriques_esferiques,
    "dipol_electric_eixos": electrostatica.dipol_electric_eixos,
    "potencial_sistema_carregues_puntuals": electrostatica.potencial_sistema_carregues_puntuals,
    "energia_electrostica_sistema_puntual": electrostatica.energia_electrostica_sistema_puntual,
    "potencial_distribucions_continues_canoniques": electrostatica.potencial_distribucions_continues_canoniques,
    "equilibri_conductors_esferics_connectats": electrostatica.equilibri_conductors_esferics_connectats,
    "ruptura_dielectrica_van_der_graaff": electrostatica.ruptura_dielectrica_van_der_graaff,

    # 14. Capacidad, Condensadores y Dieléctricos (UPC / Tipler Cap. 24)
    "capacitat_geometries_fonamentals": capacitat.capacitat_geometries_fonamentals,
    "energia_densitat_i_forca_condensador": capacitat.energia_densitat_i_forca_condensador,
    "associacio_condensadors_circuits": capacitat.associacio_condensadors_circuits,
    "reconnexio_condensadors_dissipacio": capacitat.reconnexio_condensadors_dissipacio,
    "condensador_amb_dielectric_polaritzacio": capacitat.condensador_amb_dielectric_polaritzacio,
    "indicador_capacitiu_combustible": capacitat.indicador_capacitiu_combustible,

    # 15. Corriente Continua y Circuitos Eléctricos (Tipler Cap. 25)
    "velocitat_deriva_densitat_corrent": corrent_continu.velocitat_deriva_densitat_corrent,
    "resistencia_geometria_temperatura": corrent_continu.resistencia_geometria_temperatura,
    "balanc_potencia_fem_bateria": corrent_continu.balanc_potencia_fem_bateria,
    "maxima_transferencia_potencia": corrent_continu.maxima_transferencia_potencia,
    "associacio_resistencies_xarxes": corrent_continu.associacio_resistencies_xarxes,
    "lleis_kirchhoff_malles_nusos": corrent_continu.lleis_kirchhoff_malles_nusos,
    "transitori_circuit_rc_carrega_descarrega": corrent_continu.transitori_circuit_rc_carrega_descarrega,
    "adaptacio_galvanometre_amperimetre_voltimetre": corrent_continu.adaptacio_galvanometre_amperimetre_voltimetre,

    # 16. Campo Magnético y Fuerza de Lorentz (Tipler Cap. 26)
    "forca_lorentz_particula_i_fil": camp_magnetic.forca_lorentz_particula_i_fil,
    "moviment_carrega_camp_magnetic": camp_magnetic.moviment_carrega_camp_magnetic,
    "selector_velocitats_wien": camp_magnetic.selector_velocitats_wien,
    "experiment_thomson_relacio_qm": camp_magnetic.experiment_thomson_relacio_qm,
    "espectrometre_masses_separacio_isotops": camp_magnetic.espectrometre_masses_separacio_isotops,
    "ciclotro_energia_i_frequencia": camp_magnetic.ciclotro_energia_i_frequencia,
    "moment_dipolar_magnetic_i_efecte_hall": camp_magnetic.moment_dipolar_magnetic_i_efecte_hall,

    # 17. Fuentes del Campo Magnético y Ley de Ampère (Tipler Cap. 27)
    "biot_savart_carrega_i_element_corrent": fonts_camp_magnetic.biot_savart_carrega_i_element_corrent,
    "espira_circular_i_bobina_helmholtz": fonts_camp_magnetic.espira_circular_i_bobina_helmholtz,
    "camp_fil_rectilini_i_espira_poligonal": fonts_camp_magnetic.camp_fil_rectilini_i_espira_poligonal,
    "forca_entre_fils_paral_lels_i_balanca_corrent": fonts_camp_magnetic.forca_entre_fils_paral_lels_i_balanca_corrent,
    "llei_ampere_geometries_simetriques": fonts_camp_magnetic.llei_ampere_geometries_simetriques,
    "solenoide_camp_interior_i_extrems": fonts_camp_magnetic.solenoide_camp_interior_i_extrems,
    "magnetisme_materia_susceptibilitat_curie": fonts_camp_magnetic.magnetisme_materia_susceptibilitat_curie,

    # 18. Inducción Magnética, Faraday e Inductancia (Tipler Cap. 28)
    "llei_faraday_camp_induit_no_conservatiu": induccio_magnetica.llei_faraday_camp_induit_no_conservatiu,
    "fem_moviment_vareta_rails_frenat": induccio_magnetica.fem_moviment_vareta_rails_frenat,
    "generador_corrent_altern_i_bobina_giratoria": induccio_magnetica.generador_corrent_altern_i_bobina_giratoria,
    "autoinduccio_geometries_canoniques": induccio_magnetica.autoinduccio_geometries_canoniques,
    "inductancia_mutua_solenoides": induccio_magnetica.inductancia_mutua_solenoides,
    "energia_densitat_magnetica_inductor": induccio_magnetica.energia_densitat_magnetica_inductor,
    "transitori_circuit_rl_i_superconductivitat": induccio_magnetica.transitori_circuit_rl_i_superconductivitat,

    # 19. Ecuaciones de Maxwell y Ondas Electromagnéticas (Tipler Cap. 30)
    "corrent_desplacament_camp_induit_condensador": maxwell_ones.corrent_desplacament_camp_induit_condensador,
    "equacions_maxwell_sistema_integral": maxwell_ones.equacions_maxwell_sistema_integral,
    "potenciales_gauge": oleada2_cierre.potenciales_gauge,
    "verificacion_contorno_interfaz": oleada2_cierre.verificacion_contorno_interfaz,
    "campo_cercano_lejano_dipolo": oleada2_cierre.campo_cercano_lejano_dipolo,
    "transmisibilidad_vibracion": oleada2_cierre.transmisibilidad_vibracion,
    "membrana_circular_modos": oleada2_cierre.membrana_circular_modos,
    "balance_volumen_control": oleada2_cierre.balance_volumen_control,
    "numeros_adimensionales": oleada2_cierre.numeros_adimensionales,
    "verificacion_contorno_interfaz": oleada2_cierre.verificacion_contorno_interfaz,
    "campo_cercano_lejano_dipolo": oleada2_cierre.campo_cercano_lejano_dipolo,
    "ona_electromagnetica_plana_relacions": maxwell_ones.ona_electromagnetica_plana_relacions,
    "vector_poynting_i_intensitat": maxwell_ones.vector_poynting_i_intensitat,
    "pressio_radiacio_i_propulsio_fotonica": maxwell_ones.pressio_radiacio_i_propulsio_fotonica,
    "antena_dipol_radiacio_i_espectre": maxwell_ones.antena_dipol_radiacio_i_espectre,
    "operadors_diferencials_maxwell": maxwell_ones.operadors_diferencials_maxwell,

    # 20. Medios Dieléctricos y Magnéticos en la Materia (M. Net Cap. 6, Exámenes UPC)
    "condensador_multicapa_dielectrics": medis_dielectrics_magnetics.condensador_multicapa_dielectrics,
    "escorca_dielectrica_carrega_puntual": medis_dielectrics_magnetics.escorca_dielectrica_carrega_puntual,
    "condensador_amb_placa_conductora_intermitja": medis_dielectrics_magnetics.condensador_amb_placa_conductora_intermitja,
    "conductor_bimetal_lic_coaxial_paral_lel": medis_dielectrics_magnetics.conductor_bimetal_lic_coaxial_paral_lel,
    "cable_coaxial_energia_magnetica_densitat": medis_dielectrics_magnetics.cable_coaxial_energia_magnetica_densitat,
    "cable_coaxial_poynting_dissipacio": medis_dielectrics_magnetics.cable_coaxial_poynting_dissipacio,
    "cilindre_corrent_azimutal_faraday_poynting": medis_dielectrics_magnetics.cilindre_corrent_azimutal_faraday_poynting,

    # 21. Problemas Canónicos de Exámenes Oficiales UPC (Parciales 2018-2025 y Finales)
    "esferes_conductores_closca_connexio_terra": examens_upc_electromagnetisme.esferes_conductores_closca_connexio_terra,
    "densitat_volum_no_uniforme_esfera_cilindre": examens_upc_electromagnetisme.densitat_volum_no_uniforme_esfera_cilindre,
    "distribucio_lineal_no_uniforme_arc_varetes": examens_upc_electromagnetisme.distribucio_lineal_no_uniforme_arc_varetes,
    "potencial_polinomic_i_flux_cub": examens_upc_electromagnetisme.potencial_polinomic_i_flux_cub,
    "fil_indefinit_espira_rectangular_forca_i_fem": examens_upc_electromagnetisme.fil_indefinit_espira_rectangular_forca_i_fem,
    "solenoide_amb_espira_giratoria_acoblament": examens_upc_electromagnetisme.solenoide_amb_espira_giratoria_acoblament,
    "espira_poligonal_regular_biot_savart": examens_upc_electromagnetisme.espira_poligonal_regular_biot_savart,
    "ona_electromagnetica_propagacio_arbitraria": examens_upc_electromagnetisme.ona_electromagnetica_propagacio_arbitraria,

    # 22. Electromagnetismo Aplicado, Régimen Pulsado y Fotónica (ETSETB - UPC)
    "transformacio_camps_coordenades_curvilinies": ones_electromagnetiques_pulsades.transformacio_camps_coordenades_curvilinies,
    "descomposicio_vectorial_i_projeccio": ones_electromagnetiques_pulsades.descomposicio_vectorial_i_projeccio,
    "ona_pulsada_parametres_i_fwhm": ones_electromagnetiques_pulsades.ona_pulsada_parametres_i_fwhm,
    "ona_plana_direccio_arbitraria_i_retards": ones_electromagnetiques_pulsades.ona_plana_direccio_arbitraria_i_retards,
    "lamina_corrent_emissio_ones_hertz": ones_electromagnetiques_pulsades.lamina_corrent_emissio_ones_hertz,
    "incidencia_normal_dielectric_reflexio_transmissio": ones_electromagnetiques_pulsades.incidencia_normal_dielectric_reflexio_transmissio,
    "multiples_reflexions_slab_dielectric": ones_electromagnetiques_pulsades.multiples_reflexions_slab_dielectric,
    "radar_pulsat_abast_atenuacio_i_ambiguitat": ones_electromagnetiques_pulsades.radar_pulsat_abast_atenuacio_i_ambiguitat,
    "escalfament_termic_pols_electromagnetic": ones_electromagnetiques_pulsades.escalfament_termic_pols_electromagnetic,
    "triangulacio_radar_directe_i_reflexio_terra": ones_electromagnetiques_pulsades.triangulacio_radar_directe_i_reflexio_terra,

    # 23. Análisis Espectral de Ondas Planas y Régimen Continuo CW (ETSETB - UPC Tema 2)
    "conversio_temporal_fasorial_i_poynting": ones_electromagnetiques_cw.conversio_temporal_fasorial_i_poynting,
    "espectre_freq_i_propagacio_medi": ones_electromagnetiques_cw.espectre_freq_i_propagacio_medi,
    "ona_plana_1d_harmonico_medi": ones_electromagnetiques_cw.ona_plana_1d_harmonico_medi,
    "ona_plana_3d_complexa_transversalitat": ones_electromagnetiques_cw.ona_plana_3d_complexa_transversalitat,
    "inversio_parametres_ona_plana_i_potencia": ones_electromagnetiques_cw.inversio_parametres_ona_plana_i_potencia,
    "ona_plana_medi_permetivitat_i_potencia_ajustada": ones_electromagnetiques_cw.ona_plana_medi_permetivitat_i_potencia_ajustada,
    "ona_plana_triada_ortogonal_camp_i_propagacio": ones_electromagnetiques_cw.ona_plana_triada_ortogonal_camp_i_propagacio,
    "flux_potencia_superficie_finita_apertura": ones_electromagnetiques_cw.flux_potencia_superficie_finita_apertura,
    "reconstruccio_ona_restriccions_geometriches": ones_electromagnetiques_cw.reconstruccio_ona_restriccions_geometriches,
    "ona_plana_condicions_contorn_fase_i_polaritzacio": ones_electromagnetiques_cw.ona_plana_condicions_contorn_fase_i_polaritzacio,
    "difraccio_obertura_i_criteri_ona_plana": ones_electromagnetiques_cw.difraccio_obertura_i_criteri_ona_plana,

    # 24. Motores Físicos Universales y Paramétricos (Ondas, Régimen Pulsado y Fotónica)
    "calculadora_ona_plana_general": ones_electromagnetiques_motor.calculadora_ona_plana_general,
    "calculadora_polsos_electromagnetics": ones_electromagnetiques_motor.calculadora_polsos_electromagnetics,
    "calculadora_medis_estratificats_slabs": ones_electromagnetiques_motor.calculadora_medis_estratificats_slabs,
    "calculadora_emissio_superficial_corrent": ones_electromagnetiques_motor.calculadora_emissio_superficial_corrent,
    "calculadora_sensors_triangulacio_multicami": ones_electromagnetiques_motor.calculadora_sensors_triangulacio_multicami,
    "calculadora_camps_curvilinis_i_vectors": ones_electromagnetiques_motor.calculadora_camps_curvilinis_i_vectors,
    "calculadora_polaritzacio_i_cascada_retardadors": ones_electromagnetiques_motor.calculadora_polaritzacio_i_cascada_retardadors,

    # 25. Motores Físicos Universales y Paramétricos (Electromagnetismo Básico e Intermedio)
    "calculadora_electrostatica_continua_simetries": electromagnetisme_motor.calculadora_electrostatica_continua_simetries,
    "calculadora_potencial_camp_3d_poisson": electromagnetisme_motor.calculadora_potencial_camp_3d_poisson,
    "calculadora_conductors_i_capacitat_general": electromagnetisme_motor.calculadora_conductors_i_capacitat_general,
    "calculadora_magnetostatica_corrents_general": electromagnetisme_motor.calculadora_magnetostatica_corrents_general,
    "calculadora_induccio_i_acoblament_general": electromagnetisme_motor.calculadora_induccio_i_acoblament_general,
    "calculadora_poynting_i_medis_general": electromagnetisme_motor.calculadora_poynting_i_medis_general,
    "calculadora_distribucio_lineal_general": electromagnetisme_motor.calculadora_distribucio_lineal_general,

    # 26. Motores Físicos Universales y Paramétricos (Mecánica Clásica y Termodinámica)
    "calculadora_cinematica_general_3d": clasica_motor.calculadora_cinematica_general_3d,
    "calculadora_dinamica_newton_general": clasica_motor.calculadora_dinamica_newton_general,
    "calculadora_energia_pozo_potencial_general": clasica_motor.calculadora_energia_pozo_potencial_general,
    "calculadora_sistemes_particules_colisions_general": clasica_motor.calculadora_sistemes_particules_colisions_general,
    "calculadora_solido_rigido_rodadura_general": clasica_motor.calculadora_solido_rigido_rodadura_general,
    "precesion_y_rotacion_libre": oleada2_cierre.precesion_y_rotacion_libre,
    "rotacion_libre_euler_general": oleada2_cierre.rotacion_libre_euler_general,
    "calculadora_termodinamica_processos_cicles_general": clasica_motor.calculadora_termodinamica_processos_cicles_general,

    # 27. Ondas Mecánicas y Acústica
    "calculadora_ona_mecanica_corda": acustica_ones.calculadora_ona_mecanica_corda,
    "calculadora_acustica_i_decibels": acustica_ones.calculadora_acustica_i_decibels,
    "calculadora_ones_estacionaries_tubs": acustica_ones.calculadora_ones_estacionaries_tubs,
    "ondas_dispersion_viga": cobertura_clasica.ondas_dispersion_viga,
    "acustica_potencia_directividad": cobertura_clasica.acustica_potencia_directividad,
    "calculadora_doppler_acustic": acustica_ones.calculadora_doppler_acustic,
    "acustica_potencia_directividad": cobertura_clasica.acustica_potencia_directividad,
    "batidos_ondas": oleada2_cierre.batidos_ondas,
    "espectro_ruido_acustico": oleada2_cierre.espectro_ruido_acustico,

    # 28. Óptica Geométrica y Trazado Matricial ABCD
    "calculadora_snell_reflexio_total": optica_geometrica_abcd.calculadora_snell_reflexio_total,
    "calculadora_lents_primes_i_dioptres": optica_geometrica_abcd.calculadora_lents_primes_i_dioptres,
    "calculadora_optica_matricial_abcd": optica_geometrica_abcd.calculadora_optica_matricial_abcd,
    "instrumentos_opticos_aumentos": cobertura_clasica.instrumentos_opticos_aumentos,
    "aberracion_cromatica_lente": oleada2_cierre.aberracion_cromatica_lente,
    "aberracion_esferica_lente": oleada2_cierre.aberracion_esferica_lente,

    # 29. Óptica Ondulatoria, Interferencia, Difracción y Polarización
    "calculadora_interferencia_young_films": optica_ondulatoria.calculadora_interferencia_young_films,
    "calculadora_difraccio_fraunhofer_i_xarxes": optica_ondulatoria.calculadora_difraccio_fraunhofer_i_xarxes,
    "calculadora_polaritzacio_malus_brewster": optica_ondulatoria.calculadora_polaritzacio_malus_brewster,

    # 30. Física Cuántica y Semiconductores
    "calculadora_radiacio_cos_negre_planck": cuantica_estat_solid.calculadora_radiacio_cos_negre_planck,
    "calculadora_efecte_fotoelectric_compton": cuantica_estat_solid.calculadora_efecte_fotoelectric_compton,
    "calculadora_schrodinger_pou_i_tunel": cuantica_estat_solid.calculadora_schrodinger_pou_i_tunel,
    "calculadora_semiconductors_fermi_i_dopatge": cuantica_estat_solid.calculadora_semiconductors_fermi_i_dopatge,
    "semiconductor_canonico": cobertura_fundamental.semiconductor_canonico,
    "cristalografia_reticular": materiales_avanzados.cristalografia_reticular,
    "difusion_arrhenius": materiales_avanzados.difusion_arrhenius,
    "vacantes_concentracion": materiales_avanzados.vacantes_concentracion,
    "fracciones_fase_palanca": materiales_avanzados.fracciones_fase_palanca,
    "masas_efectivas_dos": materiales_avanzados.masas_efectivas_dos,
    "cuasi_fermi_no_equilibrio": materiales_avanzados.cuasi_fermi_no_equilibrio,
    "banda_parabolica_dos": cobertura_fundamental.banda_parabolica_dos,
    "transporte_semiconductor_canonico": estado_solido.transporte_semiconductor_canonico,
    "union_pn_canonica": estado_solido.union_pn_canonica,
    "heterounion_bandas": estado_solido.heterounion_bandas,
    "recombinacion_srh": estado_solido.recombinacion_srh,
    "contacto_metal_semiconductor": estado_solido.contacto_metal_semiconductor,
    "superconductor_criticos": cobertura_clasica.superconductor_criticos,
    "superconductor_criticos": cobertura_clasica.superconductor_criticos,

    # 31. Gravitación, Mecánica Orbital y Mecánica de Fluidos
    "calculadora_gravitacio_kepler_orbites": gravitacio_i_fluids.calculadora_gravitacio_kepler_orbites,
    "mareas_potencial_efectivo": cobertura_clasica.mareas_potencial_efectivo,
    "potencial_efectivo_orbita": oleada2_cierre.potencial_efectivo_orbita,
    "potencial_efectivo_orbita": oleada2_cierre.potencial_efectivo_orbita,
    "calculadora_maniobres_hohmann": gravitacio_i_fluids.calculadora_maniobres_hohmann,
    "calculadora_hidrostatica_arquimedes": gravitacio_i_fluids.calculadora_hidrostatica_arquimedes,
    "calculadora_hidrodinamica_bernoulli_poiseuille": gravitacio_i_fluids.calculadora_hidrodinamica_bernoulli_poiseuille,
    "elasticidad_deformacion": cobertura_fundamental.elasticidad_deformacion,
    "fuerza_hidrostatica_plana": cobertura_clasica.fuerza_hidrostatica_plana,
    "tension_superficial_presion": oleada2_cierre.tension_superficial_presion,
    "perdida_carga_darcy": cobertura_clasica.perdida_carga_darcy,
    "elasticidad_poisson_corte": cobertura_clasica.elasticidad_poisson_corte,
    "tensor_tensiones_2d": oleada2_cierre.tensor_tensiones_2d,
    "histeresis_magnetica_puntos": oleada2_cierre.histeresis_magnetica_puntos,
    "membrana_rectangular_modos": oleada2_cierre.membrana_rectangular_modos,
    "plasticidad_endurecimiento_puntos": oleada2_cierre.plasticidad_endurecimiento_puntos,
    "tensor_tensiones_2d": oleada2_cierre.tensor_tensiones_2d,
    "histeresis_magnetica_puntos": oleada2_cierre.histeresis_magnetica_puntos,

    # 32. Incidencia de Ondas, Guías de Ondas Metálicas y Dieléctricas Planas (Slabs)
    "calculadora_incidencia_oblicua_i_conductors": guies_dones_i_incidencia.calculadora_incidencia_oblicua_i_conductors,
    "calculadora_guia_ones_rectangular_i_slab": guies_dones_i_incidencia.calculadora_guia_ones_rectangular_i_slab,
    "fibra_optica_parametros": cobertura_fundamental.fibra_optica_parametros,
    "litografia_resolucion_dosis": fab_fotonica_moderna.litografia_resolucion_dosis,
    "guia_canal_efectivo": fab_fotonica_moderna.guia_canal_efectivo,
    "fibra_dispersion_modal": fotonica.fibra_dispersion_modal,
    "enlace_optico_modulado": fotonica.enlace_optico_modulado,

    # 33. Medios con Pérdidas, Conducción Óhmica y Dieléctricos con Disipación (Tema 5)
    "calculadora_medis_amb_perdues_general": medis_amb_perdues.calculadora_medis_amb_perdues_general,

    # 34. Cinemática Elemental (MRU, MRUA, Caída Libre y Tiro Parabólico)
    "calculadora_cinematica_mru_mrua_parabolico": cinematica_elemental.calculadora_cinematica_mru_mrua_parabolico,
    "calculadora_moviment_circular_mcu_mcua": cinematica_elemental.calculadora_moviment_circular_mcu_mcua,

    # 35. Campo Gravitatorio Newtoniano, Satélites, Órbitas y Escape
    "calculadora_camp_gravitatori_newtonia": camp_gravitatori.calculadora_camp_gravitatori_newtonia,

    # 36. Electromagnetismo Canónico (Coulomb, Lorentz, Ciclotrón, Hilos y Faraday)
    "calculadora_electromagnetisme_canonico_pau": electromagnetisme_canonico.calculadora_electromagnetisme_canonico_pau,

    # 37. Vibraciones, Ondas y Óptica Geométrica (MAS, Ondas 1D, Espejos y Lentes)
    "calculadora_vibracions_ones_harmonica_optica": vibracions_ones_optica.calculadora_vibracions_ones_harmonica_optica,

    # 38. Física Relativista Especial y Física Moderna / Nuclear / Partículas
    "calculadora_fisica_relativista_especial": relativitat_nuclear_particules.calculadora_fisica_relativista_especial,
    "calculadora_fisica_nuclear_i_particules": relativitat_nuclear_particules.calculadora_fisica_nuclear_i_particules,
    "niveles_atomicos_hidrogenoides": fab_fotonica_moderna.niveles_atomicos_hidrogenoides,
    "colision_relativista_conservacion": fab_fotonica_moderna.colision_relativista_conservacion,
    "magnetizacion_langevin_brillouin": huecos_fisica.magnetizacion_langevin_brillouin,
    "niveles_moleculares_rotovibracionales": huecos_fisica.niveles_moleculares_rotovibracionales,
    "umbral_produccion_relativista": huecos_fisica.umbral_produccion_relativista,
    "viscoelasticidad_kelvin_voigt": huecos_fisica.viscoelasticidad_kelvin_voigt,
    "tensor_tensiones_3d_principales": huecos_fisica.tensor_tensiones_3d_principales,
    "aberraciones_seidel_aplicacion": huecos_fisica.aberraciones_seidel_aplicacion,
    "oscilador_cuantico_armonico": huecos_fisica.oscilador_cuantico_armonico,
    "dinamica_inversa_fuerza_variable": huecos_fisica.dinamica_inversa_fuerza_variable,
    "dinamica_inversa_analitica": huecos_fisica.dinamica_inversa_analitica,
    "seidel_desde_traza_paraxial": huecos_fisica.seidel_desde_traza_paraxial,
    "seidel_desde_geometria": huecos_fisica.seidel_desde_geometria,
    "seidel_con_stop_desplazado": huecos_fisica.seidel_con_stop_desplazado,
    "seidel_stop_desde_posicion": huecos_fisica.seidel_stop_desde_posicion,
    "trazado_optico_completo": huecos_fisica.trazado_optico_completo,
    "trazado_optico_conico": huecos_fisica.trazado_optico_conico,
    "sensibilidad_tolerancias_optica": huecos_fisica.sensibilidad_tolerancias_optica,
    "presupuesto_tolerancias_optica": huecos_fisica.presupuesto_tolerancias_optica,
    "presupuesto_tolerancias_correlacionado": huecos_fisica.presupuesto_tolerancias_correlacionado,
    "colision_relativista_dinamica": huecos_fisica.colision_relativista_dinamica,
    "colision_relativista_dinamica_inelastica": huecos_fisica.colision_relativista_dinamica_inelastica,
    "decaimiento_cascada_tres_cuerpos": huecos_fisica.decaimiento_cascada_tres_cuerpos,
    "sistema_dos_estados_cuantico": huecos_fisica.sistema_dos_estados_cuantico,
    "sistema_tres_niveles_cuantico": huecos_fisica.sistema_tres_niveles_cuantico,
    "sistema_n_niveles_cuantico": huecos_fisica.sistema_n_niveles_cuantico,
    "epsilon_stop_trazado_exacto": huecos_fisica.epsilon_stop_trazado_exacto,
    "trazado_optico_asferico": huecos_fisica.trazado_optico_asferico,
    "trazado_optico_skew_3d": huecos_fisica.trazado_optico_skew_3d,
    "colision_relativista_creacion": huecos_fisica.colision_relativista_creacion,
    "colision_relativista_multicuerpo": huecos_fisica.colision_relativista_multicuerpo,
    "histeresis_play_preisach_elemental": huecos_fisica.histeresis_play_preisach_elemental,
    "niveles_moleculares_acoplados": huecos_fisica.niveles_moleculares_acoplados,
    "secciones_eficaces_reaccion": huecos_fisica.secciones_eficaces_reaccion,
    "niveles_moleculares_anarmonicos": huecos_fisica.niveles_moleculares_anarmonicos,
    "operadores_escalera_armonico": huecos_fisica.operadores_escalera_armonico,
    "operadores_momento_angular": huecos_fisica.operadores_momento_angular,
    "rotor_rigido_energetico": huecos_fisica.rotor_rigido_energetico,
    "particula_caja_3d": huecos_fisica.particula_caja_3d,
    "esperanzas_hidrogenoides": huecos_fisica.esperanzas_hidrogenoides,
    "pozo_finito_1d_enlazados": huecos_fisica.pozo_finito_1d_enlazados,
    "oscilador_3d_isotropo": huecos_fisica.oscilador_3d_isotropo,
    "acoplamiento_momento_angular": huecos_fisica.acoplamiento_momento_angular,
    "niveles_moleculares_distorsion_centrifuga": huecos_fisica.niveles_moleculares_distorsion_centrifuga,
    "niveles_moleculares_orden_superior": huecos_fisica.niveles_moleculares_orden_superior,
    "niveles_moleculares_tercer_orden": huecos_fisica.niveles_moleculares_tercer_orden,
    "niveles_moleculares_cuarto_orden": huecos_fisica.niveles_moleculares_cuarto_orden,
    "niveles_moleculares_quinto_orden": huecos_fisica.niveles_moleculares_quinto_orden,
    "niveles_moleculares_sexto_orden": huecos_fisica.niveles_moleculares_sexto_orden,
    "niveles_moleculares_septimo_orden": huecos_fisica.niveles_moleculares_septimo_orden,
    "niveles_moleculares_octavo_orden": huecos_fisica.niveles_moleculares_octavo_orden,
    "niveles_moleculares_noveno_orden": huecos_fisica.niveles_moleculares_noveno_orden,
    "niveles_moleculares_decimo_orden": huecos_fisica.niveles_moleculares_decimo_orden,
    "niveles_moleculares_undecimo_orden": huecos_fisica.niveles_moleculares_undecimo_orden,
    "niveles_moleculares_duodecimo_orden": huecos_fisica.niveles_moleculares_duodecimo_orden,
    "niveles_moleculares_decimotercero_orden": huecos_fisica.niveles_moleculares_decimotercero_orden,
    "niveles_moleculares_vigesimocuarto_orden": huecos_fisica.niveles_moleculares_vigesimocuarto_orden,
    "niveles_moleculares_vigesimoquinto_orden": huecos_fisica.niveles_moleculares_vigesimoquinto_orden,
    "niveles_moleculares_vigesimosexto_orden": huecos_fisica.niveles_moleculares_vigesimosexto_orden,
    "niveles_moleculares_vigesimoseptimo_orden": huecos_fisica.niveles_moleculares_vigesimoseptimo_orden,
    "niveles_moleculares_vigesimoctavo_orden": huecos_fisica.niveles_moleculares_vigesimoctavo_orden,
    "niveles_moleculares_vigesimonoveno_orden": huecos_fisica.niveles_moleculares_vigesimonoveno_orden,
    "niveles_moleculares_trigesimo_orden": huecos_fisica.niveles_moleculares_trigesimo_orden,
    "niveles_moleculares_trigesimoprimer_orden": huecos_fisica.niveles_moleculares_trigesimoprimer_orden,
    "niveles_moleculares_trigesimosegundo_orden": huecos_fisica.niveles_moleculares_trigesimosegundo_orden,
    "niveles_moleculares_trigesimotercer_orden": huecos_fisica.niveles_moleculares_trigesimotercer_orden,
    "niveles_moleculares_trigesimocuartos_orden": huecos_fisica.niveles_moleculares_trigesimocuartos_orden,
    "niveles_moleculares_trigesimoquintos_orden": huecos_fisica.niveles_moleculares_trigesimoquintos_orden,
    "niveles_moleculares_trigesimosextos_orden": huecos_fisica.niveles_moleculares_trigesimosextos_orden,
    "niveles_moleculares_trigesimoseptimos_orden": huecos_fisica.niveles_moleculares_trigesimoseptimos_orden,
    "niveles_moleculares_trigesimoctavos_orden": huecos_fisica.niveles_moleculares_trigesimoctavos_orden,
    "niveles_moleculares_trigesimonovenos_orden": huecos_fisica.niveles_moleculares_trigesimonovenos_orden,
    "niveles_moleculares_cuadragesimos_orden": huecos_fisica.niveles_moleculares_cuadragesimos_orden,
    "niveles_moleculares_cuadragesimoprimer_orden": huecos_fisica.niveles_moleculares_cuadragesimoprimer_orden,
    "niveles_moleculares_cuadragesimosegundos_orden": huecos_fisica.niveles_moleculares_cuadragesimosegundos_orden,
    "niveles_moleculares_cuadragesimotercer_orden": huecos_fisica.niveles_moleculares_cuadragesimotercer_orden,
    "niveles_moleculares_cuadragesimocuartos_orden": huecos_fisica.niveles_moleculares_cuadragesimocuartos_orden,
    "niveles_moleculares_cuadragesimoquintos_orden": huecos_fisica.niveles_moleculares_cuadragesimoquintos_orden,
    "niveles_moleculares_cuadragesimosextos_orden": huecos_fisica.niveles_moleculares_cuadragesimosextos_orden,
    "niveles_moleculares_cuadragesimoseptimos_orden": huecos_fisica.niveles_moleculares_cuadragesimoseptimos_orden,
    "niveles_moleculares_cuadragesimoctavos_orden": huecos_fisica.niveles_moleculares_cuadragesimoctavos_orden,
    "niveles_moleculares_cuadragesimonovenos_orden": huecos_fisica.niveles_moleculares_cuadragesimonovenos_orden,
    "niveles_moleculares_quincuagesimos_orden": huecos_fisica.niveles_moleculares_quincuagesimos_orden,
    "niveles_moleculares_quincuagesimoprimer_orden": huecos_fisica.niveles_moleculares_quincuagesimoprimer_orden,
    "niveles_moleculares_quincuagesimosegundos_orden": huecos_fisica.niveles_moleculares_quincuagesimosegundos_orden,
    "niveles_moleculares_quincuagesimotercer_orden": huecos_fisica.niveles_moleculares_quincuagesimotercer_orden,
    "niveles_moleculares_quincuagesimocuartos_orden": huecos_fisica.niveles_moleculares_quincuagesimocuartos_orden,
    "niveles_moleculares_quincuagesimoquintos_orden": huecos_fisica.niveles_moleculares_quincuagesimoquintos_orden,
    "niveles_moleculares_quincuagesimosextos_orden": huecos_fisica.niveles_moleculares_quincuagesimosextos_orden,
    "niveles_moleculares_quincuagesimoseptimos_orden": huecos_fisica.niveles_moleculares_quincuagesimoseptimos_orden,
    "niveles_moleculares_quincuagesimoctavos_orden": huecos_fisica.niveles_moleculares_quincuagesimoctavos_orden,
    "niveles_moleculares_quincuagesimonovenos_orden": huecos_fisica.niveles_moleculares_quincuagesimonovenos_orden,
    "niveles_moleculares_sexagesimos_orden": huecos_fisica.niveles_moleculares_sexagesimos_orden,
    "niveles_moleculares_sexagesimoprimer_orden": huecos_fisica.niveles_moleculares_sexagesimoprimer_orden,
    "niveles_moleculares_sexagesimosegundos_orden": huecos_fisica.niveles_moleculares_sexagesimosegundos_orden,
    "niveles_moleculares_decimocuarto_orden": huecos_fisica.niveles_moleculares_decimocuarto_orden,
    "niveles_moleculares_decimoquinto_orden": huecos_fisica.niveles_moleculares_decimoquinto_orden,
    "niveles_moleculares_decimosexto_orden": huecos_fisica.niveles_moleculares_decimosexto_orden,
    "niveles_moleculares_decimoseptimo_orden": huecos_fisica.niveles_moleculares_decimoseptimo_orden,
    "niveles_moleculares_decimoctavo_orden": huecos_fisica.niveles_moleculares_decimoctavo_orden,
    "niveles_moleculares_decimonoveno_orden": huecos_fisica.niveles_moleculares_decimonoveno_orden,
    "niveles_moleculares_vigesimo_orden": huecos_fisica.niveles_moleculares_vigesimo_orden,
    "niveles_moleculares_vigesimoprimer_orden": huecos_fisica.niveles_moleculares_vigesimoprimer_orden,
    "niveles_moleculares_vigesimosegundo_orden": huecos_fisica.niveles_moleculares_vigesimosegundo_orden,
    "niveles_moleculares_vigesimotercer_orden": huecos_fisica.niveles_moleculares_vigesimotercer_orden,
}


def calcular(peticion: PeticionFisica | dict[str, Any]) -> ResultadoFisica:
    """Ejecuta una operación del laboratorio de física bajo el contrato unificado."""
    if isinstance(peticion, dict):
        op = peticion.get("operacion", "")
        entrada = peticion.get("entrada", {})
        convenciones = peticion.get("convenciones", {})
        nivel = peticion.get("nivel_detalle", "paso")
        modelo = peticion["modelo"] if "modelo" in peticion else None
        peticion_obj = PeticionFisica(operacion=op, entrada=entrada, convenciones=convenciones, nivel_detalle=nivel, modelo=modelo)
    else:
        peticion_obj = peticion

    op = peticion_obj.operacion
    if op not in OPERACIONES:
        raise error("UNKNOWN_OPERATION", f"Operación física «{op}» no encontrada en el catálogo")

    fn = OPERACIONES[op]
    traza = Trace(level=peticion_obj.nivel_detalle)

    res = fn(normalizar_entradas(peticion_obj.entrada), traza)

    hipotesis = tuple(res.get("hipotesis", ()))
    avisos = tuple(res.get("avisos", ()))
    if peticion_obj.modelo is not None:
        comprobaciones = {n: e == "cumplida" for n, e in hipotesis}
        validadas, avisos_modelo = peticion_obj.modelo.validar(comprobaciones)
        presentes = {n for n, _e in hipotesis}
        hipotesis = hipotesis + tuple((n, e) for n, e in validadas if n not in presentes)
        avisos = avisos + avisos_modelo
    incertidumbre = res["incertidumbre"] if "incertidumbre" in res else {}
    if "tipo_solucion" in res:
        tipo_solucion = res["tipo_solucion"]
        if tipo_solucion not in TIPOS_SOLUCION:
            raise error(
                "BAD_INPUT",
                f"tipo_solucion no válido: {tipo_solucion!r} "
                f"(válidos: {', '.join(TIPOS_SOLUCION)})",
            )
    else:
        sello_res = res.get("sello")
        verdict = str(sello_res.verdict).lower() if sello_res is not None else ""
        tipo_solucion = "numerica_convergida" if "num" in verdict else "analitica"
    return ResultadoFisica(
        operacion=op,
        valores=res.get("valores", {}),
        unidades=res.get("unidades", {}),
        traza=traza,
        sello=res.get("sello"),
        hipotesis=hipotesis,
        grafica=res.get("grafica"),
        avisos=avisos,
        incertidumbre=incertidumbre,
        modelo=peticion_obj.modelo,
        tipo_solucion=tipo_solucion,
    )
