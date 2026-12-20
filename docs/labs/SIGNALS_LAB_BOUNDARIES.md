# SignalsLab — fronteras con otros Labs (SIG-GAP-07)

Generado por `tools/signals_lab_boundaries.py --write`; verificado por `tests/test_signals_lab_boundaries_inventory.py`. No editar a mano.

## 1. Motores canónicos y ownership

| Dominio | Motor canónico (Decimal) | Owner | Uso desde Signals |
|---|---|---|---|
| Líneas, Γ, VSWR, Smith, stubs, redes ABCD/S, Rollett, Touchstone | `circuits.rf.*`, `circuits.circuits.touchstone` | CircuitsLab | adaptadores float en `transmission_lines`, `s_parameters`, `touchstone_io` |
| Q gaussiana, constelaciones, Gray | `circuits.comms.metrics`, `circuits.comms.constellation` | CircuitsLab (comms) | `gaussian_q`, `advanced_constellations`, `ofdm_modulation` |
| Friis, kTB, FSPL, EIRP, Prx, G/T | `circuits.satcom.noise`, `circuits.satcom.link` | AerospaceLab (SIGNALS_LAB §38) | `trs_noise_link` |
| Punto fijo / cuantización | `signals.fixed_point_dsp` (DigitalLab DL-20 sin realización) | SignalsLab, contrato `FIXED_POINT_CONVENTIONS` | `biquad_sos.FixedPointQuantizer` |

