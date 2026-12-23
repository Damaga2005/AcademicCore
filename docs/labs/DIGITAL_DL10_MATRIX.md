# Diseño Digital, fase DL-10 (importar/exportar): matriz de trazabilidad

Fecha: 2026-12-05 (tercera vuelta: carreras, lazos, reloj global y LaTeX). Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «BLIF, CSV, PLA, VCD, PNG/SVG/PDF, informes;
oráculos externos opcionales».

**Estado: hecha en su alcance, verificada en local con las herramientas reales; sin CI**
(§4). En la cuarta vuelta, con permiso para instalar, se instalaron Yosys 0.33 (con ABC) y
TeX Live, y se compiló Espresso 2.3 desde `espresso-logic` (commit `85265139`). Las pruebas
reales se ejecutaron exigiendo las cuatro herramientas
(`ACADEMICCORE_EXIGIR_EXTERNOS=abc,yosys,espresso,pdflatex`): ninguna se salta.

Encontraron dos defectos, los dos ya corregidos (§3):
- un PLA sin cubos que Espresso rechaza;
- letras acentuadas que se perdían en el PDF del LaTeX.

El pipeline de Linux instala y exige las cuatro herramientas, pero no arranca por la
facturación de la cuenta: **la CI sigue sin ejecutarse**.

Primera vuelta: BLIF, PLA y CSV. Tercera vuelta: las carreras y los lazos por latches
pasan de «fuera» a probados frente a un modelo de referencia, y destapan un defecto del
motor del editor (§3, corregido). Los latches sin reloj se rechazan salvo que se pida
«reloj global». El LaTeX tiene una prueba de compilación (se salta sin `pdflatex`). Segunda
vuelta: imagen del esquema (SVG, PNG, PDF),
informes (Markdown, LaTeX, HTML, PDF), oráculos externos opcionales, pestaña «Importar /
Exportar» y un defecto del enrutador del editor encontrado por las pruebas de la imagen
(§3).

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Cuarta vuelta: herramientas reales | Resultado |
|---|---|
| `ACADEMICCORE_ESPRESSO=…/bin/espresso ACADEMICCORE_ESPRESSO_EJEMPLOS=…/espresso-logic ACADEMICCORE_EXIGIR_EXTERNOS=abc,yosys,espresso,pdflatex QT_QPA_PLATFORM=offscreen pytest tests/test_dl10_*.py tests/test_dl_pipeline_lista.py tests/test_dl8b_secuencial.py tests/test_dl8b_sta_robustez.py -rs` | **438 passed, 0 skipped** (63 s) |
| La misma orden con `-n 4` en la quinta vuelta (con `test_dl10_carreras_retardos.py`) | **458 passed, 0 skipped** (114 s) |
| `PYTHONPATH=src QT_QPA_PLATFORM=offscreen python tests/herramientas/enumeracion_tres_biestables.py 4 1` y `… 4 2` sobre `3ae4896` | salida 0 las dos, sin contraejemplos (1374 s y 6276 s; recuentos en §3) |
| ABC `cec`: ida y vuelta de 20 diseños; 10 o más diseños con una puerta cambiada | «equivalentes» en los 20; «distintos» en todos los cambiados (control negativo) |
| Yosys `read_blif` + `check -assert`: 10 BLIF nuestros; 2 BLIF rotos | aceptados los 10; rechazados los 2 |
| Espresso: 20 PLA aleatorios nuestros | antes del arreglo, 1 error (PLA sin cubos, §3); después, la tabla coincide en las filas especificadas |
| Espresso con los 142 ejemplos de su distribución (`examples/`, `hard_examples/`) | 84 leídos y coincidentes; 55 con más de 16 entradas (límite declarado); 3 mal formados rechazados con motivo. Mutación del lector («-» de salida como 0): detectada (`b10`) |
| `pdflatex` sobre 7 informes (4 combinacionales, uno con caracteres especiales en el nombre, secuencial, DRC con errores, 9 variables) | compilan; el `.log` sin «Missing character» ni órdenes sin definir; las 8 expresiones mínimas están en el texto del PDF (pypdf) |

