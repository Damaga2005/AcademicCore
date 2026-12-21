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
exportar a PNG/SVG/PDF e imprimir (§14, DL-10), estados `X/Z` en el modo en vivo (hechos después en DL-5) y
animación de la propagación (DL-5/DL-7), biestables y contadores en la galería (DL-8).

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl3_esquema.py -q -p no:cacheprovider` | 44 passed |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl3_ui_editor.py -q -p no:cacheprovider` | 57 passed |
| `QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1920x1080x24" python -m pytest tests/test_dl3_ui_editor.py tests/test_digital_editor.py tests/test_dl4_ui_comprobacion.py tests/test_dl2_ui_karnaugh.py tests/test_dl0_ui_tabla.py tests/test_dl1_ui_algebra.py tests/test_single_primary.py` (servidor X real virtual, plugin `xcb`; hizo falta instalar en el contenedor `libxkbcommon-x11-0` y las `libxcb-*` de Qt) | 132 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider -rx` | 106 passed, 1 xfailed (W17-P10-C) |
| `ruff check` sobre los ficheros nuevos y tocados | sin hallazgos |
| Mutaciones manuales | 1.ª tanda 11/11 (tras reforzar 3 pruebas), 2.ª 9/9 (tras reforzar 1), 3.ª 11/12 con 1 mutante equivalente explicado (tras añadir 3 pruebas dirigidas), §3 |
| Regresión dirigida, 59 ficheros (DL-0 a DL-4, F8-Q, E0, arquitectura, contrato del lienzo, editor de esquemas, tema y contraste, UX/UI; `-n 4`, offscreen) | primera tanda 2206 passed, 1 xfailed; segunda 2221 passed, 1 xfailed; tercera (enrutado, enumeración, rendimiento): **2240 passed, 1 xfailed, 0 failed** |
| `PYTHONPATH=src python tools/dl3_mide_editor.py` (offscreen y Xvfb) | tabla de tiempos de DL3-19 |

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
| DL3-11 | Cables ortogonales con enrutado automático, uniones visibles, resaltado de la red, reconectar arrastrando (§6.2) | `ui/digital_geometria.enrutar`: A* ponderado en rejilla de media celda con coste por codo; no atraviesa cajas, reserva la entrada de cada pin a su red, dos redes nunca comparten tramo (solo se cruzan en perpendicular y nunca en el codo de otra), una red se dibuja como árbol con sus puntos de unión; reintenta en otro orden y, si aun así no hay camino, usa el codo simple del núcleo y lo declara (`de_respaldo`). Hasta 250 cables; por encima, codo simple. Al arrastrar, codo simple en lo movido y se vuelve a enrutar al soltar | `test_enrutado_de_la_galeria_sin_solapes_ni_cajas_atravesadas` (9), `test_enrutado_aleatorio_…` (40 circuitos), `test_el_editor_enruta_…`, `test_uniones_…`, `test_reconectar_…`, `test_cable_desde_un_bit_…` | invariantes comprobadas tramo a tramo; revisión visual (Xvfb) | hecho. Galería: 0 cables de respaldo; aleatorios: 0 de 328. **Defecto de la galería encontrado y corregido**: en `mux4`, `decodificador` y `comparador` había cajas pegadas (en `mux4` una etiqueta tocaba la entrada de su NOT), sin sitio físico para el cable; ahora ninguna caja toca otra (prueba). Enrutado medido: sumador de 4 bits 18–22 ms, 384 cables ≈ 0,21 s. El enrutador vive en el cliente digital, no en el núcleo compartido (no cambia el editor de Circuitos) |
| DL3-12 | Zoom, desplazamiento, encajar, minimapa, rejilla opcional, tema (§6.2 «Vista») | `Viewport` (rueda, `+/-`, botón central o espacio + arrastre, `F`), `MiniMap` con clic para recentrar, colores de la paleta y `current_tokens()` | `test_zoom_encajar_y_clics_tras_el_zoom`, `test_minimapa_aparece_y_recentra`; contraste y «sin hex» de CI-16 siguen pasando | — | hecho |
| DL3-13 | Símbolos IEC 60617 y ANSI/IEEE alternables, burbujas (§6.2 «Símbolos») | `_paint_gate`: rectángulo con `&`, `≥1`, `=1`, `1` o forma distintiva | `test_estilos_iec_y_ansi_pintan`; **comprobación por píxeles** de la forma: esquina curva y fondo recto de la AND, fondo cóncavo de OR/NOR/XOR/XNOR con el pin hasta la curva, segunda curva de la XOR, triángulo de la NOT, burbuja solo en las negadas (ambos estilos) | revisión visual de láminas y de la página completa (Xvfb, a escala 1× y 2×) | hecho. **Defecto encontrado en la revisión visual y corregido**: en ANSI los pines de OR/NOR/XOR/XNOR no llegaban a la curva cóncava. «Entradas invertidas en la puerta»: no |
| DL3-14 | DRC en vivo con posición, gravedad y arreglo (§6.4) | `DigitalDesign.drc()` = reglas del aplanado (DRC-03/04/07/08/11/12) + `check_design`; borde de color en el lienzo y lista lateral; doble clic lleva al elemento; botón «Arreglar» | `test_reglas_del_esquema` (15 casos), `test_drc_en_vivo_y_arreglo`, `test_arreglos_conservan_la_funcion` | equivalencia por tabla antes y después de cada arreglo | hecho. Arreglos solo donde la función no cambia: DRC-02b (borrar), DRC-09 en AND/OR/NAND/NOR, DRC-10 constante → `CONST`. DRC-02 y DRC-08 pasan a aplicarse (antes «no aplicables»). Nuevas: DRC-10 «recibe una constante», DRC-12 etiquetas |
| DL3-15 | Ayudas: autocompletado de puertas, vista en árbol, buscar por nombre (§6.2) | `QCompleter` sobre `ALIAS` (`/` lo enfoca), árbol por tipos con filtro | `test_arbol_busqueda_y_autocompletado` | — | hecho |
| DL3-16 | Teclado y uso solo con teclado (§6.5, §16) | atajos `V W I Q A O N X L T`, `Supr`, `Ctrl+Z/Y/C/X/V/A`, `F`, `+/-`, flechas, `R`, `M`, `Esc`; cursor de rejilla + `Intro`; `Tab` recorre; cable con `Intro` + número de pin; `F2` renombrar | `test_solo_con_teclado_se_construye_y_cablea` | — | hecho; diálogos de propiedades probados con respuestas fijas (`test_dialogos_de_propiedades`) |
| DL3-17 | Entradas interactivas, modo en vivo (§6.2, §7.3) | `DigitalDesign.evaluar` (evaluación combinacional por las expresiones), clic en una entrada cambia su valor, colores 0/1 y valor hexadecimal en los buses | `test_modo_en_vivo`, `test_modo_en_vivo_coincide_con_el_oraculo` (3 ejemplos × 30 valores) | oráculo aritmético | hecho para 0/1 sin tiempo; `X/Z` con tres estados, hecho en DL-5 (`DIGITAL_DL5_MATRIX.md`, DL5-21); pulsador temporizado (Mayús + clic) y animación: hechos en DL-7 (`DIGITAL_DL7_MATRIX.md`, DL7-23 y DL7-14) |
| DL3-18 | Galería de circuitos de libro (§6.2 «Ejemplos») | `application/digital_galeria.py`: semisumador, sumador completo, MUX 2:1 y 4:1, decodificador 2:4, comparador de 2 bits, sumador de 4 bits, binario a Gray, paridad | `test_galeria_simulada_con_f8q_frente_al_oraculo_aritmetico` (9 ejemplos, todas las combinaciones: 652 vectores) | **oráculos aritméticos** en Python, simulación con F8-Q | hecho; biestable y contador (DL-8), ALU de 4 bits (DL-9): no |
| DL3-19 | Escala ≥ 5 000 elementos (§6.3) | `MAX_ELEMENTS = 5000`; pintar solo lo visible (`SpatialIndex`), dibujo simplificado por debajo de 7 px por celda (cajas y cables, sin símbolos ni texto), rutas calculadas al cambiar y no al pintar, aplanado una sola vez por cambio, geometría incremental al arrastrar, DRC en vivo aplazado 250 ms por encima de 500 elementos (leer los hallazgos nunca devuelve un resultado atrasado) | `test_cinco_mil_…`, `test_drc_diferido_…`, `test_arrastre_incremental_…`, `test_dibujo_simplificado_al_alejar` | `tools/dl3_mide_editor.py` (script de medida reproducible) | hecho. Medido con el script en este contenedor (offscreen y Xvfb dan lo mismo): cargar 4 980 elementos 50 ms, DRC completo 41 ms (cadena) y 77 ms (4 012 puertas sobre 12 entradas), pintar lo visible 21 ms, pintar los 4 980 51 ms, una edición 78–86 ms, paso de arrastre 0,7 ms. **Corrección de una cifra anterior**: el «0,043 s por edición» de la entrega previa se midió a zoom 1 y con un diseño con errores, que se salta la parte semántica del DRC; con la vista encajada y el diseño limpio una edición costaba 0,47 s. **Defectos encontrados**: (1) `exprs_sin_comprobar` (DL-0) creaba un conjunto por puerta (coste cuadrático): DRC de 0,41 s a 0,04 s; (2) en una cadena de más de 400 niveles la parte semántica de DRC-10 lanzaba una excepción que el editor convertía en «✔ Sin hallazgos» (fallo abierto): ahora el dominio la declara «no hecha» y el editor muestra un error DRC-00 si el DRC no puede terminar. Se probó el DRC en un hilo y se descartó: por el GIL, pintar pasaba de 54 ms a 145–515 ms mientras corría. El motor sigue en 1 024 redes: `build()` lo explica |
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

Tercera tanda (enrutado, fallo cerrado, dibujo simplificado):

| Mutación | Detectada |
|---|---|
| Enrutador atraviesa cajas | sí |
| Enrutador sin reservar la entrada de los pines | sí |
| Enrutador ramifica desde un pin | sí |
| Enrutador cruza en el codo de otra red | sí (tras añadir pruebas dirigidas del buscador: antes sobrevivía) |
| Enrutador sin la regla de puntos | sí (ídem) |
| Enrutador gira sobre otra red | sí (ídem) |
| Enrutador sin la regla de tramos | **no: mutante equivalente**. La regla de puntos ya impide entrar en paralelo en otra red, así que la de tramos no cambia ningún resultado; se deja como segunda barrera |
| DRC: profundidad excesiva → lista vacía | sí |
| Editor: DRC fallido → «sin hallazgos» | sí |
| Editor: nunca usa el dibujo simplificado | sí |
| Separador acepta cualquier anchura | sí |
| Unión con bits en orden inverso (2.ª tanda, repetida) | sí |

## 4. Lo que no está demostrado

| Punto | Estado |
|---|---|
| UI en Windows, macOS y pantalla física | **sin probar**: no hay ninguno de esos equipos conectados a la sesión (consultado: ninguna carpeta de equipo disponible). Sí probada offscreen y en Xvfb con `xcb` |
| Símbolos frente a una imagen de referencia | **sin hacer, bloqueado**: Wikimedia Commons respondió «demasiadas peticiones» (HTTP 429) tanto en la API como en la descarga directa desde esta red, y la instalación de un paquete con dibujos de referencia de licencia libre (`schemdraw`, MIT) no fue autorizada en la sesión. Lo que sí hay: comprobación por píxeles de los rasgos que distinguen cada forma y revisión visual a mano. Ninguna de las dos es la norma (IEEE 91 / IEC 60617 no se han consultado) |
| Rendimiento en el equipo del usuario | **sin medir**: no hay equipo del usuario conectado. Para medirlo: `PYTHONPATH=src python tools/dl3_mide_editor.py` imprime la misma tabla que §2 (DL3-19) con los datos del equipo |
| Aplanado de esquemas arbitrarios | **sin prueba formal mecánica**. Hay: argumento por inducción escrito en §5 (no verificado por máquina), **enumeración completa** de un alcance finito (2 712 esquemas: 2 321 válidos con 18 568 vectores por F8-Q y por `evaluar`, 391 inválidos detectados todos con DRC-08), oráculo independiente en 250 esquemas aleatorios (14 712 vectores), permutaciones de buses de 2 a 4 bits, metamórficas y galería |
| Enrutado | ya no solapa ni atraviesa cajas (DL3-11); limitaciones: por encima de 250 cables usa el codo simple (puede solapar), las rutas no son óptimas (A* ponderado) y un cable sin camino cae al codo simple y queda listado |

## 5. Argumento de corrección del aplanado (escrito, no verificado por máquina)

Semántica del esquema: el valor de una referencia `r` con unas entradas dadas es una tupla de
bits definida por casos (es exactamente lo que implementa el oráculo independiente de
`tests/test_dl3_esquema.py`): una entrada de anchura w da sus w bits; una constante, su bit;
una puerta, su operador sobre el bit de cada pin; `split.k`, el bit k de lo que recibe; una
unión, la concatenación de un bit por pin; una etiqueta lectora, el valor de lo que recibe la
única etiqueta fuente de su red. Está bien definida si el grafo de referencias no tiene ciclos
(DRC-04 para puertas y para cableado).

Afirmación: si `aplanar` no da errores, para toda referencia `r` con `bits(r) = [b0 … bk]`, el
valor plano de `bi` es el bit i de `r`. Inducción sobre la profundidad de `r` en el grafo
(acíclico):

- entrada: `bits = [A_0 … A_{w-1}]` y la entrada plana `A_i` recibe el bit i (así se
  construyen los vectores); constante: misma red, mismo valor;
- puerta `g`: cada pin recibe `bits(src)[0]` y la anchura comprobada es 1; por hipótesis de
  inducción el valor plano del pin es el bit del esquema; el operador es el mismo;
- `split.k`: `bits(src)[k]` con anchura comprobada igual a la del separador;
- unión: concatenación de `bits(src_i)`, cada uno de anchura comprobada 1;
- etiqueta lectora: `bits` de lo que recibe la fuente, que existe (si no, DRC-12) y es única
  (si no, DRC-03);
- salida de anchura w: la salida plana `y_i` se cablea desde `bits[i]`.

Cuando una comprobación falla, `aplanar` añade un error y no crea el cable (falla cerrado). El
argumento supone además que el motor F8-Q y `evaluar` calculan bien la semántica plana (se
certifican aparte) y que la detección de ciclos con memo de `resolver` es correcta; nada de
esto está verificado formalmente.