## 2. Inventario de nombres frontera (71: 43 DELEGA, 13 PROPIO, 15 DATOS)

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
| `transmission_lines.load_reflection_coefficient` | DELEGA | `rf.lines.reflection_coefficient` | sí | 5 |
| `transmission_lines.reflection_at_distance` | DELEGA | `rf.smith.rotate_along_line` | sí | 1 |
| `transmission_lines.input_impedance_line` | DELEGA | `rf.lines.input_impedance` (LineZGamma, cargas etiquetadas) | sí | 4 |
| `transmission_lines.calculate_vswr` | DELEGA | `rf.margins.vswr` | sí | 6 |
| `transmission_lines.ReflectionSummary` | DATOS | resultado de `load_reflection_summary` | no | 1 |
| `transmission_lines.load_reflection_summary` | DELEGA | `rf.smith.z_to_gamma` + márgenes canónicos | sí | 3 |
| `transmission_lines.calculate_return_loss_db` | DELEGA | `rf.margins.return_loss_db` | sí | 4 |
| `transmission_lines.calculate_insertion_loss_db` | DELEGA | `rf.margins.insertion_loss_db` | sí | 1 |
| `transmission_lines.calculate_mismatch_loss_db` | DELEGA | `rf.margins.mismatch_loss_db` | sí | 4 |
| `transmission_lines.StubSolution` | DATOS | una solución de stub simple | no | 1 |
| `transmission_lines.SingleStubReport` | DATOS | resultado de `solve_single_stub_matching` | no | 1 |
| `transmission_lines.solve_single_stub_matching` | DELEGA | `rf.matching.single_stub_shunt_match` / `single_stub_series_match`; orden histórico del adaptador | sí | 10 |
| `transmission_lines.DoubleStubReport` | DATOS | resultado de `solve_double_stub_matching` | no | 1 |
| `transmission_lines.solve_double_stub_matching` | DELEGA | `circuits.rf_lineas.calc_doble_stub` (Decimal, ambas ramas, verificación por cascada); el adaptador reduce d mod λ/2 y ordena | sí | 6 |
| `s_parameters.SMatrix` | DELEGA | `rf.sparams.SParameters`, `rf.margins.rollett_stability`, márgenes canónicos; referencia mixta → `rf.sparams.s_generalized_to_abcd` (Kurokawa) | sí | 5 |
| `s_parameters.s_to_abcd` | DELEGA | `rf.sparams.s_to_abcd` | sí | 4 |
| `s_parameters.abcd_to_s` | DELEGA | `rf.sparams.abcd_to_s` | sí | 4 |
| `s_parameters.s_to_z` | DELEGA | `rf.networks.abcd_to_z` vía ABCD canónico | sí | 2 |
| `s_parameters.z_to_s` | DELEGA | `rf.networks.z_to_abcd` vía ABCD canónico | sí | 2 |
| `s_parameters.s_to_y` | DELEGA | `rf.networks.abcd_to_y` vía ABCD canónico | sí | 2 |
| `s_parameters.y_to_s` | DELEGA | `rf.networks.y_to_abcd` vía ABCD canónico | sí | 2 |
| `s_parameters.cascade_abcd` | DELEGA | `rf.networks.cascade_abcd` | sí | 1 |
| `s_parameters.cascade_s_matrices` | DELEGA | `rf.networks.cascade_abcd` sobre ABCD canónicos | sí | 2 |
| `s_parameters.s_matrix_transmission_line` | DELEGA | `rf.networks.line_abcd` (cosh/sinh Decimal) + `abcd_to_s` canónico | sí | 1 |
| `s_parameters.s_matrix_series_z` | DELEGA | `abcd_to_s` canónico de [[1, Z], [0, 1]] | sí | 2 |
| `s_parameters.s_matrix_shunt_y` | DELEGA | `abcd_to_s` canónico de [[1, 0], [Y, 1]] | sí | 1 |
| `s_parameters.s_matrix_attenuator` | PROPIO | definición del atenuador ideal adaptado (S11 = 0, S21 = 10^(−A/20)); sin cálculo de red | sí | 2 |
| `s_parameters.design_t_attenuator` | DELEGA | `rf.attenuators.resistive_pad("T")` (nuevo motor canónico Decimal) | sí | 3 |
| `s_parameters.design_pi_attenuator` | DELEGA | `rf.attenuators.resistive_pad("pi")` (nuevo motor canónico Decimal) | sí | 3 |
| `s_parameters.s_matrix_stub` | DELEGA | `rf.lines.input_impedance` con carga corta/abierta etiquetada | sí | 2 |
| `touchstone_io.SParameterSweep` | DATOS | barrido de SMatrix con métricas de presentación | sí | 2 |
| `touchstone_io.simulate_stub_matched_network` | DELEGA | dos puertas real: stub `rf.lines`, `rf.networks.line_abcd`/`cascade_abcd` y `rf.sparams.abcd_to_s_generalized` (Z0 | Z_L) | sí | 5 |
| `touchstone_io.parse_touchstone_s2p` | DELEGA | `circuits.touchstone.lee_touchstone` / `a_parametros_s` | sí | 5 |
| `touchstone_io.export_touchstone_s2p` | DELEGA | `circuits.touchstone.escribe_touchstone`; renormaliza a R_ref (referencia mixta o z0 ≠ R_ref) por el motor generalizado | sí | 3 |
| `trs_noise_link.StageNoise` | DATOS | etapa (G, NF, T física); la conversión NF → F → Te a t0 es la entrada del adaptador | no | 10 |
| `trs_noise_link.FriisCascadeReport` | DATOS | resultado de `compute_friis_cascade` | no | 1 |
| `trs_noise_link.compute_friis_cascade` | DELEGA | `satcom.noise.friis_noise_factor` (cascadas parciales; mismo motor que `rf_sistemas.calc_ruido_rf`, AE-12) | sí | 10 |
| `trs_noise_link.LinkBudgetParameters` | DATOS | parámetros del balance en dBm/dBi/dB | no | 3 |
| `trs_noise_link.LinkBudgetReport` | DATOS | resultado de `compute_link_budget` | no | 1 |
| `trs_noise_link.compute_free_space_path_loss` | DELEGA | `satcom.link.fspl_db` (exacta) | sí | 3 |
| `trs_noise_link.compute_link_budget` | DELEGA | `satcom.link` (EIRP, FSPL, Prx, G/T con Lrx tras AE-1) y `satcom.noise.noise_power_w`; sensibilidad y margen propios | sí | 6 |
| `gaussian_q.q_func` | DELEGA | `comms.metrics.q_function` | sí | 10 |
| `advanced_constellations.MappingScheme` | DATOS | enumeración de esquemas | no | 8 |
| `advanced_constellations.AdvancedConstellationPoint` | DATOS | punto (etiqueta Gray, I, Q, índice) | no | 1 |
| `advanced_constellations.get_gray_code_table` | DELEGA | `comms.constellation.gray_code` | sí | 2 |
| `advanced_constellations.generate_qam256_points` | DELEGA | `comms.constellation.mqam_constellation(256)`; orden histórico del adaptador | sí | 3 |
| `advanced_constellations.generate_apsk16_points` | DELEGA | etiquetas `comms.gray_code`; la geometría APSK 4+12 no existe en comms y es propia | sí | 6 |
| `advanced_constellations.constellation_decision_boundaries` | PROPIO | fronteras de decisión de presentación (rejilla/PSK); comms no las ofrece | no | 2 |
| `fixed_point_dsp.FixedPointFormat` | PROPIO | motor canónico de punto fijo (Q(B−F).F en complemento a dos); rangos contrastados con `numpy.iinfo` | no | 16 |
| `fixed_point_dsp.FixedPointValue` | DATOS | código entero, valor, desbordamiento | no | 1 |
| `fixed_point_dsp.quantize_fixed_point` | PROPIO | motor canónico de punto fijo: redondeo exacto (Fraction) y desbordamiento; contrastado con oráculo racional y casts de numpy | no | 10 |
| `fixed_point_dsp.quantization_noise_power` | PROPIO | motor canónico de punto fijo: modelo uniforme Δ²/12 | no | 1 |
| `fixed_point_dsp.fixed_point_sqnr_db` | PROPIO | motor canónico de punto fijo: SQNR del formato | no | 1 |
| `fixed_point_dsp.accumulator_format` | PROPIO | motor canónico de punto fijo: crecimiento del acumulador | no | 1 |
| `fixed_point_dsp.FixedPointFirReport` | DATOS | resultado de `fixed_point_fir_filter` | no | 1 |
| `fixed_point_dsp.fixed_point_fir_filter` | PROPIO | motor canónico de punto fijo: FIR entero bit a bit; contrastado con `numpy.convolve` int64 | no | 5 |
| `fixed_point_dsp.FixedPointBiquadReport` | DATOS | resultado de `fixed_point_biquad_df1` | no | 1 |
| `fixed_point_dsp.fixed_point_biquad_df1` | PROPIO | motor canónico de punto fijo: biquad DF-I entero | no | 3 |
| `fixed_point_dsp.DspCostReport` | DATOS | resultado de `estimate_dsp_cost` | no | 1 |
| `fixed_point_dsp.estimate_dsp_cost` | PROPIO | estimación de coste hardware (mult/sumas/memoria/ciclos) | no | 2 |
| `ofdm_modulation.constellation_points` | DELEGA | `comms.constellation` bpsk/qpsk/mqam(16); etiquetas y orden históricos | sí | 2 |
| `biquad_sos.FixedPointQuantizer` | DELEGA | `fixed_point_dsp.quantize_fixed_point` (nearest_even, overflow validado) | sí | 2 |
| `eye_diagram_persistence.generate_eye_persistence` | DELEGA | BER equivalente por Q: `gaussian_q.q_func` → `comms.metrics.q_function` | sí | 4 |
| `trs_digital.q_func` | DELEGA | reexportación de `gaussian_q.q_func` (adaptador histórico) | sí | 10 |

