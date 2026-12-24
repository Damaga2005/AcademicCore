# SignalsLab — contrato de adquisición y procedencia (SIG-GAP-05)

Generado por `tools/signals_data_contract.py --write`; lo verifica `tests/test_signals_data_contract.py` (falla si una función sembrada o un campo queda sin clasificar, si hay una celda ✘, si una prueba citada no existe o si este documento está desfasado).

Flujos: 33 (25 funciones sembradas descubiertas por AST + 8 flujos de E/S, exportación, adquisición e incertidumbre). Celdas: 462 = ✔ 189 · n/a 273 · ✘ 0.

Pruebas: `tests/test_signals_experiment_record.py`, `tests/test_signals_data_provenance_io.py`, `tests/test_signals_measurement_uncertainty.py`.

## Matriz

| Flujo | fs | duración | N | cuantización | instrumento | calibración | semilla | versión del motor | parámetros | datos crudos | datos procesados | incertidumbre ≠ discrepancia | reproducción exacta | exportación |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Función sembrada · audio_dither.AudioDitherQuantizer.quantize | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | n/a |
| Función sembrada · audio_synthesis.AudioSynthesizer.generate_white_noise | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · audio_synthesis.AudioSynthesizer.generate_pink_noise | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · channel_impairments.apply_channel_impairments | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | n/a |
| Función sembrada · dtmf_sequences.DTMFSequenceDialer.dial_sequence | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · exercise_generator.generate_exercise | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · eye_pattern.eye | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · ldpc_codes.construct_ldpc_code | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · lti.verify_discrete_system_properties | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | n/a |
| Función sembrada · lti.verify_continuous_system_properties | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | n/a | n/a | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · mimo_communications.generate_rayleigh_channel | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · mimo_communications.simulate_diversity_ber | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · monte_carlo_ber.simulate_monte_carlo_ber | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · ofdm_modulation.simulate_ofdm_ber | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · parameter_estimation.estimator_mc | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | n/a | n/a | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · parameter_estimation.amplitude_estimation_mc | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | n/a |
| Función sembrada · pulse_compression.hits | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · signal_detection.simulate_detection_mc | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | n/a |
| Función sembrada · stochastic_processes.generate_ar1_process | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · stochastic_processes.generate_ma_process | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · stochastic_processes.generate_arma_process | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · stochastic_processes.ergodicity_report | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · stochastic_processes.stochastic_scene_ar1 | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · trs_digital.simulate_noisy_constellation | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| Función sembrada · turbo_codes.turbo_interleaver | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | n/a |
| WAV · escritura (encode_wav, save_wav_file) | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | ✔ |
| WAV · lectura (load_wav_with_acquisition) | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | n/a |
| Señal muestreada `Signal` → AcquisitionInfo | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | n/a | ✔ | n/a | n/a | n/a | n/a | ✔ | ✔ |
| Presupuestos de incertidumbre (measurement_uncertainty) | n/a | n/a | ✔ | n/a | n/a | n/a | n/a | ✔ | ✔ | n/a | ✔ | ✔ | n/a | ✔ |
| Exportación de gráficas · CSV | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | ✔ |
| Exportación de gráficas · SVG | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | ✔ |
| Exportación de gráficas · PNG | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | ✔ |
| Gráficas del panel (todas, ejecución completa) | ✔ | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ | n/a | ✔ | n/a | ✔ | ✔ |

## Evidencia y motivos por flujo

