# SignalsLab: inventario de funciones por tipo

Generado por `tools/signals_function_inventory.py --write`; no editar a mano.

La evidencia se deduce **automáticamente** del código de los tests (qué oráculo aparece en algún test que nombra la función). Clasificar no es demostrar: una función en A, B o C está contrastada en los casos de ese test, no en todo su dominio.

| Clase | Evidencia | Funciones | % |
|---|---|---:|---:|
| A | solución oficial | 269 | 31.5 |
| B | implementación de referencia externa | 189 | 22.1 |
| C | valores o fórmulas escritos en el test | 391 | 45.7 |
| D | solo propiedades, tipos o errores | 6 | 0.7 |
| E | ningún test la nombra | 0 | 0.0 |
| | **Total** | 855 | 100 |

## Resumen por tipo

| Nº | Tipo | A | B | C | D | E | Total |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | Base y soporte | 38 | 29 | 33 | 5 | 0 | 105 |
| 2 | Señales y sistemas en tiempo | 81 | 7 | 6 | 1 | 0 | 95 |
| 3 | Fourier y espectro | 25 | 22 | 19 | 0 | 0 | 66 |
| 4 | Muestreo y cuantificación | 8 | 4 | 19 | 0 | 0 | 31 |
| 5 | Transformada Z y funciones de transferencia | 62 | 10 | 32 | 0 | 0 | 104 |
| 6 | Filtros FIR | 12 | 5 | 12 | 0 | 0 | 29 |
| 7 | Filtros IIR, precisión y coma fija | 20 | 11 | 25 | 0 | 0 | 56 |
| 8 | Multitasa y transformadas | 0 | 0 | 22 | 0 | 0 | 22 |
| 9 | Procesos, detección, estimación y adaptativo | 5 | 17 | 65 | 0 | 0 | 87 |
| 10 | Modulación y comunicaciones digitales | 9 | 7 | 43 | 0 | 0 | 59 |
| 11 | Codificación de canal | 2 | 3 | 14 | 0 | 0 | 19 |
| 12 | Canal, multiportadora, sincronización y arrays | 2 | 19 | 41 | 0 | 0 | 62 |
| 13 | RF y líneas | 4 | 27 | 28 | 0 | 0 | 59 |
| 14 | Audio | 0 | 12 | 17 | 0 | 0 | 29 |
| 15 | Imagen y vídeo | 0 | 16 | 9 | 0 | 0 | 25 |
| 16 | Calculadoras | 1 | 0 | 6 | 0 | 0 | 7 |

## 1. Base y soporte

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `model` | `Axis.end` | B | `test_signals_svg_external_consumers.py::test_negative_control_geometry_check_finds_a_moved_document` |
| `model` | `Axis.index_of` | C | `test_signals_oracle_core_math.py::test_axis_index_and_parity` |
| `model` | `Axis.points` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `model` | `Axis.start` | C | `test_e04_explainable_engineering_deep.py::test_e04_z04_performance_with_and_without_observer` |
| `model` | `Signal.absolute_sum` | A | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` |
| `model` | `Signal.affine_time` | A | `test_signals_exam_global.py::test_es133_gate_q37_q43_antisimetria_energia` |
| `model` | `Signal.asymptotic_average_power` | A | `test_signals_exam_tanda1.py::test_es45_final_2023q2_pulso_rectangular_h_y_salida` |
| `model` | `Signal.average_power` | A | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `model` | `Signal.convolve` | A | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `model` | `Signal.correlate` | A | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `model` | `Signal.energy` | A | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `model` | `Signal.energy_ratio` | A | `test_signals_exam_global.py::test_es133_gate_q37_q43_antisimetria_energia` |
| `model` | `Signal.first_time_below` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `model` | `Signal.fourier_transform_at_hz` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `model` | `Signal.fundamental_period` | A | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `model` | `Signal.inner_product` | B | `test_signals_symbolic_systems.py::test_inner_products_and_orthogonality_vs_quadrature` |
| `model` | `Signal.integral` | A | `test_signals_exam_global2.py::test_es159_kit_ws1920_a1g_y2_0` |
| `model` | `Signal.is_even` | C | `test_signals_domain_core.py::test_pulse_with_negative_origin` |
| `model` | `Signal.is_odd` | C | `test_signals_oracle_core_math.py::test_axis_index_and_parity` |
| `model` | `Signal.is_real` | B | `test_signals_exhaustive_audit.py::test_audit_phase3_complex_matched_filter_conjugation` |
| `model` | `Signal.laplace_transform_at` | A | `test_signals_exam_global.py::test_es130_gate_q13_convolucion_laplace` |
| `model` | `Signal.mean` | B | `test_signals_line_spectrum.py::test_average_power_vs_time_average` |
| `model` | `Signal.peak_power` | A | `test_signals_exam_global2.py::test_es162_ilmenau_a4_potencias_parseval` |
| `model` | `Signal.periodic_extension_jump` | A | `test_signals_exam_global2.py::test_es165_meiji2024_q1g_coeficientes_gibbs` |
| `model` | `Signal.periodize` | A | `test_signals_exam_tanda1.py::test_es56_final_2020_01_10_pulsos_ortogonales_discreto` |
| `model` | `Signal.power` | B | `test_signals_boundary_precision.py::test_abcd_to_s_does_not_reject_a_non_singular_network_by_float_cancellation` |
| `model` | `Signal.reflect` | A | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` |
| `model` | `Signal.rms` | A | `test_signals_exam_global2.py::test_es162_ilmenau_a4_potencias_parseval` |
| `model` | `Signal.scale_amplitude` | C | `test_signals_domain_core.py::test_pulse_p6_slide7` |
| `model` | `Signal.shift` | B | `test_signals_carrier_symbol_synchronization.py::test_kay_cfo_estimator_accuracy` |
| `model` | `Signal.support` | A | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `model` | `Signal.time_to_energy_fraction` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `model` | `Signal.value_at` | A | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `errors` | `require_finite` | B | `test_signals_lab_boundaries.py::test_rf_input_impedance_and_rotation_delegate` |
| `errors` | `require_member` | B | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `backend` | `BackendAdapter.abs` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `backend` | `BackendAdapter.angle` | B | `test_signals_block_diagrams.py::test_inverse_dtft_matches_fft_of_finite_sequence` |
| `backend` | `BackendAdapter.arange` | B | `test_circuits_mit_ocw_6003_ampliacion.py::test_hw1_p6_dos_depositos_en_cascada_ecuacion_y_polos_parcial` |
| `backend` | `BackendAdapter.as_array` | B | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `backend` | `BackendAdapter.convolve` | A | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `backend` | `BackendAdapter.fft` | B | `test_signals_dtft_extrema.py::test_extrema_match_a_truncated_fft_oracle` |
| `backend` | `BackendAdapter.fftshift` | B | `test_signals_oracle_sensitivity.py::test_backend_against_numpy` |
| `backend` | `BackendAdapter.ifft` | B | `test_signals_fourier_series_ops.py::test_dfs_synthesis_matches_numpy_ifft` |
| `backend` | `BackendAdapter.ifftshift` | B | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `backend` | `BackendAdapter.linspace` | B | `test_signals_block_diagrams.py::test_series_parallel_feedback_match_frequency_algebra` |
| `backend` | `BackendAdapter.ones` | B | `test_signals_fdm_dft_reading.py::test_recovers_gains_against_numpy_fft` |
| `backend` | `BackendAdapter.unwrap` | B | `test_signals_oracle_sensitivity.py::test_backend_against_numpy` |
| `backend` | `BackendAdapter.zeros` | A | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `conv` | `F_to_f` | C | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `F_to_k` | C | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `analog_conv_bounds` | C | `test_signals_domain_core.py::test_convolution_bounds` |
| `conv` | `apparent_frequency` | A | `test_signals_exam_acceptance.py::test_es05_exam_2023_aliasing_and_frequency_folding` |
| `conv` | `db_to_mag` | C | `test_signals_domain_core.py::test_decibel_conversions` |
| `conv` | `db_to_power` | B | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `conv` | `f_to_F` | C | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `fold_frequency` | A | `test_signals_exam_tanda1.py::test_es60_problema3_musica_aliasing_picos_dft` |
| `conv` | `k_to_F` | C | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `k_to_f` | C | `test_signals_domain_core.py::test_frequency_conversions` |
| `conv` | `linear_conv_bounds` | C | `test_signals_domain_core.py::test_convolution_bounds` |
| `conv` | `mag_to_db` | C | `test_signals_domain_core.py::test_decibel_conversions` |
| `conv` | `power_to_db` | B | `test_signals_oracle_core_math.py::test_backend_and_decibels` |
| `experiment_record` | `ExperimentRecord.from_json` | C | `test_signals_experiment_record.py::test_record_json_replay_reproduces` |
| `experiment_record` | `ExperimentRecord.to_json` | C | `test_signals_experiment_record.py::test_record_json_replay_reproduces` |
| `experiment_record` | `acquisition_for_signal` | C | `test_signals_experiment_record.py::test_acquisition_for_signal_uses_fm_or_axis_seconds` |
| `experiment_record` | `csv_provenance` | C | `test_signals_data_provenance_io.py::test_panel_plots_carry_replayable_records` |
| `experiment_record` | `data_digest` | B | `test_signals_experiment_record.py::test_numpy_values_digest_like_lists` |
| `experiment_record` | `decode` | C | `test_circuits_ci15_previos2.py::test_png_svg_y_pdf_de_la_grafica_se_decodifican_con_otro_lector` |
| `experiment_record` | `encode` | B | `test_signals_svg_external_consumers.py::test_external_consumer_draws_exporter` |
| `experiment_record` | `engine_provenance_lines` | D | `test_signals_oracle_core_math.py::test_provenance_and_records` |
| `experiment_record` | `export_description` | D | `test_signals_oracle_core_math.py::test_provenance_and_records` |
| `experiment_record` | `export_provenance_lines` | D | `test_signals_oracle_core_math.py::test_provenance_and_records` |
| `experiment_record` | `make_acquisition` | C | `test_signals_experiment_record.py::test_record_carries_acquisition_and_uncertainty` |
| `experiment_record` | `record_result` | D | `test_signals_experiment_record.py::test_record_result_is_checked_not_trusted` |
| `experiment_record` | `replay` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `experiment_record` | `resolve_engine_name` | D | `test_signals_experiment_record.py::test_record_result_is_checked_not_trusted` |
| `experiment_record` | `run_recorded` | B | `test_signals_experiment_record.py::test_numpy_values_digest_like_lists` |
| `experiment_record` | `with_uncertainty` | C | `test_signals_experiment_record.py::test_record_carries_acquisition_and_uncertainty` |
| `symbolic_core` | `equivalent` | A | `test_signals_exam_global.py::test_es115_mit_f11_q1_z_transform` |
| `symbolic_core` | `is_zero` | B | `test_signals_symbolic_sequences.py::test_is_zero_fail_closed_and_unavailable` |
| `symbolic_core` | `numerically_zero` | B | `test_signals_symbolic_sequences.py::test_numeric_confirmation_of_symbolic_zero` |
| `symbolic_core` | `sympy_module` | B | `test_signals_symbolic_sequences.py::test_is_zero_fail_closed_and_unavailable` |
| `signal_expressions` | `compile_signal_expression` | B | `test_signals_oracle_core_math.py::test_direction_expression_and_knots` |
| `signal_expressions` | `evaluate_continuous_expression` | C | `test_signals_ss_remaining.py::test_ss1_continuous_expression` |
| `signal_expressions` | `evaluate_signal_expression` | C | `test_signals_ss_remaining.py::test_ss1_expression_parser_discrete` |
| `library` | `cosine_n` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `library` | `cosine_t` | A | `test_signals_exam_acceptance.py::test_es12_exam_2025_half_wave_rectifier_properties_and_power` |
| `library` | `delta_n` | A | `test_signals_exam_acceptance.py::test_es14_exam_2022_cascade_delay_exponential_convolution` |
| `library` | `delta_t` | C | `test_signals_oracle_core_math.py::test_analog_generators_follow_their_definitions` |
| `library` | `evaluate_tones` | B | `test_signals_ui_engine_helpers.py::test_evaluate_tones_matches_numpy_at_real_indices` |
| `library` | `exponential_n` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `library` | `exponential_t` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `library` | `modulated_rect_t` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `library` | `pulse_pL` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `library` | `rect_pulse_t` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `library` | `sample_signal` | B | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `library` | `sample_tones` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `library` | `sinc_t` | C | `test_signals_exhaustive_audit.py::test_audit_phase4_mathlab_sinc_and_eco_unification` |
| `library` | `sine_n` | C | `test_signals_oracle_core_math.py::test_digital_generators_follow_their_definitions` |
| `library` | `sine_t` | C | `test_signals_oracle_core_math.py::test_analog_generators_follow_their_definitions` |
| `library` | `square_wave_t` | C | `test_signals_fourier_series_ops.py::test_square_wave_series_matches_closed_form` |
| `library` | `tooth_n` | C | `test_signals_oracle_core_math.py::test_digital_generators_follow_their_definitions` |
| `library` | `tri_pulse_t` | C | `test_signals_oracle_core_math.py::test_analog_generators_follow_their_definitions` |
| `library` | `triangle_wave_t` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `library` | `unit_step_n` | C | `test_signals_oracle_core_math.py::test_digital_generators_follow_their_definitions` |
| `library` | `unit_step_t` | C | `test_signals_oracle_core_math.py::test_analog_generators_follow_their_definitions` |

