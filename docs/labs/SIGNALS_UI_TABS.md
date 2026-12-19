# SignalsLab: catálogo canónico de pestañas de la UI (SIG-GAP-03)

**Fecha:** 2026-12-19. **Fuente de verdad:** `src/academic_core/ui/signals_lab.py`, que construye
la UI. La prueba `tests/test_signals_ui_tab_catalogue.py` compara este documento con el código y
falla si dejan de coincidir. Lo que se comprueba:

- las etiquetas y su orden;
- el constructor y las acciones de cada pestaña;
- los módulos mixin que la forman;
- los métodos de `SignalsService` que usa;
- los módulos de dominio que importa directamente.

**Ruta.** La aplicación abre el laboratorio en la ruta `engineering/signals` (`ui/routes.py`).
Cada práctica se elige en el panel «Prácticas»: una lista (`ListStack`) con las 17 entradas
siguientes, en este orden. No hay pestañas ocultas ni rutas propias por práctica.

**Recuento.** Hay **17 pestañas**, construidas por **20 mixins**: la pestaña 10 combina 2 módulos
y la 11 combina 3. Los recuentos de 10 y 12 pestañas que aparecen en documentos antiguos son
históricos (véase §4).

## 1. Catálogo

Leyenda de columnas:

- **Mixins:** son módulos de `src/academic_core/ui/`; el primero define el constructor.
- **Acciones:** son los métodos `_run_*` que recalculan la pestaña. La primera es la acción
  primaria que se ejecuta al abrir la UI y al cambiar de tema.
- **Servicio:** son los métodos de `SignalsService` (`self.svc`) que usa.
- **Dominio directo:** son los módulos de `academic_core.domain.signals` que la pestaña importa
  sin pasar por el servicio (véase §3).

<!-- catalogue:start -->
| # | Etiqueta | Constructor | Acciones | Mixins | Servicio | Dominio directo | Responsabilidad |
|---|---|---|---|---|---|---|---|
| 1 | 1. Muestreo y Aliasing | `_create_sampling_tab` | `_run_sampling_analysis` | `sampling_tab` | `evaluate_tones`, `fm_sweep_frames`, `sample_tones` | `audio_lab`, `conv`, `library`, `sampling` | Criterio de Nyquist, frecuencias aparentes, x[n] y su envolvente, barrido animado de f_m, audio de aliasing |
| 2 | 2. Sistemas LTI y Plano Z | `_create_lti_zplane_tab` | `_run_lti_analysis` | `lti_zplane_tab` | `tf_from_poles_zeros`, `unit_circle_sweep` | `biquad_sos`, `errors`, `transfer_function` | H(z) desde b/a, polos y ceros arrastrables, ROC, estabilidad, Bode y retardo de grupo, recorrido de la circunferencia unidad, exportación de código biquad |
| 3 | 3. Convolución | `_create_convolution_tab` | `_run_convolution` | `convolution_tab` | `convolution_frames`, `convolve_discrete` | `model` | Convolución discreta, regímenes y animación paso a paso |
| 4 | 4. Diseño de Filtros | `_create_filter_design_tab` | `_run_filter_design` | `filter_design_tab` | `design_fir`, `design_iir_butterworth`, `estimate_filter_orders`, `fir_magnitude_db`, `group_delay` | `errors`, `model`, `spectrum`, `template`, `windows` | Plantilla paso bajo, órdenes FIR/IIR, FIR Hamming e IIR Butterworth, respuesta, retardo de grupo y espectro de ventana |
| 5 | 5. Radar y Filtro Adaptado | `_create_radar_tab` | `_run_radar_detection` | `radar_tab` | `cross_correlation_at_lags`, `estimate_psd_welch`, `estimate_radar` | `model`, `stft` | Retardo y distancia por correlación cruzada, PSD de Welch y espectrograma del eco |
| 6 | 6. Cuantización ADC | `_create_quantization_tab` | `_run_quantization` | `quantization_tab` | `quantizer_parameters` | `audio_lab` | Paso Δ, potencia de ruido Δ²/12, SQNR teórica, curva Q(x) y audio con dither |
| 7 | 7. Modulación y FDM | `_create_fdm_tab` | `_run_fdm` | `fdm_tab` | — | `modulation` | Plan FDM de tres canales, solapes y ancho de banda total |
| 8 | 8. TRS: Constelaciones I/Q y BER | `_create_trs_constellation_tab` | `_run_trs_constellation`, `_run_monte_carlo_ber` | `trs_constellation_tab` | `bits_per_symbol_by_name`, `es_n0_db_from_eb_n0`, `theoretical_ber_by_name` | `trs_advanced`, `trs_digital` | Constelaciones con canal no ideal, EVM/MER, BER teórica, curvas BER y Monte Carlo con IC de Wilson |
| 9 | 9. TRS: Banda Base y Ojo | `_create_trs_eye_tab` | `_run_trs_eye` | `trs_eye_tab` | — | `trs_advanced`, `trs_digital` | Códigos de línea, diagrama de ojo con persistencia, máscara, jitter y ancho de banda de coseno alzado |
| 10 | 10. TRS: Ruido y Enlace RF | `_create_trs_noise_link_tab` | `_run_trs_noise_link`, `_run_trs_stub_matching`, `_run_trs_stub_sweep` | `trs_link_budget_tab`, `trs_stub_matching_tab` | — | `rf_lines`, `trs_noise_link` | Balance de enlace y Friis, adaptación con stub simple, carta de Smith, barrido de parámetros S y Touchstone |
| 11 | 11. Laboratorio Acústico y Audio Real | `_create_audio_lab_tab` | `_run_audio_lab_analysis`, `_run_dtmf_sequence_analysis`, `_run_aliasing_audio_analysis`, `_run_dither_audio_analysis`, `_run_filter_audio_analysis` | `audio_synthesis_tab`, `dtmf_sequence_tab`, `audio_effects_tab` | — | `audio_lab`, `dtmf`, `model` | Síntesis y osciloscopio, DTMF (Goertzel), aliasing audible, dither y filtrado de audio |
| 12 | 12. Síntesis de Fourier y Fenómeno de Gibbs | `_create_fourier_synth_tab` | `_run_fourier_synth_analysis` | `fourier_synth_tab` | `fourier_ideal_waveform`, `fourier_partial_power` | `audio_lab`, `fourier_synth` | Serie truncada frente a forma de onda ideal, sobreoscilación de Gibbs, suavizado, potencia de Parseval y Gabor |
| 13 | 13. Procesos, Deteccion y Estimacion | `_create_stochastic_tab` | `_run_stochastic` | `stochastic_tab` | `amplitude_estimation_mc`, `binary_performance`, `binary_statistic_densities`, `crlb_amplitude`, `gaussian_pdf`, `generate_ar1`, `histogram_density`, `noise_sigma_for_snr_db`, `roc_binary`, `stochastic_scene_ar1` | — | AR(1): autocorrelación, PSD e histograma; detección binaria con ROC y Pfa/Pd; estimación ML frente a la CRB |
| 14 | 14. Wiener y Filtrado Adaptativo | `_create_wiener_tab` | `_run_wiener` | `wiener_tab` | `adaptive_lms`, `adaptive_lms_trajectory`, `adaptive_rls`, `design_wiener`, `error_surface`, `generate_ar1`, `learning_curve_mse`, `sample_mse_statistics`, `steady_state_mse` | — | Filtro de Wiener, NLMS/RLS, curvas de aprendizaje, superficie de error y trayectoria LMS |
| 15 | 15. Transformadas y Compresion | `_create_transforms_tab` | `_run_transforms` | `transforms_tab` | `compress_image_grayscale`, `dct_transform`, `lpc_encode`, `reconstruction_max_abs_error`, `sample_tones`, `wavelet_dwt`, `wavelet_idwt` | `library` | DWT/IDWT y error de reconstrucción, DCT, compresión de imagen y LPC |
| 16 | 16. OFDM, FEC y MIMO | `_create_ofdm_tab` | `_run_ofdm` | `ofdm_tab` | `mimo_capacity`, `mimo_capacity_waterfilling`, `ofdm_modulate`, `simulate_ofdm_ber` | — | Modulación OFDM, BER simulada y capacidad MIMO (con y sin water-filling) |
| 17 | 17. Sincronizacion, Sensores y Punto Fijo | `_create_sync_sensors_tab` | `_run_sync_sensors` | `sync_sensors_tab` | `apply_array_delays`, `delay_and_sum_beamform`, `estimate_cfo_kay`, `fixed_point_fir`, `sample_tones`, `simulate_pll` | `fixed_point_dsp`, `library` | CFO (Kay) y PLL, array con onda plana y beamforming DAS, FIR en punto fijo |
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

