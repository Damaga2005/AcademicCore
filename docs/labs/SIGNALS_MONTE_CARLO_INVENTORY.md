# SignalsLab: inventario de Monte Carlo frente a teoría

Generado por `python tools/signals_monte_carlo_inventory.py --write` (SIG-GAP-04 punto 4). El inventario se descubre por AST (funciones públicas con parámetro `seed`/`rng` en `domain/signals`); `tests/test_signals_monte_carlo_inventory.py` falla si alguna queda sin clasificar o si este fichero no coincide con el generado.

Funciones sembradas: 22. no es estimación: 4; teoría: 18. Sin clasificar: 0.

Oráculos (en `tests/test_signals_monte_carlo_theory.py` y `tests/test_signals_monte_carlo_impairments_theory.py`, sin reutilizar el motor): Q(x) = ½·erfc(x/√2); SER exacta de M-QAM cuadrada; BER/SER exactas de QAM cuadrada con media distorsionada (decisión por ejes) para mapeo natural, desequilibrio IQ, DC, Rapp, CFO y, con Gauss-Hermite, jitter de fase; integración en malla girada sobre regiones de Voronoi para 16-APSK (validada contra el oráculo exacto de 16-QAM); BER de QPSK con estimación LS por pilotos (Gauss-Hermite 2-D); BER media Rayleigh/MRC de Proakis (13.4-15); varianzas de AR/MA/ARMA por la respuesta impulsional con `scipy.signal.lfilter`; ruido de dither Δ²/12 + var(d) y, con modelado, e_q(1 − z⁻¹) (varianza Δ²/2, ρ(1) = −½, DEP 4 sen²(πF)·Δ²/4). Intervalos: Clopper-Pearson exacto (`scipy.stats.beta`) para proporciones binomiales, normal con la varianza exacta del oráculo para sumas de errores por símbolo, media entre réplicas cuando hay correlación (pilotos) y χ² para varianzas, todos al 99,9 %. Calibración con varias semillas (QPSK, detección binaria, OFDM): recuento conjunto en el IC, dispersión χ² entre semillas y PIT aleatorizado uniforme (KS).

Defectos encontrados al escribir estas comparaciones (corregidos el 2026-12-20): `generate_arma_process` normalizaba `a` por `a[0]` pero no `b` (proceso escalado por `a[0]` cuando `a[0] ≠ 1`); `simulate_diversity_ber` radiaba 2·Es con Alamouti (sin el 1/√2), con lo que Alamouti 2×1 igualaba a MRC2 en lugar de quedar 3 dB por debajo; `AudioDitherQuantizer.quantize` recortaba `bits` a [1, 16] en silencio; con `NOISE_SHAPING` realimentaba el error total (que ya incluye la realimentación previa): E(z)(1 + z⁻¹) = ruido blanco, un polo en Nyquist y un error que crecía como un paseo aleatorio (varianza ~10⁴·Δ²/12 tras 10⁵ muestras; ahora e_q(1 − z⁻¹), varianza Δ²/2); `simulate_ofdm_ber` aceptaba |cfo_norm| ≥ 1/(2·n_sub), fuera del rango del estimador por CP, y la BER se disparaba sin aviso (ahora falla).

