# Matriz de cobertura de SignalsLab (trazabilidad modulo -> servicio -> UI -> tests)

**Fecha de verificacion:** ejecucion local de la suite de señales sobre esta rama
(`python -m pytest tests -k "test_signals or test_circuits_trs2" -q`, QT offscreen para UI):
**520 tests, 0 fallos, 0 errores, 2 skipped** (conteo JUnit), salida limpia en ~43 s tras la auditoria de rendimiento (correccion de la tolerancia de la fraccion continua en comms.metrics, cache de pulsos/taps del ojo y gram de Wiener por prefijos de retardo; la suite SIGUE pasando sin SciPy por los importorskip).
> **Actualización 2026-12-18 (rama `claude/modest-heisenberg-2ash32`, ejecución local, sin CI):** el mismo comando da **1271 tests, 0 fallos, 0 errores, 3 skips** (3 skips de colección ajenos a Signals). El aumento se debe a la auditoría de renderers SIG-GAP-01/02 (`test_signals_svg_renderer_contract.py`, `test_signals_widget_render_audit.py`, `test_signals_svg_browser_consumer.py`, `test_signals_curve_renderers.py`, `test_signals_widget_label_inversion.py`, `test_signals_spectrogram_colormaps.py`). Evidencia y límites en [SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md). La cifra de 520 de arriba es histórica.

Esta matriz distingue *implementado y contrastado en tests nombrados* de
*oraculo analitico independiente* (formula cerrada, fuerza bruta, SciPy/NumPy si estan
disponibles) y de *validacion con ejercicios oficiales* (regla 11, casos ES-01..ES-40 de examenes UPC en `test_signals_exam_acceptance.py` y `test_signals_calculators_dtmf_welch.py`).

Nombrado de modulos (regla de organizacion): cada archivo se llama por el tema
exacto que implementa su motor (p. ej. `fir_parks_mcclellan.py` contiene
`design_fir_parks_mcclellan`); los prefijos heredados `trs_*` se conservan por
compatibilidad de imports y sus cabeceras aclaran que son comunicaciones, no
Tractament del Senyal 230918.

Division por temas (con el modulo original como shim reexportador): `channel_coding` -> convolutional/block/ldpc/polar/turbo; `rf_lines` -> transmission_lines/s_parameters/touchstone_io; `trs_advanced` -> advanced_constellations/channel_impairments/eye_diagram_persistence/monte_carlo_ber; `audio_lab` -> audio_wav_io/audio_synthesis/audio_dither/audio_filtering/dtmf_sequences/audio_playback; `ui/signals_plots` -> signals_plot_common/pole_zero_plots/time_plots/spectrum_plots/constellation_plots/rf_plots.

## Familias del nucleo SST (230913)

| Familia | Modulo(s) del motor | Servicio | UI | Tests / oraculo |
|---|---|---|---|---|
| Biblioteca de señales | `library.py`, `model.py`, `audio_lab.py`, `fourier_synth.py` | `generate_*` (dominio), `audio_sine`, `fourier_preset_harmonics` | 1, 11, 12 | `test_signals_domain_core.py`, `test_signals_audio_lab.py`, `test_signals_fourier_synth.py` (ES) |
| Sistemas LTI, convolucion, TF Z/S | `lti.py`, `conv_view.py`, `transfer_function.py` | `linear_convolve`, `analyze_transfer_function_z/s`, `residuez` | 2, 3 | `test_signals_inverse_read_and_lti.py`, `test_signals_transfer_function_and_ui.py`, ES-01..40 |
| Espectro y lectura inversa | `spectrum.py`, `spectral_model.py`, `spectral_read.py`, `windows.py` | `compute_spectrum`, `solve_inverse_spectrum` | 1, 4 | ES + `test_signals_exhaustive_audit.py` |
| Muestreo, reconstruccion, cuantizacion | `sampling.py`, `quantize.py`, `calculators.py`, `fixed_point_dsp.py` | `check_sampling`, `reconstruct`, `quantize`, `quantize_fixed_point`, `fixed_point_fir` | 6, 17 | `test_signals_fixed_point_dsp.py` (modos de redondeo/overflow exactos), ES |
| Modificacion y multiplexacion | `modulation.py` (AM/FDM/TDM), `trs_analog.py` (AM/DSB/SSB/FM + demod FM), `trs_digital.py` (I/Q, BER, codigos de linea) | `modulate_am`, `tdm_multiplex`, `trs_demodulate_fm`, `trs_ber` | 7, 8, 9 | `test_signals_trs.py`, `test_signals_audit_fixes.py` (SSB/linea/PSD-DC) |
| Filtros FIR (ventanas, muestreo frec., Parks-McClellan) | `fir_design.py`, `fir_parks_mcclellan.py` | `design_fir`, `design_fir_parks_mcclellan`, `find_minimal_parks_mcclellan` | 4 | `test_signals_fir_parks_mcclellan.py`: ripples de plantilla, equioscilacion, SciPy `remez` |
| Filtros IIR (catálogo completo) | `iir_design.py`, `iir_prototypes.py` (prototipos Bessel/Cheby-I/Cheby-II/eliptico + Jacobianas elipticas propias) | `design_iir_family`, `design_iir_digital`, `analog_iir_prototype` | 4 | `test_signals_iir_prototypes.py`: respuesta vs SciPy a 1e-6, bordes analiticos |
| STFT / Welch / espectrograma | `stft.py` (+ ISTFT WOLA/COLA), `welch.py` | `compute_stft`, `stft_roundtrip`, `estimate_psd_welch` | 5 | `test_signals_audit_fixes.py` (reconstruccion exacta rectangular/Hann) |
| Multirrate / polifase | `multirate.py`, `polyphase_multirate.py` | `downsample`, `downsample_polyphase`, `characterize_multirate` | 4 (filtros) | `test_signals_polyphase_multirate.py`: identidad noble directo vs polifasico a 1e-12 |

