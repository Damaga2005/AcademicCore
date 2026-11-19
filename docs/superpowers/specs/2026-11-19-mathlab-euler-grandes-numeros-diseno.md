# MathLab: sustituciones de Euler y ley de los grandes números — diseño

Estado: **aprobado por el usuario** (2026-11-19). Inventario de origen:
`docs/labs/MATHLAB-HUECOS-TEORICOS.md` §3, filas 3-4. Implementación en ML-25.

## 1. Objetivo y alcance

1. **Sustituciones de Euler** (`sustitucion_euler`): integrandas `R(x, √Q(x))` con
   `Q = a·x² + b·x + c` racional, racionalizadas por una de las tres formas clásicas.
2. **Ley de los grandes números** (`grandes_numeros`): ley débil para recompensas
   Bernoulli iid, la que nombra `MATH_LAB.md:271` en el bloque de bandidos.

**En alcance:** √a racional con `a>0` (forma 1), √c racional con `c>0` (forma 2),
√D racional con `D>0` (forma 3); integración de la función racional resultante con
el motor simbólico; vuelta a `x`; verificación derivando; `p` racional estricta,
`1 ≤ n ≤ 200`, `ε>0`, simulación sembrada con potencia estadística declarada.

**Fuera de alcance:** sustituciones con coeficientes irracionales no derivables por
el motor, varios radicales distintos, ley fuerte, leyes no Bernoulli, optimización
de `n`, cambios en `symbolic/`. No se inventan ejercicios oficiales.

## 2. Arquitectura y archivos

| Archivo | Responsabilidad |
|---|---|
| `src/.../mathlab/euler.py` | Extracción de `Q`, elección de forma, `X(t)`, `S(t)`, `T(x)`, integración, derivación de comprobación |
| `src/.../mathlab/grandes_numeros.py` | Enumeración binomial exacta, Chebyshev, simulación sembrada |
| `src/.../mathlab/calculadoras_ml25.py` | Registro de ambos ids, trazas y sellos |
| `src/.../mathlab/__init__.py` | Import de efectos secundarios |
| `src/.../mathlab/pulido.py` (`MUESTRAS`) | Una muestra canónica por operación |
| `src/.../ui/math_lab.py` (`BLOQUES`) | `sustitucion_euler` en «2 · Cálculo», `grandes_numeros` en «6 · Probabilidad» |
| docs | `MATH_LAB.md` §8.2 C/G y fila de bandidos, `COVERAGE_CATALOG.md` M-03/M-08, gate, HUECOS, VALIDACION_OFICIAL, TEST-SUITE, CHANGELOG, README |

## 3. Reglas exactas

### 3.1 Euler

| Forma | Condición | `√Q` | `x(t)` | `t(x)` |
|---|---|---|---|---|
| 1 | `a>0`, `u=√a ∈ ℚ` | `t − u·x` | `(t²−c)/(b+2u·t)` | `√Q + u·x` |
| 2 | `c>0`, `v=√c ∈ ℚ` | `t·x + v` | `(b−2v·t)/(t²−a)` | `(√Q − v)/x` |
| 3 | `D>0`, `s=√D ∈ ℚ`, `α,β ∈ ℚ` | `t·(x−α)` | `(αt² − aβ)/(t²−a)` | `√Q/(x−α)` |

Se elige la primera aplicable en orden 1, 2, 3. El integrando en `t` es
`R(X(t), S(t))·X′(t)`. La primitiva se integra en `t`, se reescribe con `t=T(x)` y
solo se entrega si `F′` coincide con `f` en 16 puntos deterministas
(`V.numeric_agreement`). Si no hay forma aplicable o la verificación falla:
`UnsupportedError` / `DISCREPANT`, nunca un resultado sin comprobar.

### 3.2 Ley débil

`μ = p`, `σ² = p(1−p)`, `Var(X̄ₙ) = p(1−p)/n`, cota de Chebyshev
`P(|X̄ₙ−p| ≥ ε) ≤ p(1−p)/(n·ε²)`. La probabilidad exacta se enumera con
`Fraction` sobre la binomial `Bin(n,p)`. La cota es el segundo camino analítico
(independiente de la enumeración). La simulación con semilla es un tercer camino
y solo se usa como puerta si `muestras · P(exacta) ≥ 20`; si no, se declara
«no informativa». El caso límite `|k/n − p| = ε` se compara con `Fraction`, no
con coma flotante (en `float`, `|3/10 − 1/2| < 1/5` y el caso desaparecía).

## 4. Trazas, sellos y regla 11

Ambas operaciones usan `Trace`, `V.Seal(V.VERIFIED, …)` y `_finalizar`. La ley
declara como hipótesis el iid. No hay ejercicios con solución oficial para estos
dos ids: se registra **gap de regla 11 declarado** en
`MATHLAB_VALIDACION_OFICIAL.md`, sin presentar los tests locales como evidencia
oficial.

## 5. Pruebas y límites

| Elemento | Test | Evidencia | Estado |
|---|---|---|---|
| Formas 1/2/3 y `R(x,√Q)` | `tests/test_mathlab_euler.py` (10) | derivación de la primitiva en 16 puntos | Verde |
| Ley débil | `tests/test_mathlab_grandes_numeros.py` (9) | enumeración binomial a mano + Chebyshev + semilla reproducible | Verde |
| Contrato/UI/arquitectura | gates ML-11, ML-12, UI, ARCH, oráculo | 197 tests | Verde |
| Muestras | `pulido.certifica()` | 129 operaciones, 0 fallos, 0 sin muestra | Verde |

No se ejecutó la suite completa ni CI remoto. No se afirma corrección general:
los tests validan los casos nombrados y los puntos deterministas.
