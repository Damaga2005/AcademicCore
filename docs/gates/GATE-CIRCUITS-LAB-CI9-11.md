# Gate: CI-9 ola 11 — la estabilidad del lazo realimentado (§10.8)

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.8
«realimentación y estabilidad» → sub-ola de §10.8) y §10.8 (Routh-Hurwitz →
LGR → márgenes → compensación → verificación) · Código:
`src/academic_core/domain/engineering/circuits/estabilidad.py` (nuevo),
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/estabilidad.py` (nuevo),
`src/academic_core/ui/engineering.py`, y el motor compartido
`control/margins.py` + `control/locus.py` (ventana de barrido opcional) ·
Pruebas: `tests/test_circuits_ci9_estabilidad.py` (19).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Diagnóstico** estable / marginal / inestable | ✔ | Routh de `1+T` y raíces coinciden (`pole_inventory`) ✔ |
| **Routh-Hurwitz** de `1+T(s)=0`, con `ε` y polinomio auxiliar | ✔ | motor `control/stability.py` ya certificado (CI-12.1) ✔ |
| **Rango de K** de `1+T=0` | ✔ | `routh_gain_range`; recortado a `K > 0` ✔ |
| **K crítica** por Routh | ✔ | borde del rango ✔ |
| **K crítica** por el cruce con el eje `jω` (segundo camino) | ✔ | `jw_crossings`; coincide con Routh al 4,9e-13 ✔ |
| **Márgenes** de fase y de ganancia con sus frecuencias | ✔ | `margins` (Bode numérico + bisección) ✔ |
| **LGR**: ramas, asíntotas, centroide, rupturas y cruces | ✔ | `asymptote_report`, `breakaway_points`, `jw_crossings` ✔ |
| **Escalón**: sobreimpulso y asentamiento | ✔ | `step_specifications` (medido, 4001 muestras) ✔ |
| **MF ≈ 100·ζ** y **OS = 100·exp(−πζ/√(1−ζ²))** | ✔ | comprobaciones declaradas como **aproximadas** ✔ |
| La UI enseña el resultado sin recalcular | ✔ | `EstabilidadPanel` ✔ + botón «Estabilidad…» ✔ |

## 2. Los oráculos (a mano)

### 2.1 El ejemplo del temario

`T(s) = 1000/[(1+s/ω1)(1+s/ω2)]` con `f1 = 1 kHz` y `f2 = 1 MHz`
(`ω = 2π·f`):

| Magnitud | Fórmula | Oráculo del spec | Medido |
|---|---|---|---|
| diagnóstico | Routh de `1+T` | estable | **ESTABLE** ✔ |
| cruce de ganancia | `\|T(jωc)\| = 1` | `fc ≈ 786 kHz` | `ωc = 4 939 531,894 rad/s` → **786 134,6 Hz** ✔ |
| margen de fase | `180° + ∠T(jωc)` | `≈ 52°` | **51,90019003°** ✔ |
| `ζ` de los polos | `−Re(p)/\|p\|` | `≈ 0,52` | **0,50024994** ✔ |
| `ζ` de la aproximación | `MF/100` | `≈ 0,52` | **0,51900190** ✔ |
| sobreimpulso medido | escalón | `≈ 15 %` | **16,2837 %** ✔ |
| sobreimpulso teórico | `100·exp(−πζ/√(1−ζ²))` | — | **16,2837 %** (coincide con el medido al 3,4e-8) ✔ |
| asentamiento (2 %) | escalón | — | **1,284369 µs** ✔ |
| margen de ganancia | `1/\|T(jω180)\|` | no hay `ω180` (2.º orden) | declarado, `None` ✔ |
| rango de `K` | Routh | — | `0 < K < ∞` ✔ |

La diferencia entre `ζ = 0,5002` y `MF/100 = 0,5190` (0,0188) es la que el
spec ya avisa: `MF ≈ ζ·100` es una **aproximación**, no una igualdad, y así se
declara en la convención y en la verificación.

### 2.2 El lazo de tres polos iguales

`T(s) = K/(1+s/ω0)³` con `f0 = 1 kHz`: `(1+s/ω0)³ + K = 0` es estable para
`0 < K < 8`.

| Magnitud | Oráculo | Medido |
|---|---|---|
| rango de `K` | `0 < K < 8` | `0 < K < 8,000000000000000000000000001` ✔ |
| `K` crítica por Routh | `8` | `8,000000000000000000000000001` ✔ |
| `K` crítica por Bode | `8` | `8,000000000003894` ✔ (relativa **4,87e-13**) ✔ |
| margen de ganancia | `8` (18,06 dB) | `8,000000000003894` (**18,061800 dB**) ✔ |
| `ω180` | `ω0·√3` | `10 882,796185 rad/s` ✔ |
| `K = 100` | inestable, 2 polos en RHP | **INESTABLE**, 2 cambios de signo y 2 polos con `Re > 0` ✔ |

La `K` crítica de Routh no sale exactamente `8` porque el motor resuelve las
raíces reales de las entradas racionales de la tabla (numéricas); el segundo
camino (Bode) coincide al **4,9e-13**, que es la comprobación que el §10.8
pide. El valor se muestra tal cual, sin redondear a `8` (no se inventa).

## 3. Qué se amplió del motor compartido (sin romper su contrato)

`control/margins.py` barría por defecto `1e-6 … 1e6 rad/s` (≈ 159 kHz) y el
cruce del ejemplo cae en **4,94e6 rad/s**: los márgenes salían `UNSUPPORTED`
por la ventana, no por el lazo. Se añadieron **parámetros opcionales**
`omega_min` / `omega_max` (y su propagación por `gain_crossovers`,
`phase_crossovers`, `phase_crossover_bisection`, `margins` y
`locus.jw_crossings`). Sin argumentos, el camino es **el certificado**
(`SCAN_W_MIN … SCAN_W_MAX`, 40 puntos por década, 12 décadas): las 483
pruebas de `test_f8p1*` siguen pasando sin cambios.

El lazo de circuitos pide la ventana derivada de sus **polos y ceros** (dos
décadas de holgura), que es lo que un lazo de audio/RF necesita.

## 4. Qué se declara fuera de esta ola

- **El diseño de la compensación** (§10.8: polo dominante `Cc` y efecto
  Miller, adelanto/retardo de fase, cero de realimentación `Cf` en `Rf`,
  doble polo y margen frente a carga capacitiva): necesita las fórmulas de
  diseño y el Bode del compensador; se conecta al motor
  `control/compensators` en **CI-9.9**, con filtros y osciladores.
- **Retardos**: `T(s)` racional y de fase mínima; un retardo se aproximaría
  por Padé, declarado.
- **Polos y ceros en el origen** (`f = 0`): cambian la forma normalizada de
  `T(s)` (el integrador puro) y se declaran para la ola de control; esta ola
  pide frecuencias positivas.
- **Polos y ceros complejos**: la entrada es la del temario (pares reales);
  el LGR complejo se dibuja en la página de Control (CI-12) con su motor.
- **Construir `A′` con la carga de β y contrastarlo contra el MNA** sigue
  declarado de la ola 10 (§10.7); no es parte de §10.8.

## 5. Guardas

- `K ≤ 0` → `EntradaInvalida` (el lazo de esta ola es negativo y con
  ganancia positiva).
- Sin polos → `EntradaInvalida` (`T(s)` necesita al menos uno).
- `f ≤ 0` en un polo o un cero → `EntradaInvalida` (el origen se declara).
- Más ceros que polos → `EntradaInvalida` (`T(s)` no propia).
- Más de 32 polos → `EntradaInvalida` (límite del motor `control/`).
- El motor de control declara sus `ControlStatus`; lo que no puede dar
  (margen de ganancia sin `ω180`, escalón de un lazo inestable) queda a
  `None` con su motivo, nunca a un cero falso.

## 6. Pruebas

`tests/test_circuits_ci9_estabilidad.py`: **19/19** ✔ — el ejemplo del
temario (5) ✔, la `K` crítica y el rango (4) ✔, el LGR (2) ✔, las guardas y
la traza (3) ✔, el servicio (2) ✔, el panel y el botón (3) ✔.

Circuitos: **1386/1386** ✔ (`tests/test_circuits*.py`, medido) · Control:
**483/483** ✔ (`tests/test_f8p1*.py`, medido) — sin cambios por la ventana
opcional.
