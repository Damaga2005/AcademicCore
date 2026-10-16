# Gate: CI-4 ola 10 — El catálogo de hojas (renombrar y borrar)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.7 (jerarquía y bloques)
· Código: `domain/engineering/circuits/bloques.py`,
`application/engineering.py`, `ui/biblioteca.py` y `ui/engineering.py`.

Décima ola de CI-4: cierra el tercero de los límites declarados en
`GATE-CIRCUITS-LAB-CI4-9.md` §3 —«una **biblioteca de hojas editable** como
catálogo propio (hoy entrar/salir edita la del circuito, y compartir la
publica)». La biblioteca deja de ser de solo lectura/crecimiento: se puede
**listar** con lo que pesa cada hoja, **renombrar** una (y sus usos) y **borrar**
las que no usa nadie.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Catálogo de las hojas | ✔ | `catalogo` (nombre y nº de pines) y `catalogo_bloques` (añade usos y dónde) |
| Renombrar la hoja y sus usos | ✔ | `renombra_hoja` (biblioteca) + `renombra_hoja_en_circuito` (arriba) |
| La jerarquía sigue cerrando | ✔ | tras renombrar, `aplanar` y el viaje por `circuits/1` siguen valiendo |
| Borrar una hoja en uso se niega | ✔ | `borra_hoja` denuncia quién la usa; el panel lo enseña y no toca nada |
| Borrar una hoja suelta | ✔ | `borra_hoja` la quita sin tocar la de entrada |
| La IU pide confirmación al borrar | ✔ | `ui/biblioteca.py` usa `confirm(..., destructive=True)` |
| Nada cambia donde no se usa | ✔ | la biblioteca del proyecto y el versionado no se tocan |
| El borde de UI↔dominio queda limpio | ✔ | `ui/engineering.py` usa `S.BLOCK` (no importa el modelo); `tests/test_f15_app.py` verde |

**Pruebas**: 11 de dominio en `tests/test_circuits_biblioteca.py` (catálogo,
usos arriba/anidados, renombrado de hojas y de instancias, pureza, ida y vuelta
por `circuits/1`, `aplanar` tras renombrar, rechazos de nombre, borrado que se
niega y borrado suelto) y 6 de UI en `tests/test_circuits_biblioteca_ui.py`
(catálogo vacío, filas con usos, renombrar de extremo a extremo, borrado en uso
que se niega sin tocar nada, borrado suelto y el botón que pide circuito). Sin
regresiones en el lote del área (dominio, UI, bloques, cableado, salidas,
versiones, persistencia, migraciones).

## 2. Decisiones

1. **Renombrar es una reescritura de referencias, no una copia nueva.** Cambiar
   el nombre de una hoja debe cambiar también los bloques que la instancian
   —los del circuito de arriba **y** los de dentro de otras hojas— o quedaría una
   instancia apuntando a un nombre que ya no existe. `renombra_hoja` recorre la
   biblioteca entera y `renombra_hoja_en_circuito` el circuito; los dos devuelven
   objetos nuevos.
2. **Borrar una hoja en uso se rechaza, no se propaga.** Podría borrarse en
   cascada o desconectar las instancias, pero eso esconde la rotura: se dice
   quién la usa y se deja que la persona la despinte. Lo que no usa nadie se va
   sin más.
3. **El catálogo es una vista; el panel tiene el servicio.** `BibliotecaDialog`
   recibe las filas ya hechas (nombre, pines, `usos`, `donde`) y solo anota la
   acción (renombrar con el nombre nuevo, o borrar). El panel aplica el cambio a
   través del servicio y recarga; el diálogo se prueba solo, como el de versiones
   y el de salidas.
4. **El catálogo edita la biblioteca del circuito.** Igual que entrar/salir: la
   biblioteca del **proyecto** (ola 9) se publica/trae explícitamente, no se edita
   desde aquí; el versionado sigue fotografiando la del circuito. Así el catálogo
   no cambia el dueño del dato.
5. **La ruta se remapea, no se pierde.** Si se renombra la hoja dentro de la que
   se está editando, la ruta de entrada/salida apunta al nombre nuevo; si la
   hoja desaparece (solo puede pasar con una suelta, que no se está editando), se
   vuelve al circuito de arriba.
6. **Se arregla un borde de arquitectura que la ola 5 dejó roto.** `ui/engineering.py`
   importaba `BLOCK` directamente de `domain/engineering/circuit`, prohibido por
   F15-018 (la UI habla con la aplicación, no con el modelo). Nadie lo vio porque el
   `-k` con que se corría el lote de circuitos no incluía `test_f15_app.py`. Se
   sustituye por `S.BLOCK` (el reexport de `application/schematic`, el mismo que usa
   `ui/schematic.py`); no cambia ningún comportamiento.

## 3. Límites que quedan

Quedan, del laboratorio, cosas declaradas en §7.2/§7.7: los **buses** (`A[3:0]`)
para mixto analógico-digital y **reconectar arrastrando un cable** (§7.2). El
catálogo de hojas queda cerrado con esta ola.
