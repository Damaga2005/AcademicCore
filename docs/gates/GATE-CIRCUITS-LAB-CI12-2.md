# Gate: CI-12.2 olas 1–2 — Compensadores y realimentación de estado / Lyapunov

Fecha: 2026-10-19 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.3.7 (CI-CT-08),
§13.3.8 (CI-CT-11/12), §21.2.2 (CI-12.2) · Código:
`src/academic_core/domain/engineering/control/compensators.py`,
`state_design.py` (nuevos) y `__init__.py`.

Primeras olas de `CI-12.2` («Compensación, PID, estado, Ackermann, Lyapunov, ZOH»).
Ola 1: diseño de los compensadores de primer orden de §13.3.7. Ola 2: realimentación
de estado por Ackermann y por igualación de coeficientes, observador por dualidad y
ecuación de Lyapunov. Todo con aritmética exacta (`Fraction`/`Decimal`).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Adelanto `(1 + sT)/(1 + sαT)`, `α = (1 − sin φ_m)/(1 + sin φ_m)` | ✅ | `test_f8p1_control_ci12_compensators.py` (`lead_compensator`) |
| Ejemplo dorado `φ_m = 45°` → `α = 0,1716` | ✅ | idem (`alpha` ≈ 0,1715728752…) |
| `ω_m = 1/(T√α)` y `\|C(jω_m)\| = 1/√α` | ✅ | idem (módulo y fase en `jω_m`) |
| `arg C(jω_m) = φ_m` | ✅ | idem (`DecimalComplex.phase`) |
| Retardo `(1 + sT)/(1 + sβT)`, `β > 1`: DC unitaria, atenuación `1/β` | ✅ | idem (`lag_compensator`) |
| Retardo con fase negativa (es realmente retardo) | ✅ | idem |
| Avance y retardo se encadenan con `tf.series` | ✅ | idem (`TestLeadLagCascade`) |
| Entradas inválidas declaradas (`INVALID`) | ✅ | idem (`TestInvalid`) |
| Sin `float` en el dominio | ✅ | pruebas AST del módulo y del fichero de pruebas |

**22 pruebas nuevas**: `tests/test_f8p1_control_ci12_compensators.py`, 22/22 en verde.
Sin regresiones: el resto de `test_f8p1_control_ci12_*.py` (71) sigue verde.

## 2. Qué construye (y qué no)

1. **`lead_compensator(phi_m_deg, omega_m=… | T=…)`.** Devuelve `CompensatorDesign` con
   `α`, `T`, el cero `−1/T`, el polo `−1/(αT)`, `ω_m`, `1/√α` y los pasos. Exactamente uno
   de `omega_m` o `T` debe darse; el otro sale de `ω_m = 1/(T√α)`.
2. **`lag_compensator(beta, T)`.** Devuelve `CompensatorDesign` con el cero `−1/T`, el polo
   `−1/(βT)`, ganancia unidad en continua y atenuación `1/β` en alta frecuencia.
3. Un **avance + retardo** se compone con `tf.series(lead.tf, lag.tf)` (no se duplica aquí).

### Errata de la spec (§13.3.7)

La spec escribía el retardo como `(1 + sβT)/(1 + sT)` con `β > 1`. Esa forma tiene el cero
más cerca del origen que el polo: **adelanta fase** y **sube** la ganancia de alta frecuencia
(es la forma de avance). El retardo real es su **recíproca** `(1 + sT)/(1 + sβT)`, `β > 1`
(polo más cerca del origen, fase negativa, atenuación `1/β`), que es la implementada. La
spec se ha corregido en consecuencia.

## 3. Qué **no** entra (y así se declara)

- **PID (CI-CT-09)**: `pid_ideal`/`pid_series`/`pid_parallel` y `ziegler_nichols` (oscilación
  sostenida) ya existen en `pid.py`; faltan la **curva de reacción** y el **anti-windup**
  (olas siguientes de CI-12.2).
