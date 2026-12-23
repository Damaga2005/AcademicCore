# SignalsLab: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)

Generado por `python tools/signals_regla11_audit.py --write`. Heurística sintáctica: ver el docstring de la herramienta para qué señala y sus límites. Una señal es una pista para revisar a mano, no una condena; la ausencia de señales no prueba el cumplimiento.

Totales: 178 pruebas en los ficheros de examen; 79 con señales graves; 79 de ellas revisadas a mano.

Veredictos a mano (señaladas + vistas al leer): cumple: 157, no soportado: 0, excluido: 21, discrepancia: 0, parcial: 0, derivado: 0, sin motor: 0.

Conteo de la regla 11: en ámbito 157 pruebas (excluidas con motivo: 21); resueltas por el motor y coincidentes con la oficial («cumple»): 157; discrepantes: 0; no soportadas (prueba entera): 0; subpreguntas no soportadas quitadas de pruebas «cumple»: 12; subpreguntas excluidas (respuesta no única o sin valor oficial): 4; estados heredados sin cerrar («parcial», «derivado», «sin motor»): 0. Solo «cumple» cuenta como resuelto por el motor.

Pruebas sin señales y sin revisión a mano: 0 (no auditadas a mano: su cumplimiento NO está verificado).

| Fichero | Pruebas | Con señales graves | Revisadas | Señales por fórmula (informativas) |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | 24 | 6 | 6 | 4 |
| `test_signals_exam_global.py` | 27 | 13 | 13 | 11 |
| `test_signals_exam_global2.py` | 36 | 18 | 18 | 21 |
| `test_signals_exam_group_delay_detection.py` | 9 | 1 | 1 | 0 |
| `test_signals_exam_practice_cases.py` | 13 | 3 | 3 | 1 |
| `test_signals_exam_tanda1.py` | 22 | 11 | 11 | 11 |
| `test_signals_exam_tanda2.py` | 24 | 13 | 13 | 10 |
| `test_signals_exam_tanda3.py` | 23 | 14 | 14 | 15 |

## Pruebas con señales graves

