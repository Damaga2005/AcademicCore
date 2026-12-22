# SignalsLab — fronteras con otros Labs (SIG-GAP-07)

Generado por `tools/signals_lab_boundaries.py --write`; verificado por `tests/test_signals_lab_boundaries_inventory.py`. No editar a mano.

## 1. Motores canónicos y ownership

| Dominio | Motor canónico (Decimal) | Owner | Uso desde Signals |
|---|---|---|---|
| Líneas, Γ, VSWR, Smith, stubs, redes ABCD/S, Rollett, Touchstone | `circuits.rf.*`, `circuits.circuits.touchstone` | CircuitsLab | adaptadores float en `transmission_lines`, `s_parameters`, `touchstone_io` |
| Q gaussiana, constelaciones, Gray | `circuits.comms.metrics`, `circuits.comms.constellation` | CircuitsLab (comms) | `gaussian_q`, `advanced_constellations`, `ofdm_modulation` |
| Friis, kTB, FSPL, EIRP, Prx, G/T | `circuits.satcom.noise`, `circuits.satcom.link` | AerospaceLab (SIGNALS_LAB §38) | `trs_noise_link` |
| Punto fijo / cuantización | `signals.fixed_point_dsp` (DigitalLab DL-20 `domain/digital/dsp_hw` contrastado) | SignalsLab, contrato `FIXED_POINT_CONVENTIONS` | `biquad_sos.FixedPointQuantizer` |

## 2. Inventario de nombres frontera (77: 49 DELEGA, 13 PROPIO, 15 DATOS)

`alcanza` = resultado del análisis AST transitivo (no de la tabla).

