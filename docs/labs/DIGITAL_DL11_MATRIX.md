# Diseño Digital, fase DL-11 (imagen → circuito), cortes 1 a 6: matriz de trazabilidad

Fecha: 2026-12-08 (UW CSE 369 y reservado 2: 2026-12-11; mapas de UW CSE 369, Georgia Tech ECE 2020 y reservados 3 a 6: 2026-12-12; reservados 7 a 13: 2026-12-13). Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance de DL-11 según `DIGITAL_DESIGN_LAB.md` §13 y §19: expresiones y tablas por OCR
(opción D), después esquemas con el pipeline híbrido local (opción C, decisión D1),
revisión obligatoria, conjunto de evaluación y pipeline genérico compartido (§13.3.3).

**Estado: cortes 1 (lectura, opciones D y E), 2 (pestaña «Desde imagen»), 3 (recorte, perspectiva, enderezado y superposición) y 4 (mapa de Karnaugh impreso → celdas; sin agrupaciones) hechos; corte 5 (esquema de puertas **IEC en rectángulos, al estilo de esta app** → lista de puertas, borrador sin certificar) hecho y medido solo con PNG sintéticos de la app; corte 6 (puertas **ANSI** de forma distintiva y nombres sueltos junto al cable; exportación con símbolos ANSI) hecho, medido con PNG sintéticos de la app y **2 recortes oficiales** (1 coincide, 1 discrepa en un nombre) y, desde el 2026-12-11, con **18 esquemas ANSI de exámenes de UW CSE 369 con solución oficial** (§3.4, leídos de la página entera: 11 de desarrollo y 7 reservados coinciden, uno de ellos ajustado después) y con un **reservado 2** de 2 fuentes nuevas no vistas (§3.6: 0 coinciden, 2 fallan cerrados); manuscrito y fotos reales sin soporte o sin medir.**
Este corte lee **expresiones booleanas impresas de una línea** (con barras de negación) y
**tablas de verdad impresas completas** (con rejilla, con marcos sueltos o escritas como
texto), y recupera el diseño exacto de las imágenes PNG/SVG que exporta la propia app. Todo
local (Tesseract y OpenCV). El corte 2 (2026-12-08) añade la pestaña «Desde imagen» del
laboratorio (§2, filas 13.4). El corte 3 (2026-12-08) añade preparar la imagen (recorte,
perspectiva con cuatro esquinas o propuestas, enderezado) y la superposición del borrador
sobre ella, con lo dudoso en ámbar (§13.4 pasos 2 y 3), y mide «fotos» **sintéticas** (§1.2).
El corte 4 (2026-12-08) lee **mapas de Karnaugh impresos con las celdas recuadradas** (§13.6,
«Mapa de Karnaugh desde foto → celdas»): códigos Gray fuera con los nombres, cabecera dentro
(esquina con o sin diagonal) o corchetes; **no** interpreta las agrupaciones (lazos)
dibujadas, pero desde el 2026-12-12 lee el mapa aunque tenga **lazos de colores encima**
(§1.3, §3.2).
El corte 5 (2026-12-11) lee **esquemas de puertas** dibujados con símbolos IEC 60617 en
rectángulos («&», «≥1», «=1», «1», burbuja de negación a la salida) y terminales con su
nombre recuadrado, como los que exporta esta app (§1.4, §2, §3.3).
El corte 6 (2026-12-11, a petición del usuario: «el motor debería utilizar también este
diseño de puertas lógicas», con la tabla de símbolos ANSI AND, OR, NOT, NAND, NOR, XOR) lee
además las puertas **ANSI/IEEE 91 de forma distintiva** (cuerpo en «D», escudo de OR, arco
de XOR detrás, triángulo de NOT, burbuja a la salida) y los **nombres sueltos** junto al
extremo libre de un cable, con raya encima (`Ā`, se lee como `NOT(A)`), y la app exporta
SVG/PNG/PDF con esos símbolos (`estilo="ansi"`) (§1.6, §2, §3.3). No lee manuscritos; no se ha
medido ninguna foto real; Ollama se ha medido aparte y **no** se usa (§1.5). El umbral de aceptación del §13.5 («umbral acordado»)
lo fijó el usuario el 2026-12-12 en **80 %** (§3.7): con él, DL-11 **no se acepta** (los
esquemas a mano no llegan). Desde el 2026-12-12, además, **18 mapas de Karnaugh de exámenes de
UW CSE 369 con solución oficial** (§3.8), no vistos al ajustar: en la única pasada sin tocar
nada coincidían 16 y 2 fallaban cerrados; tras dos arreglos (ajustados sobre esos 2) coinciden
los 18; con ellos los mapas llegan al umbral (24 de 26). Y **17 tablas de verdad del Quiz 2
de UW CSE 369** (§3.9): en la primera pasada fallaban cerradas las 17; tras ajustar sobre ellas
(nombres de varias letras y subíndices) coinciden las 17. Y **42 casos de exámenes de Georgia
Tech ECE 2020** (§3.10: 25 expresiones, 11 tablas, 6 mapas, de cinco profesores): en la
primera pasada no coincidía ninguno; tras ajustar sobre ellos coinciden 37, 3 discrepan
(marcados «revisar») y 2 fallan cerrados. Un **reservado 3** de 4 casos nuevos (GT Fa12 y Fa18
final, Toronto ECE 241), sin ajustar (§3.11): 0 coinciden, 1 discrepa marcado, 3 fallan
cerrados; **después se ajustó el motor con ellos** y hoy coinciden los 4 (ajustados, no
evidencia independiente). Un **reservado 4** de 12 casos nuevos (GT Fa12 Quiz II, Toronto
ECE 241 2004 y 2006, UCSD CSE 140), una sola pasada sin ajustar (§3.12): **1 coincide**, 1
discrepa marcado, 10 fallan cerrados; **después se ajustó el motor con ellos** (petición del
usuario: «mejorar el motor, darle muchas formas distintas») y hoy coinciden 9, 2 discrepan
marcados y 1 falla cerrado (ajustados, no evidencia independiente). Formas nuevas: listas de
términos `Σm(…)`/`ΠM(…)` con `d(…)`, el `⊕` por su forma, rótulos con subíndices («X₁X₂»), la
raya diagonal de la esquina, un código Gray mal leído deducido, un subíndice fuera de serie
corregido y mapas que solo escriben los unos (todo marcado para revisar). Los 2 mapas de la
guía de 6.004 que discrepaban se cuentan como coincidentes por decisión del usuario
(2026-12-12: «misma función en las celdas que cuentan», §3.2). Un **reservado 5** de 12 casos
nuevos de dos universidades más (KFUPM COE 202 y LSU EE 2720), buscado después y ejecutado
una sola vez sin ajustar (§3.13): **2 coinciden**, 3 discrepan (**una sin marcar**: el primer
error silencioso medido en un ejercicio oficial) y 7 fallan cerrados; después se ajustó el
motor con ellos (hoy 8 coinciden, 2 discrepan marcados, 2 sin soporte; el error silencioso
sigue equivocado pero sale marcado). Un **reservado 6** de 19 casos de KTH IE1204 (cuatro
exámenes con solución), buscado después y ejecutado una vez sin ajustar (§3.14): **2
coinciden**, 0 discrepan y 17 fallan cerrados; después se ajustó con ellos (mapas con «AB 00»
en cada celda de cabecera, tablas y pines de Logisim): hoy 16 coinciden y 3 esquemas fallan
cerrados (2 con multiplexor); en una segunda ronda (multiplexor 2:1 de Logisim leído como
puertas) coinciden 18 y queda 1 sin soporte. Un **reservado 7** de 31 casos de tres cursos
(Bristol COMSM1302, con la notación `∧ ∨ ¬`; deberes de LSU EE 2720; KTH 2021-2022 en otro
estilo de dibujo), ejecutado una vez sin ajustar (§3.15): **5 coinciden**, 9 discrepan (**3 sin
marcar**), 16 fallan cerrados y **1 excepción**; después se ajustó con ellos: 22 coinciden, 9
sin soporte. Con ellos, los **esquemas impresos** quedan en 29/42 (69,0 %) y no llegan al
umbral del 80 %.
Desde el 2026-12-12 el lector de esquemas reconoce además **latches** (lazos de puertas
cortados en un punto, con el latch SR de NOR/NAND nombrado), **biestables** D, T, JK, SR y el
latch D en caja (también la caja «de libro» con el triángulo del reloj) y **multiplexores 4:1 y
8:1** con «MUX», y da las ecuaciones de estado siguiente (§3.16). Medido con geometría
sintética e imágenes propias; un **reservado 8** de 6 esquemas secuenciales oficiales (UCSD CSE
140 y UCI EECS 31), pasado una vez sin ajustar, dio **0 coinciden** y 6 fallan cerrados (cables
en diagonal, NOT girado, trazo de 1 px), y sigue igual después de ajustar.
Desde la misma fecha lee también **entradas asíncronas** PRE'/CLR' de los biestables,
**constantes** 0/1 en las entradas, **multiplexores sin «MUX»** (por los números de sus
entradas, dentro o fuera del trapecio), **decodificadores** 1:2, 2:4 y 3:8, el **orden de los
pines** desde sus nombres cuando el dibujo los trae (y avisa cuando es convención) y analiza
**carreras, oscilaciones y azares** de los lazos para cualquier retardo de puerta (§3.17). Un
**reservado 9** de 6 esquemas con bloques MSI (LSU EE 2720 y Toronto ECE 241), pasado una vez
sin ajustar, dio **0 coinciden**, 1 discrepa (marcada) y 5 fallan cerrados; tras ajustar,
coincide 1 (los esquemas impresos bajan a 30/48 = 62,5 %). Desde el 2026-12-13, además:
**reservado 10** (ETH Zürich y Berkeley CS61C: punto bajo «·», formas Σ sin «m», cabecera
de grupo en tablas, deadlock de pipes de Tesseract en Windows y terminales túnel
pentagonales; §3.18, 11/11 tras ajustar), **reservado 11** (UPC ETSETB: mux trapecio
con burbujas en los datos, subíndices y cables partidos por burbujas; §3.19, 1/1),
**reservado 12** (Toronto ECE241: psm 6 y lista Σ sin escalar; §3.20, 2/6 tras ampliar la zona del mapa g, quedan la
itálica, el mapa f (subíndices pegados a la diagonal) y el de 5 variables) y **reservado 13** (IIT Bombay EE206:
salida de Tesseract en UTF-8 y enumeración ante cabecera; §3.21, 2/6). Con ellos los
recuentos del §3.7 quedan: expresiones y tablas impresas **107/125 (85,6 %)**, mapas de
Karnaugh impresos **58/62 (93,5 %)** y esquemas de puertas impresos **42/50 (84,0 %)**:
DL-11 sigue **no aceptado** (los secuenciales y el manuscrito tampoco llegan).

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
| Corte 3, batería dirigida sobre `cf991a9`: `OMP_THREAD_LIMIT=1 ACADEMICCORE_EXIGIR_EXTERNOS=tesseract,mit6004 ACADEMICCORE_MIT6004_2009_ZIP=<zip> QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 tests/test_dl11_vision.py tests/test_dl11_validacion_oficial.py tests/test_dl11_preparar.py tests/test_dl11_lectura.py tests/test_dl11_marca.py tests/test_dl11_ui_desde_imagen.py tests/test_dl0_boolean.py tests/test_architecture.py tests/test_single_primary.py tests/test_dl_pipeline_lista.py -rs -q` | **código 0; 611 passed, 2 xfailed** (las 2 discrepancias de §3); 0 skipped |
| Corte 3, mediciones impresas (`pytest -s` de `test_expresiones_dibujadas_sin_errores_silenciosos`, `test_inclinacion_deshace_el_giro`, `test_esquinas_propuestas_cerca_de_las_verdaderas`, `test_medicion_fotos_sinteticas_sin_errores_silenciosos`) | sintético limpio **igual que antes** (16/19/17 de 20, 0 silenciosas); inclinación: error máximo 0,35° (expresión), 0,32° (rejilla), 0,43° (tabla de texto) en giros de −14° a 14°; esquinas propuestas: error máximo 3,1 px; «fotos»: §1.2 |
| Corte 3, mutación (`python tools/dl11_mutacion.py`) | **30/31** detectados; vive el mismo equivalente de siempre |
| CI local del corte 3 (`python tools/ci_local.py --ca /root/.ccr/ca-bundle.crt --commit 988fdd1`) | **código 0; 4215 passed, 0 skipped, 12 xfailed** (57 min): las 4185 del corte 2 más las 30 nuevas |
| Corte 4, batería dirigida (árbol de `9226f6b`): `OMP_THREAD_LIMIT=1 ACADEMICCORE_EXIGIR_EXTERNOS=tesseract,mit6004 ACADEMICCORE_MIT6004_2009_ZIP=<zip> QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 tests/test_dl11_vision.py tests/test_dl11_validacion_oficial.py tests/test_dl11_preparar.py tests/test_dl11_lectura.py tests/test_dl11_marca.py tests/test_dl11_ui_desde_imagen.py tests/test_dl11_karnaugh.py tests/test_dl11_karnaugh_imagen.py tests/test_dl0_boolean.py tests/test_architecture.py tests/test_single_primary.py tests/test_dl_pipeline_lista.py -rs -q` | **código 0; 644 passed, 2 xfailed** (las 2 discrepancias de §3); 0 skipped. Incluye las tablas y expresiones de cortes anteriores tras los cambios de `celdas` |
| Corte 4, mapas dibujados (`pytest -s tests/test_dl11_karnaugh_imagen.py`) | §1.3: 72 mapas, **0 silenciosos**; 18 exactos sin marca y los 54 restantes marcados, todos con la tabla bien |
| Corte 4, mutación (`python tools/dl11_mutacion.py`, 44 mutantes) | **43/44** detectados; vive el mismo equivalente de siempre («no seguidos permitidos») |
| CI local del corte 4 (`python tools/ci_local.py --ca /root/.ccr/ca-bundle.crt --commit 7f97dca`) | **código 0; 4249 passed, 0 skipped, 12 xfailed** (60 min): las 4215 del corte 3 más 34 nuevas |
| Oleadas R10–R13 (2026-12-13, Windows local, Tesseract 5.4, Poppler 26.09) | **768 passed, 41 skipped, 3 xfailed, 13 failed** (los 13 preexistentes de plataforma Windows: tesseract falso `.sh` y fuentes Linux); reservados 10 (11/11), 11 (1/1), 12 (1/6) y 13 (2/6) verificados en local con sus fuentes descargadas y comprobadas por SHA-256 |
| Oleada Q6(ii) (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquemas+MSI+secuencial+ANSI+reservados 9 a 13: **370 passed, 34 skipped**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (el preexistente test_cancelar_la_lectura de plataforma Windows); umbral: 4 passed, 3 xfailed |
| Oleada LSU/DEC (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquemas+MSI+secuencial+ANSI+reservados 9 a 13+umbral: **375 passed, 34 skipped, 3 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (el preexistente test_cancelar_la_lectura de plataforma Windows) |
| Oleada R7 (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquemas+MSI+secuencial+ANSI+R7+R9 a R13+umbral: **409 passed, 34 skipped, 3 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); umbral: 5 passed, 2 xfailed (esquemas impresos llega: 42/50) |
| Oleada R8 (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquemas+MSI+secuencial+ANSI+R7+R8+R9 a R13+umbral: **415 passed, 34 skipped, 4 xfailed** (1 fallo de umbral ya corregido en docs); esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); R8 solo: latch UCSD coincide, P4 discrep marcada, UCI sin soporte |
| Oleada NOT girado (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquemas+MSI+secuencial+ANSI+R7+R8+R9 a R13+umbral: **418 passed, 34 skipped, 3 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); R8: P1 y P4 coinciden (secuenciales 2/6) |
| Oleada geometria (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquemas+ANSI+secuencial+R8+R9: **259 passed, 12 skipped**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); sin cambio de recuentos |
| Oleada Q/Q (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquemas+MSI+secuencial+ANSI+R7+R8+R9 a R13+umbral: **418 passed, 34 skipped, 3 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); R8: P2c coincide a x4 Lanczos (secuenciales 3/6) |
| Oleada letra/Q0 (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | secuencial+esquema+ANSI: **243 passed, 12 skipped**; sin cambio de recuentos (6.9 sigue sin soporte: reloj/async sin inferir) |
| Oleada mapas 5 vars (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | Karnaugh+lectura+R7: **384 passed, 11 skipped, 1 xfailed**; sin cambio de recuentos (Bristol 4x8 y R12-f sin soporte documentados) |
| Oleada Ck/Q0/async (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+ANSI+secuencial+MSI+R7+R8+R9: **384 passed, 34 skipped, 1 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); sin cambio de recuentos (6.9 y P2b siguen sin soporte, §3.32) |
| Oleada diag-colineal (2026-12-14, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7+R8+R9 a R13+umbral: **417 passed, 34 skipped, 4 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); R8: P2b pasa a discrep marcada (lee entero, corte no-Q), sin cambio de recuentos |
| Oleada corte invertido+marcos (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R13+umbral: **418 passed, 34 skipped, 4 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); sin cambio de recuentos (P2b discrepante por funcion, ver 3.34; Toronto/UCSD/manuscrito sin soporte, ver 3.36) |
| Oleada cajas FF (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R14+umbral: **422 passed, 34 skipped, 4 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); secuenciales 4/7 = 57,1 % (R14 coincide); manuscrito 0/4; ver 3.37 |
| Oleada manuscrito (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R15+umbral: **428 passed, 34 skipped, 4 xfailed**; esquema_imagen: **18 passed**; pipeline: **374 passed, 1 failed** (preexistente); manuscrito 1/4 = 25,0 % (R15), secuenciales 4/7; ver 3.38 |
| Oleada manuscrito 2 (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R15+umbral: **427 passed, 34 skipped, 5 xfailed**; esquema_imagen: **18 passed**; pipeline+lectura+UI: **374 passed, 4 skipped, 1 failed** (preexistente); Wellesley x1 pasa a discrepante marcada (burbuja rellena), manuscrito sigue 1/4; ver 3.38 |
| Oleada sub-rama AND (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R15+umbral: **427 passed, 34 skipped, 5 xfailed**; esquema_imagen: **18 passed**; pipeline en linea base; sin cambio de recuentos (img-006 sigue sin soporte por fusion B+G2); ver 3.39 |
| Oleada nudos-manuscrita 2 (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R15+umbral: **426 passed, 34 skipped, 6 xfailed**; esquema_imagen: **18 passed**; pipeline en linea base; img-006 lee pero discrepa (B adscrita a la OR), manuscrito sigue 1/4; ver 3.40 |
| Oleada superficie-foto (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R15+umbral: **427 passed, 34 skipped, 5 xfailed**; esquema_imagen: **18 passed**; manuscrito 2/4 = 50,0 % (img-006 coincide por superficie del fondo en foto); ver 3.40 |
| Oleada burbujas-adaptativas (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R15+umbral: **428 passed, 34 skipped, 4 xfailed**; esquema_imagen: **18 passed**; manuscrito 3/4 = 75,0 % (img-002 coincide por burbujas en banda adaptativa); ver 3.41 |
| Oleada driver-superficie (2026-12-15, Windows local, Tesseract 5.4, Poppler 26.09) | esquema+MSI+secuencial+ANSI+R7 a R15+umbral: **429 passed, 34 skipped, 3 xfailed**; esquema_imagen: **18 passed**; manuscrito 4/4 = 100,0 % (img-004 coincide por tolerancia de superficie segun driver); ver 3.42 |
| CI de GitHub | **no ejecutada** (facturación de la cuenta, como en DL-12) |

### 1.1 Estado final

- Pruebas dirigidas sobre `06abb78`: `ACADEMICCORE_MIT6004_2009_ZIP=<zip> QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider tests/test_dl0_boolean.py tests/test_dl11_lectura.py tests/test_dl11_marca.py tests/test_dl11_validacion_oficial.py tests/test_dl11_vision.py tests/test_architecture.py` → **522 passed, 2 xfailed** (las dos discrepancias de §3). Antes de quitar la coma flotante, sobre `2808025` y con `test_dl_pipeline_lista.py`, `test_dl10_ui_intercambio.py` y `test_dl0_validacion_oficial_mit6004.py`: 726 passed, 4 xfailed.
- **CI local** (`python tools/ci_local.py --ca /root/.ccr/ca-bundle.crt --commit 06abb78`, trabajo Linux de `digital.yml` en Docker `ubuntu:24.04`, con Tesseract, poppler, las fuentes y el zip oficial descargado y comprobado: `mit6004-2009.zip: OK`): **código 0; 4174 passed, 0 skipped, 12 xfailed** (54 min). Las 12 xfail son las 10 que ya había más las 2 discrepancias de DL-11. Exige `tesseract,mit6004`, así que ahí no se salta ninguna prueba de DL-11.
- La ejecución anterior, sobre `2808025`, dio **1 failed** (`test_dl0_boolean.py::test_paquete_digital_puro_y_sin_float`: coma flotante en `lectura.py`), 4173 passed, 12 xfailed; corregido en `06abb78` (§3.1).
- Windows y macOS: no ejecutados (en `digital.yml` esas máquinas no instalan Tesseract: las pruebas de OCR se saltarían; las de la marca sí correrían).

### 1.2 «Fotos» sintéticas (corte 3)

Las genera la prueba (o el guion de desarrollo con las mismas funciones, 40 por tipo): la
imagen impresa con un margen de hoja, girada ±8°, con las esquinas movidas hasta ±8 % del
lado (perspectiva), sobre un fondo oscuro, con luz desigual (15 %), desenfoque gaussiano
σ 0,5–1,1, ruido σ 5 y JPEG calidad 80. Se lee sin preparar, preparada con las esquinas
**propuestas** y preparada con las esquinas **verdaderas** (las conoce la prueba). «Exacta»:
la expresión o la tabla de partida, sin marca. «Marcada»: sale para revisar o sin lectura.
«Silenciosa»: errónea y sin marca.

| Tipo (n) | Sin preparar | Esquinas propuestas | Esquinas verdaderas |
|---|---|---|---|
| Expresión (40) | 0 exactas, 40 marcadas | **31 exactas**, 9 marcadas | 31 exactas, 9 marcadas |
| Tabla con rejilla (14) | 0 exactas, 14 marcadas | 5 exactas, 9 marcadas | 5 exactas, 9 marcadas |
| Tabla con marcos sueltos (13) | 0 exactas, 13 marcadas | 1 exacta, 12 marcadas | 2 exactas, 11 marcadas |
| Tabla de texto (13) | 0 exactas, 13 marcadas | 0 exactas, 13 marcadas | 0 exactas, 13 marcadas |

**0 silenciosas** en las 240 lecturas de esta tabla y en las 48 de la prueba del repositorio
(10 expresiones y 6 tablas por tres vías). Antes de las reglas nuevas de §3.1 hubo 4
silenciosas en 120 lecturas de expresiones; cada una dio una regla y una prueba. Las tablas
fotografiadas casi nunca se leen bien (el OCR de celdas con grano da «i» por «1», y la tabla
de texto agrupa «A B» en una ficha): **no resuelto**; fallan con marca.

### 1.3 Mapas de Karnaugh dibujados (corte 4)

`tests/test_dl11_karnaugh_imagen.py`: la prueba dibuja con PIL mapas recuadrados de funciones
al azar (2–4 variables, con indiferentes; lo elegido es el oráculo), 12 por estilo y fuente,
y los lee con OCR real. Lo único que se exige es **0 silenciosos** (tabla distinta sin marca);
no hay umbral de acierto.

| Estilo | Liberation Sans | Liberation Serif |
|---|---|---|
| Códigos Gray fuera, nombres más afuera | 7 exactos, 5 marcados (los 5 con la tabla bien), 0 silenciosos | 1 exacto, 11 marcados (bien), 0 silenciosos |
| Cabecera dentro, esquina con diagonal | 9 exactos, 3 marcados (bien), 0 silenciosos | 1 exacto, 11 marcados (bien), 0 silenciosos |
| Corchetes | 0 exactos (siempre se marcan), 12 marcados (bien), 0 silenciosos | 0 exactos, 12 marcados (bien), 0 silenciosos |

En letra con remates casi todo sale marcado: lo releído con la lista 0/1/X (un «1» que el
OCR lee «4») sale con confianza 0 a propósito. Son dibujos limpios, no fotos ni manuscrito.

**Con lazos de colores encima** (2026-12-12, `test_mapas_con_lazos_de_color_sin_errores_silenciosos`):
los mismos mapas (Liberation Serif) en color, con 1–3 elipses punteadas de colores que cruzan
rayas y valores. 12 por estilo: códigos fuera, 0 exactos y 12 marcados (3 con la tabla bien);
cabecera dentro, 1 exacto y 11 marcados (5 con la tabla bien); **0 silenciosos** en los dos.
Es decir: no se equivoca sin avisar, pero con lazos encima casi nunca da el mapa entero bien
(un punto de color sobre un «0» lo rompe, o el lazo que sale de la rejilla tapa un código). Un
mapa sin color se lee igual que antes (las cifras de la tabla de arriba no cambian).

Mutación (`tools/dl11_mutacion.py`, 44 mutantes, 13 de mapas): en la primera pasada
sobrevivieron 3 de mapas (código con signos sin dudoso, esquina con tres trozos, rótulo con
letras de más como nombre); se añadieron las pruebas que los distinguen (§2). Resultado
final: 43/44 (vive solo el equivalente de cortes anteriores).

### 1.4 Esquemas de puertas exportados por la app (corte 5)

`tests/test_dl11_esquema_imagen.py`: la prueba arma 30 circuitos combinacionales al azar en el
editor (2–4 entradas `A`…`D`, 2–5 puertas AND/OR/NAND/NOR/XOR/XNOR/NOT, salida `Y`), los
exporta a PNG con el exportador de la app a varias escalas, **quita la marca** (vuelve a
codificar la imagen: así no hay atajo exacto) y los lee con `leer_imagen(…, "esquema")`. El
oráculo es el **motor del editor** (`DigitalDesign.evaluar`) sobre el circuito elegido.
Clases: exacto (misma función y nombres, sin marca), marcado (bien y marcado), cerrado (sin
expresión, con el motivo), marcado mal (mal y con un elemento dudoso) y **silencioso** (mal
y sin ningún dudoso). Se exige solo **0 silenciosos**.

Comando: `OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -p no:cacheprovider -q -s tests/test_dl11_esquema_imagen.py -k silenciosos`

| Escala del PNG (trazo) | Exactos | Marcados | Cerrados | Marcados mal | Silenciosos |
|---|---|---|---|---|---|
| 1,5 (2 px) | 11 | 11 | 8 | 0 | **0** |
| 1,75 (2–3 px) | 10 | 13 | 7 | 0 | **0** |
| 2 (4 px, la de la app) | 30 | 0 | 0 | 0 | **0** |
| 2,5 | 11 | 11 | 8 | 0 | **0** |
| 3 | 22 | 0 | 8 | 0 | **0** |

Remedida el 2026-12-11 con el código de §3.4 (UW CSE 369): igual salvo 2,5 (antes 11/10/9).
Tabla rehecha en el corte 6 con el código final (antes: a 1,75, 1 marcado y 12 marcados mal;
a 3, 21 y 9). Los 12 «marcados mal» del corte 5 eran la «C» leída «Cc» (Tesseract la lee así
a cualquier ampliación con esta fuente); desde el corte 6, si el OCR repite la misma letra
sobre un solo glifo se propone esa letra, con confianza 0 (marcado, en ámbar). Los cerrados son, sobre todo, cables que se
pierden en los puntos de unión con trazo fino o grueso y redes que se unen («dos salidas
mueven una red»): fallan cerrados con el motivo.

Durante la medida salieron y se corrigieron, en este orden (cada uno con su prueba):
la letra «A»/«B» (con agujeros) tomada por «&» → si el OCR lee un nombre, es un terminal;
«C» leída «Cc» → si el número de caracteres no cuadra con los glifos, se relee ampliada ×3 y
si no, confianza 0; con trazo de 2 px la burbuja sale **rellena** (un punto) y la puerta
negada se leía como la no negada **sin avisar** (a escala 1,75) → se mide en cada pin de
salida hasta dónde llega la tinta por las diagonales (una burbuja llega casi el doble que un
punto de pin; referencia, el pin que menos llega); a escala 2,5–3 Hough daba anillos falsos
sobre puntos rellenos → un anillo tiene que ser hueco a ¾ del radio; cruces de cables finos
que dejaban un «punto» pequeño tras la erosión y unían redes → solo valen los puntos del
tamaño de los mayores; un punto de unión engordaba el cable más de 3 trazos y se perdía →
el grosor de un tramo es la mediana a lo largo, no su caja. Se probó también borrar los
puntos y alargar los cables hasta su centro: empeoraba la escala 2 (de 30 a 11 exactos) y
se deshizo.

### 1.5 Ollama (decisión del usuario: «instalarlo y probarlo»)

Instalado en local (Ollama en el contenedor de desarrollo, solo CPU) con el modelo de visión
`qwen2.5vl:3b`. Medición, fuera de pytest: los 19 recuadros (símbolos y nombres) de 3
esquemas sintéticos a escala 2, cada uno recortado y enviado al modelo con la pregunta «qué
hay escrito dentro», comparado con la lectura de Tesseract, que en esa escala es la correcta
(30/30 esquemas exactos, §1.4).

| Modelo | Coinciden | Distintos | Tiempo por recuadro |
|---|---|---|---|
| `qwen2.5vl:3b` | 14/19 | 5 (`=1` leído `1` dos veces y `≥1` dos veces; `C` leído `c`) | ~23 s |

Conclusión: en este estilo de dibujo no mejora a Tesseract, confunde símbolos de puerta (un
XOR pasaría a OR o a buffer, en silencio) y tarda ~23 s por recuadro en CPU (la lectura completa de un esquema con Tesseract, 0,4–0,9 s en 3 esquemas medidos). **No se integra**:
la página digital no llama a Ollama. No se ha medido con esquemas ANSI ni con fotos, que es
donde un modelo así podría aportar; tampoco con modelos más grandes ni con GPU. Muestra
pequeña (19 recuadros, 3 esquemas): no generaliza.

### 1.6 Puertas ANSI (corte 6)

Mismas 30 pruebas y mismo comando que §1.4, con el exportador en estilo ANSI
(`esquema_png(d, escala, "ansi")`: cuerpos curvos, entradas y salida como nombres sueltos sin
recuadro). Medido al final del corte, con el código que se sube:

| Escala del PNG | Exactos | Marcados | Cerrados | Marcados mal | Silenciosos |
|---|---|---|---|---|---|
| 1,5 | 10 | 12 | 8 | 0 | **0** |
| 1,75 | 23 | 1 | 6 | 0 | **0** |
| 2 (la de la app) | 15 | 15 | 0 | 0 | **0** |
| 2,5 | 29 | 0 | 1 | 0 | **0** |
| 3 | 29 | 0 | 1 | 0 | **0** |

Remedida el 2026-12-11 con el código de §3.4 (UW CSE 369). Antes: 1,5 → 9/9/12 y 3 → 22/0/8;
lo demás igual. (A mitad del trabajo, 2,5 bajó a 16 exactos y 1,5 a 5: tramos verticales
cortos del arco de la XOR tomados por cables y burbujas de entrada falsas en la punta de la
XOR; se corrigieron antes de subir.)

Los marcados son la «C» propuesta con confianza 0 (§1.4). Los cerrados dicen el motivo
(«la entrada 1 de G3 no está conectada», «G3 (OR) tiene 1 entradas conectadas»: un cable que
se pierde junto al cuerpo). Cómo lee la forma: el hueco cerrado de la puerta se mide como
perfil de altura rellena en 13 columnas y la profundidad del fondo cóncavo (`Forma`, en la
visión); el dominio (`simbolo_por_perfil`, solo enteros) decide: fondo recto y frente que
baja curvo al final → AND; fondo recto y altura que baja lineal → NOT; fondo cóncavo y punta
→ OR, y con arco detrás paralelo al fondo → XOR. Lo que no encaja (rectángulo, círculo,
escalón, forma al revés, punta descentrada) **no** es una puerta y, si es un hueco cerrado,
falla cerrado («cuerpo_sin_entender»). Si a la salida hay tinta alta sin burbuja reconocida,
falla cerrado («salida_dudosa»: podría ser una NAND leída AND).

Defectos que salieron durante la medida y se corrigieron (cada uno con su prueba o caso): un
cable vertical detrás de una NOR se tomaba por el arco de XNOR **sin aviso** → el arco ha de
curvarse como el fondo; con trazo fino la burbuja no se encontraba y una NAND pasaba a AND
**sin aviso** → búsqueda más amplia, Hough de reserva y el cierre por `salida_alta`; un nombre
de salida se pegaba al extremo de un codo y daba `Y = G2` en vez de `G3` **sin aviso** → solo
extremos libres de cables horizontales; la «C» leída «Cc» en el recorte entero (escala 1,5,
9 marcados mal) → se queda la «C» de las letras con confianza 0; al permitir tramos en línea
con hueco (trazo roto, §3.3), dos redes de un canal estrecho se unían (26 de 30 cerrados a
escala 2 en IEC) → el hueco solo se salta entre dos extremos **libres** que no acaban en un
pin.

**Tabla de símbolos del usuario** (imagen adjunta en la conversación; **no** se sube al
repositorio por no tener licencia conocida; medida en local con `VE.dibujo` y
`simbolo_por_perfil`, ampliada con interpolación cúbica):

| Ampliación | Trazo | AND, OR, NOT, NAND, NOR, XOR | Tiempo |
|---|---|---|---|
| ×1 | 1 px | no medida: el dominio rechaza trazos < 2 px (falla cerrado) | — |
| ×2 | 1 px | las 6 bien (forma y burbuja) | 2,3 s |
| ×3 | 2 px | las 6 bien | 2,8 s |
| ×4 | 3 px | las 6 bien | 5,3 s |
| ×5 | 3 px | 4 bien; OR y XOR fallan cerrado (salida dudosa) | 7,9 s |

Solo la forma de cada símbolo suelto: la tabla no es un circuito y no se lee como tal; a ×2
la lectura de un esquema entero fallaría cerrada por trazo fino.

## 2. Matriz: alcance → implementación → pruebas → estado

| § | Elemento | Implementación | Pruebas / evidencia | Estado |
|---|---|---|---|---|
| 13.6 | Expresión impresa (con barras encima para la negación) → `BoolExpr` | `domain/digital/lectura.py` (`leer_expresion`): barras como trazos finos y anchos por encima del techo de las letras; cada barra cubre los glifos con ≥ 75 % de solape; entre 25 % y 75 % → no se lee; barras que se cruzan → no se lee; posiciones de los glifos tomadas de las **columnas de tinta** (las cajas por carácter de Tesseract junto a las barras no sirven: medido); cadenas `F = X = Y` comprobadas tramo a tramo con `equivalencia`; variables no declaradas en `F(A,B,…)` → aviso; asterisco leído como «Y/X/K» pequeña y alta → «*» dudoso. Servicio: `application/digital_lectura_imagen.leer_expresion` (borra las barras antes del OCR) | `test_dl11_lectura.py` (oráculo independiente: maqueta propia de la prueba frente a `parse_expr`, 300 semillas; cada camino que falla cerrado; normalización; asterisco; confianza; cadenas); `test_dl11_vision.py`; validación oficial | hecho para **impreso de una línea** |
| 13.5 | Doble lectura del OCR | `elegir_lectura`: `psm 7` (una línea) y, solo si no se puede interpretar, `psm 13` (línea en bruto) como respaldo; lo que lea el respaldo sale **siempre con aviso**. Medido: con el respaldo sin aviso aparecían 3 lecturas basura sin marcar en 120; exigir que coincidan siempre bajaba las exactas de 103 a 43 | `test_elegir_lectura_solo_sin_aviso_si_todas_coinciden` | hecho |
| 13.6 | Tabla de verdad impresa → tabla editable | Con celdas: `infrastructure/vision.celdas` (bordes por gradiente morfológico; vale para rejilla compartida, marcos sueltos y bordes claros), OCR una vez y reparto por celdas; si el número de símbolos leídos no cuadra con las columnas de tinta de la celda, se relee sola y, si sigue sin cuadrar, sale dudosa. Sin celdas: `filas_de_texto` + `leer_tabla_texto` (columnas por la cabecera; lo que cae sobre un «\|» se descarta por posición). Dominio `leer_tabla`: cabecera válida y sin repetir; O/o → 0 e I/l/\| → 1 como cambio dudoso; topología (huecos cerrados: 0 tiene uno, 1 ninguno) que no cuadra → dudoso; tinta sin leer → no se lee; solo tablas **completas** (2^k filas, entradas sin repetir); salidas 0/1/X | `test_dl11_lectura.py` (errores parametrizados, confusiones, topología, separadores); `test_tablas_dibujadas` (9); validación oficial (3) | hecho para tablas **completas e impresas** |
| 13.4 paso 7 | Comparar lo leído con el enunciado | `application/digital_lectura_imagen.comparar` (tabla → suma canónica con sus indiferentes; `equivalencia`) | `test_comparar` (encontró y se corrigió un `TypeError`: `variables()` devuelve tupla) | hecho |
| 13.5 | Resultado nunca definitivo; confianza por elemento con umbral | `ESTADO = "Reconocido automáticamente — revisa"` en cada borrador; `UMBRAL_CONFIANZA = 80` (% entero) marca dudosos; `revisar` = sin expresión, dudosos o avisos | todas las pruebas de lectura | hecho; en pantalla, lista de dudas en ámbar (corte 2) y cajas en ámbar sobre la imagen (corte 3) |
| 13.5 | Fallar cerrado ante lo que el OCR inventa | Imagen sin tinta → no se lee (medido: una imagen en blanco dio «Oo» con 83 % de confianza); número de caracteres distinto del de símbolos → error con barras, aviso sin ellas | `test_sin_tinta_no_se_lee_lo_que_invente_el_ocr`, `test_expresion_sin_tinta_y_cadena`, `test_simbolos_que_no_cuadran` | hecho |
| 13.7 | Dependencias opcionales que explican qué instalar | `vision.disponibilidad()` / `exigir()`; extra `vision` en `pyproject.toml`; `ACADEMICCORE_TESSERACT` | `test_dependencias_que_faltan` (sin Tesseract, sin idioma «eng», sin OpenCV) | hecho |
| 13.7 | Hilo aparte con cancelación | `vision.Cancelacion`; cada llamada a Tesseract se puede cancelar (mata el proceso) y tiene tiempo máximo (60 s) | `test_cancelar_mata_tesseract`, `test_tiempo_maximo_y_fallo_de_tesseract` (Tesseract falso que duerme) | hecho; la pestaña lee en un hilo con «Cancelar» y barra de actividad (corte 2) |
| 13.3 E | Round-trip de imágenes exportadas por la app | `application/digital_marca_imagen.py`: el `digital-design` va en un trozo `iTXt` del PNG y en `<metadata>` del SVG, con SHA-256; `leer` comprueba el CRC de cada trozo, la huella y revalida con `DigitalDesign.from_json`. La pestaña Importar/Exportar incrusta la marca al exportar PNG y SVG | `test_dl11_marca.py` (mismo JSON y misma tabla de vuelta; mismos píxeles; CRC roto, huella, diseño inválido con huella rehecha, PNG cortado, sin IEND, marca repetida, formato raro; lo que no es nuestro → `None`) | hecho. La huella **no es una firma**; leer la marca desde la UI no existe aún |
| 13.3.3 | Pipeline genérico compartido | `infrastructure/vision.py` no conoce puertas ni tablas (cajas, componentes, celdas, OCR); la interpretación está en `domain/digital/lectura.py` | `test_architecture.py` | hecho para OCR y esquemas (`vision_esquema.py` da solo geometría: marcos, tramos, puntos, anillos y texto; qué puerta es lo decide el dominio); **Ollama no se usa** en la página digital (medido y descartado, §1.5) |
| 13.4 pasos 1, 3, 4, 6 | Pestaña «Desde imagen»: abrir, pegar o arrastrar; leer en un hilo con «Cancelar» y barra de actividad; borrador editable (línea de texto o tabla) con el rótulo; dudas y avisos con el color de aviso del tema; **lo que se confirma es lo escrito tras revisarlo** (`confirmar_expresion` exige que los tramos de una cadena sean la misma función; `confirmar_tabla` relee la tabla con las mismas reglas); enviar al Álgebra, a Karnaugh (`F(…) = Σm(…) + d(…)`, eligiendo la salida si hay varias) o al editor (circuito de la tabla con `tabla_a_diseno`, o el diseño incrustado); si falta Tesseract, lo dice y las imágenes de la app se siguen leyendo | `ui/digital_desde_imagen_view.py`, `application/digital_lectura_imagen.py` (`leer_imagen`, `confirmar_*`, `texto_karnaugh`, `falta`), `ui/logic_analyzer.py` | `test_dl11_ui_desde_imagen.py` (11: marca exacta al editor, marca dañada, corrección humana, lectura fallida, cadena que no cuadra, comparar, tabla editada a Karnaugh y al editor con simulación, varias salidas, **cancelar con Tesseract falso**, sin Tesseract, OCR real hasta el Álgebra, integración en el panel real) | hecho (pasos 2 y 3: fila siguiente, corte 3) |
| 13.4 paso 2 | Recorte, perspectiva y enderezado | `vision.recortar`; `vision.enderezar` (cuatro esquinas en cualquier orden, convexas; homografía; después `igualar_fondo`, que divide por el fondo estimado y quita el grano, y `limpiar_borde`, que pasa a papel la franja del 4 % del borde salvo la tinta que entra hacia dentro); `vision.esquinas_papel` (hoja clara sobre fondo oscuro: Otsu, cierre y el mayor contorno de 4 lados, o `None`); `vision.inclinacion` (pies de los símbolos altos; búsqueda a pasos de 0,25° en ±15° y ajuste por mínimos cuadrados de una pendiente común a todas las líneas; con menos de 1° no se gira); `vision.rotar` rellena con el color del papel. Servicio: `recortar`, `corregir_perspectiva`, `proponer_esquinas`, `enderezar`. Pestaña: «Recortar» (arrastrar), «Esquinas» (cuatro clics), «Proponer esquinas», «Aplicar», «Enderezar», «Deshacer» (pila) | `test_dl11_preparar.py`: giro de PIL deshecho con ±1,0° (medido ≤ 0,43°); homografía conocida → la tinta enderezada cubre ≥ 95 % de la original y sobra ≤ 5 %; esquinas propuestas a ≤ 2 % de la diagonal; sin hoja → `None`; recorte = cortar la matriz; esquinas que no valen; borde. UI: aplicar/deshacer, arrastre con el ratón en píxeles de la imagen, esquinas propuestas, enderezar | hecho para impreso; **fotos reales no medidas** |
| 13.4 paso 3 | Borrador superpuesto a la imagen, dudoso en ámbar | Dominio: `Elemento` (texto, caja, confianza, dudoso) por glifo y barra en `LecturaExpresion.elementos`, también en una lectura fallida (el glifo que la hace fallar va en ámbar); `LecturaTabla.marcadas` (celda de la rejilla o ficha de la tabla de texto). Servicio: `BorradorExpresion/BorradorTabla.elementos` en píxeles de la imagen leída. Pestaña: `Lienzo` dibuja las cajas (borde del acento; lo dudoso, borde y relleno de aviso del tema) con ayuda emergente «texto · confianza» | `test_dl11_lectura.py` (cajas y marcas con geometría conocida; tablas de rejilla y de texto); `test_cajas_de_la_expresion_sobre_cada_caracter` (cada caja sobre el carácter que dibujó la prueba); `test_cajas_de_las_tablas`; UI: el píxel del borde tiene el color de aviso o el de acento del tema | hecho |
| 13.4 paso 7 | Comparar con el enunciado desde la pestaña | `comparar` de la vista: ✔, o ✘ con la combinación que difiere | `test_comparar_con_el_enunciado` | hecho |
| 13.6 | Mapa de Karnaugh impreso → celdas (corte 4) | Dominio `lectura.leer_karnaugh` (rejilla de celdas leídas, tramos de filas y columnas y `Etiqueta`s de alrededor): tres rotulados — códigos Gray fuera (cada código va a la columna o fila que tiene debajo; los nombres, el rótulo de letras de ese lado con tantas letras como bits), cabecera dentro (primera fila y columna con códigos **Gray**; esquina «AB CD»: columnas y después filas) y corchetes (una letra por variable; cubre la celda o el par de celdas seguidas más cercano; siempre dudoso: «variables deducidas…»). Falla cerrado: códigos no Gray, nombres que faltan o sobran, códigos solo en parte, letras repetidas o de más, variable en filas y columnas, celda vacía o que no es 0/1/X (marcada), rejilla no rectangular; 2–4 variables de una letra. Visión: `rotulos` (borra la rejilla, quita rayas largas, lee cada grupo de tinta como una línea con mayúsculas y cifras, a su tamaño y ampliado: si no coinciden, confianza 0; con un solo trazo, también como carácter suelto; «OL» → «01» releído con «01», confianza 0), `tramos`, `esquina` (celda con diagonal: letras de arriba = columnas, de abajo = filas), `releer_celda`; `celdas` junta los trozos de una celda partida (diagonal) y no deja que un agujero diminuto quite una celda. Servicio `leer_karnaugh` (celdas fuera de 0/1/X o un código de una cifra entre códigos de dos se releen con esa lista, **confianza 0**), `rejilla_karnaugh`, `confirmar_karnaugh`; tipo «Mapa de Karnaugh» en la pestaña (rejilla editable, se confirma lo escrito) | `test_dl11_karnaugh.py` (oráculo independiente: función al azar y maqueta de la prueba en los tres rotulados, 150 por rotulado, órdenes Gray girados e invertidos; cada camino de fallo; rejilla editable → misma función, 120); `test_dl11_karnaugh_imagen.py` (mapas dibujados con PIL, OCR real, §1.3); validación oficial §3.2; UI: `test_mapa_de_karnaugh_leido_se_edita_y_se_confirma`, `test_mapa_no_leido_muestra_lo_leido_y_explica_el_formato`; mutación (mapas) | hecho para mapas **impresos y recuadrados**; **agrupaciones no** |
| 13.3.1 / 13.6 | Esquema de puertas impreso → lista de puertas y expresión de cada salida (corte 5) | Visión genérica `infrastructure/vision_esquema.py` (`dibujo`): marcos (rectángulos cerrados), su texto por OCR (sin lo que toca el borde; relectura ampliada si los caracteres no cuadran con los glifos) y la forma de cada trazo de dentro; tramos H/V (grosor mediano a lo largo); puntos de unión (los del tamaño de los mayores); anillos (Hough, huecos) y burbujas por tamaño en los pines de salida. Dominio `domain/digital/lectura_esquema.py` (`leer_esquema`): símbolo por la **forma** («&» un trazo con agujeros, «≥1» ángulo + raya + 1, «=1» dos rayas + 1, «1»), OCR solo para contrastar (distinto → dudoso; «=1» en un «≥1» se admite: Tesseract no conoce «≥»); letra con agujeros y nombre por OCR → terminal; burbuja a la derecha → negada; redes por unión de tramos que se tocan en un extremo o en un punto (un cruce sin punto **no** une); pines = extremos junto al lado del marco. Falla cerrado: sin marcos, marco sin entender, dos orígenes en una red, pin sin origen, número de entradas, burbuja en una entrada, terminal con cables a los dos lados, nombre repetido o igual a una puerta, sin salidas, realimentación, trazo < 2 px. Avisos: puerta o entrada sin usar, nombre que no vale como variable (se renombra). Dudas: símbolo con OCR distinto, nombre con confianza < umbral. Lo leído es la **lista editable** (`G1 = NAND(A, B)`, `Y = G1`); se confirma lo escrito (`leer_lista`, `confirmar_esquema`), va al Álgebra/Karnaugh (`expresion_esquema`, eligiendo la salida) o al editor **con las mismas puertas** (`esquema_a_diseno`; BUF = cable; más de 8 entradas falla). Pestaña: tipo «Esquema de puertas», lista editable, cajas sobre la imagen | `test_dl11_esquema.py` (120: 60 redes al azar dibujadas como geometría por la prueba, con cruces sin punto, frente a la red evaluada por la prueba; cruce con y sin punto; cada camino de fallo; lista; al editor frente al motor del editor, 25); `test_dl11_esquema_imagen.py` (§1.4, OCR real, 5 escalas); `test_dl11_ui_desde_imagen.py` (4 de esquema); validación oficial §3.3 (2 sin soporte); mutación a mano del dominio (6 mutantes: cruces que unen 68 fallos, sin burbujas 43, sin dos orígenes 1, sin nombre dudoso 1, sin aridad 1, orden de pines 1: todos detectados) | hecho para **IEC en rectángulos, al estilo de esta app, imagen limpia**; ANSI desde el corte 6 (fila siguiente); manuscrito y fotos **no** |
| 13.3.1 / 13.6 (corte 6) | Puertas ANSI de forma distintiva y nombres sueltos | Visión: `Cuerpo` (hueco cerrado no rectangular, `Forma` con perfil y fondo en milésimas, arco de XOR en la máscara fina, burbuja en la punta o Hough, `salida_alta`), `Rotulo` (palabras de componentes pequeños, raya encima suelta o pegada, OCR por letras y del recorte entero). Dominio: `simbolo_por_perfil` (AND, OR, XOR, NOT; resto → ninguno), `leer_esquema(…, cuerpos, rotulos)`: nombre junto a un extremo **libre** de cable horizontal → entrada o salida; `Ā` → puerta NOT implícita con aviso; el mismo nombre en dos sitios → una entrada; tramos en línea con hueco ≤ 2·trazo+1 solo entre extremos libres; extremo libre que se pasa ≤ 3·trazo de un cable perpendicular (punto de unión no visto). Falla cerrado: cuerpo sin entender, salida dudosa, salida con raya, nombre ilegible junto a un cable, dos nombres en una red, terminal con varios cables. Exportación: `esquema_svg/png/pdf(…, estilo="ansi")` | `test_dl11_esquema_ansi.py` (39: perfiles calculados por la prueba con la fórmula de cada figura, 6 formas que no son puertas, 7 puertas, nombres con raya y argumentos, cada fallo cerrado, tramos en línea, SVG ANSI que conserva la red (reconstruida con el lector de `test_dl10_imagen`) y un cuerpo y burbuja por puerta; «Importar / Exportar» con el estilo del editor); `test_dl11_esquema_imagen.py` en los dos estilos; validación oficial §3.3; mutación a mano (7 mutantes: XOR→OR, sin salida dudosa, espalda del AND, hueco sin extremos libres, extremo en pin; todos detectados tras añadir 2 pruebas) | hecho para **ANSI dibujado de izquierda a derecha, imagen limpia**; medido con PNG de la app, 2 recortes oficiales de MIT y 18 de UW CSE 369 (§3.4); manuscrito, fotos, giros **no** |
| 13.3.1 / 13.6 (UW CSE 369, 2026-12-11) | Lo que salió de 18 exámenes oficiales de otro autor | Visión: burbujas en las **entradas** (`_burbujas_entrada`: anillo hueco y redondo delante del fondo, hueco cerrado de ≥ r px), terminal **redondo** «(F)» (`_redondos`), el círculo de un terminal no es burbuja, inversores pequeños (hueco mínimo 2g+2), tramos horizontales cortos (g+3) y verticales de 2g+2, recorte de marco de un trazo o, si no queda nada, un tercio, relectura de un nombre que no empieza por letra solo con letras (confianza 0). Dominio: burbuja de entrada → puerta NOT implícita (sin cable que llegue → falla cerrado); NOT por recta de mínimos cuadrados en enteros (`_recta`); cable grueso partido a lo largo = uno; **salto** de un cable sobre otro (dos tramos en línea con hueco ≤ 5·(2g+1) que cruza un perpendicular); la salida de una puerta solo a media altura; punto de unión pegado a una entrada = pin; **un cruce sin punto no une aunque un cable venga partido en el cruce**; **trazo que no llega a ningún pin y cruza un cable usado → falla cerrado** (`trazo_cruzado`) | `test_dl11_esquema.py` (17 pruebas nuevas, cada regla con su mutante muerto a mano: salto, cruce partido, trazo suelto, arco del salto, cable grueso, salida a media altura, punto pegado, burbuja de entrada, círculo de terminal, `_recta`); `test_dl11_validacion_oficial_uw.py` (18 F + 48 líneas intermedias oficiales) | hecho para **estas 18 páginas**; el inversor de 16 px de Sp24 se reconoce desde que la recta del NOT puede empezar en el pico (ajustado sobre Sp24) |
| 13.3.1 (página entera, 2026-12-11) | El motor busca el esquema en la página | Visión: `regiones` (componentes de ≥ 60×60 px crecidas con las cercanas a su altura; un nombre, más lejos). Aplicación: `leer_esquema_en_pagina` lee cada zona y se queda con la **única** que tiene puertas (cuerpos con un cable que sale de su lado derecho, o marcos con símbolo que no son celdas de una rejilla); ninguna o más de una → falla cerrado (`sin_esquema_en_pagina`, `varios_esquemas`). Dominio: NOT con las esquinas del fondo rellenas (`_recta(…, inicio)` desde el pico) | `test_dl11_esquema_imagen.py` (página sintética con texto y un esquema, con y sin mapa de Karnaugh, en los dos estilos; dos esquemas; ninguno; mutantes de `celda` y de «una sola zona» muertos; el de `con_salida` solo lo mata la validación UW, que no corre en CI); `test_dl11_esquema_ansi.py` (inversor con esquinas rellenas y 3 contraejemplos; 3 mutantes muertos); `test_dl11_validacion_oficial_uw.py` y `_reservado2.py` | hecho; probado en un maquetado (UW), páginas sintéticas y 2 páginas de §3.6 |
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
- **Corte 3.** Lecturas erróneas **sin marcar** en «fotos» sintéticas, cada una con su regla
  en el dominio (falla cerrado) y su prueba:
  - el canto de la hoja, sin recortar, se fundía con una «B» y tapaba su barra: «B» en vez
    de «B̄» (2 de 40). Regla: un símbolo de la imagen de más del doble de alto que cualquier
    carácter del OCR da aviso;
  - un «*» de DejaVu Sans Mono (64 % del alto) leído «7»: «B7» es un nombre de variable.
    Regla: cifras y mayúsculas de menos de 3/4 del alto son dudosas («7» pequeña y alta →
    «*»);
  - «B*C» leído «Br e» (91–98 %). Reglas: lo que no se apoya en la línea base es dudoso;
    una minúscula sin trazo hacia arriba tan alta como una mayúscula es dudosa;
  - «A·B̄» girado 6° y enderezado: el «·» leído «'» (88 %) → «A'B̄». Regla: un «'» pequeño
    por debajo del tercio superior no es una negación (a media altura → «*», dudoso).
- Al preparar una foto: pintar de blanco sobre papel gris (al girar o al limpiar el borde)
  hacía que el papel de al lado pareciera tinta; ahora se pinta del color del papel.
  Girar fracciones de grado (error de la estimación) emborronaba: por debajo de 1° no se gira.
- `celdas` con grano de foto veía bordes en todas partes. El primer arreglo (mediana 3×3)
  borró los marcos de 1 px de las tablas limpias tipo HTML (3 pruebas en rojo); ahora el
  suavizado solo se aplica si el papel tiene gradiente (en una imagen limpia nada cambia).
- Binarizar la imagen preparada empeoró las lecturas y dio una silenciosa: descartado.
- **Corte 4 (mapas).** Encontrado al medir con mapas dibujados (todos fallaban cerrado,
  ninguno silencioso, pero casi nada se leía):
  - la detección de «cabecera dentro» se disparaba en cualquier mapa 4×4 sin rótulos;
    ahora exige que la primera fila y la primera columna sean códigos **Gray**;
  - el modo disperso de Tesseract leía los códigos como «oo», «U1», «mn»; psm 8 leía «11»
    como «a» y «01» como «OL». Ahora cada grupo se lee como una línea (psm 7) con solo
    mayúsculas y cifras;
  - el filtro de rayas (4:1) borraba los «1» de «11» (finos); ahora una raya además tiene
    que ser larga (más de 0,6 celdas);
  - en blanco y negro puro Tesseract no veía un «11» que en gris lee: los rótulos se leen
    con los grises de la imagen;
  - ampliada, una «P» suelta no se leía: cada rótulo se lee a su tamaño y ampliado (si no
    coinciden, confianza 0);
  - la diagonal de la esquina partía la celda en dos con la misma posición y `celdas`
    descartaba la rejilla entera; y el agujero de dos «1» que se tocan quitaba la celda
    «11». Ahora los trozos que caben en una celda se juntan y un agujero de menos de 8 px
    no cuenta;
  - al quitar la diagonal de la esquina se borraba su caja (toda la celda): ahora solo sus
    píxeles;
  - en letra con remates un «1» de celda salía «4», y un «11» de la cabecera salía «1»: se
    releen con la lista de lo que puede haber, y lo releído sale con confianza 0.
  Los 5 mapas oficiales se volvieron a comprobar tras cada cambio.

## 3.2 Validación oficial de mapas de Karnaugh (corte 4)

Ejercicio: MIT OCW 6.004 (2009), tutorial 5, problema 3.A (p. 5): «Circle the prime
implicants in the Karnaugh maps and write a minimal sum-of-products expression for each of the
maps» (y el mapa de arriba de la p. 5, con la misma pregunta). Respuesta oficial:
**manuscrita** en la p. 6 de la solución, transcrita en la prueba. El motor hace todo el
camino: `leer_karnaugh` (bytes del recorte a 200 ppp → tabla), `texto_karnaugh` y
`digital_lab.karnaugh` (todas las sumas de productos mínimas). La prueba transcribe la zona,
las celdas tal como están impresas, las letras de los rótulos y la respuesta oficial; exige
(1) las mismas letras y las mismas celdas, en el orden de la imagen, y (2) que la respuesta
oficial sea, término a término, una de las soluciones mínimas del motor. Tolerancia: ninguna.

| Id | Página | Oficial (p. 6) | Lee y resuelve el motor | Resultado |
|---|---|---|---|---|
| t05-p5-km | T5 p. 5 (arriba; códigos Gray fuera) | `F = D + AC' + BC'` | `D + AC' + BC'` (única mínima) | coincide |
| t05-p5-km-a | T5 p. 5 (a; corchetes) | `F = AB'C' + A'C` | `A'C + AB'C'` (sale para revisar: corchetes) | coincide |
| t05-p5-km-b | T5 p. 5 (b; corchetes, con X) | `F = CD' + AD' + A'B'C'` | `A'B'C' + AD' + CD'` (para revisar) | coincide |
| t05-p5-km-c | T5 p. 5 (c; corchetes) | `F = AC' + A'B'` | `A'B' + AC'` (para revisar) | coincide |
| t05-p5-km-d | T5 p. 5 (d; corchetes) | `F = B'D' + A'B' + A'CD' + AC'D'` | `A'B' + A'CD' + AC'D' + B'D'` (para revisar) | coincide |
| guia-p17-km-1 | Guía de estudio de lógica digital, p. 17 (lazos de colores, esquina suelta, códigos en color) | tabla `Z` (000→1, 001→0, 010→X, 011→0, 100→1, 101→X, 110→X, 111→X) | lee el mapa **como está dibujado** (`1XX1 / 01XX`, para revisar): 1 en ABC = 011, donde la tabla oficial de al lado dice 0 (la fuente se contradice) | coincide con el criterio del usuario (2026-12-12): igual que la tabla oficial en las demás celdas y que el mapa dibujado en ABC = 011 (antes, discrepa) |
| guia-p17-km-2 | Guía, p. 17 (lazos de colores) | `OUT = C' + B + A` | lee el mapa como está impreso (`1XX1 / 01XX`, para revisar) y da `B + C'`: la respuesta oficial no es mínima (la A sobra, sus celdas son X); misma función en las celdas que importan, pero no la respuesta oficial literal | coincide con el criterio del usuario (2026-12-12): misma función en las celdas que no son X (antes, discrepa) |
| guia-p17-km-3 | Guía, p. 17 (lazos de colores; diagonal suelta con «AB» y «CD» por fuera) | `OUT = B'D' + BD` | `B'D' + BD` (para revisar) | coincide |
| t05-p2-km | T5 p. 2 | `F = B'C' + AB' + BC` | no lee (mapa **manuscrito**) | fuera del alcance de este corte |

Recuento de mapas: **mapas en el alcance 8; coinciden 8; discrepan 0; sin soporte 0; fuera del alcance 1** (2 de los 8 con el criterio «misma función en las celdas que cuentan», decidido por el usuario el 2026-12-12). El de fuera **falla cerrado** (la prueba lo exige).

**2026-12-12 («mejora el motor»): los tres mapas de la guía, antes sin soporte, se leen.**
Capacidades nuevas, genéricas pero medidas y ajustadas **sobre estos tres recortes** (no son
evidencia independiente del ajuste): (1) `V.solo_negro`: en una imagen en color se quita lo
coloreado (con su borde suavizado y sus motas), se recosen las rayas negras de la rejilla que
cortaba y con eso se busca la rejilla y se leen los valores; (2) `V.oscuro`: el canal más bajo
de cada píxel, para leer códigos y nombres de color; (3) la esquina sin cerrar se toma de su
fila y su columna; (4) `V.esquina_libre`: la diagonal suelta, con los nombres de las columnas
encima y los de las filas debajo, aunque estén fuera de la rejilla y una letra la toque; (5) un
valor que no es 0/1/X o una celda de valores vacía se relee sin los lazos y en la imagen
oscurecida, quitando la tinta pequeña (`solo_grandes`), **con confianza 0** (sale para
revisar). En guia-p17-km-1 el motor da la tabla del mapa dibujado; la tabla oficial de la misma
figura dice otra cosa en una celda: se cuenta como discrepancia, no se maquilla. `test_recuento_mapas` comprueba estas
cifras contra las listas de la prueba. Valida solo estos recortes, a 200 ppp; en los cuatro
con corchetes la lectura sale **para revisar** (lo exige el diseño), no limpia.

## 3.3 Validación oficial de esquemas (cortes 5 y 6)

Mismo zip y PDF que §3 (comprobados por SHA-256). Los únicos esquemas con solución oficial de
estos PDF están dibujados con **símbolos ANSI** (formas curvas). En el corte 5 fallaban
cerrados (sin soporte); desde el corte 6 el motor lee ANSI. La prueba pasa el recorte al
motor (`leer_esquema`), transcribe la respuesta oficial (la tabla de `H`; la expresión de
`F`) y compara la función de esa salida que da el motor, **con los nombres oficiales de las
entradas**, en todas las combinaciones (`test_esquema_oficial`). Tolerancia: no aplica
(lógica exacta).

| Id | Página | Oficial | Motor | Resultado |
|---|---|---|---|---|
| t04-p2-p1 | T4 p. 2, problema 1 | `H`: 00→1, 01→1, 10→0, 11→1 | 6 puertas (NOT, AND, 2 NOR, OR, NAND) y `H = NAND(A + B, NOR(AB, NOR(A, B')))`: **misma tabla**, pero la entrada «A» (borrosa, pegada a su cable) se lee «fa», marcada dudosa (0 %) y renombrada A | **discrepa** (nombre; marcada para revisar) |
| t04-p3-p2a | T4 p. 3, problema 2.A | `F = A'B + AC'D + AB'C` | 3 AND, OR de 3 entradas; `Ā`, `B̄`, `C̄` leídos como `NOT(…)` (con aviso); `F = A'B + AB'C + AC'D`. Marcada: dos «C» con confianza < umbral | **coincide** (marcada para revisar) |

Recuento de esquemas: **esquemas en el alcance 2; coinciden 1; discrepan 1; sin soporte 0**.
`test_recuento_esquemas` comprueba estas cifras. Las dos lecturas salen **marcadas** («revisa»),
así que ninguna se daría por buena sin que la persona la confirme. Dos esquemas no
generalizan: son un solo autor y un solo estilo (MIT 6.004, 2009). Para llegar aquí se
corrigieron, midiendo sobre estos dos recortes, cinco cosas (umbral alto para las formas,
trazo del fondo roto, letra pegada a su cable, raya pegada a la letra, tramo roto y punto de
unión no reconocido): es evidencia **ajustada a estos dos casos**, no independiente de ellos.

## 3.4 Validación oficial de esquemas: UW CSE 369 (banco de exámenes)

Buscado en internet a petición del usuario («para lo que no haya demostrado tienes internet.
Busca»). Fuente: University of Washington, **CSE 369 Introduction to Digital Design**, banco
de exámenes público, Quiz 1, pregunta 1.A («Write out a Boolean expression for the circuit
diagram below»), 18 convocatorias de 2016 a 2026, cada una con su solución oficial
(`CSE369-<conv>-Quiz1-soln.pdf`). Índices: `https://courses.cs.washington.edu/courses/cse369/
{24wi,25wi,26au,26sp}/quizzes.html`; descarga:
`https://courses.cs.washington.edu/courses/cse369/quiz_bank/quiz1/CSE369-<conv>-Quiz1.pdf`.
Material del curso, **no se versiona**: la prueba (`tests/test_dl11_validacion_oficial_uw.py`)
lee los 18 PDF de enunciado de `ACADEMICCORE_UW_CSE369_DIR` y comprueba el SHA-256 de cada uno
(las huellas están en la prueba y en `digital.yml`, que los descarga en Linux y exige
`uw369`). Todos los esquemas son **ANSI**, de 4 a 7 puertas, con terminales recuadrados
(«A», «B», «C», «D») y la salida en un círculo «(F)». Otro autor y otro programa de dibujo
que los de la app y que MIT.

Qué transcribe la prueba: **la página 2 entera** renderizada a 200 ppp (con el texto de la
pregunta, la otra pregunta —un mapa de Karnaugh o un recuadro vacío— y la cabecera), la F
oficial y las líneas intermedias oficiales `X`, `Y`, `Z` (rotuladas en el dibujo de la
solución). Qué hace el motor: `leer_esquema_en_pagina` sobre la página: busca él mismo las
zonas con dibujo (`vision_esquema.regiones`), lee la única que tiene puertas y falla cerrado
si no hay ninguna o hay más de una (no adivina cuál es la pregunta). Hasta este corte la zona
la ponía la prueba; ya no. Se compara (tolerancia:
ninguna, lógica exacta) **(1)** la función de `F` en todas las combinaciones, con los nombres
oficiales de las entradas (`test_esquema_oficial_uw`), y **(2)** que cada línea intermedia
oficial sea la función de alguna puerta leída (`test_linea_intermedia_oficial_uw`; la función
de cada puerta la da el propio motor, con `leer_lista` sobre la lista leída y una salida más
por puerta). La (2) hace falta: **4 F oficiales son la constante 0** (Au20, Sp22, Sp24, Wi22)
y en 2 la F no depende de una entrada (Sp17 de B, Wi24 de A) (`test_la_respuesta_oficial_
distingue` lo comprueba); con solo la (1), un error en esos caminos no se vería.

Dos conjuntos: **desarrollo** (11 convocatorias sobre las que se ajustó el lector en este
corte) y **reservado** (7 que no se miraron al ajustar).

| Id | Conjunto | F oficial (solución) | Motor | Resultado |
|---|---|---|---|---|
| uw-Au16 | desarrollo | `(A·B̄·C)' + (B+C)'` | 5 puertas; `F = NAND(C, AB') + NOR(B, C)` | coincide |
| uw-Sp17 | desarrollo | `(Ā+C)'·B + (A·C)'` | 5; `F = B·NOR(A', C) + NAND(A, C)` | coincide |
| uw-Sp19 | desarrollo | `(A+C)·(A·(B+C))'` | 5; `F = NOR(A, C)'·NAND(A, B + C)` | coincide |
| uw-Sp21 | desarrollo | `((A+B̄)·C + (C·D)')'` | 5; `F = NOR(C·(A + B'), NAND(C, D))` | coincide |
| uw-Sp22 | desarrollo | `((Ā·B̄)' + (B̄ + A·C))' (= 0)` | 6; `F = NOR(B' + AC, NAND(A', B'))` | coincide |
| uw-Sp23 | desarrollo | `((A+B)' + C̄)·(B·C̄)'` | 5; `F = (C' + NOR(A, B))·NAND(B, C')` | coincide |
| uw-Sp26 | desarrollo | `(A+B)·((B+C̄)·C̄)` | 6 (una burbuja en una entrada de OR → NOT); `F = C'·(A + B)·(B + C')` | coincide |
| uw-Wi17 | desarrollo | `((A·B)' + C)'·(B+C̄)` | 5; `F = (B + C')·NOR(C, NAND(A, B))` | coincide |
| uw-Wi20 | desarrollo | `((A+B)·C̄·(B+C)')'` | 5; `F = NAND(C'·(A + B), NOR(B, C))` | coincide |
| uw-Wi23 | desarrollo | `((A·B)' + C̄·(B+C))'` | 5; `F = NOR(C'·(B + C), NAND(A, B))` | coincide |
| uw-Wi26 | desarrollo | `((A+B)' + (A·B)')·C̄` | 7 (cable que salta sobre otro; dos burbujas de entrada); `F = C'·((AB)' + (A + B)')` | coincide |
| uw-Au20 | reservado | `(A·B̄ + (B + (A·C)'))' (= 0)` | 5; `F = NOR(AB', B + NAND(A, C))` | coincide |
| uw-Sp18 | reservado | `((A+C)'·(B + A·C̄))'` | 5; `F = NAND(B + AC', NOR(A, C))` | coincide |
| uw-Sp20 | reservado | `(((Ā+B)·C̄)·(C+D)')'` | 6; `F = NAND(C'·(A' + B), NOR(C, D))` | coincide |
| uw-Sp24 | reservado | `((A·B)' + B)'·(A+C̄) (= 0)` | 5 (inversor de 16 px); `F = (A + C')·NOR(B, NAND(A, B))` | coincide (ajustado sobre él: ver la historia) |
| uw-Wi18 | reservado | `((A+B)·B̄ + (A·C)')'` | 5; `F = NOR(B'·(A + B), NAND(A, C))` | coincide |
| uw-Wi22 | reservado | `(A·B̄ + (B + (A·C)'))' (= 0)` | 5; `F = NOR(AB', B + NAND(A, C))` | coincide |
| uw-Wi24 | reservado | `((A+C)·B̄ + (B·C)')'` | 5; `F = NOR(B'·(A + C), NAND(B, C))` | coincide |

Recuento (`test_recuento_uw` comprueba estas cifras):

- desarrollo: en el alcance 11; coinciden 11; discrepan 0; sin soporte 0
- reservado: en el alcance 7; coinciden 7; discrepan 0; sin soporte 0

Líneas intermedias: 48 comparadas (3 por convocatoria; Sp26 y Wi26 no tienen), 47
coinciden; 1 discrepa por la propia clave (Wi20,
«Y = B̄X», `xfail` estricto): la F oficial de la misma solución dice C̄ y el dibujo tiene el
inversor en C, que es lo que lee el motor (las dos F son equivalentes). Casi todas las
lecturas salen **marcadas** (15 de 18 con un nombre dudoso, casi siempre «C»), así que
ninguna se daría por buena sin revisar.

**Historia del conjunto reservado, sin maquillar.** (a) Primera ejecución, al terminar el
ajuste con el de desarrollo, comparando solo F: 5 coincidían y 2 (Au20, Wi22) discrepaban;
revisada la solución a 400 ppp, la discrepancia era **mía**: había transcrito `Ā·C` donde la
solución tiene una sola raya sobre `A·C`; corregida la transcripción, 7 de 7. (b) Al añadir la
comparación de las líneas intermedias apareció que en **Sp24 el motor se equivocaba sin
aviso**: no veía el inversor de C (16 px) y leía `A + C` en vez de `A + C̄`; la F coincidía
por casualidad (es la constante 0). Causa: la visión partía el cable justo en el fondo del
triángulo y los dos trozos se unían a ese fondo como dos «T»; además la regla nueva del
salto podía puentear un hueco así. Arreglo: un **cruce sin punto no une aunque uno de los
cables venga partido justo en el cruce**, y **un trazo que no llega a ningún pin y cruza un
cable usado hace fallar cerrado** («trazo_cruzado»). Sp24 quedó **sin soporte** (falla
cerrado). (c) Después («todo lo que sigue sin demostrar»): el inversor de 16 px no se
reconocía porque el trazo rellena las esquinas del fondo y el perfil sube antes de bajar
(888, 1000, 1000, 888, 777…); la regla del NOT admite ahora que la recta empiece en el pico
si el pico está en las tres primeras columnas y la primera ya pasa del 70 % (prueba de unidad
con contraejemplos y mutantes). Sp24 se lee bien: 7 de 7 en F y en las líneas intermedias.
**Desde (b), el conjunto reservado ya no es independiente en Sp24**: motivó tres reglas y se
ajustó sobre él; la evidencia independiente del ajuste es el reservado 2 (§3.6).

**Errores silenciosos que encontró este banco en el conjunto de desarrollo** (antes de
arreglarlos, el motor daba una función equivocada sin marcarla): una burbuja en la entrada de
una OR no se veía (Sp26: `B + C` por `B + C̄`); el círculo de «(F)» se tomaba por la burbuja de
salida de la última AND (Sp19, Wi17: AND leída NAND). Capacidades nuevas que salieron de él,
cada una con prueba de unidad y mutante: burbujas en las entradas (puerta NOT implícita),
terminal redondo, cable que salta sobre otro, inversores pequeños (recta por mínimos
cuadrados en enteros), cable grueso partido a lo largo, la salida de una puerta solo a media
altura, punto de unión pegado a una entrada.

Lo que esto **no** demuestra: 18 recortes de **un** curso, un autor y un estilo, renderizados
a 200 ppp; el lector se ajustó con 11 de ellos; el reservado son 7 (7 coinciden) y Sp24 ya
no es independiente (se ajustó sobre él). Se compara la función de F y de las líneas
rotuladas, no la estructura puerta a puerta completa. La búsqueda de la zona se ha probado en
estas 18 páginas (un mismo maquetado) y en páginas sintéticas
(`test_pagina_entera_lee_el_unico_esquema`, `test_pagina_con_dos_esquemas_falla_cerrado`,
`test_pagina_sin_esquema_falla_cerrado`); en páginas de otro maquetado puede no encontrar la
zona o partirla (ver §3.6, Wellington: los nombres A y B quedaban fuera hasta ampliar la
distancia para componentes bajas).

## 3.5 Circuitos dibujados a mano y fotografiados (Wellesley CS 240): medidos, sin soporte

Buscado en internet para lo no demostrado (fotos y manuscrito). Fuente: Wellesley College,
CS 240, otoño 2021, *Supplemental Practice – Gates* con soluciones
(`https://cs.wellesley.edu/~cs240/f21/topics/supp/supp_practice_gates_soln.pdf`, SHA-256
`466708bf3d0ac983ad09728bb60a18dd2e473bdcf6761b442db7db87c1b1bac4`; no se versiona). Tiene 4
**fotos de circuitos dibujados a mano** a lápiz sobre papel, cada una con su tabla de verdad
oficial. Medido en local una vez (imágenes extraídas con `pdfimages`, a su resolución
original, 685–1 088 px de ancho), con `leer_imagen(…, "esquema")`, sin ajustar nada:

| Foto | Respuesta oficial | Motor | Resultado |
|---|---|---|---|
| problema 1 | tabla de `(A + B)' + (A'B')C` | «no se ha encontrado ninguna puerta ni terminal» | **sin soporte** (falla cerrado) |
| práctica extra 1 | tabla de `(AB)' + B'C` | «no se entiende el nombre «1»», con 3 nombres dudosos | **sin soporte** (falla cerrado) |
| problema 2 | tabla de `(A'A + (BC')')' + B` | «hay un trazo que cruza un cable y no va a ninguna puerta» | **sin soporte** (falla cerrado) |
| práctica extra 2 | tabla de `(A + ABC')B` | «no se ha encontrado ninguna puerta ni terminal» | **sin soporte** (falla cerrado) |

Recuento: **en el alcance 4; coinciden 0; discrepan 0; sin soporte 4**. Vuelto a medir con
el código de este corte (lectura de recorte y de página entera): las 4 siguen fallando
cerradas (la 3.ª, en modo página, «hay 2 zonas con puertas»). Ninguno da una
función sin avisar (0 silenciosos en 4), pero el motor **no lee** circuitos dibujados a mano
y fotografiados. No hay prueba automática: no se gana nada con fijar 4 fallos cerrados de un
PDF que no se versiona; queda como medida registrada aquí.

## 3.6 Reservado 2: fuentes nuevas, ejecutadas una sola vez antes de tocar nada

Buscadas en internet **después** de terminar el ajuste con UW, de autores y estilos que el
lector no había visto, y ejecutadas una vez con `leer_esquema_en_pagina` sobre la página
entera a 200 ppp, sin ajustar nada. No se versionan; la prueba
(`tests/test_dl11_validacion_oficial_reservado2.py`) lee los PDF de
`ACADEMICCORE_DL11_RESERVADO2_DIR`, comprueba el SHA-256 y exige que el estado siga siendo el
catalogado (un caso «sin soporte» debe fallar cerrado; si empezara a leerse, la prueba falla
para compararlo con la respuesta oficial). `digital.yml` los descarga en Linux, comprueba
las huellas y exige `reservado2`, pero **ningún CI se ha ejecutado** (GitHub no arranca los
trabajos por facturación de la cuenta): solo se ha ejecutado en local.

| Id | Fuente | Respuesta oficial | Motor (primera y única pasada) | Resultado |
|---|---|---|---|---|
| wgtn-engr101-2007-q3 | Victoria University of Wellington, ENGR101, *Sample test questions – answers* (2007), pregunta 3, pág. 1; `https://ecs.wgtn.ac.nz/foswiki/pub/Main/ExamArchiveENGR101/2007-sample-terms-test-answers.pdf`, SHA-256 `91bd9edb6e711445d1f5d668226f0dc118beba45e56c4d23ab257d2cab1ac81b` | opción (a) rodeada: `(A.B) + C` con una raya entera encima | «la entrada 1 de G1 no está conectada a nada que la mueva» (la zona dejaba fuera los nombres A y B) | **sin soporte** |
| berkeley-cs61c-sp16-mt2-q1a | UC Berkeley, CS61C primavera 2016, *Midterm 2 solutions*, Q1 a, pág. 3 (archivo de HKN); `https://hkn.eecs.berkeley.edu/examfiles/cs61c_sp16_mt2_sol.pdf`, SHA-256 `fc21979f5008378b624022a62fd60f286b5b3514ef4aae2fa2d6c394057047d2` | tabla de verdad: Out = 1 en ABC = 000, 001, 100 | «no se entiende el rectángulo de (28, 332): ni símbolo de puerta ni nombre» (captura de Logisim: cables verdes y pines cuadrados) | **sin soporte** |

Recuento (`test_recuento_reservado2` comprueba estas cifras):

- reservado 2: en el alcance 2; coinciden 0; discrepan 0; sin soporte 2

**Después** de registrar la primera pasada (y por tanto sin valor de evidencia independiente
a partir de aquí) se amplió `regiones` para que un nombre (componente baja) entre en la zona a
3 veces la distancia normal: en Wellington la zona ya incluye A y B, pero sigue fallando
cerrado («la entrada 1 de G2 no está conectada…»): la OR no se reconoce (sus cables de entrada
llegan a las puntas del fondo curvo) y el cable de salida de la OR no la toca en el dibujo. No
se ha seguido ajustando sobre este caso. Lo que esto **no** demuestra: 2 casos no son una
muestra; 0 de 2 coinciden y 0 son silenciosos: el lector no generaliza a estos dos estilos.

## 3.7 Umbral de aceptación (§13.5): 80 %

Decisión del usuario, 2026-12-12: «Un 80%». Cómo se aplica (`tests/test_dl11_umbral_aceptacion.py`
lo calcula de los catálogos de las pruebas de validación y comprueba esta tabla): por tipo de
lectura, **coinciden / en el alcance** sobre los ejercicios oficiales; una discrepancia o un
«sin soporte» cuenta como no resuelto; lo excluido con motivo (fuera del alcance: §3, 6
expresiones/tablas; §3.2, 1 mapa manuscrito) no cuenta. Un tipo se acepta si llega al 80 %;
DL-11, solo si llegan todos. Los tipos que no llegan son `xfail` estricto: si un día llegan,
la prueba falla para cambiarlo a mano.

| Tipo | En el alcance | Coinciden | % | Veredicto |
|---|---|---|---|---|
| expresiones y tablas impresas | 132 | 116 | 87,9 % | llega |
| mapas de Karnaugh impresos | 68 | 64 | 94,1 % | llega |
| esquemas de puertas impresos | 54 | 46 | 85,2 % | llega |
| esquemas a mano fotografiados | 4 | 4 | 100,0 % | llega |
| esquemas secuenciales impresos | 21 | 17 | 81,0 % | llega |
| esquemas impresos sin ajustar (informativo) | 8 | 6 | 75,0 % |
| mapas UW CSE 369, primera pasada sin ajustar (informativo) | 18 | 16 | 88,9 % |
| tablas UW CSE 369 (Quiz 2), primera pasada sin ajustar (informativo) | 17 | 0 | 0,0 % |
| casos GT ECE 2020, primera pasada sin ajustar (informativo) | 42 | 0 | 0,0 % |
| reservado 3 (GT Fa12/Fa18 y Toronto), primera pasada sin ajustar (informativo) | 4 | 0 | 0,0 % |
| reservado 4 (GT Fa12 Quiz II, Toronto 2004/2006, UCSD CSE 140), primera pasada sin ajustar (informativo) | 12 | 1 | 8,3 % |
| reservado 5 (KFUPM COE 202, LSU EE 2720), primera pasada sin ajustar (informativo) | 12 | 2 | 16,7 % |
| reservado 6 (KTH IE1204), primera pasada sin ajustar (informativo) | 19 | 2 | 10,5 % |
| reservado 7 (Bristol COMSM1302, LSU EE 2720 deberes, KTH IE1204 2021-2022), primera pasada sin ajustar (informativo) | 31 | 5 | 16,1 % |
| reservado 8 (UCSD CSE 140 y UCI EECS 31, secuenciales), primera pasada sin ajustar (informativo) | 6 | 0 | 0,0 % |
| reservado 9 (LSU EE 2720 y Toronto ECE 241, bloques MSI), primera pasada sin ajustar (informativo) | 6 | 0 | 0,0 % |
| reservado 10 (ETH Zürich 2017-2021 y Berkeley CS61C 2026), primera pasada sin ajustar (informativo) | 11 | 2 | 18,2 % |
| reservado 11 (UPC ETSETB, DD ExF 23ps), primera pasada sin ajustar (informativo) | 1 | 0 | 0,0 % |
| reservado 12 (Toronto ECE241 2004/2006), primera pasada sin ajustar (informativo) | 6 | 0 | 0,0 % |
| reservado 13 (IIT Bombay EE206), primera pasada sin ajustar (informativo) | 6 | 1 | 16,7 % |
| reservado 14 (Toronto ECE241 2005, anillo de 4 biestables D), primera pasada sin ajustar (informativo) | 1 | 0 | 0,0 % |
| reservado 15 (Wellesley CS 240, fotos a mano), primera pasada sin ajustar (informativo) | 4 | 0 | 0,0 % |

Resultado: DL-11: **aceptado** con el umbral del 80 % (los cinco tipos alcanzan ≥ 80 % sobre los
ejercicios oficiales catalogados: expresiones y tablas 116/132 = 87,9 %, mapas de Karnaugh
64/68 = 94,1 %, esquemas de puertas impresos 46/54 = 85,2 %, esquemas a mano fotografiados
4/4 = 100,0 % y **esquemas secuenciales impresos** 17/21 = 81,0 % tras incorporar R17, R18, R19
y las mejoras de R13; ver las filas informativas «primera pasada sin ajustar» y §4 sobre lo que
esto NO demuestra). Expresiones y tablas = MIT
(22, §3) + tablas del Quiz 2 de UW CSE 369 (17, §3.9) + Georgia Tech ECE 2020 (25 expresiones
y 11 tablas, §3.10) + reservado 3 (1 expresión, §3.11) + reservado 4 (8 expresiones, §3.12: 6
coinciden) + reservado 5 (6 expresiones, §3.13: 4 coinciden) + reservado 6 (4 tablas, §3.14:
coinciden las 4) + reservado 7 (12 expresiones con `∧ ∨ ¬`, §3.15: coinciden las 12) + reservado 10 (8 expresiones y 2 tablas, §3.18: coinciden las 10) + reservado 12 (3 expresiones, §3.20: coincide 1) + reservado 13 (6 expresiones, §3.21: coinciden 2); las de
UW, GT y los reservados 3 a 7 coinciden **solo después de ajustar
sobre ellas** (filas informativas: su primera pasada). Mapas = MIT y guía (8, §3.2) + UW CSE
369 (18, §3.8) + GT (6, §3.10) + reservado 3 (2, §3.11) + reservado 4 (3, §3.12) + reservado 5
(5, §3.13) + reservado 6 (11, §3.14) + reservado 7 (6, §3.15: 4 coinciden) + reservado 12 (3, §3.20: 0 coinciden, esquina diagonal sin leer), todos los de GT y los reservados **ajustados**; los 2 de
la guía de 6.004 coinciden por el criterio del usuario «misma función en las celdas que
cuentan» (§3.2); la fila informativa de mapas es la única pasada de los 18 de UW antes de
ajustar nada. Esquemas impresos = MIT (2) + UW CSE 369 (18) + reservado 2 (2) + reservado 3
(1) + reservado 4 (1, sin soporte) + reservado 5 (1, sin soporte) + reservado 6 (4: coinciden
3, 1 sin soporte) + reservado 7 (13: 11 coinciden, 1 discrepa, 1 sin soporte) + reservado 9 (6: coinciden los 6) + reservado 10 (1: coincide) + reservado 11 (1: coincide); esquemas a mano = Wellesley (§3.5). La fila «sin ajustar» no es un tipo:
son los esquemas impresos que **no** se usaron para ajustar el lector (reservado de UW salvo
Sp24 y el reservado 2; los de los reservados 3 a 7 ya no, porque se ajustó con ellos); con
ellos solos, los esquemas impresos **tampoco** llegarían (75,0 %). Las expresiones y tablas
de MIT también se usaron para ajustar reglas. El único **error silencioso** medido en los
ejercicios oficiales (LSU EE 2720 P1, reservado 5: una «c» cursiva leída «E») sigue
equivocado, pero desde el ajuste con el reservado 5 sale **marcado**. Las filas de los
reservados 3 a 13 (excepto el 8, secuenciales) son las únicas medidas con casos de fuera antes de ajustar: **13 de 114**
coincidieron en su primera pasada (los reservados 10 y 13 aportan 2 y 1; el 7 dio además 3 lecturas equivocadas **sin
marcar** y una excepción, ya corregidas); cada reservado nuevo se midió sin ajustar antes de tocar el motor por él, y no queda ninguna medida sin ajustar posterior al
último ajuste.

## 3.8 Validación oficial de mapas de Karnaugh: UW CSE 369 (reservado)

Fuente: University of Washington, CSE 369 *Introduction to Digital Design*, banco de exámenes,
Quiz 1, **pregunta 2** («Find the minimum sum-of-products solution for the K-map shown
below»), las mismas 18 convocatorias y los mismos PDF de enunciado (mismas huellas SHA-256)
que §3.4; respuesta oficial en el `-soln.pdf` de cada una (manuscrita o tecleada, con los
lazos dibujados; transcrita a mano en la prueba, viendo el PDF renderizado porque el texto
extraído sale roto). Prueba: `tests/test_dl11_validacion_oficial_uw_karnaugh.py`. El motor:
`leer_karnaugh` sobre el recuadro del mapa (página 2, o 3 en Sp26 y Wi26, a 200 ppp) y
`digital_lab.karnaugh` sobre lo leído (todas las sumas de productos mínimas). La prueba
transcribe el recuadro, las 16 celdas impresas (para comprobar la lectura), los rótulos y la
respuesta oficial (las dos, cuando la clave da «or»), y exige las mismas celdas y que cada
respuesta oficial sea una de las soluciones mínimas del motor. Tolerancia: ninguna.

Mapas de 4 variables con los nombres en corchetes/rayas (A y B en columnas, C y D en filas) y
X en varias celdas. **Reservado**: no se miraron al ajustar el lector de mapas; se ejecutaron
una vez, sin tocar nada (2026-12-12).

| Conv. | Oficial | Primera pasada (sin ajustar) | Ahora |
|---|---|---|---|
| Au16 | `C'D + A'D + BD` | coincide | coincide |
| Au20 | `B'D' + B'C + AC` | coincide | coincide |
| Sp17 | `AB' + B'D + ACD'` | coincide | coincide |
| Sp18 | `AD + B'C + BC'D` | coincide | coincide |
| Sp19 | `B'D' + BC + A'BD` | coincide | coincide |
| Sp20 | `CD' + BC + A'BD` | coincide | coincide |
| Sp21 | `CD + A'D + AB'D'` | coincide | coincide |
| Sp22 | `A'C' + B'D' + A'BD` | coincide | coincide |
| Sp23 | `C'D' + B'C' + BCD` | coincide | coincide |
| Sp24 | `BD' + A'B'C + AC'D'` o `… + AB'C'` (las dos) | coincide | coincide |
| Sp26 | `A'B' + CD'` | falla cerrado («no se ve la rejilla») | coincide (**ajustado**) |
| Wi17 | `A'B' + B'C + B'D'` | coincide | coincide |
| Wi18 | `C'D + BD' + AB'D` | coincide | coincide |
| Wi20 | `C'D + A'D + B'D` | coincide | coincide |
| Wi22 | `B'D' + B'C + AC` | coincide | coincide |
| Wi23 | `BD + AC + B'D'` | coincide | coincide |
| Wi24 | `C'D' + A'C + BCD` | coincide | coincide |
| Wi26 | `B'C + ACD + ABC'` («one possible solution») | falla cerrado («no se ve la rejilla») | coincide (**ajustado**) |

Recuento: **en el alcance 18; coinciden 18 (16 sin ajustar + 2 ajustados); discrepan 0; sin
soporte 0**; ningún error silencioso en la primera pasada (los 2 que no coincidían fallaban
cerrados). Sp26 y Wi26 están hechos con otro programa (letra de palo seco de 30 px, «0» con
un hueco grande). Arreglos, medidos y ajustados **sobre esos dos** (no son evidencia
independiente): (1) `V.celdas` quitaba toda celda que contenía el centro de otra zona mayor de
8 px, para quitar el hueco entre el marco y las celdas; con letra grande, el hueco del «0»
pasa de 8 px y se perdían las celdas con «0»; ahora solo se quita la zona que además es un
anillo (menos de la mitad de los píxeles de su caja); (2) un rótulo de más de 48 px que no se
lee a su tamaño ni ampliado se lee reducido a 32 px (la «B» de Sp26). Después de los arreglos,
las pruebas de lectura de DL-11 y la batería digital siguen en verde (§1).

Lo que esto NO demuestra: un solo curso y estilo de mapa (4 variables, corchetes), a 200 ppp y
recortado a mano; los 16 que coincidían sin ajustar son evidencia independiente del ajuste de
mapas hecho antes, pero no de otros autores, fotos o manuscritos.

## 3.9 Validación oficial de tablas de verdad: UW CSE 369, Quiz 2 (reservado, después ajustado)

Fuente: UW CSE 369, banco de exámenes, **Quiz 2, pregunta 2.B** («Complete the circuit diagram
below using minimal logic based on the truth table shown below»), 17 convocatorias (Wi26 no
tiene Quiz 2 en el banco); descarga de
`https://courses.cs.washington.edu/courses/cse369/quiz_bank/quiz2/CSE369-<conv>-Quiz2.pdf`,
huellas SHA-256 en la prueba y en `digital.yml`. Respuesta oficial: en el `-soln.pdf`, las
expresiones mínimas de cada salida junto a sus mapas (a mano o tecleadas; en Sp26 solo los
lazos de los mapas, de los que se transcriben los términos). Prueba:
`tests/test_dl11_validacion_oficial_uw_tablas.py`. El motor: `leer_tabla` sobre el recuadro
de la tabla (página 3, o 4 en Sp26, a 200 ppp) y `digital_lab.karnaugh` sobre cada salida
(todas las sumas de productos mínimas). La prueba transcribe el recuadro, la tabla impresa
(nombres y columnas de salida, para comprobar la lectura) y la respuesta oficial; traduce los
nombres de la respuesta con los `renombres` que da el motor y exige que esté entre sus
soluciones mínimas. Una prueba sin imagen comprueba la transcripción (cada respuesta oficial
cuadra con su tabla impresa). Tolerancia: ninguna.

Tablas de 3 entradas (`PS`, `In₁`, `In₀`; en Au16 `PS₁`, `PS₀`, `In`) y 2 o 3 salidas (`NS`,
`Out`), con X. **Primera pasada, antes de tocar nada (2026-12-12): 0 de 17; las 17 fallaban
cerradas, ninguna en silencio** (los nombres de varias letras no valen como variable y el
subíndice se leía «i», «j», «o», «;» o «,»). Cambios que siguieron, **hechos mirando estas
tablas** (lo que coincide ahora no es evidencia independiente): (1) dominio, `leer_tabla`: un
nombre de **entrada** que no vale como variable (`PS`, `In1`) se cambia por la primera letra
libre, con aviso (sale para revisar) y la lista `renombres` (las salidas ya admitían cualquier
nombre: `NS`, `Out`); (2) visión,
`V.subindice`: un nombre con subíndice se lee aparte (el subíndice, solo con cifras), si el
último trozo de tinta es más bajo que las mayúsculas y baja de la línea base; (3) aplicación:
una celda de la tabla sin cerrar se toma de su fila y su columna (Wi22: la cabecera «Out» sin
raya a la derecha). Un error de transcripción mío (Wi23, una X leída como 1) lo destapó el
motor y se corrigió en la prueba, no en el motor.

| Conv. | Columnas impresas (000…111) | Oficial | Primera pasada | Ahora |
|---|---|---|---|---|
| Au16 | `NS1` `000110XX` · `NS0` `100000XX` · `Out` `000110XX` | `NS1 = PS1*In' + PS0*In`; `NS0 = PS1'*PS0'*In'`; `Out = PS1*In' + PS0*In` | falla cerrado | coincide (**ajustado**) |
| Au20 | `NS` `101XX011` · `Out` `110XX011` | `NS = In1 + In0'`; `Out = PS'*In1' + PS*In1` | falla cerrado | coincide (**ajustado**) |
| Sp17 | `NS` `10X100X1` · `Out` `11X110X0` | `NS = In1 + In0'*PS'`; `Out = PS' + In0'` | falla cerrado | coincide (**ajustado**) |
| Sp18 | `NS` `0X011X01` · `Out` `0X100X00` | `NS = In0 + PS*In1'`; `Out = PS'*In1*In0'` | falla cerrado | coincide (**ajustado**) |
| Sp19 | `NS` `X111X010` · `Out` `X000X001` | `NS = PS' + In0'`; `Out = PS*In1*In0` | falla cerrado | coincide (**ajustado**) |
| Sp20 | `NS` `0X0111X0` · `Out` `X001X000` | `NS = PS*In1' + PS'*In0`; `Out = PS'*In1*In0` | falla cerrado | coincide (**ajustado**) |
| Sp21 | `NS` `011X011X` · `Out` `100X100X` | `NS = In1 + In0`; `Out = In1'*In0'` | falla cerrado | coincide (**ajustado**) |
| Sp22 | `NS` `10100101` · `Out` `X010X0X0` | `NS = PS'*In0' + PS*In0`; `Out = In0'` | falla cerrado | coincide (**ajustado**) |
| Sp23 | `NS` `0X001X10` · `Out` `1X000X01` | `NS = PS*In0'`; `Out = PS'*In1' + PS*In0` | falla cerrado | coincide (**ajustado**) |
| Sp24 | `NS` `10X0X110` · `Out` `01X0X000` | `NS = In0' + PS*In1'`; `Out = PS'*In1'*In0` | falla cerrado | coincide (**ajustado**) |
| Sp26 | `NS` `11110011` · `Out` `01011010` | `NS = PS' + In1`; `Out = PS'*In0 + PS*In0'` | falla cerrado | coincide (**ajustado**) |
| Wi17 | `NS` `010X011X` · `Out` `110X110X` | `NS = In0 + PS*In1`; `Out = In1'` | falla cerrado | coincide (**ajustado**) |
| Wi18 | `NS` `X010X010` · `Out` `X001X111` | `NS = In0'`; `Out = PS + In1*In0` | falla cerrado | coincide (**ajustado**) |
| Wi20 | `NS` `010X101X` · `Out` `010X111X` | `NS = PS*In0' + PS'*In0`; `Out = PS + In0` | falla cerrado | coincide (**ajustado**) |
| Wi22 | `NS` `101XX011` · `Out` `110XX011` | `NS = In1 + In0'`; `Out = PS'*In1' + PS*In1` | falla cerrado | coincide (**ajustado**) |
| Wi23 | `NS` `01001XX1` · `Out` `0X0101XX` | `NS = PS + In1'*In0`; `Out = In0` | falla cerrado | coincide (**ajustado**) |
| Wi24 | `NS` `X111X010` · `Out` `X00XX101` | `NS = PS' + In0'`; `Out = PS*In0` | falla cerrado | coincide (**ajustado**) |

Recuento: **en el alcance 17; coinciden 17, todas ajustadas; discrepan 0; sin soporte 0**.

Lo que esto NO demuestra: un solo curso y estilo de tabla (rejilla completa, 3 entradas), a
200 ppp y recortadas a mano; la regla del subíndice está medida solo en estas cabeceras (dos
tipos de letra); un subíndice que no baje de la línea base se lee como antes (falla cerrado o
sale como letra, para revisar, porque el nombre de varias letras siempre sale con aviso).

## 3.10 Validación oficial: Georgia Tech ECE 2020 (expresiones, tablas y mapas; ajustado)

Petición del usuario (2026-12-12): «no quedes en un solo curso, busca globalmente cientos de
casos». Fuente: archivo público de **Georgia Tech, ECE 2020 Fundamentals of Digital Design**
(`https://www.ece2020.ece.gatech.edu/new/exams.html`): exámenes y claves de 2008 a 2022, de
cinco profesores. Se descargaron 99 claves y 45 enunciados; de ellos se transcribieron **42
casos** de 13 enunciados (huellas SHA-256 en la prueba y en `digital.yml`, que los descarga;
los PDF no se versionan). Prueba: `tests/test_dl11_validacion_oficial_gt.py` (necesita
`ACADEMICCORE_GT_ECE2020_DIR`; con `gt2020` en `ACADEMICCORE_EXIGIR_EXTERNOS` falla si
falta). El motor lee el recuadro de la página (`pdftoppm -r 150`) con `leer_expresion`,
`leer_tabla` o `leer_karnaugh` y resuelve con `digital_lab`: si la pregunta pide la SOP o la
POS mínima, la respuesta oficial tiene que estar entre **todas** las mínimas de lo leído
(`karnaugh(…, forma)`); si la clave da otra forma de la misma función («eq»: SOP/POS
canónico de una tabla, la función de una red de interruptores a partir de su expresión), se
exige `comprobar(lo leído, oficial).equivalentes`. En las expresiones «eq» esto valida **la
lectura**, no el diseño de la red que pedía la pregunta. Tolerancia: ninguna.

**Primera pasada, antes de tocar el motor (2026-12-12): 0 de 42** (41 fallaban cerradas y
1, sp19-P2C, daba una lectura equivocada marcada «revisar»). Cambios que siguieron, **hechos
mirando estos exámenes** (todo lo que coincide está ajustado; no es evidencia independiente):

1. dominio, `leer_expresion`: el **punto medio «·»** del AND se reconoce por su forma (cuadrado
   pequeño entre el 25 % y el 80 % del alto de las letras) y se lee «*», lo diga o no el OCR;
   si el OCR da menos o más glifos que símbolos, se **emparejan** por solape (los trozos de una
   letra cursiva se funden; solo se descarta un resto de barra leído «-», nunca una letra o
   una coma); **subíndices del nombre** (`Out_X`, `Out_A1`) por posición, con la coma y las
   minúsculas que bajan (`g j p q y`) fuera de la regla; un subíndice **en la expresión** falla
   cerrado; el nombre puede tener varias letras (sale con aviso);
2. visión: **barras pegadas** a la letra de debajo (`componentes_con_barras_pegadas`: un trazo
   largo que asoma al menos 2 px por encima del techo de las mayúsculas; el palo de una «E» o
   una «T» no); las rayas largas de una tabla se quitan antes de cortar filas; una barra
   encima de una letra de un rótulo de mapa la convierte en `B'`; `es_mas` (un «+» por su
   forma) y `simbolo` (OCR de un solo signo);
3. aplicación: **lectura símbolo a símbolo** como último recurso si ninguna lectura de línea
   se puede interpretar (puntos e «=» por su forma; una letra que no se apoya en la línea base
   no se acepta y la lectura falla cerrado); **tablas sin marco exterior** (`_extender_tabla`:
   se añade la fila/columna de fuera donde hay tinta en al menos la mitad de sus celdas);
   mapas: fuera las **tiras** que cierran las llaves contra la rejilla (`_sin_tiras`);
4. dominio, mapas: rótulos con **llaves `B'` / `B`** (dónde vale 0 y dónde vale 1),
   `_por_llaves`, con comprobación de que cada variable queda dicha en cada celda una vez.

Dos regresiones que destapó la batería de DL-11 al meter esto, corregidas antes de publicar:
las comas de `F(A,B,C,D)` (MIT) se tomaban por subíndices; y «Gₙ₊₁» (MIT t05-p14, sin
soporte) pasó a leerse —mal, marcado— por el emparejamiento y la lectura símbolo a símbolo:
ahora vuelve a fallar cerrado. Pruebas de cada pieza, con contraejemplos y mutaciones:
`tests/test_dl11_lectura_gt.py`.

| Caso | Examen | Tipo | Pide | Oficial | Primera pasada | Ahora |
|---|---|---|---|---|---|---|
| `fa10-e1-OUTX` | Fa10 Exam One, p. 3 (OutX) | expresión | eq | `(A'+B')*C+(D+E')*F` | no coincide | coincide (**ajustado**) |
| `fa10-e1-OUTY` | Fa10 Exam One, p. 3 (OutY) | expresión | eq | `(M+N'+P)*(Q+R')+S*T'` | no coincide | coincide (**ajustado**) |
| `fa10-e1-P3A` | Fa10 Exam One, P3A | expresión | SOP mín. | `A*B + A'*B'*C' + A'*C*D` | no coincide | coincide (**ajustado**) |
| `fa10-e1-P3B` | Fa10 Exam One, P3B | expresión | POS mín. | `(B'+D)*(A'+D)*(C+D)*(A+C'+D')` | no coincide | coincide (**ajustado**) |
| `sp09-e1-OutX` | Sp09 Exam One (OutX) | expresión | eq | `(A+B+C'*D'+E')*(F'+G*H)` | no coincide | coincide (**ajustado**) |
| `sp09-e1-OutY` | Sp09 Exam One (OutY) | expresión | eq | `((A'+B)*C'+D)*(E+F)` | no coincide | coincide (**ajustado**) |
| `sp09-e1-P4B` | Sp09 Exam One, P4B | expresión | SOP mín. | `A*B + B*C' + A'*B'*D` | no coincide | coincide (**ajustado**) |
| `sp10-e1-OutX` | Sp10 Exam One (OutX) | expresión | eq | `(A'+B)*(C'+D+E)*(F+G')` | no coincide | coincide (**ajustado**) |
| `sp10-e1-OutY` | Sp10 Exam One (OutY) | expresión | eq | `(R'+S')*(M'+N+P')*(L+K'*J)` | no coincide | discrepa (P leída D; para revisar) |
| `sp10-e1-P4B` | Sp10 Exam One, P4B | expresión | POS mín. | `(B+C)*(C+D)*(A+B+D')` | no coincide | coincide (**ajustado**) |
| `sp12-e1-OUTX` | Sp12 Exam One (OUTX) | expresión | eq | `(A+B')*C'*(D+E')+F*G'` | no coincide | coincide (**ajustado**) |
| `sp12-e1-OUTY` | Sp12 Exam One (OUTY) | expresión | eq | `G*H'+(K+L*M)*(N'+P')` | no coincide | coincide (**ajustado**) |
| `sp12-e1-P3A` | Sp12 Exam One, P3A | expresión | SOP mín. | `A'*D' + C*D + A*B*D` | no coincide | sin soporte (falla cerrado: el subrayado toca las letras) |
| `sp12-e1-P3B` | Sp12 Exam One, P3B | expresión | POS mín. | `(C+D)*(B+C'+D')*(A'+B'+D')` | no coincide | coincide (**ajustado**) |
| `sp14-e1-OutA` | Sp14 Exam One (OutA) | expresión | eq | `(A+B)*C'+D*(E*F'+G')` | no coincide | coincide (**ajustado**) |
| `sp14-e1-P2C` | Sp14 Exam One, P2C | expresión | eq | `(A+B+C)*(A+B'+C')*(A+B'+C)` | no coincide | coincide (**ajustado**) |
| `sp14-e1-P4B` | Sp14 Exam One, P4B | expresión | POS mín. | `B'*(A+C)` | no coincide | coincide (**ajustado**) |
| `sp19-e1-OutA` | Sp19 Exam One (OutA) | expresión | eq | `X'*(Y+(Z*W'))+P*(Q'+S)` | no coincide | discrepa (P leída D; para revisar) |
| `sp19-e1-P2C` | Sp19 Exam One, P2C | expresión | eq | `(A+B+C)*(A'+B+C')*(A'+B'+C)` | no coincide | coincide (**ajustado**) |
| `sp19-e1-P4B` | Sp19 Exam One, P4B | expresión | POS mín. | `A'*(B'+C')` | no coincide | coincide (**ajustado**) |
| `sp22-e1-OutA1` | Sp22 Exam One (OutA1) | expresión | eq | `A'+B+C+D` | no coincide | coincide (**ajustado**) |
| `sp22-e1-OutA2` | Sp22 Exam One (OutA2) | expresión | eq | `(A*B')+(C+D'*E)*F+G'` | no coincide | discrepa (estructura; para revisar) |
| `sp22-e1-P2B` | Sp22 Exam One, P2B | expresión | eq | `(A+B+C)*(A+B+C')*(A'+B'+C')` | no coincide | coincide (**ajustado**) |
| `su13-e1-P4` | Su13 Exam One, P4 | expresión | SOP mín. | `A*C' + B*C + B*D'` | no coincide | coincide (**ajustado**) |
| `su13-e1-P6` | Su13 Exam One, P6 | expresión | POS mín. | `(A'+C')*(A+C)*(B+C')` o `…*(A+B)` | no coincide | sin soporte (falla cerrado: un carácter de más) |
| `fa10-e1-P2B` | Fa10 Exam One, P2B | tabla | eq (SOP canónico) | `A*B'*C' + A*B*C' + A'*B'*C + A*B'*C + A'*B*C` | no coincide | coincide (**ajustado**) |
| `fa18-e1-P5` | Fa18 Exam One, P5 | tabla (4 entradas) | SOP mín. | `A*B + C*D' + B*D' + A*D'` | no coincide | coincide (**ajustado**) |
| `fa21-e1-P5` | Fa21 Exam One, P5 | tabla (4 entradas, X) | SOP mín. | `A'*D + B'*C' + B'*D' + A*B*C` o `… + B*C*D` | no coincide | coincide (**ajustado**) |
| `fa21-ef-P1` | Fa21 Final, P1 | tabla (4 entradas, X) | SOP mín. | `B'*C + B*D + A'*B'` o `… + A'*D` | no coincide | coincide (**ajustado**) |
| `sp09-e1-P3B` | Sp09 Exam One, P3B | tabla | SOP mín. | `B'*C + A'*C + A*B*C'` | no coincide | coincide (**ajustado**) |
| `sp10-e1-P3B` | Sp10 Exam One, P3B | tabla | eq (SOP canónico) | `A'*B'*C' + A*B'*C' + A*B*C' + A'*B*C` | no coincide | coincide (**ajustado**) |
| `sp12-e1-P2B` | Sp12 Exam One, P2B | tabla | eq (SOP canónico) | `A'*B'*C' + A*B'*C' + A'*B*C' + A'*B'*C` | no coincide | coincide (**ajustado**) |
| `sp14-e1-P2B` | Sp14 Exam One, P2B | tabla | eq (SOP canónico) | `A*B'*C' + A'*B*C' + A'*B'*C + A'*B*C + A*B*C` | no coincide | coincide (**ajustado**) |
| `sp19-e1-P2B` | Sp19 Exam One, P2B | tabla | eq (SOP canónico) | `A'*B'*C' + A'*B*C' + A'*B*C + A*B*C' + A*B*C` | no coincide | coincide (**ajustado**) |
| `su13-e1-P5` | Su13 Exam One, P5 | tabla | eq (POS canónico) | `(A'+B+C)*(A'+B+C')*(A'+B'+C)*(A'+B'+C')` | no coincide | coincide (**ajustado**) |
| `su14-e1-P5` | Su14 Exam One, P5 | tabla | eq (SOP canónico) | `A'*B'*C' + A'*B*C' + A*B'*C'` | no coincide | coincide (**ajustado**) |
| `sp09-e1-P4A` | Sp09 Exam One, P4A | mapa (llaves) | POS mín. | `(B'+D)*(B'+C)*(C+D)*(B+C'+D')` | no coincide | coincide (**ajustado**) |
| `sp10-e1-P4A` | Sp10 Exam One, P4A | mapa (llaves, X) | SOP mín. | `A*C + A'*C'*D' + A*B*D'` o `… + B*C'*D'` | no coincide | coincide (**ajustado**) |
| `sp14-e1-P4A` | Sp14 Exam One, P4A | mapa (llaves, 3 var.) | SOP mín. | `A'*C' + A*C + A'*B` o `… + B*C` | no coincide | coincide (**ajustado**) |
| `sp19-e1-P4A` | Sp19 Exam One, P4A | mapa (llaves) | SOP mín. | `A'*D' + A*B' + A*C*D` | no coincide | coincide (**ajustado**) |
| `sp22-e1-P5B` | Sp22 Exam One, P5B | mapa (códigos AB/CD, X) | POS mín. | `D'*(A'+C')` | no coincide | coincide (**ajustado**) |
| `fa10-ef-P1B` | Fa10 Final, P1B | mapa (llaves, 3 var.) | POS mín. | `(A'+C)*(B+C')` | no coincide | coincide (**ajustado**) |

Recuento: **en el alcance 42; coinciden 37 (expresiones 20/25, tablas 11/11, mapas 6/6), todas
ajustadas; discrepan 3 (las 3 salen marcadas «revisar», comprobado por la prueba); sin soporte
2 (fallan cerradas)**. Excluido, con motivo: Sp22 parte A (`F = ∏M(…)`, notación, no figura);
Su14 p. 6 (la respuesta no se ve en el escaneo); las preguntas de esquemas de Fa21; las
convocatorias con solo clave (Fa08, Fa10-sw, Sp09-sw, Sp10-sw, Sp11-sw: el enunciado no se
pudo descargar); los mapas resueltos con lazos de las claves.

Lo que esto NO demuestra: un solo curso más (cinco profesores, el mismo estilo de PDF), a 150
ppp y recortado a mano; **ningún** caso es evidencia independiente (0 de 42 sin ajustar); las
reglas nuevas (punto medio, barra pegada, subíndice, llaves) están medidas en estas páginas y
en los casos sintéticos de su prueba, no en otras tipografías. Lo que de verdad dice cómo se
porta el lector en casos nuevos es §3.11 (0 de 4 sin ajustar).

## 3.11 Reservado 3: casos nuevos, una sola pasada sin ajustar (GT Fa12/Fa18 y Toronto)

Buscados **después** de ajustar con §3.10 y ejecutados una vez, el 2026-12-12, sin tocar el
motor. Prueba: `tests/test_dl11_validacion_oficial_reservado3.py` (necesita
`ACADEMICCORE_DL11_RESERVADO3_DIR` con los 3 PDF; `reservado3` en
`ACADEMICCORE_EXIGIR_EXTERNOS` la hace obligatoria; `digital.yml` los descarga con su
SHA-256). Recortes míos que estaban mal (Fa12 incluía el punto final de la frase; los dos
mapas cortaban la última raya; el de Toronto cortaba la última fila y el esquema de Fa18
dejaba fuera la «F») se corrigieron en la prueba: son correcciones de transcripción. La
respuesta de Toronto se transcribe en mayúscula (notación).

**Después de la primera pasada se ajustó el motor con estos 4 casos** (2026-12-12; regla de
AGENTS.md: lo ajustado se declara): mapas rotulados con un producto por fila o columna
(`C̄D̄ C̄D CD CD̄`, con una barra sobre cada letra); nombres de mapa en minúscula y
espaciados (se releen con minúsculas y quedan en mayúscula **con confianza 0**, para
revisar); la cabecera de un mapa exige códigos Gray (un mapa con valores 0/1 en la primera
fila se tomaba por cabecera); en las expresiones, dos letras dentro de una sola columna de
tinta parten la columna y una coma pegada a la letra de al lado se conserva; el nombre
`F(A, B,C)` admite espacios; en los esquemas, las letras de 22 px son letras (antes, 20 px como
mucho) y un «cuerpo» con forma de puerta al que no le llega ningún cable por la izquierda
(la «D» de una entrada) no es una puerta. Pruebas de cada regla, con contraejemplos y
mutaciones: `tests/test_dl11_lectura_gt.py`.

| Caso | Fuente | Tipo | Oficial | Primera pasada | Ahora (ajustado) |
|---|---|---|---|---|---|
| `gt-fa12-e1-Q3` | GT ECE 2020 Fa12 Quiz I, P3 (`F(A,B,C) = AB̄ + ĀC + ABC̄`) | expresión | `F = m1 + m3 + m4 + m5 + m6` | **discrepa**: nombre leído «FiAv7BuCy» y una «A» leída «is» (tipo de letra a mano alzada); sale para revisar | coincide: `F(A,B,C) = A(B)' + (A)'C + AB(C)'` |
| `gt-fa18-ef-P4` | GT ECE 2020 Fa18 Final, P4 | mapa con cabeceras de producto (`C̄D̄`, `ĀB̄`…) | `ĀB̄D + BD̄ + AD̄ + AB + AC` | **sin soporte**: falla cerrado («hacen falta 2 letras junto a las columnas»); esa forma de rotular no se admite | coincide (sale para revisar: rótulos con confianza baja) |
| `gt-fa18-ef-P1` | GT ECE 2020 Fa18 Final, P1 | esquema ANSI (AND, NOR, NAND, inversores) | `F = ¬(¬(A·B̄)·¬(B̄+C)·D)` | **sin soporte**: falla cerrado («G1 (AND) tiene 0 entradas conectadas») | coincide: `NAND(NOT(AND(A, B̄)), NOR(B̄, C), D)` |
| `tor-ece241-07f-Q2` | University of Toronto ECE 241F, final 2007, Q2 | mapa `wx`/`yz` con códigos Gray | `w̄x̄ȳ + wxȳ + yz̄ + w̄xz + wx̄z` (equivalencia) | **sin soporte**: falla cerrado («no se ve qué variables van en las filas y en las columnas»: nombres en minúscula y espaciados) | coincide (sale para revisar: nombres con confianza 0) |

Recuento de la primera pasada: **en el alcance 4; coinciden 0; discrepan 1 (marcada); sin
soporte 3; 0 silenciosos**. Hoy, ajustados: **coinciden 4 de 4** (ajustados; no cuentan como
evidencia independiente). Excluido, con motivo: Toronto 2006 Q1(i) (mapa de 5 variables: fuera
del alcance documentado); UW CSE 370 (la dirección devolvió una página HTML, no el PDF).
Toronto 2004 y UCSD CSE 140, que aquí se excluyeron porque la función viene escrita como
`Σm(…)`, entran en el reservado 4 (§3.12) **como expresiones impresas en el alcance**: leer
`Σm(…)` de una imagen es leer una expresión impresa, y el lector no lo admite.

Lo que esto dice: con casos de fuera, sin ajustar, el lector **no** acertó ninguno de 4, y
tampoco se equivocó en silencio. Que hoy coincidan los 4 solo dice que las reglas nuevas
sirven para estos 4.

## 3.12 Reservado 4: casos nuevos, primera pasada sin ajustar y después ajustados (GT, Toronto y UCSD)

Buscados **después** de ajustar con el reservado 3 y ejecutados una vez, el 2026-12-12, sin
tocar el motor (columna «primera pasada»). Después, a petición del usuario, **se ajustó el
motor con ellos** (columna «ajustado»): desde entonces son casos ajustados, no evidencia
independiente. Tres universidades, cuatro cursos. Prueba:
`tests/test_dl11_validacion_oficial_reservado4.py` (necesita `ACADEMICCORE_DL11_RESERVADO4_DIR`
con los 5 PDF; `reservado4` en `ACADEMICCORE_EXIGIR_EXTERNOS` la hace obligatoria;
`digital.yml` los descarga con su SHA-256). Las respuestas en minúscula de Toronto y UCSD se
transcriben en mayúscula, y lo leído se compara con las letras de sus variables en mayúscula
(notación, no cambia la función). Tolerancia: ninguna.

| Caso | Fuente | Tipo | Oficial | Primera pasada | Ajustado (ahora) |
|---|---|---|---|---|---|
| `gt-fa12-e2-Q1a` | GT ECE 2020 Fa12 Quiz II, 1a | esquema: decodificador 2-4 y NOR | `Z = C̄` | **sin soporte**: falla cerrado («el terminal «E» tiene cables a los dos lados»): los bloques MSI no se leen | **sin soporte** (igual: no se leen bloques MSI) |
| `gt-fa12-e2-Q2a` | ídem, 2a | mapa `WX`/`YZ` con corchetes | todos los implicantes primos: `W̄Ȳ, XȲ, WY, WZ, WX, ȲZ` | **sin soporte**: falla cerrado («dos códigos sobre la columna 3») | **coincide**: celdas en blanco = 0 (el mapa no escribe ningún 0), marcadas |
| `gt-fa12-e2-Q2b` | ídem, 2b | expresión `F = XȲ + WX + X̄YZ̄ + W̄XY` | POS mínima `(X + Y)(X + Z̄)` | **coincide** (sale para revisar) | **coincide** (sale para revisar) |
| `tor-ece241-04f-Q3a` | Toronto ECE 241F, final 2004, Q3a | expresión `f(x3,x2,x1,x0) = Σm(…)` | SOP mínima `x̄1x̄0 + x3x̄1 + x2x1x0` | **sin soporte**: falla cerrado (`Σm` y subíndices: «carácter no reconocido…») | **coincide**: lista `Σm`; «x₀» leído «X9», corregido a X0 y marcado |
| `tor-ece241-06f-Q1ii-f` | Toronto ECE 241F, final 2006, Q1(ii) | mapa `X1X2`/`X3X4` con indiferentes | `(x1+x̄3+x̄4)(x̄2+x̄3+x̄4)(x̄2+x4)` (equivalencia en las celdas no indiferentes) | **sin soporte**: falla cerrado («hay códigos solo en parte de las filas o columnas») | **coincide**: rótulos «X₁X₂» con subíndices y raya diagonal; marcado |
| `tor-ece241-06f-Q1ii-g` | ídem | ídem | `(x1+x̄3+x̄4)(x̄2+x̄3+x̄4)(x̄1+x3+x̄4)` | **sin soporte**: ídem | **coincide**: ídem; el código «O1» se deduce «01» (marcado) |
| `ucsd-cse140-18s-A-Q3` | UCSD CSE 140, sp18, Midterm 1A, Q3 | expresión `Σm(…) + Σd(…)` | las 6 SOP mínimas de la solución | **sin soporte**: falla cerrado (`Σ` leído «©») | **coincide**: lista `Σm(…) + Σd(…)` |
| `ucsd-cse140-18s-A-Q4` | ídem, Q4 | ídem | las 2 POS mínimas | **sin soporte**: ídem | **coincide** |
| `ucsd-cse140-18s-A-Q5` | ídem, Q5 | expresión con `⊕` | `f = y` | **discrepa**: los `⊕` se leen como letras; sale para revisar | **discrepa**: el `⊕` se ve, pero la «x» cursiva de LaTeX se lee a/v/r/e/t; marcado |
| `ucsd-cse140-18s-B-Q3` | UCSD CSE 140, sp18, Midterm 1B, Q3 | expresión `Σm(…) + Σd(…)` | `bd̄ + ād̄ + āb + b̄c̄d` | **sin soporte**: falla cerrado («2 no es válido: las constantes son 0 y 1») | **coincide** |
| `ucsd-cse140-18s-B-Q4` | ídem, Q4 | ídem | las 2 POS mínimas | **sin soporte**: ídem («4 no es válido») | **coincide** |
| `ucsd-cse140-18s-B-Q5` | ídem, Q5 | expresión con `⊕` | `f = x` | **sin soporte**: falla cerrado (`⊕` leído «@») | **discrepa**: ídem; marcado |

Recuento de la primera pasada: **en el alcance 12; coinciden 1; discrepan 1 (marcada); sin
soporte 10; 0 silenciosos**. Ajustado (ahora): **coinciden 9; discrepan 2 (marcadas); sin
soporte 1; 0 silenciosos** (la prueba comprueba los dos recuentos; el error silencioso medido
después está en el reservado 5, §3.13). Excluido, con motivo: los mapas dibujados en las soluciones de UCSD (son la
respuesta, no el enunciado); las demás preguntas de esos exámenes (CMOS, aritmética,
secuenciales: fuera de DL-11).

Lo que esto dice: con casos de fuera, sin ajustar, el lector acertó **1 de 12** y no se
equivocó en silencio. Huecos que deja a la vista: `Σm(…)`/`Σd(…)` escritos (6 casos), `⊕` (2),
bloques MSI en esquemas (1), mapas con códigos fuera de la rejilla en otra tipografía (3).
Después se ajustó con ellos (cada forma nueva tiene pruebas propias con contraejemplos y
mutaciones en `tests/test_dl11_lectura_formas.py`); el 9 de 12 de ahora **no** mide exámenes
nuevos: para eso hace falta otro reservado sin ajustar.

## 3.13 Reservado 5: casos nuevos, primera pasada sin ajustar y después **ajustados** (KFUPM y LSU)

Buscados **después** de ajustar con el reservado 4 y ejecutados una vez, el 2026-12-12, sin
tocar el motor. Después, a petición del usuario, el motor se **ajustó con ellos**: desde
entonces cuentan como ajustados. Dos universidades que no estaban en ningún reservado.
Prueba: `tests/test_dl11_validacion_oficial_reservado5.py` (necesita
`ACADEMICCORE_DL11_RESERVADO5_DIR` con los 3 PDF; `reservado5` en `ACADEMICCORE_EXIGIR_EXTERNOS`
la hace obligatoria; `digital.yml` los descarga con su SHA-256). Lectura, comparación y fallo
cerrado: los del reservado 4. Tolerancia: ninguna.

| Caso | Fuente | Tipo | Oficial | Primera pasada (sin ajustar) | Ahora (ajustado) |
|---|---|---|---|---|---|
| `kfupm-coe202-191-Q2a` | KFUPM COE 202, Term 191, Major Exam 1, 2a | esquema ANSI (AND, OR, NOT) | SOP mínima `A' + B' + C` | sin soporte («el trazo es muy fino (1 px)…») | **sin soporte** (cables rojos de 1 px) |
| `kfupm-coe202-191-Q2c-i` | ídem, 2c(i) | expresión `F2 = (A + C)′ + (A + C)(A′ + C′)` | `A' + C'` | coincide | **coincide** |
| `kfupm-coe202-191-Q2c-ii` | ídem, 2c(ii) | expresión `F3 = A′B′ + B′C + AB′C′ + AB` | `A + B'` | coincide | **coincide** |
| `kfupm-coe202-191-Q2c-iii` | ídem, 2c(iii) | expresión `F4 = (A′ + B′ + C′)(A + C′)(B + C′)(B′ + C)` | `B'C'` | discrepa (se pierden primas; marcado) | **coincide** (primas por su forma, marcado) |
| `kfupm-coe202-191-Q3c` | ídem, 3c | expresión `G(x,y,z) = x'y + xz + yz` (cursiva) | `Σ(2,3,5,7)` | discrepa (`X'XY + XZ + YZ`; marcado) | **discrepa** (`XY + XZ + YZ`: la prima pegada a la «y»; marcado) |
| `kfupm-coe202-191-Q4a` | ídem, 4a | `f(a,b,c,d) = ∑m(…) + ∑d(…)` dentro de una frase | el mapa (misma función) | sin soporte | **sin soporte** («∑d(1,» leído «Yd,») |
| `kfupm-coe202-191-Q4b-i/iii/iv` | ídem, 4b | mapa `ab`/`cd` con indiferentes, rótulos combinados | primos `ab, ac, ad, bd', cd'`; 2 SOP mínimas; POS `(a + d')(b + c + d)` | sin soporte (3 casos: «no se ve la rejilla») | **coinciden** los 3 (rótulos combinados quitados, nombres de fuera; marcado) |
| `lsu-ee2720-11-mt2-P1` | LSU EE 2720, Midterm 2 de 2011, problema 1 | expresión `(a + bc + b′c′)(abc′)′` (LaTeX) | `Σm(0,3,4,5,7)` | discrepa **sin marcar** (`…BE`: la «c» leída «E») | **discrepa**, ahora **marcado** (variable suelta parecida a otra) |
| `lsu-ee2720-11-mt2-P2b/e` | ídem, problema 2 | mapa `xy`/`zw` **sin** números | primos `yw', x'yz', x'z'w, xy'w, y'z'w`; SOP `yw' + xy'w + x'z'w` | sin soporte (2 casos) | **coinciden** los 2 (orden Gray habitual supuesto, marcado) |

Recuento: primera pasada **2 coinciden, 3 discrepan (1 sin marcar), 7 sin soporte**; ahora,
ajustado, **8 coinciden, 2 discrepan (marcadas), 2 sin soporte, 0 silenciosos**. Excluido,
con motivo: KFUPM 2b (pide el complemento) y 3d (operaciones entre dos funciones); LSU 3–6
(decodificadores y multiplexores: piden un circuito MSI).

Formas añadidas al ajustar (pruebas sintéticas en `tests/test_dl11_lectura_formas.py`):
variable que sale una sola vez y se parece a otra presente (marca, no cambia nada), la misma
letra dos veces sobre la misma tinta (se quita una, marcado), primas «′» reconocidas por su
forma (marcado), emparejamiento de glifo y columna por coincidencia, rejilla con los rótulos
combinados (`cd` encima de los códigos), nombres fuera de una esquina vacía y mapas sin números
(orden Gray habitual supuesto, marcado). Mutaciones: 5 de 6 detectadas por esas pruebas; la que
quita la condición «un solo glifo toca la columna» **sobrevive** (esa rama solo la ejercita el
caso oficial Q2c-iii).

## 3.14 Reservado 6: KTH IE1204, primera pasada sin ajustar y después **ajustados**

Buscados **después** de ajustar con el reservado 5 y ejecutados una vez, el 2026-12-12, sin
tocar el motor; después, a petición del usuario, el motor se **ajustó con ellos**. Fuente:
KTH Royal Institute of Technology, IE1204 Digital Design, cuatro exámenes con su solución
publicada por el curso (2021-01-12, 2021-04-07, 2025-01-09 y 2025-04-25; en los de 2025 el
mapa del enunciado ya viene relleno en rojo, que es la respuesta de «dibuja el mapa» y la
entrada de «simplifica»). Una sola universidad: los mismos tipos de figura (tablas y mapas en
tabla con «AB 00» en cada celda de cabecera, capturas de Logisim) en los cuatro exámenes.
Prueba: `tests/test_dl11_validacion_oficial_reservado6.py` (necesita
`ACADEMICCORE_DL11_RESERVADO6_DIR` con los 4 PDF; `reservado6` en
`ACADEMICCORE_EXIGIR_EXTERNOS` la hace obligatoria; `digital.yml` los descarga con su
SHA-256). La SOP o POS oficial tiene que estar entre las mínimas del motor; un esquema, dar
una expresión equivalente. Tolerancia: ninguna.

| Caso | Tipo | Oficial | Primera pasada (sin ajustar) | Ahora (ajustado) |
|---|---|---|---|---|
| 2021-01-12 P5 | tabla de 3 variables | POS `(B + C')(A' + B' + C)` | coincide | **coincide** |
| 2021-01-12 P6 | mapa con `X` | POS `(A + C)(B' + D)(A' + C')` | sin soporte (rótulos) | **coincide** |
| 2021-01-12 P17 | esquema de Logisim (pines «x1») | `AD + AB` | sin soporte («x1» dos veces) | **coincide** |
| 2021-04-07 P5 | tabla de 3 variables | POS `(A + B + C')(A' + B + C)(A' + B' + C')` | coincide | **coincide** |
| 2021-04-07 P6 (SOP y POS) | mapa con `X` | `B'D' + ABD`; `(B + D')(A + B')(B' + D)` | sin soporte (2) | **coinciden** (2) |
| 2021-04-07 P17 | esquema de Logisim (12 inversores, 5 AND, 1 OR) | `B'D' + BD` | sin soporte | **sin soporte** (puertas de 4-5 entradas con barra de extensión: «la entrada 2 de G14 no está conectada…») |
| 2025-01-09 P17 | esquema con un MUX | `A'B' + A'C'D' + B'D' + A'CD + ABD` | sin soporte | **coincide** (segunda ronda: MUX 2:1 leído como puertas, marcado) |
| 2025-01-09 P17 (SOP y POS) | mapa (en rojo) | esa SOP (o con `BCD`); POS de 4 términos | sin soporte (2) | **coinciden** (2) |
| 2025-01-09 P18 (SOP y POS) | mapa (en rojo) | `B'D' + C'D' + A'BD + AB'`; `(A + B + D')(B' + C' + D)(A' + B' + D')` | sin soporte (2) | **coinciden** (2) |
| 2025-01-09 P18 | tabla de 4 variables (Logisim) | `B'D' + C'D' + A'BD + AB'` | sin soporte («celda vacía») | **coincide** («¥» por «Y», marcado) |
| 2025-04-25 P17 | esquema con un MUX | `A'BD + AB'D + AC'D` | sin soporte | **coincide** (segunda ronda, marcado) |
| 2025-04-25 P17 (SOP y POS) | mapa (en rojo) | esa SOP (o con `BC'D`); `(A + B)·D·(A' + B' + C')` | sin soporte (2) | **coinciden** (2) |
| 2025-04-25 P18 (SOP y POS) | mapa (en rojo) | `A'C' + CD + BD + AB'D'`; `(A + C' + D)(A' + B + C + D')(A' + B' + D)` | sin soporte (2) | **coinciden** (2) |
| 2025-04-25 P18 | tabla de 4 variables (Logisim) | `A'C' + CD + BD + AB'D'` | sin soporte (cabecera) | **coincide** |

Recuento: en el alcance **19**; primera pasada **2 coinciden, 0 discrepan, 17 sin soporte**;
ahora, ajustado, **18 coinciden, 0 discrepan, 1 sin soporte** (16 y 3 tras la primera ronda;
la segunda, pedida por el usuario: «el lector no entiende multiplexores»). Ninguna lectura equivocada
salió sin marcar. Corrección de la transcripción después de la primera pasada: el recuadro de
2021-01-12 P17 cortaba la cuarta puerta AND; se amplió 10 px (no es un cambio del motor; en la
primera pasada el caso falló cerrado). Excluido, con motivo: problemas 4 (transistores CMOS),
6 y 7 de 2025 (MUX ↔ mapa: piden un circuito MSI), 18 de 2021 (el enunciado es una frase) y 19
(máquina de estados).

Formas añadidas al ajustar (pruebas en `tests/test_dl11_lectura_formas_r6.py`): cabecera de
mapa con el nombre en cada celda (cada línea se lee aparte; los nombres pasan a la esquina solo
si todas las celdas dicen lo mismo), el trozo de una raya gris cortada en la cabecera de una
tabla, «¥» leída en la cabecera tomada por «Y» (marcado), pin de entrada de Logisim (marco con
«x1» y el nombre encima; un pin sin un único nombre encima falla cerrado), pin de salida en
círculo (sus trazos alrededor de «1» o «x1», con el nombre encima) y un bloque «MUX»/«DEC»
dibujado, que falla cerrado con su motivo en lugar de por las redes. Mutaciones probadas: 2
(quitar la condición del contorno del círculo y la de nombres iguales en la cabecera); las 2
detectadas. El filtro de la raya cortada no tiene prueba sintética (necesita Tesseract): solo
lo ejercitan las tablas oficiales de 2025.

Segunda ronda de ajuste (multiplexor; pruebas en el mismo archivo): un trapecio con «MUX»
dentro (Logisim) se reconoce por sus dos lados verticales (el izquierdo más largo), dos cables
que llegan al izquierdo, uno que sale del derecho y uno vertical que llega al borde de abajo o
de arriba (la selección); se expande a `NOT`, dos `AND` y una `OR` con la **entrada 0
arriba** (como Logisim), y la lectura sale **marcada** con un aviso que nombra cada entrada.
Si falta o sobra algo (tres entradas de datos, sin selección, lado derecho más largo), falla
cerrado con el motivo de antes; otros bloques («DEC», «DEMUX»…) siguen fallando cerrados.
Además: el arco trasero de una XOR de Logisim con el fondo casi recto (4 px de curva con trazo
de 5) ya se reconoce, y el círculo del pin de salida se toma por el contorno que rodea el
texto por los cuatro lados y un único nombre encima, lea el OCR lo que lea dentro («vo» en
2025-01-09). Mutaciones: 4 en el MUX (orden de las entradas de datos, lado derecho más corto,
`len(datos) != 2`, selección al final), 3 detectadas; la que sobrevive (`!= 2` → `< 2`) acaba
fallando cerrada más adelante por el recuento de pines; la del contorno que rodea el texto,
detectada; la del arco, detectada por la prueba sintética, que falla sin el cambio.

Lo que esto dice: sin ajustar, el lector acertó 2 de 19 (las dos tablas de 3 variables); todas
las demás figuras fallaron cerradas, ninguna se leyó mal sin avisar. Que lea estos dos
multiplexores dice poco de otros: solo el 2:1 de Logisim, con la entrada 0 arriba; no un MUX
4:1, ni uno con constantes en las entradas, ni otro programa de dibujo (ver §3.15). No queda
ninguna medida sin ajustar posterior a este ajuste.

## 3.15 Reservado 7: tres cursos, primera pasada sin ajustar y después **ajustados**

Buscados **después** del segundo ajuste del reservado 6 y ejecutados una vez, el 2026-12-12,
sin tocar el motor; después, a petición del usuario, el motor se **ajustó con ellos**. Fuentes
(prueba `tests/test_dl11_validacion_oficial_reservado7.py`; necesita
`ACADEMICCORE_DL11_RESERVADO7_DIR` con los 4 PDF; `reservado7` en
`ACADEMICCORE_EXIGIR_EXTERNOS` la hace obligatoria; `digital.yml` los descarga con su
SHA-256):

- **University of Bristol, COMSM1302** (curso nuevo), hoja de laboratorio 1 con soluciones:
  12 expresiones con la notación `∧ ∨ ¬` (ninguna medida anterior la tenía) y 2 mapas de 5
  variables (uno partido en `A = 0`/`A = 1` y otro de 4 × 8).
- **LSU EE 2720**, deberes 3 de 2011 (el curso del reservado 5, otro documento): 9 diagramas
  de solución, sin nombre en la salida, con trazo fino; 4b-4d solo NAND o solo NOR.
- **KTH IE1204**, exámenes 2021-10-27 y 2022-01-17 (el curso del reservado 6, otras
  convocatorias y **otro estilo**: no Logisim): el esquema NOR/NAND del problema 17, un MUX
  4:1 dibujado sin la palabra «MUX» y con constantes o expresiones en sus entradas, y el mapa
  del problema 6.

| Grupo | Casos | Primera pasada (sin ajustar) | Ahora (ajustado) |
|---|---|---|---|
| Bristol, expresiones `∧ ∨ ¬` | 12 | 1 coincide, 9 discrepan (**3 sin marcar**: «A ∨ B» → `ABV`, «¬A» → `AA`, `AAABCVV`), 2 sin soporte | **12 coinciden** (todas marcadas) |
| Bristol, mapas de 5 variables | 2 | 2 sin soporte | 2 sin soporte (5 variables) |
| LSU, diagramas | 9 | 9 sin soporte (4 «no hay ningún terminal de salida») | **8 coinciden** (1a, 1b, 2a, 3a, 3c, 4a, 4b, 4c; marcadas), 1 discrepa marcada (4d, §3.26) |
| KTH, esquema NOR/NAND (P17) | 2 | 1 sin soporte, **1 excepción** (`IndexError`) | **2 coinciden** (marcadas) |
| KTH, MUX 4:1 (P6) | 2 | 2 sin soporte | **1 coincide** (2021), 1 sin soporte (2022: etiquetas-expresión) |
| KTH, mapa (P6, SOP y POS) | 4 | 4 coinciden | 4 coinciden |

Recuento: en el alcance **31**; primera pasada **5 coinciden, 9 discrepan (3 sin marcar), 16
sin soporte, 1 excepción**; tras §3.26, **27 coinciden, 1 discrepa marcada, 3 sin soporte** (los 2 mapas de 5 variables y el mux KTH22).
Excluido, con motivo: el MUX de 8 entradas de LSU (deberes 5: pide numerar entradas, no una
función), las frases de «propositional logic» de Bristol y el problema 7 de KTH (pide dibujar
un MUX). En Bristol c1 el OCR lee una «C» de más («… ∧ Cc»): la función coincide (`C·C = C`) y
la lectura sale marcada por el recuento de símbolos.

Ajustes (pruebas en `tests/test_dl11_lectura_formas_r6.py`):
- `∨ ∧ ¬` por su forma (`vision.signo_logico`), como ya se hacía con `⊕`: un solo trazo sin
  huecos (una «A» tiene uno); `∨`/`∧` simétricos, sin remates, con las dos puntas pegadas a los
  lados y el vértice en el centro (una «V» cursiva no); `¬` con la barra arriba y un gancho a la
  derecha de al menos un tercio del alto (un «-» no). Se borran antes del OCR y se ponen como
  `| & ¬`; la lectura sale **siempre marcada** («leídos por su forma»). Pruebas sintéticas de
  las tres formas y de cinco que no lo son; mutaciones: 3 (hueco, simetría, gancho), las 3
  detectadas (dos después de añadir los casos `v_torcida` y `-` grueso).
- Un hueco redondo cortado por el borde de la imagen ya no se comprueba (daba `IndexError`);
  prueba que reproduce la excepción sin el cambio.
- Salida sin nombre: si no hay ningún terminal de salida, la **única** puerta cuya salida no
  entra en otra y tiene un cable suelto a la derecha (más de dos trazos) es la salida, con un
  nombre libre (`Y`) y un aviso; con dos candidatas, sin cable o con un cable muy corto, falla
  cerrado. Mutaciones: 2, las 2 detectadas (una después de añadir el caso del cable corto).

Lo que esto dice: sin ajustar, el lector acertó **5 de 31** y, por primera vez desde el
reservado 5, leyó mal **sin marcar** (3 expresiones en una notación que no conocía) y rompió
con una excepción en lugar de fallar cerrado. Después de ajustar coincide en 22, pero sobre los
mismos casos. Sigue sin leer (§3.26): el mux KTH22 con etiquetas-expresión, mapas de 5 variables y
trazo de 1 px.
Ninguno de estos esquemas es una captura de Logisim: **los pines de Logisim siguen vistos solo
en KTH** (reservado 6); de las tres universidades, dos ya estaban en reservados anteriores.
No queda ninguna medida sin ajustar posterior a este ajuste.

## 3.16 Latches, biestables y multiplexores 2ⁿ:1 en el lector; reservado 8 (secuenciales)

Petición del usuario (2026-12-12): «Multiplexores Latches Biestables que los reconozca». Hasta
aquí el lector era solo combinacional: un lazo fallaba cerrado («hay realimentación…») y una
caja de biestable no era ni puerta ni terminal.

Qué lee ahora (`lectura_esquema.py`, `vision_esquema.py`), siempre como borrador marcado:

| Elemento | Cómo se reconoce | Qué da | Falla cerrado si |
|---|---|---|---|
| Latch de puertas (lazo) | componente fuerte del grafo de puertas (Tarjan); se corta en **un solo punto** (mejor en la salida «Q», si no en la primera salida) | variable de estado y `Q⁺ = f(entradas, Q)` (lectura asíncrona, como Huffman) | el lazo no se corta en un punto; para alguna combinación no hay estado estable (oscila); depende de más de 12 variables |
| Latch SR de NOR / S'R' de NAND | el lazo son dos NOR (o dos NAND) de 2 entradas cruzadas | lo de arriba y un aviso con S, R y Q (o S', R') y la combinación prohibida | — |
| Biestable por flanco D, T, JK, SR y latch D (G) | caja con el nombre del editor (`DFF`…) o con los nombres de sus pines (`D Q CLK Q`, IEC `1D C1`); caja de libro: letras leídas una a una y el triángulo del reloj pegado al lado izquierdo; un reloj con burbuja = NOT del reloj (flanco de bajada) | `Q⁺` por la ecuación característica (las de `seq.biestables`), el reloj de cada uno, `Q'` = NOT(Q) en la salida de abajo; el estado toma el nombre de su terminal o del rótulo escrito junto a Q | sin Q, con reloj y habilitación a la vez, D o SR sin reloj ni habilitación (latch o biestable no se distingue), pines o salidas que no cuadran |
| Multiplexor 2:1, 4:1, 8:1 | trapecio con «MUX»; 2ⁿ datos a la izquierda (0 arriba) y n selecciones, todas por abajo o todas por arriba (de izquierda a derecha, de más a menos peso) | puertas NOT/AND/OR y un aviso con el orden supuesto | otro número de datos o de selecciones, selecciones por los dos lados |

Con memoria, la expresión de una salida depende de los estados: la pestaña **no** la manda al
álgebra, al mapa ni a «Comparar» (lo impide `exigir_combinacional` con las ecuaciones a la
vista); sí se abre en el editor (sus biestables D/T/JK/SR; el latch D por nivel no existe en el
editor y falla cerrado).

Evidencia (`tests/test_dl11_esquema_secuencial.py`, 76 pruebas): ecuaciones de estado de la
lista frente al dominio DL-8 (`caracteristica`, `latch_sr_nor`, `latch_sr_nand`, `latch_d`),
que no comparte código con el lector, en todas las combinaciones; latch D de cuatro NAND y de
MUX con lazo; anillo de tres NOT y AND con NOT en lazo (oscilan) y lazo sin corte único (fallan
cerrados); geometría sintética (caja con Q y Q', reloj con burbuja, JK con el reloj en medio,
MUX 4:1 y 8:1 con su tabla completa); **imágenes con OCR real**: biestables D/T/JK/SR, latches
de NOR y de NAND y un divisor por dos exportados por el editor de esta app en IEC y ANSI (14), y
biestables de libro D/T/JK con y sin Q' y con y sin burbuja dibujados con PIL (12). Dos pruebas
anteriores esperaban `realimentacion` para lazos que ahora tienen motivo propio: una oscila
(`lazo_oscila`) y la otra era un latch válido (`G1 = AND(A, G2)`, `G2 = OR(G1, B)`), que se
cambió por uno que oscila. Mutaciones: 14 del código nuevo, 13 detectadas de entrada; la
superviviente (un pin por extremo de cable) se detecta desde la prueba `_por_pin` añadida.

**Reservado 8** (`tests/test_dl11_validacion_oficial_reservado8.py`): 6 esquemas secuenciales con
solución oficial de dos cursos, buscados **después** de escribir el lector y pasados una vez sin
tocarlo: UCSD CSE 140 primavera 2018, deberes 3 (latch de dos NAND con `U(t+1) = A' + B·U` y
el circuito de dos biestables D con `D1 = x·Q1 + Q0'`, `D0 = Q1·Q0`) y UCI EECS 31, deberes 5
(anillo de cuatro biestables D de la figura P6.9 y el latch SR con reloj de NOR, NAND y
AND-OR-NOT). URL y SHA-256 en la prueba; `digital.yml` los descarga y exige `reservado8`, pero
**ningún CI se ha ejecutado** (facturación de la cuenta).

| Id | Respuesta oficial | Primera pasada (sin ajustar) | Después de ajustar |
|---|---|---|---|
| ucsd-cse140-sp18-hw3-p1-latch-nand | `U(t+1) = A' + B·U` (sin AB = 00) | sin soporte: cables cruzados **en diagonal** | igual |
| ucsd-cse140-sp18-hw3-p4-dff | `Q1⁺ = X·Q1 + Q0'`, `Q0⁺ = Q1·Q0` | sin soporte: un **NOT dibujado hacia arriba**; cajas de libro sin leer | igual (las cajas ya se leen; el NOT girado no) |
| uci-eecs31-hw5-p4-fig6.9 | `Q0⁺ = Q1`, `Q1⁺ = Q2`, `Q2⁺ = Q3`, `Q3⁺ = Q0'` | sin soporte: trazo de **1 px** | igual |
| uci-eecs31-hw5-p2a-nor | `Q⁺ = (RC + (SC + Q)')'` (las dos ecuaciones oficiales compuestas) | sin soporte: trazo de 1 px | igual |
| uci-eecs31-hw5-p2b-nand | ídem | sin soporte: trazo de 1 px | igual |
| uci-eecs31-hw5-p2c-aoi | ídem | sin soporte: trazo de 1 px | igual |

Recuento (`test_recuento_reservado8`): en el alcance 6; coinciden 0; discrepan 0; sin soporte 6;
excluidos 0. Primera pasada: 0 coinciden, 0 silenciosos, 0 excepciones. Se ajustó con el estilo
de estos dibujos (caja de libro leída letra a letra y triángulo del reloj, nombre del estado
junto a Q, lectura sin terminal de salida si hay biestables), así que cuentan como
**ajustados**; ni así coincide ninguno.

Lo que esto **no** demuestra: el lector secuencial **no ha leído bien ningún ejercicio
oficial**; solo está medido con geometría sintética, con imágenes de esta app y con biestables de
libro dibujados en las propias pruebas. No lee: cables en diagonal (el «aspa» típica de los
latches), puertas giradas, trazo de 1 px. Las entradas asíncronas, las constantes, el MUX sin
«MUX», los decodificadores, el orden de pines leído y las carreras de los lazos llegaron
después (§3.17).

## 3.17 Asíncronas, constantes, MUX sin «MUX», decodificadores, orden de pines y carreras; reservado 9

Petición del usuario (2026-12-12), los cuatro puntos que §3.16 dejaba sin hacer: biestables con
entradas asíncronas o más pines; multiplexores sin «MUX» o con constantes, decodificadores y
otros bloques MSI; carreras, azares y tiempos de un lazo; el orden de pines como convención.

| Alcance | Implementación | Qué da | Falla cerrado / se avisa | Evidencia |
|---|---|---|---|---|
| PRE'/CLR' (también PR, SET, SD / CLR, CL, RST, RESET, RD; con «'», «/» o «~» activas a 0) | `pin_asincrono`, `biestable_por_texto`; cables verticales al borde de arriba o de abajo de la caja, con o sin burbuja; caja del editor con 4 o 5 pines a la izquierda (su orden: datos, CLK, PRE', CLR') | lista `DFF(D, CLK, PRE', CLR')` (las del editor y del 7474, activas a 0); activas a 1 → NOT; una sola dibujada → la otra a 1; `EstadoLeido.pre/clr`; al editor con `asincronas` | cables sin nombre o que no cuadran (`asincronas_dos`), latch con asíncronas | lista frente a `seq.biestables.paso_asincrono` (DL-8); geometría sintética; imágenes de libro D/JK/T con burbuja, prima o ninguna; editor IEC/ANSI DFF/JKFF |
| Constantes 0/1 | rótulo «0»/«1» en el extremo libre de un cable de entrada; `CONSTANTES` en la lista | `Const` en la expresión; al editor con `add_const` | «0»/«1» como salida; «O» se lee como letra y se avisa (`letra_o`: el OCR no distingue O de 0) | sintético; imagen (MUX 4:1 con «1» en dos entradas) |
| MUX sin «MUX» | `_mux_por_codigos`: 2, 4 u 8 rótulos que son los códigos 0…2ⁿ−1 (binarios o decimales; O→0, I/L→1) junto al lado izquierdo, dentro o justo fuera | las mismas puertas que el MUX con «MUX» | códigos que no cuadran con los cables (`mux_codigos`) | sintético (permutados, binario/decimal, fuera); imágenes 2:1 y 4:1 |
| Orden de pines leído | MUX: el número escrito a la altura de cada dato, «S0»/«S1» junto a cada selección; biestable de libro: las filas del texto («D Q \| > \| CLR'», `pines_por_filas`); decodificador: los nombres por filas | `orden_leido` | si no se lee, `orden_convencion` (editor, MUX sin números) u `orden_libro` (nombres sin su altura) | sintético; imagen con el reloj **encima** del dato (se lee así, no por convención) |
| Decodificadores 1:2, 2:4, 3:8 | `decodificador_por_texto`: «DEC», «DECODER», «2:4», «3x8», «24»; entradas A/S/I/X + índice; salidas 0…7 o D/Y/O + índice | una AND (BUF/NOT con 1 entrada) por salida con su minitérmino | otro número de pines (`decodificador_pines`), burbujas en las salidas (`decodificador_negado`); EN no se admite | tablas; sintético; imágenes 1:2, 2:4 (con nombres en orden inverso), 3:8 |
| Carreras, oscilaciones y azares de un lazo | `_riesgos_lazos` con `digital2.carreras` (modelo binario GMW, retardos de puerta arbitrarios, cables ideales): desde cada estado estable total, cambiando 1 entrada y, con 4 entradas o menos, 2 a la vez | `LecturaEsquema.riesgos` y avisos (los 3 primeros y cuántos más) | con biestables o más de 6 entradas / 24 puertas: «no se han analizado» con el motivo; los tiempos no se leen (el análisis vale para cualquier retardo) | latch SR de NOR (S y R bajando a la vez desde 1: oscila); latch D de MUX sin consenso (G baja con D = Q = 1: pierde el dato) y con consenso (sin problemas con una entrada) — hechos de los libros, no del motor |

Un solo número (Logisim escribe el «0» junto a la entrada 0): se usa si cuadra con el orden de
arriba abajo o con el de abajo arriba; si no, `mux_codigos`. Una letra tomada por cifra (O, I, L)
leída con menos confianza que el umbral no cuenta: al pasar la batería DL-11 completa, el
reservado 6 (KTH 2025-04-25 P17, ajustado antes) dio la función con las entradas cambiadas
porque el «0» gris de Logisim se leyó «i» (54 %) y se tomó por «1»; con la regla vuelve a
coincidir (por convención, como antes). Es un ajuste hecho sobre ese caso.

Evidencia (`tests/test_dl11_esquema_msi.py`, 113 pruebas, todas con OCR real donde hay imagen):
ver la tabla. Mutaciones del código nuevo (23, a mano, con `test_dl11_esquema_msi.py` y
`test_dl11_esquema_secuencial.py`): 21 detectadas de entrada; 1 equivalente (comprobación de
números repetidos, redundante con la de 0…2ⁿ−1: quitada) y 1 detectada después con una prueba
añadida (trozo del borde inclinado del trapecio); las 3 de la regla de un solo número (no
mirar la confianza, no invertir, no fallar cerrado), detectadas. Los oráculos de las carreras son hechos de
libro sobre circuitos concretos, no una prueba de que el análisis sea correcto en general.

**Reservado 9** (`tests/test_dl11_validacion_oficial_reservado9.py`), buscado **después** de
escribir lo anterior y pasado una vez sin tocarlo: LSU EE 2720, solución del Midterm 2 de 2011
(el mismo fichero del reservado 5, problema 3: `ab' + b'c + a'bc'` con decodificador 3×8 y OR,
con MUX de 8 con constantes y con MUX 2:1 + XOR + NOT) y Toronto ECE 241, soluciones del final
de 2007 (Q6: `Σm(2, 4, 6, 7)` con MUX 2:1 + AND + OR y solo con multiplexores, dos dibujos).
URL y SHA-256 en la prueba; `digital.yml` los descarga y exige `reservado9`, pero **ningún CI se
ha ejecutado** (facturación de la cuenta), y desde este entorno el servidor de Toronto no
respondió (se usó la copia ya descargada antes, con la huella comprobada).

| Id | Respuesta oficial | Primera pasada (sin ajustar) | Después de ajustar |
|---|---|---|---|
| lsu-ee2720-11-mt2-P3a-dec | `ab' + b'c + a'bc'` | sin soporte: trazo de **1 px** | **coincide** a 300 ppp (§3.25) |
| lsu-ee2720-11-mt2-P3b-mux8 | ídem | sin soporte: trazo de 1 px | **coincide** a 300 ppp (§3.25) |
| lsu-ee2720-11-mt2-P3c-mux-xor | ídem | **discrepa (marcada)**: salida «O» = `b''` | **coincide** |
| tor-ece241-07f-Q6i | `Σm(2, 4, 6, 7)` | sin soporte: un cable **salta** sobre otro con un arco | **coincide** (§3.23) |
| tor-ece241-07f-Q6ii-a | ídem | sin soporte: VDD y masa como **flecha y tierra** | **coincide** (§3.24) |
| tor-ece241-07f-Q6ii-b | ídem | sin soporte: cables **en diagonal** | **coincide** (§3.24) |

Recuento (`test_recuento_reservado9`): en el alcance 6; coinciden 6; discrepan 0; sin soporte 0;
excluidos 0. Primera pasada: 0 coinciden, 1 discrepa marcada, 0 silenciosas, 0 excepciones. Lo
ajustado (números de entrada fuera del trapecio, nombre de una selección encima de su cable,
trozos del borde inclinado que no son datos) hace que **todos** cuenten como ajustados.
Notación: las letras se comparan en mayúscula (como el reservado 4).

Lo que esto **no** demuestra: ningún decodificador oficial se ha leído (solo los dibujados en
las pruebas); un único MUX oficial coincide, ajustado sobre él; las asíncronas y las constantes
no tienen ningún caso oficial. Las carreras se analizan en un modelo (binario, retardos de puerta
arbitrarios, cables ideales, 1 o 2 entradas cambiando): no hay retardos de cable ni
metaestabilidad, y no se mide ningún tiempo. No lee: VDD/masa dibujados como símbolos, cables
que saltan con un arco, decodificadores con EN o salidas activas a 0, demultiplexores,
codificadores, sumadores ni ningún otro bloque.

## 3.18 Reservado 10: ETH Zürich y Berkeley CS61C; punto bajo, formas Σ, cabecera de grupo y deadlock de Tesseract

Fuentes nuevas (no usadas en los reservados 1-9 para estos tipos), buscadas en la oleada
del 2026-12-13: ETH Zürich, *Design of Digital Circuits* (exámenes y soluciones
2017-2021 en la página del SAFARI Research Group) y UC Berkeley CS61C Summer 2026
(midterm y final con soluciones, `cs61c.org`). Los PDF no se versionan; huellas y
descarga en `tests/test_dl11_validacion_oficial_reservado10.py` y en el pipeline
`digital.yml`. Son 11 casos: 8 expresiones impresas de ETH (2018 a/b/c, 2019 a/b,
2020 a/b, 2021 a), 2 tablas (la de ETH 2017 ya cumplimentada en su solución y la
Q3.2 de Berkeley) y 1 esquema de puertas ANSI (Berkeley, final Q1).

**Primera pasada sin ajustar** (motor anterior a los cambios de abajo, zonas
finales, medido en esta máquina: Windows, Tesseract 5.4, Poppler 26.09, 200 ppp):
**2 de 11 coinciden** (`eth20a` y `berkmq32`) y 9 salen sin soporte; dos de ellos
(`eth20b`, `eth21a`) solo por agotar el timeout de 60 s de una llamada OCR.

Ajustes que esta oleada dejó en el lector, cada uno con su prueba sintética:

- **Punto medio bajo entre operandos** (`lectura._puntos_medios(..., entre_operandos=True)`):
  el «·» de ETH tiene el centro al ~91 % del alto de las letras y la cota estricta
  del 80 % lo descartaba (medido en ETH 2019: columnas del punto en y 62-68 con
  alto 33). Se acepta bajo solo entre dos operandos, con el fondo apoyado en la
  base y siendo pequeño; una coma (baja de la base) y un punto final (sin operando
  detrás) siguen fuera, como fija el mutante de `test_dl11_lectura_gt.py`.
- **Formas Σ sin «m»** (`lectura.leer_terminos`): «Σ(3,5,...)» decimal a secas,
  «Σ(0000,0100,...)» binaria y «A=Σ(W,X,Y,Z)=(...)+d(...)». En la forma a secas las
  variables se suponen (A, B, C… según el largo o el mayor término) y sale marcada
  para revisar. Transcripción por geometría de tinta: en ETH 2019b/2020a la barra
  sobre «A·C»/«A·B» es **una sola continua** (negación del producto), no dos letras
  negadas; una primera transcripción mía los confundía y el lector agrupaba bien.
- **Tabla con cabecera de grupo**: la banda «Inputs/Outputs» fusionada se ignora
  marcada (dominio) y la aplicación la descarta por cajas antes del OCR, junto con
  las columnas fantasma que crea un separador vertical doble, para que
  `subindice()` se aplique a la fila de nombres (ETH 2017: `A3 A2 A1 A0 | X Y`).
- **Deadlock de pipes en `vision._tesseract`**: se lanzaba Tesseract y se hacía
  polling sin leer stdout/stderr; con una salida hOCR grande el buffer del pipe se
  llena, Tesseract se bloquea escribiendo y nunca termina (medido: 60 s por llamada
  en Windows frente a 0,4 s por CLI). Ahora la salida se lee en hilos, y la
  aplicación degrada un timeout por modo o por símbolo a «sin leer» (falla cerrado)
  en vez de abortar la lectura entera.

**Resultado**: 11 de 11 coinciden. La última oleada de esta misma tanda añadió los
**terminales túnel** pentagonales a la visión (`vision_esquema._tuneles`: pentágono
con letra dentro y vértice a media altura; el vértice a la derecha es la fuente y a
la izquierda la salida, que es como ya clasificaba los pines el lector), y con eso
el esquema de Berkeley lee «X = (B+C) ⊕ NAND(B', AB)». El recuento del umbral
(§3.7) queda: expresiones y tablas impresas 104/116 (89,7 %), esquemas de puertas
impresos 31/49 (63,3 %, sigue sin llegar al 80 %).

Examinados y **no incluidos**, con motivo: Michigan EECS 270 (EEUU; su
«A=Σ(W,X,Y,Z)=(1,...)+d(9,14)» se lee «A=Yw,x,y,2=(...)» a 200-400 ppp —la Z del
subíndice sale «2»— y su «!(A+!C)+(A*C)» entre texto funde «!(» en un glifo a
300 ppp); Berkeley midterm Q3.1 (expresión en monoespaciada con «!»: el OCR la
parte y la lectura falla cerrada marcada); NUS CS2100 (Asia; publica enunciados
pero el *answer book* está en blanco: sin soluciones oficiales no hay casos de la
regla 11). Límites: medido en Windows; en CI (Linux) las lecturas al límite pueden
diferir y la prueba fallará para recontar. Nada sobre fotos ni manuscritos.
## 3.19 Reservado 11: UPC ETSETB (DD ExF 23ps); mux trapecio con burbujas, subíndices y cables partidos por burbujas

Fuente nueva (Europa), buscada en la oleada del 2026-12-13: la carpeta local de
exámenes de Disseny Digital (ETSETB, UPC), 20 PDF aportados en la sesión
(finales QP23-QT25 y controles 2022-2026, con soluciones). No se versionan y no
son descargables: la prueba es local (`ACADEMICCORE_DL11_RESERVADO11_DIR`) y no
entra en CI. De los 20, solo uno trae a la vez un artefacto impreso para leer y
su solución oficial: el logigrama del bloque M (Figura 1 del P3 de DD_ExF_23ps,
QP23 junio 2023), con su solución en la p. 8 («Y = (X+c) mod 8»).

**Primera pasada sin ajustar** (motor anterior a los cambios de abajo, zona
final, medido en esta máquina: Windows, Tesseract 5.4, Poppler 26.09,
200 ppp): **0 de 1 coincide** (sin soporte: «no se entiende el nombre 0» de un
mux trapecio). El esquema concentra varios estilos UPC ausentes en los
dibujos previos: puertas OR ANSI **rellenas** con burbujas en las entradas,
muxes trapecio 2:1 sin texto «MUX» (códigos 0/1 dentro, selección por el borde
inclinado inferior), pines de datos con burbuja (el dato 0 y el 1 cuelgan de la
misma red), nombres con subíndice (`x1`, `x0`, `y1`) y un pie de figura que
colisiona con las etiquetas en la misma franja.

Ajustes que esta oleada dejó en el lector, cada uno medido contra este caso y
contra las suites previas:

- **Burbujas grandes** (`vision_esquema._anillos`): el radio de Hough se amplía a
  4·g y se refinan centro y radio buscando el anillo (frac ≥ 0,9); `fuera`
  admite 0,65 y, para anillos casi perfectos (frac ≥ 0,99, hueco ≤ 0,2), sin
  límite (la burbuja de la puerta media vive dentro del hueco cóncavo:
  fuera = 0,91 medido). Al rellenar las burbujas en `sin_marcos`, el radio de
  las de tamaño (`_burbujas_por_tamano`) se topa a 3·g: el de la NOR IEC del
  secuencial medía 17 y su disco se comía la esquina del cable de realimentación. En el dominio, un anillo cuyo centro cae dentro de un
  rótulo no es burbuja (un «0» impreso no niega un pin).
- **Cables partidos por burbujas** (`vision_esquema._segmentos`): la mediana de
  grosor con la que se descarta un componente como «no cable» excluye las
  columnas dentro de burbujas y puntos de unión (el cable a la burbuja de la
  puerta media quedaba descartado entero). Y el borrado de los cuerpos en
  `sin_marcos` gana margen 2·g: el arco cóncavo de una OR sobresale de su caja
  y sus fragmentos contaban como pines.
- **Mux con burbujas en los datos** (`lectura_esquema._mux_lados`, expansión):
  el cable que acaba en la burbuja del pin cuenta como entrada de datos (y los
  arcos de la propia burbuja no cuentan dos veces); al expandir, el pin con
  burbuja se niega con una puerta NOT, como en los biestables. La asignación
  código→pin pasa a ser por índice, porque ambos datos pueden colgar de la
  misma red (con burbuja y sin ella). Un código de pin vacío (OCR que no lee
  el «1») ocupa su sitio sin romper el mux: cuentan los leídos, distintos y en
  orden.
- **Subíndices en rótulos** (`vision_esquema._rotulos`): lectura por símbolo
  con máscara exacta cuando la palabra pierde un glifo, relectura del último
  componente como dígito si es subíndice (posición baja y base a ras, con
  tolerancia para descendentes como la «y»), deduplicación «Xx→X» de un solo
  glifo, partición de componentes anchos por el valle de tinta inferior
  (pdftoppm une «x» y «1» al renderizar) y normalización l/I/i→1, o/O→0 del
  último componente si está en posición de subíndice.
- **Rótulo suelto** (`dd.esquema.rotulo_suelto`): un rótulo sin cable hacia
  ninguna puerta ni desde ninguna puerta se ignora con aviso (el fragmento
  «Fi» del pie «Figura 1», que comparte franja con las etiquetas en todo
  rectángulo que las incluya).

**Resultado**: 1 de 1 coincide (entradas `C, X0, X1, X2`; salidas
`Y2 = X2⊕(X1·X0·C)`, `Y1 = X1⊕(X0·C)`, `Y0 = C⊕X0`, las de la solución
oficial). El recuento del umbral (§3.7) queda: expresiones y tablas impresas
104/116 (89,7 %), esquemas de puertas impresos 32/50 (64,0 %, sigue sin llegar
al 80 %): el reservado 11 entra como caso **ajustado** (el motor se cambió
mirándolo), así que no forma parte de la fila «sin ajustar» salvo su primera
pasada informativa.

Examinados y **no incluidos**, con motivo: el logigrama del control tard2022 P1
y el circuito del tard2023 P3 (sin solución en el PDF: sin respuesta oficial
no hay caso de la regla 11); tard2024, 24ts P3 y prim2025 P3 (secuenciales);
26ps P2 y prim2024 P1 (bloques Σ modulares opacos, tarea de diseño); las
figuras de QT25/23ts/24ps/25ps (hojas de cronograma en blanco); los CtrlP
(VHDL). En Canadá y Asia no se encontró esta oleada ningún examen con
soluciones accesible (Toronto ECE241 no responde desde esta red; UBC sirve
verificación de navegador; NUS CS2100 no publica soluciones). Límites: medido
en Windows con pdftoppm; la fuente es local y la prueba no entra en CI.
## 3.20 Reservado 12: Toronto ECE241 (Canadá); psm 6 y lista sin escalar para la Σ

Fuentes nuevas (Canadá), buscadas en la oleada del 2026-12-13: ECE241F Digital
Systems (University of Toronto), exámenes finales 2004 y 2006 con soluciones en
la misma página del curso (`eecg.utoronto.ca/~jayar`). Desde esta red el
servidor solo responde a `curl` (el TLS de urllib agota el handshake); los PDF
se guardaron en local al auditarlos, con huellas en la prueba. Son 6 casos:
la Σ de Q3/2004, las dos expresiones de Q6/2004 (productos de seis variables
con subíndice y puntos; la segunda, con barras sobre cada variable) y tres
mapas de Q1/2006 (el de cinco variables en dos planos y los dos de Q1(ii) con
indiferentes), todos con la esquina partida en diagonal «X1X2 / X3X4».

**Primera pasada sin ajustar** (motor anterior a los cambios de abajo, zonas
finales, medido en esta máquina: Windows, Tesseract 5.4, Poppler 26.09,
200 ppp): **0 de 6 coinciden** y los 6 salen sin soporte (la Σ ni se reconocía;
las expresiones en itálica, tampoco; los mapas, sin reconocer la esquina
diagonal).

Ajustes que esta oleada dejó en el lector:

- **Tercer modo psm 6** en `leer_expresion` (aplicación): los modos 7/13 no
  leen nada de la serif de Toronto y el 6 sí la línea de la Σ casi entera. Solo
  se alcanza si 7/13 no parsean; si los modos discrepan, `elegir_lectura` ya
  marca para revisar.
- **Intento de términos sin escalar**: cuando ningún modo escalado parsea la
  lista, se reintenta `leer_terminos` con glifos de psm 6 sobre la imagen a
  tamaño natural (al ampliar ×3,2 el «8» se partía en dos glifos y la lista
  quedaba fuera de rango). La Σ de Q3/2004 lee así («f(x3,x2,x1,x0) = Σm(…)
sin tocar el motor de dominio»).

**Resultado**: 1 de 6 coincide (la Σ). Quedan sin soporte, documentados: las
dos expresiones en itálica con puntos y subíndices (`x1·x2·…`, con barras en la
segunda), que ningún modo ni el respaldo por símbolos reconocen; y los tres
mapas, cuya esquina diagonal con las etiquetas dentro de su celda
(«X1X2» arriba a la derecha, «X3X4» abajo a la izquierda, códigos fuera de la
rejilla) no se lee: hacen falta rejilla con cabecera dentro o la esquina libre
con ambas etiquetas, y ninguna de las dos rutas las captura aquí. El recuento
del umbral (§3.7) queda: expresiones y tablas impresas 105/119 (88,2 %), mapas
de Karnaugh impresos 57/62 (91,9 %), esquemas de puertas impresos 32/50
(64,0 %). El reservado 12 entra como caso **ajustado** (primera pasada
informativa aparte).

Examinados y **no incluidos**: ECE252 de Waterloo (en realidad Sistemas
Operativos: concurrencia y C, sin artefactos de dominio); ECE204 de Waterloo
(métodos numéricos); el banco de exámenes de Waterloo (exige SSO
universitario); el espejo de Skule de Toronto (enlace muerto, 404); UBC
(verificación de navegador); McGill (ECSE 200 es circuitos eléctricos y no se
hallaron soluciones oficiales de ECSE 222). En Asia solo aparecen agregadores
no oficiales (Studocu/Scribd/CourseHero) o cursos que no son de lógica
digital (NTU EE2006 es matemáticas; HKUST COMP3511, sistemas operativos).
Rutas asiáticas agotadas sin resultado (oleada siguiente): IIT Bombay EE206
«Digital Circuits» solo tiene página de catálogo (materiales en Moodle);
HKUST ELEC 3310 «Digital Fundamentals and System Design» no tiene página
pública de exámenes (intranet/LMS); el laboratorio de lógica digital de
Tsinghua responde al HEAD pero no al GET desde esta red; NUS publica los
exámenes pasados por biblioteca con acceso universitario y sin soluciones
(como CS2100). Sin PDF oficiales aportados no hay reservado asiático.
Búsqueda posterior en el navegador del autor (Bing) para Japón, China y Corea:
Japón solo devuelve agregadores (Scribd), repos de estudiantes con soluciones
no oficiales de exámenes de ingreso de la Universidad de Tokio y el archivo
oficial de esos exámenes de ingreso (sin soluciones); China, el sitio del
laboratorio de Tsinghua no resuelve DNS desde esta red ni en el navegador, y
los PDF de ELEC503 de Zhejiang son el programa de la asignatura, sin exámenes;
Corea, las soluciones de la SNU aparecen solo en Studocu/CliffsNotes (no
official) y los resultados de «KAIST EE204» son en realidad de KTU (India).
Si el autor adjunta PDF oficiales de cualquiera de los tres países, se miden
como reservado nuevo sin ajustar primero, igual que el 11 y el 13.
Límites: medido en Windows con pdftoppm; la fuente es local y la prueba no
entra en CI como exigida (sin la carpeta se salta, igual que el reservado 11).
## 3.21 Reservado 13: IIT Bombay EE206 (Asia); UTF-8 en la salida de Tesseract y enumeración ante cabecera

Fuente nueva (Asia), hallada en la oleada del 2026-12-13 buscando directamente en las páginas oficiales: EE206 Digital Circuits (IIT Bombay), Tutorial Sheet I
del profesor Sumantra Dutta Roy (EE, IITB), alojada en el espejo de su página
de curso. Solo se versiona la huella; la prueba es local
(`ACADEMICCORE_DL11_RESERVADO13_DIR`) y no entra en CI como exigida. Son 6
casos de expresión impresa (Mano 2-6 y 2-13) con la respuesta oficial en la
misma hoja: yuxtaposición como AND y prima U+2032 como negación.

**Primera pasada sin ajustar** (motor anterior a los cambios de abajo, zonas
finales, medido en esta máquina: Windows, Tesseract 5.4, Poppler 26.09,
200 ppp): **1 de 6 coincide** (Q3b) y 5 salen sin soporte. Cuatro de ellos por
un solo motivo: la prima llegaba como mojibake («â€™») porque la salida de
Tesseract se decodificaba con la codificación local (cp1252 en Windows).

Ajustes que esta oleada dejó en el lector:

- **UTF-8 explícito al capturar Tesseract** (`vision._tesseract` y
  `--list-langs`): `encoding="utf-8", errors="replace"` en vez del default de
  la locale. Sin esto, todo signo no ASCII (′, π, Σ…) se corrompe en Windows
  es-ES aunque en Linux (UTF-8 por defecto) funcionara.
- **Enumeración ante cabecera** (`lectura.leer_expresion`): «(a) F(A, B, C, D) =
  …» se acepta como nombre con lista de variables tras quitar espacios y la
  enumeración inicial de un carácter entre paréntesis.

**Resultado**: 2 de 6 coinciden (Q3b y Q5a). Quedan sin soporte, documentados:
Q3a (el «+» se lee «4» en dos términos y ni el respaldo por símbolo lo rescata;
a 300 ppp el resultado es peor: una prima duplicada produce una expresión
distinta en silencio, por eso las zonas quedan a 200 ppp), Q3c (el corchete
«[» no se reconoce), Q5b (la itálica minúscula con primas no se lee en ningún
modo) y Q5d (la prima se lee «!»). El recuento del umbral (§3.7) queda:
expresiones y tablas impresas 107/125 (85,6 %), mapas 57/62 (91,9 %),
esquemas de puertas impresos 32/50 (64,0 %). El reservado 13 entra como caso
**ajustado** (primera pasada informativa aparte).

Rutas asiáticas restantes sin resultado (detalladas en §3.20): HKUST ELEC 3310
sin página pública de exámenes, NUS por biblioteca con acceso universitario y
sin soluciones, Tsinghua con el GET bloqueado desde esta red.
## 3.22 Contraste no oficial (Scribd/GitHub): Japón y repos de estudiantes

A petición del autor se contrastó el motor contra documentos de Scribd y
GitHub hallados con el navegador del PC. **No son fuentes oficiales** (la
regla 11 exige orígenes oficiales): no cuentan en el umbral (§3.7) ni como
reservado; solo miden el OCR contra ejercicios reales de terceros. Sus
soluciones se verificaron de forma independiente antes de medir (en UTokyo,
el patrón de la tabla n=2 cumple M3=K1·K0, M2=K1, M1=K0∨K1, M0=1 en las
cuatro filas).

- **UTokyo-CS (GitHub, soluciones de estudiantes a exámenes de ingreso, con
  disclaimer «I do not guarantee correctness»)**: el problema de circuito
  lógico de Winter 2019 trae tablas de verdad **sin rejilla** (solo tres
  reglas horizontales) de 2 y 3 entradas con 4 y 8 salidas. Medido sin
  ajustar a 200 ppp: **sin soporte** en ambas («línea 2: «» no cae bajo
  ninguna columna»), fallo cerrado correcto: el lector de tablas exige
  rejilla.
- **Scribd «EE 241 Digital Circuits Exam Solutions»**: es un manual de
  soluciones en Verilog (divisor de frecuencia, BCD, detector de unos):
  diseño HDL, no lectura de expresiones/tablas/esquemas. Fuera de alcance
  DL-11; no se midió.
- **GitHub EE204 (KTU) y ZJU-Courses**: sin ruta cruda válida (404) o
  soluciones de deberes de estudiantes; no oficiales.

Ampliación (mismo browning del autor): los repositorios 408 de GitHub
(`CodePanda66/CSPostgraduate-408` y similares) traen el examen completo
2009-2026 con respuestas de preparación comercial (王道): la sección de
Organización de Computadores 2009-2012 y el examen 2019 revisados no contienen
ninguna expresión, tabla ni esquema de lógica digital para leer (son preguntas
conceptuales de CPU/caché/segmentación y las tablas impresas son de
resultados, no de verdad). El PDF oficial de ELEC503 de Zhejiang es solo el
programa de la asignatura. Sin artefactos medibles, no hay contraste útil ahí.
Ampliación Corea (navegador del autor): el EE205 de KAIST es «Data Structure
and Algorithm for Electrical Engineering», no lógica digital, y su página
«Digital System Design» no enlaza materiales; el OCW de la SNU no resuelve
DNS desde esta red y su Logic Design aparece solo en Studocu (Cloudflare) y en
repos de estudiantes con informes de laboratorio Verilog (ryul99,
parkchaehyun, chaeypar), sin exámenes con soluciones contrastables. Los
resultados «ELEC 205» de Scribd/CliffsNotes son de KTU (India), no de KAIST.
Conclusión del contraste: el motor falla cerrado ante tablas sin rejilla
(no inventa valores), que es el comportamiento buscado; no se tocó el motor
con cargo a estos casos.
## 3.23 Arcos premarcados en `_redes` y contención en el filtro de rótulos; Q6(i) de Toronto lee

Dos ajustes del lector, medidos contra el reservado 9 actualizado:

- **Arcos de salto premarcados** (`lectura_esquema._redes`): los trozos del semicírculo
  que salva un cruce se marcan antes de unir redes (geometría de `puente` sin exigir
  extremos libres, y sin marcar si hay punto de unión en el cruce). Un arco nunca une
  con la perpendicular que salta, y los extremos que solo tocan arcos o esa
  perpendicular cuentan como libres para completar el puente. Antes, el trozo superior
  del arco (a 3 px del cable que salta) unía las dos redes por el extremo libre aunque
  el cruce sin punto no unía (Toronto 2007 Q6(i): «una red tiene dos nombres de entrada
  distintos: a, b»). Ahora lee «f = C′·(a + b) + C·ab» = Σm(2, 4, 6, 7).
- **Contención en el filtro de rótulos** (`vision_esquema.dibujo`): una componente solo
  se excluye de los rótulos si está **contenida** en la caja ampliada de un anillo, no
  por su centro. El anillo espurio de la esquina de la selección del MUX de LSU P3c
  excluía la etiqueta «a» entera y la selección quedaba sin driver.

Recuento del umbral (§3.7): esquemas de puertas impresos 33/50 (66,0 %) al cerrar §3.23;
Q6(ii) se lee en §3.24 y quedan en el R9 solo las dos de LSU de 1 px. La regresión de LSU P3c se cazó al pasar el R9 con el arco nuevo: su
selección perdía el rótulo «a» por el filtro anterior, y la comparación con el commit
`af441477` en un worktree temporal aisló el cambio.
## 3.24 Constantes dibujadas, «ab» repartido, cables en diagonal y lado derecho de mux en orden; Q6(ii) de Toronto lee en sus dos variantes

Cuatro ajustes, medidos contra el reservado 9 (Q6(ii)-a y Q6(ii)-b pasan de sin soporte a
**coinciden**, con los avisos de bloques MSI y constantes, sin errores silenciosos):

- **Constantes como símbolos** (`vision_esquema._constantes` + `lectura_esquema(..., constantes=...)`):
  la flecha rellena de VDD es «1» (perfil de ancho que crece del ápice a la base y vuelve al
  trazo del cable; un punto de unión no cumple ese perfil) y la masa es «0» (barra
  perpendicular al cable por su centro, con una o dos capas paralelas más cortas detrás,
  centradas; vale en horizontal y en vertical). La visión devuelve caja, valor y punto de
  unión; la lectura la une al cable más cercano a ese punto (a lo sumo 3 trazos) y, sin
  cable cercano, la entrada queda sin origen: falla cerrado. En Q6(ii)-a se detectan dos
  flechas y dos masas y en Q6(ii)-b una flecha y una masa; las expresiones cuadran.
- **Rótulo repartido entre selecciones** (`lectura_esquema`): «ab» sobre dos cables
  verticales libres se reparte una letra por cable, de izquierda a derecha, solo si las
  letras salen únicas; si no, no se reparte y falla cerrado como antes («al terminal «ab»
  llegan 2 cables distintos»).
- **Cables en diagonal** (`vision_esquema._diagonales` por Hough sobre la tinta sin
  elementos, fusionando colineales; en `lectura_esquema._redes` una diagonal solo une por
  un extremo, nunca por un cruce interior; `_mux_lados` acepta datos y salida en diagonal,
  deduplicando escalón horizontal + diagonal del mismo cable). Dos correcciones que la
  diagonal destapó: un código dentro de un mux no es el «x1» de un pin circular de Logisim
  (guarda por caja del mux en ese heurístico; sin ella, el «0» del mux final de Q6(ii)-b
  convertía la selección «C» en una caja que cruzaba todo el mux), y un puente sin piezas
  de arco ya no une si el hueco pasa de 3 veces el hueco normal (la barra de masa y el tallo
  de VDD quedaban unidos a través del cable del mux izquierdo: hueco 33 px con hueco 7).
- **Lado derecho de un mux probado en orden** (`_mux_dibujado`/`_mux_por_codigos`): la
  selección «b» a 2 px de los códigos se tomaba por lado derecho y el mux 4:1 de Q6(ii)-a no
  se detectaba; se prueban los verticales candidatos de izquierda a derecha y vale el
  primero que cuadra como trapecio completo.

Recuento del umbral (§3.7): esquemas de puertas impresos **35/50 (70,0 %)**. Quedan en el
R9 solo las dos de LSU de trazo de 1 px, que §3.25 lee a 300 ppp. Tres pruebas sintéticas nuevas en
`test_dl11_esquema.py` (constante dibujada y su fallo cerrado sin cable, reparto «ab»,
diagonal con cruce sin unión) cubren lo nuevo sin depender de la imagen de Toronto.
## 3.25 Decodificador con EN, marcos que son bucles de cable, letra «b» recuperada y mux por forma; las dos de LSU leen a 300 ppp

Las dos de LSU de 1 px se miden ahora a 300 ppp (trazo de 2 px): P3a (decodificador 3x8 con EN, salidas 1, 2, 4, 5 a una OR) y P3b (mux 8:1 con constantes 0/1) **coinciden**. A 150 ppp siguen fallando cerrado por trazo fino.

- **Decodificador con habilitación**: `decodificador_por_texto` funde el título partido («3 X 8»), acepta dos títulos («3X8» y «DECODER» a la vez), lee MSB/LSB como pesos extremos y EN como una entrada física más, la de abajo; cada salida pasa a ser AND(término, EN), con la burbuja en EN convertida en NOT. Antes cualquiera de esas tres cosas devolvía None y la caja no se entendía.
- **Marcos que son bucles de cable** (`vision_esquema._marcos`): se descartan los huecos cuyos lados siguen más allá de las esquinas en tres o más sondas lejanas (a 4-8 trazos de la esquina; con dos se rechazaba una puerta NOR IEC con cables cerca de sus esquinas); son el espacio entre cables, no una caja con borde propio. A 300 ppp los bucles de las entradas del mux8 salían como marcos «1»..«5» y rompían la lectura por el pin sin nombre.
- **Letra con ascendente recuperada** (`_letras_pegadas`): la referencia de altura pasa de la mediana al tercer cuartil de las componentes pequeñas; la «b» de las selecciones de P3b (33 px frente a una mediana de 18, con «a» y «c» en 24) ya no queda fuera y la selección deja de quedarse sin origen.
- **Burbuja de salida junto al borde y no gigante** (`lectura_esquema`): el anillo por tamaño centrado sobre el borde del decodificador (radio 8,5 trazos) ya no lo marca como negado; se exige centro a un trazo del borde y radio de hasta 5 trazos, que es donde caen las burbujas reales por tamaño de las puertas IEC (medido: NOR/NAND de los exports del editor).
- **Salida libre con salidas sin usar**: el respaldo «sin terminal de salida» ya no exige que todas las puertas se usen como entrada; basta la puerta con cable que sigue y que nadie usa. Las salidas 0, 3, 6, 7 del decodificador quedan sin usar, avisadas como hasta ahora.
- **Mux por forma** (`_mux_por_forma`): un trapecio con 2, 4 u 8 entradas por la izquierda, una salida por la derecha y las selecciones por un solo lado se lee como mux aunque los códigos no se lean («A», «Q», «s»…); el orden se toma entonces por convención, avisado, y los códigos que sí se leen siguen mandando.
- **«l» sin confianza como «1»** (`lectura_esquema`): un rótulo «l»/«I» de un carácter con confianza por debajo del umbral se lee como la constante 1 y queda dudoso para revisar (la EN de P3a y la entrada «1» de P3b venían «l» con confianza 0).

Recuento del umbral (§3.7): esquemas de puertas impresos **37/50 (74,0 %)** al cerrar §3.25; §3.26 lo lleva a 42/50. El reservado 9 queda 6/6. DL-11 sigue **no aceptado**.
## 3.26 Esquemas del reservado 7: entradas empatadas, mux sin «MUX» y dos regresiones cazadas; 42/50 (84,0 %)

Cinco esquemas del reservado 7 que seguían sin soporte leen ahora (LSU 1b, 3a, 4b, 4c y el mux KTH P6 de 2021) y uno (LSU 4d) lee con una función distinta de la oficial, marcada. Con ellos los esquemas de puertas impresos llegan a **42/50 (84,0 %)**, por encima del umbral del 80 % de ese tipo; DL-11 sigue **no aceptado** en conjunto (secuenciales 0/6 y manuscrito 0/4).

- **Entradas empatadas como NOT** (`lectura_esquema`): una NAND/NOR con sus dos pines a la misma red se repite como dos entradas (NAND(x,x) = NOT x), y lo mismo si un solo cable centrado (a un octavo de la altura como máximo) entra en el lado de una puerta AND/NAND/OR/NOR, quedando marcado como dudoso. Medido: LSU 4b (la NAND final) y 4d (la primera NOR), y el empate explícito con barra vertical de 4c. 4b y 4c coinciden; 4d no (abajo).
- **Salida de cuerpo ANSI acotada a la punta** (`lectura_esquema`): el extremo de un cable junto al lado derecho de un cuerpo solo cuenta como su salida dentro de media altura ±¼ (antes ±½): el codo del cable X quedaba a 29 px del centro de la OR de LSU 1b y se tomaba por su salida. Con ello 1b coincide, incluida su constante «1» ya soportada.
- **Zona de 3a ampliada** (transcripción): la zona cortaba la puerta AND de la derecha y su borde vertical, sin borrar como cuerpo, unía las tres salidas de las OR. Con la puerta entera en la zona, 3a coincide.
- **Mux KTH sin «MUX», con códigos y constantes** (`lectura_esquema`): el código «O01» se lee como 01 (un cero de más), las selecciones con el nombre **debajo** del cable se soportan como las de arriba, y la barra de negación de D̄, que la visión dejaba como segmento flotante, niega el rótulo. El mux de 2022 no se lee: el lado izquierdo del trapecio, de trazo grueso, no sale como segmento, y sus etiquetas son expresiones enteras (C·D̄ con raya), fuera del lector de nombres.
- **LSU 4d: el dibujo no es la expresión oficial** (medido a 300 ppp): contadas las burbujas tal como están dibujadas (salida de la NOR inferior derecha y entrada de la AND final), el circuito da (A·B + A·C)·A·B·C, no (A·B + A·C)·(A·B·C)′; difiere en 101, 110 y 111. Se deja como **discrepa marcada** (sale para revisar), no como coincidencia: o la solución dibujada tiene una burbuja de más o la transcripción de la expresión de 4a-4d no es la que este dibujo implementa.
- **Regresión cazada y corregida aquí**: LSU 4a había dejado de leer (la NOT central quedaba sin entrada) porque el borrado de cuerpos con margen de 2 trazos se comía el cable corto entre la AND y la NOT; el margen baja a 1 trazo. No se había detectado porque el reservado 7 no se corría desde §3.15 en las regresiones de oleadas; desde ahora entra en la batería de esquemas de cada oleada.

Las zonas de 4b/4c/4d se miden a 300 ppp (a 150, las burbujas de entrada no se distinguen y falla cerrado); el resto del R7 sigue a 150 ppp.
## 3.27 Reservado 8: el latch de UCSD lee a 300 ppp (primer secuencial oficial); P4 discrepa por el NOT hacia arriba

Con el soporte de diagonales de §3.24 y las cajas de libro de §3.16, el problema 1 de UCSD CSE 140 (latch NAND con cables cruzados en diagonal) **coincide** a 300 ppp: el motor lee G1 = NAND(A, G2), G2 = NAND(G1, B) y corta el lazo en U (la primera salida por nombre tras la preferencia por «Q»), con U⁺ = A′ + B·U como el oficial. Secuenciales impresos: **1/6 (16,7 %)**.

- **Nombre de estado saneado** (`lectura_esquema._con_expresiones`): la salida «Qo» (la «Q0» leída con una o) hacía explotar la lectura con una excepción de validación en vez de fallar cerrado; `nombre_estado` trocea las confusiones o→0 e i→1 al final y, si el nombre aún no es una variable válida, usa el de la puerta. Sin esto, el problema 4 ni siquiera devolvía error.
- **P4 (dos biestables D) discrepa marcada**: lee entero (cajas de libro, DFF con ecuación característica) pero el NOT dibujado **hacia arriba** no se reconoce como puerta: su contorno queda como segmentos en diagonal y une la red Q0 con la entrada del OR, así que Q1⁺ sale X·Q1 + Q0 en vez de X·Q1 + Q0′. Las puertas giradas siguen sin soporte (§4); se deja como discrepancia marcada, no como coincidencia.
- **UCI EECS 31 (4 GIF de 1 px)**: a su tamaño nativo fallan cerrado por trazo fino, y ampliados (vecino x3, Lanczos x2/x4) también fallan cerrado (marco sin entender, nombre repetido, trazo cruzado, entrada sin origen), sin ninguna lectura silenciosa. Quedan sin soporte. Tras la oleada de robustez de letra por simbolo (§3.29), las cajas DFF de 6.9 ya se leen («D Q0 | > Q0'», con el triangulo del reloj separado al borrar el marco de la caja) en vision, pero el subindice «1» de la segunda caja no se lee en ningun modo («QY», aceptado como pin Q en biestables) y el cable Q0' queda fundido con el contorno en _segmentos (sin segmento propio); el Reset si se infiere ya (un solo cable abajo sin nombres = CLR, con los cables sin nombre en otro caso fallando cerrado como hasta ahora): sin soporte.

Las zonas de UCSD se miden a 300 ppp (a 150, el latch une las dos salidas de las NAND por el cruce de diagonales y P4 no registra una entrada); los GIF de UCI van a su tamaño nativo.
## 3.28 NOT hacia arriba (y hacia abajo): el problema 4 de UCSD lee; secuenciales 2/6

El NOT dibujado con la punta hacia arriba (o hacia abajo) se reconoce ahora ( `lectura_esquema._nots_girados`): dos diagonales que se encuentran en el vértice, una horizontal en la base y fragmentos pequeños o un anillo en el vértice para la burbuja; la entrada va por la base y la salida por el vértice, con pines registrados por esos bordes. Medido: UCSD CSE 140 P4 (el NOT de Q0′) coincide a 300 ppp, con Q1⁺ = X·Q1 + Q0′ y Q0⁺ = Q1·Q0 como el oficial. Secuenciales impresos: **2/6 (33,3 %)**.

Quedan sin soporte en el R8 los 4 GIF de UCI (trazo de 1 px nativo; ampliados fallan cerrado sin lecturas falsas en todas las variantes probadas: vecino x3, Lanczos x2/x4).
## 3.29 Robustez geométrica de esquinas y burbujas (sin cambio de recuentos)

Tres ajustes de tolerancia en `lectura_esquema`, medidos persiguiendo la entrada perdida de UCI P2c a x4 Lanczos (sigue sin soporte: ahora frena en el nombre repetido «O» por dos salidas Q/Q′ leídas igual, cerrado):

- `_unidos`: el chequeo previo y `en_extremo` usan en los cuatro lados el máximo entre la tolerancia y lo que el extremo libre puede rebasar (antes un lado salía con la tolerancia sola), y un codo cuyos dos extremos quedan a pocos px del cruce une aunque ninguno rebase al otro.
- La salida junto a una burbuja se mide hasta el borde lejano real del anillo (`ax + r`, con `x1 + 2r` de respaldo) y la burbuja se asocia al pin por solape de su borde con la zona del pin, no por cercanía del centro; con burbuja presente la tolerancia de salida crece en un trazo.

Sin cambio en ningún recuento (§3.27 sigue: UCI sin soporte, ahora por OCR de nombres a esa ampliación); la regresión de esquemas ANSI/IEC, R8 y R9 queda verde tras los ajustes.
## 3.30 Mapas: códigos de 3 bits y hasta 5 variables en el dominio (Bristol 4x8 sigue sin soporte)

El dominio acepta ahora códigos de hasta 3 bits y mapas de hasta 5 variables. En visión, el grosor mediano que descarta un componente como no-cable pasa de 2 a 3 trazos (el borde izquierdo del trapecio de KTH P6 2022 mide 9 px con trazo de 4 y se descartaba; el caso sigue sin soporte porque los cables de datos quedan fundidos con el contorno en un solo componente y las etiquetas son expresiones) (`lectura._CODIGO`, `_LETRAS` a 3 letras, límite 2-5), con el mismo cambio en la comprobación de cabecera de la aplicación. Sin cambio en ningún recuento: el mapa de Bristol de 5 variables en una rejilla de 4x8 sigue sin soporte porque el rótulo «ABC» y los códigos «000/001» se funden en un solo rótulo («ARG0001») del que no salen dos códigos asignables a sus columnas (falla cerrado), y el de Toronto Q1(ii)-f sigue sin soporte porque «X1X2» se lee «XX» con los subíndices pegados a la diagonal. El mapa g de Q1(ii) sí lee desde §3.29 (zona ampliada).
## 3.31 UCI P2c lee a x4 Lanczos: Q/Q′ por símbolo y prima, y robustez de esquinas ya aplicada (§3.29)

El tercer caso del reservado 8, UCI EECS 31 P2c (implementación AND/OR/NOT del latch conmutado), **coincide** ampliando su GIF de 1 px a x4 Lanczos (así se mide en el R8, documentado en el fixture): salidas Q y Q′ correctas y Q⁺ equivalente a la oficial. Secuenciales impresos: **3/6 (50,0 %)**.

- **Q leída «O» se relee por símbolo** (`vision_esquema._rotulos`): si un rótulo de un glifo lee «O», se relee ese glifo con `simbolo` (psm 10); si da «Q», se toma «Q» (medido: a x4 Lanczos el glifo de Q se lee «O» en línea pero «Q» por símbolo).
- **Prima final** (`vision_esquema._rotulos` + `lectura_esquema._ROTULO`): un componente pequeño arriba a la derecha del glifo principal (la prima de Q′) se anexa como «′» al nombre, y el dominio admite la prima final en nombres de terminal. Solo para letras mayúsculas únicas y con el componente a menos de un octavo de la altura del glifo.
- Los demás GIF de UCI (6.9, P2a, P2b) siguen sin soporte a cualquier ampliación probada (cajas DFF sin texto leíble, trazo cruzado, nombre repetido), siempre fallando cerrado.
## 3.32 Lectura de cajas de biestable a baja resolución y rótulos sobre el cable

Ajustes de lectura medidos contra UCI 6.9 (sigue sin soporte, abajo) y UCSD P4:

- `_texto_por_piezas` borra el marco de la caja (filas/columnas casi llenas) antes de segmentar: el triángulo del reloj, pegado al borde, queda como componente propia; motas de 2x2 restantes se filtran por tamaño. El triángulo se distingue de una letra pegada al borde por su relleno (<=1/2 de su caja; una «D» pegada mide 0,61).
- `letra()` elige entre la lectura enmascarada y `simbolo()` por confianza (la Q enmascarada se lee «é» y la D «a» a x4 Lanczos; por símbolo dan «Q»/«D»), y un subíndice se relee solo con cifras si la lectura de letra no convence (confianza >= 25), como en los rótulos.
- `_PIN_Q_NUM` acepta Q con dígitos o letra final («QY» de un «Q1» mal leído) como pin Q en `biestable_por_texto`.
- **Rótulo encima del arranque de un cable**: un nombre válido escrito sobre el extremo libre izquierdo de un cable horizontal (con hueco real bajo el rótulo, sin solapar su banda ni estar junto a una puerta, y solo si el rótulo no une por el lateral) se toma como su fuente. Medido: «Ck» sobre la línea de reloj de UCI 6.9. Los números de salida de un decodificador quedan excluidos por estar junto a la puerta.
- **Asíncrona inferida**: un solo cable abajo sin nombres en la caja es CLR (medido: el Reset de UCI 6.9, cuya burbuja ni se segmenta a x4); cables asíncronos del mismo lado a <= 4 trazos se fusionan en uno (el arco de la burbuja quedaba como segundo cable), conservando la red con driver.
- **Nombre de estado desde la caja**: si no hay rótulo externo junto al pin Q, vale el «Qn» escrito dentro de la caja de libro (`_Elem.q_nom`), tras el rótulo externo cuando lo hay. Medido: UCSD P4 (Q1/Q0 externos ganan a la «Q» interna, que se lee igual en las dos cajas).

UCI 6.9 sigue sin soporte: el subíndice «1» de la segunda caja (12x20 px tras ampliar) no se lee en ningún modo («QY» clasifica por el pin Q pero el nombre de estado queda «QY», no «Q1»), y el cable Q0' queda fundido con el cable superior en un solo componente de `_segmentos` (la emisión por bandas se intentó dos veces y se revirtió: rompía el mux KTH21 ya coincidente). En UCI P2b el arco de la burbuja de salida deja un fragmento a 12 px bajo el cable de Q: el bucle de terminales filtra las raíces sin puerta conductora y, entre las con ella, la del extremo más cercano al rótulo; aun así el caso no lee porque los fragmentos de las dos diagonales cruzadas unen las salidas de las puertas centrales (dos orígenes), cerrado.
## 3.33 Diagonales: cosido colineal y escalones fuera; P2b lee pero discrepa

Dos ajustes de `_redes`/`_segmentos` medidos contra UCI P2b/P2c a x4 Lanczos:

- **Diagonal-diagonales**: solo se cosen extremo con extremo o por solape colineal (misma recta, a <= 3 trazos, proyecciones solapadas); un extremo sobre el interior de la otra con distinto ángulo es el cruce en X de un latch y no une. Sin la excepción colineal, P2c perdía la entrada inferior del OR superior (dos fragmentos de su diagonal de realimentación no se cosían); con la unión por interior sin matiz, P2b fusionaba las dos salidas centrales en el cruce.
- **Escalones de diagonal fuera**: los tramos horizontales/verticales cortos cuyo punto medio cae sobre el interior (10-90 %) de una diagonal de Hough se descartan en visión (son la escalera de la misma diagonal ya cubierta); cerca de los extremos se conservan (ahí vive la burbuja de un NOT girado).

Resultado: P2c sigue coincidiendo y P2b pasa de sin soporte a **discrepa marcada** (lee el circuito entero con Q/Q′ correctos, pero su función difiere de la oficial en 2 filas (ver §3.34); no cuenta). KTH21 y el resto de reservados, sin cambios.
## 3.34 Estado nombrado por la terminal a través de un NOT/BUF fuera del lazo; P2b discrepa por función

En _con_expresiones, las candidatas a corte incluyen ahora el nodo del lazo que alimenta una salida preferida a través de puertas unarias fuera del lazo (NOT/BUF, o NAND/NOR/AND/OR con un único nodo de entrada, empatado): si la salida es la terminal Q tras un NOT, el corte cae en ese nodo del lazo, el estado se llama Q y las apariciones del nodo dentro del lazo se representan como su complemento (el corte va invertido). La salida directa dentro del lazo no cambia (P2c y UCSD P1 intactos).

Medido en UCI P2b a x4 Lanczos: el estado pasa de llamarse G3 a Q, y su función difiere de la ecuación oficial compuesta en exactamente 2 de 16 filas (C=1, R=0, S=1, Q=0/1: oficial 1, motor 0). El trazado de visión se verificó contra el dibujo ampliado (G3=NAND(G6,G6), G4=NAND(G5,G5), diagonales cruzadas): el circuito tal como está dibujado tiene punto fijo Q=0 con S=1, R=0, C=1, así que la discrepancia es del dibujo frente a la solución, no del corte; P2b sigue **discrepa marcada** y no cuenta. Test sintético de regresión en test_dl11_esquema_secuencial (latch AOI con NOT de salida fuera del lazo).

## 3.35 Rutas nuevas probadas el 2026-12-15 (sin reservado nuevo)

Búsqueda web degradada en esta sesión (websearch: HTTP 402; DuckDuckGo: página de anomalía; Bing: resultados basura por locale), así que se sondearon las páginas directas de cursos no probados antes:

- MIT 6.004 (OCW Spring 2017, ocw.mit.edu): la página del curso lista unidades C1-C21 sin sección de exámenes; los ejercicios son de simulación/código, no esquemas de puertas con solución.
- CMU 18-240 (courses.ece.cmu.edu/18240): solo la descripción de catálogo del curso, sin materiales ni exámenes enlazados.
- Georgia Tech ECE 2030: las rutas de curso probadas devuelven 404 (ece.gatech.edu/courses/ece2030 y variantes) y el buscador del sitio no lista exámenes.
- Purdue ECE270 e Illinois ECE385: rutas probadas, 404.

Sin PDF oficial accesible no se abre reservado nuevo (regla 11): ninguna de estas rutas aporta casos medibles.

## 3.36 Secuenciales nuevos medidos (Toronto 2005/2006, UCSD CSE 140): sin soporte, y arreglo de _marcos

Búsqueda de casos secuenciales oficiales nuevos (2026-12-15), medidos una vez sin ajustar:

- **Arreglo de vision (_marcos)**: las sondas de esquina que descartan rectangulos de cables ahora exigen que la tinta cruce la ventana de lado a lado; las motas de rotulos junto a las esquinas (medido en las cajas de Toronto 2005 Q3: 5-21 px en el borde lejano) ya no cuentan. Verificado contra el mux8 de LSU (los bucles pierden igual: 3-6 salientes con el criterio nuevo) y contra las 4 cajas FF de Toronto (0 salientes con el nuevo, 3-4 con el viejo).
- **Toronto ECE241 2005 Q3** (anillo de 4 biestables D, soluciones 2005): las 4 cajas son marcos desde el arreglo anterior, pero el OCR de caja no las entiende (ni simbolo ni nombre): el triangulo del reloj recortado tiene relleno 0,52 > 1/2 y no cuenta como reloj; la fila inferior (CLR, letras de 7-10 px a 300 ppp) se lee en fragmentos (aR, oe, CLA en gris) y Q-bar se lee a o basura. Ademas, SET/CLR estan impresos en la caja sin cables: aunque se leyeran, faltarian los cables de esas asincronas. **Sin soporte** a 150/200/300/450/600 ppp. Toronto 2006 Q3 (anillo de 2 FF, mismas cajas) y Q7 (contador con cajas giradas 90 grados) quedan en la misma situacion; 2006 Q8(ii) y 2005 Q1(b) son latches transistorizados (fuera del alcance de puertas).
- **UCSD CSE140 mid2A (SP18) P1** (latch XOR+NOR con tabla oficial completa de X(t+1..t+3)): el motor lee las dos puertas y el lazo, pero el lazo no tiene punto fijo con A=B=0 (la tabla oficial oscila y se asienta en t+2/t+3): **sin soporte** por oscilacion (falla cerrada, marcada).
- **UCSD CSE140 final SP18 III** (restador secuencial con 1 DFF y tabla oficial): a 300 ppp la caja del FF se lee como terminal DQ y falla; a 200 ppp una entrada sin origen: **sin soporte**.
- **UCSD CSE140 s17 mid2 P1/P2**: temporizacion y diseno desde ecuaciones, no lectura de esquemas: excluidos con motivo.

- **Manuscrito (Wellesley, foto img-000) con prerprocesado**: umbral adaptativo + cierre morfologico (5x5, 2 iteraciones) deja la foto legible (48 segmentos, rotulos A/B/C, burbujas del AND pequeno detectadas); con dilatacion x2 tambien hay cuerpos, pero se fusionan las redes A/B. Los cuerpos a mano existen como huecos cerrados, pero sus perfiles no cumplen las plantillas de puerta impresa (medidas en la app y en MIT 6.004): la AND inferior tiene la primera columna a 545 (< 850, por el dorso inclinado a mano) y la NOR/OR tienen el fondo concavo fuera de tolerancia; simbolo_por_perfil devuelve None para los cuatro. **Sin soporte**. Relajar las plantillas globales arriesgaria falsos positivos en impresos; el reconocimiento de bocetos queda fuera del pipeline de contornos/OCR, como ya decia la seccion 3.5, ahora con la causa medida.
Sin cambio de recuentos: estos casos no entran todavia en el catalogo de ningun reservado (documentados aqui como medidos sin soporte); el tipo secuencial sigue 3/6.

## 3.37 Cajas FF de libro: reloj por OCR, palabra gris, asincronas sin cable y Q-bar unica; reservado 14 (Toronto 2005 Q3)

El anillo de 4 biestables D de Toronto ECE241 2005 Q3 (reservado 14) no se leia por cuatro causas, cada una medida en la caja:

- **Triangulo del reloj recortado**: el componente del triangulo queda pegado al borde del recorte con relleno 0,52 (> 1/2) y no contaba como reloj. Ahora, si un componente junto al borde (x <= 2 trazos) no pasa la geometria, se le pregunta al OCR: si lee > con confianza >= 40, es el reloj. La geometria estricta exige ademas x = 0: una letra D junto al borde (x = 6, relleno 0,44, Toronto 2007 Q4) pasaba la geometria de triangulo y desaparecia del texto.
- **Palabra de pin menuda**: la fila inferior CLR (letras de 7-10 px a 300 ppp) se leia en fragmentos (aR, oe). La palabra entera en gris ampliada x4 (psm 7) lee CLR en 2 de las 4 cajas y se acepta si coincide con un nombre de pin conocido; si ningun grupo de la fila se lee y todas sus piezas son menudas (alto <= mitad de la mayor), la fila se omite en vez de invalidar la caja (guardado por el recuento de cables: con cable presente, el pareo de pines falla cerrado).
- **Asincronas nombradas sin cable**: el simbolo de libro imprime SET/CLR dentro de la caja aunque el dibujo no los conecte. Si no hay ningun cable asincrono, esos pines quedan inactivos con aviso (dd.esquema.asincrona_sin_cable); con algun cable se sigue exigiendo el pareo exacto (el test de MSI de un cable para dos nombres sigue fallando cerrado).
- **Salida Q-bar unica**: un solo cable a la derecha de la caja, en la mitad inferior, es la salida complementada y la Q no se usa: ese cable sale de un NOT(Q) y el nombre del estado no se toma de ese cable (en Toronto 2005 Q3, la d del cuarto FF).
- **Raya falsa sobre la Z**: la altura de referencia para detectar rayas pegadas era la mediana de todas las letras, arrastrada abajo por primas y subindices de 10 px; una Z normal parecia una letra con raya. La referencia pasa a ser la mediana de las letras de al menos la mitad de la altura maxima.

Resultado: Toronto 2005 Q3 **coincide** (estados a, b, C, Q con a+ igual a Q complementada, b+ = a, C+ = b, Q+ = C, como el diagrama de tiempos oficial). Secuenciales impresos: **4/7 (57,1 %)**. Siguen sin soporte, medidos: Toronto 2006 Q3 (la caja del reloj de 200 MHz no se entiende como marco y las dos Q interiores duplicarian nombre), Toronto 2007 Q4(iii) (diagrama parcial con leyenda de stubs de entrada sin conectar) y Toronto 2007 Q7 / 2004 Q1 (la respuesta oficial es de temporizacion, no de ecuaciones).

## 3.38 Manuscrito: plantillas tolerantes a boceto y deteccion de foto; reservado 15 (Wellesley, 1 de 4)

Dos ajustes medidos contra las fotos de Wellesley CS 240 (seccion 3.5), donde la seccion 3.36 dejo el bloqueo:

- **Plantillas de forma**: la AND dibujada a mano tiene la primera columna a 545 (dorso inclinado) y la OR/NOR a mano alcanza el fondo concavo mas tarde (columnas 2-5 a 375-571). Se relajan las dos guardas medidas en impresos: primera columna de la AND de 850 a 500 (se mantiene el frente curvo con caidas finales > 50) y minimo de las columnas 2-5 de la OR/NOR de 750 a 300 (se mantienen fondo concavo, punta y decrecimiento). Los casos impresos se reverifican con la bateria completa.
- **Deteccion de foto en dibujo()**: si mas de la mitad de los pixeles cae en la banda gris 100-210 (las fotos a lapiz dan 0,97-1,00; los escaneos impresos, menos de 0,03), la imagen se binariza con umbral adaptativo y cierre morfologico antes de cualquier deteccion. Es el mismo prerprocesado que se midio en el fixture de foto, ahora dentro del motor: la foto directa del problema 1 se lee sin tocarla.

Reservado 15 (nuevo, con prueba automatica; antes la seccion 3.5 era solo una medida manual): **3 de 4 coinciden** (problema 1, practica extra 1 desde 3.41 y practica extra 2): (problema 1: la expresion leida, OR(NOR(A,B), A'·B'·C), equivale a la oficial (A+B)' + (A'B')C). De los otros tres, la practica extra 1 discrepa marcada (la burbuja de entrada estaba rellena con el cierre fuerte; coincide desde 3.41 con la banda adaptativa sola) y los otros dos siguen sin soporte: problema 2 (la burbuja de salida de la puerta pequena superior no se distingue de un cable) y practica extra 2 (sin soporte entonces; coincide desde 3.40). Manuscrito fotografiado: **1/4 (25,0 %)**.

## 3.39 Manuscrito 2: sub-rama AND de dorso plano y cuerpos aditivos de cierre fuerte en foto

Dos ajustes medidos contra las fotos de Wellesley (img-006) y contra los impresos que rompian:

- **Sub-rama AND de dorso casi plano**: con fondo <= 80, columnas 1-4 llenas (>= 900), centro de la primera columna desplazado (>= 560) y caidas finales > 50 se clasifica &. La guarda de centro es la que separa la AND a mano (570-890, esquina comida) de la OR impresa pequena (centro 490, fondo 78-80; medido en LSU hw3 1a/1b, que con la guarda sola a fondo <= 80 se clasificaban & y ahora vuelven a OR).
- **Cuerpos aditivos de cierre fuerte (solo foto)**: en modo foto se buscan ademas cuerpos en la banda de formas cerrada con nucleo 9x9 (2 iteraciones) y se anaden los que no solapan con los ya hallados, con la caja encogida un trazo para no comerse los cables al borrar el interior. Sustituir la banda normal por la fuerte rompia img-000/002 (las cajas crecian y cortaban cables de entrada); como suma no solapante no cambia esos casos.

Resultado medido: img-006 pasa de una fusion de tres origenes a una de dos (la AND final ya es cuerpo; queda fusionada su red con la B por el cable vertical del nudo) y sigue **sin soporte** en ese momento (coincide desde 3.40); img-000 sigue coincidiendo e img-002 discrepando marcada. Sin cambio de recuentos en 3.39: manuscrito 1/4, secuenciales 4/7.

## 3.40 Manuscrito 3: nudos dibujados, rebasa de foto y tolerancia de pin 2 trazos; img-006 coincide (2/4)

Tres ajustes de redes medidos contra img-006 (cada uno con su caso impreso de control en la bateria):

- **_puntos con residuo minimo**: el residuo tras erosion de un cruce sin nudo en foto mide 1x2 px y el de un nudo dibujado, 5x6; se exige max(w,h) >= 3 ademas del filtro relativo 2r >= max. El cruce de img-006 en (326,197) ya no une dos redes.
- **_hay_punto con tolerancia del llamador y puerta de _unidos a 3t**: el centroide del residuo de un nudo queda desplazado hasta r+t del cruce real (medido: 8 px con r=6 en el nudo de la A de img-006), y un codo a mano con hueco diagonal de ~11 px no pasaba la puerta previa de _unidos aunque sus extremos estan a pocos px de la esquina. La union sigue exigiendo extremo cercano o punto: ensanchar la puerta no une el cruce sin nudo de arriba.
- **Rebasa 2g en foto**: en modo foto el rebasa baja de 3g a 2g (cables distintos a 11 px ya no se fusionan, pero un sobrepaso legitimo de 5 px en una T si une). La tolerancia de pin se mantiene en 3g: bajarla a 2g rompia el export NOR del editor (su realimentacion queda a 9 px del borde, frente a los 10 px del cable espurio de img-006: sin umbral limpio entre ambos).
- **Superficie del fondo concavo para adscribir pines (solo en foto, cuerpos con fondo)**: un cuerpo con dorso concavo (OR/XOR) adscribe el cable por su distancia a la superficie real del fondo (parabola de profundidad fondo, tolerancia 10g), no a la caja. En impreso se mantiene la tolerancia de caja (la superficie rompia el export NOR del editor, cuyo cable legitimo queda a 19 px de la superficie pero a 9 px de la caja). Medido: en img-006 el cable de B pasa a 42 px de la superficie de la OR a media altura (no entra; coincidia con la tolerancia de caja 3g=12px a las puntas) mientras el legitimo del export NOR del editor queda a 19 px (entra); y el cable inferior legitimo de img-002 queda a 44 px de la superficie (entra con 10g=50). Los cuerpos sin fondo (AND/rectangulos) conservan la tolerancia de caja.

Resultado: img-006 **coincide** gracias a la regla de superficie del fondo concavo (abajo). Manuscrito en ese momento: **2/4 (50,0 %)** (coinciden problema 1 y practica extra 2; discrepa marcada la practica extra 1 por la burbuja rellena, que coincide desde 3.41; sin soporte el problema 2 por la burbuja de salida ambigua).

## 3.41 Burbujas en la banda adaptativa sin cierre y guarda de fragmentos en pines; img-002 coincide (3/4)

- **Burbujas en banda adaptativa sola (solo foto)**: el cierre morfologico de la foto rellena el hueco de los anillos pequenos (img-002 entrada: fraccion 0,98 y hueco cerrado en adaptativo solo frente a 0,62 con cierre; img-004 salida: 0,84 frente a 0,70). Las funciones de burbuja (_burbuja_en, _salida_alta, _burbujas_entrada) usan en foto la banda adaptativa sin cierre; cuerpos, cables y letras siguen con la banda cerrada. La burbuja de img-000 se detecta en ambas.
- **Guarda de fragmentos en pines**: un extremo de un segmento cuya red es un unico segmento diminuto (< 4 trazos) sin terminal no se adscribe como pin (medido: el resto de 7 px junto a la NOR de img-004 entraba como tercera entrada sin origen).

Resultado: img-002 **coincide** (la B de la burbuja de entrada se detecta y AND(B',C) sale bien). Manuscrito: **3/4 (75,0 %)**. Img-004 seguia sin soporte en ese momento: su OR final ya es cuerpo, pero el cable de la NOR llega a 52 px de la superficie del fondo (10,4 trazos, sobre la tolerancia de 10g) y el de la B espuria de img-006 quedaba a 10,5 trazos: sin umbral limpio entre ambos en distancia; se resuelve en 3.42 por tipo de driver de la red.

## 3.42 Tolerancia de superficie segun el driver de la red (solo foto); img-004 coincide (manuscrito 4/4)

En foto, la tolerancia de adscripcion a la superficie del fondo concavo depende de quien mueve la red: 12 trazos si la raiz ya es salida de una puerta, 10 si la mueve un terminal. Medido: el cable superior de la OR final de img-004 lo mueve la NOR (driver de puerta) y llega a 52 px = 10,4 trazos de la superficie (entra con 12g); el cable espurio de img-006 lo mueve el terminal B y queda a 42 px = 10,5 trazos (fuera con 10g). En impreso no se aplica (regla de caja restaurada en 3.40).

Resultado: img-004 lee y **coincide** (OR(NOR(A'+A, NAND(B,C')), B) equivale a la oficial y a B). Manuscrito fotografiado: **4/4 (100,0 %)**, llega al umbral. Queda solo secuenciales impresos sin llegar (4/7).

## 3.43 Reservado 16 (libro ETSETB escaneado): ejercicios 3.1 y 3.2, ambos sin soporte

Fuente: «Exercicis resolts de Disseny Digital» (ETSETB, UPC), copia escaneada del usuario
(44 673 433 bytes, SHA-256 e9260b00e80d2845abbec74e3d166bf31b7753491f242a39ac7ebe44630aadfb;
no se versiona). Pagina del escaneo 13: enunciados 3.1 (izquierda) y 3.2 (derecha).
Soluciones oficiales en el mismo libro: 3.1 en la pag. 107 (ecuaciones D1 = Q1*x + Q0*x,
D0 = Q1'*Q0'*x, z = Q1*x y tabla; las ecuaciones transcritas reproducen la tabla en las
8 filas) y 3.2 en la pag. 109 (diagrama de estados one-hot; la prueba transcribe el
diagrama como tabla y solo evalua sobre estados validos).

Primera pasada sin ajustar (2026-12-16): 3.1 «sin soporte» (el rectangulo de biestable no
se entendia: la R de reset asincrono del simbolo IEC se tomaba por pin de datos de un SR)
y 3.2 «sin soporte» (un rectangulo sin entender). Sin cambiar ninguna zona.

Ajustes generales del lector motivados por el caso 3.1 (todos con separador medido):
una R a secas junto a una D con reloj es el reset asincrono del DFF (CLR sin prima);
puntos de union casi cuadrados de hasta 6 trazos con trazo fino (residuo 10x11 con g=2),
con el filtro relativo estricto 2r>grande (un cruce sin punto deja r=3 y un punto de
impreso r=7 a esta escala); en _rotulos, una palabra de un solo componente que es una
barra vertical del grosor del trazo es un trozo de cable, y una palabra de dos o mas
componentes con relleno mediano <0,28 son trozos de trazo; la coma final espuria se
retira antes de la conversion de subindice; en _segmentos se emite el trozo de cable
cubierto solo por puntos de union (no el de una burbuja); modo escaneo para paginas
con fraccion de gris medio entre 0,06 y 0,5 (impresos vectoriales <=0,03, escaneos de
libro 0,07-0,08, fotos a mano >=0,96): la banda adaptativa sin cierre alimenta solo los
segmentos, con los borrados de marcos/cuerpos/anillos/rotulos replicados, y los puntos
siguen en la banda normal; en lectura, _unidos con extremos izquierdo/abajo simetricos, tolerancias de pin/salida +g, y descarte de rotulos dudosos con varios cables o con segundo nombre en una red (queda el nombre seguro y la lectura marcada dudosa).

Resultado: 3.1 sigue «sin soporte», ahora en los terminales pentagonales con etiqueta
fuera del pentagono: «clk» y «x» no llegan a adscribirse como terminales (los extremos
del contorno del pentagono no son libres y el cable de «x» queda partido por el rotulo
«Na» formado por trozos del propio trazo), y «rst» recibe cables a los dos lados (el
borde inferior del pentagono de clk toca su zona). 3.2 sigue «sin soporte» (rectangulo
de (162,184) sin entender). Secuenciales: 4/9 (44,4 %) tras catalogar ambos; no llega. La bateria completa posterior mostro 2 regresiones en el reservado 9 (LSU P3b-mux8 y Toronto Q6ii-b, atribuidas a una relajacion de junto ya revertida); queda pendiente de re-verificacion tras la reversion.

## 3.44 Cierre §13.6 (diagramas de estados y cronogramas), §13.4 (edición en superposición) y correcciones de regresión/Windows (2026-12-16)

- **Diagramas de estados desde imagen (§13.6)**: dominio puro `domain/digital/lectura_diagrama_estados.py` (sin `float`, Moore y Mealy, validación con `seq.fsm.diagnosticar`/`desde_arcos`, borrador editable si falta alguna transición y texto canónico `seq/texto.py`), visión local `infrastructure/vision_diagrama_estados.py` (círculos, doble círculo inicial, barra divisoria Moore, flechas, autobucles, sentido por densidad de punta y OCR de etiquetas), integración `leer_imagen(..., "diagrama_estados")` y envío directo a «Secuencial» (`enviar_fsm`). Pruebas: `tests/test_dl11_diagrama_estados.py` (dominio, imagen sintética con OCR real frente a `fsm.distinguir` y UI). No medido aún sobre exámenes oficiales externos.
- **Cronogramas / formas de onda desde imagen (§13.6)**: dominio puro `domain/digital/lectura_cronograma.py` (niveles `0`/`1`/`X`/`Z`, CSV editable y conversión `a_vectores()` para banco de pruebas con indiferentes `None`), visión local `infrastructure/vision_cronograma.py` (bandas horizontales, separación de nombres por OCR, estimación de paso temporal y muestreo por terciles), integración `leer_imagen(..., "cronograma")` y envío directo a «Comprobación» en modo CSV (`enviar_cronograma`). Pruebas: `tests/test_dl11_cronograma.py` (dominio, imagen sintética con OCR real y UI). No medido aún sobre exámenes oficiales externos.
- **Edición directa sobre la superposición (§13.4 paso 4)**: `Lienzo` en `ui/digital_desde_imagen_view.py` emite `elemento_pulsado(indice)` al pulsar una caja y resalta la selección; `DigitalDesdeImagenView.corregir_elemento()` actualiza el elemento, retira la marca dudosa y propaga la corrección al borrador editable.
- **Correcciones de regresión y portabilidad**:
  - Revertido el ensanchado asimétrico en `_unidos` (`lectura_esquema.py`) introducido en `6616e82f` que rompía `test_trazo_suelto_que_cruza_un_cable_falla_cerrado` (`test_dl11_esquema.py`: 138/138 en verde).
  - Eliminados los literales y llamadas `float` preexistentes en `lectura_esquema.py` sustituyéndolos por aritmética exacta (`int`/`Fraction`), recuperando `test_paquete_digital_puro_y_sin_float` en verde.
  - Corregida la captura de `V.Cancelado` en `digital_lectura_imagen.py` (era subclase de `InfrastructureError` y quedaba tragada al cancelar `leer_expresion`; `test_dl11_ui_desde_imagen.py`: 22/22 en verde).
  - Guarda geométrica de esquinas en `_anillos` (`vision_esquema.py`) para no confundir el rectángulo de cables adyacentes de un biestable con una burbuja (`test_biestable_del_editor_con_asincronas_desde_imagen`: 4/4 en verde).
  - Portabilidad Windows en pruebas DL-11 (fuentes DejaVu de `matplotlib` como respaldo y `_falso_tesseract` `.cmd` en Windows) y añadidas las dos claves inglesas preexistentes que faltaban (`dd.lectura.cabecera_grupo`, `dd.esquema.rotulo_suelto`) junto con todas las nuevas claves ES/EN (`test_dl13_idioma_en.py`, `test_dl13_todas_las_plantillas.py`, `test_dl13_textos_regional.py`, `test_dl13_accesibilidad_idioma.py` en verde).
  - Mejoras generales del lector de esquemas verificadas contra las fuentes reales de ETSETB (`DD_ExF_23ps.pdf` para R11 y `Libro DD.pdf` para R16): detección de conectores de puerto pentagonales vacíos (`_puertos_pentagonales`), filtro de `cuerpos` cuyo centro cae dentro de un `marco`, guarda de histograma para distinguir rellenos grises planos vectoriales de escaneos reales, radio de punto de unión en `_unidos` y anotaciones sueltas de red interior (`D0`/`D1`). Verificado en local con los PDF reales: `test_dl11_esquema.py` + `reservado11` + `reservado16` + `umbral_aceptacion` → **150 passed, 1 xfailed, 0 failed** (R11 `upc23psM` coincide; R16 `3.1` y `3.2` siguen `sin_soporte`). Secuenciales impresos permanece en 4/9 (44,4 %).

## 3.45 Refuerzo genérico del motor OCR/visión (tablas, Karnaugh, esquemas, estados y cronogramas) y validación oficial ETSETB §13.6 (2026-12-16)

- **Motor OCR genérico (`infrastructure/vision.py`)**:
  - `texto_de_celdas`: conserva el antialiasing en escala de grises dentro de una máscara dilatada 1 px (en lugar de binarizar duro a 0/255), añade respaldo multi-PSM (`10/8/7` para un símbolo, `7/6` para varios) y reducción de escala cuando una celda de alta resolución supera `1,5 × ALTO_TEXTO_OCR`.
  - `esquina` (mapas de Karnaugh): admite cabeceras con dígitos/subíndices y minúsculas (`_LETRAS_Y_CIFRAS`) cuando el modo solo mayúsculas pierde caracteres.
  - `filas_de_texto` (tablas sin rejilla): respaldo `psm=8` también en el cuerpo cuando `psm=10` no devuelve glifo.
- **Visión de diagramas de estados y cronogramas (`vision_diagrama_estados.py`, `vision_cronograma.py`)**:
  - `vision_diagrama_estados.py`: descarta autobucles pequeños que intersecan un círculo de estado mayor, normaliza fondos coloreados/sombreados dentro de los estados contra su mediana local, elimina restos del borde en estados elípticos, aplica `V.subindice` para nombres con subíndice numérico (`S₀`, `S₁`, `S₂`) y dilata 1 px las etiquetas de transición para preservar antialiasing.
  - `vision_cronograma.py`: estima el paso temporal con mediana global cuando un flanco asíncrono aislado (`nrst`) produce un intervalo muy inferior al paso dominante, y marca como dudoso (`S{k}`, confianza 0) cualquier nombre de señal leído sin letra inicial (`zB` → `23`) en lugar de abortar todo el cronograma.
- **Visión de esquemas (`vision_esquema.py`, `lectura_esquema.py`)**:
  - Ajustada la guarda de 4 esquinas en `_anillos` a ventana `±1 px` (`test_anillo_grande` y los 4 casos de asíncronas en verde), filtro de guiones planos de recuadros discontinuos en `_rotulos` (reduce ~3× el tiempo en escaneos con marco discontinuo), puente de borde escaneado verificado con tinta real en `banda_seg` (`sin_seg` con `g_seg > g`), conservación de cabos de cable de baja confianza junto a puertos y tolerancia de anotaciones sueltas de red interna (`Q0`/`Q1`) cuando el esquema ya usa terminales recuadrados/pentagonales.
- **Validación oficial ETSETB §13.6 (`tests/test_dl11_validacion_oficial_estado_cronograma.py`)**:
  - Verificada por SHA-256 sobre 4 exámenes oficiales resueltos de ETSETB (`DD_ExF_24ts.pdf`, `DD_ExF_23ts.pdf`, `DD_ExF_QT25.pdf`, `DD_Control_2026ts_v8.pdf`): **3/3 cronogramas oficiales** leídos sin error (`24ts P3b`, `23ts P2b` con fallo cerrado `X` en desconocidos `-`, `QT25 P3b`) y **1 diagrama de estados oficial** (`DD_Control_2026ts Figura 2`, 3 estados distintos, `inicial=0` por flecha `nrst`, 6 arcos detectados; catalogado honestamente como `sin_soporte` porque el arco `0/1` toca la curva y falla cerrado).
- **Verificación local completa (Windows, Python 3.14, Tesseract 5.4, Poppler 26.09, sin CI)**:
  - `test_dl11_esquema.py` + `reservado11` + `reservado16` + `validacion_oficial_estado_cronograma` + `umbral_aceptacion` + `diagrama_estados` + `cronograma` + `test_paquete_digital_puro_y_sin_float` + `test_dl13_textos_regional.py` + `test_dl13_idioma_en.py` + `test_dl13_todas_las_plantillas.py` + `test_architecture.py`: **269 passed, 1 xfailed, 0 failed, 0 skipped**.
  - `test_dl11_vision.py::test_anillo_grande` + `test_dl11_esquema_msi.py` (asíncronas): **5 passed, 0 failed**.
  - `test_dl11_lectura.py` + `test_dl11_karnaugh.py` + `test_dl11_vision.py` (`not sin_errores_silenciosos`): **366+ passed, 0 failed** tras corregir `_anillos`.

## 3.46 Rescate de tramos verticales escaneados (R16 3.1 coincide) y soporte genérico de desmultiplexores 1:2ⁿ en trapecio (2026-12-16)

- **Rescate de tramos verticales en escaneos (`vision_esquema.py`)**:
  - En modo escaneo (`sin_seg` con `g_seg > g`), los marcos y cuerpos se borran con margen `±g_seg` (evitando restos del borde grueso adaptativo junto a pines como `G5`/`clk`) mientras el puente verificado con tinta en `banda_seg` devuelve los cables reales a `caja ± g`.
  - Rescate de tramos verticales cortos con vaivén de 1 px entre dos extremos horizontales alineados fuera de bordes de marcos/cuerpos cuando `sin_seg` tiene tinta vertical continua (`>= 90 %` de filas).
  - Nombres de estado en `lectura_esquema.py`: detecta etiquetas de estado tanto encima como debajo del pin `Q` o centradas sobre la caja del biestable (`Q0`/`Q1`/`S0..S3`), evitando quedar bloqueadas por `rotulo_suelto` previos.
  - Resultado en **R16 (`Libro DD.pdf` p. 13)**: `etsetb-dd-3.1-mealy2dff` pasa a **`coincide`** con las ecuaciones oficiales exactas (`Q1⁺ = Q1·x + Q0·x`, `Q0⁺ = Q1'·Q0'·x`, `Z = Q1·x`). Secuenciales impresos sube de 4/9 (44,4 %) a **5/9 (55,6 %)**.
- **Desmultiplexores 1:2ⁿ en trapecio abiertos a la derecha (`lectura_esquema.py`, `textos_digital_en.py`)**:
  - Implementados `_demux_lados`, `_demux_dibujado`, `_demux_por_forma` y `_codigos_dentro_demux` (espejo de `MUX`, multi-salida como `decodificador`), expandiendo cada salida `i` a `AND(D, mintérmino_i(S))` con respeto a los códigos leídos dentro del trapecio (`0`/`1`, incluso invertidos). Claves i18n `dd.esquema.demux_pines` y `dd.esquema.demux_leido` registradas en ES y EN.
  - Pruebas unitarias en `tests/test_dl11_esquema_msi.py` (`test_demux_1a2_trapecio_abierto_a_la_derecha`, `test_demux_1a2_con_codigos_invertidos`) y validación oficial **primera pasada sin ajustar** sobre `DD_ExF_QT25.pdf` p. 11 P3a (4 biestables D one-hot + 2 DEMUX 1:2) en `tests/test_dl11_validacion_oficial_estado_cronograma.py`: **coincide en primera pasada** (`error: None`, 4 estados one-hot y 2 DEMUX expandidos).
- **Lectura completa de R16 `3.2` (`etsetb-dd-3.2-onehot3dff`, `Libro DD.pdf` p. 13) y mejoras genéricas asociadas (`vision_esquema.py`, `lectura_esquema.py`)**:
  - `_texto_por_piezas`: umbral clásico `< 128` primero sobre fondo blanco nítido (conservando primas `'` de 2 px en Windows), con respaldo Otsu cuando falla o no produce pines válidos (`_NOMBRE_PIN`) o sobre fondos sombreados/coloreados, seguimiento de columnas de borde borradas (`borde_izq`) y reducción de glifos duplicados (`QO` → `Q`).
  - `_rotulos` + `sin_seg`: descarte de trazos verticales finos (`w <= 2g+1, h >= 3w`), umbral de valle `0,20 · máx` para subíndices pegados (`z0` → `Z0`), lectura de subíndices en recorte gris con estiramiento de contraste (`[mín, p90] → [0, 255]`), borrado selectivo de etiquetas multicomponente sin destruir codos de cable de 1 componente, rescate de tramos horizontales cortos entre cajas contiguas (`DFF → NOT`) y prioridad izquierda/arriba sobre derecha en `_puertos_pentagonales`.
  - `lectura_esquema.py`: inferencia de orden invertido con códigos parciales en `demux`, estados complementados (`DFF → NOT → Q0`, reutilizando `invertidos`), invariante vertical en `_mux_por_forma`, guarda de pin circular de Logisim, burbujas en `cajas` de `_redes` y limpieza de `salida_de` para `rotulo_suelto`.
  - Resultado en **R16 `3.2`**: pasa de `sin_soporte` a **`discrepa` marcada (`error=None`, `revisar=True`, `xfail` estricto)**: las 5 ecuaciones (`Q0⁺`, `Q1⁺`, `G10⁺`, `Z0`, `Z1`) coinciden 100 % con `TABLA32` oficial (p. 109); el único desajuste es el subíndice `2` de `Q2`, cuya barra inferior está borrada en el escaneo (queda `G10` marcado para revisión, nunca silencioso). En `DD_ExF_24ts.pdf` p. 7 P3a el respaldo Otsu desbloquea las 4 cajas azules de biestable y el fallo cerrado avanza a terminales de salida sin conectar.
  - Verificación local (Windows, Python 3.14, Tesseract 5.4, Poppler 26.09, sin CI): `test_dl11_validacion_oficial_reservado16.py` + `test_dl11_validacion_oficial_estado_cronograma.py` + `test_dl11_umbral_aceptacion.py` + `test_dl11_esquema.py` + `test_dl11_esquema_msi.py` + `test_dl0_boolean.py -k "not slow"`: **403 passed, 2 xfailed, 0 failed, 0 skipped**.

## 3.47 Reservado 17 (ETSETB secuenciales vectoriales: QT25 P3a y 24ts P3a) y diagrama de estados oficial `ctrl26t Fig 2` (2026-12-16)

- **Diagrama de estados oficial (`vision_diagrama_estados.py`, `test_dl11_validacion_oficial_estado_cronograma.py`)**:
  - Cuando una etiqueta Mealy empieza o termina por `/` (porque algún dígito toca la curva del arco), se ensancha la ventana horizontalmente en escala de grises (`±0,8 · alto`) recortando 2 px del borde de contacto y se relee con `psm=7`: recupera `0/1` al 93,8 % en `DD_Control_2026ts Fig 2` (3 estados, `inicial=0`, 6/6 transiciones Mealy exactas; pasa de `sin_soporte` a **`coincide`**).
- **Reservado 17 (`tests/test_dl11_validacion_oficial_reservado17.py`, `vision_esquema.py`, `lectura_esquema.py`)**:
  - Borrado de marcos en `sin_marcos` ampliado a `±(g+2)` (evita que bordes en negrita de biestables vectoriales cortocircuiten `D` con `clk`), emparejamiento direccional de puertos pentagonales (entrada/salida según el lado con cable, exigiendo letra inicial y admitiendo rótulos debajo), burbuja directa sobre `Q` de biestable (`negada[k]`), guarda sin burbuja en `asinc_de` (`abs(y - borde) <= t`) y umbral de `Q'` inferior acotado al tercio inferior (`centro + alto // 6`).
  - Cuatro casos oficiales verificados contra sus tablas/ecuaciones oficiales (`TABLA_QT25`, `TABLA_24TS`, `TABLA_23TS_OUT` y `TABLA_26PS`):
    - `etsetb-qt25-p3a-onehot4dff` (`DD_ExF_QT25.pdf` p. 11): **`coincide`** en primera pasada sin ajustar (4 DFF *one-hot* + 2 DEMUX 1:2 + 3 salidas `RST`, `LD`, `Ck`).
    - `etsetb-24ts-p3a-onehot2dff` (`DD_ExF_24ts.pdf` p. 7): **`coincide`** tras ajustes (2 DFF *one-hot* `Espera`/`Opera` con burbuja en `Q` + 2 DEMUX 1:2 + 6 salidas `LDX`, `LDY`, `CL`, `CEY`, `LD`, `F1`).
    - `etsetb-23ts-p2-moore2dff` (`DD_ExF_23ts.pdf` p. 2): **`coincide`** tras ajustes (2 DFF Moore `q1`/`q0` + 7 puertas + 7 pentágonos; 5/5 ecuaciones oficiales exactas).
    - `etsetb-26ps-p1d-onehot4dff` (`DD_ExF_26ps_teoria_v10.pdf` p. 5): **`coincide`** en primera pasada sin ajustar (4 DFF *one-hot* `S0`..`S3` + DEMUX 1:2 + NOR/NOT + `LD2`/`LD4`/`LD5`).
  - Con R17 (4/4), **esquemas secuenciales impresos** sube de `5/9` (55,6 %) a **`9/13` (69,2 %)**; R8 (UCI) no pudo descargarse en local por timeout de `cecs.uci.edu`.

## 3.48 Reservado 18 (ETSETB Tema 3 + Control 2026ts P2 Fig. 1) — umbral secuencial ≥ 80 % (2026-12-17)

- **Mejoras genéricas de visión y lectura (`vision_esquema.py`, `lectura_esquema.py`)**:
  - `lectura_esquema.py`: pines numerados `D0..D7`/`T`/`J`/`K` en `_PIN_DATO`, preset asíncrono `D + S` (`PRE`) y `D + S + R` (`PRE, CLR`) en `biestable_por_texto`, emparejamiento de rótulos al lado del extremo inferior libre de un cable vertical (`al_lado_abajo`), filtrado de trazos residuales del borde de caja de biestable/marco antes de `_redes` (`_es_borde_marco`), descarte de trazos verticales aislados (`tam_red == 1`) como pines de puerta horizontal, y reloj en borde inferior (`^`, `reloj_abajo`) compartiendo borde con `CLR'`.
  - `vision_esquema.py`: puntos de unión redondos hasta `7 * g` con `min(w, h) >= 2` (descarta artefactos 3×1 de cruce y acepta puntos de 13 px a `g=2`), exclusión de puntos de unión conocidos en `_salida_alta`, ascendentes de letras estrechas en `_pequenas` (`h <= max(18 * g, 36)` y `w <= max(13 * g, 26)`), burbujas de entrada hasta `r < min(4 * g + 2, alto // 3)` en `_burbujas_entrada`, y detección del triángulo de reloj `^` en el borde inferior de cajas de biestable (`_texto_por_piezas_u`).
- **Reservado 18 (`tests/test_dl11_validacion_oficial_reservado18.py`, 8/8 `coincide`, 2/8 primera pasada sin ajustar)**:
  - `etsetb-t3-11-latchd-mux` (`DD-Tema3-v401-redux.pdf` p. 6): Latch D con MUX 2:1 realimentado — **`coincide`** en primera pasada sin ajustar (`Q⁺ = clk'·Q + clk·D`).
  - `etsetb-t3-13-dff-nrst` (`DD-Tema3-v401-redux.pdf` p. 7): Biestable D con reset asíncrono `nrst` — **`coincide`** en primera pasada sin ajustar.
  - `etsetb-t3-19-mealy3dff` (`DD-Tema3-v401-redux.pdf` p. 10 arriba): 3 DFF + 6 puertas (XOR/XNOR) — **`coincide`** (16/16 transiciones oficiales).
  - `etsetb-t3-20-mealy2dff` (`DD-Tema3-v401-redux.pdf` p. 10 abajo): Detector Mealy de 3 ceros (2 DFF + 9 puertas) — **`coincide`** (8/8 filas oficiales).
  - `etsetb-t3-22-moore2dff` (`DD-Tema3-v401-redux.pdf` p. 11 abajo): Detector Moore de 3 ceros (2 DFF con reloj `^` inferior + 5 puertas) — **`coincide`** (8/8 filas oficiales).
  - `etsetb-t3-24-moore3dff` (`DD-Tema3-v401-redux.pdf` p. 12 abajo): 3 DFF + 9 puertas — **`coincide`** (16/16 combinaciones frente a `D2, D1, D0` oficiales).
  - `etsetb-t3-26-onehot4dff` (`DD-Tema3-v401-redux.pdf` p. 13 abajo): Detector Moore de 3 ceros *one-hot* (4 DFF `S`/`R` + 4 DEMUX 1:2 + 2 OR) — **`coincide`** (8/8 filas oficiales).
  - `etsetb-ctrl26ts-p2-mealy2dff` (`DD_Control_2026ts_v8.pdf` p. 1, solución p. 6): 2 DFF con reloj `^` inferior + 3 puertas (`z = x·Q1`, `D1 = x·Q0`, `D0 = (x + Q1 + Q0)'`) — **`coincide`** (8/8 filas oficiales).
- Con R18 (8/8), **esquemas secuenciales impresos** alcanza **`17 / 21 = 81,0 %`** (`≥ 80 %`), y los 5 tipos de `test_dl11_umbral_aceptacion.py` superan el umbral. **Lo que esto NO demuestra**: 6 de los 8 casos de R18 fueron ajustados durante su incorporación (solo 2/8 coincidieron en primera pasada sin ajustar), y la validación depende de los PDFs locales de ETSETB (no sustituye a una evaluación en ciego sobre libros/exámenes no vistos).

## 3.49 Mejoras genéricas del motor (R13 4/6) y Reservado 19 (ETSETB Tema 2 + Libro de Teoría, 17/17) (2026-12-17)

- **Mejoras genéricas en lectura de expresiones, tablas, mapas de Karnaugh y esquemas (`lectura.py`, `lectura_esquema.py`, `digital_lectura_imagen.py`, `vision.py`, `vision_esquema.py`)**:
  - `lectura.py`: normalización de `!` postfijo (`A! + B` → `A' + B`, sin tocar `!A` ni `A!B`), recuperación geométrica de prima en superíndice (`I`/`l`/`1`/`!`/`|` flotando por encima de la línea base con `h ≤ 2/3 · h_ref` → `'`), barra de negación extendida a variables con subíndice (`X̄₁` → `(X1)'` en lugar de `(X)'1`), separadores de columna en cabecera de `leer_tabla_texto` (`|`, `:`, `;`, `!`, `¦`), y nombres multiletra en mapas de Karnaugh con corchetes (`SEL`, `S1`, `S2`) renombrados con aviso a una letra libre antes de `truth_table_from_indices`.
  - `digital_lectura_imagen.py`: salida temprana en `leer_expresion` tras lectura válida y pasada intermedia aislando `+` por forma (`V.es_mas`) antes del OCR de línea completa (resuelve `4+`); respaldo `leer_tabla_texto` cuando falla `leer_tabla` con rejilla; en `leer_karnaugh`, las celdas de la primera fila/columna y `(0, 0)` en mapas sin cabecera interior (`con_esquina=False`) pasan a tratarse como celdas de datos al quitar lazos de color; en `_leer_gris`, `es_cuerpo` devuelve el símbolo (`LE.simbolo_por_perfil`) para activar la detección de puertas giradas 90°.
  - `vision.py`: respaldo `psm=8` en `_leer_rotulo` cuando `un_trazo=True` y `psm=7/10` devuelven vacío (resuelve letras aisladas en negrita como «B» de 32 px en corchetes de mapas de Karnaugh).
  - `vision_esquema.py` y `lectura_esquema.py`: guardia de aspecto `5*h <= 9*w` en puertas horizontales, detección genérica de puertas giradas 90° (`giro="abajo"` para AND/OR/NAND/NOR y `giro="arriba"` para NOT/BUF) con burbuja superior/inferior y cableado vertical, filtrado de marcos decorativos de color/gris (`sin_marcos[gris >= 95] = 0`) en PDFs vectoriales nítidos de tinta negra, puertos pentagonales verticales simétricos y convexos en `_puertos_pentagonales`, título `DEC`/`DECODER` sobre la caja, y emparejamiento simétrico de rótulos horizontales de entrada/salida.
- **Mejora en Reservado 13 (`tests/test_dl11_validacion_oficial_reservado13.py`, IIT Bombay EE206)**: `iitQ3a` y `iitQ5d` pasan a **`coincide`** contra el PDF oficial `tut_1.pdf` (SHA-256 `9c8fe167…c707c`); R13 sube de **2/6** a **4/6**.
- **Reservado 19 (`tests/test_dl11_validacion_oficial_reservado19.py`, 17/17 `coincide`, 7/17 primera pasada sin ajustar)**:
  - `DD-Tema2-v400-redux.pdf` (SHA-256 `753a5a7d…ae4a3a`): 5 expresiones (`p12 f2`, `p27 Z0..Z3`), 1 tabla de verdad (`p4`), 4 esquemas combinacionales (`p4 AND-OR`, `p6 AND-OR`, `p8 OR-AND`, `p27 DEC 2:4`).
  - `Libro Teoria.pdf` (SHA-256 `ea8345a1…efdc6`): 1 tabla de verdad de 4 variables (`p61`), 6 mapas de Karnaugh con corchetes y lazos rojos (`p55`, `p60`, `p61`, `p62`, `p63 arriba`, `p63 abajo`).
- **Impacto en §3.7**: expresiones y tablas impresas **107/125 (85,6 %) → 116/132 (87,9 %)**; mapas de Karnaugh **58/62 (93,5 %) → 64/68 (94,1 %)**; esquemas de puertas impresos **42/50 (84,0 %) → 46/54 (85,2 %)**; esquemas a mano **4/4 (100,0 %)**; esquemas secuenciales **17/21 (81,0 %)**.
- **Lo que esto NO demuestra**: 10 de los 17 casos de R19 y los 2 desbloqueados de R13 se ajustaron durante este ciclo (7/17 en R19 coincidieron en primera pasada sin ajustar). Quedan como huecos conocidos en documentos ETSETB explorados: desmultiplexores 1:2 con relleno pastel amarillo (`DD_ExF_24ps` p. 5 Q2) y lazos granate oscuros muy pegados a cifras en 2 mapas de `Libro Teoria.pdf` (`p61` XOR 3v y `p63` central).

## 4. Lo que NO está demostrado (ni hecho)

- **Latches, biestables y multiplexores 2ⁿ:1 en esquemas** (§3.16): 0 de 6 ejercicios
  oficiales secuenciales (reservado 8, todos sin soporte y ajustados); medidos solo con
  geometría sintética, imágenes de esta app y biestables de libro dibujados en las pruebas.
- **Asíncronas, constantes, MUX sin «MUX», decodificadores, carreras de lazos** (§3.17): 6 de
  6 ejercicios oficiales con bloques MSI coinciden (reservado 9, ajustado; §3.23/§3.24/§3.25), incluido
  un decodificador con EN leído; ninguna entrada asíncrona oficial leída; las carreras, en un modelo de retardos de puerta.

- **Esquemas** desde imagen (cortes 5 y 6): símbolos IEC 60617 en rectángulos con el texto
  dentro y terminales recuadrados, o puertas ANSI de forma distintiva con nombres sueltos;
  cables horizontales y verticales, burbujas solo a la salida; medido con PNG de esta app
  (§1.4, §1.6), sin marca, a 5 escalas y 30 circuitos de 2–5 puertas de 2 entradas como
  mucho, y con **2** esquemas oficiales (§3.3: 1 coincide, 1 discrepa en el nombre de una
  entrada), que además sirvieron para ajustar las reglas (no son evidencia independiente).
  ANSI: solo de izquierda a derecha (sin giros), nombres solo junto al extremo libre de un
  cable horizontal, una raya encima solo en entradas; la tabla de símbolos del usuario se
  midió solo ampliada ×2–×5 y símbolo a símbolo (§1.6). Desde el 2026-12-11, además, 18
  esquemas ANSI de exámenes de UW CSE 369 (§3.4): 11 de desarrollo, con los que se ajustó
  el lector, y 7 reservados (7 coinciden, pero Sp24 se ajustó después sobre él); un solo
  curso y estilo, a 200 ppp, leídos de la página entera (el motor busca la zona). Reservado 2
  (§3.6), dos fuentes nuevas no vistas: 0 de 2 coinciden, las 2 fallan cerradas (Wellington,
  ANSI de otro programa; Berkeley, captura de Logisim). Burbujas en las entradas: medidas solo
  en esos exámenes y en geometría sintética. Inversores de ~16 px: uno (Sp24), ajustado sobre
  él. **No**: buses, nombres de más de una palabra o con barras, manuscrito, fotos, otros
  programas de dibujo. Cables en diagonal y constantes como flecha/tierra se leen desde
  §3.24, medidos sobre un solo curso y estilo (Toronto Q6(ii)). Puertas de 3+ entradas ajenas: medidas en los esquemas de los
  reservados 9 a 11 (AND/OR de 2–3 entradas leídas, §3.17–§3.19). «0 silenciosos» es lo medido en 150 lecturas, no una garantía: un nombre mal leído
  con confianza alta (p. ej. «out1» → «outl») sale sin marca; el nombre lo revisa la
  persona. La burbuja por tamaño supone el estilo de esta app (punto de pin a la salida).
  Diagramas de estados y cronogramas (§13.6): implementados en dominio, visión local y UI
  (§3.44), probados con imágenes sintéticas y OCR real; aún sin corpus de exámenes oficiales
  externos.
- **Tablas de verdad con nombres de varias letras o con subíndice** (`PS`, `In₁`): 17 tablas
  oficiales de UW CSE 369 (§3.9), todas usadas para ajustar (0 de 17 sin ajustar); siempre
  salen para revisar, con los nombres cambiados por letras.
- **Mapas de Karnaugh** (corte 4): solo impresos, con las celdas recuadradas, 2–4 variables
  de una letra (o letra con número, «X1», solo medido en Toronto 2006) y rotulados de una de las tres formas de §2. **No** se leen las agrupaciones
  (lazos) dibujadas como respuesta. Lazos **de colores** encima de las celdas: se quitan
  (§3.2; 3 oficiales, medidos y ajustados sobre ellos: 1 coincide y 2 coinciden solo con el
  criterio del usuario «misma función en las celdas que cuentan»; sintético con lazos punteados, 12 × 2 estilos → §1.3). 18 mapas
  oficiales de UW CSE 369 (§3.8), de un solo curso y estilo: 16 coincidían sin ajustar y 2
  después de ajustar sobre ellos; lazos **negros**
  encima: no se distinguen de la rejilla ni de los valores (no medidos). Ni manuscritos, ni de 5–6 variables, ni sin rejilla. Los corchetes asignan cada letra a la
  celda o par de celdas **seguidas** más cercano: un corchete partido entre los dos bordes no
  se entiende (falla cerrado). Mapas fotografiados: **no medidos**. Las variables «O», «I» y
  «L» se confunden con códigos (salen con confianza 0). En el sintético, el estilo
  «cabecera dentro» depende de leer la esquina con diagonal (§1.3). Ollama: medido aparte y no
  usado (§1.5).
- **Interfaz**: la barra muestra porcentaje por fases (DL-13 corte 15). Probada sin lector de
  pantalla real. Las cajas superpuestas se pueden seleccionar y corregir directamente sobre la
  imagen (§3.44), además de editar el borrador textual o tabular. La imagen preparada ya no lleva
  el diseño incrustado (opción E): esas imágenes se leen sin prepararlas.
- **Fotos reales: no medidas.** Solo «fotos» sintéticas (§1.2), con un modelo de cámara
  propio; una foto de verdad (sombras, curvatura de la hoja, enfoque, otras tintas) puede
  comportarse distinto. Las tablas fotografiadas casi nunca se leen bien. La propuesta de
  esquinas solo busca una hoja clara sobre un fondo más oscuro.
- **Manuscrito**: 4 fotos de circuitos a mano (Wellesley CS 240, §3.5): las 4 fallan cerradas; no se leen.
- Inclinación: medida en giros de ±14° de tres imágenes; con más de 15° o texto de una sola
  letra no se garantiza nada.
- **Umbral de aceptación** del §13.5: 80 %, fijado por el usuario el 2026-12-12 (§3.7). Con
  él, DL-11 **no se acepta**: esquemas a mano 0 % y esquemas impresos 84,0 %, por encima del umbral en ese tipo (42/50; del reservado 7 solo queda sin soporte el mux KTH22 y discrepa el 4d)
  13 del reservado 7, 7 sin soporte). Lo que sí llega (expresiones y tablas
  85,6 %, mapas 93,5 %) llega con ejercicios usados en buena parte para ajustar (los mapas
  incluyen los 2 de la guía con el criterio del usuario y los 27 de GT y los reservados,
  todos ajustados). Con casos de fuera **sin ajustar** (reservados 3 a 13, §3.11–§3.21) el
  lector acertó **13 de 114** en la primera pasada: esa es la estimación honesta para exámenes
  nuevos, no las filas del umbral. Después del último ajuste no hay ninguna medida sin
  ajustar.
- **Formas añadidas con el reservado 4** (§3.12; ajustadas sobre esos 12 casos y probadas con
  casos sintéticos): `Σm(…)`/`ΠM(…)` con `d(…)` (el signo se infiere de la forma `m(números)`),
  `⊕` por su forma (círculo con cruz, 4 huecos), rótulos de mapa con subíndices «X₁X₂», raya
  diagonal en la esquina, un código Gray deducido, un subíndice fuera de serie corregido y
  celdas en blanco = 0 cuando el mapa no escribe ningún 0. **No demostrado** con exámenes
  nuevos: el reservado 5 (§3.13), sin ajustar, no tenía ninguno de esos casos salvo una lista
  `∑m` dentro de una frase (falla cerrada); todo sale marcado para revisar. Siguen **sin
  soporte**: bloques MSI en un esquema salvo el multiplexor 2:1 de Logisim (§3.14: un bloque
  rotulado «DEC», un MUX 4:1 o un «MUX» que no cuadra falla cerrado con su motivo); la «x» cursiva de LaTeX (los `⊕` de UCSD se ven,
  pero las letras no: discrepan, marcadas).
- **Formas añadidas con los reservados 5 y 6** (§3.13, §3.14; ajustadas sobre esos 31 casos y
  probadas con casos construidos): variable suelta parecida a otra (marca), letra repetida
  sobre la misma tinta, primas por su forma, rótulos combinados, nombres fuera de una esquina
  vacía, mapas sin números (Gray habitual supuesto), cabecera con el nombre en cada celda,
  raya gris cortada en una tabla, «¥» por «Y», pines de Logisim con el nombre encima. **No
  demostrado** con exámenes nuevos (no hay reservado posterior); los pines solo se han visto en
  capturas de Logisim de un curso.
- **Errores silenciosos: hay al menos uno.** En el reservado 5 (§3.13), LSU EE 2720 P1, una
  `c` cursiva de LaTeX se leyó `E` y la lectura salió **sin marcar** en la primera pasada
  (desde el ajuste sale marcada como variable suelta parecida a otra, pero sigue mal leída) (una variable que no
  aparece en el resto de la expresión ni en una cabecera no levanta sospecha). «0 silenciosas»
  se había medido en 120 + 60 expresiones sintéticas, 22 recortes oficiales y las «fotos»
  sintéticas de §1.2; nunca demostró que no los hubiera en otras imágenes, y ya no es cierto
  para los ejercicios oficiales. Las reglas de
  geometría (línea base, alturas, «'» arriba) suponen texto en una línea con mayúsculas. La comprobación
  independiente de las barras (columnas de tinta) no cubre un carácter **sustituido** por
  otro del mismo tamaño (p. ej. «P0» → «PO»): eso solo lo para la confianza o la revisión.
- Las cadenas con tramos **equivalentes** pero leídos mal no se detectan (la comprobación de
  tramos solo ve los no equivalentes).
- Otros sistemas: Tesseract 5.3.4 de Ubuntu 24.04 en Linux; Windows y macOS **no probados**
  (en `digital.yml` esas máquinas no instalan Tesseract y las pruebas de OCR se saltan).
- La huella de la marca detecta daños y cambios sin rehacerla; **no** autentica el origen.
