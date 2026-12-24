# Gate: CI-6 — segunda auditoría de la simulación (§8): lo que faltaba del gate de cierre

Fecha: 2026-11-12 · Rama `claude/admiring-sagan-ljfqlk` · Spec `docs/labs/CIRCUITS_LAB.md`
§8.1–§8.8, §8.11, §8.13–§8.16 · Gates previos `GATE-CIRCUITS-LAB-CI6.md` (núcleo,
2026-10-14) y `GATE-CIRCUITS-LAB-CI6-CIERRE.md` (auditoría, 2026-10-31).

> 2026-11-12, más tarde: el rendimiento de §8.15 (§5) y parte de §6 siguen en
> `GATE-CIRCUITS-LAB-CI6-3.md`. Este gate no se reescribe: sus cifras son las de entonces.

## 1. Veredicto

**CI-6 no queda cerrada formalmente.** Se cubre casi todo el inventario de §3
del gate de cierre en el **dominio** (y el contraste con ngspice en
`application`), con oráculos independientes y mutaciones. Quedan abiertos:
el rendimiento de §8.15 (medido: **no cumple**, §5), la integración en la UI
(cola en hilo aparte, resultados parciales, botón «arreglar»), dos familias
del corpus (convertidores conmutados y líneas), algunas excitaciones (ruido,
CSV, seno amortiguado), `pnjlim`, la dependencia térmica de `Is`/β y la CI de
GitHub, que no se ha ejecutado.

## 2. Qué se hizo (módulos nuevos en `src/academic_core/domain/circuits/circuits/`)

| Pieza | Qué hace | Pruebas |
|---|---|---|
| `sim_transitorio.py` (§8.5) | BE/TR/BDF2, paso fijo o adaptativo, arranque en reposo, en el OP previo o con `ic` (UIC); el intervalo se **trocea en los quiebros** de las fuentes y cada fuente afín se sustituye en su trozo por su PWL con el límite por la izquierda; **cruces de umbral por bisección** del paso del integrador; segundo camino con tolerancia relativa **y absoluta** | `test_circuits_ci6_tran.py` (17) |
| `sim_medidas.py` (§8.9.4) | tr, tf, td, tpd, tsettle (±2/5 %), sobre/infraoscilación, periodo, frecuencia, duty, SR, factores de cresta y forma, energía y potencia media | `test_circuits_ci6_medidas.py` (9) |
| `sim_op.py` (§8.3) | lineal: potencias y balance exacto (con op-amp y transformador); no lineal: Newton y, si no converge, `.nodeset`, **GMIN stepping**, **source stepping**; **varias soluciones** desde semillas; OP de D/Q/M/J; KCL con ensamblado propio; **AC-SIM-002** | `test_circuits_ci6_op.py` (15) |
| `sim_ac.py` (§8.6, §8.8) | **Zin(f)/Zout(f)** con fuente de prueba y segundo camino por MNA simbólico; fc, BW, pico y Q, ganancia unidad, GBW, **MF/MG** con cruces refinados; **retardo de grupo**; **ganancia de lazo** por sonda (Tv, Ti, Tian/Middlebrook); **`.tf`** (ganancia, Rin, Rout en DC exactas, H(s), polos y ceros) | `test_circuits_ci6_ac.py` (12) |
| `sim_parametrico.py` (§8.4, §8.7.1) | hasta **3 parámetros** (producto o acoplados), valores lista/lin/década/octava/archivo, familia para cualquier análisis, **TEMP** (Vt), **búsqueda de objetivo** (Illinois), **optimizador** (sección áurea por coordenada, mínimo local), barrido DC anidado, derivada, Vth/Kp, rango lineal, punto Q | `test_circuits_ci6_parametrico.py` (14) |
| `sim_mc.py` (§8.7.2–§8.7.4) | leyes triangular, log-normal, discreta (serie E), normal truncada por la inversa, **LOT/DEV**; **hipercubo latino**; percentiles, IC 99 %, rendimiento, cp/cpk, correlación, **histograma con ajuste normal**; **tabla MC/WCA/GUM**; WCA por **sensibilidad con signo** y pieza que domina; MC de **cualquier medida** | `test_circuits_ci6_mc.py` (16) |
| `sim_fourier.py` (§8.8) | ventanas rectangular/Hann/Blackman-Harris, THD+N, SINAD, ENOB, IMD de dos tonos (IMD3, OIP3, IIP3) | `test_circuits_ci6_ruido_fourier.py` (6) |
| `corre("NOISE")` (§8.8) | ruido de CI-9 con densidad referida a la entrada, SNR, figura y temperatura de ruido | ídem |
| `corre("SENS", {"f": …})` (§8.7.2) | sensibilidad en alterna (M4-AC) contrastada con diferencias sobre el barrido de CA | `test_circuits_ci6_mc.py` |
| `sim_control.py` (§8.2, §8.11, §8.14) | `Control`: cancelación (**AC-SIM-004**), plazo (**AC-SIM-003**), progreso; `SimulationReport` en cada resultado | `test_circuits_ci6_control.py` (5) |
| `sim_csv.py` (T8-9) | CSV de traza exacto ida y vuelta; lector del CSV de las gráficas | `test_circuits_ci6_t8.py` (5) |
| `application/simulacion_contraste.py` (§8.1 D6, §8.13) | backend nativo o contraste con ngspice (OP, AC, TRAN): `match/differs/unavailable/unsupported` | `test_circuits_ci6_ngspice.py` (8, `external`) |
| corpus (§8.13) | **67** circuitos con referencia independiente | `test_circuits_ci6_corpus.py` |

