# Gate: CI-6 — lo que quedaba de la lista (UI de la cola, §8.11, pnjlim, región, temperatura, D12, convertidores y línea)

Fecha: 2026-11-12 · Rama `claude/busy-dirac-obs1hy` · Spec `docs/labs/CIRCUITS_LAB.md` §8.1–§8.4,
§8.11, §8.13, §8.14 · Gate previo `GATE-CIRCUITS-LAB-CI6-4.md` (su §5 es la lista de partida).

## 1. Veredicto

**CI-6 sigue sin cerrarse formalmente**, por dos razones que este gate no puede resolver
desde aquí: la **CI de GitHub no se ha ejecutado** (corre en push o PR a `main`; no se ha
abierto PR) y los objetivos de §8.15 **no se han medido en otra máquina**. De las filas de
la lista de partida, todas tienen ahora implementación y pruebas salvo lo que se nombra
como parcial en §3 (línea distribuida ideal, convertidor con diodo en régimen permanente,
las otras dos filas de §8.15 que son de CI-4/CI-7).

Local (no CI): suite completa sin `slow`/`perf`/`external` **18 518 pasan**, 148 saltadas,
1 xfail, **0 fallos** (las 18 412 del gate anterior más las 106 nuevas); las cinco `perf` de
§8.15 pasan en este contenedor (§4).

## 2. Qué se hizo

| § | Ítem | Hecho | Dónde | Pruebas |
|---|---|---|---|---|
| 8.1/8.2 | resultados parciales y reanudación | `Control.reanudacion` guarda el estado tras cada trozo del transitorio (`EstadoTran`) y cada muestra del Monte Carlo ampliado (`EstadoMC`) con una **huella** del circuito y de todos los ajustes del bucle; otra corrida con ese estado sigue por donde iba. `Control.al_parcial` avisa de cada parcial. El informe dice qué se reanudó (`reanudado`, fuera de su huella) | `sim_control`, `sim_transitorio.integra`, `sim_mc.monte_carlo` | `test_circuits_ci6_reanudar_arreglar.py` |
| 8.1/8.2 | cola en la UI | `ui/simulacion_cola.PanelCola` en el panel de simulación: encolar corridas de `corre` (OP, DC, TRAN, MC) sobre el circuito del proyecto o el de ejemplo, tabla refrescada por `QTimer` (los widgets no se tocan desde el hilo de la cola), parcial del trabajo elegido, cancelar y reanudar | `ui/simulacion_cola.py`, `ui/simulation.py`, `application/simulacion_cola.py` (`parcial`, `reanuda`, `arregla`) | `test_circuits_ci6_ui_cola.py` |
| 8.14 | botón «arreglar» | `sim_arreglos`: describe y aplica un arreglo (ajuste del análisis, «reducir n», o cambio del circuito). **AC-SIM-001** propone, desde el DRC de §7.8, una R de 1 GΩ a tierra (`E-FLOTANTE`, `E-CORTE-I`) o de 1 mΩ en serie (`E-LAZO-V`); **AC-SIM-002**, un Newton 4× más largo. La cola filtra los que no se pueden aplicar; el usuario elige en un combo. Nunca se aplica ninguno solo; un cambio de circuito lo dice («cambia el circuito») | `sim_arreglos.py`, `simulacion._corre`, `sim_op` | `test_circuits_ci6_reanudar_arreglar.py`, `test_circuits_ci6_ui_cola.py` |
| 8.11 | informe ↔ ejercicio/tema y maestría | `application/simulacion_maestria`: la predicción del estudiante frente a la corrida sellada da un `ItemEvidence` F9 que `MasteryService.apply_evidence` aplica (mismo mecanismo que el corrector). Sin informe o sin segundo camino: `needs_review`, la maestría no se mueve. `InformeEnlazado` con su huella | `application/simulacion_maestria.py` | `test_circuits_ci6_maestria.py` |
| 8.3 | `pnjlim` | `mna.pnjlim`: la regla de SPICE3 convertida en un **factor común** del paso de Newton (las incógnitas son tensiones de nudo); opción `limit_junctions` de `solve_nonlinear_dc`, **apagada por defecto** (el motor certificado itera igual que antes). `sim_op` la usa como primer rescate | `mna/pnjlim.py`, `mna/nonlinear.py`, `sim_op` | `test_circuits_ci6_pnjlim.py` |
| 8.3 | hipótesis de región como paso | `sim_op.hipotesis_region`: la región se recalcula con las desigualdades de libro (otro código que el clasificador de cada motor) y se compara; un paso VERIFY por dispositivo con los números; si no coinciden, `InvarianteRota` | `sim_op` | `test_circuits_ci6_region.py` |
| 8.4 | temperatura de MOSFET/JFET, `Br(T)`, `EG(T)` | `modelo_t`: `Br(T)` con XTB como `Bf`; `eg_t="varshni"` (coeficientes de Si de SPICE3/ngspice); MOSFET `Kp(T)` con `bex` (−1,5) y `Vto(T)` con `tcv`; JFET `Vp(T)` con `vptc` e `Idss(T)` con `betatce` (forma de ngspice) | `sim_parametrico` | `test_circuits_ci6_temperatura.py` |
| — | D12 | el transitorio exacto ya no sobrescribe con la sonda BE el iC(0) de una C **con** condición inicial ni el vL(0) de una L **con** ella: en el circuito sustituto de t = 0 son exactos (fuente de tensión / de corriente). La sonda queda para las C/L sin condición inicial y para el estado no único. `ENGINE_VERSION` del transitorio pasa a `f8l-transient/1.3` | `mna/transient.py`, `lab/run.py` | las del transitorio (§4) |
| 8.13 | convertidores y líneas | **interruptor controlado por tiempo**: una R con `interruptor = {ron, roff, periodo, ciclo, retardo}`; sus flancos son quiebros y en cada trozo la R es constante, así que el motor (exacto o rápido) integra un circuito lineal a trozos sin saber de interruptores. Solo en TRAN (`corre` lo rehúsa en otro análisis). Corpus: buck y boost síncronos, buck con diodo (arranque), línea LC de 20 celdas | `sim_transitorio`, `simulacion` | `test_circuits_ci6_corpus_conmutados.py` |

