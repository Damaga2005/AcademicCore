# SignalsLab: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)

Generado por `python tools/signals_regla11_audit.py --write`. Heurística sintáctica: ver el docstring de la herramienta para qué señala y sus límites. Una señal es una pista para revisar a mano, no una condena; la ausencia de señales no prueba el cumplimiento.

Totales: 165 pruebas en los ficheros de examen; 69 con señales graves; 69 de ellas revisadas a mano.

Veredictos a mano (señaladas + vistas al leer): cumple: 126, no soportado: 13, excluido: 25, discrepancia: 1, parcial: 0, derivado: 0, sin motor: 0.

Conteo de la regla 11: en ámbito 140 pruebas (excluidas con motivo: 25); resueltas por el motor y coincidentes con la oficial («cumple»): 126; discrepantes: 1; no soportadas (prueba entera): 13; subpreguntas no soportadas quitadas de pruebas «cumple»: 20; estados heredados sin cerrar («parcial», «derivado», «sin motor»): 0. Solo «cumple» cuenta como resuelto por el motor.

Pruebas sin señales y sin revisión a mano: 0 (no auditadas a mano: su cumplimiento NO está verificado).

| Fichero | Pruebas | Con señales graves | Revisadas | Señales por fórmula (informativas) |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | 24 | 6 | 6 | 5 |
| `test_signals_exam_global.py` | 27 | 14 | 14 | 17 |
| `test_signals_exam_global2.py` | 36 | 17 | 17 | 21 |
| `test_signals_exam_group_delay_detection.py` | 9 | 1 | 1 | 0 |
| `test_signals_exam_tanda1.py` | 22 | 9 | 9 | 13 |
| `test_signals_exam_tanda2.py` | 24 | 9 | 9 | 12 |
| `test_signals_exam_tanda3.py` | 23 | 13 | 13 | 17 |

## Pruebas con señales graves