### 2.1 Aritmética float local en nombres DELEGA (cuerpo directo)

| Nombre | Llamada | Motivo |
|---|---|---|
| `transmission_lines.calculate_propagation_constant` | `math.log` | conversión de unidades α dB/m → Np/m (ln10/20); circuits.rf no ofrece esa conversión |
| `transmission_lines.solve_double_stub_matching` | `math.sin` | guarda de dominio (d ≈ n·λ/2) y límite 1/sin²(βd) del informe para Z_L = 0, que el motor no admite |
| `advanced_constellations.generate_apsk16_points` | `math.cos` | geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan |
| `advanced_constellations.generate_apsk16_points` | `math.sin` | geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan |
| `advanced_constellations.generate_apsk16_points` | `math.sqrt` | geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan |
| `eye_diagram_persistence.generate_eye_persistence` | `math.sqrt` | simulación del diagrama de ojo (σ del ruido) propia de Signals; sólo la BER equivalente delega en Q |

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

- DELEGA se comprueba por AST en dos niveles: el nombre alcanza un motor canónico, y su cuerpo directo no llama a math/cmath/numpy salvo validación/presentación o una entrada de ARITMETICA_LOCAL con motivo. No se analizan operadores (+, *, **) ni los cuerpos de los helpers privados que llama; la equivalencia numérica la prueban, en casos generados y nombrados, tests/test_signals_lab_boundaries.py.
- Adaptadores float ↔ Decimal: la entrada es exacta (Decimal(float)) y la salida float() redondea una vez. tests/test_signals_boundary_precision.py mide ≤ 1 ulp frente a mpmath (80 dígitos) en 400 entradas sembradas por operación (Γ, VSWR/RL/ML con |Γ| ≲ 0.85, Zin lejos de polos, FSPL, Friis, Q en [0, 30]) y VSWR mal condicionada en |Γ| = 1 − 1e-9, 1 − 1e-13. Es medida en esas muestras, no una cota demostrada para toda entrada; el motor trabaja con la precisión de su contexto Decimal.
- Banda de reflexión total: |1 − |Γ|| ≤ 8ε (UNIT_GAMMA_TOL) se informa como VSWR = ∞; |Γ| a menos de 8 ulp de 1 no se distingue de una carga reactiva redondeada.
- trs_digital (coseno alzado, eficiencia espectral) convierte con Decimal(str(x)) hacia comms; está fuera de este inventario RF y no se ha cambiado.
- DigitalLab DL-20 (punto fijo) no tiene realización: FIXED_POINT_CONVENTIONS no puede contrastarse con un segundo motor del proyecto ni con HDL. Sí se contrasta con oráculos independientes (tests/test_signals_fixed_point_oracles.py: aritmética racional exacta, casts de complemento a dos de numpy, patrón de bits con int.to_bytes, numpy.clip y numpy.convolve int64) en entradas sembradas y bordes nombrados, que encontraron y corrigieron dos defectos (nearest_away con floor(v + 0.5) y entrada no finita).
- Atenuadores T/π, doble stub y barrido de dos puertas delegan ahora en motores canónicos; el motor nuevo rf.attenuators y la S generalizada se validan contra fórmulas cerradas, Frickey (1994) y análisis de circuito en casos nombrados, no contra problemas oficiales resueltos (regla 11) de otros Labs.
- La búsqueda de huellas detecta patrones conocidos; una reimplementación con otra forma no se detectaría.
- Resultados locales: el CI remoto sigue bloqueado por facturación.

## 8. Estado del verificador

Problemas: 0.