Análisis nuevos en `corre`: `TF`, `LAZO`, `OBJETIVO`, `OPTIM`, `NOISE`.

## 3. Defectos hallados y corregidos

| # | Defecto | Prueba de regresión |
|---|---|---|
| D1 | `corre("TRAN")` rehusaba una rampa PWL desde 0 V: el segundo camino era puramente relativo (0,39 mV contra 0,39 mV) | `test_rampa_pwl_con_el_paso_por_defecto_el_caso_original` (mutación M2 detectada) |
| D2 | el paso que acababa en un flanco usaba el valor de **después** del flanco | `test_flanco_del_pulso_en_un_instante_que_no_es_multiplo_de_h` (M1) |
| D3 | `corre("OP")` rehusaba **cualquier** circuito con C o L («hay reactivos») | `test_op_con_condensador_y_bobina_usa_el_equivalente_en_continua` |
| D4 | el elector automático de CI-1 escoge serie-paralelo y falla con una R colgante; CI-6 reintenta por MNA (el defecto de CI-1 queda como tarea aparte) | `test_op_con_resistencias_colgantes` (2026-12-22: el elector ya va directo al MNA; no hay reintento) |
| D5 | el método MNA de CI-1 devolvía como «exactas» fracciones sacadas de un Decimal de 28 cifras (−47/11 → …273/10²⁷), y el sello las aceptaba; ahora toma la solución exacta que el motor ya calculaba | corpus `op-amp inversor 1` |
| D6 | el OP lineal convertía las tensiones con el contexto de 28 cifras | corpus (`cerca` a 10⁻⁴⁰) |
| D7 | `corre("AC")` rompía cuando el motor devolvía un complejo racional exacto (red resistiva) | corpus `inversor en alterna` |
| D8 | el balance de potencias no contaba la potencia del op-amp ideal | corpus `op-amp …` |
| D9 | la triangular «no hecha» de la auditoría anterior: ahora hecha; una ley incompleta daba `KeyError` | `test_mc_uniforme_y_ley_incompleta_se_dice` |

## 4. Pruebas de aceptación de §8.16

| Id | Estado | Dónde |
|---|---|---|
| T8-1 | hecho (3 circuitos del banco + corpus lineal en fracciones a 10⁻⁴⁰) | `test_circuits_ci6_cierre.py`, corpus |
| T8-2 | hecho en 7 `.MODEL` y, ahora, el diodo por `simula(…, "contraste")` | `external` |
| T8-3 | hecho (CI-2) y AC frente a ngspice | `external` |
| T8-4 | **hecho**, también «evento en el instante exacto»: el flanco es un instante de la traza y el cruce se biseca | `test_circuits_ci6_tran.py` |
| T8-5 | hecho en un divisor (anterior) y GUM frente a MC en un divisor con dos leyes uniformes | `test_circuits_ci6_mc.py` |
| T8-6, T8-7 | hechos (anterior) | `test_circuits_ci6_cierre.py` |
| T8-8 | **hecho**: −1/11 = −9,09 % por la calculadora y por simulación | `test_circuits_ci6_t8.py` |
| T8-9 | **hecho** para la traza de CI-6 (idéntica, Decimal a Decimal); del CSV de `ui/plot.py` se prueba el lector, no el widget | `test_circuits_ci6_t8.py` |
| T8-10 | **hecho** en el dominio: un hilo con MC de 10⁵ muestras se cancela, sin hilos colgados y sin estado corrupto; no probado en la UI | `test_circuits_ci6_control.py` |
| T8-11 | de CI-7/CI-16 | — |

## 5. Rendimiento (§8.15)

