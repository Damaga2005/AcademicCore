# Auditoría de renderers — SignalsLab (SIG-GAP-01 / SIG-GAP-02)

**Fecha:** 2026-12-18. **Rama:** `claude/modest-heisenberg-2ash32` (basada en `audit/signals-traceability`, sin merge de `main`).
**Registro de pendientes:** [SIGNALS_PENDING_GAPS.md](SIGNALS_PENDING_GAPS.md).

> Este documento separa lo **verificado** (con el test o la inspección que lo respalda), lo **parcial** y lo **pendiente**. No certifica la corrección científica de todas las gráficas del catálogo §19: certifica solo lo que los tests e inspecciones nombrados abajo ejercitan.

## 1. Alcance inventariado

| Elemento | Recuento | Fuente del inventario |
|---|---:|---|
| Pestañas SignalsLab | 17 | `ui/signals_lab.py` (`addTab` 1…17) |
| Widgets de gráfica instanciados por esas pestañas | 22 | `grep "= …Widget(" ui/*_tab.py` (§2); todos están en `CASE_NAMES` de `tests/test_signals_widget_render_audit.py` |
| Exportadores SVG `export_*_svg` | 17 | `ui/*_plots.py`; todos en `CONSUMER_CASES` de `tests/test_signals_svg_renderer_contract.py` (el test falla si no son 17) |
| Variantes de tema | 8 | `theme.VARIANTES`: claro/oscuro × contraste normal/alto × visión normal/daltonismo |
| Consumidores SVG probados | 2 | Qt `QSvgRenderer` (SVG Tiny 1.2) y Chromium headless (SVG 1.1 completo) |

**Hallazgo de alcance:** ninguna pestaña ni servicio llama a los 17 exportadores SVG; solo se reexportan en `ui/signals_plots.py` y los usan los tests. Los exportadores están verificados como funciones de biblioteca, pero **no hay ruta de exportación vectorial para el usuario** en SignalsLab (pendiente funcional, §6).

## 2. Pestaña → widgets

| Pestaña | Widgets |
|---|---|
| 1 Muestreo y aliasing | SamplingSpectrumPlotWidget, StemPlotWidget |
| 2 LTI y plano Z | PoleZeroPlotWidget, BodePlotWidget |
| 3 Convolución | ConvolutionRegimesPlotWidget, StemPlotWidget |
| 4 Diseño de filtros | FrequencyResponsePlotWidget, WindowedSpectrumPlotWidget |
| 5 Radar / filtro adaptado | CorrelationRadarPlotWidget, SpectrogramPlotWidget |
| 6 Cuantización | QuantizationPlotWidget |
| 7 Modulación y FDM | FDMSpectrumPlotWidget |
| 8 TRS constelaciones y BER | ConstellationPlotWidget, BERWaterfallPlotWidget |
| 9 TRS banda base y ojo | EyeDiagramPlotWidget, StemPlotWidget |
| 10 TRS ruido y enlace RF | LinkBudgetPlotWidget, SParameterPlotWidget, SmithChartPlotWidget |
| 11 Audio | AudioOscilloscopeWidget, AudioSpectrumPlotWidget, DTMFPowerPlotWidget |
| 12 Fourier y Gibbs | GibbsOscilloscopeWidget, HarmonicBarPlotWidget |
| 13–17 (procesos, Wiener, transformadas, OFDM/FEC/MIMO, sincronización/sensores/punto fijo) | solo StemPlotWidget |

Las pestañas 13–17 representan sus resultados con `StemPlotWidget` (secuencias o varias superpuestas). Los tipos de gráfica del catálogo §19 como ROC, PSD de Welch, curvas de aprendizaje LMS/RLS, retardo de grupo o curvas de error **no tienen un renderer dedicado**: siguen pendientes (§6).

## 3. Evidencia por renderer

Leyenda de las columnas:
- **C** — contrato SVG: XML válido, viewBox, atributos finitos, elementos no recortados dentro del lienzo, `url(#id)` resueltos, escape de texto y 44 entradas degeneradas.
- **F** — fidelidad de datos: las marcas `data-*` se invierten a través de las etiquetas visibles de los ejes y se comparan con un oráculo independiente.
- **Q** — Qt QSvgRenderer: el documento es válido, dibuja y no contiene bloques #000000.
- **B** — Chromium: dibuja, sin bloques #000000, y el recorte se respeta en ambos temas.
- **W** — widget: pinta sin excepción en los casos normal, vacío y no finito, en claro y oscuro y en las 8 variantes de accesibilidad.
- **V** — inspección visual humana de la galería PNG.