| Nombre | Clase | Destino canónico / motivo | alcanza | Pruebas |
|---|---|---|---|---|
| `transmission_lines.calculate_wavelength` | DELEGA | `rf.primitives.wavelength` | sí | 3 |
| `transmission_lines.phase_velocity_from_velocity_factor` | PROPIO | vp = VF·c0, conversión de entrada de la UI (SIG-GAP-03); sin cálculo RF | no | 1 |
| `transmission_lines.reflection_polar_deg` | PROPIO | presentación polar (|Γ|, grados) de un Γ ya calculado | sí | 3 |
| `transmission_lines.normalized_impedance` | DELEGA | `rf.smith.normalize` | sí | 5 |
| `transmission_lines.impedance_from_normalized` | DELEGA | `rf.smith.denormalize` | sí | 2 |
| `transmission_lines.fractional_bandwidth_pct` | PROPIO | 100·B/f0, aritmética de presentación | sí | 2 |
| `transmission_lines.calculate_propagation_constant` | DELEGA | `rf.primitives.phase_constant`; α (dB/m → Np/m) y β correctamente redondeados por `certified.rf_lines.propagation_constant` | sí | 6 |
| `transmission_lines.load_reflection_coefficient` | DELEGA | `rf.lines.reflection_coefficient` | sí | 8 |
| `transmission_lines.reflection_at_distance` | DELEGA | `rf.smith.rotate_along_line` | sí | 3 |
| `transmission_lines.input_impedance_line` | DELEGA | `rf.lines.input_impedance` (LineZGamma, cargas etiquetadas) | sí | 7 |
| `transmission_lines.calculate_vswr` | DELEGA | `rf.margins.vswr` (valor devuelto: redondeo correcto certificado de `certified.rf_lines.vswr`) | sí | 10 |
| `transmission_lines.calculate_vswr_from_load` | DELEGA | `rf.margins.vswr_from_load` (valor devuelto: redondeo correcto certificado de `certified.rf_lines.vswr_from_load`) | sí | 4 |
| `transmission_lines.calculate_return_loss_db_from_load` | DELEGA | `rf.lines.reflection_coefficient` y `rf.margins.return_loss_db` (valor devuelto: redondeo correcto certificado de `certified.rf_lines.return_loss_db_from_load`) | sí | 3 |
| `transmission_lines.ReflectionSummary` | DATOS | resultado de `load_reflection_summary` | no | 1 |
| `transmission_lines.load_reflection_summary` | DELEGA | `rf.smith.z_to_gamma` y `rf.margins.vswr_from_load` (clasificación exacta por Re z; Teorema V) | sí | 11 |
| `transmission_lines.calculate_return_loss_db` | DELEGA | `rf.margins.return_loss_db` (valor devuelto: redondeo correcto certificado de `certified.rf_lines.return_loss_db`) | sí | 7 |
| `transmission_lines.calculate_insertion_loss_db` | DELEGA | `rf.margins.insertion_loss_db` | sí | 3 |
| `transmission_lines.calculate_mismatch_loss_db` | DELEGA | `rf.margins.mismatch_loss_db` (valor devuelto: redondeo correcto certificado de `certified.rf_lines.mismatch_loss_db`) | sí | 9 |
| `transmission_lines.StubSolution` | DATOS | una solución de stub simple | no | 3 |
| `transmission_lines.SingleStubReport` | DATOS | resultado de `solve_single_stub_matching` | no | 1 |
| `transmission_lines.solve_single_stub_matching` | DELEGA | `rf.matching.single_stub_shunt_match` / `single_stub_series_match`; orden histórico del adaptador | sí | 18 |
| `transmission_lines.DoubleStubReport` | DATOS | resultado de `solve_double_stub_matching` | no | 1 |
| `transmission_lines.solve_double_stub_matching` | DELEGA | `circuits.rf_lineas.calc_doble_stub` (Decimal, ambas ramas, verificación por cascada); el adaptador reduce d mod λ/2 y ordena | sí | 10 |
| `s_parameters.SMatrix` | DELEGA | `rf.sparams.SParameters`, `rf.margins.rollett_stability`, márgenes canónicos; referencia mixta → `rf.sparams.s_generalized_to_abcd` (Kurokawa) | sí | 10 |
| `s_parameters.s_to_abcd` | DELEGA | `rf.sparams.s_to_abcd` | sí | 6 |
| `s_parameters.abcd_to_s` | DELEGA | `rf.sparams.abcd_to_s` | sí | 6 |
| `s_parameters.s_to_z` | DELEGA | `rf.networks.abcd_to_z` vía ABCD canónico | sí | 4 |
| `s_parameters.z_to_s` | DELEGA | `rf.networks.z_to_abcd` vía ABCD canónico | sí | 3 |
| `s_parameters.s_to_y` | DELEGA | `rf.networks.abcd_to_y` vía ABCD canónico | sí | 4 |
| `s_parameters.y_to_s` | DELEGA | `rf.networks.y_to_abcd` vía ABCD canónico | sí | 4 |
| `s_parameters.cascade_abcd` | DELEGA | `rf.networks.cascade_abcd` | sí | 3 |
| `s_parameters.cascade_s_matrices` | DELEGA | `rf.networks.cascade_abcd` sobre ABCD canónicos | sí | 3 |
| `s_parameters.s_matrix_transmission_line` | DELEGA | `rf.networks.line_abcd` (cosh/sinh Decimal) + `abcd_to_s` canónico | sí | 5 |
| `s_parameters.s_matrix_series_z` | DELEGA | `abcd_to_s` canónico de [[1, Z], [0, 1]] | sí | 2 |
| `s_parameters.s_matrix_shunt_y` | DELEGA | `abcd_to_s` canónico de [[1, 0], [Y, 1]] | sí | 1 |
| `s_parameters.s_matrix_attenuator` | PROPIO | definición del atenuador ideal adaptado (S11 = 0, S21 = 10^(−A/20)); sin cálculo de red | sí | 4 |
| `s_parameters.design_t_attenuator` | DELEGA | `rf.attenuators.resistive_pad("T")` (nuevo motor canónico Decimal) | sí | 5 |
| `s_parameters.design_pi_attenuator` | DELEGA | `rf.attenuators.resistive_pad("pi")` (nuevo motor canónico Decimal) | sí | 5 |
| `s_parameters.s_matrix_stub` | DELEGA | `rf.lines.input_impedance` con carga corta/abierta etiquetada | sí | 4 |
| `touchstone_io.SParameterSweep` | DATOS | barrido de SMatrix con métricas de presentación | sí | 3 |
| `touchstone_io.simulate_stub_matched_network` | DELEGA | dos puertas real: stub `rf.lines`, `rf.networks.line_abcd`/`cascade_abcd` y `rf.sparams.abcd_to_s_generalized` (Z0 | Z_L) | sí | 11 |
| `touchstone_io.parse_touchstone_s2p` | DELEGA | `circuits.touchstone.lee_touchstone` / `a_parametros_s`; MA/DB e inmitancias, redondeo correcto certificado de `certified.touchstone_values.s_from_pairs` | sí | 11 |
| `touchstone_io.export_touchstone_s2p` | DELEGA | `circuits.touchstone.escribe_touchstone` (números MA/DB de `certified.touchstone_values.pair_decimals`); renormaliza a R_ref (referencia mixta o z0 ≠ R_ref) por el motor generalizado | sí | 5 |
| `trs_noise_link.StageNoise` | DATOS | etapa (G, NF, T física); la conversión NF → F → Te a t0 es la entrada del adaptador | sí | 16 |
| `trs_noise_link.FriisCascadeReport` | DATOS | resultado de `compute_friis_cascade` | no | 1 |
| `trs_noise_link.compute_friis_cascade` | DELEGA | `satcom.noise.friis_excess_terms` (forma sin cancelación, Teorema F de SIGNALS_FLOAT_DECIMAL_BOUND.md; misma fórmula que `friis_noise_factor` de `rf_sistemas.calc_ruido_rf`, AE-12) | sí | 16 |
| `trs_noise_link.LinkBudgetParameters` | DATOS | parámetros del balance en dBm/dBi/dB | no | 5 |
| `trs_noise_link.LinkBudgetReport` | DATOS | resultado de `compute_link_budget` | no | 1 |
| `trs_noise_link.compute_free_space_path_loss` | DELEGA | `satcom.link.fspl_db` (exacta) | sí | 5 |
| `trs_noise_link.compute_link_budget` | DELEGA | `satcom.link` (EIRP, FSPL, Prx, G/T con Lrx tras AE-1) y `satcom.noise.noise_power_w`; NF → Te, sensibilidad y margen propios | sí | 9 |
| `gaussian_q.q_func` | DELEGA | `comms.metrics.q_function` (valor devuelto: redondeo correcto certificado de `certified.comms_metrics.q`) | sí | 12 |
| `advanced_constellations.MappingScheme` | DATOS | enumeración de esquemas | no | 9 |
| `advanced_constellations.AdvancedConstellationPoint` | DATOS | punto (etiqueta Gray, I, Q, índice) | no | 1 |
| `advanced_constellations.get_gray_code_table` | DELEGA | `comms.constellation.gray_code` | sí | 2 |
| `advanced_constellations.generate_qam256_points` | DELEGA | `comms.constellation.mqam_constellation(256)`; orden histórico del adaptador | sí | 3 |
| `advanced_constellations.generate_apsk16_points` | DELEGA | etiquetas `comms.gray_code`; la geometría APSK 4+12 no existe en comms y es propia | sí | 7 |
| `advanced_constellations.constellation_decision_boundaries` | PROPIO | fronteras de decisión de presentación (rejilla/PSK); comms no las ofrece | no | 3 |
| `fixed_point_dsp.FixedPointFormat` | PROPIO | motor canónico de punto fijo (Q(B−F).F en complemento a dos); rangos contrastados con `numpy.iinfo` | no | 22 |
| `fixed_point_dsp.FixedPointValue` | DATOS | código entero, valor, desbordamiento | no | 1 |
| `fixed_point_dsp.quantize_fixed_point` | PROPIO | motor canónico de punto fijo: redondeo exacto (Fraction) y desbordamiento; contrastado con oráculo racional y casts de numpy | no | 13 |
| `fixed_point_dsp.quantization_noise_power` | PROPIO | motor canónico de punto fijo: modelo uniforme Δ²/12 | no | 1 |
| `fixed_point_dsp.fixed_point_sqnr_db` | PROPIO | motor canónico de punto fijo: SQNR del formato | no | 2 |
| `fixed_point_dsp.accumulator_format` | PROPIO | motor canónico de punto fijo: crecimiento del acumulador | no | 1 |
| `fixed_point_dsp.FixedPointFirReport` | DATOS | resultado de `fixed_point_fir_filter` | no | 1 |
| `fixed_point_dsp.fixed_point_fir_filter` | PROPIO | motor canónico de punto fijo: FIR entero bit a bit; contrastado con `numpy.convolve` int64 | no | 6 |
| `fixed_point_dsp.FixedPointBiquadReport` | DATOS | resultado de `fixed_point_biquad_df1` | no | 1 |
| `fixed_point_dsp.fixed_point_biquad_df1` | PROPIO | motor canónico de punto fijo: biquad DF-I entero | no | 3 |
| `fixed_point_dsp.DspCostReport` | DATOS | resultado de `estimate_dsp_cost` | no | 1 |
| `fixed_point_dsp.estimate_dsp_cost` | PROPIO | estimación de coste hardware (mult/sumas/memoria/ciclos) | no | 2 |
| `ofdm_modulation.constellation_points` | DELEGA | `comms.constellation` bpsk/qpsk/mqam(16); etiquetas y orden históricos | sí | 2 |
| `biquad_sos.FixedPointQuantizer` | DELEGA | `fixed_point_dsp.quantize_fixed_point` (nearest_even, overflow validado) | sí | 3 |
| `eye_diagram_persistence.generate_eye_persistence` | DELEGA | BER equivalente por Q: `gaussian_q.q_func` → `comms.metrics.q_function` | sí | 4 |
| `trs_digital.q_func` | DELEGA | reexportación de `gaussian_q.q_func` (adaptador histórico) | sí | 12 |
| `trs_digital.raised_cosine_pulse` | DELEGA | `comms.pulse.raised_cosine` (Decimal, entrada exacta Decimal(float), α ∈ [0, 1] validado) | sí | 8 |
| `trs_digital.root_raised_cosine_pulse` | DELEGA | `comms.pulse.root_raised_cosine` (Decimal, entrada exacta, α validado) | sí | 6 |
| `trs_digital.compute_ber` | DELEGA | `comms.metrics` ber_bpsk/ber_qpsk/ber_bfsk/ser_mpsk_approx y q_function; valor devuelto: `certified.comms_metrics.ber` (x = 10^(dB/10) exacto; 16/64-QAM con la composición exacta 2p − p²) | sí | 8 |
| `trs_digital.shannon_spectral_efficiency` | DELEGA | `comms.metrics.spectral_efficiency` (log2) y `shannon_limit_eb_n0` (ln 2); la raíz de η = log2(1 + ηx) la busca un Newton propio en Decimal | sí | 6 |

