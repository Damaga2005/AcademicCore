# Gate: CI-4 §7.7 ola 5 — Los bloques en el editor

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.7 (jerarquía y
bloques) y §7.13 (persistencia) · Código: `domain/engineering/circuits/bloques.py`
(serialización de la biblioteca), `infrastructure/engineering.py` (columna y
repo), `application/engineering.py` (paso), `ui/engineering.py` (gestos y
navegación).

Quinta ola de §7.7: cierra el límite 1 de `GATE-CIRCUITS-LAB-CI4-3.md`
(«sin UI todavía») y el costado de UI del límite 5 (anidación). La ola 4 dejó el
dominio redondo (marco, giro, reflejo, renombrados); esta lleva los bloques al
panel y los hace **persistentes**.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| «Agrupar» desde la selección | ✔ | crea la hoja, deja la instancia `X` y deja el bloque seleccionado |
| «Desagrupar» el bloque seleccionado | ✔ | devuelve las piezas a su sitio (el dominio rehace giro y reflejo) |
| **Persistencia de la biblioteca** | ✔ | migración 022 (columna `bloques`), `save_circuit(..., bloques=…)`/`load_bloques`; reabrir el proyecto la trae de vuelta |
| Un guardado que no menciona la biblioteca no la borra | ✔ | el upsert solo toca `bloques` cuando se le pasa |
| «Entrar» a editar la hoja | ✔ | breadcrumb `arriba / hoja…`; se edita dentro y al salir la biblioteca queda guardada |
| Hojas **anidadas** | ✔ | dentro de una hoja se puede entrar a otra (la biblioteca es plana) |
| Un pin puede quedar desconectado | ✔ | borrar la última pieza de una red de la interfaz deja un **puerto** válido |

**Pruebas**: 5 nuevas de UI en `tests/test_circuits_bloques_ui.py` (agrupar y
guardar, sobrevivir a reabrir, desagrupar posicional, entrar/salir editando,
botones que se encienden cuando toca), 1 de persistencia en
`tests/test_eng_persist.py` (la biblioteca va y vuelve y no se borra sola) y 2
de dominio en `tests/test_circuits_bloques_edicion.py` (la biblioteca por JSON).
Sin regresiones: bloques (25), edición (31), CI-3/CI-4 (dominio y UI), lienzo,
editor, arquitectura, seguridad, UX/UI de ingeniería y migración verdes (330 en
el lote).

## 2. Decisiones

1. **La biblioteca es del circuito, no del proyecto.** Una hoja pertenece al
   circuito que la usa y viaja con él: una columna `bloques` (JSON) en
   `circuits`. La instancia de un bloque ya iba en el netlist; esto añade las
   hojas que nombra, así que el circuito sin bloques (`bloques='[]'`) no cambia.
2. **Upsert, para no borrar la biblioteca por accidente.** `INSERT … ON CONFLICT
   DO UPDATE`: sin `bloques` solo se reescriben `netlist`/`notes`; con `bloques`
   se reescribe también esa columna. (Antes `INSERT OR REPLACE` recreaba la fila
   y habría dejado la biblioteca en su valor por defecto.)
3. **Un pin es un puerto.** Un bloque declara su interfaz y esa interfaz es
   válida aunque dentro de la hoja ya no cuelgue nada de esa red (pasa al
   borrar la última pieza de esa red al editar la hoja). Se retira la exigencia
   de que el nombre del pin esté en `circuito.nets`, que confundía «pin» con
   «red viva».
4. **El editor trabaja sobre «el circuito a la vista».** `_view_circuit()`
   devuelve la hoja abierta (si se entró) o el de arriba; todas las lecturas y
   todas las escrituras del editor pasan por ahí, así que lo mismo que se hace
   arriba (mover, borrar, cablear, girar, alinear, pegar, añadir, editar valor)
   se hace dentro de una hoja sin código aparte. La ruta de hojas es la clave de
   la historia (deshacer es por nivel).

## 3. Límites que quedan (para las olas siguientes)

1. **Sin versionado** (era el límite 4 de `GATE-CIRCUITS-LAB-CI4-4.md`):
   `compara` ya distingue versiones de una hoja, pero el versionado ligero de
   §7.12 (guardar varias versiones y mirarlas) no está; tampoco hay IU para
   `compara` (comparar dos hojas y ver la lista).
2. **El cable explícito (A4)** sigue aparcado: el nudo es la conexión y dos pines
   están unidos si comparten red.
3. **Salidas (§7.9)** pendientes: BOM, netlist con jerarquía y informe de
   práctica.
4. **La biblioteca no se comparte entre circuitos del mismo proyecto**: cada
   circuito tiene su propia copia de las hojas que usa.
