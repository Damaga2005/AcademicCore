# Auditoría de renderers — SignalsLab (SIG-GAP-01 / SIG-GAP-02)

**Fecha:** 2026-12-18. **Rama:** `claude/modest-heisenberg-2ash32` (basada en `audit/signals-traceability`, sin merge de `main`).
**Registro de pendientes:** [SIGNALS_PENDING_GAPS.md](SIGNALS_PENDING_GAPS.md).

> Este documento separa lo **verificado** (con el test o la inspección que lo respalda), lo **parcial** y lo **pendiente**. No certifica la corrección científica de todas las gráficas del catálogo §19: certifica solo lo que los tests e inspecciones nombrados abajo ejercitan.

## 1. Alcance inventariado

| Elemento | Recuento | Fuente del inventario |
|---|---:|---|
| Pestañas SignalsLab | 17 | `ui/signals_lab.py` (`addTab` 1…17) |
| Instancias de widgets de gráfica en las pestañas | 40 | `grep "= …Widget(" ui/*_tab.py` (§2) |
| Tipos (clases) de widget de gráfica | 23 | `plot_svg_export.plot_widget_types()`; los 23 están en `CASE_NAMES` de `tests/test_signals_widget_render_audit.py` (el test falla si no son 23) |
| Exportadores SVG `export_*_svg` | 18 | 17 en `ui/*_plots.py` + `export_xy_curves_svg` (`ui/xy_curve_plots.py`); todos en `CONSUMER_CASES` de `tests/test_signals_svg_renderer_contract.py` (el test falla si no son 18) |
| Exportación SVG desde la UI | 23 tipos / 40 instancias | `plot_svg_export.install_svg_export(panel)`: acción de menú contextual «Exportar SVG…» en cada widget de gráfica; graba el `paintEvent` real con `QSvgGenerator` |
| Variantes de tema | 8 | `theme.VARIANTES`: claro/oscuro × contraste normal/alto × visión normal/daltonismo |
| Consumidores SVG probados | 4 | Qt `QSvgRenderer` (SVG Tiny 1.2), Chromium headless (Skia), Cairo vía CairoSVG 2.9.1 y el lector SVG propio de los tests (inversión de etiquetas sobre la salida de `QSvgGenerator`) |
| Mapas de color del espectrograma | 3 | `signals_plot_common.SPECTROGRAM_COLORMAPS`: inferno (por defecto), viridis, grises; selector en la pestaña 5 |
| Acciones de cada gráfica (menú contextual, también por teclado) | 4 | `plot_svg_export.PLOT_ACTION_TEXTS`: «Exportar SVG…», «Exportar PNG…» (2×), «Exportar CSV…» (precisión completa, cabecera con parámetros/semilla), «Tabla de valores…» (tabla navegable) |
| Adaptadores de tabla de valores | 23 | `plot_data_tables.ADAPTERS`, uno por tipo de widget; leen el estado guardado por `set_*` |
| Interacción §19.3 | XY y espectrograma | `plot_interaction`: zoom/desplazamiento (teclado `+ − 0 ←→`, rueda), cursores A/B con Δx/Δy (clic, Mayús+clic, teclas `A B , .`), `AxisLink`; pestaña 5: eje f de la PSD ↔ eje f del espectrograma |
| Animación | convolución (pestaña 3) | `conv_view.convolution_frames` (motor) + `plot_animation.FrameAnimator` (Reproducir/Pausa/Paso) + `convolution_animation_specs` |

**Cambio de alcance respecto al corte anterior:** antes ninguna pestaña llamaba a los exportadores (no había ruta de exportación vectorial para el usuario). Ahora `SignalsLabPanel._init_ui` instala la acción «Exportar SVG…» en todos los widgets de gráfica (`self.svg_export_widgets`). Los 17 `export_*_svg` históricos siguen siendo funciones de biblioteca; la exportación de la UI usa el pintado del propio widget, de modo que lo exportado es lo que se ve.