| Fichero | Prueba | Tipo | Líneas | Revisión |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es02_exam_2019_radar_propagation_delay_dft` | dato calculado | 122 | no soportado: el motor no produce lo pedido desde el enunciado: la señal recibida se sintetiza con el retardo y la atenuación de la respuesta |
| `test_signals_exam_acceptance.py` | `test_es09_exam_2024_accumulator_regimes_and_dtmf` | búsqueda | 366 | cumple: tonos en Hz por sample_tones y bins por bin_of_hz (migrado) |
| `test_signals_exam_acceptance.py` | `test_es10_exam_2023_integrator_nulls_and_iir_modulation` | dato calculado | 409 | cumple: H(f) del integrador por fourier_transform_at_hz |
| `test_signals_exam_acceptance.py` | `test_es14_exam_2022_cascade_delay_exponential_convolution` | búsqueda | 526 | excluido: solución oficial no localizada: la forma cerrada no se puede atribuir a la fuente |
| `test_signals_exam_acceptance.py` | `test_es18_exam_2023_12_20_radar_pulse_compression` | dato calculado | 633 | no soportado: el motor no produce lo pedido desde el enunciado: recibida sintetizada con D y alfa de la respuesta |
| `test_signals_exam_acceptance.py` | `test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` | sin motor | 675 | cumple: par de tonos de la tecla 6 por DTMF_KEYPAD |
| `test_signals_exam_global.py` | `test_es111_tudelft_q3_dsf_exp_y_parseval` | búsqueda, dato calculado | 87, 89, 90, 91, 93, 94 | cumple: c_k y Px por FourierSeriesAnalyzer (total_power_parseval) |
| `test_signals_exam_global.py` | `test_es114_tudelft_q6_polos_realizacion` | dato calculado | 142 | cumple: esperado = raíces cerradas (errata oficial documentada); conclusión «inestable» oficial |
| `test_signals_exam_global.py` | `test_es116_mit_f11_q2_rango_K_estable` | dato calculado | 170 | no soportado: H(z) tomada de la solución (el diagrama de bloques no se transcribe al motor); rango de K por muestreo |
| `test_signals_exam_global.py` | `test_es118_mit_f11_q6_filtro_delta_menos_delta3` | dato calculado | 196 | cumple: |H| oficial 2|sin(3Ω/2)| en puntos; lectura con response_at_omega |
| `test_signals_exam_global.py` | `test_es121_mit_s10_q4_feedback_G` | cuenta sobre la salida | 232 | no soportado: el motor no produce lo pedido desde el enunciado: G es la respuesta oficial; la identidad de Black la calcula el test |
| `test_signals_exam_global.py` | `test_es122_mit_s10_q5_fourier_inversa` | dato calculado | 242 | no soportado: el motor no produce lo pedido desde el enunciado: la entrada es la x[n] de la respuesta; se comprueba el módulo del enunciado |
| `test_signals_exam_global.py` | `test_es124_stanford2006_q1_operador_promedio` | dato calculado | 277 | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia f=cos, h=0.25 y núcleo elegidos por el test |
| `test_signals_exam_global.py` | `test_es125_stanford2006_q2_energia_muestreo` | dato calculado | 291 | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia g=sinc elegida; muestras sinc(n) calculadas en el test |
| `test_signals_exam_global.py` | `test_es126_eth_p1_tono_por_recursivo` | búsqueda, dato calculado | 307, 309, 313 | cumple: a=-√3/3 es dato; el bucle solo compara muestras con la salida oficial |
| `test_signals_exam_global.py` | `test_es127_eth_p2_muestreo_periodo_dft` | dato calculado | 327, 328 | cumple: Ts por nyquist_max_period_s, N0 por fundamental_period_samples, x[n] por dfs_synthesis |
| `test_signals_exam_global.py` | `test_es128_eth_p5_fir_psd` | cuenta sobre la salida, dato calculado | 342, 343, 344 | no soportado: el motor no produce lo pedido desde el enunciado: b0=2, b1=1 son la respuesta; se comprueba que cumple el enunciado |
| `test_signals_exam_global.py` | `test_es132_gate_q16_polos_estable_causal` | dato calculado | 405 | cumple: coeficientes 5/6, 1/6, 1/3 transcritos del enunciado |
| `test_signals_exam_global.py` | `test_es134_gate_q46_ancho_99pct_energia` | dato calculado | 440 | cumple: B por energy_bandwidth_hz dentro del intervalo oficial (migrado) |
| `test_signals_exam_global.py` | `test_es135_gate_q58_ortogonalidad` | cuenta sobre la salida, dato calculado | 453, 459 | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia n=1 elegida (oficial simbólico en n); producto interno por polarización en el test |
| `test_signals_exam_global2.py` | `test_es138_berkeley_sp21_p2_clasificacion` | dato calculado | 91 | cumple: delta transcrita; el verificador del motor clasifica |
| `test_signals_exam_global2.py` | `test_es139_berkeley_sp21_p43_dsf_diente_sierra` | dato calculado | 101 | cumple: t mod 2 transcribe la periodicidad del enunciado |
| `test_signals_exam_global2.py` | `test_es140_berkeley_sp21_p46_pesos_armonicos` | dato calculado | 120, 123 | cumple: through_impulse_train + ft_impulse_weight |
| `test_signals_exam_global2.py` | `test_es141_berkeley_sp21_p42_eco_magnitud` | dato calculado | 134 | cumple: eco continuo por delta_train_response |
| `test_signals_exam_global2.py` | `test_es143_utaustin_f24_p2_convoluciones` | dato calculado | 164 | cumple: h=[1,1,1,1] transcrita |
| `test_signals_exam_global2.py` | `test_es144_utaustin_f23_p4_polocero` | dato calculado | 196, 201, 202, 203 | no soportado: el motor no produce lo pedido desde el enunciado: el denominador se construye con los polos de la respuesta |
| `test_signals_exam_global2.py` | `test_es146_utaustin_f24_p6_cubo_espectral` | dato calculado | 232 | cumple: power_law + analyze_signal (amplitudes independientes de w0) |
| `test_signals_exam_global2.py` | `test_es149_ntnu08_p2_respuesta_impulsional` | búsqueda, dato calculado | 275, 277 | cumple: coeficientes 5/6, 1/6 transcritos; bucle solo compara |
| `test_signals_exam_global2.py` | `test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion` | dato calculado | 286 | cumple: a por levinson_durbin sobre r del motor (migrado) |
| `test_signals_exam_global2.py` | `test_es154_purdue_f19_p4def_areas` | cuenta sobre la salida | 359, 363 | excluido: sin solución oficial utilizable: esperado por oráculo (oficial ilegible, clase ES-153); área DFT[0]·dt en el test |
| `test_signals_exam_global2.py` | `test_es155_purdue_f19_p4gh_sinc_energia` | dato calculado | 376 | excluido: sin solución oficial utilizable: esperado por oráculo (oficial ilegible); se mide x, no y |
| `test_signals_exam_global2.py` | `test_es156_purdue_f19_p2a_dirichlet_muestreo` | dato calculado | 390, 392, 393 | excluido: sin solución oficial utilizable: esperado por oráculo DTFT (oficial ilegible, clase ES-153) |
| `test_signals_exam_global2.py` | `test_es159_kit_ws1920_a1g_y2_0` | dato calculado | 437 | cumple: Y2(0) por Signal.integral (migrado) |
| `test_signals_exam_global2.py` | `test_es161_kit_ws1920_a2_g2_polos_ceros` | dato calculado | 465 | cumple: ceros cerrados oficiales |
| `test_signals_exam_global2.py` | `test_es164_meiji2024_q1f_coeficientes` | dato calculado | 517, 519 | cumple: f en [-π,π) transcrita; t_start del analizador (migrado) |
| `test_signals_exam_global2.py` | `test_es165_meiji2024_q1g_coeficientes_gibbs` | dato calculado | 536, 538, 543 | cumple: c_k por el analizador; salto por periodic_extension_jump |
| `test_signals_exam_global2.py` | `test_es168_liu2025_p5_sensibilidad` | cuenta sobre la salida | 595 | excluido: solución oficial simbólica en K; la instancia K=2 la elige la prueba |
| `test_signals_exam_group_delay_detection.py` | `test_es173_mit6341_ps2_2b_retardo_constante_entero_sin_ser_retardo_puro` | cuenta sobre la salida | 55 | cumple: max−min comprueba la constancia oficial |
| `test_signals_exam_tanda1.py` | `test_es41_final_2025_reverberator_errata_en_apartado_7` | dato calculado | 85 | cumple: 15+2/1.8 es el valor oficial corregido (errata documentada) |
| `test_signals_exam_tanda1.py` | `test_es42_final_2025_rectificador_puerta_y_potencias` | dato calculado | 108 | cumple: half_wave_rectify, average_power, fundamental_period; puerta centrada con su Ty |
| `test_signals_exam_tanda1.py` | `test_es45_final_2023q2_pulso_rectangular_h_y_salida` | dato calculado | 179, 186 | cumple: H(f) por fourier_transform_at_hz; salida por through_impulse_response; Ey por el motor |
| `test_signals_exam_tanda1.py` | `test_es47_final_2024q1_coeficientes_fourier_periodicas` | dato calculado | 222 | cumple: 0.2251·e^{-jπ/4} es el valor oficial |
| `test_signals_exam_tanda1.py` | `test_es50_final_2021_06_exponencial_menos40db_y_muestreo` | dato calculado | 290 | cumple: h(t) transcrita (from_exponential_impulse); G_dB(0) y fa=-60 dB por el motor; dt=1/fs con la fs oficial elegida |
| `test_signals_exam_tanda1.py` | `test_es51_final_2021_06_tren_alternado_coeficientes` | dato calculado | 308 | cumple: a_k por el analizador; b_k por through_impulse_response (errata ×2 documentada) |
| `test_signals_exam_tanda1.py` | `test_es56_final_2020_01_10_pulsos_ortogonales_discreto` | búsqueda | 413 | cumple: reflect + periodize + DFT; R(0) por value_at |
| `test_signals_exam_tanda1.py` | `test_es58_final_2023q1_pulso_bifasico_autocorrelacion` | cuenta sobre la salida | 446, 451 | excluido: solución oficial ilegible: los esperados salen de la definición |
| `test_signals_exam_tanda1.py` | `test_es59_final_2023q1_dft_p5_delta_desconocidas` | dato calculado | 476, 477, 479, 480, 481, 483 | cumple: valores oficiales con √2 |
| `test_signals_exam_tanda2.py` | `test_es67_control_2020_12_retardo_instancia_parametrica` | dato calculado | 124, 125 | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia Lx=7 elegida; recibida sintetizada y dividida por 3 |
| `test_signals_exam_tanda2.py` | `test_es69_control_2021_05_reverberacion_sala` | dato calculado | 168 | cumple: p6 transcrita del enunciado |
| `test_signals_exam_tanda2.py` | `test_es72_parcial_2021_12_tren_triangular_dsf_potencia` | dato calculado | 235, 236, 237 | cumple: t mod 4 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es73_control_2021_12_muestreo_triangular_pulsos` | dato calculado | 258, 259, 260 | cumple: |a_k|² por harmonic_powers del motor (migrado) |
| `test_signals_exam_tanda2.py` | `test_es75_control_2023g10_tren_triangular_y_lectura` | dato calculado | 321, 323, 324, 327 | cumple: a_k por el analizador contra la fórmula oficial; fx por el lector |
| `test_signals_exam_tanda2.py` | `test_es80_parcial_2023_onda_cuadrada_dk` | dato calculado | 433, 441 | excluido: sin solución oficial utilizable: solución manuscrita del alumno, no oficial; y(t) aplicada por el test |
| `test_signals_exam_tanda2.py` | `test_es83_segundo_parcial_2024_cuadrada_pm2` | dato calculado | 506 | cumple: t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4` | dato calculado | 564 | cumple: t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es86_control_2018_tdm_recuperacion_muestreo` | dato calculado | 584, 585, 586, 587 | excluido: solución oficial simbólica en B y N; la instancia B=4 kHz, N=4 la elige la prueba |
| `test_signals_exam_tanda3.py` | `test_es100_g10_2022_media_movil_5_derivado` | dato calculado | 353, 355, 356, 357 | excluido: sin solución oficial utilizable: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es101_g10_2022_inversion_banda_digital_derivado` | sin motor | 360 | excluido: sin solución oficial utilizable: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es102_parcial2024_suma_11_terminos` | dato calculado | 386, 390 | cumple: H(0) y ceros k/11 con response_at; salidas oficiales |
| `test_signals_exam_tanda3.py` | `test_es103_parcial2024_signo_y_filtro_rect_modulado` | cuenta sobre la salida, dato calculado | 412, 413 | cumple: signum + generadores + through_impulse_response |
| `test_signals_exam_tanda3.py` | `test_es108_qt2025_eco_rectangular_y_H` | dato calculado | 505, 507, 509, 510 | cumple: H1 por delta_train_response con To=1 ms |
| `test_signals_exam_tanda3.py` | `test_es109_qt2025_cuadrada_dsf_y_fundamental` | dato calculado | 521 | cumple: Py por FourierSeriesReport.power_in_band(1, 1) (migrado) |
| `test_signals_exam_tanda3.py` | `test_es87_parcial2022_cascada_h1_delta5_h1` | búsqueda, dato calculado | 68, 70 | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia alpha=0.5 elegida (oficial simbólico) |
| `test_signals_exam_tanda3.py` | `test_es88_control2023_media_movil_tonos_y_trapecio` | dato calculado | 102, 106 | cumple: h por rect_pulse_t, H por fourier_transform_at_hz, y por through_impulse_response |
| `test_signals_exam_tanda3.py` | `test_es91_control2023_tren_triangular_dsf_y_constante` | búsqueda, cuenta sobre la salida, dato calculado | 154, 156, 157, 158, 165, 166, 169 | cumple: C_k con el T real; H y y(t)=4 por fourier_transform_at_hz y through_impulse_response |
| `test_signals_exam_tanda3.py` | `test_es93_g10_2021_exp_por_rectangulo` | dato calculado | 208, 209 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es95_g10_2021_ecualizador_dos_bandas` | búsqueda, dato calculado | 250, 253, 256, 258 | cumple: y por TransferFunctionZ.parallel (migrado) |
| `test_signals_exam_tanda3.py` | `test_es97_g20_2021_exp_por_rectangulo` | dato calculado | 296, 297 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es99_g20_2021_ecualizador_bandas_intercambiadas` | búsqueda, dato calculado | 330, 333, 336, 338 | cumple: y por TransferFunctionZ.parallel (migrado) |

