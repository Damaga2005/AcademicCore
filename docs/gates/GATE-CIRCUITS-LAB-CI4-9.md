# Gate: CI-4 ola 9 — Biblioteca del proyecto y dos versiones frente a frente

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.7 (jerarquía y bloques)
y §7.12 (versionado ligero) · Código: `infrastructure/migrations/024_project_bloques.sql`,
`infrastructure/engineering.py`, `application/engineering.py`, `ui/versions.py` y
`ui/engineering.py`.

Novena ola de CI-4 y **última de la serie**: cierra los dos límites que dejaban
abiertos las olas anteriores (`GATE-CIRCUITS-LAB-CI4-6.md` §3 y
`GATE-CIRCUITS-LAB-CI4-8.md` §3). La biblioteca de bloques deja de ser solo del
circuito —el **proyecto** tiene la suya— y las versiones guardadas se pueden
**comparar entre sí**, no solo con la actual.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Biblioteca compartida del proyecto | ✔ | `project_bloques` (migración 024), `load_biblioteca`/`save_biblioteca` |
| Publicar las hojas del circuito | ✔ | «Compartir» → `compartir_bloques` (reemplaza por la copia editada, devuelve las nuevas) |
| Traer las hojas del proyecto | ✔ | «Traer» → `usar_bloques` (añade las que faltan, **no** toca las locales, devuelve las nuevas) |
| Un circuito usa una hoja del proyecto | ✔ | la biblioteca efectiva de las salidas (§7.9) es **proyecto ∪ circuito** (gana la del circuito) |
| Dos versiones frente a frente | ✔ | `compare_versions(project, name, a, b)` = `compara_circuitos(v_a, v_b)` |
| La IU deja elegir contra qué comparar | ✔ | el diálogo «Versiones…» lleva un selector «la actual» o una versión concreta |
| Nada cambia donde no se usa | ✔ | un proyecto sin fila en `project_bloques` es biblioteca vacía; el versionado sigue fotografiando la biblioteca del circuito |

**Pruebas**: 1 de aplicación en `tests/test_eng_persist.py` (publicar, traer,
resolver una hoja solo del proyecto y la BOM aplanada, traer de nuevo no repite),
2 de UI en `tests/test_circuits_bloques_ui.py` («Compartir»/«Traer» y los botones
piden circuito), 4 en `tests/test_circuit_versions_ui.py` (comparar dos versiones
en el diálogo, el «sin diferencias» entre dos, `compare_versions` por el servicio
y el viaje de ida y vuelta), y el recuento de migraciones en
`tests/test_migration.py`. Sin regresiones en el lote de circuitos (dominio, UI,
bloques, cableado, salidas), versión, persistencia, diálogos y arquitectura.

## 2. Decisiones

1. **La biblioteca compartida es una fila por proyecto, no un cambio de dueño.**
   `project_bloques(project, bloques)` guarda el JSON de las hojas; cada circuito
   conserva su columna `bloques` (022) y su copia. Compartir es **publicar** o
   **traer**, explícito y reversible, no un redirección silenciosa de la que
   dependa el circuito sin saberlo.
2. **Compartir publica; traer no pisa.** Publicar reemplaza por la copia que se
   está editando (es lo que se quiere al «compartir»); traer **añade lo que
   falta** y deja intactas las hojas locales, porque una copia del circuito puede
   estar a medias a propósito.
3. **Resolver es proyecto ∪ circuito, con el circuito ganando.** Para las salidas
   (§7.9) la biblioteca efectiva mezcla ambas, así que un circuito puede usar una
   hoja que solo vive en el proyecto sin copiarla; la del circuito manda cuando
   hay dos con el mismo nombre. El **editor** sigue editando la biblioteca local
   (entrar/salir, `agrupa`/`desagrupa`); traer es el puente explícito.
4. **Comparar dos versiones es la misma `compara_circuitos`.** `compare_versions`
   carga los dos netlists guardados y los compara como ya se hacía con
   «versión → actual»: sin lógica nueva, solo un segundo origen. El diálogo gana
   un selector para elegir el otro lado («la actual» por defecto, que conserva el
   caso de §7.12).
5. **El versionado sigue siendo del circuito.** La versión fotografía netlist,
   notas y la biblioteca **del circuito**; la biblioteca del proyecto es un
   contexto del que se copia, no un ingrediente de la foto. Así una versión sigue
   siendo un circuito completo y portable.

## 3. Límites que quedan

Ninguno de los que dejaron las olas 6, 7 y 8. Quedan, del laboratorio, cosas
declaradas en §7.2/§7.7 y no prometidas aquí: **buses** (`A[3:0]`), **reconectar
arrastrando un cable**, y una **biblioteca de hojas editable** como catálogo
propio (hoy entrar/salir edita la del circuito, y compartir la publica).

## Erratas (auditoría 2026-10-17)

- `tests/test_circuit_versions_ui.py` ganó 3 pruebas en esta ola, no 4 (9 en total).