## 2. Pestaña → widgets

| Pestaña | Widgets |
|---|---|
| 1 Muestreo y aliasing | SamplingSpectrumPlotWidget, StemPlotWidget |
| 2 LTI y plano Z | PoleZeroPlotWidget, BodePlotWidget (módulo, fase y retardo de grupo) |
| 3 Convolución | ConvolutionRegimesPlotWidget, StemPlotWidget, **XYCurvePlotWidget** ×2 (convolución animada: x[k], h[n−k], producto; y[n] acumulada con rupturas) |
| 4 Diseño de filtros | FrequencyResponsePlotWidget, WindowedSpectrumPlotWidget, **XYCurvePlotWidget** (retardo de grupo FIR vs IIR) |
| 5 Radar / filtro adaptado | CorrelationRadarPlotWidget, SpectrogramPlotWidget (selector de mapa de color), **XYCurvePlotWidget** (PSD de Welch) |
| 6 Cuantización | QuantizationPlotWidget |
| 7 Modulación y FDM | FDMSpectrumPlotWidget |
| 8 TRS constelaciones y BER | ConstellationPlotWidget, BERWaterfallPlotWidget |
| 9 TRS banda base y ojo | EyeDiagramPlotWidget, StemPlotWidget |
| 10 TRS ruido y enlace RF | LinkBudgetPlotWidget, SParameterPlotWidget, SmithChartPlotWidget |
| 11 Audio | AudioOscilloscopeWidget, AudioSpectrumPlotWidget, DTMFPowerPlotWidget |
| 12 Fourier y Gibbs | GibbsOscilloscopeWidget, HarmonicBarPlotWidget |
| 13 Procesos/detección/estimación | StemPlotWidget, **XYCurvePlotWidget** ×3 (ROC con punto de operación, varianza vs CRB, histograma vs pdf teórica) |
| 14 Wiener y adaptativo | StemPlotWidget, **XYCurvePlotWidget** ×2 (curvas de aprendizaje NLMS/RLS, superficie de error J(w) con trayectoria LMS) |
| 15 Transformadas | StemPlotWidget |
| 16 OFDM/FEC/MIMO | StemPlotWidget, **XYCurvePlotWidget** ×2 (I/Q complejo en el tiempo, BER vs SNR) |
| 17 Sincronización/sensores/punto fijo | StemPlotWidget |

`XYCurvePlotWidget` / `export_xy_curves_svg` (`ui/xy_curve_plots.py`) es un renderer genérico de curvas: una función pura `xy_curve_layout` calcula la geometría y la comparten el widget y el exportador. Los constructores de especificación están en `ui/signals_curve_specs.py` y solo remodelan la salida del motor (sin cálculo propio): `roc_curve_spec`, `roc_operating_point`, `welch_psd_spec`, `learning_curve_spec`, `group_delay_spec`, `estimator_error_spec`, `ber_vs_snr_spec`, `iq_time_spec`, `error_surface_spec`, `histogram_spec`. Las magnitudes nuevas del motor son `domain/signals/error_surface.py` (contornos de J(w), estadísticos muestrales) y `domain/signals/empirical_distribution.py` (histograma de densidad), expuestas en `application/signals_service.py`.

## 3. Evidencia por renderer

Leyenda de las columnas:
- **C** — contrato SVG: XML válido, viewBox, atributos finitos, elementos no recortados dentro del lienzo, `url(#id)` resueltos, escape de texto y entradas degeneradas.
- **F** — fidelidad de datos del exportador: las marcas `data-*` se invierten a través de las etiquetas visibles de los ejes y se comparan con un oráculo independiente.
- **WI** — inversión de etiquetas del **widget**: se graba su `paintEvent` con `QSvgGenerator`, se emparejan las etiquetas numéricas con sus marcas/rejilla, se ajusta valor→píxel (colinealidad ≤ 0,75 px) y se leen las marcas de datos (identificadas por el color del token) contra los datos o el motor (`tests/test_signals_widget_label_inversion.py`).
- **Q** — Qt QSvgRenderer: el documento es válido, dibuja y no contiene bloques #000000.
- **B** — Chromium: dibuja, sin bloques #000000, y el recorte se respeta en ambos temas; además, el SVG exportado desde la UI de los 23 tipos dibuja con viewBox igual al tamaño pintado.
- **W** — widget: pinta sin excepción en los casos normal, vacío y no finito, en claro y oscuro y en las 8 variantes; a 3 tamaños (§5).
- **V** — inspección visual humana de la galería PNG.

