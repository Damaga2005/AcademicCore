# SignalsLab: revisión docente de los estímulos de las pestañas

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). La firma docente sigue pendiente. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4218 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

**Estado: pendiente de firma docente.** Este documento enumera los 21 valores que construyen las
pestañas y entregan al motor (expresiones EN del inventario de
`tests/test_signals_ui_tab_catalogue.py`). Para cada uno indica:

- el propósito declarado;
- la propiedad que se comprueba sobre el propio estímulo (`EN_INTENT`, en
  `tests/test_signals_ui_value_audit.py`);
- el fenómeno de la lección que debe verse en la salida del motor (`OUTCOME`, en
  `tests/test_signals_stimulus_outcomes.py`).

Las pruebas automáticas comprueban la propiedad y el fenómeno. Lo que no pueden comprobar es
si ese fenómeno es el que el profesor quiere mostrar en la lección, con el nivel y el énfasis
adecuados. Ese juicio queda fuera de lo demostrado hasta que un docente revise y firme la tabla.

Comprobación de resultados: cada prueba ejecuta la acción real de la pestaña con el servicio
envuelto en un espía, que registra cada llamada al motor y su resultado. El fenómeno se compara
con una expectativa que no procede del motor probado: la tecla marcada, el retardo fijado, el
desplazamiento inyectado, la cota de Gabor 1/(4π), una DFT de numpy, SciPy (`erfc`,
`kaiser_beta`) o la fórmula de la impedancia del stub.

| # | Pestaña | Estímulo | Propósito | Fenómeno comprobado (prueba) | Firma |
|---|---|---|---|---|---|
| 1 | DTMF | `1.0 / fm` | periodo de muestreo de la síntesis DTMF | la secuencia marcada se decodifica tecla a tecla (`test_dtmf_stimulus_decodes`, 3 secuencias) | pendiente |
| 2 | DTMF | `fm * (t_dur / 1000.0 + 0.05)` | búfer de cola: tono + 50 ms | el detector encuentra la última tecla en el búfer (ídem) | pendiente |
| 3 | Diseño de filtros | `i * 0.5 / (num_eval - 1)` | rejilla de F en [0, ½] | la rejilla resuelve ambas bandas y la respuesta cumple la plantilla (`test_filter_grid_shows_the_template`, 3 plantillas) | pendiente |
| 4 | Fourier | `-0.5 * ((i - 32) / 10.0) ** 2` | exponente de un pulso gaussiano | Δt·Δf = 1/(4π) (motor y momentos de numpy, `test_gaussian_reaches_the_gabor_bound`) | pendiente |
| 5 | Radar | `1.0 / fs_hz` | periodo de muestreo del registro | el retardo en muestras da el tiempo y la distancia (`test_radar_detects_the_delay_set`, 4 retardos) | pendiente |
| 6 | Radar | eco `[0]*D + α·s + [0]*20` | eco retardado y atenuado | el pico de correlación está en D y vale α·energía (ídem) | pendiente |
| 7 | Radar | `len(rx_vals) // 2` | segmento de Welch | Welch promedia ≥ 2 segmentos (ídem). Ver observación A | pendiente |
| 8 | Muestreo | `10.0 ** -spin_fs.decimals()` | paso del control de fs | fs puede fijarse exactamente en 2·f_max (`test_sampling_reference_passes_through_the_samples`) | pendiente |
| 9 | Muestreo | `i * (n_pts - 1) / 200.0` | rejilla fina de la referencia continua | la referencia pasa por las muestras (ídem) | pendiente |
| 10 | Estocástica | `-half + 2 * half * k / 200` | rejilla de la fdp en ±4σ | la rejilla contiene la masa de la fdp (`test_stochastic_grid_holds_the_mass_and_roc_is_proper`) | pendiente |
| 11 | Estocástica | `4.0 * var ** 0.5` | semiancho 4σ | fuera de ±4σ queda ≤ 1e-3 de las muestras (1 de 8192 en los valores por defecto; ver observación B) | pendiente |
| 12 | Estocástica | rejilla de Pfa | Pfa de la ROC | ROC creciente, por encima del azar, de 1e-4 a 0,99 (ídem) | pendiente |
| 13 | Sincronización | `1.0 / 8000.0` | periodo a 8 kHz | la salida del conformador conserva el tono de 440 Hz (`test_beamformer_keeps_the_tone`) | pendiente |
| 14 | Sincronización | `1.0 / dt` | frecuencia de muestreo | ídem | pendiente |
| 15 | Sincronización | portadora con CFO + ruido | desplazamiento de frecuencia | el estimador recupera el CFO inyectado; pico DFT de numpy (`test_cfo_estimator_recovers_the_injected_offset`, 5 valores en ±0,05) | pendiente |
| 16 | Transformadas | imagen de 8 bits por bloques | imagen de prueba | compresión con PSNR > 30 dB y razón > 4 (compactación de energía) (`test_test_image_shows_energy_compaction`) | pendiente |
| 17 | Constelaciones | `-2.0 + 0.5 * k` | rejilla de Eb/N0 | la rejilla muestra toda la cascada BER; BPSK = Q(√(2Eb/N0)) de SciPy (`test_ebn0_grid_shows_the_waterfall`) | pendiente |
| 18 | Stub | `0.5 * f_hz` | borde inferior del barrido | adaptación en f (\|Γ\| < 1e-9), desadaptación en los bordes; Z_in del stub escrita en la prueba (`test_stub_sweep_shows_the_match`) | pendiente |
| 19 | Stub | `1.5 * f_hz` | borde superior del barrido | ídem | pendiente |
| 20 | Wiener | `surf0.j_min * f` | niveles de contorno | los contornos rodean w_opt y LMS acaba dentro del menor (J escrita en la prueba con R, p) (`test_wiener_contours_and_lms_descend_to_the_optimum`) | pendiente |
| 21 | Wiener | `v + rng.gauss(0, 0.5)` | observación ruidosa del AR(1) | el filtro de Wiener deja un error por debajo de σ² = 0,25 (ídem) | pendiente |

