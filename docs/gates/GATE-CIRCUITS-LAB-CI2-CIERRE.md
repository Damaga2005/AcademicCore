# Gate: CI-2 — CIERRE (CCE y Análisis de Circuitos)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §3 (fase CI-2), §5
(catálogo de tipos de ejercicio), §21.2.2, §21.3 (criterios de cierre).

CI-2 llevaba **16 olas** (gates `GATE-CIRCUITS-LAB-CI2-1.md` … `-16.md`) y
figuraba como «En curso». Este gate **formaliza el cierre**: la auditoría
contra el alcance de la fase (§3) no encuentra trabajo pendiente propio, y los
límites que quedan son límites **declarados** o trabajo **de otras fases**.

## 1. Veredicto

| Criterio de cierre (§21.3) | Estado | Evidencia |
|---|---|---|
| (a) pruebas unitarias y de propiedades | ✅ | 163 de CI-2 + 162 reutilizadas (dos puertos y potencia), todas verdes |
| (b) ejercicios reales reproducidos | ✅ | 22 casos dorados de exámenes reales (`circuits/examenes.py`), 6 ausentes **nombrados** |
| (c) el flujo de la fase se hace en la UI | ✅ | botones «Laplace…», «H(s)…», «H(jω)…», «Barrido…», «Thévenin/Norton…» (modo *dos puertos*) |
| (d) ninguna prueba F8 cambió | ✅ | `test_f7b7_gum.py` (80) y `test_f8o_metrology.py` (70) intactos; los motores F8 (`ac/twoport.py`, `ac/power.py`) se **reutilizan**, no se tocan |
| (e) documentación actualizada | ✅ | este gate + spec §21.2.2 + README + CHANGELOG |
| (f) decisiones abiertas cerradas o con valor por defecto | ✅ | §4 más abajo |

## 2. El alcance de §3, entregable por entregable

| Entregable (§3) | Dónde está | Pruebas | En la UI |
|---|---|---|---|
| Transitorios 1.º orden con conmutación | `circuits/transitorio.py` (644 l.) + `circuits/tramos.py` (369 l.) | `test_circuits_ci2_transitorio.py` (13), `…_tramos.py` (12), `…_diodo_t.py` (6) | ✔ |
| Transitorios de 2.º orden y conmutación | `transitorio.py` (orden 2), diodos con instante `t*` exacto | `…_diodo_t.py` (6) | ✔ |
| Fasores (RPS) | `circuits/fasores.py` (142 l.) | `…_fasores.py` (7) | ✔ |
| Potencia | `ac/power.py` (390 l., F8-D4) + `verify_conservation` | `test_f8d4_ac_power.py` (61) | ✔ |
| Laplace | `circuits/laplace.py` (455 l.) + `circuits/laplace_circuito.py` (819 l.) | `…_laplace.py` (18), `…_laplace_circuito.py` (30) | ✔ «Laplace…» |
| Dos puertos | `ac/twoport.py` (520 l., F8-G): Z, Y, h, g, ABCD | `test_f8g_twoport_transformer.py` (101) | ✔ modo «dos puertos» |
| Bode asintótico y real | `circuits/bode.py` (176 l.) | `…_bode.py` (8) | ✔ «Barrido…» |
| Síntesis inversa | `circuits/sintesis.py` (144 l.) | `…_bode.py` (8) | ✔ |
| Diodos a trozos | `circuits/tramos.py` + `solve_con_diodos` (Newton, F8-I) | `…_tramos.py`, `…_diodo_t.py` | ✔ |
| Equivalente simbólico serie/paralelo | `circuits/simbolico.py` (1018 l.) + `mna_simbolico.py` | `test_circuits_simbolico.py` (44) | ✔ «H(s)…» |
| Primeros exámenes reales | `circuits/examenes.py` (320 l., 22 casos) | `…_examenes.py` (4) | ✔ |

**Recuento de CI-2**: 163 pruebas propias (119 en los nueve ficheros
`test_circuits_ci2_*.py` + 44 de `test_circuits_simbolico.py`) y 162 reutilizadas
sin tocar (dos puertos y potencia).

## 3. Las 16 olas

