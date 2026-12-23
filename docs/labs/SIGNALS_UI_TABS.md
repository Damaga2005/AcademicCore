# SignalsLab: catálogo canónico de pestañas de la UI (SIG-GAP-03)

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Sin pestañas nuevas desde la última revisión del catálogo; el muestreo en frecuencia de longitud par cambió sus coeficientes (corregido). El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4294 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

**Fecha:** 2026-12-19. **Fuente de verdad:** `src/academic_core/ui/signals_lab.py`, que construye
la UI. La prueba `tests/test_signals_ui_tab_catalogue.py` compara este documento con el código y
falla si dejan de coincidir. Lo que se comprueba:

- las etiquetas y su orden;
- el constructor y las acciones de cada pestaña;
- los módulos mixin que la forman;
- los métodos de `SignalsService` que usa;
- los módulos de dominio de los que importa tipos de datos (y que solo importa tipos, §3);
- el inventario de aritmética con operadores que queda en las pestañas (§2);
- que los informes usan solo clases de la hoja del tema, sin `style=` (§5).

**Ruta.** La aplicación abre el laboratorio en la ruta `engineering/signals` (`ui/routes.py`).
Cada práctica se elige en el panel «Prácticas»: una lista (`ListStack`) con las 20 entradas
siguientes, en este orden. No hay pestañas ocultas ni rutas propias por práctica.

**Recuento.** Hay **20 pestañas**, construidas por **23 mixins**: la pestaña 10 combina 2 módulos
y la 11 combina 3. Los recuentos de 10, 12 y 17 pestañas que aparecen en documentos antiguos son
históricos (véase §4).

## 1. Catálogo

Leyenda de columnas:

- **Mixins:** son módulos de `src/academic_core/ui/`; el primero define el constructor.
- **Acciones:** son los métodos `_run_*` que recalculan la pestaña. La primera es la acción
  primaria que se ejecuta al abrir la UI y al cambiar de tema.
- **Servicio:** son los métodos de `SignalsService` (`self.svc`) que usa.
- **Tipos del dominio:** son los módulos de `academic_core.domain.signals` de los que la pestaña
  importa **tipos de datos** (enumeraciones, dataclasses, excepciones) para construir entradas o
  leer resultados. Ninguna pestaña importa funciones ni clases de cálculo del dominio (véase §3).

