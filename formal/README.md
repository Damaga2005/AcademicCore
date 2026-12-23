# Demostraciones mecanizadas

## `coq/Distinguir.v`: `distinguir` de DL-8b (búsqueda, comprobador y especificación)

Coq 8.18 (`apt-get install coq` en Ubuntu 24.04; trae OCaml). Compilar:
`cd formal/coq && coqc -Q . AC Distinguir.v`. Lo comprueba `tests/test_dl8b_distinguir_coq.py`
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

### El código que se ejecuta es la extracción de la demostración

Desde el 2026-12-04 el comprobador y la búsqueda de `distinguir` **no están escritos a
mano**: `src/academic_core/domain/digital/seq/_distinguir_extraido.py` lo genera
`tools/coq_a_python.py` a partir de las mismas definiciones de `Distinguir.v` sobre las que
están los teoremas (`tabla_check_none`, `tabla_check_seq`, `tabla_bfs`, que instancian el
modelo con estados y salidas naturales y funciones dadas por tablas):

1. `coqc` compila la demostración (y falla si aparece un axioma);
2. la extracción estándar de Coq (`Extraction Language JSON`) escribe el programa;
3. el traductor lo pasa a Python sin optimizar nada (cada valor es una tupla
   `(constructor, args…)`, también naturales, booleanos y listas; funciones currificadas;
   `match` y `let` como lambdas). Lo que no reconoce lo rechaza (falla cerrado).

`verificar_distincion` y `_distinguir_bfs` solo validan las máquinas, las pasan a tablas
(índices de estados y salidas), llaman al código extraído y traducen la respuesta.
`test_el_codigo_es_la_extraccion_de_la_demostracion` regenera el archivo desde cero y exige
que salga idéntico. Regenerar: `python tools/coq_a_python.py` (`--comprobar` solo compara).

**Coste:** el código extraído es más lento (naturales unarios, tuplas): una llamada con 16
estados tarda ~20 ms y con 64 estados y 8 combinaciones ~2 s; la prueba exhaustiva de
`test_dl8b_distinguir_exhaustivo.py` pasa de ~13 s a varios minutos.

### Lo que hay que creerse (base de confianza) y por qué no se puede reducir a cero

«Que no quede nada sin demostrar» en sentido absoluto no es posible: toda demostración
mecanizada descansa en algo que no demuestra ella misma (como mínimo, el comprobador de
pruebas y la máquina que lo ejecuta). Lo que queda, y cómo se contrasta:

1. **Las seis líneas de `wordM`/`wordS`** (la definición de libro) y el convenio de la
   mezcla (`FSM.sal`). `dist` ya no hay que creérsela: está demostrada igual a ellas. La
   definición de libro es lo que se quiere decir; no hay nada «más arriba» contra lo que
   demostrarla.
2. **El núcleo de Coq 8.18.** Se reduce lo que hay que creerse así: `coqchk`, el
   verificador independiente de Coq (otro programa, sin elaborador ni tácticas), vuelve a
   comprobar el `.vo` (`test_coqchk_reverifica_la_demostracion`: sin axiomas, sin
   type-in-type, sin puntos fijos inseguros, sin positividad supuesta). Si el núcleo y
   `coqchk` estuvieran mal los dos de la misma manera, no se vería.
3. **La extracción de Coq, el traductor JSON → Python y el puente de `fsm.py`, juntos,
   verificados respuesta a respuesta por el núcleo de Coq**
   (`test_el_nucleo_de_coq_confirma_las_respuestas`): cada respuesta de la API pública
   (`distinguir` y `verificar_distincion`, con nombres de estados), pasada a tablas por la
   prueba (no por `fsm`), se escribe como un teorema `… = true := eq_refl` sobre las
   definiciones demostradas, y el núcleo lo comprueba **calculando** (sin extracción ni
   traductor), y después otra vez `coqchk`. Así se hace con todas las parejas de 1–2 estados
   y 0–1 bits (búsqueda y 5 certificados cada una) y con las 3000 aleatorias de 1–6 estados
   (búsqueda y 10 certificados): 678 432 teoremas, ~8,5 min con 4 procesos. Control: una respuesta falseada de búsqueda y otra de
   comprobador las rechaza el núcleo. Es verificación **de esas respuestas**, no de todas
   las posibles: para máquinas fuera de esos conjuntos, la extracción y el traductor siguen
   siendo lo que hay que creerse.
4. **El traductor JSON → Python**, además (~150 líneas, genérico: no sabe nada de máquinas). Se
   contrasta con la extracción **a OCaml** (el traductor estándar de Coq, independiente del
   nuestro): búsqueda y comprobador dan lo mismo en **todas** las parejas de máquinas de
   1–2 estados, 0–1 bits de entrada y 1 de salida (107 572 parejas; todos los conjuntos de
   pares y todas las secuencias hasta longitud 3 como certificados) y en 3000 parejas
   aleatorias de 1–6 estados y 0–2 bits (un tercio, copias renombradas).
5. **El puente de `fsm.py`**, además (máquinas → tablas, naturales ↔ enteros, respuesta → nombres
   de estados). Se contrasta con el código escrito a mano anterior (comprobador y búsqueda
   con cola, copiados en la prueba) en esas mismas parejas, y con el oráculo independiente
   de `test_dl8b_distinguir_exhaustivo.py`. Python además rechaza antes símbolos que no son
   enteros (`"0"`, `True`), estados desconocidos y máquinas incompatibles: eso no existe en
   el modelo Coq.
6. **CPython y el hardware.** Las respuestas comprobadas por el núcleo cubren también lo
   que hizo CPython en esos casos; en los demás, no.

Diferencias de modelo conocidas: estados y salidas como índices (en el teorema general, de
cualquier tipo con igualdad decidible); conjuntos como listas sin repetidos; `fuel` en el
bucle (demostrado que no se agota: `bfs_termina`, y `tabla_bfs` usa `nA·nB + 1`).

### Evidencia de que las pruebas no son vacías (2026-12-04)

- Mutantes del modelo Coq, que **rompen la demostración**: comprobador, 6 de 6 (quitar el
  par inicial, quitar el cierre, `k < m` en vez de `k + 1 < m`, aceptar la vacía en Mealy,
  quitar la validez, capas que no avanzan); búsqueda, 5 de 5 (Moore mira el par de antes,
  Mealy sin la última entrada, testigo con otra entrada, no añadir a la frontera, no
  comparar el par inicial en Moore); definiciones, 3 de 3 (Moore sin la salida inicial,
  Mealy con la salida del estado siguiente, `dist` de Moore con el estado anterior).
- Mutantes del código Python escrito a mano anterior (ronda del 2026-12-04, antes de
  sustituirlo por la extracción), que detectaba el diferencial con el modelo extraído:
  búsqueda, 6 de 6; comprobador, 6 de 6.
