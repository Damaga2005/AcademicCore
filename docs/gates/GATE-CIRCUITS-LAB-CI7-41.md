# Gate: CI-7 ola 41 — entradas lógicas independientes y enlace traza ↔ esquema (§8.9.1, §8.9.3)

Fecha: 2026-11-13 · Rama `claude/elegant-lamport-s5i0jd` · Spec §8.9.1 («Formas de onda: varios carriles analógico
**y digital**») y §8.9.3 («enlace con esquema: clic en traza resalta el nodo **y viceversa**») · Matriz
`CIRCUITS_CI7_MATRIX.md`, §1, §2 y §5 (parciales n.º 1 y 2 tras la ola 39).

## 1. Veredicto

**Las dos filas pasan de parcial a hechas, con los límites de abajo. Se separa como hueco lo que no se ha hecho
(el enlace con el editor de esquemas del proyecto y con los diálogos I-V, Smith y trazador). Ya no queda ningún
parcial dentro de la fila de CI-7; CI-7 sigue en cierre parcial**: queda ese hueco, nada se ha visto en pantalla
real y la CI de GitHub no corre.

### 1.1 Entradas lógicas independientes (§8.9.1)

Hasta ahora el único carril digital era el **derivado** de un canal analógico (ola 37). Ahora el osciloscopio tiene
entradas lógicas propias, como un osciloscopio de señal mixta:

- **Sondas lógicas** (`ui/scope.py`, campo «Lógicas»: `D0=in, D1=out`): cada una es una sonda de tensión propia
  (`logic:D0`) en un segundo osciloscopio `logic` con la **misma ventana y el mismo disparo** que el analógico
  (`SimulationPanel._con_logicas`). No ocupan canales analógicos. Una red que no está en el circuito no se sondea y
  se dice; un texto mal escrito tampoco corre.
- **Familia lógica** (`circuits/entradas_logicas.py::FAMILIAS`): TTL, CMOS 5 V, LVCMOS 3,3/2,5/1,8 V o
  personalizada. `≤ V_IL` es 0, `≥ V_IH` es 1 y **entre los dos, X** (la banda indefinida se ve, al contrario que en
  el comparador con histéresis de la ola 37). Los cambios son los cruces exactos de `V_IL` y `V_IH` sobre la recta
  entre muestras.
- **Bus** (`bus`, `formatea`): las entradas en el orden escrito (la primera es el bit 0), en hex, dec o bin; un
  tramo con algún bit X vale X (no se inventa valor). Se rotulan los 200 primeros tramos.
- **Vectores CSV** (`importa_logico_csv`): `t, D0, D1, …` con 0/1/X/Z (Z se lee X), con retención de orden cero.
  Sirven sin circuito: son entradas independientes de verdad.
- **Carril propio** debajo de la forma de onda, con el zoom y el desplazamiento del tiempo enlazados (como los
  carriles apilados).

### 1.2 Enlace traza ↔ esquema (§8.9.3)

- **Traza → red**: además de lo de la ola 39 (osciloscopio, Bode, Nyquist, Nichols, espectro), ahora barrido,
  histograma, dispersión, ojo y las entradas lógicas (también sus tramos X). La «sonda única» de una corrida es la
  única sonda analógica de tensión, o `vout` (`_sonda_unica`).
- **Red → trazas** («y viceversa»): un clic en un pin o un cable del esquema de la corrida
  (`SchematicView.elige_red`, señal `red_elegida`, `red_en`) marca la red y resalta, en cada gráfica, la curva de
  cada sonda que la mide (`circuits/enlace_esquema.py`); en las gráficas de una sola sonda, su curva principal si esa
  sonda mide la red. La etiqueta dice qué sondas y qué trazas; una red que no mide nadie (p. ej. tierra) lo dice.

### 1.3 Defecto evitado

La sonda real ×1/×10 (ola 17) carga cada canal de todos los osciloscopios de la corrida. Sin un filtro, las sondas
lógicas habrían añadido otra carga a su red. Ahora se toman ideales (`_corre_real` no se las pasa a
`carga_instrumentos`). Lo detectó la mutación que sobrevivía (§2).

### 1.4 Límites declarados

- Los flancos de las sondas lógicas están en la **rejilla de presentación** del osciloscopio (interpolación lineal
  entre sus muestras), no en el paso interno del motor.