En las filas de curvas concretas (ROC, CRB, histograma, aprendizaje, superficie, retardo de grupo, PSD, I/Q, BER OFDM), las columnas C/WI/Q/B/W se heredan del renderer XY (mismo código), probado con especificaciones genéricas y con el panel real; la columna F es específica de cada curva y usa los datos producidos por el motor.

| Renderer (widget / exportador) | C | F (oráculo) | WI | Q | B | W | V | Defectos corregidos en esta rama | Estado / límites |
|---|---|---|---|---|---|---|---|---|---|
| Stem | ✔ | ✔ etiquetas→datos | ✔ cabezas = muestras | ✔ | ✔ | ✔ | ✔ | ticks `:.1g` erróneos (3,5→"4"); NaN al painter; series superpuestas del mismo color y sin leyenda | Verificado en casos nombrados. El mutante «stem sy offset» sobrevive porque es equivalente (ticks y datos comparten la misma escala) |
| Polos/ceros | ✔ | ✔ escala igual, multiplicidad, \|p\|<1 | ✔ círculo unidad, ceros ±1, polos, ROC 0,8 | ✔ | ✔ | ✔ | ✔ | (exportador) multiplicidad, ROC recortada, criterio de estabilidad | Verificado en casos nombrados |
| Bode | ✔ | ✔ eje log por décadas, fase desenrollada | ✔ log x por décadas; dB y ° ajustados por separado | ✔ | ✔ | ✔ | ✔ | (exportador) rango de fase fijo; (widget) ticks lineales arbitrarios y `:.2g`; etiqueta de década 0 «1» mezclada con «10^k»; retardo de grupo con NaN | Verificado en casos nombrados |
| Respuesta en frecuencia | ✔ | ✔ plantilla sobre el span real | ✔ | ✔ | ✔ | ✔ | ✔ | plantilla fijada a 0,5; `rgba()` en negro en Qt | Verificado en casos nombrados |
| Espectro enventanado | ✔ | ✔ pico sin normalizar no recortado | ✔ | ✔ | ✔ | ✔ | ✔ | rango dB fijo; `rgba()` | Verificado en casos nombrados |
| Espectro de muestreo | ✔ | ✔ réplicas k que cubren la banda visible | ✔ eje f; bandas de solape [−100,−50] y [50,100] | ✔ | ✔ | ✔ | ✔ | réplicas fijas k=−2..2 (exportador y widget); widget sin recorte; parámetros no válidos | Qt no recorta (§4) |
| Cuantización | ✔ | ✔ escalera = motor `uniform_quantize`; niveles en forma cerrada | ✔ escalera = motor `uniform_quantize` | ✔ | ✔ | ✔ | ✔ | el widget reimplementaba el cuantizador (en mid-rise los niveles de sobrecarga ±V_max no existen); risers inclinados; etiquetas redondeadas | Widget: test de niveles contra forma cerrada |
| Constelación I/Q | ✔ | ✔ puntos, bits y fronteras de decisión desde la geometría | ✔ escala igual en I y Q | ✔ | ✔ | ✔ | ✔ | bits en `accent_ink` (invisibles); NaN en el painter | Verificado en QPSK/PSK/irregular |
| Diagrama de ojo | ✔ | ✔ trazas, apertura absoluta | parcial: solo eje de amplitud (el eje x es simbólico) | ✔ | ✔ | ✔ | ✔ | «%» falso en la apertura; jitter ×1000 sin unidad | La anchura de ojo del motor es heurística (fuera de alcance) |
| Balance de enlace | ✔ | ✔ niveles; suelo y sensibilidad solo si se dan | ✔ extremos de barra = niveles dBm | ✔ | ✔ | ✔ | ✔ | suelo −110 y sensibilidad −95 dBm inventados; el widget fallaba con NaN; barras que invadían la cabecera | Paso «Entrada Rx» sin pérdidas misc. (motor/tab, fuera de alcance) |
| Radar (correlación) | ✔ | ✔ umbral en el rango, pico solo si está en los lags | ✔ | ✔ | ✔ | ✔ | ✔ | umbral fuera del eje; pico inventado; save/restore desequilibrado | Verificado en casos nombrados |
| Regímenes de convolución | ✔ | ✔ regímenes del motor que particionan las muestras | ✔ | ✔ | ✔ | ✔ | ✔ | regímenes calculados en la UI; bandas negras en Qt (`rgba()`); ticks `:.2g` | Verificado en casos nombrados |
| Parámetros S | ✔ | ✔ ganancia no recortada, leyenda, longitudes distintas | ✔ | ✔ | ✔ | ✔ | ✔ | widget: S21 fijado a +5 dB; BW «0 Hz» inventado; S11/S21 distinguibles solo por color | BW solo viene del motor (`set_sweep`) |
| Carta de Smith | ✔ | ✔ Γ=(z−1)/(z+1) exacto, admitancia −Γ | ✔ Γ y círculos de r constante | ✔ | ✔ | ✔ | ✔ | widget: NaN convertido en cortocircuito, r<0 recortado, ROE centinela 99,9; título tapado | Carga activa anunciada, sin punto |
| Espectrograma | ✔ | ✔ matriz cuadrada sin transponer, celdas bajo etiquetas, escala calibrada | ✔ ejes lineales; colores = mapa elegido (sondeo de píxeles) | ✔ | ✔ | ✔ | ✔ | escala fija, medio-celda, NaN; barra de color con líneas antialiasadas de 1 px que dejaban pasar ~25 % del fondo (widget) — ahora filas opacas en widget y SVG | Mapas inferno/viridis/grises con luminancia monótona (forma continua); viridis es una aproximación de 5 anclas |
| FDM | ✔ | ✔ bandas = motor `fdm_occupied_band`; solape = `check_fdm_spectral_overlap` | ✔ bandas y solape = motor | ✔ | ✔ | ✔ | ✔ | regla B/2 propia del widget | El eje solo etiqueta las fc |
| BER waterfall | ✔ | ✔ eje log por décadas, BER≤0 corta la curva | ✔ décadas | ✔ | ✔ | ✔ | ✔ | recorte a 1e-12 inventado; década 0 rotulada «1.0» | Verificado en casos nombrados |
| Osciloscopio de Gibbs (solo widget) | — | ✔ límite = meseta + 8,949 %·salto (Si(π) por Simpson) | ✔ forma = síntesis del motor | — | — | ✔ | ✔ | límite dibujado en meseta·1,0895 (erróneo con salto 2A); sin ejes; título solapado; forma ideal invisible en claro | Motor: `GibbsAnalysisReport` expone `nominal_plateau`, `step_jump`, `has_discontinuity` |
| Barras de armónicos (solo widget) | — | — | ✔ alturas = \|c_k\| | — | — | ✔ | ✔ | etiquetas 0,075→"0,08"; valores en `accent_ink` invisibles; «W» sin base física | Verificado en casos nombrados |
| Potencias DTMF (solo widget) | — | — | ✔ barras ∝ potencia; P=0 sin barra | — | — | ✔ | ✔ | etiquetas invisibles; NaN; etiqueta fuera del área; P=0 dibujada como barra de 2 px; rótulo «Umbral» oculto | Verificado en casos nombrados |
| Osciloscopio de audio (solo widget) | — | — | ✔ amplitud y tiempo (ms); envolvente mín/máx | — | — | ✔ | ✔ | escala de traza distinta de la de las etiquetas (0,8 se leía 0,744); sin eje de tiempo; recorte silencioso | Verificado en casos nombrados |
| Espectro de audio (solo widget) | — | — | ✔ seno 0,8 → dBFS en 500/437,5/1000 Hz | — | — | ✔ | ✔ | Goertzel propio del widget con amplitud errónea (seno 0,8 a 500 Hz leído −77,7 dB) — ahora espectro del motor (Hann, 2\|X\|/Σw); etiqueta de borde recortada | Verificado en casos nombrados |
| **Curvas XY** (`XYCurvePlotWidget` / `export_xy_curves_svg`) | ✔ | ✔ cada vértice, ejes lineales y log, líneas de referencia, NaN/≤0 en log cortan y se anuncian | ✔ | ✔ | ✔ | ✔ | ✔ | eje micro en serie casi constante; rótulo de referencia tapado por las curvas | Layout compartido widget/SVG verificado |
| ROC (pestaña 13) | ✔ | ✔ Pd = Q(Q⁻¹(Pfa) − d), d=√8 (forma cerrada); punto de operación | ✔ | ✔ | ✔ | ✔ | ✔ | nuevo | Sin áreas sombreadas Pfa/Pd (§6) |
| Varianza vs CRB (pestaña 13) | ✔ | ✔ varianza MC ≈ σ²/N (CRB) | ✔ | ✔ | ✔ | ✔ | ✔ | nuevo | MC con semilla 7, 400 ensayos (tolerancia estadística documentada en el test) |
| Histograma vs pdf (pestaña 13) | ✔ | ✔ recuentos exactos, ∫=1, escalera exacta; fuera de rango y no finitos anunciados | ✔ | ✔ | ✔ | ✔ | ✔ | nuevo | Comparación con N(0, 1/(1−a²)) solo visual (no es un test de bondad de ajuste) |
| Curvas de aprendizaje NLMS/RLS (pestaña 14) | ✔ | ✔ suelo NLMS ≈ σ²(1+μ/(2−μ)) | ✔ | ✔ | ✔ | ✔ | ✔ | nuevo | Oráculo de desajuste aproximado (independencia); tolerancia en el test |
| Superficie de error J(w) + trayectoria LMS (pestaña 14) | ✔ | ✔ cada vértice de contorno cumple J(w)=c; mínimo = Wiener empírico; ejes iguales | ✔ | ✔ | ✔ | ✔ | ✔ | nuevo | Solo 2 coeficientes (R simétrica definida positiva; si no, error) |
| Retardo de grupo FIR vs IIR (pestaña 4) | ✔ | ✔ FIR de fase lineal = (N−1)/2; paso todo de 1.er orden en forma cerrada; cero en el círculo unidad → NaN | ✔ | ✔ | ✔ | ✔ | ✔ | motor: `from_tf` descartaba ceros (τ_g FIR = 0); derivada numérica con picos; raíces múltiples perturbadas (−456056 en [1,3,3,1]) — ahora τ_g exacto desde los polinomios | Tolerancia 1e-6 documentada en el test |
| PSD de Welch (pestaña 5) | ✔ | ✔ pico en la frecuencia del seno | ✔ | ✔ | ✔ | ✔ | ✔ | nuevo | Estado con segmentos, fs y potencia |
| I/Q complejo y BER vs SNR OFDM (pestaña 16) | ✔ | ✔ remodelado exacto de la salida del motor; BER=0 anunciada | ✔ | ✔ | ✔ | ✔ | ✔ | nuevo | Semilla y parámetros en el estado |