### 2.1 Aritmética float local en nombres DELEGA (cuerpo y auxiliares privados transitivos)

| Nombre | Llamada | Motivo |
|---|---|---|
| `trs_noise_link.compute_link_budget` | `math.expm1` | Tsys float sólo para la llamada al motor (dominio y delegación); los valores devueltos son los certificados de `certified.satcom_link.link_budget`, que no usan este float |
| `trs_noise_link.compute_link_budget` | `math.log` | Tsys float sólo para la llamada al motor (dominio y delegación); los valores devueltos son los certificados de `certified.satcom_link.link_budget`, que no usan este float |
| `advanced_constellations.generate_apsk16_points` | `math.cos` | geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan |
| `advanced_constellations.generate_apsk16_points` | `math.sin` | geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan |
| `advanced_constellations.generate_apsk16_points` | `math.sqrt` | geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan |
| `eye_diagram_persistence.generate_eye_persistence` | `math.sqrt` | simulación del diagrama de ojo (σ del ruido) propia de Signals; sólo la BER equivalente delega en Q |
| `trs_digital.compute_ber` | `math.sqrt` | argumento de la llamada al motor `comms.metrics.q_function` en 16/64-QAM (dominio y delegación); el valor devuelto es el certificado de `certified.comms_metrics.ber`, que no usa este float |