| Función | Estado | Pruebas | Sin teoría / motivo |
|---|---|---|---|
| `audio_dither.AudioDitherQuantizer.quantize` | teoría | `test_dither_error_variance`<br>`test_noise_shaping_error_is_first_difference_of_white_noise` | — |
| `audio_synthesis.AudioSynthesizer.generate_white_noise` | teoría | `test_white_noise_is_uniform_with_variance_a2_over_3` | — |
| `audio_synthesis.AudioSynthesizer.generate_pink_noise` | teoría | `test_pink_noise_halves_its_power_density_per_octave` | — |
| `channel_impairments.apply_channel_impairments` | teoría | `test_qpsk_ber_inside_the_theory_interval`<br>`test_square_qam_ser_inside_the_exact_interval`<br>`test_static_impairments_on_16qam_inside_the_exact_interval`<br>`test_cfo_rotation_on_16qam_inside_the_exact_interval`<br>`test_gaussian_phase_jitter_on_16qam_inside_the_interval` | contrastada a través de la BER/SER de simulate_monte_carlo_ber (la distorsión se transcribe del modelo documentado) |
| `dtmf_sequences.DTMFSequenceDialer.dial_sequence` | teoría | `test_dtmf_dial_noise_power_matches_the_snr` | — |
| `ldpc_codes.construct_ldpc_code` | no es estimación | — | construcción aleatoria de la matriz de paridad; su estructura se prueba en test_signals_channel_coding*.py |
| `lti.verify_discrete_system_properties` | no es estimación | — | verificador empírico: las entradas aleatorias buscan contraejemplos de linealidad/invariancia; un «sí» es evidencia, no una estimación |
| `lti.verify_continuous_system_properties` | no es estimación | — | verificador empírico de propiedades en tiempo continuo (como el discreto) |
| `mimo_communications.generate_rayleigh_channel` | teoría | `test_rayleigh_channel_has_unit_mean_power` | — |
| `mimo_communications.simulate_diversity_ber` | teoría | `test_diversity_ber_inside_the_theory_interval` | — |
| `monte_carlo_ber.simulate_monte_carlo_ber` | teoría | `test_qpsk_ber_inside_the_theory_interval`<br>`test_square_qam_ser_inside_the_exact_interval`<br>`test_engine_wilson_interval_matches_the_closed_form`<br>`test_mapping_ber_and_ser_inside_the_exact_interval`<br>`test_natural_mapping_costs_more_bits_than_gray_on_the_same_symbols`<br>`test_static_impairments_on_16qam_inside_the_exact_interval`<br>`test_cfo_rotation_on_16qam_inside_the_exact_interval`<br>`test_gaussian_phase_jitter_on_16qam_inside_the_interval`<br>`test_16apsk_ser_and_ber_inside_the_grid_oracle_interval`<br>`test_qpsk_ber_is_calibrated_across_40_seeds` | alcance: QPSK, 16/64/256-QAM, 16-APSK, mapeo Gray y natural; cada deterioro (IQ, DC, Rapp, CFO, jitter) y una combinación, sobre 16-QAM; otras combinaciones constelación × deterioro no se contrastan |
| `ofdm_modulation.simulate_ofdm_ber` | teoría | `test_ofdm_awgn_qpsk_ber_inside_the_theory_interval`<br>`test_ofdm_multipath_perfect_csi_ber_inside_the_theory_interval`<br>`test_ofdm_16qam_awgn_mmse_inside_the_exact_interval`<br>`test_ofdm_multipath_without_equalisation_inside_the_exact_interval`<br>`test_ofdm_cfo_inside_the_estimator_range_matches_the_awgn_theory`<br>`test_ofdm_pilot_ls_ber_inside_the_replicate_interval`<br>`test_ofdm_qpsk_is_calibrated_across_30_seeds` | alcance: QPSK y 16QAM; CSI perfecta, por pilotos (canal plano) y sin ecualizar; CFO dentro del rango (estimado sin ruido: idealización del motor); no se contrastan pilotos con multitrayecto ni CP más corto que el canal |
| `parameter_estimation.estimator_mc` | teoría | `test_estimator_mc_on_the_sample_mean` | — |
| `parameter_estimation.amplitude_estimation_mc` | teoría | `test_amplitude_ml_is_unbiased_and_attains_the_crlb` | — |
| `signal_detection.simulate_detection_mc` | teoría | `test_binary_detection_error_inside_the_theory_interval`<br>`test_ternary_detection_inner_symbol_inside_the_theory_interval`<br>`test_binary_detection_is_calibrated_across_40_seeds` | — |
| `stochastic_processes.generate_ar1_process` | teoría | `test_ar1_variance_and_lag1_correlation` | — |
| `stochastic_processes.generate_ma_process` | teoría | `test_ma_and_arma_variance` | — |
| `stochastic_processes.generate_arma_process` | teoría | `test_ma_and_arma_variance` | — |
| `stochastic_processes.ergodicity_report` | teoría | `test_ergodicity_report_matches_the_ar1_theory` | — |
| `stochastic_processes.stochastic_scene_ar1` | teoría | `test_stochastic_scene_autocorrelation_within_bartlett_bands` | — |
| `trs_digital.simulate_noisy_constellation` | teoría | `test_noisy_constellation_noise_variance`<br>`test_noisy_constellation_noise_variance_for_other_constellations`<br>`test_noisy_constellation_phase_jitter_variance_on_8psk` | alcance: QPSK, 8-PSK, 16-QAM y 64-QAM; jitter sobre 8-PSK; BPSK y BFSK no se contrastan |
| `turbo_codes.turbo_interleaver` | no es estimación | — | permutación aleatoria; que es una permutación se prueba en test_signals_edge_dimensions.py::test_codificacion__semillas |

## Qué no está demostrado

- Cada comparación usa semillas fijas: el IC dice que ese resultado es compatible con la teoría; no garantiza que lo sea para toda semilla (con unas 70 comparaciones al 99,9 % se espera un falso fallo cada ~15 cambios de semilla). Las pruebas de calibración con 30-40 semillas amplían la evidencia a esas semillas, no a todas.
- Solo se contrastan los subcasos nombrados en «Pruebas» y en el alcance de cada fila; las combinaciones no citadas (p. ej. deterioros sobre 256-QAM o 16-APSK, pilotos con multitrayecto) no tienen comparación con teoría.
- El oráculo de 16-APSK es una integración numérica (malla σ/25, ±7σ) con error relativo < 0,5 % comprobado sobre 16-QAM; su tolerancia se suma al IC.
- Las fórmulas de referencia suponen los convenios del motor (Es = 1, SNR = Es/N0 por antena o subportadora, ganancia media del canal 1); si el convenio cambia, el oráculo debe revisarse.