## Hallazgos de esta revisión

- **Corregido: el FIR de la pestaña de diseño de filtros no cumplía su plantilla.** La pestaña
  dimensionaba el FIR de Hamming con la longitud estimada de Parks-McClellan (L = 15 con los
  valores por defecto Fp = 0,15, Fa = 0,25, αp = 0,5 dB, αa = 40 dB). El resultado quedaba en
  −15,6 dB en la banda de parada, frente a los 40 dB pedidos, con una caída de 1,56 dB en el
  borde de paso. Ahora la pestaña usa `design_fir_window_for_template`
  (`domain/signals/fir_window_template.py`). La longitud de tabla de la ventana (Hamming:
  ΔF·L ≈ 3,3, es decir L = 33) se informa solo como estimación; la longitud devuelta es la mínima
  impar cuyos rizados medidos cumplen δp y δa, buscada midiendo todas las longitudes impares desde 3
  (para esta plantilla, L = 31). Corrección del 2026-12-20: la primera versión solo buscaba hacia
  arriba desde la longitud de tabla y no daba el mínimo (en la plantilla de ES-28 devolvía 133 en
  lugar de 121; la solución oficial dice «L ≈ 121 a 131»). El diseño falla de forma explícita si la ventana no alcanza αa (por
  ejemplo, Hamming con 80 dB). Lo comprueban `tests/test_signals_fir_window_template.py` (rejilla
  FFT independiente, minimalidad: toda longitud impar menor falla, β de Kaiser contra SciPy) y la prueba de resultados.
  Desde la quinta pasada hay además un oráculo diferencial con scipy: coeficientes iguales a
  `firwin`, y longitud inicial y β iguales a `kaiserord`.
  **Sin validación regla 11:** el catálogo no tiene ningún ejercicio oficial resuelto por el
  método de ventanas, y la búsqueda en fuentes públicas tampoco dio uno con solución numérica
  oficial.
- **Observación A (para el docente).** El estímulo del radar es un registro corto, casi todo
  ceros, con un eco breve. Con segmentos de medio registro, la potencia integrada de la PSD de
  Welch difiere un 20,8 % de la potencia temporal (el motor lo informa como
  `power_discrepancy_percent`). Ya está demostrado que no es un error del motor
  (`test_radar_welch_gap_is_the_window_weighting_not_an_engine_error`, 4 estímulos):
  - la PSD es igual a `scipy.signal.welch` con los mismos parámetros;
  - ∫S df es exactamente la potencia de los segmentos ponderada por la ventana de Hann;
  - con una señal estacionaria (ruido blanco largo) la discrepancia baja de 5 %
    (`test_welch_matches_time_power_on_a_stationary_stimulus`).

  El 20,8 % es, por tanto, la definición del estimador aplicada a un eco breve. Queda a criterio docente si la lección debe mostrarlo, explicarlo o evitarlo con otro estímulo.
- **Observación B.** Con los valores por defecto, 1 de las 8192 muestras del AR(1) queda fuera de
  ±4σ; para una gaussiana se esperan 0,5. No es un defecto.

## Firma

| Revisor | Fecha | Filas aceptadas | Filas con cambios pedidos |
|---|---|---|---|
| (pendiente) | | | |
