# Diseño Digital, fase DL-11 (imagen → circuito), cortes 1 y 2: matriz de trazabilidad

Fecha: 2026-12-08. Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance de DL-11 según `DIGITAL_DESIGN_LAB.md` §13 y §19: expresiones y tablas por OCR
(opción D), después esquemas con el pipeline híbrido local (opción C, decisión D1),
revisión obligatoria, conjunto de evaluación y pipeline genérico compartido (§13.3.3).

**Estado: cortes 1 (lectura, opciones D y E) y 2 (pestaña «Desde imagen») hechos; esquemas, manuscrito, fotos y recorte/enderezado sin empezar.**
Este corte lee **expresiones booleanas impresas de una línea** (con barras de negación) y
**tablas de verdad impresas completas** (con rejilla, con marcos sueltos o escritas como
texto), y recupera el diseño exacto de las imágenes PNG/SVG que exporta la propia app. Todo
local (Tesseract y OpenCV). El corte 2 (2026-12-08) añade la pestaña «Desde imagen» del
laboratorio (§2, filas 13.4). **No** hay esquemas, ni manuscritos, ni fotos, ni Ollama, ni
recorte/enderezado ni superposición del borrador sobre la imagen (§4). El umbral de aceptación del §13.5 («umbral acordado»)
**no** se ha fijado: lo decide la persona responsable; aquí solo se miden y se registran las
métricas (§1).

## 1. Comprobaciones (local, Linux, Python 3.13, Tesseract 5.3.4, OpenCV 5.1.0, poppler 24.02)

| Orden | Resultado |
|---|---|
| Pruebas dirigidas de DL-11 | ver §1.1 |
| Validación oficial (regla 11), `tests/test_dl11_validacion_oficial.py` | 22 en alcance: **20 coinciden, 2 discrepan** (marcadas, `xfail(strict=True)`), y 6 fuera del alcance del lector que **no dan lectura** (§3) |
| Extremo a extremo sintético, `tests/test_dl11_vision.py` (20 expresiones al azar por fuente; semillas 1000–1019) | DejaVu Sans Mono 16/20 exactas sin marca, Liberation Sans 19/20, Liberation Serif 17/20; las demás salen **marcadas**; **0 silenciosas** (leídas mal y sin marca) |
| La misma medida con 40 por fuente (guion de desarrollo, fuera del repositorio) | 103/120 exactas sin marca, 17 marcadas (2 de ellas con la propuesta correcta, del modo de respaldo), **0 silenciosas** |
| Tablas dibujadas (`test_tablas_dibujadas`: rejilla de líneas, marcos sueltos con cabecera gris y tabla de texto; 3 semillas cada una, 2 y 3 entradas, con indiferentes) | 9/9 leídas enteras; la cabecera «C» leída «Cc» sale como dudosa (§2) |
| Lectura del dominio sin OCR (`tests/test_dl11_lectura.py`) | incluye 300 expresiones al azar con barras anidadas, largas y dobles frente al lector de texto: el mismo árbol en las 300 |
| Mutación: `python tools/dl11_mutacion.py` | **22/23** detectados; el que vive es equivalente (§2, fila «barras») |
| CI local (`tools/ci_local.py`, trabajo Linux de `digital.yml`) | sobre `06abb78`: código 0, 4174 passed, 0 skipped, 12 xfailed (§1.1) |
| Corte 2: `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4` sobre las 33 pruebas que recorren el panel o la UI (arquitectura, tema sin colores literales, mensajes de error, certificación UX, accesibilidad, producto, `test_single_primary.py`, DL-6/7/10/12 UI) más `tests/test_dl11_ui_desde_imagen.py` | **995 passed, 2 skipped** (6 min). Los 2 *skips*, identificados con `-rs`: `test_e01_explainable_expansion.py:969` y `test_e0_execution_trace.py:722`, «git o el commit certificado 0cf3554 no disponibles» (del núcleo, ya en el inventario de DL-12) |
| CI local del corte 2 (`python tools/ci_local.py --ca /root/.ccr/ca-bundle.crt --commit 9f3655a`) | **código 0; 4185 passed, 0 skipped, 12 xfailed** (56 min): las 4174 del corte 1 más las 11 de la pestaña |
| CI de GitHub | **no ejecutada** (facturación de la cuenta, como en DL-12) |

### 1.1 Estado final

