# Gate: CI-6 — el OP sellado de 100 nudos por `corre` (§8.15)

Fecha: 2026-11-12 · Rama `claude/busy-dirac-obs1hy` · Spec `docs/labs/CIRCUITS_LAB.md` §8.15 ·
Gate previo `GATE-CIRCUITS-LAB-CI6-3.md` (su §6 es la lista de partida; este gate trata su
primera fila).

## 1. Veredicto

**El OP de 100 nudos por `corre` (tubería sellada de CI-1) cumple < 20 ms en el contenedor de
esta sesión: 13,1–16,0 ms en 11 pasadas de la prueba `perf`.** Con el código de partida, en el
mismo contenedor y la misma prueba, salían 18,7–25,2 ms en 9 pasadas, y 3 de ellas fallaban el
umbral (el gate anterior midió 25,4–25,5 ms en otra máquina). No se ha medido en otra máquina
ni en los runners de GitHub. No se ha quitado ni relajado ninguna comprobación ni el umbral:
se ha cambiado **cómo** se suma y se elimina en fracciones.

**CI-6 sigue sin cerrarse**: queda el resto de la lista (§5).

## 2. Qué se cambió

Medido primero dónde se iba el tiempo (`cProfile` y cronómetro por función; escalera de 100
nudos): el método principal (serie-paralelo) ~4 ms, el segundo camino nodal ~4,5 ms (Gauss 2,1),
las invariantes de `verifica` ~4,3 ms, el balance de `_op` ~1,4 ms. Los valores de la solución
tienen ~115 cifras pero solo **4 denominadores distintos** en las tensiones y 8 en las
corrientes, y cada suma o producto de `Fraction` hacía uno o dos `gcd` de esos números.

1. **`invariantes.SumaExacta`, `producto` y `suma_exacta`** (nuevos): sumas de productos
   exactos guardados como numerador/denominador **sin reducir**, agrupados por denominador; al
   final, Σ nₖ/dₖ sobre el producto de denominadores en enteros. Un cero (lo normal en una ley
   que se cumple) sale sin ningún `gcd`; si no, uno. Misma `Fraction` que la suma término a
   término. Rechazan `float` como `_exacto`.
2. **`invariantes.kcl`, `kvl`, `balance_potencias`**: las sumas por `suma_exacta`.
   `_exacto` devuelve la misma `Fraction` si ya lo es (es inmutable) en vez de copiarla.
3. **`verificacion._invariantes`**: el balance de potencias acumula los productos de cada
   componente (i²R; (va − vb)·i con su signo) y pasa los dos totales a `comprueba`
   (`balance_potencias` solo usa Σ absorbidas y Σ suministradas: mismos veredictos y textos).
   `_kvl_lazos` acumula las caídas igual. `_escala` compara en enteros.
4. **`metodo_reduccion._comprueba_kcl`** y **`sim_op.potencias_lineales`**: sumas exactas por
   denominador.
5. **`canonicos.gauss`** (el resolutor propio de CI-0/CI-1): acepta filas dispersas
   (diccionarios) además de listas, y elige la columna con menos filas vivas con un
   **montículo perezoso** en vez de recorrer todas las libres en cada paso (misma regla de
   elección; era O(n²) solo en esa búsqueda). La aritmética no cambia.
6. **`metodo_nodal`**: arma la matriz dispersa (antes, 100 × 100 `Fraction` que Gauss volvía a
   recorrer, 10⁴ `bool(Fraction)` por llamada). Misma ecuación.
7. **`metodo_comun.fmt_frac`**: `str(x)` en vez de `f"{x}"` (mismo texto, sin pasar por el
   analizador de formatos de `Fraction`).

Lo que **no** se tocó: qué se comprueba (segundo camino, KCL, KVL por lazos, Tellegen, balance
exacto de `_op`, KCL interna de cada método), los textos de la traza, el umbral de la prueba.

## 3. Evidencia de que no cambia ningún resultado

`tests/test_circuits_ci6_rendimiento_op.py` (269 pruebas, nuevo). Oráculos: el **código
anterior** de `kcl`, `balance_potencias`, `_potencias`, `_kvl_lazos`, `_comprueba_kcl` y `gauss`,
copiado tal cual de `f890020`, y `sum`/`Fraction` de la biblioteca estándar.

- 59 circuitos resueltos por `resolver_dc` (escalera de 100 nudos, escalera con fuente de
  corriente, el circuito «mixto» con R, V, I, E, G, H, F, O y T, 25 redes aleatorias con
  semilla y los lineales del corpus de CI-6): `_invariantes` da **los mismos veredictos con el
  mismo texto** que el código anterior en la solución buena y en tres estropeadas a propósito
  (una corriente + 1/7, una tensión × 1,01, las dos); en la buena todo cumple y en las
  estropeadas algo falla. Lo mismo para `_comprueba_kcl` (mismo mensaje o ninguno).
- Las corrientes de los devanados del transformador, estropeadas una a una: mismo
  desequilibrio que el código anterior (en la solución buena se anulan y no lo distinguirían).
- `verifica` rechaza (`InvarianteRota`) las soluciones estropeadas de 12 circuitos.
- `suma_exacta`, `SumaExacta` y `producto` contra `sum` y `Fraction` en 70 muestras aleatorias
  (hasta 40 cifras, denominadores compartidos y distintos, cancelaciones, enteros, `Decimal`);
  rechazo de `float`.
- `gauss` con filas densas y dispersas contra el `gauss` anterior y contra
  `solve_exact_denso` en 60 sistemas aleatorios (12 con rango deficiente: el mismo
  «singular»); no modifica la entrada; columna vacía → `ZeroDivisionError`.