## Bloque TRS 230918 (procesos, deteccion, estimacion, Wiener, adaptativo)

| Familia | Modulo(s) | Servicio | UI | Tests / oraculo |
|---|---|---|---|---|
| Procesos discretos (TRS-1) | `stochastic_processes.py` | `stochastic_scene_ar1`, `estimate_autocorrelation`, `generate_ar1/ma/arma` | 13 | `test_signals_stochastic_processes.py`: teoria AR/MA/ARMA, Parseval, NumPy autovalores |
| Deteccion (TRS-2) | `signal_detection.py` | `binary_performance`, `mary_detector`, `simulate_detection_mc`, `energy_detector` | 13 | `test_signals_signal_detection.py`: analitica vs Monte Carlo, chi2 vs tablas/SciPy |
| Estimacion (TRS-3) | `parameter_estimation.py` | `estimate_frequency_ml`, `estimate_delay_ml`, `estimate_ar_model`, `estimate_channel_*` | 13 | `test_signals_parameter_estimation.py`: CRB, Levinson exacto, Burg=YW |
| Wiener (TRS-4) | `wiener_filtering.py` | `design_wiener`, `design_wiener_predictor`, `wiener_noise_cancellation`, `wiener_denoise_spectral` | 14 | `test_signals_wiener_filtering.py`: empirico vs teoria R w=p |
| Adaptativo (TRS-5) | `adaptive_filtering.py` | `adaptive_lms`, `adaptive_rls`, `adaptive_noise_cancellation` | 14 | `test_signals_adaptive_filtering.py`: planta conocida, RLS=LS, seguimiento |
| Transformadas/bancos/compresion | `discrete_transforms.py`, `media_compression.py` | `wavelet_dwt`, `klt_transform`, `compress_image_grayscale`, `compress_video_dct`, `lpc_encode` | 15 | `test_signals_discrete_transforms.py` (DCT=SciPy), `test_signals_media_compression.py` (PSNR/LPC exacto) |
| Senales de sensores | `sensor_array_processing.py` | `mvdr_beamformer`, `estimate_doa`, `localize_tdoa`, `kalman_track` | 17 | `test_signals_sensor_array_processing.py`: geometria exacta |

## Comunicaciones digitales (cadena completa, dominio SignalsLab)

| Familia | Modulo(s) | Servicio | UI | Tests / oraculo |
|---|---|---|---|---|
| Sincronizacion | `carrier_symbol_synchronization.py` | `estimate_cfo_kay`, `simulate_pll`, `estimate_timing_offset`, `gardner_recovery` | 17 | `test_signals_carrier_symbol_synchronization.py`: CFO/PLL/timing sembrados |
| Codificacion de canal (FEC) | `channel_coding.py` (convolucional+Viterbi, Hamming, LDPC PEG+BP, polar SC, turbo BCJR) | `convolutional_encode`, `viterbi_decode`, `ldpc_encode/decode`, `polar_encode/decode`, `turbo_encode/decode` | 16 | `test_signals_channel_coding.py`: Viterbi vs fuerza bruta ML, Hamming exhaustivo, BP, BER polar/turbo |
| OFDM | `ofdm_modulation.py` | `ofdm_modulate/demodulate`, `simulate_ofdm_ber`, `estimate_ofdm_cfo` | 16 | `test_signals_ofdm_modulation.py`: ida-vuelta exacta, CP vs ISI, CFO por CP, tendencias BER |
| MIMO / diversidad | `mimo_communications.py` | `mimo_capacity`, `precoder_zf/mmse`, `alamouti_encode`, `simulate_diversity_ber` | 16 | `test_signals_mimo_communications.py`: capacidad vs NumPy det/SVD, Alamouti exacto |
| Deterioros y constelaciones avanzadas | `trs_advanced.py` | `advanced_qam256_points`, `advanced_apply_impairments`, `advanced_evm_mer`, `advanced_monte_carlo_ber` | 8, 9 | `test_signals_trs_advanced.py` |
| DSP implementable (punto fijo) | `fixed_point_dsp.py`, `biquad_sos.py` (+ CodeGenerator) | `fixed_point_fir/biquad`, `estimate_dsp_cost`, `biquad_generate_code` | 17 | `test_signals_fixed_point_dsp.py`, `test_signals_biquad_sos.py` |