## 2. Señales y sistemas en tiempo

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `lti` | `EchoFIR.freq_response` | A | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` |
| `lti` | `EchoFIR.from_delay` | A | `test_signals_exam_tanda3.py::test_es107_g30_2014_cancelador_digital_y_a_menos2` |
| `lti` | `EchoFIR.impulse_response` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `EchoFIR.is_stable` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `EchoFIR.mag_squared` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `EchoFIR.process` | A | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` |
| `lti` | `EchoFIR.zero_magnitude` | A | `test_signals_exam_acceptance.py::test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` |
| `lti` | `EchoFIR.zeros` | A | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `lti` | `ReverberatorIIR.freq_response` | A | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` |
| `lti` | `ReverberatorIIR.from_delay` | A | `test_signals_exam_tanda3.py::test_es107_g30_2014_cancelador_digital_y_a_menos2` |
| `lti` | `ReverberatorIIR.impulse_response` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `ReverberatorIIR.is_stable` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `ReverberatorIIR.mag_squared` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `lti` | `ReverberatorIIR.pole_magnitude` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `ReverberatorIIR.poles` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `lti` | `ReverberatorIIR.process` | A | `test_signals_exam_tanda1.py::test_es41_final_2025_reverberator_errata_en_apartado_7` |
| `lti` | `ReverberatorIIR.zeros` | A | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `lti` | `analyze_system_properties_from_tf` | D | `test_signals_oracle_core_math.py::test_system_properties_from_tf` |
| `lti` | `delay_in_samples` | C | `test_signals_system_operators.py::test_nyquist_plans_and_delay_conversion` |
| `lti` | `make_inverse_canceler` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `lti` | `verify_continuous_system_properties` | A | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `lti` | `verify_discrete_system_properties` | A | `test_signals_exam_acceptance.py::test_es12_exam_2025_half_wave_rectifier_properties_and_power` |
| `block_diagrams` | `open_loop_from_closed_loop` | A | `test_signals_exam_global.py::test_es121_mit_s10_q4_feedback_G` |
| `block_diagrams` | `z_delay` | A | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_feedback_loop` | A | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_gain` | A | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_parallel` | A | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_series` | A | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `block_diagrams` | `z_stable_gain_intervals` | A | `test_signals_exam_global.py::test_es116_mit_f11_q2_rango_K_estable` |
| `memoryless_systems` | `alternate_sign` | A | `test_signals_exam_acceptance.py::test_es21_exam_primer_parcial_c1_g10_system_properties` |
| `memoryless_systems` | `half_wave_rectify` | A | `test_signals_exam_acceptance.py::test_es12_exam_2025_half_wave_rectifier_properties_and_power` |
| `memoryless_systems` | `power_law` | A | `test_signals_exam_global2.py::test_es146_utaustin_f24_p6_cubo_espectral` |
| `memoryless_systems` | `signum` | A | `test_signals_exam_tanda3.py::test_es103_parcial2024_signo_y_filtro_rect_modulado` |
| `memoryless_systems` | `square_law` | C | `test_signals_system_operators.py::test_pointwise_operators_on_sequences_and_signals` |
| `periodicity` | `common_fundamental_hz` | A | `test_signals_exam_global2.py::test_es163_ilmenau_a6_periodicidad_gcd` |
| `periodicity` | `fundamental_period_samples` | A | `test_signals_exam_global.py::test_es127_eth_p2_muestreo_periodo_dft` |
| `periodicity` | `time_unit_from_fundamental` | A | `test_signals_exam_tanda2.py::test_es75_control_2023g10_tren_triangular_y_lectura` |
| `phasors` | `cosine_form` | A | `test_signals_exam_global2.py::test_es169_columbia_f04_p1_cos_menos_sin` |
| `symbolic_piecewise` | `PiecewiseSignal.as_triangle_sum` | A | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.average_power` | A | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `symbolic_piecewise` | `PiecewiseSignal.convolve` | A | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `symbolic_piecewise` | `PiecewiseSignal.correlate` | A | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.degree` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `symbolic_piecewise` | `PiecewiseSignal.delayed` | A | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.energy` | A | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `symbolic_piecewise` | `PiecewiseSignal.fourier_transform` | A | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.inner` | B | `test_signals_symbolic_piecewise.py::test_energy_inner_and_integral_vs_quadrature` |
| `symbolic_piecewise` | `PiecewiseSignal.integral` | A | `test_signals_exam_global2.py::test_es159_kit_ws1920_a1g_y2_0` |
| `symbolic_piecewise` | `PiecewiseSignal.knots` | B | `test_signals_oracle_core_math.py::test_direction_expression_and_knots` |
| `symbolic_piecewise` | `PiecewiseSignal.rect` | A | `test_signals_exam_practice_cases.py::test_es31_p5_primer_cero_de_las_ventanas_continuas` |
| `symbolic_piecewise` | `PiecewiseSignal.reflected` | A | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.scaled` | A | `test_signals_exam_tanda2.py::test_es79_parcial_2023_correlaciones_pulsos_rect` |
| `symbolic_piecewise` | `PiecewiseSignal.times` | A | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `symbolic_piecewise` | `PiecewiseSignal.triangle` | A | `test_signals_exam_tanda3.py::test_es106_g30_2014_eco_triangular_energias` |
| `symbolic_piecewise` | `PiecewiseSignal.value_at` | A | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `symbolic_piecewise` | `PiecewiseSignal.zero` | B | `test_signals_symbolic_piecewise.py::test_correlation_convention_and_triangle_sum_reconstruction` |
| `symbolic_piecewise` | `fourier_series_multiplier` | A | `test_signals_exam_global.py::test_es124_stanford2006_q1_operador_promedio` |
| `symbolic_piecewise` | `moving_average_kernel` | A | `test_signals_exam_global.py::test_es124_stanford2006_q1_operador_promedio` |
| `symbolic_sequences` | `SymbolicSequence.causal` | A | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.convolve` | A | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `symbolic_sequences` | `SymbolicSequence.equals` | A | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.first_nonzero_index` | A | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.impulse` | A | `test_signals_exam_tanda3.py::test_es87_parcial2022_cascada_h1_delta5_h1` |
| `symbolic_sequences` | `SymbolicSequence.merged` | C | `test_signals_symbolic_sequences.py::test_impulse_times_impulse_and_merge` |
| `symbolic_sequences` | `SymbolicSequence.value_at` | A | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `symbolic_sequences` | `estimate_rect_channel` | A | `test_signals_exam_tanda2.py::test_es67_control_2020_12_retardo_instancia_parametrica` |
| `symbolic_sequences` | `pulse_energy` | B | `test_signals_symbolic_sequences.py::test_pulses_and_rect_channel_vs_numpy` |
| `symbolic_sequences` | `pulse_length_for_energy` | A | `test_signals_exam_tanda2.py::test_es67_control_2020_12_retardo_instancia_parametrica` |
| `symbolic_sequences` | `roc_radius` | A | `test_signals_exam_global.py::test_es115_mit_f11_q1_z_transform` |
| `symbolic_sequences` | `z_transform` | A | `test_signals_exam_global.py::test_es115_mit_f11_q1_z_transform` |
| `symbolic_systems` | `bandlimited_sampled_energy_factor` | A | `test_signals_exam_global.py::test_es125_stanford2006_q2_energia_muestreo` |
| `symbolic_systems` | `inner_product` | B | `test_signals_symbolic_systems.py::test_inner_products_and_orthogonality_vs_quadrature` |
| `symbolic_systems` | `is_harmonic_of` | A | `test_signals_exam_global.py::test_es135_gate_q58_ortogonalidad` |
| `symbolic_systems` | `magnitude_squared_jw` | A | `test_signals_exam_global2.py::test_es168_liu2025_p5_sensibilidad` |
| `symbolic_systems` | `orthogonality_report` | A | `test_signals_exam_global.py::test_es135_gate_q58_ortogonalidad` |
| `symbolic_systems` | `proves_magnitude_below_one` | A | `test_signals_exam_global2.py::test_es168_liu2025_p5_sensibilidad` |
| `symbolic_systems` | `sensitivity_functions` | A | `test_signals_exam_global2.py::test_es168_liu2025_p5_sensibilidad` |
| `symbolic_systems` | `sinusoid_frequency` | B | `test_signals_symbolic_systems.py::test_sinusoid_frequency_and_harmonics` |
| `symbolic_systems` | `tdm_timing` | A | `test_signals_exam_practice_cases.py::test_es39_tdm_de_n_canales_cotas_simbolicas` |
| `conv_view` | `DiscreteConvResult.n_axis` | C | `test_signals_widget_engine_moves.py::test_convolution_output_axis_starts_at_the_sum_of_origins` |
| `conv_view` | `circular_convolve_discrete` | A | `test_signals_exam_global2.py::test_es147_tsinghua2019_q2_convoluciones_derivado` |
| `conv_view` | `continuous_convolution_rect_pulses` | A | `test_signals_exam_global2.py::test_es151_utokyo2025_p1_convolucion_correlacion_derivado` |
| `conv_view` | `convolution_frames` | A | `test_signals_exam_global2.py::test_es143a_por_fotogramas_de_la_animacion` |
| `conv_view` | `exponential_step_regimes` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `conv_view` | `linear_convolve_discrete` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `conv_view` | `periodic_rect_autocorrelation` | C | `test_signals_ss_remaining.py::test_ss10_periodic_rect_autocorrelation` |
| `matched` | `DelayEstimationPlan.delay_from_peak_index` | A | `test_signals_exam_acceptance.py::test_es02_exam_2019_radar_propagation_delay_dft` |
| `matched` | `auto_correlation` | A | `test_signals_exam_global.py::test_es113_tudelft_q4_autocorrelacion_y_H` |
| `matched` | `correlate_via_dft_flip` | A | `test_signals_exam_acceptance.py::test_es02_exam_2019_radar_propagation_delay_dft` |
| `matched` | `cross_correlation` | A | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `matched` | `cross_correlation_at_lags` | B | `test_signals_ui_engine_helpers.py::test_cross_correlation_at_lags_matches_numpy` |
| `matched` | `delay_estimation_plan` | A | `test_signals_exam_acceptance.py::test_es02_exam_2019_radar_propagation_delay_dft` |
| `matched` | `delay_from_correlation_onset` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `matched` | `estimate_channel_delay` | A | `test_signals_exam_acceptance.py::test_es18_exam_2023_12_20_radar_pulse_compression` |
| `matched` | `matched_filter_detect` | A | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |

## 3. Fourier y espectro

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `fourier_synth` | `FourierSeriesSynthesizer.analyze_gibbs` | B | `test_signals_widget_render_audit.py::test_inventory_has_all_23_widgets` |
| `fourier_synth` | `FourierSeriesSynthesizer.evaluate_waveform` | B | `test_signals_widget_render_audit.py::test_inventory_has_all_23_widgets` |
| `fourier_synth` | `FourierSeriesSynthesizer.get_preset_harmonics` | B | `test_signals_ui_engine_helpers.py::test_ideal_waveform_has_the_engine_fourier_coefficients` |
| `fourier_synth` | `FourierSeriesSynthesizer.get_smoothing_weight` | C | `test_signals_unknown_modes.py::test_monte_carlo_simulates_the_requested_modulation` |
| `fourier_synth` | `FourierSeriesSynthesizer.ideal_waveform` | C | `test_signals_unknown_modes.py::test_monte_carlo_simulates_the_requested_modulation` |
| `fourier_synth` | `FourierSeriesSynthesizer.partial_power` | C | `test_signals_oracle_core_math.py::test_fourier_grid_and_parseval` |
| `fourier_synth` | `FourierSeriesSynthesizer.period_grid` | C | `test_signals_oracle_core_math.py::test_fourier_grid_and_parseval` |
| `fourier_synth` | `FourierSeriesSynthesizer.synthesize_audio_timbre` | C | `test_signals_fourier_synth.py::test_audio_timbre_synthesis` |
| `fourier_synth` | `GaborUncertaintyEngine.calculate_uncertainty` | C | `test_signals_fourier_synth.py::test_gabor_heisenberg_uncertainty` |
| `fourier_synth` | `GibbsAnalysisReport.theoretical_bound_level` | B | `test_signals_widget_render_audit.py::test_inventory_has_all_23_widgets` |
| `fourier_series_identities` | `ShiftSymmetryHarmonics.forced_zero` | B | `test_signals_upc_statement_tools.py::test_shift_symmetry_matches_numeric_coefficients_of_random_signals` |
| `fourier_series_identities` | `harmonics_from_shift_symmetry` | A | `test_signals_exam_global.py::test_es133_gate_q37_q43_antisimetria_energia` |
| `fourier_series_identities` | `parseval_series_sum` | A | `test_signals_exam_global.py::test_es111_tudelft_q3_dsf_exp_y_parseval` |
| `harmonic_selection` | `modulated_rect_harmonic_selector` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `line_spectrum` | `LineSpectrum.average_power` | A | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `line_spectrum` | `LineSpectrum.coefficient_at` | A | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.dc` | A | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.dc_only` | A | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.from_tones` | A | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.lowpass` | C | `test_signals_line_spectrum.py::test_lowpass_dc_and_bound` |
| `line_spectrum` | `LineSpectrum.max_dc_only_lowpass_bandwidth` | A | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.times` | A | `test_signals_exam_acceptance.py::test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` |
| `line_spectrum` | `LineSpectrum.value_at` | A | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `spectrum` | `SpectrumResult.bin_of_hz` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `spectrum` | `SpectrumResult.find_peaks` | A | `test_signals_exam_tanda1.py::test_es57_final_2020_01_13_dos_tonos_ventana_66` |
| `spectrum` | `SpectrumResult.magnitude_at_hz` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `spectrum` | `SpectrumResult.positive_frequency_peak` | A | `test_signals_exam_tanda1.py::test_es55_final_2020_01_10_tremolo_dft_pico` |
| `spectrum` | `compute_spectrum` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `spectrum` | `dfs_synthesis` | A | `test_signals_exam_global.py::test_es127_eth_p2_muestreo_periodo_dft` |
| `spectrum` | `dft_matrix` | B | `test_signals_oracle_core_math.py::test_dft_matrix_and_dbfs` |
| `spectrum` | `energy_bandwidth_hz` | A | `test_signals_exam_global.py::test_es134_gate_q46_ancho_99pct_energia` |
| `spectrum` | `single_sided_amplitude_dbfs` | B | `test_signals_oracle_core_math.py::test_dft_matrix_and_dbfs` |
| `spectrum` | `sv_trf` | C | `test_signals_exhaustive_audit.py::test_audit_phase3_vectorized_dtft_and_fourier_series` |
| `spectral_model` | `dirichlet_kernel` | B | `test_signals_oracle_core_math.py::test_windowed_sinusoid_spectra_match_a_direct_sum` |
| `spectral_model` | `evaluate_windowed_sinusoids_dft` | B | `test_signals_oracle_core_math.py::test_windowed_sinusoid_spectra_match_a_direct_sum` |
| `spectral_model` | `evaluate_windowed_sinusoids_dtft` | B | `test_signals_oracle_core_math.py::test_windowed_sinusoid_spectra_match_a_direct_sum` |
| `spectral_read` | `infer_echo_from_dft_magnitudes` | C | `test_signals_ss_remaining.py::test_ss13_infer_echo_from_dft_magnitudes` |
| `spectral_read` | `infer_echo_parameters` | B | `test_signals_oracle_core_math.py::test_echo_reading_recovers_the_generator` |
| `spectral_read` | `rect_window_length_from_line` | A | `test_signals_exam_tanda2.py::test_es75_control_2023g10_tren_triangular_y_lectura` |
| `spectral_read` | `solve_inverse_spectrum` | A | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `spectral_read` | `window_duration_s` | A | `test_signals_exam_tanda2.py::test_es65_control_2019_lectura_kg_frecuencias_amplitudes` |
| `continuous_window_spectrum` | `continuous_window_spectrum` | A | `test_signals_exam_practice_cases.py::test_es31_p5_primer_cero_de_las_ventanas_continuas` |
| `inverse_dtft` | `inverse_dtft` | B | `test_signals_block_diagrams.py::test_inverse_dtft_matches_fft_of_finite_sequence` |
| `inverse_dtft` | `inverse_dtft_polar` | A | `test_signals_exam_global.py::test_es122_mit_s10_q5_fourier_inversa` |
| `dtft_extrema` | `dtft_magnitude_extrema` | A | `test_signals_exam_practice_cases.py::test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` |
| `fdm_dft_reading` | `solve_fdm_branch_gains` | A | `test_signals_exam_tanda2.py::test_es82_segundo_parcial_2024_fdm_lectura_figura` |
| `stft` | `cola_report` | C | `test_signals_audit_fixes.py::test_cola_report_rectangular_and_validation` |
| `stft` | `compute_istft` | C | `test_signals_audit_fixes.py::test_compute_istft_rejects_wrong_bins` |
| `stft` | `compute_spectrogram` | C | `test_signals_multirate_quantize_stft.py::test_stft_and_spectrogram_computation` |
| `stft` | `compute_stft` | C | `test_signals_audit_fixes.py::test_compute_istft_rejects_wrong_bins` |
| `stft` | `stft_roundtrip` | C | `test_signals_audit_fixes.py::test_stft_roundtrip_rectangular_is_exact` |
| `welch` | `estimate_psd_welch` | B | `test_signals_stimulus_outcomes.py::test_welch_matches_time_power_on_a_stationary_stimulus` |
| `windows` | `WindowSpec.first_null_F` | B | `test_signals_ui_engine_helpers.py::test_window_reference_first_null_and_sidelobe_match_measured_spectrum` |
| `windows` | `analyze_window` | C | `test_signals_oracle_filters_audio.py::test_window_analysis_matches_scipy` |
| `windows` | `bessel_i0` | C | `test_signals_oracle_filters_audio.py::test_bessel_i0_matches_scipy` |
| `windows` | `get_window_samples` | B | `test_signals_stimulus_outcomes.py::test_gaussian_reaches_the_gabor_bound` |
| `windows` | `make_window_signal` | C | `test_signals_oracle_filters_audio.py::test_window_analysis_matches_scipy` |
| `dsp/dft` | `circular_convolve` | B | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |
| `dsp/dft` | `dft` | B | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |
| `dsp/dft` | `dtft_at` | B | `test_signals_oracle_core_math.py::test_decimal_dtft_matches_numpy` |
| `dsp/dft` | `fft` | B | `test_signals_dtft_extrema.py::test_extrema_match_a_truncated_fft_oracle` |
| `dsp/dft` | `frequency_bins` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/dft` | `idft` | B | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |
| `dsp/dft` | `ifft` | B | `test_signals_fourier_series_ops.py::test_dfs_synthesis_matches_numpy_ifft` |
| `dsp/dft` | `nyquist_index` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/dft` | `twiddle` | B | `test_signals_oracle_sensitivity.py::test_decimal_dft_family_against_numpy` |

