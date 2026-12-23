# Auditoría integral de trazabilidad — SignalsLab

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Foto del 2026-12-16 con añadidos; no se reescribe. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4218 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

Registro consolidado de pendientes funcionales: [SIGNALS_PENDING_GAPS.md](SIGNALS_PENDING_GAPS.md).
**Base:** `main` en `fec4f921821d69689ed9a13e2e6f5e0c64f2279b` (2026-12-16).  
**Tipo:** auditoría documental/estática; no se ejecutaron tests, generadores ni CI. La columna «Visualización» se actualizó el 2026-12-18 con la auditoría de renderers ([SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md), con tests ejecutados en local y sin CI). Códigos: C contrato SVG, F fidelidad de datos con oráculo, WI inversión de etiquetas del widget, Q Qt, B Chromium, W widget en 8 variantes, V inspección visual. Todas las gráficas de la UI tienen «Exportar SVG…», «Exportar PNG…», «Exportar CSV…» y «Tabla de valores…». Actualización del 2026-12-19: lector de pantalla Orca real, lupa y cursores en los widgets heredados, animaciones de f_m y del círculo unidad (pestañas 1–2) y regiones P_FA/P_D (pestaña 13). Ver §5 de la auditoría de renderers.  
**Autoridad:** `SIGNALS_LAB.md`, `SIGNALS_COVERAGE_MATRIX.md`, `SIGNALS_LAB_AUDIT_2026-12-11.md`, gate SG-25 y gates de separación/delegación.

## Qué ha cambiado desde esta foto (revisado el 2026-12-23)

- El corpus llega a ES-178; la auditoría vigente de la regla 11 cuenta 178 pruebas de examen, 157 que cumplen en lo que asertan (con 12 subpreguntas declaradas sin comprobar) y 21 excluidas. Sustituye al triage de §9.2 (115/56).
- La cifra de 520 tests es histórica: hoy 4218, 0 fallos, 9 omitidos o con fallo esperado (local, sin CI).
- El gate SG-25 tiene hoy 37 ítems (31 implementados y 6 de frontera), no 28.
- De §7: la geometría de las gráficas se comprueba hoy vértice a vértice en los 23 widgets (`SIGNALS_UI_TABS.md` §2) y las entradas límite por familia están en `SIGNALS_EDGE_MATRIX.md`. Los límites que siguen abiertos, en `SIGNALS_ESTADO.md`.

## 1. Resultado ejecutivo

SignalsLab declara cierre el 2026-12-14 para SST (UPC 230913) y TRS (UPC 230918), con validación de regla 11 hasta ES-01..ES-171. La matriz existente enlaza módulos, servicios, pestañas UI y tests/oráculos por familia. También separa explícitamente el motor canónico de RF/comunicaciones (CircuitsLab) y la matemática pura (MathLab), evitando duplicar motores.

La matriz no cubre por sí sola todas las dimensiones de producto. El vínculo de renderer/datos/ejes/exportación por operación no se desglosa por fila; la cifra de 520 tests y 2 skips es una medición histórica del encabezado, no una nueva ejecución de esta auditoría. La evidencia de exámenes debe separar respuestas oficiales, casos derivados sin solución y discrepancias oficiales.

## 2. Matriz de seis dimensiones

