# Diseño Digital, fase DL-10 (importar/exportar): matriz de trazabilidad

Fecha: 2026-12-05 (segunda vuelta, cierre). Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «BLIF, CSV, PLA, VCD, PNG/SVG/PDF, informes;
oráculos externos opcionales».

**Estado: hecha en su alcance, sin CI y con dos comprobaciones sin hacer** (§3 y §4): que
las herramientas externas (ABC, Yosys, Espresso) acepten nuestros ficheros no se ha podido
ejecutar (no están instaladas y su instalación se denegó en este entorno; el pipeline de
Linux las instala y las exige, pero no arranca por la facturación de la cuenta). Todo lo de
abajo es local.

Primera vuelta: BLIF, PLA y CSV. Segunda vuelta: imagen del esquema (SVG, PNG, PDF),
informes (Markdown, LaTeX, HTML, PDF), oráculos externos opcionales, pestaña «Importar /
Exportar» y un defecto del enrutador del editor encontrado por las pruebas de la imagen
(§3).

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Comando (con `PYTHONPATH=src`, `-p no:cacheprovider`) | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen pytest tests/test_dl10_*.py tests/test_dl_pipeline_lista.py -p no:randomly -rs` | 194 passed, 3 skipped (8 s): intercambio 127, imagen 19, informe 20, externos 11 + 3 saltadas (ABC, Yosys y Espresso no instalados: **no verificado**), interfaz 8, casos oficiales 8, lista del pipeline 1 |
| `pytest tests/test_dl3_esquema.py tests/test_dl3_ui_editor.py` (por el cambio del enrutador) | 101 passed |
| `pytest tests/test_ux_engineering.py tests/test_e01_explainable_expansion.py tests/test_dl7_comprobacion.py -n 4` (por la pestaña nueva en el panel) | 170 passed, 1 skipped |
| Puerta del catálogo: `pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py tests/test_dl9_validacion_oficial.py tests/test_dl10_validacion_oficial.py` | 491 passed, 10 xfailed (464 en el alcance, 454 coinciden, 10 discrepan) |
| `ruff check` de los ficheros nuevos y tocados | sin hallazgos |
| Suite del laboratorio digital (lista de `digital.yml`, `-n 4`) | 3437 passed, 3 skipped, 10 xfailed, 1 warning (21 min; §5) |

## 2. Inventario de alcance → implementación → pruebas

| Elemento | Implementación | Supuestos / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| BLIF: leer `.model`, `.inputs`, `.outputs`, `.clock`, `.end`, `#`, `\` | `formatos/blif.py` (`leer_blif`) | especificación de Berkeley de 2005; `.input`/`.output` en singular tolerados; E/S deducidas si no se declaran | `test_blif_continuacion_comentarios_y_constantes`, casos oficiales `BLIF-1-SIMPLE` | ejemplos de la especificación (regla 11) | hecho |
| BLIF: `.names` (ON, OFF, constantes) | `Nodo`, `leer_blif`, `evaluar` | cubierta ON **o** OFF (mezclar = error); hasta 16 entradas por puerta | diferencial en todas las combinaciones (`test_blif_importado_coincide_con_el_evaluador_blif`, 180 redes aleatorias), `BLIF-2-SOP/CERO/UNO` | dos evaluadores (cubiertas tal cual frente al simulador del editor) y la respuesta impresa | hecho |
| BLIF: `.latch` re/fe/ah/al, inicial 0/1/2/3, sin reloj | `Latch`; `blif_a_diseno` → DFF/DLATCH | 2 y 3 → «X»; sin tipo o `NIL` → DFF ascendente con reloj nuevo (la especificación deja abierto el reloj global: se avisa); `as` no se admite | `test_latch_sin_reloj_y_tipos`, `BLIF-4-FF`, diferencial secuencial (64 diseños, 18 pasos cada uno; el latch transparente toma su dato de entradas, puertas o biestables) con control negativo (17 de 20 flancos cambiados se notan); `test_carrera_del_latch_da_x` | evaluador BLIF paso a paso frente a `evaluar_secuencial` (motor ampliado) | hecho (limitado: ver §3) |
| BLIF: `.subckt` (jerarquía) | `_aplanar` | prefijo `instanciaK/`; tope de 8 niveles y 5000 nodos al aplanar; formales sin conectar = error | `test_blif_subcircuitos_anidados`, `test_blif_limites` (profundidad y explosión exponencial), `BLIF-3-EXDC` | tabla exhaustiva frente a la función a mano | hecho |
| BLIF: `.exdc` | `RedBLIF.exdc` | solo salidas primarias en función de entradas primarias; el diseño no tiene indiferentes: se ignora con aviso al importar | `BLIF-3-EXDC`, `test_exdc_se_ignora_con_aviso` | respuesta impresa | hecho |
| BLIF: comprobaciones (un conductor, nada sin definir, sin ciclos combinacionales) | `_comprobar`, `_orden` | «all feedback loops … through a generic-latch» | `test_blif_falla_cerrado` (22 entradas malas) | — | hecho |
| BLIF: no admitidos (`.gate`, `.mlatch`, `.search`, kiss, tiempos) | `NO_ADMITIDAS` | error explícito | `test_blif_falla_cerrado` | — | fuera (declarado) |
| BLIF → diseño del editor | `application/digital_intercambio.blif_a_diseno` | SOP: NOT por literal (compartido), AND por cubo, OR; árboles de ≤ 8; OFF → NOR/NOT; nombres saneados con aviso; Q realimentado directo → AND(Q, Q) | diferencial exhaustivo (arriba), `test_arbol_para_mas_de_ocho_literales` | evaluador BLIF | hecho |
| Diseño → BLIF | `diseno_a_blif` | puertas → cubiertas; DFF/DLATCH → `.latch`; TFF/JK → `.latch` con su siguiente estado; salidas por un `.names` buffer; entradas que solo son reloj → `.clock` | `test_diseno_blif_diseno_es_equivalente` (100 diseños: miter + evaluador BLIF), `test_secuencial_exportado_sigue_al_simulador`, control negativo `test_equivalencia_detecta_una_puerta_cambiada` | `equivalencia_de_circuitos` y evaluador BLIF | hecho |
| Diseño → BLIF: lo que no se expresa | `diseno_a_blif` | falla cerrado: tres estados, drenador abierto, pull-up, SR, PRE'/CLR', pines sueltos | `test_exportar_falla_cerrado` (5 casos) | — | hecho |
| PLA: leer (`.i .o .ilb .ob .type .phase .p .e`, símbolos 0–4, `~`, `\|`) | `formatos/pla.py` (`leer_pla`) | espresso(5) v2.3; f, fd, fr, fdr, r, dr; ON ∩ OFF y DC ∩ OFF = error; `fdr` sin especificar = error; hasta 16 entradas | `test_pla_semantica_de_cada_tipo` (8), `test_pla_falla_cerrado` (17), `test_pla_limites`, `test_pla_espresso5_ejemplo1_sumador` | tabla de espresso(5) transcrita a mano; suma entera | hecho |
| PLA: escribir (mintérminos o cubos de `espresso`) | `escribir_pla` | `fd` (el ON puede usar indiferentes) o `fr` (sin indiferentes al minimizar, para que la tabla releída sea la misma) | `test_pla_ida_y_vuelta_exacta` (160 tablas), `test_pla_minimizado_es_mas_corto` | ida y vuelta exacta | hecho |
| PLA: `.mv`, `.label`, `.pair`, `.symbolic`, `.kiss` | — | error explícito | `test_pla_falla_cerrado` | — | fuera (declarado) |
| CSV de tabla de verdad: leer | `formatos/tabla_csv.py` (`leer_tabla_csv`) | formato de `TruthTable.to_csv`; filas en cualquier orden (Gray incluido); 2^n filas, cada combinación una vez | `test_csv_ida_y_vuelta_exacta` (60 tablas, en orden binario y Gray), `test_csv_falla_cerrado` (11) | ida y vuelta exacta | hecho |
| CSV: escribir | `TruthTable.to_csv` (existía) | — | (anteriores) | — | hecho (antes de DL-10) |
| VCD | `digital2/vcd.py`, `digital_lab.exportar_vcd` | adelantado en DL-5 | `test_dl5_vcd.py` | ver la matriz de DL-5 | hecho (antes de DL-10) |
| Entradas hostiles | los tres lectores | límites de tamaño, filas, cubos, entradas, nodos, profundidad | `test_texto_hostil_solo_da_errores_de_validacion` (1200 mutaciones de BLIF y PLA válidos y 600 lecturas de texto aleatorio: solo `ValidationError`) | — | hecho (muestras, no exhaustivo) |
| Esquema en SVG | `ui/digital_svg.esquema_svg` (sin Qt) | misma geometría y enrutado que el lienzo; símbolos IEC; texto sin girar; sin estilo ANSI | `test_la_red_se_reconstruye_desde_el_svg` (12) y `test_barrido_de_reconstruccion` (200 diseños), `test_cajas_y_cables_no_atraviesan_elementos`, controles negativos (quitar o mover cada cable), escape de textos | la red se **reconstruye solo desde el dibujo** y se compara con los cables del diseño | hecho |
| Esquema en PNG y PDF | `ui/digital_imagen` (Qt, `QSvgRenderer`) | PNG a `escala` (fondo blanco); PDF vectorial de una página del tamaño del dibujo | `test_png_dibuja_los_cables_y_deja_el_fondo_blanco` (píxel oscuro en el centro de cada tramo), `test_pdf_una_pagina_del_tamano_del_dibujo` (`/MediaBox`) | raster frente a las coordenadas del SVG | hecho |
| Enrutador del editor: una rama no sale de un cruce con otra red | `digital_geometria._astar` | regla ya declarada («nunca en el codo o el extremo de otra»), que se incumplía al ramificar | `test_regresion_union_sobre_un_cruce`, barrido de 200 (fallan sin el arreglo, comprobado) | reconstrucción desde el SVG | hecho (defecto corregido) |
| Informe Markdown / LaTeX / HTML | `application/digital_informe.informe` | resumen, DRC, biestables, variables, tabla, canónica y mínima de QM (dice si está certificada), figura; hasta 8 variables; escape por formato | `test_markdown_tabla_y_expresiones_frente_al_simulador` (15), `test_minima_es_minima_por_fuerza_bruta` (25 funciones), omisiones con motivo, `test_escape_en_los_tres_formatos`, `test_latex_estructura_y_figura` | tabla y expresiones **releídas del texto** frente a `DigitalDesign.evaluar`; mínima frente a fuerza bruta | hecho (el LaTeX no se compila: no hay `pdflatex`) |
| Informe PDF | `ui/digital_informe_pdf.informe_pdf` (Qt, sin `pdflatex`) | A4, figura PNG como recurso | `test_pdf_tiene_texto_y_figura` (texto extraído con pypdf y una imagen) | — | hecho |
| Oráculos externos opcionales | `formatos/externos.py`: `espresso_externo`, `abc_cec`, `yosys_acepta_blif` | `PATH` o `ACADEMICCORE_<HERRAMIENTA>`; sin shell; tiempo máximo; salida no reconocida, código ≠ 0 o tiempo agotado = `error` (nunca éxito) | envoltorio: 11 pruebas con `PATH` vacío y ejecutables falsos (todos los caminos); herramientas reales: 3 pruebas | ABC `cec`, Yosys `read_blif`/`check`, Espresso | envoltorio hecho; **herramientas reales no verificadas** (§3) |
| Pestaña «Importar / Exportar» | `ui/digital_intercambio_view.py`, en `LogicAnalyzerPanel` | importar BLIF/PLA/CSV (PLA/CSV → tabla → circuito con `tabla_a_diseno`); exportar los 10 formatos con vista previa; guardar con `escribe_fichero` (sin sobrescribir sin confirmar) | `tests/test_dl10_ui_intercambio.py` (8: importar, errores, tabla al editor simulada, los 10 formatos releídos, guardar, integración en el panel) | lectores propios y simulador | hecho |
| Tabla → circuito | `digital_intercambio.tabla_a_diseno` | SOP de `espresso` por salida, vía BLIF | `test_pla_y_csv_a_tabla_y_al_editor` | simulador del editor en las filas especificadas | hecho |
| Logisim `.circ` | — | decisión D6 de `DIGITAL_DESIGN_LAB.md`: «después» (no está en el alcance de DL-10 de §19) | — | — | fuera de DL-10 (sin cambiar la decisión) |

