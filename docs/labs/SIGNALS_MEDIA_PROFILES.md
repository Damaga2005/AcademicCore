# SignalsLab — perfiles multimedia admitidos y evidencia (SIG-GAP-06)

Documento generado por `tools/signals_media_profiles.py --write`; lo verifica `tests/test_signals_media_profiles_inventory.py`. No editar a mano.

Fuera de estos perfiles el motor **rechaza** la entrada con `SignalsError`. Ningún perfil implica compatibilidad completa con estándares de producción: ver «Límites».

## 1. Perfiles

### `image.jpeg-baseline-gray8` (imagen)

- **Formato:** JPEG baseline (ITU-T T.81) secuencial Huffman, 1 componente de 8 bits, fichero JFIF
- **Entradas del motor:** `media_compression.compress_image_grayscale`, `jpeg_baseline.encode_jpeg_gray`, `jpeg_baseline.decode_jpeg_gray`, `jpeg_baseline.code_block`
- **Parámetros admitidos:**
  - tamaño: 1..65535 × 1..65535 píxeles (relleno por réplica del borde a múltiplo de 8)
  - muestras: [0, 255]
  - calidad: entero 1..100, tabla de luminancia escalada con la regla IJG
  - tablas de Huffman: codificador: anexo K.3 (K.3/K.5); decodificador: cualquiera en DHT
  - intervalo de reinicio: decodificador: DRI/RSTn admitidos; codificador: sin reinicios
- **Tasa:** real: bytes del fichero JFIF (coded_bytes, bits_per_pixel); estimated_bytes es una cota de entropía
- **Métricas:** PSNR (pico 255) de la reconstrucción decodificada; SSIM (Wang 2004); bits por píxel
- **Conformidad:** libjpeg (vía Pillow) decodifica los ficheros del motor (±1 nivel); el motor decodifica ficheros de libjpeg, tablas estándar y optimizadas (±1 nivel); tablas de cuantización idénticas a libjpeg en las 100 calidades; tablas de Huffman idénticas a las DHT estándar que escribe libjpeg; Wallace 1992, figura 10 y §7.3: coeficientes, tabla, cuantización, reconstrucción y bits
- **Rechazado:** color o varias componentes; progresivo (SOF2); sin pérdidas, jerárquico, aritmético; 12 bits; tablas de cuantización de 16 bits; altura definida por DNL

### `video.dct-dpcm-gray` (vídeo)

- **Formato:** sin formato de flujo: frames en gris, intra + predicción del frame anterior, DCT 8×8 del residuo
- **Entradas del motor:** `media_compression.compress_video_dct`
- **Parámetros admitidos:**
  - frames: ≥ 1, todos del mismo tamaño, muestras [0, 255]
  - calidad: entero 1..100 (misma tabla que la imagen)
  - motion_search: 0 (predicción DPCM)
- **Tasa:** estimada: entropía de orden 0 de los coeficientes cuantizados (no hay flujo de bits)
- **Métricas:** PSNR global y por frame; SSIM por frame
- **Conformidad:** sin estándar de referencia: propiedades (ida y vuelta, monotonía con la calidad)
- **Rechazado:** tamaños distintos entre frames; color

### `video.dct-mc-gray` (vídeo)

- **Formato:** sin formato de flujo: como dct-dpcm con compensación de movimiento por bloques 8×8
- **Entradas del motor:** `media_compression.compress_video_dct`, `motion_compensation.estimate_motion`, `motion_compensation.compensate`
- **Parámetros admitidos:**
  - motion_search: entero 1..64: búsqueda completa |dy|, |dx| ≤ R, vectores enteros, SAD
  - bloque: 8×8 en el códec (1..n en estimate_motion)
  - bordes: réplica del borde del frame de referencia
- **Tasa:** estimada: entropía de coeficientes + entropía de las componentes de los vectores
- **Métricas:** PSNR global y por frame; SSIM por frame; bytes de vectores
- **Conformidad:** búsqueda exhaustiva independiente (numpy) con la misma regla de desempate; traslaciones sintéticas: vectores exactos
- **Rechazado:** medio píxel o subpíxel; frames B, varias referencias; flujos MPEG/H.26x/HEVC/AV1

### `audio.dct-topk` (audio)