### Función sembrada · audio_dither.AudioDitherQuantizer.quantize

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** ✔ `test_record_json_replay_reproduces`
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · audio_synthesis.AudioSynthesizer.generate_white_noise

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · audio_synthesis.AudioSynthesizer.generate_pink_noise

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · channel_impairments.apply_channel_impairments

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** ✔ `test_record_json_replay_reproduces`
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · dtmf_sequences.DTMFSequenceDialer.dial_sequence

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · exercise_generator.generate_exercise

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · eye_pattern.eye

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · ldpc_codes.construct_ldpc_code

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · lti.verify_discrete_system_properties

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** ✔ `test_record_json_replay_reproduces`
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · lti.verify_continuous_system_properties

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** n/a: el sistema a verificar es una función del usuario: una lambda no se reconstruye desde un fichero y el registro la rechaza (fail-closed); la repetición con la misma semilla sí está probada (`test_user_callables_are_refused_by_the_recorder`)
- **parámetros** n/a: el sistema a verificar es una función del usuario: una lambda no se reconstruye desde un fichero y el registro la rechaza (fail-closed); la repetición con la misma semilla sí está probada (`test_user_callables_are_refused_by_the_recorder`)
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · mimo_communications.generate_rayleigh_channel

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · mimo_communications.simulate_diversity_ber

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · monte_carlo_ber.simulate_monte_carlo_ber

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · ofdm_modulation.simulate_ofdm_ber

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · parameter_estimation.estimator_mc

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** n/a: el estimador es una función del usuario: una lambda no se reconstruye desde un fichero y el registro la rechaza (fail-closed); la repetición con la misma semilla sí está probada (`test_user_callables_are_refused_by_the_recorder`)
- **parámetros** n/a: el estimador es una función del usuario: una lambda no se reconstruye desde un fichero y el registro la rechaza (fail-closed); la repetición con la misma semilla sí está probada (`test_user_callables_are_refused_by_the_recorder`)
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · parameter_estimation.amplitude_estimation_mc

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** ✔ `test_record_json_replay_reproduces`
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · pulse_compression.hits

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · signal_detection.simulate_detection_mc

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** ✔ `test_record_json_replay_reproduces`
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · stochastic_processes.generate_ar1_process

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · stochastic_processes.generate_ma_process

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · stochastic_processes.generate_arma_process

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · stochastic_processes.ergodicity_report

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · stochastic_processes.stochastic_scene_ar1

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · trs_digital.simulate_noisy_constellation

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### Función sembrada · turbo_codes.turbo_interleaver

