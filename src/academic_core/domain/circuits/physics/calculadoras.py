# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Registro central de operaciones y despachador.

Punto de entrada unificado:
  calcular(peticion: PeticionFisica | dict) -> ResultadoFisica
"""

from __future__ import annotations

import math

import re
from typing import Any, Callable

from academic_core.errors import AcademicCoreError
from academic_core.domain.circuits.physics import comprobaciones as _sellos
from academic_core.domain.circuits.physics import segundo_camino as _segundo
from academic_core.domain.circuits.physics import (  # noqa: F401  (registran sus segundos caminos)
    segundos_calor_giro,
    segundos_campos_em,
    segundos_campos_geometrias,
    segundos_cinematica_fuerzas,
    segundos_cuantica_materia,
    segundos_cuantica_nuclear,
    segundos_electro,
    segundos_electromagnetismo_basico,
    segundos_fluidos_medidas,
    segundos_fotonica_relatividad,
    segundos_generales_materiales,
    segundos_moleculas,
    segundos_mecanica,
    segundos_ondas,
    segundos_ondas_planas,
    segundos_oscilaciones_medidas,
    segundos_optica_mecanica,
    segundos_otros_modos,
    segundos_pulsos_condensadores,
    segundos_solido_energia,
    segundos_termo,
    segundos_termo_balances,
    segundos_trazado_rayos,
    segundos_vapor_if97,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics import (
    acustica_ones,
    camp_gravitatori,
    camp_magnetic,
    capacitat,
    cinematica,
    cinematica_elemental,
    despeje_de_formulas,
    ecuacion_de_onda,
    cobertura_clasica,
    fab_fotonica_moderna,
    cuantica_estados,
    cuerpos_en_el_plano,
    materiales_respuesta,
    mecanica_avanzada,
    niveles_moleculares,
    optica_trazado,
    seidel,
    particulas_reacciones,
    problemas_clasicos,
    materiales_avanzados,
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
from academic_core.domain.circuits.physics.entradas_fisicas import rechazar_mas_rapido_que_la_luz, rechazar_no_fisicos
from academic_core.domain.circuits.physics.unidades_declaradas import completar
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
    "hodografa_trayectoria": cinematica.hodografa_trayectoria,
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
    "equilibrio_general_3d": problemas_clasicos.equilibrio_general_3d,

    # 3. Momento Cinético y Fuerzas Centrales
    "momento_cinetico_particula": momento_cinetico.momento_cinetico_particula,
    "momento_fuerza_y_fuerzas_centrales": momento_cinetico.momento_fuerza_y_fuerzas_centrales,
    "rotacion_radio_variable": momento_cinetico.rotacion_radio_variable,

    # 4. Trabajo, Potencia y Conservación de Energía
    "trabajo_y_potencia": energia.trabajo_y_potencia,
    "trabajo_circulacion_poligonal": energia.trabajo_circulacion_poligonal,
    "analisis_pozo_potencial_1d": energia.analisis_pozo_potencial_1d,
    "masa_variable_general": dinamica.masa_variable_general,
    "pendulo_vertical_huygens": energia.pendulo_vertical_huygens,
    "periodo_oscilacion_cuadratura": energia.periodo_oscilacion_cuadratura,
    "despegue_cupula_esferica": energia.despegue_cupula_esferica,
    "potencial_lennard_jones": energia.potencial_lennard_jones,
    "talud_cilindrico_despegue": energia.talud_cilindrico_despegue,

    # 5. Oscilaciones y Resonancia
    "oscilador_armonico_simple": oscilaciones.oscilador_armonico_simple,
    "oscilador_amortiguado": oscilaciones.oscilador_amortiguado,
    "oscilador_forzado_estacionario": oscilaciones.oscilador_forzado_estacionario,
    "osciladores_acoplados_modos_normales": problemas_clasicos.osciladores_acoplados_modos_normales,
    "aislamiento_vibraciones_transmisibilidad": problemas_clasicos.aislamiento_vibraciones_transmisibilidad,
    "transmisibilidad_vibracion": problemas_clasicos.transmisibilidad_vibracion,
    "membrana_circular_modos": problemas_clasicos.membrana_circular_modos,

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
    "balance_volumen_control": problemas_clasicos.balance_volumen_control,
    "numeros_adimensionales": problemas_clasicos.numeros_adimensionales,
    "aleta_e_intercambiador_cruzado": problemas_clasicos.aleta_e_intercambiador_cruzado,

    # 11. Termodinámica Clásica y Procesos de Gases Ideales (UPC Temas C.1, C.3, C.4, C.5)
    "gas_ideal_estado": termodinamica.gas_ideal_estado,
    "equiparticion_energia_gas": termodinamica.equiparticion_energia_gas,
    "proceso_termodinamico": termodinamica.proceso_termodinamico,
    "ciclo_carnot": termodinamica.ciclo_carnot,
    "exergia_flujo_gas_ideal": cobertura_fundamental.exergia_flujo_gas_ideal,
    "destruccion_exergia_proceso": cobertura_clasica.destruccion_exergia_proceso,
    "balance_volumen_control_abierto": termodinamica.balance_volumen_control_abierto,
    "ciclo_otto": termodinamica.ciclo_otto,
    "ciclos_termicos_avanzados": cobertura_clasica.ciclos_termicos_avanzados,
    "propiedades_saturacion_agua": cobertura_clasica.propiedades_saturacion_agua,
    "propiedades_sobrecalentado_agua": cobertura_clasica.propiedades_sobrecalentado_agua,
    "profundidad_penetracion_em": ones_electromagnetiques_cw.profundidad_penetracion_em,
    "rankine_sobrecalentado": cobertura_clasica.rankine_sobrecalentado,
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
    "multipolos_cargas_puntuales": electrostatica.multipolos_cargas_puntuales,
    "singularidades_campos_electrostaticos": electrostatica.singularidades_campos_electrostaticos,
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
    "potenciales_gauge": problemas_clasicos.potenciales_gauge,
    "verificacion_contorno_interfaz": problemas_clasicos.verificacion_contorno_interfaz,
    "campo_cercano_lejano_dipolo": problemas_clasicos.campo_cercano_lejano_dipolo,
    "ona_electromagnetica_plana_relacions": ones_electromagnetiques_cw.ona_electromagnetica_plana_relacions,
    "vector_poynting_i_intensitat": ones_electromagnetiques_cw.vector_poynting_i_intensitat,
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
    "ona_plana_direccio_arbitraria_i_retards": ones_electromagnetiques_cw.ona_plana_direccio_arbitraria_i_retards,
    "lamina_corrent_emissio_ones_hertz": ones_electromagnetiques_pulsades.lamina_corrent_emissio_ones_hertz,
    "incidencia_normal_dielectric_reflexio_transmissio": guies_dones_i_incidencia.incidencia_normal_dielectric_reflexio_transmissio,
    "multiples_reflexions_slab_dielectric": guies_dones_i_incidencia.multiples_reflexions_slab_dielectric,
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
    "ona_plana_condicions_contorn_fase_i_polaritzacio": guies_dones_i_incidencia.ona_plana_condicions_contorn_fase_i_polaritzacio,
    "condiciones_contorno_em_general": guies_dones_i_incidencia.condiciones_contorno_em_general,
    "difraccio_obertura_i_criteri_ona_plana": ones_electromagnetiques_cw.difraccio_obertura_i_criteri_ona_plana,

    # 24. Motores paramétricos (Ondas, Régimen Pulsado y Fotónica)
    "calculadora_ona_plana_general": ones_electromagnetiques_motor.calculadora_ona_plana_general,
    "calculadora_polsos_electromagnetics": ones_electromagnetiques_motor.calculadora_polsos_electromagnetics,
    "calculadora_medis_estratificats_slabs": guies_dones_i_incidencia.calculadora_medis_estratificats_slabs,
    "calculadora_emissio_superficial_corrent": ones_electromagnetiques_motor.calculadora_emissio_superficial_corrent,
    "calculadora_sensors_triangulacio_multicami": ones_electromagnetiques_motor.calculadora_sensors_triangulacio_multicami,
    "calculadora_camps_curvilinis_i_vectors": ones_electromagnetiques_motor.calculadora_camps_curvilinis_i_vectors,
    "calculadora_polaritzacio_i_cascada_retardadors": optica_ondulatoria.calculadora_polaritzacio_i_cascada_retardadors,

    # 25. Motores paramétricos (Electromagnetismo Básico e Intermedio)
    "calculadora_electrostatica_continua_simetries": electromagnetisme_motor.calculadora_electrostatica_continua_simetries,
    "calculadora_potencial_camp_3d_poisson": electromagnetisme_motor.calculadora_potencial_camp_3d_poisson,
    "calculadora_conductors_i_capacitat_general": electromagnetisme_motor.calculadora_conductors_i_capacitat_general,
    "calculadora_magnetostatica_corrents_general": electromagnetisme_motor.calculadora_magnetostatica_corrents_general,
    "calculadora_induccio_i_acoblament_general": electromagnetisme_motor.calculadora_induccio_i_acoblament_general,
    "calculadora_poynting_i_medis_general": electromagnetisme_motor.calculadora_poynting_i_medis_general,
    "calculadora_distribucio_lineal_general": electromagnetisme_motor.calculadora_distribucio_lineal_general,

    # 26. Motores paramétricos (Mecánica Clásica y Termodinámica)
    "calculadora_cinematica_general_3d": clasica_motor.calculadora_cinematica_general_3d,
    "calculadora_dinamica_newton_general": clasica_motor.calculadora_dinamica_newton_general,
    "calculadora_energia_pozo_potencial_general": clasica_motor.calculadora_energia_pozo_potencial_general,
    "calculadora_sistemes_particules_colisions_general": clasica_motor.calculadora_sistemes_particules_colisions_general,
    "calculadora_solido_rigido_rodadura_general": clasica_motor.calculadora_solido_rigido_rodadura_general,
    "precesion_y_rotacion_libre": problemas_clasicos.precesion_y_rotacion_libre,
    "rotacion_libre_euler_general": problemas_clasicos.rotacion_libre_euler_general,
    "calculadora_termodinamica_processos_cicles_general": clasica_motor.calculadora_termodinamica_processos_cicles_general,

    # 27. Ondas Mecánicas y Acústica
    "calculadora_ona_mecanica_corda": acustica_ones.calculadora_ona_mecanica_corda,
    "calculadora_acustica_i_decibels": acustica_ones.calculadora_acustica_i_decibels,
    "calculadora_ones_estacionaries_tubs": acustica_ones.calculadora_ones_estacionaries_tubs,
    "ondas_dispersion_viga": cobertura_clasica.ondas_dispersion_viga,
    "acustica_potencia_directividad": cobertura_clasica.acustica_potencia_directividad,
    "calculadora_doppler_acustic": acustica_ones.calculadora_doppler_acustic,
    "batidos_ondas": problemas_clasicos.batidos_ondas,
    "espectro_ruido_acustico": problemas_clasicos.espectro_ruido_acustico,

    # 28. Óptica Geométrica y Trazado Matricial ABCD
    "calculadora_snell_reflexio_total": optica_geometrica_abcd.calculadora_snell_reflexio_total,
    "calculadora_lents_primes_i_dioptres": optica_geometrica_abcd.calculadora_lents_primes_i_dioptres,
    "calculadora_optica_matricial_abcd": optica_geometrica_abcd.calculadora_optica_matricial_abcd,
    "instrumentos_opticos_aumentos": cobertura_clasica.instrumentos_opticos_aumentos,
    "aberracion_cromatica_lente": problemas_clasicos.aberracion_cromatica_lente,
    "aberracion_esferica_lente": problemas_clasicos.aberracion_esferica_lente,
    "dispersion_vidrio_catalogo": optica_trazado.dispersion_vidrio_catalogo,

    # 29. Óptica Ondulatoria, Interferencia, Difracción y Polarización
    "calculadora_interferencia_young_films": optica_ondulatoria.calculadora_interferencia_young_films,
    "calculadora_difraccio_fraunhofer_i_xarxes": optica_ondulatoria.calculadora_difraccio_fraunhofer_i_xarxes,
    "calculadora_polaritzacio_malus_brewster": optica_ondulatoria.calculadora_polaritzacio_malus_brewster,
    "actividad_optica": optica_ondulatoria.actividad_optica,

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

    # 31. Gravitación, Mecánica Orbital y Mecánica de Fluidos
    "calculadora_gravitacio_kepler_orbites": gravitacio_i_fluids.calculadora_gravitacio_kepler_orbites,
    "mareas_potencial_efectivo": cobertura_clasica.mareas_potencial_efectivo,
    "potencial_efectivo_orbita": problemas_clasicos.potencial_efectivo_orbita,
    "calculadora_maniobres_hohmann": gravitacio_i_fluids.calculadora_maniobres_hohmann,
    "calculadora_hidrostatica_arquimedes": gravitacio_i_fluids.calculadora_hidrostatica_arquimedes,
    "navier_stokes_canal_2d": gravitacio_i_fluids.navier_stokes_canal_2d,
    "calculadora_hidrodinamica_bernoulli_poiseuille": gravitacio_i_fluids.calculadora_hidrodinamica_bernoulli_poiseuille,
    "elasticidad_deformacion": cobertura_fundamental.elasticidad_deformacion,
    "fuerza_hidrostatica_plana": cobertura_clasica.fuerza_hidrostatica_plana,
    "vasos_comunicantes_estratificados": cobertura_clasica.vasos_comunicantes_estratificados,
    "tension_superficial_presion": problemas_clasicos.tension_superficial_presion,
    "perdida_carga_darcy": cobertura_clasica.perdida_carga_darcy,
    "elasticidad_poisson_corte": cobertura_clasica.elasticidad_poisson_corte,
    "tensor_tensiones_2d": problemas_clasicos.tensor_tensiones_2d,
    "histeresis_magnetica_puntos": problemas_clasicos.histeresis_magnetica_puntos,
    "membrana_rectangular_modos": problemas_clasicos.membrana_rectangular_modos,
    "plasticidad_endurecimiento_puntos": problemas_clasicos.plasticidad_endurecimiento_puntos,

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
    "despeje_de_formulas": despeje_de_formulas.despejar_formulas,
    "ecuacion_de_onda": ecuacion_de_onda.ecuacion_de_onda,
    "cuerpos_en_el_plano": cuerpos_en_el_plano.cuerpos_en_el_plano,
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
    "magnetizacion_langevin_brillouin": materiales_respuesta.magnetizacion_langevin_brillouin,
    "niveles_moleculares_rotovibracionales": niveles_moleculares.niveles_moleculares_rotovibracionales,
    "umbral_produccion_relativista": particulas_reacciones.umbral_produccion_relativista,
    "viscoelasticidad_kelvin_voigt": materiales_respuesta.viscoelasticidad_kelvin_voigt,
    "tensor_tensiones_3d_principales": mecanica_avanzada.tensor_tensiones_3d_principales,
    "aberraciones_seidel_aplicacion": optica_trazado.aberraciones_seidel_aplicacion,
    "oscilador_cuantico_armonico": cuantica_estados.oscilador_cuantico_armonico,
    "dinamica_inversa_fuerza_variable": mecanica_avanzada.dinamica_inversa_fuerza_variable,
    "dinamica_inversa_analitica": mecanica_avanzada.dinamica_inversa_analitica,
    "seidel_desde_traza_paraxial": seidel.seidel_desde_traza_paraxial,
    "seidel_desde_geometria": seidel.seidel_desde_geometria,
    "seidel_con_stop_desplazado": seidel.seidel_con_stop_desplazado,
    "seidel_stop_desde_posicion": seidel.seidel_stop_desde_posicion,
    "trazado_optico_completo": optica_trazado.trazado_optico_completo,
    "trazado_optico_conico": optica_trazado.trazado_optico_conico,
    "sensibilidad_tolerancias_optica": optica_trazado.sensibilidad_tolerancias_optica,
    "presupuesto_tolerancias_optica": optica_trazado.presupuesto_tolerancias_optica,
    "presupuesto_tolerancias_correlacionado": optica_trazado.presupuesto_tolerancias_correlacionado,
    "colision_relativista_dinamica": particulas_reacciones.colision_relativista_dinamica,
    "colision_relativista_dinamica_inelastica": particulas_reacciones.colision_relativista_dinamica_inelastica,
    "decaimiento_cascada_tres_cuerpos": particulas_reacciones.decaimiento_cascada_tres_cuerpos,
    "sistema_dos_estados_cuantico": cuantica_estados.sistema_dos_estados_cuantico,
    "sistema_tres_niveles_cuantico": cuantica_estados.sistema_tres_niveles_cuantico,
    "sistema_n_niveles_cuantico": cuantica_estados.sistema_n_niveles_cuantico,
    "epsilon_stop_trazado_exacto": optica_trazado.epsilon_stop_trazado_exacto,
    "trazado_optico_asferico": optica_trazado.trazado_optico_asferico,
    "trazado_optico_skew_3d": optica_trazado.trazado_optico_skew_3d,
    "colision_relativista_creacion": particulas_reacciones.colision_relativista_creacion,
    "colision_relativista_multicuerpo": particulas_reacciones.colision_relativista_multicuerpo,
    "colision_relativista_multicuerpo_laboratorio": particulas_reacciones.colision_relativista_multicuerpo_laboratorio,
    "energia_enlace_desde_ame": particulas_reacciones.energia_enlace_desde_ame,
    "valor_q_ame": particulas_reacciones.valor_q_ame,
    "secciones_eficaces_235u_evaluadas": particulas_reacciones.secciones_eficaces_235u_evaluadas,
    "histeresis_play_preisach_elemental": materiales_respuesta.histeresis_play_preisach_elemental,
    "histeresis_preisach_campo_medio": materiales_respuesta.histeresis_preisach_campo_medio,
    "niveles_moleculares_acoplados": niveles_moleculares.niveles_moleculares_acoplados,
    "secciones_eficaces_reaccion": particulas_reacciones.secciones_eficaces_reaccion,
    "niveles_moleculares_anarmonicos": niveles_moleculares.niveles_moleculares_anarmonicos,
    "operadores_escalera_armonico": cuantica_estados.operadores_escalera_armonico,
    "operadores_momento_angular": cuantica_estados.operadores_momento_angular,
    "rotor_rigido_energetico": cuantica_estados.rotor_rigido_energetico,
    "particula_caja_3d": cuantica_estados.particula_caja_3d,
    "degeneracion_sistema_cuantico": cuantica_estados.degeneracion_sistema_cuantico,
    "esperanzas_hidrogenoides": cuantica_estados.esperanzas_hidrogenoides,
    "pozo_finito_1d_enlazados": cuantica_estados.pozo_finito_1d_enlazados,
    "oscilador_3d_isotropo": cuantica_estados.oscilador_3d_isotropo,
    "acoplamiento_momento_angular": cuantica_estados.acoplamiento_momento_angular,
    "niveles_moleculares_distorsion_centrifuga": niveles_moleculares.niveles_moleculares_distorsion_centrifuga,
    "niveles_moleculares_orden_superior": niveles_moleculares.niveles_moleculares_orden_superior,
    "niveles_moleculares_tercer_orden": niveles_moleculares.niveles_moleculares_tercer_orden,
    "niveles_moleculares_cuarto_orden": niveles_moleculares.niveles_moleculares_cuarto_orden,
    "niveles_moleculares_quinto_orden": niveles_moleculares.niveles_moleculares_quinto_orden,
    "niveles_moleculares_sexto_orden": niveles_moleculares.niveles_moleculares_sexto_orden,
    "niveles_moleculares_dunham_completo": niveles_moleculares.niveles_moleculares_dunham_completo,
}


#: lo que dice ``math`` cuando el argumento no vale (el texto cambia con la versión de Python)
_DOMINIO = re.compile(r"math domain error|expected a (?:non|pos|finite|number)")


_CAUSAS: tuple[tuple[type[BaseException], str], ...] = (
    (ZeroDivisionError, "los datos llevan a una división por cero (¿alguna magnitud nula?)"),
    (ArithmeticError, "los datos dan un número demasiado grande para calcularlo"),
    (IndexError, "faltan elementos en alguna lista de datos"),
    (TypeError, "algún dato no tiene el tipo esperado (número, texto o lista)"),
)


def _ejecutar(op: str, fn: Callable[..., dict[str, Any]], entrada: dict[str, Any],
              traza: Trace) -> dict[str, Any]:
    """Ejecuta la operación y convierte cualquier excepción interna en un rechazo legible."""
    try:
        res = fn(entrada, traza)
    except AcademicCoreError:
        raise
    except ValueError as exc:
        if type(exc) is ValueError and _DOMINIO.search(str(exc)):   # se dice qué dato es negativo
            negativos = ", ".join(f"«{k}»" for k, v in entrada.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0)
            raise error("DOMAIN", "con esos datos sale la raíz o el logaritmo de un número negativo" + (f"; es negativo {negativos}" if negativos else "")) from exc
        raise error("DOMAIN", f"«{op}»: algún dato está fuera del dominio de la fórmula (¿signo o rango?) [{exc}]") from exc
    except KeyError as exc:                                 # un dato leído sin ``req``
        raise error("MISSING_INPUT", f"falta el dato «{exc.args[0]}»") from exc
    except tuple(tipo for tipo, _ in _CAUSAS) as exc:
        causa = next(texto for tipo, texto in _CAUSAS if isinstance(exc, tipo))
        raise error("DOMAIN", f"«{op}»: {causa} [{type(exc).__name__}: {exc}]") from exc
    nulos, infinitos = _no_finitos(res.get("valores", {}))
    avisos = []
    if nulos:
        utiles = {k: v for k, v in res["valores"].items() if k not in nulos}
        if not any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in utiles.values()):
            raise error("DOMAIN", f"«{op}»: con estos datos no hay resultado numérico en {', '.join(nulos)}")
        res = {**res, "valores": utiles}
        avisos.append(f"no definido con estos datos (se omite): {', '.join(nulos)}")
    if infinitos:
        avisos.append(f"resultado infinito en {', '.join(infinitos)}: caso límite o datos no físicos")
    if avisos:
        res = {**res, "avisos": tuple(res["avisos"] if "avisos" in res else ()) + tuple(avisos)}
    return res


def _no_finitos(valores: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Claves con NaN y claves con infinito (mira dentro de listas y diccionarios)."""
    nulos: list[str] = []
    infinitos: list[str] = []
    for clave, valor in valores.items():
        pila = [valor]
        while pila:
            v = pila.pop()
            if isinstance(v, float):
                if v != v:
                    nulos.append(clave)
                    break
                if v in (math.inf, -math.inf) and clave not in infinitos:
                    infinitos.append(clave)
            elif isinstance(v, (list, tuple)):
                pila.extend(v)
            elif isinstance(v, dict):
                pila.extend(v.values())
    return nulos, infinitos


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

    entrada_si = normalizar_entradas(peticion_obj.entrada)
    rechazar_no_fisicos(entrada_si, op)
    clasicas = "velocidades" in peticion_obj.convenciones and peticion_obj.convenciones["velocidades"] == "clasicas"
    sin_relatividad = rechazar_mas_rapido_que_la_luz(entrada_si, op, clasicas)
    res = _ejecutar(op, fn, entrada_si, traza)
    sin_relatividad = rechazar_mas_rapido_que_la_luz(res.get("valores", {}), op, clasicas) or sin_relatividad
    # el tipo de solución dice cómo se resolvió, no si hubo segundo camino: sale del sello original
    veredicto_original = str(res["sello"].verdict).lower() if res.get("sello") is not None else ""
    if res.get("sello") is not None:
        res = {**res, "sello": _sellos.revisar(res["sello"], entrada_si, res.get("valores", {}))}
        res = {**res, "sello": _segundo.aplicar(op, res["sello"], entrada_si, res.get("valores", {}))}

    # contrato: pares (hipótesis, estado); algunas operaciones devuelven solo el texto
    hipotesis = tuple((h, "supuesta") if isinstance(h, str) else h for h in res.get("hipotesis", ()))
    avisos = tuple(res.get("avisos", ())) + sin_relatividad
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
        tipo_solucion = "numerica_convergida" if "num" in veredicto_original else "analitica"
    return ResultadoFisica(
        operacion=op,
        valores=res.get("valores", {}),
        unidades=completar(res.get("valores", {}), res.get("unidades", {})),
        traza=traza,
        sello=res.get("sello"),
        hipotesis=hipotesis,
        grafica=res.get("grafica"),
        avisos=avisos,
        incertidumbre=incertidumbre,
        modelo=peticion_obj.modelo,
        tipo_solucion=tipo_solucion,
        entrada=dict(peticion_obj.entrada),
    )
