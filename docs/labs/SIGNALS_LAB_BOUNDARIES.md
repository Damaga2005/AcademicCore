# SignalsLab — fronteras con otros Labs (SIG-GAP-07)

Generado por `tools/signals_lab_boundaries.py --write`; verificado por `tests/test_signals_lab_boundaries_inventory.py`. No editar a mano.

## 1. Motores canónicos y ownership

| Dominio | Motor canónico (Decimal) | Owner | Uso desde Signals |
|---|---|---|---|
| Líneas, Γ, VSWR, Smith, stubs, redes ABCD/S, Rollett, Touchstone | `circuits.rf.*`, `circuits.circuits.touchstone` | CircuitsLab | adaptadores float en `transmission_lines`, `s_parameters`, `touchstone_io` |
| Q gaussiana, constelaciones, Gray | `circuits.comms.metrics`, `circuits.comms.constellation` | CircuitsLab (comms) | `gaussian_q`, `advanced_constellations`, `ofdm_modulation` |
| Friis, kTB, FSPL, EIRP, Prx, G/T | `circuits.satcom.noise`, `circuits.satcom.link` | AerospaceLab (SIGNALS_LAB §38) | `trs_noise_link` |
| Punto fijo / cuantización | `signals.fixed_point_dsp` (DigitalLab DL-20 sin realización) | SignalsLab, contrato `FIXED_POINT_CONVENTIONS` | `biquad_sos.FixedPointQuantizer` |

## 2. Inventario de nombres frontera (71: 40 DELEGA, 16 PROPIO, 15 DATOS)

`alcanza` = resultado del análisis AST transitivo (no de la tabla).