- **fs** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **duración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **N** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **cuantización** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **instrumento** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **calibración** n/a: la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración son parámetros registrados y el registro admite un AcquisitionInfo (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_default_seed_is_recorded_and_missing_seed_is_refused`
- **versión del motor** ✔ `test_record_json_replay_reproduces`
- **parámetros** ✔ `test_record_json_replay_reproduces`
- **datos crudos** n/a: la función genera los datos: no hay datos crudos de entrada aparte de los parámetros
- **datos procesados** ✔ `test_record_json_replay_reproduces`, `test_same_seed_bit_identical_different_seed_differs`
- **incertidumbre ≠ discrepancia** n/a: resultado de una simulación: su contraste con la teoría (IC) está en SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro (`test_record_carries_acquisition_and_uncertainty`)
- **reproducción exacta** ✔ `test_same_seed_bit_identical_different_seed_differs`, `test_record_json_replay_reproduces`
- **exportación** n/a: el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla

### WAV · escritura (encode_wav, save_wav_file)

- **fs** ✔ `test_low_and_integral_rates_are_kept`, `test_rates_a_header_cannot_hold_are_rejected`
- **duración** ✔ `test_info_chunk_carries_engine_and_record`
- **N** ✔ `test_low_and_integral_rates_are_kept`
- **cuantización** ✔ `test_unity_gain_round_trip_within_half_lsb`, `test_normalisation_gain_and_clipping_are_reported`
- **instrumento** ✔ `test_info_chunk_carries_engine_and_record`
- **calibración** n/a: RIFF/WAV no define un campo de calibración; el registro embebido admite AcquisitionInfo.calibration (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_info_chunk_carries_engine_and_record`
- **versión del motor** ✔ `test_info_chunk_carries_engine_and_record`
- **parámetros** ✔ `test_info_chunk_carries_engine_and_record`
- **datos crudos** ✔ `test_unity_gain_round_trip_within_half_lsb`
- **datos procesados** ✔ `test_normalisation_gain_and_clipping_are_reported`
- **incertidumbre ≠ discrepancia** n/a: E/S sin estimación; el error de cuantización (≤ ½ LSB) está acotado (`test_unity_gain_round_trip_within_half_lsb`)
- **reproducción exacta** ✔ `test_info_chunk_carries_engine_and_record`
- **exportación** ✔ `test_save_and_load_file_with_acquisition`, `test_odd_length_chunks_are_padded`

### WAV · lectura (load_wav_with_acquisition)

- **fs** ✔ `test_low_and_integral_rates_are_kept`
- **duración** ✔ `test_info_chunk_carries_engine_and_record`
- **N** ✔ `test_info_chunk_carries_engine_and_record`
- **cuantización** ✔ `test_reader_keeps_bits_channels_and_states_the_downmix`
- **instrumento** ✔ `test_info_chunk_carries_engine_and_record`, `test_foreign_comment_is_kept_but_not_taken_as_a_record`
- **calibración** n/a: RIFF/WAV no define calibración; si el registro embebido la trae, se recupera (`test_record_carries_acquisition_and_uncertainty`)
- **semilla** ✔ `test_info_chunk_carries_engine_and_record`
- **versión del motor** ✔ `test_info_chunk_carries_engine_and_record`
- **parámetros** ✔ `test_info_chunk_carries_engine_and_record`
- **datos crudos** ✔ `test_reader_keeps_bits_channels_and_states_the_downmix`
- **datos procesados** ✔ `test_reader_keeps_bits_channels_and_states_the_downmix`
- **incertidumbre ≠ discrepancia** n/a: E/S sin estimación
- **reproducción exacta** ✔ `test_info_chunk_carries_engine_and_record`
- **exportación** n/a: es la importación; la exportación es la fila anterior

### Señal muestreada `Signal` → AcquisitionInfo

- **fs** ✔ `test_acquisition_for_signal_uses_fm_or_axis_seconds`
- **duración** ✔ `test_acquisition_for_signal_uses_fm_or_axis_seconds`, `test_inconsistent_acquisition_is_rejected`
- **N** ✔ `test_acquisition_for_signal_uses_fm_or_axis_seconds`
- **cuantización** ✔ `test_acquisition_derives_duration_and_step`, `test_inconsistent_acquisition_is_rejected`
- **instrumento** ✔ `test_acquisition_for_signal_uses_fm_or_axis_seconds`
- **calibración** ✔ `test_record_carries_acquisition_and_uncertainty`
- **semilla** n/a: describe la adquisición, no la genera; la semilla está en el registro del productor
- **versión del motor** ✔ `test_record_carries_acquisition_and_uncertainty`
- **parámetros** n/a: la adquisición no tiene parámetros propios más allá de sus campos
- **datos crudos** n/a: AcquisitionInfo describe los datos; los datos van en el registro o el fichero
- **datos procesados** n/a: ídem
- **incertidumbre ≠ discrepancia** n/a: fila «Presupuestos de incertidumbre»
- **reproducción exacta** ✔ `test_record_carries_acquisition_and_uncertainty`
- **exportación** ✔ `test_record_carries_acquisition_and_uncertainty`

### Presupuestos de incertidumbre (measurement_uncertainty)

- **fs** n/a: el presupuesto se calcula sobre datos ya adquiridos
- **duración** n/a: el presupuesto se calcula sobre datos ya adquiridos
- **N** ✔ `test_more_data_shrink_noise_not_bias`
- **cuantización** n/a: el presupuesto se calcula sobre datos ya adquiridos
- **instrumento** n/a: el presupuesto se calcula sobre datos ya adquiridos
- **calibración** n/a: el presupuesto se calcula sobre datos ya adquiridos
- **semilla** n/a: flujo determinista: no consume aleatoriedad
- **versión del motor** ✔ `test_record_carries_acquisition_and_uncertainty`
- **parámetros** ✔ `test_sample_budget_matches_scipy_interval`
- **datos crudos** n/a: entra la muestra; el presupuesto guarda sus estadísticos
- **datos procesados** ✔ `test_count_budget_reuses_wilson_and_exact_test`
- **incertidumbre ≠ discrepancia** ✔ `test_more_data_shrink_noise_not_bias`, `test_unbiased_model_is_not_flagged_at_the_nominal_rate`, `test_interval_coverage`, `test_residual_budget_separates_noise_from_model_error`, `test_regularized_beta_matches_scipy`, `test_regularized_gamma_matches_scipy`, `test_student_t_matches_scipy`, `test_chi2_sf_matches_scipy`, `test_binomial_two_sided_matches_scipy`, `test_invalid_inputs_are_rejected`
- **reproducción exacta** n/a: cálculo determinista sin semilla
- **exportación** ✔ `test_record_carries_acquisition_and_uncertainty`

### Exportación de gráficas · CSV

- **fs** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **duración** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **N** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **cuantización** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **instrumento** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **calibración** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **semilla** ✔ `test_record_travels_in_csv_svg_and_png`, `test_panel_plots_carry_replayable_records`
- **versión del motor** ✔ `test_csv_carries_engine_digest_and_detects_edits`, `test_record_travels_in_csv_svg_and_png`
- **parámetros** ✔ `test_record_travels_in_csv_svg_and_png`
- **datos crudos** n/a: se exportan los datos dibujados; los crudos se reconstruyen con el registro
- **datos procesados** ✔ `test_csv_carries_engine_digest_and_detects_edits`
- **incertidumbre ≠ discrepancia** n/a: una exportación no estima nada; los presupuestos viajan en el registro adjunto
- **reproducción exacta** ✔ `test_panel_plots_carry_replayable_records`, `test_panel_runs_are_bit_identical`
- **exportación** ✔ `test_csv_carries_engine_digest_and_detects_edits`, `test_record_travels_in_csv_svg_and_png`

### Exportación de gráficas · SVG

- **fs** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **duración** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **N** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **cuantización** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **instrumento** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **calibración** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **semilla** ✔ `test_record_travels_in_csv_svg_and_png`, `test_panel_plots_carry_replayable_records`
- **versión del motor** ✔ `test_record_travels_in_csv_svg_and_png`, `test_svg_and_png_without_record_still_carry_the_engine`
- **parámetros** ✔ `test_record_travels_in_csv_svg_and_png`
- **datos crudos** n/a: se exportan los datos dibujados; los crudos se reconstruyen con el registro
- **datos procesados** ✔ `test_record_travels_in_csv_svg_and_png`, `test_svg_and_png_without_record_still_carry_the_engine`
- **incertidumbre ≠ discrepancia** n/a: una exportación no estima nada; los presupuestos viajan en el registro adjunto
- **reproducción exacta** ✔ `test_panel_plots_carry_replayable_records`, `test_panel_runs_are_bit_identical`
- **exportación** ✔ `test_record_travels_in_csv_svg_and_png`, `test_svg_and_png_without_record_still_carry_the_engine`

### Exportación de gráficas · PNG

- **fs** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **duración** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **N** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **cuantización** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **instrumento** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **calibración** n/a: la exportación copia los datos dibujados y la descripción del productor; fs, N y cuantización viajan en el registro adjunto cuando el productor los declara
- **semilla** ✔ `test_record_travels_in_csv_svg_and_png`, `test_panel_plots_carry_replayable_records`
- **versión del motor** ✔ `test_record_travels_in_csv_svg_and_png`, `test_svg_and_png_without_record_still_carry_the_engine`
- **parámetros** ✔ `test_record_travels_in_csv_svg_and_png`
- **datos crudos** n/a: se exportan los datos dibujados; los crudos se reconstruyen con el registro
- **datos procesados** ✔ `test_record_travels_in_csv_svg_and_png`, `test_svg_and_png_without_record_still_carry_the_engine`
- **incertidumbre ≠ discrepancia** n/a: una exportación no estima nada; los presupuestos viajan en el registro adjunto
- **reproducción exacta** ✔ `test_panel_plots_carry_replayable_records`, `test_panel_runs_are_bit_identical`
- **exportación** ✔ `test_record_travels_in_csv_svg_and_png`, `test_svg_and_png_without_record_still_carry_the_engine`

### Gráficas del panel (todas, ejecución completa)

- **fs** ✔ `test_audio_plots_keep_low_rates_and_reject_non_positive`, `test_sampling_tab_plays_the_rate_on_screen`
- **duración** n/a: las fija cada productor en su descripción; fila de exportación
- **N** n/a: las fija cada productor en su descripción; fila de exportación
- **cuantización** n/a: las fija cada productor en su descripción; fila de exportación
- **instrumento** n/a: las fija cada productor en su descripción; fila de exportación
- **calibración** n/a: las fija cada productor en su descripción; fila de exportación
- **semilla** ✔ `test_panel_plots_carry_replayable_records`
- **versión del motor** ✔ `test_panel_runs_are_bit_identical`
- **parámetros** ✔ `test_panel_plots_carry_replayable_records`
- **datos crudos** n/a: las gráficas muestran datos procesados
- **datos procesados** ✔ `test_panel_runs_are_bit_identical`
- **incertidumbre ≠ discrepancia** n/a: fila «Presupuestos de incertidumbre»
- **reproducción exacta** ✔ `test_panel_runs_are_bit_identical`, `test_panel_plots_carry_replayable_records`
- **exportación** ✔ `test_panel_runs_are_bit_identical`

## Límites (lo que esta matriz no demuestra)

- La reproducción exacta compara digests SHA-256 en este intérprete y plataforma; que otra CPU o libm produzca los mismos bits no está probado (se notificaría como «no reproducido», nunca se ocultaría).
- Las gráficas construidas con varias llamadas (barridos, curvas de aprendizaje, superficie de error) no llevan un registro único: llevan semilla y parámetros en su descripción y su reproducibilidad se prueba ejecutando el panel dos veces (`test_panel_runs_are_bit_identical`). Adjuntan registro reproducible `plot_stochastic`, `plot_stochastic_hist`, `plot_trs_constellation` y, desde el 2026-12-22, `plot_wiener`, `plot_ofdm`, `plot_ofdm_iq` y `plot_sync` (con el estímulo guardado en él: `test_tab_seeded_single_call_plots_carry_a_replayable_record`); el resto de gráficas no lo adjunta.
- Los intervalos suponen muestras i.i.d.; ruido correlado (tamaño efectivo) y colas pesadas no están cubiertos.
- No hay instrumentos físicos en SignalsLab: «instrumento» y «calibración» se conservan como metadatos declarados (AcquisitionInfo, INFO de WAV), sin verificar contra un equipo real.