## Hallazgos de auditoria cerrados (SIGNALS_LAB_AUDIT_2026-12-11 §4)

1. Friis respeta `t0` (referencia distinta de 290 K) con consistencia Te = t0(F-1): `trs_noise_link.py`, regresion en `test_signals_audit_fixes.py`.
2. PSD de codigo de linea: parte continua separada de lineas delta (peso) via `compute_line_code_psd_result`; la funcion historica devuelve solo la continua.
3. `generate_ssb` valida USB/LSB y rechaza valores desconocidos.
4. Codigos de linea validan bits binarios y `samples_per_bit >= 2` sin correccion silenciosa.
5. `compute_link_budget` devuelve `assumptions` explicitas (incluye/excluye: espacio libre, Ta, NF a 290 K, sin feeder/polarizacion/lluvia/fading separados).
6. BER analitica (`trs_ber`/`trs_ber_curve`) separada de Monte Carlo (`advanced_monte_carlo_ber`, `simulate_detection_mc`) con nombres y contratos distintos.

## Fronteras y exclusiones documentadas (no son huecos del alcance SignalsLab)

- **RF / lineas / Touchstone (SG-23 cerrado):** ownership canonico en CircuitsLab ejercido por delegacion. `signals/rf_lines.py` es adaptador flotante sobre los motores Decimal canonicos: conversiones S/ABCD/Z/Y y cascada delegan en `rf.sparams` + `rf.networks`; Touchstone (v1/v2, conversion Y/Z/H/G a S) delega en `circuits.touchstone` (con cabecera historica en mayusculas en la exportacion). Los solvers de stubs y las calculadoras de linea de `rf_lineas` de Circuits (API Decimal/string de ejercicios) se cruzan con los solvers flotantes de SignalsLab (`solve_double_stub_matching` vs `calc_doble_stub` en `test_signals_sg23_delegation.py`). Lo que queda en signals es capa de presentacion/validacion de laboratorio, no un segundo motor de algebra RF.
- **Motor unico de comunicaciones (SG-23 cerrado):** el motor canonico Decimal es `domain/circuits/comms`. `trs_digital.py` delega en el: `q_func` -> `comms.metrics.q_function`, pulsos RC/RRC -> `comms.pulse`, BER exacta BPSK/QPSK/BFSK y SER 8-PSK -> `comms.metrics`, Shannon -> `comms.metrics.spectral_efficiency`, y la geometria de constelaciones BPSK/QPSK/8-PSK/16-QAM/64-QAM procede de los constructores de `comms.constellation` (adaptador de etiquetas Gray/orden historico de SignalsLab; BFSK no tiene constelacion IQ en comms y conserva su representacion ortogonal). La SER exacta de QAM cuadrado (2p-p^2 sobre la Q canonica) es la composicion del adaptador; la aproximacion de union `ser_mqam_approx` de comms la usa CircuitsLab. Evidencia: `test_signals_sg23_delegation.py` compara adaptador y motor directo numero a numero.
- **Video:** implementado codec DCT intra + prediccion DPCM temporal (`compress_video_dct`). Estandares con compensacion de movimiento y entropia contextual (H.264+) pertenecen a multimedia avanzada, fuera del nucleo de laboratorio.
- **Turbo:** constituyentes RSC sin terminacion de cola (segmento truncado, estados finales libres): convencion del bloque documentada en `channel_coding.py`.
- **Hardware:** modelo de coste, punto fijo y generacion de codigo C/MATLAB/Python para biquads; la sintesis FPGA/ASIC pertenece a DigitalDesignLab.
- **Matematica pura de señales** (TF/DFT teoricas, deteccion/estimacion simbolicas exactas): ownership de MathLab segun la frontera fijada en SIGNALS_LAB §3.1; SignalsLab consume su motor y aporta escenas/simulacion.

## Evidencia de ejecucion