## 4. Consumidores SVG

- **Qt QSvgRenderer (PySide6 6.12.1):** implementa SVG Tiny 1.2.
  - Se comprobó con un documento mínimo que **ignora `clipPath`**, tanto en grupos como en elementos, y que rechaza `<svg>` anidados.
  - En Qt, la geometría que cae fuera del área del gráfico se ve por encima del marco; el ejemplo es el espectro de muestreo.
  - `rgba()` se pintaba **negro** en 7 de los 17 exportadores. Ahora `signals_plot_common.svg_portable()` lo reescribe en `#rrggbb` + `*-opacity`.
  - Los tests exigen que no aparezca `rgba(`/`hsl(` y que no haya bloques #000000.
- **Chromium headless (`/opt/pw-browsers/chromium`):** respeta el recorte.
  - El test comprueba que los márgenes laterales junto a cada clip rectangular conservan el color `card`.
  - Si se elimina `clip-path` del exportador de muestreo, el test falla en ambos temas.
  - Si no hay Chromium, el módulo se marca como *skipped* y no cuenta como evidencia.
  - `test_chromium_draws_every_ui_exported_widget_svg`: el SVG que produce «Exportar SVG…» para cada uno de los 23 tipos de widget dibuja en Chromium, con viewBox igual al tamaño pintado y menos de un 5 % de píxeles sin pintar (fondo magenta de control).
