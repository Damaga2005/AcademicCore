# Gate: CI-12.2 (segunda tanda, olas 21–24) — Linealización, descomposición de Kalman y acción integral (CI-CT-11/12)

Fecha: 2026-10-19 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.3.8 (CI-CT-10 a 12),
§21.2.2 · Código: `src/academic_core/domain/engineering/control/nonlinear.py`
(nuevo), `kalman.py` (nuevo), `state_design.py`, `statespace.py`, `__init__.py` y
`ui/control.py`.

`CI-12.2` quedó cerrada en `GATE-CIRCUITS-LAB-CI12-2.md` (olas 1–20). Esta
**segunda tanda** (olas 21–24) abre los tres huecos que aquella declaraba como
fuera de alcance: la **linealización por jacobianos**, la **forma de Kalman** y
la **acción integral por estado aumentado**. (El identificador `CI-12.3` queda
reservado por el spec §21.2.2 para «GUM con pasos y Monte Carlo».)

Todo con aritmética exacta (`Fraction`/`Decimal`); sin `float` en el dominio.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Linealización exacta de sistemas racionales (Jacobiano por la regla del cociente) | ✅ | `test_f8p1_control_ci12_nonlinear.py` |
| No linealidad estática: ganancia `df/du` exacta | ✅ | idem |
| Acción integral: matrices aumentadas y ganancia | ✅ | `test_f8p1_control_ci12_statedesign.py` |
| Descomposición de Kalman: subespacios co/cu/uo/uu y forma transformada | ✅ | `test_f8p1_control_ci12_kalman.py` |
| Todo visible en la vista Control sin recalcular | ✅ | `test_circuits_ci12_disc_pid_ui.py` |

## 2. Ola 21 — linealización por jacobianos (CI-CT-12)

Código: `src/academic_core/domain/engineering/control/nonlinear.py` (nuevo).

El motor es exacto, así que una no linealidad **se declara** con polinomios
racionales exactos: cada ecuación de estado es `f(z) = N(z)/D(z)` con
`z = (x…, u…)`. El Jacobiano sale de la regla del cociente evaluada en el punto de
operación:

```
∂f/∂z_k = (∂N/∂z_k · D − N · ∂D/∂z_k) / D²
```

* `linearize(equations, x0, u0)` → `Linearization` (`a`, `b`, `values`,
  `equilibrium`, `detail`): el Jacobiano respecto a `x` y a `u`, el valor
  `f(x0, u0)` y si el punto es un equilibrio.
* `static_linearization(equation, u0)` → `(df/du, f(u0))`: el caso clásico de la
  no linealidad estática de entrada.
* Constructores de polinomios: `poly_from_dict` (exponentes), `poly_from_coeffs`
  (univariable, coeficientes descendentes) y `poly_from_matrix` (bivariado,
  `[i][j] = coef de x^i·u^j`).
* Un denominador nulo en el punto se declara `SINGULAR`; un punto que no es
  equilibrio se declara como tal (`equilibrium = False`).

**Límite honesto**: las trascendentales (`sin`, `exp`) no son representables con
aritmética exacta, así que **no** se linealizan por aproximación: quedan fuera
de alcance y se dice.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Jacobiano exacto del oscilador de Duffing en `(2, 0)` | ✅ | `test_f8p1_control_ci12_nonlinear.py` |
| Caso bivariado `f(x,u) = (x²+u)/(1+x)`: `∂f/∂x = 1/4`, `∂f/∂u = 1/2` | ✅ | idem |
| Un sistema LTI se linealiza a sí mismo | ✅ | idem |
| Detección del equilibrio | ✅ | idem |
| Denominador nulo → `SINGULAR` | ✅ | idem |
| No linealidad estática: `y = u²/(1+u²)` → ganancia `1/2` en `u = 1` | ✅ | idem |

**21 pruebas nuevas**: `tests/test_f8p1_control_ci12_nonlinear.py`, 21/21 en verde.

## 3. Ola 22 — acción integral por estado aumentado (CI-CT-11)

Código: `src/academic_core/domain/engineering/control/state_design.py`.

`integral_action(a, b, c, poles)` → `IntegralAction`: el estado aumentado
`z = [x; ξ]` con `ξ̇ = r − C x`, es decir `A' = [[A, 0], [−C, 0]]` y
`B' = [[B], [0]]`, y la ganancia de Ackermann sobre el par aumentado (un polo
deseado por estado aumentado, `n + 1`). Devuelve `k` (la ganancia aumentada),
`kx` y `ki` (la misma en la ley `u = −Kx·x + Ki·ξ`).