| Fichero | Prueba | Tipo | Líneas | Revisión |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es02_exam_2019_radar_propagation_delay_dft` | cuenta sobre la salida | 143, 144, 146 | cumple: fm, longitudes, Nmin por delay_estimation_plan; t0=pos/fm por delay_from_peak_index; método de 4 pasos por correlate_via_dft_flip |
| `test_signals_exam_acceptance.py` | `test_es09_exam_2024_accumulator_regimes_and_dtmf` | búsqueda | 396 | cumple: tonos en Hz por sample_tones y bins por bin_of_hz (migrado) |
| `test_signals_exam_acceptance.py` | `test_es14_exam_2022_cascade_delay_exponential_convolution` | búsqueda | 596 | excluido: solución oficial no localizada: la forma cerrada no se puede atribuir a la fuente |
| `test_signals_exam_acceptance.py` | `test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` | dato calculado | 662 | cumple: a, M del enunciado; |p| oficial |
| `test_signals_exam_acceptance.py` | `test_es18_exam_2023_12_20_radar_pulse_compression` | dato calculado | 710 | excluido: sin fuente: el parcial del 20-12-2023 no tiene ejercicio de radar; datos D y alfa elegidos por la prueba |
| `test_signals_exam_acceptance.py` | `test_es19_exam_2020_01_10_final_musical_tremolo_am` | cuenta sobre la salida | 765, 773 | cumple: apartados 1-8 desde el enunciado real (z0 triangular): verify_continuous_system_properties, analyze_signal(triangle_wave_t), modulated_rect_harmonic_selector, through_impulse_response, max_input_bandwidth_after_product_hz; errata oficial x2 en las rayas 390/410 Hz asertada con el valor correcto |
| `test_signals_exam_global.py` | `test_es110_tudelft_q1_energia_soporte_laplace` | dato calculado | 105 | cumple: energía y soporte de x*x por Signal.energy/support (migrado) |
| `test_signals_exam_global.py` | `test_es111_tudelft_q3_dsf_exp_y_parseval` | búsqueda, dato calculado | 123, 125, 126, 127, 129, 130, 132 | cumple: coeficientes y Px por el analizador; sum 1/(1+k^2)=pi coth(pi) por parseval_series_sum (errata oficial pi tanh(pi) asertada fuera de tolerancia) |
| `test_signals_exam_global.py` | `test_es114_tudelft_q6_polos_realizacion` | dato calculado | 181 | cumple: esperado = raíces cerradas (errata oficial documentada); conclusión «inestable» oficial |
| `test_signals_exam_global.py` | `test_es115_mit_f11_q1_z_transform` | cuenta sobre la salida | 203, 204, 205, 206 | cumple: a simbólico: X(z) por z_transform de un sumatorio de impulsos; igualdad exacta con las dos formas oficiales |
| `test_signals_exam_global.py` | `test_es118_mit_f11_q6_filtro_delta_menos_delta3` | dato calculado | 254 | cumple: |H| oficial 2|sin(3Ω/2)| en puntos; lectura con response_at_omega |
| `test_signals_exam_global.py` | `test_es119_mit_s10_q1_z_escalonada` | cuenta sobre la salida | 269, 270, 271 | cumple: alpha simbólico: X(z) por separación polifásica de floor(n/3) y ROC por roc_radius |
| `test_signals_exam_global.py` | `test_es121_mit_s10_q4_feedback_G` | dato calculado | 302 | cumple: H por from_straight_line_magnitude (esquinas 1, 3, 9 y 2/27 de la figura; fase mínima), G por open_loop_from_closed_loop; coincide con la 1.ª de las 4 soluciones oficiales |
| `test_signals_exam_global.py` | `test_es124_stanford2006_q1_operador_promedio` | cuenta sobre la salida, dato calculado | 369 | cumple: h, n simbólicos: núcleo del operador y multiplicador sinc(2nh) por fourier_series_multiplier |
| `test_signals_exam_global.py` | `test_es126_eth_p1_tono_por_recursivo` | búsqueda, dato calculado | 392, 394, 398 | cumple: a=-√3/3 es dato; el bucle solo compara muestras con la salida oficial |
| `test_signals_exam_global.py` | `test_es127_eth_p2_muestreo_periodo_dft` | dato calculado | 412, 413 | cumple: Ts por nyquist_max_period_s, N0 por fundamental_period_samples, x[n] por dfs_synthesis |
| `test_signals_exam_global.py` | `test_es132_gate_q16_polos_estable_causal` | dato calculado | 490 | cumple: coeficientes 5/6, 1/6, 1/3 transcritos del enunciado |
| `test_signals_exam_global.py` | `test_es134_gate_q46_ancho_99pct_energia` | dato calculado | 528 | cumple: B por energy_bandwidth_hz dentro del intervalo oficial (migrado) |
| `test_signals_exam_global.py` | `test_es135_gate_q58_ortogonalidad` | cuenta sobre la salida, dato calculado | 544, 545, 547 | cumple: n simbólico: productos internos exactos (orthogonality_report) y armónico (is_harmonic_of); clave A;C;D del answer key oficial |
| `test_signals_exam_global2.py` | `test_es138_berkeley_sp21_p2_clasificacion` | dato calculado | 98 | cumple: delta transcrita; el verificador del motor clasifica |
| `test_signals_exam_global2.py` | `test_es139_berkeley_sp21_p43_dsf_diente_sierra` | dato calculado | 108 | cumple: t mod 2 transcribe la periodicidad del enunciado |
| `test_signals_exam_global2.py` | `test_es140_berkeley_sp21_p46_pesos_armonicos` | dato calculado | 127, 130 | cumple: through_impulse_train + ft_impulse_weight |
| `test_signals_exam_global2.py` | `test_es141_berkeley_sp21_p42_eco_magnitud` | dato calculado | 141 | cumple: eco continuo por delta_train_response |
| `test_signals_exam_global2.py` | `test_es143_utaustin_f24_p2_convoluciones` | dato calculado | 171 | cumple: h=[1,1,1,1] transcrita |
| `test_signals_exam_global2.py` | `test_es144_utaustin_f23_p4_polocero` | dato calculado | 217, 220, 222 | cumple: polos y ceros por second_order_bandpass_iir desde fs, fc y las bandas eliminadas |
| `test_signals_exam_global2.py` | `test_es146_utaustin_f24_p6_cubo_espectral` | dato calculado | 251 | cumple: power_law + analyze_signal (amplitudes independientes de w0) |
| `test_signals_exam_global2.py` | `test_es149_ntnu08_p2_respuesta_impulsional` | búsqueda, dato calculado | 294, 296 | cumple: coeficientes 5/6, 1/6 transcritos; bucle solo compara |
| `test_signals_exam_global2.py` | `test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion` | dato calculado | 305 | cumple: a por levinson_durbin sobre r del motor (migrado) |
| `test_signals_exam_global2.py` | `test_es154_purdue_f19_p4def_areas` | cuenta sobre la salida | 378, 382 | excluido: sin solución oficial utilizable: esperado por oráculo (oficial ilegible, clase ES-153); área DFT[0]·dt en el test |
| `test_signals_exam_global2.py` | `test_es155_purdue_f19_p4gh_sinc_energia` | dato calculado | 395 | excluido: sin solución oficial utilizable: esperado por oráculo (oficial ilegible); se mide x, no y |
| `test_signals_exam_global2.py` | `test_es156_purdue_f19_p2a_dirichlet_muestreo` | dato calculado | 409, 411, 412 | excluido: sin solución oficial utilizable: esperado por oráculo DTFT (oficial ilegible, clase ES-153) |
| `test_signals_exam_global2.py` | `test_es159_kit_ws1920_a1g_y2_0` | dato calculado | 456, 461, 463, 464 | cumple: Y2(0) por Signal.integral (migrado) |
| `test_signals_exam_global2.py` | `test_es160_kit_ws1920_a2_g1_polos` | dato calculado | 478 | cumple: G1 por from_state_space con las matrices del enunciado (Klausur WS19-20 A2) |
| `test_signals_exam_global2.py` | `test_es161_kit_ws1920_a2_g2_polos_ceros` | dato calculado | 501 | cumple: ceros cerrados oficiales |
| `test_signals_exam_global2.py` | `test_es164_meiji2024_q1f_coeficientes` | dato calculado | 553, 555 | cumple: f en [-π,π) transcrita; t_start del analizador (migrado) |
| `test_signals_exam_global2.py` | `test_es165_meiji2024_q1g_coeficientes_gibbs` | dato calculado | 572, 574, 579 | cumple: c_k por el analizador; salto por periodic_extension_jump |
| `test_signals_exam_global2.py` | `test_es168_liu2025_p5_sensibilidad` | cuenta sobre la salida | 631, 632, 633, 634 | cumple: K simbólico: S, T por sensitivity_functions, |S(jw)| exacto y |S|<1 probado (proves_magnitude_below_one) |
| `test_signals_exam_group_delay_detection.py` | `test_es173_mit6341_ps2_2b_retardo_constante_entero_sin_ser_retardo_puro` | cuenta sobre la salida | 55 | cumple: max−min comprueba la constancia oficial |
| `test_signals_exam_practice_cases.py` | `test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` | cuenta sobre la salida | 57, 60 | cumple: dtft_magnitude_extrema desde aⁿ (la señal de 57/60 es la potencia simbólica del enunciado) |
| `test_signals_exam_practice_cases.py` | `test_es36_regresion_retardo_y_ganancia_por_correlacion_excluido` | cuenta sobre la salida, dato calculado | 191 | excluido: sin solución oficial utilizable: valores «a confirmar» en §22 |
| `test_signals_exam_practice_cases.py` | `test_es39_tdm_de_n_canales_cotas_simbolicas` | cuenta sobre la salida | 219, 220, 221 | cumple: tdm_timing simbólico; 214-216 transcriben la oficial 1/(2B) y T/N |
| `test_signals_exam_tanda1.py` | `test_es41_final_2025_reverberator_errata_en_apartado_7` | dato calculado | 104 | cumple: 15+2/1.8 es el valor oficial corregido (errata documentada) |
| `test_signals_exam_tanda1.py` | `test_es42_final_2025_rectificador_puerta_y_potencias` | dato calculado | 128 | cumple: half_wave_rectify, average_power, fundamental_period; puerta centrada con su Ty |
| `test_signals_exam_tanda1.py` | `test_es45_final_2023q2_pulso_rectangular_h_y_salida` | dato calculado | 201, 209, 219 | cumple: H(f), salida, Ey y Py=0 (asymptotic_average_power) por el motor |
| `test_signals_exam_tanda1.py` | `test_es47_final_2024q1_coeficientes_fourier_periodicas` | dato calculado | 248 | cumple: 0.2251·e^{-jπ/4} es el valor oficial |
| `test_signals_exam_tanda1.py` | `test_es50_final_2021_06_exponencial_menos40db_y_muestreo` | dato calculado | 324 | cumple: h(t) transcrita (from_exponential_impulse); G_dB(0) y fa=-60 dB por el motor; dt=1/fs con la fs oficial elegida |
| `test_signals_exam_tanda1.py` | `test_es51_final_2021_06_tren_alternado_coeficientes` | dato calculado | 344 | cumple: a_k por el analizador; b_k por through_impulse_response (errata ×2 documentada) |
| `test_signals_exam_tanda1.py` | `test_es55_final_2020_01_10_tremolo_dft_pico` | cuenta sobre la salida | 454 | cumple: z(t) del motor desde el enunciado; Ty por fundamental_period; pico por positive_frequency_peak |
| `test_signals_exam_tanda1.py` | `test_es56_final_2020_01_10_pulsos_ortogonales_discreto` | búsqueda | 475 | cumple: reflect + periodize + DFT; R(0) por value_at |
| `test_signals_exam_tanda1.py` | `test_es58_final_2023q1_pulso_bifasico_autocorrelacion` | cuenta sobre la salida | 508, 513 | excluido: solución oficial ilegible: los esperados salen de la definición |
| `test_signals_exam_tanda1.py` | `test_es59_final_2023q1_dft_p5_delta_desconocidas` | dato calculado | 538, 539, 541, 542, 543, 545 | cumple: valores oficiales con √2 |
| `test_signals_exam_tanda1.py` | `test_es62_final_2023q1_muestreo_banda_5b` | dato calculado | 608 | cumple: ancho de banda por fdm_total_bandwidth_hz y periodo de Z_m por sampled_spectrum_period_hz desde B, 2B, 3B y fm |
| `test_signals_exam_tanda2.py` | `test_es67_control_2020_12_retardo_instancia_parametrica` | cuenta sobre la salida | 160, 162, 163 | cumple: Eid y Lx simbólicos: Lx=4Eid por pulse_length_for_energy; n0, b, t0 y máximos por estimate_rect_channel |
| `test_signals_exam_tanda2.py` | `test_es69_control_2021_05_reverberacion_sala` | dato calculado | 205, 209 | cumple: p6 transcrita del enunciado |
| `test_signals_exam_tanda2.py` | `test_es72_parcial_2021_12_tren_triangular_dsf_potencia` | dato calculado | 284, 285, 286 | cumple: t mod 4 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es73_control_2021_12_muestreo_triangular_pulsos` | dato calculado | 308, 309, 310 | cumple: |a_k|² por harmonic_powers del motor (migrado) |
| `test_signals_exam_tanda2.py` | `test_es75_control_2023g10_tren_triangular_y_lectura` | dato calculado | 380, 382, 383, 386 | cumple: ak por la serie; fx por solve_inverse_spectrum; Lx, Tw, T por rect_window_length_from_line, window_duration_s, time_unit_from_fundamental (lectura |X[0]|=268.65 citada por la solución) |
| `test_signals_exam_tanda2.py` | `test_es79_parcial_2023_correlaciones_pulsos_rect` | cuenta sobre la salida, dato calculado | 480, 481, 482, 484, 485, 488, 489, 490, 496, 498 | cumple: A, B, T simbólicos: correlaciones y salida por PiecewiseSignal, descomposición en triángulos y Y(f) exactas |
| `test_signals_exam_tanda2.py` | `test_es80_parcial_2023_onda_cuadrada_dk` | dato calculado | 511, 519 | excluido: sin solución oficial utilizable: solución manuscrita del alumno, no oficial; y(t) aplicada por el test |
| `test_signals_exam_tanda2.py` | `test_es81_segundo_parcial_2024_fir_eco20` | dato calculado | 546 | cumple: errata oficial (10F por 20F) documentada y asertada; ceros oficiales 0.9659 confirman L=20 |
| `test_signals_exam_tanda2.py` | `test_es82_segundo_parcial_2024_fdm_lectura_figura` | dato calculado | 602 | cumple: L por solve_inverse_spectrum (5.o cero en k=0 transcrito); A, B, C por fdm_dft_reading.solve_fdm_branch_gains con el esquema del PDF oficial Segon Parcial 18-12-2024 (ramas A, B cos(2πn/4), C(−1)^n; H(f)=Π(f/16000)) |
| `test_signals_exam_tanda2.py` | `test_es83_segundo_parcial_2024_cuadrada_pm2` | dato calculado | 613 | cumple: t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es84_segundo_parcial_2025_fir_eco10` | dato calculado | 644 | cumple: H(z) y p5[n+2] transcritos |
| `test_signals_exam_tanda2.py` | `test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4` | dato calculado | 676 | cumple: Ej1.6 frecuencias (L=250 entra como dato) y Ej2 por el motor; t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es86_control_2018_tdm_recuperacion_muestreo` | cuenta sobre la salida | 700, 701, 703, 704 | cumple: B, N, Tm simbólicos: cotas y tasa del multiplex por tdm_timing |
| `test_signals_exam_tanda3.py` | `test_es100_g10_2022_media_movil_5_derivado` | dato calculado | 368, 370, 371, 372 | excluido: sin solución oficial utilizable: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es101_g10_2022_inversion_banda_digital_derivado` | sin motor | 375 | excluido: sin solución oficial utilizable: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es102_parcial2024_suma_11_terminos` | dato calculado | 401, 405 | cumple: H(0) y ceros k/11 con response_at; salidas oficiales |
| `test_signals_exam_tanda3.py` | `test_es103_parcial2024_signo_y_filtro_rect_modulado` | cuenta sobre la salida, dato calculado | 429, 430 | cumple: signum + generadores + through_impulse_response |
| `test_signals_exam_tanda3.py` | `test_es106_g30_2014_eco_triangular_energias` | cuenta sobre la salida | 485, 486, 487, 488 | cumple: To simbólico: Ex=4To/3, Ey=5To/3 por integración exacta de PiecewiseSignal |
| `test_signals_exam_tanda3.py` | `test_es108_qt2025_eco_rectangular_y_H` | dato calculado | 522, 530, 532, 534, 535 | cumple: H1 por delta_train_response; Ex, Ey con To=1 ms por rect_pulse_t + EchoFIR.from_delay; Px=Py=0 |
| `test_signals_exam_tanda3.py` | `test_es109_qt2025_cuadrada_dsf_y_fundamental` | dato calculado | 546 | cumple: Py por FourierSeriesReport.power_in_band(1, 1) (migrado) |
| `test_signals_exam_tanda3.py` | `test_es87_parcial2022_cascada_h1_delta5_h1` | cuenta sobre la salida | 79, 81, 83, 86 | cumple: alpha simbólico: convolución exacta por SymbolicSequence; igualdad exacta con h2, h e y oficiales |
| `test_signals_exam_tanda3.py` | `test_es88_control2023_media_movil_tonos_y_trapecio` | dato calculado | 116, 120 | cumple: h, H, salida, Ey y Py=0 por el motor |
| `test_signals_exam_tanda3.py` | `test_es91_control2023_tren_triangular_dsf_y_constante` | búsqueda, cuenta sobre la salida, dato calculado | 169, 171, 172, 173, 180, 181, 184 | cumple: C_k con el T real; H y y(t)=4 por fourier_transform_at_hz y through_impulse_response |
| `test_signals_exam_tanda3.py` | `test_es93_g10_2021_exp_por_rectangulo` | dato calculado | 223, 224 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es95_g10_2021_ecualizador_dos_bandas` | búsqueda, dato calculado | 265, 268, 271, 273 | cumple: y por TransferFunctionZ.parallel (migrado) |
| `test_signals_exam_tanda3.py` | `test_es97_g20_2021_exp_por_rectangulo` | dato calculado | 311, 312 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es99_g20_2021_ecualizador_bandas_intercambiadas` | búsqueda, dato calculado | 345, 348, 351, 353 | cumple: y por TransferFunctionZ.parallel (migrado) |