| Comando (con `PYTHONPATH=src`, `-p no:cacheprovider`) | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen pytest tests/test_dl10_*.py tests/test_dl_pipeline_lista.py -p no:randomly -rs` (tercera vuelta) | 223 passed, 4 skipped (11 s): intercambio 155, imagen 19, informe 20 + 1 saltada (`pdflatex` no instalado: **no verificado**), externos 11 + 3 saltadas (ABC, Yosys y Espresso no instalados: **no verificado**), interfaz 9, casos oficiales 8, lista del pipeline 1 |
| `pytest tests/test_dl8b_secuencial.py tests/test_dl8b_sta_robustez.py` (por el cambio del motor) | pasan; las 8 regresiones de carrera fallan con el motor anterior (comprobado con `git stash`) |
| `pytest tests/test_dl3_esquema.py tests/test_dl3_ui_editor.py` (por el cambio del enrutador) | 101 passed |
| `pytest tests/test_ux_engineering.py tests/test_e01_explainable_expansion.py tests/test_dl7_comprobacion.py -n 4` (por la pestaña nueva en el panel) | 170 passed, 1 skipped |
| Puerta del catálogo: `pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py tests/test_dl9_validacion_oficial.py tests/test_dl10_validacion_oficial.py` | 491 passed, 10 xfailed (464 en el alcance, 454 coinciden, 10 discrepan) |
| `ruff check` de los ficheros nuevos y tocados | sin hallazgos |
| Suite del laboratorio digital (lista de `digital.yml`, `-n 4`), tercera vuelta | **3476 passed, 4 skipped, 10 xfailed, 1 warning** (29 min; §5) |

## 2. Inventario de alcance → implementación → pruebas

| Elemento | Implementación | Supuestos / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| BLIF: leer `.model`, `.inputs`, `.outputs`, `.clock`, `.end`, `#`, `\` | `formatos/blif.py` (`leer_blif`) | especificación de Berkeley de 2005; `.input`/`.output` en singular tolerados; E/S deducidas si no se declaran | `test_blif_continuacion_comentarios_y_constantes`, casos oficiales `BLIF-1-SIMPLE` | ejemplos de la especificación (regla 11) | hecho |
| BLIF: `.names` (ON, OFF, constantes) | `Nodo`, `leer_blif`, `evaluar` | cubierta ON **o** OFF (mezclar = error); hasta 16 entradas por puerta | diferencial en todas las combinaciones (`test_blif_importado_coincide_con_el_evaluador_blif`, 180 redes aleatorias), `BLIF-2-SOP/CERO/UNO` | dos evaluadores (cubiertas tal cual frente al simulador del editor) y la respuesta impresa | hecho |
| BLIF: `.latch` re/fe/ah/al, inicial 0/1/2/3, sin reloj | `Latch`; `blif_a_diseno` → DFF/DLATCH | 2 y 3 → «X»; sin tipo o `NIL` (reloj global, que la especificación no define) → **error** por defecto; con `reloj_global=True` (casilla en la pestaña), DFF ascendente con una entrada de reloj nueva y aviso; `as` no se admite | `test_latch_sin_reloj_se_rechaza_por_defecto` (3), `test_latch_sin_reloj_y_tipos`, `test_reloj_global_solo_si_se_marca` (interfaz), `BLIF-4-FF`, diferencial secuencial (64 diseños, 18 pasos cada uno; el latch transparente toma su dato de entradas, puertas o biestables) con control negativo (17 de 20 flancos cambiados se notan); `test_carrera_del_latch_da_x` | evaluador BLIF paso a paso frente a `evaluar_secuencial` (motor ampliado) | hecho (limitado: ver §3) |
| BLIF: `.subckt` (jerarquía) | `_aplanar` | prefijo `instanciaK/`; tope de 8 niveles y 5000 nodos al aplanar; formales sin conectar = error | `test_blif_subcircuitos_anidados`, `test_blif_limites` (profundidad y explosión exponencial), `BLIF-3-EXDC` | tabla exhaustiva frente a la función a mano | hecho |
| BLIF: `.exdc` | `RedBLIF.exdc` | solo salidas primarias en función de entradas primarias; el diseño no tiene indiferentes: se ignora con aviso al importar | `BLIF-3-EXDC`, `test_exdc_se_ignora_con_aviso` | respuesta impresa | hecho |
| BLIF: comprobaciones (un conductor, nada sin definir, sin ciclos combinacionales) | `_comprobar`, `_orden` | «all feedback loops … through a generic-latch» | `test_blif_falla_cerrado` (22 entradas malas) | — | hecho |
| BLIF: no admitidos (`.gate`, `.mlatch`, `.search`, kiss, tiempos) | `NO_ADMITIDAS` | error explícito | `test_blif_falla_cerrado` | — | fuera (declarado) |
| BLIF → diseño del editor | `application/digital_intercambio.blif_a_diseno` | SOP: NOT por literal (compartido), AND por cubo, OR; árboles de ≤ 8; OFF → NOR/NOT; nombres saneados con aviso; Q realimentado directo → AND(Q, Q) | diferencial exhaustivo (arriba), `test_arbol_para_mas_de_ocho_literales` | evaluador BLIF | hecho |
| Diseño → BLIF | `diseno_a_blif` | puertas → cubiertas; DFF/DLATCH → `.latch`; TFF/JK → `.latch` con su siguiente estado; salidas por un `.names` buffer; entradas que solo son reloj → `.clock` | `test_diseno_blif_diseno_es_equivalente` (100 diseños: miter + evaluador BLIF), `test_secuencial_exportado_sigue_al_simulador`, control negativo `test_equivalencia_detecta_una_puerta_cambiada` | `equivalencia_de_circuitos` y evaluador BLIF | hecho |
| Secuencial con carreras y lazos (dato y reloj a la vez, latch que se cierra con su dato cambiando, lazos por el latch transparente) | motor del editor (`digital2/motor._biestable`, `_alternativas`) frente a un modelo de referencia escrito en la prueba sobre el BLIF exportado | retardo nulo con ciclos delta; el modelo da el **conjunto de valores posibles** de cada biestable (ver §3) | `test_secuencial_con_carreras_y_lazos` (24 semillas × 4 diseños × 15 pasos), `test_carreras_y_lazos_cubren_los_casos` (recuentos mínimos), regresiones del motor en `test_dl8b_secuencial.py` | modelo propio de conjuntos sobre el evaluador BLIF; no comparte código con el motor | hecho (con el alcance de §3) |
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
| Informe Markdown / LaTeX / HTML | `application/digital_informe.informe` | resumen, DRC, biestables, variables, tabla, canónica y mínima de QM (dice si está certificada), figura; hasta 8 variables; escape por formato | `test_markdown_tabla_y_expresiones_frente_al_simulador` (15), `test_minima_es_minima_por_fuerza_bruta` (25 funciones), omisiones con motivo, `test_escape_en_los_tres_formatos`, `test_latex_estructura_y_figura` | tabla y expresiones **releídas del texto** frente a `DigitalDesign.evaluar`; mínima frente a fuerza bruta | hecho; compila con `pdflatex` (TeX Live 2023) los 7 informes de `test_latex_compila_con_pdflatex` (§1) |
| Informe PDF | `ui/digital_informe_pdf.informe_pdf` (Qt, sin `pdflatex`) | A4, figura PNG como recurso | `test_pdf_tiene_texto_y_figura` (texto extraído con pypdf y una imagen) | — | hecho |
| Oráculos externos opcionales | `application/digital_externos.py` (antes `domain/digital/formatos/externos.py`; se movió en DL-12 porque el dominio no puede lanzar procesos ni tocar ficheros, `test_architecture.py`): `espresso_externo`, `abc_cec`, `yosys_acepta_blif` | `PATH` o `ACADEMICCORE_<HERRAMIENTA>`; sin shell; tiempo máximo; salida no reconocida, código ≠ 0 o tiempo agotado = `error` (nunca éxito) | envoltorio: 11 pruebas con `PATH` vacío y ejecutables falsos (todos los caminos); herramientas reales: 6 pruebas (3 positivas, 2 controles negativos y los 142 ejemplos de Espresso) | ABC `cec`, Yosys `read_blif`/`check`, Espresso 2.3 | hecho, verificado en local con las herramientas reales (§1); en CI, no ejecutado |
| Pestaña «Importar / Exportar» | `ui/digital_intercambio_view.py`, en `LogicAnalyzerPanel` | importar BLIF/PLA/CSV (PLA/CSV → tabla → circuito con `tabla_a_diseno`); exportar los 10 formatos con vista previa; guardar con `escribe_fichero` (sin sobrescribir sin confirmar) | `tests/test_dl10_ui_intercambio.py` (8: importar, errores, tabla al editor simulada, los 10 formatos releídos, guardar, integración en el panel) | lectores propios y simulador | hecho |
| Tabla → circuito | `digital_intercambio.tabla_a_diseno` | SOP de `espresso` por salida, vía BLIF | `test_pla_y_csv_a_tabla_y_al_editor` | simulador del editor en las filas especificadas | hecho |
| Logisim `.circ` | — | decisión D6 de `DIGITAL_DESIGN_LAB.md`: «después» (no está en el alcance de DL-10 de §19) | — | — | fuera de DL-10 (sin cambiar la decisión) |

