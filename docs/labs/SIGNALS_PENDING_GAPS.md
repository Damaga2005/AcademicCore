# Registro consolidado de pendientes — SignalsLab

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Las secciones finales sustituyen a lo anterior que las contradiga. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4294 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

**Corte documental:** 2026-12-23 (SIG-GAP-01..07 cerrados dentro de su alcance; auditoría y endurecimiento del motor al final).  
**Base de auditoría:** `main` en `fec4f921821d69689ed9a13e2e6f5e0c64f2279b`; seguimiento de auditoría/renderers en `audit/signals-traceability`.  
**Fuentes:** [SIGNALS_LAB.md](SIGNALS_LAB.md) §§34–41, [SIGNALS_COVERAGE_MATRIX.md](SIGNALS_COVERAGE_MATRIX.md), [SIGNALS_TRACEABILITY_AUDIT.md](SIGNALS_TRACEABILITY_AUDIT.md), [SIGNALS_LAB_README.md](SIGNALS_LAB_README.md), [SIGNALS_LAB_AUDIT_2026-12-11.md](SIGNALS_LAB_AUDIT_2026-12-11.md).

> El núcleo SST/TRS y sus familias avanzadas están documentados como implementados en la rama `signals/lab-complete`. Eso no significa que la evidencia visual, la integración en la línea canónica y la certificación de cada renderer estén cerradas.

## 1. Estado implementado que se conserva

El inventario documenta biblioteca de señales, LTI, convolución, Z/S, Fourier/FFT, espectro, muestreo/reconstrucción, cuantización, STFT/Welch, FIR/IIR, Parks–McClellan, multirrate/polifase, procesos estocásticos, detección, estimación, Wiener, LMS/RLS, comunicaciones digitales, sincronización, FEC, OFDM, MIMO, audio/voz, compresión multimedia, sensores y DSP de punto fijo.

Las fases SG-18…SG-25 aparecen como implementadas en el alcance declarado en `SIGNALS_LAB.md`. El estado de la rama `signals/lab-complete` y su integración con `main` debe seguir expresándose con precisión; no asumir que una referencia documental equivale a merge.

## 2. Pendientes funcionales y de integración

### SIG-GAP-01 — Auditoría de fidelidad visual por requisito

**Estado (2026-12-19): VERIFICADO en los casos nombrados para cada punto de la lista de este hueco, con los residuales explícitos de abajo.** No es una certificación universal de todas las gráficas posibles. Detalle, comandos y recuentos en [SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md).

Lista del hueco → evidencia:

| Requisito | Renderer en la UI | Evidencia (tests nombrados en SIGNALS_RENDERER_AUDIT.md §3) |
|---|---|---|
| Señales reales | Stem, osciloscopios de Gibbs y audio | inversión de etiquetas del widget contra datos o el motor |
| Señales complejas I/Q | XY «Forma de onda OFDM compleja I/Q» (pestaña 16), constelación | remodelado exacto de la salida del motor; escala igual en I/Q |
| Espectros lineales y en dB | respuesta en frecuencia, espectro enventanado, espectro de audio (dBFS), armónicos | inversión de etiquetas; seno 0,8 → dBFS |
| Fase y retardo de grupo | Bode (fase y τ_g), XY «Retardo de grupo FIR vs IIR» (pestaña 4) | FIR de fase lineal, paso todo y ceros en el círculo unidad en forma cerrada |
| PSD | XY «PSD de Welch» (pestaña 5) | pico en la frecuencia del seno |
| Espectrogramas calibrados | espectrograma (pestaña 5) | escala calibrada, celdas bajo etiquetas, mapas de color alternativos con luminancia monótona |
| Correlación | radar | umbral y pico |
| ROC | XY ROC con punto de operación (pestaña 13) | forma cerrada Q(Q⁻¹(Pfa) − d) |
| Curvas de error | varianza vs CRB, BER (waterfall y OFDM), superficie J(w) | CRB σ²/N; identidad J(w)=c en los contornos |
| LMS/RLS | curvas de aprendizaje y trayectoria LMS (pestaña 14) | suelo NLMS; mínimo = Wiener empírico |
| Filtros, polos/ceros | respuesta en frecuencia, Bode, plano Z | inversión de etiquetas y geometría |
| Ojo, constelaciones | ojo, constelación | ojo: solo eje de amplitud |
| Cadenas de transmisión | balance de enlace, parámetros S, Smith | extremos de barra = niveles; Γ en forma cerrada |
| Ejes, unidades, normalización, ventana, fs, semilla, parámetros | todas las curvas nuevas | estado/descripción accesible con fs, ventana, segmentos, semilla y parámetros (tests de descripción) |
| Recorte, leyendas, escalas, ticks, legibilidad, precisión | todos | contrato SVG, leyendas con trazos distintos, décadas en log, regresión de rótulos tapados y de eje micro |
| Claro/oscuro y accesibilidad | todos | 8 variantes; contraste WCAG de tokens; nombres y descripciones accesibles |
| Contraste renderer ↔ datos estructurados | 23 tipos de widget, 18 exportadores | inversión de etiquetas en widgets y exportadores |
| Exportación vectorial | 23 tipos / 40 instancias | «Exportar SVG…» en la UI; SVG válido en Qt, Chromium y Cairo, con tamaño físico de 1 px CSS por px del widget; además PNG 2×, CSV con procedencia y tabla de valores |
| Comparación sincronizada con datos reproducibles | curvas superpuestas en los mismos ejes (FIR vs IIR, NLMS vs RLS, simulación vs teoría, histograma vs pdf) con semilla en el estado; eje f de la PSD ↔ espectrograma enlazados (pestaña 5) | tests de cada curva; `test_signals_plot_interaction.py` (sincronía y reinicio) |
| Interacción §19.3 | XY (zoom/desplazamiento x, cursores A/B con Δ), espectrograma (zoom f), convolución animada (pestaña 3) | `test_signals_plot_interaction.py`, `test_signals_convolution_animation.py` (fotogramas vs `numpy.convolve`) |
| Tabla de valores §19.7 | los 23 tipos («Tabla de valores…», navegable por teclado) | `test_signals_plot_data_tables.py`, `test_signals_plot_accessibility_tree.py` (árbol QAccessible) |
| Áreas sombreadas | ROC e histograma | `test_signals_plot_provenance_and_fill.py` |

Defectos reales encontrados y corregidos en esta rama (con test de regresión):
- Motor: `from_tf` descartaba ceros (τ_g FIR = 0); τ_g por derivación numérica con picos; raíces múltiples en el círculo unidad perturbadas.
- Osciloscopio de audio con escala de traza distinta de la de las etiquetas.
- Espectro de audio con amplitud errónea.
- DTMF con P=0 dibujada como barra de 2 px.
- Etiquetas de década 0 inconsistentes en Bode y BER.
- Barra de color del espectrograma con colores desvaídos por antialiasing.
- Exportación SVG con viewBox distinto de lo pintado.
- Eje micro en series casi constantes.
- Rótulos de referencia tapados.
- Más los de la tabla anterior: Gibbs, Smith, parámetros S, stem, cuantizador, enlace, muestreo, armónicos, DTMF y radar.

Cerrados en esta rama desde el corte anterior (con tests): interacción §19.3 en XY y espectrograma, sincronía PSD↔espectrograma, animación de la convolución, exportación PNG/CSV, tabla navegable con árbol de accesibilidad, foco de teclado en todas las gráficas, sombreado de ROC e histograma, parámetros y semilla en las stem de las pestañas 13–17, barrido de DPI.

Cerrados después, también con tests (2026-12-19, suite local de 1897 tests):
- Sesión real de Orca 46.1 sobre AT-SPI: nombre, descripción, menú, tabla y navegación por pestañas. Se corrigieron 3 defectos: Shift+F10, foco del diálogo y 53 controles sin nombre.
- Zoom del eje y en el XY.
- Lupa y cursores de datos en los 21 widgets heredados.
- Regiones P_FA/P_D.
- Animaciones del barrido de f_m y de F sobre el círculo unidad.
- Viridis exacto.
- Eje x del ojo calculado de los datos.
- ES-143(a) por `convolution_frames`.

Residuales (no cerrados; ver SIGNALS_RENDERER_AUDIT.md §6):
- CI bloqueada por la facturación de GitHub (ejecuciones 50467476361, 50473593819 y 50476795403): no hay resultado de CI. Requiere que el propietario resuelva los pagos o el límite de gasto en «Billing & plans».
- Lector de pantalla: solo el texto generado por Orca, sin audio, una página y un recorrido; NVDA/JAWS/VoiceOver sin probar.
- La lupa de los widgets heredados amplía la imagen; no es un reescalado de ejes.
- Consumidores SVG sin probar: Safari como aplicación de macOS, Illustrator y una impresora física. Probados: WebKit (el motor de Safari), LaTeX y la ruta de impresión CUPS con impresora virtual.
- Regla 11: un caso oficial por gráfica (ES-143a, ES-172..178, ES-66/76 por barrido); cobertura mínima, no general.
- **SIG-GAP regla 11, auditoría estricta de la regla 11 (2026-12-19)**: revisión a mano prueba a prueba en [`SIGNALS_REGLA11_AUDITORIA.md`](SIGNALS_REGLA11_AUDITORIA.md) (herramienta `tools/signals_regla11_audit.py`). De 165 pruebas de examen (todas revisadas a mano): 149 cumplen (el motor resuelve y la prueba solo compara), 0 no soportadas (el motor no produce lo pedido desde el enunciado), 16 excluidas con motivo (sin solución oficial utilizable o solución simbólica sustituida por una instancia), 0 subpreguntas no soportadas retiradas de pruebas que por lo demás cumplen, 0 en estados heredados (parcial/derivado/sin motor) y 0 con discrepancia frente a la oficial. Corrige a la baja los recuentos «resuelto por el motor» de las tandas y del corpus global; desglose por fichero al final de cada catálogo `SIGNALS_EXAMENES_*.md`. Pendiente: las 0 pruebas no soportadas y las 0 subpreguntas no soportadas necesitan motor nuevo o transcribir datos de la fuente (figuras, matrices, señales recibidas); las excluidas solo se recuperan con soluciones oficiales legibles. *(Hoy: 178 pruebas de examen, 157 cumplen en lo que asertan, con 12 subpreguntas declaradas sin comprobar, y 21 excluidas.)*

### SIG-GAP-02 — Certificación visual SVG/renderer

**Estado (2026-12-19): VERIFICADO para los 18 exportadores y los 23 tipos de widget en los casos, tamaños y consumidores nombrados; no es una certificación universal.** Ver [SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md) §§3–5.

Hecho, con evidencia:
- Contrato de documento: XML, viewBox, atributos finitos, nada fuera del lienzo, referencias resueltas, escape de texto y entradas degeneradas.
- Fidelidad de datos de exportadores y widgets: las marcas se invierten a través de las etiquetas de los ejes y se comparan con oráculos independientes (forma cerrada o motor).
- Consumidores: Inkscape, librsvg, Firefox y PDF (2026-12-19, `test_signals_svg_external_consumers.py`, 231 tests); defecto corregido: tamaño en mm redondeado a +1 px fuera de Qt.
- Consumidores: Qt `QSvgRenderer`, Chromium (con comprobación del recorte y de los SVG exportados desde la UI), Cairo (CairoSVG 2.9.1, instalado localmente y no en los requisitos) y el lector de los tests sobre la salida de `QSvgGenerator`.
- DPI: 23 widgets a 1,5/2/3, alineación 0 px y control negativo; Cairo ×2/×3.
- Defecto corregido: el SVG de la UI salía 4/3 más grande fuera de Qt (mm a 72 ppp).
- Geometría: ejes hacia arriba/derecha, escala igual donde se exige (plano Z, constelación, Smith, superficie de error).
- Tamaños: 3 por widget y por exportador.
- Temas: 8 variantes.
- Mutación: 173 mutantes en 13 lotes; 171 muertos, 1 equivalente y 1 que solo detectan los tests de Qt.
- Defecto de portabilidad corregido: `rgba()` se pintaba negro en Qt.

Sigue pendiente:
- Otros consumidores: Safari en macOS, Illustrator y una impresora física. Probados desde el 2026-12-19: Inkscape, librsvg, Firefox, WebKit, PDF (CairoSVG/Inkscape/librsvg + poppler), la inclusión en pdfLaTeX y la ruta de impresión CUPS.
- Qt ignora `clipPath` (SVG Tiny 1.2): es una limitación del consumidor, documentada.
- Ejecución en CI: bloqueada por la facturación de la cuenta de GitHub. Hace falta que el propietario la resuelva.

### SIG-GAP-03 — UI, pestañas y documentación contradictoria

Los documentos históricos contienen recuentos incompatibles de pestañas (10, 12 y referencias posteriores a 17) y expectativas antiguas de pruebas UI. Pendiente original:
- Inspeccionar la UI real de la rama canónica y fijar un único catálogo de pestañas con nombres, rutas y responsabilidades.
- Reconciliar `test_signals_trs.py`, pruebas específicas de pestañas posteriores, `SIGNALS_LAB_README.md`, `SIGNALS_LAB.md` y `SIGNALS_COVERAGE_MATRIX.md`.
- Auditar estilos locales, colores de error y fondos de gráficas en tema oscuro/claro (hallazgos de 2026-11-20).
- Confirmar que todas las pestañas delegan en servicios y que la UI no contiene lógica de solver.

**Estado (2026-12-19): VERIFICADO en las pruebas nombradas — los cuatro puntos.** El detalle está en [SIGNALS_UI_TABS.md](SIGNALS_UI_TABS.md).