- Pruebas dirigidas sobre `06abb78`: `ACADEMICCORE_MIT6004_2009_ZIP=<zip> QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider tests/test_dl0_boolean.py tests/test_dl11_lectura.py tests/test_dl11_marca.py tests/test_dl11_validacion_oficial.py tests/test_dl11_vision.py tests/test_architecture.py` → **522 passed, 2 xfailed** (las dos discrepancias de §3). Antes de quitar la coma flotante, sobre `2808025` y con `test_dl_pipeline_lista.py`, `test_dl10_ui_intercambio.py` y `test_dl0_validacion_oficial_mit6004.py`: 726 passed, 4 xfailed.
- **CI local** (`python tools/ci_local.py --ca /root/.ccr/ca-bundle.crt --commit 06abb78`, trabajo Linux de `digital.yml` en Docker `ubuntu:24.04`, con Tesseract, poppler, las fuentes y el zip oficial descargado y comprobado: `mit6004-2009.zip: OK`): **código 0; 4174 passed, 0 skipped, 12 xfailed** (54 min). Las 12 xfail son las 10 que ya había más las 2 discrepancias de DL-11. Exige `tesseract,mit6004`, así que ahí no se salta ninguna prueba de DL-11.
- La ejecución anterior, sobre `2808025`, dio **1 failed** (`test_dl0_boolean.py::test_paquete_digital_puro_y_sin_float`: coma flotante en `lectura.py`), 4173 passed, 12 xfailed; corregido en `06abb78` (§3.1).
- Windows y macOS: no ejecutados (en `digital.yml` esas máquinas no instalan Tesseract: las pruebas de OCR se saltarían; las de la marca sí correrían).

## 2. Matriz: alcance → implementación → pruebas → estado

