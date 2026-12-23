# SignalsLab: inventario de funciones por tipo

Generado por `tools/signals_function_inventory.py --write`; no editar a mano.

La evidencia se deduce **automáticamente** del código de los tests (qué oráculo aparece en algún test que nombra la función). Clasificar no es demostrar: una función en A, B o C está contrastada en los casos de ese test, no en todo su dominio.

| Clase | Evidencia | Funciones | % |
|---|---|---:|---:|
| A | solución oficial | 273 | 31.6 |
| B | implementación de referencia externa | 244 | 28.2 |
| C | valores o fórmulas escritos en el test | 340 | 39.3 |
| D | solo propiedades, tipos o errores | 8 | 0.9 |
| E | ningún test la nombra | 0 | 0.0 |
| | **Total** | 865 | 100 |

## Prueba de mutación

Se altera un operador o una constante dentro de la función (hasta dos alteraciones por función, elegidas al azar con semilla fija) y se comprueba que algún test falle. Es una **muestra**: que se detecten las dos no demuestra que la función sea correcta.

| Resultado | Significado | Funciones |
|---|---|---:|
| detectada | todas las alteraciones probadas hacen fallar algún test | 657 |
| equivalente | las que no se detectan no cambian el resultado (motivo anotado) | 30 |
| abierta | alguna alteración que cambia el resultado no se detecta | 0 |
| salida | sin operador que alterar: al cambiar el valor devuelto (o borrar el cuerpo) algún test falla | 171 |
| sin-punto | no hay nada que alterar ni se ha perturbado la salida: esta prueba no dice nada | 0 |
| sin-medir | función posterior a la medición | 7 |

Sobre las 687 funciones con algún punto alterable: 657 detectadas (95.6 %), 687 contando las equivalentes (100.0 %).

### Alteraciones no detectadas y motivo

| Función | Estado | Motivo |
|---|---|---|
| `audio_synthesis:AcousticAliasingEngine.calculate_aliases` | equivalente | todos los órdenes k se pliegan a la misma frecuencia |
| `backend:BackendAdapter.ones` | equivalente | 1+0j y 1-0j son el mismo valor |
| `biquad_sos:BiquadCascade.filter` | equivalente | DF2 y TDF2 calculan la misma salida; la alteración solo las intercambia |
| `block_diagrams:z_series` | equivalente | 1+0j y 1-0j son el mismo valor |
| `convolutional_codes:convolutional_encode` | equivalente | el registro tiene K elementos: recortar a K o a K+1 da el mismo |
| `direct_form_precision:analyze_direct_form_precision` | equivalente | 1+0j y 1-0j son el mismo valor |
| `dsp/filters:sos_decompose` | equivalente | M-N y M+N tienen la misma paridad, que es lo único que se usa |
| `dsp/ztrans:complementary_z` | detectada | la alteración produce un bucle infinito (tiempo agotado) |
| `dsp/ztrans:sensitivity_z` | detectada | la alteración produce un bucle infinito (tiempo agotado) |
| `empirical_distribution:histogram_equalization` | equivalente | d*1.0 = d/1.0 |
| `fir_parks_mcclellan:fir_magnitude_response` | equivalente | conjugar la fase no cambia el módulo con coeficientes reales |
| `fourier_synth:FourierSeriesSynthesizer.analyze_gibbs` | detectada | solo quita el último punto de la búsqueda, donde no está el máximo |
| `jpeg_baseline:huffman_codes` | detectada | rompe la importación del módulo (comprobado a mano) |
| `library:modulated_rect_t` | equivalente | solo cambia la fm de la portadora intermedia; la señal devuelta fija su propia fm y el producto no usa la de la portadora |
| `memoryless_systems:alternate_sign` | equivalente | n0+i y n0-i tienen la misma paridad |
| `mimo_communications:complex_matrix_inverse` | equivalente | 1+0j y 1-0j son el mismo valor |
| `mimo_communications:precoder_mrt` | equivalente | la rama alterada solo contiene pass |
| `mimo_communications:singular_values_squared` | detectada | i-nr es, como índice negativo, el mismo elemento que i+nr |
| `minimum_phase:minimum_phase_allpass` | equivalente | multiplicar un polinomio por una constante no mueve sus raíces |
| `ofdm_modulation:estimate_channel_ls_pilots` | equivalente | el bucle sale en el primer intervalo que contiene k |
| `polyphase_multirate:resample_polyphase` | equivalente | el índice sobrante lo descarta la comprobación 0 <= k < len(h) |
| `s_parameters:s_matrix_stub` | equivalente | solo cambia la llamada de comprobación al motor de CircuitsLab, cuyo resultado se descarta (el valor sale de certified) |
| `sensor_array_processing:mvdr_beamformer` | equivalente | la media de la otra señal centrada es cero: el término cruzado se anula |
| `spectral_model:evaluate_windowed_sinusoids_dtft` | equivalente | 0+0j y 0-0j son el mismo valor |
| `symbolic_piecewise:PiecewiseSignal.degree` | equivalente | el valor por defecto solo se usa sin tramos, que el constructor no admite |
| `symbolic_sequences:SymbolicSequence.equals` | equivalente | el primer intervalo ya recorre todos los nudos |
| `touchstone_io:simulate_stub_matched_network` | equivalente | solo cambia la llamada de comprobación al motor de CircuitsLab, cuyo resultado se descarta (el valor sale de certified) |
| `transfer_function:FourierSeriesAnalyzer.analyze_function` | equivalente | sobre una función periódica las muestras hacia atrás cubren el mismo periodo |
| `transfer_function:TransferFunctionS.partial_fractions` | equivalente | cambia los puntos de colocación; la solución es la misma |
| `transfer_function:TransferFunctionZ.frequency_response_extrema` | equivalente | x = -1 ya está entre los candidatos (F = 0,5) |
| `transfer_function:TransferFunctionZ.passband_character` | equivalente | guarda documentada en el código: el desempate ya da 'other' |
| `transmission_lines:solve_double_stub_matching` | equivalente | solo cambia la llamada de comprobación al motor de CircuitsLab, cuyo resultado se descarta (el valor sale de certified) |
| `transmission_lines:solve_single_stub_matching` | equivalente | solo cambia la llamada de comprobación al motor de CircuitsLab, cuyo resultado se descarta (el valor sale de certified) |
| `trs_digital:ber_square_qam` | equivalente | líneas de comprobación de dominio cuyo resultado se descarta (el valor sale de certified) |
| `wiener_filtering:design_wiener_filter` | detectada | el tramo sobrante lo recorta map al número de coeficientes |
| `windows:bessel_i0` | equivalente | solo cambia cuándo se corta una serie ya convergida en doble precisión |

## Resumen por tipo

| Nº | Tipo | A | B | C | D | E | Total |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | Base y soporte | 38 | 35 | 28 | 7 | 0 | 108 |
| 2 | Señales y sistemas en tiempo | 83 | 7 | 6 | 1 | 0 | 97 |
| 3 | Fourier y espectro | 25 | 25 | 16 | 0 | 0 | 66 |
| 4 | Muestreo y cuantificación | 10 | 6 | 16 | 0 | 0 | 32 |
| 5 | Transformada Z y funciones de transferencia | 62 | 19 | 23 | 0 | 0 | 104 |
| 6 | Filtros FIR | 12 | 10 | 7 | 0 | 0 | 29 |
| 7 | Filtros IIR, precisión y coma fija | 20 | 13 | 26 | 0 | 0 | 59 |
| 8 | Multitasa y transformadas | 0 | 3 | 19 | 0 | 0 | 22 |
| 9 | Procesos, detección, estimación y adaptativo | 5 | 28 | 54 | 0 | 0 | 87 |
| 10 | Modulación y comunicaciones digitales | 9 | 12 | 38 | 0 | 0 | 59 |
| 11 | Codificación de canal | 2 | 3 | 14 | 0 | 0 | 19 |
| 12 | Canal, multiportadora, sincronización y arrays | 2 | 26 | 34 | 0 | 0 | 62 |
| 13 | RF y líneas | 4 | 28 | 27 | 0 | 0 | 59 |
| 14 | Audio | 0 | 13 | 17 | 0 | 0 | 30 |
| 15 | Imagen y vídeo | 0 | 16 | 9 | 0 | 0 | 25 |
| 16 | Calculadoras | 1 | 0 | 6 | 0 | 0 | 7 |