- **Formato:** sin formato de flujo: DCT-II ortonormal por tramas, conserva los K mayores coeficientes
- **Entradas del motor:** `media_compression.compress_audio_dct`
- **Parámetros admitidos:**
  - frame_len: entero ≥ 2
  - keep_fraction: (0, 1]; K = max(1, round(keep·N))
  - muestras: reales finitas, cualquier fs (no interviene)
- **Tasa:** recuento de coeficientes (1/keep_fraction), no bits: los coeficientes no se cuantizan
- **Métricas:** SNR global; SNR segmental (tramas, [−10, 35] dB)
- **Conformidad:** DCT-II contra scipy.fft.dct(norm='ortho'); Parseval: el error es la energía descartada
- **Rechazado:** MP3/AAC/Opus u otros estándares perceptuales

### `speech.lpc` (voz)

- **Formato:** sin formato de flujo: LPC por autocorrelación (Levinson-Durbin) y residuo completo
- **Entradas del motor:** `media_compression.lpc_encode`, `media_compression.lpc_synthesis`
- **Parámetros admitidos:**
  - orden: entero ≥ 1 con N > orden
  - muestras: reales finitas, cualquier fs
- **Tasa:** no aplica: coeficientes y residuo sin cuantizar (síntesis exacta)
- **Métricas:** ganancia de predicción (varianza de la señal / varianza del residuo); error de la síntesis desde el residuo
- **Conformidad:** coeficientes contra scipy.linalg.solve_toeplitz (ecuaciones normales)
- **Rechazado:** cuantización de coeficientes (LSF/LAR) y códecs normalizados (G.728, AMR, ...)

### `audio.wav-pcm` (audio (contenedor))

- **Formato:** RIFF/WAVE PCM entero
- **Entradas del motor:** `audio_wav_io.encode_wav`, `audio_wav_io.load_wav_with_acquisition`
- **Parámetros admitidos:**
  - lectura: PCM de 8, 16, 24 y 32 bits, cualquier número de canales
  - escritura: PCM de 16 bits mono, fs entera 1..2^32−1, INFO con versión y registro
- **Tasa:** real: tamaño del fichero (16 bits por muestra)
- **Métricas:** error de ida y vuelta ≤ ½ LSB; ganancia y recorte informados
- **Conformidad:** módulo wave de Python y recorrido de bloques RIFF (pruebas de SIG-GAP-05)
- **Rechazado:** PCM en coma flotante (formato 3); compresión (ADPCM, μ-law); fs no entera

## 2. Matriz perfil × evidencia

Celdas: 30 (✔ 26 / n/a 4 / ✘ 0).