| Renderer (widget / exportador) | C | F (oráculo) | Q | B | W | V | Defectos corregidos en esta rama | Estado / límites |
|---|---|---|---|---|---|---|---|---|
| Stem | ✔ | ✔ etiquetas→datos | ✔ | ✔ | ✔ | ✔ | ticks `:.1g` erróneos (3,5→"4"); NaN al painter; series superpuestas del mismo color y sin leyenda | Verificado en casos nombrados. El mutante «stem sy offset» sobrevive porque es equivalente (ticks y datos comparten la misma escala) |
| Polos/ceros | ✔ | ✔ escala igual, multiplicidad, |p|<1 | ✔ | ✔ | ✔ | ✔ | (exportador) multiplicidad, ROC recortada, criterio de estabilidad | Verificado en casos nombrados |
| Bode | ✔ | ✔ eje log por décadas, fase desenrollada | ✔ | ✔ | ✔ | ✔ | (exportador) rango de fase fijo; (widget) ticks lineales arbitrarios y `:.2g` | El widget no tiene test de inversión de etiquetas |
| Respuesta en frecuencia | ✔ | ✔ plantilla sobre el span real | ✔ | ✔ | ✔ | ✔ | plantilla fijada a 0,5; `rgba()` en negro en Qt | El widget solo tiene inspección visual |
| Espectro enventanado | ✔ | ✔ pico sin normalizar no recortado | ✔ | ✔ | ✔ | ✔ | rango dB fijo; `rgba()` | Ídem |
| Espectro de muestreo | ✔ | ✔ réplicas k que cubren la banda visible | ✔ | ✔ | ✔ | ✔ | réplicas fijas k=−2..2 (exportador y widget); widget sin recorte; parámetros no válidos | Qt no recorta (§4) |
| Cuantización | ✔ | ✔ escalera = motor `uniform_quantize`; niveles en forma cerrada | ✔ | ✔ | ✔ | ✔ | el widget reimplementaba el cuantizador (en mid-rise los niveles de sobrecarga ±V_max no existen); risers inclinados; etiquetas redondeadas | Widget: test de niveles contra forma cerrada |
| Constelación I/Q | ✔ | ✔ puntos, bits y fronteras de decisión desde la geometría | ✔ | ✔ | ✔ | ✔ | bits en `accent_ink` (invisibles); NaN en el painter | Verificado en QPSK/PSK/irregular |
| Diagrama de ojo | ✔ | ✔ trazas, apertura absoluta | ✔ | ✔ | ✔ | ✔ | «%» falso en la apertura; jitter ×1000 sin unidad | La anchura de ojo del motor es heurística (fuera de alcance) |
| Balance de enlace | ✔ | ✔ niveles; suelo y sensibilidad solo si se dan | ✔ | ✔ | ✔ | ✔ | suelo −110 y sensibilidad −95 dBm inventados; el widget fallaba con NaN; barras que invadían la cabecera | Paso «Entrada Rx» sin pérdidas misc. (motor/tab, fuera de alcance) |
| Radar (correlación) | ✔ | ✔ umbral en el rango, pico solo si está en los lags | ✔ | ✔ | ✔ | ✔ | umbral fuera del eje; pico inventado; save/restore desequilibrado | Verificado en casos nombrados |
| Regímenes de convolución | ✔ | ✔ regímenes del motor que particionan las muestras | ✔ | ✔ | ✔ | ✔ | regímenes calculados en la UI; bandas negras en Qt (`rgba()`); ticks `:.2g` | Verificado en casos nombrados |
| Parámetros S | ✔ | ✔ ganancia no recortada, leyenda, longitudes distintas | ✔ | ✔ | ✔ | ✔ | widget: S21 fijado a +5 dB; BW «0 Hz» inventado; S11/S21 distinguibles solo por color | BW solo viene del motor (`set_sweep`) |
| Carta de Smith | ✔ | ✔ Γ=(z−1)/(z+1) exacto, admitancia −Γ | ✔ | ✔ | ✔ | ✔ | widget: NaN convertido en cortocircuito, r<0 recortado, ROE centinela 99,9; título tapado | Carga activa anunciada, sin punto |
| Espectrograma | ✔ | ✔ matriz cuadrada sin transponer, celdas bajo etiquetas, escala calibrada | ✔ | ✔ | ✔ | ✔ | escala fija, medio-celda, NaN | Mapa de color fijo (inferno), no depende del tema |
| FDM | ✔ | ✔ bandas = motor `fdm_occupied_band`; solape = `check_fdm_spectral_overlap` | ✔ | ✔ | ✔ | ✔ | regla B/2 propia del widget | El eje solo etiqueta las fc |
| BER waterfall | ✔ | ✔ eje log por décadas, BER≤0 corta la curva | ✔ | ✔ | ✔ | ✔ | recorte a 1e-12 inventado | Verificado en casos nombrados |
| Osciloscopio de Gibbs (solo widget) | — | ✔ límite = meseta + 8,949 %·salto (Si(π) por Simpson) | — | — | ✔ | ✔ | límite dibujado en meseta·1,0895 (erróneo con salto 2A); sin ejes; título solapado; forma ideal invisible en claro | Motor: `GibbsAnalysisReport` expone `nominal_plateau`, `step_jump`, `has_discontinuity` |
| Barras de armónicos (solo widget) | — | — | — | — | ✔ | ✔ | etiquetas 0,075→"0,08"; valores en `accent_ink` invisibles; «W» sin base física | Solo inspección visual |
| Potencias DTMF (solo widget) | — | — | — | — | ✔ | ✔ | etiquetas invisibles; NaN; etiqueta fuera del área | Solo inspección visual |
| Osciloscopio de audio (solo widget) | — | — | — | — | ✔ | ✔ | — | Solo inspección visual |
| Espectro de audio (solo widget) | — | — | — | — | ✔ | ✔ | — | Solo inspección visual |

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