- **Gate global de SignalsLab (SG-25):** `python tools/signals_cert_gate.py` (inventario `tools/signals_cert_inventario.py`, 28 items sin parciales) sale con 0 y esta conectado en CI (`.github/workflows/ci.yml`, paso tras pytest en el job test). El gate verifica inventario, API publica (servicio + exportaciones), delegacion SG-23 numerica, marcadores de incompleto y las 17 pestañas UI; con `--tests` ejecuta ademas la suite de señales.
- Suite de señales: `python -m pytest tests -k "test_signals or test_circuits_trs2" -q` en verde sobre esta rama (cifra en el informe de cierre de la tarea que introduce esta matriz).
- Oraculos independientes usados por familia: formulas cerradas escritas en los tests, fuerza bruta (Viterbi ML, BCJR por enumeracion), NumPy/SciPy si estan disponibles (`importorskip`: la suite pasa tambien sin ellos), Monte Carlo sembrado con intervalos, e identidades exactas (reconstrucciones STFT/wavelet/QMF/OFDM/Alamouti a precision de maquina).
- Validacion oficial (regla 11): ES-01..ES-40 de examenes UPC (2020-2025) en `test_signals_exam_acceptance.py` / `test_signals_calculators_dtmf_welch.py`; combinan casos que llaman al motor con comprobaciones analiticas directas. No todos los tests de aceptacion ejercitan la fachada o el motor; ver el triage por caso en `SIGNALS_TRACEABILITY_AUDIT.md`. Primera tanda (2026-12-14): 12 PDF / 11 examenes unicos procesados con casos nuevos ES-41..ES-62 en `tests/test_signals_exam_tanda1.py` y catalogo trazable en `SIGNALS_EXAMENES_TANDA1.md` (incluye 4 discrepancias oficiales asertadas como errata/criterio incompleto). Segunda tanda (2026-12-14): 11 controles/parciales 2018-2025 con ES-63..ES-86 en `tests/test_signals_exam_tanda2.py` y catalogo en `SIGNALS_EXAMENES_TANDA2.md` (incluye discrepancias del motor en ventana triangular, bin de Nyquist y factor de modulacion, registradas sin forzar). Tercera tanda (2026-12-14): 10 PDF / 8 examenes unicos 2014-2025 con ES-87..ES-109 en `tests/test_signals_exam_tanda3.py` y catalogo en `SIGNALS_EXAMENES_TANDA3.md` (21 casos contra solucion oficial + 2 derivados sin solucion en el PDF, contabilizados aparte; 3 erratas oficiales asertadas con el valor correcto). Corpus global (2026-12-14): TU Delft, MIT 6.003 (3 finales), Stanford EE261, ETH Zurich, GATE EC 2026 (IIT Guwahati, answer key oficial) y CNU-Corea (solo enunciado, derivado contabilizado aparte) con ES-110..ES-136 en `tests/test_signals_exam_global.py` y catalogo en `SIGNALS_EXAMENES_GLOBAL.md` (26 casos contra respuesta oficial + 1 derivado; 2 erratas oficiales nuevas en TU Delft). Segunda pasada global (2026-12-14): Berkeley EE120 SP21 via TBP y UT Austin EE313 (dominios oficiales) con ES-137..ES-146, mas Tsinghua 2019 derivado desde espejo de estudiantes (ES-147/ES-148, sin soluciones); Japon cubierto en clase derivada por OCR del libreto oficial UTokyo 2025 (PyMuPDF+RapidOCR) y NTNU TTT4120 via espejo dvikan.no: ES-149..ES-152 anadidos. Quinta pasada (2026-12-14): Purdue EE301 final 2019 (enunciado oficial, respuestas por oraculo Parseval/DTFT; soluciones manuscritas) ES-153..ES-156; CMU sin examenes enlazados y TU Berlin con Musterlosung escaneada (negativos). Sexta pasada (2026-12-14): OCR de la Musterlosung TU Berlin 2013 (ES-157 DFT, convencion de signo documentada) y KIT WS19-20 via espejo pasta.place (ES-158..ES-161). Octava pasada (2026-12-14): TU Ilmenau Uebungsaufgaben oficiales (OCR de soluciones manuscritas) ES-162/ES-163; NTU Taiwan solo OCR parcial ambiguo y Stanford EE102A 403 en esta pasada (confirmado via fetch: PDF tras login SUNet). Novena pasada (2026-12-14): Meiji Univ. examen Fourier 2024+soluciones via OCR ES-164/ES-165; Tohoku ECEI inventariado (escaneado). Undecima pasada (2026-12-14): Linkoping TSRT12 (dominio oficial) ES-166..ES-168; Columbia tras Cloudflare y TU Wien VOWI sin PDF (negativos). Duodecima pasada (2026-12-14): Columbia E3801 (F03/F04) descargado con el navegador del usuario y OCR de soluciones ES-169..ES-171; UIUC sigue 401 a la espera de login del usuario en la pestana del navegador. Las familias nuevas (Remez, polifase, TRS, OFDM/MIMO/FEC) se validan con oraculos analiticos/de referencia, no con examenes oficiales: asi consta, sin mezclar categorias.