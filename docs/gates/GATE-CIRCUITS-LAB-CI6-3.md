# Gate: CI-6 — rendimiento de §8.15 y lo que quedaba de la segunda auditoría

Fecha: 2026-11-12 · Rama `claude/optimistic-feynman-bp683c` · Spec `docs/labs/CIRCUITS_LAB.md`
§8.3–§8.8, §8.14, §8.15 · Gate previo `GATE-CIRCUITS-LAB-CI6-2.md` (su §5 y su §6 son el
punto de partida de este).

## 1. Veredicto

**CI-6 sigue sin cerrarse formalmente.** De los cinco objetivos de §8.15 que mide
`test_circuits_ci6_perf.py`, **cuatro se cumplen** en la máquina de medida y **uno no**
(el OP de 100 nudos por `corre`, con el sellado de CI-1: ~25 ms frente a < 20 ms). De la
lista de §6 del gate anterior se cierran en el dominio las excitaciones (seno amortiguado,
ruido, CSV), los códigos «paso mínimo» y «oscilación numérica» con sus arreglos, la
temperatura (Is, β, R), el ruido de cuantización y de fase en `corre`, el contraste del
modelo π con el dispositivo completo y una cola de simulaciones en hilo aparte en la capa
de aplicación. Quedan abiertos (§6): la integración en la UI, el enlace del informe con
ejercicio/maestría, el corpus de convertidores y líneas, `pnjlim` y la CI de GitHub.

## 2. Rendimiento (§8.15)

### 2.1 Qué se cambió

1. **Álgebra exacta dispersa** (mismos resultados exactos):
   - `mna.linear.solve_exact`: eliminación dispersa (filas como diccionarios, pivote tipo
     Markowitz: columna con menos candidatas, fila con menos no nulos). El Gauss-Jordan denso
     original queda como `solve_exact_denso` y es el que usa `grafo_solver` (segundo camino
     T6-2), así que los dos caminos ya no comparten tampoco el álgebra lineal.
   - `canonicos.gauss` (el resolutor propio de CI-0/CI-1): disperso, columna con menos filas
     vivas y pivote de mayor módulo (otro criterio y otro código que `solve_exact`).
   - Ensamblado MNA con un cero compartido (`Fraction` es inmutable); residuo KVL en enteros
     sobre el denominador común (igual `Fraction` que la suma término a término).
2. **Tubería de CI-1** (el OP sellado): el plan serie/paralelo se mantiene al día en vez de
   rehacerse en cada fusión (era O(n²)) y se recuerda entre `aplicable` y `ejecuta` por la
   estructura del circuito; la KCL de la reducción y la de cada grupo del nodal recorren cada
   pieza una vez (eran nudos × piezas); la conversión `Quantity → Fraction` se recuerda; los
   residuos relativos exactamente nulos no se dividen; dos caminos exactos iguales no se miden.
3. **`mna.analysis.substitute`** copiaba un circuito en O(n²) (`Circuit.add` rehace el
   conjunto de referencias en cada alta): 2,5 s de los 4 de un Monte Carlo de 50 nudos.
4. **Motor rápido** `mna/rapido.py` (nuevo): coma flotante IEEE con LU dispersa propia (sin
   numpy, que no es dependencia de ejecución), pivote Markowitz con umbral 0,1 y fallo
   cerrado bajo 10⁻¹³·escala. Reutiliza la validación y los sellos estáticos de
   `build_mna_problem` y añade C y L: AC (`G + jωC`, `−jωL`), transitorio BE/TR de paso fijo
   (la matriz se factoriza una vez por trozo) y OP; `OpRepetido` para el Monte Carlo
   (corrige solo los sellos de las R, V e I que cambian). Dominio: lineal; rehúsa
   (`NoSoportado`) D/Q/M/J y H/F controladas por una fuente de corriente.
5. **Elección de motor en `corre`** (`motor = "auto" | "exacto" | "rapido"`): `auto` usa el
   rápido desde **40 nudos** si el circuito cabe en su dominio y el análisis lo admite (AC;
   TRAN con BE/TR de paso fijo; MC por OP); si no, el exacto, como antes. Pedir `rapido`
   donde no cabe se rehúsa. El motor usado va en `medidas["motor"]` y en la traza.
   Segundos caminos con el rápido: **AC**, la solución en la frecuencia media metida en el
   `A x = b` que ensambla el motor de CA (`ac.problem`, otro código) con residuo relativo
   ≤ 10⁻⁹; **TRAN**, TR contra TR/2 (como el exacto); **MC**, la primera muestra contra
   `solve_linear_dc` (fracciones) a 10⁻⁹ relativo + 10⁻¹² V.