## 3. Evidencia y sus límites

Pruebas nuevas: 106 en siete ficheros (`test_circuits_ci6_reanudar_arreglar.py` 26,
`_ui_cola.py` 8, `_maestria.py` 13, `_pnjlim.py` 16, `_region.py` 11, `_temperatura.py` 17,
`_corpus_conmutados.py` 14) y una en `test_circuits_ci6_rapido.py` (D12).

| Ítem | Oráculo (no es el propio código) | Límite |
|---|---|---|
| reanudar | la corrida **entera** del mismo circuito y análisis: se corta en un punto de control elegido (el callback de progreso pide cancelar ahí), se reanuda y puntos, medidas, huella y huella del informe son **iguales** (TR, BDF2 adaptativo, motor rápido en TRAN; MC en tres puntos de corte). La reanudada no repite lo hecho (cuenta de puntos de control). Un estado de otro circuito, otro paso, otra semilla, otro `n`, otra medida o LHS **no** se usa | MC con el motor rápido: 10⁻¹² relativo, no bit a bit |
| parciales | son prefijos del resultado final (TRAN: tiempos y valores; MC: salidas) | — |
| arreglar | el DRC de §7.8 (otro código que el MNA): tras el arreglo ya no sale el error que lo propuso y `corre` da el OP sellado; la R en serie queda en serie (V(V2+) = 3 V exacto) | tres circuitos (flotante, corte de I, lazo V–L–V) |
| cola en la UI | `corre` directo: el trabajo reanudado desde el botón da las mismas medidas que la corrida entera; el botón «arreglar» encola el circuito arreglado y termina | Qt sin pantalla |
| §8.11 | el divisor a mano (5 V); el `MasteryService` real en una base temporal: un acierto sube α, un fallo sube β, sin segundo camino o sin predicción no se mueve, aplicar dos veces no suma, un concepto desconocido lo rechaza (`AC-ACD-002`) | — |
| pnjlim | la regla de SPICE3 reescrita en coma flotante (`math.log`) en una rejilla de 14×14 (vnew, vold) y tres Is; Lambert W (40 cifras) para el diodo en serie; el Newton sin limitar donde converge (misma raíz a 10⁻⁹); la KCL con el ensamblado propio de `sim_op` donde solo converge con pnjlim; BJT NPN/PNP | corpus aleatorio con semilla fija (22 rescatados, 58 iguales, 0 perdidos) |
| región | rejilla de tensiones de terminal (15ⁿ puntos) para diodo, BJT NPN/PNP, MOSFET N/P con y sin efecto cuerpo y JFET N/P: el motor y las desigualdades coinciden en todos y se recorren todas las regiones; una región del motor cambiada a propósito se detecta | rejillas finitas |
| temperatura | las fórmulas evaluadas aparte con `mpmath`/Decimal a 60 cifras; MOSFET y JFET saturados por `corre` contra la ley cuadrática a otra temperatura (N y P); diodo con Varshni contra Lambert W; a `tnom` no cambia nada | modelos de libro; coeficientes de Varshni de SPICE3/ngspice, no medidas |
| D12 | el motor rápido (que siempre arrancó con los valores consistentes): con IC iguales al punto de trabajo, el TR exacto coincide a 10⁻¹² (antes ~10⁻⁸); la recurrencia escalar del RC a 10⁻²⁵ (antes 10⁻⁹); la mutación que devuelve el comportamiento anterior se detecta | — |
| convertidores | buck síncrono: media exacta del circuito lineal e invariante con entrada pulsada (2·10⁻⁴ en tres ciclos de trabajo); rizado de iL contra el libro (3 %); boost síncrono contra el modelo promediado con pérdidas (1 %); exacto = rápido con interruptores (10⁻⁸ V) | boost y rizado: referencias aproximadas |
| línea | |H(jω)| contra la cascada ABCD en `mpmath` (10⁻⁶ dB) adaptada y desadaptada; adaptada = 1/2 bajo el corte; el escalón llega a N·√(LC) ± 15 % y se queda en 1/2 (sin reflexión) | línea **concentrada** (20 celdas), no distribuida |