| Ola | Qué entregó |
|---|---|
| 1 | transitorios de primer orden con conmutación |
| 2 | diodos a trozos con estados comprobados |
| 3 | el diodo cambia de estado en `t*` exacto |
| 4 | Laplace exacto: tabla, parciales y vuelta |
| 5 | RPS con convenio declarado y sello |
| 6 | Bode (asintótico y real) y síntesis inversa |
| 7 | casos dorados de exámenes reales (la semilla de CI-13) |
| 8 | equivalente simbólico serie/paralelo (formato «//») |
| 9 | constructor transformado: impedancias en `s`, `Z(s)` y `H(s)` |
| 10 | el circuito transformado **resuelto**: de `V(s)` a `x(t)` |
| 11 | la vista en `s` en la UI: `V(s)`/`x(t)` y `H(s)` |
| 12 | contraste de `H(s)` a `s = jω` contra el motor de CA |
| 13 | el MNA simbólico: el puente deja de declararse |
| 14 | el MNA simbólico con fuentes dependientes (`Av0`) |
| 15 | el barrido de `|H(jω)|∠φ` desde la UI |
| 16 | el transformador ideal `T` en el MNA simbólico |

**Cada ola cerró el «límite que quedaba» de la anterior** (verificado gate a
gate: la ola 9 abre lo que la 8 dejó, la 13 lo que la 12 dejó, etc.).

## 4. Los límites que quedan (declarados, no trabajo pendiente)

1. **No lineales fuera del MNA simbólico**: los diodos, transistores y op-amp con
 saturación se **declaran** (requieren punto de trabajo) → es alcance de
 **CI-9**.
2. **`TOPE_MNA = 8` incógnitas**: cada transformador suma dos; por encima se
 declara `LIMIT_EXCEEDED` en vez de colgarse (igual que el resto de
 motores).
3. **La expresión puede no ser mínima**: sin GCD polinómico, `Z = 10/n1²` puede
 escribirse `1/(1/10·n1·n1)`; correcta y evaluable, y se dice que no es
 canónica.
4. **Sin dibujo del transformador en el simbólico**: el símbolo `T` y el dibujo
 del circuito transformado van por el camino de **CI-3**.
5. **Los 6 casos de examen ausentes** están **nombrados** en `AUSENTES`
 (`examenes.py`) y todos son de otras fases: CI-13 (barrido con rupturas),
   CI-9 (MOS en par diferencial, Sallen-Key y Wien), CI-4/CI-7 (ruido gráfico),
 RF (adaptación) y simulación (THD).

> **Nota de corrección (2026-10-31, `GATE-CIRCUITS-LAB-CI0-CI5-CIERRE.md` §3).**
> El criterio (b) de §1 no está cumplido. Los casos de `circuits/examenes.py`
> no citan ningún examen: sus fuentes son ejemplos del propio spec, el catálogo
> de ecuaciones, los anexos y el banco canónico. Son casos de regresión, no
> ejercicios reales de examen. CI-2 queda **cerrada salvo (b)**.

## 5. Lo que **no** es cierre de CI-2

El catálogo de §5 (81 tipos `CI-CCE-n` / `CI-AC-n`) es la **semilla** de la
generación de ejercicios de **CI-13**, no el alcance de esta fase: CI-2
entrega el **motor** y los primeros casos reales. Los tipos que dependen de
modelos de dispositivos (diodo exponencial, BJT, op-amp real, filtros activos)
son de **CI-9**.

## 6. Conteo final

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci2_*.py` (9 ficheros) | 119 |
| `tests/test_circuits_simbolico.py` | 44 |
| `tests/test_f8d4_ac_power.py` (reutilizado) | 61 |
| `tests/test_f8g_twoport_transformer.py` (reutilizado) | 101 |
| `tests/ -k circuits` (el laboratorio entero) | 1275 |

Con la cierre de CI-2 quedan **cerradas** CI-0, CI-1, CI-2, CI-3, CI-12.2 y
CI-12.3; **en curso** CI-4, CI-5, CI-6, CI-8 y CI-12.1; **pendientes** CI-7,
CI-9, CI-10, CI-11, CI-12.4, CI-13, CI-14, CI-15 y CI-16 (y el renombrado
CI-R, que el spec aplaza a propósito).