<!-- catalogue:start -->
| # | Etiqueta | Constructor | Acciones | Mixins | Servicio | Tipos del dominio | Responsabilidad |
|---|---|---|---|---|---|---|---|
| 1 | 1. Muestreo y Aliasing | `_create_sampling_tab` | `_run_sampling_analysis` | `sampling_tab` | `apparent_frequency`, `evaluate_sampling`, `evaluate_tones`, `f_to_F`, `fm_sweep_frames`, `play_audio`, `sample_tones`, `simulate_acoustic_aliasing`, `stop_audio` | `library` | Criterio de Nyquist, frecuencias aparentes, x[n] y su envolvente, barrido animado de f_m, audio de aliasing |
| 2 | 2. Sistemas LTI y Plano Z | `_create_lti_zplane_tab` | `_run_lti_analysis` | `lti_zplane_tab` | `biquad_cascade_from_poles_zeros`, `biquad_cascade_from_tf`, `biquad_generate_code`, `quantize_biquad_cascade`, `tf_from_poles_zeros`, `transfer_function_z`, `unit_circle_sweep` | `errors` | H(z) desde b/a, polos y ceros arrastrables, ROC, estabilidad, Bode y retardo de grupo, recorrido de la circunferencia unidad, exportación de código biquad |
| 3 | 3. Convolución | `_create_convolution_tab` | `_run_convolution` | `convolution_tab` | `convolution_frames`, `convolve_discrete` | `model` | Convolución discreta, regímenes y animación paso a paso |
| 4 | 4. Diseño de Filtros | `_create_filter_design_tab` | `_run_filter_design` | `filter_design_tab` | `compute_spectrum`, `design_fir_window_for_template`, `design_iir_butterworth`, `estimate_filter_orders`, `filter_template_from_db`, `fir_magnitude_db`, `group_delay`, `window_reference`, `window_samples` | `errors`, `model`, `template`, `windows` | Plantilla paso bajo, órdenes FIR/IIR, FIR Hamming e IIR Butterworth, respuesta, retardo de grupo y espectro de ventana |
| 5 | 5. Radar y Filtro Adaptado | `_create_radar_tab` | `_run_radar_detection` | `radar_tab` | `compute_spectrogram`, `cross_correlation_at_lags`, `estimate_psd_welch`, `estimate_radar` | `model` | Retardo y distancia por correlación cruzada, PSD de Welch y espectrograma del eco |
| 6 | 6. Cuantización ADC | `_create_quantization_tab` | `_run_quantization` | `quantization_tab` | `audio_dither_quantize`, `audio_sine`, `play_audio`, `quantizer_parameters`, `stop_audio` | `audio_lab` | Paso Δ, potencia de ruido Δ²/12, SQNR teórica, curva Q(x) y audio con dither |
| 7 | 7. Modulación y FDM | `_create_fdm_tab` | `_run_fdm` | `fdm_tab` | `check_fdm_overlap`, `fdm_evaluation_rate_hz` | `modulation` | Plan FDM de tres canales, solapes y ancho de banda total |
| 8 | 8. TRS: Constelaciones I/Q y BER | `_create_trs_constellation_tab` | `_run_trs_constellation`, `_run_monte_carlo_ber` | `trs_constellation_tab` | `advanced_apply_impairments`, `advanced_apsk16_points`, `advanced_evm_mer`, `advanced_monte_carlo_ber`, `advanced_qam256_points`, `bits_per_symbol_by_name`, `es_n0_db_from_eb_n0`, `experiment_record`, `shannon_spectral_efficiency`, `theoretical_ber_by_name`, `trs_ber_curve`, `trs_constellation_ideal` | `trs_advanced`, `trs_digital` | Constelaciones con canal no ideal, EVM/MER, BER teórica, curvas BER y Monte Carlo con IC de Wilson |
| 9 | 9. TRS: Banda Base y Ojo | `_create_trs_eye_tab` | `_run_trs_eye` | `trs_eye_tab` | `raised_cosine_bandwidth`, `trs_eye_diagram`, `trs_eye_persistence`, `trs_line_code`, `trs_standard_eye_mask` | `trs_digital` | Códigos de línea, diagrama de ojo con persistencia, máscara, jitter y ancho de banda de coseno alzado |
| 10 | 10. TRS: Ruido y Enlace RF | `_create_trs_noise_link_tab` | `_run_trs_noise_link`, `_run_trs_stub_matching`, `_run_trs_stub_sweep` | `trs_link_budget_tab`, `trs_stub_matching_tab` | `fractional_bandwidth_pct`, `normalized_impedance`, `phase_velocity_from_velocity_factor`, `reflection_polar_deg`, `return_loss_db_from_load`, `trs_friis_cascade`, `trs_link_budget`, `trs_rf_export_s2p`, `trs_rf_parse_s2p`, `trs_rf_simulate_stub_network`, `trs_rf_single_stub` | `errors`, `rf_lines`, `trs_noise_link` | Balance de enlace y Friis, adaptación con stub simple, carta de Smith, barrido de parámetros S y Touchstone |
| 11 | 11. Laboratorio Acústico y Audio Real | `_create_audio_lab_tab` | `_run_audio_lab_analysis`, `_run_dtmf_sequence_analysis`, `_run_aliasing_audio_analysis`, `_run_dither_audio_analysis`, `_run_filter_audio_analysis` | `audio_synthesis_tab`, `dtmf_sequence_tab`, `audio_effects_tab` | `audio_chirp`, `audio_dither_quantize`, `audio_duration_s`, `audio_filter`, `audio_multitone`, `audio_pink_noise`, `audio_sine`, `audio_white_noise`, `decode_dtmf_stream`, `detect_dtmf`, `dial_dtmf_sequence`, `dtmf_key_frequencies`, `generate_dtmf`, `load_wav`, `play_audio`, `save_wav`, `simulate_acoustic_aliasing`, `stop_audio` | `audio_lab`, `model` | Síntesis y osciloscopio, DTMF (Goertzel), aliasing audible, dither y filtrado de audio |
| 12 | 12. Síntesis de Fourier y Fenómeno de Gibbs | `_create_fourier_synth_tab` | `_run_fourier_synth_analysis` | `fourier_synth_tab` | `fourier_analyze_gibbs`, `fourier_audio_timbre`, `fourier_evaluate_waveform`, `fourier_ideal_waveform`, `fourier_partial_power`, `fourier_period_grid`, `fourier_preset_harmonics`, `gabor_uncertainty`, `play_audio`, `stop_audio` | `fourier_synth` | Serie truncada frente a forma de onda ideal, sobreoscilación de Gibbs, suavizado, potencia de Parseval y Gabor |
| 13 | 13. Procesos, Deteccion y Estimacion | `_create_stochastic_tab` | `_run_stochastic` | `stochastic_tab` | `amplitude_estimation_mc`, `binary_performance`, `binary_statistic_densities`, `crlb_amplitude`, `experiment_record`, `gaussian_pdf`, `generate_ar1`, `histogram_density`, `noise_sigma_for_snr_db`, `roc_binary`, `stochastic_scene_ar1` | — | AR(1): autocorrelación, PSD e histograma; detección binaria con ROC y Pfa/Pd; estimación ML frente a la CRB |
| 14 | 14. Wiener y Filtrado Adaptativo | `_create_wiener_tab` | `_run_wiener` | `wiener_tab` | `adaptive_lms`, `adaptive_lms_trajectory`, `adaptive_rls`, `design_wiener`, `error_surface`, `experiment_record`, `generate_ar1`, `learning_curve_mse`, `sample_mse_statistics`, `steady_state_mse` | — | Filtro de Wiener, NLMS/RLS, curvas de aprendizaje, superficie de error y trayectoria LMS |
| 15 | 15. Transformadas y Compresion | `_create_transforms_tab` | `_run_transforms` | `transforms_tab` | `compress_image_grayscale`, `dct_transform`, `lpc_encode`, `reconstruction_max_abs_error`, `sample_tones`, `wavelet_dwt`, `wavelet_idwt` | `library` | DWT/IDWT y error de reconstrucción, DCT, compresión de imagen y LPC |
| 16 | 16. OFDM, FEC y MIMO | `_create_ofdm_tab` | `_run_ofdm` | `ofdm_tab` | `experiment_record`, `mimo_capacity`, `mimo_capacity_waterfilling`, `ofdm_modulate`, `simulate_ofdm_ber` | — | Modulación OFDM, BER simulada y capacidad MIMO (con y sin water-filling) |
| 17 | 17. Sincronizacion, Sensores y Punto Fijo | `_create_sync_sensors_tab` | `_run_sync_sensors` | `sync_sensors_tab` | `apply_array_delays`, `delay_and_sum_beamform`, `estimate_cfo_kay`, `experiment_record`, `fixed_point_fir`, `sample_tones`, `simulate_pll` | `fixed_point_dsp`, `library` | CFO (Kay) y PLL, array con onda plana y beamforming DAS, FIR en punto fijo |
| 18 | 18. Calculadoras (C1-C25) y Prototipos | `_create_calculators_tab` | `_run_calculators`, `_run_analog_prototype_demo`, `_run_flattop_sonify_demo` | `signals_calculators_tab` | `analog_filter_prototype`, `list_calculators`, `realize_analog_filter`, `run_calculator`, `sonify_curve`, `window_reference` | `errors`, `windows` | Suite de 25 calculadoras C1–C25, prototipo y realización analógica (CircuitsLab), ventana flat-top y sonificación |
| 19 | 19. Ejercicios y Correccion | `_create_exercises_tab` | `_run_exercises` | `signals_exercises_tab` | `generate_exercise`, `grade_exercise`, `list_exercise_families` | `errors` | Generador sembrado de ejercicios (10 familias), corrector determinista con diagnóstico de errores comunes y pistas graduadas |
| 20 | 20. Practicas P0-P11 e Informes | `_create_practices_tab` | `_run_practices`, `_run_p0_dimension_check` | `signals_practices_tab` | `create_project_document`, `generate_practice_matlab_script`, `get_practice_guide`, `list_practices`, `render_practice_report_html`, `verify_matlab_dimension_op` | `errors` | Guiones P0–P11 (P3/P8 reservadas), verificador de dimensiones P0, código MATLAB, formato signals-lab/1 e informes |
<!-- catalogue:end -->