Dorado: `A = [[0,1],[0,0]]`, `B = [0;1]`, `C = [1,0]` y polos `−1, −2, −3` →
`K' = (11, 6, −6)`, `Kx = (11, 6)`, `Ki = 6`; los autovalores de `A' − B'·K'`
son exactamente `−1, −2, −3`.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Matrices aumentadas correctas | ✅ | `test_f8p1_control_ci12_statedesign.py` |
| `Kx` y `Ki` en la ley de control habitual | ✅ | idem |
| Los polos del lazo cerrado son los deseados | ✅ | idem |
| Número de polos incorrecto → `INVALID` | ✅ | idem |

**5 pruebas nuevas** (25 en total): `tests/test_f8p1_control_ci12_statedesign.py`, 25/25 en verde.

## 4. Ola 23 — descomposición de Kalman (CI-CT-11)

Código: `src/academic_core/domain/engineering/control/kalman.py` (nuevo).

`kalman_decomposition(ss)` → `KalmanDecomposition`: parte el espacio de estados
en los cuatro subespacios **co** (controlable-observable), **cu**
(controlable-no observable), **uo** (no controlable-observable) y **uu** (no
controlable-no observable), da la base de cada uno, la transformación `T` con la
forma `[co | cu | uo | uu]` y el modelo transformado `T⁻¹AT`, `T⁻¹B`, `CT`.

La aritmética interna es `Fraction` (el sistema lineal se resuelve con
Gauss-Jordan exacto) y el resultado se devuelve en `Decimal`.

Dorado: `A = [[0,1],[0,0]]`, `B = [0;1]`, `C = [1,0]` → todo el estado es «co»
(2/0/0/0); con `C = 0` → todo «cu» y `C' = 0`; con `B = 0` → todo «uo` y `B' = 0`.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Las cuatro dimensiones co/cu/uo/uu | ✅ | `test_f8p1_control_ci12_kalman.py` |
| El modelo transformado es semejante al original (`T·A' = A·T`) | ✅ | idem |
| La salida se conserva (`C' = C·T`) | ✅ | idem |
| `B'` solo alcanza la parte controlable y `C'` solo ve la observable | ✅ | idem |

**12 pruebas nuevas**: `tests/test_f8p1_control_ci12_kalman.py`, 12/12 en verde.

## 5. Ola 24 — las tres en la vista Control

Código: `src/academic_core/ui/control.py`. La pestaña **«Estado»** suma tres
métodos al selector: «Integral (estado aumentado)» (matrices aumentadas, `K`,
`Kx`, `Ki`), «Kalman (subespacios)» (dimensiones, bases y modelo transformado) y
«Linealización» (no linealidad estática `y = N(u)/D(u)` con su ganancia
`df/du`, o dinámica `ẋ = N(x,u)/D(x,u)` de un estado con `A`, `B` y `f(x0,u0)`).
Los campos se muestran/ocultan según el método y la UI no recalcula: todo lo
que aparece es lo que devuelve el motor.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| La acción integral coincide con el dominio | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| La descomposición de Kalman coincide con el dominio | ✅ | idem |
| La linealización estática y dinámica coinciden con el dominio | ✅ | idem |

**3 pruebas nuevas** (42 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 42/42 en verde.

## 6. Pruebas (CI-12.2, olas 21–24)

`tests/test_f8p1_control_ci12_nonlinear.py` (21), `…_kalman.py` (12) y
`…_statedesign.py` (25, +5). Verde: **58/58** (0 fallos, 0 errores, 0 skips).
Sin regresiones: `test_f8p1_control.py` (51/51) y el resto del motor `control/`
siguen verdes (motor CI-12: **363/363**; con `test_f8p1_control.py`, **414/414**). UI:
`test_circuits_ci12_disc_pid_ui.py` (42) en verde, más
`test_circuits_ci12_ola5_ui.py` (20) y `test_circuits_ci12_control_ui.py` (3).

**Suite completa**: los 56 ficheros `tests/test_circuits*.py` suman **1075/1075**
en verde; con la selección amplia `pytest tests/ -k circuits` son **1220/1220**.

## 7. Lo que queda abierto

La linealización cubre lo racional exacto; las no linealidades trascendentales
(`sin`, `exp`) quedan fuera de alcance por aritmética exacta, y siguen
pendientes las formas de Kalman **canónicas** (controlable, observable y modal
como *modelos*, no como descomposición) y la observabilidad con autocancelación.