| Familia | Especificación / motor | Servicio | UI / flujo | Visualización | Verificación / oráculo | Estado / evidencia |
|---|---|---|---|---|---|---|
| Biblioteca de señales | library.py, model.py, audio_lab.py, fourier_synth.py | generate_* (dominio), audio_sine, fourier_preset_harmonics | 1, 11, 12 | §19 → Muestreo/Stem (1), audio (11), Gibbs/armónicos (12): auditados (W+V); Gibbs con oráculo — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_domain_core.py, test_signals_audio_lab.py, test_signals_fourier_synth.py (ES) | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Sistemas LTI, convolucion, TF Z/S | lti.py, conv_view.py, transfer_function.py | linear_convolve, analyze_transfer_function_z/s, residuez | 2, 3 | §19 → PoleZero, Bode, Regímenes, Stem: auditados (C+F+Q+B+W+V); convolución animada en la pestaña 3 (`conv_view.convolution_frames` vs `numpy.convolve`) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_inverse_read_and_lti.py, test_signals_transfer_function_and_ui.py, ES-01..40 | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Espectro y lectura inversa | spectrum.py, spectral_model.py, spectral_read.py, windows.py | compute_spectrum, solve_inverse_spectrum | 1, 4 | §19 → Muestreo, Resp. frecuencia, Espectro enventanado: auditados (C+F+Q+B+W+V) — [renderers](SIGNALS_RENDERER_AUDIT.md) | ES + test_signals_exhaustive_audit.py | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Muestreo, reconstruccion, cuantizacion | sampling.py, quantize.py, calculators.py, fixed_point_dsp.py | check_sampling, reconstruct, quantize, quantize_fixed_point, fixed_point_fir | 6, 17 | §19 → Muestreo, Cuantización: auditados (cuantizador contra el motor); pestaña 17: solo Stem — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_fixed_point_dsp.py (modos de redondeo/overflow exactos), ES | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Modificacion y multiplexacion | modulation.py (AM/FDM/TDM), trs_analog.py (AM/DSB/SSB/FM + demod FM), trs_digital.py (I/Q, BER, codigos de linea) | modulate_am, tdm_multiplex, trs_demodulate_fm, trs_ber | 7, 8, 9 | §19 → FDM, Constelación, BER, Ojo: auditados (C+F+Q+B+W+V) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_trs.py, test_signals_audit_fixes.py (SSB/linea/PSD-DC) | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Filtros FIR (ventanas, muestreo frec., Parks-McClellan) | fir_design.py, fir_parks_mcclellan.py | design_fir, design_fir_parks_mcclellan, find_minimal_parks_mcclellan | 4 | §19 → Resp. frecuencia, Espectro enventanado: auditados; retardo de grupo FIR vs IIR en la pestaña 4: renderer XY (τ_g exacto del motor; FIR de fase lineal y paso todo en forma cerrada) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_fir_parks_mcclellan.py: ripples de plantilla, equioscilacion, SciPy remez | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Filtros IIR (catálogo completo) | iir_design.py, iir_prototypes.py (prototipos Bessel/Cheby-I/Cheby-II/eliptico + Jacobianas elipticas propias) | design_iir_family, design_iir_digital, analog_iir_prototype | 4 | §19 → Resp. frecuencia: auditado; retardo de grupo en la pestaña 4: renderer XY (τ_g exacto desde los polinomios b, a) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_iir_prototypes.py: respuesta vs SciPy a 1e-6, bordes analiticos | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| STFT / Welch / espectrograma | stft.py (+ ISTFT WOLA/COLA), welch.py | compute_stft, stft_roundtrip, estimate_psd_welch | 5 | §19 → Espectrograma: auditado (C+F+WI+Q+B+W+V), 3 mapas de color; PSD de Welch: renderer XY en la pestaña 5 (pico del seno) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_audit_fixes.py (reconstruccion exacta rectangular/Hann) | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Multirrate / polifase | multirate.py, polyphase_multirate.py | downsample, downsample_polyphase, characterize_multirate | 4 (filtros) | §19 → SIN RENDERER dedicado — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_polyphase_multirate.py: identidad noble directo vs polifasico a 1e-12 | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Procesos discretos (TRS-1) | stochastic_processes.py | stochastic_scene_ar1, estimate_autocorrelation, generate_ar1/ma/arma | 13 | §19 → Stem (autocorrelación sin ejes de lag/unidades) + histograma vs pdf teórica (renderer XY, semilla en el estado) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_stochastic_processes.py: teoria AR/MA/ARMA, Parseval, NumPy autovalores | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Deteccion (TRS-2) | signal_detection.py | binary_performance, mary_detector, simulate_detection_mc, energy_detector | 13 | §19 → ROC con punto de operación: renderer XY (forma cerrada Q(Q⁻¹(Pfa)−d)); regiones P_FA/P_D bajo las pdf condicionadas (`binary_statistic_densities`, integración y Monte Carlo; sin caso oficial) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_signal_detection.py: analitica vs Monte Carlo, chi2 vs tablas/SciPy | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Estimacion (TRS-3) | parameter_estimation.py | estimate_frequency_ml, estimate_delay_ml, estimate_ar_model, estimate_channel_* | 13 | §19 → Varianza Monte Carlo vs CRB: renderer XY (semilla 7, 400 ensayos) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_parameter_estimation.py: CRB, Levinson exacto, Burg=YW | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Wiener (TRS-4) | wiener_filtering.py | design_wiener, design_wiener_predictor, wiener_noise_cancellation, wiener_denoise_spectral | 14 | §19 → Stem + superficie de error J(w) con trayectoria LMS: renderer XY (contornos con J(w)=c; mínimo = Wiener empírico; solo 2 coeficientes) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_wiener_filtering.py: empirico vs teoria R w=p | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Adaptativo (TRS-5) | adaptive_filtering.py | adaptive_lms, adaptive_rls, adaptive_noise_cancellation | 14 | §19 → Stem + curvas de aprendizaje NLMS/RLS: renderer XY (suelo NLMS vs desajuste teórico) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_adaptive_filtering.py: planta conocida, RLS=LS, seguimiento | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Transformadas/bancos/compresion | discrete_transforms.py, media_compression.py | wavelet_dwt, klt_transform, compress_image_grayscale, compress_video_dct, lpc_encode | 15 | §19 → Solo Stem (genérico) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_discrete_transforms.py (DCT=SciPy), test_signals_media_compression.py (PSNR/LPC exacto) | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Senales de sensores | sensor_array_processing.py | mvdr_beamformer, estimate_doa, localize_tdoa, kalman_track | 17 | §19 → Solo Stem (genérico) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_sensor_array_processing.py: geometria exacta | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Sincronizacion | carrier_symbol_synchronization.py | estimate_cfo_kay, simulate_pll, estimate_timing_offset, gardner_recovery | 17 | §19 → Solo Stem (genérico) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_carrier_symbol_synchronization.py: CFO/PLL/timing sembrados | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Codificacion de canal (FEC) | channel_coding.py (convolucional+Viterbi, Hamming, LDPC PEG+BP, polar SC, turbo BCJR) | convolutional_encode, viterbi_decode, ldpc_encode/decode, polar_encode/decode, turbo_encode/decode | 16 | §19 → Solo Stem; curvas BER por código: SIN RENDERER (la pestaña 16 muestra BER OFDM, no por código) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_channel_coding.py: Viterbi vs fuerza bruta ML, Hamming exhaustivo, BP, BER polar/turbo | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| OFDM | ofdm_modulation.py | ofdm_modulate/demodulate, simulate_ofdm_ber, estimate_ofdm_cfo | 16 | §19 → Stem + I/Q complejo y BER vs SNR: renderer XY (remodelado exacto de la salida del motor; semilla en el estado) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_ofdm_modulation.py: ida-vuelta exacta, CP vs ISI, CFO por CP, tendencias BER | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| MIMO / diversidad | mimo_communications.py | mimo_capacity, precoder_zf/mmse, alamouti_encode, simulate_diversity_ber | 16 | §19 → Solo Stem (genérico) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_mimo_communications.py: capacidad vs NumPy det/SVD, Alamouti exacto | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| Deterioros y constelaciones avanzadas | trs_advanced.py | advanced_qam256_points, advanced_apply_impairments, advanced_evm_mer, advanced_monte_carlo_ber | 8, 9 | §19 → Constelación, Ojo: auditados (C+F+Q+B+W+V) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_trs_advanced.py | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |
| DSP implementable (punto fijo) | fixed_point_dsp.py, biquad_sos.py (+ CodeGenerator) | fixed_point_fir/biquad, estimate_dsp_cost, biquad_generate_code | 17 | §19 → Solo Stem (genérico) — [renderers](SIGNALS_RENDERER_AUDIT.md) | test_signals_fixed_point_dsp.py, test_signals_biquad_sos.py | Matriz base enlaza módulo/servicio/UI/tests; ejecución y oráculo históricos, no repetidos aquí |