## 3. Evidencia independiente y sus límites (qué **no** está demostrado)

- **Herramientas externas: no verificado.** No se ha ejecutado ABC, Yosys ni Espresso (no
  están en el entorno y su instalación con `apt-get` se denegó; no se buscó otro camino).
  Que acepten nuestros BLIF/PLA y que ABC dé por equivalente la ida y vuelta no está
  comprobado. Las tres pruebas existen y, en local, se saltan con ese motivo. El pipeline de
  Linux instala Yosys (con ABC) y las exige (`ACADEMICCORE_EXIGIR_EXTERNOS=abc,yosys`), pero
  no se ha ejecutado (CI sin arrancar). Espresso no está en el pipeline: queda sin verificar
  también allí.
- Casos oficiales: los 6 ejemplos resueltos de la especificación de BLIF coinciden. Son
  ejemplos de un formato, no exámenes: validan esos seis textos, no el lector entero. De
  espresso(5) no entra ningún caso (sin resultado aparte de la entrada, o multivaluados). Se
  buscaron los ejemplos con salida de referencia de la distribución de Espresso; el
  repositorio no es accesible desde esta sesión.
- Diferenciales: el evaluador de `formatos/blif.py` y el simulador del editor no comparten
  código, pero los dos los escribimos nosotros y leen la misma especificación. Las redes y
  diseños son aleatorios con semilla fija (hasta 5 entradas y 15 puertas): la coincidencia
  vale para esas instancias.