## 3. Evidencia independiente y sus límites (qué **no** está demostrado)

- **Herramientas externas: verificadas en local (cuarta vuelta).** Versiones: Yosys 0.33 y
  su ABC (paquete de Ubuntu), Espresso 2.3 compilado desde `espresso-logic` (commit
  `85265139`). Lo que demuestran:
  - ABC da por equivalentes las 20 idas y vueltas sorteadas y por distintos los diseños con
    una puerta cambiada;
  - Yosys acepta los 10 BLIF sorteados y rechaza los 2 rotos;
  - Espresso coincide con nuestro lector en 84 PLA ajenos (los ejemplos de su distribución).

  Son muestras y versiones concretas, no todas. Los ejemplos de Espresso no traen salida de
  referencia: son un diferencial, no casos oficiales.
  - **Defecto encontrado:** `escribir_pla` escribía la función 0 (o la toda indiferente en
    `fr`) sin ningún cubo, y Espresso 2.3 la rechaza («Unable to find PLA»). Ahora lleva un
    cubo `-…- ~…~` que no aporta nada; la regresión `test_pla_sin_cubos_lleva_un_cubo_neutro`
    falla sin el arreglo.
  - Los tres ejemplos que rechazamos sin pasar de 16 entradas están mal formados:
    `newxcpla1` declara 23 salidas y nombra 15 (Espresso se traga `.p 43` y los cubos como
    nombres); `test2` y `test3` empiezan por una línea suelta.
- Casos oficiales: los 6 ejemplos resueltos de la especificación de BLIF coinciden. Son
  ejemplos de un formato, no exámenes: validan esos seis textos, no el lector entero. De
  espresso(5) no entra ningún caso (sin resultado aparte de la entrada, o multivaluados). Se
  buscaron los ejemplos con salida de referencia de la distribución de Espresso; el
  repositorio no es accesible desde esta sesión.
- Diferenciales: el evaluador de `formatos/blif.py` y el simulador del editor no comparten
  código, pero los dos los escribimos nosotros y leen la misma especificación. Las redes y
  diseños son aleatorios con semilla fija (hasta 5 entradas y 15 puertas): la coincidencia
  vale para esas instancias.
- Secuencial sin carreras: el paso a paso del BLIF de la prueba es un modelo propio con
  retardo 0 (los biestables de flanco capturan el valor de antes del instante; los latches
  transparentes siguen a su dato mientras están activos). El editor coincide exactamente.