## 4. Muestreo y cuantificación

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `sampling` | `FmSweepFrame.rate_ratio` | C | `test_signals_ui_engine_helpers.py::test_fm_sweep_rate_ratio_includes_the_nyquist_frame` |
| `sampling` | `SampledRectTrain.as_pulse` | A | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` |
| `sampling` | `SamplingVerdict.critical_warning` | C | `test_signals_edge_dimensions.py::test_muestreo__nyquist` |
| `sampling` | `SamplingVerdict.is_critical` | C | `test_signals_edge_dimensions.py::test_muestreo__nyquist` |
| `sampling` | `SamplingVerdict.nyquist_frequency_hz` | B | `test_signals_ui_engine_helpers.py::test_sampling_verdict_reconstruction_quantities` |
| `sampling` | `SamplingVerdict.zoh_delay_s` | B | `test_signals_ui_engine_helpers.py::test_sampling_verdict_reconstruction_quantities` |
| `sampling` | `evaluate_sampling_nyquist` | A | `test_signals_exam_acceptance.py::test_es05_exam_2023_aliasing_and_frequency_folding` |
| `sampling` | `fm_sweep_frames` | A | `test_signals_exam_group_delay_detection.py::test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist` |
| `sampling` | `frequency_code_capacity` | A | `test_signals_exam_tanda2.py::test_es70_control_2021_12_edificio_identificacion` |
| `sampling` | `max_input_bandwidth_after_product_hz` | A | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `sampling` | `nyquist_max_period_s` | A | `test_signals_exam_global.py::test_es127_eth_p2_muestreo_periodo_dft` |
| `sampling` | `nyquist_min_rate_hz` | C | `test_signals_system_operators.py::test_nyquist_plans_and_delay_conversion` |
| `sampling` | `reconstruct_continuous` | C | `test_signals_exhaustive_audit.py::test_sampling_and_reconstruction_engines` |
| `sampling` | `sample_rect_train` | A | `test_signals_exam_tanda1.py::test_es48_final_2024q1_muestreo_convolucion_triangular` |
| `sampling` | `sampled_spectrum_replicas` | C | `test_signals_handoff_properties.py::test_replicas_equal_brute_force_on_random_parameters` |
| `quantize` | `uniform_quantize` | C | `test_signals_edge_dimensions.py::test_muestreo__cuantizacion` |
| `quantize` | `uniform_quantizer_parameters` | C | `test_signals_ui_engine_helpers.py::test_quantizer_parameters_closed_form_and_consistency` |
| `quantize` | `uniform_quantizer_staircase` | C | `test_signals_oracle_core_math.py::test_polyphase_and_staircase` |
| `dsp/sampling` | `alias_of` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `nyquist_frequency` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `nyquist_rate` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `nyquist_verdict` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `reconstruct` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `sample_times` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sampling` | `to_sequence_uniform` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sequences` | `Sequence.create` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/sequences` | `Sequence.length` | A | `test_signals_fir_window_official_vtu.py::test_official_window_method_coefficients` |
| `dsp/sequences` | `Sequence.sample_rate` | B | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `dsp/sequences` | `Sequence.to_dict` | C | `test_e04_explainable_engineering_deep.py::test_e04_w02_bounds_and_equivalence` |
| `dsp/sequences` | `sample_signal` | B | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `dsp/sequences` | `to_sample_value` | C | `test_signals_oracle_core_math.py::test_sample_values_are_exact_or_refused` |

