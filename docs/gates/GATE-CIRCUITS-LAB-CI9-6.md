# Gate: CI-9 ola 6 — los tiempos de conmutación del BJT (CI-9.4)

Fecha: 2026-10-22 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.4 «conmutación y
opto» ✓), §9.4.1 (modelos y no ideales del BJT ✓: «conmutación (ts, td, tr, tf) por
control de carga» ✓) · Código:
`src/academic_core/domain/engineering/circuits/control_carga.py` (ampliado ✓),
`src/academic_core/application/engineering.py`, `src/academic_core/ui/conmutacion_bjt.py`
(nuevo ✓), `src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_conmutacion_bjt.py` (12).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| Los **cuatro tiempos** del §9.4.1 | ✅ | td 15,08 ns ✓ tr 0,843 ns ✓ ts 5,978 ns ✓ tf 0,854 ns ✓ |
| Todos salen de **una sola ecuación** (§9.4.1 «control de carga») | ✅ | `dQ_B/dt = i_B − Q_B/τ_B` ✓, `i_C = Q_B/τ_F` ✓ |
| La solución **paso a paso** de la carga de base | ✅ | 14 puntos ✓ (subida ✓, almacenamiento ✓, caída ✓) |
| El **segundo camino** (§4.12 ✓) con el motor de transitorios | ✅ | desviación máxima de los cuatro tiempos **8,0e-6** ✓ |
| Las **convenciones** del 10 %/90 % declaradas | ✅ | `CONVENCION_SUBIDA` ✓, `CONVENCION_CAIDA_BJT` ✓ |
| La UI lo enseña sin recalcular | ✅ | `ConmutacionBJTPanel` ✓ + el botón «Conmutación BJT…» ✓ |

## 2. Las fórmulas y el oráculo

Con un transistor de conmutación típico (`V_I = 5 V`, `V_BE(on) = 0,7 V`,
`R_B = 1 kΩ`, `C_be = 100 pF`, `I_B1 = I_B2 = 1 mA`, `I_CS = 10 mA`, `β = 100`,
`τ_F = 100 ps`):

| Tiempo | Fórmula | Oráculo | Medido |
|---|---|---|---|
| retardo `t_d` | `R_B·C_be·ln[V_I/(V_I − V_BE(on))]` | 15,08228897 ns | 15,08228897 ns ✓ |
| subida `t_r` | `τ_B·ln[(β·I_B1 − 0,1·I_CS)/(β·I_B1 − 0,9·I_CS)]` | 0,84260344 ns | 0,84260344 ns ✓ |
| almacenamiento `t_s` | `τ_B·ln[(I_B1 + I_B2)/(I_CS/β + I_B2)]` | 5,97837001 ns | 5,97837001 ns ✓ |
| caída `t_f` | `τ_B·ln[(I_CS/β + I_B2)/(0,1·I_CS/β + I_B2)]` | 0,85359849 ns | 0,85359849 ns ✓ |

La constante de la base es `τ_B = β·τ_F = 10 ns` ✓, la carga en el borde de la
saturación `Q_sat = τ_F·I_CS = 1 pC` ✓, la de régimen `Q_B = I_B1·τ_B = 10 pC` ✓ y
la sobrante `Q_x = 9 pC` ✓: el transistor entra **diez veces** por encima del
borde de la saturación ✓, que es lo que hace que `t_s` domine la conmutación ✓.

**Convenciones declaradas** (§14.1.2 ✓): la subida es del **10 % al 90 %** de la
corriente de colector ✓ y la caída del **90 % al 10 %** ✓ — las del libro ✓. Los
dos tiempos se declaran en el resultado (`convencion_subida` ✓ / `convencion_caida` ✓)
y la UI los repite ✓.

## 3. El segundo camino (y los dos intentos fallidos)

La ecuación de la carga de base **es** la de un condensador con una resistencia en
paralelo y una fuente de corriente ✓:

```
C₀ = Q_ref F          (la carga como tensión ✓, magnitudes de orden uno ✓)
R₁ = τ_B/C₀ Ω         (la recombinación ✓)
I₁ = i_B              (la corriente de base ✓)
```

y el **motor de transitorios certificado** (`mna.transient` ✓) la resuelve sin
saber nada de transistores ✓. Son **tres corridas continuas** ✓ —una por fase ✓—
cada una desde su condición inicial ✓: el corte para la subida ✓, el régimen para
el apagado ✓, y el RC de entrada para el retardo ✓.

| Tiempo | Del motor | Desviación relativa |
|---|---|---|
| `t_d` | 15,08231173 ns | 1,5e-6 ✓ |
| `t_r` | 0,84260341 ns | 2,4e-8 ✓ |
| `t_s` | 5,97836810 ns | 3,2e-7 ✓ |
| `t_f` | 0,85360528 ns | 8,0e-6 ✓ |

1203 muestras del motor ✓. El retardo se resuelve aparte porque es **otra
variable** (la tensión de la unión ✓, no la carga ✓).

Los dos intentos que no valieron:

1. **Una sola corrida con un escalón** a mitad (encendido → apagado ✓): el
   método TR arranca un escalón con **un paso de error** ✗ y la conmutación
   salía desplazada ✓ — se midió `t_s` un **1,2 %** corto ✗.
2. **Alinear el escalón en la rejilla** del motor ✓: el motor lo aplica en el
   paso anterior ✗ y el error pasó a **2,5 %** ✗ (se midió ✓).

La causa es la misma en los dos casos ✗: la discontinuidad de la fuente ✗. Con
tres corridas **continuas** ✓ no hay discontinuidad ✓ y la desviación baja a
**8,0e-6** ✓ (el error de truncamiento del TR ✓).

## 4. Limpieza

- Las tres fases llevan **su propio instante desde su comienzo** ✓ (la subida
  desde el corte ✓, el almacenamiento y la caída desde el apagado ✓), como pide
  el §9.2.2 ✓ («la solución paso a paso» ✓). Una línea de tiempo única
  obligaría a inventar la duración del estado de conducción ✗, que no la pide
  el spec ✗: la primera versión mezclaba los dos orígenes ✗ y la prueba de
  orden lo detectó ✓.
- Los datos imposibles (una entrada que no supera la conducción ✓, una base que
  no satura ✓, una base que no llega al 90 % ✓, una corriente de apagado nula ✓)
  se **declaran** (`EntradaInvalida` ✓ / `INVALID_INPUT` ✓), no se aproximan ✓.
- La exponencial es la **certificada** de `control.response` ✓ (`_exp` ✓): no se
  escribe un motor nuevo ✓ (§4.12 ✓).

## 5. Lo que sigue de CI-9.4

- Los **dispositivos optoelectrónicos** (§9.7 ✓: heterounión ✓, fotodiodo ✓,
  fototransistor ✓, LED ✓, celda solar ✓).

Y de CI-9 en general: **CI-9.8** (realimentación ✓), **CI-9.9** (filtros y
osciladores ✓), **CI-9.10** (ruido, referencias, PLL, convertidores ✓) y
**CI-9.11** (el catálogo CI-AN ✓), más el resto de **CI-9.7** (Ri/Ro/Ai por dos
caminos ✓, Miller ✓, cortes ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_conmutacion_bjt.py` (nuevo) | 12 |
| `tests/ -k circuits` | **1453** |

Medido: `pytest tests/ -k circuits` → 1453 ✓ (1441 en el commit anterior ✓ +
12 nuevas ✓). `tests/test_circuits_ci9_conmutacion.py` (13 ✓) sigue verde ✓:
el módulo de control de carga se amplió sin tocar lo certificado ✓.
