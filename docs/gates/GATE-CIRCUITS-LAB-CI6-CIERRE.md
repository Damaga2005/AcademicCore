# Gate: CI-6 — auditoría de cierre de la simulación (§8)

Fecha: 2026-10-31 · Rama `claude/cierre-ci0-ci5` · Spec `docs/labs/CIRCUITS_LAB.md`
§8.1–§8.8, §8.11, §8.13–§8.16 (lo de §8.9 y §8.10 es de CI-7) · Gate previo
`GATE-CIRCUITS-LAB-CI6.md` (núcleo, 2026-10-14).

> **HISTÓRICO 2026-10-31:** §3 se conserva tal como quedó entonces; no es el inventario vigente. Ver `GATE-CIRCUITS-LAB-CI6-2.md`.
>
> **2026-11-12:** el inventario de §3 se revisó en `GATE-CIRCUITS-LAB-CI6-2.md`
> (la mayoría de los «no hecho» de abajo están hechos allí, con sus pruebas);
> esta tabla se conserva tal como quedó el 2026-10-31.
> El rendimiento (§8.15) se midió en `GATE-CIRCUITS-LAB-CI6-3.md` y el OP sellado
> de 100 nudos, en `GATE-CIRCUITS-LAB-CI6-4.md`.

## 1. Veredicto

**CI-6 no está cerrada.** El núcleo despacha los 8 análisis y ahora cada uno
tiene un segundo camino **independiente** o falla cerrado; pero §8 pide mucho
más de lo que hay (tabla §3). Lo hecho en esta auditoría:

| # | Cambio | Evidencia |
|---|---|---|
| S6-1 | **Defecto**: `simulacion._con_valor` escribía el valor de un barrido (unidades base) con la unidad de la pieza: `R1 = 2 kohm` barrida a 1000 Ω quedaba a 1000 kΩ. Latente en los extremos del barrido DC con fuentes con prefijo (mV). Lo destapó el segundo camino nuevo del paramétrico | `test_parametrico_con_prefijo_ya_no_escala_mal`, `test_barrido_dc_de_fuente_en_milivoltios`; mutación C1 detectada |
| S6-2 | WORST: antes solo comprobaba que el estado no fuera INVALID. Ahora falla cerrado si una esquina no se resuelve, recalcula **todas** las esquinas (2^k ≤ 64) o las dos extremas (más) por la tubería exacta de CI-1, y da `y_min`, `y_max` y la esquina de cada uno | esquinas a mano; caso de 7 parámetros; discrepancia forzada → falla; mutación C2 |
| S6-3 | SENS: antes «analítica» sin contraste. Ahora diferencia central exacta (h = p·10⁻⁶, fracciones) contra la analítica, y salidas **absoluta, relativa y semirrelativa** con orden de Pareto (§8.7.2) | derivadas a mano; discrepancia forzada → falla; mutaciones C3, C6 |
| S6-4 | PARAM: sin segundo camino. Ahora extremos contra el OP sellado | regresión S6-1 |
| S6-5 | MC: el «segundo camino» era repetir la semilla, que prueba **reproducibilidad, no corrección**; ahora se dice así y la corrección la da T8-5. Salidas nuevas: σ, percentiles, IC 99 % de la media (t de Student), rendimiento, cp/cpk, correlación entrada→salida; distribución uniforme; leyes no hechas se rechazan con motivo. Las muestras fuera de [min, max] son el truncado (rechazo) y se cuentan; cualquier otro fallo de muestra falla cerrado | T8-5; mutación C5 |
| S6-6 | §8.14: `SimulacionSinSolucion`, código estable **AC-SIM-001** (registrado en `ERROR-CODES.md`), con las causas del DRC eléctrico y qué hacer; cubre matriz singular/inconsistente, circuito flotante y sin referencia | `test_circuito_sin_solucion_da_ac_sim_001_con_la_causa`; `test_f4_security` (registro) |
| S6-7 | §8.8: `simulacion.thd` (proyección por armónico con ciclos enteros; se niega con fuga) | T8-7; mutación C4 (sobrevivía; se añadió la amplitud absoluta) |

