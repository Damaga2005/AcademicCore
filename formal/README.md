# Demostraciones mecanizadas

## `coq/Distinguir.v`: el comprobador de `distinguir` (DL-8b)

Coq 8.18 (`apt-get install coq` en Ubuntu 24.04). Compilar: `cd formal/coq && coqc Distinguir.v`.
Lo comprueba `tests/test_dl8b_distinguir_coq.py` (`external`, se salta sin `coqc`).

### Qué se demuestra

Para dos máquinas de estados con **cualquier** tipo de estados y de salidas (con igualdad
decidible), cualquier número `n` de combinaciones de entrada y cualesquiera funciones de
transición y de salida, en modo Moore (`moore = true`: se compara la salida del estado) o
Mealy/mezcla (`moore = false`: se compara la salida de cada paso):

| Teorema | Enunciado |
|---|---|
| `check_none_sound` | si `check_none p0 l = true`, ninguna secuencia válida distingue |
| `check_none_complete` | si `l` son exactamente los pares alcanzables desde `p0` y ninguna secuencia distingue, `check_none p0 l = true` |
| `check_seq_correct` | `check_seq p0 cx = true` ⇔ `cx` es válida, distingue y ninguna secuencia válida más corta distingue |

`Print Assumptions` de los tres: *Closed under the global context* (sin axiomas ni
`Admitted`).

### Lo que hay que creerse (base de confianza)

1. **La especificación** `dist` (qué es «distinguir»): en Moore, las salidas de los estados
   alcanzados difieren; en Mealy o mezcla, la secuencia es `s' ++ [c]` y las salidas del paso
   `c` desde el par alcanzado por `s'` difieren. Es la misma definición que el oráculo de
   `tests/test_dl8b_distinguir_exhaustivo.py`. Si la especificación estuviera mal, los
   teoremas demostrarían otra cosa.
2. **Que el modelo Coq sea el código Python.** `check_none`, `chk`, `final` y `check_seq`
   siguen `verificar_distincion` línea a línea, pero la equivalencia **no** está demostrada:
   la contrasta la prueba diferencial (1600 certificados sobre 200 pares de máquinas
   aleatorias de 1–4 estados y 0–2 bits de entrada, Coq evalúa el modelo con `vm_compute`;
   todos coinciden). Diferencias de modelo conocidas: estados y salidas como tipos
   abstractos en lugar de cadenas, y las capas como listas sin repetidos en lugar de
   conjuntos (misma pertenencia). Python además rechaza símbolos que no son enteros
   (`"0"`, `True`), cosa que en Coq no existe (las entradas son naturales).
3. Coq 8.18 y su biblioteca estándar.

Lo que **no** se demuestra: la búsqueda `_distinguir_bfs` (no hace falta para la corrección:
cada respuesta pasa por el comprobador antes de devolverse y, si no se confirma, error); que
el conjunto que devuelve la búsqueda sean los pares alcanzables (lo pide la completitud de la
rama «equivalentes»; lo comprueban las pruebas, no esta demostración).

### Evidencia de que las pruebas no son vacías

- Mutantes del modelo Coq (quitar el par inicial, quitar el cierre, `k < m` en vez de
  `k + 1 < m`, aceptar la secuencia vacía en Mealy, quitar la validez de los símbolos, capas
  que no avanzan): los 6 rompen la demostración (2026-12-04).
- Mutantes de `verificar_distincion` (los mismos cambios en Python): 6 de 6 detectados,
  4 por la prueba diferencial y 2 por una excepción antes de comparar (`distinguir` falla
  cerrado o la simulación da `KeyError`).