## 5. Transformada Z y funciones de transferencia

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `transfer_function` | `FourierSeriesAnalyzer.analyze_function` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesAnalyzer.analyze_signal` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesAnalyzer.synthesize` | C | `test_signals_oracle_core_math.py::test_fourier_grid_and_parseval` |
| `transfer_function` | `FourierSeriesReport.amplitude` | A | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `transfer_function` | `FourierSeriesReport.ft_impulse_weight` | A | `test_signals_exam_global2.py::test_es140_berkeley_sp21_p46_pesos_armonicos` |
| `transfer_function` | `FourierSeriesReport.nonzero_harmonic_frequencies_hz` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesReport.nonzero_harmonics` | A | `test_signals_exam_global2.py::test_es146_utaustin_f24_p6_cubo_espectral` |
| `transfer_function` | `FourierSeriesReport.power_in_band` | A | `test_signals_exam_global2.py::test_es162_ilmenau_a4_potencias_parseval` |
| `transfer_function` | `FourierSeriesReport.relative_magnitude` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesReport.through_impulse_response` | A | `test_signals_exam_acceptance.py::test_es01_exam_2018_tdm_and_windowed_sinusoid` |
| `transfer_function` | `FourierSeriesReport.through_impulse_train` | A | `test_signals_exam_global2.py::test_es140_berkeley_sp21_p46_pesos_armonicos` |
| `transfer_function` | `FourierSeriesReport.through_transfer_function` | A | `test_signals_exam_tanda3.py::test_es94_g10_2021_modulador_filtrado_aprox6` |
| `transfer_function` | `FrequencyPoint.gain_db` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `FrequencyPoint.mag_squared` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `FrequencyPoint.magnitude` | A | `test_signals_exam_global.py::test_es118_mit_f11_q6_filtro_delta_menos_delta3` |
| `transfer_function` | `FrequencyPoint.phase_deg` | C | `test_signals_transfer_response_points.py::test_fir_difference_phase_is_linear` |
| `transfer_function` | `FrequencyPoint.phase_rad` | A | `test_signals_exam_global.py::test_es126_eth_p1_tono_por_recursivo` |
| `transfer_function` | `ToneResponse.value_at` | A | `test_signals_exam_acceptance.py::test_es06_exam_2023_orthogonal_signals_and_matched_filter` |
| `transfer_function` | `TransferFunctionS.as_differential_equation` | A | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.bandpass_from_asymptotes` | A | `test_signals_exam_global.py::test_es120_mit_s10_q2_diseno_ct` |
| `transfer_function` | `TransferFunctionS.bandpass_from_bode_reading` | A | `test_signals_exam_global.py::test_es117_mit_f11_q4a_sistema_G` |
| `transfer_function` | `TransferFunctionS.cutoff_hz` | A | `test_signals_exam_acceptance.py::test_es15_exam_2021_10_28_continuous_exponential_filtering` |
| `transfer_function` | `TransferFunctionS.evaluate_s` | A | `test_signals_exam_global.py::test_es120_mit_s10_q2_diseno_ct` |
| `transfer_function` | `TransferFunctionS.feedback` | A | `test_signals_exam_global.py::test_es117_mit_f11_q4a_sistema_G` |
| `transfer_function` | `TransferFunctionS.first_order_from_gain_tau` | A | `test_signals_exam_global2.py::test_es167_liu2025_p1a_ganancia_tau` |
| `transfer_function` | `TransferFunctionS.first_order_from_step` | A | `test_signals_exam_global2.py::test_es166_liu2026_p1a_primera_orden` |
| `transfer_function` | `TransferFunctionS.frequency_response` | B | `test_f8e_dependent_sources.py::test_transfer_complex_emergent_ac` |
| `transfer_function` | `TransferFunctionS.from_differential_equation` | A | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.from_exponential_impulse` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `TransferFunctionS.from_state_space` | A | `test_signals_exam_global2.py::test_es160_kit_ws1920_a2_g1_polos` |
| `transfer_function` | `TransferFunctionS.from_straight_line_magnitude` | A | `test_signals_exam_global.py::test_es121_mit_s10_q4_feedback_G` |
| `transfer_function` | `TransferFunctionS.half_power_hz` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `TransferFunctionS.inverse_laplace_at` | A | `test_signals_exam_global.py::test_es112_tudelft_q2_polos_laplace_inversas` |
| `transfer_function` | `TransferFunctionS.is_stable` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `transfer_function` | `TransferFunctionS.partial_fractions` | C | `test_signals_laplace_feedback.py::test_partial_fractions_with_repeated_and_complex_poles_match_scipy_residue` |
| `transfer_function` | `TransferFunctionS.poles` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `transfer_function` | `TransferFunctionS.response_at_hz` | A | `test_signals_exam_acceptance.py::test_es13_exam_2022_exponential_channel_effective_duration_and_delay` |
| `transfer_function` | `TransferFunctionS.response_at_omega` | A | `test_signals_exam_global.py::test_es113_tudelft_q4_autocorrelacion_y_H` |
| `transfer_function` | `TransferFunctionS.response_to` | A | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.rl_lowpass` | A | `test_signals_exam_global2.py::test_es142_berkeley_sp21_p5_rl` |
| `transfer_function` | `TransferFunctionS.stable_gain_intervals` | A | `test_signals_exam_global.py::test_es123_mit_f09_q1_estabilidad_feedback` |
| `transfer_function` | `TransferFunctionS.step_final_value` | A | `test_signals_exam_global2.py::test_es167_liu2025_p1a_ganancia_tau` |
| `transfer_function` | `TransferFunctionS.zeros` | A | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `transfer_function` | `TransferFunctionZ.evaluate_z` | A | `test_signals_exam_tanda3.py::test_es100_g10_2022_media_movil_5_derivado` |
| `transfer_function` | `TransferFunctionZ.filter` | A | `test_signals_exam_global.py::test_es126_eth_p1_tono_por_recursivo` |
| `transfer_function` | `TransferFunctionZ.frequency_response` | B | `test_f8e_dependent_sources.py::test_transfer_complex_emergent_ac` |
| `transfer_function` | `TransferFunctionZ.frequency_response_extrema` | A | `test_signals_exam_tanda1.py::test_es49_final_2024q1_sistema_01n_salidas_y_z` |
| `transfer_function` | `TransferFunctionZ.from_difference_equation` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.from_frequency_placement` | B | `test_signals_block_diagrams.py::test_second_order_bandpass_iir_and_frequency_placement` |
| `transfer_function` | `TransferFunctionZ.from_poles_zeros` | B | `test_signals_oracle_filters_audio.py::test_cascade_from_poles_zeros_matches_scipy_zpk` |
| `transfer_function` | `TransferFunctionZ.impulse_response` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.inverse_system_report` | C | `test_signals_ss_gaps.py::test_ss6_inverse_system_causal_stability` |
| `transfer_function` | `TransferFunctionZ.is_stable` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `transfer_function` | `TransferFunctionZ.mirrored_sum` | A | `test_signals_exam_tanda1.py::test_es49_final_2024q1_sistema_01n_salidas_y_z` |
| `transfer_function` | `TransferFunctionZ.modulated_by_cosine` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.order_M` | C | `test_signals_fir_parks_mcclellan.py::test_parks_mcclellan_lowpass_meets_template_and_equiripple` |
| `transfer_function` | `TransferFunctionZ.order_N` | C | `test_signals_ss_gaps.py::test_ss2_difference_equation_parser` |
| `transfer_function` | `TransferFunctionZ.parallel` | A | `test_signals_exam_tanda3.py::test_es95_g10_2021_ecualizador_dos_bandas` |
| `transfer_function` | `TransferFunctionZ.passband_character` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.pole_zero_multiplicity` | C | `test_signals_ss_gaps.py::test_ss4_pole_zero_multiplicity_and_reverberator_zeros` |
| `transfer_function` | `TransferFunctionZ.pole_zero_plot_data` | C | `test_signals_transfer_function_and_ui.py::test_transfer_function_z_bode_plot_data` |
| `transfer_function` | `TransferFunctionZ.poles` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `transfer_function` | `TransferFunctionZ.residues` | C | `test_circuits_mit_ocw_6003_pdf2_motor.py::test_f09q1_q1_y119_y_residuos_parcial` |
| `transfer_function` | `TransferFunctionZ.response_at` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.response_at_omega` | A | `test_signals_exam_global.py::test_es113_tudelft_q4_autocorrelacion_y_H` |
| `transfer_function` | `TransferFunctionZ.response_to_tones` | A | `test_signals_exam_acceptance.py::test_es10_exam_2023_integrator_nulls_and_iir_modulation` |
| `transfer_function` | `TransferFunctionZ.roc_infimum` | B | `test_signals_ui_engine_helpers.py::test_tf_from_poles_zeros_matches_numpy_poly` |
| `transfer_function` | `TransferFunctionZ.second_order_bandpass_iir` | A | `test_signals_exam_global2.py::test_es144_utaustin_f23_p4_polocero` |
| `transfer_function` | `TransferFunctionZ.step_response` | C | `test_signals_transfer_function_and_ui.py::test_transfer_function_z_first_order_exponential` |
| `transfer_function` | `TransferFunctionZ.sum_abs_impulse_response_certified` | C | `test_signals_ss_gaps.py::test_ss5_sum_abs_impulse_certified_exact_cases` |
| `transfer_function` | `TransferFunctionZ.zeros` | A | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `transfer_function` | `delta_train_response` | A | `test_signals_exam_global2.py::test_es141_berkeley_sp21_p42_eco_magnitud` |
| `transfer_function` | `find_polynomial_roots` | C | `test_signals_edge_dimensions.py::test_lti__mal_condicionado` |
| `transfer_function` | `fourier_coeffs_closed_form` | B | `test_signals_ss_remaining.py::test_ss9_closed_form_rect_pulse` |
| `transfer_function` | `fourier_series_t` | A | `test_signals_exam_acceptance.py::test_es19_exam_2020_01_10_final_musical_tremolo_am` |
| `transfer_function` | `group_root_multiplicities` | C | `test_signals_edge_dimensions.py::test_lti__mal_condicionado` |
| `transfer_function` | `ma1_spectral_factors` | A | `test_signals_exam_global.py::test_es128_eth_p5_fir_psd` |
| `transfer_function` | `poles_are_stable` | C | `test_signals_edge_dimensions.py::test_lti__polos` |
| `transfer_function` | `residuez` | C | `test_signals_edge_dimensions.py::test_lti__polos` |
| `minimum_phase` | `minimum_phase_allpass` | A | `test_signals_exam_group_delay_detection.py::test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` |
| `unit_circle_sweep` | `unit_circle_sweep` | A | `test_signals_exam_group_delay_detection.py::test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` |
| `dsp/ztrans` | `TransferFunctionZ.create` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `TransferFunctionZ.den_poly` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `TransferFunctionZ.evaluate` | A | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `dsp/ztrans` | `TransferFunctionZ.num_poly` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `TransferFunctionZ.order` | A | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `dsp/ztrans` | `TransferFunctionZ.to_dict` | C | `test_e04_explainable_engineering_deep.py::test_e04_w02_bounds_and_equivalence` |
| `dsp/ztrans` | `complementary_z` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `delay_coeffs` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `feedback_z` | B | `test_signals_oracle_core_math.py::test_series_and_feedback_match_scipy_polynomials` |
| `dsp/ztrans` | `make_hz` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `sensitivity_z` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/ztrans` | `series_z` | B | `test_signals_oracle_core_math.py::test_series_and_feedback_match_scipy_polynomials` |
| `dsp/ztrans` | `z_pair` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/margins_d` | `digital_margins` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/margins_d` | `gain_crossovers_d` | C | `test_signals_oracle_core_math.py::test_digital_crossovers_match_the_analytic_loop` |
| `dsp/margins_d` | `phase_crossovers_d` | C | `test_signals_oracle_core_math.py::test_digital_crossovers_match_the_analytic_loop` |
| `dsp/report` | `DspDocument.create` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/report` | `DspDocument.digest` | B | `test_circuits_ci15_touchstone.py::test_parametros_s_de_un_circuito_ida_y_vuelta` |
| `dsp/report` | `DspDocument.to_dict` | C | `test_e04_explainable_engineering_deep.py::test_e04_w02_bounds_and_equivalence` |
| `dsp/report` | `compare` | B | `test_e04_explainable_engineering_deep.py::test_e04_m04_monte_carlo_samples_and_seed` |
| `dsp/report` | `dumps` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/report` | `loads` | C | `test_circuits_ci15_previos2.py::test_bom_csv_lo_lee_el_modulo_csv_con_las_mismas_columnas` |
| `dsp/report` | `replay` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |

## 6. Filtros FIR

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `template` | `FilterTemplate.from_db` | A | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `template` | `FilterTemplate.from_hz` | A | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `template` | `FilterTemplate.from_tolerances` | A | `test_signals_fir_window_official_vtu.py::test_band_filters_fail_closed_without_two_cutoffs` |
| `template` | `FilterTemplate.transition_band_F` | B | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `template` | `require_single_band` | B | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `fir_design` | `FIRDesignResult.L` | A | `test_signals_exam_acceptance.py::test_es03_exam_2020_2021_triangular_window_reading` |
| `fir_design` | `FIRDesignResult.M` | A | `test_signals_exam_acceptance.py::test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` |
| `fir_design` | `FIRDesignResult.h` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `fir_design` | `classify_fir_linear_phase` | C | `test_signals_multirate_quantize_stft.py::test_classify_fir_linear_phase_all_four_types` |
| `fir_design` | `design_fir_frequency_sampling` | A | `test_signals_exam_practice_cases.py::test_es38_regresion_muestreo_en_frecuencia_excluido` |
| `fir_design` | `design_fir_window` | A | `test_signals_fir_window_official_vtu.py::test_official_window_method_coefficients` |
| `fir_design` | `estimate_firpm_order` | A | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `fir_parks_mcclellan` | `ParksMcClellanResult.h` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `fir_parks_mcclellan` | `design_fir_parks_mcclellan` | C | `test_signals_fir_parks_mcclellan.py::test_parks_mcclellan_lowpass_meets_template_and_equiripple` |
| `fir_parks_mcclellan` | `design_fir_parks_mcclellan_bands` | C | `test_signals_fir_parks_mcclellan.py::test_parks_mcclellan_type_ii_even_length_and_forced_zero` |
| `fir_parks_mcclellan` | `find_minimal_parks_mcclellan_length` | C | `test_signals_fir_parks_mcclellan.py::test_find_minimal_length_meets_template` |
| `fir_parks_mcclellan` | `fir_magnitude_response` | C | `test_signals_fir_parks_mcclellan.py::test_parks_mcclellan_beats_window_method_same_length` |
| `fir_window_template` | `WindowTemplateDesign.meets_template` | A | `test_signals_exam_practice_cases.py::test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser` |
| `fir_window_template` | `WindowTemplateDesign.stopband_attenuation_db` | B | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `fir_window_template` | `design_fir_window_for_template` | A | `test_signals_exam_practice_cases.py::test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser` |
| `fir_window_template` | `kaiser_beta` | C | `test_signals_fir_window_template.py::test_kaiser_beta_matches_scipy` |
| `fir_window_template` | `measure_template_errors` | B | `test_signals_oracle_filters_audio.py::test_template_errors_and_attenuation` |
| `dsp/filters` | `bilinear_back` | B | `test_signals_oracle_sensitivity.py::test_bilinear_round_trip_and_sample_rate` |
| `dsp/filters` | `bilinear_design` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/filters` | `cascade_evaluate` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/filters` | `fir_group_delay_at` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/filters` | `iir_stability` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/filters` | `linear_phase_report` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |
| `dsp/filters` | `sos_decompose` | C | `test_f8p2_dsp.py::test_p2001_hand_n4` |

## 7. Filtros IIR, precisión y coma fija

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `iir_design` | `IIRDesignResult.direct_form_precision` | A | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `IIRDesignResult.max_pole_modulus` | A | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `IIRDesignResult.order` | A | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `design_butterworth_iir` | A | `test_signals_exam_practice_cases.py::test_es30_p11_butterworth_65_en_sos_estable` |
| `iir_design` | `estimate_butterworth_order` | A | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `iir_design` | `estimate_cauer_order` | A | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `iir_design` | `estimate_chebyshev1_order` | A | `test_signals_exam_acceptance.py::test_es08_filter_order_estimates_slides` |
| `iir_design` | `sv_iir_d2` | C | `test_signals_direct_form_precision.py::test_demonstrated_divergence_of_the_engine_direct_form` |
| `iir_prototypes` | `AnalogPrototypeResult.magnitude_at` | C | `test_signals_iir_prototypes.py::test_analog_prototypes_dc_and_edges` |
| `iir_prototypes` | `analog_iir_prototype` | C | `test_signals_iir_prototypes.py::test_analog_prototypes_dc_and_edges` |
| `iir_prototypes` | `design_iir` | C | `test_signals_iir_prototypes.py::test_estimate_chebyshev2_order_search` |
| `iir_prototypes` | `design_iir_digital` | C | `test_signals_iir_prototypes.py::test_design_iir_bandpass_and_bandstop` |
| `iir_prototypes` | `elliptic_f_incomplete` | C | `test_signals_oracle_filters_audio.py::test_incomplete_elliptic_integral_matches_scipy` |
| `iir_prototypes` | `elliptic_k_complete` | C | `test_signals_iir_prototypes.py::test_jacobi_sn_identities` |
| `iir_prototypes` | `estimate_chebyshev2_order` | A | `test_signals_exam_practice_cases.py::test_es29_p11_ordenes_de_las_cuatro_familias` |
| `iir_prototypes` | `iir_magnitude_response` | C | `test_signals_edge_dimensions.py::test_iir__nyquist` |
| `iir_prototypes` | `jacobi_sncndn` | C | `test_signals_iir_prototypes.py::test_jacobi_sn_identities` |
| `biquad_sos` | `BiquadCascade.evaluate_z` | A | `test_signals_exam_tanda3.py::test_es100_g10_2022_media_movil_5_derivado` |
| `biquad_sos` | `BiquadCascade.filter` | A | `test_signals_exam_global.py::test_es126_eth_p1_tono_por_recursivo` |
| `biquad_sos` | `BiquadCascade.frequency_response` | B | `test_f8e_dependent_sources.py::test_transfer_complex_emergent_ac` |
| `biquad_sos` | `BiquadCascade.from_poles_zeros` | B | `test_signals_oracle_filters_audio.py::test_cascade_from_poles_zeros_matches_scipy_zpk` |
| `biquad_sos` | `BiquadCascade.from_tf` | B | `test_signals_biquad_sos.py::test_biquad_cascade_from_tf_and_topologies` |
| `biquad_sos` | `BiquadCascade.group_delay` | A | `test_signals_exam_group_delay_detection.py::test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` |
| `biquad_sos` | `BiquadCascade.is_stable` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `biquad_sos` | `BiquadCascade.num_sections` | B | `test_signals_biquad_sos.py::test_biquad_cascade_from_tf_and_topologies` |
| `biquad_sos` | `BiquadCascade.total_order` | B | `test_signals_oracle_filters_audio.py::test_cascade_from_poles_zeros_matches_scipy_zpk` |
| `biquad_sos` | `BiquadSection.evaluate_z` | A | `test_signals_exam_tanda3.py::test_es100_g10_2022_media_movil_5_derivado` |
| `biquad_sos` | `BiquadSection.is_stable` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `biquad_sos` | `BiquadSection.natural_freq` | C | `test_signals_biquad_sos.py::test_biquad_section_fundamentals` |
| `biquad_sos` | `BiquadSection.poles` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `biquad_sos` | `BiquadSection.q_factor` | C | `test_signals_biquad_sos.py::test_biquad_section_fundamentals` |
| `biquad_sos` | `BiquadSection.zeros` | A | `test_circuits_mit_ocw_6003_examenes.py::test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial` |
| `biquad_sos` | `CodeGenerator.generate_c_cmsis_dsp` | C | `test_signals_exhaustive_audit.py::test_audit_phase4_biquad_from_tf_leading_zero_gain` |
| `biquad_sos` | `CodeGenerator.generate_c_standalone` | C | `test_signals_exhaustive_audit.py::test_audit_phase4_biquad_from_tf_leading_zero_gain` |
| `biquad_sos` | `CodeGenerator.generate_matlab` | C | `test_signals_oracle_filters_audio.py::test_generated_sources_carry_the_coefficients` |
| `biquad_sos` | `CodeGenerator.generate_python_scipy` | C | `test_signals_oracle_filters_audio.py::test_generated_sources_carry_the_coefficients` |
| `biquad_sos` | `FixedPointQuantizer.quantize_cascade` | C | `test_signals_biquad_sos.py::test_fixed_point_quantization_and_limit_cycle` |
| `biquad_sos` | `FixedPointQuantizer.quantize_val` | C | `test_signals_lab_boundaries.py::test_biquad_quantizer_is_the_fixed_point_engine` |
| `biquad_sos` | `FixedPointQuantizer.simulate_zero_input_limit_cycle` | C | `test_signals_oracle_filters_audio.py::test_zero_input_limit_cycle_detects_rounding_oscillation` |
| `biquad_sos` | `group_delay` | A | `test_signals_exam_group_delay_detection.py::test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` |
| `biquad_sos` | `polynomial_group_delay` | B | `test_signals_oracle_filters_audio.py::test_group_delay_matches_scipy_and_linear_phase` |
| `direct_form_precision` | `DirectFormPrecision.stability_margin` | C | `test_signals_direct_form_precision.py::test_single_real_pole_bound_is_tiny` |
| `direct_form_precision` | `analyze_direct_form_precision` | B | `test_signals_direct_form_precision.py::test_no_realised_instability_is_missed_on_random_pole_sets` |
| `fixed_point_dsp` | `FixedPointFormat.integer_bits` | C | `test_signals_fixed_point_dsp.py::test_accumulator_format_growth` |
| `fixed_point_dsp` | `FixedPointFormat.max_code` | B | `test_signals_fixed_point_oracles.py::test_wrap_is_numpy_twos_complement_cast` |
| `fixed_point_dsp` | `FixedPointFormat.max_value` | A | `test_signals_exam_practice_cases.py::test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` |
| `fixed_point_dsp` | `FixedPointFormat.min_code` | B | `test_signals_fixed_point_oracles.py::test_wrap_is_numpy_twos_complement_cast` |
| `fixed_point_dsp` | `FixedPointFormat.min_value` | A | `test_signals_exam_practice_cases.py::test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo` |
| `fixed_point_dsp` | `FixedPointFormat.step` | A | `test_signals_exam_global.py::test_es110_tudelft_q1_energia_soporte_laplace` |
| `fixed_point_dsp` | `accumulator_format` | C | `test_signals_fixed_point_dsp.py::test_accumulator_format_growth` |
| `fixed_point_dsp` | `estimate_dsp_cost` | C | `test_signals_fixed_point_dsp.py::test_dsp_cost_model` |
| `fixed_point_dsp` | `fixed_point_biquad_df1` | C | `test_signals_edge_dimensions.py::test_punto_fijo__polos` |
| `fixed_point_dsp` | `fixed_point_fir_filter` | B | `test_signals_fixed_point_oracles.py::test_fir_matches_numpy_integer_convolution` |
| `fixed_point_dsp` | `fixed_point_sqnr_db` | C | `test_signals_fixed_point_dsp.py::test_sqnr_and_noise_power` |
| `fixed_point_dsp` | `quantization_noise_power` | C | `test_signals_fixed_point_dsp.py::test_sqnr_and_noise_power` |
| `fixed_point_dsp` | `quantize_fixed_point` | B | `test_signals_fixed_point_oracles.py::test_wrap_is_numpy_twos_complement_cast` |

## 8. Multitasa y transformadas

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `multirate` | `downsample` | C | `test_signals_edge_dimensions.py::test_multirrate__corta` |
| `multirate` | `resample_rational` | C | `test_signals_exhaustive_audit.py::test_audit_phase3_rational_resampling_origin_alignment` |
| `multirate` | `upsample` | C | `test_signals_edge_dimensions.py::test_multirrate__nyquist` |
| `polyphase_multirate` | `characterize_multirate` | C | `test_signals_polyphase_multirate.py::test_downsample_polyphase_antialias_attenuation_measured` |
| `polyphase_multirate` | `downsample_polyphase` | C | `test_signals_polyphase_multirate.py::test_downsample_polyphase_matches_direct_all_phases` |
| `polyphase_multirate` | `downsample_polyphase_signal` | C | `test_signals_polyphase_multirate.py::test_polyphase_signal_wrappers_preserve_rate` |
| `polyphase_multirate` | `polyphase_decomposition` | C | `test_signals_oracle_core_math.py::test_polyphase_and_staircase` |
| `polyphase_multirate` | `polyphase_reconstruction` | C | `test_signals_oracle_core_math.py::test_polyphase_and_staircase` |
| `polyphase_multirate` | `resample_polyphase` | C | `test_signals_polyphase_multirate.py::test_resample_polyphase_matches_direct` |
| `polyphase_multirate` | `upsample_polyphase` | C | `test_signals_polyphase_multirate.py::test_upsample_polyphase_matches_direct` |
| `polyphase_multirate` | `upsample_polyphase_signal` | C | `test_signals_polyphase_multirate.py::test_polyphase_signal_wrappers_preserve_rate` |
| `discrete_transforms` | `dct_ii` | C | `test_signals_discrete_transforms.py::test_dct_orthonormal_roundtrip_and_parseval` |
| `discrete_transforms` | `dct_ii_2d` | C | `test_signals_discrete_transforms.py::test_dct2d_roundtrip` |
| `discrete_transforms` | `idct_ii` | C | `test_signals_discrete_transforms.py::test_dct_orthonormal_roundtrip_and_parseval` |
| `discrete_transforms` | `idct_ii_2d` | C | `test_signals_discrete_transforms.py::test_dct2d_roundtrip` |
| `discrete_transforms` | `klt_reconstruct` | C | `test_signals_discrete_transforms.py::test_klt_recovers_known_variances` |
| `discrete_transforms` | `klt_transform` | C | `test_signals_discrete_transforms.py::test_klt_recovers_known_variances` |
| `discrete_transforms` | `qmf_analysis` | C | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |
| `discrete_transforms` | `qmf_synthesis` | C | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |
| `discrete_transforms` | `reconstruction_max_abs_error` | C | `test_signals_ui_engine_helpers.py::test_reconstruction_max_abs_error` |
| `discrete_transforms` | `wavelet_dwt` | C | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |
| `discrete_transforms` | `wavelet_idwt` | C | `test_signals_discrete_transforms.py::test_qmf_and_wavelet_perfect_reconstruction` |

## 9. Procesos, detección, estimación y adaptativo

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `stochastic_processes` | `covariance_properties` | C | `test_signals_edge_dimensions.py::test_procesos__mal_condicionado` |
| `stochastic_processes` | `ergodicity_report` | C | `test_signals_monte_carlo_theory.py::test_ergodicity_report_matches_the_ar1_theory` |
| `stochastic_processes` | `estimate_autocorrelation` | C | `test_signals_stochastic_processes.py::test_autocorrelation_estimators_match_definition` |
| `stochastic_processes` | `estimate_cross_correlation` | C | `test_signals_stochastic_processes.py::test_cross_correlation_peak_at_delay` |
| `stochastic_processes` | `generate_ar1_process` | B | `test_signals_monte_carlo_theory.py::test_ar1_variance_and_lag1_correlation` |
| `stochastic_processes` | `generate_arma_process` | B | `test_signals_monte_carlo_theory.py::test_ma_and_arma_variance` |
| `stochastic_processes` | `generate_ma_process` | B | `test_signals_monte_carlo_theory.py::test_ma_and_arma_variance` |
| `stochastic_processes` | `output_psd_from_filter` | C | `test_signals_stochastic_processes.py::test_output_psd_from_filter_white_input` |
| `stochastic_processes` | `stochastic_scene_ar1` | C | `test_signals_edge_dimensions.py::test_procesos__ventana` |
| `stochastic_processes` | `symmetric_eigen_decomposition` | B | `test_signals_stochastic_processes.py::test_symmetric_eigen_decomposition_vs_numpy` |
| `stochastic_processes` | `theoretical_autocorrelation_ar1` | C | `test_signals_edge_dimensions.py::test_procesos__polos` |
| `stochastic_processes` | `theoretical_psd_ar1` | C | `test_signals_edge_dimensions.py::test_procesos__nyquist` |
| `stochastic_processes` | `theoretical_psd_arma` | C | `test_signals_stochastic_processes.py::test_ma_arma_psd_parseval_and_sample_variance` |
| `stochastic_processes` | `theoretical_psd_ma` | C | `test_signals_stochastic_processes.py::test_ma_arma_psd_parseval_and_sample_variance` |
| `stochastic_processes` | `toeplitz_covariance_matrix` | C | `test_signals_stochastic_processes.py::test_toeplitz_and_psd_properties` |
| `empirical_distribution` | `gaussian_pdf` | C | `test_signals_curve_renderers.py::test_histogram_density_counts_and_normalisation` |
| `empirical_distribution` | `histogram_density` | C | `test_signals_curve_renderers.py::test_histogram_density_counts_and_normalisation` |
| `empirical_distribution` | `histogram_equalization` | A | `test_signals_exam_group_delay_detection.py::test_es178_unr_cs474_ecualizacion_de_histograma_3x3` |
| `error_surface` | `autocorrelation_mse_statistics` | A | `test_signals_exam_group_delay_detection.py::test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` |
| `error_surface` | `error_surface_contours` | C | `test_signals_curve_renderers.py::test_error_surface_contours_satisfy_cost_identity` |
| `error_surface` | `sample_mse_statistics` | C | `test_signals_curve_renderers.py::test_sample_statistics_minimum_is_the_empirical_wiener_filter` |
| `error_surface` | `wiener_cost` | C | `test_signals_curve_renderers.py::test_error_surface_contours_satisfy_cost_identity` |
| `wiener_filtering` | `design_wiener_filter` | C | `test_signals_adaptive_filtering.py::test_lms_nlms_identify_and_converge_to_wiener` |
| `wiener_filtering` | `design_wiener_from_correlations` | C | `test_signals_wiener_filtering.py::test_wiener_empirical_matches_theory` |
| `wiener_filtering` | `design_wiener_noncausal` | B | `test_signals_oracle_core_math.py::test_noncausal_wiener_recovers_a_two_sided_filter` |
| `wiener_filtering` | `design_wiener_predictor` | C | `test_signals_wiener_filtering.py::test_wiener_predictor_ar1` |
| `wiener_filtering` | `wiener_denoise_spectral` | C | `test_signals_wiener_filtering.py::test_wiener_spectral_gain_and_denoise` |
| `wiener_filtering` | `wiener_mmse_theory_from_correlations` | C | `test_signals_wiener_filtering.py::test_wiener_empirical_matches_theory` |
| `wiener_filtering` | `wiener_noise_cancellation` | C | `test_signals_wiener_filtering.py::test_wiener_noise_cancellation` |
| `wiener_filtering` | `wiener_spectral_gain` | C | `test_signals_wiener_filtering.py::test_wiener_spectral_gain_and_denoise` |
| `adaptive_filtering` | `adaptive_noise_cancellation` | B | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `adaptive_system_identification` | B | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `coefficient_misalignment` | B | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `estimate_convergence_time` | C | `test_signals_adaptive_filtering.py::test_learning_curve_and_convergence_time` |
| `adaptive_filtering` | `learning_curve_mse` | B | `test_signals_oracle_sensitivity.py::test_adaptive_defaults_step_and_metrics` |
| `adaptive_filtering` | `lms_filter` | C | `test_signals_adaptive_filtering.py::test_lms_nlms_identify_and_converge_to_wiener` |
| `adaptive_filtering` | `lms_misadjustment` | C | `test_signals_adaptive_filtering.py::test_stability_bounds_and_misadjustment_theory` |
| `adaptive_filtering` | `lms_stability_bound` | B | `test_signals_edge_dimensions.py::test_adaptativo__mal_condicionado` |
| `adaptive_filtering` | `nlms_misadjustment` | C | `test_signals_adaptive_filtering.py::test_stability_bounds_and_misadjustment_theory` |
| `adaptive_filtering` | `rls_filter` | C | `test_signals_adaptive_filtering.py::test_rls_matches_least_squares_and_tracks` |
| `adaptive_filtering` | `steady_state_mse` | B | `test_signals_ui_engine_helpers.py::test_steady_state_mse` |
| `signal_detection` | `binary_known_signal_detector` | C | `test_signals_detection_densities.py::test_areas_match_a_monte_carlo_of_the_detector` |
| `signal_detection` | `binary_performance_analytic` | C | `test_signals_detection_densities.py::test_laws_and_areas_match_integration` |
| `signal_detection` | `binary_performance_colored` | C | `test_signals_signal_detection.py::test_colored_noise_whitening` |
| `signal_detection` | `binary_performance_ml` | A | `test_signals_exam_group_delay_detection.py::test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` |
| `signal_detection` | `binary_statistic_densities` | A | `test_signals_exam_group_delay_detection.py::test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` |
| `signal_detection` | `chi2_survival` | C | `test_signals_signal_detection.py::test_energy_detector_against_chi2_values` |
| `signal_detection` | `cholesky_decomposition` | B | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `signal_detection` | `energy_detector_performance` | C | `test_signals_signal_detection.py::test_energy_detector_against_chi2_values` |
| `signal_detection` | `mary_detector` | C | `test_signals_signal_detection.py::test_mary_detector_and_union_bound` |
| `signal_detection` | `q_inverse` | C | `test_signals_edge_dimensions.py::test_deteccion__ber_baja` |
| `signal_detection` | `roc_binary` | C | `test_signals_curve_renderers.py::test_roc_curve_matches_q_function_oracle` |
| `signal_detection` | `simulate_detection_mc` | B | `test_signals_monte_carlo_impairments_theory.py::test_binary_detection_is_calibrated_across_200_seeds` |
| `signal_detection` | `union_bound_error_mary` | C | `test_signals_signal_detection.py::test_mary_detector_and_union_bound` |
| `signal_detection` | `whiten_colored_signal` | C | `test_signals_signal_detection.py::test_colored_noise_whitening` |
| `parameter_estimation` | `amplitude_estimation_mc` | C | `test_signals_curve_renderers.py::test_estimator_variance_tracks_crb` |
| `parameter_estimation` | `crlb_amplitude` | C | `test_signals_curve_renderers.py::test_estimator_variance_tracks_crb` |
| `parameter_estimation` | `crlb_frequency` | C | `test_signals_parameter_estimation.py::test_quadrature_and_frequency_estimation` |
| `parameter_estimation` | `estimate_amplitude_map` | C | `test_signals_parameter_estimation.py::test_amplitude_ml_mc_matches_crlb` |
| `parameter_estimation` | `estimate_amplitude_ml` | C | `test_signals_parameter_estimation.py::test_amplitude_ml_mc_matches_crlb` |
| `parameter_estimation` | `estimate_ar_burg` | C | `test_signals_parameter_estimation.py::test_ar_estimators_agree_on_ar1_and_ar2` |
| `parameter_estimation` | `estimate_ar_covariance` | C | `test_signals_parameter_estimation.py::test_ar_estimators_agree_on_ar1_and_ar2` |
| `parameter_estimation` | `estimate_ar_yule_walker` | C | `test_signals_parameter_estimation.py::test_ar_estimators_agree_on_ar1_and_ar2` |
| `parameter_estimation` | `estimate_channel_ls` | C | `test_signals_parameter_estimation.py::test_channel_estimation_ls_mmse` |
| `parameter_estimation` | `estimate_channel_mmse` | C | `test_signals_parameter_estimation.py::test_channel_estimation_ls_mmse` |
| `parameter_estimation` | `estimate_delay_ml` | C | `test_signals_parameter_estimation.py::test_delay_estimation_fractional` |
| `parameter_estimation` | `estimate_doppler_shift` | C | `test_signals_parameter_estimation.py::test_doppler_shift_is_frequency_offset` |
| `parameter_estimation` | `estimate_frequency_ml` | C | `test_signals_edge_dimensions.py::test_estimacion__nyquist` |
| `parameter_estimation` | `estimate_quadrature_ls` | C | `test_signals_parameter_estimation.py::test_quadrature_and_frequency_estimation` |
| `parameter_estimation` | `estimator_mc` | B | `test_signals_monte_carlo_theory.py::test_estimator_mc_on_the_sample_mean` |
| `parameter_estimation` | `levinson_durbin` | A | `test_signals_exam_global2.py::test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion` |
| `parameter_estimation` | `matrix_inverse` | B | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `parameter_estimation` | `noise_sigma_for_snr_db` | B | `test_signals_ui_engine_helpers.py::test_noise_sigma_reproduces_snr` |
| `parameter_estimation` | `solve_linear_system` | B | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `measurement_uncertainty` | `ResidualBudget.summary` | C | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `UncertaintyBudget.random_half_width` | C | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `UncertaintyBudget.summary` | C | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `binomial_two_sided_p` | C | `test_signals_measurement_uncertainty.py::test_binomial_two_sided_matches_scipy` |
| `measurement_uncertainty` | `budget_from_counts` | C | `test_signals_experiment_record.py::test_record_carries_acquisition_and_uncertainty` |
| `measurement_uncertainty` | `budget_from_residuals` | C | `test_signals_measurement_uncertainty.py::test_residual_budget_separates_noise_from_model_error` |
| `measurement_uncertainty` | `budget_from_samples` | C | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `measurement_uncertainty` | `chi2_sf` | C | `test_signals_measurement_uncertainty.py::test_chi2_sf_matches_scipy` |
| `measurement_uncertainty` | `regularized_beta` | C | `test_signals_measurement_uncertainty.py::test_regularized_beta_matches_scipy` |
| `measurement_uncertainty` | `regularized_gamma_q` | C | `test_signals_measurement_uncertainty.py::test_regularized_gamma_matches_scipy` |
| `measurement_uncertainty` | `student_t_quantile` | C | `test_signals_measurement_uncertainty.py::test_student_t_matches_scipy` |
| `measurement_uncertainty` | `student_t_sf2` | C | `test_signals_measurement_uncertainty.py::test_student_t_matches_scipy` |
| `gaussian_q` | `q_func` | C | `test_signals_boundary_precision.py::test_q_function_within_one_ulp` |

## 10. Modulación y comunicaciones digitales

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `modulation` | `allocate_fdm_carriers` | C | `test_signals_system_operators.py::test_fdm_spacing_and_allocation` |
| `modulation` | `check_fdm_spectral_overlap` | A | `test_signals_exam_tanda1.py::test_es62_final_2023q1_muestreo_banda_5b` |
| `modulation` | `demodulate_am` | C | `test_signals_exhaustive_audit.py::test_am_coherent_demodulation_and_fdm` |
| `modulation` | `fdm_band_layout` | C | `test_signals_ui_dataflow_audit.py::test_fdm_band_layout_and_evaluation_rate` |
| `modulation` | `fdm_dsb_sampling_check` | A | `test_signals_exam_tanda1.py::test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas` |
| `modulation` | `fdm_evaluation_rate_hz` | C | `test_signals_ui_dataflow_audit.py::test_fdm_band_layout_and_evaluation_rate` |
| `modulation` | `fdm_guard_bands_hz` | A | `test_signals_exam_acceptance.py::test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` |
| `modulation` | `fdm_min_carrier_spacing_hz` | A | `test_signals_exam_acceptance.py::test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` |
| `modulation` | `fdm_min_sampling_hz` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `modulation` | `fdm_occupied_band` | C | `test_signals_widget_label_inversion.py::test_fdm_bands_and_overlap_follow_engine` |
| `modulation` | `fdm_total_bandwidth_hz` | A | `test_signals_exam_tanda1.py::test_es62_final_2023q1_muestreo_banda_5b` |
| `modulation` | `modulate_am` | C | `test_signals_exhaustive_audit.py::test_am_coherent_demodulation_and_fdm` |
| `modulation` | `pack_fdm_channels` | A | `test_signals_exam_acceptance.py::test_es07_exam_2025_reverberator_and_fdm_limits` |
| `modulation` | `sampled_spectrum_period_hz` | A | `test_signals_exam_tanda1.py::test_es62_final_2023q1_muestreo_banda_5b` |
| `modulation` | `tdm_demultiplex` | C | `test_signals_trs.py::test_tdm_multiplex_roundtrip_and_rates` |
| `modulation` | `tdm_multiplex` | C | `test_signals_edge_dimensions.py::test_modulacion__corta` |
| `trs_analog` | `analyze_am_modulation` | C | `test_signals_trs.py::test_am_analysis_and_waveforms` |
| `trs_analog` | `analyze_fm_modulation` | C | `test_signals_exhaustive_audit.py::test_trs_telecom_modules` |
| `trs_analog` | `bessel_j` | C | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_analog` | `demodulate_fm_signal` | C | `test_signals_trs.py::test_fm_demodulate_recovers_tone` |
| `trs_analog` | `generate_am_dsb_lc` | C | `test_signals_trs.py::test_am_analysis_and_waveforms` |
| `trs_analog` | `generate_am_dsb_sc` | C | `test_signals_trs.py::test_am_analysis_and_waveforms` |
| `trs_analog` | `generate_fm_signal` | C | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_analog` | `generate_ssb` | C | `test_signals_audit_fixes.py::test_generate_ssb_rejects_unknown_sideband` |
| `trs_analog` | `snr_post_detection_am` | C | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_analog` | `snr_post_detection_fm` | C | `test_signals_trs.py::test_fm_analysis_carson_and_bessel` |
| `trs_digital` | `ber_square_qam` | C | `test_signals_certified_rounding.py::test_ber_is_correctly_rounded_from_the_exact_db_definition` |
| `trs_digital` | `bits_per_symbol_by_name` | C | `test_signals_ui_engine_helpers.py::test_theoretical_ber_by_name_and_bits` |
| `trs_digital` | `compute_ber` | B | `test_signals_edge_dimensions.py::test_modulacion__ber_baja` |
| `trs_digital` | `compute_ber_curve` | C | `test_signals_trs.py::test_constellations_and_ber` |
| `trs_digital` | `compute_line_code_psd` | C | `test_signals_trs.py::test_line_codes_and_psd` |
| `trs_digital` | `compute_line_code_psd_result` | C | `test_signals_audit_fixes.py::test_line_code_psd_separates_dc_line_from_continuous` |
| `trs_digital` | `es_n0_db_from_eb_n0` | B | `test_signals_ui_engine_helpers.py::test_es_n0_from_eb_n0` |
| `trs_digital` | `generate_eye_diagram_traces` | C | `test_signals_exhaustive_audit.py::test_trs_telecom_modules` |
| `trs_digital` | `generate_line_code_waveform` | C | `test_signals_audit_fixes.py::test_line_code_waveform_validates_bits_and_samples` |
| `trs_digital` | `get_constellation_ideal_points` | B | `test_signals_monte_carlo_impairments_theory.py::test_noisy_constellation_noise_variance_for_other_constellations` |
| `trs_digital` | `raised_cosine_bandwidth` | C | `test_signals_ui_engine_helpers.py::test_raised_cosine_bandwidth` |
| `trs_digital` | `raised_cosine_pulse` | C | `test_signals_boundary_precision.py::test_raised_cosine_pulses_within_one_ulp` |
| `trs_digital` | `root_raised_cosine_pulse` | C | `test_signals_boundary_precision.py::test_raised_cosine_pulses_within_one_ulp` |
| `trs_digital` | `shannon_spectral_efficiency` | C | `test_signals_boundary_precision.py::test_shannon_spectral_efficiency_within_one_ulp` |
| `trs_digital` | `simulate_noisy_constellation` | B | `test_signals_monte_carlo_impairments_theory.py::test_noisy_constellation_noise_variance_for_other_constellations` |
| `trs_digital` | `theoretical_ber_by_name` | C | `test_signals_ui_engine_helpers.py::test_theoretical_ber_by_name_and_bits` |
| `advanced_constellations` | `constellation_decision_boundaries` | C | `test_signals_oracle_sensitivity.py::test_apsk_inner_ring_and_rectangular_boundaries` |
| `advanced_constellations` | `generate_apsk16_points` | B | `test_signals_monte_carlo_impairments_theory.py::test_16apsk_ser_and_ber_inside_the_grid_oracle_interval` |
| `advanced_constellations` | `generate_qam256_points` | B | `test_signals_monte_carlo_impairments_theory.py::test_gaussian_phase_jitter_on_16qam_inside_the_interval` |
| `advanced_constellations` | `get_gray_code_table` | C | `test_signals_lab_boundaries.py::test_qam256_and_gray_table_come_from_comms` |
| `eye_diagram_persistence` | `EyePersistenceData.eye_height_fraction_of_polar_ideal` | C | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.eye_width_fraction` | C | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_pp_seconds` | C | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_pp_ui` | C | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_rms_seconds` | C | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `EyePersistenceData.jitter_rms_ui` | C | `test_signals_ui_engine_helpers.py::test_eye_metrics_are_relative_to_the_symbol_period` |
| `eye_diagram_persistence` | `generate_eye_persistence` | C | `test_signals_trs_advanced.py::test_eye_persistence_generation_and_metrics` |
| `eye_diagram_persistence` | `get_standard_eye_mask` | C | `test_signals_trs_advanced.py::test_eye_persistence_generation_and_metrics` |
| `dtmf` | `closest_key_tone_pair` | A | `test_signals_exam_practice_cases.py::test_es32_p5_par_de_tonos_mas_proximo_frente_al_lobulo_del_triangulo` |
| `dtmf` | `detect_dtmf_key` | C | `test_signals_calculators_dtmf_welch.py::test_dtmf_generation_and_detection_all_keys` |
| `dtmf` | `generate_dtmf_tone` | C | `test_signals_calculators_dtmf_welch.py::test_dtmf_generation_and_detection_all_keys` |
| `dtmf_sequences` | `DTMFSequenceDialer.dial_sequence` | B | `test_signals_monte_carlo_theory.py::test_dtmf_dial_noise_power_matches_the_snr` |
| `dtmf_sequences` | `DTMFStreamDecoder.decode_stream` | C | `test_signals_audio_lab.py::test_dtmf_dialing_and_streaming_decoder` |

