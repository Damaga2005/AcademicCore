# Gate: CI-4 ola 2 — Editor en UI y núcleo de lienzo compartido

Fecha: 2026-10-15 · Spec: `docs/labs/CIRCUITS_LAB.md` §3.8.1 y §7
(UI del editor) · Código: `src/academic_core/ui/canvas/` (núcleo neutral),
`src/academic_core/ui/schematic.py` (cliente) y `src/academic_core/ui/engineering.py`
(panel) · Dominio: `circuits/editor.py` (sin cambios salvo dos propiedades)

Segunda ola de CI-4: lo que la ola 1 dejó apuntado ("dibuja la ola 2 sobre
`ui/schematic.py`") más el núcleo de lienzo compartido que §3.8.1 exige
entregar antes de CI-3. El lienzo pasa a ser **cliente** del núcleo; el
panel gana deshacer/rehacer, selección múltiple, portapapeles, DRC en vivo
y el conmutador IEC/ANSI.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Núcleo neutral (sin Qt, sin resistencia) | ✔ | `ui/canvas/` no importa PySide6; lo verifica `test_architecture` |
| Viewport (rejilla↔píxeles, zoom, pan, encaje, culling) | ✔ | ida y vuelta, zoom bajo el cursor, topes, `visible_grid_box` |
| Índice espacial (culling e impacto) | ✔ | consulta por caja, punto, altas/bajas/movimiento y orden |
| Selección múltiple inmutable | ✔ | añadir/quitar/alternar; recuadro `touch` vs `inside` |
| Enrutado ortogonal | ✔ | alineados = recto; perpendiculares = escalera sin diagonal; modos h/v |
| Estilos IEC/ANSI como datos | ✔ | IEC por defecto (D5); id desconocido cae al defecto |
| Motor de reglas (hechos como datos) | ✔ | `RuleEngine` con severidad validada |
| Pila de comandos de referencia | ✔ | etiquetas, deshacer/rehacer por puntero, límite y extremos |
| Contrato ejecutado por cualquier cliente | ✔ | `tests/test_canvas_contract.py` (20) define un doc de prueba |
| Multi-selección en el lienzo | ✔ | Ctrl/Mayús+clic, Ctrl+A, Esc, recuadro (dirección manda) |
| Mover/borrar toda la selección | ✔ | arrastre mueve todas; Supr pide borrar cada una |
| Un arrastre = un paso de deshacer | ✔ | `moved_many` agrupa el gesto; una `undo` devuelve todas las posiciones |
| Deshacer/rehacer del panel | ✔ | Dominio `Historial`; repo queda en fase tras deshacer y rehacer |
| Portapapeles | ✔ | copiar/pegar con refs frescas y pegado seleccionado; cortar y pegar |
| DRC en vivo | ✔ | se puebla con `editor.drc`; aparece y desaparece `E-SIN-REF` |
| Estilo IEC/ANSI en el panel | ✔ | el botón cambia `canvas.style` y el glifo del resistor |
| Alinear/repartir la selección (A3) | ✔ | botones en la paleta; por cuerpo, no por ancla; un paso deshacible |
| Repartir con hueco y a rejilla (A3) | ✔ | `S.space` (hueco fijo) y `S.snap` (paso), con diálogo; un paso deshacible |
| Espejo por lote (A3) | ✔ | tecla `E`/Mayús+`E` y botón; viaja en `circuits/1` (`mirror`) |
| Culling de pintado (A5) | ✔ | `visible_grid_box` + índice: fuera de pantalla no se dibuja |
| Minimapa (A5) | ✔ | `MiniMap` neutral; esquina, ventana de vista y clic que recentra |
| Pegado especial (A6) | ✔ | `E.duplica` (Ctrl+D) y pegar en sitio (Ctrl+Mayús+V); un paso de deshacer |
| Bloques: modelo y netlist (A1 ola 1) | ✔ | tipo `X` con pines por instancia; `block_interface`/`pin_order`; ida y vuelta |
| Bloques: hoja, `.subckt` y aplanar (A1 ola 1) | ✔ | `SubSheet`, `subckt_text` y `aplanar` con límite y errores explicados |
| Bloques en `circuits/1` (A1 ola 1) | ✔ | `pines`/`bloques` aditivos; sin ellos el JSON y el digest no cambian |
| Bloques: símbolo fino (A1 ola 2) | ✔ | cuerpo por interfaz con rabillos y relleno; referencia y hoja sin girar (encima, o al lado si gira), pines dentro |

**Pruebas nuevas**: `tests/test_canvas_contract.py` (23),
`tests/test_circuits_ci4_ui.py` (37) y `tests/test_circuits_bloques.py` (25),
más `tests/test_circuits_ci4.py` ampliada a 37 y
`tests/test_schematic_editor.py` a 32 (formato del espejo y las operaciones
de A3). Las 63 existentes de lienzo y panel siguen verdes.

## 2. Decisiones

1. **El núcleo es de verdad neutral.** Ni Qt ni nombres de componente: el
   cliente le da cajas y anclas. `ui/schematic.py` aporta el conocimiento
   de resistencias; DL-3 aportará el suyo y compartirá lo demás.
2. **El editor usa el historial del dominio, no una pila nueva.** El estado
   son `Circuit` y la reversibilidad ya la garantiza `editor.Historial`
   (ola 1). La `SnapshotStack` del núcleo queda como referencia para
   clientes sin historial de dominio (DL-3); no se duplica la del dominio.
3. **Un solo motor DRC.** El núcleo trae `RuleEngine`, pero el cliente
   registra las reglas reusando `editor.drc` en vez de escribir un DRC
   paralelo. Un segundo conjunto de reglas sería un segundo criterio.
4. **El recuadro depende del sentido.** Izquierda→derecha encierra
   (`inside`); derecha→izquierda toca (`touch`). Es lo que hacen los
   editores y evita que un roce capture medio circuito.
5. **El histórico se crea perezoso y por circuito.** Se guarda por
   `(proyecto, circuito)`. El camino del formulario (Añadir componente) se
   integró luego en el historial, ver §4.4.
6. **El estilo es de la vista, no del circuito.** Cambiar IEC/ANSI no toca
   el netlist ni `circuits/1`. Lo guardado no cambia; solo cambia el dibujo.
7. **`_pan`/`_zoom` siguen existiendo como nombres.** Ahora son propiedades
   sobre el `Viewport`; se mantienen para no romper a quien ya los usaba.

## 3. Límites honestos

1. **La jerarquía ya es del dominio, no todavía de la UI.** Un bloque existe
   como tipo `X`, viaja en `circuits/1` y se aplana para simular (§8, A1
   ola 1), pero el editor no tiene aún «crear bloque desde la selección» ni
   entrar/salir de la hoja: esos gestos son la ola de edición. El **cable
   explícito** (A4) sigue aparcado: el nudo es la conexión y dos pines están
   unidos si comparten red. L10–L12 siguen abiertas.
2. **Sin ERC de pines de modelo.** El DRC es eléctrico de red (`editor.drc`),
   como en la ola 1; las reglas por modelo llegan con CI-9.
3. **Culling y minimapa con letra pequeña.** El pintado salta lo que no
   toca `visible_grid_box` (§6), pero el culling de piezas usa el índice
   espacial y este solo se rehace al soltar: durante un arrastre se dibuja
   todo (un arrastre a mano es un circuito pequeño). El minimapa es una
   esquina de tamaño fijo, sin arrastrar para encuadrar ni controles de
   zoom propios.
4. **El historial no sobrevive a recargar la app.** Vive en el panel; el
   autoguardado y el versionado de §7.13 son de otra ola.
5. **Arreglo sobre el conjunto, sin objeto clave.** Alinear/repartir operan
   sobre la selección (extremos, hueco fijo y paso de rejilla a elegir); no
   hay «alinear a la primera pieza» ni «repartir ajustando al extremo». Son
   variantes de §7.2 y siguientes olas.
6. **El portapapeles sigue siendo texto `circuits/1`.** Va al portapapeles
   del sistema y vuelve; pegar dos veces el mismo bloque lo cablea igual
   (decisión de la ola 1). El pegado especial de §7 solo cambia dónde y cómo
   se pega (en sitio, duplicar), no el formato; no hay «pegar conservando
   refs» (las refs son siempre frescas, para no chocar).

## 4. Seguimiento de robustez (sección B, 2026-10-15)

Primera pasada del propio código sobre cinco cabos de deuda que la ola 2
dejó abiertos; ninguno cambia el contrato del núcleo:

1. **Atajos acotados a la página.** Los `Ctrl+Z/Y/C/X/V/A` se crean con
   contexto `WidgetWithChildrenShortcut` sobre `SchematicPage`. Con el foco
   en el netlist, el `QTextEdit` recupera su copiar/pegar/seleccionar: antes
   los atajos del panel pisaban a cualquier cuadro de texto de la ventana.
2. **Una sola señal de movimiento.** Se retira `moved` (un disparo por
   componente, ya sin consumidor); el arrastre emite `moved_many` con
   `(refs, dx, dz)` y el panel lo aplica en un paso. Sin API redundante.
3. **Historiales sin basura.** Borrar un proyecto descarta sus historiales
   (`_hists`), que antes se quedaban colgando en memoria.
4. **El formulario es deshacible.** `Historial.registra(nuevo)` guarda como
   paso un estado ya construido; «Añadir componente» deja de tirar el
   historial del circuito (antes lo invalidaba).
5. **Estilo recordado y rueda útil.** El estilo IEC/ANSI se persiste en las
   preferencias de UI (`state_store`, sin tocar `circuits/1`) y vuelve al
   abrir; la rueda desplaza (Ctrl: zoom; Mayús: horizontal), además del
   botón central.

## 5. A3: alinear, repartir y espejo (2026-10-15)

Cierra el límite §3.5 con un bloque de tres operaciones puras y su UI. Los
dos primeros son de arreglo (mueven por el historial, un paso cada uno); el
tercero añade un dato de dibujo al modelo.

1. **Alinear (6 ejes).** `S.align(circuito, refs, edge)` con `left`,
   `right`, `top`, `bottom`, `cx`, `cy`. Alinea **cuerpos** (ancla más
   pines), no anclas: dos resistencias de distinto ancho acaban a la misma
   altura visual. El extremo que define el borde no se mueve; con una sola
   pieza es no-operación.
2. **Repartir (2 ejes).** `S.distribute(circuito, refs, axis)` separa los
   centros por igual conservando los dos extremos. Pide 3 o más piezas; con
   dos es no-operación (no hay nada en medio).
3. **Espejo (2 ejes).** El reflejo es un dato nuevo: `mirror` (`"h"`/`"v"`)
   en la `metadata` del `Component`, simétrico a `x`/`y`/`rot`. Se aplica en
   el marco propio antes de rotar (`mirror_offset` → `rotate_offset`), así
   que los pines, el índice espacial y el impacto lo siguen sin cambiar
   nada más. `S.mirror` alterna el eje por toda la selección: si ya estaban
   todos reflejados en ese eje, lo limpia.
4. **Viaja en `circuits/1`.** `EsquemaEntry.mirror` entra en el JSON (fuera
   cuando es `""`), en `valida`, en `digest_dibujo` y en `to_circuit` /
   `from_circuit`. Copiar y pegar conserva el reflejo igual que la posición.
5. **UI.** La paleta añade los diez botones (seis alineaciones, dos repartos
   y dos espejos) y los habilita según la selección (1/2/3 piezas); el
   lienzo dibuja el reflejo con `scale(±1)` bajo la rotación y la tecla `E`
   (Mayús+`E` vertical) pide el espejo. Todo pasa por `_arrange` → un paso
   de deshacer.
6. **Repartir con hueco fijo.** `S.space(circuito, refs, axis, gap)` ordena
   por borde de ataque, deja quieta la primera y coloca cada siguiente a
   `gap` rejillas del borde trasero de la anterior (hueco cuerpo a cuerpo,
   no centro a centro); `gap = 0` las hace tocarse.
7. **Alinear a rejilla.** `S.snap(circuito, refs, step)` lleva los anclajes
   al múltiplo de `step` más cercano; `step = 1` es no-operación (las
   posiciones ya son enteras), un paso grueso (4, 8…) ordena un dibujo
   desordenado sobre una rejilla visible.
8. **UI del hueco y la rejilla.** Dos botones más («Hueco ↔/↕» y «A
   rejilla») piden el número con el formulario de la app (`_ask_int`
   valida entero y mínimo) y aplican por `_arrange` → un paso de deshacer.
   Un valor inválido no toca el circuito.
9. **Sin cifras nuevas en `circuits/1`.** El `mirror` es opcional: los
   esquemas que no reflejan nada se serializan igual que antes.

## 6. A5: culling de pintado y minimapa (2026-10-15)

Cierra el límite §3.3. El pintado deja de recorrer el circuito entero y el
lienzo gana un mapa de conjunto; ambos apoyan el rendimiento de §7.12.

1. **Culling de pintado.** `paintEvent` calcula `visible_grid_box(...)` con
   un margen de dos rejillas y pregunta al índice espacial qué cuerpos
   pueden tocar la pantalla: las piezas fuera no se dibujan. Los cables se
   criban por la caja de sus puntos (una escalera ortogonal vive dentro de
   la caja de sus dos extremos) y los pines por `contains` sobre esa misma
   caja. La rejilla de puntos ya estaba acotada por píxeles.
2. **Durante el arrastre, sin culling.** El índice solo se rehace al soltar,
   así que en medio de un gesto estaría desfasado; `_visible_refs` devuelve
   `None` mientras `_drag` está vivo y el pintado dibuja todo. Un arrastre a
   mano es un circuito pequeño; la corrección importa más que el ahorro.
3. **`MiniMap`, pieza neutral.** `ui/canvas/minimap.py` (sin Qt) recibe la
   caja del dibujo, la de la vista y el rectángulo reservado, y devuelve el
   factor de escala (ajusta sin deformar, con bandas), el rectángulo del
   contenido, el de la ventana y `grid_at` para traducir un clic a rejilla.
   La misma pieza sirve a DL-3.
4. **UI del minimapa.** El lienzo lo pinta en la esquina superior derecha
   (tamaño fijo, recortado a su caja) con cada pieza como un rectángulo y la
   ventana actual en el color de acento; solo aparece cuando el dibujo no
   cabe entero en pantalla, para no ensuciar un circuito pequeño. Un clic
   (o un arrastre) dentro recentra la vista en ese punto por `centre_on`.
5. **Pruebas de contrato.** `test_canvas_contract.py` fija la escala con y
   sin bandas, el caso degenerado (una o dos dimensiones nulas) y la ida y
   vuelta `grid_at`; `test_circuits_ci4_ui.py` cubre el culling con una
   pieza lejana, la aparición condicionada del minimapa y el clic que
   recentra sin seleccionar nada.

## 7. A6: pegado especial (2026-10-15)

Cierra el límite «no hay pegado especial» (§3.6) con dos variantes del
pegado, sin tocar el formato del portapapeles ni el dominio del netlist.

1. **Duplicar** (`E.duplica`). Es `pega(copia(...))` en una sola llamada,
   sin pasar por el portapapeles del sistema: el gesto «duplicar» de un
   editor, con refs y redes frescas y un desplazamiento de 8 rejillas para
   que la copia no se monte sobre el original. Se añade a `editor.py` con la
   misma firma que `pega` (`dx`/`dz` a 8 por defecto).
2. **Pegar en sitio.** `_paste_in_place` pega el portapapeles con
   `dx = dz = 0`: refs frescas, pero las coordenadas del original. Es lo que
   hace falta al traer un bloque de otro circuito conservando su sitio.
3. **Un solo camino de pegado.** `_apply_paste` aplica la operación por el
   historial (un paso de deshacer), guarda y deja seleccionadas las refs
   nuevas; `Pegar`, `Pegar en sitio` y `Duplicar` lo comparten, así que las
   tres se comportan igual frente a deshacer y a la selección posterior.
4. **UI y atajos.** Dos botones más en la fila de edición («Pegar en sitio»
   y «Duplicar») y sus atajos (`Ctrl+Mayús+V`, `Ctrl+D`), acotados a la
   página como los demás. El habilitado sigue la selección (duplicar) y el
   portapapeles propio (pegar en sitio).

## 8. A1 ola 1: bloques — dominio y formato (2026-10-15)

Abre §3.1 por su mitad de datos: un **bloque** ya es un componente de pleno
derecho, viaja en `circuits/1` y se puede aplanar para simular. Esta ola **no
toca la UI del editor**: no hay «crear bloque desde la selección», ni
entrar/salir de la hoja, ni el símbolo fino; eso es la ola de edición.

1. **El bloque es un tipo, no un grupo.** Tipo nuevo `X` (§7.7): una sola
   pieza con la hoja de dentro. La interfaz la declara **la instancia** —
   `parameters["pins"] = [[nombre, "l"|"r"], ...]`— y `parameters["sheet"]`
   nombra la hoja. `block_interface` la lee (con mitades por defecto si el
   dato no viene, p. ej. desde un netlist pelado) y `pin_order` fija el orden
   que usan netlist, dibujo y formato. Un bloque no lleva valor.
2. **La hoja y el netlist.** El netlist escribe `X1 in=n1 gnd=0 out=n2 div`:
   pares `name=net` (la interfaz viaja con la llamada) y el nombre de la hoja
   al final; `from_netlist` lo reconstruye. `SubSheet` (nombre, pines y
   circuito interno) valida su interfaz —nombres libres, sin repetir, cada
   pin **es** el nombre de la red interna que lo lleva— y `subckt_text`
   exporta la hoja como `.subckt` (cuerpo sin la cabecera `*` ni el `.end`).
3. **Aplanar.** `aplanar(circuito, biblioteca, limite=16)` sustituye cada
   bloque por su hoja: las refs de arriba se conservan, lo que entra por un
   bloque recibe refs frescas y las redes internas se prefijan con el camino
   (`X1_mid`) salvo los pines de la interfaz, que se **funden** con la red
   del padre. Los errores se explican: hoja desconocida, ciclo (`a -> b -> a`)
   y profundidad mayor que el límite (§7.14). Nada de estado global.
4. **Formato `circuits/1` aditivo.** `EsquemaEntry.pines` (interfaz, JSON
   nativo) y `SchematicDoc.bloques` (hojas en forma `nombre/pines/netlist`).
   Las claves **solo se emiten si no están vacías**, así un esquema plano
   serializa byte a byte igual que antes; el digest funcional solo crece para
   los bloques (interfaz) y las hojas, y el digest de un esquema plano no
   cambia (hay prueba con el valor fijado). `biblioteca()` da las hojas a
   `aplanar`.
5. **Aplicación y portapapeles.** `PIN_OFFSETS["X"] = {}` (los pines los
   declara la instancia) con `_pin_offsets`/`_block_offsets` (columnas a ±3,
   reparto simétrico `2i-(k-1)`); `pin_positions` gira y refleja como
   cualquier pieza, y `place_block(circuito, hoja, x, y)` coloca una instancia
   con las redes frescas y la interfaz en su sitio. Copiar/pegar un bloque
   conserva interfaz y hoja (`doc_componente_a` gana el caso `X`).
6. **UI: solo un glifo defensivo.** `draw_symbol` dibuja una caja para `X`
   para que un proyecto jerárquico guardado no rompa el pintado. No hay
   entrada en la paleta ni operaciones de creación/entrada/salida: la ola de
   edición decide esos gestos (y el tamaño fino de la caja y la etiqueta de
   la hoja).

**Pruebas nuevas**: `tests/test_circuits_bloques.py` (25): tipo `X` y su
netlist (ida y vuelta, storage fiel, casos malos de interfaz/valor/hoja),
`SubSheet` y `.subckt`, `aplanar` (fusión de pines, prefijo de lo interno,
dos instancias, anidamiento y sus tres errores, valores y parámetros
conservados), el formato con bloques (ida y vuelta, digest, caso plano sin
las claves nuevas, validaciones) y la colocación/pines del bloque. Sin
regresiones: el lote de netlist, solver, formato, panel y lienzo sigue verde.

## 9. A1 ola 2: dibujo fino del bloque (2026-10-15)

La ola de edición de §7.7 empieza por lo que no decide nada: **pintar bien un
bloque**. Ya viajaba en `circuits/1` y se dibujaba con una caja defensiva de
tamaño fijo; ahora el símbolo tiene cuerpo a la medida, rabillos, relleno y
jerarquía de rótulos. Sigue **sin gestos**: no hay crear, entrar ni salir de la
hoja; eso queda para el resto de la ola, junto con comparar versiones (§7.7).

1. **El cuerpo lo dimensiona la interfaz, con rabillos.** `block_box(iface)` da
   el cuerpo en rejillas a partir de los pines: los pines quedan en las columnas
   ±3 (las de `application.schematic`), el cuerpo se retira a ±2.4 y el hueco se
   dibuja como un **rabillo**, igual que los demás símbolos llevan de su cuerpo
   al pin. El alto despeja la fila de pin más externa con un margen y nunca baja
   de una rejilla. `draw_symbol` gana un `iface` opcional y usa ese cuerpo; sin
   él (icono, vista previa) cae al mínimo, así que los demás símbolos y llamadas
   no cambian.
2. **Se lee como un bloque, no como una pieza.** El cuerpo va **relleno** con el
   tono de superficie (tapa la rejilla de puntos y separa el bloque de las
   piezas primitivas); la referencia va con la letra grande y el color de la
   pieza, y el nombre de la hoja y los pines con la pequeña y apagada. La
   jerarquía —qué pieza es y qué hoja lleva— se ve de un vistazo.
3. **El texto no gira.** El cuerpo se dibuja dentro del marco de la pieza (gira
   y se refleja con ella), pero el texto se coloca **aparte**, desde las
   posiciones absolutas (`block_pins`/`block_labels`), de modo que un bloque
   rotado o reflejado se sigue leyendo en horizontal. Referencia y nombre van
   **encima del cuerpo en el marco de la pieza**: de pie se apilan sobre él y
   girado un cuarto se leen como dos líneas a su lado —siempre lejos de los
   pines, que viven en las columnas locales. Cada nombre de pin cae dentro, junto
   a su borde, y el de la hoja se **acorta** si no cabe.
4. **Solo dibujo.** `block_pins`/`block_labels` devuelven datos (texto, punto en
   rejillas, lado y papel) sin Qt, así que la colocación se prueba sin pintar; el
   lienzo solo traduce rejilla a píxeles y pinta los rabillos. Ni el dominio ni
   el formato `circuits/1` se tocan: esto es pintura.

**Pruebas nuevas** (`tests/test_circuits_ci4_ui.py`, 5): el cuerpo por interfaz
(mínimo y filas), los rabillos de los pines, las etiquetas de
hoja/referencia/pines de un bloque, que un bloque girado o reflejado conserva
sus etiquetas, y que el lienzo pinta y sigue el nombre de la hoja (dos pintadas
difieren al cambiarlo). Sin regresiones: la suite de UI del lienzo pasa de 32 a
37 pruebas y el resto del lote sigue verde.