## 2. La UI no contiene lógica de solver: qué se comprobó

**Auditoría manual.** Se revisaron, el 2026-12-19, los métodos `_run_*` de los 20 mixins en
busca de cálculo hecho en la UI. Se trasladó al motor (dominio y servicio) todo lo que era una
fórmula de la materia:

| Pestaña | Cálculo que hacía la UI | Ahora lo hace |
|---|---|---|
| 1 | x[n] y envolvente con `math.cos`; decisión «repliegue» con `f > fs/2` | `library.sample_tones` / `evaluate_tones`; `SamplingVerdict.aliased_tones` |
| 2 | Expansión de polos y ceros a b/a quedándose con la parte real; ROC = max\|p\| | `TransferFunctionZ.from_poles_zeros` (falla si las raíces no son conjugadas) y `roc_infimum` |
| 4 | \|H(e^{jω})\| del FIR sumando exponenciales | `SignalsService.fir_magnitude_db` → `TransferFunctionZ.response_at` |
| 5 | Correlación cruzada sumada a mano | `matched.cross_correlation_at_lags` |
| 6 | Δ, Δ²/12 y 6,02·B + 1,76 | `quantize.uniform_quantizer_parameters` (también la usa `uniform_quantize`) |
| 8 | BER de 256-QAM con erfc; 16-APSK = BER(16-QAM) × 1,15 (factor inventado); k por diccionario; Es/N0 | `trs_digital.theoretical_ber_by_name` (16-APSK → sin forma cerrada, se muestra la estimación Monte Carlo), `bits_per_symbol_by_name`, `es_n0_db_from_eb_n0` |
| 9 | B = (1+α)Rb/2, Rb/2, Tb | `trs_digital.raised_cosine_bandwidth` |
| 10 | vp = c·VF; \|Γ\|∠Γ; ancho de banda fraccional | `transmission_lines.phase_velocity_from_velocity_factor`, `reflection_polar_deg`, `fractional_bandwidth_pct` |
| 12 | Forma de onda «ideal» propia (diente de sierra, triángulo y rectificadas **no coincidían** con la serie del motor); potencia de Parseval | `FourierSeriesSynthesizer.ideal_waveform` y `partial_power` |
| 13 | σ del ruido para una SNR; varianza AR(1) 1/(1−a²) | `parameter_estimation.noise_sigma_for_snr_db`; `stochastic_scene_ar1(...).autocorr_theory[0]` |
| 14 | MSE de régimen permanente | `adaptive_filtering.steady_state_mse` |
| 15 | Seno de prueba con `math.sin`; error máximo de reconstrucción | `library.sample_tones`; `discrete_transforms.reconstruction_max_abs_error` |
| 17 | Modelo de onda plana propio con redondeo al entero | `sensor_array_processing.apply_array_delays` (interpola) |

**Defectos que encontró la auditoría.** Cada uno tiene prueba de regresión.

- **Pestaña 12:** la forma de onda ideal no correspondía a los coeficientes que se mostraban.
- **Pestaña 2:** una raíz compleja sin su conjugada producía en silencio unos coeficientes b/a de
  otro sistema.
- **Pestaña 8:** la BER de 16-APSK se mostraba como si fuera teórica, pero salía de un factor
  sin fuente.

**Comprobación estática automática.** `tests/test_signals_ui_tab_catalogue.py` prohíbe en los 20
mixins:

- cualquier llamada a `math.*` o `cmath.*` que no figure en la lista blanca;
- importar `numpy` o `scipy`.

La lista blanca contiene solo esto:

| Módulo | Llamadas | Motivo |
|---|---|---|
| `lti_zplane_tab` | `math.degrees` | conversión de rad a grados para mostrar la fase |
| `fourier_synth_tab` | `math.exp` | ventana gaussiana de prueba para la demostración de incertidumbre de Gabor (estímulo, no resultado) |
| `sync_sensors_tab` | `cmath.exp`, `math.radians` | fasor de prueba con ruido sembrado que excita el estimador de CFO (estímulo), y conversión de grados a rad |

**Inventario exhaustivo de la aritmética con operadores.** La prueba
`test_arithmetic_inventory_is_exhaustive_and_current` recorre el AST de los 20 mixins y extrae
cada expresión aritmética más externa (`+ - * / // % **`, sin contar la concatenación de
cadenas). Ese multiconjunto debe coincidir **exactamente** con `ARITHMETIC_INVENTORY`: hoy,
**81 expresiones distintas y 90 apariciones**. Una expresión nueva, modificada o retirada sin
actualizar el inventario hace fallar la prueba.

