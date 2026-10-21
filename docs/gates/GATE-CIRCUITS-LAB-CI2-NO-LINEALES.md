# Gate: CI-2 — los no lineales en el MNA simbólico (camino incremental)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §3 (fase CI-2), §4.11,
§4.12, §6.9 · Código:
`src/academic_core/domain/engineering/circuits/simbolico_incremental.py`
(nuevo), `src/academic_core/application/engineering.py` ·
Pruebas: `tests/test_circuits_simbolico_incremental.py` (10).

El límite que quedaba («los diodos, transistores y op-amp con saturación siguen
fuera del MNA simbólico: requieren punto de trabajo») se **ataca** aquí: el
**diodo** entra ✓, y el transistor y el op-amp con saturación se **declaran**
con el motivo exacto ✓.

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| El diodo entra en el camino simbólico | ✅ | `circuito_incremental` + `H(s)`/`Z(s)` con el diodo sustituido por su `rd` |
| El punto de trabajo es el del motor no lineal certificado | ✅ | `mna.nonlinear.solve_nonlinear_dc` sobre el circuito en continua |
| El segundo camino (§4.12) se mantiene | ✅ | el MNA simbólico contrasta con el motor exacto **sobre el mismo circuito incremental** |
| El transistor se declara (no se aproxima) | ✅ | `UNSUPPORTED` con el motivo |
| La UI lo sirve sin cambios | ✅ | el servicio elige el camino; los botones «H(s)…» y «Thévenin/Norton…» no cambian |

## 2. La idea

El MNA simbólico (§4.11) cubre un circuito **lineal** ✓: R, L, C, fuentes y
dependientes ✓. Un diodo **no** tiene impedancia ✓ —no es lineal— ✓, pero su
**modelo incremental** en el punto de trabajo sí lo es ✓: en el punto de
operación el diodo es una resistencia dinámica `rd = 1/gd` ✓.

El módulo cose tres piezas **sin motor propio** ✓:

1. el **circuito en continua** — `mna.analysis.dc_equivalent` ✓ (los
   condensadores abiertos, las bobinas en cortocircuito ✓): la **misma**
   transformación que usa el camino certificado de pequeña señal ✓;
2. el **punto de trabajo** — `mna.nonlinear.solve_nonlinear_dc` ✓ (el motor no
   lineal de F8-H/I/K ✓, con diodos de Shockley ✓);
3. el **MNA simbólico** sobre el circuito incremental ✓.

Y la `rd` sale de las **mismas primitivas certificadas** ✓:
`mna.diode.shockley_conductance` ✓ (la derivada exacta de la corriente de
Shockley ✓).

## 3. Lo que se ve

Con `V1 = 5 V`, `R1 = 1 kΩ`, `D1` y `R2 = 2 kΩ`:

- el punto de trabajo converge ✓ → `V(mid) = 0,6904 V` ✓;
- el diodo se sustituye por su `rd = 6,5210 Ω` ✓;
- la `H(s)` sale **simbólica** ✓: `(R2//R3)/(R1+R2//R3)` ✓ (con `R3` = la
  resistencia interna del diodo ✓);
- y el **segundo camino** confirma ✓: «coincide con el motor exacto (MNA) en
  1 punto(s) reales de s» ✓.

El informe dice **en qué punto** se evaluó ✓: el primer paso es
«pequeña señal: punto de trabajo → circuito incremental (D1 → 6,521… Ω)» ✓.

## 4. Lo que se declara (y por qué)

- **El transistor (BJT, MOSFET, JFET)**: su modelo incremental es el
  **híbrido-π** ✓, que lleva un transconductador `gm·v_be` entre dos nodos ✓
  —un control **diferencial** ✗, y el MNA simbólico solo admite el control por
  **fuente de tensión** ✓. Lo cubre el análisis de **pequeña señal en
  alterna** ya certificado (`ac.small_signal` ✓), que es donde lo piden los
  ejercicios de CCE ✓ → trabajo de **CI-9** ✓.
- **El op-amp con saturación**: su modelo incremental (ganancia finita y `R_o`)
  es de **CI-9** ✓.
- **Un punto de trabajo que no converge** ✓, o una `gd` no válida ✓: se
  declara ✓.

## 5. El servicio

`EngineeringService.equivalente_simbolico` y `funcion_transferencia` eligen el
camino **incremental** cuando el circuito tiene algún dispositivo no lineal ✓
(`D`, `Q`, `M`, `J` ✓) y el camino normal si no ✓. La UI no cambia ✓: los
botones «H(s)…» y «Thévenin/Norton…» llaman al servicio ✓.

## 6. Las pruebas

`tests/test_circuits_simbolico_incremental.py` (10) ✓ con dos oráculos
**independientes** ✓:

- la **`rd`** se recalcula a mano con la fórmula de Shockley ✓
  (`g = Is/(n·Vt)·e^(Vd/(n·Vt))` ✓, la derivada exacta ✓) y coincide con el
  motor ✓ (tolerancia relativa de `1e-20` ✓, porque el motor calcula con 50
  dígitos ✓);
- la **`H(s)`** se contrasta con el **motor exacto** sobre el mismo circuito
  incremental ✓ (el segundo camino del §4.12 ✓).

Además: el punto de trabajo es el real ✓ (el nodo del medio entre 0,3 V y 1 V
✓), el condensador no lo impide ✓ (el punto de trabajo es en continua ✓), el
transistor se declara ✓, un circuito sin no lineales queda igual ✓ y el
servicio lo sirve ✓.

## 7. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_simbolico_incremental.py` (nuevo) | 10 |
| `tests/ -k circuits` | 1293 |