- `fmt_frac` igual que antes en 200 fracciones; `_escala` igual que el `max` anterior.
- Las pruebas que ya había de CI-0, CI-1 y CI-6 (§6).

**Mutaciones a mano** (16): 11 detectadas por las pruebas; 5 equivalentes, que no cambian
ningún resultado exacto: `n ≥ 0` → `n > 0` al repartir una potencia nula; asignar en vez de
sumar en la fila KCL de un nudo libre (la fila está vacía hasta ahí); quitar la comprobación de
cuenta del montículo (cambia el orden de eliminación, no la solución); no copiar una `Fraction`;
y un `tocadas.add(j)` que era redundante (j ya estaba en el conjunto) y que se ha **quitado**
del código. Una mutación (el signo de los devanados de T) sobrevivía al principio y se añadió
la prueba del transformador estropeado.

## 4. Medido

Contenedor de esta sesión: Linux x86-64, 4 núcleos (Intel Xeon @ 2,30 GHz), Python 3.13.18;
`pytest -o addopts="" -q -p no:cacheprovider -m perf tests/test_circuits_ci6_perf.py -s -k
op_100` (la prueba toma el mejor de 3 llamadas).

| Código | Pasadas | OP 100 nudos por `corre` | Fallan el umbral |
|---|---|---|---|
| partida (`f890020`) | 9 | 18,7–25,2 ms | 3 |
| este gate | 11 | 13,1–16,0 ms | 0 |

Cronómetro por función (mejor de 200 llamadas, 50 en las grandes; escalera de 100; partida
en un `git worktree` de `f890020`, sin otra carga): invariantes 4,82 → 1,97 ms,
`potencias_lineales` 2,18 → 1,34 ms, nodal 4,03 → 3,31 ms, serie-paralelo 3,90 → 3,04 ms,
`resolver_dc` 14,5 → 9,8 ms, `corre` 18,2 → 12,3 ms.

El margen es de ~1,3–1,5× aquí. En una máquina 1,4× más lenta (la del gate anterior lo era
respecto a esta con el código de partida) quedaría en 18–22 ms: **puede no cumplir**. No se ha
medido allí.

## 5. Lo que queda abierto (inventario de §8 tras este gate)

| § | Ítem | Estado |
|---|---|---|
| 8.15 | OP de 100 nudos por `corre` | **cumple aquí** (§4); sin medir en otra máquina ni en CI |
| 8.15 | motores exactos a 100 nudos (AC, transitorio, MC por Newton) | sin cambios: lentos a este tamaño; la simulación usa el rápido desde 40 nudos |
| 8.1/8.2 | cola, resultados parciales y reanudación **en la UI** | no hecho |
| 8.14 | botón «arreglar» en la UI | no hecho (el dominio da `arreglos`) |
| 8.11 | enlace del informe con ejercicio/tema y maestría | no hecho |
| 8.13 | corpus: convertidores conmutados y líneas | no hecho (sin interruptor ni línea en el motor) |
| 8.3 | `pnjlim` | no hecho |
| 8.3 | comprobación de hipótesis de región como paso | parcial |
| 8.4 | temperatura de MOSFET/JFET, `Br(T)`, `EG(T)` | no modelados |
| — | D12 (TR del transitorio exacto arranca con la sonda BE de 5 ps) | hallazgo sin corregir |
| — | CI de GitHub | **no ejecutada** |

## 6. Comprobaciones ejecutadas

Local, Linux, Python 3.13.18. **No es CI.**

| Orden | Resultado |
|---|---|
| `tests/test_circuits_ci6_rendimiento_op.py` | 269 pasan |
| ficheros de CI-0, CI-1 (`ci1`, `ci1_mallas_paralelo`), todos los `test_circuits_ci6_*`, `test_architecture.py`, los de seguridad, `canonic*`, `ecuaciones_ci0`, `mathlab_circuits_ci0`, sin `slow`/`perf`/`external` (antes de la prueba nueva) | 865 pasan, 0 fallos |
| `-m perf tests/test_circuits_ci6_perf.py -k op_100` | §4 |
| mutaciones a mano | §3 |
| suite completa sin `slow`/`perf`/`external`, en 4 grupos de ficheros en paralelo (`pytest -o addopts="" -q -p no:cacheprovider -m "not slow and not perf and not external" $(grupo)`) | 4047 + 4684 + 5454 + 4227 = **18 412 pasan**, 148 saltadas, 1 xfail, **0 fallos** (el fallo de orden de abajo no salió en este reparto) |
| tras editar los documentos durante la suite: `test_circuits_matriz_trazable.py` y las pruebas que leen `CHANGELOG`/`docs/gates` | 813 pasan |

Hallazgo ajeno: `tests/test_circuits_ci12_ui_render.py::test_un_lienzo_sin_datos_no_dibuja_nada`
falla (13 colores en vez de ≤ 2) cuando corre **después** de los ficheros de CI-0/CI-1 en la
misma sesión de pytest, también con el código de partida; solo o en su fichero pasa. Es un
estado compartido de Qt entre pruebas, no este cambio; **no corregido** (no es de CI-6).

No ejecutados: las `slow` (ninguna llama a lo cambiado por su nombre; no comprobado si lo hacen
por dentro), las `external` (ngspice; no tocan lo cambiado), las otras cuatro `perf` de §8.15
(no pasan por lo cambiado) y la CI de GitHub.

## 7. Lo que este gate no prueba

- Que el OP sellado cumpla < 20 ms en otra máquina («portátil medio», runners de GitHub,
  Windows).
- Que las comprobaciones anteriores fueran correctas: el oráculo principal es el código
  anterior, así que se prueba que el comportamiento no cambió.
- Equivalencia fuera de las muestras: los circuitos y sistemas aleatorios llevan semilla fija.