**Mutaciones a mano**: 21 en lo nuevo de este gate. Dominio de la reanudación y arreglos
(8): 7 detectadas y una que sobrevivía (la semilla fuera de la huella del MC), con prueba
añadida. Región, pnjlim, temperatura, interruptor y §8.11 (13): 11 detectadas; quitar la
unión B–C del BJT de pnjlim sobrevivía y se añadió la prueba; `dv ≤ 0 → dv < 0` en
`pnjlim.factor` es **equivalente** (con dv = 0 no hay salto que limitar).

**Cambios en pruebas existentes** (por qué):

- `test_f8l_transient_arranque_tr.py` y `test_f8l_transient_paso_final.py` modelaban en su
  oráculo el arranque con la sonda (D12): ahora la recurrencia exacta de TR, con cota más
  estricta (10⁻²⁵ y 10⁻²⁰); la prueba de «la sonda no termina» usa una C **sin** IC (el
  único caso en que la sonda sigue).
- `test_f8p1_control.py`: versión del motor transitorio `f8l-transient/1.3`.
- `test_circuits_ci6_tran.py` y `_resto.py` bajaban la precisión global de `mpmath` sin
  restaurarla; en la misma sesión que `test_circuits_transitorio_senoidal.py` (que la fija al
  importarse) hacían fallar sus 10 oráculos a 10⁻²⁰. Ahora un *fixture* la restaura. Otros
  ficheros de otras fases hacen lo mismo (`ci2_transitorio_general`, `ci2_transitorio_ondas`,
  `fasores_gran_senal_mixto`, `mathlab_*`); no se han tocado.

## 4. Comprobaciones ejecutadas

Local, Linux x86-64, Python 3.13.18. **No es CI.**