- **Carreras y lazos** (tercera vuelta). El modelo de referencia está en la prueba y usa el
  BLIF exportado para lo combinacional. Lleva un conjunto de valores posibles por biestable:
  - un dato cableado a una entrada que cambia con el reloj vale «antes» o «ahora»;
  - un latch que se cierra mientras su cono cambia vale su Q, su D de antes o su D de ahora
    (sobreaproximación: el editor da X solo si la red llega a cambiar);
  - un lazo por un latch transparente se resuelve por punto fijo en cada posibilidad. Si
    además algo de su cono cambia, vale cualquier punto fijo (el transitorio entre ciclos
    delta decide).

  Lo que se afirma y se comprueba:
  1. mientras no ha habido carrera, el editor da **exactamente** el valor del modelo;
  2. siempre, un 0/1 del editor es uno de los posibles;
  3. una X solo aparece tras una carrera;
  4. un lazo que oscila en todas las posibilidades da `INVALID_CYCLE`.

  Recuentos de la pasada local:

  | Caso | Recuento |
  |---|---|
  | Salidas exactas (1) | 996 |
  | Salidas 0/1 tras carrera (2) | 2277 |
  | X | 432 |
  | Lazos oscilantes | 3 |

  **Enumeración exhaustiva en un alcance finito**: `test_biestable_aislado_exhaustivo`
  cubre todos los casos de un biestable aislado:
  - DFF, TFF, JKFF y DLATCH, con flanco o nivel asc/desc y Q inicial 0 y 1;
  - todas las transiciones de un paso de datos y reloj;
  - el dato directo o a través de dos puertas.

  En total son 640 casos, frente a la regla escrita en la prueba. Con el motor anterior
  fallan los tres tipos por flanco con el dato directo (comprobado). Esto cubre del todo la
  regla de cada elemento.

  **Composición, también exhaustiva en un alcance finito**: `test_dos_biestables_exhaustivo`
  cubre todos los circuitos de dos biestables:
  - DFF, TFF, JKFF o DLATCH cada uno, con los dos flancos y reloj común;
  - cada pin de dato a `a`, a NOT(`a`) o al otro biestable: 1296 circuitos;
  - sus 4 estados iniciales y todas las historias de dos pasos (64).

  En total son 331 776 historias frente al modelo. Recuento de salidas:

  | Caso | Recuento |
  |---|---|
  | Exactas sin carrera | 515 008 |
  | 0/1 posibles tras carrera | 80 416 |
  | X tras carrera | 68 128 |

  - 0 errores del editor sin carrera y 0 lazos que oscilen con estado conocido;
  - ninguna historia queda sin comprobar. Si un lazo oscila solo en algunas posibilidades,
    en esas los latches abiertos pueden valer cualquier cosa (sólido) y cuenta como carrera.

  Al construirla salieron dos defectos **del modelo de la prueba**, no del editor:
  - un latch que se cierra mientras otro de su cono se abre no se trataba como carrera;
  - los lazos a través de varios latches se resolvían con iteración síncrona, que oscila
    donde el editor (suceso a suceso) se asienta en un punto fijo.

  Ahora un lazo de latches en transitorio admite cualquiera de sus puntos fijos (enumerados),
  y solo oscila seguro si no tiene ninguno. Pasa con el motor anterior también: el defecto
  antiguo (un valor posible dado como seguro) solo lo detecta la prueba exacta del biestable
  aislado. Lo que sigue siendo por muestreo: circuitos de más de tres biestables, con más
  puertas o historias de tres biestables de más de dos pasos (`test_secuencial_con_carreras_y_lazos`).

  Lo que **no** se afirma:
  - que la X sea mínima: tras una carrera el editor puede dar X donde el modelo da un
    valor, por pesimismo puerta a puerta;
  - sobre circuitos con retardos, solo lo que dice el apartado «Carreras con retardo no
    nulo» de abajo (DL-5/DL-8b tienen además sus propias pruebas);
  - nada fuera de los diseños sorteados (hasta 3 datos, 3 biestables, 5 puertas y 1 latch).

  Al arrancar, en t = 0 todas las puertas se evalúan a la vez con los valores iniciales (las
  salidas de puerta en U). Un lazo que oscila con un latch transparente tiene entonces dos
  desenlaces declarados:
  - si el valor inicial del latch recorre el lazo, oscila: `INVALID_CYCLE`;
  - si una puerta del lazo aún en U lo cubre, el latch queda en U.

  Nunca da un 0/1 inventado. En las 24 semillas salen los dos desenlaces (2 con error y 1 en
  U). **Corregido el 2026-12-05**: antes que el lazo se quedara en U o diera error dependía
  del orden de los ids de las puertas, porque una reevaluación anulaba un valor del arranque
  aún en la cola. Ahora lo del arranque está comprometido (clave de ciclo propia). Lo comprueba
  `test_dl10_carreras_retardos.py::test_lazo_que_oscila_al_arrancar_no_depende_del_orden`
  con los dos órdenes; con el motor anterior da U en uno y error en el otro (comprobado).