## 1. Base y soporte

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `model` | `Axis.end` | B | detectada | `test_signals_svg_external_consumers.py::test_negative_control_geometry_check_finds_a_moved_document` |
| `model` | `Axis.index_of` | C | detectada | `test_signals_oracle_core_math.py::test_axis_index_and_parity` |
| `model` | `Axis.points` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `model` | `Axis.start` | B | salida | `test_signals_oracle_branch_values.py::test_arange_without_numpy_matches_numpy` |
| `model` | `Signal.absolute_sum` | A | detectada | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` |
| `model` | `Signal.affine_time` | A | detectada | `test_signals_exam_global.py::test_es133_gate_q37_q43_antisimetria_energia` |
| `model` | `Signal.asymptotic_average_power` | A | detectada | `test_signals_exam_tanda1.py::test_es45_final_2023q2_pulso_rectangular_h_y_salida` |
| `model` | `Signal.average_power` | A | salida | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `model` | `Signal.convolve` | A | detectada | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `model` | `Signal.correlate` | A | salida | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `model` | `Signal.energy` | A | detectada | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `model` | `Signal.energy_ratio` | A | detectada | `test_signals_exam_global.py::test_es133_gate_q37_q43_antisimetria_energia` |
| `model` | `Signal.first_time_below` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `model` | `Signal.fourier_transform_at_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `model` | `Signal.fundamental_period` | A | detectada | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `model` | `Signal.inner_product` | B | detectada | `test_signals_symbolic_systems.py::test_inner_products_and_orthogonality_vs_quadrature` |
| `model` | `Signal.integral` | A | detectada | `test_signals_exam_global2.py::test_es159_kit_ws1920_a1g_y2_0` |
| `model` | `Signal.is_even` | C | detectada | `test_signals_domain_core.py::test_pulse_with_negative_origin` |
| `model` | `Signal.is_odd` | C | detectada | `test_signals_oracle_core_math.py::test_axis_index_and_parity` |
| `model` | `Signal.is_real` | B | detectada | `test_signals_exhaustive_audit.py::test_audit_phase3_complex_matched_filter_conjugation` |
| `model` | `Signal.laplace_transform_at` | A | detectada | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `model` | `Signal.mean` | B | detectada | `test_signals_line_spectrum.py::test_average_power_vs_time_average` |
| `model` | `Signal.peak_power` | A | detectada | `test_signals_exam_global2.py::test_es162_ilmenau_a4_potencias_parseval` |
| `model` | `Signal.periodic_extension_jump` | A | detectada | `test_signals_exam_global2.py::test_es165_meiji2024_q1g_coeficientes_gibbs` |
| `model` | `Signal.periodize` | A | detectada | `test_signals_exam_tanda1.py::test_es56_final_2020_01_10_pulsos_ortogonales_discreto` |
| `model` | `Signal.power` | B | detectada | `test_signals_boundary_precision.py::test_abcd_to_s_does_not_reject_a_non_singular_network_by_float_cancellation` |
| `model` | `Signal.reflect` | A | salida | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` |
| `model` | `Signal.rms` | A | salida | `test_signals_exam_global2.py::test_es162_ilmenau_a4_potencias_parseval` |
| `model` | `Signal.scale_amplitude` | C | detectada | `test_signals_domain_core.py::test_pulse_p6_slide7` |
| `model` | `Signal.shift` | B | detectada | `test_signals_carrier_symbol_synchronization.py::test_kay_cfo_estimator_accuracy` |
| `model` | `Signal.support` | A | detectada | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `model` | `Signal.time_to_energy_fraction` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `model` | `Signal.value_at` | A | salida | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `errors` | `engine_entry` | C | salida | `test_signals_fail_closed.py::test_a_result_with_an_undefined_figure_can_still_be_digested` |
| `errors` | `fail_closed` | D | salida | `test_signals_fail_closed.py::test_a_built_in_failure_becomes_a_signals_error_and_keeps_its_class` |
| `errors` | `require_finite` | B | salida | `test_signals_lab_boundaries.py::test_rf_input_impedance_and_rotation_delegate` |
| `errors` | `require_member` | B | salida | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `errors` | `require_size` | D | salida | `test_signals_fail_closed.py::test_the_size_cap_is_inclusive` |
| `backend` | `BackendAdapter.abs` | A | salida | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `backend` | `BackendAdapter.angle` | B | detectada | `test_signals_block_diagrams.py::test_inverse_dtft_matches_fft_of_finite_sequence` |
| `backend` | `BackendAdapter.arange` | B | detectada | `test_circuits_mit_ocw_6003_ampliacion.py::test_hw1_p6_dos_depositos_en_cascada_ecuacion_y_polos_parcial` |
| `backend` | `BackendAdapter.as_array` | B | salida | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `backend` | `BackendAdapter.convolve` | A | detectada | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `backend` | `BackendAdapter.fft` | B | detectada | `test_signals_dtft_extrema.py::test_extrema_match_a_truncated_fft_oracle` |
| `backend` | `BackendAdapter.fftshift` | B | detectada | `test_signals_oracle_dsp_misc.py::test_spectrum_size_with_zero_padding` |
| `backend` | `BackendAdapter.ifft` | B | detectada | `test_signals_fourier_series_ops.py::test_dfs_synthesis_matches_numpy_ifft` |
| `backend` | `BackendAdapter.ifftshift` | B | detectada | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `backend` | `BackendAdapter.linspace` | B | detectada | `test_signals_analog_filter_prototype.py::test_template_is_met_on_both_bands_and_poles_are_stable` |
| `backend` | `BackendAdapter.ones` | B | equivalente | `test_signals_fdm_dft_reading.py::test_recovers_gains_against_numpy_fft` |
| `backend` | `BackendAdapter.unwrap` | B | detectada | `test_signals_oracle_sensitivity.py::test_backend_against_numpy` |
| `backend` | `BackendAdapter.zeros` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `conv` | `F_to_f` | C | detectada | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `F_to_k` | C | detectada | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `analog_conv_bounds` | C | detectada | `test_signals_domain_core.py::test_convolution_bounds` |
| `conv` | `apparent_frequency` | A | salida | `test_signals_exam_acceptance.py::test_es05_exam_2023_aliasing_and_frequency_folding` |
| `conv` | `db_to_mag` | C | detectada | `test_signals_domain_core.py::test_decibel_conversions` |
| `conv` | `db_to_power` | B | detectada | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `conv` | `f_to_F` | C | detectada | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `fold_frequency` | A | detectada | `test_signals_exam_tanda1.py::test_es60_problema3_musica_aliasing_picos_dft` |
| `conv` | `k_to_F` | C | detectada | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `k_to_f` | C | salida | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `linear_conv_bounds` | C | detectada | `test_signals_domain_core.py::test_convolution_bounds` |
| `conv` | `mag_to_db` | C | detectada | `test_signals_domain_core.py::test_decibel_conversions` |
| `conv` | `power_to_db` | B | detectada | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `experiment_record` | `ExperimentRecord.from_json` | C | salida | `test_signals_experiment_record.py::test_record_json_replay_reproduces` |
| `experiment_record` | `ExperimentRecord.to_json` | C | detectada | `test_signals_experiment_record.py::test_record_json_replay_reproduces` |
| `experiment_record` | `acquisition_for_signal` | C | detectada | `test_signals_experiment_record.py::test_acquisition_for_signal_uses_fm_or_axis_seconds` |
| `experiment_record` | `csv_provenance` | C | detectada | `test_signals_data_provenance_io.py::test_panel_plots_carry_replayable_records` |
| `experiment_record` | `data_digest` | B | salida | `test_signals_experiment_record.py::test_numpy_values_digest_like_lists` |
| `experiment_record` | `decode` | C | salida | `test_circuits_ci15_previos2.py::test_png_svg_y_pdf_de_la_grafica_se_decodifican_con_otro_lector` |
| `experiment_record` | `encode` | B | salida | `test_signals_oracle_comms_rf.py::test_touchstone_in_three_formats` |
| `experiment_record` | `engine_provenance_lines` | D | salida | `test_signals_oracle_core_math.py::test_provenance_and_records` |
| `experiment_record` | `export_description` | D | detectada | `test_signals_oracle_core_math.py::test_provenance_and_records` |
| `experiment_record` | `export_provenance_lines` | D | detectada | `test_signals_oracle_core_math.py::test_provenance_and_records` |
| `experiment_record` | `make_acquisition` | C | detectada | `test_signals_experiment_record.py::test_record_carries_acquisition_and_uncertainty` |
| `experiment_record` | `record_result` | D | salida | `test_signals_experiment_record.py::test_record_result_is_checked_not_trusted` |
| `experiment_record` | `replay` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `experiment_record` | `resolve_engine_name` | D | salida | `test_signals_experiment_record.py::test_record_result_is_checked_not_trusted` |
| `experiment_record` | `run_recorded` | B | salida | `test_signals_experiment_record.py::test_numpy_values_digest_like_lists` |
| `experiment_record` | `with_uncertainty` | C | salida | `test_signals_experiment_record.py::test_record_carries_acquisition_and_uncertainty` |
| `symbolic_core` | `equivalent` | A | detectada | `test_signals_exam_global.py::test_es115_mit_f11_q1_z_transform` |
| `symbolic_core` | `is_zero` | B | detectada | `test_signals_symbolic_sequences.py::test_is_zero_fail_closed_and_unavailable` |
| `symbolic_core` | `numerically_zero` | B | detectada | `test_signals_symbolic_sequences.py::test_numeric_confirmation_of_symbolic_zero` |
| `symbolic_core` | `sympy_module` | B | salida | `test_signals_oracle_branch_values.py::test_the_integral_uses_the_scaled_limits` |
| `signal_expressions` | `compile_signal_expression` | B | salida | `test_signals_oracle_core_math.py::test_direction_expression_and_knots` |
| `signal_expressions` | `evaluate_continuous_expression` | C | detectada | `test_signals_oracle_signals_rates.py::test_uniform_grid_of_an_expression` |
| `signal_expressions` | `evaluate_signal_expression` | C | detectada | `test_signals_ss_remaining.py::test_ss1_expression_parser_discrete` |
| `library` | `cosine_n` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `library` | `cosine_t` | A | detectada | `test_signals_exam_acceptance.py::test_es12_exam_2025_half_wave_rectifier_properties_and_power` |
| `library` | `delta_n` | A | detectada | `test_signals_exam_acceptance.py::test_es14_exam_2022_cascade_delay_exponential_convolution` |
| `library` | `delta_t` | B | detectada | `test_signals_oracle_signals_rates.py::test_step_impulse_and_pulse_generators` |
| `library` | `evaluate_tones` | B | detectada | `test_signals_ui_engine_helpers.py::test_evaluate_tones_matches_numpy_at_real_indices` |
| `library` | `exponential_n` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `library` | `exponential_t` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `library` | `modulated_rect_t` | A | equivalente | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `library` | `pulse_pL` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `library` | `rect_pulse_t` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `library` | `sample_signal` | B | detectada | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `library` | `sample_tones` | A | detectada | `test_signals_exam_acceptance.py::test_es05_exam_2023_aliasing_and_frequency_folding` |
| `library` | `sinc_t` | B | detectada | `test_signals_oracle_signals_rates.py::test_step_impulse_and_pulse_generators` |
| `library` | `sine_n` | C | detectada | `test_signals_oracle_core_math.py::test_digital_generators_follow_their_definitions` |
| `library` | `sine_t` | C | detectada | `test_signals_oracle_core_math.py::test_analog_generators_follow_their_definitions` |
| `library` | `square_wave_t` | B | detectada | `test_signals_oracle_signals_rates.py::test_step_impulse_and_pulse_generators` |
| `library` | `tooth_n` | C | detectada | `test_signals_oracle_core_math.py::test_digital_generators_follow_their_definitions` |
| `library` | `tri_pulse_t` | B | detectada | `test_signals_oracle_signals_rates.py::test_step_impulse_and_pulse_generators` |
| `library` | `triangle_wave_t` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `library` | `unit_step_n` | C | detectada | `test_signals_oracle_core_math.py::test_digital_generators_follow_their_definitions` |
| `library` | `unit_step_t` | B | detectada | `test_signals_oracle_signals_rates.py::test_step_impulse_and_pulse_generators` |

## 2. Señales y sistemas en tiempo

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `lti` | `EchoFIR.freq_response` | A | detectada | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` |
| `lti` | `EchoFIR.from_delay` | A | salida | `test_signals_exam_tanda2.py::test_es69_control_2021_05_reverberacion_sala` |
| `lti` | `EchoFIR.impulse_response` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `EchoFIR.is_stable` | A | salida | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `EchoFIR.mag_squared` | A | salida | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `EchoFIR.process` | A | detectada | `test_signals_exam_acceptance.py::test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` |
| `lti` | `EchoFIR.zero_magnitude` | A | detectada | `test_signals_exam_acceptance.py::test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` |
| `lti` | `EchoFIR.zeros` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `lti` | `ReverberatorIIR.freq_response` | A | detectada | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` |
| `lti` | `ReverberatorIIR.from_delay` | A | salida | `test_signals_exam_tanda2.py::test_es69_control_2021_05_reverberacion_sala` |
| `lti` | `ReverberatorIIR.impulse_response` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `ReverberatorIIR.is_stable` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `ReverberatorIIR.mag_squared` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `ReverberatorIIR.pole_magnitude` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `ReverberatorIIR.poles` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `lti` | `ReverberatorIIR.process` | A | detectada | `test_signals_exam_acceptance.py::test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` |
| `lti` | `ReverberatorIIR.zeros` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `lti` | `analyze_system_properties_from_tf` | D | detectada | `test_signals_oracle_core_math.py::test_system_properties_from_tf` |
| `lti` | `delay_in_samples` | C | detectada | `test_signals_system_operators.py::test_nyquist_plans_and_delay_conversion` |
| `lti` | `make_inverse_canceler` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `verify_continuous_system_properties` | A | detectada | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `lti` | `verify_discrete_system_properties` | A | detectada | `test_signals_exam_acceptance.py::test_es12_exam_2025_half_wave_rectifier_properties_and_power` |
| `block_diagrams` | `open_loop_from_closed_loop` | A | detectada | `test_signals_exam_global.py::test_es121_mit_s10_q4_feedback_G` |
| `block_diagrams` | `z_delay` | A | detectada | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_feedback_loop` | A | detectada | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_gain` | A | salida | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_parallel` | A | detectada | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_series` | A | equivalente | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_stable_gain_intervals` | A | detectada | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `memoryless_systems` | `alternate_sign` | A | equivalente | `test_signals_exam_acceptance.py::test_es21_exam_primer_parcial_c1_g10_system_properties` |
| `memoryless_systems` | `half_wave_rectify` | A | detectada | `test_signals_exam_acceptance.py::test_es12_exam_2025_half_wave_rectifier_properties_and_power` |
| `memoryless_systems` | `power_law` | A | detectada | `test_signals_exam_global2.py::test_es146_utaustin_f24_p6_cubo_espectral` |
| `memoryless_systems` | `signum` | A | detectada | `test_signals_exam_tanda3.py::test_es103_parcial2024_signo_y_filtro_rect_modulado` |
| `memoryless_systems` | `square_law` | C | detectada | `test_signals_system_operators.py::test_pointwise_operators_on_sequences_and_signals` |
| `periodicity` | `common_fundamental_hz` | A | detectada | `test_signals_exam_global2.py::test_es163_ilmenau_a6_periodicidad_gcd` |
| `periodicity` | `fundamental_period_samples` | A | detectada | `test_signals_exam_global.py::test_es127_eth_p2_muestreo_periodo_dft` |
| `periodicity` | `time_unit_from_fundamental` | A | detectada | `test_signals_exam_tanda2.py::test_es75_control_2023g10_tren_triangular_y_lectura` |
| `phasors` | `cosine_form` | A | detectada | `test_signals_exam_global2.py::test_es169_columbia_f04_p1_cos_menos_sin` |
| `symbolic_piecewise` | `PiecewiseSignal.as_triangle_sum` | A | detectada | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.average_power` | A | detectada | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `symbolic_piecewise` | `PiecewiseSignal.convolve` | A | detectada | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `symbolic_piecewise` | `PiecewiseSignal.correlate` | A | salida | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.degree` | C | equivalente | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `symbolic_piecewise` | `PiecewiseSignal.delayed` | A | detectada | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.energy` | A | salida | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `symbolic_piecewise` | `PiecewiseSignal.fourier_transform` | A | detectada | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.inner` | B | salida | `test_signals_symbolic_piecewise.py::test_energy_inner_and_integral_vs_quadrature` |
| `symbolic_piecewise` | `PiecewiseSignal.integral` | A | detectada | `test_signals_exam_global2.py::test_es159_kit_ws1920_a1g_y2_0` |
| `symbolic_piecewise` | `PiecewiseSignal.knots` | B | salida | `test_signals_oracle_core_math.py::test_direction_expression_and_knots` |
| `symbolic_piecewise` | `PiecewiseSignal.rect` | A | detectada | `test_signals_exam_practice_cases.py::test_es31_p5_primer_cero_de_las_ventanas_continuas` |
| `symbolic_piecewise` | `PiecewiseSignal.reflected` | A | salida | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.scaled` | A | detectada | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.times` | A | detectada | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `symbolic_piecewise` | `PiecewiseSignal.triangle` | A | detectada | `test_signals_exam_tanda3.py::test_es106_g30_2014_eco_triangular_energias` |
| `symbolic_piecewise` | `PiecewiseSignal.value_at` | A | detectada | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `symbolic_piecewise` | `PiecewiseSignal.zero` | B | salida | `test_signals_symbolic_piecewise.py::test_correlation_convention_and_triangle_sum_reconstruction` |
| `symbolic_piecewise` | `fourier_series_multiplier` | A | detectada | `test_signals_exam_global.py::test_es124_stanford2006_q1_operador_promedio` |
| `symbolic_piecewise` | `moving_average_kernel` | A | detectada | `test_signals_exam_global.py::test_es124_stanford2006_q1_operador_promedio` |
| `symbolic_sequences` | `SymbolicSequence.causal` | A | salida | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.convolve` | A | detectada | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `symbolic_sequences` | `SymbolicSequence.equals` | A | equivalente | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.first_nonzero_index` | A | detectada | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.impulse` | A | salida | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.merged` | C | detectada | `test_signals_symbolic_sequences.py::test_impulse_times_impulse_and_merge` |
| `symbolic_sequences` | `SymbolicSequence.value_at` | A | detectada | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `symbolic_sequences` | `estimate_rect_channel` | A | detectada | `test_signals_exam_tanda2.py::test_es67_control_2020_12_retardo_instancia_parametrica` |
| `symbolic_sequences` | `pulse_energy` | B | detectada | `test_signals_symbolic_sequences.py::test_pulses_and_rect_channel_vs_numpy` |
| `symbolic_sequences` | `pulse_length_for_energy` | A | detectada | `test_signals_exam_tanda2.py::test_es67_control_2020_12_retardo_instancia_parametrica` |
| `symbolic_sequences` | `roc_radius` | A | detectada | `test_signals_exam_global.py::test_es115_mit_f11_q1_z_transform` |
| `symbolic_sequences` | `z_transform` | A | detectada | `test_signals_exam_global.py::test_es115_mit_f11_q1_z_transform` |
| `symbolic_systems` | `bandlimited_sampled_energy_factor` | A | detectada | `test_signals_exam_global.py::test_es125_stanford2006_q2_energia_muestreo` |
| `symbolic_systems` | `inner_product` | B | detectada | `test_signals_symbolic_systems.py::test_inner_products_and_orthogonality_vs_quadrature` |
| `symbolic_systems` | `is_harmonic_of` | A | detectada | `test_signals_exam_global.py::test_es135_gate_q58_ortogonalidad` |
| `symbolic_systems` | `magnitude_squared_jw` | A | detectada | `test_signals_exam_global2.py::test_es168_liu2025_p5_sensibilidad` |
| `symbolic_systems` | `orthogonality_report` | A | detectada | `test_signals_exam_global.py::test_es135_gate_q58_ortogonalidad` |
| `symbolic_systems` | `proves_magnitude_below_one` | A | detectada | `test_signals_exam_global2.py::test_es168_liu2025_p5_sensibilidad` |
| `symbolic_systems` | `sensitivity_functions` | A | detectada | `test_signals_exam_global2.py::test_es168_liu2025_p5_sensibilidad` |
| `symbolic_systems` | `sinusoid_frequency` | B | detectada | `test_signals_symbolic_systems.py::test_sinusoid_frequency_and_harmonics` |
| `symbolic_systems` | `tdm_timing` | A | detectada | `test_signals_exam_practice_cases.py::test_es39_tdm_de_n_canales_cotas_simbolicas` |
| `conv_view` | `DiscreteConvResult.n_axis` | C | detectada | `test_signals_widget_engine_moves.py::test_convolution_output_axis_starts_at_the_sum_of_origins` |
| `conv_view` | `circular_convolve_discrete` | A | detectada | `test_signals_exam_global2.py::test_es147_tsinghua2019_q2_convoluciones_derivado` |
| `conv_view` | `continuous_convolution_rect_pulses` | A | detectada | `test_signals_exam_global2.py::test_es151_utokyo2025_p1_convolucion_correlacion_derivado` |
| `conv_view` | `convolution_frames` | A | detectada | `test_signals_exam_global2.py::test_es143a_por_fotogramas_de_la_animacion` |
| `conv_view` | `exponential_step_regimes` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `conv_view` | `linear_convolve_discrete` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `conv_view` | `periodic_rect_autocorrelation` | C | detectada | `test_signals_ss_remaining.py::test_ss10_periodic_rect_autocorrelation` |
| `matched` | `DelayEstimationPlan.delay_from_peak_index` | A | detectada | `test_signals_exam_acceptance.py::test_es02_exam_2019_radar_propagation_delay_dft` |
| `matched` | `auto_correlation` | A | salida | `test_signals_exam_global.py::test_es113_tudelft_q4_autocorrelacion_y_H` |
| `matched` | `correlate_via_dft_flip` | A | detectada | `test_signals_exam_acceptance.py::test_es02_exam_2019_radar_propagation_delay_dft` |
| `matched` | `cross_correlation` | A | salida | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `matched` | `cross_correlation_at_lags` | B | detectada | `test_signals_ui_engine_helpers.py::test_cross_correlation_at_lags_matches_numpy` |
| `matched` | `delay_estimation_plan` | A | detectada | `test_signals_exam_acceptance.py::test_es02_exam_2019_radar_propagation_delay_dft` |
| `matched` | `delay_from_correlation_onset` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `matched` | `echo_from_autocorrelation` | A | sin-medir | `test_signals_exam_tanda2.py::test_es69_control_2021_05_reverberacion_sala` |
| `matched` | `estimate_channel_delay` | A | detectada | `test_signals_exam_acceptance.py::test_es18_exam_2023_12_20_radar_pulse_compression` |
| `matched` | `matched_filter_detect` | A | detectada | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `matched` | `periodic_autocorrelation` | A | sin-medir | `test_signals_exam_tanda2.py::test_es83_segundo_parcial_2024_cuadrada_pm2` |