Medido el 2026-11-12 en el contenedor de esta sesión (Linux, 4 núcleos, Python
3.13, sin otra carga), con `tests/test_circuits_ci6_perf.py` (`-m perf`), cada
prueba con un tope de 900 s. **No cumple ningún objetivo.**

| Operación (§8.15) | Objetivo | Medido | Veredicto |
|---|---|---|---|
| OP de 100 nodos (lineal), motor `solve_linear_dc` | < 20 ms | 394 ms | no cumple |
| OP de 100 nodos por `corre` (CI-1 sellado; la escalera va por serie-paralelo) | < 20 ms | 81 ms | no cumple |
| AC 200 puntos, 100 nodos (`frequency_response`) | < 300 ms | > 900 s (cortado) | no cumple |
| Transitorio 10 000 pasos, 50 nodos (TR, paso fijo) | < 2 s | > 900 s (cortado) | no cumple |
| Monte Carlo 1 000 muestras OP, 50 nodos | < 5 s | 834,5 s | no cumple |

Causa probable (no medida por partes): los motores trabajan en `Decimal` de 50
cifras o en fracciones exactas, y el AC y el transitorio rearman y factorizan
el sistema en cada frecuencia o paso. Las pruebas `perf` se dejan fallando: los
umbrales no se relajan.

## 6. Lo que queda abierto (inventario de §8 tras esta auditoría)

| § | Ítem | Estado |
|---|---|---|
| 8.1/8.2 | cola, reanudación, hilo aparte (`ServiceWorker`) y resultados parciales en la UI | **no hecho** (el dominio ya da cancelación, plazo y progreso) |
| 8.3 | `pnjlim` | no hecho (Newton amortiguado del motor); kA sobre mΩ: AC-SIM-002 (límite medido) |
| 8.3 | comprobación de hipótesis de región como paso | parcial: la región se da por dispositivo |
| 8.4 | temperatura | solo `Vt = kT/q`; no `Is(T)`, β(T) ni coeficientes de R |
| 8.5 | excitaciones ruido, CSV y seno amortiguado | no hechas (rampa = PWL; tren de pulsos = pulso periódico) |
| 8.6 | modelo π frente a AC con el dispositivo completo (< 2 % en MF) | no hecho en CI-6 |
| 8.8 | ruido de cuantización y de fase en `corre` | no (existen en calculadoras de CI-9) |
| 8.11 | enlace del informe con ejercicio/tema y maestría | no hecho |
| 8.13 | corpus: convertidores conmutados y líneas | no cubiertos (67 circuitos de las demás familias) |
| 8.14 | botón «arreglar»; «paso mínimo» y «oscilación numérica» con código propio | no hecho (el transitorio falla cerrado con el estado del motor) |
| 8.15 | rendimiento | ver §5 |
| — | CI de GitHub | **no ejecutada** |

## 7. Comprobaciones ejecutadas

Local, Linux, Python 3.13, ngspice 42 instalado en el contenedor. **No es CI.**

| Orden | Resultado |
|---|---|
| suite completa, `-m "not slow and not perf and not external"`, en 4 grupos de ficheros (`pytest -o addopts="" -q -p no:cacheprovider … $(grupo)`) | 4200 + 4479 + 5394 + 3852 = **17 925 pasan**, 39 saltadas, 1 xfail, **0 fallos** |
| `pytest -m external tests/test_circuits_ci6_ngspice.py tests/test_circuits_ngspice_real.py` | 13 pasan (ngspice 42 real) |
| `pytest -m perf tests/test_circuits_ci6_perf.py` | 5 fallan (§5: no cumple) |
| mutaciones a mano (S1–S7: 30 mutaciones) | todas detectadas salvo dos equivalentes en la señal de prueba, que se reforzaron (M2 del transitorio, C de THD+N) y una equivalente declarada (duty con periodos iguales) |

No ejecutados: las pruebas `slow` (no se tocó lo que cubren, pero no se ha
comprobado) y la CI de GitHub.

## 8. Lo que este gate no prueba

- Que los análisis sean correctos fuera de los circuitos probados: cada
  prueba es evidencia de su caso; el corpus son 67 casos, no la totalidad.
- La búsqueda de varias soluciones no es exhaustiva; el optimizador da un
  mínimo local; el WCA por esquinas es el global solo si la salida es
  monótona (el exhaustivo lo comprueba hasta n = 12).
- El contraste con ngspice cubre OP, AC y TRAN de los circuitos de
  `test_circuits_ci6_ngspice.py`, con ngspice 42 en Linux.
- La interacción con la UI de todo lo nuevo.
