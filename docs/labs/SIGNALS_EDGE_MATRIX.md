# SignalsLab: matriz familia × dimensión de borde

> **Estado a 2026-12-22:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Además, las funciones públicas rechazan NaN, infinitos no admitidos y entradas vacías en la primera línea.

Generado por `python tools/signals_edge_matrix.py --write` (SIG-GAP-04 punto 3). `tests/test_signals_edge_matrix.py` falla si una celda queda sin clasificar, si una prueba citada no existe o si este fichero no coincide con el generado.

Celdas: 198 (22 familias × 9 dimensiones). Con prueba: 82; no aplica (con motivo): 116; sin clasificar: 0.

Defectos encontrados al escribir estas pruebas (corregidos el 2026-12-20): las ventanas de Hann y Blackman de L = 2 son idénticamente nulas y se aceptaban (ENBW = 1 falso; ahora fallan con «degenerate window»); `simulate_monte_carlo_ber` sustituía `num_symbols <= 0` por 500 sin avisar (ahora falla); `AudioDitherQuantizer.quantize` recortaba `bits` a [1, 16] en silencio (ahora falla). Muestreo en f_m = 2·f exacto: `evaluate_sampling_nyquist` mantiene el convenio del curso (f_m ≥ 2·f_max, sin aliasing) y desde el 2026-12-20 lo marca como muestreo crítico (`critical_tones`, `critical_warning`: un seno en F = ½ se anula).

Motivos genéricos comprobados en el código (2026-12-20): para las celdas «ventana», «ber_baja» y «cuantizacion» con motivo genérico, el verificador revisa por AST que los módulos de la familia no importan ni usan ventanas, funciones de BER/erfc ni cuantificadores. Esa revisión destapó cuatro celdas mal clasificadas (modulación sí calcula BER; multirrate, procesos y adaptativo sí usan ventanas), que ahora tienen prueba. Es una comprobación sintáctica: un cálculo equivalente con otros nombres no se vería; los demás motivos siguen siendo juicio razonado.

| Familia | señal corta / vacía | Nyquist (F = ½, f_m = 2B) | aliasing | ventana degenerada | polos en la frontera |p| = 1 | cuantización extrema | canal/sistema mal condicionado | BER / probabilidad baja | semillas |
|---|---|---|---|---|---|---|---|---|---|
| Biblioteca de señales | ✔ | ✔ | ✔ | n/a | n/a | n/a | n/a | n/a | ✔ |
| LTI, convolución, TF | ✔ | ✔ | n/a | n/a | ✔ | n/a | ✔ | n/a | ✔ |
| Espectro, ventanas y DTMF | ✔ | ✔ | ✔ | ✔ | n/a | n/a | n/a | n/a | ✔ |
| Muestreo y cuantización | ✔ | ✔ | ✔ | n/a | n/a | ✔ | n/a | n/a | ✔ |
| Modulación y multiplexación | ✔ | ✔ | ✔ | n/a | n/a | n/a | n/a | ✔ | ✔ |
| Filtros FIR | ✔ | ✔ | n/a | ✔ | n/a | n/a | n/a | n/a | n/a |
| Filtros IIR | n/a | ✔ | n/a | n/a | ✔ | n/a | ✔ | n/a | n/a |
| STFT / Welch | ✔ | ✔ | n/a | ✔ | n/a | n/a | n/a | n/a | n/a |
| Multirrate | ✔ | ✔ | ✔ | ✔ | n/a | n/a | n/a | n/a | n/a |
| Procesos (TRS-1) | ✔ | ✔ | n/a | ✔ | ✔ | n/a | ✔ | n/a | ✔ |
| Detección (TRS-2) | ✔ | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ |
| Estimación (TRS-3) | ✔ | ✔ | n/a | n/a | ✔ | n/a | ✔ | n/a | ✔ |
| Wiener (TRS-4) | ✔ | n/a | n/a | n/a | n/a | n/a | ✔ | n/a | n/a |
| Adaptativo (TRS-5) | ✔ | n/a | n/a | ✔ | ✔ | n/a | ✔ | n/a | n/a |
| Transformadas y compresión | ✔ | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| Sensores | ✔ | n/a | ✔ | n/a | n/a | n/a | ✔ | n/a | n/a |
| Sincronización | ✔ | ✔ | ✔ | n/a | n/a | n/a | n/a | n/a | n/a |
| Codificación de canal | ✔ | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ |
| OFDM | ✔ | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ |
| MIMO / diversidad | ✔ | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ | ✔ |
| Deterioros y BER Monte Carlo | ✔ | n/a | n/a | n/a | n/a | n/a | n/a | ✔ | ✔ |
| DSP en punto fijo | ✔ | n/a | n/a | n/a | ✔ | ✔ | n/a | n/a | n/a |