Pruebas: `tests/test_circuits_ci6_cierre.py` (23) + `test_circuits_ci6_sim.py`
(10, sin cambios, pasan). Mutaciones: 6 + 1 reforzada, todas detectadas.

## 2. Pruebas de aceptación de §8.16

| Id | Estado | Dónde |
|---|---|---|
| T8-1 OP vs analítico < 10⁻⁹ | **hecho en 3 circuitos** del banco canónico (soluciones a mano) | `test_t8_1_*` |
| T8-2 OP no lineal vs ngspice ≤ 10⁻⁴ | hecho en 7 `.MODEL` (D, BJT NPN/PNP, NMOS, PMOS, JFET) a < 10⁻⁵ V | `test_circuits_ci5_cierre_ngspice.py` (`external`) |
| T8-3 AC vs `H(s)` < 10⁻⁶ | hecho (barrido punto a punto, CI-2 ola 15) | `test_circuits_barrido_jw.py` |
| T8-4 transitorio vs exacto < 0,1 % con h = τ/200 | **hecho**: RC y RLC serie en los tres regímenes (TR). **Falta** «evento en el instante exacto»: no hay localización de eventos | `test_t8_4_*` |
| T8-5 MC vs propagación teórica | **hecho** en un divisor (media dentro del IC 99 %, σ en la banda χ² del 99 %, n = 1000) | `test_t8_5_*` |
| T8-6 ruido √(4kTR) y divisor | **hecho** (dos divisores, < 0,1 %) | `test_t8_6_*` |
| T8-7 THD conocido < 0,5 dB | **hecho** (3 casos) | `test_t8_7_*` |
| T8-8 multímetro con carga −9,1 % | **no probado**: el multímetro de CI-7 existe, la carga `R_v` no se comprueba | — |
| T8-9 CSV → reimportar → misma traza | **parcial**: se exporta (`test_circuits_ci7_plot.py`), no se reimporta | — |
| T8-10 cancelar a mitad | **no probado** para la simulación de circuitos | — |
| T8-11 accesibilidad de gráficas | de CI-7 / CI-16 | — |

## 3. Inventario de §8 (lo que pide la spec frente a lo que hay)