### 2.2 Operadores aritméticos y delegación dinámica de los nombres DELEGA

`operadores` = operadores aritméticos binarios y aumentados del cuerpo y de sus auxiliares privados, frente al recuento revisado (`OPERADORES_REVISADOS`): un detector de cambios, no una prueba de que la aritmética sea correcta. `ejecuta` = funciones canónicas que el ejemplo de `DELEGACION_DINAMICA` ejecuta de verdad bajo `sys.setprofile` (con las cachés vaciadas).

| Nombre | Auxiliares privados | Operadores (revisados) | Qué hacen | Ejemplo | Ejecuta | Faltan |
|---|---|---|---|---|---|---|
| `transmission_lines.calculate_wavelength` | `_canon`, `_d` | 0 (0) | — | `tl.calculate_wavelength(1.3e9)` | `rf/primitives.py:wavelength`, `certified/rf_lines.py:wavelength` | ninguno |
| `transmission_lines.normalized_impedance` | `_canon`, `_d`, `_dc` | 0 (0) | — | `tl.normalized_impedance(75+25j, 50.0)` | `rf/smith.py:normalize`, `certified/rf_lines.py:normalize` | ninguno |
| `transmission_lines.impedance_from_normalized` | `_canon`, `_d`, `_dc` | 0 (0) | — | `tl.impedance_from_normalized(1.5+0.5j, 50.0)` | `rf/smith.py:denormalize`, `certified/rf_lines.py:denormalize` | ninguno |
| `transmission_lines.calculate_propagation_constant` | `_canon`, `_d` | 0 (0) | — | `tl.calculate_propagation_constant(1.1e9, 2e8, 0.3)` | `rf/primitives.py:phase_constant`, `certified/rf_lines.py:propagation_constant` | ninguno |
| `transmission_lines.load_reflection_coefficient` | `_canon`, `_d`, `_dc`, `_finite_complex` | 0 (0) | — | `tl.load_reflection_coefficient(75+25j, 50.0)` | `rf/lines.py:reflection_coefficient`, `certified/rf_lines.py:reflection` | ninguno |
| `transmission_lines.reflection_at_distance` | `_canon`, `_d`, `_dc`, `_finite_complex` | 0 (0) | — | `tl.reflection_at_distance(0.2+0.1j, 0.01+20.9j, 0.031)` | `rf/smith.py:rotate_along_line`, `certified/rf_lines.py:reflection_at_distance` | ninguno |
| `transmission_lines.input_impedance_line` | `_canon`, `_d`, `_dc`, `_finite_complex` | 0 (0) | — | `tl.input_impedance_line(75+25j, 50.0, 0.01+20.9j, 0.031)` | `rf/lines.py:input_impedance`, `certified/rf_lines.py:input_impedance` | ninguno |
| `transmission_lines.calculate_vswr` | `_canon`, `_d`, `_dc`, `_engine_margin`, `_finite_complex` | 0 (0) | — | `tl.calculate_vswr(0.31+0.12j)` | `rf/margins.py:vswr`, `certified/rf_lines.py:vswr` | ninguno |
| `transmission_lines.calculate_vswr_from_load` | `_canon`, `_d`, `_dc`, `_finite_complex` | 0 (0) | — | `tl.calculate_vswr_from_load(37j, 50.0)` | `rf/margins.py:vswr_from_load`, `certified/rf_lines.py:vswr_from_load` | ninguno |
| `transmission_lines.calculate_return_loss_db_from_load` | `_canon`, `_d`, `_dc`, `_finite_complex` | 0 (0) | — | `tl.calculate_return_loss_db_from_load(75+25j, 50.0)` | `rf/lines.py:reflection_coefficient`, `rf/margins.py:return_loss_db`, `certified/rf_lines.py:return_loss_db_from_load` | ninguno |
| `transmission_lines.load_reflection_summary` | `_canon`, `_d`, `_dc` | 0 (0) | — | `tl.load_reflection_summary(1.5+0.5j)` | `rf/smith.py:z_to_gamma`, `rf/margins.py:vswr_from_load`, `certified/rf_lines.py:z_to_gamma`, `certified/rf_lines.py:reflection_magnitude_from_load`, `certified/rf_lines.py:vswr_from_load` | ninguno |
| `transmission_lines.calculate_return_loss_db` | `_canon`, `_d`, `_dc`, `_engine_margin`, `_finite_complex` | 0 (0) | — | `tl.calculate_return_loss_db(0.31+0.12j)` | `rf/margins.py:return_loss_db`, `certified/rf_lines.py:return_loss_db` | ninguno |
| `transmission_lines.calculate_insertion_loss_db` | `_canon`, `_d`, `_dc`, `_engine_margin`, `_finite_complex` | 0 (0) | — | `tl.calculate_insertion_loss_db(0.71+0.2j)` | `rf/margins.py:insertion_loss_db`, `certified/rf_lines.py:insertion_loss_db` | ninguno |
| `transmission_lines.calculate_mismatch_loss_db` | `_canon`, `_d`, `_dc`, `_engine_margin`, `_finite_complex` | 0 (0) | — | `tl.calculate_mismatch_loss_db(0.31+0.12j)` | `rf/margins.py:mismatch_loss_db`, `certified/rf_lines.py:mismatch_loss_db` | ninguno |
| `transmission_lines.solve_single_stub_matching` | `_canon`, `_d`, `_dc`, `_generate_matching_trajectory` | 3 (3) | λ·l del caso adaptado y β = 2π/λ para la llamada al motor; las soluciones son las de `certified.rf_matching.single_stub` y las trayectorias las de `certified.smith_paths.matching_path` | `tl.solve_single_stub_matching(75+25j, 50.0, 1.1e9)` | `rf/matching.py:single_stub_shunt_match`, `certified/rf_matching.py:single_stub` | ninguno |
| `transmission_lines.solve_double_stub_matching` | `_d` | 2 (2) | d mod λ/2 exacto; los valores devueltos son los de `certified.rf_matching.double_stub` | `tl.solve_double_stub_matching(30-20j, 50.0, 1.1e9)` | `circuits/rf_lineas.py:calc_doble_stub`, `certified/rf_matching.py:double_stub` | ninguno |
| `s_parameters.SMatrix` | `_canon_s`, `_dc`, `_engine`, `_exact_abcd`, `_rounded_s` | 0 (0) | — | `(lambda s: (s.stability_k_factor, s.vswr_port1, s.return_loss_port1_db, s.insertion_loss_db, s.renormalized(75.0)))(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2, 50.0, 75.0))` | `rf/margins.py:rollett_stability`, `rf/margins.py:vswr`, `rf/margins.py:return_loss_db`, `rf/margins.py:insertion_loss_db`, `rf/sparams.py:s_generalized_to_abcd`, `certified/rf_two_port.py:rollett_k`, `certified/rf_two_port.py:to_s` | ninguno |
| `s_parameters.s_to_abcd` | `_canon_s`, `_dc`, `_engine`, `_exact_abcd` | 0 (0) | — | `sp.s_to_abcd(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2))` | `rf/sparams.py:s_to_abcd`, `certified/rf_two_port.py:to_abcd` | ninguno |
| `s_parameters.abcd_to_s` | `_abcd_tp`, `_dc`, `_engine`, `_real_ref`, `_rounded_s` | 0 (0) | — | `sp.abcd_to_s(1.1, 25+3j, 0.002j, 0.97)` | `rf/sparams.py:abcd_to_s`, `certified/rf_two_port.py:to_s` | ninguno |
| `s_parameters.s_to_z` | `_canon_s`, `_dc`, `_engine`, `_exact_abcd` | 0 (0) | — | `sp.s_to_z(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2))` | `rf/sparams.py:s_to_abcd`, `rf/networks.py:abcd_to_z`, `certified/rf_two_port.py:to_z` | ninguno |
| `s_parameters.z_to_s` | `_dc`, `_engine`, `_real_ref`, `_rounded_s` | 0 (0) | — | `sp.z_to_s(60, 20, 20, 55)` | `rf/networks.py:z_to_abcd`, `rf/sparams.py:abcd_to_s`, `certified/rf_two_port.py:to_s` | ninguno |
| `s_parameters.s_to_y` | `_canon_s`, `_dc`, `_engine`, `_exact_abcd` | 0 (0) | — | `sp.s_to_y(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2))` | `rf/sparams.py:s_to_abcd`, `rf/networks.py:abcd_to_y`, `certified/rf_two_port.py:to_y` | ninguno |
| `s_parameters.y_to_s` | `_dc`, `_engine`, `_real_ref`, `_rounded_s` | 0 (0) | — | `sp.y_to_s(0.03, -0.01, -0.01, 0.025)` | `rf/networks.py:y_to_abcd`, `rf/sparams.py:abcd_to_s`, `certified/rf_two_port.py:to_s` | ninguno |
| `s_parameters.cascade_abcd` | `_abcd_tp`, `_dc`, `_engine` | 0 (0) | — | `sp.cascade_abcd((1, 25, 0, 1), (1, 0, 0.01, 1))` | `rf/networks.py:cascade_abcd`, `certified/rf_two_port.py:cascade` | ninguno |
| `s_parameters.cascade_s_matrices` | `_canon_s`, `_dc`, `_engine`, `_exact_abcd`, `_real_ref`, `_rounded_s` | 0 (0) | — | `sp.cascade_s_matrices(sp.SMatrix(0.1, 0.9, 0.9, 0.1), sp.SMatrix(0.2j, 0.8, 0.8, 0.0))` | `rf/networks.py:cascade_abcd`, `rf/sparams.py:s_to_abcd`, `rf/sparams.py:abcd_to_s`, `certified/rf_two_port.py:cascade` | ninguno |
| `s_parameters.s_matrix_transmission_line` | `_canon_call`, `_dc`, `_engine`, `_real_ref` | 0 (0) | — | `sp.s_matrix_transmission_line(1.1e9, 0.05, 75.0)` | `rf/networks.py:line_abcd`, `rf/sparams.py:abcd_to_s`, `certified/rf_two_port.py:line_s` | ninguno |
| `s_parameters.s_matrix_series_z` | — | 0 (0) | — | `sp.s_matrix_series_z(25+10j)` | `rf/sparams.py:abcd_to_s`, `certified/rf_two_port.py:to_s` | ninguno |
| `s_parameters.s_matrix_shunt_y` | — | 0 (0) | — | `sp.s_matrix_shunt_y(0.01-0.002j)` | `rf/sparams.py:abcd_to_s`, `certified/rf_two_port.py:to_s` | ninguno |
| `s_parameters.design_t_attenuator` | — | 0 (0) | — | `sp.design_t_attenuator(7.0, 50.0)` | `rf/attenuators.py:resistive_pad`, `certified/rf_two_port.py:pad` | ninguno |
| `s_parameters.design_pi_attenuator` | — | 0 (0) | — | `sp.design_pi_attenuator(7.0, 50.0)` | `rf/attenuators.py:resistive_pad`, `certified/rf_two_port.py:pad` | ninguno |
| `s_parameters.s_matrix_stub` | `_dc`, `_engine` | 0 (0) | — | `sp.s_matrix_stub(1.1e9, 0.03)` | `rf/lines.py:input_impedance`, `rf/lines.py:load_short`, `certified/rf_two_port.py:stub_s` | ninguno |
| `touchstone_io.simulate_stub_matched_network` | — | 6 (6) | rejilla de frecuencias f0 + i·Δf y y = 1/Z del stub (DecimalComplex) para la llamada al motor; las matrices devueltas son las de `certified.rf_two_port.stub_line_s` | `ts.simulate_stub_matched_network(1e9, 1.2e9, 3, 75+25j, 50.0, 3e8, tl.solve_single_stub_matching(75+25j, 50.0, 1.1e9, 3e8).solutions[0])` | `rf/lines.py:input_impedance`, `rf/networks.py:line_abcd`, `rf/networks.py:cascade_abcd`, `rf/sparams.py:abcd_to_s_generalized`, `certified/rf_two_port.py:stub_line_s` | ninguno |
| `touchstone_io.parse_touchstone_s2p` | `_as_ri`, `_file_format`, `_option_line` | 4 (4) | localizar la línea de opciones y recomponerla declarada RI (texto, no cálculo); los valores certificados son los de `certified.touchstone_values` | `ts.parse_touchstone_s2p('# GHZ S MA R 50\n1 0.1 0 0.9 0 0.9 0 0.2 0\n')` | `circuits/touchstone.py:lee_touchstone`, `certified/touchstone_values.py:s_from_pairs` | ninguno |
| `touchstone_io.export_touchstone_s2p` | — | 1 (1) | unión de líneas de texto | `ts.export_touchstone_s2p(ts.parse_touchstone_s2p('# GHZ S RI R 50\n1 0.1 0 0.9 0 0.9 0 0.2 0\n'))` | `circuits/touchstone.py:escribe_touchstone`, `certified/touchstone_values.py:pair_decimals` | ninguno |
| `trs_noise_link.compute_friis_cascade` | `_canon`, `_canonical_cascade_terms`, `_d` | 1 (1) | E = Te/t0 en Decimal prec 50 para la llamada al motor; los valores devueltos son los certificados de `certified.satcom_link.friis_from_db` | `tn.compute_friis_cascade([tn.StageNoise('a', 20.0, 1.5), tn.StageNoise('b', -3.0, 3.0)])` | `satcom/noise.py:friis_excess_terms`, `certified/satcom_link.py:friis_from_db` | ninguno |
| `trs_noise_link.compute_free_space_path_loss` | `_canon`, `_d`, `_leg`, `_loss` | 5 (5) | MHz → Hz, km → m y dBm → W del enlace auxiliar `_leg` | `tn.compute_free_space_path_loss(1000.0, 2400.0)` | `satcom/link.py:fspl_db`, `certified/satcom_link.py:fspl_db` | ninguno |
| `trs_noise_link.compute_link_budget` | `_canon`, `_d`, `_leg`, `_loss` | 9 (9) | conversiones de unidades (MHz, km, dBm) y Tsys = Tant + Te para la llamada al motor; los valores devueltos son los de `certified.satcom_link.link_budget` | `tn.compute_link_budget(tn.LinkBudgetParameters(30.0, 12.0, 1.0, 20.0, 2400.0, 10.0, 1.5, 1e6, 4.0, 10.0))` | `satcom/link.py:eirp_dbw`, `satcom/link.py:free_space_path_loss_db`, `satcom/link.py:g_over_t_dbk`, `satcom/noise.py:noise_power_w`, `certified/satcom_link.py:link_budget` | ninguno |
| `gaussian_q.q_func` | `_q_func_cached` | 0 (0) | — | `gq.q_func(2.3456)` | `comms/metrics.py:q_function`, `certified/comms_metrics.py:q` | ninguno |
| `advanced_constellations.get_gray_code_table` | — | 0 (0) | — | `ac.get_gray_code_table(3)` | `comms/constellation.py:gray_code` | ninguno |
| `advanced_constellations.generate_qam256_points` | `_qam256_table` | 3 (3) | concatenación de etiquetas e índice | `ac.generate_qam256_points()` | `comms/constellation.py:mqam_constellation` | ninguno |
| `advanced_constellations.generate_apsk16_points` | — | 20 (20) | geometría APSK 4+12 propia (ver ARITMETICA_LOCAL) | `ac.generate_apsk16_points(2.7)` | `comms/constellation.py:gray_code` | ninguno |
| `ofdm_modulation.constellation_points` | `_constellation_table` | 0 (0) | — | `om.constellation_points('16qam')` | `comms/constellation.py:mqam_constellation` | ninguno |
| `biquad_sos.FixedPointQuantizer` | — | 17 (17) | escala 2^F, métricas de desplazamiento de polos y simulación DF-II del biquad cuantizado; la cuantización la hace `fixed_point_dsp.quantize_fixed_point` | `bq.FixedPointQuantizer(12, 9).quantize_val(0.123456)` | `signals/fixed_point_dsp.py:quantize_fixed_point` | ninguno |
| `eye_diagram_persistence.generate_eye_persistence` | — | 82 (82) | simulación y rejilla del diagrama de ojo propias de Signals; sólo la BER equivalente delega en Q | `ed.generate_eye_persistence([[0.0, 1.0, -1.0, 0.5]], [0.0, 0.25, 0.5, 0.75])` | `comms/metrics.py:q_function` | ninguno |
| `trs_digital.q_func` | — | 0 (0) | — | `td.q_func(1.2345)` | `comms/metrics.py:q_function` | ninguno |
| `trs_digital.raised_cosine_pulse` | `_pulse_args`, `_rc_cached` | 0 (0) | — | `td.raised_cosine_pulse(0.3, 1.0, 0.35)` | `comms/pulse.py:raised_cosine`, `certified/comms_metrics.py:raised_cosine` | ninguno |
| `trs_digital.root_raised_cosine_pulse` | `_pulse_args`, `_rrc_cached` | 0 (0) | — | `td.root_raised_cosine_pulse(0.3, 1.0, 0.35)` | `comms/pulse.py:root_raised_cosine`, `certified/comms_metrics.py:root_raised_cosine` | ninguno |
| `trs_digital.compute_ber` | — | 6 (6) | argumentos float de las llamadas al motor (Eb/N0 dB → lineal, 3·Eb/N0 de 8-PSK, √(0.8·x), √((2/7)·x)); el valor devuelto es el certificado de `certified.comms_metrics.ber` | `[td.compute_ber(k, 5.0) for k in td.ModulationKind]` | `comms/metrics.py:ber_bpsk`, `comms/metrics.py:ber_qpsk`, `comms/metrics.py:ber_bfsk`, `comms/metrics.py:ser_mpsk_approx`, `comms/metrics.py:q_function`, `certified/comms_metrics.py:ber` | ninguno |
| `trs_digital.shannon_spectral_efficiency` | — | 2 (2) | Eb/N0 dB → lineal; el Newton opera con el contexto Decimal | `td.shannon_spectral_efficiency(3.0)` | `comms/metrics.py:spectral_efficiency`, `comms/metrics.py:shannon_limit_eb_n0`, `certified/comms_metrics.py:shannon_efficiency` | ninguno |