- **Tres biestables, exhaustivo en un alcance finito y fuera de pytest**
  (`tests/herramientas/enumeracion_tres_biestables.py`):
  - tres elementos DFF/TFF/JKFF/DLATCH, asc/desc, con reloj común;
  - cada pin de dato a `a`, a NOT(`a`) o a uno de los otros dos;
  - un circuito por clase de permutación: 29 848 de 175 616;
  - sus 8 estados iniciales y las 16 transiciones de un paso de (`a`, reloj).

  Se aplican las mismas afirmaciones que con dos biestables. Comandos, sobre el motor final
  (commit `3ae4896`, con la retirada en el mismo ciclo, la regla de lo comprometido y la
  clave de ciclo del arranque):
  `PYTHONPATH=src QT_QPA_PLATFORM=offscreen python tests/herramientas/enumeracion_tres_biestables.py 4 1`
  (**salida 0** en 1374 s) y `… enumeracion_tres_biestables.py 4 2` (**salida 0** en 6276 s).
  Ninguno da contraejemplos.

  | Caso | Un paso | Dos pasos |
  |---|---|---|
  | Historias | 3 820 544 | 15 282 176 |
  | Exactas sin carrera | 9 933 312 | 34 337 568 |
  | 0/1 posibles tras carrera | 1 031 016 | 7 683 024 |
  | X tras carrera | 485 928 | 3 772 848 |
  | Errores del editor tras carrera (admitidos) | 3 792 | 17 696 |
  | Lazos sin punto fijo con estado conocido | 0 | 0 |
  | X con un solo valor en el modelo (`x_un_valor`, X pesimista) | 0 | 0 |

  **X pesimista** (medido el 2026-12-06, con el modelo corregido de abajo; un paso en 1316 s,
  dos pasos en 5263 s con la herramienta reanudable `… 4 2 registro.jsonl`, salida 0 las
  dos). Ninguna X del editor cae donde el modelo de conjuntos admite un solo valor. Con dos
  biestables (`test_dos_biestables_exhaustivo`) también 0 de 68 192. Los demás recuentos no
  cambian.

  **Defecto del modelo de referencia encontrado al medirlo (corregido).** La primera medición
  dio 384 X «pesimistas» con dos biestables, todas en cadenas de latches que se cierran a la
  vez. Ejemplo: L1 = latch(`a`) y L2 = latch(L1), con (`a`, reloj) de (0, 1) a (1, 0). L1 se
  cierra en carrera y L2 se cierra con el dato tomado de L1, así que con desfase L2 puede
  valer 1. El modelo daba L2 = {0} porque calculaba «qué cambia en el paso» antes de cerrar
  los latches. Ahora el cierre se itera hasta un punto fijo (`_paso_modelo`). Regresión:
  `test_modelo_cadena_de_latches_que_se_cierran_a_la_vez` (2 órdenes de creación), que falla
  con el modelo anterior en los dos. El defecto hacía el modelo más estricto, no más
  permisivo, así que no ocultaba fallos de solidez del editor.

  Límite de esta medida: el modelo de conjuntos sobreaproxima (todos los órdenes, cada
  biestable por separado, sin correlaciones). «0 X pesimistas» significa que donde el
  editor da X el modelo admite 0 y 1. No prueba que los dos valores se alcancen a la vez en
  un mismo circuito físico.

  Diferencia con las ejecuciones anteriores (commit `3064e22`: 1 042 900 / 7 737 392 0/1 tras
  carrera, 485 132 / 3 770 224 X, 96 / 448 errores). Hay más errores tras carrera. Los
  ejemplos examinados son latches transparentes al arrancar que se alimentan entre sí con
  estados iniciales distintos y sin punto fijo con retardo cero, p. ej.
  `(DLATCH desc ← 2º, DLATCH desc ← 1º, JKFF asc)` con inicial (0, 1, 0). Antes se asentaban
  en un 0/1 que dependía del orden de la cola; ahora dan `INVALID_CYCLE`. Es el efecto
  buscado con la clave de ciclo propia del arranque. El modelo de conjuntos marca esas
  historias como carrera, así que el error se admite. No se han examinado una a una las
  3 792 / 17 696.

  Control con mutaciones
  del motor (300 circuitos al azar):
  - un latch que no copia D al abrirse: detectado;
  - un flanco que ve solo el valor actual del dato, o que ignora un dato que cambia después
    del reloj en el mismo instante: **no** detectado, porque el valor resultante es uno de
    los posibles del modelo de conjuntos.

  Esos dos defectos los detectan la prueba exacta del biestable aislado y la de carreras con
  retardo (abajo). Esta enumeración prueba solidez y exactitud sin carrera, no la X mínima.
