# Gate: CI-9 ola 3 — el diodo en circuito, con su punto de operación

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §9.2 (diodo en circuito ✓),
§9.5 (JFET ✓) · Código:
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/iv.py` · Pruebas:
`tests/test_circuits_ci9_diodo_circuito.py` (4).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La **curva I-V** con su recta de carga | ✅ | `EngineeringService.caracteristica_i_v` ✓ |
| El **punto de operación** marcado en la curva | ✅ | la vista I-V lo marca ✓ |
| El **punto de trabajo** del diodo (V, I, g_d, r_d) | ✅ | el punto Q lo enseña ✓ |
| El **JFET** en el punto de trabajo | ✅ | su fila, con `g_ds` ✓ |
| El punto de operación **coincide con el cálculo a mano** | ✅ | 4,3 mA y 0,7 V ✓ |

## 2. Lo que se comprobó (el oráculo es la mano)

Con la red exterior `V2 = 5 V` en serie con `R2 = 1 kΩ` y un diodo de
`Vγ = 0,7 V` ✓:

- el diodo conduce con **0,7 V** ✓ → la corriente es `(5 − 0,7)/1k = 4,3 mA` ✓;
- el motor da exactamente eso ✓ (con la tolerancia de la aritmética exacta ✓);
- y la **resistencia dinámica** del diodo sale como `r_d = n·V_T/I_D` ✓
  (comprobado al 1 % ✓): el modelo incremental es coherente con la física ✓.

## 3. Limpieza

Al revisar, se vio que el servicio nuevo **duplicaba** el
`caracteristica_i_v` que ya existía ✓ (de la ola de CI-2 ✓) → se quitó ✓ (código
muerto ✗) ✓. También se completó la fila del **JFET** en el punto Q ✓, que
estaba vacía ✓ (el JFET no tiene `r_pi`: su entrada es la puerta ✓, así que la
última columna lleva `g_ds` ✓).

## 4. Lo que sigue de CI-9

**CI-9.1** (la unión PN explicada ✓), **CI-9.4** (conmutación por control de
carga ✓), **CI-9.6** (op-amp real: errores y GBW ✓), **CI-9.7** (etapas con
transistor ✓), **CI-9.9** (filtros activos y osciladores ✓), **CI-9.10** (ruido,
referencias, PLL, ADC/DAC ✓) y **CI-9.11** (el catálogo CI-AN ✓).

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_diodo_circuito.py` (nuevo) | 4 |
| `tests/ -k circuits` | 1423 |