| Nombre | Clase | Destino canónico / motivo | alcanza | Pruebas |
|---|---|---|---|---|
| `transmission_lines.calculate_wavelength` | DELEGA | `rf.primitives.wavelength` | sí | 2 |
| `transmission_lines.phase_velocity_from_velocity_factor` | PROPIO | vp = VF·c0, conversión de entrada de la UI (SIG-GAP-03); sin cálculo RF | no | 1 |
| `transmission_lines.reflection_polar_deg` | PROPIO | presentación polar (|Γ|, grados) de un Γ ya calculado | no | 1 |
| `transmission_lines.normalized_impedance` | DELEGA | `rf.smith.normalize` | sí | 4 |
| `transmission_lines.impedance_from_normalized` | DELEGA | `rf.smith.denormalize` | sí | 2 |
| `transmission_lines.fractional_bandwidth_pct` | PROPIO | 100·B/f0, aritmética de presentación | no | 1 |
| `transmission_lines.calculate_propagation_constant` | DELEGA | `rf.primitives.phase_constant` (α en Np/m desde dB/m es la conversión del adaptador) | sí | 3 |
| `transmission_lines.load_reflection_coefficient` | DELEGA | `rf.lines.reflection_coefficient` | sí | 3 |
| `transmission_lines.reflection_at_distance` | DELEGA | `rf.smith.rotate_along_line` | sí | 1 |
| `transmission_lines.input_impedance_line` | DELEGA | `rf.lines.input_impedance` (LineZGamma, cargas etiquetadas) | sí | 3 |
| `transmission_lines.calculate_vswr` | DELEGA | `rf.margins.vswr` | sí | 3 |
| `transmission_lines.ReflectionSummary` | DATOS | resultado de `load_reflection_summary` | no | 1 |
| `transmission_lines.load_reflection_summary` | DELEGA | `rf.smith.z_to_gamma` + márgenes canónicos | sí | 3 |
| `transmission_lines.calculate_return_loss_db` | DELEGA | `rf.margins.return_loss_db` | sí | 3 |
| `transmission_lines.calculate_insertion_loss_db` | DELEGA | `rf.margins.insertion_loss_db` | sí | 1 |
| `transmission_lines.calculate_mismatch_loss_db` | DELEGA | `rf.margins.mismatch_loss_db` | sí | 3 |
| `transmission_lines.StubSolution` | DATOS | una solución de stub simple | no | 1 |
| `transmission_lines.SingleStubReport` | DATOS | resultado de `solve_single_stub_matching` | no | 1 |
| `transmission_lines.solve_single_stub_matching` | DELEGA | `rf.matching.single_stub_shunt_match` / `single_stub_series_match`; orden histórico del adaptador | sí | 9 |
| `transmission_lines.DoubleStubReport` | DATOS | resultado de `solve_double_stub_matching` | no | 1 |
| `transmission_lines.solve_double_stub_matching` | PROPIO | doble stub: `rf.matching` no tiene forma cerrada; validado con comprobación independiente (admitancia final = 1) | no | 5 |
| `s_parameters.SMatrix` | DELEGA | `rf.sparams.SParameters`, `rf.margins.rollett_stability`, márgenes canónicos | sí | 4 |
| `s_parameters.s_to_abcd` | DELEGA | `rf.sparams.s_to_abcd` | sí | 3 |
| `s_parameters.abcd_to_s` | DELEGA | `rf.sparams.abcd_to_s` | sí | 2 |
| `s_parameters.s_to_z` | DELEGA | `rf.networks.abcd_to_z` vía ABCD canónico | sí | 2 |
| `s_parameters.z_to_s` | DELEGA | `rf.networks.z_to_abcd` vía ABCD canónico | sí | 2 |
| `s_parameters.s_to_y` | DELEGA | `rf.networks.abcd_to_y` vía ABCD canónico | sí | 2 |
| `s_parameters.y_to_s` | DELEGA | `rf.networks.y_to_abcd` vía ABCD canónico | sí | 2 |
| `s_parameters.cascade_abcd` | DELEGA | `rf.networks.cascade_abcd` | sí | 1 |
| `s_parameters.cascade_s_matrices` | DELEGA | `rf.networks.cascade_abcd` sobre ABCD canónicos | sí | 2 |
| `s_parameters.s_matrix_transmission_line` | DELEGA | γ canónica + `abcd_to_s` canónico | sí | 1 |
| `s_parameters.s_matrix_series_z` | DELEGA | `abcd_to_s` canónico de [[1, Z], [0, 1]] | sí | 1 |
| `s_parameters.s_matrix_shunt_y` | DELEGA | `abcd_to_s` canónico de [[1, 0], [Y, 1]] | sí | 1 |
| `s_parameters.s_matrix_attenuator` | PROPIO | definición del atenuador ideal adaptado (S11 = 0, S21 = 10^(−A/20)); sin cálculo de red | sí | 2 |
| `s_parameters.design_t_attenuator` | PROPIO | diseño de atenuador en T: `circuits.rf` no tiene diseño de atenuadores; validado por análisis de circuito independiente | no | 2 |
| `s_parameters.design_pi_attenuator` | PROPIO | diseño de atenuador en π: `circuits.rf` no tiene diseño de atenuadores; validado por análisis de circuito independiente | no | 2 |
| `s_parameters.s_matrix_stub` | DELEGA | `rf.lines.input_impedance` con carga corta/abierta etiquetada | sí | 2 |
| `touchstone_io.SParameterSweep` | DATOS | barrido de SMatrix con métricas de presentación | sí | 1 |
| `touchstone_io.simulate_stub_matched_network` | DELEGA | `rf.lines.input_impedance` / `reflection_coefficient`; modelo de presentación S21 = sqrt(1 − |Γ|²) propio | sí | 4 |
| `touchstone_io.parse_touchstone_s2p` | DELEGA | `circuits.touchstone.lee_touchstone` / `a_parametros_s` | sí | 4 |
| `touchstone_io.export_touchstone_s2p` | DELEGA | `circuits.touchstone.escribe_touchstone` | sí | 2 |
| `trs_noise_link.StageNoise` | DATOS | etapa (G, NF, T física); la conversión NF → F → Te a t0 es la entrada del adaptador | no | 9 |
| `trs_noise_link.FriisCascadeReport` | DATOS | resultado de `compute_friis_cascade` | no | 1 |
| `trs_noise_link.compute_friis_cascade` | DELEGA | `satcom.noise.friis_temperature` (cascadas parciales) | sí | 9 |
| `trs_noise_link.LinkBudgetParameters` | DATOS | parámetros del balance en dBm/dBi/dB | no | 3 |
| `trs_noise_link.LinkBudgetReport` | DATOS | resultado de `compute_link_budget` | no | 1 |
| `trs_noise_link.compute_free_space_path_loss` | DELEGA | `satcom.link.fspl_db` (exacta) | sí | 2 |
| `trs_noise_link.compute_link_budget` | DELEGA | `satcom.link` (EIRP, FSPL, Prx, G/T) y `satcom.noise.noise_power_w`; sensibilidad y margen propios | sí | 6 |
| `gaussian_q.q_func` | DELEGA | `comms.metrics.q_function` | sí | 9 |
| `advanced_constellations.MappingScheme` | DATOS | enumeración de esquemas | no | 8 |
| `advanced_constellations.AdvancedConstellationPoint` | DATOS | punto (etiqueta Gray, I, Q, índice) | no | 1 |
| `advanced_constellations.get_gray_code_table` | DELEGA | `comms.constellation.gray_code` | sí | 2 |
| `advanced_constellations.generate_qam256_points` | DELEGA | `comms.constellation.mqam_constellation(256)`; orden histórico del adaptador | sí | 3 |
| `advanced_constellations.generate_apsk16_points` | DELEGA | etiquetas `comms.gray_code`; la geometría APSK 4+12 no existe en comms y es propia | sí | 6 |
| `advanced_constellations.constellation_decision_boundaries` | PROPIO | fronteras de decisión de presentación (rejilla/PSK); comms no las ofrece | no | 2 |
| `fixed_point_dsp.FixedPointFormat` | PROPIO | motor canónico de punto fijo (Q(B−F).F en complemento a dos) | no | 10 |
| `fixed_point_dsp.FixedPointValue` | DATOS | código entero, valor, desbordamiento | no | 1 |
| `fixed_point_dsp.quantize_fixed_point` | PROPIO | motor canónico de punto fijo: redondeo y desbordamiento de FIXED_POINT_CONVENTIONS | no | 6 |
| `fixed_point_dsp.quantization_noise_power` | PROPIO | motor canónico de punto fijo: modelo uniforme Δ²/12 | no | 1 |
| `fixed_point_dsp.fixed_point_sqnr_db` | PROPIO | motor canónico de punto fijo: SQNR del formato | no | 1 |
| `fixed_point_dsp.accumulator_format` | PROPIO | motor canónico de punto fijo: crecimiento del acumulador | no | 1 |
| `fixed_point_dsp.FixedPointFirReport` | DATOS | resultado de `fixed_point_fir_filter` | no | 1 |
| `fixed_point_dsp.fixed_point_fir_filter` | PROPIO | motor canónico de punto fijo: FIR entero bit a bit | no | 4 |
| `fixed_point_dsp.FixedPointBiquadReport` | DATOS | resultado de `fixed_point_biquad_df1` | no | 1 |
| `fixed_point_dsp.fixed_point_biquad_df1` | PROPIO | motor canónico de punto fijo: biquad DF-I entero | no | 3 |
| `fixed_point_dsp.DspCostReport` | DATOS | resultado de `estimate_dsp_cost` | no | 1 |
| `fixed_point_dsp.estimate_dsp_cost` | PROPIO | estimación de coste hardware (mult/sumas/memoria/ciclos) | no | 2 |
| `ofdm_modulation.constellation_points` | DELEGA | `comms.constellation` bpsk/qpsk/mqam(16); etiquetas y orden históricos | sí | 2 |
| `biquad_sos.FixedPointQuantizer` | DELEGA | `fixed_point_dsp.quantize_fixed_point` (nearest_even, overflow validado) | sí | 2 |
| `eye_diagram_persistence.generate_eye_persistence` | DELEGA | BER equivalente por Q: `gaussian_q.q_func` → `comms.metrics.q_function` | sí | 4 |
| `trs_digital.q_func` | DELEGA | reexportación de `gaussian_q.q_func` (adaptador histórico) | sí | 9 |