6. **Pruebas `perf`**: ahora miden la operación de la simulación, `corre(...)`, con todo lo
   que hace (elección de motor, segundo camino, medidas). Antes medían directamente los
   motores exactos (`frequency_response`, `solve_transient`, Newton por muestra), que **no
   han cambiado** y siguen lejos de los objetivos a estos tamaños (las cifras del gate
   anterior siguen valiendo para ellos). Los umbrales no se han tocado.

### 2.2 Medido

Contenedor de esta sesión: Linux x86-64, 4 núcleos (Intel Xeon @ 2,10 GHz), Python 3.13.18,
sin otra carga; `pytest -m perf tests/test_circuits_ci6_perf.py -s`, dos pasadas.

| Operación (§8.15) | Objetivo | Antes (gate CI6-2) | Ahora | Veredicto |
|---|---|---|---|---|
| OP 100 nudos, motor `solve_linear_dc` (fracciones) | < 20 ms | 394 ms | 12,8–16,5 ms | cumple |
| OP 100 nudos por `corre` (sellado CI-1, con pasos y segundo camino) | < 20 ms | 81 ms | 25,4–25,5 ms | **no cumple** |
| AC 200 puntos, 100 nudos (`corre`, motor rápido, con contraste y métricas) | < 300 ms | > 900 s¹ | 0,135–0,144 s | cumple |
| Transitorio 10⁴ pasos, 50 nudos (`corre`, motor rápido, con TR/2) | < 2 s | > 900 s¹ | 1,08–1,89 s² | cumple |
| Monte Carlo 10³ muestras OP, 50 nudos (`corre`, motor rápido) | < 5 s | 834,5 s¹ | 0,69–0,99 s | cumple |

¹ El gate anterior medía el motor exacto directamente; esos motores no han cambiado.
² 1,42 y 1,89 s antes de pasar a listas el estado del bucle por paso; 1,08 y 1,29 s después.
El margen es de 1,5–2× en esta máquina: en un equipo más lento o en los runners de GitHub
(Windows incluido) puede no cumplir; **no se ha medido allí**.

No medidas aquí (otras filas de §8.15): redibujo del esquema a ≥ 60 fps y gráfica de 10⁶
puntos (CI-4 §7.12 y CI-7).

### 2.3 Evidencia de que no cambia ningún resultado

- `test_circuits_ci6_rendimiento_algebra.py` (219): `solve_exact` frente a `solve_exact_denso`
  en 40 sistemas aleatorios y 25 singulares/inconsistentes (misma solución exacta, estado y
  rango); `gauss` frente al denso (30); el plan serie/paralelo frente a la implementación
  anterior copiada como oráculo en 120 redes aleatorias y la escalera de 100 (misma secuencia
  de fusiones); la memoria del plan no reutiliza un circuito cambiado.
- `test_circuits_ci6_rapido.py` (78): LU dispersa frente a fracciones (60 sistemas reales y
  complejos, singulares y casi singulares); OP frente a `solve_linear_dc` con E, G, H, F, O,
  T e I; AC frente a `frequency_response` (10⁻¹¹) y al RC cerrado (10⁻¹⁴); transitorio frente
  a `solve_transient` (BE 10⁻⁹; TR 10⁻⁸, ver D12) y orden 2 de TR en el RC; `corre` con
  `exacto` y `rapido` iguales en AC (10⁻⁹ dB), TRAN con cruces, `ic` y `op` (10⁻⁸ V; cruce a
  10⁻⁹ s) y MC (10⁻¹²); el contraste AC y el de MC **detectan** un motor rápido estropeado a
  propósito; la elección por tamaño (39 nudos exacto, 40 rápido).
- Suite completa (§7): las pruebas existentes de CI-0…CI-6 siguen pasando.
- Mutaciones a mano (§7).

## 3. Lo cerrado de la lista de §6 del gate anterior

