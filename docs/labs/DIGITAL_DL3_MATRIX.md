# Diseño Digital, fase DL-3 (editor avanzado): matriz de trazabilidad

Fecha: 2026-11-28. Rama: `claude/determined-goldberg-40feca`.
Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Deshacer/rehacer, zoom, selección múltiple,
copiar/pegar, buses, etiquetas, salidas, símbolos ANSI/IEC, DRC en vivo, galería. Cubre R1».
Detalle en §6.1–§6.5. El núcleo de lienzo compartido (`ui/canvas/`) ya lo había construido
`CIRCUITS_LAB` CI-4; según la decisión D19, DL-3 lo **importa** como segundo cliente y no
lo duplica (§23.4).

**Estado: DL-3 hecha en su alcance, no certificada (sin CI de GitHub).** Quedan fuera porque
son de otras fases: subcircuitos, biblioteca de bloques y «entrar y salir» de un bloque
(DL-9, que lista «subcircuitos»), MUX/decodificador/ALU/7 segmentos como bloques (DL-9),
exportar a PNG/SVG/PDF e imprimir (§14, DL-10), estados `X/Z` en el modo en vivo y
animación de la propagación (DL-5/DL-7), biestables y contadores en la galería (DL-8).

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl3_esquema.py -q -p no:cacheprovider` | 42 passed |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl3_ui_editor.py -q -p no:cacheprovider` | 40 passed |
| `QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1920x1080x24" python -m pytest tests/test_dl3_ui_editor.py tests/test_digital_editor.py tests/test_dl4_ui_comprobacion.py tests/test_dl2_ui_karnaugh.py tests/test_dl0_ui_tabla.py tests/test_dl1_ui_algebra.py tests/test_single_primary.py` (servidor X real virtual, plugin `xcb`; hizo falta instalar en el contenedor `libxkbcommon-x11-0` y las `libxcb-*` de Qt) | 115 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider -rx` | 106 passed, 1 xfailed (W17-P10-C) |
| `ruff check` sobre los ficheros nuevos y tocados | sin hallazgos |
| Mutaciones manuales | 11 de 11 detectadas en la primera tanda (tras reforzar 3 pruebas) y 9 de 9 en la segunda (tras reforzar 1), §3 |
| Regresión dirigida, 59 ficheros (DL-0 a DL-4, F8-Q, E0, arquitectura, contrato del lienzo, editor de esquemas, tema y contraste, UX/UI; `-n 4`, offscreen) | primera tanda 2206 passed, 1 xfailed; tras el cierre de §4: **2221 passed, 1 xfailed, 0 failed** |

No se ha ejecutado la suite completa ni la CI de GitHub.

## 2. Matriz

| Id | Elemento (§) | Implementación | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| DL3-01 | Núcleo de lienzo como cliente (§6.1, D19) | `ui/digital_geometria.py` `DocumentoDigital` (protocolo `CanvasDoc`); el editor usa `Viewport`, `Selection`, `SnapshotStack`, `SpatialIndex`, `orthogonal`, `MiniMap`, `get_style` | `test_el_documento_digital_cumple_el_contrato_del_nucleo`; `tests/test_canvas_contract.py` sigue pasando | contrato común del núcleo | hecho; no se ha copiado código del núcleo |
| DL3-02 | Salidas explícitas y constantes 0/1 (§6.2 «Elementos») | `OUTPUT`, `CONST0/1` en `drc.py`, `circuit_expr.py`, `testability.py`, `testbench.py`; `DigitalDesign.add_output/add_const` | `test_salidas_y_constantes_en_la_comprobacion_y_la_atpg`, galería | F8-Q frente a oráculos aritméticos | hecho; LED y display de 7 segmentos como dibujo propio: no (la salida se dibuja como sonda con su valor) |
| DL3-03 | Buses `A[3:0]` con división y unión (§6.2 «Cableado») | `domain/digital/esquema.py`: `INPUT`/`OUTPUT` con `width`, `SPLIT` (`split.k`), `JOIN`; aplanado bit a bit (`id_k`) | `test_bus_separador_union_etiquetas_y_constantes`, `test_metamorfico_…` (60 circuitos), `test_aplanado_frente_al_oraculo_independiente_del_esquema` (250 esquemas aleatorios, 14 712 vectores), `test_exhaustivo_todas_las_permutaciones_de_bits_…` (32), galería | metamórfica; **oráculo independiente** que evalúa el esquema sin aplanarlo (buses, separadores, uniones, etiquetas, constantes, giros, notas) frente a aplanado + F8-Q y `evaluar`; **enumeración completa** de las permutaciones de bits de buses de 2 a 4 bits | hecho; no hay puertas «bit a bit» sobre buses (un bus en un pin de un bit es DRC-08) |
| DL3-04 | Etiquetas de red que conectan sin cable (§6.2) | `LABEL` con `net`: la que tiene cable en su pin es la fuente | mismas pruebas; `mux4` | metamórfica (etiquetas en cables aleatorios) | hecho |
| DL3-05 | Notas de texto, giro y volteo (§6.2) | `NOTE`; `rot` 0/90/180/270 y `flip` (solo dibujo) | `test_giros_y_volteos_dejan_los_pines_en_el_borde_de_la_caja` (9 tipos × 4 giros × 2) | — | hecho |
| DL3-06 | Formato `digital-design/2` compatible | `to_json` guarda `/1` si el diseño no usa nada de DL-3; `from_json` lee los dos y revalida todo | `test_json_v1_sigue_siendo_v1_y_v2_ida_y_vuelta` (6 ficheros corruptos rechazados) | — | hecho. **Defecto encontrado y corregido**: un fichero con dos cables al mismo pin hacía fallar `from_json` con `ValueError` en vez de un error claro; ahora se rechaza («dos cables llegan al pin…») |
| DL3-07 | Deshacer/rehacer ilimitado con etiqueta (§6.2 «Edición») | `SnapshotStack` del núcleo (200 pasos) sobre `DigitalDesign.snapshot()`; cada operación es un paso y un fallo restaura el último estado | `test_deshacer_y_rehacer_…`, `test_mover_arrastrando_es_un_solo_paso` | — | hecho; «ilimitado» se acota a 200 pasos (tope del núcleo configurable) |
| DL3-08 | Selección múltiple: marco, Mayús+clic, Ctrl+A | `Selection.marquee` del núcleo con el índice espacial | `test_marco_mayus_clic_y_ctrl_a` | — | hecho |
| DL3-09 | Copiar/cortar/pegar | `DigitalDesign.fragment/paste` (`digital-fragment/1` en el portapapeles, ids nuevos, cables internos, todo o nada) | `test_copiar_y_pegar_…`, `test_copiar_cortar_pegar` | — | hecho |
| DL3-10 | Alinear, distribuir, mover con teclado, ajustar a rejilla | `align`, `distribute`, `move_many`; las posiciones son enteras (siempre en la rejilla) | `test_alinear_distribuir_y_mover_varios`, prueba de teclado | — | hecho |
| DL3-11 | Cables ortogonales, uniones visibles, resaltado de la red, reconectar arrastrando (§6.2) | `orthogonal` del núcleo; `uniones`; red bajo el ratón; arrastre del extremo de un cable | `test_uniones_…`, `test_reconectar_arrastrando_el_extremo`, `test_cable_desde_un_bit_de_un_separador` | — | hecho; el «enrutado automático» es el codo ortogonal del núcleo, **sin evitar obstáculos** |
| DL3-12 | Zoom, desplazamiento, encajar, minimapa, rejilla opcional, tema (§6.2 «Vista») | `Viewport` (rueda, `+/-`, botón central o espacio + arrastre, `F`), `MiniMap` con clic para recentrar, colores de la paleta y `current_tokens()` | `test_zoom_encajar_y_clics_tras_el_zoom`, `test_minimapa_aparece_y_recentra`; contraste y «sin hex» de CI-16 siguen pasando | — | hecho |
| DL3-13 | Símbolos IEC 60617 y ANSI/IEEE alternables, burbujas (§6.2 «Símbolos») | `_paint_gate`: rectángulo con `&`, `≥1`, `=1`, `1` o forma distintiva | `test_estilos_iec_y_ansi_pintan`; **comprobación por píxeles** de la forma: esquina curva y fondo recto de la AND, fondo cóncavo de OR/NOR/XOR/XNOR con el pin hasta la curva, segunda curva de la XOR, triángulo de la NOT, burbuja solo en las negadas (ambos estilos) | revisión visual de láminas y de la página completa (Xvfb, a escala 1× y 2×) | hecho. **Defecto encontrado en la revisión visual y corregido**: en ANSI los pines de OR/NOR/XOR/XNOR no llegaban a la curva cóncava. «Entradas invertidas en la puerta»: no |
| DL3-14 | DRC en vivo con posición, gravedad y arreglo (§6.4) | `DigitalDesign.drc()` = reglas del aplanado (DRC-03/04/07/08/11/12) + `check_design`; borde de color en el lienzo y lista lateral; doble clic lleva al elemento; botón «Arreglar» | `test_reglas_del_esquema` (15 casos), `test_drc_en_vivo_y_arreglo`, `test_arreglos_conservan_la_funcion` | equivalencia por tabla antes y después de cada arreglo | hecho. Arreglos solo donde la función no cambia: DRC-02b (borrar), DRC-09 en AND/OR/NAND/NOR, DRC-10 constante → `CONST`. DRC-02 y DRC-08 pasan a aplicarse (antes «no aplicables»). Nuevas: DRC-10 «recibe una constante», DRC-12 etiquetas |
| DL3-15 | Ayudas: autocompletado de puertas, vista en árbol, buscar por nombre (§6.2) | `QCompleter` sobre `ALIAS` (`/` lo enfoca), árbol por tipos con filtro | `test_arbol_busqueda_y_autocompletado` | — | hecho |
| DL3-16 | Teclado y uso solo con teclado (§6.5, §16) | atajos `V W I Q A O N X L T`, `Supr`, `Ctrl+Z/Y/C/X/V/A`, `F`, `+/-`, flechas, `R`, `M`, `Esc`; cursor de rejilla + `Intro`; `Tab` recorre; cable con `Intro` + número de pin; `F2` renombrar | `test_solo_con_teclado_se_construye_y_cablea` | — | hecho; diálogos de propiedades probados con respuestas fijas (`test_dialogos_de_propiedades`) |
| DL3-17 | Entradas interactivas, modo en vivo (§6.2, §7.3) | `DigitalDesign.evaluar` (evaluación combinacional por las expresiones), clic en una entrada cambia su valor, colores 0/1 y valor hexadecimal en los buses | `test_modo_en_vivo`, `test_modo_en_vivo_coincide_con_el_oraculo` (3 ejemplos × 30 valores) | oráculo aritmético | hecho para 0/1 sin tiempo; `X/Z`, pulsador temporizado y animación: DL-5/DL-7 |
| DL3-18 | Galería de circuitos de libro (§6.2 «Ejemplos») | `application/digital_galeria.py`: semisumador, sumador completo, MUX 2:1 y 4:1, decodificador 2:4, comparador de 2 bits, sumador de 4 bits, binario a Gray, paridad | `test_galeria_simulada_con_f8q_frente_al_oraculo_aritmetico` (9 ejemplos, todas las combinaciones: 652 vectores) | **oráculos aritméticos** en Python, simulación con F8-Q | hecho; biestable y contador (DL-8), ALU de 4 bits (DL-9): no |
| DL3-19 | Escala ≥ 5 000 elementos (§6.3) | `MAX_ELEMENTS = 5000`; pintar solo lo visible (`SpatialIndex.query` sobre la caja visible), rutas cacheadas al cambiar, no al pintar | `test_cinco_mil_elementos_se_pintan_por_culling` | — | hecho. Optimizado tras la primera entrega: aplanado una sola vez por cambio, geometría incremental al arrastrar y, por encima de 500 elementos, DRC en vivo aplazado 250 ms tras la última edición (leer los hallazgos nunca da un resultado atrasado: los calcula). Medido en este contenedor (offscreen, 4 986 elementos): edición 0,52 s → **0,043 s** (0,079 s sin aplazar), DRC aplazado 0,04 s, paso de arrastre 0,7 ms, pintar 0,02–0,4 s, cargar 0,05 s. Pruebas: `test_drc_diferido_…`, `test_arrastre_incremental_igual_que_recalcular_todo`. El motor sigue en 1 024 redes: `build()` lo explica |
| DL3-20 | Sondas del analizador | `DigitalDesign._sondas`: un diseño que cabe se sondea igual que antes; si no, entradas y salidas siempre | `test_sondas_limitadas_y_diseno_pequeno_igual_que_antes` | — | hecho. **Defecto anterior corregido**: con más de 32 elementos `build()` fallaba con `PROBE_LIMIT` (el editor sondeaba todo y el motor admite 32) |
| DL3-21 | Regla 11 | esquemas oficiales dibujados con la API del editor y lo nuevo de DL-3, aplanados y simulados con F8-Q | `test_dl3_esquema_oficial_dibujado_con_buses_etiquetas_y_constantes` (3) | tabla oficial impresa | 3 casos `-DL3` (T04-P6A, T04-P1A, T05-P1C): **coinciden fila a fila**. Catálogo: 76 en el alcance, 75 coinciden, 1 discrepa (W17-P10-C, sin cambios) |

## 3. Mutaciones

Script temporal no versionado: cada mutación se aplica, se ejecutan `test_dl3_esquema.py` y
`test_dl3_ui_editor.py`, y se restaura.

| Mutación | Detectada |
|---|---|
| Separador: bit k leído al revés | sí |
| Etiqueta: lee cualquier red, no la de su nombre | sí |
| Bus en un pin de un bit: se acepta | sí |
| Bits de una entrada de bus: periodo sin doblar | sí |
| DRC-02 desactivada | sí |
| Salidas explícitas ignoradas en las expresiones | sí |
| Pegar: no renombra el origen de los cables | sí (tras reforzar la prueba: antes sobrevivía) |
| Editor: un fallo a medias no restaura el estado | sí (tras reforzar la prueba: antes sobrevivía) |
| Arreglo de DRC-09: pierde una entrada | sí (tras reforzar la prueba: antes sobrevivía) |
| Geometría: giro de 180° mal | sí |
| Banco: la salida explícita no lee su fuente | sí |

Segunda tanda (cierre de §4), mismo procedimiento:

| Mutación | Detectada |
|---|---|
| ANSI: la AND con la forma de la OR | sí (tras añadir la comprobación del fondo recto: antes sobrevivía) |
| ANSI: todo dibujado como IEC | sí |
| ANSI: el pin no llega a la curva cóncava | sí |
| ANSI: XOR sin la segunda curva | sí |
| Arrastre: no recalcula los cables | sí |
| DRC aplazado: leer los hallazgos no lo calcula | sí |
| Diálogo de entrada: estímulo y anchura en dos pasos | sí |
| Unión: bits en orden inverso | sí |
| Salida de bus: bits al revés | sí |

## 4. Lo que no está demostrado

Estado tras el cierre del 2026-11-28 (lo que era §4 en la primera entrega):

| Punto | Antes | Ahora |
|---|---|---|
| UI fuera de offscreen | solo offscreen | **Xvfb con `xcb`** (servidor X real, virtual): 115 pruebas de interfaz pasan; capturas a escala 1× y 2× revisadas a mano. **Sigue sin probarse** en Windows, macOS y en una pantalla física (no hay ninguno de esos equipos en esta sesión) |
| Forma de los símbolos ANSI | solo «pinta sin error» | comprobada por píxeles (§2, DL3-13) y revisada a mano; un defecto corregido. No se compara con una imagen de la norma: las pruebas fijan los rasgos que distinguen cada forma |
| Rendimiento | edición ≈ 0,47 s a 5 000 elementos | 0,043 s (DL3-19). Sigue siendo una medida en este contenedor, no en un equipo del usuario |
| Aplanado | casos nombrados, 60 aleatorios, galería | + oráculo independiente (250 esquemas, 14 712 vectores) + enumeración completa de las permutaciones de buses de 2 a 4 bits. **Sigue sin prueba formal** para esquemas arbitrarios |
| Diálogos | sin prueba | propiedades, renombrar, guardar y abrir probados con respuestas fijas (también fallos y cancelación). Los diálogos reales del sistema operativo no se abren en las pruebas |

Además, a la vista de las capturas: el enrutado no evita obstáculos y en circuitos densos
(sumador de 4 bits) **hay tramos de cables paralelos que se solapan**; es la limitación ya
declarada en DL3-11, ahora visible.