## 3. Cobertura de SST y TRS

### 3.1 Núcleo SST (230913)
- Biblioteca y generación de señales.
- Sistemas LTI, convolución y funciones de transferencia Z/S.
- Espectro y lectura inversa.
- Muestreo, reconstrucción y cuantización, incluido punto fijo.
- Modulación, multiplexación y códigos de línea.
- Filtros FIR (incluido Parks–McClellan) e IIR (Bessel, Chebyshev I/II y elíptico).
- STFT/ISTFT, Welch y espectrogramas.
- Multirrate y realización polifásica.

### 3.2 Tratamiento del Senyal (230918)
- Procesos discretos (AR/MA/ARMA).
- Detección binaria y M-aria, energía y Monte Carlo.
- Estimación de frecuencia, retardo, modelos AR y canales.
- Filtros Wiener y predicción/cancelación.
- Filtrado adaptativo LMS/RLS.

La matriz enlaza módulos, servicios, UI y tests; cada familia conserva su oráculo específico (teoría AR/MA, CRB, Levinson, Burg/Yule-Walker, identidad polifásica, SciPy cuando disponible, Monte Carlo sembrado, etc.).

## 4. Reconciliación del corpus oficial

La introducción de `SIGNALS_COVERAGE_MATRIX.md` debe conservar ES-01..ES-40 como el bloque inicial UPC; el corpus ampliado ES-01..ES-171 está descrito por separado en los catálogos y ficheros de pruebas.