- **Catálogo — verificado.** Hay 17 pestañas en la ruta `engineering/signals`, formadas por 20 mixins. El catálogo recoge, para cada pestaña:
  - etiqueta y constructor;
  - acciones, mixins, métodos del servicio y tipos del dominio;
  - responsabilidad.

  `tests/test_signals_ui_tab_catalogue.py` lo compara con el AST de `signals_lab.py` y con los mixins, de modo que falla si el documento y el código divergen.
- **Reconciliación — verificada.**
  - `test_signals_trs.py`: la prueba que se llamaba de 10 pestañas, afirmaba 17 y solo miraba 10 pasa a ser `test_signals_lab_panel_has_all_17_tabs`. Ahora comprueba las 17 etiquetas exactas y pinta las 17 páginas.
  - Los recuentos de 10 y 12 en `SIGNALS_LAB.md` y `SIGNALS_LAB_README.md` quedan marcados como históricos, y la prueba lo exige.
  - Se corrigió el comentario «12 prácticas» de `signals_lab.py`.
- **Estilos y tema — verificado en las pruebas nombradas.**
  - El título usa `PageHeader`.
  - No hay colores literales en los 20 mixins (comprobación estática).
  - El fondo `card` de los 23 widgets está verificado en claro, oscuro y 8 variantes (`test_signals_widget_render_audit.py`).
  - **Defecto nuevo, corregido:** los informes HTML conservaban los colores del tema anterior. Ahora `SignalsLabPanel.changeEvent` regenera los 17 informes al cambiar la paleta, y lo cubre `test_reports_follow_theme_switch`.
- **Lógica de solver en la UI — retirada lo que encontró la auditoría.** Se movieron al motor 14 cálculos de 13 pestañas (tabla en SIGNALS_UI_TABS.md §2). La comprobación estática prohíbe `math`/`cmath` fuera de una lista blanca de 4 llamadas de presentación o estímulo, y también NumPy/SciPy. Las funciones nuevas del motor tienen oráculos independientes y pruebas de borde en `tests/test_signals_ui_engine_helpers.py`. La auditoría encontró y corrigió tres defectos:
  - la forma de onda ideal de Fourier no coincidía con la serie del motor (diente de sierra, triángulo y rectificadas);
  - una raíz compleja sin pareja producía en silencio coeficientes b/a de otro sistema; ahora el motor falla de forma explícita;
  - la BER de 16-APSK salía de un factor inventado ×1,15; ahora se indica «sin forma cerrada» y se remite a la estimación Monte Carlo.

Residuales cerrados el 2026-12-19 (segunda pasada):
- **Delegación en `SignalsService` — cerrado.** Las 17 pestañas calculan solo a través de `self.svc`; se añadieron fachadas finas al servicio (audio, DTMF, muestreo, LTI/biquads, plantillas/ventanas, TRS, RF, Fourier). Las pestañas solo importan del dominio 21 tipos de datos, y `test_tab_domain_imports_are_data_types_only` exige que cada uno sea enumeración, dataclass o excepción. Al delegar, la pestaña 4 pasa a mostrar el lóbulo secundario de Hamming del motor (−43,0 dB) en lugar del −42,7 dB escrito a mano, y el radio APSK por defecto del servicio se alinea con el del dominio (2,6).
- **Aritmética con operadores — cerrado.** Inventario exhaustivo (82 expresiones, 91 apariciones en esa fecha) con categorías decididas por reglas mecánicas: U y I por forma, contexto y tipo en ejecución; EN y DR por flujo entre métodos (atributos `self.x`, retornos, parámetros) hasta la entrada del motor. Ningún valor mostrado deriva de aritmética de la pestaña distinta de U/I. Al motor: las 5 definiciones, T0 y la frecuencia de evaluación FDM. Límite: análisis estático sin estructuras ni callbacks; una fórmula entera con nombres de índice pasaría la regla I.
- **Delegación en ejecución — cerrado con cobertura total de sentencias.** 17 acciones primarias, 88 de `ACTIONS` (incluidos errores, diálogos cancelados y fallos inyectados en el servicio) y 8 guardas: se ejecuta cada sentencia de los 20 mixins y todas las llamadas al dominio son métodos de objetos de resultado. La cobertura encontró dos defectos, corregidos: stub de longitud 0 para carga adaptada (cortocircuito) y una excepción sin capturar al exportar Touchstone. Límite: cobertura de sentencias, no de valores.
- **Widgets de gráficas — cerrado.** Los 41 módulos de widgets de Señales solo importan tipos del dominio y en ejecución solo llaman a métodos de resultado; el espectro dBFS, las bandas FDM y la escalera del cuantificador pasaron al motor. Límite: la aritmética de dibujo no se inventaría.
- **Mutante `PaletteChange` → `FontChange` — cerrado.** `test_reports_regenerate_on_palette_change_only`.
- **Informes HTML — cerrado.** 0 `style=`; 12 clases generadas desde el tema e instaladas en los 17 informes; contraste ≥ 4,5:1 en 16 pares × 8 variantes (mínimo 5,33:1). Se corrigió `acc` (`accent` sobre `selection`: 4,07:1 en claro). Revisión visual de los 17 informes en oscuro y en claro sobre capturas offscreen (SIGNALS_UI_TABS.md §5); no la ha hecho un usuario humano.
- **Acciones secundarias.** `test_secondary_actions_run_without_error` ejecuta 19 acciones no primarias (audio, DTMF, Monte Carlo, adaptación con stub, exportar/importar WAV y Touchstone, movimiento interactivo de polos) y las 4 exportaciones de código, con audio y diálogos simulados.

Residuales cerrados el 2026-12-20 (tercera pasada), detalle en SIGNALS_UI_TABS.md §2-§3:
- **Flujo por contenedores y `connect` — cerrado en el alcance indicado.** El análisis sigue listas y diccionarios (`append`/`extend`/`insert`/`update`, índice, literales), argumentos por defecto de `lambda` y `functools.partial`, con controles negativos que matan sus mutantes. Una prueba fija que las pestañas no usan `getattr`/`setattr`/`exec`/`eval`/`emit`, vías que el análisis no sigue.
- **Fórmulas enteras — cerrado con una regla de uso.** Un valor I solo puede llegar a índices, cortes, `range`, *setters* de índice, comparaciones o un contador `i + 1`. Encontró `res.n_ini + k` (eje de la convolución, ahora `DiscreteConvResult.n_axis`) y `len(rx_vals) // 2` (segmento de Welch, ahora EN). Inventario: 81 expresiones, 90 apariciones.
- **Intención de las entradas EN — propiedades comprobadas; adecuación docente no demostrable.** Las 21 expresiones EN tienen propósito y propiedad en `EN_INTENT`, comprobada sobre los valores registrados en ejecución, con controles negativos. Que el estímulo sea el adecuado para la lección sigue siendo un juicio docente.
- **Cobertura de valores — fronteras y aleatorio sembrado, no exhaustiva.** Todas las acciones `_run_*` con sus controles en mínimo, máximo y 3 combinaciones sembradas: sin excepciones ni *tracebacks*; tipos U/I y propiedades EN se mantienen.
- **Aritmética de dibujo — inventariada por destino.** 1664 expresiones en 33 módulos clasificadas G/T/X/D con recuentos fijados; los números mostrados son U/I, ticks o 32 expresiones revisadas. Se movieron al motor 7 cálculos de la materia que hacían los widgets (Γ/ROE y Z·Z0, fronteras de decisión, multiplicidades y estabilidad de polos, Δ/SQNR, límite de Gibbs, réplicas de muestreo y veredicto de Nyquist), con oráculos independientes. Se corrigieron dos incoherencias: el SVG de polos y ceros separaba raíces dobles (tolerancia 1e-9) y el widget de muestreo y su exportador usaban reglas de borde distintas. Límite: la geometría en píxeles se clasifica, no se comprueba valor a valor; la fidelidad de lo dibujado la cubren las pruebas de inversión por etiquetas de SIG-GAP-01 (23 clases, 18 exportadores llamados desde pruebas).

Residuales cerrados el 2026-12-20 (cuarta pasada), detalle en SIGNALS_UI_TABS.md §3:
- **Geometría en píxeles: comprobada vértice a vértice en muestras.** 12 widgets de datos × 6 conjuntos aleatorios sembrados: cada vértice se invierte por las etiquetas de los ejes hasta su dato. La maquetación se comprueba con un invariante (nada fuera del widget, o la región de recorte dentro) en 23 widgets × 3 tamaños.
- **Valores D: revisados por punto de salida.** 125 expresiones salen por 38 puntos; cada uno tiene motivo y prueba en `HANDOFF_REVIEW`, con coincidencia exacta. Se corrigieron dos sobreaproximaciones del clasificador (`REVIEWED_TEXT` 32 → 25) y se retiró un valor muerto. Se añadieron pruebas para el arrastre real de polos, el doble clic y el punto de operación de la ROC.
- **Cobertura de valores: exhaustiva en un alcance finito declarado.** Combinaciones discretas completas (160), cada entero (441, salvo `spin_trs_syms`: 199 de 1901) y pares de clases frontera para los 56 reales.
- **Adecuación de estímulos: fenómeno comprobado; firma docente pendiente.** Las 21 expresiones EN tienen una comprobación de resultado en la salida del motor (SIGNALS_STIMULUS_REVIEW.md). La revisión encontró y corrigió que el FIR de Hamming de la pestaña de filtros no cumplía su plantilla (L de Parks-McClellan = 15, −15,6 dB frente a 40 dB). Ahora usa `design_fir_window_for_template`, con oráculos independientes. **Sin validación regla 11**: no hay ningún ejercicio oficial de diseño por ventanas en el catálogo. *(Cierto a 2026-12-20; después se añadieron casos, ver al final.)*

Residuales cerrados el 2026-12-20 (quinta pasada), detalle en SIGNALS_UI_TABS.md §3:
- **Geometría: los 23 widgets vértice a vértice.** Los 11 que tenían casos fijos (XYCurve, BER, ojo, polos y ceros, Smith, DTMF, balance de enlace, FDM, muestreo, espectrograma por celda y espectro de audio contra numpy) tienen 6 conjuntos sembrados. El recorte se comprueba en ráster con datos fuera de rango. **Defecto corregido:** la cascada BER pintaba BER < 10⁻⁸ fuera del marco y del widget.
- **Valores D: propiedades aleatorizadas** por grupo de punto de salida (300 entradas sembradas por propiedad). Se corrigió el docstring de `nice_ticks`, que no describía los pasos de 2,5 ni el número mínimo de marcas.
- **Cobertura de valores:** `spin_trs_syms` completo (1901), los 8 reales con ≤ 300 valores completos (1009) y ternas de clases frontera (3-way, 3543 ejecuciones).
- **Welch del radar:** el 20,8 % queda demostrado como ponderación de la ventana (PSD = scipy.welch; ∫S df = potencia ponderada de los segmentos; control estacionario < 5 %).
- **FIR por ventanas:** oráculo diferencial con scipy (`firwin`, `kaiserord`). Sigue **sin regla 11**: se buscaron ejercicios oficiales resueltos de diseño por ventanas en los 46 PDF del curso, en GATE 2026 EC y en hojas públicas (EPFL hw8_r, UiO IN3190 week13), y ninguno trae una solución numérica oficial.

Sin residuales de implementación abiertos. Siguen sin establecer: la revisión visual de los informes por un usuario humano (SIGNALS_UI_TABS.md §5), la firma docente de SIGNALS_STIMULUS_REVIEW.md y la validación regla 11 del FIR por ventanas (sin fuente oficial). *(Hoy: el FIR por ventanas tiene casos oficiales parciales desde el 2026-12-22; ver «FIR por ventanas, regla 11» más abajo.)*

### SIG-GAP-04 — Corpus académico y oráculos

La regla 11 reconcilia ES-01…ES-178 con fuentes UPC y corpus global, pero no todas las familias tienen fuentes oficiales abiertas ni todos los oráculos cubren el espacio de parámetros.

**Estado a 2026-12-20 (rama `claude/modest-heisenberg-2ash32`, verificación local, sin CI).** Los cinco puntos tienen artefacto y verificador que falla si algo queda sin clasificar. Esto es cierre **dentro del alcance declarado**, no una demostración de corrección general:

1. **Estado individual por caso:** `docs/labs/SIGNALS_ES_CASE_CATALOGUE.md` (generado por `tools/signals_es_catalogue.py`, verificado por `tests/test_signals_es_case_catalogue.py`). ES-01..ES-178: coincide 143 *(hoy 130, y 12 parciales)*; errata de la fuente (motor correcto) 12; discrepa (defecto del motor) 0; parcial 0; no soportado 0; excluido 21; fuente inaccesible 2 (ES-33, ES-40). ES-30 pasó de parcial a coincide el 2026-12-20 (segunda pasada): el motor emite el aviso con `direct_form_precision.analyze_direct_form_precision` (`IIRDesignResult.direct_form_precision`), una cota de primer orden del error de redondeo de los coeficientes de la forma directa (error regresivo γ_{5n}·|A| de la expansión + sensibilidad de cada polo Σ|δa_k||p|^{M−k}/|A′(p)|). Es un aviso de «puede»: en ES-30 la raíz máxima del polinomio que guarda el motor es ≈ 0,976 (no diverge); el criterio se valida aparte en `tests/test_signals_direct_form_precision.py` (con la plantilla de ES-30 tampoco divergen `numpy.poly` de los polos ni `scipy.signal.butter(output="ba")`; en una rejilla de 150 diseños Butterworth y en 400 conjuntos de polos aleatorios sembrados, no Butterworth, no se escapa ningún caso en que las raíces del polinomio expandido salen del círculo unidad: 54 y 104 casos inestables, todos avisados, con avisos conservadores de más; ejemplo de divergencia real del motor: orden 21, F_p = 0,01, F_a = 0,013; la cota de coeficientes se comprueba con mpmath en 150 + 60 casos). ES-25..ES-40 estaban fuera de la auditoría de la regla 11 hasta el 2026-12-20 y se reescribieron en `tests/test_signals_exam_practice_cases.py`; auditoría: 157 «cumple», 21 excluidas, 0 subpreguntas no soportadas, 3 subpreguntas excluidas.
2. **Fuentes:** inventario de fuentes accesibles e inaccesibles en `SIGNALS_EXAMENES_GLOBAL.md` (UIUC ECE210 HTTP 401, Stanford EE102A tras login SUNet, PDF escaneados de Berkeley/Tohoku/NTU sin capa de texto, Imperial caído, NUS con login de biblioteca). **P3 y P8 no tienen material** (D22: reservadas; se piden los enunciados al usuario, no se inventan): no generan casos ES ni se han revisado. Las respuestas oficiales de ES-01..ES-40 vienen de la tabla de §22 de `SIGNALS_LAB.md`, transcrita del material del usuario (fuera del repositorio); **no se han vuelto a cotejar con los PDF**: el 2026-12-20 se buscó en el contenedor (`find / -iname "*.pdf" -o -iname "*.mp3" -o -iname "*.wav"`) y solo aparecen 13 PDF descargados del corpus global (UIUC ECE313, MIT 6.341/6.003, EPFL, un enunciado de FIR) y sonidos de LibreOffice: ningún material de prácticas o exámenes UPC ni `dm_serie.mp3`. El cotejo queda bloqueado hasta que el usuario aporte ese material.
3. **Bordes por familia:** `docs/labs/SIGNALS_EDGE_MATRIX.md` (generado por `tools/signals_edge_matrix.py`, verificado por `tests/test_signals_edge_matrix.py`): 22 familias × 9 dimensiones = 198 celdas; 82 con prueba, 116 «no aplica» con motivo, 0 sin clasificar. El verificador comprueba en el código (AST) los motivos «sin aleatoriedad» y los genéricos de «ventana», «ber_baja» y «cuantizacion»; esa comprobación destapó cuatro celdas mal clasificadas (modulación sí calcula BER; multirrate, procesos y adaptativo sí usan ventanas), que ahora tienen prueba.
4. **Monte Carlo frente a teoría con IC:** `docs/labs/SIGNALS_MONTE_CARLO_INVENTORY.md` (generado por `tools/signals_monte_carlo_inventory.py`, descubrimiento por AST de las 22 funciones sembradas; verificado por `tests/test_signals_monte_carlo_inventory.py`): teoría 18, teoría parcial 0, no es estimación 4; cada fila delimita su alcance. Oráculos en `tests/test_signals_monte_carlo_theory.py` y `tests/test_signals_monte_carlo_impairments_theory.py`: QAM cuadrada con media distorsionada (exacto por ejes) para mapeo natural e IQ/DC/Rapp sobre QPSK, 16, 64 y 256-QAM, jitter (Gauss-Hermite) y CFO sobre 16 y 256-QAM; malla girada sobre regiones de Voronoi para 16-APSK con IQ/DC/Rapp/jitter/CFO; OFDM: 16QAM-MMSE, sin ecualizar, pilotos LS (QPSK en canal plano y selectivo, 16QAM en canal plano), CP más corto que el canal con oráculo exacto (modelo lineal + fórmula de inversión de Gil-Pelaez) y simulación numpy independiente; CFO: estimador por CP con varianza frente a su teoría de primer orden y reducción 1/K con K bloques; nubes de BPSK, BFSK, QPSK, 8-PSK, 16-QAM y 64-QAM; dither con modelado; calibración con 200 semillas (QPSK, detección binaria) y 100 (OFDM). Cambio de comportamiento: `simulate_ofdm_ber` estima ahora el CFO con ruido por defecto (`cfo_estimation="noisy"`, estimador de trama que suma los CP de todos los símbolos; con solo el primer símbolo la deriva de fase daba BER 0,27 a 15 dB en 60 símbolos); `"noiseless"` conserva la idealización anterior.
5. **Fuente frente a motor:** el catálogo separa «errata de la fuente (motor correcto)» de «discrepa (defecto del motor)». Defectos del motor encontrados y corregidos el 2026-12-20: `design_fir_window_for_template` no devolvía la longitud mínima (Hamming 133 en ES-28; el mínimo es 121); ventanas de Hann/Blackman de L = 2 idénticamente nulas aceptadas; `simulate_monte_carlo_ber` sustituía `num_symbols <= 0` por 500; `AudioDitherQuantizer.quantize` recortaba `bits` en silencio; `generate_arma_process` no normalizaba `b` por `a[0]`; `simulate_diversity_ber` radiaba 2·Es con Alamouti. Segunda pasada: `design_butterworth_iir` perdía el polo real de orden impar cuando salía con parte imaginaria negativa diminuta (orden 13 → `a_poly` de orden 12) y normalizaba la ganancia DC con `sum(b_poly)/sum(a_poly)`, que se cancela a orden alto (cascada SOS de orden 21 con ganancia ~10¹⁰); el modelado de ruido del dither realimentaba el error total (polo en Nyquist, error como paseo aleatorio, ~10⁴·Δ²/12); `simulate_ofdm_ber` aceptaba un CFO fuera del rango del estimador por CP. Además `evaluate_sampling_nyquist` marca ahora el muestreo crítico f_m = 2·f (`critical_tones`, `critical_warning`) manteniendo el convenio del curso (sin aliasing). Cada corrección tiene una mutación que la deshace y que las pruebas detectan.

**Sigue sin demostrar (límites, no éxitos):** 21 casos excluidos y 2 con fuente inaccesible (ES-33, ES-40) y P3/P8 sin material: necesitan material del usuario; respuestas de ES-01..ES-40 sin recotejar con los PDF (no están en el contenedor); las 12 erratas de la fuente no están confirmadas por los autores (no se puede desde aquí); ES-30: el aviso es una cota de primer orden («puede»); con esa plantilla tampoco divergen `numpy.poly` ni `scipy.signal.butter(output="ba")`, así que no hay divergencia que observar; el criterio solo se ha contrastado en los 550 casos nombrados; Monte Carlo: solo el alcance citado en cada fila (p. ej. sin contrastar jitter/CFO sobre QPSK y 64-QAM, 16QAM-OFDM con multitrayecto o CP corto) y la BER con CFO estimado con ruido solo frente a una simulación independiente; la calibración cubre 100-200 semillas, no todas; los motivos «no aplica» no genéricos siguen siendo juicio razonado; cada prueba cubre sus instancias, no el espacio de parámetros; resultados solo locales (CI bloqueada por la facturación de GitHub).

### SIG-GAP-05 — Contratos de datos experimentales y reproducibilidad

El contrato académico transversal exige conservar adquisición y procedencia. Pendiente de verificar homogéneamente en todos los flujos:
- frecuencia de muestreo, duración, número de muestras y cuantización;
- configuración del instrumento/adquisición y calibración cuando proceda;
- semilla, versión del motor, parámetros, datos crudos y procesados;
- incertidumbre/ruido separados de la discrepancia del modelo;
- reproducción exacta de ejecuciones y exportación de datos/gráficas.

**Estado a 2026-12-20 (rama `claude/modest-heisenberg-2ash32`, verificación local, sin CI).** Cerrado **dentro del alcance declarado** con un contrato común y un verificador que falla si algo queda sin clasificar; no es una demostración de reproducibilidad universal:

1. **Registro y reproducción** (`domain/signals/experiment_record.py`): `ExperimentRecord` guarda función, parámetros (codificación exacta con `float.hex`, complejos, tuplas, enumerados y dataclasses del motor), semilla, versión del motor (`academic_core 1.0.0`), digest SHA-256 del código del módulo, digest de entrada (datos crudos) y de salida (datos procesados), adquisición e incertidumbre opcionales. `run_recorded`/`record_result` lo crean; `replay` vuelve a ejecutar y solo declara «reproducido» si el digest de salida coincide bit a bit (fail-closed); avisa si cambian la versión o el código. Solo resuelve nombres públicos de `academic_core.domain.signals` (nada de importar desde un JSON). Una función sembrada llamada con semilla `None` (explícita o por defecto) se rechaza. Las 22 funciones sembradas (descubiertas por AST): misma semilla → digest idéntico y otra semilla → resultado distinto, las 22; registro JSON → `replay` reproducido, 20; las 2 que reciben una función del usuario (`lti.verify_continuous_system_properties`, `parameter_estimation.estimator_mc`) las rechaza el registro (una lambda no se reconstruye desde un fichero).
2. **Adquisición** (`AcquisitionInfo`): fs, N, duración (comprobada contra N/fs), cuantización (bits, fondo de escala, paso 2·FS/2^bits), canales, fuente, instrumento y calibración; se rechaza lo incoherente. `acquisition_for_signal` la obtiene de una `Signal` (fm o eje en segundos).
3. **Incertidumbre frente a discrepancia** (`domain/signals/measurement_uncertainty.py`): `UncertaintyBudget` separa la parte aleatoria (error típico, IC) de la discrepancia del modelo (sesgo, p-valor, «resuelta» solo si p < 1−confianza): muestras i.i.d. (t de Student), recuentos (Wilson + binomial exacta), residuos con σ conocida (χ²). Funciones especiales propias (beta y gamma incompletas por fracciones continuas) contrastadas con SciPy; cobertura del 95 % con 2000 repeticiones; más datos encogen el IC y no el sesgo.
4. **WAV**: defectos corregidos: el escritor subía en silencio cualquier fs < 1000 Hz a 1000 y truncaba las fs fraccionarias (un fichero de 500 Hz se guardaba a 1000 Hz); escribía ×32767 y leía ÷32768 (ganancia ≠ 1 en ida y vuelta); no informaba de la ganancia de normalización ni del recorte; el lector descartaba bits y canales (mezcla a mono silenciosa). Ahora `encode_wav` rechaza la fs que un RIFF no puede guardar, devuelve `WavEncodeReport` (ganancia, pico, muestras saturadas, paso) y escribe un bloque LIST/INFO (ISFT = versión del motor, ICMT = registro JSON); `load_wav_with_acquisition` conserva bits, canales, cada canal, si hubo mezcla, los campos INFO y el registro embebido (que `replay` reproduce desde el fichero). La pestaña de audio muestra bits, canales, ganancia y recorte.
5. **Exportaciones**: CSV con versión del motor, digest SHA-256 de cabecera y filas (`csv_provenance` detecta cualquier edición; sin digest no hay coincidencia) y registro opcional; SVG con versión y registro en `<desc>` (la descripción accesible no se copia: lleva estado vivo de la UI, como las lecturas de cursor, que se refresca al pintar); PNG con texto `Software`, `Title`, `Description` y `ExperimentRecord`. La lógica (digest, líneas, lectura) vive en el motor (`export_provenance_lines`, `export_description`, `csv_provenance`); la UI solo la llama por `SignalsService`. `plot_stochastic`, `plot_stochastic_hist` y `plot_trs_constellation` adjuntan el registro de la llamada sembrada que los produce (reproducido en las pruebas desde el panel real).
6. **UI sin recortes silenciosos de fs**: las gráficas de audio subían su fs a ≥ 1000 Hz (ejes de tiempo y frecuencia erróneos para señales más lentas) y la pestaña de muestreo reproducía la demo de aliasing a max(1000, fs) en vez de la fs mostrada; corregido.
7. **Inventario**: `docs/labs/SIGNALS_DATA_CONTRACT.md` (generado por `tools/signals_data_contract.py`, verificado por `tests/test_signals_data_contract.py`): 30 flujos × 14 campos = 420 celdas; ✔ 174, n/a 246 (con motivo), ✘ 0. Pruebas: `tests/test_signals_experiment_record.py`, `tests/test_signals_data_provenance_io.py`, `tests/test_signals_measurement_uncertainty.py`; mutaciones sobre los tres módulos nuevos detectadas salvo un mutante equivalente en las pruebas citadas (la tolerancia relativa 1e-7 del test binomial, que solo cambia el resultado en empates no exactos por redondeo).

**Sigue sin demostrar (límites, no éxitos):** la reproducción compara digests en este intérprete y plataforma (otra CPU o libm no está probada; se notificaría como «no reproducido»); las gráficas hechas con barridos o con los generadores sembrados de la propia pestaña (OFDM `random.Random(2)`, Wiener `random.Random(11)`, sincronismo `random.Random(6)`, constelación `random.Random(42)` para elegir símbolos) no llevan un registro único: llevan semilla y parámetros en su descripción y su reproducibilidad se prueba construyendo el panel dos veces (todas las gráficas con datos idénticos bit a bit); los IC suponen muestras i.i.d. (sin tamaño efectivo para ruido correlado ni colas pesadas); no hay instrumentos físicos: instrumento y calibración son metadatos declarados, no contrastados con un equipo; el modelo de registro de CircuitsLab (`domain/circuits/lab/model.py`) es paralelo y no se unifica aquí (frontera SIG-GAP-07, otro Lab); resultados solo locales (CI bloqueada por la facturación de GitHub).

### SIG-GAP-06 — Multimedia y estándares

El pipeline DCT/DPCM/LPC está implementado en el alcance descrito, pero no equivale a compatibilidad completa con estándares de producción.

Pendiente/limitación:
- Compensación de movimiento y estándares de vídeo avanzados permanecen fuera del núcleo documentado.
- Delimitar con claridad los formatos, perfiles, tasas, calidad y métricas admitidos para audio, imagen y vídeo.
- Añadir corpus externo de conformidad, pruebas de round-trip y métricas objetivas por perfil.