**Las categorías se deciden con reglas mecánicas** (2026-12-20). Ninguna regla lee la etiqueta;
la prueba exige que la etiqueta coincida con lo que deciden:

| Categoría | Regla | Entradas |
|---|---|---|
| U | escalado por potencias de diez (\|k\| ≥ 2) de **una sola** magnitud que no es aritmética: `x/1000`, `x*1e6`, `x*100`; en ejecución, su valor es `float` o `int` | 42 |
| I | aritmética entera (`+ - // %`, constantes enteras, producto solo `len(...)·n`) cuyos nombres son índices de bucle, parámetros anotados `int` o enteros leídos de un control (`.value()`, `.currentIndex()`), `len` o `int`; o montaje de listas/cadenas. En ejecución, su valor es `int`, `list` o `str`. **Uso** (2026-12-20): un valor entero solo puede llegar a un índice o corte, a `range`/`enumerate`, a un *setter* de índice de Qt, a una comparación, o mostrarse como contador `i + 1` | 17 |
| EN | entrada del motor: su valor llega (por variables locales, atributos `self.x`, valores de retorno o parámetros de otros métodos) a un argumento de una llamada a `self.svc` o de un constructor de tipo del dominio; nunca se muestra como número | 21 |
| DR | solo dibujo: no se muestra y no llega al motor (umbral 0,5·máx del radar) | 1 |

Hoy hay **81 expresiones distintas y 90 apariciones**. Las antiguas «rejilla» y «señal de prueba»
se sustituyen por EN/DR porque esta división sí es decidible: una rejilla de evaluación y un
estímulo son ambos entradas del motor.

**Flujo entre métodos** (`tests/test_signals_ui_dataflow_audit.py`, apoyo en
`tests/signals_ui_audit.py`). El análisis trata los 20 mixins como una sola clase y sigue
variables locales, atributos `self.x`, valores de retorno de métodos y parámetros. Ningún valor
que acabe como texto puede derivar de aritmética de la pestaña distinta de U o I. Cuentan como
texto: campos de f-string, argumentos de `str()`/`format()`, operandos de `%` y argumentos de
`setText`/`setHtml`/`append`/`setToolTip`, etc. Lo que devuelve una llamada a `self.svc` cuenta
como resultado del motor. Hay controles negativos para cada vía (atributo, retorno, parámetro,
formato `%`).

**Movido al motor en esta pasada:** la frecuencia de evaluación del plan FDM, 2,5·max(f_c + B),
que elegía la pestaña 7 y fijaba el veredicto de Nyquist (`modulation.fdm_evaluation_rate_hz`).

**Las 5 definiciones (D) se trasladaron al motor.** Se eliminó la categoría:

| Pestaña | Antes en la UI | Ahora |
|---|---|---|
| 1 | `fs/2`, `0.5/fs*1000`, `fm/f_Nyquist` | `SamplingVerdict.nyquist_frequency_hz`, `zoh_delay_s`; `FmSweepFrame.rate_ratio` |
| 9 | `eye_height/2·100`, y jitter en ps como `jitter·Tb_ns·1000` (válido solo con t_sym = 1) | `EyePersistenceData.eye_height_fraction_of_polar_ideal`, `eye_width_fraction`, `jitter_*_ui`, `jitter_*_seconds(Tb)` (nuevo campo `t_sym`) |
| 11 | duración `len(muestras)/fs` | `audio_wav_io.duration_seconds` (`SignalsService.audio_duration_s`) |
| 12 | `T0 = 1/f0` y su rejilla temporal (era G pero se mostraba en ms: la comprobación de flujo lo detectó) | `FourierSeriesSynthesizer.period_grid` (`fourier_period_grid`) |

**Contenedores, `connect` y regla de uso de enteros** (2026-12-20). El flujo sigue también
valores guardados en listas y diccionarios (`append`/`extend`/`insert`/`update`, asignación por
índice, literales), argumentos por defecto de `lambda` y `functools.partial(self.m, ...)`, con
controles negativos para cada vía. `test_tabs_carry_no_value_the_flow_cannot_see` fija que las
pestañas no usan `getattr`/`setattr`/`exec`/`eval` ni `emit`, que el flujo no seguiría. La regla
de uso de enteros (`test_integer_values_reach_only_index_sinks`) encontró dos casos que la forma
dejaba pasar: el eje temporal de la convolución `res.n_ini + k` (pasó al motor como
`DiscreteConvResult.n_axis`) y la longitud de segmento de Welch `len(rx_vals) // 2`, que llega al
motor (reetiquetada EN).

**Intención de los estímulos** (`tests/test_signals_ui_value_audit.py`). Cada expresión EN tiene en
`EN_INTENT` un propósito y una propiedad, comprobada sobre los valores que tomó en la ejecución
instrumentada: p. ej. la frecuencia de muestreo DTMF supera 2·1633 Hz, la rejilla de F cubre
[0, ½], la rejilla de Pfa está en (0, 1), el barrido del stub va de f/2 a 3f/2, la rejilla de la
fdp es simétrica en ±4σ, los niveles de contorno son 1,25/2/4/8·J_min. Hay controles negativos
(un estímulo contrario al propósito hace fallar la propiedad).

**Barrido de valores.** Cada acción primaria `_run_*` (las entradas se obtienen del AST, también
a través de los métodos que llama) se ejecuta con todos sus controles en el mínimo, en el
máximo y en tres combinaciones aleatorias sembradas. Invariantes: ninguna excepción sin
capturar, ningún *traceback* en los informes, los tipos de U/I se mantienen y las propiedades
EN también. El barrido encontró una propiedad mal escrita (exigía retardo ≥ 1 en el eco del
radar, pero la UI admite retardo 0) y se corrigió la propiedad, no la UI.

