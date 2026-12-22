# SignalsLab: catálogo por caso de los ejercicios oficiales (ES-01..ES-178)

> **Estado a 2026-12-22:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Los casos oficiales añadidos después (FIR por ventanas VTU, atenuador π, Kaiser METU) están fuera de la numeración ES; ver pendientes.

Generado por `python tools/signals_es_catalogue.py --write` (SIG-GAP-04, puntos 1 y 5). Los estados salen de la auditoría de la regla 11 (`tools/signals_regla11_audit.py`) y de las tablas del generador; `tests/test_signals_es_case_catalogue.py` falla si un caso queda sin clasificar, si una prueba citada no existe o si este fichero no coincide con el generado.

Casos: 178. coincide: 143; errata de la fuente (motor correcto): 12; discrepa (defecto del motor): 0; parcial: 0; no soportado: 0; excluido: 21; fuente inaccesible: 2; sin clasificar: 0.

Solo «coincide» y «errata de la fuente (motor correcto)» cuentan como resueltos por el motor y contrastados con la solución oficial. «parcial» tiene subpreguntas oficiales que el motor no produce; «excluido» y «fuente inaccesible» no validan nada (sus pruebas, si las hay, son de regresión).

**Discrepancias de la fuente frente a defectos del motor (punto 5).** Una discrepancia con la oficial se clasifica como errata de la fuente solo cuando la prueba documenta el análisis (segundo camino, coherencia con los datos del propio enunciado) y asierta el valor correcto y que el valor impreso queda fuera de tolerancia; si no, sería «discrepa (defecto del motor)». Defectos del motor abiertos: 0. Defecto del motor encontrado y corregido al revisar ES-28 (2026-12-20): `design_fir_window_for_template` devolvía L = 133 con Hamming; el mínimo es 121, como dice la oficial («121 a 131»).

