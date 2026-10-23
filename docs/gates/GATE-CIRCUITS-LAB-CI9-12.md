# Gate: CI-9 ola 12 — el diseño de la compensación (§10.8)

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.8
«realimentación y estabilidad» → olas 10-12) y §10.8 (compensación: polo
dominante `Cc` y efecto Miller, adelanto/retardo, cero de realimentación
`Cf` en `Rf`, doble polo y margen frente a carga capacitiva) · Código:
`src/academic_core/domain/engineering/circuits/compensacion.py` (nuevo),
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/compensacion.py` (nuevo),
`src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_compensacion.py` (25).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Adelanto de fase** pasivo `R1`, `R2`, `C` | ✔ | `α = (1−sin φm)/(1+sin φm)`, `T = R1C`; fase en `f_m` = 45,000…° ✔ |
| **Retardo de fase** pasivo `R1`, `R2`, `C` | ✔ | `H(0)=1`, `H(∞)=1/β`; `f_p` y `β·f_p` ✔ |
| **Polo dominante** por `Cc` (Miller) y `MF` | ✔ | `p1 = 1/[2πr1(1+A2)Cc]`, `GBW = A0p1`, `p2`, cero RHP; `Cc` para 60° ✔ |
| **Cero de realimentación** `Cf` en un TIA | ✔ | `T = ωt(1+sRfCf)/[s(1+sRf(Cin+Cf))]`; `Cf` para 45° ✔ |
| **Carga capacitiva** y `Riso` | ✔ | `MF` frente a `CL`, `CL` máxima y `Riso` de aislamiento ✔ |
| **Doble polo** con cero | ✔ | `MF` sin cero, máximo con el cero y `fz` para 45°/60°; sin `K` crítica finita ✔ |
| Las cuatro redes de lazo contrastadas con `control.margins` | ✔ | `MF` analítico = `MF` de Bode (diferencias ≤ 1e-11) ✔ |
| Las dos redes pasivas contrastadas con su fase e identidades | ✔ | fase en `f_m` = 45,000…°; `R1‖R2 = αT/C`; `H(0)=1` y `H(∞)=1/β` ✔ |
| La UI enseña el resultado sin recalcular | ✔ | `CompensacionPanel` + botón «Compensación…» ✔ |

## 2. Los oráculos (a mano)

### 2.1 Adelanto y retardo

| Red | Magnitud | Fórmula | Medido |
|---|---|---|---|
| Adelanto 45° a 1 kHz, `C = 10 nF` | `α` | `(1−sin 45°)/(1+sin 45°)` | **0,17157287525380990** ✔ |
| | `R1` | `T/C` | **38 423,402213 Ω** ✔ |
| | `R2` | `αR1/(1−α)` | **7 957,747155 Ω** ✔ |
| | `f_cero` / `f_polo` | `1/(2πT)` / `1/(2παT)` | **414,213562 Hz** / **2 414,213562 Hz** ✔ |
| | fase en `f_m` | `atan(ωmT) − atan(ωmαT)` | **45,000000000000000°** ✔ |
| Retardo `β=10`, `f_p=100 Hz`, `C=1 µF` | `R2` | `T/C = 1/(2πβf_pC)` | **159,154943 Ω** ✔ |
| | `R1` | `(β−1)R2` | **1 432,394488 Ω** ✔ |
| | `f_cero` / `f_polo` | `βf_p` / `f_p` | **1 000 Hz** / **100 Hz** ✔ |
| | fase en `f_p` | `atan(1/β) − 45°` | **−39,289407°** ✔ |

La red de adelanto es **pasiva**: su continua vale `α` (no 1) y la red
normalizada `H/α` es la del motor `control.compensators`; la pérdida `α` la
absorbe la ganancia del amplificador. Se declara y se comprueba que
`R1‖R2 = αT/C`. La red de retardo sí tiene continua unitaria.

### 2.2 Polo dominante por `Cc`

`gm1 = 0,1 mS`, `gm2 = 1 mS`, `r1 = 10 MΩ`, `r2 = 1 MΩ`, `CL = 10 pF`:
`A2 = 1000`, `A0 = 10⁶`.

| Magnitud | Fórmula | Medido |
|---|---|---|
| `p1` con `Cc = 5 pF` | `1/[2πr1(1+A2)Cc]` | **3,179918943 Hz** ✔ |
| `GBW` | `A0·p1` | **3 179 918,942895 Hz** ✔ |
| `p2` | `gm2/(2πCL)` | **15 915 494,309190 Hz** ✔ |
| cero RHP | `gm2/(2πCc)` | **31 830 988,618379 Hz** ✔ |
| `Rz` de anulación | `1/gm2` | **1 000 Ω** ✔ |
| `MF` | `180° − atan(ωc/ωp1) − atan(ωc/ωp2) − atan(ωc/ωz)` | **73,231538849497°** ✔ |
| `Cc` para `MF = 60°` | bisección sobre el `MF` exacto | **1,971109565526 pF** ✔ |
| `MF` resultante | — | **60,000000000000°** ✔ |

El `MF` se obtiene resolviendo `|T(jω)| = 1` como **cuadrática en `ω²`**;
Bode da el mismo valor (`73,231538849499°` vs `73,231538849497°`, diferencia
**1,3e-12**). El cero RHP queda por encima del cruce y se declara; `Rz` solo
se informa, no se diseña.

### 2.3 Cero de realimentación de un TIA

`Rf = 1 MΩ`, `Cin = 10 pF`, `GBW = 10 MHz`:

| Magnitud | Fórmula | Medido |
|---|---|---|
| `Cf` para `MF = 45°` | bisección sobre `T(s)` | **0,324026358682 pF** ✔ |
| `f_polo` | `1/[2πRf(Cin+Cf)]` | **15 415,976051 Hz** ✔ |
| `f_cero` | `1/(2πRfCf)` | **491 179,000805 Hz** ✔ |
| `MF` | `90° + atan(ωcτz) − atan(ωcτp)` | **45,000000000000°** ✔ |
| `Cf` clásico | `√[Cin/(2πRf·GBW)]` | **0,398942280401 pF** ✔ |
| `MF` con el clásico | — | **52,808334409°** ✔ |

El `Cf` clásico **no** da 45° con este modelo de dos polos: deja **52,8°**.
No se presenta como igualdad; se declara la diferencia y se diseña el `Cf`
exacto por bisección.

### 2.4 Carga capacitiva y `Riso`

`GBW = 10 MHz`, `Ro = 50 Ω`, `CL = 1 nF`, `Riso = 0`:

| Magnitud | Fórmula | Medido |
|---|---|---|
| polo de carga | `1/[2π(Ro+Riso)CL]` | **3 183 098,861838 Hz** ✔ |
| `MF` en la carga | `90° − atan(ωcτ)` | **31,413171502391°** ✔ |
| `CL` máxima para 45° | bisección sobre `CL` | **450,158158079 pF** ✔ |
| `MF` con realimentación antes de `Riso` | lazo de un polo | **90°** ✔ |
| `Riso` sugerida (polo a `5·GBW`) | `1/[2π·5·GBW·CL] − Ro` | **0 Ω** con `CL = 1 nF`; **268,309886 Ω** con `CL = 10 pF` ✔ |

La `Riso` **dentro** del lazo empeora el margen (aumenta `τ`); su papel es
aislar. Con la realimentación tomada **antes** de `Riso`, el lazo no ve `CL`
y el polo de carga queda en `1/[2π(Ro+Riso)CL]`.

### 2.5 Doble polo con cero

`f_dp = 1 MHz`, `K = 10`:

| Magnitud | Fórmula | Medido |
|---|---|---|
| `MF` sin cero | `180° − 2·atan(√(K−1))` | **36,869897645844°** ✔ |
| `MF` máximo (cero en `f_dp`) | `180° − atan(√(K²−1))` | **95,739170477267°** ✔ |
| `fz` para `MF = 60°` | bisección por encima de `f_dp` | **6,806510477568 MHz** ✔ |
| `MF` resultante | `180° − 2·atan(ωc/ωdp) + atan(ωc/ωz)` | **60,000000000000°** ✔ |
| `K` crítica | `1+T(s)=0` es de segundo grado | **sin `K` crítica finita** ✔ |

El cero sube el margen desde 36,87° hasta 95,74° como máximo; el objetivo
tiene que estar **entre** esos dos extremos (se declara si no). El lazo
compensado es de segundo orden con coeficientes positivos: no hay `K`
crítica finita, que es la comprobación que el §10.8 busca con el cero.

## 3. Qué se declara (hipótesis y límites)

- **Redes pasivas sin carga**: el adelanto y el retardo suponen que la red no
  se carga; en el adelanto, la pérdida de continua `α` la absorbe la ganancia
  del amplificador.
- **Polo dominante**: modelo de **dos etapas** con `gm1`, `gm2`, `r1`, `r2` y
  `CL`; no se modelan otros polos, el slew rate ni el `CMRR`. `Rz = 1/gm2`
  solo se informa.
- **TIA**: `A(s) = ωt/s` y el lazo de dos polos de arriba; no se modelan el
  segundo polo del op-amp, el ruido ni la capacidad de entrada distribuida.
  El `Cf` clásico se compara, pero **no** se usa como si diera 45°.
- **Carga capacitiva**: `A(s) = GBW/s`; no se modelan el segundo polo ni una
  carga resistiva (la caída de continua con `RL` no entra). La `Riso` se
  propone para la realimentación **antes** de ella; dentro del lazo empeora.
- **Doble polo**: `T(s) = K(1+s/ωz)/(1+s/ωdp)²`, sin otros polos; el objetivo
  de `MF` tiene que estar entre el valor sin cero y el máximo con el cero en
  `f_dp`.
- **Filtros activos y osciladores** (§10.10, §10.11) siguen en **CI-9.9**;
  esta ola cierra la compensación de §10.8, no los filtros.

## 4. Guardas

- `φm` fuera de `(0°, 90°)`, `β ≤ 1`, `K ≤ 1` y `MF` objetivo fuera de
  `(0°, 90°)` → `EntradaInvalida`.
- Frecuencias, capacidades y resistencias `≤ 0` (salvo `Riso` y `Cf`, que
  admiten `0` cuando se evalúa el caso sin compensar) → `EntradaInvalida`.
- `Cc = 0`, `Cf < 0` y `Riso < 0` → `EntradaInvalida`.
- Un objetivo de doble polo fuera de `[MF sin cero, MF máximo]` →
  `EntradaInvalida`, con el valor del extremo en el mensaje.
- El servicio devuelve `INVALID_INPUT` con el motivo; nunca un número falso.

## 5. Pruebas

`tests/test_circuits_ci9_compensacion.py`: **25/25** ✔ — adelanto (3) ✔,
retardo (2) ✔, polo dominante (3) ✔, TIA (3) ✔, carga (3) ✔, doble polo (3)
✔, guardas y tipos (2) ✔, servicio (3) ✔, panel y botón (3) ✔.

Circuitos: **1411/1411** ✔ (`tests/test_circuits*.py`, medido) · Control:
**483/483** ✔ (`tests/test_f8p1*.py`, medido).