**Límites.** Las reglas de forma y el flujo son estáticos. Que un estímulo sea el adecuado para
la lección es un juicio docente: las propiedades hacen falsable el propósito declarado, no
sustituyen la revisión de un profesor. El barrido es de fronteras más muestras aleatorias, no
exhaustivo. (Ampliado en la cuarta pasada: comprobación del fenómeno en la salida del motor y
dominios exhaustivos dentro de un alcance finito declarado; véase §3.)

**Valor corregido al delegar.** La pestaña 4 escribía a mano el lóbulo secundario de Hamming
(−42,7 dB) y el primer nulo (2/L). Ahora los lee de `SignalsService.window_reference`
(`analyze_window`): −43,0 dB y `WindowSpec.first_null_F`. La prueba
`test_window_reference_first_null_and_sidelobe_match_measured_spectrum` contrasta ambos valores
con el espectro medido de la ventana de SciPy (FFT con relleno de ceros; tolerancias de 12 % en
el nulo y 1,5 dB en el lóbulo, porque son valores de referencia de libro y los medidos dependen
de L).

## 3. Delegación en el servicio

Desde el 2026-12-19 las **17 pestañas** calculan solo a través de `SignalsService` (`self.svc`):
ninguna llama a funciones ni instancia clases de cálculo del dominio. Se añadieron al servicio
fachadas finas para las llamadas que antes iban directas: audio (reproducir, parar, WAV), síntesis
y efectos, DTMF, muestreo, LTI y biquads (incluida la cuantización en punto fijo), plantillas y
ventanas, TRS, RF (incluida `normalized_impedance` para la carta de Smith) y Fourier.

Lo que la UI sí hace, y se admite:

- **importar tipos de datos** del dominio para construir entradas y leer resultados. La prueba
  `test_tab_domain_imports_are_data_types_only` exige que cada nombre importado de
  `academic_core.domain` (en el módulo o dentro de un método) esté en la lista `DOMAIN_TYPES`
  (21 nombres) y que sea una enumeración, una dataclass o una excepción;
- **llamar a métodos de los objetos de resultado** que devuelve el servicio (por ejemplo
  `tf.impulse_response`, `cascade.group_delay`). Ese cálculo es del motor.

**Cambio de valor por defecto.** `SignalsService.advanced_apsk16_points` tenía como radio por
defecto 2,0, distinto del valor DVB-S2 del dominio (2,6) que usaba la pestaña. Ahora el servicio
usa 2,6.

**Comprobación en tiempo de ejecución (2026-12-19).** La comprobación estática no vería un
import dinámico. Por eso `test_no_tab_calls_domain_functions_at_run_time` y
`test_secondary_actions_run_without_error` instalan un perfilador (`sys.setprofile` y
`threading.setprofile`) mientras se ejecutan las 17 acciones primarias y las 19 secundarias más
las 4 exportaciones de código. Registran cada llamada a código de `academic_core/domain` hecha
desde un marco de los mixins o de `signals_lab.py` y exigen que:

- sea un método o propiedad de una clase (ninguna función de módulo del dominio llamada
  directamente);
- si construye un objeto (`__init__`, `__new__`, `__post_init__`), sea una dataclass o un tipo
  de la lista.

En la ejecución del 2026-12-19 vio 22 llamadas distintas desde las pestañas, todas métodos o
propiedades de objetos de resultado (`TransferFunctionZ`, `BiquadCascade`, `BiquadSection`,
`EyePersistenceData`, `SamplingVerdict`, `WindowSpec`, `FilterTemplate`). Una prueba de control
ejecuta una llamada directa compilada con el nombre de archivo de una pestaña y comprueba que se
registra y se rechaza. Otra prohíbe `importlib`, `__import__`, `sys.modules`, `eval(` y `exec(`
en los mixins.

**Cobertura completa en ejecución (2026-12-20).** La ejecución instrumentada
(`signals_ui_audit.instrumented_run`) recorre:

- las 17 acciones primarias;
- las acciones de `ACTIONS` (hoy 90): secundarias, todas las ramas de los controles (modulaciones,
  cuantización de coeficientes, modos y señales de audio, presets), entradas erróneas (texto no
  numérico, Fa ≤ Fp, raíz compleja sin pareja, buffer vacío), diálogos cancelados y fallos
  inyectados en el servicio (el motor lanza `SignalsError` y la pestaña debe informar);
- 8 guardas defensivas `if not hasattr(self, ...)`, ejecutadas sobre una instancia del mixin sin
  controles.

`test_every_tab_statement_runs_and_every_call_is_delegated` exige que se ejecute **cada sentencia
de cada método** de los 20 mixins (más de 1500; se excluyen solo las docstrings) y aplica la
comprobación de delegación a todas las llamadas vistas. Una prueba de control quita una acción y
comprueba que la rama queda señalada.

**Defectos que encontró la cobertura** (con prueba de regresión):

- **Carga adaptada (Z_L = Z0):** el motor devolvía un stub de longitud 0. En un stub en
  paralelo cortocircuitado eso es un cortocircuito en la línea. Ahora da λ/4 para stub en
  paralelo cortocircuitado y en serie abierto, y 0 para los otros dos. El oráculo de la prueba
  es la admitancia o impedancia del stub, escrita en la prueba.
- **Exportación Touchstone:** una excepción del escritor (dB no representa un valor nulo)
  rompía la pestaña sin capturar. Ahora se reintenta en formato RI y se avisa, o se informa del
  error.

**Widgets de gráficas.** Las comprobaciones cubren también los 41 módulos `ui` que importan las
pestañas:

- solo importan del dominio tipos de datos;
- no usan `importlib`, `__import__`, `eval` ni `exec` (se cambió un `__import__("re")` de
  `signals_plot_common.py`);
- en ejecución solo llaman a métodos de objetos de resultado (`SParameterSweep`).

Tres cálculos que hacían widgets pasaron al motor, con oráculos independientes:

| Widget | Antes | Ahora |
|---|---|---|
| `audio_spectrum_plots` | normalización dBFS de una cara, 2\|X\|/Σw, f_k = k·fs/N | `spectrum.single_sided_amplitude_dbfs` (oráculo: `numpy.fft.rfft`) |
| `fdm_spectrum_plots` | bandas [f_c − B, f_c + B] y solapes por pares | `modulation.fdm_band_layout` (bandas escritas en la prueba) |
| `quantization_plots` | escalera del cuantificador (Δ, umbrales de decisión) | `quantize.uniform_quantizer_staircase` |

Las funciones antiguas de los widgets quedan como envoltorios de compatibilidad.

**Más cálculos de la materia movidos al motor** (2026-12-20), con oráculos en
`tests/test_signals_widget_engine_moves.py` (formas cerradas, enumeración exhaustiva o vecino más
próximo por fuerza bruta):

| Widget | Antes | Ahora |
|---|---|---|
| `smith_chart_plots` (widget y SVG) | Γ, \|Γ\|, ∠Γ, ROE; Z = z·Z0 | `transmission_lines.load_reflection_summary`, `impedance_from_normalized` |
| `iq_constellation_plots` | fronteras de decisión (rejilla, bisectrices PSK) | `advanced_constellations.constellation_decision_boundaries` |
| `pole_zero_plots` (widget y SVG) | multiplicidad por `round(·,3)` / `< 1e-9` (el SVG separaba raíces dobles); estabilidad con tolerancias distintas | `transfer_function.group_root_multiplicities`, `poles_are_stable` |
| `quantization_plots` (widget y SVG) | Δ y SQNR de la insignia | `quantize.uniform_quantizer_parameters` |
| `gibbs_oscilloscope_plots` | nivel del límite de Gibbs | `GibbsAnalysisReport.theoretical_bound_level` |
| `sampling_spectrum_plots` y su tabla | réplicas k·fs ± f_max (dos reglas de borde distintas) y veredicto de Nyquist | `sampling.sampled_spectrum_replicas` |

**Inventario de la aritmética de dibujo** (`tests/test_signals_widget_arithmetic_audit.py`). Las
1664 expresiones aritméticas más externas de los 33 módulos de widgets con aritmética se
clasifican por destino, con reglas que no leen etiquetas: G (geometría, estilo o control), T
(etiqueta de tick), X (otro texto visible) y D (valor que sale del módulo). Los recuentos por
módulo están fijados. Un número mostrado como texto (X) tiene que ser escalado U, aritmética I,
una variable de tick o una de las 25 expresiones revisadas de `REVIEWED_TEXT` (32 hasta la cuarta pasada) (extensión de ejes,
paso de ticks, sonda del ratón, recuento de celdas no finitas), con coincidencia exacta. Cada
clase que pinta datos (23) tiene una prueba de inversión por etiquetas o de invariante
geométrico, y los 18 exportadores SVG se llaman desde alguna prueba.

**Cuarta pasada (2026-12-20).**

- **Geometría, vértice a vértice** (`tests/test_signals_widget_random_inversion.py`). Para 12
  widgets de datos (stem, convolución, respuesta en frecuencia, Bode, espectro con ventana,
  correlación de radar, parámetros S, constelación, Gibbs, barras armónicas, osciloscopio de audio
  y cuantificador), cada vértice dibujado se invierte por las etiquetas de los ejes hasta el dato
  de entrada. Se usan 6 conjuntos aleatorios sembrados por widget, con tolerancia de un píxel
  (escala de un tick por píxel). La escalera del cuantificador se compara con la del motor. La
  geometría de maquetación, que no tiene valor de dato, se comprueba con un invariante en 23
  widgets × 3 tamaños (320×200, 560×300, 1100×640): nada se pinta fuera del widget. Como
  QSvgGenerator descarta el recorte, en los 6 widgets que recortan se comprueba que cada región
  de recorte queda dentro del widget. Son 141 casos.
- **Valores D, revisados por punto de salida** (`tests/test_signals_widget_handoff_values.py`).
  El clasificador registra dónde sale cada valor D: llamada, retorno, atributo, campo o función
  entregada por nombre. Las 125 expresiones salen por 38 puntos, y cada uno tiene en
  `HANDOFF_REVIEW` qué es el valor y una prueba existente que lo ejercita, con coincidencia exacta.
  - Se corrigieron dos sobreaproximaciones del clasificador. Guardar en `self.a[i]` contaminaba
    el `self` entero, y eso hacía pasar por texto el mapeo del ratón de polos y ceros y el suelo
    de la barra de color. Además, las funciones entregadas por nombre a los ayudantes SVG no se
    resolvían. Con ello `REVIEWED_TEXT` baja de 32 a 25 entradas.
  - Se retiró un valor guardado y nunca leído (`SpectrogramWidget._color_scale_db`).
  - Tres puntos no tenían prueba propia y ahora la tienen: arrastre real de polos con QTest
    (ida y vuelta píxel→plano→píxel, conjugado y ROC), doble clic con conjugado, y punto de
    operación de la ROC.