## 5. Ejecuciones (2026-12-18, local; no es CI)

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest tests/test_signals_svg_renderer_contract.py` | 150 tests, 0 fallos, 0 errores, 0 skips |
| `QT_QPA_PLATFORM=offscreen python -m pytest tests/test_signals_widget_render_audit.py` | 321 tests, 0 fallos, 0 errores, 0 skips |
| `QT_QPA_PLATFORM=offscreen python -m pytest tests/test_signals_svg_browser_consumer.py` | 34 tests, 0 fallos, 0 errores, 0 skips |
| `QT_QPA_PLATFORM=offscreen python -m pytest tests -k "test_signals or test_circuits_trs2"` | 1027 tests, 0 fallos, 0 errores, 3 skips (los tres de colección: `test_aero_sgp4` y 2 módulos touchstone de CircuitsLab); antes de esta rama eran 522 |
| Script de mutación (25 mutantes sobre exportadores, widgets, motor y helpers; ejecuta los tres ficheros) | 24 muertos, 1 superviviente equivalente («stem sy offset») |
| `python tools/signals_cert_gate.py` | exit 0, «CERTIFICADO en esta estructura». Es solo inventario y estructura: no ejecuta estos tests ni conoce SIG-GAP-01/02 |
| `QT_QPA_PLATFORM=offscreen python tools/signals_render_gallery.py --out <dir>` | 166 PNG: 22 widgets × 3 casos × 2 temas + 17 SVG × 2 temas, más hojas de contacto. Inspeccionados a mano: hojas «normal» de claro y oscuro, «no finito» y SVG de claro y oscuro |

La inspección visual es humana y no es reproducible como test. Sus hallazgos están convertidos en tests de regresión cuando existe un oráculo, y si no, documentados en la tabla del §3.

## 6. Lo que NO está verificado (pendiente)

1. **Catálogo §19 completo.** No hay renderer para ROC, PSD de Welch, curvas de aprendizaje LMS/RLS, retardo de grupo, I/Q complejo en el tiempo ni curvas de error. Las pestañas 13–17 dibujan solo `StemPlotWidget`, sin ejes con unidades del dominio.
2. **Exportación vectorial desde la UI.** Ninguna pestaña invoca los exportadores.
3. **Mapeo de datos de los widgets.** Solo los exportadores tienen tests sistemáticos de inversión de etiquetas. En los widgets hay tests de regresión puntuales (Gibbs, Smith, S-param, cuantizador, stem) y el resto es inspección visual.
4. **Accesibilidad.**
   - Las 8 variantes se pintan y su fondo se comprueba contra los tokens. Solo se inspeccionó a ojo claro/oscuro normal y un caso de alto contraste + daltonismo (cuantizador y stem).
   - No se midió el contraste texto/fondo de cada etiqueta de las gráficas.
   - No se probaron lectores de pantalla.
   - El espectrograma usa un mapa de color fijo.
5. **Tamaños.** Widgets solo a 560×300 y exportadores a su tamaño por defecto; no hay barrido de tamaños ni de DPI.
6. **Otros consumidores.** No se probaron Firefox/Safari, Inkscape, LaTeX/PDF ni impresión.
7. **CI.** Ninguno de estos resultados se ha observado en CI.
