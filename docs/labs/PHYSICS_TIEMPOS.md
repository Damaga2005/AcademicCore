# Tiempos del motor de Física

Medido con `tools/physics_tiempos.py` en Python 3.13.18, Linux, sobre el ejemplo de cada operación. Milisegundos, mediana. Otra máquina u otros datos darán otras cifras.

Por debajo de 1 ms: cálculo 325 de 332; cálculo más paso a paso 32 de 332.
Las fórmulas de una operación no se ejecutan por separado: el tiempo es el de la operación entera.

| Operación | Fórmulas | Cálculo (ms) | Con paso a paso (ms) | Bajar de 1 ms |
|---|--:|--:|--:|---|
| `navier_stokes_canal_2d` | 2 | 77.421 | 170.15 | No. Cientos de pasos de tiempo con FFT; ni compilado es probable sin reducir rejilla o pasos |
| `operadors_diferencials_maxwell` | 3 | 19.456 | 87.46 | No calculando. Es álgebra simbólica; solo una caché la bajaría, y solo al repetir |
| `simulacion_calor_2d_explicita` | 2 | 14.193 | 32.82 | Dudoso. Miles de subpasos; requeriría código compilado (dependencia nueva) |
| `simulacion_calor_1d_explicita` | 2 | 11.229 | 26.29 | Estimo que sí con código compilado (dependencia nueva); no probado |
| `rotacion_libre_euler_general` | 1 | 3.280 | 12.36 | Estimo que sí con código compilado; RK4 de miles de pasos en Python puro; no probado |
| `esperanzas_hidrogenoides` | 3 | 2.997 | 11.78 | Estimo que sí vectorizando la integral; cambiaría los últimos bits; no probado |
| `periodo_oscilacion_cuadratura` | 1 | 2.776 | 19.63 | Estimo que sí vectorizando Simpson; cambiaría los últimos bits; no probado |
| `masa_variable_general` | 2 | 0.517 | 8.42 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_distribucio_lineal_general` | 3 | 0.453 | 5.27 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `distribucio_lineal_no_uniforme_arc_varetes` | 2 | 0.427 | 5.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `presupuesto_tolerancias_correlacionado` | 1 | 0.411 | 20.41 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `integrador_edo_convergencia` | 3 | 0.375 | 6.18 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transitori_circuit_rc_carrega_descarrega` | 3 | 0.338 | 8.89 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `magnetizacion_langevin_brillouin` | 3 | 0.331 | 3.80 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_electrostatica_continua_simetries` | 2 | 0.316 | 7.96 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `densitat_volum_no_uniforme_esfera_cilindre` | 3 | 0.294 | 7.59 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `presupuesto_tolerancias_optica` | 1 | 0.280 | 18.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `solenoide_camp_interior_i_extrems` | 1 | 0.206 | 3.02 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transitori_circuit_rl_i_superconductivitat` | 3 | 0.204 | 1.67 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `movimiento_relativo_rotatorio` | 2 | 0.197 | 2.83 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `energia_densitat_i_forca_condensador` | 3 | 0.177 | 4.42 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sistema_tres_niveles_cuantico` | 1 | 0.175 | 5.62 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `energia_electrostica_sistema_puntual` | 1 | 0.171 | 3.89 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `reconnexio_condensadors_dissipacio` | 2 | 0.166 | 3.34 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `talud_cilindrico_despegue` | 2 | 0.160 | 3.10 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condensador_amb_dielectric_polaritzacio` | 3 | 0.159 | 4.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_potencial_camp_3d_poisson` | 2 | 0.155 | 5.26 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibri_conductors_esferics_connectats` | 2 | 0.153 | 3.35 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_sistema_carregues_puntuals` | 2 | 0.139 | 3.25 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_polinomic_i_flux_cub` | 3 | 0.138 | 5.34 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `lleis_kirchhoff_malles_nusos` | 2 | 0.138 | 3.61 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sistema_n_niveles_cuantico` | 1 | 0.127 | 4.95 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `curva_peraltada_rozamiento` | 2 | 0.125 | 3.68 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_cinematica_general_3d` | 2 | 0.124 | 2.89 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `canvi_base_cilindriques_esferiques` | 2 | 0.122 | 3.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `impulso_y_momento_lineal` | 2 | 0.121 | 2.41 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `moviment_carrega_camp_magnetic` | 3 | 0.117 | 3.11 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `regresion_experimental` | 3 | 0.117 | 3.05 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `escalera_apoyada_estatica` | 3 | 0.114 | 2.94 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_lennard_jones` | 3 | 0.113 | 3.17 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_dunham_completo` | 1 | 0.111 | 3.86 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `distribucion_maxwell_boltzmann_energias` | 2 | 0.110 | 3.73 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trabajo_y_potencia` | 2 | 0.109 | 2.79 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fem_moviment_vareta_rails_frenat` | 4 | 0.106 | 2.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `friccion_viscosa_1d` | 3 | 0.105 | 3.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `espira_circular_i_bobina_helmholtz` | 2 | 0.104 | 1.54 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `dipol_electric_eixos` | 3 | 0.104 | 3.44 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_energia_pozo_potencial_general` | 3 | 0.103 | 1.92 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_forzado_estacionario` | 2 | 0.101 | 4.02 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `experiment_thomson_relacio_qm` | 2 | 0.101 | 2.22 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_armonico_simple` | 3 | 0.099 | 2.67 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `momento_cinetico_particula` | 2 | 0.098 | 2.02 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `forca_lorentz_particula_i_fil` | 2 | 0.096 | 3.92 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `biot_savart_carrega_i_element_corrent` | 1 | 0.095 | 3.47 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_electromagnetisme_canonico_pau` | 3 | 0.094 | 2.68 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `inductancia_mutua_solenoides` | 2 | 0.090 | 2.26 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `centro_de_masas_continuo` | 1 | 0.090 | 2.63 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `componentes_intrinsecas` | 3 | 0.088 | 2.17 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_induccio_i_acoblament_general` | 3 | 0.088 | 3.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `analisis_pozo_potencial_1d` | 4 | 0.087 | 1.84 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_distribucions_continues_canoniques` | 3 | 0.087 | 2.51 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ciclotro_energia_i_frequencia` | 3 | 0.086 | 2.63 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `velocitat_deriva_densitat_corrent` | 4 | 0.086 | 2.40 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sensibilidad_tolerancias_optica` | 1 | 0.084 | 6.03 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fuerza_hidrostatica_plana` | 2 | 0.084 | 2.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `resistencia_geometria_temperatura` | 3 | 0.084 | 2.68 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_amortiguado` | 4 | 0.083 | 2.26 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_conductors_i_capacitat_general` | 2 | 0.083 | 3.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `espectrometre_masses_separacio_isotops` | 2 | 0.082 | 2.12 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_cinematica_mru_mrua_parabolico` | 5 | 0.081 | 2.70 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `rotacion_radio_variable` | 3 | 0.081 | 2.74 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `esferes_conductores_closca_connexio_terra` | 2 | 0.081 | 2.83 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `balanc_potencia_fem_bateria` | 3 | 0.081 | 2.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `leyes_newton` | 1 | 0.080 | 1.63 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `escorca_dielectrica_carrega_puntual` | 2 | 0.079 | 2.57 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_magnetostatica_corrents_general` | 3 | 0.079 | 3.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `associacio_condensadors_circuits` | 2 | 0.079 | 2.42 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `solenoide_amb_espira_giratoria_acoblament` | 3 | 0.078 | 2.87 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `espira_poligonal_regular_biot_savart` | 1 | 0.078 | 2.91 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cinematica_polar` | 2 | 0.077 | 3.23 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `histeresis_play_preisach_elemental` | 2 | 0.077 | 2.35 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `associacio_resistencies_xarxes` | 3 | 0.075 | 1.45 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cruce_rio_relativo` | 3 | 0.075 | 2.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `analisis_datos_discretos_1d` | 3 | 0.075 | 2.72 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cable_coaxial_poynting_dissipacio` | 3 | 0.074 | 1.70 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `adaptacio_galvanometre_amperimetre_voltimetre` | 2 | 0.074 | 1.67 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condensador_multicapa_dielectrics` | 4 | 0.074 | 2.76 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `indicador_capacitiu_combustible` | 1 | 0.073 | 1.98 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_guia_ones_rectangular_i_slab` | 2 | 0.073 | 4.38 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_poynting_i_medis_general` | 3 | 0.072 | 1.74 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `momento_fuerza_y_fuerzas_centrales` | 2 | 0.072 | 1.78 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ruptura_dielectrica_van_der_graaff` | 2 | 0.072 | 1.99 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `autoinduccio_geometries_canoniques` | 4 | 0.070 | 1.21 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `pendulo_vertical_huygens` | 2 | 0.069 | 1.85 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_dinamica_newton_general` | 4 | 0.068 | 1.77 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `llei_ampere_geometries_simetriques` | 2 | 0.067 | 1.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `moment_dipolar_magnetic_i_efecte_hall` | 4 | 0.067 | 1.53 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fil_indefinit_espira_rectangular_forca_i_fem` | 3 | 0.066 | 2.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trazado_optico_asferico` | 2 | 0.065 | 6.93 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cable_coaxial_energia_magnetica_densitat` | 3 | 0.065 | 1.97 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cuna_sin_rozamiento` | 2 | 0.064 | 2.40 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_moviment_circular_mcu_mcua` | 3 | 0.064 | 1.81 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `distribucion_maxwell_boltzmann_velocidades` | 4 | 0.063 | 3.60 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibrio_general_3d` | 1 | 0.063 | 1.53 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condensador_amb_placa_conductora_intermitja` | 3 | 0.062 | 2.35 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `momento_inercia_geometrias` | 1 | 0.062 | 0.83 | Ya cumple |
| `propiedades_sobrecalentado_agua` | 1 | 0.061 | 2.52 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `conduccion_cilindrica_transitorio` | 3 | 0.061 | 2.39 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_schrodinger_pou_i_tunel` | 3 | 0.061 | 3.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `conductor_bimetal_lic_coaxial_paral_lel` | 3 | 0.061 | 1.74 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `centro_masas_barra_no_uniforme` | 2 | 0.061 | 3.15 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `epsilon_stop_trazado_exacto` | 1 | 0.061 | 4.95 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `decaimiento_cascada_tres_cuerpos` | 3 | 0.061 | 6.38 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `proceso_termodinamico` | 3 | 0.060 | 2.39 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `magnetisme_materia_susceptibilitat_curie` | 3 | 0.060 | 1.28 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_polaritzacio_i_cascada_retardadors` | 2 | 0.060 | 5.25 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `integrar_aceleracion_1d` | 2 | 0.060 | 2.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `gravedad_efectiva` | 2 | 0.060 | 1.30 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condiciones_contorno_em_general` | 4 | 0.059 | 1.74 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_condicions_contorn_fase_i_polaritzacio` | 2 | 0.059 | 2.39 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `banda_parabolica_dos` | 3 | 0.059 | 1.97 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_electromagnetica_propagacio_arbitraria` | 2 | 0.059 | 1.63 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cilindre_corrent_azimutal_faraday_poynting` | 3 | 0.058 | 1.55 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `camp_fil_rectilini_i_espira_poligonal` | 1 | 0.057 | 1.40 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `pozo_finito_1d_enlazados` | 2 | 0.057 | 3.47 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trazado_optico_skew_3d` | 2 | 0.056 | 5.86 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `capacitat_geometries_fonamentals` | 4 | 0.056 | 1.58 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `teorema_konig_energia` | 1 | 0.056 | 2.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `forca_entre_fils_paral_lels_i_balanca_corrent` | 1 | 0.056 | 1.41 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trabajo_circulacion_poligonal` | 2 | 0.055 | 1.52 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `centro_de_masas_discreto` | 2 | 0.055 | 1.46 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_camp_gravitatori_newtonia` | 3 | 0.054 | 4.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_gravitacio_kepler_orbites` | 4 | 0.054 | 2.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `despegue_cupula_esferica` | 3 | 0.053 | 2.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trazado_optico_completo` | 2 | 0.052 | 4.44 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_medis_amb_perdues_general` | 3 | 0.052 | 3.75 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `inversio_parametres_ona_plana_i_potencia` | 2 | 0.051 | 1.79 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_incidencia_oblicua_i_conductors` | 3 | 0.050 | 3.82 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ciclo_otto` | 1 | 0.050 | 4.10 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `generador_corrent_altern_i_bobina_giratoria` | 2 | 0.050 | 1.26 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `llei_faraday_camp_induit_no_conservatiu` | 2 | 0.049 | 1.30 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_fisica_relativista_especial` | 4 | 0.049 | 2.64 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_multicuerpo_laboratorio` | 2 | 0.049 | 3.97 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_ona_plana_general` | 3 | 0.049 | 4.87 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `balance_volumen_control_abierto` | 3 | 0.048 | 2.65 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `selector_velocitats_wien` | 2 | 0.048 | 1.49 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trazado_optico_conico` | 2 | 0.048 | 4.48 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transporte_semiconductor_canonico` | 3 | 0.047 | 3.65 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `seidel_stop_desde_posicion` | 2 | 0.047 | 4.52 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `maxima_transferencia_potencia` | 2 | 0.045 | 1.84 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_quinto_orden` | 2 | 0.045 | 4.86 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `valor_q_ame` | 1 | 0.044 | 2.40 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_vibracions_ones_harmonica_optica` | 3 | 0.044 | 1.66 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `guia_canal_efectivo` | 2 | 0.044 | 1.99 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_sexto_orden` | 2 | 0.043 | 5.16 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_ona_mecanica_corda` | 3 | 0.043 | 1.50 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `rankine_sobrecalentado` | 2 | 0.043 | 2.95 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `variacion_entropia_gas_ideal` | 2 | 0.042 | 2.57 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `seidel_desde_traza_paraxial` | 3 | 0.041 | 2.63 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `viga_biapoyada_cargas` | 3 | 0.040 | 2.21 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potenciales_gauge` | 2 | 0.040 | 2.05 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `seidel_desde_geometria` | 3 | 0.040 | 3.81 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `seidel_con_stop_desplazado` | 3 | 0.039 | 4.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `dinamica_inversa_fuerza_variable` | 2 | 0.039 | 2.15 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_cuarto_orden` | 2 | 0.039 | 4.11 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_multicuerpo` | 2 | 0.038 | 3.18 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `hodografa_trayectoria` | 2 | 0.038 | 2.45 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `momento_cinetico_sistema` | 1 | 0.037 | 1.22 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `choque_con_muelle_1d` | 2 | 0.037 | 2.48 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_tercer_orden` | 2 | 0.037 | 3.93 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `multipolos_cargas_puntuales` | 1 | 0.036 | 3.39 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `histeresis_preisach_campo_medio` | 2 | 0.036 | 1.77 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_poblacion_boltzmann` | 1 | 0.036 | 2.49 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `verificacion_contorno_interfaz` | 4 | 0.036 | 1.87 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibrio_general_2d` | 1 | 0.035 | 2.07 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibrio_termico_contacto` | 2 | 0.035 | 1.76 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_orden_superior` | 2 | 0.034 | 3.19 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_3d_complexa_transversalitat` | 2 | 0.034 | 3.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_1d_harmonico_medi` | 3 | 0.034 | 1.76 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `secciones_eficaces_reaccion` | 3 | 0.034 | 2.54 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cilindro_deslizamiento_a_rodadura` | 2 | 0.033 | 1.79 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_3d_isotropo` | 3 | 0.033 | 2.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `singularidades_campos_electrostaticos` | 2 | 0.033 | 1.24 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_direccio_arbitraria_i_retards` | 3 | 0.033 | 2.67 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `multiples_reflexions_slab_dielectric` | 2 | 0.033 | 2.59 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `propagacion_errores` | 3 | 0.033 | 1.47 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `secciones_eficaces_235u_evaluadas` | 1 | 0.033 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_triada_ortogonal_camp_i_propagacio` | 2 | 0.033 | 1.60 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `energia_enlace_desde_ame` | 1 | 0.032 | 1.70 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `viscoelasticidad_kelvin_voigt` | 2 | 0.032 | 1.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_dinamica` | 2 | 0.032 | 3.30 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `estadistica_experimental` | 3 | 0.032 | 1.79 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_fisica_nuclear_i_particules` | 4 | 0.031 | 1.83 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `energia_solido_rodante` | 2 | 0.031 | 1.57 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `numeros_adimensionales` | 6 | 0.031 | 1.28 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transformacio_camps_coordenades_curvilinies` | 3 | 0.031 | 1.61 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `union_pn_canonica` | 3 | 0.031 | 3.21 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_polsos_electromagnetics` | 2 | 0.030 | 1.87 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_sensors_triangulacio_multicami` | 1 | 0.030 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_medi_permetivitat_i_potencia_ajustada` | 3 | 0.030 | 1.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `aislamiento_vibraciones_transmisibilidad` | 2 | 0.030 | 1.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `radar_pulsat_abast_atenuacio_i_ambiguitat` | 2 | 0.030 | 2.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `tensor_inercia_rotacion_3d` | 3 | 0.030 | 2.22 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_distorsion_centrifuga` | 2 | 0.030 | 2.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sistema_dos_estados_cuantico` | 2 | 0.029 | 3.32 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `intercambiador_calor_ntu` | 3 | 0.029 | 2.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_anarmonicos` | 1 | 0.028 | 2.61 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_termodinamica_processos_cicles_general` | 3 | 0.028 | 1.34 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `particula_caja_3d` | 1 | 0.028 | 2.93 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_optica_matricial_abcd` | 2 | 0.028 | 1.02 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `rodadura_rueda` | 2 | 0.028 | 1.67 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `aleta_e_intercambiador_cruzado` | 3 | 0.028 | 2.19 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_conservacion` | 2 | 0.027 | 1.52 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `rodadura_billar` | 2 | 0.027 | 1.59 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `tensor_tensiones_3d_principales` | 2 | 0.027 | 4.00 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_solido_rigido_rodadura_general` | 3 | 0.027 | 1.57 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_medis_estratificats_slabs` | 3 | 0.027 | 2.20 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilaciones_piston_gas` | 3 | 0.027 | 1.78 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_dos_cuerpos_1d` | 2 | 0.027 | 2.76 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_acoplados` | 1 | 0.027 | 2.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `lamina_corrent_emissio_ones_hertz` | 3 | 0.027 | 1.88 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_dinamica_inelastica` | 3 | 0.027 | 3.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ciclo_carnot` | 3 | 0.027 | 1.70 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `energia_densitat_magnetica_inductor` | 3 | 0.027 | 0.52 | Ya cumple |
| `degeneracion_sistema_cuantico` | 3 | 0.027 | 0.92 | Ya cumple |
| `calibracion_instrumento` | 2 | 0.026 | 1.00 | Ya cumple |
| `rodadura_plano_inclinado` | 2 | 0.026 | 2.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_sistemes_particules_colisions_general` | 3 | 0.026 | 2.55 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `atmosfera_barometrica_distribucion` | 2 | 0.026 | 1.66 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `plasticidad_endurecimiento_puntos` | 2 | 0.026 | 1.94 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `conversio_temporal_fasorial_i_poynting` | 2 | 0.026 | 1.45 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `operadores_escalera_armonico` | 3 | 0.026 | 2.38 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `atwood_con_inercia_polea` | 3 | 0.025 | 1.86 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_creacion` | 2 | 0.025 | 3.30 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `gas_ideal_estado` | 1 | 0.025 | 1.32 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_semiconductors_fermi_i_dopatge` | 3 | 0.025 | 2.19 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `osciladores_acoplados_modos_normales` | 1 | 0.025 | 2.71 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `masa_reducida_y_dos_cuerpos` | 3 | 0.025 | 2.20 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `aberraciones_seidel_aplicacion` | 1 | 0.025 | 1.48 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `frenado_zapata_cilindro` | 3 | 0.025 | 1.78 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `dinamica_inversa_analitica` | 2 | 0.025 | 1.95 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_rotovibracionales` | 1 | 0.025 | 1.84 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `entropia_boltzmann` | 2 | 0.025 | 1.40 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cambio_fase_energia` | 1 | 0.024 | 1.35 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_pulsada_parametres_i_fwhm` | 3 | 0.024 | 2.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `radiacion_stefan_boltzmann` | 2 | 0.024 | 1.77 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_radiacio_cos_negre_planck` | 3 | 0.024 | 1.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equiparticion_energia_gas` | 3 | 0.024 | 1.50 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fibra_dispersion_modal` | 3 | 0.024 | 1.75 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `incidencia_normal_dielectric_reflexio_transmissio` | 4 | 0.024 | 1.42 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `propiedades_saturacion_agua` | 2 | 0.023 | 1.51 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `profundidad_penetracion_em` | 3 | 0.023 | 1.99 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `balance_volumen_control` | 1 | 0.023 | 1.50 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_camps_curvilinis_i_vectors` | 2 | 0.023 | 0.88 | Ya cumple |
| `espectro_ruido_acustico` | 1 | 0.023 | 0.74 | Ya cumple |
| `operadores_momento_angular` | 3 | 0.023 | 2.75 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_emissio_superficial_corrent` | 3 | 0.023 | 1.26 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ciclos_termicos_avanzados` | 4 | 0.023 | 1.91 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_hidrodinamica_bernoulli_poiseuille` | 4 | 0.023 | 1.88 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `flux_potencia_superficie_finita_apertura` | 1 | 0.023 | 1.59 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_cuantico_armonico` | 3 | 0.023 | 1.81 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `semiconductor_canonico` | 3 | 0.023 | 1.96 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_acustica_i_decibels` | 3 | 0.022 | 1.67 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_ones_estacionaries_tubs` | 2 | 0.022 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `exergia_flujo_gas_ideal` | 1 | 0.022 | 1.65 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `precesion_y_rotacion_libre` | 2 | 0.022 | 1.60 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_lents_primes_i_dioptres` | 3 | 0.022 | 0.98 | Ya cumple |
| `momento_inercia_compuesto` | 2 | 0.021 | 1.48 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `histeresis_magnetica_puntos` | 1 | 0.021 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `conduccion_termica_fourier` | 3 | 0.021 | 1.28 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_snell_reflexio_total` | 3 | 0.021 | 1.66 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `descomposicio_vectorial_i_projeccio` | 2 | 0.021 | 1.28 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `antena_dipol_radiacio_i_espectre` | 2 | 0.021 | 0.85 | Ya cumple |
| `ona_electromagnetica_plana_relacions` | 3 | 0.020 | 0.99 | Ya cumple |
| `rotor_rigido_energetico` | 2 | 0.020 | 1.10 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cristalografia_reticular` | 2 | 0.020 | 1.38 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `membrana_circular_modos` | 2 | 0.020 | 1.20 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `heterounion_bandas` | 2 | 0.020 | 1.05 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `escalfament_termic_pols_electromagnetic` | 2 | 0.020 | 1.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_interferencia_young_films` | 4 | 0.020 | 1.18 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `tensor_tensiones_2d` | 2 | 0.020 | 1.86 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `perdida_carga_darcy` | 2 | 0.019 | 1.12 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_masa_pesada` | 2 | 0.019 | 1.21 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `umbral_produccion_relativista` | 1 | 0.019 | 1.82 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `reconstruccio_ona_restriccions_geometriches` | 2 | 0.019 | 1.35 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `aberracion_esferica_lente` | 3 | 0.019 | 2.15 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transmisibilidad_vibracion` | 2 | 0.019 | 1.18 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ondas_dispersion_viga` | 2 | 0.019 | 0.90 | Ya cumple |
| `actividad_optica` | 1 | 0.019 | 0.99 | Ya cumple |
| `calculadora_hidrostatica_arquimedes` | 3 | 0.019 | 1.25 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `acoplamiento_momento_angular` | 1 | 0.019 | 1.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `triangulacio_radar_directe_i_reflexio_terra` | 1 | 0.019 | 1.45 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_atomicos_hidrogenoides` | 2 | 0.019 | 1.90 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fibra_optica_parametros` | 4 | 0.018 | 1.32 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `destruccion_exergia_proceso` | 2 | 0.018 | 1.09 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `conveccion_termica` | 2 | 0.018 | 0.95 | Ya cumple |
| `calculadora_efecte_fotoelectric_compton` | 3 | 0.018 | 1.97 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ley_desplazamiento_wien` | 2 | 0.018 | 0.95 | Ya cumple |
| `dispersion_vidrio_catalogo` | 2 | 0.018 | 1.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `teorema_steiner` | 1 | 0.017 | 0.93 | Ya cumple |
| `corrent_desplacament_camp_induit_condensador` | 3 | 0.017 | 1.17 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_difraccio_fraunhofer_i_xarxes` | 4 | 0.017 | 1.09 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `contacto_metal_semiconductor` | 2 | 0.017 | 0.77 | Ya cumple |
| `espectre_freq_i_propagacio_medi` | 3 | 0.017 | 1.23 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_maniobres_hohmann` | 3 | 0.017 | 1.74 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `instrumentos_opticos_aumentos` | 3 | 0.017 | 0.49 | Ya cumple |
| `difraccio_obertura_i_criteri_ona_plana` | 3 | 0.017 | 1.05 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `vasos_comunicantes_estratificados` | 2 | 0.017 | 1.32 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `elasticidad_deformacion` | 3 | 0.016 | 0.89 | Ya cumple |
| `superconductor_criticos` | 2 | 0.016 | 0.85 | Ya cumple |
| `potencial_efectivo_orbita` | 1 | 0.016 | 1.24 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `membrana_rectangular_modos` | 2 | 0.016 | 0.92 | Ya cumple |
| `mareas_potencial_efectivo` | 2 | 0.016 | 1.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `difusion_arrhenius` | 3 | 0.016 | 0.78 | Ya cumple |
| `enlace_optico_modulado` | 2 | 0.016 | 1.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `acustica_potencia_directividad` | 2 | 0.016 | 0.78 | Ya cumple |
| `recombinacion_srh` | 1 | 0.016 | 0.91 | Ya cumple |
| `elasticidad_poisson_corte` | 3 | 0.016 | 0.95 | Ya cumple |
| `calculadora_doppler_acustic` | 1 | 0.016 | 1.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `batidos_ondas` | 2 | 0.016 | 1.27 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `litografia_resolucion_dosis` | 2 | 0.016 | 0.82 | Ya cumple |
| `tension_superficial_presion` | 1 | 0.016 | 0.73 | Ya cumple |
| `aberracion_cromatica_lente` | 2 | 0.016 | 1.37 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `pressio_radiacio_i_propulsio_fotonica` | 4 | 0.015 | 0.76 | Ya cumple |
| `cuasi_fermi_no_equilibrio` | 1 | 0.015 | 0.97 | Ya cumple |
| `vacantes_concentracion` | 1 | 0.015 | 0.84 | Ya cumple |
| `campo_cercano_lejano_dipolo` | 2 | 0.015 | 0.73 | Ya cumple |
| `calculadora_polaritzacio_malus_brewster` | 2 | 0.014 | 0.59 | Ya cumple |
| `masas_efectivas_dos` | 1 | 0.014 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fracciones_fase_palanca` | 2 | 0.013 | 0.60 | Ya cumple |
| `vector_poynting_i_intensitat` | 2 | 0.013 | 1.02 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equacions_maxwell_sistema_integral` | 2 | 0.012 | 0.57 | Ya cumple |
