# Tiempos del motor de Física

Medido con `tools/physics_tiempos.py` en Python 3.13.18, Linux, sobre el ejemplo de cada operación. Milisegundos, mediana. Otra máquina u otros datos darán otras cifras.

Por debajo de 1 ms: cálculo 327 de 332; cálculo más paso a paso 180 de 332.
Las fórmulas de una operación no se ejecutan por separado: el tiempo es el de la operación entera.

| Operación | Fórmulas | Cálculo (ms) | Con paso a paso (ms) | Bajar de 1 ms |
|---|--:|--:|--:|---|
| `navier_stokes_canal_2d` | 2 | 37.876 | 89.22 | No. Cientos de pasos de tiempo con FFT; ni compilado es probable sin reducir rejilla o pasos |
| `simulacion_calor_2d_explicita` | 2 | 18.770 | 46.33 | Dudoso. Miles de subpasos; requeriría código compilado (dependencia nueva) |
| `operadors_diferencials_maxwell` | 3 | 17.976 | 78.77 | No calculando. Es álgebra simbólica; solo una caché la bajaría, y solo al repetir |
| `simulacion_calor_1d_explicita` | 2 | 7.199 | 19.48 | Estimo que sí con código compilado (dependencia nueva); no probado |
| `periodo_oscilacion_cuadratura` | 1 | 1.626 | 12.55 | Ya reutiliza nodos entre las dos mallas; más exigiría código compilado; no probado |
| `rotacion_libre_euler_general` | 1 | 0.911 | 3.75 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `esperanzas_hidrogenoides` | 3 | 0.838 | 6.78 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `distribucio_lineal_no_uniforme_arc_varetes` | 2 | 0.471 | 3.65 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_distribucio_lineal_general` | 3 | 0.457 | 3.72 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `masa_variable_general` | 2 | 0.329 | 5.66 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `presupuesto_tolerancias_correlacionado` | 1 | 0.321 | 14.55 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_electrostatica_continua_simetries` | 2 | 0.317 | 6.49 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `densitat_volum_no_uniforme_esfera_cilindre` | 3 | 0.314 | 6.79 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `integrador_edo_convergencia` | 3 | 0.296 | 5.47 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `magnetizacion_langevin_brillouin` | 3 | 0.273 | 2.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `presupuesto_tolerancias_optica` | 1 | 0.235 | 13.30 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_cinematica_general_3d` | 2 | 0.184 | 2.22 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transitori_circuit_rc_carrega_descarrega` | 3 | 0.180 | 4.01 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transitori_circuit_rl_i_superconductivitat` | 3 | 0.163 | 0.84 | Ya cumple |
| `solenoide_camp_interior_i_extrems` | 1 | 0.160 | 1.49 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_potencial_camp_3d_poisson` | 2 | 0.158 | 2.97 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `movimiento_relativo_rotatorio` | 2 | 0.157 | 1.79 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sistema_tres_niveles_cuantico` | 1 | 0.146 | 3.05 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_polinomic_i_flux_cub` | 3 | 0.144 | 2.92 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `centro_de_masas_continuo` | 1 | 0.116 | 1.91 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_sistema_carregues_puntuals` | 2 | 0.112 | 2.07 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `canvi_base_cilindriques_esferiques` | 2 | 0.110 | 1.58 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `energia_densitat_i_forca_condensador` | 3 | 0.107 | 1.37 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_energia_pozo_potencial_general` | 3 | 0.107 | 1.26 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sistema_n_niveles_cuantico` | 1 | 0.103 | 2.90 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `regresion_experimental` | 3 | 0.098 | 1.76 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `distribucion_maxwell_boltzmann_energias` | 2 | 0.096 | 1.75 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condensador_amb_dielectric_polaritzacio` | 3 | 0.094 | 1.36 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `talud_cilindrico_despegue` | 2 | 0.094 | 1.58 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `reconnexio_condensadors_dissipacio` | 2 | 0.094 | 1.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `energia_electrostica_sistema_puntual` | 1 | 0.094 | 1.63 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_cinematica_mru_mrua_parabolico` | 5 | 0.093 | 1.64 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fem_moviment_vareta_rails_frenat` | 4 | 0.092 | 1.00 | Ya cumple |
| `trabajo_y_potencia` | 2 | 0.091 | 1.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibri_conductors_esferics_connectats` | 2 | 0.090 | 1.16 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_conductors_i_capacitat_general` | 2 | 0.089 | 1.78 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_dunham_completo` | 1 | 0.088 | 1.51 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `escorca_dielectrica_carrega_puntual` | 2 | 0.088 | 1.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_lennard_jones` | 3 | 0.087 | 1.40 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `esferes_conductores_closca_connexio_terra` | 2 | 0.086 | 1.75 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_induccio_i_acoblament_general` | 3 | 0.086 | 1.58 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `epsilon_stop_trazado_exacto` | 1 | 0.086 | 2.36 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_magnetostatica_corrents_general` | 3 | 0.086 | 1.61 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_forzado_estacionario` | 2 | 0.084 | 1.72 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `solenoide_amb_espira_giratoria_acoblament` | 3 | 0.081 | 1.60 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `espira_poligonal_regular_biot_savart` | 1 | 0.081 | 1.63 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_electromagnetisme_canonico_pau` | 3 | 0.081 | 1.22 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_armonico_simple` | 3 | 0.081 | 1.30 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `espira_circular_i_bobina_helmholtz` | 2 | 0.081 | 0.73 | Ya cumple |
| `momento_cinetico_particula` | 2 | 0.080 | 1.17 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `lleis_kirchhoff_malles_nusos` | 2 | 0.080 | 1.29 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `biot_savart_carrega_i_element_corrent` | 1 | 0.079 | 1.60 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_guia_ones_rectangular_i_slab` | 2 | 0.079 | 2.71 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fuerza_hidrostatica_plana` | 2 | 0.078 | 1.27 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `inductancia_mutua_solenoides` | 2 | 0.078 | 0.90 | Ya cumple |
| `momento_fuerza_y_fuerzas_centrales` | 2 | 0.077 | 1.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cable_coaxial_poynting_dissipacio` | 3 | 0.075 | 1.01 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condensador_multicapa_dielectrics` | 4 | 0.075 | 1.78 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_poynting_i_medis_general` | 3 | 0.075 | 1.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `componentes_intrinsecas` | 3 | 0.074 | 1.23 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_ona_mecanica_corda` | 3 | 0.072 | 0.88 | Ya cumple |
| `calculadora_medis_amb_perdues_general` | 3 | 0.072 | 2.27 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `dipol_electric_eixos` | 3 | 0.072 | 1.46 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `fil_indefinit_espira_rectangular_forca_i_fem` | 3 | 0.071 | 1.32 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `leyes_newton` | 1 | 0.071 | 0.94 | Ya cumple |
| `curva_peraltada_rozamiento` | 2 | 0.071 | 1.11 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_moviment_circular_mcu_mcua` | 3 | 0.071 | 1.09 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `moviment_carrega_camp_magnetic` | 3 | 0.070 | 1.07 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sensibilidad_tolerancias_optica` | 1 | 0.070 | 3.15 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_dinamica_newton_general` | 4 | 0.069 | 0.93 | Ya cumple |
| `analisis_pozo_potencial_1d` | 4 | 0.069 | 0.96 | Ya cumple |
| `impulso_y_momento_lineal` | 2 | 0.069 | 0.90 | Ya cumple |
| `rotacion_radio_variable` | 3 | 0.068 | 1.34 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cable_coaxial_energia_magnetica_densitat` | 3 | 0.068 | 1.29 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `oscilador_amortiguado` | 4 | 0.067 | 1.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `escalera_apoyada_estatica` | 3 | 0.067 | 0.97 | Ya cumple |
| `conductor_bimetal_lic_coaxial_paral_lel` | 3 | 0.066 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_schrodinger_pou_i_tunel` | 3 | 0.066 | 1.61 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `centro_de_masas_discreto` | 2 | 0.066 | 1.37 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `experiment_thomson_relacio_qm` | 2 | 0.065 | 0.79 | Ya cumple |
| `ona_electromagnetica_propagacio_arbitraria` | 2 | 0.064 | 1.00 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `autoinduccio_geometries_canoniques` | 4 | 0.064 | 0.53 | Ya cumple |
| `banda_parabolica_dos` | 3 | 0.063 | 1.29 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `analisis_datos_discretos_1d` | 3 | 0.063 | 1.41 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_polaritzacio_i_cascada_retardadors` | 2 | 0.063 | 3.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cinematica_polar` | 2 | 0.062 | 1.36 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `histeresis_play_preisach_elemental` | 2 | 0.062 | 1.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_condicions_contorn_fase_i_polaritzacio` | 2 | 0.062 | 1.43 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cilindre_corrent_azimutal_faraday_poynting` | 3 | 0.061 | 0.89 | Ya cumple |
| `cruce_rio_relativo` | 3 | 0.061 | 1.05 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condensador_amb_placa_conductora_intermitja` | 3 | 0.061 | 1.43 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `condiciones_contorno_em_general` | 4 | 0.060 | 1.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `forca_lorentz_particula_i_fil` | 2 | 0.060 | 1.31 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `friccion_viscosa_1d` | 3 | 0.060 | 1.02 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `centro_masas_barra_no_uniforme` | 2 | 0.059 | 2.12 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ciclotro_energia_i_frequencia` | 3 | 0.058 | 1.01 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_gravitacio_kepler_orbites` | 4 | 0.057 | 1.35 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `pendulo_vertical_huygens` | 2 | 0.056 | 0.88 | Ya cumple |
| `moment_dipolar_magnetic_i_efecte_hall` | 4 | 0.056 | 0.69 | Ya cumple |
| `calculadora_camp_gravitatori_newtonia` | 3 | 0.055 | 1.61 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_incidencia_oblicua_i_conductors` | 3 | 0.055 | 2.20 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `espectrometre_masses_separacio_isotops` | 2 | 0.055 | 0.75 | Ya cumple |
| `llei_ampere_geometries_simetriques` | 2 | 0.054 | 0.59 | Ya cumple |
| `inversio_parametres_ona_plana_i_potencia` | 2 | 0.053 | 1.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `conduccion_cilindrica_transitorio` | 3 | 0.053 | 0.93 | Ya cumple |
| `distribucion_maxwell_boltzmann_velocidades` | 4 | 0.053 | 1.18 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trazado_optico_asferico` | 2 | 0.053 | 3.36 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potencial_distribucions_continues_canoniques` | 3 | 0.052 | 0.90 | Ya cumple |
| `velocitat_deriva_densitat_corrent` | 4 | 0.052 | 0.78 | Ya cumple |
| `resistencia_geometria_temperatura` | 3 | 0.051 | 0.85 | Ya cumple |
| `calculadora_ona_plana_general` | 3 | 0.050 | 2.67 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `magnetisme_materia_susceptibilitat_curie` | 3 | 0.050 | 0.57 | Ya cumple |
| `balanc_potencia_fem_bateria` | 3 | 0.050 | 0.83 | Ya cumple |
| `decaimiento_cascada_tres_cuerpos` | 3 | 0.049 | 3.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `camp_fil_rectilini_i_espira_poligonal` | 1 | 0.049 | 0.58 | Ya cumple |
| `proceso_termodinamico` | 3 | 0.049 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibrio_general_3d` | 1 | 0.049 | 1.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `associacio_resistencies_xarxes` | 3 | 0.049 | 0.57 | Ya cumple |
| `integrar_aceleracion_1d` | 2 | 0.048 | 1.15 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `associacio_condensadors_circuits` | 2 | 0.048 | 0.84 | Ya cumple |
| `momento_inercia_geometrias` | 1 | 0.046 | 0.41 | Ya cumple |
| `trabajo_circulacion_poligonal` | 2 | 0.046 | 0.74 | Ya cumple |
| `pozo_finito_1d_enlazados` | 2 | 0.046 | 1.73 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trazado_optico_skew_3d` | 2 | 0.046 | 3.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `adaptacio_galvanometre_amperimetre_voltimetre` | 2 | 0.045 | 0.57 | Ya cumple |
| `ruptura_dielectrica_van_der_graaff` | 2 | 0.045 | 0.64 | Ya cumple |
| `gravedad_efectiva` | 2 | 0.045 | 0.58 | Ya cumple |
| `forca_entre_fils_paral_lels_i_balanca_corrent` | 1 | 0.044 | 0.67 | Ya cumple |
| `indicador_capacitiu_combustible` | 1 | 0.043 | 0.64 | Ya cumple |
| `despegue_cupula_esferica` | 3 | 0.043 | 0.89 | Ya cumple |
| `guia_canal_efectivo` | 2 | 0.043 | 1.29 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `momento_cinetico_sistema` | 1 | 0.042 | 0.71 | Ya cumple |
| `trazado_optico_completo` | 2 | 0.042 | 2.24 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_fisica_relativista_especial` | 4 | 0.042 | 1.03 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `llei_faraday_camp_induit_no_conservatiu` | 2 | 0.042 | 0.60 | Ya cumple |
| `colision_relativista_multicuerpo_laboratorio` | 2 | 0.042 | 1.54 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `potenciales_gauge` | 2 | 0.042 | 1.01 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `generador_corrent_altern_i_bobina_giratoria` | 2 | 0.042 | 0.59 | Ya cumple |
| `seidel_stop_desde_posicion` | 2 | 0.042 | 1.88 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `balance_volumen_control_abierto` | 3 | 0.041 | 1.16 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `trazado_optico_conico` | 2 | 0.040 | 2.12 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `propiedades_sobrecalentado_agua` | 1 | 0.040 | 1.05 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cuna_sin_rozamiento` | 2 | 0.039 | 0.72 | Ya cumple |
| `multipolos_cargas_puntuales` | 1 | 0.039 | 1.72 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_sexto_orden` | 2 | 0.037 | 2.17 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `verificacion_contorno_interfaz` | 4 | 0.037 | 1.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_direccio_arbitraria_i_retards` | 3 | 0.037 | 1.83 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `transporte_semiconductor_canonico` | 3 | 0.036 | 1.88 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_vibracions_ones_harmonica_optica` | 3 | 0.036 | 0.65 | Ya cumple |
| `teorema_konig_energia` | 1 | 0.036 | 0.81 | Ya cumple |
| `transformacio_camps_coordenades_curvilinies` | 3 | 0.035 | 1.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `capacitat_geometries_fonamentals` | 4 | 0.035 | 0.56 | Ya cumple |
| `ciclo_otto` | 1 | 0.035 | 1.96 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `multiples_reflexions_slab_dielectric` | 2 | 0.035 | 1.14 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `ona_plana_1d_harmonico_medi` | 3 | 0.035 | 1.08 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `rankine_sobrecalentado` | 2 | 0.034 | 1.18 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_multicuerpo` | 2 | 0.034 | 1.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `tensor_inercia_rotacion_3d` | 3 | 0.034 | 1.13 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_quinto_orden` | 2 | 0.034 | 1.93 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `singularidades_campos_electrostaticos` | 2 | 0.034 | 0.63 | Ya cumple |
| `ona_plana_3d_complexa_transversalitat` | 2 | 0.033 | 1.73 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_cuarto_orden` | 2 | 0.033 | 1.69 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_polsos_electromagnetics` | 2 | 0.033 | 0.86 | Ya cumple |
| `union_pn_canonica` | 3 | 0.033 | 1.78 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `seidel_con_stop_desplazado` | 3 | 0.032 | 1.60 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `hodografa_trayectoria` | 2 | 0.032 | 0.93 | Ya cumple |
| `calculadora_sensors_triangulacio_multicami` | 1 | 0.032 | 0.62 | Ya cumple |
| `ona_plana_triada_ortogonal_camp_i_propagacio` | 2 | 0.032 | 0.88 | Ya cumple |
| `ona_plana_medi_permetivitat_i_potencia_ajustada` | 3 | 0.031 | 0.66 | Ya cumple |
| `seidel_desde_geometria` | 3 | 0.031 | 1.56 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_moleculares_tercer_orden` | 2 | 0.031 | 1.50 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_optica_matricial_abcd` | 2 | 0.031 | 0.59 | Ya cumple |
| `lamina_corrent_emissio_ones_hertz` | 3 | 0.030 | 0.83 | Ya cumple |
| `calculadora_medis_estratificats_slabs` | 3 | 0.030 | 1.03 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_termodinamica_processos_cicles_general` | 3 | 0.030 | 0.57 | Ya cumple |
| `dinamica_inversa_fuerza_variable` | 2 | 0.029 | 0.84 | Ya cumple |
| `rodadura_plano_inclinado` | 2 | 0.029 | 1.17 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `selector_velocitats_wien` | 2 | 0.029 | 0.51 | Ya cumple |
| `histeresis_preisach_campo_medio` | 2 | 0.029 | 0.74 | Ya cumple |
| `conversio_temporal_fasorial_i_poynting` | 2 | 0.028 | 0.76 | Ya cumple |
| `niveles_moleculares_orden_superior` | 2 | 0.028 | 1.23 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibrio_termico_contacto` | 2 | 0.028 | 0.73 | Ya cumple |
| `valor_q_ame` | 1 | 0.028 | 1.06 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `secciones_eficaces_235u_evaluadas` | 1 | 0.028 | 0.58 | Ya cumple |
| `calculadora_sistemes_particules_colisions_general` | 3 | 0.028 | 1.10 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `niveles_poblacion_boltzmann` | 1 | 0.027 | 0.62 | Ya cumple |
| `rodadura_billar` | 2 | 0.027 | 0.93 | Ya cumple |
| `radar_pulsat_abast_atenuacio_i_ambiguitat` | 2 | 0.027 | 0.85 | Ya cumple |
| `maxima_transferencia_potencia` | 2 | 0.027 | 0.63 | Ya cumple |
| `plasticidad_endurecimiento_puntos` | 2 | 0.027 | 1.18 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `propagacion_errores` | 3 | 0.027 | 0.68 | Ya cumple |
| `calculadora_solido_rigido_rodadura_general` | 3 | 0.026 | 0.79 | Ya cumple |
| `calculadora_fisica_nuclear_i_particules` | 4 | 0.026 | 0.61 | Ya cumple |
| `estadistica_experimental` | 3 | 0.026 | 0.89 | Ya cumple |
| `seidel_desde_traza_paraxial` | 3 | 0.026 | 0.96 | Ya cumple |
| `incidencia_normal_dielectric_reflexio_transmissio` | 4 | 0.026 | 0.73 | Ya cumple |
| `calculadora_camps_curvilinis_i_vectors` | 2 | 0.026 | 0.52 | Ya cumple |
| `niveles_moleculares_distorsion_centrifuga` | 2 | 0.026 | 1.25 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `equilibrio_general_2d` | 1 | 0.025 | 0.81 | Ya cumple |
| `frenado_zapata_cilindro` | 3 | 0.025 | 0.99 | Ya cumple |
| `cilindro_deslizamiento_a_rodadura` | 2 | 0.025 | 0.71 | Ya cumple |
| `flux_potencia_superficie_finita_apertura` | 1 | 0.025 | 0.82 | Ya cumple |
| `rodadura_rueda` | 2 | 0.025 | 0.69 | Ya cumple |
| `semiconductor_canonico` | 3 | 0.025 | 1.12 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_emissio_superficial_corrent` | 3 | 0.025 | 0.66 | Ya cumple |
| `espectro_ruido_acustico` | 1 | 0.025 | 0.43 | Ya cumple |
| `ona_pulsada_parametres_i_fwhm` | 3 | 0.025 | 1.30 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `histeresis_magnetica_puntos` | 1 | 0.024 | 0.71 | Ya cumple |
| `precesion_y_rotacion_libre` | 2 | 0.024 | 0.80 | Ya cumple |
| `calculadora_acustica_i_decibels` | 3 | 0.024 | 0.80 | Ya cumple |
| `niveles_moleculares_anarmonicos` | 1 | 0.024 | 1.01 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `sistema_dos_estados_cuantico` | 2 | 0.024 | 1.40 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `secciones_eficaces_reaccion` | 3 | 0.024 | 1.15 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_hidrodinamica_bernoulli_poiseuille` | 4 | 0.024 | 0.84 | Ya cumple |
| `tensor_tensiones_3d_principales` | 2 | 0.024 | 1.60 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `particula_caja_3d` | 1 | 0.024 | 1.16 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `atwood_con_inercia_polea` | 3 | 0.024 | 0.83 | Ya cumple |
| `energia_solido_rodante` | 2 | 0.023 | 0.65 | Ya cumple |
| `perdida_carga_darcy` | 2 | 0.023 | 0.59 | Ya cumple |
| `energia_densitat_magnetica_inductor` | 3 | 0.023 | 0.31 | Ya cumple |
| `numeros_adimensionales` | 6 | 0.023 | 0.43 | Ya cumple |
| `colision_relativista_dinamica_inelastica` | 3 | 0.023 | 1.33 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `viga_biapoyada_cargas` | 3 | 0.023 | 0.66 | Ya cumple |
| `colision_dos_cuerpos_1d` | 2 | 0.023 | 1.11 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calibracion_instrumento` | 2 | 0.023 | 0.50 | Ya cumple |
| `antena_dipol_radiacio_i_espectre` | 2 | 0.023 | 0.41 | Ya cumple |
| `equiparticion_energia_gas` | 3 | 0.023 | 0.59 | Ya cumple |
| `niveles_moleculares_acoplados` | 1 | 0.023 | 0.86 | Ya cumple |
| `calculadora_lents_primes_i_dioptres` | 3 | 0.022 | 0.50 | Ya cumple |
| `aberraciones_seidel_aplicacion` | 1 | 0.022 | 0.55 | Ya cumple |
| `calculadora_semiconductors_fermi_i_dopatge` | 3 | 0.022 | 0.95 | Ya cumple |
| `calculadora_interferencia_young_films` | 4 | 0.022 | 0.60 | Ya cumple |
| `calculadora_radiacio_cos_negre_planck` | 3 | 0.022 | 0.83 | Ya cumple |
| `choque_con_muelle_1d` | 2 | 0.022 | 0.95 | Ya cumple |
| `atmosfera_barometrica_distribucion` | 2 | 0.022 | 0.56 | Ya cumple |
| `escalfament_termic_pols_electromagnetic` | 2 | 0.022 | 0.78 | Ya cumple |
| `variacion_entropia_gas_ideal` | 2 | 0.022 | 0.85 | Ya cumple |
| `oscilaciones_piston_gas` | 3 | 0.022 | 0.69 | Ya cumple |
| `calculadora_snell_reflexio_total` | 3 | 0.022 | 0.86 | Ya cumple |
| `dinamica_inversa_analitica` | 2 | 0.021 | 0.60 | Ya cumple |
| `heterounion_bandas` | 2 | 0.021 | 0.57 | Ya cumple |
| `niveles_moleculares_rotovibracionales` | 1 | 0.021 | 0.79 | Ya cumple |
| `triangulacio_radar_directe_i_reflexio_terra` | 1 | 0.021 | 0.81 | Ya cumple |
| `intercambiador_calor_ntu` | 3 | 0.021 | 0.83 | Ya cumple |
| `calculadora_hidrostatica_arquimedes` | 3 | 0.021 | 0.58 | Ya cumple |
| `descomposicio_vectorial_i_projeccio` | 2 | 0.021 | 0.81 | Ya cumple |
| `gas_ideal_estado` | 1 | 0.021 | 0.55 | Ya cumple |
| `aleta_e_intercambiador_cruzado` | 3 | 0.021 | 0.69 | Ya cumple |
| `entropia_boltzmann` | 2 | 0.021 | 0.56 | Ya cumple |
| `oscilador_3d_isotropo` | 3 | 0.021 | 1.03 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `masa_reducida_y_dos_cuerpos` | 3 | 0.021 | 0.82 | Ya cumple |
| `ciclo_carnot` | 3 | 0.021 | 0.65 | Ya cumple |
| `fibra_optica_parametros` | 4 | 0.020 | 0.67 | Ya cumple |
| `fibra_dispersion_modal` | 3 | 0.020 | 0.92 | Ya cumple |
| `dispersion_vidrio_catalogo` | 2 | 0.020 | 0.71 | Ya cumple |
| `umbral_produccion_relativista` | 1 | 0.020 | 0.63 | Ya cumple |
| `reconstruccio_ona_restriccions_geometriches` | 2 | 0.020 | 0.68 | Ya cumple |
| `tensor_tensiones_2d` | 2 | 0.020 | 1.01 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `colision_relativista_creacion` | 2 | 0.020 | 1.34 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `cristalografia_reticular` | 2 | 0.020 | 0.90 | Ya cumple |
| `aberracion_esferica_lente` | 3 | 0.020 | 1.07 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_ones_estacionaries_tubs` | 2 | 0.019 | 0.48 | Ya cumple |
| `ona_electromagnetica_plana_relacions` | 3 | 0.019 | 0.51 | Ya cumple |
| `difraccio_obertura_i_criteri_ona_plana` | 3 | 0.019 | 0.56 | Ya cumple |
| `profundidad_penetracion_em` | 3 | 0.019 | 0.77 | Ya cumple |
| `colision_relativista_dinamica` | 2 | 0.019 | 1.28 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `balance_volumen_control` | 1 | 0.019 | 0.47 | Ya cumple |
| `radiacion_stefan_boltzmann` | 2 | 0.019 | 0.69 | Ya cumple |
| `vasos_comunicantes_estratificados` | 2 | 0.019 | 0.55 | Ya cumple |
| `calculadora_efecte_fotoelectric_compton` | 3 | 0.019 | 1.04 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `contacto_metal_semiconductor` | 2 | 0.019 | 0.39 | Ya cumple |
| `ciclos_termicos_avanzados` | 4 | 0.019 | 0.70 | Ya cumple |
| `propiedades_saturacion_agua` | 2 | 0.018 | 0.58 | Ya cumple |
| `colision_relativista_conservacion` | 2 | 0.018 | 0.64 | Ya cumple |
| `cambio_fase_energia` | 1 | 0.018 | 0.45 | Ya cumple |
| `exergia_flujo_gas_ideal` | 1 | 0.018 | 0.56 | Ya cumple |
| `superconductor_criticos` | 2 | 0.018 | 0.46 | Ya cumple |
| `recombinacion_srh` | 1 | 0.018 | 0.50 | Ya cumple |
| `ondas_dispersion_viga` | 2 | 0.018 | 0.46 | Ya cumple |
| `osciladores_acoplados_modos_normales` | 1 | 0.018 | 1.03 | Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado |
| `calculadora_maniobres_hohmann` | 3 | 0.018 | 0.86 | Ya cumple |
| `calculadora_difraccio_fraunhofer_i_xarxes` | 4 | 0.018 | 0.46 | Ya cumple |
| `calculadora_doppler_acustic` | 1 | 0.018 | 0.52 | Ya cumple |
| `elasticidad_deformacion` | 3 | 0.018 | 0.49 | Ya cumple |
| `conduccion_termica_fourier` | 3 | 0.018 | 0.50 | Ya cumple |
| `oscilador_cuantico_armonico` | 3 | 0.018 | 0.71 | Ya cumple |
| `membrana_circular_modos` | 2 | 0.017 | 0.49 | Ya cumple |
| `cuasi_fermi_no_equilibrio` | 1 | 0.017 | 0.50 | Ya cumple |
| `membrana_rectangular_modos` | 2 | 0.017 | 0.50 | Ya cumple |
| `operadores_escalera_armonico` | 3 | 0.017 | 0.87 | Ya cumple |
| `enlace_optico_modulado` | 2 | 0.017 | 0.57 | Ya cumple |
| `momento_inercia_compuesto` | 2 | 0.017 | 0.62 | Ya cumple |
| `operadores_momento_angular` | 3 | 0.017 | 0.86 | Ya cumple |
| `litografia_resolucion_dosis` | 2 | 0.017 | 0.39 | Ya cumple |
| `niveles_atomicos_hidrogenoides` | 2 | 0.017 | 0.78 | Ya cumple |
| `acustica_potencia_directividad` | 2 | 0.017 | 0.36 | Ya cumple |
| `potencial_efectivo_orbita` | 1 | 0.017 | 0.67 | Ya cumple |
| `pressio_radiacio_i_propulsio_fotonica` | 4 | 0.017 | 0.39 | Ya cumple |
| `aislamiento_vibraciones_transmisibilidad` | 2 | 0.017 | 0.60 | Ya cumple |
| `aberracion_cromatica_lente` | 2 | 0.017 | 0.75 | Ya cumple |
| `espectre_freq_i_propagacio_medi` | 3 | 0.017 | 0.66 | Ya cumple |
| `difusion_arrhenius` | 3 | 0.017 | 0.41 | Ya cumple |
| `batidos_ondas` | 2 | 0.017 | 0.58 | Ya cumple |
| `viscoelasticidad_kelvin_voigt` | 2 | 0.016 | 0.51 | Ya cumple |
| `energia_enlace_desde_ame` | 1 | 0.016 | 0.47 | Ya cumple |
| `rotor_rigido_energetico` | 2 | 0.016 | 0.51 | Ya cumple |
| `degeneracion_sistema_cuantico` | 3 | 0.016 | 0.38 | Ya cumple |
| `campo_cercano_lejano_dipolo` | 2 | 0.016 | 0.40 | Ya cumple |
| `mareas_potencial_efectivo` | 2 | 0.016 | 0.60 | Ya cumple |
| `corrent_desplacament_camp_induit_condensador` | 3 | 0.016 | 0.54 | Ya cumple |
| `acoplamiento_momento_angular` | 1 | 0.016 | 0.57 | Ya cumple |
| `elasticidad_poisson_corte` | 3 | 0.015 | 0.50 | Ya cumple |
| `tension_superficial_presion` | 1 | 0.015 | 0.37 | Ya cumple |
| `vector_poynting_i_intensitat` | 2 | 0.015 | 0.53 | Ya cumple |
| `masas_efectivas_dos` | 1 | 0.015 | 0.56 | Ya cumple |
| `destruccion_exergia_proceso` | 2 | 0.015 | 0.29 | Ya cumple |
| `actividad_optica` | 1 | 0.015 | 0.44 | Ya cumple |
| `conveccion_termica` | 2 | 0.015 | 0.39 | Ya cumple |
| `vacantes_concentracion` | 1 | 0.015 | 0.48 | Ya cumple |
| `instrumentos_opticos_aumentos` | 3 | 0.015 | 0.32 | Ya cumple |
| `teorema_steiner` | 1 | 0.015 | 0.36 | Ya cumple |
| `colision_masa_pesada` | 2 | 0.015 | 0.50 | Ya cumple |
| `calculadora_polaritzacio_malus_brewster` | 2 | 0.014 | 0.33 | Ya cumple |
| `transmisibilidad_vibracion` | 2 | 0.014 | 0.54 | Ya cumple |
| `fracciones_fase_palanca` | 2 | 0.014 | 0.32 | Ya cumple |
| `ley_desplazamiento_wien` | 2 | 0.013 | 0.37 | Ya cumple |
| `equacions_maxwell_sistema_integral` | 2 | 0.010 | 0.28 | Ya cumple |