| § | Ítem | Hecho | Pruebas |
|---|---|---|---|
| 8.5 | seno amortiguado con fase | onda `dsine` (VO VA FREQ TD THETA PHASE de SPICE); tipo nuevo para que los caminos exactos que leen `sine` no ignoren el amortiguamiento (lo rehúsan con nombre); `td` es un quiebro | `test_circuits_ci6_resto.py`: fórmula cerrada a 10⁻¹² en los dos motores |
| 8.5 | ruido blanco gaussiano | onda `noise` (vo, na, nt, seed): muestras N(0,1) sembradas cada `nt`, en recta entre ellas; cada muestra es un quiebro; caché con cerrojo (hilos) y tope de 10⁶ muestras | reproducibilidad, interpolación, media y σ con su error típico, dos motores, dos hilos |
| 8.5 | CSV | `sim_transitorio.onda_csv(texto)` → PWL (coma, punto y coma con coma decimal, espacios; cabecera y comentarios; rehúsa con la fila lo que no es creciente o numérico; tope de filas) | igual al PWL escrito a mano, también por `corre` |
| 8.14 | «paso mínimo alcanzado» | `SimulacionPasoMinimo`, **AC-SIM-005**, con arreglos (BDF2, BE, h/10) | adaptativo con tolerancias imposibles |
| 8.14 | «oscilación numérica» | `SimulacionOscilacion`, **AC-SIM-006**, si TR zigzaguea (≥ 8 alternancias) y TR/2 no lo confirma; si TR/2 lo confirma, aviso en `medidas["avisos"]`; heurística declarada | RC con τ = h/100; detector sobre secuencias sintéticas |
| 8.14 | botón «arreglar» (parte de dominio) | `sim_control.arreglos(exc)`: cambios de parámetros propuestos por AC-SIM-003/005/006 | sí; **el botón de la UI no está hecho** |
| 8.4 | temperatura | `TEMP` con `modelo_t` opcional (SPICE): Is(T) del diodo y del BJT, Bf(T) con XTB, R(T) con TC1/TC2; sin `modelo_t`, solo Vt (como antes) | diodo contra Lambert W con Is(T) (10⁻¹⁰ V), R(T), BJT a 60 cifras |
| 8.8 | ruido de cuantización y de fase en `corre` | `sim_ruido.cuantizacion` (q/√12, sobremuestreo, SNR ideal, ENOB con el ruido del circuito; segundo camino: un cuantizador real sobre una rampa en fracciones da exactamente q²/12·(1+2/M²)) y `sim_ruido.ruido_fase` (Leeson y jitter integrado: integral cerrada contra Simpson en log f); `corre("NOISE", {"cuantizacion": …, "ruido_fase": …})` | fórmulas a mano y `mpmath.quad` |
| 8.6 | modelo π frente al dispositivo completo (< 2 % en MF) | `sim_ac.contrasta_hibrido_pi`: π de libro (gm = \|IC\|/(Nf·Vt), rπ = Bf/gm, IC del OP no lineal) por el motor de CA lineal frente a `solve_small_signal_ac`; rehúsa un BJT fuera de activa | EC a 10 kHz: 2·10⁻¹² relativo; saturación rehusada |
| 8.1/8.2 | cola en hilo aparte (parte de aplicación) | `application/simulacion_cola.ColaSimulacion`: en orden, cancelar pendiente o en curso, plazo, progreso, código y arreglos de cada fallo, `cierra()` sin hilos vivos | `test_circuits_ci6_cola.py` (6); **ninguna pantalla la usa** |

## 4. Defectos y hallazgos

| # | Qué | Estado |
|---|---|---|
| D10 | `substitute` copiaba en O(n²) (`Circuit.add` rehace el conjunto de refs en cada alta) | corregido en `substitute`; `Circuit.add` no se toca (una prueba muta `components` por índice y una caché sería frágil) |
| D11 | `K_SOBRE_Q` y `Vt(T)` a 28 cifras (división al importar y producto con el contexto por defecto); también `razon − 1` en el modelo térmico | corregido (50 cifras); lo detectó el oráculo a 60 cifras de la prueba del BJT |
| D12 | el transitorio exacto arranca TR con iC(0) y vL(0) de una **sonda BE de 5 ps**: con una fuente con pendiente en t = 0 eso mete O(5 ps·dV/dt) en vL(0), que TR arrastra (≈ 10⁻⁸ V en la prueba) | **hallazgo, no corregido** (motor certificado de otra fase); el rápido usa los valores consistentes exactos; documentado en la prueba |
| D13 | la numeración lexicográfica de nudos (n0, n1, n10, n100…) hacía rellenar las eliminaciones en orden natural | resuelto con el pivote por número de candidatas |

## 5. Pruebas nuevas

`test_circuits_ci6_rendimiento_algebra.py` (219), `test_circuits_ci6_rapido.py` (78),
`test_circuits_ci6_resto.py` (24), `test_circuits_ci6_cola.py` (6); `test_circuits_ci6_perf.py`
reescrita (5, `perf`).

## 6. Lo que queda abierto (inventario de §8 tras este gate)