## 11. Codificación de canal

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `block_codes` | `HammingCode.k` | A | `test_circuits_mit_ocw_6003_examenes.py::test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial` |
| `block_codes` | `HammingCode.n` | A | `test_signals_exam_acceptance.py::test_es09_exam_2024_accumulator_regimes_and_dtmf` |
| `block_codes` | `block_deinterleave` | C | `test_signals_channel_coding.py::test_block_interleaver_inverse` |
| `block_codes` | `block_interleave` | C | `test_signals_channel_coding.py::test_block_interleaver_inverse` |
| `block_codes` | `hamming_decode` | C | `test_signals_channel_coding.py::test_hamming_exhaustive_single_error` |
| `block_codes` | `hamming_encode` | C | `test_signals_channel_coding.py::test_hamming_exhaustive_single_error` |
| `convolutional_codes` | `convolutional_encode` | C | `test_signals_channel_coding.py::test_viterbi_soft_awgn` |
| `convolutional_codes` | `viterbi_decode` | C | `test_signals_channel_coding.py::test_viterbi_soft_awgn` |
| `turbo_codes` | `llr_bpsk` | C | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `turbo_codes` | `turbo_decode` | C | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `turbo_codes` | `turbo_encode` | C | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `turbo_codes` | `turbo_interleaver` | C | `test_signals_channel_coding.py::test_turbo_decode_noiseless_and_iteration_gain` |
| `ldpc_codes` | `construct_ldpc_code` | C | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `ldpc_codes` | `ldpc_decode_bp` | C | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `ldpc_codes` | `ldpc_encode` | C | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `ldpc_codes` | `ldpc_syndrome` | C | `test_signals_channel_coding.py::test_ldpc_encode_syndrome_and_bp_correction` |
| `polar_codes` | `polar_encode` | B | `test_signals_oracle_core_math.py::test_polar_code_against_generator_matrix` |
| `polar_codes` | `polar_frozen_set` | B | `test_signals_oracle_core_math.py::test_polar_code_against_generator_matrix` |
| `polar_codes` | `polar_sc_decode` | B | `test_signals_oracle_core_math.py::test_polar_code_against_generator_matrix` |