## 3. Huellas de reimplementación (código sin cadenas ni comentarios)

| Huella | Ámbito | Patrón | Apariciones no permitidas | Permitidas |
|---|---|---|---|---|
| erfc propia (Q gaussiana) | todo Signals | `\berfc\b` | ninguna | — |
| FSPL aproximada 32.44 | todo Signals | `\b32\.4[45]\d*\b` | ninguna | — |
| literal de Boltzmann | todo Signals | `\b1\.38\d*e-23\b` | ninguna | — |
| centinela 1e9 Ω/S | todo Signals | `complex \( -?1e9\|, -?1e9 \)` | ninguna | — |
| centinela 999 | todo Signals | `\b999(\.0)?\b` | ninguna | — |
| conversión inexacta Decimal(repr/str) | módulos frontera | `Decimal \( (repr\|str) \(` | ninguna | touchstone_io.py (serialización de texto Touchstone: repr/str es el decimal más corto que relee el mismo float (salida a fichero, no entrada a un cálculo)) |
| Γ propia (z − z0)/(z + z0) | módulos frontera | `\( (\w+) - (\w+) \) / \( \1 \+ \2 \)` | ninguna | — |
| potencia sqrt(1 − |Γ|²) propia | módulos frontera | `sqrt \( 1(\.0)? - abs \(` | ninguna | — |
| tan/cosh/sinh/tanh de línea propia | módulos frontera | `cmath \. (cosh\|sinh\|tanh\|tan) \(\|math \. tan \(` | ninguna | — |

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