## Revisadas a mano sin señales del heurístico

| Fichero | Prueba | Revisión |
|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es01_exam_2018_tdm_and_windowed_sinusoid` | cumple: a1/a0 por relative_magnitude del analizador; DFT por el motor (migrado) |
| `test_signals_exam_acceptance.py` | `test_es03_exam_2020_2021_triangular_window_reading` | cumple: f1, f2, f0 por solve_inverse_spectrum sin L_hint |
| `test_signals_exam_acceptance.py` | `test_es04_exam_2021_rf_access_identification` | cumple: N, L, fm y picos transcritos de la figura |
| `test_signals_exam_acceptance.py` | `test_es05_exam_2023_aliasing_and_frequency_folding` | cumple: tonos y fm del enunciado |
| `test_signals_exam_acceptance.py` | `test_es06_exam_2023_orthogonal_signals_and_matched_filter` | cumple: pulsos transcritos |
| `test_signals_exam_acceptance.py` | `test_es07_exam_2025_reverberator_and_fdm_limits` | cumple: polos y cancelador por el motor |
| `test_signals_exam_acceptance.py` | `test_es08_filter_order_estimates_slides` | cumple: plantilla en Hz por FilterTemplate.from_hz; órdenes por igualdad exacta (60/61, 9, 5, 4) |
| `test_signals_exam_acceptance.py` | `test_es11_exam_2022_spectral_inversion_and_matched_filter` | no soportado: el motor no produce lo pedido desde el enunciado: muestras recibidas inventadas por el test; inversión (-1)^n hecha en el test |
| `test_signals_exam_acceptance.py` | `test_es12_exam_2025_half_wave_rectifier_properties_and_power` | cumple: half_wave_rectify + verificador + serie de Fourier (DC, fundamental, potencia) |
| `test_signals_exam_acceptance.py` | `test_es13_exam_2022_exponential_channel_effective_duration_and_delay` | cumple: dB, fc por TransferFunctionS; t99 por time_to_energy_fraction; t1% por first_time_below |
| `test_signals_exam_acceptance.py` | `test_es15_exam_2021_10_28_continuous_exponential_filtering` | cumple: reescrito: H(0), cutoff_hz(60), half_power_hz, first_time_below e y=x*h del motor |
| `test_signals_exam_acceptance.py` | `test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` | cumple: a, M del enunciado; |p| oficial |
| `test_signals_exam_acceptance.py` | `test_es17_exam_2023_01_19_final_sinc_zeros_and_reverberator` | cumple: ceros por fourier_transform_at_hz; polos del reverberador |
| `test_signals_exam_acceptance.py` | `test_es19_exam_2020_01_10_final_musical_tremolo_am` | cumple: armónicos por analyze_signal(square_wave_t); H(10), H(20) por fourier_transform_at_hz |
| `test_signals_exam_acceptance.py` | `test_es21_exam_primer_parcial_c1_g10_system_properties` | cumple: verificadores continuo (x², x(2t)) y discreto ((−1)^n) del motor |
| `test_signals_exam_acceptance.py` | `test_es22_exam_segon_parcial_chebyshev_and_cauer_order_estimation` | cumple: plantilla transcrita |
| `test_signals_exam_acceptance.py` | `test_es23_exam_segon_parcial_2024_radar_doppler_velocity` | cumple: doppler_shift_hz y radial_velocity_from_doppler |
| `test_signals_exam_acceptance.py` | `test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` | cumple: separación por fdm_min_carrier_spacing_hz |
| `test_signals_exam_global.py` | `test_es110_tudelft_q1_energia_soporte_laplace` | cumple: energía y soporte de x*x por Signal.energy/support (migrado) |
| `test_signals_exam_global.py` | `test_es112_tudelft_q2_polos_laplace_inversas` | cumple: antitransformadas por inverse_laplace_at (fracciones simples) |
| `test_signals_exam_global.py` | `test_es113_tudelft_q4_autocorrelacion_y_H` | cumple: r[n] y H(0), H(π) por el motor (Q4b/c fuera, parciales) |
| `test_signals_exam_global.py` | `test_es115_mit_f11_q1_z_transform` | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia a=0.5 elegida por el test (enunciado simbólico) |
| `test_signals_exam_global.py` | `test_es117_mit_f11_q4a_sistema_G` | no soportado: el motor no produce lo pedido desde el enunciado: G(s) es la respuesta identificada del Bode |
| `test_signals_exam_global.py` | `test_es119_mit_s10_q1_z_escalonada` | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia alpha=0.5 elegida por el test |
| `test_signals_exam_global.py` | `test_es120_mit_s10_q2_diseno_ct` | no soportado: el motor no produce lo pedido desde el enunciado: la entrada es la H(s) de la respuesta oficial |
| `test_signals_exam_global.py` | `test_es123_mit_f09_q1_estabilidad_feedback` | cumple: H por feedback(K) y rango por stable_gain_intervals |
| `test_signals_exam_global.py` | `test_es129_eth_p6_clasificacion_sistemas` | cumple: sistemas discretos del enunciado; clasifica el verificador |
| `test_signals_exam_global.py` | `test_es130_gate_q13_convolucion_laplace` | cumple: convolve + laplace_transform_at contra la clave en s |
| `test_signals_exam_global.py` | `test_es131_gate_q15_muestreo_aliasing_identico` | cumple: muestras por sample_tones con fm del enunciado (migrado) |
| `test_signals_exam_global.py` | `test_es133_gate_q37_q43_antisimetria_energia` | cumple: Q43 por affine_time + energy_ratio |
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
| `test_signals_exam_global2.py` | `test_es160_kit_ws1920_a2_g1_polos` | no soportado: G1 tomada de la solución: las matrices del espacio de estados no están transcritas |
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
| `test_signals_exam_tanda1.py` | `test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas` | discrepancia: Ej3.4: la oficial da fm≥6B=120 kHz (criterio sobre portadoras); el comprobador de bandas completas del motor ve solape a 120 kHz. Ej3.9 coincide (L oficial 55 dentro del intervalo [55,57] de cuantización de bin) |
| `test_signals_exam_tanda1.py` | `test_es44_final_2023q2_eco_fir_y_compensador` | cumple: |H1|² con mag_squared del motor |
| `test_signals_exam_tanda1.py` | `test_es46_final_2023q2_lectura_espectral_fundamental` | cumple: N, fm y pico de la figura |
| `test_signals_exam_tanda1.py` | `test_es48_final_2024q1_muestreo_convolucion_triangular` | cumple: reflect, convolución, DFT y absolute_sum del motor |
| `test_signals_exam_tanda1.py` | `test_es49_final_2024q1_sistema_01n_salidas_y_z` | cumple: extremos, |H|² y salidas por el motor con x[n] transcrita |
| `test_signals_exam_tanda1.py` | `test_es52_final_2021_06_identificacion_dos_tonos` | cumple: N, L, fs y picos de la figura |
| `test_signals_exam_tanda1.py` | `test_es53_final_2022_usuarios_dft_y_umbrales` | cumple: tonos en Hz por sample_tones (migrado) |
| `test_signals_exam_tanda1.py` | `test_es54_final_2022_canal_exponencial_db_y_duracion` | cumple: H(0.2 Hz) con response_at_hz: módulo, fase en rad y dB |
| `test_signals_exam_tanda1.py` | `test_es55_final_2020_01_10_tremolo_dft_pico` | no soportado: la entrada usa la z(t) filtrada de apartados oficiales previos (0.0203), no el enunciado; argmax en la prueba |
| `test_signals_exam_tanda1.py` | `test_es57_final_2020_01_13_dos_tonos_ventana_66` | cumple: máximos por SpectrumResult.find_peaks (migrado) |
| `test_signals_exam_tanda1.py` | `test_es60_problema3_musica_aliasing_picos_dft` | cumple: plegado por el motor; posiciones de pico no dependen de A (A=1 declarada) |
| `test_signals_exam_tanda1.py` | `test_es61_fragmento_sistemas_1_y_2_propiedades` | cumple: sistemas transcritos; clasifica el verificador |
| `test_signals_exam_tanda1.py` | `test_es62_final_2023q1_muestreo_banda_5b` | no soportado: f_max=5B es la respuesta oficial usada como entrada; el ancho de banda de z(t) no lo calcula el motor |
| `test_signals_exam_tanda2.py` | `test_es63_control_2018_tdm_coeficientes_n2_n3` | cumple: a1/a0 por relative_magnitude (migrado) |
| `test_signals_exam_tanda2.py` | `test_es64_control_2018_sinusoide_enventanada_dft` | cumple: x[n]=3cos(2π0.2n) del enunciado |
| `test_signals_exam_tanda2.py` | `test_es65_control_2019_lectura_kg_frecuencias_amplitudes` | cumple: f1, f2 por solve_inverse_spectrum sin L_hint |
| `test_signals_exam_tanda2.py` | `test_es66_control_2019_radar_n_minimo_y_muestreo` | cumple: fm, longitudes y Nmin por delay_estimation_plan |
| `test_signals_exam_tanda2.py` | `test_es68_control_2020_12_periodicidad_ventana_triangular` | cumple: frecuencias por el motor; amplitud discrepante registrada, no asertada |
| `test_signals_exam_tanda2.py` | `test_es70_control_2021_12_edificio_identificacion` | cumple: frecuencias y amplitudes por solve_inverse_spectrum (L del enunciado) |
| `test_signals_exam_tanda2.py` | `test_es71_parcial_2021_12_usuarios_sincronizados_y_desincronizados` | cumple: tonos en Hz y usuario desincronizado por sample_tones (migrado) |
| `test_signals_exam_tanda2.py` | `test_es74_control_2023g10_pulsos_correlacion_continua` | cumple: pulsos de la figura transcritos |
| `test_signals_exam_tanda2.py` | `test_es76_parcial_2022_senoidal_dft_100_y_10` | cumple: tonos en Hz y alias por sample_tones (migrado) |
| `test_signals_exam_tanda2.py` | `test_es77_parcial_2022_pulso_periodico_autocorrelacion` | cumple: pulso y periodicidad transcritos |
| `test_signals_exam_tanda2.py` | `test_es78_parcial_2023_dft_1000_y_aliasing_8k` | cumple: muestreo a 16 y 8 kHz por sample_tones; el alias lo produce el motor (migrado) |
| `test_signals_exam_tanda2.py` | `test_es79_parcial_2023_correlaciones_pulsos_rect` | excluido: solución oficial simbólica; la instancia numérica la elige la prueba: instancia A=B=1, T=2 elegida (oficial simbólico) |
| `test_signals_exam_tanda2.py` | `test_es81_segundo_parcial_2024_fir_eco20` | cumple: errata oficial (10F por 20F) documentada y asertada; ceros oficiales 0.9659 confirman L=20 |
| `test_signals_exam_tanda2.py` | `test_es82_segundo_parcial_2024_fdm_lectura_figura` | cumple: frecuencias por solve_inverse_spectrum sin L_hint |
| `test_signals_exam_tanda2.py` | `test_es84_segundo_parcial_2025_fir_eco10` | cumple: H(z) y p5[n+2] transcritos |
| `test_signals_exam_tanda3.py` | `test_es89_control2023_recursivo_menos_medio` | cumple: |H|² en F=0, 1/4 y H(1/2) con response_at |
| `test_signals_exam_tanda3.py` | `test_es90_control2023_filtro_modulado_paso_bajas` | cumple: H en F=0, 1/2 y |H(1/4)|² con response_at |
| `test_signals_exam_tanda3.py` | `test_es92_g10_2021_exponencial_h_y_f3db` | cumple: f3dB, f1 y t1 por el motor; f3dB oficial con errata x10 documentada |
| `test_signals_exam_tanda3.py` | `test_es94_g10_2021_modulador_filtrado_aprox6` | cumple: serie de la señal modulada y through_transfer_function |
| `test_signals_exam_tanda3.py` | `test_es96_g20_2021_exponencial_h_y_f3db` | cumple: f3dB, f1 y t1 por el motor (half_power_hz, cutoff_hz, first_time_below) |
| `test_signals_exam_tanda3.py` | `test_es98_g20_2021_modulador_filtrado_casi_nulo` | cumple: |H| en las frecuencias oficiales con response_at_hz |
| `test_signals_exam_tanda3.py` | `test_es104_parcial2024_dtmf_digital_pulsos` | cumple: pulsos p1000, p100 del enunciado |
| `test_signals_exam_tanda3.py` | `test_es105_parcial2024_dtmf_recursivo_maximo10` | cumple: recurrencia del enunciado |
| `test_signals_exam_tanda3.py` | `test_es106_g30_2014_eco_triangular_energias` | excluido: solución oficial simbólica en To (Ex=4To/3, Ey=5To/3); To=1 lo elige la prueba |
| `test_signals_exam_tanda3.py` | `test_es107_g30_2014_cancelador_digital_y_a_menos2` | cumple: D por ReverberatorIIR.from_delay; h_d y estabilidad por el motor |

## Subpreguntas no soportadas por el motor

Quitadas de la prueba porque el motor no las produce desde el enunciado transcrito (regla 11: se catalogan, no se resuelven en la prueba). Son huecos del motor o de la transcripción, no éxitos.

| Prueba | Subpregunta |
|---|---|
| `test_es03_exam_2020_2021_triangular_window_reading` | ES-03: amplitudes A1=5, A2=3 y Px=17 W (el motor lee M=25 del cero en k=680; la oficial usa M=50) |
| `test_es07_exam_2025_reverberator_and_fdm_limits` | ES-07: fm ≥ 120 kHz para 3 canales FDM de 15 kHz (portadoras no transcritas; el motor da 2·borde superior) |
| `test_es108_qt2025_eco_rectangular_y_H` | ES-108: Ex=4To, Ey=5To (simbólicas en To) |
| `test_es10_exam_2023_integrator_nulls_and_iir_modulation` | ES-10 ej. 2: paso a paso-altos por (−1)^n (el filtro del enunciado no está transcrito) |
| `test_es111_tudelft_q3_dsf_exp_y_parseval` | ES-111: identidad Σ1/(1+k²) = π·coth(π) (consecuencia matemática, no la produce el motor) |
| `test_es123_mit_f09_q1_estabilidad_feedback` | ES-123 Q1a: respuesta y1=(1−2t)e^{−t}u(t) (entrada no transcrita) |
| `test_es133_gate_q37_q43_antisimetria_energia` | ES-133 Q37: a_{2m}=0 para toda x antisimétrica (propiedad simbólica; una instancia no la valida) |
| `test_es13_exam_2022_exponential_channel_effective_duration_and_delay` | ES-13: retardo T=250 s (la señal recibida no está transcrita) |
| `test_es19_exam_2020_01_10_final_musical_tremolo_am` | ES-19: linealidad/variancia del trémolo y bandas laterales 390/410 Hz (α, β no transcritos) |
| `test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` | ES-20: filtro separador y potencia media (amplitudes no localizadas en la fuente) |
| `test_es21_exam_primer_parcial_c1_g10_system_properties` | ES-21: clasificación con/sin memoria (el motor no la comprueba) |
| `test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` | ES-24: portadoras concretas 50/60/70 kHz (elección de la solución) |
| `test_es45_final_2023q2_pulso_rectangular_h_y_salida` | ES-45: Py=0 (potencia de una señal de energía) |
| `test_es48_final_2024q1_muestreo_convolucion_triangular` | ES-48 ap. f: y(t) muestreada a Tm=T/4 → p5[n] (lo hacía la prueba) |
| `test_es49_final_2024q1_sistema_01n_salidas_y_z` | ES-49: Z(F)=Im{H(F)+H(1−F)}=0 (la prueba sumaba H(F)+H(1−F)) |
| `test_es65_control_2019_lectura_kg_frecuencias_amplitudes` | ES-65: L=50 y amplitudes A1=4, A2=2 (sin nulos transcritos el lector no fija L) |
| `test_es70_control_2021_12_edificio_identificacion` | ES-70 Ej1.1: fxmax≤500 kHz → P=5 pisos → 12 habitatges |
| `test_es75_control_2023g10_tren_triangular_y_lectura` | ES-75: Lx=201, Tw=166.7 ms y T=5.5 ms |
| `test_es82_segundo_parcial_2024_fdm_lectura_figura` | ES-82: L=100 (5.º cero) y amplitudes A=6, B=4, C=2 |
| `test_es88_control2023_media_movil_tonos_y_trapecio` | ES-88: Py=0 (potencia de una señal de energía) |

## Qué no está demostrado

- Un veredicto «cumple» valida solo ese ejercicio con ese enunciado y esa respuesta oficial (reglas 1-2); no prueba la corrección general del motor.
- Los veredictos son revisión a mano de una persona/agente: criterio, no prueba formal. Criterios aplicados y discutibles: evaluar en k (o en t, s) una respuesta oficial cerrada se trata como transcripción; tomar T0=1 o w0=1 como unidad de tiempo solo se admite cuando la respuesta pedida no depende de esa escala (si depende, la prueba es «excluido»); escribir el sistema del enunciado como función (lambda) es transcripción.
- Los verificadores de propiedades (discreto y continuo) son empíricos: un «no» es un contraejemplo; un «sí» es evidencia en los ensayos, no una demostración.
- Las fuentes de los ejercicios de aceptación (ES-01..ES-24) se transcribieron en sesiones anteriores; sus PDF no están en el repositorio y no se han vuelto a cotejar en esta pasada.
- El heurístico es sintáctico: no ve cuentas dentro de auxiliares de módulo ni distingue transcripción de deducción; por eso toda prueba lleva veredicto a mano.
- «no soportado», las subpreguntas no soportadas y los estados heredados que queden siguen sin resolver por el motor: son huecos, no éxitos. «excluido» queda fuera de la regla 11 con su motivo; esas pruebas son pruebas de regresión, no validación oficial.
- Las erratas oficiales asertadas con el valor correcto (ES-41, ES-81, ES-92, ES-114, ES-157...) dependen del análisis de la errata hecho en la prueba; están documentadas, no confirmadas por los autores de la solución.
- Resultados locales: la CI no se ha ejecutado (bloqueo de facturación de GitHub).
