# Inventario PHY de PhysicsLab — reconciliación registro <-> spec §9

Generado el 2026-12-11 desde `src/academic_core/domain/circuits/physics/inventario.py`
(`MAPA_PHY`, `SIMBOLOS_PHY`, `UI_PHY`, `GATES_PHY`), en cumplimiento de la
oleada 1 / reconciliación inmediata (§9.24, §9.37 paso 1, §9.45.1). Puertas
automáticas en `tests/test_fisica_nucleo_comun.py`: el mapa de operaciones cubre
exactamente el registro `OPERACIONES` (365), todo símbolo público no-operación
contrastado por AST está enlazado, y todo fichero citado (símbolo/UI/gate) existe.

**Lectura honesta del estado:** `EXISTENTE-CÓDIGO` significa que la operación está
registrada y contrastada con su muestra canónica (`audita_laboratorio_fisica()`
365/365). No implica validación contra soluciones oficiales (regla 11 de
`AGENTS.md`) ni cobertura completa del requisito PHY asignado. Los símbolos de la
sección B son los públicos no-operación (las propias operaciones están en A); las
funciones privadas y los helpers internos de cada motor quedan fuera del inventario.

## A. Operaciones registradas (365)

| Operación | Módulo | PHY-ID primario | Estado |
|---|---|---|---|
| `calculadora_acustica_i_decibels` | `acustica_ones.py` | PHY-ACU-001 | EXISTENTE-CÓDIGO |
| `calculadora_doppler_acustic` | `acustica_ones.py` | PHY-ACU-001 | EXISTENTE-CÓDIGO |
| `calculadora_ona_mecanica_corda` | `acustica_ones.py` | PHY-WAV-002 | EXISTENTE-CÓDIGO |
| `calculadora_ones_estacionaries_tubs` | `acustica_ones.py` | PHY-WAV-002 | EXISTENTE-CÓDIGO |
| `calculadora_camp_gravitatori_newtonia` | `camp_gravitatori.py` | PHY-GRA-001 | EXISTENTE-CÓDIGO |
| `ciclotro_energia_i_frequencia` | `camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `espectrometre_masses_separacio_isotops` | `camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `experiment_thomson_relacio_qm` | `camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `forca_lorentz_particula_i_fil` | `camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `moment_dipolar_magnetic_i_efecte_hall` | `camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `moviment_carrega_camp_magnetic` | `camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `selector_velocitats_wien` | `camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `associacio_condensadors_circuits` | `capacitat.py` | PHY-ELC-003 | EXISTENTE-CÓDIGO |
| `capacitat_geometries_fonamentals` | `capacitat.py` | PHY-ELC-003 | EXISTENTE-CÓDIGO |
| `condensador_amb_dielectric_polaritzacio` | `capacitat.py` | PHY-ELC-003 | EXISTENTE-CÓDIGO |
| `energia_densitat_i_forca_condensador` | `capacitat.py` | PHY-ELC-003 | EXISTENTE-CÓDIGO |
| `indicador_capacitiu_combustible` | `capacitat.py` | PHY-ELC-003 | EXISTENTE-CÓDIGO |
| `reconnexio_condensadors_dissipacio` | `capacitat.py` | PHY-ELC-003 | EXISTENTE-CÓDIGO |
| `analisis_datos_discretos_1d` | `cinematica.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `cinematica_polar` | `cinematica.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `componentes_intrinsecas` | `cinematica.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `cruce_rio_relativo` | `cinematica.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `integrar_aceleracion_1d` | `cinematica.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `movimiento_relativo_rotatorio` | `cinematica.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `calculadora_cinematica_mru_mrua_parabolico` | `cinematica_elemental.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `calculadora_moviment_circular_mcu_mcua` | `cinematica_elemental.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `calculadora_cinematica_general_3d` | `clasica_motor.py` | PHY-MEC-001 | EXISTENTE-CÓDIGO |
| `calculadora_dinamica_newton_general` | `clasica_motor.py` | PHY-MEC-003 | EXISTENTE-CÓDIGO |
| `calculadora_energia_pozo_potencial_general` | `clasica_motor.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `calculadora_sistemes_particules_colisions_general` | `clasica_motor.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `calculadora_solido_rigido_rodadura_general` | `clasica_motor.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `calculadora_termodinamica_processos_cicles_general` | `clasica_motor.py` | PHY-TER-001 | EXISTENTE-CÓDIGO |
| `acustica_potencia_directividad` | `cobertura_clasica.py` | PHY-ACU-001 | EXISTENTE-CÓDIGO |
| `cambio_fase_energia` | `cobertura_clasica.py` | PHY-TER-001 | EXISTENTE-CÓDIGO |
| `ciclos_termicos_avanzados` | `cobertura_clasica.py` | PHY-TER-002 | EXISTENTE-CÓDIGO |
| `destruccion_exergia_proceso` | `cobertura_clasica.py` | PHY-TER-002 | EXISTENTE-CÓDIGO |
| `elasticidad_poisson_corte` | `cobertura_clasica.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `equilibrio_general_2d` | `cobertura_clasica.py` | PHY-MEC-002 | EXISTENTE-CÓDIGO |
| `fuerza_hidrostatica_plana` | `cobertura_clasica.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `instrumentos_opticos_aumentos` | `cobertura_clasica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `intercambiador_calor_ntu` | `cobertura_clasica.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `mareas_potencial_efectivo` | `cobertura_clasica.py` | PHY-GRA-001 | EXISTENTE-CÓDIGO |
| `ondas_dispersion_viga` | `cobertura_clasica.py` | PHY-WAV-002 | EXISTENTE-CÓDIGO |
| `perdida_carga_darcy` | `cobertura_clasica.py` | PHY-FLU-002 | EXISTENTE-CÓDIGO |
| `superconductor_criticos` | `cobertura_clasica.py` | PHY-MAT-004 | EXISTENTE-CÓDIGO |
| `tensor_inercia_rotacion_3d` | `cobertura_clasica.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `banda_parabolica_dos` | `cobertura_fundamental.py` | PHY-SEM-001 | EXISTENTE-CÓDIGO |
| `elasticidad_deformacion` | `cobertura_fundamental.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `exergia_flujo_gas_ideal` | `cobertura_fundamental.py` | PHY-TER-002 | EXISTENTE-CÓDIGO |
| `fibra_optica_parametros` | `cobertura_fundamental.py` | PHY-PHO-002 | EXISTENTE-CÓDIGO |
| `semiconductor_canonico` | `cobertura_fundamental.py` | PHY-MAT-001 | EXISTENTE-CÓDIGO |
| `viga_biapoyada_cargas` | `cobertura_fundamental.py` | PHY-MEC-002 | EXISTENTE-CÓDIGO |
| `choque_con_muelle_1d` | `colisiones.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `colision_dos_cuerpos_1d` | `colisiones.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `colision_masa_pesada` | `colisiones.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `energia_solido_rodante` | `colisiones.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `teorema_konig_energia` | `colisiones.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `adaptacio_galvanometre_amperimetre_voltimetre` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `associacio_resistencies_xarxes` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `balanc_potencia_fem_bateria` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `lleis_kirchhoff_malles_nusos` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `maxima_transferencia_potencia` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `resistencia_geometria_temperatura` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `transitori_circuit_rc_carrega_descarrega` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `velocitat_deriva_densitat_corrent` | `corrent_continu.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `calculadora_efecte_fotoelectric_compton` | `cuantica_estat_solid.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `calculadora_radiacio_cos_negre_planck` | `cuantica_estat_solid.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `calculadora_schrodinger_pou_i_tunel` | `cuantica_estat_solid.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `calculadora_semiconductors_fermi_i_dopatge` | `cuantica_estat_solid.py` | PHY-MAT-001 | EXISTENTE-CÓDIGO |
| `cuna_sin_rozamiento` | `dinamica.py` | PHY-MEC-003 | EXISTENTE-CÓDIGO |
| `curva_peraltada_rozamiento` | `dinamica.py` | PHY-MEC-003 | EXISTENTE-CÓDIGO |
| `escalera_apoyada_estatica` | `dinamica.py` | PHY-MEC-002 | EXISTENTE-CÓDIGO |
| `friccion_viscosa_1d` | `dinamica.py` | PHY-MEC-003 | EXISTENTE-CÓDIGO |
| `gravedad_efectiva` | `dinamica.py` | PHY-GRA-001 | EXISTENTE-CÓDIGO |
| `impulso_y_momento_lineal` | `dinamica.py` | PHY-MEC-003 | EXISTENTE-CÓDIGO |
| `leyes_newton` | `dinamica.py` | PHY-MEC-003 | EXISTENTE-CÓDIGO |
| `calculadora_electromagnetisme_canonico_pau` | `electromagnetisme_canonico.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `calculadora_conductors_i_capacitat_general` | `electromagnetisme_motor.py` | PHY-ELC-002 | EXISTENTE-CÓDIGO |
| `calculadora_distribucio_lineal_general` | `electromagnetisme_motor.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `calculadora_electrostatica_continua_simetries` | `electromagnetisme_motor.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `calculadora_induccio_i_acoblament_general` | `electromagnetisme_motor.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `calculadora_magnetostatica_corrents_general` | `electromagnetisme_motor.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `calculadora_potencial_camp_3d_poisson` | `electromagnetisme_motor.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `calculadora_poynting_i_medis_general` | `electromagnetisme_motor.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `canvi_base_cilindriques_esferiques` | `electrostatica.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `dipol_electric_eixos` | `electrostatica.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `energia_electrostica_sistema_puntual` | `electrostatica.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `equilibri_conductors_esferics_connectats` | `electrostatica.py` | PHY-ELC-002 | EXISTENTE-CÓDIGO |
| `potencial_distribucions_continues_canoniques` | `electrostatica.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `potencial_sistema_carregues_puntuals` | `electrostatica.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `ruptura_dielectrica_van_der_graaff` | `electrostatica.py` | PHY-ELC-002 | EXISTENTE-CÓDIGO |
| `analisis_pozo_potencial_1d` | `energia.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `despegue_cupula_esferica` | `energia.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `pendulo_vertical_huygens` | `energia.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `potencial_lennard_jones` | `energia.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `talud_cilindrico_despegue` | `energia.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `trabajo_circulacion_poligonal` | `energia.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `trabajo_y_potencia` | `energia.py` | PHY-MEC-004 | EXISTENTE-CÓDIGO |
| `calibracion_instrumento` | `errores.py` | PHY-EXP-001 | EXISTENTE-CÓDIGO |
| `estadistica_experimental` | `errores.py` | PHY-EXP-001 | EXISTENTE-CÓDIGO |
| `propagacion_errores` | `errores.py` | PHY-EXP-001 | EXISTENTE-CÓDIGO |
| `regresion_experimental` | `errores.py` | PHY-EXP-002 | EXISTENTE-CÓDIGO |
| `atmosfera_barometrica_distribucion` | `estadistica_termica.py` | PHY-STA-001 | EXISTENTE-CÓDIGO |
| `distribucion_maxwell_boltzmann_energias` | `estadistica_termica.py` | PHY-STA-001 | EXISTENTE-CÓDIGO |
| `distribucion_maxwell_boltzmann_velocidades` | `estadistica_termica.py` | PHY-STA-001 | EXISTENTE-CÓDIGO |
| `entropia_boltzmann` | `estadistica_termica.py` | PHY-TER-002 | EXISTENTE-CÓDIGO |
| `niveles_poblacion_boltzmann` | `estadistica_termica.py` | PHY-STA-001 | EXISTENTE-CÓDIGO |
| `variacion_entropia_gas_ideal` | `estadistica_termica.py` | PHY-TER-002 | EXISTENTE-CÓDIGO |
| `contacto_metal_semiconductor` | `estado_solido.py` | PHY-SEM-005 | EXISTENTE-CÓDIGO |
| `heterounion_bandas` | `estado_solido.py` | PHY-SEM-005 | EXISTENTE-CÓDIGO |
| `recombinacion_srh` | `estado_solido.py` | PHY-SEM-004 | EXISTENTE-CÓDIGO |
| `transporte_semiconductor_canonico` | `estado_solido.py` | PHY-SEM-004 | EXISTENTE-CÓDIGO |
| `union_pn_canonica` | `estado_solido.py` | PHY-DEV-001 | EXISTENTE-CÓDIGO |
| `densitat_volum_no_uniforme_esfera_cilindre` | `examens_upc_electromagnetisme.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `distribucio_lineal_no_uniforme_arc_varetes` | `examens_upc_electromagnetisme.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `esferes_conductores_closca_connexio_terra` | `examens_upc_electromagnetisme.py` | PHY-ELC-002 | EXISTENTE-CÓDIGO |
| `espira_poligonal_regular_biot_savart` | `examens_upc_electromagnetisme.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `fil_indefinit_espira_rectangular_forca_i_fem` | `examens_upc_electromagnetisme.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `ona_electromagnetica_propagacio_arbitraria` | `examens_upc_electromagnetisme.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `potencial_polinomic_i_flux_cub` | `examens_upc_electromagnetisme.py` | PHY-ELC-001 | EXISTENTE-CÓDIGO |
| `solenoide_amb_espira_giratoria_acoblament` | `examens_upc_electromagnetisme.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `colision_relativista_conservacion` | `fab_fotonica_moderna.py` | PHY-PAR-001 | EXISTENTE-CÓDIGO |
| `guia_canal_efectivo` | `fab_fotonica_moderna.py` | PHY-PHO-003 | EXISTENTE-CÓDIGO |
| `litografia_resolucion_dosis` | `fab_fotonica_moderna.py` | PHY-FAB-002 | EXISTENTE-CÓDIGO |
| `niveles_atomicos_hidrogenoides` | `fab_fotonica_moderna.py` | PHY-ATM-001 | EXISTENTE-CÓDIGO |
| `biot_savart_carrega_i_element_corrent` | `fonts_camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `camp_fil_rectilini_i_espira_poligonal` | `fonts_camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `espira_circular_i_bobina_helmholtz` | `fonts_camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `forca_entre_fils_paral_lels_i_balanca_corrent` | `fonts_camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `llei_ampere_geometries_simetriques` | `fonts_camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `magnetisme_materia_susceptibilitat_curie` | `fonts_camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `solenoide_camp_interior_i_extrems` | `fonts_camp_magnetic.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `enlace_optico_modulado` | `fotonica.py` | PHY-PHO-001 | EXISTENTE-CÓDIGO |
| `fibra_dispersion_modal` | `fotonica.py` | PHY-PHO-002 | EXISTENTE-CÓDIGO |
| `calculadora_gravitacio_kepler_orbites` | `gravitacio_i_fluids.py` | PHY-GRA-001 | EXISTENTE-CÓDIGO |
| `calculadora_hidrodinamica_bernoulli_poiseuille` | `gravitacio_i_fluids.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `calculadora_hidrostatica_arquimedes` | `gravitacio_i_fluids.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `calculadora_maniobres_hohmann` | `gravitacio_i_fluids.py` | PHY-GRA-001 | EXISTENTE-CÓDIGO |
| `calculadora_guia_ones_rectangular_i_slab` | `guies_dones_i_incidencia.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_incidencia_oblicua_i_conductors` | `guies_dones_i_incidencia.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `autoinduccio_geometries_canoniques` | `induccio_magnetica.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `energia_densitat_magnetica_inductor` | `induccio_magnetica.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `fem_moviment_vareta_rails_frenat` | `induccio_magnetica.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `generador_corrent_altern_i_bobina_giratoria` | `induccio_magnetica.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `inductancia_mutua_solenoides` | `induccio_magnetica.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `llei_faraday_camp_induit_no_conservatiu` | `induccio_magnetica.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `transitori_circuit_rl_i_superconductivitat` | `induccio_magnetica.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `cristalografia_reticular` | `materiales_avanzados.py` | PHY-MAT-002 | EXISTENTE-CÓDIGO |
| `cuasi_fermi_no_equilibrio` | `materiales_avanzados.py` | PHY-SEM-004 | EXISTENTE-CÓDIGO |
| `difusion_arrhenius` | `materiales_avanzados.py` | PHY-MAT-003 | EXISTENTE-CÓDIGO |
| `fracciones_fase_palanca` | `materiales_avanzados.py` | PHY-MAT-003 | EXISTENTE-CÓDIGO |
| `masas_efectivas_dos` | `materiales_avanzados.py` | PHY-SEM-001 | EXISTENTE-CÓDIGO |
| `vacantes_concentracion` | `materiales_avanzados.py` | PHY-MAT-003 | EXISTENTE-CÓDIGO |
| `antena_dipol_radiacio_i_espectre` | `maxwell_ones.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `corrent_desplacament_camp_induit_condensador` | `maxwell_ones.py` | PHY-MAX-001 | EXISTENTE-CÓDIGO |
| `equacions_maxwell_sistema_integral` | `maxwell_ones.py` | PHY-MAX-001 | EXISTENTE-CÓDIGO |
| `ona_electromagnetica_plana_relacions` | `maxwell_ones.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `operadors_diferencials_maxwell` | `maxwell_ones.py` | PHY-MAX-001 | EXISTENTE-CÓDIGO |
| `pressio_radiacio_i_propulsio_fotonica` | `maxwell_ones.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `vector_poynting_i_intensitat` | `maxwell_ones.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_medis_amb_perdues_general` | `medis_amb_perdues.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `cable_coaxial_energia_magnetica_densitat` | `medis_dielectrics_magnetics.py` | PHY-IND-001 | EXISTENTE-CÓDIGO |
| `cable_coaxial_poynting_dissipacio` | `medis_dielectrics_magnetics.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `cilindre_corrent_azimutal_faraday_poynting` | `medis_dielectrics_magnetics.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `condensador_amb_placa_conductora_intermitja` | `medis_dielectrics_magnetics.py` | PHY-ELC-002 | EXISTENTE-CÓDIGO |
| `condensador_multicapa_dielectrics` | `medis_dielectrics_magnetics.py` | PHY-ELC-002 | EXISTENTE-CÓDIGO |
| `conductor_bimetal_lic_coaxial_paral_lel` | `medis_dielectrics_magnetics.py` | PHY-COR-001 | EXISTENTE-CÓDIGO |
| `escorca_dielectrica_carrega_puntual` | `medis_dielectrics_magnetics.py` | PHY-ELC-002 | EXISTENTE-CÓDIGO |
| `momento_cinetico_particula` | `momento_cinetico.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `momento_fuerza_y_fuerzas_centrales` | `momento_cinetico.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `rotacion_radio_variable` | `momento_cinetico.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `aberracion_cromatica_lente` | `oleada2_cierre.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `aberracion_esferica_lente` | `oleada2_cierre.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `aleta_e_intercambiador_cruzado` | `oleada2_cierre.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `balance_volumen_control` | `oleada2_cierre.py` | PHY-TER-001 | EXISTENTE-CÓDIGO |
| `batidos_ondas` | `oleada2_cierre.py` | PHY-ACU-001 | EXISTENTE-CÓDIGO |
| `campo_cercano_lejano_dipolo` | `oleada2_cierre.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `equilibrio_general_3d` | `oleada2_cierre.py` | PHY-MEC-002 | EXISTENTE-CÓDIGO |
| `espectro_ruido_acustico` | `oleada2_cierre.py` | PHY-ACU-001 | EXISTENTE-CÓDIGO |
| `histeresis_magnetica_puntos` | `oleada2_cierre.py` | PHY-MAG-001 | EXISTENTE-CÓDIGO |
| `membrana_circular_modos` | `oleada2_cierre.py` | PHY-WAV-002 | EXISTENTE-CÓDIGO |
| `membrana_rectangular_modos` | `oleada2_cierre.py` | PHY-WAV-002 | EXISTENTE-CÓDIGO |
| `numeros_adimensionales` | `oleada2_cierre.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `osciladores_acoplados_modos_normales` | `oleada2_cierre.py` | PHY-WAV-001 | EXISTENTE-CÓDIGO |
| `plasticidad_endurecimiento_puntos` | `oleada2_cierre.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `potencial_efectivo_orbita` | `oleada2_cierre.py` | PHY-GRA-001 | EXISTENTE-CÓDIGO |
| `potenciales_gauge` | `oleada2_cierre.py` | PHY-MAX-001 | EXISTENTE-CÓDIGO |
| `precesion_y_rotacion_libre` | `oleada2_cierre.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `rotacion_libre_euler_general` | `oleada2_cierre.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `tension_superficial_presion` | `oleada2_cierre.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `tensor_tensiones_2d` | `oleada2_cierre.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `transmisibilidad_vibracion` | `oleada2_cierre.py` | PHY-WAV-001 | EXISTENTE-CÓDIGO |
| `verificacion_contorno_interfaz` | `oleada2_cierre.py` | PHY-MAX-001 | EXISTENTE-CÓDIGO |
| `conversio_temporal_fasorial_i_poynting` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `difraccio_obertura_i_criteri_ona_plana` | `ones_electromagnetiques_cw.py` | PHY-OPT-002 | EXISTENTE-CÓDIGO |
| `espectre_freq_i_propagacio_medi` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `flux_potencia_superficie_finita_apertura` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `inversio_parametres_ona_plana_i_potencia` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `ona_plana_1d_harmonico_medi` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `ona_plana_3d_complexa_transversalitat` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `ona_plana_condicions_contorn_fase_i_polaritzacio` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `ona_plana_medi_permetivitat_i_potencia_ajustada` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `ona_plana_triada_ortogonal_camp_i_propagacio` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `reconstruccio_ona_restriccions_geometriches` | `ones_electromagnetiques_cw.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_camps_curvilinis_i_vectors` | `ones_electromagnetiques_motor.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_emissio_superficial_corrent` | `ones_electromagnetiques_motor.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_medis_estratificats_slabs` | `ones_electromagnetiques_motor.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_ona_plana_general` | `ones_electromagnetiques_motor.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_polaritzacio_i_cascada_retardadors` | `ones_electromagnetiques_motor.py` | PHY-OPT-002 | EXISTENTE-CÓDIGO |
| `calculadora_polsos_electromagnetics` | `ones_electromagnetiques_motor.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_sensors_triangulacio_multicami` | `ones_electromagnetiques_motor.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `descomposicio_vectorial_i_projeccio` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-001 | EXISTENTE-CÓDIGO |
| `escalfament_termic_pols_electromagnetic` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `incidencia_normal_dielectric_reflexio_transmissio` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `lamina_corrent_emissio_ones_hertz` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `multiples_reflexions_slab_dielectric` | `ones_electromagnetiques_pulsades.py` | PHY-OPT-002 | EXISTENTE-CÓDIGO |
| `ona_plana_direccio_arbitraria_i_retards` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `ona_pulsada_parametres_i_fwhm` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `radar_pulsat_abast_atenuacio_i_ambiguitat` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `transformacio_camps_coordenades_curvilinies` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-001 | EXISTENTE-CÓDIGO |
| `triangulacio_radar_directe_i_reflexio_terra` | `ones_electromagnetiques_pulsades.py` | PHY-MAX-002 | EXISTENTE-CÓDIGO |
| `calculadora_lents_primes_i_dioptres` | `optica_geometrica_abcd.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `calculadora_optica_matricial_abcd` | `optica_geometrica_abcd.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `calculadora_snell_reflexio_total` | `optica_geometrica_abcd.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `calculadora_difraccio_fraunhofer_i_xarxes` | `optica_ondulatoria.py` | PHY-OPT-002 | EXISTENTE-CÓDIGO |
| `calculadora_interferencia_young_films` | `optica_ondulatoria.py` | PHY-OPT-002 | EXISTENTE-CÓDIGO |
| `calculadora_polaritzacio_malus_brewster` | `optica_ondulatoria.py` | PHY-OPT-002 | EXISTENTE-CÓDIGO |
| `oscilador_amortiguado` | `oscilaciones.py` | PHY-WAV-001 | EXISTENTE-CÓDIGO |
| `oscilador_armonico_simple` | `oscilaciones.py` | PHY-WAV-001 | EXISTENTE-CÓDIGO |
| `oscilador_forzado_estacionario` | `oscilaciones.py` | PHY-WAV-001 | EXISTENTE-CÓDIGO |
| `calculadora_fisica_nuclear_i_particules` | `relativitat_nuclear_particules.py` | PHY-NUC-001 | EXISTENTE-CÓDIGO |
| `calculadora_fisica_relativista_especial` | `relativitat_nuclear_particules.py` | PHY-REL-001 | EXISTENTE-CÓDIGO |
| `integrador_edo_convergencia` | `simulacion.py` | PHY-CMP-001 | EXISTENTE-CÓDIGO |
| `simulacion_calor_1d_explicita` | `simulacion.py` | PHY-CMP-002 | EXISTENTE-CÓDIGO |
| `centro_de_masas_continuo` | `sistema_particulas.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `centro_de_masas_discreto` | `sistema_particulas.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `centro_masas_barra_no_uniforme` | `sistema_particulas.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `masa_reducida_y_dos_cuerpos` | `sistema_particulas.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `momento_cinetico_sistema` | `sistema_particulas.py` | PHY-MEC-005 | EXISTENTE-CÓDIGO |
| `atwood_con_inercia_polea` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `cilindro_deslizamiento_a_rodadura` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `frenado_zapata_cilindro` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `momento_inercia_compuesto` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `momento_inercia_geometrias` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `rodadura_billar` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `rodadura_plano_inclinado` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `rodadura_rueda` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `teorema_steiner` | `solido_rigido.py` | PHY-MEC-006 | EXISTENTE-CÓDIGO |
| `ciclo_carnot` | `termodinamica.py` | PHY-TER-002 | EXISTENTE-CÓDIGO |
| `ciclo_otto` | `termodinamica.py` | PHY-TER-002 | EXISTENTE-CÓDIGO |
| `equiparticion_energia_gas` | `termodinamica.py` | PHY-TER-001 | EXISTENTE-CÓDIGO |
| `gas_ideal_estado` | `termodinamica.py` | PHY-TER-001 | EXISTENTE-CÓDIGO |
| `oscilaciones_piston_gas` | `termodinamica.py` | PHY-TER-001 | EXISTENTE-CÓDIGO |
| `proceso_termodinamico` | `termodinamica.py` | PHY-TER-001 | EXISTENTE-CÓDIGO |
| `conduccion_cilindrica_transitorio` | `transferencia_calor.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `conduccion_termica_fourier` | `transferencia_calor.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `conveccion_termica` | `transferencia_calor.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `equilibrio_termico_contacto` | `transferencia_calor.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `ley_desplazamiento_wien` | `transferencia_calor.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `radiacion_stefan_boltzmann` | `transferencia_calor.py` | PHY-CAL-001 | EXISTENTE-CÓDIGO |
| `calculadora_vibracions_ones_harmonica_optica` | `vibracions_ones_optica.py` | PHY-WAV-001 | EXISTENTE-CÓDIGO |