## 6. Otros Labs revisados

| Ruta | Estado | Nota | Huella de código |
|---|---|---|---|
| `src/academic_core/domain/circuits/circuits/rf_sistemas.py` | UNIFICADO | AE-12: `calc_ruido_rf` toma F de `satcom.noise.friis_noise_factor` (antes Friis en float propio); mismo motor que `trs_noise_link.compute_friis_cascade`. | presente |
| `src/academic_core/domain/circuits/satcom/link.py` | RESUELTO | AE-1: `g_over_t_dbk` resta Lrx (G/T = Grx − Lrx − 10·log10 Tsys), como dice su especificación; antes C/N0 salía sobrestimado en Lrx. FSPL única en `free_space_path_loss_db`. | presente |
| `src/academic_core/domain/execution/linkbudget.py` | NO DUPLICADO | Revisado: traza E0 sobre `satcom.link_problems.statement_link_budget`; su segundo camino por G/T es una comprobación independiente deliberada, no un motor. La cita de GAP-07 como duplicado era errónea. | presente |
| `src/academic_core/domain/circuits/orbital/system_model.py` | NO DUPLICADO | Revisado: sólo consume el margen de enlace (`link_margin_db` o `forward_budget(link_leg)`); no calcula Friis, FSPL ni G/T. La cita de GAP-07 como duplicado era errónea. | — |