| Caso | Estado | Prueba(s) | Nota |
|---|---|---|---|
| ES-01 | coincide | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` | a1/a0 por relative_magnitude del analizador; DFT por el motor (migrado) |
| ES-02 | coincide | `test_signals_exam_acceptance.py::test_es02_exam_2019_radar_propagation_delay_dft` | fm, longitudes, Nmin por delay_estimation_plan; t0=pos/fm por delay_from_peak_index; método de 4 pasos por correlate_via_dft_flip |
| ES-03 | coincide | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` | f, f0, L=99, A1, A2 y Px por solve_inverse_spectrum (2.o cero en k=680 leído de la figura; convención L=2L1−1 del enunciado vía triangular_length_offset=-1); PDF oficial 2on control grup 40 25-05-2021 |
| ES-04 | coincide | `test_signals_exam_acceptance.py::test_es04_exam_2021_rf_access_identification` | N, L, fm y picos transcritos de la figura |
| ES-05 | coincide | `test_signals_exam_acceptance.py::test_es05_exam_2023_aliasing_and_frequency_folding` | tonos y fm del enunciado |
| ES-06 | coincide | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` | pulsos transcritos |
| ES-07 | coincide | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` | polos y cancelador; fm mínima por pack_fdm_channels + fdm_min_sampling_hz (empaquetado contiguo leído por el motor) |
| ES-08 | coincide | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` | plantilla en Hz por FilterTemplate.from_hz; órdenes por igualdad exacta (60/61, 9, 5, 4) |
| ES-09 | coincide | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` | tonos en Hz por sample_tones y bins por bin_of_hz (migrado) |
| ES-10 | coincide | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` | Ej1 H(f) por fourier_transform_at_hz del h(t) centrado del enunciado; Ej2 por TransferFunctionZ (from_difference_equation, response_at, passband_character, modulated_by_cosine, response_to_tones); PDF oficial 1er control 24-03-2023 |
| ES-11 | excluido | `test_signals_exam_acceptance.py::test_es11_exam_2022_spectral_inversion_and_matched_filter` | sin solución oficial: el enunciado de inversión (1er control 26-10-2022) viene sin solución y el filtro adaptado antipodal no aparece en los PDF aportados |
| ES-12 | coincide | `test_signals_exam_acceptance.py::test_es12_exam_2025_half_wave_rectifier_properties_and_power` | half_wave_rectify + verificador + serie de Fourier (DC, fundamental, potencia) |
| ES-13 | coincide | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` | ganancias, duraciones y retardo T=250 s / t3 por delay_from_correlation_onset desde el inicio de r_yx de la figura (t1=150 s) |
| ES-14 | excluido | `test_signals_exam_acceptance.py::test_es14_exam_2022_cascade_delay_exponential_convolution` | solución oficial no localizada: la forma cerrada no se puede atribuir a la fuente |
| ES-15 | coincide | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` | reescrito: H(0), cutoff_hz(60), half_power_hz, first_time_below e y=x*h del motor |
| ES-16 | coincide | `test_signals_exam_acceptance.py::test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` | a, M del enunciado; /p/ oficial |
| ES-17 | coincide | `test_signals_exam_acceptance.py::test_es17_exam_2023_01_19_final_sinc_zeros_and_reverberator` | ceros por fourier_transform_at_hz; polos del reverberador |
| ES-18 | excluido | `test_signals_exam_acceptance.py::test_es18_exam_2023_12_20_radar_pulse_compression` | sin fuente: el parcial del 20-12-2023 no tiene ejercicio de radar; datos D y alfa elegidos por la prueba |
| ES-19 | errata de la fuente (motor correcto) | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` | apartado 6: peso ×2 de las rayas 390/410 Hz |
| ES-20 | coincide | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` | teclado DTMF del motor; espectro de rayas, cota B_h<707 Hz, salida y potencia por line_spectrum.LineSpectrum (PDF oficial Solucions P3 SST, parcial 30/10/2024) |
| ES-21 | coincide | `test_signals_exam_acceptance.py::test_es21_exam_primer_parcial_c1_g10_system_properties` | verificadores continuo (x², x(2t), con memoria) y discreto ((−1)^n) |
| ES-22 | coincide | `test_signals_exam_acceptance.py::test_es22_exam_segon_parcial_chebyshev_and_cauer_order_estimation` | plantilla transcrita |
| ES-23 | coincide | `test_signals_exam_acceptance.py::test_es23_exam_segon_parcial_2024_radar_doppler_velocity` | doppler_shift_hz y radial_velocity_from_doppler |
| ES-24 | coincide | `test_signals_exam_acceptance.py::test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` | separación por fdm_min_carrier_spacing_hz |
| ES-25 | coincide | `test_signals_exam_practice_cases.py::test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` | dtft_magnitude_extrema desde aⁿ (la señal de 57/60 es la potencia simbólica del enunciado) |
| ES-26 | excluido | `test_signals_exam_practice_cases.py::test_es26_p2_regresion_longitud_y_suma_de_la_convolucion_excluido` | sin solución oficial utilizable: parámetros «a confirmar» en §22 |
| ES-27 | coincide | `test_signals_exam_practice_cases.py::test_es27_p10_tolerancias_de_la_plantilla` | alpha_to_delta |
| ES-28 | coincide | `test_signals_exam_practice_cases.py::test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser` | design_fir_window_for_template: rectangular rechazada, Hamming mínima en [121,131], Kaiser β y L |
| ES-29 | coincide | `test_signals_exam_practice_cases.py::test_es29_p11_ordenes_de_las_cuatro_familias` | estimadores de orden de las cuatro familias |
| ES-30 | coincide | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` | is_stable, max_pole_modulus del diseño SOS y aviso de la forma directa (direct_form_precision) |
| ES-31 | coincide | `test_signals_exam_practice_cases.py::test_es31_p5_primer_cero_de_las_ventanas_continuas` | continuous_window_spectrum desde Π(t/T) y Λ(2t/T) |
| ES-32 | coincide | `test_signals_exam_practice_cases.py::test_es32_p5_par_de_tonos_mas_proximo_frente_al_lobulo_del_triangulo` | closest_key_tone_pair y lóbulo de continuous_window_spectrum |
| ES-33 | fuente inaccesible | — | P6: la recuperación del canal 2 exige los audios de la práctica (material del usuario, fuera del repositorio) |
| ES-34 | excluido | `test_signals_exam_practice_cases.py::test_es34_regresion_filtro_adaptado_por_dft_excluido` | sin solución oficial utilizable: fórmula general sin instancia numérica |
| ES-35 | errata de la fuente (motor correcto) | `test_signals_exam_tanda2.py::test_es74_control_2023g10_pulsos_correlacion_continua` | R_p1p2 del final 10-1-2020 ej. 2.2: una de las tres opciones oficiales con el signo mal |
| ES-36 | excluido | `test_signals_exam_practice_cases.py::test_es36_regresion_retardo_y_ganancia_por_correlacion_excluido` | sin solución oficial utilizable: valores «a confirmar» en §22 |
| ES-37 | excluido | — | final 2022 ej. 3: §22 deja las frecuencias de los usuarios «a confirmar»; sin enunciado numérico completo |
| ES-38 | excluido | `test_signals_exam_practice_cases.py::test_es38_regresion_muestreo_en_frecuencia_excluido` | sin solución oficial utilizable: corte no dado, respuesta cualitativa |
| ES-39 | coincide | `test_signals_exam_practice_cases.py::test_es39_tdm_de_n_canales_cotas_simbolicas` | tdm_timing simbólico; 214-216 transcriben la oficial 1/(2B) y T/N |
| ES-40 | fuente inaccesible | — | P1: dm_serie.mp3 es privado y opcional; una senoide sintética no es el enunciado |
| ES-41 | errata de la fuente (motor correcto) | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` | apartado 7: errata aritmética de la solución |
| ES-42 | coincide | `test_signals_exam_tanda1.py::test_es42_final_2025_rectificador_puerta_y_potencias` | half_wave_rectify, average_power, fundamental_period; puerta centrada con su Ty |
| ES-43 | coincide | `test_signals_exam_tanda1.py::test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas` | Ej3.4 por fdm_dsb_sampling_check/fdm_min_sampling_hz (banda superior centrada en fm/2 se pliega sobre sí misma); Ej3.9 L oficial 55 dentro de [55,57] |
| ES-44 | coincide | `test_signals_exam_tanda1.py::test_es44_final_2023q2_eco_fir_y_compensador` | /H1/² con mag_squared del motor |
| ES-45 | coincide | `test_signals_exam_tanda1.py::test_es45_final_2023q2_pulso_rectangular_h_y_salida` | H(f), salida, Ey y Py=0 (asymptotic_average_power) por el motor |
| ES-46 | coincide | `test_signals_exam_tanda1.py::test_es46_final_2023q2_lectura_espectral_fundamental` | N, fm y pico de la figura |
| ES-47 | coincide | `test_signals_exam_tanda1.py::test_es47_final_2024q1_coeficientes_fourier_periodicas` | 0.2251·e^{-jπ/4} es el valor oficial |
| ES-48 | coincide | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` | ap. f por sampling.sample_rect_train (tren de Π cerrado muestreado a Tm=T/4 → N0=16, p5[n]; enunciado del PDF oficial 230088 Final 2024 Q1, cabecera 16/01/2023 errata); reflect, convolución, DFT y absolute_sum del motor |
| ES-49 | errata de la fuente (motor correcto) | `test_signals_exam_tanda1.py::test_es49_final_2024q1_sistema_01n_salidas_y_z` | «Fmin=0» y «H(Fmin)=0» escritos por errata |
| ES-50 | coincide | `test_signals_exam_tanda1.py::test_es50_final_2021_06_exponencial_menos40db_y_muestreo` | h(t) transcrita (from_exponential_impulse); G_dB(0) y fa=-60 dB por el motor; dt=1/fs con la fs oficial elegida |
| ES-51 | errata de la fuente (motor correcto) | `test_signals_exam_tanda1.py::test_es51_final_2021_06_tren_alternado_coeficientes` | b_k a la mitad (errata ×2) |
| ES-52 | coincide | `test_signals_exam_tanda1.py::test_es52_final_2021_06_identificacion_dos_tonos` | N, L, fs y picos de la figura |
| ES-53 | coincide | `test_signals_exam_tanda1.py::test_es53_final_2022_usuarios_dft_y_umbrales` | tonos en Hz por sample_tones (migrado) |
| ES-54 | coincide | `test_signals_exam_tanda1.py::test_es54_final_2022_canal_exponencial_db_y_duracion` | H(0.2 Hz) con response_at_hz: módulo, fase en rad y dB |
| ES-55 | coincide | `test_signals_exam_tanda1.py::test_es55_final_2020_01_10_tremolo_dft_pico` | z(t) del motor desde el enunciado; Ty por fundamental_period; pico por positive_frequency_peak |
| ES-56 | coincide | `test_signals_exam_tanda1.py::test_es56_final_2020_01_10_pulsos_ortogonales_discreto` | reflect + periodize + DFT; R(0) por value_at |
| ES-57 | coincide | `test_signals_exam_tanda1.py::test_es57_final_2020_01_13_dos_tonos_ventana_66` | máximos por SpectrumResult.find_peaks (migrado) |
| ES-58 | excluido | `test_signals_exam_tanda1.py::test_es58_final_2023q1_pulso_bifasico_autocorrelacion` | solución oficial ilegible: los esperados salen de la definición |
| ES-59 | coincide | `test_signals_exam_tanda1.py::test_es59_final_2023q1_dft_p5_delta_desconocidas` | valores oficiales con √2 |
| ES-60 | coincide | `test_signals_exam_tanda1.py::test_es60_problema3_musica_aliasing_picos_dft` | plegado por el motor; posiciones de pico no dependen de A (A=1 declarada) |
| ES-61 | coincide | `test_signals_exam_tanda1.py::test_es61_fragmento_sistemas_1_y_2_propiedades` | sistemas transcritos; clasifica el verificador |
| ES-62 | coincide | `test_signals_exam_tanda1.py::test_es62_final_2023q1_muestreo_banda_5b` | ancho de banda por fdm_total_bandwidth_hz y periodo de Z_m por sampled_spectrum_period_hz desde B, 2B, 3B y fm |
| ES-63 | coincide | `test_signals_exam_tanda2.py::test_es63_control_2018_tdm_coeficientes_n2_n3` | a1/a0 por relative_magnitude (migrado) |
| ES-64 | coincide | `test_signals_exam_tanda2.py::test_es64_control_2018_sinusoide_enventanada_dft` | x[n]=3cos(2π0.2n) del enunciado |
| ES-65 | coincide | `test_signals_exam_tanda2.py::test_es65_control_2019_lectura_kg_frecuencias_amplitudes` | Frecuencias, L, T1 y amplitudes por solve_inverse_spectrum; el nulo k=220 es la lectura de figura citada por la solucion oficial (L=1000/20). |
| ES-66 | coincide | `test_signals_exam_group_delay_detection.py::test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist`<br>`test_signals_exam_tanda2.py::test_es66_control_2019_radar_n_minimo_y_muestreo` | compara f_m del fotograma con la oficial; fm, longitudes y Nmin por delay_estimation_plan |
| ES-67 | coincide | `test_signals_exam_tanda2.py::test_es67_control_2020_12_retardo_instancia_parametrica` | Eid y Lx simbólicos: Lx=4Eid por pulse_length_for_energy; n0, b, t0 y máximos por estimate_rect_channel |
| ES-68 | coincide | `test_signals_exam_tanda2.py::test_es68_control_2020_12_periodicidad_ventana_triangular` | frecuencias por el motor; amplitud discrepante registrada, no asertada |
| ES-69 | coincide | `test_signals_exam_tanda2.py::test_es69_control_2021_05_reverberacion_sala` | p6 transcrita del enunciado |
| ES-70 | coincide | `test_signals_exam_tanda2.py::test_es70_control_2021_12_edificio_identificacion` | solve_inverse_spectrum (picos de la figura); Ej1.1 por sampling.frequency_code_capacity (f_i=i·0.1 MHz, 2 habitatges por piso, fm=1 MHz; PDF oficial Segon control 21-12-2021); Ac en Nyquist: discrepancia registrada, no asertada |
| ES-71 | coincide | `test_signals_exam_tanda2.py::test_es71_parcial_2021_12_usuarios_sincronizados_y_desincronizados` | tonos en Hz y usuario desincronizado por sample_tones (migrado) |
| ES-72 | coincide | `test_signals_exam_tanda2.py::test_es72_parcial_2021_12_tren_triangular_dsf_potencia` | t mod 4 transcribe la periodicidad |
| ES-73 | coincide | `test_signals_exam_tanda2.py::test_es73_control_2021_12_muestreo_triangular_pulsos` | /a_k/² por harmonic_powers del motor (migrado) |
| ES-74 | coincide | `test_signals_exam_tanda2.py::test_es74_control_2023g10_pulsos_correlacion_continua` | pulsos de la figura transcritos |
| ES-75 | coincide | `test_signals_exam_tanda2.py::test_es75_control_2023g10_tren_triangular_y_lectura` | ak por la serie; fx por solve_inverse_spectrum; Lx, Tw, T por rect_window_length_from_line, window_duration_s, time_unit_from_fundamental (lectura /X[0]/=268.65 citada por la solución) |
| ES-76 | coincide | `test_signals_exam_group_delay_detection.py::test_es76_upc_parcial_2022_alias_a_continua_en_el_barrido`<br>`test_signals_exam_tanda2.py::test_es76_parcial_2022_senoidal_dft_100_y_10` | frecuencia aparente del fotograma; tonos en Hz y alias por sample_tones (migrado) |
| ES-77 | coincide | `test_signals_exam_tanda2.py::test_es77_parcial_2022_pulso_periodico_autocorrelacion` | pulso y periodicidad transcritos |
| ES-78 | coincide | `test_signals_exam_tanda2.py::test_es78_parcial_2023_dft_1000_y_aliasing_8k` | muestreo a 16 y 8 kHz por sample_tones; el alias lo produce el motor (migrado) |
| ES-79 | coincide | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` | A, B, T simbólicos: correlaciones y salida por PiecewiseSignal, descomposición en triángulos y Y(f) exactas |
| ES-80 | excluido | `test_signals_exam_tanda2.py::test_es80_parcial_2023_onda_cuadrada_dk` | sin solución oficial utilizable: solución manuscrita del alumno, no oficial; y(t) aplicada por el test |
| ES-81 | errata de la fuente (motor correcto) | `test_signals_exam_tanda2.py::test_es81_segundo_parcial_2024_fir_eco20` | /H(F)/² con 10F en lugar de 20F |
| ES-82 | coincide | `test_signals_exam_tanda2.py::test_es82_segundo_parcial_2024_fdm_lectura_figura` | L por solve_inverse_spectrum (5.o cero en k=0 transcrito); A, B, C por fdm_dft_reading.solve_fdm_branch_gains con el esquema del PDF oficial Segon Parcial 18-12-2024 (ramas A, B cos(2πn/4), C(−1)^n; H(f)=Π(f/16000)) |
| ES-83 | coincide | `test_signals_exam_tanda2.py::test_es83_segundo_parcial_2024_cuadrada_pm2` | t mod 2 transcribe la periodicidad |
| ES-84 | coincide | `test_signals_exam_tanda2.py::test_es84_segundo_parcial_2025_fir_eco10` | H(z) y p5[n+2] transcritos |
| ES-85 | coincide | `test_signals_exam_tanda2.py::test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4` | t mod 2 transcribe la periodicidad |
| ES-86 | coincide | `test_signals_exam_tanda2.py::test_es86_control_2018_tdm_recuperacion_muestreo` | B, N, Tm simbólicos: cotas y tasa del multiplex por tdm_timing |
| ES-87 | coincide | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` | alpha simbólico: convolución exacta por SymbolicSequence; igualdad exacta con h2, h e y oficiales |
| ES-88 | coincide | `test_signals_exam_tanda3.py::test_es88_control2023_media_movil_tonos_y_trapecio` | h, H, salida, Ey y Py=0 por el motor |
| ES-89 | coincide | `test_signals_exam_tanda3.py::test_es89_control2023_recursivo_menos_medio` | /H/² en F=0, 1/4 y H(1/2) con response_at |
| ES-90 | errata de la fuente (motor correcto) | `test_signals_exam_tanda3.py::test_es90_control2023_filtro_modulado_paso_bajas` | valor impreso con errata (ver la prueba) |
| ES-91 | coincide | `test_signals_exam_tanda3.py::test_es91_control2023_tren_triangular_dsf_y_constante` | C_k con el T real; H y y(t)=4 por fourier_transform_at_hz y through_impulse_response |
| ES-92 | errata de la fuente (motor correcto) | `test_signals_exam_tanda3.py::test_es92_g10_2021_exponencial_h_y_f3db` | f3dB impresa con errata ×10 |
| ES-93 | coincide | `test_signals_exam_tanda3.py::test_es93_g10_2021_exp_por_rectangulo` | y(t) oficial transcrita por tramos |
| ES-94 | coincide | `test_signals_exam_tanda3.py::test_es94_g10_2021_modulador_filtrado_aprox6` | serie de la señal modulada y through_transfer_function |
| ES-95 | coincide | `test_signals_exam_tanda3.py::test_es95_g10_2021_ecualizador_dos_bandas` | y por TransferFunctionZ.parallel (migrado) |
| ES-96 | coincide | `test_signals_exam_tanda3.py::test_es96_g20_2021_exponencial_h_y_f3db` | f3dB, f1 y t1 por el motor (half_power_hz, cutoff_hz, first_time_below) |
| ES-97 | coincide | `test_signals_exam_tanda3.py::test_es97_g20_2021_exp_por_rectangulo` | y(t) oficial transcrita por tramos |
| ES-98 | coincide | `test_signals_exam_tanda3.py::test_es98_g20_2021_modulador_filtrado_casi_nulo` | /H/ en las frecuencias oficiales con response_at_hz |
| ES-99 | coincide | `test_signals_exam_tanda3.py::test_es99_g20_2021_ecualizador_bandas_intercambiadas` | y por TransferFunctionZ.parallel (migrado) |
| ES-100 | excluido | `test_signals_exam_tanda3.py::test_es100_g10_2022_media_movil_5_derivado` | sin solución oficial utilizable: sin solución oficial (declarado) |
| ES-101 | excluido | `test_signals_exam_tanda3.py::test_es101_g10_2022_inversion_banda_digital_derivado` | sin solución oficial utilizable: sin solución oficial (declarado) |
| ES-102 | errata de la fuente (motor correcto) | `test_signals_exam_tanda3.py::test_es102_parcial2024_suma_11_terminos` | suma de 11 términos impresa con errata |
| ES-103 | coincide | `test_signals_exam_tanda3.py::test_es103_parcial2024_signo_y_filtro_rect_modulado` | signum + generadores + through_impulse_response |
| ES-104 | coincide | `test_signals_exam_tanda3.py::test_es104_parcial2024_dtmf_digital_pulsos` | pulsos p1000, p100 del enunciado |
| ES-105 | coincide | `test_signals_exam_tanda3.py::test_es105_parcial2024_dtmf_recursivo_maximo10` | recurrencia del enunciado |
| ES-106 | coincide | `test_signals_exam_tanda3.py::test_es106_g30_2014_eco_triangular_energias` | To simbólico: Ex=4To/3, Ey=5To/3 por integración exacta de PiecewiseSignal |
| ES-107 | coincide | `test_signals_exam_tanda3.py::test_es107_g30_2014_cancelador_digital_y_a_menos2` | D por ReverberatorIIR.from_delay; h_d y estabilidad por el motor |
| ES-108 | coincide | `test_signals_exam_tanda3.py::test_es108_qt2025_eco_rectangular_y_H` | H1 por delta_train_response; Ex, Ey con To=1 ms por rect_pulse_t + EchoFIR.from_delay; Px=Py=0 |
| ES-109 | coincide | `test_signals_exam_tanda3.py::test_es109_qt2025_cuadrada_dsf_y_fundamental` | Py por FourierSeriesReport.power_in_band(1, 1) (migrado) |
| ES-110 | coincide | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` | energía y soporte de x*x por Signal.energy/support (migrado) |
| ES-111 | errata de la fuente (motor correcto) | `test_signals_exam_global.py::test_es111_tudelft_q3_dsf_exp_y_parseval` | π·tanh(π) en lugar de π·coth(π) |
| ES-112 | coincide | `test_signals_exam_global.py::test_es112_tudelft_q2_polos_laplace_inversas` | antitransformadas por inverse_laplace_at (fracciones simples) |
| ES-113 | coincide | `test_signals_exam_global.py::test_es113_tudelft_q4_autocorrelacion_y_H` | r[n] y H(0), H(π) por el motor (Q4b/c fuera, parciales) |
| ES-114 | errata de la fuente (motor correcto) | `test_signals_exam_global.py::test_es114_tudelft_q6_polos_realizacion` | valores de los polos impresos con errata |
| ES-115 | coincide | `test_signals_exam_global.py::test_es115_mit_f11_q1_z_transform` | a simbólico: X(z) por z_transform de un sumatorio de impulsos; igualdad exacta con las dos formas oficiales |
| ES-116 | coincide | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` | diagrama transcrito con z_delay/z_gain/z_feedback_loop; K>4.5 por z_stable_gain_intervals (exacto, intervalo no acotado) |
| ES-117 | coincide | `test_signals_exam_global.py::test_es117_mit_f11_q4a_sistema_G` | G por bandpass_from_bode_reading (puntos de la figura oficial), g(t) por inverse_laplace_at, H con K=81 por feedback |
| ES-118 | coincide | `test_signals_exam_global.py::test_es118_mit_f11_q6_filtro_delta_menos_delta3` | /H/ oficial 2/sin(3Ω/2)/ en puntos; lectura con response_at_omega |
| ES-119 | coincide | `test_signals_exam_global.py::test_es119_mit_s10_q1_z_escalonada` | alpha simbólico: X(z) por separación polifásica de floor(n/3) y ROC por roc_radius |
| ES-120 | coincide | `test_signals_exam_global.py::test_es120_mit_s10_q2_diseno_ct` | H(s) sintetizada por bandpass_from_asymptotes desde los datos del enunciado (4, 100, w=5, 50) |
| ES-121 | coincide | `test_signals_exam_global.py::test_es121_mit_s10_q4_feedback_G` | H por from_straight_line_magnitude (esquinas 1, 3, 9 y 2/27 de la figura; fase mínima), G por open_loop_from_closed_loop; coincide con la 1.ª de las 4 soluciones oficiales |
| ES-122 | coincide | `test_signals_exam_global.py::test_es122_mit_s10_q5_fourier_inversa` | x[n] por inverse_dtft_polar desde /X/ y el ángulo dibujados en un periodo |
| ES-123 | coincide | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` | PDF oficial MIT F09 final: y1 por from_differential_equation/response_to/inverse_laplace_at; Q1b (K=10 del enunciado) por feedback/as_differential_equation; Q1c por stable_gain_intervals |
| ES-124 | coincide | `test_signals_exam_global.py::test_es124_stanford2006_q1_operador_promedio` | h, n simbólicos: núcleo del operador y multiplicador sinc(2nh) por fourier_series_multiplier |
| ES-125 | coincide | `test_signals_exam_global.py::test_es125_stanford2006_q2_energia_muestreo` | teorema de muestreo+Parseval para toda g de banda 1/2 con T=1 (bandlimited_sampled_energy_factor, condición probada) |
| ES-126 | coincide | `test_signals_exam_global.py::test_es126_eth_p1_tono_por_recursivo` | a=-√3/3 es dato; el bucle solo compara muestras con la salida oficial |
| ES-127 | coincide | `test_signals_exam_global.py::test_es127_eth_p2_muestreo_periodo_dft` | Ts por nyquist_max_period_s, N0 por fundamental_period_samples, x[n] por dfs_synthesis |
| ES-128 | coincide | `test_signals_exam_global.py::test_es128_eth_p5_fir_psd` | b0, b1 por ma1_spectral_factors con H(π)=1 |
| ES-129 | coincide | `test_signals_exam_global.py::test_es129_eth_p6_clasificacion_sistemas` | sistemas discretos del enunciado; clasifica el verificador |
| ES-130 | coincide | `test_signals_exam_global.py::test_es130_gate_q13_convolucion_laplace` | convolve + laplace_transform_at contra la clave en s |
| ES-131 | coincide | `test_signals_exam_global.py::test_es131_gate_q15_muestreo_aliasing_identico` | muestras por sample_tones con fm del enunciado (migrado) |
| ES-132 | coincide | `test_signals_exam_global.py::test_es132_gate_q16_polos_estable_causal` | coeficientes 5/6, 1/6, 1/3 transcritos del enunciado |
| ES-133 | coincide | `test_signals_exam_global.py::test_es133_gate_q37_q43_antisimetria_energia` | Q43 por affine_time/energy_ratio; Q37 a_{2m}=0 por harmonics_from_shift_symmetry (teorema del desplazamiento, exacto para toda x) |
| ES-134 | coincide | `test_signals_exam_global.py::test_es134_gate_q46_ancho_99pct_energia` | B por energy_bandwidth_hz dentro del intervalo oficial (migrado) |
| ES-135 | coincide | `test_signals_exam_global.py::test_es135_gate_q58_ortogonalidad` | n simbólico: productos internos exactos (orthogonality_report) y armónico (is_harmonic_of); clave A;C;D del answer key oficial |
| ES-136 | excluido | `test_signals_exam_global.py::test_es136_cnu2025_corea_dft_y_alias_derivados` | sin solución oficial utilizable: solo enunciado (declarado) |
| ES-137 | coincide | `test_signals_exam_global2.py::test_es137_berkeley_sp21_p1_periodos_discretos` | periodos por fundamental_period_samples (sin periodo ≤60 en el registro) |
| ES-138 | coincide | `test_signals_exam_global2.py::test_es138_berkeley_sp21_p2_clasificacion` | delta transcrita; el verificador del motor clasifica |
| ES-139 | coincide | `test_signals_exam_global2.py::test_es139_berkeley_sp21_p43_dsf_diente_sierra` | t mod 2 transcribe la periodicidad del enunciado |
| ES-140 | coincide | `test_signals_exam_global2.py::test_es140_berkeley_sp21_p46_pesos_armonicos` | through_impulse_train + ft_impulse_weight |
| ES-141 | coincide | `test_signals_exam_global2.py::test_es141_berkeley_sp21_p42_eco_magnitud` | eco continuo por delta_train_response |
| ES-142 | coincide | `test_signals_exam_global2.py::test_es142_berkeley_sp21_p5_rl` | H por rl_lowpass, h(t) por inverse_laplace_at |
| ES-143 | coincide | `test_signals_exam_global2.py::test_es143_utaustin_f24_p2_convoluciones`<br>`test_signals_exam_global2.py::test_es143a_por_fotogramas_de_la_animacion` | h=[1,1,1,1] transcrita; y[n] de los fotogramas del motor |
| ES-144 | coincide | `test_signals_exam_global2.py::test_es144_utaustin_f23_p4_polocero` | polos y ceros por second_order_bandpass_iir desde fs, fc y las bandas eliminadas |
| ES-145 | coincide | `test_signals_exam_global2.py::test_es145_utaustin_f24_p1_clasificacion` | verify_continuous_system_properties sobre los sistemas del enunciado |
| ES-146 | coincide | `test_signals_exam_global2.py::test_es146_utaustin_f24_p6_cubo_espectral` | power_law + analyze_signal (amplitudes independientes de w0) |
| ES-147 | excluido | `test_signals_exam_global2.py::test_es147_tsinghua2019_q2_convoluciones_derivado` | sin solución oficial utilizable: sin soluciones (declarado) |
| ES-148 | excluido | `test_signals_exam_global2.py::test_es148_tsinghua2019_q3_z_bilateral_derivado` | sin solución oficial utilizable: sin soluciones (declarado) |
| ES-149 | coincide | `test_signals_exam_global2.py::test_es149_ntnu08_p2_respuesta_impulsional` | coeficientes 5/6, 1/6 transcritos; bucle solo compara |
| ES-150 | coincide | `test_signals_exam_global2.py::test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion` | a por levinson_durbin sobre r del motor (migrado) |
| ES-151 | excluido | `test_signals_exam_global2.py::test_es151_utokyo2025_p1_convolucion_correlacion_derivado` | sin solución oficial utilizable: sin soluciones (declarado) |
| ES-152 | excluido | `test_signals_exam_global2.py::test_es152_utokyo2025_p1_comb_autocorr_derivado` | sin solución oficial utilizable: sin soluciones (declarado) |
| ES-153 | excluido | `test_signals_exam_global2.py::test_es153_purdue_f19_p4abc_energias` | sin solución oficial utilizable: esperado por oráculo Parseval: la solución oficial es ilegible |
| ES-154 | excluido | `test_signals_exam_global2.py::test_es154_purdue_f19_p4def_areas` | sin solución oficial utilizable: esperado por oráculo (oficial ilegible, clase ES-153); área DFT[0]·dt en el test |
| ES-155 | excluido | `test_signals_exam_global2.py::test_es155_purdue_f19_p4gh_sinc_energia` | sin solución oficial utilizable: esperado por oráculo (oficial ilegible); se mide x, no y |
| ES-156 | excluido | `test_signals_exam_global2.py::test_es156_purdue_f19_p2a_dirichlet_muestreo` | sin solución oficial utilizable: esperado por oráculo DTFT (oficial ilegible, clase ES-153) |
| ES-157 | errata de la fuente (motor correcto) | `test_signals_exam_global2.py::test_es157_tuberlin_2013_dft_102` | signo de la DFT incoherente con su definición |
| ES-158 | coincide | `test_signals_exam_global2.py::test_es158_kit_ws1920_a1_periodo_fundamental` | T=1/2 por fundamental_period_samples (migrado) |
| ES-159 | coincide | `test_signals_exam_global2.py::test_es159_kit_ws1920_a1g_y2_0` | Y2(0) por Signal.integral (migrado) |
| ES-160 | coincide | `test_signals_exam_global2.py::test_es160_kit_ws1920_a2_g1_polos` | G1 por from_state_space con las matrices del enunciado (Klausur WS19-20 A2) |
| ES-161 | coincide | `test_signals_exam_global2.py::test_es161_kit_ws1920_a2_g2_polos_ceros` | ceros cerrados oficiales |
| ES-162 | coincide | `test_signals_exam_global2.py::test_es162_ilmenau_a4_potencias_parseval` | fourier_series_t desde C(k); potencias, rms, peak_power y power_in_band del motor |
| ES-163 | coincide | `test_signals_exam_global2.py::test_es163_ilmenau_a6_periodicidad_gcd` | f0 y T por common_fundamental_hz (migrado) |
| ES-164 | coincide | `test_signals_exam_global2.py::test_es164_meiji2024_q1f_coeficientes` | f en [-π,π) transcrita; t_start del analizador (migrado) |
| ES-165 | coincide | `test_signals_exam_global2.py::test_es165_meiji2024_q1g_coeficientes_gibbs` | c_k por el analizador; salto por periodic_extension_jump |
| ES-166 | coincide | `test_signals_exam_global2.py::test_es166_liu2026_p1a_primera_orden` | G identificada por first_order_from_step |
| ES-167 | coincide | `test_signals_exam_global2.py::test_es167_liu2025_p1a_ganancia_tau` | G y salida estacionaria por first_order_from_gain_tau/step_final_value |
| ES-168 | coincide | `test_signals_exam_global2.py::test_es168_liu2025_p5_sensibilidad` | K simbólico: S, T por sensitivity_functions, /S(jw)/ exacto y /S/<1 probado (proves_magnitude_below_one) |
| ES-169 | coincide | `test_signals_exam_global2.py::test_es169_columbia_f04_p1_cos_menos_sin` | C y θ por cosine_form |
| ES-170 | coincide | `test_signals_exam_global2.py::test_es170_columbia_f03_p2_menos_cos_menos_sin` | C y θ por cosine_form |
| ES-171 | coincide | `test_signals_exam_global2.py::test_es171_columbia_f04_p4_p5_clasificacion` | verify_continuous_system_properties sobre los sistemas del enunciado |
| ES-172 | coincide | `test_signals_exam_group_delay_detection.py::test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` | τ_g por SignalsService.group_delay |
| ES-173 | coincide | `test_signals_exam_group_delay_detection.py::test_es173_mit6341_ps2_2b_retardo_constante_entero_sin_ser_retardo_puro` | max−min comprueba la constancia oficial |
| ES-174 | coincide | `test_signals_exam_group_delay_detection.py::test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` | comparación de igualdad oficial |
| ES-175 | coincide | `test_signals_exam_group_delay_detection.py::test_es175_umd_enee630_p7_b2_wiener_dos_coeficientes` | R, p y w por autocorrelation_mse_statistics |
| ES-176 | coincide | `test_signals_exam_group_delay_detection.py::test_es176_umd_enee630_p7_b3_wiener_con_u_n_menos_2` | R, p y w por autocorrelation_mse_statistics |
| ES-177 | coincide | `test_signals_exam_group_delay_detection.py::test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` | comparación de raíces oficiales |
| ES-178 | coincide | `test_signals_exam_group_delay_detection.py::test_es178_unr_cs474_ecualizacion_de_histograma_3x3` | histogram_equalization |

## Qué no está demostrado

- Un estado «coincide» valida ese ejercicio con ese enunciado y esa respuesta oficial; no prueba la corrección general del motor (reglas 1-2 de AGENTS.md).
- Las respuestas oficiales de ES-01..ES-40 se transcribieron del material del usuario (fuera del repositorio) a la tabla de §22 de SIGNALS_LAB.md; no se han vuelto a cotejar con los PDF.
- Las erratas de la fuente se basan en el análisis de cada prueba; no están confirmadas por los autores de las soluciones.
- P3 y P8 no tienen material (decisión D22): no generan casos ES y no se han revisado.
- ES-33 y ES-40 dependen de audios que no están disponibles; ES-37 y los excluidos no tienen una respuesta oficial numérica utilizable.
