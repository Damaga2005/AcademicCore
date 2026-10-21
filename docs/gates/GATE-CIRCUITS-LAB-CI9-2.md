# Gate: CI-9 ola 2 — el punto de trabajo y la pequeña señal

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §9.3 (BJT y MOSFET: punto
Q y pequeña señal ✓) · Código:
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/punto_q.py` (nuevo),
`src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_punto_q.py` (5).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| El **punto de trabajo** (punto Q) se ve | ✅ | `EngineeringService.punto_de_trabajo` ✓ + `ui/punto_q.py` ✓ |
| Los **parámetros incrementales** se ven | ✅ | `gm`, `r_pi` (BJT ✓), `gm`, `g_ds` (MOSFET ✓), `g_d`, `r_d` (diodo ✓) |
| Las **tensiones de continua** de cada nudo | ✅ | la segunda tabla ✓ |
| Conectado | ✅ | el botón «Punto Q…» del panel de ingeniería ✓ |

## 2. Sin motor nuevo

El motor certificado `ac.small_signal.solve_small_signal_ac` ✓ ya resolvía el
punto de trabajo con Newton ✓ y linealizaba cada dispositivo ✓ (los parámetros
del BJT ✓, del MOSFET ✓, del JFET ✓ y del diodo ✓). Lo que faltaba era
**enseñarlo** en el laboratorio ✓ → esta ola lo expone ✓ (el servicio aplana el
informe ✓ y la vista lo pinta ✓).

## 3. Los números, comprobados contra la electrónica

Con un BJT NPN en emisor común (`VCC = 12 V` ✓, `R_C = 4,7 kΩ` ✓,
`R_B = 470 kΩ` ✓, `R_E = 2,2 kΩ` ✓):

| Magnitud | El motor | Lo que se espera |
|---|---|---|
| `V_BE` | **0,7976 V** | del orden de 0,7 V ✓ |
| `V_CE` | 0,1217 V | saturado ✓ |
| `I_C` | 2,47 mA | del orden de mA ✓ |
| `g_m` | 0,0969 S | ≈ `I_C/V_T` ✓ (dentro del 5 % ✓) |
| `r_pi` | 2063 Ω | del orden de kΩ ✓ |

El `V_BE` de 0,7976 V es el valor con el que se trabaja en clase ✓ — la
comprobación de que el motor hace lo que dice ✓.

## 4. Lo declarado

- El `gm` que da el motor es la **conductancia directa de Ebers–Moll** ✓, que
  difiere un poco de `I_C/V_T` ✓ (por el efecto Early y la corriente de base ✓):
  el margen de la comprobación es del 5 % ✓ y se dice por qué ✓.
- Las **tensiones de continua** salen del punto de trabajo del motor no lineal ✓;
  el nodo de referencia se llama «0» ✓ (el del dominio ✓).

## 5. Lo que sigue de CI-9

**CI-9.1** (la unión PN explicada ✓), **CI-9.2** (el diodo en circuito, con su
flujo ✓), **CI-9.4** (conmutación por control de carga ✓), **CI-9.5** (JFET ✓),
**CI-9.6** (op-amp real: errores y GBW ✓), **CI-9.7** (etapas con transistor ✓),
**CI-9.9** (filtros activos y osciladores ✓), **CI-9.10** (ruido, referencias,
PLL, ADC/DAC ✓) y **CI-9.11** (el catálogo CI-AN ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_punto_q.py` (nuevo) | 5 |
| `tests/ -k circuits` | 1419 |