- **Carreras con retardo no nulo** (`tests/test_dl10_carreras_retardos.py`). Son los mismos
  1296 circuitos de dos biestables, ahora con un retardo entero de 1 a 3 en la NOT y en cada
  biestable (`set_delay`). Pasan por el puente al motor de eventos con estímulos de `a` y del
  reloj en instantes enteros. Se compara la forma de onda **entera** de las cinco redes,
  instante a instante hasta t = 40, con un modelo de referencia escrito en la prueba:
  - no usa cola ni ciclos delta: aplica a la vez todo lo que madura en un instante;
  - lo escribe a partir del modelo declarado: NOT inercial, biestable que programa en t + d,
    flanco con el dato de antes y el de ahora si cambia en ese instante, latch que se cierra
    con D cambiando → X, completaciones de X/U.

  Resultado: 6 semillas × 700 muestras = 4200 casos, todas iguales. En 2170 un dato cambia
  en el mismo instante que el reloj (carrera con retardo) y en 1227 sale X o U tras el
  arranque. Hay además un caso a mano: DFF → DFF con el flanco justo cuando llega Q1 da X, y
  un instante después da 1.

  Tres mutaciones del motor, probadas a mano y deshechas, hacen fallar la prueba:
  - el flanco ve solo el valor actual del dato;
  - el cierre del latch ignora el cambio simultáneo de D;
  - el flanco usa el Q visible en vez del último programado.

  Esta última dejó ver que el docstring de `_biestable` decía «Q de este instante» cuando el
  motor usa el Q interno (el último valor programado). Se ha corregido el docstring, no el
  comportamiento.

  **Ampliación (quinta vuelta, segunda tanda)**. El mismo modelo, generalizado a n
  biestables:
  - `test_retardos_asimetricos_transporte_y_fracciones`: 6 × 500 muestras de dos
    biestables con tplh ≠ tphl (de 1 a 3 cada uno; hacia X/U, el menor), la NOT inercial o
    de transporte, y los instantes y retardos del motor divididos por 1, 2 o 4 (fracciones
    exactas en `Decimal`; el modelo sigue en enteros);
  - `test_tres_biestables_con_retardo`: 4 × 400 muestras de los 29 848 circuitos canónicos
    de tres biestables, con lo mismo;
  - `test_las_muestras_ampliadas_no_son_vacias`: 4600 casos en total, 1600 de tres
    biestables, con recuentos mínimos de carreras, X, retardos asimétricos, transporte y
    fracciones.

  **Defecto del motor encontrado así (corregido).** Con tplh ≠ tphl, un biestable que se
  reevaluaba dos veces en el mismo ciclo delta dejaba un impulso que dependía del orden de la
  cola. Ejemplo: un latch se abre a la vez que D baja, con tplh = 2 y tphl = 3. Si iba
  primero el reloj, programaba el 1 viejo en t + 2 y el 0 en t + 3, y «anular desde t + 3»
  no quitaba el primero. Ahora lo que un biestable programó en el mismo ciclo delta se retira
  al reevaluarlo (`Simulador._prog_ciclo`, `_anular_seqs`). Con retardos iguales o nulos el
  resultado no cambia, porque el segundo cambio ya anulaba el primero. La regresión
  `test_latch_que_se_abre_con_d_cambiando_y_retardos_asimetricos` (dos órdenes de la cola)
  falla con el motor anterior en uno de los dos (comprobado).

  **El mismo defecto en las puertas de transporte (DL-5), corregido.** Una AND de
  transporte con tplh = 1 y tphl = 3, con x subiendo y y bajando en el mismo instante (la
  salida sigue en 0), daba un impulso de 1 solo si la cola procesaba antes x. Se ha
  comprobado con los dos órdenes. Ahora la puerta de transporte también retira lo que
  programó en el mismo ciclo delta, como en VHDL. La regresión
  `test_dl5_motor.py::test_transporte_con_entradas_simultaneas_no_depende_del_orden` falla
  con el motor anterior. Fila DL5-05 actualizada.

  **Retardos nulos mezclados y ventana (quinta vuelta, tercera tanda).** El modelo de
  referencia se ha reescrito por **niveles delta**: el nivel 0 trae estímulos y lo que
  llega de antes, lo de retardo 0 va al nivel siguiente, y en cada nivel se aplica todo a la
  vez y después se evalúa una vez, como en VHDL. Cubre además la NOT de **ventana**
  (puntos de control en +tcd y +tpd) y la oscilación de un lazo de retardo cero
  (↔ `INVALID_CYCLE`). Con él, las pruebas anteriores siguen pasando y se añaden:
  - `test_retardos_nulos_mezclados_y_ventana`: 8 × 400 muestras;
    - cada retardo de 0 a 3, el 0 con más peso;
    - la NOT inercial, de transporte o de ventana (tcd de 0 a tpd);
    - dos o tres biestables, con escala 1, 2 o 4;
  - `test_retardos_nulos_y_ventana_no_son_vacios`: recuentos mínimos de nulos, ventana,
    transporte, tres biestables, carreras, X y oscilaciones.

  Con una mutación de la ventana (los dos puntos de control en tpd) falla 1 de las 8
  semillas: la detecta, con poco margen.

  **Ventana, exhaustiva en un alcance finito** (`tests/herramientas/enumeracion_ventana.py`,
  fuera de pytest). Alcance:
  - los 1296 circuitos de dos biestables con sus 4 estados iniciales;
  - la NOT de ventana con tpd ∈ {0, 1, 2} y tcd ∈ {0, …, tpd}. El modelo solo usa
    tpd = max(tplh, tphl), así que esto cubre también los pares asimétricos de máximo ≤ 2;
  - cada biestable con retardo simétrico ∈ {0, 1, 2};
  - todas las historias con el valor inicial de (`a`, reloj) y sus valores en dos instantes
    consecutivos (64).

  Comando: `PYTHONPATH=src QT_QPA_PLATFORM=offscreen python tests/herramientas/enumeracion_ventana.py 4`
  sobre `6851e26`: **salida 0** en 2034 s. De 17 915 904 simulaciones, 17 914 560 tienen la
  forma de onda entera igual al modelo y en 1344 oscilan los dos. Ningún contraejemplo. Hay
  4 073 520 con X o U tras el inicio, 7 759 688 con un dato que cambia en el mismo instante
  que su reloj y 11 279 040 con algún retardo 0.

  Mutaciones del motor, sobre 33 circuitos (uno de cada 40); las tres se detectan en el
  primero:
  - estable solo si lleva **más** de tpd;
  - la ventana nunca da X;
  - sin el punto de control en tcd.

  No cubre retardos > 2, más de dos instantes de estímulo, tres biestables con ventana (solo
  muestras) ni la NOT inercial o de transporte (muestras).

  **Tercer defecto del motor encontrado así (corregido).** Un biestable reevaluado en un
  instante podía anular su propio cambio que maduraba **en ese mismo ciclo delta**, si la
  cola aún no lo había sacado. Pasaba con «anular desde t», con t = ahora por un retardo 0.
  Ejemplo: JK1 con J = K = a, tplh = 3 y tphl = 0, conmuta en t = 23 y el 1 madura en 26.
  En 26 sube el reloj a la vez que baja `a`; JK1 da X con retardo 0 y borraba ese 1. Así
  JK0, con K = Q1, no veía la carrera, y con el otro orden de la cola sí. Ahora lo que
  madura en el ciclo en proceso está comprometido y no se anula (`Simulador._anular`).
  La regresión `test_lo_que_madura_en_el_ciclo_en_proceso_no_se_anula` falla con el motor
  anterior (comprobado).

  Lo que **no** prueba:
  - que la semántica declarada (X ante setup/hold de ancho cero) sea la física: el modelo la
    comparte;
  - puertas de varias entradas con retardo dentro de estos circuitos (la única es una NOT;
    DL-5 tiene sus pruebas y la regresión de transporte);
  - más de tres biestables con retardo;
  - todos los estímulos y retardos: es un muestreo con semillas fijas, no una enumeración.