| § | Ítem | Estado |
|---|---|---|
| 8.1 | `NativeBackend`, selección de backend y contraste automático | **no hecho** (el nativo se llama directamente; ngspice solo en «Punto de trabajo» y en pruebas) |
| 8.1/8.2 | cola, progreso, cancelación y resultados parciales en hilo aparte | **no verificado** (ver T8-10) |
| 8.3 | OP: Newton con `pnjlim`, **GMIN stepping**, **source stepping**, `.nodeset` | **no hecho** (`.nodeset` se ignora al importar, con aviso) |
| 8.3 | OP por dispositivo (Id, gm, ro, región…) y balance de potencias | parcial: en las calculadoras y en CI-9, no en `corre("OP")` |
| 8.3 | varias soluciones (biestables) | **no hecho** |
| 8.4 | DC sweep de fuente, lin/log | hecho |
| 8.4 | anidado, de temperatura, curvas derivadas (Vth, gm, ro, rango lineal) | **no hecho** en `simulacion` (algunas en calculadoras de CI-8/CI-9) |
| 8.5 | BE, TR y **BDF2** con paso adaptativo por LTE | hecho en `mna/transient.py`; `corre("TRAN")` usa TR de paso fijo |
| 8.5 | eventos con localización exacta | **no hecho** |
| 8.5 | excitaciones: DC, escalón, pulso, seno | hecho (`mna/transient.py`); **no**: rampa, exponencial, PWL, SFFM, AM, ruido, CSV, seno amortiguado |
| 8.5 | mediciones | parcial: media, eficaz, max/min, subida 10–90, sobreoscilación; THD (`thd`); **no**: tf, td, tpd, tsettle, frecuencia, periodo, duty, energía |
| 8.6 | AC barrido y fasor | hecho |
| 8.6 | Zin(f), Zout(f), ganancia de lazo (Middlebrook/Tian), GBW, retardo de grupo en `simulacion` | **no hecho** (retardo de grupo existe en filtros/dsp) |
| 8.7.1 | paramétrico 1 parámetro | hecho; **no**: hasta 3 parámetros, lista/década/octava/archivo, búsqueda de objetivo, optimizador |
| 8.7.2 | sensibilidad absoluta/relativa/semirrelativa, Pareto, diferencias finitas | **hecho** (S6-3); **no**: AC, comparación con GUM |
| 8.7.3 | WCA por esquinas, exhaustivo para comprobar | **hecho** (S6-2); **no**: por sensibilidad con signo, «qué componente domina» |
| 8.7.4 | MC normal/uniforme, semilla, estadísticas, rendimiento, cp/cpk, correlación | **hecho** (S6-5); **no**: triangular, log-normal, discreta (serie E), correlacionada LOT/DEV, Latin Hypercube, histograma con ajuste, tabla MC vs WCA vs GUM |
| 8.8 | ruido: densidad, contribuciones, integrado | hecho en `ruido_circuito.analiza_ruido` (CI-9); no está en `corre` |
| 8.8 | Fourier/THD | THD hecho (S6-7); **no**: ventanas, THD+N, SINAD/ENOB, IMD en `simulacion` (algunos existen en calculadoras) |
| 8.8 | `.tf` (ganancia, Rin, Rout, H(s) con polos/ceros) | parcial (CI-2: `H(s)` y MNA simbólico) |
| 8.11 | `SimulationReport` (hash, backend, ajustes, semilla, avisos…) | **no hecho** (hay `digest` y `traza`) |
| 8.13 | corpus de regresión ≥ 60 circuitos con referencia | **no verificado** como tal |
| 8.14 | errores con código estable | **AC-SIM-001** hecho; **no**: AC-SIM-002 (Newton), AC-SIM-003 (timeout) y botón «arreglar» |
| 8.15 | rendimiento | **no medido** |

## 4. Comprobaciones ejecutadas

Local, Linux, Python 3.13. **No es CI.**

| Orden | Resultado |
|---|---|
| `python -m pytest -q -o addopts="" tests/test_circuits_ci6_cierre.py tests/test_circuits_ci6_sim.py tests/test_f4_security.py` | 98 pasan |
| mutaciones C1–C6 (factor de unidad, comparación WORST, relativa, IC con otro cuantil, tolerancia de diferencias finitas) y C4 (THD con n−1) | todas detectadas (C4 tras reforzar la prueba) |

## 5. Lo que este gate no prueba

- Que los análisis sean correctos fuera de los circuitos probados.
- El peor caso por esquinas es el extremo **de las esquinas**; es el global
  solo si la salida es monótona en cada parámetro (se dice en la traza).
- La diferencia finita contrasta la analítica en redes lineales (V(p)
  racional); en no lineales no se ha probado.
- T8-5 se hace en **un** circuito lineal.

> Nota 2026-11-12 (quinta tanda): las filas abiertas de este gate y de los siguientes (cola
> en la UI, parciales, reanudación, «arreglar», §8.11, `pnjlim`, región, temperatura de FET,
> D12, convertidores y línea concentrada) se tratan en `GATE-CIRCUITS-LAB-CI6-5.md`. CI-6
> sigue sin cerrar: CI de GitHub no ejecutada y lo parcial que nombra ese gate.
>
> Nota 2026-11-12 (sexta tanda): la línea ideal, el régimen permanente del convertidor con
> diodo, la reanudación de AC/WORST/PARAM y la persistencia de §8.11 se tratan en
> `GATE-CIRCUITS-LAB-CI6-6.md`. CI-6 sigue sin cerrar (CI de GitHub no ejecutada).