- **Dominios de valores** (`tests/test_signals_ui_value_domains.py`, unos 3 min):
  - producto cartesiano completo de combos y casillas de cada acción (160 ejecuciones);
  - cada valor de cada control entero, de uno en uno (441 ejecuciones). La excepción declarada
    es `spin_trs_syms`: 199 de sus 1901 valores (los 64 primeros, los 64 últimos y los
    múltiplos de 25);
  - para los 56 controles reales, cobertura por pares de clases frontera (mín, mín+paso, defecto,
    punto medio, máx−paso, máx), con un generador voraz verificado contra la lista completa de
    pares.
  Las propiedades EN se comprueban en cada ejecución por separado. Un mutante que falla solo con
  13 bits sobrevive al barrido anterior y lo mata este.
- **Resultados de los estímulos** (`tests/test_signals_stimulus_outcomes.py`, revisión en
  [SIGNALS_STIMULUS_REVIEW.md](SIGNALS_STIMULUS_REVIEW.md)). Las 21 expresiones EN tienen una
  comprobación del fenómeno en la salida del motor. Encontró que el FIR de Hamming de la pestaña
  de filtros no cumplía su plantilla (−15,6 dB frente a 40 dB). Ahora usa
  `design_fir_window_for_template`, que falla de forma explícita si la ventana no alcanza αa.

**Quinta pasada (2026-12-20).**

- **Geometría de los 23 widgets, vértice a vértice** (`tests/test_signals_widget_random_inversion.py`,
  223 casos). Se añaden los 11 widgets que solo tenían casos fijos, con 6 conjuntos sembrados
  cada uno:
  - XYCurve (lineal y logarítmico), cascada BER (curva y puntos Monte Carlo) y diagrama de ojo
    (cada vértice de cada traza; el eje temporal se lee de las etiquetas «±Tb/2»);
  - polos y ceros, y Smith (Γ, admitancia −Γ, círculo de ROE, barrido y trayectoria de
    adaptación). Se pintan a 800×800 para que un píxel sea una fracción pequeña de |z|;
  - DTMF (todas las barras y el umbral con una sola constante), balance de enlace (cada nivel,
    suelo de ruido y sensibilidad) y FDM (vértices y bordes de solape contra intersecciones
    calculadas aparte);
  - espectro de muestreo, contra las réplicas del motor y la curva ZOH |sinc|;
  - espectrograma: cada celda de la imagen embebida tiene el color del viridis de matplotlib, y
    los bordes de la imagen caen en los bordes de celda;
  - espectro de audio, cada vértice contra un espectro numpy independiente.

  Donde el widget recorta, cada vértice se invierte igualmente: el SVG conserva las coordenadas
  sin recortar, y un vértice fuera del marco debe corresponder a un dato fuera del eje.
- **Recorte comprobado en ráster.** `test_off_range_data_is_not_painted_outside_the_plot` pinta
  en QImage, donde Qt sí aplica el recorte, con datos fuera de rango en cuatro widgets (BER,
  espectro de audio, XYCurve con zoom y espectro de muestreo). Ningún píxel del color de datos
  puede caer fuera del marco; el texto no se pinta, para que no haya píxeles que excusar.
  - **Defecto encontrado y corregido:** la cascada BER pintaba BER < 10⁻⁸ bajo el marco e
    incluso fuera del widget (y = 385 con un alto de 300). Es el caso de BPSK por encima de unos
    12 dB. Ahora recorta curvas, punto de operación y puntos Monte Carlo al área del gráfico.
- **Valores D, propiedades aleatorizadas** (`tests/test_signals_handoff_properties.py`, 33
  casos, 300 entradas sembradas por propiedad). Cubre:
  - zoom y desplazamiento (lineal y en décadas), con ida y vuelta;
  - interpolación del cursor contra `numpy.interp`, en cada muestra, y devolviendo None junto a
    un NaN; Δx y Δy;
  - `nice_ticks`, la rejilla SNR y el zoom de la lupa;
  - réplicas del muestreo contra una enumeración por fuerza bruta;
  - tablas de valores con datos aleatorios;
  - arrastre de polos a 16 destinos aleatorios con QTest.

  El docstring de `nice_ticks` decía «1/2/5» y «al menos los extremos». En realidad usa también
  pasos de 2,5 y da al menos ⌊objetivo/2⌋ marcas. El docstring se ha corregido.
- **Dominios de valores** (`tests/test_signals_ui_value_domains.py`):
  - `spin_trs_syms` se recorre entero (1901 valores);
  - los 8 controles reales con ≤ 300 valores representables se recorren enteros (1009
    ejecuciones);
  - las clases frontera pasan de pares a **3-way**: cada terna de representantes de tres
    entradas se ejecuta al menos una vez (3543 ejecuciones, con un generador verificado contra la
    lista completa de ternas).
- **FIR por ventanas.** No hay ejercicio oficial con solución, así que no hay validación de regla
  11. Se añade un oráculo diferencial con scipy: los coeficientes son iguales a los de `firwin`
  (5 ventanas × LP/HP × 5 longitudes, error < 1e-12), y la longitud inicial y la β de Kaiser son
  iguales a las de `kaiserord`. El docstring anterior afirmaba la comparación con `firwin` sin
  que hubiera prueba; ahora la hay.
- **Welch del radar (20,8 %).** Ya no es un supuesto, está demostrado. La PSD del motor es igual
  a `scipy.signal.welch` con los mismos parámetros. ∫S df es exactamente la potencia de los
  segmentos ponderada por la ventana (Parseval, menos la mitad de los bins extremos del
  trapecio). En una señal estacionaria el mismo estimador coincide con la potencia temporal
  (< 5 %).

**Límites.**

- La inversión vértice a vértice usa 6 conjuntos aleatorios por widget: es una muestra, no todas
  las entradas. La tolerancia es un píxel.