- **Defecto del motor encontrado así (corregido).** Con un dato que cambia en el mismo
  instante que el flanco, el editor daba un valor seguro que dependía del orden de la cola.
  Ejemplo: T 1→0 en el flanco daba «se queda». Ahora numera los ciclos delta y prueba las dos
  posibilidades. Las regresiones de `test_dl8b_secuencial.py` fallan con el motor anterior
  (comprobado: 8 fallos). El diferencial de conjuntos **no** lo habría detectado solo, porque
  el valor antiguo era uno de los posibles: lo encontró la comparación exacta de la primera
  versión de la prueba.
- **Cambio de muestreo en una prueba DL-8b.** El cambio del motor altera cuántas veces se
  sortea un retardo, y eso destapó un caso límite en
  `test_dl8b_sta_robustez.py::test_retardo_distinto_en_cada_suceso_contra_el_motor_de_eventos`:
  - el biestable tenía el reloj desfasado 2 y un retardo de 3, con T/2 = 5;
  - la prueba leía en t + T/2 − 0,01 sin sumar el desfase de su reloj.

  Ahora lee justo antes del flanco siguiente de su propio reloj. Pasa con el motor anterior y
  con el nuevo, y la parte «fuera de rango» sigue distinguiendo.
- **Reloj global**: la especificación lo deja abierto («may be interpreted differently by the
  various algorithms»). Ya no se elige en silencio: por defecto, error. La interpretación
  (DFF ascendente con reloj nuevo) solo se aplica si se pide, y se avisa. Sigue siendo una
  elección, no algo demostrable; lo que sí se comprueba es que no se aplica sin pedirla.
- Imagen: la reconstrucción usa las marcas `data-*` para saber qué pin es cada círculo; se
  comprueba que el dibujo respeta la geometría del lienzo, no que la geometría sea legible.
  El PNG se comprueba en puntos (centros de tramo y fondo), no píxel a píxel contra otro
  rasterizador.
- Informes: el LaTeX compila con TeX Live 2023 (7 informes). **Defecto encontrado al
  compilar:** «canónica» y «mínima» iban en `\mathrm{…}`, que es modo matemático; las letras
  acentuadas se perdían en silencio («Missing character» en el `.log`) y los espacios
  también. Ahora van en `\text{…}` y la prueba exige un `.log` sin caracteres perdidos. Del PDF los extractores de texto no
  recuperan los paréntesis ni «×» de la fuente Inter que incrusta Qt; rasterizado se ven
  bien (revisado a ojo una vez, no en una prueba).
- Hostiles: mutaciones aleatorias con semilla fija, no un *fuzzer* guiado por cobertura.

## 4. Pendiente (DL-10)

- Que la CI ejecute lo mismo: `digital.yml` instala Yosys/ABC y TeX Live, compila Espresso
  del commit fijado y exige las cuatro herramientas. No ha arrancado (facturación de la
  cuenta). Lo de §1 es local.
- CI: el pipeline no arranca (facturación de la cuenta).
  Comprobado de nuevo el 2026-12-06 en la ejecución de `3ae4896`: Ubuntu y Windows no
  arrancan por facturación; macOS se cancela («The configuration 'macos-14-arm64-us-xl' is
  not supported»). No hay ningún ordenador del usuario conectado a la sesión
  (`list_computer_folders` vacío). **Windows y macOS: no verificados.**