## 12. Canal, multiportadora, sincronización y arrays

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `channel_impairments` | `apply_channel_impairments` | C | `test_signals_trs_advanced.py::test_channel_impairments_simulation` |
| `channel_impairments` | `calculate_evm_mer` | C | `test_signals_oracle_sensitivity.py::test_evm_mer_by_hand` |
| `monte_carlo_ber` | `simulate_monte_carlo_ber` | B | `test_signals_monte_carlo_impairments_theory.py::test_gaussian_phase_jitter_on_16qam_inside_the_interval` |
| `monte_carlo_ber` | `wilson_score_interval` | C | `test_signals_measurement_uncertainty.py::test_count_budget_reuses_wilson_and_exact_test` |
| `ofdm_modulation` | `apply_cfo` | C | `test_signals_ofdm_modulation.py::test_ofdm_cfo_cp_estimator_and_correction` |
| `ofdm_modulation` | `apply_multipath_channel` | B | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_chain_with_short_cp_matches_an_independent_linear_model` |
| `ofdm_modulation` | `channel_frequency_response` | C | `test_signals_ofdm_modulation.py::test_ofdm_roundtrip_and_multipath_within_cp` |
| `ofdm_modulation` | `constellation_points` | B | `test_signals_monte_carlo_impairments_theory.py::test_gaussian_phase_jitter_on_16qam_inside_the_interval` |
| `ofdm_modulation` | `correct_cfo` | C | `test_signals_ofdm_modulation.py::test_ofdm_cfo_cp_estimator_and_correction` |
| `ofdm_modulation` | `equalize_symbol` | C | `test_signals_edge_dimensions.py::test_ofdm__mal_condicionado` |
| `ofdm_modulation` | `estimate_channel_ls_pilots` | B | `test_signals_monte_carlo_impairments_theory.py::test_pilot_ls_estimator_follows_the_model_used_by_the_oracle` |
| `ofdm_modulation` | `estimate_ofdm_cfo_cp` | B | `test_signals_monte_carlo_impairments_theory.py::test_cp_cfo_estimator_variance_matches_its_first_order_theory` |
| `ofdm_modulation` | `ofdm_clip` | C | `test_signals_ofdm_modulation.py::test_papr_analytic_extremes_and_clipping` |
| `ofdm_modulation` | `ofdm_demodulate` | B | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_chain_with_short_cp_matches_an_independent_linear_model` |
| `ofdm_modulation` | `ofdm_modulate` | B | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_chain_with_short_cp_matches_an_independent_linear_model` |
| `ofdm_modulation` | `papr_db` | C | `test_signals_ofdm_modulation.py::test_papr_analytic_extremes_and_clipping` |
| `ofdm_modulation` | `simulate_ofdm_ber` | B | `test_signals_monte_carlo_impairments_theory.py::test_ofdm_multipath_without_equalisation_inside_the_exact_interval` |
| `mimo_communications` | `alamouti_decode` | C | `test_signals_mimo_communications.py::test_alamouti_exact_noiseless` |
| `mimo_communications` | `alamouti_decode_2x2` | C | `test_signals_mimo_communications.py::test_alamouti_exact_noiseless` |
| `mimo_communications` | `alamouti_encode` | C | `test_signals_mimo_communications.py::test_alamouti_exact_noiseless` |
| `mimo_communications` | `complex_matrix_inverse` | B | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `mimo_communications` | `generate_rayleigh_channel` | B | `test_signals_monte_carlo_theory.py::test_rayleigh_channel_has_unit_mean_power` |
| `mimo_communications` | `gram_matrix` | C | `test_signals_mimo_communications.py::test_rayleigh_channel_seeded_and_gram_psd` |
| `mimo_communications` | `hermitian` | B | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `mimo_communications` | `matmul` | C | `test_signals_mimo_communications.py::test_precoders_power_and_zf_identity` |
| `mimo_communications` | `mimo_capacity` | B | `test_signals_mimo_communications.py::test_singular_values_and_capacity_vs_numpy` |
| `mimo_communications` | `mimo_capacity_waterfilling` | B | `test_signals_mimo_communications.py::test_singular_values_and_capacity_vs_numpy` |
| `mimo_communications` | `mrc_combine` | C | `test_signals_mimo_communications.py::test_mrc_combine_exact` |
| `mimo_communications` | `precoder_mmse` | C | `test_signals_mimo_communications.py::test_precoders_power_and_zf_identity` |
| `mimo_communications` | `precoder_mrt` | B | `test_signals_oracle_core_math.py::test_complex_algebra_matches_numpy` |
| `mimo_communications` | `precoder_zf` | C | `test_signals_edge_dimensions.py::test_mimo__mal_condicionado` |
| `mimo_communications` | `simulate_diversity_ber` | C | `test_signals_mimo_communications.py::test_diversity_ber_ordering` |
| `mimo_communications` | `singular_values_squared` | B | `test_signals_mimo_communications.py::test_singular_values_and_capacity_vs_numpy` |
| `carrier_symbol_synchronization` | `estimate_cfo_kay` | B | `test_signals_carrier_symbol_synchronization.py::test_kay_cfo_estimator_accuracy` |
| `carrier_symbol_synchronization` | `estimate_timing_offset_ml` | C | `test_signals_carrier_symbol_synchronization.py::test_timing_ml_finds_offset_and_symbols` |
| `carrier_symbol_synchronization` | `extract_symbols_at_timing` | C | `test_signals_carrier_symbol_synchronization.py::test_timing_ml_finds_offset_and_symbols` |
| `carrier_symbol_synchronization` | `gardner_error` | C | `test_signals_carrier_symbol_synchronization.py::test_gardner_error_zero_crossing_and_recovery` |
| `carrier_symbol_synchronization` | `gardner_timing_recovery` | C | `test_signals_carrier_symbol_synchronization.py::test_gardner_error_zero_crossing_and_recovery` |
| `carrier_symbol_synchronization` | `rrc_pulse_train` | B | `test_signals_carrier_symbol_synchronization.py::test_kay_cfo_estimator_accuracy` |
| `carrier_symbol_synchronization` | `simulate_pll` | B | `test_signals_carrier_symbol_synchronization.py::test_pll_locks_to_cfo` |
| `sensor_array_processing` | `apply_array_delays` | C | `test_signals_sensor_array_processing.py::test_das_beamform_at_true_angle_reconstructs` |
| `sensor_array_processing` | `array_response` | C | `test_signals_edge_dimensions.py::test_sensores__aliasing` |
| `sensor_array_processing` | `delay_and_sum_beamform` | C | `test_signals_sensor_array_processing.py::test_das_beamform_at_true_angle_reconstructs` |
| `sensor_array_processing` | `direction_vector` | B | `test_signals_oracle_core_math.py::test_direction_expression_and_knots` |
| `sensor_array_processing` | `estimate_delay_between_sensors` | C | `test_signals_sensor_array_processing.py::test_delay_between_sensors_and_tdoa_localization` |
| `sensor_array_processing` | `estimate_direction_of_arrival` | C | `test_signals_sensor_array_processing.py::test_doa_with_2d_array_resolves_azimuth` |
| `sensor_array_processing` | `kalman_track` | C | `test_signals_sensor_array_processing.py::test_kalman_track_beats_raw_measurements` |
| `sensor_array_processing` | `localize_source_tdoa` | C | `test_signals_sensor_array_processing.py::test_delay_between_sensors_and_tdoa_localization` |
| `sensor_array_processing` | `mvdr_beamformer` | C | `test_signals_edge_dimensions.py::test_sensores__mal_condicionado` |
| `sensor_array_processing` | `range_from_roundtrip_delay` | C | `test_signals_sensor_array_processing.py::test_delay_between_sensors_and_tdoa_localization` |
| `sensor_array_processing` | `steering_vector` | C | `test_signals_edge_dimensions.py::test_sensores__corta` |
| `radar_doppler` | `doppler_shift_hz` | A | `test_signals_exam_acceptance.py::test_es23_exam_segon_parcial_2024_radar_doppler_velocity` |
| `radar_doppler` | `radial_velocity_from_doppler` | A | `test_signals_exam_acceptance.py::test_es23_exam_segon_parcial_2024_radar_doppler_velocity` |
| `trs_noise_link` | `StageNoise.equivalent_temp_at` | C | `test_signals_certified_rounding.py::test_friis_and_fspl_are_correctly_rounded` |
| `trs_noise_link` | `StageNoise.equivalent_temp_k` | C | `test_signals_oracle_core_math.py::test_stage_noise` |
| `trs_noise_link` | `StageNoise.gain_linear` | C | `test_signals_certified_rounding.py::test_friis_and_fspl_are_correctly_rounded` |
| `trs_noise_link` | `StageNoise.is_passive_attenuator` | C | `test_signals_certified_rounding.py::test_passive_attenuator_decision_is_exact` |
| `trs_noise_link` | `StageNoise.noise_factor` | C | `test_signals_oracle_core_math.py::test_stage_noise` |
| `trs_noise_link` | `StageNoise.noise_factor_at` | C | `test_signals_certified_rounding.py::test_friis_and_fspl_are_correctly_rounded` |
| `trs_noise_link` | `compute_free_space_path_loss` | C | `test_signals_boundary_precision.py::test_fspl_and_friis_within_one_ulp` |
| `trs_noise_link` | `compute_friis_cascade` | C | `test_signals_audit_fixes.py::test_friis_passive_stage_honors_reference_temperature` |
| `trs_noise_link` | `compute_link_budget` | C | `test_signals_boundary_precision.py::test_link_budget_receiver_temperature_has_no_cancellation` |

## 13. RF y líneas

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `transmission_lines` | `calculate_insertion_loss_db` | B | `test_signals_lab_boundaries.py::test_lumped_and_line_two_ports_and_insertion_loss` |
| `transmission_lines` | `calculate_mismatch_loss_db` | C | `test_signals_boundary_precision.py::test_vswr_return_and_mismatch_loss_within_one_ulp` |
| `transmission_lines` | `calculate_propagation_constant` | C | `test_signals_certified_rounding.py::test_rf_adapters_are_correctly_rounded` |
| `transmission_lines` | `calculate_return_loss_db` | C | `test_signals_boundary_precision.py::test_vswr_return_and_mismatch_loss_within_one_ulp` |
| `transmission_lines` | `calculate_return_loss_db_from_load` | C | `test_signals_boundary_precision.py::test_total_reflection_is_decided_on_the_exact_gamma` |
| `transmission_lines` | `calculate_vswr` | C | `test_signals_boundary_precision.py::test_vswr_return_and_mismatch_loss_within_one_ulp` |
| `transmission_lines` | `calculate_vswr_from_load` | C | `test_signals_boundary_precision.py::test_total_reflection_is_decided_on_the_exact_gamma` |
| `transmission_lines` | `calculate_wavelength` | C | `test_signals_certified_rounding.py::test_rf_adapters_are_correctly_rounded` |
| `transmission_lines` | `fractional_bandwidth_pct` | B | `test_signals_ui_engine_helpers.py::test_rf_display_quantities` |
| `transmission_lines` | `impedance_from_normalized` | C | `test_signals_lab_boundaries.py::test_rf_wavelength_beta_and_normalisation` |
| `transmission_lines` | `input_impedance_line` | B | `test_signals_lab_boundaries.py::test_rf_input_impedance_and_rotation_delegate` |
| `transmission_lines` | `load_reflection_coefficient` | C | `test_signals_boundary_precision.py::test_reflection_coefficient_within_one_ulp` |
| `transmission_lines` | `load_reflection_summary` | B | `test_signals_widget_engine_moves.py::test_reflection_summary_closed_form` |
| `transmission_lines` | `normalized_impedance` | C | `test_signals_certified_rounding.py::test_rf_adapters_are_correctly_rounded` |
| `transmission_lines` | `phase_velocity_from_velocity_factor` | B | `test_signals_ui_engine_helpers.py::test_rf_display_quantities` |
| `transmission_lines` | `reflection_at_distance` | B | `test_signals_lab_boundaries.py::test_rf_input_impedance_and_rotation_delegate` |
| `transmission_lines` | `reflection_polar_deg` | B | `test_signals_ui_engine_helpers.py::test_rf_display_quantities` |
| `transmission_lines` | `solve_double_stub_matching` | C | `test_signals_certified_two_port.py::test_matching_bands_are_gone` |
| `transmission_lines` | `solve_single_stub_matching` | B | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |
| `s_parameters` | `SMatrix.delta` | A | `test_signals_exam_global2.py::test_es138_berkeley_sp21_p2_clasificacion` |
| `s_parameters` | `SMatrix.forward_gain_db` | C | `test_signals_lab_boundaries.py::test_rf_sentinels_removed` |
| `s_parameters` | `SMatrix.insertion_loss_db` | C | `test_f8p3_rf.py::test_p3035_margins_battery` |
| `s_parameters` | `SMatrix.is_lossless` | B | `test_signals_certified_two_port.py::test_tolerance_predicates_decide_on_exact_values` |
| `s_parameters` | `SMatrix.is_reciprocal` | B | `test_signals_certified_two_port.py::test_exact_zeros_and_singularities` |
| `s_parameters` | `SMatrix.is_symmetric` | B | `test_signals_certified_two_port.py::test_exact_zeros_and_singularities` |
| `s_parameters` | `SMatrix.mixed_reference` | C | `test_signals_lab_boundaries.py::test_stub_sweep_is_a_true_two_port_with_load_reference` |
| `s_parameters` | `SMatrix.renormalized` | A | `test_signals_rf_official_validation.py::test_steer_pad_design_20db_75ohm_canonical` |
| `s_parameters` | `SMatrix.return_loss_port1_db` | C | `test_signals_rf_touchstone.py::test_s_matrix_properties_and_attenuator` |
| `s_parameters` | `SMatrix.return_loss_port2_db` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `s_parameters` | `SMatrix.stability_k_factor` | B | `test_signals_certified_two_port.py::test_smatrix_scalars_are_correctly_rounded` |
| `s_parameters` | `SMatrix.vswr_port1` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `s_parameters` | `SMatrix.vswr_port2` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `s_parameters` | `abcd_to_s` | B | `test_signals_boundary_precision.py::test_abcd_to_s_does_not_reject_a_non_singular_network_by_float_cancellation` |
| `s_parameters` | `cascade_abcd` | B | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `cascade_s_matrices` | B | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `design_pi_attenuator` | A | `test_signals_rf_official_validation.py::test_lessons_in_electric_circuits_pi_table_50ohm` |
| `s_parameters` | `design_t_attenuator` | A | `test_signals_rf_official_validation.py::test_steer_pad_design_20db_75ohm_signals_adapter` |
| `s_parameters` | `s_matrix_attenuator` | B | `test_signals_certified_two_port.py::test_extreme_loss_does_not_overflow` |
| `s_parameters` | `s_matrix_series_z` | B | `test_signals_lab_boundaries.py::test_lumped_and_line_two_ports_and_insertion_loss` |
| `s_parameters` | `s_matrix_shunt_y` | B | `test_signals_lab_boundaries.py::test_lumped_and_line_two_ports_and_insertion_loss` |
| `s_parameters` | `s_matrix_stub` | B | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |
| `s_parameters` | `s_matrix_transmission_line` | B | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |
| `s_parameters` | `s_to_abcd` | B | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `s_to_y` | B | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `s_to_z` | B | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `y_to_s` | B | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `s_parameters` | `z_to_s` | B | `test_signals_certified_two_port.py::test_conversions_are_correctly_rounded_end_to_end` |
| `touchstone_io` | `SParameterSweep.bandwidth_below_threshold` | C | `test_signals_rf_touchstone.py::test_broadband_simulation_and_resonance` |
| `touchstone_io` | `SParameterSweep.min_s11` | C | `test_signals_rf_touchstone.py::test_broadband_simulation_and_resonance` |
| `touchstone_io` | `SParameterSweep.s11_complex` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s11_db` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s11_forward_db` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s12_db` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s21_complex` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s21_db` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `SParameterSweep.s22_db` | C | `test_signals_oracle_core_math.py::test_s_parameter_derived_quantities` |
| `touchstone_io` | `export_touchstone_s2p` | C | `test_signals_lab_boundaries.py::test_touchstone_export_renormalises_instead_of_mislabelling` |
| `touchstone_io` | `parse_touchstone_s2p` | B | `test_signals_certified_touchstone_smith.py::test_reading_ma_db_is_correctly_rounded` |
| `touchstone_io` | `simulate_stub_matched_network` | B | `test_signals_certified_two_port.py::test_line_stub_and_sweep_are_correctly_rounded` |