| § | Elemento | Implementación | Pruebas / evidencia | Estado |
|---|---|---|---|---|
| 13.6 | Expresión impresa (con barras encima para la negación) → `BoolExpr` | `domain/digital/lectura.py` (`leer_expresion`): barras como trazos finos y anchos por encima del techo de las letras; cada barra cubre los glifos con ≥ 75 % de solape; entre 25 % y 75 % → no se lee; barras que se cruzan → no se lee; posiciones de los glifos tomadas de las **columnas de tinta** (las cajas por carácter de Tesseract junto a las barras no sirven: medido); cadenas `F = X = Y` comprobadas tramo a tramo con `equivalencia`; variables no declaradas en `F(A,B,…)` → aviso; asterisco leído como «Y/X/K» pequeña y alta → «*» dudoso. Servicio: `application/digital_lectura_imagen.leer_expresion` (borra las barras antes del OCR) | `test_dl11_lectura.py` (oráculo independiente: maqueta propia de la prueba frente a `parse_expr`, 300 semillas; cada camino que falla cerrado; normalización; asterisco; confianza; cadenas); `test_dl11_vision.py`; validación oficial | hecho para **impreso de una línea** |
| 13.5 | Doble lectura del OCR | `elegir_lectura`: `psm 7` (una línea) y, solo si no se puede interpretar, `psm 13` (línea en bruto) como respaldo; lo que lea el respaldo sale **siempre con aviso**. Medido: con el respaldo sin aviso aparecían 3 lecturas basura sin marcar en 120; exigir que coincidan siempre bajaba las exactas de 103 a 43 | `test_elegir_lectura_solo_sin_aviso_si_todas_coinciden` | hecho |
| 13.6 | Tabla de verdad impresa → tabla editable | Con celdas: `infrastructure/vision.celdas` (bordes por gradiente morfológico; vale para rejilla compartida, marcos sueltos y bordes claros), OCR una vez y reparto por celdas; si el número de símbolos leídos no cuadra con las columnas de tinta de la celda, se relee sola y, si sigue sin cuadrar, sale dudosa. Sin celdas: `filas_de_texto` + `leer_tabla_texto` (columnas por la cabecera; lo que cae sobre un «\|» se descarta por posición). Dominio `leer_tabla`: cabecera válida y sin repetir; O/o → 0 e I/l/\| → 1 como cambio dudoso; topología (huecos cerrados: 0 tiene uno, 1 ninguno) que no cuadra → dudoso; tinta sin leer → no se lee; solo tablas **completas** (2^k filas, entradas sin repetir); salidas 0/1/X | `test_dl11_lectura.py` (errores parametrizados, confusiones, topología, separadores); `test_tablas_dibujadas` (9); validación oficial (3) | hecho para tablas **completas e impresas** |
| 13.4 paso 7 | Comparar lo leído con el enunciado | `application/digital_lectura_imagen.comparar` (tabla → suma canónica con sus indiferentes; `equivalencia`) | `test_comparar` (encontró y se corrigió un `TypeError`: `variables()` devuelve tupla) | hecho |
| 13.5 | Resultado nunca definitivo; confianza por elemento con umbral | `ESTADO = "Reconocido automáticamente — revisa"` en cada borrador; `UMBRAL_CONFIANZA = 80` (% entero) marca dudosos; `revisar` = sin expresión, dudosos o avisos | todas las pruebas de lectura | hecho en el servicio. **El ámbar en pantalla no existe** (no hay UI) |
| 13.5 | Fallar cerrado ante lo que el OCR inventa | Imagen sin tinta → no se lee (medido: una imagen en blanco dio «Oo» con 83 % de confianza); número de caracteres distinto del de símbolos → error con barras, aviso sin ellas | `test_sin_tinta_no_se_lee_lo_que_invente_el_ocr`, `test_expresion_sin_tinta_y_cadena`, `test_simbolos_que_no_cuadran` | hecho |
| 13.7 | Dependencias opcionales que explican qué instalar | `vision.disponibilidad()` / `exigir()`; extra `vision` en `pyproject.toml`; `ACADEMICCORE_TESSERACT` | `test_dependencias_que_faltan` (sin Tesseract, sin idioma «eng», sin OpenCV) | hecho |
| 13.7 | Hilo aparte con cancelación | `vision.Cancelacion`; cada llamada a Tesseract se puede cancelar (mata el proceso) y tiene tiempo máximo (60 s) | `test_cancelar_mata_tesseract`, `test_tiempo_maximo_y_fallo_de_tesseract` (Tesseract falso que duerme) | hecho en el servicio. **El hilo y la barra de progreso de la UI no existen** |
| 13.3 E | Round-trip de imágenes exportadas por la app | `application/digital_marca_imagen.py`: el `digital-design` va en un trozo `iTXt` del PNG y en `<metadata>` del SVG, con SHA-256; `leer` comprueba el CRC de cada trozo, la huella y revalida con `DigitalDesign.from_json`. La pestaña Importar/Exportar incrusta la marca al exportar PNG y SVG | `test_dl11_marca.py` (mismo JSON y misma tabla de vuelta; mismos píxeles; CRC roto, huella, diseño inválido con huella rehecha, PNG cortado, sin IEND, marca repetida, formato raro; lo que no es nuestro → `None`) | hecho. La huella **no es una firma**; leer la marca desde la UI no existe aún |
| 13.3.3 | Pipeline genérico compartido | `infrastructure/vision.py` no conoce puertas ni tablas (cajas, componentes, celdas, OCR); la interpretación está en `domain/digital/lectura.py` | `test_architecture.py` | hecho para OCR; **sin cliente de Ollama** |
| 13.4 pasos 1, 3, 4, 6 | Pestaña «Desde imagen»: abrir, pegar o arrastrar; leer en un hilo con «Cancelar» y barra de actividad; borrador editable (línea de texto o tabla) con el rótulo; dudas y avisos con el color de aviso del tema; **lo que se confirma es lo escrito tras revisarlo** (`confirmar_expresion` exige que los tramos de una cadena sean la misma función; `confirmar_tabla` relee la tabla con las mismas reglas); enviar al Álgebra, a Karnaugh (`F(…) = Σm(…) + d(…)`, eligiendo la salida si hay varias) o al editor (circuito de la tabla con `tabla_a_diseno`, o el diseño incrustado); si falta Tesseract, lo dice y las imágenes de la app se siguen leyendo | `ui/digital_desde_imagen_view.py`, `application/digital_lectura_imagen.py` (`leer_imagen`, `confirmar_*`, `texto_karnaugh`, `falta`), `ui/logic_analyzer.py` | `test_dl11_ui_desde_imagen.py` (11: marca exacta al editor, marca dañada, corrección humana, lectura fallida, cadena que no cuadra, comparar, tabla editada a Karnaugh y al editor con simulación, varias salidas, **cancelar con Tesseract falso**, sin Tesseract, OCR real hasta el Álgebra, integración en el panel real) | hecho. Sin recorte ni enderezado (paso 2) ni superposición (paso 3, solo lista de dudas) |
| 13.4 paso 7 | Comparar con el enunciado desde la pestaña | `comparar` de la vista: ✔, o ✘ con la combinación que difiere | `test_comparar_con_el_enunciado` | hecho |
| 13.5 | Conjunto de evaluación con métrica de exactitud | Oficial: §3. Sintético: §1 | `test_dl11_validacion_oficial.py`, `test_dl11_vision.py` | medido; **umbral no acordado** |