Lectura correcta:
- ES-01..ES-40: primera serie de ejercicios UPC.
- ES-41..ES-109: tandas de exámenes UPC adicionales.
- ES-110..ES-171: corpus internacional/global y pasadas adicionales.
- Algunos casos se derivan de enunciados sin solución oficial y se contabilizan aparte; no deben mezclarse con los casos comparados contra respuesta oficial.
- Algunas discrepancias se conservan como erratas/criterios incompletos de la fuente, sin forzar al motor a coincidir con una solución incorrecta.

ES-171 es el identificador final del corpus, no la afirmación de que los 171 casos tengan todos la misma calidad de fuente o una solución oficial completa.

## 5. Fronteras de arquitectura y propiedad

| Frontera | Propietario canónico | Papel de SignalsLab | Evidencia |
|---|---|---|---|
| Matemática pura de señales | MathLab | Consume el motor; no duplica TF/DFT simbólica, detección/estimación matemática pura o Wiener como álgebra | `SIGNALS_LAB.md` §3.1 y frontera con MathLab |
| RF, redes y Touchstone | CircuitsLab | Adaptador de presentación/validación; delega S/ABCD/Z/Y, redes y Touchstone | `test_signals_sg23_delegation.py` |
| Comunicaciones | `domain/circuits/comms` | Adaptadores de etiquetas/convenciones para BER, pulsos, Q, constelaciones y eficiencia espectral | `test_signals_sg23_delegation.py` |
| Procesamiento de señales | SignalsLab | Propietario de DSP, visualización y simulaciones software del laboratorio | `domain/signals/` |

Estas fronteras son una fortaleza: no se debe mover de vuelta el motor canónico a SignalsLab para «hacerlo autónomo».

## 6. Hallazgos y límites

1. **Rango de corpus:** la matriz introductoria se refiere solo a ES-01..ES-40 UPC; ES-41..ES-109 y ES-110..ES-171 se describen en las tandas y corpus globales.
2. **Visualización no trazada por función:** el spec §19 enumera líneas, stem, módulo/fase, espectro, plano z, espectrograma, constelaciones, ojo, superficies de error y cursores. La matriz no asigna cada una a todos los requisitos/familias con pruebas geométricas concretas.
3. **Medición de tests histórica:** el encabezado registra 520 tests, 0 fallos y 2 skips (~43 s). Esta auditoría no la reproduce.
4. **Oráculos opcionales:** NumPy/SciPy se usan cuando están disponibles; los tests deben conservar una ruta de referencia independiente sin convertir una dependencia opcional en requisito de ejecución.
5. **Corpus oficial heterogéneo:** separar fuente oficial con solución, enunciado oficial sin solución, solución OCR, espejos de terceros y casos derivados. El número ES no es una escala de calidad.
6. **Límites de modelos:** preservar convenciones documentadas (p. ej. códigos turbo truncados, modelos de canal/ruido con hipótesis declaradas, supuestos de Friis/link budget).
7. **Audio y dispositivos:** las capacidades de reproducción/instrumentación software no equivalen a instrumentación física ni validación experimental real.