## 3. Huellas de reimplementación (código sin cadenas ni comentarios)

| Huella | Patrón | Apariciones no permitidas |
|---|---|---|
| erfc propia (Q gaussiana) | `\berfc\b` | ninguna |
| FSPL aproximada 32.44 | `\b32\.4[45]\d*\b` | ninguna |
| literal de Boltzmann | `\b1\.38\d*e-23\b` | ninguna |
| centinela 1e9 Ω/S | `complex \( -?1e9|, -?1e9 \)` | ninguna |
| centinela 999 | `\b999(\.0)?\b` | ninguna |

## 4. Separación TRS 230918 ↔ comunicaciones

| Módulo | Bloque | Importa del otro bloque |
|---|---|---|
| `stochastic_processes` | TRS 230918 | — |
| `signal_detection` | TRS 230918 | — |
| `parameter_estimation` | TRS 230918 | — |
| `wiener_filtering` | TRS 230918 | — |
| `adaptive_filtering` | TRS 230918 | — |
| `trs_analog` | comunicaciones | — |
| `trs_digital` | comunicaciones | — |
| `trs_advanced` | comunicaciones | — |
| `trs_noise_link` | comunicaciones | — |
| `advanced_constellations` | comunicaciones | — |
| `channel_impairments` | comunicaciones | — |
| `eye_diagram_persistence` | comunicaciones | — |
| `monte_carlo_ber` | comunicaciones | — |
| `ofdm_modulation` | comunicaciones | — |
| `mimo_communications` | comunicaciones | stochastic_processes (permitido: usa sólo symmetric_eigen_decomposition, utilidad de álgebra lineal; no detección/estimación) |
| `channel_coding` | comunicaciones | — |
| `carrier_symbol_synchronization` | comunicaciones | — |