| Perfil | ida y vuelta | métricas objetivas | oráculo independiente | rechazos | conformidad externa / caso oficial |
|---|---|---|---|---|---|
| `image.jpeg-baseline-gray8` | ✔ `test_engine_round_trip_is_its_own_decoder`<br>`test_image_profile_round_trip_and_metrics` | ✔ `test_image_profile_quality_trades_rate_for_ssim`<br>`test_quality_improves_psnr_and_costs_bits` | ✔ `test_engine_files_decode_in_libjpeg`<br>`test_libjpeg_files_decode_in_the_engine`<br>`test_wallace_exact_coefficient_confirmed_with_scipy` | ✔ `test_colour_and_progressive_files_are_rejected`<br>`test_16bit_tables_truncation_and_garbage_are_rejected`<br>`test_invalid_inputs_are_rejected`<br>`test_image_profile_rejects_quality`<br>`test_image_profile_rejects_images`<br>`test_image_profile_rejects_oversize` | ✔ `test_wallace_fdct_matches_figure_10b`<br>`test_wallace_quantized_coefficients_and_the_source_erratum`<br>`test_wallace_reconstruction_and_stream_from_the_printed_coefficients`<br>`test_quantization_tables_equal_libjpeg_at_every_quality`<br>`test_annex_k_tables_equal_the_ones_libjpeg_writes` |
| `video.dct-dpcm-gray` | ✔ `test_video_profile_first_frame_is_the_intra_image_codec`<br>`test_motion_search_zero_is_the_historic_dpcm_codec` | ✔ `test_video_profile_quality_monotonic_and_metrics` | ✔ `test_video_profile_quality_monotonic_and_metrics`<br>`test_video_codec_dpcm_smooth_motion` | ✔ `test_video_profile_rejects` | n/a — no es un formato normalizado: no existe flujo de referencia ni ejercicio oficial con respuesta para este códec didáctico |
| `video.dct-mc-gray` | ✔ `test_global_translation_recovers_the_vector`<br>`test_static_sequence_mc_equals_dpcm` | ✔ `test_motion_compensation_beats_dpcm_on_moving_content` | ✔ `test_matches_an_independent_brute_force_search` | ✔ `test_estimate_motion_rejects_invalid_parameters`<br>`test_rejects_mismatched_or_ragged_frames`<br>`test_codec_rejects_invalid_motion_search` | n/a — sin flujo normalizado (MPEG/H.26x fuera del perfil); la evidencia es la búsqueda exhaustiva independiente |
| `audio.dct-topk` | ✔ `test_audio_dct_profile_against_scipy_and_parseval` | ✔ `test_audio_dct_profile_against_scipy_and_parseval`<br>`test_segmental_snr_matches_numpy`<br>`test_audio_dct_compression_snr_increases_with_keep` | ✔ `test_audio_dct_profile_against_scipy_and_parseval` | ✔ `test_audio_dct_profile_rejects` | n/a — no es un formato normalizado (no MP3/AAC/Opus) |
| `speech.lpc` | ✔ `test_lpc_profile_against_solve_toeplitz` | ✔ `test_lpc_profile_against_solve_toeplitz` | ✔ `test_lpc_profile_against_solve_toeplitz`<br>`test_lpc_recovers_ar_coefficients_and_stable` | ✔ `test_lpc_profile_rejects` | n/a — sin cuantización ni formato normalizado (G.728, AMR… fuera) |
| `audio.wav-pcm` | ✔ `test_wav_profile_keeps_channels_and_round_trips` | ✔ `test_wav_profile_keeps_channels_and_round_trips` | ✔ `test_wav_profile_reads_every_pcm_width` | ✔ `test_wav_profile_rejects_float_and_malformed`<br>`test_wav_profile_rejects_non_integer_rates` | ✔ `test_wav_profile_reads_every_pcm_width` |

## 3. Inventario de nombres públicos (descubierto por AST)

33 nombres en 5 módulos; todos con pruebas.