## 7. Prioridades de la siguiente pasada

1. Crear una relación por requisito entre salida de dominio, modelo de vista, renderer, ejes/unidades, exportación y prueba.
2. Auditar cada familia de DSP con entradas límite: señal vacía, Nyquist, aliasing, longitud par/impar, estabilidad, overflow y cuantización.
3. Revisar la independencia de cada oráculo: SciPy vs fórmula, Monte Carlo vs teoría, fuerza bruta vs algoritmo optimizado.
4. Mantener separadas las categorías de casos ES oficiales, derivados y discrepancias.
5. Reconciliar la matriz de cobertura con el gate SG-25 y sus 28 ítems; la matriz temática y el gate de certificación tienen granularidades distintas.

## 8. Alcance de esta entrega

- Se crea este informe y se corrige el rango introductorio del corpus en la matriz existente.
- No se cambian estados de cierre, código, oráculos ni tests.
- No se ejecutaron tests ni CI.
- POR AUDITAR identifica un vínculo no documentado por fila, no una afirmación de ausencia funcional.


## 9. Segunda pasada: pruebas, oráculos y visualización

### 9.1 Recuento real de casos ES
La inspección de `main` localiza **171 funciones de prueba con identificadores ES-01…ES-171** distribuidas en siete ficheros. Además, `test_signals_calculators_dtmf_welch.py` contiene ocho pruebas auxiliares de DTMF, Welch y calculadoras que no son IDs ES.
- ES-01..24: 24 tests.
- ES-25..40: 16 tests.
- ES-41..62: 22 tests.
- ES-63..86: 24 tests.
- ES-87..109: 23 tests.
- ES-110..136: 27 tests.
- ES-137..171: 35 tests.

### 9.2 Triage estático de llamada al motor
Se hizo un barrido estático de los cuerpos de las 171 funciones ES buscando llamadas directas a un conjunto explícito de APIs/modelos de `domain/signals` (DFT, TF Z/S, convolución, lectura espectral, estimación de retardo, filtros, etc.). El resultado fue:
- **115/171** contienen al menos una llamada directa reconocida a una API/operación/modelo del dominio.
- **56/171** no contienen ninguna de esas llamadas reconocidas; varios resuelven el apartado con aritmética, sumas/productos o fórmulas escritas dentro del test.
- Es un triage sintáctico, no una prueba formal de cobertura: una función no reconocida puede llamar a un helper, y una llamada a una API no garantiza que se compare la magnitud correcta con la fuente. La clasificación debe revisarse por caso antes de etiquetar cada test como regla 11 ejecutable.

Ejemplos claros de pruebas que no ejercitan directamente un motor de Signals: ES-33 (separación FDM por desigualdades), ES-34 (producto escalar de pulsos calculado con `sum`), ES-37 (separación espectral por fórmula), ES-39 (intervalos TDM por aritmética), ES-63 (coeficientes TDM calculados a mano), ES-66 (N mínimo/muestreo aritmético), ES-137 (periodicidad por listas seno/coseno), ES-138 (sistemas implementados como funciones locales y ventana finita) y ES-153 (energías calculadas directamente). Algunos de estos casos son oráculos matemáticos válidos; no deben contarse como integración del motor.

### 9.3 Contradicción de cabecera en un test
`tests/test_signals_exam_acceptance.py` afirma en su docstring que «todos los tests invocan el motor generalizado». La inspección encuentra casos que no hacen una llamada directa reconocible al motor (por ejemplo ES-20/21/23/24). Se corrige el docstring para describir la suite como casos de aceptación mixtos: llamadas al motor cuando procede y comprobaciones analíticas explícitas cuando el caso se resuelve directamente. No se altera la matemática de los tests.