- **Espacio de estados (CI-CT-10…12)**: `statespace.py` ya da modelos, `tf_to_ss`/`ss_to_tf`,
  controlabilidad y autovalores; faltan Ackermann, observador, Lyapunov y ZOH (olas siguientes).
- **Control digital e identificación (CI-CT-13/14)**: olas siguientes.
- Aritmética exacta (`Decimal`), sin `float`.

## 4. Pruebas

`tests/test_f8p1_control_ci12_compensators.py` (22): α y ejemplo dorado, identidades de `ω_m`
y ganancia, módulo/fase en `jω_m`, cero/polo por `tf_to_zpk`, retardo (DC y `1/β`), cascada
por `series`, y los casos `INVALID` (rango de `φ_m`, escalas no positivas, `β ≤ 1`, booleano).

Verde: **22/22** (0 fallos, 0 errores, 0 skips).

## 5. Ola 2 — realimentación de estado, observador y Lyapunov

Código: `src/academic_core/domain/engineering/control/state_design.py` (nuevo).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Ackermann `K = e_n C^-1 φ_d(A)` | ✅ | `test_f8p1_control_ci12_statedesign.py` (`ackermann_gain`) |
| Igualación de coeficientes en forma canónica controlable | ✅ | idem (`place_poles`) |
| Ambos métodos coinciden | ✅ | idem (ejemplo de 2.º orden y uno de 3.º) |
| Ejemplo dorado `A = [[0,1],[0,0]]`, `B = [0;1]`, polos `-1,-2` → `K = [2 3]` | ✅ | idem |
| `eig(A − BK)` = polos deseados | ✅ | idem (`ss_eigenvalues`) |
| Observador por dualidad `(Aᵀ, Cᵀ)`, `L = Kᵀ` (`-3,-4` → `L = [7;12]`) | ✅ | idem (`observer_gain`) |
| Lyapunov `AᵀP + PA = −Q` por Kronecker | ✅ | idem (`lyapunov`) |
| Dorado `A = [[0,1],[-2,-3]]`, `Q = I` → `P = [[5/4,1/4],[1/4,1/4]]`, `P > 0` | ✅ | idem (Sylvester) |
| `A` inestable → `P` no definida positiva | ✅ | idem (`lyapunov_stability`) |
| Sistema singular (autovalores que suman 0) declarado `SINGULAR` | ✅ | idem |
| Sin `float` en el dominio | ✅ | pruebas AST del módulo y del fichero de pruebas |

**17 pruebas nuevas**: `tests/test_f8p1_control_ci12_statedesign.py`, 17/17 en verde.

### Qué construye

1. **`place_poles(A, B, poles)`.** Iguala los coeficientes del polinomio característico
   en la base canónica controlable (matriz de controlabilidad) y devuelve `K` (1×n).
2. **`ackermann_gain(A, B, poles)`.** `K = [0 … 0 1]·𝒞⁻¹·φ_d(A)` con `φ_d` evaluado por
   Horner matricial. Coincide con `place_poles` (se comprueba en los tests).
3. **`observer_gain(A, C, poles)`.** Diseño dual sobre `(Aᵀ, Cᵀ)`, `L = Kᵀ` (n×1).
4. **`lyapunov(A, Q)` / `lyapunov_stability(A)`.** Resuelve el sistema lineal en las
   entradas de `P` (Kronecker) y decide `P > 0` por los menores principales (Sylvester);
   degenerado → `SINGULAR`, nunca se adivina.

### Qué **no** entra (aún)

- **`e^{At}` / discretización ZOH y Tustin (CI-CT-13)**: ola siguiente.
- **Identificación por escalón y ARX (CI-CT-14)**: ola siguiente.
- **Polos deseados complejos**: se declaran no soportados por ahora (solo reales).

## 6. Pruebas (CI-12.2 olas 1–2)

`tests/test_f8p1_control_ci12_compensators.py` (22) y `tests/test_f8p1_control_ci12_statedesign.py`
(17). Verde: **39/39** (0 fallos, 0 errores, 0 skips). Sin regresiones: `test_f8p1_control.py`
(51/51) y el resto del motor `control/` siguen verdes.