**Estado a 2026-12-20 (rama `claude/modest-heisenberg-2ash32`, verificación local, sin CI).** Cerrado **dentro del alcance declarado**: seis perfiles delimitados, con lo que queda fuera rechazado con `SignalsError`. No equivale a compatibilidad con estándares de producción (ver límites).

1. **JPEG baseline real** (`domain/signals/jpeg_baseline.py`). Antes, «tipo JPEG» era DCT más una cuantización y una tasa estimada, sin fichero. Ahora `compress_image_grayscale` escribe un fichero JFIF baseline en gris de 8 bits con este contenido:
   - DQT en zigzag, SOF0, DHT con las tablas del anexo K.3 y SOS;
   - inserción de bytes 0x00 tras 0xFF y relleno a 1;
   - la reconstrucción y la PSNR salen de **decodificar ese fichero**.

   `decode_jpeg_gray` acepta SOF0/SOF1 de 8 bits con una componente, cualquier DHT, y DRI/RSTn. Rechaza el resto: progresivo, sin pérdidas, aritmético, varias componentes, tablas de 16 bits, DNL y flujos truncados o malformados.

   **Defectos corregidos:**
   - la tabla de cuantización difería de libjpeg en 34 de las 100 calidades (escalado en coma flotante en vez de la regla entera IJG);
   - la cuantización usaba `round()` de Python (empates al par) en vez del redondeo con empates alejados de cero;
   - el residuo de la DCT en coma flotante convertía empates exactos en no empates: un bloque plano de 129 da DC = 7,999999999999998 en vez de 8. libjpeg (vía Pillow) decodifica ese bloque como 130 y el motor daba 128; ahora el motor da 130, igual que libjpeg.
2. **Regla 11 — Wallace 1992**, «The JPEG Still Picture Compression Standard», figura 10 y §7.3. El motor resuelve los 8 casos; la prueba transcribe el bloque y las respuestas.
   - Coinciden 8 de 8, 2 de ellos con tolerancia documentada: DCT ±0,05 por la impresión a un decimal, reconstrucción ±1 porque la IDCT no es única (T.81 A.3.3). Los 31 bits del flujo coinciden exactamente.
   - **Errata de la fuente:** la figura 10(d) imprime 0 en (4,1), pero su (b) da −7,1 y su (c) da Q = 14: −0,506 se redondea a −1 por la ecuación (3) del propio artículo. SciPy confirma el valor exacto, −7,0816. (e) arrastra la misma errata.
   - La tabla con fuente, respuesta oficial, respuesta del motor y estado está en `SIGNALS_MEDIA_PROFILES.md` §4. El motor genera sus respuestas al escribir el documento.
3. **Corpus externo de conformidad con libjpeg** (Pillow 13.0.0), una implementación independiente:
   - los ficheros del motor se decodifican en libjpeg a ±1 nivel (calidades 1, 10, 50, 75, 95 y 100);
   - los ficheros de libjpeg se decodifican en el motor a ±1 nivel: calidades 5, 50, 60, 75, 90 y 100, tablas de Huffman estándar y optimizadas, marcadores de reinicio por bloques y por filas;
   - las tablas de cuantización son idénticas a las de libjpeg en las 100 calidades;
   - las tablas del anexo K son idénticas a las DHT que escribe libjpeg;
   - imágenes: sintéticas y cinco reales de scikit-image 0.26.0 (camera, moon, coins, text, page; recortes de 96×96).
4. **Compensación de movimiento** (`domain/signals/motion_compensation.py`). Búsqueda completa por bloques con vectores enteros, SAD, réplica de borde y desempate determinista. `compress_video_dct(..., motion_search=R)` la usa sobre el frame reconstruido y suma la entropía de los vectores a la tasa. Con `motion_search=0` se conserva la DPCM histórica.
   - Evidencia: traslaciones sintéticas con vector exacto, una búsqueda exhaustiva independiente en NumPy, y en contenido en movimiento menos bytes que DPCM sin perder PSNR.
   - La frontera FR-VIDEO se ha reescrito para MPEG/H.26x (medio píxel, frames B, flujo de bits).
5. **Métricas objetivas** (`domain/signals/media_quality_metrics.py`):
   - SSIM de Wang 2004: gaussiana 11×11 con σ = 1,5, coincide con scikit-image a 1e-9 en 6 casos;
   - SNR segmental: tramas limitadas a [−10, 35] dB, contrastada con NumPy;
   - PSNR de 8 bits;
   - bits por píxel y bits por muestra.
6. **Perfiles** (`domain/signals/media_profiles.py`, `docs/labs/SIGNALS_MEDIA_PROFILES.md`): `image.jpeg-baseline-gray8`, `video.dct-dpcm-gray`, `video.dct-mc-gray`, `audio.dct-topk`, `speech.lpc` y `audio.wav-pcm`. Cada perfil indica formato, parámetros y rangos, significado de la tasa (bytes reales o estimación), métricas, conformidad y rechazos.
   - Matriz perfil × 5 dimensiones: 30 celdas, ✔ 26, n/a 4 (con motivo), ✘ 0.
   - 33 nombres públicos descubiertos por AST, todos con pruebas.
   - Verificador: `tests/test_signals_media_profiles_inventory.py`, que incluye pruebas de no vacuidad y un motor deliberadamente erróneo que debe fallar.
   - Validaciones añadidas: LPC y DCT de audio rechazan muestras no finitas y órdenes o tramas no enteros; el lector WAV convierte en `SignalsError` lo que está fuera del PCM entero (float de formato 3, cabeceras rotas), donde antes escapaba un `wave.Error`.
   - Oráculos: LPC contra `scipy.linalg.solve_toeplitz`; DCT de audio contra `scipy.fft.dct(norm="ortho")` y Parseval.
7. **Pruebas**:
   - `tests/test_signals_jpeg_baseline.py`
   - `tests/test_signals_motion_compensation.py`
   - `tests/test_signals_media_quality_metrics.py`
   - `tests/test_signals_media_profiles.py`
   - `tests/test_signals_media_profiles_inventory.py`

   Junto con las 5 pruebas previas de `test_signals_media_compression.py` suman 149 pruebas, todas pasan. Mutaciones: 13 sobre los módulos nuevos y modificados; 12 detectadas y 1 equivalente (quitar el corte anticipado del SAD no cambia el resultado). Ítem X-06 en el gate. Oráculos fijados en `requirements-test-oracles.txt` (pillow, scikit-image). Suite local de SignalsLab: 3398 pruebas, 0 fallos, 0 errores, 3 omitidas. Gate: CERTIFICADO.

**Sigue sin demostrar (límites, no éxitos):**
- No están los flujos de conformidad de ITU-T T.83 / ISO/IEC 10918-2. El contraste es con libjpeg, que es una implementación independiente pero no la norma de ensayo.
- La reconstrucción coincide a ±1 nivel, no bit a bit, porque la IDCT es de coma flotante.
- Imagen en color, progresivo, sin pérdidas, jerárquico, aritmético y 12 bits: rechazados, no implementados.
- Vídeo: no hay flujo de bits (`estimated_bytes` es una cota de entropía de orden 0). No hay medio píxel, frames B, varias referencias ni MPEG/H.26x/HEVC/AV1.
- Audio DCT y LPC: no cuantizan, así que la tasa es un recuento de coeficientes. No hay códecs perceptuales ni de voz normalizados, ni métricas perceptuales (PESQ, VMAF).
- La errata de Wallace no está confirmada por el autor.
- Cada prueba cubre sus instancias, no todo el espacio de parámetros.
- Resultados solo locales: la CI está bloqueada por la facturación de GitHub.

### SIG-GAP-07 — Fronteras con otros Labs

La arquitectura documenta ownership compartido y varias convergencias ya realizadas; queda verificar que no reaparezcan duplicidades:
- RF, líneas, Smith, parámetros S y Touchstone pertenecen a CircuitsLab; Signals debe consumir la API canónica, no mantener otro solver RF paralelo.
- Q, pulsos, BER y geometrías de constelación usan el motor común de comunicaciones; `trs_digital.py` debe mantenerse como adaptador donde corresponda.
- Friis/ruido/presupuesto de enlace debe tener contrato canónico y ownership resuelto con Circuits/Aerospace.
- Punto fijo y cuantización deben compartir convenciones con Digital Design para coeficientes y hardware, sin duplicar el motor.
- Mantener la separación entre TRS 230918 (procesos, detección, estimación, Wiener y adaptativo) y módulos de comunicaciones históricamente llamados TRS.

**Estado a 2026-12-20 (rama `claude/modest-heisenberg-2ash32`, verificación local, sin CI).** Cerrado **dentro de SignalsLab**: los cálculos frontera de Signals delegan en el motor canónico o están clasificados como propios con motivo y validación independiente. Las duplicidades de **otros Labs** no se unifican (ver límites). Inventario generado: [SIGNALS_LAB_BOUNDARIES.md](SIGNALS_LAB_BOUNDARIES.md).

1. **RF → CircuitsLab (`circuits.rf`, `circuits.touchstone`).**
   - `transmission_lines` delega:
     - λ y β en `rf.primitives`;
     - Γ y Zin en `rf.lines`, con cargas abierta y corta etiquetadas;
     - la rotación y la normalización en `rf.smith`;
     - VSWR, RL, IL y ML en `rf.margins`;
     - el stub simple en `rf.matching`, conservando el orden histórico.
   - `s_parameters.s_matrix_stub` y `touchstone_io.simulate_stub_matched_network` resuelven el stub y la línea con `rf.lines`. `SMatrix` toma K de `rf.margins.rollett_stability`.
   - **Centinelas silenciosos eliminados:**
     - VSWR 999 → ∞ para |Γ| = 1 y nan para |Γ| > 1;
     - RL 120 dB → ∞; RL 0 → negativa;
     - ML 40 dB → ∞ o nan;
     - Zin de 1e9 Ω → polo real o `ZeroDivisionError` si es singular;
     - Γ = 1 para ZL = −Z0 → error;
     - K = 999 → nan;
     - stubs con ±1e9 S/Ω → S exacta en los polos;
     - doble stub con y = 1e9 → carga en cortocircuito no adaptable.
   - **Rechazos nuevos:**
     - α < 0, que antes se tomaba como 0;
     - atenuación negativa en los atenuadores, que antes daba el atenuador de 0 dB;
     - separación del doble stub múltiplo de λ/2, donde sin θ = 0;
     - topología o tipo de stub desconocidos;
     - `n_points` < 2, que antes se forzaba a 2.
   - Siguen siendo **propios**, con comprobación independiente: el doble stub (`rf.matching` no tiene forma cerrada; se comprueba que la admitancia final es 1) y el diseño de atenuadores T y π (análisis de circuito: adaptación y atenuación).
2. **Friis, ruido y enlace → contrato canónico satcom (AerospaceLab, SIGNALS_LAB §38).**
   - `trs_noise_link` delega:
     - la cascada en `satcom.noise.friis_temperature`;
     - la FSPL exacta en `satcom.link.fspl_db` (la fórmula con 32.44 se desviaba 0,0078 dB);
     - EIRP, Prx y G/T en un `LinkLeg` canónico;
     - kTB en `noise_power_w`;
     - `BOLTZMANN_K` en `satcom.constants`.
   - Las etapas sin ruido (Te = 0) se pliegan de forma exacta, y su contribución es −∞ (antes −120 dB).
   - Hereda los rechazos del canónico: más de 8 etapas ruidosas, pérdidas negativas y Tsys ≤ 0.
   - Contraste a tres bandas en 4 cadenas: Signals, satcom y `rf_sistemas.calc_ruido_rf` de CircuitsLab, que no se modifica.
   - **Hallazgo para AerospaceLab:** el docstring de `satcom.link.g_over_t_dbk` dice Grx − Lrx − 10·log Tsys, pero el código no resta Lrx. Signals usa el valor del código, que coincide con su valor histórico. Queda registrado, no corregido: es otro Lab.
3. **Comunicaciones → `circuits.comms`.**
   - La Q gaussiana tiene un único motor: el nuevo módulo neutral `gaussian_q`, que delega en `comms.metrics.q_function`. `trs_digital.q_func` es su reexportación.
   - `signal_detection` (TRS 230918) ya no importa `trs_digital`.
   - La BER equivalente del ojo usa esa Q (antes `math.erfc` propia).
   - Las constelaciones BPSK/QPSK/16QAM de OFDM, la 256QAM y la tabla Gray salen de `comms.constellation`. El adaptador conserva etiquetas y orden históricos, y QPSK cambia en 1 ulp.
   - Una γ de APSK fuera de [1,5; 4] se rechaza (antes se recortaba en silencio).
4. **Punto fijo, compartido con DigitalLab.**
   - `biquad_sos.FixedPointQuantizer` delega en `fixed_point_dsp.quantize_fixed_point`, con empates al par. Antes recortaba `bits` fuera de [4, 32] y aceptaba modos de desbordamiento desconocidos; ahora los rechaza.
   - `FIXED_POINT_CONVENTIONS` documenta el contrato: complemento a dos, Q(B−F).F, redondeos, desbordamientos, crecimiento del acumulador y ruido Δ²/12.
   - Un escaneo AST comprueba que el dominio no tiene un segundo motor Q.
5. **Separación TRS 230918 ↔ comunicaciones.**
   - Una matriz de importaciones generada comprueba los 5 módulos TRS 230918 y los 12 de comunicaciones.
   - Hay una única excepción documentada: `mimo_communications` usa `symmetric_eigen_decomposition`, una utilidad de álgebra lineal.