- Secuencial: el paso a paso del BLIF de la prueba es un modelo propio con retardo 0 (los
  biestables de flanco capturan el valor de antes del instante; los latches transparentes
  siguen a su dato mientras están activos). Quedan fuera, con motivo:
  - las **carreras** (el dato de un latch cambia en el flanco que lo cierra, o datos y reloj
    cambian a la vez): con retardo 0 no tienen un valor definido; el simulador del editor da
    «X» (`test_carrera_del_latch_da_x`) y el BLIF no tiene tiempos para decidirlo;
  - los **lazos a través de un latch transparente** (el dato depende de su propia salida):
    mientras está abierto es un lazo combinacional y puede oscilar; la especificación no les
    da semántica;
  - el **reloj global** de los latches sin reloj: la especificación lo deja abierto
    («may be interpreted differently by the various algorithms»); el importador elige un DFF
    ascendente con una entrada de reloj nueva y lo avisa. Es una elección, no algo que se
    pueda demostrar.
- Imagen: la reconstrucción usa las marcas `data-*` para saber qué pin es cada círculo; se
  comprueba que el dibujo respeta la geometría del lienzo, no que la geometría sea legible.
  El PNG se comprueba en puntos (centros de tramo y fondo), no píxel a píxel contra otro
  rasterizador.