## 3. Fourier y espectro

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `fourier_synth` | `FourierSeriesSynthesizer.analyze_gibbs` | B | detectada | `test_signals_oracle_dsp_misc.py::test_presets_against_their_fourier_coefficients` |
| `fourier_synth` | `FourierSeriesSynthesizer.evaluate_waveform` | B | detectada | `test_signals_widget_render_audit.py::test_inventory_has_all_23_widgets` |
| `fourier_synth` | `FourierSeriesSynthesizer.get_preset_harmonics` | B | detectada | `test_signals_oracle_dsp_misc.py::test_presets_against_their_fourier_coefficients` |
| `fourier_synth` | `FourierSeriesSynthesizer.get_smoothing_weight` | C | detectada | `test_signals_unknown_modes.py::test_monte_carlo_simulates_the_requested_modulation` |
| `fourier_synth` | `FourierSeriesSynthesizer.ideal_waveform` | C | detectada | `test_signals_unknown_modes.py::test_monte_carlo_simulates_the_requested_modulation` |
| `fourier_synth` | `FourierSeriesSynthesizer.partial_power` | C | detectada | `test_signals_oracle_core_math.py::test_fourier_grid_and_parseval` |
| `fourier_synth` | `FourierSeriesSynthesizer.period_grid` | C | detectada | `test_signals_oracle_core_math.py::test_fourier_grid_and_parseval` |
| `fourier_synth` | `FourierSeriesSynthesizer.synthesize_audio_timbre` | C | detectada | `test_signals_fourier_synth.py::test_audio_timbre_synthesis` |
| `fourier_synth` | `GaborUncertaintyEngine.calculate_uncertainty` | B | detectada | `test_signals_oracle_dsp_misc.py::test_time_bandwidth_of_a_gaussian_is_minimal` |
| `fourier_synth` | `GibbsAnalysisReport.theoretical_bound_level` | B | detectada | `test_signals_widget_render_audit.py::test_inventory_has_all_23_widgets` |
| `fourier_series_identities` | `ShiftSymmetryHarmonics.forced_zero` | B | salida | `test_signals_upc_statement_tools.py::test_shift_symmetry_matches_numeric_coefficients_of_random_signals` |
| `fourier_series_identities` | `harmonics_from_shift_symmetry` | A | detectada | `test_signals_exam_global.py::test_es133_gate_q37_q43_antisimetria_energia` |
| `fourier_series_identities` | `parseval_series_sum` | A | detectada | `test_signals_exam_global.py::test_es111_tudelft_q3_dsf_exp_y_parseval` |
| `harmonic_selection` | `modulated_rect_harmonic_selector` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `line_spectrum` | `LineSpectrum.average_power` | A | detectada | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `line_spectrum` | `LineSpectrum.coefficient_at` | A | detectada | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.dc` | A | detectada | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.dc_only` | A | detectada | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.from_tones` | A | detectada | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.lowpass` | C | detectada | `test_signals_line_spectrum.py::test_lowpass_dc_and_bound` |
| `line_spectrum` | `LineSpectrum.max_dc_only_lowpass_bandwidth` | A | detectada | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.times` | A | detectada | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.value_at` | A | detectada | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `spectrum` | `SpectrumResult.bin_of_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `spectrum` | `SpectrumResult.find_peaks` | A | detectada | `test_signals_exam_tanda1.py::test_es57_final_2020_01_13_dos_tonos_ventana_66` |
| `spectrum` | `SpectrumResult.magnitude_at_hz` | A | salida | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `spectrum` | `SpectrumResult.positive_frequency_peak` | A | detectada | `test_signals_exam_acceptance.py::test_es05_exam_2023_aliasing_and_frequency_folding` |
| `spectrum` | `compute_spectrum` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `spectrum` | `dfs_synthesis` | A | detectada | `test_signals_exam_global.py::test_es127_eth_p2_muestreo_periodo_dft` |
| `spectrum` | `dft_matrix` | B | detectada | `test_signals_oracle_core_math.py::test_dft_matrix_and_dbfs` |
| `spectrum` | `energy_bandwidth_hz` | A | detectada | `test_signals_exam_global.py::test_es134_gate_q46_ancho_99pct_energia` |
| `spectrum` | `single_sided_amplitude_dbfs` | B | detectada | `test_signals_oracle_core_math.py::test_dft_matrix_and_dbfs` |
| `spectrum` | `sv_trf` | B | detectada | `test_signals_oracle_signals_rates.py::test_dtft_of_a_record` |
| `spectral_model` | `dirichlet_kernel` | B | detectada | `test_signals_oracle_core_math.py::test_windowed_sinusoid_spectra_match_a_direct_sum` |
| `spectral_model` | `evaluate_windowed_sinusoids_dft` | B | detectada | `test_signals_oracle_core_math.py::test_windowed_sinusoid_spectra_match_a_direct_sum` |
| `spectral_model` | `evaluate_windowed_sinusoids_dtft` | B | equivalente | `test_signals_oracle_core_math.py::test_windowed_sinusoid_spectra_match_a_direct_sum` |
| `spectral_read` | `infer_echo_from_dft_magnitudes` | C | detectada | `test_signals_ss_remaining.py::test_ss13_infer_echo_from_dft_magnitudes` |
| `spectral_read` | `infer_echo_parameters` | B | detectada | `test_signals_oracle_core_math.py::test_echo_reading_recovers_the_generator` |
| `spectral_read` | `rect_window_length_from_line` | A | detectada | `test_signals_exam_tanda2.py::test_es75_control_2023g10_tren_triangular_y_lectura` |
| `spectral_read` | `solve_inverse_spectrum` | A | detectada | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `spectral_read` | `window_duration_s` | A | detectada | `test_signals_exam_tanda2.py::test_es65_control_2019_lectura_kg_frecuencias_amplitudes` |
| `continuous_window_spectrum` | `continuous_window_spectrum` | A | detectada | `test_signals_exam_practice_cases.py::test_es31_p5_primer_cero_de_las_ventanas_continuas` |
| `inverse_dtft` | `inverse_dtft` | B | detectada | `test_signals_block_diagrams.py::test_inverse_dtft_matches_fft_of_finite_sequence` |
| `inverse_dtft` | `inverse_dtft_polar` | A | detectada | `test_signals_exam_global.py::test_es122_mit_s10_q5_fourier_inversa` |
| `dtft_extrema` | `dtft_magnitude_extrema` | A | detectada | `test_signals_exam_practice_cases.py::test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` |
| `fdm_dft_reading` | `solve_fdm_branch_gains` | A | detectada | `test_signals_exam_tanda2.py::test_es82_segundo_parcial_2024_fdm_lectura_figura` |
| `stft` | `cola_report` | C | detectada | `test_signals_audit_fixes.py::test_cola_report_rectangular_and_validation` |
| `stft` | `compute_istft` | C | detectada | `test_signals_audit_fixes.py::test_compute_istft_rejects_wrong_bins` |
| `stft` | `compute_spectrogram` | C | detectada | `test_signals_multirate_quantize_stft.py::test_stft_and_spectrogram_computation` |
| `stft` | `compute_stft` | C | detectada | `test_signals_audit_fixes.py::test_compute_istft_rejects_wrong_bins` |
| `stft` | `stft_roundtrip` | C | detectada | `test_signals_audit_fixes.py::test_stft_roundtrip_rectangular_is_exact` |
| `welch` | `estimate_psd_welch` | B | detectada | `test_signals_stimulus_outcomes.py::test_welch_matches_time_power_on_a_stationary_stimulus` |
| `windows` | `WindowSpec.first_null_F` | B | detectada | `test_signals_ui_engine_helpers.py::test_window_reference_first_null_and_sidelobe_match_measured_spectrum` |
| `windows` | `analyze_window` | B | detectada | `test_signals_windows_flattop.py::test_flat_main_lobe_low_sidelobes_and_first_null` |
| `windows` | `bessel_i0` | C | equivalente | `test_signals_oracle_dsp_misc.py::test_kaiser_figures_and_bessel` |
| `windows` | `get_window_samples` | B | detectada | `test_signals_stimulus_outcomes.py::test_gaussian_reaches_the_gabor_bound` |
| `windows` | `make_window_signal` | C | detectada | `test_signals_oracle_filters_audio.py::test_window_analysis_matches_scipy` |
| `dsp/dft` | `circular_convolve` | B | detectada | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |
| `dsp/dft` | `dft` | B | detectada | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |
| `dsp/dft` | `dtft_at` | B | detectada | `test_signals_oracle_core_math.py::test_decimal_dtft_matches_numpy` |
| `dsp/dft` | `fft` | B | detectada | `test_signals_dtft_extrema.py::test_extrema_match_a_truncated_fft_oracle` |
| `dsp/dft` | `frequency_bins` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/dft` | `idft` | B | detectada | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |
| `dsp/dft` | `ifft` | B | detectada | `test_signals_fourier_series_ops.py::test_dfs_synthesis_matches_numpy_ifft` |
| `dsp/dft` | `nyquist_index` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/dft` | `twiddle` | B | detectada | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |

## 4. Muestreo y cuantificación

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `sampling` | `FmSweepFrame.rate_ratio` | C | detectada | `test_signals_ui_engine_helpers.py::test_fm_sweep_rate_ratio_includes_the_nyquist_frame` |
| `sampling` | `SampledRectTrain.as_pulse` | A | detectada | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` |
| `sampling` | `SamplingVerdict.critical_warning` | C | salida | `test_signals_edge_dimensions.py::test_muestreo__nyquist` |
| `sampling` | `SamplingVerdict.is_critical` | C | detectada | `test_signals_edge_dimensions.py::test_muestreo__nyquist` |
| `sampling` | `SamplingVerdict.nyquist_frequency_hz` | B | detectada | `test_signals_ui_engine_helpers.py::test_sampling_verdict_reconstruction_quantities` |
| `sampling` | `SamplingVerdict.zoh_delay_s` | B | detectada | `test_signals_ui_engine_helpers.py::test_sampling_verdict_reconstruction_quantities` |
| `sampling` | `evaluate_sampling_nyquist` | A | detectada | `test_signals_exam_acceptance.py::test_es05_exam_2023_aliasing_and_frequency_folding` |
| `sampling` | `fm_sweep_frames` | A | detectada | `test_signals_exam_group_delay_detection.py::test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist` |
| `sampling` | `frequency_code_capacity` | A | detectada | `test_signals_exam_tanda2.py::test_es70_control_2021_12_edificio_identificacion` |
| `sampling` | `max_input_bandwidth_after_product_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `sampling` | `nyquist_max_period_s` | A | detectada | `test_signals_exam_global.py::test_es127_eth_p2_muestreo_periodo_dft` |
| `sampling` | `nyquist_min_rate_hz` | A | detectada | `test_signals_exam_tanda1.py::test_es50_final_2021_06_exponencial_menos40db_y_muestreo` |
| `sampling` | `periodic_sampler_design` | A | sin-medir | `test_signals_exam_tanda2.py::test_es72_parcial_2021_12_tren_triangular_dsf_potencia` |
| `sampling` | `reconstruct_continuous` | B | detectada | `test_signals_oracle_signals_rates.py::test_reconstructors_against_direct_formulas` |
| `sampling` | `sample_rect_train` | A | detectada | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` |
| `sampling` | `sampled_spectrum_replicas` | C | detectada | `test_signals_handoff_properties.py::test_replicas_equal_brute_force_on_random_parameters` |
| `quantize` | `uniform_quantize` | C | detectada | `test_signals_edge_dimensions.py::test_muestreo__cuantizacion` |
| `quantize` | `uniform_quantizer_parameters` | C | detectada | `test_signals_ui_engine_helpers.py::test_quantizer_parameters_closed_form_and_consistency` |
| `quantize` | `uniform_quantizer_staircase` | C | detectada | `test_signals_oracle_core_math.py::test_polyphase_and_staircase` |
| `dsp/sampling` | `alias_of` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `nyquist_frequency` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `nyquist_rate` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `nyquist_verdict` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `reconstruct` | B | detectada | `test_signals_oracle_uncovered.py::test_sinc_reconstruction_against_numpy` |
| `dsp/sampling` | `sample_times` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `to_sequence_uniform` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sequences` | `Sequence.create` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sequences` | `Sequence.length` | A | salida | `test_signals_fir_window_official_vtu.py::test_official_window_method_coefficients` |
| `dsp/sequences` | `Sequence.sample_rate` | B | detectada | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `dsp/sequences` | `Sequence.to_dict` | C | salida | `test_e04_explainable_engineering_deep.py::test_e04_w02_bounds_and_equivalence` |
| `dsp/sequences` | `sample_signal` | B | detectada | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `dsp/sequences` | `to_sample_value` | C | salida | `test_signals_oracle_core_math.py::test_sample_values_are_exact_or_refused` |