- Las sondas lógicas son ideales (no cargan). No hay disparo por patrón lógico ni decodificación de protocolos.
- Se resalta **una** curva por gráfica (la primera de la sonda; en una entrada con tramos X, el primer tramo).
- Una sonda diferencial cuenta por su nodo +.
- **Hueco** (fila nueva de la matriz): el editor de esquemas del proyecto no recibe ni manda la red; la I-V se abre en
  un diálogo sin esquema; Smith y trazador no tienen circuito simulado detrás (no aplica).

## 2. Evidencia

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci7_ola41_entradas_logicas.py` | **9** |
| `test_circuits_ci7_ola41_vista_enlace.py` | **11** |
| **Total** | **20** |

| Qué | Oráculo (no es el código probado) |
|---|---|
| `nivel_logico` | 60 trazas aleatorias (semilla 41): la recta a trozos con `Fraction` en una rejilla de 3000 puntos, clasificada aquí; los tramos cubren la traza sin huecos ni solapes; en cada cambio la recta vale exactamente un umbral (10⁻⁴⁰) |
| diferencial | los cambios coinciden con los cruces de `V_IL`/`V_IH` de `cursores.cruces` (ola 29), 40 trazas |
| senoide | 2,5 + 2,5·sin: niveles 1, X, 0, X, 1 y el primer cambio en `(π − asin(−0,2))/2π` (10⁻⁵) |
| `bus` | 40 grupos de 1–4 canales aleatorios: el valor compuesto aquí bit a bit en 800 instantes |
| CSV | retención de orden cero escrita a mano; 6 ficheros mal formados rechazados |
| página | RC al escalón con `D0=out, D1=in`: los cambios de D1 coinciden con los cruces de 0,8 y 2,0 V del canal **analógico** `vin` de la misma corrida (10⁻³⁰), y con una familia personalizada 0,2/0,3 V con los de esos niveles; D0 es 0 en toda la ventana y `max(vout) < 0,8 V`; la ventana es la del osciloscopio; `D2=no_existe` se avisa y no se sondea |
| carga | con la sonda ×10, `vout` sale idéntico con y sin dos entradas lógicas sobre `out` |
| enlace | red `out` → `vout` (osciloscopio), `D0` (lógicas) y el espectro; red `in` → `vin` y el espectro **no** (es de `vout`); tierra → ninguna; clic **real** (QTest) en el pin 2 de R1 → `out`; clic en el ojo → `out`; en el barrido DC y en el histograma y la dispersión del Monte Carlo → `n2` |

**Mutaciones a mano: 22 diseñadas, 22 ejecutadas, 22 detectadas** (12 en `entradas_logicas`: `≤`/`≥` de los
umbrales, el signo del cruce, la fórmula del corte, la fusión de tramos, el orden de los bits, X en el bus, el
intervalo común, Z, el tiempo que baja, el ancho hex y los nombres repetidos; 2 en `enlace_esquema`; 8 en las vistas
y la página). Una (el filtro de carga de las sondas lógicas) **sobrevivió** a la primera pasada: la prueba solo
miraba la lista de cargas. Se cambió por la comparación de `vout` con y sin entradas lógicas y ahora se detecta.

## 3. Lo que no se ha demostrado

- Nada se ha visto en pantalla real: el carril lógico, los tramos X punteados, los rótulos del bus y el resaltado.
- No se ha medido el rendimiento del carril lógico con muchas transiciones (se rotulan 200 tramos del bus, pero las
  curvas se pintan todas).
- La CI de GitHub no se ejecutó.

## 4. Comandos

```
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola41_*.py -q -o addopts="" -p no:cacheprovider
```
Resultado observado: 20 pasan.

Batería amplia (local, no CI): todos los `tests/test_circuits_ci7_*.py` más todos los ficheros que importan el
osciloscopio, el esquema (`ui.schematic`, `SchematicView`, que usa también el editor), la página de simulación,
`ui.circuits` y las demás vistas tocadas en las olas 40–41 (99 ficheros), y `test_circuits_matriz_trazable.py`, con
`-m "not slow and not perf and not external"`: **1910 pasan, 0 fallos**, 2 saltadas, 7 deseleccionadas (708 s). Tras
editar los documentos se repitieron la matriz trazable y las pruebas de las olas 40–41: 53 pasan. **No** se ejecutó
la suite completa, ni `slow`/`perf`/`external`, ni la CI de GitHub.