## Revisadas a mano sin señales del heurístico

| Fichero | Prueba | Revisión |
|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es01_exam_2018_tdm_and_windowed_sinusoid` | cumple: a1/a0 por relative_magnitude del analizador; DFT por el motor (migrado) |
| `test_signals_exam_acceptance.py` | `test_es03_exam_2020_2021_triangular_window_reading` | cumple: f, f0, L=99, A1, A2 y Px por solve_inverse_spectrum (2.o cero en k=680 leído de la figura; convención L=2L1−1 del enunciado vía triangular_length_offset=-1); PDF oficial 2on control grup 40 25-05-2021 |
| `test_signals_exam_acceptance.py` | `test_es04_exam_2021_rf_access_identification` | cumple: N, L, fm y picos transcritos de la figura |
| `test_signals_exam_acceptance.py` | `test_es05_exam_2023_aliasing_and_frequency_folding` | cumple: tonos y fm del enunciado |
| `test_signals_exam_acceptance.py` | `test_es06_exam_2023_orthogonal_signals_and_matched_filter` | cumple: pulsos transcritos |
| `test_signals_exam_acceptance.py` | `test_es07_exam_2025_reverberator_and_fdm_limits` | cumple: polos y cancelador; fm mínima por pack_fdm_channels + fdm_min_sampling_hz (empaquetado contiguo leído por el motor) |
| `test_signals_exam_acceptance.py` | `test_es08_filter_order_estimates_slides` | cumple: plantilla en Hz por FilterTemplate.from_hz; órdenes por igualdad exacta (60/61, 9, 5, 4) |
| `test_signals_exam_acceptance.py` | `test_es10_exam_2023_integrator_nulls_and_iir_modulation` | cumple: Ej1 H(f) por fourier_transform_at_hz del h(t) centrado del enunciado; Ej2 por TransferFunctionZ (from_difference_equation, response_at, passband_character, modulated_by_cosine, response_to_tones); PDF oficial 1er control 24-03-2023 |
| `test_signals_exam_acceptance.py` | `test_es11_exam_2022_spectral_inversion_and_matched_filter` | excluido: sin solución oficial: el enunciado de inversión (1er control 26-10-2022) viene sin solución y el filtro adaptado antipodal no aparece en los PDF aportados |
| `test_signals_exam_acceptance.py` | `test_es12_exam_2025_half_wave_rectifier_properties_and_power` | cumple: half_wave_rectify + verificador + serie de Fourier (DC, fundamental, potencia) |
| `test_signals_exam_acceptance.py` | `test_es13_exam_2022_exponential_channel_effective_duration_and_delay` | cumple: ganancias, duraciones y retardo T=250 s / t3 por delay_from_correlation_onset desde el inicio de r_yx de la figura (t1=150 s) |
| `test_signals_exam_acceptance.py` | `test_es15_exam_2021_10_28_continuous_exponential_filtering` | cumple: reescrito: H(0), cutoff_hz(60), half_power_hz, first_time_below e y=x*h del motor |
| `test_signals_exam_acceptance.py` | `test_es17_exam_2023_01_19_final_sinc_zeros_and_reverberator` | cumple: ceros por fourier_transform_at_hz; polos del reverberador |
| `test_signals_exam_acceptance.py` | `test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` | cumple: teclado DTMF del motor; espectro de rayas, cota B_h<707 Hz, salida y potencia por line_spectrum.LineSpectrum (PDF oficial Solucions P3 SST, parcial 30/10/2024) |
| `test_signals_exam_acceptance.py` | `test_es21_exam_primer_parcial_c1_g10_system_properties` | cumple: verificadores continuo (x², x(2t), con memoria) y discreto ((−1)^n) |
| `test_signals_exam_acceptance.py` | `test_es22_exam_segon_parcial_chebyshev_and_cauer_order_estimation` | cumple: plantilla transcrita |
| `test_signals_exam_acceptance.py` | `test_es23_exam_segon_parcial_2024_radar_doppler_velocity` | cumple: doppler_shift_hz y radial_velocity_from_doppler |
| `test_signals_exam_acceptance.py` | `test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` | cumple: separación por fdm_min_carrier_spacing_hz |
| `test_signals_exam_global.py` | `test_es112_tudelft_q2_polos_laplace_inversas` | cumple: antitransformadas por inverse_laplace_at (fracciones simples) |
| `test_signals_exam_global.py` | `test_es113_tudelft_q4_autocorrelacion_y_H` | cumple: r[n] y H(0), H(π) por el motor (Q4b/c fuera, parciales) |
| `test_signals_exam_global.py` | `test_es116_mit_f11_q2_rango_K_estable` | cumple: diagrama transcrito con z_delay/z_gain/z_feedback_loop; K>4.5 por z_stable_gain_intervals (exacto, intervalo no acotado) |
| `test_signals_exam_global.py` | `test_es117_mit_f11_q4a_sistema_G` | cumple: G por bandpass_from_bode_reading (puntos de la figura oficial), g(t) por inverse_laplace_at, H con K=81 por feedback |
| `test_signals_exam_global.py` | `test_es120_mit_s10_q2_diseno_ct` | cumple: H(s) sintetizada por bandpass_from_asymptotes desde los datos del enunciado (4, 100, w=5, 50) |
| `test_signals_exam_global.py` | `test_es122_mit_s10_q5_fourier_inversa` | cumple: x[n] por inverse_dtft_polar desde |X| y el ángulo dibujados en un periodo |
| `test_signals_exam_global.py` | `test_es123_mit_f09_q1_estabilidad_feedback` | cumple: PDF oficial MIT F09 final: y1 por from_differential_equation/response_to/inverse_laplace_at; Q1b (K=10 del enunciado) por feedback/as_differential_equation; Q1c por stable_gain_intervals |
| `test_signals_exam_global.py` | `test_es125_stanford2006_q2_energia_muestreo` | cumple: teorema de muestreo+Parseval para toda g de banda 1/2 con T=1 (bandlimited_sampled_energy_factor, condición probada) |
| `test_signals_exam_global.py` | `test_es128_eth_p5_fir_psd` | cumple: b0, b1 por ma1_spectral_factors con H(π)=1 |
| `test_signals_exam_global.py` | `test_es129_eth_p6_clasificacion_sistemas` | cumple: sistemas discretos del enunciado; clasifica el verificador |
| `test_signals_exam_global.py` | `test_es130_gate_q13_convolucion_laplace` | cumple: convolve + laplace_transform_at contra la clave en s |
| `test_signals_exam_global.py` | `test_es131_gate_q15_muestreo_aliasing_identico` | cumple: muestras por sample_tones con fm del enunciado (migrado) |
| `test_signals_exam_global.py` | `test_es133_gate_q37_q43_antisimetria_energia` | cumple: Q43 por affine_time/energy_ratio; Q37 a_{2m}=0 por harmonics_from_shift_symmetry (teorema del desplazamiento, exacto para toda x) |
| `test_signals_exam_global.py` | `test_es136_cnu2025_corea_dft_y_alias_derivados` | excluido: sin solución oficial utilizable: solo enunciado (declarado) |
| `test_signals_exam_global2.py` | `test_es137_berkeley_sp21_p1_periodos_discretos` | cumple: periodos por fundamental_period_samples (sin periodo ≤60 en el registro) |
| `test_signals_exam_global2.py` | `test_es142_berkeley_sp21_p5_rl` | cumple: H por rl_lowpass, h(t) por inverse_laplace_at |
| `test_signals_exam_global2.py` | `test_es143a_por_fotogramas_de_la_animacion` | cumple: y[n] de los fotogramas del motor |
| `test_signals_exam_global2.py` | `test_es145_utaustin_f24_p1_clasificacion` | cumple: verify_continuous_system_properties sobre los sistemas del enunciado |
| `test_signals_exam_global2.py` | `test_es147_tsinghua2019_q2_convoluciones_derivado` | excluido: sin solución oficial utilizable: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es148_tsinghua2019_q3_z_bilateral_derivado` | excluido: sin solución oficial utilizable: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es151_utokyo2025_p1_convolucion_correlacion_derivado` | excluido: sin solución oficial utilizable: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es152_utokyo2025_p1_comb_autocorr_derivado` | excluido: sin solución oficial utilizable: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es153_purdue_f19_p4abc_energias` | excluido: sin solución oficial utilizable: esperado por oráculo Parseval: la solución oficial es ilegible |
| `test_signals_exam_global2.py` | `test_es157_tuberlin_2013_dft_102` | cumple: magnitudes oficiales; signo de la oficial incoherente con su definición (errata documentada) |
| `test_signals_exam_global2.py` | `test_es158_kit_ws1920_a1_periodo_fundamental` | cumple: T=1/2 por fundamental_period_samples (migrado) |
| `test_signals_exam_global2.py` | `test_es162_ilmenau_a4_potencias_parseval` | cumple: fourier_series_t desde C(k); potencias, rms, peak_power y power_in_band del motor |
| `test_signals_exam_global2.py` | `test_es163_ilmenau_a6_periodicidad_gcd` | cumple: f0 y T por common_fundamental_hz (migrado) |
| `test_signals_exam_global2.py` | `test_es166_liu2026_p1a_primera_orden` | cumple: G identificada por first_order_from_step |
| `test_signals_exam_global2.py` | `test_es167_liu2025_p1a_ganancia_tau` | cumple: G y salida estacionaria por first_order_from_gain_tau/step_final_value |
| `test_signals_exam_global2.py` | `test_es169_columbia_f04_p1_cos_menos_sin` | cumple: C y θ por cosine_form |
| `test_signals_exam_global2.py` | `test_es170_columbia_f03_p2_menos_cos_menos_sin` | cumple: C y θ por cosine_form |
| `test_signals_exam_global2.py` | `test_es171_columbia_f04_p4_p5_clasificacion` | cumple: verify_continuous_system_properties sobre los sistemas del enunciado |
| `test_signals_exam_group_delay_detection.py` | `test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` | cumple: τ_g por SignalsService.group_delay |
| `test_signals_exam_group_delay_detection.py` | `test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` | cumple: comparación de igualdad oficial |
| `test_signals_exam_group_delay_detection.py` | `test_es175_umd_enee630_p7_b2_wiener_dos_coeficientes` | cumple: R, p y w por autocorrelation_mse_statistics |
| `test_signals_exam_group_delay_detection.py` | `test_es176_umd_enee630_p7_b3_wiener_con_u_n_menos_2` | cumple: R, p y w por autocorrelation_mse_statistics |
| `test_signals_exam_group_delay_detection.py` | `test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` | cumple: comparación de raíces oficiales |
| `test_signals_exam_group_delay_detection.py` | `test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist` | cumple: compara f_m del fotograma con la oficial |
| `test_signals_exam_group_delay_detection.py` | `test_es76_upc_parcial_2022_alias_a_continua_en_el_barrido` | cumple: frecuencia aparente del fotograma |
| `test_signals_exam_group_delay_detection.py` | `test_es178_unr_cs474_ecualizacion_de_histograma_3x3` | cumple: histogram_equalization |
| `test_signals_exam_practice_cases.py` | `test_es26_p2_regresion_longitud_y_suma_de_la_convolucion_excluido` | excluido: sin solución oficial utilizable: parámetros «a confirmar» en §22 |
| `test_signals_exam_practice_cases.py` | `test_es27_p10_tolerancias_de_la_plantilla` | cumple: alpha_to_delta |
| `test_signals_exam_practice_cases.py` | `test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser` | cumple: design_fir_window_for_template: rectangular rechazada, Hamming mínima en [121,131], Kaiser β y L |
| `test_signals_exam_practice_cases.py` | `test_es29_p11_ordenes_de_las_cuatro_familias` | cumple: estimadores de orden de las cuatro familias |
| `test_signals_exam_practice_cases.py` | `test_es30_p11_butterworth_65_en_sos_estable` | cumple: is_stable, max_pole_modulus del diseño SOS y aviso de la forma directa (direct_form_precision) |
| `test_signals_exam_practice_cases.py` | `test_es31_p5_primer_cero_de_las_ventanas_continuas` | cumple: continuous_window_spectrum desde Π(t/T) y Λ(2t/T) |
| `test_signals_exam_practice_cases.py` | `test_es32_p5_par_de_tonos_mas_proximo_frente_al_lobulo_del_triangulo` | cumple: closest_key_tone_pair y lóbulo de continuous_window_spectrum |
| `test_signals_exam_practice_cases.py` | `test_es34_regresion_filtro_adaptado_por_dft_excluido` | excluido: sin solución oficial utilizable: fórmula general sin instancia numérica |
| `test_signals_exam_practice_cases.py` | `test_regresion_simetria_de_la_correlacion_cruzada` | excluido: no es un ejercicio: regresión de propiedad (ES-35 está en tanda2) |
| `test_signals_exam_practice_cases.py` | `test_es38_regresion_muestreo_en_frecuencia_excluido` | excluido: sin solución oficial utilizable: corte no dado, respuesta cualitativa |
| `test_signals_exam_tanda1.py` | `test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas` | cumple: Ej3.4 por fdm_dsb_sampling_check/fdm_min_sampling_hz (banda superior centrada en fm/2 se pliega sobre sí misma); Ej3.9 L oficial 55 dentro de [55,57] |
| `test_signals_exam_tanda1.py` | `test_es44_final_2023q2_eco_fir_y_compensador` | cumple: |H1|² con mag_squared del motor |
| `test_signals_exam_tanda1.py` | `test_es46_final_2023q2_lectura_espectral_fundamental` | cumple: N, fm y pico de la figura |
| `test_signals_exam_tanda1.py` | `test_es48_final_2024q1_muestreo_convolucion_triangular` | cumple: ap. f por sampling.sample_rect_train (tren de Π cerrado muestreado a Tm=T/4 → N0=16, p5[n]; enunciado del PDF oficial 230088 Final 2024 Q1, cabecera 16/01/2023 errata); reflect, convolución, DFT y absolute_sum del motor |
| `test_signals_exam_tanda1.py` | `test_es49_final_2024q1_sistema_01n_salidas_y_z` | cumple: extremos, |H|², Z(F) por mirrored_sum y salidas con x[n] transcrita |
| `test_signals_exam_tanda1.py` | `test_es52_final_2021_06_identificacion_dos_tonos` | cumple: N, L, fs y picos de la figura |
| `test_signals_exam_tanda1.py` | `test_es53_final_2022_usuarios_dft_y_umbrales` | cumple: tonos en Hz por sample_tones (migrado) |
| `test_signals_exam_tanda1.py` | `test_es54_final_2022_canal_exponencial_db_y_duracion` | cumple: H(0.2 Hz) con response_at_hz: módulo, fase en rad y dB |
| `test_signals_exam_tanda1.py` | `test_es57_final_2020_01_13_dos_tonos_ventana_66` | cumple: máximos por SpectrumResult.find_peaks (migrado) |
| `test_signals_exam_tanda1.py` | `test_es60_problema3_musica_aliasing_picos_dft` | cumple: plegado por el motor; posiciones de pico no dependen de A (A=1 declarada) |
| `test_signals_exam_tanda1.py` | `test_es61_fragmento_sistemas_1_y_2_propiedades` | cumple: sistemas transcritos; clasifica el verificador |
| `test_signals_exam_tanda2.py` | `test_es63_control_2018_tdm_coeficientes_n2_n3` | cumple: a1/a0 por relative_magnitude (migrado) |
| `test_signals_exam_tanda2.py` | `test_es64_control_2018_sinusoide_enventanada_dft` | cumple: x[n]=3cos(2π0.2n) del enunciado |
| `test_signals_exam_tanda2.py` | `test_es65_control_2019_lectura_kg_frecuencias_amplitudes` | cumple: Frecuencias, L, T1 y amplitudes por solve_inverse_spectrum; el nulo k=220 es la lectura de figura citada por la solucion oficial (L=1000/20). |
| `test_signals_exam_tanda2.py` | `test_es66_control_2019_radar_n_minimo_y_muestreo` | cumple: fm, longitudes y Nmin por delay_estimation_plan |
| `test_signals_exam_tanda2.py` | `test_es68_control_2020_12_periodicidad_ventana_triangular` | cumple: frecuencias, L=99, A=5 y 3 y Px=17 por solve_inverse_spectrum (2.o cero en k=680, misma figura que ES-03; desde 2026-12-23) |
| `test_signals_exam_tanda2.py` | `test_es70_control_2021_12_edificio_identificacion` | cumple: solve_inverse_spectrum (picos de la figura, incluida Ac=20 en Nyquist desde 2026-12-23); Ej1.1 por sampling.frequency_code_capacity (f_i=i·0.1 MHz, 2 habitatges por piso, fm=1 MHz; PDF oficial Segon control 21-12-2021) |
| `test_signals_exam_tanda2.py` | `test_es71_parcial_2021_12_usuarios_sincronizados_y_desincronizados` | cumple: tonos en Hz y usuario desincronizado por sample_tones (migrado) |
| `test_signals_exam_tanda2.py` | `test_es74_control_2023g10_pulsos_correlacion_continua` | cumple: pulsos de la figura transcritos |
| `test_signals_exam_tanda2.py` | `test_es76_parcial_2022_senoidal_dft_100_y_10` | cumple: tonos en Hz y alias por sample_tones (migrado) |
| `test_signals_exam_tanda2.py` | `test_es77_parcial_2022_pulso_periodico_autocorrelacion` | cumple: pulso y periodicidad transcritos |
| `test_signals_exam_tanda2.py` | `test_es78_parcial_2023_dft_1000_y_aliasing_8k` | cumple: muestreo a 16 y 8 kHz por sample_tones; el alias lo produce el motor (migrado) |
| `test_signals_exam_tanda3.py` | `test_es89_control2023_recursivo_menos_medio` | cumple: |H|² en F=0, 1/4 y H(1/2) con response_at |
| `test_signals_exam_tanda3.py` | `test_es90_control2023_filtro_modulado_paso_bajas` | cumple: H en F=0, 1/2 y |H(1/4)|² con response_at |
| `test_signals_exam_tanda3.py` | `test_es92_g10_2021_exponencial_h_y_f3db` | cumple: f3dB, f1 y t1 por el motor; f3dB oficial con errata x10 documentada |
| `test_signals_exam_tanda3.py` | `test_es94_g10_2021_modulador_filtrado_aprox6` | cumple: serie de la señal modulada y through_transfer_function |
| `test_signals_exam_tanda3.py` | `test_es96_g20_2021_exponencial_h_y_f3db` | cumple: f3dB, f1 y t1 por el motor (half_power_hz, cutoff_hz, first_time_below) |
| `test_signals_exam_tanda3.py` | `test_es98_g20_2021_modulador_filtrado_casi_nulo` | cumple: |H| en las frecuencias oficiales con response_at_hz |
| `test_signals_exam_tanda3.py` | `test_es104_parcial2024_dtmf_digital_pulsos` | cumple: pulsos p1000, p100 del enunciado |
| `test_signals_exam_tanda3.py` | `test_es105_parcial2024_dtmf_recursivo_maximo10` | cumple: recurrencia del enunciado |
| `test_signals_exam_tanda3.py` | `test_es107_g30_2014_cancelador_digital_y_a_menos2` | cumple: D por ReverberatorIIR.from_delay; h_d y estabilidad por el motor |

## Subpreguntas no soportadas por el motor

Quitadas de la prueba porque el motor no las produce desde el enunciado transcrito (regla 11: se catalogan, no se resuelven en la prueba). Son huecos del motor o de la transcripción, no éxitos.

| Prueba | Subpregunta |
|---|---|
| `test_es04_exam_2021_rf_access_identification` | identificación de los pisos a partir de frecuencia y amplitud (la codificación del enunciado no está transcrita) |
| `test_es110_tudelft_q1_energia_soporte_laplace` | ROC = C |
| `test_es113_tudelft_q4_autocorrelacion_y_H` | ROC bilaterales (Q4b/Q4c) |
| `test_es138_berkeley_sp21_p2_clasificacion` | invariancia temporal del sistema #5 (el verificador de ventana finita no la decide) |
| `test_es161_kit_ws1920_a2_g2_polos_ceros` | salida temporal (la entrada del apartado no está transcrita) |
| `test_es21_exam_primer_parcial_c1_g10_system_properties` | que la variación temporal del sistema 3 tiene periodo 2 |
| `test_es46_final_2023q2_lectura_espectral_fundamental` | Lx=444 y Tw (la oficial además no cuadra: 444/1100=0,404 s, no 0,436) |
| `test_es56_final_2020_01_10_pulsos_ortogonales_discreto` | A=0 y B=16 (sumas por DFT) |
| `test_es70_control_2021_12_edificio_identificacion` | identificación de los pisos a partir de frecuencia y amplitud |
| `test_es71_parcial_2021_12_usuarios_sincronizados_y_desincronizados` | N>10 para distinguir los usuarios (y el umbral γ=AN/4, que es elección de diseño) |
| `test_es77_parcial_2022_pulso_periodico_autocorrelacion` | Pp=0, Ex=∞ y los Ck paramétricos de z(t) |
| `test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4` | Ej1.6: L=250 y las ganancias A=2, B=4, C=3 no se comprueban (falta transcribir el esquema del enunciado) |

## Subpreguntas excluidas (respuesta oficial no única)

La solución oficial da una de infinitas respuestas válidas; no se deduce del enunciado. El motor solo comprueba que la elección oficial cumple el enunciado: no cuentan como resueltas.

| Prueba | Subpregunta |
|---|---|
| `test_es144_utaustin_f23_p4_polocero` | ES-144: radio 0.9 de los polos (elección de diseño declarada; el motor verifica estabilidad y selectividad con 0.9) |
| `test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` | ES-24: portadoras 50/60/70 kHz (la oficial dice «p. ej.»: no única; el motor verifica guardas de 2 kHz) |
| `test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser` | ES-28: Parks-McClellan «≈ 53 a 54 (a medir)»: §22 no da valor oficial |
| `test_es53_final_2022_usuarios_dft_y_umbrales` | umbrales γ1=20 y γ2=10: elección de diseño |

## Qué no está demostrado

- Un veredicto «cumple» valida solo ese ejercicio con ese enunciado y esa respuesta oficial (reglas 1-2); no prueba la corrección general del motor.
- Los veredictos son revisión a mano de una persona/agente: criterio, no prueba formal. Criterios aplicados y discutibles: evaluar en k (o en t, s) una respuesta oficial cerrada se trata como transcripción; tomar T0=1 o w0=1 como unidad de tiempo solo se admite cuando la respuesta pedida no depende de esa escala (si depende, la prueba es «excluido»); escribir el sistema del enunciado como función (lambda) es transcripción.
- Los verificadores de propiedades (discreto y continuo) son empíricos: un «no» es un contraejemplo; un «sí» es evidencia en los ensayos, no una demostración.
- Las fuentes de los ejercicios de aceptación (ES-01..ES-24) se transcribieron en sesiones anteriores; sus PDF no están en el repositorio y no se han vuelto a cotejar en esta pasada. Lo mismo vale para ES-25..ES-40: las respuestas oficiales se toman de la tabla de §22 de SIGNALS_LAB.md (material de prácticas del usuario, fuera del repositorio).
- Hasta el 2026-12-20 ES-25..ES-40 estaban en test_signals_calculators_dtmf_welch.py, fuera de esta auditoría: los totales anteriores (149 «cumple», 16 excluidas) no los incluían. Al moverlas a test_signals_exam_practice_cases.py y reescribirlas, ES-25/27/28/29/30/31/32/39 pasan a «cumple» (con motor nuevo: dtft_extrema, continuous_window_spectrum, closest_key_tone_pair, max_pole_modulus, y la corrección de la longitud mínima de fir_window_template, que devolvía 133 en lugar de 121 para ES-28) y ES-26/34/36/38 más una regresión de simetría quedan excluidas; ES-33, ES-37 y ES-40 no tienen prueba (fuente inaccesible o valores «a confirmar»; ver SIGNALS_ES_CASE_CATALOGUE.md).
- Fuentes buscadas para las subpreguntas no soportadas (lotes de PDF UPC aportados por el usuario el 2026-12-19): con ellos se cerraron ES-48 ap. f (Final 16-1-2024), ES-03 (2on control grup 40, 25-05-2021), ES-10 ej. 2 (1er control 24-03-2023), ES-70 Ej1.1 (Segon control 21-12-2021), ES-82 B/C (Segon Parcial 18-12-2024) y ES-20 (Solucions P3 SST, parcial 30/10/2024). No aparecieron (ni en el último lote) las soluciones oficiales de las pruebas excluidas ES-11/100/101 (1er control G10 26-10-2022: el PDF G10 con solución es de 28-10-2021), ES-14 ni ES-80 (el parcial 20-12-2023 solo resuelve los ejercicios 1 y 3).
- Decisión del usuario (2026-12-19): lo que sigue sin demostrar queda cerrado como límite documentado, no como resuelto: las pruebas excluidas (16 entonces; 21 desde el 2026-12-20, al entrar ES-25..ES-40 en la auditoría; sin solución oficial utilizable), la validación solo local (CI bloqueada por la facturación de GitHub), SymPy fuera de las dependencias declaradas. Los fallos previos de otros laboratorios vistos en esta pasada (CI-16 distribución/glosario/rendimiento/escalado, snapshots de física, pictogramas de learn/physics) se dejan fuera del alcance por decisión del usuario.
- Lecturas de figura (revisadas el 2026-12-19): ninguna descansa solo en la vista del agente. ES-13 (t1 = 150 s) está rotulado en la figura del enunciado; ES-65 (20 muestras hasta el primer nulo), ES-75 (|X[0]| = 268.65), ES-82 («cinquè valor zero» en k = 0) y ES-03 (680 − 600 = 2N/L1, segundo cero) los cita el texto de la solución oficial. Para ES-03 y ES-82 un digitalizador de píxeles sobre la figura del PDF (script fuera del repositorio; los PDF no se versionan) lo confirma: ES-03, primer cero tras k=600 en k≈642-646 y lóbulo en k≈660 antes de k=680; ES-82, mínimos en k≈400, 300, 200, 100 y 0 a la izquierda del pico k=500. Es una comprobación de lectura, no de la solución.
- El heurístico es sintáctico: no ve cuentas dentro de auxiliares de módulo ni distingue transcripción de deducción; por eso toda prueba lleva veredicto a mano.
- «no soportado», las subpreguntas no soportadas y los estados heredados que queden siguen sin resolver por el motor: son huecos, no éxitos. «excluido» queda fuera de la regla 11 con su motivo; esas pruebas son pruebas de regresión, no validación oficial.
- Las erratas oficiales asertadas con el valor correcto (ES-41, ES-81, ES-92, ES-114, ES-157...) dependen del análisis de la errata hecho en la prueba; están documentadas, no confirmadas por los autores de la solución.
- Las pruebas resueltas por el motor simbólico (módulos `symbolic_*`, decisión D3b) dependen de la corrección de SymPy (sumas, integrales, simplificación). Cada igualdad exige que SymPy la pruebe y además se confirma evaluando la diferencia con mpmath en puntos que respetan las hipótesis de los símbolos (``numerically_zero``); eso detecta un falso cero del simplificador en esos puntos, pero no un error de SymPy al *construir* la expresión que también cumpla la oficial por casualidad, ni prueba la igualdad fuera de los puntos evaluados. Las pruebas de propiedades contrastan esos módulos con oráculos numéricos en instancias, lo que es evidencia, no demostración. Sin SymPy instalado esas pruebas fallan (no se omiten).
- Resultados locales: la CI no se ha ejecutado (bloqueo de facturación de GitHub).
