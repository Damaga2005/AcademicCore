# Demostraciones mecanizadas

## `coq/Distinguir.v`: `distinguir` de DL-8b (búsqueda, comprobador y especificación)

Coq 8.18 (`apt-get install coq` en Ubuntu 24.04; trae OCaml). Compilar:
`cd formal/coq && coqc Distinguir.v`. Lo comprueba `tests/test_dl8b_distinguir_coq.py`
(`external`, se salta sin `coqc` u `ocamlfind`).

### Qué se demuestra

Para dos máquinas de estados con **cualquier** tipo de estados y de salidas (con igualdad
decidible), cualquier número `n` de combinaciones de entrada y cualesquiera funciones de
transición y de salida, en modo Moore (`moore = true`) o Mealy/mezcla (`moore = false`):

| Teorema | Enunciado |
|---|---|
| `check_none_sound` | si `check_none p0 l = true`, ninguna secuencia válida distingue |
| `check_none_complete` | si `l` son exactamente los pares alcanzables y ninguna secuencia distingue, `check_none p0 l = true` |
| `check_seq_correct` | `check_seq p0 cx = true` ⇔ `cx` es válida, distingue y ninguna secuencia válida más corta distingue |
| `bfs_correct` | si la búsqueda da una secuencia, `check_seq` la acepta; si da «equivalentes», su conjunto son exactamente los pares alcanzables y `check_none` lo acepta |
| `bfs_termina` | con \|pares\| + 1 vueltas la búsqueda no se agota (el `while` de Python termina) |
| `spec_equivalentes` | «ninguna secuencia distingue» ⇔ las dos máquinas dan la misma sucesión de salidas con toda sucesión de entradas |
| `spec_mas_corta` | «distingue y ninguna más corta distingue» ⇔ «las sucesiones de salidas difieren y con toda secuencia más corta coinciden» |
| `check_none_libro`, `check_seq_libro` | los resultados del comprobador, en términos de la definición de libro |

`Print Assumptions` de los nueve: *Closed under the global context* (sin axiomas ni
`Admitted`).

Con `bfs_correct`, la comprobación de `distinguir` (que falla cerrado) no puede fallar
nunca: lo que antes era una red de seguridad ahora está demostrado.

### La especificación: definición de libro

`wordM d o x s` es la sucesión de salidas de una máquina Moore desde `x` con la entrada `s`
(la del estado de partida y la de cada estado alcanzado: |s| + 1 salidas); `wordS d o x s`, la
de una Mealy (la de cada paso: |s| salidas; en una mezcla, `FSM.sal`, que en la Moore es la
del estado desde el que se da el paso). Se definen **sobre cada máquina por separado**, sin
máquina producto ni «último paso». Dos máquinas son equivalentes si esas sucesiones
coinciden con toda entrada. `spec_equivalentes` y `spec_mas_corta` demuestran que la
definición de `dist` que usan el comprobador y la búsqueda dice exactamente eso.

### Lo que hay que creerse (base de confianza)

1. **Las seis líneas de `wordM`/`wordS`** (la definición de libro) y el convenio de la
   mezcla (`FSM.sal`). Ya no hace falta creerse `dist`: está demostrado igual a ellas.
2. **Que el modelo Coq sea el código Python.** No hay semántica formal de Python, así que
   esto no se puede demostrar; se contrasta así:
   - el modelo sigue el código línea a línea (búsqueda por capas en los dos, con la
     secuencia testigo de cada par: `camino` en Python, `V` en Coq);
   - **huella** SHA-256 de `verificar_distincion` y `_distinguir_bfs`: si el código cambia
     sin que cambie el modelo, la prueba falla;
   - **diferencial contra el modelo extraído a OCaml** (la extracción estándar de Coq, con
     los naturales como enteros de OCaml): búsqueda y comprobador dan lo mismo en **todas**
     las parejas de máquinas de 1–2 estados, 0–1 bits de entrada y 1 de salida (107 572
     parejas, 3 378 168 certificados: todos los conjuntos de pares y todas las secuencias
     hasta longitud 3) y en 3000 parejas aleatorias de 1–6 estados y 0–2 bits (30 000
     certificados; un tercio, copias renombradas, equivalentes o casi);
   - la búsqueda por capas da lo mismo que la de cola anterior (copiada en la prueba) en
     todas esas parejas.
   Diferencias de modelo conocidas: estados y salidas como tipos abstractos en lugar de
   cadenas; conjuntos como listas sin repetidos (misma pertenencia); `fuel` en el bucle
   (demostrado que no se agota); Python además rechaza símbolos que no son enteros (`"0"`,
   `True`) y valida las máquinas antes de buscar, cosa que en Coq no existe.
3. La extracción a OCaml solo se usa para el diferencial (no para la demostración).
4. Coq 8.18 y su biblioteca estándar.

### Evidencia de que las pruebas no son vacías (2026-12-04)

- Mutantes del modelo Coq, que **rompen la demostración**: comprobador, 6 de 6 (quitar el
  par inicial, quitar el cierre, `k < m` en vez de `k + 1 < m`, aceptar la vacía en Mealy,
  quitar la validez, capas que no avanzan); búsqueda, 5 de 5 (Moore mira el par de antes,
  Mealy sin la última entrada, testigo con otra entrada, no añadir a la frontera, no
  comparar el par inicial en Moore); definiciones, 3 de 3 (Moore sin la salida inicial,
  Mealy con la salida del estado siguiente, `dist` de Moore con el estado anterior).
- Mutantes del código Python, que **detecta el diferencial** con el modelo extraído (sin la
  comparación con la búsqueda antigua): búsqueda, 6 de 6; comprobador, 6 de 6 (4 por el
  diferencial y 2 por una excepción antes de comparar). Además, cualquier cambio del código
  lo detecta la huella.