- El recorte en ráster se comprueba en 4 widgets con datos fuera de rango. En el resto de los
  widgets que recortan, la prueba de vértices muestra que el dato del vértice es correcto, y la
  prueba de maquetación que la región de recorte queda dentro del widget.
- Las propiedades D son muestras sembradas (300 por propiedad). Los puntos de salida de estilo o
  de rutas de archivo (iconos, caché de glifos, color de serie) conservan solo su prueba citada.
- Los dominios son exhaustivos solo dentro del alcance finito indicado:
  - combinaciones discretas con los controles numéricos en su valor por defecto;
  - cada entero por separado, `spin_trs_syms` incluido;
  - los 8 reales pequeños por separado.

  Los otros 48 reales, unos 71,6 millones de valores, tienen solo cobertura por clases en ternas.
  No queda excluido un fallo que dependa de un real que no sea representante, o de cuatro o más
  valores combinados.
- La adecuación docente de los estímulos está pendiente de firma (SIGNALS_STIMULUS_REVIEW.md).

## 4. Recuentos históricos

Los recuentos de los documentos antiguos se conservan como historia y no describen la UI actual:

| Documento | Recuento | Contexto |
|---|---|---|
| `SIGNALS_LAB_README.md`, registro de cambios | «10 pestañas» | estado antes de las prácticas 11-17 |
| `SIGNALS_LAB.md` | «12 pestañas» | estado antes de las prácticas 13-17 |
| `SIGNALS_LAB_AUDIT_2026-12-11.md` | — | instantánea fechada |

`tests/test_signals_trs.py::test_signals_lab_panel_has_all_17_tabs` comprueba las 17 etiquetas
exactas y pinta las 17 páginas. Sustituye a la antigua `..._has_all_10_tabs`, que afirmaba
`count == 17` pero solo comprobaba 10 nombres y pintaba 10 páginas.

## 5. Estilos y tema claro/oscuro (hallazgos del 2026-11-20)

Estado de los tres hallazgos de la revisión del 2026-11-20:

| Hallazgo | Estado actual | Evidencia |
|---|---|---|
| Estilo local en el título | Sustituido por `PageHeader` (D11) | `signals_lab.py`; búsqueda sin `setStyleSheet` en la UI de Señales |
| Colores de error fijos | Todos los colores proceden de tokens del tema (`_C.error_ink`, `_tok(...)`); no queda ningún hexadecimal, `QColor(` literal ni `Qt.red` en los 20 mixins ni en `signals_lab.py` | `tests/test_theme_no_hex.py`, comprobación estática de `test_signals_ui_tab_catalogue.py` |
| Fondo blanco de las gráficas en tema oscuro | Los 23 widgets pintan el fondo con el token `card` en claro, en oscuro y en las 8 variantes de accesibilidad, sin bloques casi blancos en oscuro | `tests/test_signals_widget_render_audit.py` |
| (Nuevo, 2026-12-19) Informes HTML con colores del tema anterior tras cambiar de tema | **Corregido.** `SignalsLabPanel.changeEvent` regenera los 17 informes cuando cambia la paleta | `test_signals_ui_tab_catalogue.py::test_reports_follow_theme_switch` |

| (Nuevo, 2026-12-19) Informes con estilos `style=` en línea | **Sustituidos por clases.** `ui/signals_report_style.py` genera una hoja CSS con los tokens del tema activo (12 clases: `ok`, `err`, `acc`, `b`, `lg`, `xl`, `tbl`, `grid`, `th`, `th-acc`, `code`, `note`). `SignalsLabPanel` la instala en los 17 navegadores de informe antes de generarlos y la reinstala al cambiar de tema | `test_reports_use_theme_classes_not_inline_styles` (0 `style=`; cada `class=` dentro de las 12), `test_report_stylesheet_is_built_from_the_live_theme`, `test_reports_follow_theme_switch` |
| (Nuevo, 2026-12-19) Texto de acento sobre la nota Monte Carlo | **Corregido.** `accent` sobre `selection` daba 4,07:1 en claro (< 4,5). La clase `acc` usa ahora `accent_text` (5,79:1) | `test_report_classes_reach_wcag_aa_in_every_theme_variant` |

**Contraste.** Se comprueban los 16 pares de texto (`success_ink`, `error_ink`, `accent_text`,
`ink`) × fondo (`field`, `card`, `selection`, `ground`) en las 8 variantes del tema: todos ≥ 4,5:1;
el mínimo es 5,33:1 (`error_ink` sobre `selection`). Además, la prueba lee la hoja generada en
claro y en oscuro y exige que cada color de texto y de fondo que use esté en esos conjuntos.

**Revisión visual (2026-12-19).** Se renderizaron los 17 informes en tema oscuro y en tema claro
(34 capturas, dos hojas por tema; el informe de la pestaña 11 tras decodificar DTMF y el de la 8
tras Monte Carlo) y se miraron uno a uno. Resultado: texto legible en todos; los colores de
estado (verde/rojo) y de acento se distinguen del texto normal; las tablas mantienen los bordes;
no hay fondos claros en oscuro. Observaciones que no son de estilo y quedan anotadas:

- Qt no pinta `border-left` en un `div`, así que la nota Monte Carlo se ve como bandas de fondo
  por párrafo, sin la línea lateral;
- el informe de la pestaña 10 usa títulos en catalán («Balanç d'Enllaç»), como otras etiquetas
  de esa pestaña: es anterior y no se ha cambiado;
- con ruido nulo, el informe del ojo muestra Q = 10000 (valor de saturación del motor) y el
  jitter en ps con muchas cifras.

**No establecido.** La revisión visual la hice yo, sobre capturas offscreen; no la ha hecho un
usuario humano en pantalla. No se probaron las variantes de alto contraste ni daltonismo de forma
visual (solo por cálculo de contraste).