6. **Verificador.** `tools/signals_lab_boundaries.py` genera el inventario y `tests/test_signals_lab_boundaries_inventory.py` lo verifica, con pruebas de no vacuidad.
   - Inventario: 71 nombres públicos frontera, descubiertos por AST, de los que 40 son DELEGA, 16 PROPIO y 15 DATOS.
   - Cada DELEGA se comprueba con un análisis AST transitivo que atraviesa auxiliares, imports locales y reexportaciones.
   - Todos los nombres tienen al menos una prueba que los referencia.
   - Busca huellas de reimplementación (`erfc`, 32.44, literal de Boltzmann, centinelas 1e9 y 999) en el código de todo el dominio Signals, sin cadenas ni comentarios. Resultado: 0.
7. **Pruebas.** `tests/test_signals_lab_boundaries.py` cubre las tres comprobaciones siguientes:
   - adaptador frente a llamada canónica directa;
   - adaptador frente a forma cerrada escrita en la prueba, sobre cargas generadas con semilla;
   - regresiones de cada centinela y rechazo.

   Mutaciones: 10. Al principio sobrevivieron 2: el orden histórico de QPSK, que la prueba leía de la propia tabla, y el empate al par, que las muestras aleatorias nunca tocaban. Se añadieron pruebas independientes y ahora se detectan las 10. Pruebas de frontera y verificador: 53 (48 + 5), todas pasan. Ítem X-07 en el gate; FR-RF y FR-COMMS actualizados. Suite local de SignalsLab (`pytest tests -k "test_signals or test_circuits_trs2"`): 3451 pruebas, 0 fallos, 0 errores, 3 omitidas (2158 s). Gate: CERTIFICADO. Fuera de la suite, `test_e04_explainable_engineering_deep.py::test_e04_z03_security_and_layering` falla antes y después de este cambio porque busca `circuits/dsp/dft.py`, que ya no existe en HEAD (separación S-3); no se toca.

**Ampliación 2026-12-20 (misma rama, verificación local, sin CI). Límites anteriores tratados, incluidos otros Labs por decisión del usuario.**

1. **AE-1, G/T de satcom.**
   - Se corrige el código, no el docstring, porque la especificación del módulo y la de la función dicen G/T = Grx − Lrx − 10·log10 Tsys. `satcom.link.g_over_t_dbk` resta ahora Lrx.
   - `tests/test_satcom_friis_gt_contract.py` pasa por el motor el ejemplo de AE-1 en `PENDIENTES_MOTOR_REDISENO_UI.md`: C/N0 = 94,21 / 91,21 / 84,21 dBHz con Lrx = 0 / 3 / 10 dB.
2. **AE-12, cascada única.**
   - Nuevo `satcom.noise.friis_noise_factor`, para 1..64 etapas, con F ≥ 1 y G > 0. Lo usan `rf_sistemas.calc_ruido_rf` (CircuitsLab, antes Friis en float) y `trs_noise_link.compute_friis_cascade`. El límite pasa de 8 etapas ruidosas a 64.
   - FSPL única en `satcom.link.free_space_path_loss_db`, que usan `fspl_db`, `link_problems` y `link_diagram`.
   - `link_problems` deja de usar `math.comb`; ahora usa un binomial entero exacto. Eso arregla p5037 y p5038 de `test_f8p5_satcom`, que fallaban en HEAD.
3. **Corrección de la cita anterior.** `execution/linkbudget.py` y `orbital/system_model.py` **no** son duplicados:
   - el primero es una traza E0 de `statement_link_budget`, con un segundo camino de comprobación deliberado;
   - el segundo solo consume el margen de enlace.
   - El verificador lo registra con su huella de código.
4. **RF.**
   - El doble stub delega en `circuits.rf_lineas.calc_doble_stub`, que ya existía; la cita anterior decía que no había forma cerrada.
     - La separación se toma mod λ/2.
     - λ/4 y los múltiplos de λ/2 se rechazan.
   - Los atenuadores T y π delegan en el nuevo motor canónico `circuits.rf.attenuators.resistive_pad`, Decimal con un límite exacto en 0 dB.
   - La sección de línea delega en `rf.networks.line_abcd`.
5. **Barrido del stub.**
   - Ahora es una red real de dos puertas: stub, línea y la S generalizada de Kurokawa (`rf.sparams.abcd_to_s_generalized` / `s_generalized_to_abcd`), con referencias Z0 | Z_L.
   - Se validó contra Frickey (1994), contra `abcd_to_s` con referencias iguales y con la ida y vuelta.
   - `SMatrix` lleva `z0_port2` y `renormalized()`.
   - La exportación Touchstone renormaliza a R_ref. Antes etiquetaba mal las matrices de referencia mixta.
6. **Precisión float ↔ Decimal.**
   - La entrada es exacta, `Decimal(float)`. Antes era `Decimal(repr)`, que movía la entrada hasta 0,5 ulp y que, amplificado por el número de condición, daba 436 ulp en Q y 453 ulp en Zin.
   - `tests/test_signals_boundary_precision.py` mide ≤ 1 ulp frente a mpmath a 80 dígitos, en 400 entradas sembradas por operación: Γ, VSWR/RL/ML, Zin, FSPL, Friis y Q en [0, 30]. Incluye la VSWR mal condicionada.
   - `UNIT_GAMMA_TOL` baja de 1e-12 a 8ε, porque antes informaba como ∞ VSWR finitas de hasta unos 2e12.
7. **Punto fijo.**
   - Hay oráculos independientes en `tests/test_signals_fixed_point_oracles.py`: Fraction exacta, casts de numpy int8/16/32 e `iinfo`, patrón de bits con `int.to_bytes`, `numpy.clip` y `numpy.convolve` int64.
   - Encontraron dos defectos, ya corregidos:
     - `nearest_away` usaba floor(v + 0.5) en float: −0,49999999999999994 daba −1, y 4503599627370495,5 en Q.1 daba un código erróneo;
     - NaN e ±inf no se rechazaban.
   - El redondeo es ahora exacto, con Fraction.
8. **Verificador.**
   - Cada DELEGA debe justificar, con motivo, toda llamada math/cmath/numpy no trivial de su cuerpo directo. Hay 6 justificadas: conversión dB→Np, guarda del doble stub, geometría APSK y σ del ojo.
   - Huellas nuevas en los módulos frontera: `Decimal(repr/str)`, Γ propia, √(1 − |Γ|²) y tan/cosh/sinh de línea. La serialización Touchstone está permitida con motivo.
   - Los otros Labs se verifican con huella de código obligatoria.
   - La prueba de no vacuidad detectó una regex de Γ que no podía coincidir, y se corrigió.
   - Inventario: 71 nombres, de los que 43 son DELEGA, 13 PROPIO y 15 DATOS. Problemas: 0.
9. **Mutaciones.** Se probaron 27 mutantes efectivos sobre el código nuevo o cambiado (un 28.º no cambiaba el fichero y no cuenta). Se detectan 25.
   - Uno de los que sobrevivieron al principio, el producto de ganancias de Friis, no tenía prueba. Se añadió y ahora se detecta.
   - Quedan 2 mutantes **equivalentes** sin detectar:
     - `min` → `max` en `_binomial`, porque C(n, k) = C(n, n − k);
     - 2√R → √R en las ondas, porque el factor común 1/2 se cancela en S = b/a.
   - El mutante que quita √R sí se detecta.

**Ampliación 2, 2026-12-21 (misma rama, verificación local, sin CI). Límites de la ampliación anterior tratados uno a uno.**

1. **Cota ≤ 1 ulp.** Se pasa de medida a demostración donde la forma lo permite. Está en `docs/labs/SIGNALS_FLOAT_DECIMAL_BOUND.md`.
   - **Hipótesis H1-H3:** la aritmética Decimal redondea correctamente a 50 dígitos, sin desbordamiento, y las conversiones son exactas o correctamente redondeadas. `tests/test_signals_float_bound_premises.py` las comprueba mecánicamente: contexto, rango de exponentes, número de etapas, formas sin resta, aritmética de las cotas e independencia del contexto Decimal global.
   - **Teorema F (Friis).**
     - Nuevo `satcom.noise.friis_excess_terms`, en forma de exceso: F = 1 + Σ E_i/ΠG, sin cancelación.
     - F, Te y la ganancia total salen con error ≤ (½ + 1.2·10⁻³⁰) ulp para toda entrada válida de hasta 64 etapas.
     - Antes, Te = t0·(F − 1) cancelaba con F ≈ 1.
   - **Teorema V (VSWR desde la carga).**
     - Nuevo `rf.margins.vswr_from_load`, que calcula (|z + 1| + |z − 1|)²/(4x). Error ≤ (½ + 10⁻³²) ulp para todo Re z > 0.
     - La clasificación es exacta por el signo de Re z: si Re z = 0, entonces |Γ| = 1 y la VSWR es ∞.
     - `load_reflection_summary` la usa y ya no tiene banda de tolerancia: z = 10⁻³⁰ + 0,3j da 1,09·10³⁰, antes ∞.
   - **Sigue medido, no demostrado:** Γ por componentes, Zin, RL/ML/IL, FSPL, Q, RC/RRC, BER y la VSWR desde un Γ en float. Se añaden casos adversos.
   - **Banda de 8ε de `calculate_vswr(Γ)`.** Queda documentada como política: un Γ en float ya viene redondeado.
2. **trs_digital.**
   - Entrada exacta `Decimal(float)` en RC, RRC, `compute_ber` y la eficiencia de Shannon.
   - α fuera de [0, 1] y t/T no finitos se rechazan; antes α se recortaba en silencio.
   - **Defecto encontrado y corregido.** `shannon_spectral_efficiency` era un punto fijo amortiguado que se paraba con |Δη| < 1e-5 o a las 15 iteraciones. Daba un error del 0,1 % a 10 dB, del 34 % a −1 dB y del 451 % a −1,5 dB.
     - Ahora usa Newton en Decimal sobre la g convexa, con el log2 y el ln 2 de comms, y falla cerrado si no converge.
     - Frente a la forma cerrada con Lambert W₋₁ (mpmath, oráculo independiente) da ≤ 1 ulp en 408 puntos.
   - Las cuatro funciones entran en el inventario de fronteras como DELEGA.
3. **Punto fijo.**
   - **Contraste con un segundo motor del proyecto.** `tests/test_signals_fixed_point_gate_level.py` construye el cuantizador como circuito de puertas, con desplazamiento, guarda/sticky/LSB, incrementador y saturación o envoltura. Lo simula el motor digital `circuits.digital` y se compara con todas las 2^W entradas: W = 8 con s = 1..3 y 3 a 4 anchos de salida, y W = 10; 4 redondeos × 2 modos de desbordamiento.
   - **Enumeración exhaustiva en alcance finito** (`test_signals_fixed_point_oracles.py`): todos los enteros de 12 bits con desplazamientos 1-6; formatos B = 2..8 y F = 0..B en una rejilla de 2^(B+5) valores; × 4 redondeos × 2 modos.
4. **Regla 11 en RF** (`tests/test_signals_rf_official_validation.py`). El motor resuelve y la prueba solo transcribe y compara.
   - **Atenuador en T de 20 dB en 75 Ω** (Steer, *Fundamentals of Microwave and RF Design*, §9.4, Ej. 1). Coinciden 61,4 Ω y 15,2 Ω.
   - **T de 10 dB en 50 Ω** (Lessons in Electric Circuits). Coinciden 25,97 y 35,14.
   - **Renormalización 50 → 75 Ω** (Steer, *Networks*, §2.4, Ej. 2). Coincide S11 = −0,18.
     - **Discrepancia:** el libro da S21 = 0,3036 y el motor 0,30477.
     - La matriz intermedia del libro es la adjunta: omite 1/det = 1/0,996. A mano, 0,96·0,3162/0,996 = 0,30477.
     - Se registra como errata de la fuente con xfail estricto; no se ajusta.
   - **Excluidos con motivo:** un ejemplo con respuesta simbólica, y la tabla π de LEC, que solo está en imagen.
   - **Recuento:** 6 casos, 3 coinciden, 1 no coincide (errata de la fuente) y 2 excluidos. El π no tiene caso oficial.
5. **Pantalla Balance de enlace** (`tests/test_satcom_maqueta_link_budget.py`).
   - Ejecuta con Playwright la maqueta `docs/ux/maqueta/proto.html` y pasa sus datos de enlace por el motor satcom.
   - Compara G/T, C/N0, Eb/N0, Prx y el total del transpondedor con tolerancia 1e-5 dB.
   - Coinciden tras AE-1. Al revertir AE-1, la prueba falla.
6. **Verificador de fronteras** (`tools/signals_lab_boundaries.py`).
   - **Auxiliares privados.** Las llamadas math/cmath/numpy se buscan también en los auxiliares privados transitivos del mismo módulo. Eso destapó `cmath.exp` en la trayectoria de dibujo del stub simple, ahora justificada.
   - **Operadores aritméticos.** Se cuentan por nombre DELEGA frente a `OPERADORES_REVISADOS`, con un motivo por nombre. Es un detector de cambios con revisión, no una prueba de corrección.
   - **Delegación dinámica.** Cada DELEGA, 47 en total, ejecuta un ejemplo bajo `sys.setprofile`, con las cachés vaciadas, y debe pasar por las funciones canónicas declaradas: 71 destinos en total.
   - **Defectos encontrados al revisar los operadores:**
     - `abcd_to_s` tenía una guarda float previa que rechazaba redes no singulares por cancelación (A = 1e16, B/Z0 = 1, D = −1e16). Ahora decide el motor con el denominador exacto.
     - En `compute_link_budget`, Te = T0·(10^(NF/10) − 1) cancelaba para NF pequeña. Ahora se usa `expm1`, con error < 1e-14 relativo frente a mpmath.
     - La Γ de Kurokawa propia del barrido con puerta cortada pasa a `rf.sparams.power_waves`.
   - **Inventario:** 75 nombres, de los que 47 son DELEGA, 13 PROPIO y 15 DATOS. Problemas: 0.
