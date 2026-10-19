# Gate: CI-12.2 ola 1 — Compensadores de avance y retardo

Fecha: 2026-10-19 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.3.7 (CI-CT-08),
§21.2.2 (CI-12.2) · Código:
`src/academic_core/domain/engineering/control/compensators.py` (nuevo) y `__init__.py`.

Primera ola de `CI-12.2` («Compensación, PID, estado, Ackermann, Lyapunov, ZOH»). Cubre
el diseño de los dos compensadores de primer orden de §13.3.7 con aritmética exacta
(`Decimal`), reutilizando la capa de trigonometría de `domain/engineering/math`.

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