| Orden | Resultado |
|---|---|
| suite completa, `pytest -o addopts="" -q -p no:cacheprovider -m "not slow and not perf and not external" $(grupo)`, los 645 ficheros en 4 grupos en paralelo | 4838 + 5372 + 3900 + 4408 = **18 518 pasan**, 148 saltadas, 1 xfail, **0 fallos** (salida 0 en los cuatro) |
| `-m perf tests/test_circuits_ci6_perf.py -s` (una pasada, sin otra carga) | 5 pasan: OP del motor 10,7 ms; OP sellado por `corre` 14,0 ms; AC 200×100 0,096 s; transitorio 10⁴×50 0,88 s; MC 10³×50 0,46 s |
| ficheros que usan el Newton no lineal (38, sin `slow`/`perf`/`external`) tras `pnjlim` | 1371 pasan, 12 saltadas |
| `test_circuits_ci6_tran.py`, `_resto.py`, `_pnjlim.py`, `_temperatura.py`, `_corpus_conmutados.py` y `test_circuits_transitorio_senoidal.py` en la misma sesión (el fallo de orden de `mpmath`) | 126 pasan |
| pruebas de la UI de simulación, multímetro, espacio de trabajo, arquitectura, seguridad | pasan, salvo `test_circuits_ci12_ui_render.py::test_un_lienzo_sin_datos_no_dibuja_nada` y `::test_los_controles_no_se_solapan`, que fallan tras `test_ux_engineering.py` en la misma sesión **también con el código de partida** (estado compartido de Qt; ya anotado en el gate anterior el primero); no salieron en el reparto de la suite |
| tras las últimas ediciones de los documentos: los 14 ficheros de prueba que leen `CHANGELOG`, `docs/gates`, `CIRCUITS_LAB.md` o la matriz | 885 pasan |
| mutaciones a mano | §3 |

No ejecutados: las `slow`; las `external` (ngspice no está instalado en este contenedor);
la CI de GitHub; la aplicación real con pantalla.

## 5. Lo que queda abierto

> Nota posterior (2026-11-12): cuatro filas de esta tabla (línea distribuida, convertidor
> con diodo en régimen permanente, reanudación de otros análisis y §8.11 en base de datos y
> UI) pasan, total o parcialmente, a `GATE-CIRCUITS-LAB-CI6-6.md`. La tabla se deja como
> estaba en la fecha de este gate.

| § | Ítem | Estado |
|---|---|---|
| — | CI de GitHub | **no ejecutada** |
| 8.15 | OP sellado y demás objetivos en otra máquina | sin medir fuera de este contenedor |
| 8.15 | redibujo a ≥ 60 fps y gráfica de 10⁶ puntos | son de CI-4 §7.12 y CI-7; no medidos aquí |
| 8.15 | motores exactos a 100 nudos (AC, transitorio, MC por Newton) | sin cambios: lentos a este tamaño; la simulación usa el rápido desde 40 nudos |
| 8.13 | línea **distribuida** ideal (elemento T de SPICE) | no hecha: solo la escalera LC concentrada |
| 8.13 | convertidor con diodo de libre circulación en régimen permanente | solo un arranque de 3 periodos (el motor rápido rehúsa diodos; el exacto tarda) |
| 8.1/8.2 | reanudación de otros análisis (AC, DC, MC nativo, paramétrico…) | se repiten enteros (se prueba que no recuperan nada) |
| 8.11 | guardar los informes enlazados en base de datos; enseñar el enlace en la UI | no hecho: el enlace es un dato con huella en `application` |

## 6. Lo que este gate no prueba

- Que la reanudación dé exactamente lo mismo con el motor rápido en el Monte Carlo: coincide a
  10⁻¹² relativo, no bit a bit (su `OpRepetido` corrige sellos sobre la primera muestra que
  ve).
- Que `pnjlim` ayude en general: en el corpus aleatorio de la prueba (80 redes de diodos,
  semilla fija) rescata 22 que el Newton sin limitar no resuelve y no pierde ninguna; por
  `corre`, 20 dan OP y 2 fallan cerradas en la KCL propia de `sim_op` (10⁻⁹ A absolutos con
  tensiones de kV). No se ha probado con MOSFET/JFET (no se limitan).
- Que los modelos térmicos describan dispositivos reales: son los de libro/SPICE con
  coeficientes por defecto; no se contrastan con ngspice aquí.
- Que el boost y el rizado del buck sean exactos: sus referencias son aproximadas (modelo
  promediado, fórmula de libro) con tolerancia 1 % y 3 %; la media del buck síncrono sí es
  exacta (circuito lineal e invariante con entrada pulsada) a 2·10⁻⁴.
- La UI se prueba sin pantalla (Qt `offscreen`); no se ha mirado en la aplicación real.