7. **Mutaciones.** 18 mutantes efectivos sobre el código nuevo o cambiado:
   - expm1, Γ de Kurokawa, Friis en exceso, ramas de `vswr_from_load`, clasificación por Re z, rango de α, conversiones exactas de RC y BER, tolerancia y umbral de Shannon;
   - 4 mutantes del redondeo de `_round_shift`, contra la prueba a nivel de puertas.
   - **Resultado:** al principio sobrevivieron 5. Cuatro eran huecos de prueba (la Γ de puerta cortada ×2, el rechazo de exceso negativo y la rama x = 0 de `vswr_from_load`); se añadieron pruebas y ahora se detectan.
   - **Queda 1 equivalente:** α ≤ 1.5 en `_pulse_args`, porque `comms.pulse` también rechaza α > 1 con `ControlError`, que es un `ValueError`.

**Ampliación 3, 2026-12-21 (misma rama, verificación local, sin CI). Precisión y banda de 8ε.**

1. **Redondeo correcto certificado por llamada (Teorema C, `SIGNALS_FLOAT_DECIMAL_BOUND.md` §6).** Cada salida es el double más próximo al valor exacto (≤ ½ ulp, empates al par), con las entradas leídas como racionales exactos. Se pasa así de «≤ 1 ulp medido» a demostrado por llamada.
   - **Núcleo nuevo.**
     - `circuits/certified/rigorous_interval.py`: intervalos de extremos racionales, con exp/ln/log10 de Decimal correctamente redondeados, raíz con `isqrt`, π de Machin, sen/cos/sinc, expm1 y Q (serie y fracción continua de Laplace), con errores acotados por inducción.
     - `circuits/certified/correct_rounding.py`: RN entero puro y bucle de Ziv de 30 a 1000 dígitos, que falla cerrado con `CertificationError`.
   - **Evaluadores canónicos nuevos:** `circuits/certified/rf_lines.py`, `circuits/certified/comms_metrics.py` y `circuits/certified/satcom_link.py`.
   - **Adaptadores cubiertos:**
     - RF: Γ por componentes, |Γ|, VSWR (desde Γ y desde la carga), RL/ML/IL, Zin, Γ(d), γ = α + jβ, λ y normalización;
     - FSPL; Friis (F, NF, Te, G, G_dB y contribuciones) y `StageNoise`;
     - Q (x de cualquier signo), RC/RRC, BER (BPSK/QPSK/BFSK/8-PSK/16/64/256-QAM), Es/N0 y Shannon.
   - El motor Decimal se sigue llamando, para el dominio, el estado y el contrato de delegación; el valor devuelto es el certificado.
2. **dB → lineal dentro de la garantía.** Las entradas dB entran como 10^(dB/10) exacto, no como el float `10.0 ** (dB/10)`.
   - En QAM, las constantes float 0.8 y 2.0/7.0 pasan a ser las exactas 4/5 y 2/7.
   - La suma de ganancias en dB de Friis es exacta.
   - La decisión de atenuador pasivo compara |NF − L| < 1e-3 de forma exacta (el literal leído como su valor binario), no con una resta float, que podía cambiar en el borde.
3. **Sin banda de 8ε.** `UNIT_GAMMA_TOL` se retira; |Γ|² se calcula como racional exacto: |Γ|² = 1 da VSWR y ML = ∞, y |Γ|² > 1 da NaN.
   - **Cambio de comportamiento:** un Γ escrito en decimal ya viene redondeado. 0.6 + 0.8j tiene |Γ|² = 1 + 4.4·10⁻¹⁷ exacto: es una carga activa y da NaN (antes ∞ dentro de la banda).
   - La reflexión total se expresa desde la carga, donde Re Z_L = 0 es exacto. Funciones nuevas `calculate_vswr_from_load` y `calculate_return_loss_db_from_load`.
   - Las usan el stub simple (`vswr_unmatched`), `SignalsService.trs_rf_reflection` y la pestaña de stub (nuevo `return_loss_db_from_load` del servicio), para que una carga reactiva dé ∞ y 0 dB aunque su Γ redondeado no tenga módulo 1.
4. **Pruebas.**
   - `tests/test_signals_certified_rounding.py` (32 pruebas):
     - RN contra la división int/int de CPython (20 000 racionales, empates, desbordamiento);
     - las enclosures contra mpmath, también a 27 bits con intervalos anchos;
     - igualdad bit a bit de los 13 grupos de adaptadores con un oráculo mpmath de 120 dígitos redondeado por `Fraction`;
     - casos exactos (nodos de RC, ceros de RRC, carga adaptada, Zin reactiva con Re = 0,0 exacto, 10^k);
     - esquinas (|Γ| = 1 − 2⁻⁵³, junto a las singularidades de RC/RRC, NF = 10⁻¹², umbral de Shannon);
     - fallo cerrado;
     - prueba diferencial motor ↔ certificado ≤ 1 ulp.
   - `tests/test_signals_boundary_precision.py` pasa a ½ ulp, con oráculos de la definición exacta.
   - `tests/test_signals_float_bound_premises.py` suma las premisas H4-H6 y comprueba que los adaptadores terminan en los evaluadores certificados.
5. **Mutaciones** (detalle en `SIGNALS_FLOAT_DECIMAL_BOUND.md` §6).
   - Núcleo: 18 de 23 detectados.
     - Los 5 supervivientes desplazan un extremo diádico o un radio en 2^−bits, que absorbe la holgura de la cota de la serie, o son una guarda redundante.
     - Las pruebas de contención a baja precisión mataron 8 de los 13 que sobrevivían al principio.
   - Fórmulas: 15 de 23 efectivos detectados. Los 8 supervivientes son equivalentes (formas algebraicas iguales, atajos que la certificación cubre, guardas de precisión, un mín(½, ·) que nunca actúa).
6. **Verificador.**
   - Inventario de 77 nombres, de los que 49 son DELEGA (2 nuevos). Problemas: 0.
   - La delegación dinámica exige ahora también el evaluador certificado como destino.
   - Se retiran la aritmética local de α (dB → Np) y los operadores de las bandas.
7. **Ejecución (local, 2026-12-21, commit `5bb070f`).**
   - `QT_QPA_PLATFORM=offscreen python -m pytest tests -k "test_signals or test_circuits_trs2" -q -p no:cacheprovider --junitxml=…`: 3712 pruebas, 0 fallos, 0 errores, 5 omitidas (2691 s).
   - `python tools/signals_lab_boundaries.py --write`: 77 nombres, 0 problemas.
   - `python tools/signals_cert_gate.py`: «SignalsLab CERTIFICADO en esta estructura».
   - `ruff check --select F` sobre los ficheros cambiados: sin avisos.
   - No se volvieron a ejecutar las suites de Aero y Circuits.
   - **Coste medido** (una ejecución, misma máquina, antes → después):
     - curvas BER de 6 esquemas × 121 puntos: 0,39 s → 1,71 s;
     - diagrama de ojo RC: 0,02 s → 0,1 s;
     - Shannon en 64 puntos: 0,13 s → 0,16 s;
     - stub simple: 2 ms.

**Ampliación 4, 2026-12-21 (misma rama, verificación local, sin CI). Lo que la ampliación 3 dejó sin certificar.**

1. **Redondeo correcto certificado también en** (fórmulas en `SIGNALS_FLOAT_DECIMAL_BOUND.md` §6):
   - el ángulo de Γ y el ancho de banda relativo;
   - el balance de enlace completo y su cascada de niveles; la viabilidad es el signo del margen exacto;
   - S ↔ ABCD/Z/Y, cascadas, renormalización con referencias complejas, Δ y K de Rollett, con un único redondeo de extremo a extremo;
   - línea, stub, barrido del stub y atenuadores;
   - distancias, longitudes, susceptancias y admitancias del stub simple y del doble.
2. **Bandas retiradas** (cambian resultados en el borde):
   - «ya adaptada» era |Γ| < 1e-5; ahora es Z_L = Z0;
   - «no pasiva» era Re Z_L ≤ 1e-9; ahora es Re Z_L ≤ 0;
   - separación del doble stub: era sen² ≤ 1e-9; ahora sólo se rechazan los múltiplos exactos de λ/2 (λ/4 lo sigue rechazando el motor).
3. **Defectos encontrados y corregidos.**
   - **Stub simple, motor `rf.matching`:** con Re y_L = |y_L|² (paralelo, r = 1) o su dual en serie se perdía la solución d = λ/4 (tan βd = ∞), y sólo salía una de las dos.
   - **`rf.networks.abcd_to_y` e `y_to_abcd`:** pasaban por Z y rechazaban cualquier elemento serie, que sí tiene matriz Y y ABCD.
   - **Doble stub en g_L = 1/sen²(βd) exacto** (25 Ω con 3λ/8): el motor de 50 dígitos lo daba por no adaptable. Lo decide el evaluador exacto; `calc_doble_stub`, usado directamente, sigue igual.
   - **Regresión de la ampliación 3:** los evaluadores estaban dentro de `circuits/rf`, `comms`, `satcom` y `math`, y `test_f8p3_rf.py` prohíbe ahí `float` y `math`. Fallaba desde `5bb070f` y no se vio porque no se ejecutó la suite de Circuits. Ahora viven en `circuits/certified`.
4. **Pruebas.** `tests/test_signals_certified_two_port.py`: igualdad bit a bit con mpmath, con otra fórmula cuando es posible (S ↔ Z matricial de Kurokawa, cuadrática en tan βd), casos exactos y fronteras.
5. **Mutaciones.** 45 mutantes, 41 detectados. Dos supervivientes quitan un sumando del error acotado de la serie de atan, que la holgura absorbe; los otros dos quitan atajos que la certificación cubre.
6. **Coste** (una ejecución, antes de la ampliación 3 → ahora): barrido de 201 puntos 61 ms → 501 ms; stub simple 0,7 → 2,0 ms; doble 25 → 5 ms; balance 0,7 → 1,1 ms.
7. **Ejecución** (local, sin CI; `python -m pytest <fichero> -q -p no:cacheprovider`, 4 procesos, `QT_QPA_PLATFORM=offscreen`).
   - **Suite completa en `a6a71cb`** (1409 ficheros, en dos tandas por un reinicio del contenedor): 39 203 pruebas, 38 fallos. Los 38 fallan también en `cdc7e86`, anterior a las ampliaciones 3 y 4. Dos eran de Signals y se han corregido: el término «punto de operación» en la ROC y un nombre de clase en un mensaje de error.
   - Cuatro ficheros de Física pasan sus pruebas o fallan por otra causa, pero el proceso termina con violación de segmento al cerrar; ocurre igual en `cdc7e86`.
   - **Fusión de `main` (`2e09cfc`)**, 188 ficheros afectados: 5044 pruebas registradas, 19 fallos. Quince fallan igual en `main` por separado (14 de Digital y sus capas, y `test_la_rueda_solo_empaqueta_src`) y los otros cuatro ya fallaban en esta rama. Signals: 3724 pruebas en 120 ficheros, 0 fallos, 5 omitidas.
   - `test_signals_ui_value_domains.py` agotó el límite de 1800 s en esa tanda y **no cuenta como aprobado en ella**. En `a6a71cb` sus 6 pruebas pasaron en 1817 s. Repetido en `1a1ec12` (fusión y punto 8), por pruebas separadas: las 6 pasan, 764 s sumados. Con él, los 121 ficheros de Signals y `test_circuits_trs2*` pasan sobre la fusión.
   - No se han ejecutado sobre la fusión las pruebas de Digital que no usan la ventana principal ni los visores compartidos.
8. **Coste corregido tras la ampliación 3.** Cada cambio en la pestaña de constelaciones recalculaba las cinco curvas BER de referencia: 99 ms antes de la ampliación 3, 161 ms después. `SignalsService.trs_ber_curve` guarda ahora el resultado, que sólo depende de sus argumentos: 9 ms, con curvas idénticas (una ejecución).

**Sigue sin demostrar (límites, no éxitos):**
- **Precisión (tras la ampliación 4).**
  - **Terminación:** no está demostrada para toda entrada; si un valor no se separa antes de 1000 dígitos, la llamada falla cerrada.
  - **Signo:** no se certifica el signo de un cero.
  - **H6:** el redondeo correcto de `Decimal.exp/ln/log10` se toma de la documentación de CPython.
  - **Fórmulas:** la equivalencia entre la fórmula certificada y la del motor se prueba con oráculos y diferencialmente, no se demuestra.
  - **Sin certificar:** los puntos de las trayectorias dibujadas en la carta de Smith, la rejilla de frecuencias del barrido, y la lectura y escritura de Touchstone. *(Certificados el 2026-12-22.)*
  - **Tolerancias elegidas:** recíproca y simétrica (1e-4) y sin pérdidas (1e-3) se deciden sobre valores exactos, pero el umbral es una elección, igual que el suelo de −120 dB del barrido dibujado.
  - **Tiempo:** de 0.3 a 3 ms por valor (Shannon sin candidato, unos 20 ms); peor caso no acotado.
- **Punto fijo.**
  - Ni DL-20 ni HDL existen. *(DL-20 existe y se contrasta desde el 2026-12-22; HDL sigue sin haber.)*
  - El contraste a nivel de puertas cubre W ≤ 10 bits con los formatos listados.
  - La enumeración exhaustiva cubre el alcance finito listado; fuera de él, la equivalencia es medida.
  - El simulador de puertas es del propio proyecto: es independiente de `fixed_point_dsp`, pero no es hardware.