| `simulacion_calor_2d_explicita` | `simulacion.py` | PHY-CMP-002 | EXISTENTE-CÓDIGO |
| `magnetizacion_langevin_brillouin` | `huecos_fisica.py` | PHY-MAT-004 | EXISTENTE-CÓDIGO |
| `viscoelasticidad_kelvin_voigt` | `huecos_fisica.py` | PHY-MAT-005 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_rotovibracionales` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `umbral_produccion_relativista` | `huecos_fisica.py` | PHY-PAR-002 | EXISTENTE-CÓDIGO |
| `tensor_tensiones_3d_principales` | `huecos_fisica.py` | PHY-FLU-001 | EXISTENTE-CÓDIGO |
| `aberraciones_seidel_aplicacion` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `oscilador_cuantico_armonico` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `colision_relativista_creacion` | `huecos_fisica.py` | PHY-PAR-002 | EXISTENTE-CÓDIGO |
| `histeresis_play_preisach_elemental` | `huecos_fisica.py` | PHY-MAT-004 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_acoplados` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `secciones_eficaces_reaccion` | `huecos_fisica.py` | PHY-NUC-001 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_anarmonicos` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `dinamica_inversa_fuerza_variable` | `huecos_fisica.py` | PHY-MEC-007 | EXISTENTE-CÓDIGO |
| `seidel_desde_traza_paraxial` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `operadores_escalera_armonico` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_distorsion_centrifuga` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `seidel_desde_geometria` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `colision_relativista_multicuerpo` | `huecos_fisica.py` | PHY-PAR-002 | EXISTENTE-CÓDIGO |
| `seidel_con_stop_desplazado` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `seidel_stop_desde_posicion` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `dinamica_inversa_analitica` | `huecos_fisica.py` | PHY-MEC-007 | EXISTENTE-CÓDIGO |
| `trazado_optico_completo` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `operadores_momento_angular` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_orden_superior` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `rotor_rigido_energetico` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `particula_caja_3d` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `esperanzas_hidrogenoides` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `pozo_finito_1d_enlazados` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `oscilador_3d_isotropo` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `acoplamiento_momento_angular` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `trazado_optico_conico` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `sensibilidad_tolerancias_optica` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `presupuesto_tolerancias_optica` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `presupuesto_tolerancias_correlacionado` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `epsilon_stop_trazado_exacto` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `trazado_optico_asferico` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `trazado_optico_skew_3d` | `huecos_fisica.py` | PHY-OPT-001 | EXISTENTE-CÓDIGO |
| `colision_relativista_dinamica` | `huecos_fisica.py` | PHY-PAR-001 | EXISTENTE-CÓDIGO |
| `colision_relativista_dinamica_inelastica` | `huecos_fisica.py` | PHY-PAR-002 | EXISTENTE-CÓDIGO |
| `sistema_dos_estados_cuantico` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `decaimiento_cascada_tres_cuerpos` | `huecos_fisica.py` | PHY-PAR-002 | EXISTENTE-CÓDIGO |
| `sistema_tres_niveles_cuantico` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `sistema_n_niveles_cuantico` | `huecos_fisica.py` | PHY-QNT-001 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_tercer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuarto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quinto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_sexto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_septimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_octavo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_noveno_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_undecimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_duodecimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimotercero_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimocuarto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimoquinto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimosexto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimoseptimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimoctavo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_decimonoveno_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimoprimer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimosegundo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimotercer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimocuarto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimoquinto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimosexto_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimoseptimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimoctavo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_vigesimonoveno_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimoprimer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimosegundo_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimotercer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimocuartos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimoquintos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimosextos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimoseptimos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimoctavos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_trigesimonovenos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimoprimer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimosegundos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimotercer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimocuartos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimoquintos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimosextos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimoseptimos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimoctavos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_cuadragesimonovenos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimoprimer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimosegundos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimotercer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimocuartos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimoquintos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimosextos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimoseptimos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimoctavos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_quincuagesimonovenos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_sexagesimos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_sexagesimoprimer_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
| `niveles_moleculares_sexagesimosegundos_orden` | `huecos_fisica.py` | PHY-ATM-002 | EXISTENTE-CÓDIGO |
## B. Símbolos públicos no-operación (contrato, catálogos, corrector, enunciado, inventario)

| Símbolo | Fichero | PHY-ID |
|---|---|---|
| `calculadoras.OPERACIONES` | `src/academic_core/domain/circuits/physics/calculadoras.py` | PHY-CORE-003 |
| `calculadoras.calcular` | `src/academic_core/domain/circuits/physics/calculadoras.py` | PHY-CORE-003 |
| `constantes.CATALOGO` | `src/academic_core/domain/circuits/physics/constantes.py` | PHY-CORE-002 |
| `constantes.Constante` | `src/academic_core/domain/circuits/physics/constantes.py` | PHY-CORE-002 |
| `constantes.VERSION` | `src/academic_core/domain/circuits/physics/constantes.py` | PHY-CORE-002 |
| `constantes.obtener` | `src/academic_core/domain/circuits/physics/constantes.py` | PHY-CORE-002 |
| `constantes.valor` | `src/academic_core/domain/circuits/physics/constantes.py` | PHY-CORE-002 |
| `contrato.CONTRACT_VERSION` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.ModeloFisico` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-001 |
| `contrato.PeticionFisica` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-001 |
| `contrato.ResultadoFisica` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.angulo_rad` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.error` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.falta` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.num` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.num_en` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.req` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.unsupported` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `contrato.vector` | `src/academic_core/domain/circuits/physics/contrato.py` | PHY-CORE-003 |
| `corrector.Correccion` | `src/academic_core/domain/circuits/physics/corrector.py` | PHY-CORE-004 |
| `corrector.Diagnostico` | `src/academic_core/domain/circuits/physics/corrector.py` | PHY-CORE-004 |
| `corrector.diagnosticar` | `src/academic_core/domain/circuits/physics/corrector.py` | PHY-CORE-004 |
| `corrector.parse_unidad` | `src/academic_core/domain/circuits/physics/corrector.py` | PHY-CORE-004 |
| `enunciado.ACRONIMOS` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.ALIAS` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.BorradorEnunciado` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.Extraccion` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.Sugerencia` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.extraer_datos` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.proponer_borrador` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.proponer_borrador_apartados` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.recomendar_operaciones` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `enunciado.recomendar_por_apartados` | `src/academic_core/domain/circuits/physics/enunciado.py` | PHY-ACA-001 |
| `errores.contar_cifras_significativas` | `src/academic_core/domain/circuits/physics/errores.py` | PHY-EXP-001 |
| `errores.formatear_cifra_error` | `src/academic_core/domain/circuits/physics/errores.py` | PHY-EXP-001 |
| `inventario.MAPA_PHY` | `src/academic_core/domain/circuits/physics/inventario.py` | PHY-ACA-002 |
| `inventario.PHY_VALIDOS` | `src/academic_core/domain/circuits/physics/inventario.py` | PHY-ACA-002 |
| `inventario.phy_de_operacion` | `src/academic_core/domain/circuits/physics/inventario.py` | PHY-ACA-002 |
| `latex_fisica.componentes` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.dato` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.ec` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.ec_vector` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.num` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.plantillas_cruz` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.plantillas_suma` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.sistema` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.texto` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.unidad` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `latex_fisica.vector` | `src/academic_core/domain/circuits/physics/latex_fisica.py` | PHY-VIS-001 |
| `materiales.CATALOGO_MATERIALES` | `src/academic_core/domain/circuits/physics/materiales.py` | PHY-INT-002 |
| `materiales.MaterialCatalogo` | `src/academic_core/domain/circuits/physics/materiales.py` | PHY-INT-002 |
| `materiales.VERSION` | `src/academic_core/domain/circuits/physics/materiales.py` | PHY-INT-002 |
| `materiales.eg_ev` | `src/academic_core/domain/circuits/physics/materiales.py` | PHY-INT-002 |
| `materiales.obtener_material` | `src/academic_core/domain/circuits/physics/materiales.py` | PHY-INT-002 |
| `muestras.MUESTRAS` | `src/academic_core/domain/circuits/physics/muestras.py` | PHY-CORE-003 |
| `muestras.audita_laboratorio_fisica` | `src/academic_core/domain/circuits/physics/muestras.py` | PHY-CORE-003 |
| `unidades.a_si` | `src/academic_core/domain/circuits/physics/unidades.py` | PHY-CORE-002 |
| `unidades.convertir` | `src/academic_core/domain/circuits/physics/unidades.py` | PHY-CORE-002 |
| `unidades.parse_unidad` | `src/academic_core/domain/circuits/physics/unidades.py` | PHY-CORE-002 |
| `unidades.unidad_base_de_dimension` | `src/academic_core/domain/circuits/physics/unidades.py` | PHY-CORE-002 |
| `unidades.unidad_esperada_de_clave` | `src/academic_core/domain/circuits/physics/unidades.py` | PHY-CORE-002 |