### 9.4 Oráculos y calidad de fuente
- La matriz por familia sí identifica oráculos más sólidos: fuerza bruta para Viterbi/ML, SciPy/NumPy como contraste opcional, Monte Carlo sembrado, identidades exactas y fórmulas cerradas.
- El corpus de exámenes es heterogéneo: soluciones oficiales, answer keys, OCR, espejos, enunciados sin solución y casos derivados. El propio catálogo distingue derivados y fuentes inaccesibles; esa separación debe mantenerse en cualquier métrica de cobertura.
- Un caso que aserta una fórmula independiente puede ser un buen test matemático, pero no valida el flujo `SignalsService → UI → renderer`.

### 9.5 Renderers
`test_all_svg_renderers_output_valid_markup` comprueba que varias funciones devuelven cadenas con etiquetas `<svg>` y `</svg>`; no parsea XML/SVG ni comprueba geometría, escala, etiquetas, clipping o fidelidad de datos. `test_audit_phase3_advanced_svg_visualizations` añade algunas comprobaciones semánticas (Smith, Bode, reconstrucción y espectrograma), pero tampoco sustituye pruebas de imagen/datos para todos los renderers.
La relación de cada familia con pestañas está en la matriz; la corrección visual exacta por requisito sigue siendo una capa pendiente.

## 5. Refuerzo de regresión para renderers SVG (2026-12-16)

La prueba exhaustiva de renderers deja de considerar suficiente la presencia textual de las etiquetas `<svg` y `</svg>`. Ahora parsea cada documento generado mediante `xml.etree.ElementTree` y exige que la raíz XML sea un elemento SVG. Se aplica a los diez resultados de renderizado ejercitados por la prueba (incluidas las variantes Z/S del diagrama polo-cero).

Esto detecta XML mal formado que el smoke test anterior aceptaba. No certifica geometría, escala, etiquetas visibles, clipping ni fidelidad visual; esos controles siguen pendientes. **No se ha ejecutado la prueba ni CI.**


## 6. Corrección de los exportadores SVG y validación geométrica (2026-12-16)

La prueba XML más estricta descubrió un defecto real transversal: numerosos exportadores añadían una letra \`f\` espuria al final de atributos numéricos SVG (dimensiones, coordenadas, grosor de trazos y listas de puntos). Se han corregido los 17 módulos de renderizado afectados:
- stem, polo-cero, Bode y respuesta en frecuencia;
- espectro de muestreo, cuantización, constelación I/Q y diagrama de ojo;
- presupuesto de enlace, radar, espectro con ventana, convolución por regímenes;
- parámetros S, carta de Smith, espectrograma, espectro FDM y waterfall BER.

También se ha sustituido una entidad HTML \`&ge;\` por una referencia de carácter XML válida. La regresión ahora parsea los 18 documentos de renderizado ejercitados y comprueba raíz SVG, viewBox, dimensiones positivas y finitud de coordenadas numéricas. Esto no sustituye una inspección visual de clipping, legibilidad, escala ni correspondencia con los datos.

## Regla 11 estricta (2026-12-19)

- **Auditoría estricta de la regla 11 (2026-12-19)**: revisión a mano prueba a prueba en [`SIGNALS_REGLA11_AUDITORIA.md`](SIGNALS_REGLA11_AUDITORIA.md) (herramienta `tools/signals_regla11_audit.py`). De 165 pruebas de examen (todas revisadas a mano): 149 cumplen (el motor resuelve y la prueba solo compara), 0 no soportadas (el motor no produce lo pedido desde el enunciado), 16 excluidas con motivo (sin solución oficial utilizable o solución simbólica sustituida por una instancia), 0 subpreguntas no soportadas retiradas de pruebas que por lo demás cumplen, 0 en estados heredados (parcial/derivado/sin motor) y 0 con discrepancia frente a la oficial. Corrige a la baja los recuentos «resuelto por el motor» de las tandas y del corpus global; desglose por fichero al final de cada catálogo `SIGNALS_EXAMENES_*.md`. Acceptance:
  `test_signals_exam_acceptance.py` (24 pruebas): **cumple** 21 (ES-01, ES-02, ES-03, ES-04, ES-05, ES-06, ES-07, ES-08, ES-09, ES-10, ES-12, ES-13, ES-15, ES-16, ES-17, ES-19, ES-20, ES-21, ES-22, ES-23, ES-24); **excluido** 3 (ES-11, ES-14, ES-18).