| Nombre | Pruebas |
|---|---|
| `jpeg_baseline.huffman_codes` | `test_signals_jpeg_baseline.py::test_annex_k_tables_equal_the_ones_libjpeg_writes`<br>`test_signals_jpeg_baseline.py::test_invalid_inputs_are_rejected` |
| `jpeg_baseline.round_half_away` | `test_signals_jpeg_baseline.py::test_round_half_away_regression` |
| `jpeg_baseline.magnitude_category` | `test_signals_jpeg_baseline.py::test_wallace_vlc_tables` |
| `jpeg_baseline.amplitude_bits` | `test_signals_jpeg_baseline.py::test_wallace_vlc_tables` |
| `jpeg_baseline.BlockCoding` | `test_signals_jpeg_baseline.py::test_wallace_fdct_matches_figure_10b` |
| `jpeg_baseline.quantize_block` | `test_signals_jpeg_baseline.py::test_wallace_quantized_coefficients_and_the_source_erratum` |
| `jpeg_baseline.reconstruct_block` | `test_signals_jpeg_baseline.py::test_wallace_reconstruction_and_stream_from_the_printed_coefficients` |
| `jpeg_baseline.entropy_code_block` | `test_signals_jpeg_baseline.py::test_wallace_reconstruction_and_stream_from_the_printed_coefficients`<br>`test_signals_jpeg_baseline.py::test_zero_run_longer_than_sixteen_uses_zrl` |
| `jpeg_baseline.code_block` | `test_signals_jpeg_baseline.py::test_wallace_fdct_matches_figure_10b`<br>`test_signals_jpeg_baseline.py::test_wallace_block_through_the_image_codec` |
| `jpeg_baseline.encode_jpeg_gray` | `test_signals_jpeg_baseline.py::test_engine_files_decode_in_libjpeg`<br>`test_signals_jpeg_baseline.py::test_byte_stuffing_is_exercised` |
| `jpeg_baseline.JpegDecodeResult` | `test_signals_jpeg_baseline.py::test_libjpeg_files_decode_in_the_engine` |
| `jpeg_baseline.decode_jpeg_gray` | `test_signals_jpeg_baseline.py::test_libjpeg_files_decode_in_the_engine`<br>`test_signals_jpeg_baseline.py::test_16bit_tables_truncation_and_garbage_are_rejected` |
| `motion_compensation.MotionField` | `test_signals_motion_compensation.py::test_matches_an_independent_brute_force_search` |
| `motion_compensation.estimate_motion` | `test_signals_motion_compensation.py::test_matches_an_independent_brute_force_search`<br>`test_signals_motion_compensation.py::test_estimate_motion_rejects_invalid_parameters` |
| `motion_compensation.compensate` | `test_signals_motion_compensation.py::test_global_translation_recovers_the_vector`<br>`test_signals_motion_compensation.py::test_rejects_mismatched_or_ragged_frames` |
| `media_quality_metrics.psnr_db_8bit` | `test_signals_media_quality_metrics.py::test_psnr_and_rates` |
| `media_quality_metrics.ssim` | `test_signals_media_quality_metrics.py::test_ssim_matches_scikit_image`<br>`test_signals_media_quality_metrics.py::test_ssim_rejects` |
| `media_quality_metrics.segmental_snr_db` | `test_signals_media_quality_metrics.py::test_segmental_snr_matches_numpy`<br>`test_signals_media_quality_metrics.py::test_segmental_snr_clamps_and_partial_frame_rule` |
| `media_quality_metrics.bits_per_pixel` | `test_signals_media_quality_metrics.py::test_psnr_and_rates` |
| `media_quality_metrics.bits_per_sample` | `test_signals_media_quality_metrics.py::test_psnr_and_rates` |
| `media_profiles.MediaProfile` | `test_signals_media_profiles.py::test_catalogue_is_well_formed` |
| `media_profiles.profile` | `test_signals_media_profiles.py::test_catalogue_is_well_formed`<br>`test_signals_media_profiles.py::test_entry_points_exist` |
| `media_compression.jpeg_quantization_table` | `test_signals_jpeg_baseline.py::test_quantization_tables_equal_libjpeg_at_every_quality`<br>`test_signals_media_profiles.py::test_image_profile_rejects_quality` |
| `media_compression.psnr_db` | `test_signals_media_profiles.py::test_image_profile_round_trip_and_metrics`<br>`test_signals_media_compression.py::test_image_codec_quality_monotonic` |
| `media_compression.ImageCompressionResult` | `test_signals_media_profiles.py::test_image_profile_round_trip_and_metrics` |
| `media_compression.compress_image_grayscale` | `test_signals_media_profiles.py::test_image_profile_round_trip_and_metrics`<br>`test_signals_jpeg_baseline.py::test_wallace_block_through_the_image_codec` |
| `media_compression.LpcResult` | `test_signals_media_profiles.py::test_lpc_profile_against_solve_toeplitz` |
| `media_compression.lpc_encode` | `test_signals_media_profiles.py::test_lpc_profile_against_solve_toeplitz`<br>`test_signals_media_profiles.py::test_lpc_profile_rejects` |
| `media_compression.lpc_synthesis` | `test_signals_media_profiles.py::test_lpc_profile_against_solve_toeplitz` |
| `media_compression.AudioCompressionResult` | `test_signals_media_profiles.py::test_audio_dct_profile_against_scipy_and_parseval` |
| `media_compression.compress_audio_dct` | `test_signals_media_profiles.py::test_audio_dct_profile_against_scipy_and_parseval`<br>`test_signals_media_profiles.py::test_audio_dct_profile_rejects` |
| `media_compression.VideoCompressionResult` | `test_signals_media_profiles.py::test_video_profile_quality_monotonic_and_metrics` |
| `media_compression.compress_video_dct` | `test_signals_media_profiles.py::test_video_profile_quality_monotonic_and_metrics`<br>`test_signals_motion_compensation.py::test_motion_compensation_beats_dpcm_on_moving_content` |

## 4. Regla 11 — Wallace 1992, figura 10 y §7.3