## 3. Validación oficial (regla 11)

Fuente: MIT OCW 6.004, primavera 2009, tutoriales 3, 4 y 5 resueltos (mismo zip y SHA-256 que
`DIGITAL_VALIDACION_OFICIAL.md` §1; los PDF no se versionan). Cada página se rasteriza a
200 ppp con `pdftoppm` y se recorta la zona; la prueba solo **transcribe lo impreso** y lo
compara con lo que lee el motor (`leer_expresion` / `leer_tabla` sobre los bytes de la
imagen). Tolerancia: ninguna; el nombre y cada tramo de la cadena tienen que ser **el mismo
árbol** que lo impreso (para tablas, las mismas variables, salidas y valores).

| Id | Página | Impreso | Lee el motor | Resultado |
|---|---|---|---|---|
| t03-p4-a | T3 p. 4 | `F = (A'+D')(B'+C') = A'B' + A'C' + B'D' + C'D'` (barras) | igual | coincide |
| t03-p4-b | T3 p. 4 | `F = (AD + BC)'` | igual | coincide |
| t03-p4-c | T3 p. 4 | `F = (AD)'(BC)' = (A'+D')(B'+C')` | igual | coincide |
| t03-p5 | T3 p. 5 | `F = ((AB)+C)' = (AB)'C' = (A'+B')C' = A'C' + B'C'` | igual (con algún glifo dudoso: sale para revisar) | coincide |
| t04-p2 | T4 p. 2 | `H = A'B' + AB + A'B` | igual | coincide |
| t04-p3 | T4 p. 3 | `F(A,B,C,D) = A'B + AC'D + AB'C` | igual | coincide |
| t04-p6-f | T4 p. 6 | `F(A,B,C) = A'B'C' + AB'C' + AB'C + ABC` | igual | coincide |
| t04-p6-g | T4 p. 6 | `G(A,B,C) = A'BC + AB'C + ABC' + ABC` | igual | coincide |
| t04-p7-p1 | T4 p. 7 | `P1 = A'BC' + … + ABC = A + B` | igual | coincide |
| t04-p7-p0 | T4 p. 7 | `P0 = A'B'C + … = A + B'C` | `PO = …` (letra O por cero; la función sí coincide) | **discrepa** |
| t04-p14 | T4 p. 14 | `Y = A1A2A3A4A5 + …` (Times) | `ALA2A3A4A5 + … ALA2ZA3A5A6 …`, con aviso (47 caracteres frente a 45 símbolos) | **discrepa** (marcada) |
| t05-p2-a | T5 p. 2 | `F = A'B'C' + A'BC + AB'C' + AB'C + ABC` | igual | coincide |
| t05-p2-b | T5 p. 2 | `F = B'C' + AB' + BC` | igual | coincide |
| t05-p3 | T5 p. 3 | `F = BC' + A'B'C` | igual | coincide |
| t05-p7 | T5 p. 7 | cadena de 3 tramos con barras | igual | coincide |
| t05-p8 | T5 p. 8 | `H = A + A'BC = A + BC` | igual | coincide |
| t05-p10 | T5 p. 10 | `Z = ABC + ABC' + AB'C + A'BC + A'BC'` | igual | coincide |
| t05-p11 | T5 p. 11 | `F = A + C = A + A'C = A(B+B') + A'C = AB + AB' + A'C` | igual | coincide |
| t05-p12 | T5 p. 12 | `G = A'C' + AC + B'` | igual | coincide |
| t04-p2-tabla | T4 p. 2 | tabla A B H (4 filas) | igual | coincide |
| t04-p8-tabla | T4 p. 8 | tabla A B \| OUT (texto, 4 filas) | igual (con dudosos: sale para revisar) | coincide |
| t05-p2-tabla | T5 p. 2 | tabla A B C \| F (texto, 8 filas; el cero lleva punto) | igual (un «\|» leído «1» se descarta por posición; sale para revisar) | coincide |

Fuera del alcance del lector (no cuentan en el alcance; la prueba exige que **no** den lectura):

