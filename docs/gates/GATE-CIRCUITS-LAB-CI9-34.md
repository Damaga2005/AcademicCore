# Gate: CI-9.6 (ola 34) — op-amp ideal y real

Fecha: 2026-10-26 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.4, §10.5, CI-AN-16 a 24 ·
Rama: `claude/ci9-cierre-subolas`.

**Estado: hecha en su alcance.**

## 1. Matriz

| Ítem | Implementación | Segundo camino del dominio | Oráculo de las pruebas | Estado |
|---|---|---|---|---|
| Solver **CI-AN-OA** con sus cinco pasos | `opamp_lab.resuelve_opamp` (**nuevo**) | MNA de producción con A = 10⁶ y con A0 | **sympy**: nodales a mano con `A` simbólica; `lim A→∞` = ideal del dominio; `A = 1e5` y `1e6` = MNA del dominio (1e-25) | hecho |
| Nueve montajes (inversor, no inversor, seguidor, sumador, diferencial —también desapareado—, instrumentación, I-V, Howland —equilibrada y no—, amplificador de corriente) | idem | idem | 11 casos sympy; `test_todos_los_montajes_del_spec_tienen_caso` | hecho; integrador y derivador en `calc_integrador` (CI-AN-17, ya existente) |
| (1) Realimentación negativa comprobada | `realimentacion_estable` | camino Vo → V− y polos del lazo con op-amp de un polo | las entradas cambiadas dan un polo a la derecha | hecho |
| (5) Hipótesis \\|Vo\\| < Vsat | `resuelve_opamp(vsat=…)` | — | −20 V ⇒ −13 V y fila falsa | hecho |
| Error de ganancia `−G/(A0+G)` | idem | MNA con A0 | fórmula exacta (Fraction) | hecho |
| Solver **CI-AN-OPREAL**: tabla de op-amps típicos (741, TL081, LM358, OPA277) marcada «típicos; verificar la hoja» | `analiza_opamp_real` (**nuevo**) | — | — | hecho |
| Balance de errores (Vos, IB±, Ios, CMRR, PSRR; peor caso y RSS; compensación R1∥Rf ⇒ Ios·Rf) | idem | — | **sympy** por superposición (4 op-amps × 2 montajes) y **ngspice** `.op` con Vos/IB como fuentes (0,5 %, el error de ganancia del macromodelo) | hecho |
| fH = GBW/(1+Rf/R1), error de ganancia, tr = 0,35/fH | idem | MNA de alterna: −3 dB por bisección; ganancia en continua por MNA DC frente a Cramer con A0 y Ro (1e-20) | **ngspice** (16 casos, 1e-4) | hecho |
| SR, fFP = SR/(2πVp) y distorsión por slew | idem | — | ejemplo del spec (7,96 kHz) | hecho |
| Ri(f), Ro(f) con \\|1 + T(jf)\\| complejo | idem | MNA con fuente de prueba | **ngspice** (1e-3 frente a la fórmula, 1e-9 frente al MNA) | hecho |
| Polo de la carga capacitiva | idem | — | — | **sin oráculo propio** (es 1/(2πRo·CL); la compensación con Riso está en CI-9.8) |

Defecto propio encontrado mientras se construía: la primera versión de Ro(f)
usaba `1 + |T|` en vez de `|1 + T(jω)|`; el MNA lo detectó (7,459 Ω frente a 6,818 Ω).

## 2. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_6_opamp.py -q` | **25 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_6_ngspice.py -q` (ngspice 42) | **16 passed** |

## 3. Lo que no está probado

TCVos y deriva de IB con la temperatura; PSRR y CMRR en frecuencia; el op-amp
de dos polos en `analiza_opamp_real` (sí en los filtros, ola 31); los datos de
los op-amps son típicos de hoja y no se contrastan con hojas reales.

## 4. Cierre (ola 39, 2026-10-27)

Ver `GATE-CIRCUITS-LAB-CI9-39.md`: deriva térmica, CMRR/PSRR(f), dos polos,
carga capacitiva con oráculos (la fila «sin oráculo propio» de §1 queda
cubierta) y la tabla de op-amps contrastada campo a campo.