## C. Superficies de UI enlazadas

| Superficie | Fichero | PHY-ID |
|---|---|---|
| `ui/optoelectronica.CelulaSolarPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 |
| `ui/optoelectronica.FotodetectorPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 |
| `ui/optoelectronica.HeterounionPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-DEV-001 |
| `ui/optoelectronica.LaserPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 |
| `ui/optoelectronica.LedPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 |
| `ui/physics_lab.BLOQUES_FISICA` | `src/academic_core/ui/physics_lab.py` | PHY-VIS-001 |
| `ui/physics_lab.PhysicsLabPanel` | `src/academic_core/ui/physics_lab.py` | PHY-ACA-001 |
| `ui/physics_lab.VisorTrazaFisica` | `src/academic_core/ui/physics_lab.py` | PHY-VIS-001 |

## D. Gates de dispositivos enlazados (frontera PHY-DEV-002)

| Gate | Fichero | PHY-ID | Alcance declarado |
|---|---|---|---|
| `GATE-F8H` | `docs/gates/GATE-F8H.md` | PHY-DEV-002 | Gate original F8-H; alcance exacto en el fichero del gate y en §9.38.1 del spec. |
| `GATE-F8I` | `docs/gates/GATE-F8I.md` | PHY-DEV-002 | Gate original F8-I; alcance exacto en el fichero del gate y en §9.38.1 del spec. |
| `GATE-F8J` | `docs/gates/GATE-F8J.md` | PHY-DEV-002 | Gate original F8-J; alcance exacto en el fichero del gate y en §9.38.1 del spec. |
| `GATE-F8K` | `docs/gates/GATE-F8K.md` | PHY-DEV-002 | MOSFET Level1/Shichman-Hodges, JFET cuadratico y diodos Zener/LED/Schottky/fotodiodo en DC; exclusiones originales (transitorio, capacitancias, ruido, BSIM/RF, dinamica optica, resistencias serie) en §9.38.1. |

## E. Capacidades del núcleo común (no son operaciones)

| Capacidad | PHY-ID | Símbolo / fichero | Tests |
|---|---|---|---|
| Modelo físico versionado + validación de hipótesis | PHY-CORE-001 | `ModeloFisico` en `physics/contrato.py` | `test_fisica_nucleo_comun.py` |
| Catálogo de constantes con procedencia e incertidumbre | PHY-CORE-002 | `physics/constantes.py` (`CATALOGO`, `valor`) | `test_fisica_nucleo_comun.py` |
| Contrato de resultados con incertidumbre y tipo de solución | PHY-CORE-003 | `ResultadoFisica` (`contrato.py`, `errores.py`) | `test_fisica_nucleo_comun.py` |
| Corrector físico (dimensional/signo/álgebra/magnitud/procedimiento) | PHY-CORE-004 | `physics/corrector.py` (`diagnosticar`) | `test_fisica_nucleo_comun.py` |
| Adaptador al motor común de unidades (entradas/salidas) | PHY-CORE-002 | `physics/unidades.py`; `num()` y `dimensiones()` en `contrato.py` | `test_fisica_nucleo_comun.py` |
| Catálogo canónico de materiales y Eg(T) | PHY-INT-002 / PHY-MAT-001 | `physics/materiales.py`; `MATERIALES` derivado en Circuits | `test_fisica_nucleo_comun.py` |
| Asistente de enunciado (sugerencia + borrador) | PHY-ACA-001 | `physics/enunciado.py` | `test_fisica_enunciado.py` |
| Selector UI sincronizado con el registro | PHY-VIS-001 (parcial) | `BLOQUES_FISICA` en `ui/physics_lab.py` | `test_fisica_latex_visor.py` |

Fuera de la oleada 1 (spec §9.24): visualización científica completa (§9.15,
oleada 3), experimentación/simulación (§9.13-9.14, oleada 4), física moderna y
materiales ampliados (oleada 5) y validación externa (oleada 6). PHY-MAT-002..005,
PHY-SEM-001..005 (salvo la base de materiales de esta tabla), PHY-FAB-*,
PHY-PHO-* y PHY-INT-003 siguen según el estado de §9.36.


## F. Símbolos de Circuits (semiconductores/optoelectrónica) enlazados a PHY + CI-DEV

Fuente: `__all__` de `fisica_semiconductores`, `semiconductores` y
`optoelectronica` (dominio Circuits) más los paneles UI de optoelectrónica;
CI-DEV y tests salen de las filas de `CIRCUITS_MATRIX.md` (con overrides
documentados en `inventario.py` para las clases cuyo nombre no figura en la
matriz pero sí su factoría). `calc_cristal` no tiene fila CI-DEV propia (spec
CI-9.1 §9.1 de Circuits) y `HeterounionPanel` no tiene test directo de UI:
ambos quedan como huecos explícitos en la puerta, no rellenados.

| Símbolo | Fichero | PHY | CI-DEV | Tests |
|---|---|---|---|---|
| `fisica_semiconductores.DiagramaBandas` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-SEM-001,PHY-DEV-001 | CI-DEV-07 | test_circuits_ci9_1_semiconductores.py |
| `fisica_semiconductores.MATERIALES` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-INT-002 | CI-DEV-01,CI-DEV-02 | test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py,test_circuits_ola53_tabla_materiales.py |
| `fisica_semiconductores.Material` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-INT-002 | CI-DEV-01 | test_circuits_ejercicios_cce_resueltos.py,test_circuits_ejercicios_cce_transitorios.py,test_circuits_examenes_tc_resueltos.py |
| `fisica_semiconductores.calc_corriente_inversa` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-DEV-001 | CI-DEV-10 | test_circuits_ci9_1_semiconductores.py |
| `fisica_semiconductores.calc_cristal` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-MAT-002 | — (sin fila CI-DEV) | test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py |
| `fisica_semiconductores.calc_portadores` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-MAT-001,PHY-SEM-003 | CI-DEV-01 | test_circuits_ci8_ola3.py,test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py |
| `fisica_semiconductores.calc_portadores_fd` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-MAT-001,PHY-SEM-003 | CI-DEV-01 | test_circuits_ci8_ola3.py,test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py |
| `fisica_semiconductores.calc_union_perfil` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-SEM-005,PHY-DEV-001 | CI-DEV-07,CI-DEV-08 | test_circuits_ci34_dispositivos_ext.py,test_circuits_ci8_ola3.py,test_circuits_ci9_1_ngspice.py |
| `fisica_semiconductores.diagrama_bandas` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-SEM-001,PHY-DEV-001 | CI-DEV-07 | test_circuits_ci9_1_semiconductores.py |
| `fisica_semiconductores.fermi_dirac_medio` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-MAT-001,PHY-SEM-003 | CI-DEV-01 | test_circuits_ci9_ola38_semiconductores.py |
| `fisica_semiconductores.svg_bandas` | `src/academic_core/domain/circuits/circuits/fisica_semiconductores.py` | PHY-SEM-001,PHY-DEV-001 | CI-DEV-07 | test_circuits_ci9_1_semiconductores.py |
| `optoelectronica.C_LUZ` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-CORE-002 | CI-DEV-37 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.CelulaSolar` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-39 | test_circuits_ci9_fotodetectores.py |
| `optoelectronica.DimensionadoFV` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-39 | circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py |
| `optoelectronica.Fotodiodo` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-38 | test_circuits_ci34_dispositivos_ext.py,test_circuits_ci9_fotodetectores.py,test_circuits_ci9_optoelectronica.py |
| `optoelectronica.H_PLANCK` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-CORE-002 | CI-DEV-37 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.Heterounion` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-SEM-005 | CI-DEV-21 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.K_BOLTZMANN` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-CORE-002 | CI-DEV-11 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.LAMBDA_UM_EV` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-CORE-002 | CI-DEV-37 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.LED` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-37 | test_aero_e0_enlace.py,test_circuits_actions_reachable.py,test_circuits_ci15_circuitjs_modelos.py |
| `optoelectronica.Laser` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-40 | test_circuits_ci9_laser.py |
| `optoelectronica.ModuloFV` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-39 | circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py |
| `optoelectronica.Q_ELECTRON` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-CORE-002 | CI-DEV-01 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.celula_solar` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-39 | test_circuits_ci9_fotodetectores.py,test_circuits_cierre_no_verificados_oraculos.py |
| `optoelectronica.dimensiona_fotovoltaica` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-39 | circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py |
| `optoelectronica.energia_de_gap` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-37 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.fotodiodo` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-21,CI-DEV-38 | test_circuits_ci34_dispositivos_ext.py,test_circuits_ci9_fotodetectores.py,test_circuits_ci9_optoelectronica.py |
| `optoelectronica.heterounion` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-SEM-005 | CI-DEV-21 | test_circuits_ci16_calculadoras_hilo.py,test_circuits_ci9_optoelectronica.py |
| `optoelectronica.longitud_de_onda` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-37 | test_circuits_ci9_optoelectronica.py |
| `optoelectronica.modo_de_cavidad` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-40 | test_circuits_ci9_laser.py |
| `optoelectronica.modulo_fotovoltaico` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-39 | circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py |
| `optoelectronica.nep` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-38 | circuits_matriz_datos.py,test_aero_calendario.py,test_circuits_ci15_touchstone_reales.py |
| `optoelectronica.responsividad` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-38 | test_circuits_ci9_fotodetectores.py |
| `optoelectronica.ruido_shot` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-38 | test_circuits_ci9_fotodetectores.py |
| `optoelectronica.ruido_termico` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-38 | test_circuits_ci8_ola4.py,test_circuits_ci9_11_catalogo.py,test_circuits_ci9_fotodetectores.py |
| `optoelectronica.separacion_modal` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-40 | test_circuits_ci9_laser.py |
| `optoelectronica.solve_laser` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-40 | test_circuits_ci9_laser.py |
| `optoelectronica.solve_led` | `src/academic_core/domain/circuits/circuits/optoelectronica.py` | PHY-PHO-001 | CI-DEV-21,CI-DEV-37 | test_circuits_ci34_dispositivos_ext.py,test_circuits_ci9_fotodetectores.py,test_circuits_ci9_optoelectronica.py |
| `semiconductores.calc_arrastre_difusion` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-SEM-004 | CI-DEV-03 | test_circuits_ci30_semiconductores.py |
| `semiconductores.calc_cv_dopaje` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-SEM-003 | CI-DEV-09 | test_circuits_ci30_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py |
| `semiconductores.calc_cv_perfil` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-SEM-003 | CI-DEV-09 | test_circuits_ci30_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py |
| `semiconductores.calc_difusion_minoritarios` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-SEM-004 | CI-DEV-06 | test_circuits_ci30_semiconductores.py,test_circuits_dispositivos_inversos.py |
| `semiconductores.calc_diodo_temperatura` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-DEV-001 | CI-DEV-11 | test_circuits_ci30_semiconductores.py,test_circuits_ci9_1_semiconductores.py |
| `semiconductores.calc_estabilidad_termica` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-DEV-001 | CI-DEV-29 | test_circuits_ci30_semiconductores.py |
| `semiconductores.calc_hall` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-SEM-004 | CI-DEV-05 | test_circuits_ci30_semiconductores.py |
| `semiconductores.calc_ruptura` | `src/academic_core/domain/circuits/circuits/semiconductores.py` | PHY-DEV-001 | CI-DEV-14 | test_circuits_ci33_extras.py |
| `ui/optoelectronica.CelulaSolarPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 | CI-DEV-39 | test_circuits_ci9_fotodetectores.py |
| `ui/optoelectronica.FotodetectorPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 | CI-DEV-38 | test_circuits_ci9_fotodetectores.py |
| `ui/optoelectronica.HeterounionPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-SEM-005 | CI-DEV-21 | — (sin test directo) |
| `ui/optoelectronica.LaserPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 | CI-DEV-40 | test_circuits_ci9_laser.py |
| `ui/optoelectronica.LedPanel` | `src/academic_core/ui/optoelectronica.py` | PHY-PHO-001 | CI-DEV-37 | test_circuits_ci9_optoelectronica.py |