## 5. Convenciones de punto fijo compartidas con DigitalLab

| Clave | Valor |
|---|---|
| representation | two's complement |
| format | FixedPointFormat(total_bits=B, frac_bits=F): Q(B-F).F, the integer part includes the sign bit |
| value | value = code / 2**F, code in [-2**(B-1), 2**(B-1) - 1] |
| total_bits | 2..64 |
| rounding | nearest_even, nearest_away, truncation, floor |
| default_rounding | nearest_even |
| overflow | saturate, wrap |
| default_overflow | saturate |
| product | frac(a*b) = Fa + Fb; accumulator growth ceil(log2(N)) bits (accumulator_format) |
| noise_model | uniform, step**2 / 12 (quantization_noise_power) |

Otros motores de punto fijo en el dominio: ninguno.

## 6. Fuera de alcance (otros Labs) y hallazgos

| Ruta | Nota |
|---|---|
| `src/academic_core/domain/circuits/circuits/rf_sistemas.py` | CircuitsLab: calculadora de ejercicios `calc_ruido_rf` (Friis en float propio). Signals la contrasta a tres bandas con satcom en las pruebas; no se modifica. |
| `src/academic_core/domain/execution/linkbudget.py` | Presupuesto de enlace de ejecución (otro Lab/capa); no se modifica. |
| `src/academic_core/domain/circuits/orbital/system_model.py` | AerospaceLab: modelo orbital con su propio enlace; ownership AE-12 de docs/roadmap/PENDIENTES_MOTOR_REDISENO_UI.md; no se modifica. |
| `src/academic_core/domain/circuits/satcom/link.py` | Hallazgo AerospaceLab: el docstring de `g_over_t_dbk` dice G/T = Grx − Lrx − 10·log10(Tsys), pero el código no resta Lrx (y C/N0 hereda ese G/T, mientras Pr sí resta Lrx). Signals usa el valor del código; se informa, no se modifica. |

## 7. Límites (lo que no está demostrado)

- La clasificación DELEGA comprueba por AST que el nombre alcanza un motor canónico; no prueba que toda su aritmética pase por él. La equivalencia numérica la prueban, en casos generados y nombrados, las pruebas de contraste de tests/test_signals_lab_boundaries.py.
- Adaptadores float ↔ Decimal: Decimal(repr(float)) a la entrada y float() a la salida; las pruebas usan tolerancias de 1e-9 a 1e-15 según la operación, y no hay garantía de error acotado fuera de los casos probados.
- El doble stub sigue siendo propio de Signals: rf.matching no tiene forma cerrada de doble stub. Se valida con una comprobación independiente (la admitancia final es 1), no contra el motor canónico.
- El modelo de barrido S de simulate_stub_matched_network (S21 = sqrt(1 − |Γ|²), fase real y S22 = S11) es una presentación de Signals, no un cálculo de dos puertas completo.
- DigitalLab DL-20 (punto fijo) no tiene realización: el contrato FIXED_POINT_CONVENTIONS es unilateral hasta que exista y no se ha contrastado con hardware ni con otra implementación.
- Los atenuadores en T y en π son propios de Signals (circuits.rf no diseña atenuadores) y se validan por análisis de circuito independiente en 6 atenuaciones nombradas.
- Las duplicidades de otros Labs (tabla de fuera de alcance) no se unifican: requieren su propio alcance.
- La búsqueda de huellas detecta patrones conocidos; una reimplementación con otra forma no se detectaría.
- Resultados locales: el CI remoto sigue bloqueado por facturación.

## 8. Estado del verificador

Problemas: 0.