## 14. Audio

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `audio_synthesis` | `AcousticAliasingEngine.calculate_aliases` | C | `test_signals_audio_lab.py::test_acoustic_aliasing_engine` |
| `audio_synthesis` | `AcousticAliasingEngine.simulate_aliasing` | C | `test_signals_audio_lab.py::test_acoustic_aliasing_engine` |
| `audio_synthesis` | `AudioSynthesizer.generate_chirp` | B | `test_signals_oracle_sensitivity.py::test_generators_sample_by_sample` |
| `audio_synthesis` | `AudioSynthesizer.generate_multitone` | B | `test_signals_oracle_sensitivity.py::test_generators_sample_by_sample` |
| `audio_synthesis` | `AudioSynthesizer.generate_pink_noise` | B | `test_signals_monte_carlo_theory.py::test_pink_noise_halves_its_power_density_per_octave` |
| `audio_synthesis` | `AudioSynthesizer.generate_sine` | B | `test_signals_oracle_sensitivity.py::test_generators_sample_by_sample` |
| `audio_synthesis` | `AudioSynthesizer.generate_white_noise` | B | `test_signals_monte_carlo_theory.py::test_white_noise_is_uniform_with_variance_a2_over_3` |
| `audio_filtering` | `AudioFilterEngine.design_bandpass_biquad` | B | `test_signals_oracle_filters_audio.py::test_rbj_biquads_meet_their_defining_gains` |
| `audio_filtering` | `AudioFilterEngine.design_highpass_biquad` | B | `test_signals_oracle_filters_audio.py::test_rbj_biquads_meet_their_defining_gains` |
| `audio_filtering` | `AudioFilterEngine.design_lowpass_biquad` | B | `test_signals_oracle_filters_audio.py::test_filter_audio_equals_scipy_lfilter` |
| `audio_filtering` | `AudioFilterEngine.design_notch_biquad` | B | `test_signals_oracle_filters_audio.py::test_rbj_biquads_meet_their_defining_gains` |
| `audio_filtering` | `AudioFilterEngine.filter_audio` | B | `test_signals_oracle_filters_audio.py::test_filter_audio_equals_scipy_lfilter` |
| `audio_dither` | `AudioDitherQuantizer.quantize` | B | `test_signals_monte_carlo_impairments_theory.py::test_noise_shaping_error_is_first_difference_of_white_noise` |
| `audio_wav_io` | `WavData.summary` | C | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `audio_wav_io` | `WavEncodeReport.acquisition` | C | `test_signals_data_provenance_io.py::test_normalisation_gain_and_clipping_are_reported` |
| `audio_wav_io` | `WavEncodeReport.summary` | C | `test_signals_measurement_uncertainty.py::test_sample_budget_matches_scipy_interval` |
| `audio_wav_io` | `duration_seconds` | C | `test_signals_oracle_filters_audio.py::test_wav_rate_and_duration` |
| `audio_wav_io` | `encode_wav` | C | `test_signals_data_provenance_io.py::test_unity_gain_round_trip_within_half_lsb` |
| `audio_wav_io` | `load_wav_bytes` | C | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_wav_io` | `load_wav_file` | C | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_wav_io` | `load_wav_file_with_acquisition` | C | `test_signals_data_provenance_io.py::test_save_and_load_file_with_acquisition` |
| `audio_wav_io` | `load_wav_with_acquisition` | C | `test_signals_data_provenance_io.py::test_info_chunk_carries_engine_and_record` |
| `audio_wav_io` | `read_wav_info` | C | `test_signals_data_provenance_io.py::test_info_chunk_carries_engine_and_record` |
| `audio_wav_io` | `save_wav_file` | C | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_wav_io` | `validate_wav_sample_rate` | C | `test_signals_oracle_filters_audio.py::test_wav_rate_and_duration` |
| `audio_wav_io` | `write_wav_bytes` | C | `test_signals_audio_lab.py::test_wav_io_roundtrip` |
| `audio_playback` | `AudioPlaybackService.play_samples` | C | `test_signals_oracle_core_math.py::test_audio_playback_reports_whether_it_could_play` |
| `audio_playback` | `AudioPlaybackService.play_wav_bytes` | C | `test_signals_oracle_core_math.py::test_audio_playback_reports_whether_it_could_play` |
| `audio_playback` | `AudioPlaybackService.stop` | B | `test_signals_fir_window_template.py::test_design_meets_the_template_on_an_independent_grid` |

## 15. Imagen y vídeo

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `jpeg_baseline` | `amplitude_bits` | C | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `code_block` | B | `test_signals_jpeg_baseline.py::test_wallace_exact_coefficient_confirmed_with_scipy` |
| `jpeg_baseline` | `decode_jpeg_gray` | B | `test_signals_jpeg_baseline.py::test_libjpeg_files_decode_in_the_engine` |
| `jpeg_baseline` | `encode_jpeg_gray` | C | `test_signals_jpeg_baseline.py::test_zero_run_longer_than_sixteen_uses_zrl` |
| `jpeg_baseline` | `entropy_code_block` | C | `test_signals_jpeg_baseline.py::test_wallace_reconstruction_and_stream_from_the_printed_coefficients` |
| `jpeg_baseline` | `huffman_codes` | C | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `magnitude_category` | C | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `quantize_block` | C | `test_signals_oracle_core_math.py::test_jpeg_primitives_follow_t81` |
| `jpeg_baseline` | `reconstruct_block` | C | `test_signals_jpeg_baseline.py::test_wallace_reconstruction_and_stream_from_the_printed_coefficients` |
| `jpeg_baseline` | `round_half_away` | B | `test_signals_jpeg_baseline.py::test_round_half_away_regression` |
| `media_compression` | `compress_audio_dct` | B | `test_signals_media_profiles.py::test_audio_dct_profile_against_scipy_and_parseval` |
| `media_compression` | `compress_image_grayscale` | B | `test_signals_jpeg_baseline.py::test_engine_files_decode_in_libjpeg` |
| `media_compression` | `compress_video_dct` | B | `test_signals_motion_compensation.py::test_motion_compensation_beats_dpcm_on_moving_content` |
| `media_compression` | `jpeg_quantization_table` | B | `test_signals_jpeg_baseline.py::test_quantization_tables_equal_libjpeg_at_every_quality` |
| `media_compression` | `lpc_encode` | B | `test_signals_media_profiles.py::test_lpc_profile_against_solve_toeplitz` |
| `media_compression` | `lpc_synthesis` | B | `test_signals_media_profiles.py::test_lpc_profile_against_solve_toeplitz` |
| `media_compression` | `psnr_db` | B | `test_signals_motion_compensation.py::test_motion_compensation_beats_dpcm_on_moving_content` |
| `media_profiles` | `profile` | C | `test_signals_media_profiles.py::test_catalogue_is_well_formed` |
| `media_quality_metrics` | `bits_per_pixel` | B | `test_signals_jpeg_baseline.py::test_engine_files_decode_in_libjpeg` |
| `media_quality_metrics` | `bits_per_sample` | B | `test_signals_media_quality_metrics.py::test_psnr_and_rates` |
| `media_quality_metrics` | `psnr_db_8bit` | B | `test_signals_media_quality_metrics.py::test_psnr_and_rates` |
| `media_quality_metrics` | `segmental_snr_db` | B | `test_signals_media_profiles.py::test_audio_dct_profile_against_scipy_and_parseval` |
| `media_quality_metrics` | `ssim` | B | `test_signals_media_quality_metrics.py::test_ssim_matches_scikit_image` |
| `motion_compensation` | `compensate` | C | `test_signals_motion_compensation.py::test_global_translation_recovers_the_vector` |
| `motion_compensation` | `estimate_motion` | B | `test_signals_motion_compensation.py::test_matches_an_independent_brute_force_search` |

## 16. Calculadoras

| Módulo | Función | Clase | Test que la respalda |
|---|---|---|---|
| `calculators` | `alpha_to_delta` | A | `test_signals_exam_practice_cases.py::test_es27_p10_tolerancias_de_la_plantilla` |
| `calculators` | `da_reconstruction_compensation` | C | `test_signals_calculators_dtmf_welch.py::test_calculators_da_compensation` |
| `calculators` | `db_calculator` | C | `test_signals_calculators_dtmf_welch.py::test_calculators_decibels_and_pitfall` |
| `calculators` | `db_to_ratio` | C | `test_signals_calculators_dtmf_welch.py::test_calculators_decibels_and_pitfall` |
| `calculators` | `delta_to_alpha` | C | `test_signals_calculators_dtmf_welch.py::test_calculators_filter_tolerances_and_roundtrip` |
| `calculators` | `effective_impulse_duration` | C | `test_signals_calculators_dtmf_welch.py::test_calculators_effective_impulse_duration` |
| `calculators` | `spectral_resolution_calculator` | C | `test_signals_calculators_dtmf_welch.py::test_calculators_spectral_resolution` |