**Lo que queda en la UI y se considera presentación.** No son soluciones de la materia:

- conversiones de unidades para mostrar (kHz, ms, µs, ps, %);
- rejillas de evaluación y rangos de ejes (por ejemplo `freqs_F`, ±4σ, la rejilla de Pfa);
- el umbral de dibujo del radar (0,5·máx);
- los estímulos de demostración con semilla fija (pulso del radar, ruido gaussiano de Wiener,
  imagen sintética de la pestaña 15).

**Límite.** La comprobación estática no detecta aritmética escrita con operadores (`*`, `/`,
`**`). Esa parte se cubrió solo con la revisión manual descrita arriba, en la fecha indicada.

## 3. Delegación en servicios: estado real (desviación documentada)

Todas las pestañas delegan el cálculo en el **motor**. Sin embargo, no todas lo hacen a través de
`SignalsService`:

- **Sin uso de `self.svc`:** las pestañas 7, 9, 10 y 11. Llaman directamente a funciones de
  `academic_core.domain.signals` (`modulation`, `trs_digital`, `trs_advanced`, `rf_lines`,
  `trs_noise_link`, `audio_lab`, `dtmf`).
- **Mixtas:** las pestañas 1, 2, 4, 5, 6, 8, 12, 15 y 17 usan el servicio para parte del cálculo
  y el dominio directamente para otra parte. La columna «Dominio directo» del catálogo lo
  detalla. Algunas de esas importaciones son solo tipos (`model`, `errors`, `template`,
  `windows`, `library.Tone`).
- **Solo servicio:** las pestañas 3, 13, 14 y 16.

Esto **no** es lógica de solver en la UI, pero sí es una capa de servicio incompleta. Queda
abierto como residuo de SIG-GAP-03: añadir fachadas de servicio para esas llamadas y estrechar
esta tabla.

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

**No establecido.** Los informes siguen usando estilos `style=` en línea, aunque con valores de
token. No se ha hecho una inspección visual humana de cada informe en tema oscuro. El contraste
de los colores de los informes sobre el fondo de `QTextBrowser` solo está cubierto por los pares
del Anexo A (`tests/test_theme_contrast.py`).