| § | Ítem | Estado |
|---|---|---|
| 8.15 | OP de 100 nudos por `corre` (sellado CI-1) | **no cumple** (~25 ms): son tres pasadas exactas independientes (método con pasos, segundo camino, invariantes) en fracciones de ~110 cifras; bajarlo pide rehacer la verificación de CI-1 |
| 8.15 | motores exactos a 100 nudos (AC, transitorio, MC por Newton) | sin cambios: lentos a este tamaño; la simulación usa el rápido desde 40 nudos |
| 8.1/8.2 | cola, resultados parciales y reanudación **en la UI** | no hecho: la cola existe en `application` pero el panel de simulación corre por el servicio del laboratorio; sin parciales ni reanudación |
| 8.14 | botón «arreglar» en la UI | no hecho (el dominio da `arreglos`) |
| 8.11 | enlace del informe con ejercicio/tema y maestría | no hecho |
| 8.13 | corpus: convertidores conmutados y líneas | no hecho: el motor no tiene interruptor ni línea de transmisión (§7.2, CI-11) |
| 8.3 | `pnjlim` | no hecho: es un cambio en el Newton del motor certificado (`mna.nonlinear`); los rescates `.nodeset`/GMIN/source stepping siguen siendo los de §8.3 |
| 8.3 | comprobación de hipótesis de región como paso | parcial (región por dispositivo) |
| 8.4 | temperatura de MOSFET/JFET, `Br(T)`, `EG(T)` | no modelados (se rehúsan con `modelo_t`) |
| — | CI de GitHub | **no ejecutada**: el pipeline corre en push o PR a `main`; no se ha abierto PR. Si corre, `test_op_100_nodos_por_corre` falla (umbral no relajado), como fallaban las cinco antes |

## 7. Comprobaciones ejecutadas

Local, Linux, Python 3.13.18. **No es CI.**

| Orden | Resultado |
|---|---|
| suite completa, `-m "not slow and not perf and not external"`, en 4 grupos de ficheros (`pytest -o addopts="" -q -p no:cacheprovider … $(grupo)`) | 4473 + 5358 + 4094 + 4217 = **18 142 pasan**, 143 saltadas, 1 xfail, **6 fallos** (ver abajo) |
| los 6 fallos, tras corregirlos, más todas las `test_circuits_ci6_*.py`, `test_architecture.py`, `test_f4_security.py` y los ficheros de los fallos | **840 pasan**, 1 saltada, 0 fallos |
| `pytest -m external tests/test_circuits_ci6_ngspice.py tests/test_circuits_ngspice_real.py` (ngspice 42 instalado en el contenedor) | 13 pasan |
| `pytest -m perf tests/test_circuits_ci6_perf.py` (dos pasadas) | 4 pasan, 1 falla (§2.2: el OP sellado por `corre`) |
| `slow` que pasan por lo cambiado (`test_circuits_opamp_limites.py`, `test_f8g_twoport_transformer.py`, `test_f8n_lab_valid.py`) | 4 pasan (19 min 45 s) |
| mutaciones a mano: álgebra (4: 3 detectadas y 1 **equivalente**, el pivote del Gauss de CI-1, que con aritmética exacta no cambia la solución), motor rápido (7, todas detectadas tras reforzar la prueba de `OpRepetido`), lo cerrado (15, todas detectadas) | — |

Los 6 fallos de la suite eran míos: `mna/transient.py` tiene la política «sin coma flotante» y
«sin `__import__`», y el generador de ruido usaba `random.normalvariate` (float) y un
`__import__("threading")` (5 pruebas de seguridad/capas); ahora es Box-Muller en `Decimal`
con bits del generador. El sexto, la matriz trazable generada (`CIRCUITS_MATRIX.md`), que
cita las pruebas nuevas como evidencia: regenerada (solo cambian esas listas; ningún estado).
La suite completa **no** se ha vuelto a pasar entera tras estas correcciones; sí los ficheros
afectados (fila 2).

No ejecutados: el resto de las `slow` (27, no pasan por lo cambiado según sus imports; no
comprobado) y la CI de GitHub.

## 8. Lo que este gate no prueba

- Que el motor rápido sea correcto fuera de los casos probados: la doble precisión no tiene
  cota de error en este motor; el segundo camino de cada corrida contrasta un punto (AC) o la
  convergencia (TRAN), no todos los valores.
- Que los tiempos se cumplan en otra máquina («portátil medio», runners de GitHub).
- Que la UI use nada de lo nuevo.
- Que el detector de oscilación numérica no dé falsos avisos con señales reales cerca de
  Nyquist (lo declara su docstring).