- **Regla 11.**
  - Solo 3 casos RF coinciden, más 1 errata de la fuente.
  - El atenuador π no tiene caso oficial.
  - Los casos validan esos ejercicios, no la corrección general.
- **Pantalla.** Se contrasta la maqueta HTML, no la aplicación Qt real.
- **Verificador.**
  - La delegación dinámica prueba un ejemplo por nombre, no todas las entradas.
  - El recuento de operadores detecta cambios, no errores.
  - No se siguen auxiliares de otros módulos ni métodos llamados por atributo.
  - Las huellas solo detectan patrones conocidos.
- **CI.** Resultados solo locales: la CI está bloqueada por la facturación de GitHub.
- **Fallos previos ajenos.**
  - `test_e04_z03` y otros fallos de Aero/Circuits ya presentes en HEAD siguen sin tocar.
  - Siguen también las 2 pruebas de arquitectura (`ap8_ae8.py`, `cobertura_clasica.py`) y la deriva de `test_circuits_inventario_contrato`.

<details><summary>Límites de precisión tal como se registraron en la ampliación 2 (histórico, sustituido por la ampliación 3)</summary>

- **Precisión.** La cota demostrada cubre solo Friis (F, Te y ganancia) y la VSWR desde la carga, bajo H1-H3.
  - Las demás operaciones con trascendentes o cancelación siguen medidas.
  - La conversión dB → lineal de las entradas (10^(x/10) en float) queda fuera.
- **Banda de reflexión total.** La de un Γ dado en float es una política (8ε).

</details>

<details><summary>Límites tal como se registraron en la ampliación del 2026-12-20 (histórico, sustituido por la ampliación 2)</summary>

**Sigue sin demostrar (límites, no éxitos):**
- **Precisión.** ≤ 1 ulp es una medida en muestras sembradas, no una cota demostrada para toda entrada.
  - |Γ| a menos de 8 ulp de 1 se informa como reflexión total.
  - `trs_digital`, con el coseno alzado y la eficiencia espectral, convierte todavía con `Decimal(str)` hacia comms. Está fuera del inventario RF y no se ha tocado.
- **Punto fijo.** DL-20 no existe, así que no hay contraste con un segundo motor del proyecto ni con HDL. Los oráculos cubren entradas sembradas y bordes nombrados.
- **Motores nuevos.** `rf.attenuators` y la S generalizada se validan con fórmulas cerradas, Frickey y análisis de circuito, no con problemas oficiales resueltos (regla 11).
- **Pantalla Balance de enlace.** No se ha vuelto a inspeccionar a mano tras AE-1.
- **DELEGA.** El análisis mira las llamadas del cuerpo directo, no los operadores ni los helpers privados.
- **Búsqueda de huellas.** Sigue detectando solo patrones conocidos.
- **CI.** Resultados solo locales: la CI está bloqueada por la facturación de GitHub.
- **Prueba previa ajena.** `test_e04_explainable_engineering_deep.py::test_e04_z03_security_and_layering` sigue fallando por `circuits/dsp/dft.py`, ausente desde S-3; no se toca.

</details>

<details><summary>Límites tal como se registraron al cerrar SIG-GAP-07 (histórico, sustituido por la ampliación)</summary>

**Sigue sin demostrar (límites, no éxitos):**
- **Otros Labs (no unificados).** Son duplicidades de otros Labs y requieren su propio alcance:
  - la calculadora `rf_sistemas.calc_ruido_rf` de CircuitsLab;
  - `domain/execution/linkbudget.py`;
  - `circuits/orbital/system_model.py` (AE-12 de Aerospace).
- **Discrepancia G/T.** La de docstring frente a código en `satcom.link.g_over_t_dbk` queda sin resolver.
- **Precisión float ↔ Decimal.** No hay una cota de error general: la equivalencia se prueba en casos generados con tolerancias de 1e-9 a 1e-15.
- **Barrido S.** El modelo de presentación del barrido del stub (S21 = sqrt(1 − |Γ|²), fase real, S22 = S11) no es un cálculo de dos puertas completo.
- **Punto fijo.** DigitalLab DL-20 no existe todavía, así que el contrato de punto fijo es unilateral y no se ha contrastado con hardware.
- **Búsqueda de huellas.** Sólo detecta patrones conocidos.
- **DELEGA.** La clasificación comprueba que el motor canónico se alcanza, no que toda la aritmética pase por él.
- **CI.** Resultados solo locales: la CI está bloqueada por la facturación de GitHub.

</details>

## 3. Correcciones de esta rama que no deben volver a figurar como pendientes

- Reparación de 17 renderers SVG que emitían una `f` sobrante en atributos numéricos.
- Sustitución de entidades XML nombradas inválidas por referencias numéricas.
- Ampliación del test de auditoría a XML completo, raíz, viewBox, dimensiones, atributos numéricos y coordenadas finitas.
- Auditoría de 22 familias y reconciliación ES-01…ES-171 en la documentación.

PR #323. No se han ejecutado tests ni CI en esta rama; las correcciones requieren validación visual posterior.

Rama `claude/modest-heisenberg-2ash32` (2026-12-18), con ejecución local y sin CI:
- Contrato y fidelidad de los 17 exportadores SVG.
- Portabilidad `rgba()` → `#rrggbb` + opacidad.
- Auditoría de los 22 widgets y de las 8 variantes de tema.
- Consumidor Chromium.
- Galería `tools/signals_render_gallery.py`.
- Correcciones de fidelidad listadas en SIG-GAP-01.
- Renderer de curvas XY y curvas §19: ROC, PSD de Welch, LMS/RLS, retardo de grupo, I/Q, BER OFDM, CRB, histograma y superficie de error.
- Exportación SVG desde la UI en los 23 tipos de widget.
- Inversión de etiquetas en los widgets.
- Mapas de color del espectrograma.
- τ_g exacto en el motor.
- Tablas de valores, PNG/CSV, zoom/cursores/sincronía, convolución animada, consumidor Cairo, DPI, sombreado y procedencia en las stem (2026-12-19; suite local: 1526 tests, 0 fallos).
- Orca/AT-SPI, nombres accesibles, Shift+F10, zoom y, lupa con cursores en los widgets heredados, P_FA/P_D, animaciones de f_m y del círculo unidad, viridis exacto, eje del ojo y ES-143(a) por fotogramas (2026-12-19; suite local: 1603 tests, 0 fallos).
- Consumidores Inkscape, librsvg, Firefox y PDF; tamaño SVG de la UI en px exactos (2026-12-19; suite local: 1834 tests, 0 fallos).
- Inclusión en pdfLaTeX; regla 11 ES-172..ES-174 para τ_g y P_FA/P_miss (2026-12-19; suite local: 1843 tests, 0 fallos).
- Regla 11 ES-175..ES-178 y ES-66/76 por barrido: superficie de error, círculo unidad, f_m e histograma (2026-12-19; suite local: 1857 tests, 0 fallos).
- WebKit (motor de Safari) y ruta de impresión CUPS con impresora virtual (2026-12-19; suite local: 1897 tests, 0 fallos).

Comandos y recuentos en [SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md) §5.

## 4. Orden recomendado

1. SIG-GAP-01/02, residuales: CI (bloqueo de facturación), otros lectores de pantalla y consumidores, y casos oficiales de la regla 11 (ver SIGNALS_RENDERER_AUDIT.md §6).
2. SIG-GAP-03: sin residuales de implementación; queda la revisión visual por un usuario humano (SIGNALS_UI_TABS.md §5).
3. SIG-GAP-04: cerrado dentro del alcance declarado (ver su sección: límites restantes). SIG-GAP-05: cerrado dentro del alcance declarado (ver su sección: límites restantes).
4. SIG-GAP-06: cerrado dentro del alcance declarado (perfiles en SIGNALS_MEDIA_PROFILES.md; ver su sección: límites restantes).
5. SIG-GAP-07: cerrado (inventario en SIGNALS_LAB_BOUNDARIES.md). Ampliación 2026-12-20: AE-1 (G/T con Lrx) y AE-12 (cascada única `friis_noise_factor`) resueltos; execution/linkbudget y orbital/system_model revisados, no son duplicados; doble stub, atenuadores y barrido de dos puertas delegados; quedan los límites listados en la sección (precisión medida y no demostrada, DL-20 inexistente, sin CI). Ampliación 2 (2026-12-21): cota demostrada para Friis y VSWR desde la carga, Shannon corregido, cuantizador contrastado con el motor digital a nivel de puertas, regla 11 en RF (T y renormalización), maqueta del balance contrastada, verificador con delegación dinámica, auxiliares privados y recuento de operadores; límites restantes en la sección.

## 5. Regla de estado

Separar **implementado y verificado**, **implementado sin verificar**, **parcial con límite**, **pendiente de implementación**, **bloqueado por fuente/datos** y **fuera de alcance**. XML válido no significa gráfica científicamente correcta.

## Ampliación 2026-12-22: certificación restante, contraste DL-20 y registros

Las frases anteriores de este documento que dan estos puntos por pendientes quedan sustituidas por esta sección.

- **Redondeo correcto certificado** también para los puntos de las trayectorias de Smith (`certified/smith_paths.py`), la rejilla de frecuencias del barrido y la lectura MA/DB/Z/Y/H/G y escritura MA/DB de Touchstone (`certified/touchstone_values.py`; la escritura usa 20 cifras). Pruebas: `tests/test_signals_certified_touchstone_smith.py` (oráculo mpmath).
- **Punto fijo:** DigitalLab DL-20 existe (`domain/digital/dsp_hw`) y se contrasta en `tests/test_signals_fixed_point_dl20_contrast.py`, exhaustivo en formatos m + n ≤ 9 (redondeo alejándose del cero y suelo, saturación y wrap) y FIR sembrados. Son dos implementaciones; no se han unificado. No hay HDL sintetizado ni placa.
- **Fronteras:** cada delegación se prueba con su ejemplo y hasta cinco variantes sembradas. Sigue sin demostrar que toda entrada tome la misma ruta, y el verificador estático no sigue auxiliares de otros módulos.
- **Cota de la serie de atan:** comprobada exhaustivamente para escalas ≤ 14 bits. La cota es holgada: mutantes que quitan un término de error también la cumplen.
- **Registros:** `plot_wiener`, `plot_ofdm`, `plot_ofdm_iq` y `plot_sync` adjuntan registro reproducible. Los barridos, las curvas de aprendizaje y la superficie de error siguen sin registro único.
- **Coste medido:** el stub simple pasa de 2 ms a 15 ms al certificar las trayectorias (una ejecución); pendiente de optimizar.
- **Atenuador π, regla 11:** cerrado. La tabla Π de Lessons in Electric Circuits (Z = 50 Ω; 1–20 dB) está impresa en una imagen; las 14 resistencias transcritas coinciden con `resistive_pad` y `design_pi_attenuator`. La exclusión anterior por «sin respuesta en texto» queda retirada. El resto de recuentos RF anteriores pasan a 4 coinciden, 1 errata de la fuente y 1 excluido.
- **FIR por ventanas, regla 11:** primer caso oficial: METU EE430 §6.3.3 p. 135 (ventana de Kaiser), β = 5,653 y M = 37 coinciden (`WindowTemplateDesign.kaiser_order`, nuevo). Cubre solo las fórmulas de dimensionado de Kaiser; el ejercicio no imprime coeficientes, así que los taps y las demás ventanas siguen sin caso oficial (contraste con scipy).

## Optimización del motor (2026-12-22)

Cambios sin efecto en los resultados (digest idéntico antes y después en los casos comparados; no es una prueba para toda entrada):

- Constelaciones comms: una sola pasada de distancias y raíz solo cerca del mínimo (QAM-256, unos 300 ms → 34 ms).
- FIR por plantilla: la matriz e^(−j2πFn) se reutiliza y la banda de rechazo se omite cuando la de paso ya falla (960 diseños, 28 s → 7 s).
- Aritmética de intervalos exactos: productos por casos de signo (unas pruebas certificadas 1,67 s → 1,36 s).
- Fracción continua y serie de Q/erfc, RLS/LMS y Wiener: constantes memoizadas y bucles con `map` (entre un 7 % y un 25 %).
- DCT/IDCT: la tabla de cosenos se reutiliza (400 transformadas, 0,60 s → 0,13 s).
- Cuantización en coma fija: redondeo en aritmética entera en lugar de objetos `Fraction` (1,16 s → 0,45 s).

**No demostrado:** que el motor no admita más mejora. Se midieron los ejemplos de delegación, una batería de funciones pesadas, la construcción del panel y un perfil de las pruebas de Signals sin interfaz; lo que ninguna de esas medidas ejercita no se ha perfilado. En el perfil siguen arriba Monte Carlo, el detector M-ario, la función beta incompleta de la incertidumbre y BCJR. **No se ha hecho** porque cambiaría la estructura o los resultados: varias funciones delegadas ejecutan el motor canónico Decimal para validar el dominio y devuelven el valor certificado, así que calculan dos veces; Monte Carlo y OFDM están dominados por el generador aleatorio.

### Segunda pasada de optimización (2026-12-22)

Salidas, mensajes de error y expresiones simbólicas con la misma huella antes y después en las entradas comparadas (nueve grupos de casos aleatorios y de borde); no es una prueba para toda entrada. Tiempos medidos en esta máquina, el mejor de 3:

| Cambio | Antes | Después |
|---|---|---|
| Correlación por DFT: la tolerancia se recalculaba en cada muestra (N = 4000) | 852 ms | 1,6 ms |
| Guarda de entrada: atajo para `float` e `int` (100 000 valores) | 10,9 ms | 2,4 ms |
| Cuantil t de Student memoizado (2000 presupuestos con los mismos grados de libertad) | 496 ms | 7,6 ms |
| Constelaciones OFDM y 256-QAM construidas una vez (200 y 5 llamadas) | 54 y 197 ms | < 0,1 ms |
| Convolución de señales a trozos: sin `simplify` para polinomios racionales no nulos | 232 ms | 90 ms |
| Estimación de frecuencia ML (N = 64) | 42 ms | 26 ms |
| Conformador de haz: retardo por sensor calculado una vez (8 × 4000) | 11,5 ms | 7,3 ms |
| IDCT sin bucle interno (compresión de imagen 128 × 128) | 151 ms | 124 ms |

**No demostrado:** que no quede mejora posible. Monte Carlo y OFDM siguen dominados por el generador aleatorio, y las rutas simbólicas por SymPy.

### Tercera tanda de optimización (2026-12-22)

Misma huella bit a bit antes y después en las entradas comparadas (no es una prueba para toda entrada). Tiempos de esta máquina:

| Cambio | Antes | Después |
|---|---|---|
| Correlación por DFT en arrays (N = 4000) | 1,6 ms | 0,9 ms |
| Conformador de haz en arrays (8 × 4000) | 7,3 ms | 2,4 ms |
| Detector Monte Carlo en arrays (256-QAM / 16-QAM, 20 000 símbolos) | 406 / 64 ms | 72 / 23 ms |
| Compresión de imagen 128 × 128: IDCT por lotes, redondeo y empaquetado | 147 ms | 59 ms |
| OFDM 16-QAM, 100 símbolos | 40 ms | 15 ms |
| Pestaña estocástica (un clic) | 268 ms | 120 ms |
| Barrido de stubs (un clic) | 799 ms | 659 ms |

El resto del barrido de stubs es el cálculo certificado de CircuitsLab (fuera de SignalsLab). Última batería de Signals con arquitectura: 4129 pasan, 3 saltados, 6 fallos esperados. Mutación repetida después: 17 abiertas, cerradas el mismo día (661 detectadas, 164 por la salida, 30 equivalentes, 0 abiertas; ver `SIGNALS_ESTADO.md` §2).

### Cuarta tanda de optimización (2026-12-22)

Huellas bit a bit idénticas antes y después en las entradas comparadas (no es una prueba para toda entrada).

- Retardo de grupo: ya no calcula el retardo por secciones que se descartaba.
- RLS: la matriz inversa se actualiza y simetriza en una sola pasada (1,6 veces más rápida esa parte, medido con 4–32 coeficientes).
- Registro de experimento: atajo para las listas de muestras.
- Tests: con `pytest-xdist`, `--dist worksteal` baja la batería de Signals y arquitectura de 8:34 a 6:32 (una medición de cada una), con los mismos 4155 aprobados. Comando local: `python -m pytest tests/test_signals*.py tests/test_architecture.py -n 4 --dist worksteal`.

## FIR por ventanas, regla 11: coeficientes (2026-12-22)

`tests/test_signals_fir_window_official_vtu.py`: preguntas de examen VTU resueltas en los apuntes de JNNCE (unidad 7). Siete ejercicios: 5 coinciden (ventanas rectangular, Hamming y Hann; N = 7, 9 y 11) y 2 son errata de la fuente (π ≈ 22/7 con seis decimales, xfail estricto). Sustituye a las frases anteriores que dicen que el FIR por ventanas no tiene caso oficial. Siguen sin caso oficial de coeficientes: Blackman, Kaiser, triangular, paso alto y paso banda.

Además, desde la sección de optimización: las trayectorias de Smith certificadas se calculan en coma fija entera con la ruta rigurosa de respaldo (mismos doubles en 800 trayectorias; stub simple 12 ms → 3 ms), y los bucles de Monte Carlo y del detector M-ario sacan fuera el trabajo repetido.

### Filtros de banda (2026-12-22)

- **Defecto corregido:** `design_fir_window` aceptaba paso banda y banda eliminada y devolvía los coeficientes de un paso bajo; el muestreo en frecuencia los trataba como paso alto. Ahora paso banda y banda eliminada exigen los dos cortes (F1, F2) y lo demás falla cerrado. No eran accesibles desde la interfaz.
- **Regla 11:** paso alto, paso banda y banda eliminada de los mismos apuntes (pp. 55-68) coinciden (tolerancia de una unidad de la última cifra porque la fuente trunca) salvo dos erratas (xfail estricto). Contraste adicional con `scipy.signal.firwin`.
- Siguen sin caso oficial de coeficientes: Blackman, Kaiser y triangular. El ejemplo de Kaiser de esa fuente no imprime coeficientes.

### Modos desconocidos sustituidos en silencio (2026-12-22)

- **Defecto visible en la interfaz:** «Monte Carlo» con BPSK, 8-PSK o BFSK simulaba QPSK y lo mostraba con la etiqueta pedida. Ahora las tres se simulan y se contrastan con la BER teórica (tolerancia 4σ + 3 %).
- Chirp (método), filtro de audio (tipo), diagrama de ojo (pulso), Monte Carlo (mapeo) y exportación Touchstone (formato y unidad) sustituían un valor desconocido por otro; ahora fallan.
- Las imperfecciones I/Q y CFO aplicadas a BFSK actúan sobre su representación ortogonal (φ1, φ2), como en el diagrama de constelación; no modelan un receptor FSK.

### Modos de enumeración y recortes (2026-12-22, segunda pasada)

- Un valor ajeno a la enumeración caía en la rama `else`: topología biquad, compensación D/A, código de línea, `compute_ber` (devolvía 0,5), presets y suavizado de Fourier, reconstrucción, cuantizador con dither. Ahora falla (`require_member`).
- THD del cuantizador de audio: estaba recortado a [0,01; 100] %, con 16 bits informaba 0,01 % en lugar de ~0,001 %. SQNR 99 dB como valor inventado para error nulo o silencio: ahora infinito o nan.
- El número de armónicos fuera de 1..64 y `max_harmonic_K` negativo se recortaban en silencio; ahora fallan.

## Auditoría del motor, función por función (2026-12-22)

Defectos encontrados y corregidos, cada uno con test:

| Zona | Defecto |
|---|---|
| Entradas | las funciones públicas aceptaban NaN, infinitos o listas vacías y devolvían resultados sin avisar |
| Ventanas | `bessel_i0`: serie truncada para argumentos grandes |
| Biquad | secciones sin validar |
| Modelo y audio | paso temporal (`delta_t`) y reproducción |
| Estabilidad digital | polos en z = ±1 (integrador) daban INCONSISTENT; los dobles son inestables |
| PSD ARMA y filtrada | con a[0] ≠ 1 el resultado salía multiplicado por a[0]² |
| Retardo entre sensores | la correlación insesgada desplazaba el pico |
| FIR por muestreo en frecuencia | con longitud par, la mitad superior tenía la fase cambiada y anulaba la banda de paso |
| Modos | valores desconocidos sustituidos en silencio (ver secciones anteriores) |

Cómo se ha comprobado: contrastes `tests/test_signals_oracle_*.py` (soluciones cerradas, NumPy/SciPy, identidades, cálculo exacto) y una prueba de mutación cuyos resultados por función están en [`SIGNALS_FUNCTION_INVENTORY.md`](SIGNALS_FUNCTION_INVENTORY.md) y `signals_mutation_results.json`. Límites de esa prueba: muestra de hasta 2 alteraciones por función; las 28 equivalencias son juicio propio; la medida se repite con `python tools/signals_mutation.py`. *(Hoy son 30 equivalencias.)*

### Mutación de los cambios de la cuarta tanda (2026-12-22)

Sobre las 9 funciones tocadas, con **todas** las alteraciones automáticas (no 2 por función): 53 alteraciones,
todas detectadas; las dos funciones sin punto alterable se comprobaron perturbando su salida. Aparte, 12
alteraciones a mano de lo que la herramienta no toca (`is`, `+=`, llamadas de validación): 6 detectadas a la
primera; 3 equivalentes (atajos de velocidad de `encode` que al desactivarse dan el mismo resultado por el
camino general, juicio propio); 3 huecos reales (quitar la validación de entradas del retardo de grupo no lo
notaba ningún test), cerrados en `tests/test_signals_oracle_branch_values.py`. No es una nueva pasada de las
855 funciones.

## Endurecimiento del motor (2026-12-23)

**Método.** Se capturaron llamadas válidas reales durante la suite (832 de las 855 funciones públicas de entonces) y se alteró un argumento cada vez: NaN, infinito, cero, negativo, enorme, subnormal, vacío, truncado, irregular, cadena desconocida; límite de 4 s por llamada.

| | Antes | Después |
|---|---:|---:|
| casos con fallo, cuelgue o NaN | 1286 | quedan rechazos deliberados y NaN por contrato |
| excepciones sin controlar | 715 (en 301 funciones) | 0 |

Corregido además: `period_grid` sin límite de puntos, `twist_db` infinito que sintetizaba NaN, subnormales que daban NaN o bucles sin fin y frecuencias de muestreo enormes que agotaban el tiempo.

**Resultados válidos sin cambios:** 44 935 filas comparadas bit a bit contra el código anterior, 0 valores distintos. 1320 filas pasan a rechazarse: todas con entradas extremas (≈1e308, 5e-324) o no finitas, incluidas algunas que antes daban un número finito.

**Coste:** las 25 acciones de la interfaz pasan de unos 788 ms a unos 813 ms (+3 %, medición local sin repetir en otra máquina); OFDM es la que más sube, unos 7 ms.

**Límites.** Se altera un argumento cada vez, a partir de como mucho 3 llamadas por función: combinaciones de varios valores extremos no están probadas. Los parámetros de tamaño se reconocen por el nombre; un tamaño con otro nombre o producto de varios puede seguir sin límite. 23 funciones no tuvieron llamada capturada.

**Mutación sobre el motor endurecido:** pasada completa sobre 858 funciones; 657 detectadas, 171 por perturbación de la salida, 30 equivalentes, 0 abiertas tras cerrar 6 huecos. Tres de ellos eran que ningún test comprobaba el límite de longitud propio de ruido blanco, aliasing y decodificador DTMF.

## Relectura de registros: ES-68, ES-70 y ES-85 (2026-12-23)

Los tres contaban como «coincide» con una salvedad escrita: la prueba no comprobaba parte de la respuesta oficial.

- **ES-70, defecto del motor corregido:** la lectura inversa aplicaba A = 2·|X|/Σw también en k = N/2, donde hay una sola raya (daba 40 en lugar de 20). Ahora A = |X|/Σw en k = 0 y k = N/2, y la potencia de esa raya es A². En Nyquist es A·|cos φ|: la fase no se puede deducir del módulo. Este cambio sí altera resultados respecto a la comparación del endurecimiento.
- **ES-68:** transcripción antigua (k=680 como primer cero). Con el segundo cero, como en ES-03, coincide.
- **ES-85:** sigue sin comprobarse A, B, C y L; el catálogo lo da como **parcial**. Para cerrarlo hace falta el esquema del enunciado (PDF del Segon Parcial 23-12-2025).

### Repaso de las 178 pruebas de examen (mismo día)

Después se leyeron todas, comparando la respuesta oficial de cada una con lo que asertan.

- **ES-69:** la prueba daba al motor `a = 0,5` y el retardo, que eran la respuesta. Ahora los deduce `matched.echo_from_autocorrelation` de la lectura de la figura (1,25 T y ±40 ms) y comprueba Nmin = 51. El signo de `a` no se deduce de la autocorrelación.
- **ES-72 y ES-73** (cota de T y filtro reconstructor) y **ES-83** (autocorrelación triangular): funciones nuevas `sampling.periodic_sampler_design` y `matched.periodic_autocorrelation`, contrastadas con NumPy.
- **Aserciones que faltaban, con funciones ya existentes:** ES-05, 09, 16, 41, 45, 50, 76, 102, 109, 110, 159. En ES-16 la prueba no comprobaba la cancelación del eco.
- **Sin comprobar, el caso pasa a parcial (12):** la lista por caso está en `SIGNALS_ES_CASE_CATALOGUE.md`. El umbral de ES-53 es elección de diseño y queda excluido como subpregunta. En ES-81 y ES-84 se comprueban además los polos en z=0.

El repaso se hizo contra la respuesta que transcribe cada prueba, no contra los PDF originales: lo que una prueba no transcribiera sigue sin detectarse.

## Cuatro piezas de motor que faltaban (2026-12-23)

Construidas: ventana flat-top, `sonification.sonify_curve`, `application/signals_waveform.waveform_to_signal` y `AnalogFilterPrototype` (orden y polos importados de `circuits/filtros_aprox.py`). Corregido de paso: la lectura inversa devolvía `L = N` sin avisar al pedirle `L` a partir de un cero con ventana Blackman o Kaiser; ahora falla.

Mutación sobre las 11 funciones nuevas o modificadas: 9 detectadas a la primera y 2 tras añadir pruebas. Batería local: 4294 tests, 0 fallos, 9 omitidos o con fallo esperado. CI sin ejecutar.

Límites:

- Ninguna de las cuatro está en la interfaz; la sonificación no se ha escuchado, solo se ha medido la frecuencia sobre las muestras.
- `AnalogFilterPrototype`: paso bajo y paso alto, orden hasta 30, en coma flotante; sin paso banda, rechazo de banda, Bessel ni realización. La plantilla se comprueba en rejillas de 4001 puntos, no en toda la banda.
- `waveform_to_signal`: interpolación lineal y sin filtro antialias; lo que esté por encima de `fm/2` se pliega.
- Flat-top: las medidas de lóbulo y primer cero son de los `L` probados.