- No demostrable con pruebas, y así queda declarado:
  - que la X (y la U) del editor y del motor coincidan con el circuito físico. Las
    referencias comparten la semántica declarada. Lo demostrado: sin carrera, valor exacto;
    tras una carrera, todo 0/1 del editor es posible en el modelo de conjuntos, y toda X
    del editor cae donde ese modelo admite 0 y 1 (0 X pesimistas con dos y tres biestables,
    retardo 0). No se demuestra que la X sea la mínima físicamente, porque el modelo pierde
    las correlaciones entre biestables;
  - circuitos de cualquier tamaño e historias de cualquier longitud. Lo exhaustivo llega a
    tres biestables con dos pasos (retardo 0) y a dos biestables con ventana, retardos ≤ 2
    y dos instantes de estímulo; el resto son muestras.

## 5. Suite amplia

Orden de `digital.yml` con `QT_QPA_PLATFORM=offscreen PYTHONPATH=src -o addopts="" -n 4`
(local; no es CI):

- Primera pasada del cierre: 1 failed, 3436 passed. El fallo era real:
  `test_paquete_digital_puro_y_sin_float` encontró el literal `60.0` en
  `application/digital_externos.py` (antes `domain/digital/formatos/externos.py`; se movió en DL-12 porque el dominio no puede lanzar procesos ni tocar ficheros, `test_architecture.py`), y el dominio digital no usa float. Ahora el plazo es el entero 60.
- Segunda pasada, tras el arreglo (`ee3a9f5`): **3437 passed, 3 skipped, 10 xfailed, 1 warning**
  en 1280 s.
  - Los 3 skipped son las herramientas externas no instaladas (no verificado, §3).
  - Los 10 xfailed son las discrepancias catalogadas.
  - El aviso es el desbordamiento esperado de `numpy` al convertir a float16 en
    `test_dl6_ieee754.py`.
- Tercera vuelta (tras el cambio del motor, el reloj global y la prueba de LaTeX):
  **3476 passed, 4 skipped, 10 xfailed, 1 warning** en 1740 s.
  - Los 4 skipped son ABC, Yosys, Espresso y `pdflatex`, que no están instalados: no
    verificado (§3).
  - Antes de corregir la lectura de `test_dl8b_sta_robustez` hubo un fallo, explicado en §3.
- Cuarta vuelta, con las herramientas reales exigidas
  (`ACADEMICCORE_EXIGIR_EXTERNOS=abc,yosys,espresso,pdflatex`, Espresso y sus ejemplos por
  variable de entorno): **3487 passed, 0 skipped, 10 xfailed, 1 warning** en 1750 s.
  - Es la lista de `digital.yml` con el mismo entorno que exige el trabajo de Linux, pero
    **en local, no en CI**.
  - Los trabajos de CI de esta rama no arrancan: la anotación de GitHub dice «recent account
    payments have failed or your spending limit needs to be increased». Windows y macOS no
    se han probado.
- **CI local** (`python tools/ci_local.py --ca /root/.ccr/ca-bundle.crt`). Ejecuta el
  trabajo de Linux de `digital.yml` tal cual: sus pasos `run`, su `env`, `GITHUB_ENV` y su
  límite de tiempo, en un contenedor `ubuntu:24.04` limpio, con Python 3.12 y un
  `git archive` del commit.

  Diferencias declaradas con GitHub:
  - la imagen es la de Docker Hub, no la del runner;
  - el Python 3.12 es el de Ubuntu, no el de `setup-python`;
  - la red pasa por el proxy del entorno.

  Ejecuciones:
  1. Commit `db10c09`: **tiempo agotado** (45 min) al 82 %, con 2 fallos de DL-6 (oráculo de
     NaN que dependía del compilador de CPython, corregido: ver la matriz de DL-6). Se sube
     `timeout-minutes` a 120.
  2. Commit `13d82da`: **trabajo terminado sin fallos, código 0**. Pytest: **3495 passed,
     0 skipped, 10 xfailed** en 2782 s, con ABC, Yosys, Espresso y `pdflatex` instalados y
     exigidos por el propio workflow.

  No cubre Windows ni macOS: no hay máquina de esos sistemas en este entorno, y la CI de
  GitHub no arranca (facturación).
  3. Commit `948a36f` (con las pruebas exhaustivas de dos biestables y el oráculo de NaN de
     DL-6 corregido): **trabajo terminado sin fallos, código 0**. Pytest: **3499 passed,
     0 skipped, 10 xfailed** en 2834 s.
  4. Commit `71b1d20` (tres biestables con dos pasos, carreras con retardo ampliadas y la
     corrección del motor por ciclo delta): **trabajo terminado sin fallos, código 0**.
     Pytest: **3520 passed, 0 skipped, 10 xfailed** en 2783 s.
  5. Commit `80614d2` (motor final: retirada en el mismo ciclo, regla de lo comprometido,
     clave de ciclo del arranque, transporte de DL-5; retardos nulos y ventana en el modelo):
     **trabajo terminado sin fallos, código 0**. Pytest: **3535 passed, 0 skipped,
     10 xfailed** en 3170 s. La comprobación previa de la CI no se ejecutó (Docker estaba
     parado); se relanzó al arrancarlo.