## 5. Transformada Z y funciones de transferencia

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `transfer_function` | `FourierSeriesAnalyzer.analyze_function` | A | equivalente | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesAnalyzer.analyze_signal` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesAnalyzer.synthesize` | C | detectada | `test_signals_oracle_core_math.py::test_fourier_grid_and_parseval` |
| `transfer_function` | `FourierSeriesReport.amplitude` | A | detectada | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `transfer_function` | `FourierSeriesReport.ft_impulse_weight` | A | detectada | `test_signals_exam_global2.py::test_es140_berkeley_sp21_p46_pesos_armonicos` |
| `transfer_function` | `FourierSeriesReport.nonzero_harmonic_frequencies_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesReport.nonzero_harmonics` | A | detectada | `test_signals_exam_global2.py::test_es146_utaustin_f24_p6_cubo_espectral` |
| `transfer_function` | `FourierSeriesReport.power_in_band` | A | salida | `test_signals_exam_global2.py::test_es162_ilmenau_a4_potencias_parseval` |
| `transfer_function` | `FourierSeriesReport.relative_magnitude` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesReport.through_impulse_response` | A | detectada | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesReport.through_impulse_train` | A | detectada | `test_signals_exam_global2.py::test_es140_berkeley_sp21_p46_pesos_armonicos` |
| `transfer_function` | `FourierSeriesReport.through_transfer_function` | A | detectada | `test_signals_exam_tanda3.py::test_es94_g10_2021_modulador_filtrado_aprox6` |
| `transfer_function` | `FrequencyPoint.gain_db` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `FrequencyPoint.mag_squared` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `FrequencyPoint.magnitude` | A | salida | `test_signals_exam_global.py::test_es118_mit_f11_q6_filtro_delta_menos_delta3` |
| `transfer_function` | `FrequencyPoint.phase_deg` | C | salida | `test_signals_transfer_response_points.py::test_fir_difference_phase_is_linear` |
| `transfer_function` | `FrequencyPoint.phase_rad` | A | salida | `test_signals_exam_global.py::test_es126_eth_p1_tono_por_recursivo` |
| `transfer_function` | `ToneResponse.value_at` | A | detectada | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `transfer_function` | `TransferFunctionS.as_differential_equation` | A | detectada | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.bandpass_from_asymptotes` | A | detectada | `test_signals_exam_global.py::test_es120_mit_s10_q2_diseno_ct` |
| `transfer_function` | `TransferFunctionS.bandpass_from_bode_reading` | A | detectada | `test_signals_exam_global.py::test_es117_mit_f11_q4a_sistema_G` |
| `transfer_function` | `TransferFunctionS.cutoff_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `transfer_function` | `TransferFunctionS.evaluate_s` | A | detectada | `test_signals_exam_global.py::test_es120_mit_s10_q2_diseno_ct` |
| `transfer_function` | `TransferFunctionS.feedback` | A | detectada | `test_signals_exam_global.py::test_es117_mit_f11_q4a_sistema_G` |
| `transfer_function` | `TransferFunctionS.first_order_from_gain_tau` | A | detectada | `test_signals_exam_global2.py::test_es167_liu2025_p1a_ganancia_tau` |
| `transfer_function` | `TransferFunctionS.first_order_from_step` | A | detectada | `test_signals_exam_global2.py::test_es166_liu2026_p1a_primera_orden` |
| `transfer_function` | `TransferFunctionS.frequency_response` | B | detectada | `test_f8e_dependent_sources.py::test_transfer_complex_emergent_ac` |
| `transfer_function` | `TransferFunctionS.from_differential_equation` | A | salida | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.from_exponential_impulse` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `TransferFunctionS.from_state_space` | A | detectada | `test_signals_exam_global2.py::test_es160_kit_ws1920_a2_g1_polos` |
| `transfer_function` | `TransferFunctionS.from_straight_line_magnitude` | A | detectada | `test_signals_exam_global.py::test_es121_mit_s10_q4_feedback_G` |
| `transfer_function` | `TransferFunctionS.half_power_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `TransferFunctionS.inverse_laplace_at` | A | detectada | `test_signals_exam_global.py::test_es112_tudelft_q2_polos_laplace_inversas` |
| `transfer_function` | `TransferFunctionS.is_stable` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `transfer_function` | `TransferFunctionS.partial_fractions` | B | equivalente | `test_signals_oracle_transfer.py::test_analog_bode_and_partial_fractions` |
| `transfer_function` | `TransferFunctionS.poles` | A | salida | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `transfer_function` | `TransferFunctionS.response_at_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `TransferFunctionS.response_at_omega` | A | detectada | `test_signals_exam_global.py::test_es113_tudelft_q4_autocorrelacion_y_H` |
| `transfer_function` | `TransferFunctionS.response_to` | A | salida | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.rl_lowpass` | A | salida | `test_signals_exam_global2.py::test_es142_berkeley_sp21_p5_rl` |
| `transfer_function` | `TransferFunctionS.stable_gain_intervals` | A | detectada | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.step_final_value` | A | detectada | `test_signals_exam_global2.py::test_es167_liu2025_p1a_ganancia_tau` |
| `transfer_function` | `TransferFunctionS.zeros` | A | salida | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `transfer_function` | `TransferFunctionZ.evaluate_z` | A | salida | `test_signals_exam_tanda3.py::test_es100_g10_2022_media_movil_5_derivado` |
| `transfer_function` | `TransferFunctionZ.filter` | A | detectada | `test_signals_exam_global.py::test_es126_eth_p1_tono_por_recursivo` |
| `transfer_function` | `TransferFunctionZ.frequency_response` | B | detectada | `test_f8e_dependent_sources.py::test_transfer_complex_emergent_ac` |
| `transfer_function` | `TransferFunctionZ.frequency_response_extrema` | A | equivalente | `test_signals_exam_tanda1.py::test_es49_final_2024q1_sistema_01n_salidas_y_z` |
| `transfer_function` | `TransferFunctionZ.from_difference_equation` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `transfer_function` | `TransferFunctionZ.from_frequency_placement` | B | detectada | `test_signals_block_diagrams.py::test_second_order_bandpass_iir_and_frequency_placement` |
| `transfer_function` | `TransferFunctionZ.from_poles_zeros` | B | detectada | `test_signals_oracle_filters_audio.py::test_cascade_from_poles_zeros_matches_scipy_zpk` |
| `transfer_function` | `TransferFunctionZ.impulse_response` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.inverse_system_report` | C | detectada | `test_signals_ss_gaps.py::test_ss6_inverse_system_causal_stability` |
| `transfer_function` | `TransferFunctionZ.is_stable` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `transfer_function` | `TransferFunctionZ.mirrored_sum` | A | detectada | `test_signals_exam_tanda1.py::test_es49_final_2024q1_sistema_01n_salidas_y_z` |
| `transfer_function` | `TransferFunctionZ.modulated_by_cosine` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.order_M` | C | detectada | `test_signals_fir_parks_mcclellan.py::test_parks_mcclellan_lowpass_meets_template_and_equiripple` |
| `transfer_function` | `TransferFunctionZ.order_N` | C | detectada | `test_signals_ss_gaps.py::test_ss2_difference_equation_parser` |
| `transfer_function` | `TransferFunctionZ.parallel` | A | detectada | `test_signals_exam_tanda3.py::test_es95_g10_2021_ecualizador_dos_bandas` |
| `transfer_function` | `TransferFunctionZ.passband_character` | A | equivalente | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.pole_zero_multiplicity` | C | salida | `test_signals_ss_gaps.py::test_ss4_pole_zero_multiplicity_and_reverberator_zeros` |
| `transfer_function` | `TransferFunctionZ.pole_zero_plot_data` | B | detectada | `test_signals_oracle_transfer.py::test_difference_equation_poles_zeros_and_stability` |
| `transfer_function` | `TransferFunctionZ.poles` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `transfer_function` | `TransferFunctionZ.residues` | B | salida | `test_signals_oracle_transfer.py::test_residues_of_conjugate_and_unrelated_poles` |
| `transfer_function` | `TransferFunctionZ.response_at` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `transfer_function` | `TransferFunctionZ.response_at_omega` | A | detectada | `test_signals_exam_global.py::test_es113_tudelft_q4_autocorrelacion_y_H` |
| `transfer_function` | `TransferFunctionZ.response_to_tones` | A | detectada | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.roc_infimum` | B | detectada | `test_signals_ui_engine_helpers.py::test_tf_from_poles_zeros_matches_numpy_poly` |
| `transfer_function` | `TransferFunctionZ.second_order_bandpass_iir` | A | detectada | `test_signals_exam_global2.py::test_es144_utaustin_f23_p4_polocero` |
| `transfer_function` | `TransferFunctionZ.step_response` | C | detectada | `test_signals_transfer_function_and_ui.py::test_transfer_function_z_first_order_exponential` |
| `transfer_function` | `TransferFunctionZ.sum_abs_impulse_response_certified` | C | detectada | `test_signals_oracle_survivors.py::test_certified_sum_tail_with_a_loose_tolerance` |
| `transfer_function` | `TransferFunctionZ.zeros` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `transfer_function` | `delta_train_response` | A | detectada | `test_signals_exam_global2.py::test_es141_berkeley_sp21_p42_eco_magnitud` |
| `transfer_function` | `find_polynomial_roots` | B | detectada | `test_signals_oracle_transfer.py::test_polynomial_roots` |
| `transfer_function` | `fourier_coeffs_closed_form` | B | detectada | `test_signals_ss_remaining.py::test_ss9_closed_form_rect_pulse` |
| `transfer_function` | `fourier_series_t` | A | detectada | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `transfer_function` | `group_root_multiplicities` | C | detectada | `test_signals_edge_dimensions.py::test_lti__mal_condicionado` |
| `transfer_function` | `ma1_spectral_factors` | A | detectada | `test_signals_exam_global.py::test_es128_eth_p5_fir_psd` |
| `transfer_function` | `poles_are_stable` | C | detectada | `test_signals_edge_dimensions.py::test_lti__polos` |
| `transfer_function` | `residuez` | B | detectada | `test_signals_oracle_transfer.py::test_residues_of_conjugate_and_unrelated_poles` |
| `minimum_phase` | `minimum_phase_allpass` | A | equivalente | `test_signals_exam_group_delay_detection.py::test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` |
| `unit_circle_sweep` | `unit_circle_sweep` | A | detectada | `test_signals_exam_group_delay_detection.py::test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` |
| `dsp/ztrans` | `TransferFunctionZ.create` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `TransferFunctionZ.den_poly` | B | detectada | `test_signals_oracle_survivors.py::test_step_sampler_and_loop_polynomials` |
| `dsp/ztrans` | `TransferFunctionZ.evaluate` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `dsp/ztrans` | `TransferFunctionZ.num_poly` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `TransferFunctionZ.order` | A | detectada | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `dsp/ztrans` | `TransferFunctionZ.to_dict` | C | salida | `test_e04_explainable_engineering_deep.py::test_e04_w02_bounds_and_equivalence` |
| `dsp/ztrans` | `complementary_z` | B | detectada | `test_signals_oracle_survivors.py::test_step_sampler_and_loop_polynomials` |
| `dsp/ztrans` | `delay_coeffs` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `feedback_z` | B | salida | `test_signals_oracle_core_math.py::test_series_and_feedback_match_scipy_polynomials` |
| `dsp/ztrans` | `make_hz` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `sensitivity_z` | B | detectada | `test_signals_oracle_survivors.py::test_step_sampler_and_loop_polynomials` |
| `dsp/ztrans` | `series_z` | B | salida | `test_signals_oracle_core_math.py::test_series_and_feedback_match_scipy_polynomials` |
| `dsp/ztrans` | `z_pair` | B | detectada | `test_signals_oracle_uncovered.py::test_z_pairs_match_their_sequences` |
| `dsp/margins_d` | `digital_margins` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/margins_d` | `gain_crossovers_d` | C | detectada | `test_signals_oracle_core_math.py::test_digital_crossovers_match_the_analytic_loop` |
| `dsp/margins_d` | `phase_crossovers_d` | C | detectada | `test_signals_oracle_core_math.py::test_digital_crossovers_match_the_analytic_loop` |
| `dsp/report` | `DspDocument.create` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/report` | `DspDocument.digest` | B | salida | `test_circuits_ci15_touchstone.py::test_parametros_s_de_un_circuito_ida_y_vuelta` |
| `dsp/report` | `DspDocument.to_dict` | C | salida | `test_e04_explainable_engineering_deep.py::test_e04_w02_bounds_and_equivalence` |
| `dsp/report` | `compare` | B | detectada | `test_e04_explainable_engineering_deep.py::test_e04_m04_monte_carlo_samples_and_seed` |
| `dsp/report` | `dumps` | C | salida | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/report` | `loads` | C | detectada | `test_circuits_ci15_previos2.py::test_bom_csv_lo_lee_el_modulo_csv_con_las_mismas_columnas` |
| `dsp/report` | `replay` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |

## 6. Filtros FIR

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `template` | `FilterTemplate.from_db` | A | detectada | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `template` | `FilterTemplate.from_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `template` | `FilterTemplate.from_tolerances` | A | detectada | `test_signals_fir_window_official_vtu.py::test_band_filters_fail_closed_without_two_cutoffs` |
| `template` | `FilterTemplate.transition_band_F` | B | detectada | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `template` | `require_single_band` | B | salida | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `fir_design` | `FIRDesignResult.L` | A | salida | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `fir_design` | `FIRDesignResult.M` | A | salida | `test_signals_exam_acceptance.py::test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` |
| `fir_design` | `FIRDesignResult.h` | A | salida | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `fir_design` | `classify_fir_linear_phase` | C | detectada | `test_signals_multirate_quantize_stft.py::test_classify_fir_linear_phase_all_four_types` |
| `fir_design` | `design_fir_frequency_sampling` | A | detectada | `test_signals_exam_practice_cases.py::test_es38_regresion_muestreo_en_frecuencia_excluido` |
| `fir_design` | `design_fir_window` | A | detectada | `test_signals_fir_window_official_vtu.py::test_official_window_method_coefficients` |
| `fir_design` | `estimate_firpm_order` | A | detectada | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `fir_parks_mcclellan` | `ParksMcClellanResult.h` | A | salida | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `fir_parks_mcclellan` | `design_fir_parks_mcclellan` | C | detectada | `test_signals_fir_parks_mcclellan.py::test_parks_mcclellan_lowpass_meets_template_and_equiripple` |
| `fir_parks_mcclellan` | `design_fir_parks_mcclellan_bands` | C | detectada | `test_signals_fir_parks_mcclellan.py::test_parks_mcclellan_type_ii_even_length_and_forced_zero` |
| `fir_parks_mcclellan` | `find_minimal_parks_mcclellan_length` | C | detectada | `test_signals_fir_parks_mcclellan.py::test_find_minimal_length_meets_template` |
| `fir_parks_mcclellan` | `fir_magnitude_response` | B | equivalente | `test_signals_oracle_dsp_misc.py::test_fir_magnitude_and_template_design` |
| `fir_window_template` | `WindowTemplateDesign.meets_template` | A | detectada | `test_signals_exam_practice_cases.py::test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser` |
| `fir_window_template` | `WindowTemplateDesign.stopband_attenuation_db` | B | detectada | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `fir_window_template` | `design_fir_window_for_template` | A | detectada | `test_signals_exam_practice_cases.py::test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser` |
| `fir_window_template` | `kaiser_beta` | C | detectada | `test_signals_fir_window_template.py::test_kaiser_beta_matches_scipy` |
| `fir_window_template` | `measure_template_errors` | B | salida | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `dsp/filters` | `bilinear_back` | B | detectada | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `dsp/filters` | `bilinear_design` | B | detectada | `test_signals_oracle_sensitivity.py::test_bilinear_design_sos_and_cascade_against_scipy` |
| `dsp/filters` | `cascade_evaluate` | B | detectada | `test_signals_oracle_sensitivity.py::test_bilinear_design_sos_and_cascade_against_scipy` |
| `dsp/filters` | `fir_group_delay_at` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/filters` | `iir_stability` | B | detectada | `test_signals_oracle_sensitivity.py::test_bilinear_design_sos_and_cascade_against_scipy` |
| `dsp/filters` | `linear_phase_report` | C | detectada | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/filters` | `sos_decompose` | B | equivalente | `test_signals_oracle_sensitivity.py::test_bilinear_design_sos_and_cascade_against_scipy` |

## 7. Filtros IIR, precisión y coma fija

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `analog_filter_prototype` | `AnalogFilterPrototype.attenuation_db_at_hz` | B | sin-medir | `test_signals_analog_filter_prototype.py::test_template_is_met_on_both_bands_and_poles_are_stable` |
| `analog_filter_prototype` | `AnalogFilterPrototype.prototype_magnitude_at_hz` | C | sin-medir | `test_signals_analog_filter_prototype.py::test_butterworth_closed_formula_and_sections` |
| `analog_filter_prototype` | `analog_filter_prototype` | B | sin-medir | `test_signals_analog_filter_prototype.py::test_template_is_met_on_both_bands_and_poles_are_stable` |
| `iir_design` | `IIRDesignResult.direct_form_precision` | A | salida | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `IIRDesignResult.max_pole_modulus` | A | salida | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `IIRDesignResult.order` | A | salida | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `design_butterworth_iir` | A | detectada | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `estimate_butterworth_order` | A | detectada | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `iir_design` | `estimate_cauer_order` | A | detectada | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `iir_design` | `estimate_chebyshev1_order` | A | detectada | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `iir_design` | `sv_iir_d2` | C | detectada | `test_signals_direct_form_precision.py::test_demonstrated_divergence_of_the_engine_direct_form` |
| `iir_prototypes` | `AnalogPrototypeResult.magnitude_at` | C | detectada | `test_signals_iir_prototypes.py::test_analog_prototypes_dc_and_edges` |
| `iir_prototypes` | `analog_iir_prototype` | C | detectada | `test_signals_iir_prototypes.py::test_analog_prototypes_dc_and_edges` |
| `iir_prototypes` | `design_iir` | C | detectada | `test_signals_iir_prototypes.py::test_estimate_chebyshev2_order_search` |
| `iir_prototypes` | `design_iir_digital` | C | detectada | `test_signals_iir_prototypes.py::test_design_iir_bandpass_and_bandstop` |
| `iir_prototypes` | `elliptic_f_incomplete` | C | detectada | `test_signals_oracle_dsp_misc.py::test_elliptic_functions_against_scipy` |
| `iir_prototypes` | `elliptic_k_complete` | C | detectada | `test_signals_iir_prototypes.py::test_jacobi_sn_identities` |
| `iir_prototypes` | `estimate_chebyshev2_order` | A | detectada | `test_signals_exam_practice_cases.py::test_es29_p11_ordenes_de_las_cuatro_familias` |
| `iir_prototypes` | `iir_magnitude_response` | C | detectada | `test_signals_edge_dimensions.py::test_iir__nyquist` |
| `iir_prototypes` | `jacobi_sncndn` | C | detectada | `test_signals_iir_prototypes.py::test_jacobi_sn_identities` |
| `biquad_sos` | `BiquadCascade.evaluate_z` | A | salida | `test_signals_exam_tanda3.py::test_es100_g10_2022_media_movil_5_derivado` |
| `biquad_sos` | `BiquadCascade.filter` | A | equivalente | `test_signals_exam_global.py::test_es126_eth_p1_tono_por_recursivo` |
| `biquad_sos` | `BiquadCascade.frequency_response` | B | detectada | `test_f8e_dependent_sources.py::test_transfer_complex_emergent_ac` |
| `biquad_sos` | `BiquadCascade.from_poles_zeros` | B | detectada | `test_signals_oracle_filters_audio.py::test_cascade_from_poles_zeros_matches_scipy_zpk` |
| `biquad_sos` | `BiquadCascade.from_tf` | B | detectada | `test_signals_biquad_sos.py::test_biquad_cascade_from_tf_and_topologies` |
| `biquad_sos` | `BiquadCascade.group_delay` | A | detectada | `test_signals_exam_group_delay_detection.py::test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` |
| `biquad_sos` | `BiquadCascade.is_stable` | A | salida | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `biquad_sos` | `BiquadCascade.num_sections` | B | salida | `test_signals_biquad_sos.py::test_biquad_cascade_from_tf_and_topologies` |
| `biquad_sos` | `BiquadCascade.total_order` | B | detectada | `test_signals_oracle_filters_audio.py::test_cascade_from_poles_zeros_matches_scipy_zpk` |
| `biquad_sos` | `BiquadSection.evaluate_z` | A | salida | `test_signals_exam_tanda3.py::test_es100_g10_2022_media_movil_5_derivado` |
| `biquad_sos` | `BiquadSection.is_stable` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `biquad_sos` | `BiquadSection.natural_freq` | C | detectada | `test_signals_biquad_sos.py::test_biquad_section_fundamentals` |
| `biquad_sos` | `BiquadSection.poles` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `biquad_sos` | `BiquadSection.q_factor` | C | detectada | `test_signals_biquad_sos.py::test_biquad_section_fundamentals` |
| `biquad_sos` | `BiquadSection.zeros` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `biquad_sos` | `CodeGenerator.generate_c_cmsis_dsp` | C | detectada | `test_signals_exhaustive_audit.py::test_audit_phase4_biquad_from_tf_leading_zero_gain` |
| `biquad_sos` | `CodeGenerator.generate_c_standalone` | C | detectada | `test_signals_exhaustive_audit.py::test_audit_phase4_biquad_from_tf_leading_zero_gain` |
| `biquad_sos` | `CodeGenerator.generate_matlab` | C | salida | `test_signals_oracle_filters_audio.py::test_generated_sources_carry_the_coefficients` |
| `biquad_sos` | `CodeGenerator.generate_python_scipy` | C | salida | `test_signals_oracle_filters_audio.py::test_generated_sources_carry_the_coefficients` |
| `biquad_sos` | `FixedPointQuantizer.quantize_cascade` | C | detectada | `test_signals_biquad_sos.py::test_fixed_point_quantization_and_limit_cycle` |
| `biquad_sos` | `FixedPointQuantizer.quantize_val` | C | salida | `test_signals_lab_boundaries.py::test_biquad_quantizer_is_the_fixed_point_engine` |
| `biquad_sos` | `FixedPointQuantizer.simulate_zero_input_limit_cycle` | C | detectada | `test_signals_oracle_filters_audio.py::test_zero_input_limit_cycle_detects_rounding_oscillation` |
| `biquad_sos` | `group_delay` | A | detectada | `test_signals_exam_group_delay_detection.py::test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` |
| `biquad_sos` | `polynomial_group_delay` | B | salida | `test_signals_oracle_filters_audio.py::test_group_delay_matches_scipy_and_linear_phase` |
| `direct_form_precision` | `DirectFormPrecision.stability_margin` | C | detectada | `test_signals_direct_form_precision.py::test_single_real_pole_bound_is_tiny` |
| `direct_form_precision` | `analyze_direct_form_precision` | B | equivalente | `test_signals_direct_form_precision.py::test_no_realised_instability_is_missed_on_random_pole_sets` |
| `fixed_point_dsp` | `FixedPointFormat.integer_bits` | C | detectada | `test_signals_fixed_point_dsp.py::test_accumulator_format_growth` |
| `fixed_point_dsp` | `FixedPointFormat.max_code` | B | detectada | `test_signals_fixed_point_oracles.py::test_wrap_is_numpy_twos_complement_cast` |
| `fixed_point_dsp` | `FixedPointFormat.max_value` | A | detectada | `test_signals_exam_practice_cases.py::test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` |
| `fixed_point_dsp` | `FixedPointFormat.min_code` | B | detectada | `test_signals_fixed_point_oracles.py::test_wrap_is_numpy_twos_complement_cast` |
| `fixed_point_dsp` | `FixedPointFormat.min_value` | A | detectada | `test_signals_exam_practice_cases.py::test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` |
| `fixed_point_dsp` | `FixedPointFormat.step` | A | detectada | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `fixed_point_dsp` | `accumulator_format` | C | detectada | `test_signals_fixed_point_dsp.py::test_accumulator_format_growth` |
| `fixed_point_dsp` | `estimate_dsp_cost` | C | detectada | `test_signals_fixed_point_dsp.py::test_dsp_cost_model` |
| `fixed_point_dsp` | `fixed_point_biquad_df1` | C | detectada | `test_signals_edge_dimensions.py::test_punto_fijo__polos` |
| `fixed_point_dsp` | `fixed_point_fir_filter` | B | detectada | `test_signals_fixed_point_oracles.py::test_fir_matches_numpy_integer_convolution` |
| `fixed_point_dsp` | `fixed_point_sqnr_db` | C | detectada | `test_signals_fixed_point_dsp.py::test_sqnr_and_noise_power` |
| `fixed_point_dsp` | `quantization_noise_power` | C | detectada | `test_signals_fixed_point_dsp.py::test_sqnr_and_noise_power` |
| `fixed_point_dsp` | `quantize_fixed_point` | B | detectada | `test_signals_fixed_point_oracles.py::test_wrap_is_numpy_twos_complement_cast` |

## 8. Multitasa y transformadas

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `multirate` | `downsample` | C | detectada | `test_signals_edge_dimensions.py::test_multirrate__corta` |
| `multirate` | `resample_rational` | B | detectada | `test_signals_oracle_signals_rates.py::test_rate_changes_keep_a_slow_tone` |
| `multirate` | `upsample` | B | detectada | `test_signals_oracle_signals_rates.py::test_rate_changes_keep_a_slow_tone` |
| `polyphase_multirate` | `characterize_multirate` | C | detectada | `test_signals_oracle_signals_rates.py::test_polyphase_against_scipy_upfirdn` |
| `polyphase_multirate` | `downsample_polyphase` | C | detectada | `test_signals_polyphase_multirate.py::test_downsample_polyphase_matches_direct_all_phases` |
| `polyphase_multirate` | `downsample_polyphase_signal` | C | detectada | `test_signals_polyphase_multirate.py::test_polyphase_signal_wrappers_preserve_rate` |
| `polyphase_multirate` | `polyphase_decomposition` | C | salida | `test_signals_oracle_core_math.py::test_polyphase_and_staircase` |
| `polyphase_multirate` | `polyphase_reconstruction` | C | detectada | `test_signals_oracle_core_math.py::test_polyphase_and_staircase` |
| `polyphase_multirate` | `resample_polyphase` | C | equivalente | `test_signals_oracle_signals_rates.py::test_polyphase_against_scipy_upfirdn` |
| `polyphase_multirate` | `upsample_polyphase` | C | detectada | `test_signals_polyphase_multirate.py::test_upsample_polyphase_matches_direct` |
| `polyphase_multirate` | `upsample_polyphase_signal` | C | detectada | `test_signals_oracle_signals_rates.py::test_polyphase_against_scipy_upfirdn` |
| `discrete_transforms` | `dct_ii` | C | detectada | `test_signals_discrete_transforms.py::test_dct_orthonormal_roundtrip_and_parseval` |
| `discrete_transforms` | `dct_ii_2d` | B | salida | `test_signals_oracle_vectorised_routes.py::test_batched_inverse_dct_fallback_gives_the_same_bits` |
| `discrete_transforms` | `idct_ii` | C | detectada | `test_signals_discrete_transforms.py::test_dct_orthonormal_roundtrip_and_parseval` |
| `discrete_transforms` | `idct_ii_2d` | C | salida | `test_signals_discrete_transforms.py::test_dct2d_roundtrip` |
| `discrete_transforms` | `klt_reconstruct` | C | detectada | `test_signals_discrete_transforms.py::test_klt_recovers_known_variances` |
| `discrete_transforms` | `klt_transform` | C | detectada | `test_signals_discrete_transforms.py::test_klt_recovers_known_variances` |
| `discrete_transforms` | `qmf_analysis` | C | detectada | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |
| `discrete_transforms` | `qmf_synthesis` | C | detectada | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |
| `discrete_transforms` | `reconstruction_max_abs_error` | C | detectada | `test_signals_ui_engine_helpers.py::test_reconstruction_max_abs_error` |
| `discrete_transforms` | `wavelet_dwt` | C | salida | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |
| `discrete_transforms` | `wavelet_idwt` | C | detectada | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |

## 9. Procesos, detección, estimación y adaptativo

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `stochastic_processes` | `covariance_properties` | B | detectada | `test_signals_oracle_estimation.py::test_processes` |
| `stochastic_processes` | `ergodicity_report` | B | detectada | `test_signals_oracle_estimation.py::test_processes` |
| `stochastic_processes` | `estimate_autocorrelation` | C | detectada | `test_signals_stochastic_processes.py::test_autocorrelation_estimators_match_definition` |
| `stochastic_processes` | `estimate_cross_correlation` | C | detectada | `test_signals_stochastic_processes.py::test_cross_correlation_peak_at_delay` |
| `stochastic_processes` | `generate_ar1_process` | B | detectada | `test_signals_monte_carlo_theory.py::test_ar1_variance_and_lag1_correlation` |
| `stochastic_processes` | `generate_arma_process` | B | detectada | `test_signals_monte_carlo_theory.py::test_ma_and_arma_variance` |
| `stochastic_processes` | `generate_ma_process` | B | detectada | `test_signals_monte_carlo_theory.py::test_ma_and_arma_variance` |
| `stochastic_processes` | `output_psd_from_filter` | B | detectada | `test_signals_oracle_estimation.py::test_processes` |
| `stochastic_processes` | `stochastic_scene_ar1` | C | detectada | `test_signals_edge_dimensions.py::test_procesos__ventana` |
| `stochastic_processes` | `symmetric_eigen_decomposition` | B | detectada | `test_signals_stochastic_processes.py::test_symmetric_eigen_decomposition_vs_numpy` |
| `stochastic_processes` | `theoretical_autocorrelation_ar1` | C | detectada | `test_signals_edge_dimensions.py::test_procesos__polos` |
| `stochastic_processes` | `theoretical_psd_ar1` | C | detectada | `test_signals_edge_dimensions.py::test_procesos__nyquist` |
| `stochastic_processes` | `theoretical_psd_arma` | B | detectada | `test_signals_oracle_estimation.py::test_processes` |
| `stochastic_processes` | `theoretical_psd_ma` | C | detectada | `test_signals_stochastic_processes.py::test_ma_arma_psd_parseval_and_sample_variance` |
| `stochastic_processes` | `toeplitz_covariance_matrix` | C | detectada | `test_signals_stochastic_processes.py::test_toeplitz_and_psd_properties` |
| `empirical_distribution` | `gaussian_pdf` | B | detectada | `test_signals_oracle_dsp_misc.py::test_histograms_and_equalisation` |
| `empirical_distribution` | `histogram_density` | B | detectada | `test_signals_oracle_dsp_misc.py::test_histograms_and_equalisation` |
| `empirical_distribution` | `histogram_equalization` | A | equivalente | `test_signals_exam_group_delay_detection.py::test_es178_unr_cs474_ecualizacion_de_histograma_3x3` |
| `error_surface` | `autocorrelation_mse_statistics` | A | detectada | `test_signals_exam_group_delay_detection.py::test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` |
| `error_surface` | `error_surface_contours` | C | detectada | `test_signals_curve_renderers.py::test_error_surface_contours_satisfy_cost_identity` |
| `error_surface` | `sample_mse_statistics` | C | detectada | `test_signals_curve_renderers.py::test_sample_statistics_minimum_is_the_empirical_wiener_filter` |
| `error_surface` | `wiener_cost` | C | detectada | `test_signals_curve_renderers.py::test_error_surface_contours_satisfy_cost_identity` |
| `wiener_filtering` | `design_wiener_filter` | B | detectada | `test_signals_oracle_estimation.py::test_wiener_causal_and_centred` |
| `wiener_filtering` | `design_wiener_from_correlations` | C | detectada | `test_signals_wiener_filtering.py::test_wiener_empirical_matches_theory` |
| `wiener_filtering` | `design_wiener_noncausal` | B | detectada | `test_signals_oracle_core_math.py::test_noncausal_wiener_recovers_a_two_sided_filter` |
| `wiener_filtering` | `design_wiener_predictor` | C | detectada | `test_signals_wiener_filtering.py::test_wiener_predictor_ar1` |
| `wiener_filtering` | `wiener_denoise_spectral` | C | detectada | `test_signals_wiener_filtering.py::test_wiener_spectral_gain_and_denoise` |
| `wiener_filtering` | `wiener_mmse_theory_from_correlations` | C | salida | `test_signals_wiener_filtering.py::test_wiener_empirical_matches_theory` |
| `wiener_filtering` | `wiener_noise_cancellation` | C | detectada | `test_signals_wiener_filtering.py::test_wiener_noise_cancellation` |
| `wiener_filtering` | `wiener_spectral_gain` | C | detectada | `test_signals_wiener_filtering.py::test_wiener_spectral_gain_and_denoise` |
| `adaptive_filtering` | `adaptive_noise_cancellation` | B | detectada | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `adaptive_system_identification` | B | detectada | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `coefficient_misalignment` | B | detectada | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `estimate_convergence_time` | C | detectada | `test_signals_adaptive_filtering.py::test_learning_curve_and_convergence_time` |
| `adaptive_filtering` | `learning_curve_mse` | B | detectada | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `lms_filter` | C | detectada | `test_signals_adaptive_filtering.py::test_lms_nlms_identify_and_converge_to_wiener` |
| `adaptive_filtering` | `lms_misadjustment` | C | detectada | `test_signals_adaptive_filtering.py::test_stability_bounds_and_misadjustment_theory` |
| `adaptive_filtering` | `lms_stability_bound` | B | detectada | `test_signals_edge_dimensions.py::test_adaptativo__mal_condicionado` |
| `adaptive_filtering` | `nlms_misadjustment` | C | detectada | `test_signals_adaptive_filtering.py::test_stability_bounds_and_misadjustment_theory` |
| `adaptive_filtering` | `rls_filter` | C | detectada | `test_signals_adaptive_filtering.py::test_rls_matches_least_squares_and_tracks` |
| `adaptive_filtering` | `steady_state_mse` | B | detectada | `test_signals_ui_engine_helpers.py::test_steady_state_mse` |
| `signal_detection` | `binary_known_signal_detector` | C | detectada | `test_signals_detection_densities.py::test_areas_match_a_monte_carlo_of_the_detector` |
| `signal_detection` | `binary_performance_analytic` | C | detectada | `test_signals_detection_densities.py::test_laws_and_areas_match_integration` |
| `signal_detection` | `binary_performance_colored` | C | detectada | `test_signals_signal_detection.py::test_colored_noise_whitening` |
| `signal_detection` | `binary_performance_ml` | A | detectada | `test_signals_exam_group_delay_detection.py::test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` |
| `signal_detection` | `binary_statistic_densities` | A | detectada | `test_signals_exam_group_delay_detection.py::test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` |
| `signal_detection` | `chi2_survival` | C | detectada | `test_signals_signal_detection.py::test_energy_detector_against_chi2_values` |
| `signal_detection` | `cholesky_decomposition` | B | detectada | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `signal_detection` | `energy_detector_performance` | C | detectada | `test_signals_signal_detection.py::test_energy_detector_against_chi2_values` |
| `signal_detection` | `mary_detector` | C | salida | `test_signals_signal_detection.py::test_mary_detector_and_union_bound` |
| `signal_detection` | `q_inverse` | C | detectada | `test_signals_edge_dimensions.py::test_deteccion__ber_baja` |
| `signal_detection` | `roc_binary` | C | detectada | `test_signals_curve_renderers.py::test_roc_curve_matches_q_function_oracle` |
| `signal_detection` | `simulate_detection_mc` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_binary_detection_is_calibrated_across_200_seeds` |
| `signal_detection` | `union_bound_error_mary` | C | detectada | `test_signals_signal_detection.py::test_mary_detector_and_union_bound` |
| `signal_detection` | `whiten_colored_signal` | C | salida | `test_signals_signal_detection.py::test_colored_noise_whitening` |
| `parameter_estimation` | `amplitude_estimation_mc` | C | detectada | `test_signals_curve_renderers.py::test_estimator_variance_tracks_crb` |
| `parameter_estimation` | `crlb_amplitude` | C | detectada | `test_signals_curve_renderers.py::test_estimator_variance_tracks_crb` |
| `parameter_estimation` | `crlb_frequency` | C | detectada | `test_signals_oracle_estimation.py::test_bounds_and_amplitude` |
| `parameter_estimation` | `estimate_amplitude_map` | C | detectada | `test_signals_parameter_estimation.py::test_amplitude_ml_mc_matches_crlb` |
| `parameter_estimation` | `estimate_amplitude_ml` | C | detectada | `test_signals_oracle_estimation.py::test_bounds_and_amplitude` |
| `parameter_estimation` | `estimate_ar_burg` | C | detectada | `test_signals_parameter_estimation.py::test_ar_estimators_agree_on_ar1_and_ar2` |
| `parameter_estimation` | `estimate_ar_covariance` | C | detectada | `test_signals_parameter_estimation.py::test_ar_estimators_agree_on_ar1_and_ar2` |
| `parameter_estimation` | `estimate_ar_yule_walker` | B | salida | `test_signals_oracle_outputs.py::test_yule_walker_solves_the_normal_equations` |
| `parameter_estimation` | `estimate_channel_ls` | B | detectada | `test_signals_oracle_estimation.py::test_channel_ls_and_mmse` |
| `parameter_estimation` | `estimate_channel_mmse` | B | detectada | `test_signals_oracle_estimation.py::test_channel_ls_and_mmse` |
| `parameter_estimation` | `estimate_delay_ml` | C | detectada | `test_signals_oracle_estimation.py::test_delay_estimate_and_its_bound` |
| `parameter_estimation` | `estimate_doppler_shift` | C | detectada | `test_signals_parameter_estimation.py::test_doppler_shift_is_frequency_offset` |
| `parameter_estimation` | `estimate_frequency_ml` | C | detectada | `test_signals_edge_dimensions.py::test_estimacion__nyquist` |
| `parameter_estimation` | `estimate_quadrature_ls` | B | detectada | `test_signals_oracle_estimation.py::test_quadrature_estimate_and_bounds` |
| `parameter_estimation` | `estimator_mc` | B | detectada | `test_signals_monte_carlo_theory.py::test_estimator_mc_on_the_sample_mean` |
| `parameter_estimation` | `levinson_durbin` | A | detectada | `test_signals_exam_global2.py::test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion` |
| `parameter_estimation` | `matrix_inverse` | B | detectada | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `parameter_estimation` | `noise_sigma_for_snr_db` | B | detectada | `test_signals_ui_engine_helpers.py::test_noise_sigma_reproduces_snr` |
| `parameter_estimation` | `solve_linear_system` | B | detectada | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `measurement_uncertainty` | `ResidualBudget.summary` | C | salida | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `UncertaintyBudget.random_half_width` | C | detectada | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `UncertaintyBudget.summary` | C | salida | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `binomial_two_sided_p` | C | detectada | `test_signals_measurement_uncertainty.py::test_binomial_two_sided_matches_scipy` |
| `measurement_uncertainty` | `budget_from_counts` | C | detectada | `test_signals_experiment_record.py::test_record_carries_acquisition_and_uncertainty` |
| `measurement_uncertainty` | `budget_from_residuals` | C | detectada | `test_signals_measurement_uncertainty.py::test_residual_budget_separates_noise_from_model_error` |
| `measurement_uncertainty` | `budget_from_samples` | C | detectada | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `chi2_sf` | C | detectada | `test_signals_measurement_uncertainty.py::test_chi2_sf_matches_scipy` |
| `measurement_uncertainty` | `regularized_beta` | C | detectada | `test_signals_measurement_uncertainty.py::test_regularized_beta_matches_scipy` |
| `measurement_uncertainty` | `regularized_gamma_q` | C | detectada | `test_signals_measurement_uncertainty.py::test_regularized_gamma_matches_scipy` |
| `measurement_uncertainty` | `student_t_quantile` | C | salida | `test_signals_measurement_uncertainty.py::test_student_t_matches_scipy` |
| `measurement_uncertainty` | `student_t_sf2` | C | detectada | `test_signals_measurement_uncertainty.py::test_student_t_matches_scipy` |
| `gaussian_q` | `q_func` | C | salida | `test_signals_boundary_precision.py::test_q_function_within_one_ulp` |