- Informes: el LaTeX no se compila (no hay `pdflatex`). Del PDF los extractores de texto no
  recuperan los paréntesis ni «×» de la fuente Inter que incrusta Qt; rasterizado se ven
  bien (revisado a ojo una vez, no en una prueba).
- Hostiles: mutaciones aleatorias con semilla fija, no un *fuzzer* guiado por cobertura.

## 4. Pendiente (DL-10)

- Ejecutar las pruebas con las herramientas reales: requiere permitir instalar Yosys (y
  Espresso) en el entorno o que arranque el pipeline (facturación de la cuenta).
- CI: el pipeline no arranca (facturación de la cuenta).

## 5. Suite amplia

Orden de `digital.yml` con `QT_QPA_PLATFORM=offscreen PYTHONPATH=src -o addopts="" -n 4`
(local; no es CI):

- Primera pasada del cierre: 1 failed, 3436 passed. El fallo era real:
  `test_paquete_digital_puro_y_sin_float` encontró el literal `60.0` en
  `formatos/externos.py`, y el dominio digital no usa float. Ahora el plazo es el entero 60.
- Segunda pasada, tras el arreglo (`ee3a9f5`): **3437 passed, 3 skipped, 10 xfailed, 1 warning**
  en 1280 s.
  - Los 3 skipped son las herramientas externas no instaladas (no verificado, §3).
  - Los 10 xfailed son las discrepancias catalogadas.
  - El aviso es el desbordamiento esperado de `numpy` al convertir a float16 en
    `test_dl6_ieee754.py`.
