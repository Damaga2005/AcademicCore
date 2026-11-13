# Gate: CI-7 ola 28 — diagrama fasorial enlazado al esquema (§6.6.5 TR-PH-4)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §6.6.5 TR-PH-4 («Diagrama fasorial
enlazado: seleccionar una rama en el esquema marca su fasor en el diagrama y viceversa») y el
dibujo de TR-PH-5 («el dibujo añade la batería de condensadores») · Gates previos `-23.md` y
`-27.md`.

## 1. Veredicto

**Hecho dentro de la vista del fasorial de la página de simulación. CI-7 sigue sin cierre
formal.**

- `ui/fasorial.py`: nueva pestaña «Esquema», con un `SchematicView` de solo lectura que enseña el
  circuito del diagrama, y un selector «Rama».
  - Elegir una rama en el esquema (con un clic) resalta sus fasores V e I con otro color y
    sincroniza «Rama».
  - Elegir en «Rama» la marca en el esquema.
  - Una sola emisión de señal por cambio: sin bucles.
- Tras la corrección del factor de potencia (ola 27), el esquema enseña el circuito corregido con
  la batería marcada como **nueva** (`set_highlight`). Si el objetivo no vale, vuelve al circuito
  original.
- `ui/schematic.py`: `SchematicView.seleccionable`. Una vista de solo lectura puede dejar elegir
  con un clic **sin editar**: ni mueve, ni cablea, ni borra. Por defecto es `False`, así que la
  vista de transformaciones (CI-3) no cambia.
- **Límite**: el enlace está en el esquema de la pestaña del fasorial, no en el editor de
  esquemas del proyecto (Ingeniería › Circuitos). El esquema lo dibuja la disposición automática
  (`application.schematic.layout`), no la del editor.

## 2. Evidencia

`tests/test_circuits_ci7_ola28_esquema_enlazado.py`: **6** pruebas de comportamiento de la vista.
Los números del diagrama y de la corrección tienen sus oráculos en las olas 23, 25 y 27.

- Esquema → diagrama: colores de las curvas V e I de la rama elegida, y las demás sin cambiar.
- Diagrama → esquema: una sola emisión de `selection_changed`.
- Un **clic real** (`QTest.mouseClick`) en el centro de R1 la elige y no cambia ni la disposición
  ni el circuito. Sin `seleccionable`, el clic no elige.
- La batería aparece en el esquema marcada como nueva; con un objetivo no válido vuelve el
  circuito original.
- Un diagrama nuevo limpia el resaltado; sin circuito, el esquema queda vacío.
- Regresión: las pruebas de las olas 23–27 y las de interfaz del esquema (`test_schematic_editor`,
  `test_circuits_ci3_ui*`) pasan: **204** en total.

Mutaciones a mano: **9**, ejecutadas con `-B` y sin `__pycache__`.
- La batería marcada en el esquema y la vuelta al circuito original.
- Los dos colores de resaltado.
- El esquema marcado desde «Rama» y el resaltado limpio en un diagrama nuevo.
- El clic que elige y el interruptor `seleccionable`.
- La guarda `_sincronizando` del camino esquema → rama.

Se detectan **8**. La superviviente es la guarda, que es **equivalente**: sin ella, el camino
rama → esquema → rama vuelve a poner el mismo índice y el mismo resaltado, y sigue habiendo una
sola emisión, porque la otra guarda corta antes.

## 3. Lo que queda abierto

- El enlace en el editor de esquemas del proyecto.
- CI de GitHub: ver el gate 24.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 24 a 28: **18 959 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf`
ni `external` (detalle en `docs/testing/TEST-SUITE.md`).