## 10. Modulación y comunicaciones digitales

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `modulation` | `allocate_fdm_carriers` | C | detectada | `test_signals_system_operators.py::test_fdm_spacing_and_allocation` |
| `modulation` | `check_fdm_spectral_overlap` | A | detectada | `test_signals_exam_tanda1.py::test_es62_final_2023q1_muestreo_banda_5b` |
| `modulation` | `demodulate_am` | B | detectada | `test_signals_oracle_comms_rf.py::test_am_round_trip` |
| `modulation` | `fdm_band_layout` | C | detectada | `test_signals_ui_dataflow_audit.py::test_fdm_band_layout_and_evaluation_rate` |
| `modulation` | `fdm_dsb_sampling_check` | A | detectada | `test_signals_exam_tanda1.py::test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas` |
| `modulation` | `fdm_evaluation_rate_hz` | C | detectada | `test_signals_ui_dataflow_audit.py::test_fdm_band_layout_and_evaluation_rate` |
| `modulation` | `fdm_guard_bands_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` |
| `modulation` | `fdm_min_carrier_spacing_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` |
| `modulation` | `fdm_min_sampling_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `modulation` | `fdm_occupied_band` | C | detectada | `test_signals_widget_label_inversion.py::test_fdm_bands_and_overlap_follow_engine` |
| `modulation` | `fdm_total_bandwidth_hz` | A | detectada | `test_signals_exam_tanda1.py::test_es62_final_2023q1_muestreo_banda_5b` |
| `modulation` | `modulate_am` | B | detectada | `test_signals_oracle_comms_rf.py::test_am_round_trip` |
| `modulation` | `pack_fdm_channels` | A | detectada | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `modulation` | `sampled_spectrum_period_hz` | A | salida | `test_signals_exam_tanda1.py::test_es62_final_2023q1_muestreo_banda_5b` |
| `modulation` | `tdm_demultiplex` | C | detectada | `test_signals_trs.py::test_tdm_multiplex_roundtrip_and_rates` |
| `modulation` | `tdm_multiplex` | C | detectada | `test_signals_edge_dimensions.py::test_modulacion__corta` |
| `trs_analog` | `analyze_am_modulation` | C | detectada | `test_signals_trs.py::test_am_analysis_and_waveforms` |
| `trs_analog` | `analyze_fm_modulation` | C | detectada | `test_signals_exhaustive_audit.py::test_trs_telecom_modules` |
| `trs_analog` | `bessel_j` | C | detectada | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_analog` | `demodulate_fm_signal` | C | detectada | `test_signals_trs.py::test_fm_demodulate_recovers_tone` |
| `trs_analog` | `generate_am_dsb_lc` | C | detectada | `test_signals_oracle_comms_rf.py::test_analog_modulations` |
| `trs_analog` | `generate_am_dsb_sc` | C | detectada | `test_signals_oracle_comms_rf.py::test_analog_modulations` |
| `trs_analog` | `generate_fm_signal` | C | detectada | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_analog` | `generate_ssb` | C | detectada | `test_signals_audit_fixes.py::test_generate_ssb_rejects_unknown_sideband` |
| `trs_analog` | `snr_post_detection_am` | C | detectada | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_analog` | `snr_post_detection_fm` | C | detectada | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_digital` | `ber_square_qam` | C | equivalente | `test_signals_certified_rounding.py::test_ber_is_correctly_rounded_from_the_exact_db_definition` |
| `trs_digital` | `bits_per_symbol_by_name` | C | salida | `test_signals_ui_engine_helpers.py::test_theoretical_ber_by_name_and_bits` |
| `trs_digital` | `compute_ber` | B | detectada | `test_signals_edge_dimensions.py::test_modulacion__ber_baja` |
| `trs_digital` | `compute_ber_curve` | C | salida | `test_signals_oracle_outputs.py::test_ber_curve_is_one_value_per_point` |
| `trs_digital` | `compute_line_code_psd` | B | detectada | `test_signals_oracle_comms_rf.py::test_line_codes_and_their_spectra` |
| `trs_digital` | `compute_line_code_psd_result` | B | detectada | `test_signals_oracle_comms_rf.py::test_line_codes_and_their_spectra` |
| `trs_digital` | `es_n0_db_from_eb_n0` | B | salida | `test_signals_ui_engine_helpers.py::test_es_n0_from_eb_n0` |
| `trs_digital` | `generate_eye_diagram_traces` | C | detectada | `test_signals_exhaustive_audit.py::test_trs_telecom_modules` |
| `trs_digital` | `generate_line_code_waveform` | B | detectada | `test_signals_oracle_comms_rf.py::test_line_codes_and_their_spectra` |
| `trs_digital` | `get_constellation_ideal_points` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_noisy_constellation_noise_variance_for_other_constellations` |
| `trs_digital` | `raised_cosine_bandwidth` | C | detectada | `test_signals_ui_engine_helpers.py::test_raised_cosine_bandwidth` |
| `trs_digital` | `raised_cosine_pulse` | C | salida | `test_signals_boundary_precision.py::test_raised_cosine_pulses_within_one_ulp` |
| `trs_digital` | `root_raised_cosine_pulse` | C | salida | `test_signals_boundary_precision.py::test_raised_cosine_pulses_within_one_ulp` |
| `trs_digital` | `shannon_spectral_efficiency` | C | detectada | `test_signals_boundary_precision.py::test_shannon_spectral_efficiency_within_one_ulp` |
| `trs_digital` | `simulate_noisy_constellation` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_noisy_constellation_noise_variance_for_other_constellations` |
| `trs_digital` | `theoretical_ber_by_name` | C | detectada | `test_signals_ui_engine_helpers.py::test_theoretical_ber_by_name_and_bits` |
| `advanced_constellations` | `constellation_decision_boundaries` | C | detectada | `test_signals_oracle_sensitivity.py::test_apsk_inner_ring_and_rectangular_boundaries` |
| `advanced_constellations` | `generate_apsk16_points` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_16apsk_ser_and_ber_inside_the_grid_oracle_interval` |
| `advanced_constellations` | `generate_qam256_points` | B | salida | `test_signals_monte_carlo_impairments_theory.py::test_gaussian_phase_jitter_on_16qam_inside_the_interval` |
| `advanced_constellations` | `get_gray_code_table` | C | detectada | `test_signals_lab_boundaries.py::test_qam256_and_gray_table_come_from_comms` |
| `eye_diagram_persistence` | `EyePersistenceData.eye_height_fraction_of_polar_ideal` | C | detectada | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.eye_width_fraction` | C | detectada | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_pp_seconds` | C | detectada | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_pp_ui` | C | detectada | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_rms_seconds` | C | detectada | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_rms_ui` | C | detectada | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `generate_eye_persistence` | C | detectada | `test_signals_trs_advanced.py::test_eye_persistence_generation_and_metrics` |
| `eye_diagram_persistence` | `get_standard_eye_mask` | C | detectada | `test_signals_trs_advanced.py::test_eye_persistence_generation_and_metrics` |
| `dtmf` | `closest_key_tone_pair` | A | detectada | `test_signals_exam_practice_cases.py::test_es32_p5_par_de_tonos_mas_proximo_frente_al_lobulo_del_triangulo` |
| `dtmf` | `detect_dtmf_key` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_dtmf_generation_and_detection_all_keys` |
| `dtmf` | `generate_dtmf_tone` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_dtmf_generation_and_detection_all_keys` |
| `dtmf_sequences` | `DTMFSequenceDialer.dial_sequence` | B | detectada | `test_signals_monte_carlo_theory.py::test_dtmf_dial_noise_power_matches_the_snr` |
| `dtmf_sequences` | `DTMFStreamDecoder.decode_stream` | C | detectada | `test_signals_audio_lab.py::test_dtmf_dialing_and_streaming_decoder` |

## 11. Codificación de canal

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `block_codes` | `HammingCode.k` | A | detectada | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `block_codes` | `HammingCode.n` | A | detectada | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `block_codes` | `block_deinterleave` | C | detectada | `test_signals_channel_coding.py::test_block_interleaver_inverse` |
| `block_codes` | `block_interleave` | C | detectada | `test_signals_channel_coding.py::test_block_interleaver_inverse` |
| `block_codes` | `hamming_decode` | C | detectada | `test_signals_channel_coding.py::test_hamming_exhaustive_single_error` |
| `block_codes` | `hamming_encode` | C | detectada | `test_signals_channel_coding.py::test_hamming_exhaustive_single_error` |
| `convolutional_codes` | `convolutional_encode` | C | equivalente | `test_signals_channel_coding.py::test_viterbi_soft_awgn` |
| `convolutional_codes` | `viterbi_decode` | C | detectada | `test_signals_channel_coding.py::test_viterbi_soft_awgn` |
| `turbo_codes` | `llr_bpsk` | C | detectada | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `turbo_codes` | `turbo_decode` | C | detectada | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `turbo_codes` | `turbo_encode` | C | salida | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `turbo_codes` | `turbo_interleaver` | C | salida | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `ldpc_codes` | `construct_ldpc_code` | C | detectada | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `ldpc_codes` | `ldpc_decode_bp` | C | detectada | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `ldpc_codes` | `ldpc_encode` | C | detectada | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `ldpc_codes` | `ldpc_syndrome` | C | detectada | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `polar_codes` | `polar_encode` | B | detectada | `test_signals_oracle_core_math.py::test_polar_code_against_generator_matrix` |
| `polar_codes` | `polar_frozen_set` | B | salida | `test_signals_oracle_core_math.py::test_polar_code_against_generator_matrix` |
| `polar_codes` | `polar_sc_decode` | B | detectada | `test_signals_oracle_core_math.py::test_polar_code_against_generator_matrix` |

## 12. Canal, multiportadora, sincronización y arrays

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `channel_impairments` | `apply_channel_impairments` | C | detectada | `test_signals_trs_advanced.py::test_channel_impairments_simulation` |
| `channel_impairments` | `calculate_evm_mer` | C | detectada | `test_signals_oracle_sensitivity.py::test_evm_mer_by_hand` |
| `monte_carlo_ber` | `simulate_monte_carlo_ber` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_gaussian_phase_jitter_on_16qam_inside_the_interval` |
| `monte_carlo_ber` | `wilson_score_interval` | C | detectada | `test_signals_measurement_uncertainty.py::test_count_budget_reuses_wilson_and_exact_test` |
| `ofdm_modulation` | `apply_cfo` | C | detectada | `test_signals_ofdm_modulation.py::test_ofdm_cfo_cp_estimator_and_correction` |
| `ofdm_modulation` | `apply_multipath_channel` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_chain_with_short_cp_matches_an_independent_linear_model` |
| `ofdm_modulation` | `channel_frequency_response` | C | detectada | `test_signals_ofdm_modulation.py::test_ofdm_roundtrip_and_multipath_within_cp` |
| `ofdm_modulation` | `constellation_points` | B | salida | `test_signals_monte_carlo_impairments_theory.py::test_gaussian_phase_jitter_on_16qam_inside_the_interval` |
| `ofdm_modulation` | `correct_cfo` | C | salida | `test_signals_ofdm_modulation.py::test_ofdm_cfo_cp_estimator_and_correction` |
| `ofdm_modulation` | `equalize_symbol` | C | detectada | `test_signals_edge_dimensions.py::test_ofdm__mal_condicionado` |
| `ofdm_modulation` | `estimate_channel_ls_pilots` | B | equivalente | `test_signals_monte_carlo_impairments_theory.py::test_pilot_ls_estimator_follows_the_model_used_by_the_oracle` |
| `ofdm_modulation` | `estimate_ofdm_cfo_cp` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_cp_cfo_estimator_variance_matches_its_first_order_theory` |
| `ofdm_modulation` | `ofdm_clip` | C | detectada | `test_signals_ofdm_modulation.py::test_papr_analytic_extremes_and_clipping` |
| `ofdm_modulation` | `ofdm_demodulate` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_chain_with_short_cp_matches_an_independent_linear_model` |
| `ofdm_modulation` | `ofdm_modulate` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_chain_with_short_cp_matches_an_independent_linear_model` |
| `ofdm_modulation` | `papr_db` | C | detectada | `test_signals_ofdm_modulation.py::test_papr_analytic_extremes_and_clipping` |
| `ofdm_modulation` | `simulate_ofdm_ber` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_multipath_without_equalisation_inside_the_exact_interval` |
| `mimo_communications` | `alamouti_decode` | C | detectada | `test_signals_mimo_communications.py::test_alamouti_exact_noiseless` |
| `mimo_communications` | `alamouti_decode_2x2` | C | detectada | `test_signals_mimo_communications.py::test_alamouti_exact_noiseless` |
| `mimo_communications` | `alamouti_encode` | C | salida | `test_signals_mimo_communications.py::test_alamouti_exact_noiseless` |
| `mimo_communications` | `complex_matrix_inverse` | B | equivalente | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `mimo_communications` | `generate_rayleigh_channel` | B | detectada | `test_signals_monte_carlo_theory.py::test_rayleigh_channel_has_unit_mean_power` |
| `mimo_communications` | `gram_matrix` | C | salida | `test_signals_mimo_communications.py::test_rayleigh_channel_seeded_and_gram_psd` |
| `mimo_communications` | `hermitian` | B | detectada | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `mimo_communications` | `matmul` | C | detectada | `test_signals_mimo_communications.py::test_precoders_power_and_zf_identity` |
| `mimo_communications` | `mimo_capacity` | B | detectada | `test_signals_mimo_communications.py::test_singular_values_and_capacity_vs_numpy` |
| `mimo_communications` | `mimo_capacity_waterfilling` | B | detectada | `test_signals_mimo_communications.py::test_singular_values_and_capacity_vs_numpy` |
| `mimo_communications` | `mrc_combine` | C | detectada | `test_signals_mimo_communications.py::test_mrc_combine_exact` |
| `mimo_communications` | `precoder_mmse` | B | detectada | `test_signals_oracle_estimation.py::test_mimo_linear_algebra_precoders_and_capacity` |
| `mimo_communications` | `precoder_mrt` | B | equivalente | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `mimo_communications` | `precoder_zf` | C | salida | `test_signals_edge_dimensions.py::test_mimo__mal_condicionado` |
| `mimo_communications` | `simulate_diversity_ber` | C | detectada | `test_signals_mimo_communications.py::test_diversity_ber_ordering` |
| `mimo_communications` | `singular_values_squared` | B | detectada | `test_signals_mimo_communications.py::test_singular_values_and_capacity_vs_numpy` |
| `carrier_symbol_synchronization` | `estimate_cfo_kay` | B | detectada | `test_signals_carrier_symbol_synchronization.py::test_kay_cfo_estimator_accuracy` |
| `carrier_symbol_synchronization` | `estimate_timing_offset_ml` | C | detectada | `test_signals_carrier_symbol_synchronization.py::test_timing_ml_finds_offset_and_symbols` |
| `carrier_symbol_synchronization` | `extract_symbols_at_timing` | C | detectada | `test_signals_carrier_symbol_synchronization.py::test_timing_ml_finds_offset_and_symbols` |
| `carrier_symbol_synchronization` | `gardner_error` | C | detectada | `test_signals_carrier_symbol_synchronization.py::test_gardner_error_zero_crossing_and_recovery` |
| `carrier_symbol_synchronization` | `gardner_timing_recovery` | C | detectada | `test_signals_carrier_symbol_synchronization.py::test_gardner_error_zero_crossing_and_recovery` |
| `carrier_symbol_synchronization` | `rrc_pulse_train` | B | detectada | `test_signals_carrier_symbol_synchronization.py::test_kay_cfo_estimator_accuracy` |
| `carrier_symbol_synchronization` | `simulate_pll` | B | detectada | `test_signals_carrier_symbol_synchronization.py::test_pll_locks_to_cfo` |
| `sensor_array_processing` | `apply_array_delays` | C | detectada | `test_signals_sensor_array_processing.py::test_das_beamform_at_true_angle_reconstructs` |
| `sensor_array_processing` | `array_response` | B | detectada | `test_signals_oracle_estimation.py::test_array_response_and_delays` |
| `sensor_array_processing` | `delay_and_sum_beamform` | B | detectada | `test_signals_oracle_estimation.py::test_direction_of_arrival_power_and_mvdr` |
| `sensor_array_processing` | `direction_vector` | B | salida | `test_signals_oracle_core_math.py::test_direction_expression_and_knots` |
| `sensor_array_processing` | `estimate_delay_between_sensors` | B | detectada | `test_signals_oracle_estimation.py::test_array_response_and_delays` |
| `sensor_array_processing` | `estimate_direction_of_arrival` | B | detectada | `test_signals_oracle_estimation.py::test_direction_of_arrival_power_and_mvdr` |
| `sensor_array_processing` | `kalman_track` | C | detectada | `test_signals_sensor_array_processing.py::test_kalman_track_beats_raw_measurements` |
| `sensor_array_processing` | `localize_source_tdoa` | C | detectada | `test_signals_sensor_array_processing.py::test_delay_between_sensors_and_tdoa_localization` |
| `sensor_array_processing` | `mvdr_beamformer` | B | equivalente | `test_signals_oracle_estimation.py::test_direction_of_arrival_power_and_mvdr` |
| `sensor_array_processing` | `range_from_roundtrip_delay` | C | detectada | `test_signals_sensor_array_processing.py::test_delay_between_sensors_and_tdoa_localization` |
| `sensor_array_processing` | `steering_vector` | B | detectada | `test_signals_oracle_estimation.py::test_array_response_and_delays` |
| `radar_doppler` | `doppler_shift_hz` | A | detectada | `test_signals_exam_acceptance.py::test_es23_exam_segon_parcial_2024_radar_doppler_velocity` |
| `radar_doppler` | `radial_velocity_from_doppler` | A | detectada | `test_signals_exam_acceptance.py::test_es23_exam_segon_parcial_2024_radar_doppler_velocity` |
| `trs_noise_link` | `StageNoise.equivalent_temp_at` | C | salida | `test_signals_certified_rounding.py::test_friis_and_fspl_are_correctly_rounded` |
| `trs_noise_link` | `StageNoise.equivalent_temp_k` | C | salida | `test_signals_oracle_core_math.py::test_stage_noise` |
| `trs_noise_link` | `StageNoise.gain_linear` | C | detectada | `test_signals_certified_rounding.py::test_friis_and_fspl_are_correctly_rounded` |
| `trs_noise_link` | `StageNoise.is_passive_attenuator` | C | salida | `test_signals_certified_rounding.py::test_passive_attenuator_decision_is_exact` |
| `trs_noise_link` | `StageNoise.noise_factor` | C | salida | `test_signals_oracle_core_math.py::test_stage_noise` |
| `trs_noise_link` | `StageNoise.noise_factor_at` | C | salida | `test_signals_certified_rounding.py::test_friis_and_fspl_are_correctly_rounded` |
| `trs_noise_link` | `compute_free_space_path_loss` | C | salida | `test_signals_boundary_precision.py::test_fspl_and_friis_within_one_ulp` |
| `trs_noise_link` | `compute_friis_cascade` | C | salida | `test_signals_audit_fixes.py::test_friis_passive_stage_honors_reference_temperature` |
| `trs_noise_link` | `compute_link_budget` | C | detectada | `test_signals_boundary_precision.py::test_link_budget_receiver_temperature_has_no_cancellation` |

## 13. RF y líneas

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `transmission_lines` | `calculate_insertion_loss_db` | B | detectada | `test_signals_lab_boundaries.py::test_lumped_and_line_two_ports_and_insertion_loss` |
| `transmission_lines` | `calculate_mismatch_loss_db` | C | salida | `test_signals_boundary_precision.py::test_vswr_return_and_mismatch_loss_within_one_ulp` |
| `transmission_lines` | `calculate_propagation_constant` | B | detectada | `test_signals_oracle_comms_rf.py::test_lines_and_networks` |
| `transmission_lines` | `calculate_return_loss_db` | C | detectada | `test_signals_boundary_precision.py::test_vswr_return_and_mismatch_loss_within_one_ulp` |
| `transmission_lines` | `calculate_return_loss_db_from_load` | C | salida | `test_signals_boundary_precision.py::test_total_reflection_is_decided_on_the_exact_gamma` |
| `transmission_lines` | `calculate_vswr` | C | salida | `test_signals_boundary_precision.py::test_vswr_return_and_mismatch_loss_within_one_ulp` |
| `transmission_lines` | `calculate_vswr_from_load` | C | salida | `test_signals_boundary_precision.py::test_total_reflection_is_decided_on_the_exact_gamma` |
| `transmission_lines` | `calculate_wavelength` | C | salida | `test_signals_certified_rounding.py::test_rf_adapters_are_correctly_rounded` |
| `transmission_lines` | `fractional_bandwidth_pct` | B | salida | `test_signals_ui_engine_helpers.py::test_rf_display_quantities` |
| `transmission_lines` | `impedance_from_normalized` | C | salida | `test_signals_lab_boundaries.py::test_rf_wavelength_beta_and_normalisation` |
| `transmission_lines` | `input_impedance_line` | B | detectada | `test_signals_lab_boundaries.py::test_rf_input_impedance_and_rotation_delegate` |
| `transmission_lines` | `load_reflection_coefficient` | C | salida | `test_signals_boundary_precision.py::test_reflection_coefficient_within_one_ulp` |
| `transmission_lines` | `load_reflection_summary` | B | detectada | `test_signals_widget_engine_moves.py::test_reflection_summary_closed_form` |
| `transmission_lines` | `normalized_impedance` | C | salida | `test_signals_certified_rounding.py::test_rf_adapters_are_correctly_rounded` |
| `transmission_lines` | `phase_velocity_from_velocity_factor` | B | detectada | `test_signals_ui_engine_helpers.py::test_rf_display_quantities` |
| `transmission_lines` | `reflection_at_distance` | B | salida | `test_signals_lab_boundaries.py::test_rf_input_impedance_and_rotation_delegate` |
| `transmission_lines` | `reflection_polar_deg` | B | salida | `test_signals_ui_engine_helpers.py::test_rf_display_quantities` |
| `transmission_lines` | `solve_double_stub_matching` | C | equivalente | `test_signals_certified_two_port.py::test_matching_bands_are_gone` |
| `transmission_lines` | `solve_single_stub_matching` | B | equivalente | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |
| `s_parameters` | `SMatrix.delta` | A | salida | `test_signals_exam_global2.py::test_es138_berkeley_sp21_p2_clasificacion` |
| `s_parameters` | `SMatrix.forward_gain_db` | C | salida | `test_signals_lab_boundaries.py::test_rf_sentinels_removed` |
| `s_parameters` | `SMatrix.insertion_loss_db` | C | salida | `test_f8p3_rf.py::test_p3035_margins_battery` |
| `s_parameters` | `SMatrix.is_lossless` | B | detectada | `test_signals_certified_two_port.py::test_tolerance_predicates_decide_on_exact_values` |
| `s_parameters` | `SMatrix.is_reciprocal` | B | detectada | `test_signals_certified_two_port.py::test_exact_zeros_and_singularities` |
| `s_parameters` | `SMatrix.is_symmetric` | B | detectada | `test_signals_certified_two_port.py::test_exact_zeros_and_singularities` |
| `s_parameters` | `SMatrix.mixed_reference` | C | detectada | `test_signals_lab_boundaries.py::test_stub_sweep_is_a_true_two_port_with_load_reference` |
| `s_parameters` | `SMatrix.renormalized` | A | salida | `test_signals_rf_official_validation.py::test_steer_pad_design_20db_75ohm_canonical` |
| `s_parameters` | `SMatrix.return_loss_port1_db` | C | salida | `test_signals_rf_touchstone.py::test_s_matrix_properties_and_attenuator` |
| `s_parameters` | `SMatrix.return_loss_port2_db` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `s_parameters` | `SMatrix.stability_k_factor` | B | salida | `test_signals_certified_two_port.py::test_smatrix_scalars_are_correctly_rounded` |
| `s_parameters` | `SMatrix.vswr_port1` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `s_parameters` | `SMatrix.vswr_port2` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `s_parameters` | `abcd_to_s` | B | salida | `test_signals_boundary_precision.py::test_abcd_to_s_does_not_reject_a_non_singular_network_by_float_cancellation` |
| `s_parameters` | `cascade_abcd` | B | salida | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `cascade_s_matrices` | B | salida | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `design_pi_attenuator` | A | salida | `test_signals_rf_official_validation.py::test_lessons_in_electric_circuits_pi_table_50ohm` |
| `s_parameters` | `design_t_attenuator` | A | salida | `test_signals_rf_official_validation.py::test_steer_pad_design_20db_75ohm_signals_adapter` |
| `s_parameters` | `s_matrix_attenuator` | B | detectada | `test_signals_certified_two_port.py::test_extreme_loss_does_not_overflow` |
| `s_parameters` | `s_matrix_series_z` | B | detectada | `test_signals_lab_boundaries.py::test_lumped_and_line_two_ports_and_insertion_loss` |
| `s_parameters` | `s_matrix_shunt_y` | B | detectada | `test_signals_lab_boundaries.py::test_lumped_and_line_two_ports_and_insertion_loss` |
| `s_parameters` | `s_matrix_stub` | B | equivalente | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |
| `s_parameters` | `s_matrix_transmission_line` | B | detectada | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |
| `s_parameters` | `s_to_abcd` | B | salida | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `s_to_y` | B | salida | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `s_to_z` | B | salida | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `y_to_s` | B | salida | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `z_to_s` | B | salida | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `touchstone_io` | `SParameterSweep.bandwidth_below_threshold` | C | detectada | `test_signals_oracle_comms_rf.py::test_matched_network_has_no_reflection_at_the_design_frequency` |
| `touchstone_io` | `SParameterSweep.min_s11` | C | detectada | `test_signals_rf_touchstone.py::test_broadband_simulation_and_resonance` |
| `touchstone_io` | `SParameterSweep.s11_complex` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s11_db` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s11_forward_db` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s12_db` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s21_complex` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s21_db` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s22_db` | C | salida | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `export_touchstone_s2p` | C | detectada | `test_signals_lab_boundaries.py::test_touchstone_export_renormalises_instead_of_mislabelling` |
| `touchstone_io` | `parse_touchstone_s2p` | B | detectada | `test_signals_certified_touchstone_smith.py::test_reading_ma_db_is_correctly_rounded` |
| `touchstone_io` | `simulate_stub_matched_network` | B | equivalente | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |

## 14. Audio

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `audio_synthesis` | `AcousticAliasingEngine.calculate_aliases` | C | equivalente | `test_signals_audio_lab.py::test_acoustic_aliasing_engine` |
| `audio_synthesis` | `AcousticAliasingEngine.simulate_aliasing` | C | detectada | `test_signals_audio_lab.py::test_acoustic_aliasing_engine` |
| `audio_synthesis` | `AudioSynthesizer.generate_chirp` | B | detectada | `test_signals_oracle_sensitivity.py::test_generators_sample_by_sample` |
| `audio_synthesis` | `AudioSynthesizer.generate_multitone` | B | detectada | `test_signals_oracle_sensitivity.py::test_generators_sample_by_sample` |
| `audio_synthesis` | `AudioSynthesizer.generate_pink_noise` | B | detectada | `test_signals_monte_carlo_theory.py::test_pink_noise_halves_its_power_density_per_octave` |
| `audio_synthesis` | `AudioSynthesizer.generate_sine` | B | detectada | `test_signals_oracle_sensitivity.py::test_generators_sample_by_sample` |
| `audio_synthesis` | `AudioSynthesizer.generate_white_noise` | B | detectada | `test_signals_monte_carlo_theory.py::test_white_noise_is_uniform_with_variance_a2_over_3` |
| `audio_filtering` | `AudioFilterEngine.design_bandpass_biquad` | B | detectada | `test_signals_oracle_filters_audio.py::test_rbj_biquads_meet_their_defining_gains` |
| `audio_filtering` | `AudioFilterEngine.design_highpass_biquad` | B | detectada | `test_signals_oracle_filters_audio.py::test_rbj_biquads_meet_their_defining_gains` |
| `audio_filtering` | `AudioFilterEngine.design_lowpass_biquad` | B | detectada | `test_signals_oracle_filters_audio.py::test_filter_audio_equals_scipy_lfilter` |
| `audio_filtering` | `AudioFilterEngine.design_notch_biquad` | B | detectada | `test_signals_oracle_filters_audio.py::test_rbj_biquads_meet_their_defining_gains` |
| `audio_filtering` | `AudioFilterEngine.filter_audio` | B | detectada | `test_signals_oracle_filters_audio.py::test_filter_audio_equals_scipy_lfilter` |
| `audio_dither` | `AudioDitherQuantizer.quantize` | B | detectada | `test_signals_monte_carlo_impairments_theory.py::test_noise_shaping_error_is_first_difference_of_white_noise` |
| `audio_wav_io` | `WavData.summary` | C | detectada | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `audio_wav_io` | `WavEncodeReport.acquisition` | C | detectada | `test_signals_data_provenance_io.py::test_normalisation_gain_and_clipping_are_reported` |
| `audio_wav_io` | `WavEncodeReport.summary` | C | salida | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `audio_wav_io` | `duration_seconds` | C | detectada | `test_signals_oracle_filters_audio.py::test_wav_rate_and_duration` |
| `audio_wav_io` | `encode_wav` | C | detectada | `test_signals_data_provenance_io.py::test_unity_gain_round_trip_within_half_lsb` |
| `audio_wav_io` | `load_wav_bytes` | C | salida | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_wav_io` | `load_wav_file` | C | salida | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_wav_io` | `load_wav_file_with_acquisition` | C | salida | `test_signals_data_provenance_io.py::test_save_and_load_file_with_acquisition` |
| `audio_wav_io` | `load_wav_with_acquisition` | C | detectada | `test_signals_data_provenance_io.py::test_info_chunk_carries_engine_and_record` |
| `audio_wav_io` | `read_wav_info` | C | detectada | `test_signals_data_provenance_io.py::test_info_chunk_carries_engine_and_record` |
| `audio_wav_io` | `save_wav_file` | C | detectada | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_wav_io` | `validate_wav_sample_rate` | C | salida | `test_signals_oracle_filters_audio.py::test_wav_rate_and_duration` |
| `audio_wav_io` | `write_wav_bytes` | C | detectada | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_playback` | `AudioPlaybackService.play_samples` | C | detectada | `test_signals_oracle_core_math.py::test_audio_playback_reports_whether_it_could_play` |
| `audio_playback` | `AudioPlaybackService.play_wav_bytes` | C | salida | `test_signals_oracle_core_math.py::test_audio_playback_reports_whether_it_could_play` |
| `audio_playback` | `AudioPlaybackService.stop` | B | salida | `test_signals_fir_window_template.py::test_design_meets_the_template_on_an_independent_grid` |
| `sonification` | `sonify_curve` | B | sin-medir | `test_signals_sonification.py::test_pitch_follows_the_curve_and_ends_are_faded` |

## 15. Imagen y vídeo

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `jpeg_baseline` | `amplitude_bits` | C | detectada | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `code_block` | B | detectada | `test_signals_jpeg_baseline.py::test_wallace_exact_coefficient_confirmed_with_scipy` |
| `jpeg_baseline` | `decode_jpeg_gray` | B | detectada | `test_signals_jpeg_baseline.py::test_libjpeg_files_decode_in_the_engine` |
| `jpeg_baseline` | `encode_jpeg_gray` | C | detectada | `test_signals_jpeg_baseline.py::test_zero_run_longer_than_sixteen_uses_zrl` |
| `jpeg_baseline` | `entropy_code_block` | C | detectada | `test_signals_jpeg_baseline.py::test_wallace_reconstruction_and_stream_from_the_printed_coefficients` |
| `jpeg_baseline` | `huffman_codes` | C | detectada | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `magnitude_category` | C | salida | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `quantize_block` | C | detectada | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `reconstruct_block` | C | detectada | `test_signals_jpeg_baseline.py::test_wallace_reconstruction_and_stream_from_the_printed_coefficients` |
| `jpeg_baseline` | `round_half_away` | B | detectada | `test_signals_jpeg_baseline.py::test_round_half_away_regression` |
| `media_compression` | `compress_audio_dct` | B | detectada | `test_signals_media_profiles.py::test_audio_dct_profile_against_scipy_and_parseval` |
| `media_compression` | `compress_image_grayscale` | B | detectada | `test_signals_jpeg_baseline.py::test_engine_files_decode_in_libjpeg` |
| `media_compression` | `compress_video_dct` | B | detectada | `test_signals_motion_compensation.py::test_motion_compensation_beats_dpcm_on_moving_content` |
| `media_compression` | `jpeg_quantization_table` | B | detectada | `test_signals_jpeg_baseline.py::test_quantization_tables_equal_libjpeg_at_every_quality` |
| `media_compression` | `lpc_encode` | B | detectada | `test_signals_media_profiles.py::test_lpc_profile_against_solve_toeplitz` |
| `media_compression` | `lpc_synthesis` | B | detectada | `test_signals_media_profiles.py::test_lpc_profile_against_solve_toeplitz` |
| `media_compression` | `psnr_db` | B | detectada | `test_signals_motion_compensation.py::test_motion_compensation_beats_dpcm_on_moving_content` |
| `media_profiles` | `profile` | C | detectada | `test_signals_media_profiles.py::test_catalogue_is_well_formed` |
| `media_quality_metrics` | `bits_per_pixel` | B | detectada | `test_signals_jpeg_baseline.py::test_engine_files_decode_in_libjpeg` |
| `media_quality_metrics` | `bits_per_sample` | B | detectada | `test_signals_media_quality_metrics.py::test_psnr_and_rates` |
| `media_quality_metrics` | `psnr_db_8bit` | B | salida | `test_signals_media_quality_metrics.py::test_psnr_and_rates` |
| `media_quality_metrics` | `segmental_snr_db` | B | detectada | `test_signals_media_profiles.py::test_audio_dct_profile_against_scipy_and_parseval` |
| `media_quality_metrics` | `ssim` | B | detectada | `test_signals_media_quality_metrics.py::test_ssim_matches_scikit_image` |
| `motion_compensation` | `compensate` | C | detectada | `test_signals_motion_compensation.py::test_global_translation_recovers_the_vector` |
| `motion_compensation` | `estimate_motion` | B | detectada | `test_signals_motion_compensation.py::test_matches_an_independent_brute_force_search` |

## 16. Calculadoras

| Módulo | Función | Clase | Mutación | Test que la respalda |
|---|---|---|---|---|
| `calculators` | `alpha_to_delta` | A | detectada | `test_signals_exam_practice_cases.py::test_es27_p10_tolerancias_de_la_plantilla` |
| `calculators` | `da_reconstruction_compensation` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_calculators_da_compensation` |
| `calculators` | `db_calculator` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_calculators_decibels_and_pitfall` |
| `calculators` | `db_to_ratio` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_calculators_decibels_and_pitfall` |
| `calculators` | `delta_to_alpha` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_calculators_filter_tolerances_and_roundtrip` |
| `calculators` | `effective_impulse_duration` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_calculators_effective_impulse_duration` |
| `calculators` | `spectral_resolution_calculator` | C | detectada | `test_signals_calculators_dtmf_welch.py::test_calculators_spectral_resolution` |
