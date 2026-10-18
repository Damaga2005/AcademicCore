# Gate: CI-4 §7.12 ola 6 — Versiones ligeras del circuito

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.12 (versionado ligero) y
§7.13 (persistencia) · Código: `domain/engineering/circuits/bloques.py`
(`compara_circuitos`), `infrastructure/engineering.py` (tabla y repo),
`infrastructure/migrations/023_circuit_versions.sql`, `application/engineering.py`
(pasos), `ui/versions.py` (diálogo) y `ui/engineering.py` (botones).

Sexta ola de CI-4: cierra el **límite 1** de `GATE-CIRCUITS-LAB-CI4-5.md`
(«sin versionado», que ya venía del límite 4 de `GATE-CIRCUITS-LAB-CI4-4.md`).
Los bloques ya persisten; ahora el circuito entero se puede **fotografiar**,
**mirar qué cambió** y **volver a una versión**. Es, a la vez, el versionado
ligero de §7.12 y la **IU de `compara`**.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Guardar una versión del circuito | ✔ | «Guardar versión»; migración 023 (`circuit_versions`), `save_version` con número `max+1` |
| Ver la lista de versiones | ✔ | «Versiones…»; `list_versions` (n.º, etiqueta, fecha, tamaño) |
| Comparar una versión con la actual | ✔ | `compara_circuitos` (dominio) sobre la foto y el circuito de ahora; el diálogo muestra la lista en lenguaje llano |
| Volver a una versión | ✔ | «Restaurar»; devuelve netlist, notas **y biblioteca de hojas** |
| La historia está acotada | ✔ | se podan las más antiguas (`keep`, por defecto 50); «versión ligera», no un almacén de documentos |
| La foto incluye la biblioteca de bloques | ✔ | restaurar una versión que tenía una hoja la devuelve |

**Pruebas**: 6 nuevas de UI en `tests/test_circuit_versions_ui.py` (guardar,
botones, diálogo que lista/compara/restaura, sin cambios, restaurar desde el
panel, sin versiones), 3 de persistencia en `tests/test_eng_persist.py` (guardar
→ comparar → restaurar, poda, y la foto conserva la biblioteca) y 2 de dominio en
`tests/test_circuits_bloques_edicion.py` (`compara_circuitos` es la parte de
dentro de `compara`, y ve las notas). Además `test_migration.py` fija 23
migraciones, `test_persistence.py` deja de llevar la cuenta a mano y
`test_ux_dialogs.py` exige copia para los formularios nuevos («Bloque»,
«Transformar», «Versión»). Sin regresiones: 352 verdes en el lote (bloques,
CI-3/CI-4 dominio y UI, lienzo, editor, arquitectura, seguridad, UX/UI de
ingeniería, diálogos, persistencia y migración).

## 2. Decisiones

1. **Una versión es una foto completa, no un delta.** Cada fila guarda el
   netlist, las notas y la biblioteca de hojas tal como estaban. Restaurar es
   reescribir el circuito actual con esa foto: no hay que reproducir una cadena
   de cambios ni puede quedar un medio-estado al fallar un paso intermedio.
2. **El versionado es del circuito y es ligero.** La tabla `circuit_versions`
   se indexa por `(project, name, version)`; el número sale de `max+1` y las más
   antiguas se **podan** (por defecto las 50 últimas). Es la «copia de
   seguridad» de §7.12, no un sistema de control de versiones.
3. **`compara_circuitos` es la parte de dentro de `compara`.** La comparación de
   dos netlists (altas, bajas, renombrados inequívocos, cambios y notas) ya
   existía dentro de `compara(a, b)` de bloques; se extrae a
   `compara_circuitos(a, b)` y `compara` la reutiliza, así que dos versiones de
   un circuito se comparan con **el mismo criterio** que dos versiones de una
   hoja — sin duplicar la lógica ni divergir.
4. **Restaurar no borra la historia.** Volver a `v3` **escribe** el circuito
   actual con esa foto; la lista de versiones no se toca, así que el número
   sigue creciendo y se puede volver atrás de la vuelta atrás. Deshacer
   (`Ctrl+Z`) no cubre la restauración: se limpia el historial del nivel porque
   el circuito entero ha cambiado.
5. **El diálogo no tiene lógica de dominio.** `VersionsDialog` recibe las filas
   y una función `comparar(version)`; el panel —el único que habla con la
   aplicación— se la inyecta. Es una vista, se prueba sola y no puede dejar a
   medias una operación del servicio.

## 3. Límites que quedan (para las olas siguientes)

1. **Salidas (§7.9)** pendientes: BOM, netlist con jerarquía y informe de
   práctica.
2. **El cable explícito (A4)** sigue aparcado: el nudo es la conexión y dos pines
   están unidos si comparten red.
3. **La biblioteca no se comparte entre circuitos del mismo proyecto**: cada
   circuito tiene su propia copia de las hojas que usa, y sus versiones.
4. **Las versiones no se comparan entre sí** (solo una versión con la actual):
   `compara_circuitos` lo permitiría, pero la IU ofrece de momento el caso que
   pide §7.12 («¿qué he cambiado desde esta foto?»).

## Erratas (auditoría 2026-10-17)

- `compara` no llama a `compara_circuitos`: las dos comparten el núcleo `_diferencias_componentes` y cada una repite la comprobación de notas. Mismo criterio, pero no hay reutilización directa.
- `test_migration.py` fija ahora 24 migraciones (la 024 llegó después); 23 era correcto al escribir este gate.