- **Cairo (CairoSVG 2.9.1, `tests/test_signals_svg_cairo_consumer.py`):** tercer motor SVG 1.1, independiente de Qt y de Chromium. Dibuja los 18 exportadores en claro y oscuro, sin bloques negros y respetando el recorte; escala ×2/×3 con la misma geometría; y dibuja los SVG exportados desde la UI de los 23 tipos con ≥ 95 % del área pintada. **Defecto encontrado con Cairo:** `QSvgGenerator` escribía `width`/`height` en mm a 72 ppp, así que fuera de Qt la exportación salía 4/3 más grande (Chromium no lo mostraba porque la prueba fijaba el tamaño del `<img>`). Corregido con `setResolution(96)` y test de regresión no omitible. Si `cairosvg` no está instalado, el módulo se omite y no cuenta como evidencia; **no está en los requisitos del repositorio** (instalado localmente con pip).
- **QSvgGenerator (exportación de la UI):** `plot_svg_export.widget_to_svg` graba `widget.render(gen)` y repite hasta que el tamaño es estable (un layout podía redimensionar el widget durante el render y el viewBox no coincidía con lo pintado; corregido con test de regresión). El lector SVG de `tests/test_signals_widget_label_inversion.py` consume esa salida para la inversión de etiquetas de los widgets.