| Id | Página | Por qué | Lo que hace el motor |
|---|---|---|---|
| t03-p3 | T3 p. 3 | `OUTPUT = -(D + C(A+B))`: «-» como negación | no lee (carácter «-») |
| t05-p14-g | T5 p. 14 | `Gn = Gn+1 + …`: subíndices «n+1» | no lee (símbolos que no cuadran con barras) |
| t05-p14-l | T5 p. 14 | ídem (`Ln+1`) | no lee |
| t05-p15-g | T5 p. 15 | ídem (`Gn+2`, `An+1`) | no lee («2» no es constante) |
| t05-p15-l | T5 p. 15 | ídem | no lee |
| t04-p6-tabla | T4 p. 6 | `A B C \| P1 P0` con 5 de las 8 filas | no lee (tabla incompleta) |

Recuento: **en el alcance 22; coinciden 20; discrepan 2; sin soporte 0 (de las 22); fuera
del alcance 6**, que fallan cerrado. `test_recuento` comprueba estas cifras contra las listas
de la prueba. Una coincidencia valida solo ese recorte de esa página a 200 ppp.

## 3.1 Defectos encontrados en este corte

- Las cajas por carácter del hOCR de Tesseract no sirven junto a las barras (una «B» de
  160 px de ancho): ahora las barras se borran antes del OCR y las posiciones salen de las
  columnas de tinta. Subió la oficial de 11/19 a 17/19 expresiones.
- Imagen en blanco → Tesseract inventó «Oo» (83 %) y salía como expresión sin marca.
  Corregido (sin tinta, no se lee) con regresión.
- `comparar` con una tabla: `TypeError` (`variables()` devuelve tupla). Corregido.
- El lector de la marca PNG devolvía la marca sin recorrer el resto del fichero (un PNG sin
  `IEND` pasaba). Ahora valida el fichero entero.
- `lectura.py` usaba coma flotante (confianzas, umbrales 0,25/0,6/0,75, medianas), y el paquete `domain/digital` es exacto por regla (`test_dl0_boolean.py::test_paquete_digital_puro_y_sin_float`). Lo cazó el CI local (no estaba en mis ejecuciones dirigidas). Ahora las razones son `Fraction` o productos cruzados y la confianza llega al dominio como % entero, truncado hacia abajo en la aplicación (solo puede volver un glifo más dudoso). Las cifras de §1 y §3 se volvieron a medir después: iguales.
- Una ordenación de barras que no hacía nada (la mutación la delató como equivalente):
  quitada.

## 4. Lo que NO está demostrado (ni hecho)

- **Esquemas** desde imagen (§13.3.1, OpenCV + Ollama), mapas de Karnaugh, diagramas de
  estados y cronogramas (§13.6): **sin empezar**. Ollama no está instalado; el cliente con
  `images` no existe.
- **Interfaz** (corte 2): no hay **recorte ni enderezado** de la imagen (§13.4 paso 2) ni
  **superposición** del borrador sobre ella con la confianza de cada elemento (paso 3): las
  dudas salen en una lista. La barra es de actividad, sin porcentaje (Tesseract no da
  progreso). Probada solo offscreen (sin pantalla real ni lector de pantalla).
- **Manuscrito y fotos**: no evaluados (solo impreso y dibujado por ordenador). No se espera
  que el corte 1 los lea bien; fallará cerrado o con marca, pero tampoco eso se ha medido.
- **Umbral de aceptación** del §13.5: no fijado (lo acuerda la persona responsable). Las
  cifras de §1 y §3 son medidas, no un aprobado.
- **0 silenciosas** se ha medido en 120 + 60 expresiones sintéticas y 22 recortes oficiales;
  no demuestra que no haya lecturas erróneas sin marca en otras imágenes. La comprobación
  independiente de las barras (columnas de tinta) no cubre un carácter **sustituido** por
  otro del mismo tamaño (p. ej. «P0» → «PO»): eso solo lo para la confianza o la revisión.
- Las cadenas con tramos **equivalentes** pero leídos mal no se detectan (la comprobación de
  tramos solo ve los no equivalentes).
- Otros sistemas: Tesseract 5.3.4 de Ubuntu 24.04 en Linux; Windows y macOS **no probados**
  (en `digital.yml` esas máquinas no instalan Tesseract y las pruebas de OCR se saltan).
- La huella de la marca detecta daños y cambios sin rehacerla; **no** autentica el origen.