Fuente: G. K. Wallace, «The JPEG Still Picture Compression Standard», IEEE Trans. Consumer Electronics 38(1), 1992, figura 10 y §7.3 (copia: https://www.ijg.org/files/Wallace.JPEG.pdf, pp. 12-13). La prueba transcribe el bloque (a), la tabla (c), el DC previo (12) y las respuestas oficiales. El motor calcula su respuesta al generar este documento.

En alcance: 8. Coinciden: 8, de ellos 2 con tolerancia documentada y 2 con una errata de la fuente. No coinciden: 0. No soportados: 0. Excluidos: 0.

| Fuente | Qué se pide | Respuesta oficial | Respuesta del motor | Estado |
|---|---|---|---|---|
| Wallace 1992 Fig. 10(b) | FDCT de (a) − 128 | tabla (b), 1 decimal | DC = 235.6250; máx \|Δ\| = 0.0493 | ✔ coincide (±0,05: impresión a 1 decimal) |
| Wallace 1992 Fig. 10(c) | tabla de luminancia (calidad 50) | tabla (c) | idéntica | ✔ coincide |
| Wallace 1992 Fig. 10(d) | coeficientes cuantizados | tabla (d); en (4, 1): 0 | difiere solo en [(4, 1)]: -1 (−7,08/14 = −0,506) | ✔ coincide salvo errata de la fuente en (4,1) |
| Wallace 1992 Fig. 10(e) | coeficientes desnormalizados | tabla (e); en (4, 1): 0 | difiere solo en [(4, 1)]: -14 | ✔ coincide salvo la misma errata (consecuencia de (d)) |
| Wallace 1992 Fig. 10(f) | reconstrucción desde la (d) publicada | tabla (f) | máx \|Δ\| = 1 | ✔ coincide (±1, IDCT no única) |
| Wallace 1992 §7.3 | símbolos desde la (d) publicada | (2)(3) (1,2)(-2) (0,1)(-1) (0,1)(-1) (0,1)(-1) (2,1)(-1) (0,0) | (2)(3) (1,2)(-2) (0,1)(-1) (0,1)(-1) (0,1)(-1) (2,1)(-1) (0,0) | ✔ coincide |
| Wallace 1992 §7.3 | VLC DC/AC y VLI (anexo K) | 011 \| 1010, 00, 11011, 11100 \| 11, 01, 0 | 011 \| 1010, 00, 11011, 11100 \| 11, 01, 0 | ✔ coincide |
| Wallace 1992 §7.3 | flujo de bits del bloque | 0111111011010000000001110001010 | 0111111011010000000001110001010 | ✔ coincide (31 bits) |

**Errata (motor correcto).** La figura 10(d) imprime 0 en (4,1). Sin embargo, la propia figura da el coeficiente −7,1 en (b) y Q = 14 en (c), y −7,08/14 = −0,506 se redondea a −1 por la ecuación (3) del artículo. SciPy confirma el valor exacto, −7,0816. (f) y el flujo de bits se derivan de la (d) impresa, así que se comprueban a partir de ella.

## 5. Límites (lo que no está demostrado)

- No se dispone de los flujos de conformidad de ITU-T T.83 / ISO/IEC 10918-2. La conformidad JPEG se contrasta con libjpeg (vía Pillow), que es una implementación independiente pero no la norma de ensayo.
- Imagen: solo baseline secuencial en gris de 8 bits. El color, el modo progresivo, el modo sin pérdidas, el jerárquico, la codificación aritmética, los 12 bits y DNL se rechazan con SignalsError y no se implementan.
- La IDCT es de coma flotante. Las muestras reconstruidas coinciden con libjpeg a ±1 nivel, no bit a bit, porque T.81 A.3.3 no fija una IDCT única.
- Vídeo: no hay formato de flujo de bits. `estimated_bytes` es una cota de entropía de orden 0 de los coeficientes y de las componentes de los vectores. No hay medio píxel, frames B, varias referencias ni flujos MPEG/H.26x/HEVC/AV1.
- Audio DCT y LPC: no cuantizan, así que la «tasa» es un recuento de coeficientes. No hay estándar de audio perceptual ni códec de voz normalizado.
- La errata de la figura 10(d) de Wallace (posición (4,1)) se deduce de la propia figura y se confirma con SciPy. No hay confirmación del autor.
- Las métricas (SSIM, SNR segmental) se contrastan con scikit-image y NumPy en los casos probados. No hay métricas perceptuales (PESQ, VMAF).
- Todos los resultados son locales. El CI remoto está bloqueado (facturación), igual que en los gaps anteriores.