## 7. Límites (lo que no está demostrado)

- DELEGA se comprueba en tres niveles. (1) Estático: el nombre alcanza un motor canónico por AST transitivo. (2) Dinámico: un ejemplo por nombre (DELEGACION_DINAMICA) y hasta cinco variantes sembradas que perturban sus números ejecutan, bajo sys.setprofile y con las cachés vaciadas, las funciones canónicas declaradas. Prueba que esa entrada pasa por el motor, no que toda entrada lo haga ni que el resultado salga sólo del motor. (3) Las llamadas math/cmath/numpy del cuerpo y de sus auxiliares privados (transitivos, del mismo módulo) necesitan una entrada de ARITMETICA_LOCAL con motivo, y los operadores aritméticos se cuentan frente a OPERADORES_REVISADOS. El recuento es un detector de cambios con revisión humana, no un análisis de corrección. No se siguen auxiliares de otros módulos de Signals ni métodos llamados por atributo. La equivalencia numérica la prueban, en casos generados y nombrados, tests/test_signals_lab_boundaries.py y tests/test_signals_boundary_precision.py.
- Redondeo correcto certificado por llamada (2026-12-21): Γ por componentes, |Γ|, VSWR (desde Γ y desde la carga), RL/ML/IL, Zin, Γ(d), γ = α + jβ, λ, normalización, FSPL, Friis (F, NF, Te, G, contribuciones y StageNoise), balance de enlace completo, ángulo de Γ, ancho de banda relativo, conversiones S/ABCD/Z/Y, cascadas, renormalización, Δ y K de Rollett, línea, stub, barrido del stub, atenuadores, stub simple y doble, Q, RC/RRC, BER (BPSK/QPSK/BFSK/8-PSK/M-QAM), Es/N0 y Shannon devuelven el double más cercano al valor exacto (≤ ½ ulp), con las entradas dB tomadas como 10^(dB/10) exacto. Es un teorema por llamada (SIGNALS_FLOAT_DECIMAL_BOUND.md §C): descansa en la aritmética racional exacta, math.isqrt y el redondeo correcto documentado de Decimal exp/ln/log10; si no se certifica, la llamada falla cerrada (CertificationError). No está demostrado que termine para toda entrada (un punto medio exacto de una expresión trascendente no se certificaría), ni el signo de un cero. Desde el 2026-12-22 también los puntos de las trayectorias de Smith, la rejilla de frecuencias del barrido y la lectura MA/DB/Z/Y/H/G y la escritura MA/DB de Touchstone. Quedan fuera los nombres PROPIO y los de otros módulos no listados.
- Sin banda de reflexión total: |Γ|² se calcula como racional exacto; |Γ|² = 1 da VSWR = ∞ y |Γ|² > 1, NaN. Un Γ escrito en decimal se redondea al pasar a float (0.6 + 0.8j tiene |Γ|² = 1 + 4.4e-17: carga activa); la reflexión total se da desde la carga (Re Z_L = 0) con calculate_vswr_from_load o load_reflection_summary.
- DigitalLab DL-20 (`dsp_hw`) es una segunda implementación Qm.n en Decimal, contrastada exhaustivamente en formatos de hasta 9 bits (redondeo al más próximo alejándose del cero y suelo, saturación y wrap) y en FIR sembrados; no hay HDL sintetizado ni placa. Además se contrasta con oráculos independientes (aritmética racional, casts de numpy, int.to_bytes, numpy.clip, numpy.convolve), por enumeración exhaustiva en un alcance finito (todos los enteros de 12 bits con desplazamientos 1-6; formatos B ≤ 8 en una rejilla de 2^(B+5) valores) y con un cuantizador a nivel de puertas simulado por el motor digital del proyecto (circuits.digital) para W ≤ 10 bits. Fuera de ese alcance la equivalencia es medida en entradas sembradas.
- Regla 11 en RF: atenuadores en T (Steer §9.4 Ej. 1; Lessons in Electric Circuits) y renormalización de S (Steer §2.4 Ej. 2, con una errata de la fuente registrada como xfail estricto). El π coincide con la tabla Π de Lessons in Electric Circuits (50 Ω, 7 atenuaciones).
- Pantalla Balance de enlace: se contrasta la maqueta docs/ux/maqueta/proto.html con el motor satcom; no la aplicación Qt real.
- La búsqueda de huellas detecta patrones conocidos; una reimplementación con otra forma no se detectaría.
- Resultados locales: el CI remoto sigue bloqueado por facturación.

## 8. Estado del verificador

Problemas: 0.