## Detalle por celda

| Familia | Dimensión | Estado | Prueba o motivo |
|---|---|---|---|
| Biblioteca de señales | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_biblioteca__corta` |
| Biblioteca de señales | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_biblioteca__nyquist` |
| Biblioteca de señales | aliasing | prueba | `test_signals_edge_dimensions.py::test_biblioteca__aliasing` |
| Biblioteca de señales | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Biblioteca de señales | polos en la frontera |p| = 1 | no aplica | genera señales, no sistemas con polos |
| Biblioteca de señales | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Biblioteca de señales | canal/sistema mal condicionado | no aplica | sin sistemas que resolver |
| Biblioteca de señales | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Biblioteca de señales | semillas | prueba | `test_signals_edge_dimensions.py::test_biblioteca__semillas` |
| LTI, convolución, TF | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_lti__corta` |
| LTI, convolución, TF | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_lti__nyquist` |
| LTI, convolución, TF | aliasing | no aplica | opera sobre secuencias ya muestreadas; el aliasing de muestreo es de «muestreo» |
| LTI, convolución, TF | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| LTI, convolución, TF | polos en la frontera |p| = 1 | prueba | `test_signals_edge_dimensions.py::test_lti__polos` |
| LTI, convolución, TF | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| LTI, convolución, TF | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_lti__mal_condicionado` |
| LTI, convolución, TF | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| LTI, convolución, TF | semillas | prueba | `test_signals_edge_dimensions.py::test_lti__semillas` |
| Espectro, ventanas y DTMF | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_espectro__corta` |
| Espectro, ventanas y DTMF | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_espectro__nyquist` |
| Espectro, ventanas y DTMF | aliasing | prueba | `test_signals_edge_dimensions.py::test_espectro__aliasing` |
| Espectro, ventanas y DTMF | ventana degenerada | prueba | `test_signals_edge_dimensions.py::test_espectro__ventana` |
| Espectro, ventanas y DTMF | polos en la frontera |p| = 1 | no aplica | la DFT/DTFT de secuencias finitas no tiene polos |
| Espectro, ventanas y DTMF | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Espectro, ventanas y DTMF | canal/sistema mal condicionado | no aplica | la DFT es unitaria salvo escala (número de condición 1) |
| Espectro, ventanas y DTMF | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Espectro, ventanas y DTMF | semillas | prueba | `test_signals_edge_dimensions.py::test_espectro__semillas` |
| Muestreo y cuantización | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_muestreo__corta` |
| Muestreo y cuantización | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_muestreo__nyquist` |
| Muestreo y cuantización | aliasing | prueba | `test_signals_edge_dimensions.py::test_muestreo__aliasing` |
| Muestreo y cuantización | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Muestreo y cuantización | polos en la frontera |p| = 1 | no aplica | sin sistemas con polos |
| Muestreo y cuantización | cuantización extrema | prueba | `test_signals_edge_dimensions.py::test_muestreo__cuantizacion` |
| Muestreo y cuantización | canal/sistema mal condicionado | no aplica | sin sistemas que resolver |
| Muestreo y cuantización | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Muestreo y cuantización | semillas | prueba | `test_signals_edge_dimensions.py::test_muestreo__semillas` |
| Modulación y multiplexación | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_modulacion__corta` |
| Modulación y multiplexación | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_modulacion__nyquist` |
| Modulación y multiplexación | aliasing | prueba | `test_signals_edge_dimensions.py::test_modulacion__aliasing` |
| Modulación y multiplexación | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Modulación y multiplexación | polos en la frontera |p| = 1 | no aplica | sin sistemas recursivos |
| Modulación y multiplexación | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Modulación y multiplexación | canal/sistema mal condicionado | no aplica | sin sistemas que resolver |
| Modulación y multiplexación | BER / probabilidad baja | prueba | `test_signals_edge_dimensions.py::test_modulacion__ber_baja` |
| Modulación y multiplexación | semillas | prueba | `test_signals_edge_dimensions.py::test_modulacion__semillas` |
| Filtros FIR | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_fir__corta` |
| Filtros FIR | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_fir__nyquist` |
| Filtros FIR | aliasing | no aplica | el diseño es en tiempo discreto (F normalizada); no muestrea |
| Filtros FIR | ventana degenerada | prueba | `test_signals_edge_dimensions.py::test_fir__ventana` |
| Filtros FIR | polos en la frontera |p| = 1 | no aplica | FIR: todos los polos en el origen |
| Filtros FIR | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Filtros FIR | canal/sistema mal condicionado | no aplica | la longitud mínima se mide (no se invierte ningún sistema); los rizados se comprueban en test_signals_fir_window_template.py |
| Filtros FIR | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Filtros FIR | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |
| Filtros IIR | señal corta / vacía | no aplica | la entrada es una plantilla, no una señal |
| Filtros IIR | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_iir__nyquist` |
| Filtros IIR | aliasing | no aplica | la transformación bilineal no tiene aliasing por construcción; F = ½ se cubre en «nyquist» |
| Filtros IIR | ventana degenerada | no aplica | el diseño IIR no usa ventanas |
| Filtros IIR | polos en la frontera |p| = 1 | prueba | `test_signals_edge_dimensions.py::test_iir__polos` |
| Filtros IIR | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Filtros IIR | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_iir__mal_condicionado` |
| Filtros IIR | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Filtros IIR | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |
| STFT / Welch | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_stft__corta` |
| STFT / Welch | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_stft__nyquist` |
| STFT / Welch | aliasing | no aplica | la entrada ya es discreta; el aliasing de muestreo es de «muestreo» |
| STFT / Welch | ventana degenerada | prueba | `test_signals_edge_dimensions.py::test_stft__ventana` |
| STFT / Welch | polos en la frontera |p| = 1 | no aplica | sin sistemas recursivos |
| STFT / Welch | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| STFT / Welch | canal/sistema mal condicionado | no aplica | la ISTFT con COLA no invierte matrices; la no-COLA se cubre en «ventana» |
| STFT / Welch | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| STFT / Welch | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |
| Multirrate | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_multirrate__corta` |
| Multirrate | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_multirrate__nyquist` |
| Multirrate | aliasing | prueba | `test_signals_edge_dimensions.py::test_multirrate__aliasing` |
| Multirrate | ventana degenerada | prueba | `test_signals_edge_dimensions.py::test_multirrate__ventana` |
| Multirrate | polos en la frontera |p| = 1 | no aplica | filtros antialias FIR |
| Multirrate | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Multirrate | canal/sistema mal condicionado | no aplica | sin sistemas que resolver |
| Multirrate | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Multirrate | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |
| Procesos (TRS-1) | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_procesos__corta` |
| Procesos (TRS-1) | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_procesos__nyquist` |
| Procesos (TRS-1) | aliasing | no aplica | modelos en tiempo discreto; sin muestreo |
| Procesos (TRS-1) | ventana degenerada | prueba | `test_signals_edge_dimensions.py::test_procesos__ventana` |
| Procesos (TRS-1) | polos en la frontera |p| = 1 | prueba | `test_signals_edge_dimensions.py::test_procesos__polos` |
| Procesos (TRS-1) | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Procesos (TRS-1) | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_procesos__mal_condicionado` |
| Procesos (TRS-1) | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Procesos (TRS-1) | semillas | prueba | `test_signals_edge_dimensions.py::test_procesos__semillas` |
| Detección (TRS-2) | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_deteccion__corta` |
| Detección (TRS-2) | Nyquist (F = ½, f_m = 2B) | no aplica | detección sobre vectores de muestras, sin eje de frecuencia |
| Detección (TRS-2) | aliasing | no aplica | sin muestreo |
| Detección (TRS-2) | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Detección (TRS-2) | polos en la frontera |p| = 1 | no aplica | sin sistemas recursivos |
| Detección (TRS-2) | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Detección (TRS-2) | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_deteccion__mal_condicionado` |
| Detección (TRS-2) | BER / probabilidad baja | prueba | `test_signals_edge_dimensions.py::test_deteccion__ber_baja` |
| Detección (TRS-2) | semillas | prueba | `test_signals_edge_dimensions.py::test_deteccion__semillas` |
| Estimación (TRS-3) | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_estimacion__corta` |
| Estimación (TRS-3) | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_estimacion__nyquist` |
| Estimación (TRS-3) | aliasing | no aplica | el estimador de frecuencia trabaja en F ∈ [0, ½); la ambigüedad F/F+1 se cubre en «sincronización» |
| Estimación (TRS-3) | ventana degenerada | no aplica | los estimadores ML/LS no usan ventana |
| Estimación (TRS-3) | polos en la frontera |p| = 1 | prueba | `test_signals_edge_dimensions.py::test_estimacion__polos` |
| Estimación (TRS-3) | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Estimación (TRS-3) | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_estimacion__mal_condicionado` |
| Estimación (TRS-3) | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Estimación (TRS-3) | semillas | prueba | `test_signals_edge_dimensions.py::test_estimacion__semillas` |
| Wiener (TRS-4) | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_wiener__corta` |
| Wiener (TRS-4) | Nyquist (F = ½, f_m = 2B) | no aplica | diseño en el dominio del tiempo (ecuaciones normales) |
| Wiener (TRS-4) | aliasing | no aplica | sin muestreo |
| Wiener (TRS-4) | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Wiener (TRS-4) | polos en la frontera |p| = 1 | no aplica | filtros FIR de Wiener |
| Wiener (TRS-4) | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Wiener (TRS-4) | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_wiener__mal_condicionado` |
| Wiener (TRS-4) | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Wiener (TRS-4) | semillas | no aplica | los diseños son deterministas dada la serie de entrada |
| Adaptativo (TRS-5) | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_adaptativo__corta` |
| Adaptativo (TRS-5) | Nyquist (F = ½, f_m = 2B) | no aplica | algoritmos en el dominio del tiempo |
| Adaptativo (TRS-5) | aliasing | no aplica | sin muestreo |
| Adaptativo (TRS-5) | ventana degenerada | prueba | `test_signals_edge_dimensions.py::test_adaptativo__ventana` |
| Adaptativo (TRS-5) | polos en la frontera |p| = 1 | prueba | `test_signals_edge_dimensions.py::test_adaptativo__polos` |
| Adaptativo (TRS-5) | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Adaptativo (TRS-5) | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_adaptativo__mal_condicionado` |
| Adaptativo (TRS-5) | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Adaptativo (TRS-5) | semillas | no aplica | LMS/RLS son deterministas dada la serie de entrada |
| Transformadas y compresión | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_transformadas__corta` |
| Transformadas y compresión | Nyquist (F = ½, f_m = 2B) | no aplica | DCT/DWT/KLT sin eje de frecuencia física |
| Transformadas y compresión | aliasing | no aplica | sin muestreo (la DWT diezma con filtros QMF de reconstrucción perfecta) |
| Transformadas y compresión | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Transformadas y compresión | polos en la frontera |p| = 1 | no aplica | sin sistemas recursivos |
| Transformadas y compresión | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Transformadas y compresión | canal/sistema mal condicionado | no aplica | DCT ortonormal; la KLT de rango deficiente (una observación) da autovalores nulos, documentado |
| Transformadas y compresión | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Transformadas y compresión | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |
| Sensores | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_sensores__corta` |
| Sensores | Nyquist (F = ½, f_m = 2B) | no aplica | el muestreo espacial se cubre en «aliasing» (d = λ) |
| Sensores | aliasing | prueba | `test_signals_edge_dimensions.py::test_sensores__aliasing` |
| Sensores | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Sensores | polos en la frontera |p| = 1 | no aplica | sin sistemas recursivos (el Kalman es de modelo fijo estable) |
| Sensores | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Sensores | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_sensores__mal_condicionado` |
| Sensores | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Sensores | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |
| Sincronización | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_sincronizacion__corta` |
| Sincronización | Nyquist (F = ½, f_m = 2B) | prueba | `test_signals_edge_dimensions.py::test_sincronizacion__nyquist` |
| Sincronización | aliasing | prueba | `test_signals_edge_dimensions.py::test_sincronizacion__aliasing` |
| Sincronización | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Sincronización | polos en la frontera |p| = 1 | no aplica | el PLL de segundo orden usa ganancias fijas del usuario; sin diseño de polos |
| Sincronización | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Sincronización | canal/sistema mal condicionado | no aplica | estimadores escalares (fase de la autocorrelación) |
| Sincronización | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| Sincronización | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |
| Codificación de canal | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_codificacion__corta` |
| Codificación de canal | Nyquist (F = ½, f_m = 2B) | no aplica | códigos binarios, sin eje de frecuencia |
| Codificación de canal | aliasing | no aplica | sin muestreo |
| Codificación de canal | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Codificación de canal | polos en la frontera |p| = 1 | no aplica | codificadores sobre GF(2) |
| Codificación de canal | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Codificación de canal | canal/sistema mal condicionado | no aplica | decodificación por trellis/síndrome, sin inversión numérica |
| Codificación de canal | BER / probabilidad baja | prueba | `test_signals_edge_dimensions.py::test_codificacion__ber_baja` |
| Codificación de canal | semillas | prueba | `test_signals_edge_dimensions.py::test_codificacion__semillas` |
| OFDM | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_ofdm__corta` |
| OFDM | Nyquist (F = ½, f_m = 2B) | no aplica | las subportadoras cubren el periodo de la DFT; sin muestreo continuo |
| OFDM | aliasing | no aplica | sin muestreo continuo; el CFO ambiguo se cubre en «sincronización» |
| OFDM | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| OFDM | polos en la frontera |p| = 1 | no aplica | canales FIR multitrayecto |
| OFDM | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| OFDM | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_ofdm__mal_condicionado` |
| OFDM | BER / probabilidad baja | prueba | `test_signals_edge_dimensions.py::test_ofdm__ber_baja` |
| OFDM | semillas | prueba | `test_signals_edge_dimensions.py::test_ofdm__semillas` |
| MIMO / diversidad | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_mimo__corta` |
| MIMO / diversidad | Nyquist (F = ½, f_m = 2B) | no aplica | canales planos en frecuencia |
| MIMO / diversidad | aliasing | no aplica | sin muestreo |
| MIMO / diversidad | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| MIMO / diversidad | polos en la frontera |p| = 1 | no aplica | canales matriciales sin dinámica |
| MIMO / diversidad | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| MIMO / diversidad | canal/sistema mal condicionado | prueba | `test_signals_edge_dimensions.py::test_mimo__mal_condicionado` |
| MIMO / diversidad | BER / probabilidad baja | prueba | `test_signals_monte_carlo_theory.py::test_diversity_ber_inside_the_theory_interval` |
| MIMO / diversidad | semillas | prueba | `test_signals_edge_dimensions.py::test_mimo__semillas` |
| Deterioros y BER Monte Carlo | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_deterioros__corta` |
| Deterioros y BER Monte Carlo | Nyquist (F = ½, f_m = 2B) | no aplica | simulación en banda base símbolo a símbolo |
| Deterioros y BER Monte Carlo | aliasing | no aplica | sin muestreo |
| Deterioros y BER Monte Carlo | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| Deterioros y BER Monte Carlo | polos en la frontera |p| = 1 | no aplica | sin sistemas recursivos |
| Deterioros y BER Monte Carlo | cuantización extrema | no aplica | la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo» |
| Deterioros y BER Monte Carlo | canal/sistema mal condicionado | no aplica | detección de mínima distancia sin inversión |
| Deterioros y BER Monte Carlo | BER / probabilidad baja | prueba | `test_signals_edge_dimensions.py::test_deterioros__ber_baja` |
| Deterioros y BER Monte Carlo | semillas | prueba | `test_signals_edge_dimensions.py::test_deterioros__semillas` |
| DSP en punto fijo | señal corta / vacía | prueba | `test_signals_edge_dimensions.py::test_punto_fijo__corta` |
| DSP en punto fijo | Nyquist (F = ½, f_m = 2B) | no aplica | aritmética, sin eje de frecuencia |
| DSP en punto fijo | aliasing | no aplica | sin muestreo |
| DSP en punto fijo | ventana degenerada | no aplica | la familia no recibe ni construye ventanas de análisis |
| DSP en punto fijo | polos en la frontera |p| = 1 | prueba | `test_signals_edge_dimensions.py::test_punto_fijo__polos` |
| DSP en punto fijo | cuantización extrema | prueba | `test_signals_edge_dimensions.py::test_punto_fijo__cuantizacion` |
| DSP en punto fijo | canal/sistema mal condicionado | no aplica | la sensibilidad de los coeficientes se cubre en «polos» (desbordamiento del biquad) |
| DSP en punto fijo | BER / probabilidad baja | no aplica | la familia no calcula probabilidades de error |
| DSP en punto fijo | semillas | no aplica | la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py) |

## Qué no está demostrado

- Una celda «✔» demuestra el borde en las instancias de su prueba; no en todo el espacio de parámetros (reglas 1-2 de AGENTS.md).
- «n/a» es un juicio razonado sobre el alcance de la familia, no una prueba de ausencia de defectos.
- Las familias agrupan módulos según SIGNALS_COVERAGE_MATRIX.md; los módulos auxiliares no listados (p. ej. calculadoras, simbólicos) no tienen fila propia aquí.