## 5. Ejecuciones (2026-12-18/19, local; no es CI)

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest tests -k "test_signals or test_circuits_trs2" -q -p no:cacheprovider --junitxml=…` | **1526 tests, 0 fallos, 0 errores, 3 skips** (los tres de colección, ajenos: `test_aero_sgp4` y 2 módulos touchstone de CircuitsLab). Recuentos leídos del XML JUnit |
| ↳ `test_signals_svg_renderer_contract.py` | 152, todos pasan |
| ↳ `test_signals_widget_render_audit.py` | 335, todos pasan |
| ↳ `test_signals_svg_browser_consumer.py` | 37, todos pasan; Chromium ejecutado (0 skips) |
| ↳ `test_signals_svg_cairo_consumer.py` | 53, todos pasan; CairoSVG 2.9.1 instalado localmente (0 skips) |
| ↳ `test_signals_curve_renderers.py` | 183, todos pasan |
| ↳ `test_signals_widget_label_inversion.py` | 28, todos pasan |
| ↳ `test_signals_spectrogram_colormaps.py` | 15, todos pasan |
| ↳ `test_signals_plot_data_tables.py` | 78, todos pasan |
| ↳ `test_signals_plot_interaction.py` | 21, todos pasan |
| ↳ `test_signals_convolution_animation.py` | 17, todos pasan |
| ↳ `test_signals_plot_accessibility_tree.py` | 3, todos pasan |
| ↳ `test_signals_plot_dpi.py` | 70, todos pasan (23 widgets × 3 DPI + control negativo de 2 px) |
| ↳ `test_signals_plot_provenance_and_fill.py` | 12, todos pasan |
| Mutación, lotes 1–4 (74 mutantes) | 73 muertos, 1 equivalente («stem sy offset») |
| Mutación, lote 5 (26 mutantes: zoom, desplazamiento, interpolación, enlace de ejes, vista del espectrograma, fotogramas de convolución, animador, tablas/CSV/PNG, foco) | 26/26 muertos tras reforzar 3 tests (PNG a 2×, idempotencia, parada en el último fotograma) |
| Mutación, lote 6 (10 mutantes: relleno, línea base, estado en cabecera, tooltip, mm a 72 ppp) | 10/10 muertos tras añadir 2 tests (línea base en rango con signo, estado sobre el área) |
| Contraste WCAG en las 8 variantes | texto ≥ 4,5:1 (≥ 7:1 en alto contraste), series ≥ 3:1; ningún color literal en `ui/*plots*.py` |
| Barrido de tamaños y DPI | 23 widgets × 3 tamaños; 18 exportadores × 3; 23 widgets × DPI 1,5/2/3 (alineación 0 px); Cairo ×2/×3 |
| `python tools/signals_cert_gate.py` | exit 0, «CERTIFICADO en esta estructura». Solo inventario y estructura |
| `tools/signals_render_gallery.py` | 174 PNG + hojas; inspección humana de curvas, mapas de color, interacción (zoom/cursores), animación, rellenos y cabeceras |
| `tests/test_visual_shell_5c.py` (fuera de Signals) | 1 fallo preexistente y ajeno: `test_no_pictographs_in_buttons[learn/physics]`; los botones nuevos de la pestaña 3 no tienen pictogramas |

La inspección visual es humana y no es reproducible como test. Sus hallazgos están convertidos en tests de regresión cuando existe un oráculo, y si no, documentados en la tabla del §3.

**Regla 11:** los cambios de motor de esta rama (τ_g exacto en `biquad_sos`, `error_surface`, `empirical_distribution`) están validados con formas cerradas, identidades e invariantes; **no hay caso oficial resuelto** que los cubra. Queda como hueco de SIG-GAP-04; no se han citado valores de libros de memoria.

## 6. Lo que NO está verificado (pendiente)

1. **Lector de pantalla real:** se verifica el árbol `QAccessible` que Qt entrega a los puentes de plataforma (nombre, descripción, foco, tabla con cabeceras y celdas), pero no la locución de Orca/NVDA/VoiceOver: no hay lector de pantalla ni bus AT-SPI utilizable en este contenedor sin pantalla.
2. **CI:** el workflow `ci.yml` solo se ejecuta en push a `main` o en PR contra `main`; ninguno de estos resultados se ha observado en CI.
3. **Zoom en el eje y:** el zoom y la sincronización actúan sobre el eje x (tiempo/frecuencia) del renderer XY y sobre el eje f del espectrograma; el eje y sigue en autoescala. La interacción no está en los 21 widgets heredados (solo exportación y tabla).
4. **Animaciones:** solo la convolución está animada; el barrido de `f_m` y `F` sobre el círculo de `H(z)` (§19.3) no lo están.
5. **Áreas sombreadas:** sombreado bajo la ROC y en el histograma; no hay sombreado de regiones Pfa/Pd bajo las pdf condicionadas.
6. **Mapas de color:** viridis es una aproximación de 5 anclas; solo se comprueba la luminancia monótona.
7. **Diagrama de ojo:** eje x simbólico.
8. **Otros consumidores:** Firefox/Safari, Inkscape, LaTeX/PDF e impresión no probados. CairoSVG no está en los requisitos del repositorio: en otra máquina sin él, su módulo se omite.
9. **Regla 11:** sin casos oficiales para retardo de grupo, superficie de error, histograma ni fotogramas de convolución (validados con formas cerradas, `numpy.convolve` e identidades).
