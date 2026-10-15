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

**Pruebas nuevas**: `tests/test_canvas_contract.py` (20) y
`tests/test_circuits_ci4_ui.py` (18), más `tests/test_circuits_ci4.py`
ampliada a 31 (los dos de `Historial.registra`). Las 63 existentes de lienzo
y panel siguen verdes.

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
   `(proyecto, circuito)`; el camino del formulario (Añadir componente)
   lo invalida porque no pasa por él. Perder ese punto no es perder trabajo:
   el circuito guardado sigue siendo la verdad.
6. **El estilo es de la vista, no del circuito.** Cambiar IEC/ANSI no toca
   el netlist ni `circuits/1`. Lo guardado no cambia; solo cambia el dibujo.
7. **`_pan`/`_zoom` siguen existiendo como nombres.** Ahora son propiedades
   sobre el `Viewport`; se mantienen para no romper a quien ya los usaba.

## 3. Límites honestos

1. **Sin jerarquía, subcircuitos ni cable explícito.** El nudo sigue siendo
   la conexión; L10–L12 siguen abiertas (CI-4 olas posteriores).
2. **Sin ERC de pines de modelo.** El DRC es eléctrico de red (`editor.drc`),
   como en la ola 1; las reglas por modelo llegan con CI-9.
3. **Sin mini-mapa ni culling de pintado.** El índice espacial se usa para
   impacto y recuadro; el pintado aún recorre todo (fine a la escala de
   aula; el rendimiento de §7.12 es de CI-4/CI-7).
4. **El historial no sobrevive a recargar la app.** Vive en el panel; el
   autoguardado y el versionado de §7.13 son de otra ola.
5. **Sin alinear/distribuir ni giro/espejo por lote dibujados.** Giran todos
   los seleccionados (tecla `R`), pero no hay diálogo de alineación ni
   reflejo (`E`) todavía; son de §7.2 y siguientes olas.
6. **El portapapeles es texto `circuits/1`.** Va al portapapeles del sistema
   y vuelve; pegar dos veces el mismo bloque lo cablea igual (decisión de la
   ola 1). No hay «pegado especial».

## 4. Seguimiento de robustez (2026-10-15)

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
