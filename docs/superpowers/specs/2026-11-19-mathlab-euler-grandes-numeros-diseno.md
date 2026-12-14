# MathLab: sustituciones de Euler y ley de los grandes números — diseño

Estado: **aprobado por el usuario** (2026-11-19), **ampliado ML-26/ML-27** (2026-11-19).
Inventario de origen: `docs/labs/MATHLAB-HUECOS-TEORICOS.md` §3, filas 3-4.

## 1. Objetivo y alcance

1. **Sustituciones de Euler** (`sustitucion_euler`): integrandas `R(x, √Q(x))` con
   `Q = a·x² + b·x + c` racional, racionalizadas por una de las tres formas clásicas.
2. **Ley de los grandes números** (`grandes_numeros`): ley débil iid, la que nombra
   `MATH_LAB.md:271` en el bloque de bandidos.

**En alcance (ML-27):** las tres formas de Euler con √a, √c o √D racional o
irracional (torres sobre ℚ(√·)); `forma: 1|2|3` fuerza la variante; integrandas
`P(x)(√Q)^±1` con `P` polinómico racional. Ley débil iid para Bernoulli, binomial,
uniforme discreta, geométrica y binomial negativa (colas exactas `Fraction`);
Poisson parcial declarado; cotas Markov, Chebyshev, Cantelli, Hoeffding y
Chernoff; `1 ≤ n ≤ 2000`, presupuesto `n·muestras ≤ 2·10⁶`, verificación derivando
y semilla de `Peticion`.

**Fuera de alcance:** otros radicales, `P(x)` no polinómica, factorización general
sobre torres, leyes no iid, ley fuerte, corrección general, cambios en `symbolic/`.
No se inventan ejercicios oficiales.

## 2. Arquitectura y archivos

| Archivo | Responsabilidad |
|---|---|
| `src/.../mathlab/euler.py` | Extracción de `Q`, elección de forma, `X(t)`, `S(t)`, `T(x)`, integración, derivación de comprobación |
| `src/.../mathlab/euler_torres.py` (ML-26/27) | Tres formas con √ irracional: denominadores lineales y cuadráticos elevados a potencias sobre torres, con verificación por derivación |
| `src/.../mathlab/grandes_numeros.py` | Enumeración binomial exacta, Chebyshev, simulación sembrada |
| `src/.../mathlab/calculadoras_euler_grandes_numeros.py` | Registro de ambos ids, trazas y sellos |
| `src/.../mathlab/__init__.py` | Import de efectos secundarios |
| `src/.../mathlab/pulido.py` (`MUESTRAS`) | Una muestra canónica por operación |
| `src/.../ui/math_lab.py` (`BLOQUES`) | `sustitucion_euler` en «2 · Cálculo», `grandes_numeros` en «6 · Probabilidad» |
| docs | `MATH_LAB.md` §8.2 C/G y fila de bandidos, `COVERAGE_CATALOG.md` M-03/M-08, gate, HUECOS, VALIDACION_OFICIAL, TEST-SUITE, CHANGELOG, README |

## 3. Reglas exactas

### 3.1 Euler

| Forma | Condición | `√Q` | `x(t)` | `t(x)` |
|---|---|---|---|---|
| 1 | `a>0`, `u=√a` (∈ℚ o ∉ℚ) | `t − u·x` | `(t²−c)/(b+2u·t)` | `√Q + u·x` |
| 2 | `c>0`, `v=√c ∈ ℚ` | `t·x + v` | `(b−2v·t)/(t²−a)` | `(√Q − v)/x` |
| 3 | `D>0`, `s=√D ∈ ℚ`, `α,β ∈ ℚ` | `t·(x−α)` | `(αt² − aβ)/(t²−a)` | `√Q/(x−α)` |

Se elige la primera aplicable en orden 1, 2, 3 (primero las racionales; si
ninguna aplica y `a>0`, la forma 1 sobre ℚ(√a)). El integrando en `t` es
`R(X(t), S(t))·X′(t)`; en la vía irracional su denominador es una potencia del
único factor lineal `D=b+2√a·t`, que se integra con división polinómica y
desplazamiento sobre la torre. La primitiva se reescribe con `t=T(x)` y solo se
entrega si `F′` coincide con `f` en 16 puntos deterministas
(`V.numeric_agreement`). Si no hay forma aplicable o la verificación falla:
`UnsupportedError` / `DISCREPANT`, nunca un resultado sin comprobar.

### 3.2 Ley débil

`Var(X̄ₙ) = Var(X)/n`, cota de Chebyshev `Var(X)/(n·ε²)`. La probabilidad exacta
se enumera con `Fraction`: recurrencia `pmf(k+1) = pmf(k)·(N−k)/(k+1)·p/(1−p)`
para Bernoulli/binomial, y convolución n-ésima para uniforme discreta. La cota
es el segundo camino analítico (independiente de la enumeración). La simulación
con semilla es un tercer camino y solo se usa como puerta si
`muestras · P(exacta) ≥ 20`; si no, se declara «no informativa». El caso límite
se compara con `Fraction`, no con coma flotante (en `float`, `|3/10−1/2| < 1/5`
y el caso desaparecía). `n·muestras` tiene un presupuesto explícito y `n>2000`
se rechaza con motivo.

## 4. Trazas, sellos y regla 11

Ambas operaciones usan `Trace`, `V.Seal(V.VERIFIED, …)` y `_finalizar`. La ley
declara como hipótesis el iid. No hay ejercicios con solución oficial para estos
dos ids: se registra **gap de regla 11 declarado** en
`MATHLAB_VALIDACION_OFICIAL.md`, sin presentar los tests locales como evidencia
oficial.

## 5. Pruebas y límites

| Elemento | Test | Evidencia | Estado |
|---|---|---|---|
| Tres formas con √ racional/irracional y `forma` forzable | `tests/test_mathlab_euler.py` (25) | derivación de la primitiva en hasta 16 puntos | Verde |
| Ley débil (5 leyes, 5 cotas, n≤2000) | `tests/test_mathlab_grandes_numeros.py` (32) | enumeración independiente + cotas + semilla reproducible | Verde |
| Contrato/UI/arquitectura/docs | gates ML-11, ML-12, UI, ARCH, oráculo, docs | 205 tests | Verde |
| Muestras | `pulido.certifica()` | 129 operaciones, 0 fallos, 0 sin muestra | Verde |

No se ejecutó la suite completa ni CI remoto. No se afirma corrección general:
los tests validan los casos nombrados y los puntos deterministas.

## 8e. Últimos casos acotados (ML-37)

- `ln` de sumas: se factoriza el término dominante y se prueba que el resto es
  despreciable por comparación exacta de escalas; falla cerrado con dominantes
  comparables, signo no fijo o cancelación con un término externo.
- `raiz_exacta`: caso `sqrt(S²)=|S|` con `|S|≥0` por semántica **declarada** del
  nodo `abs`, no por decisión de signo; cualquier otra forma con `abs` sigue
  rechazada. 14 tests nuevos.

## 8d. Últimos rechazos y verificador a 14 reglas (ML-36)

- Abel-Ruffini: los llamadores de Laplace y EDO emiten `RealRoot` certificados
  para factores de grado ≥5 en vez de degradar a numérico; se verifican Bézout,
  congruencia y acuerdo numérico.
- EDO: familia exacta Lagrange/d'Alembert acotada, con hipótesis comprobada.
- Puiseux: el guardo de `limites_termino_principal.py:768` delega en `_puiseux` y devuelve series
  de orden fraccionario; el superexponencial acepta signo cambiante cuando
  `|f|→0` es decidible.
- Verificador: `recurrencia_lineal` y `raiz_exacta` (14 reglas), con límites y
  no-claims declarados (sin unicidad, sin raíces simbólicas).

Lo imposible o por decisión se mantiene: Abel-Ruffini como fórmula, EDO general,
Γ racional, δ·δ, `ln(ln(ln))`, fases no π/2, demostrador general.

## 8c. Verificador: inducción y absurdo (ML-34)

Dos reglas acotadas más: `induccion_polinomica` (grado ≤8, 1–4 bases en 0..8;
el paso se comprueba como identidad polinómica global en n+1, por lo que exige
más que la hipótesis inductiva) y `absurdo` (2–8 cadenas racionales; clases de
igualdad y cierre transitivo de órdenes para detectar contradicción exacta).
25 tests nuevos. No se afirma refutación simbólica general ni se verifican las
6 trazas citadas.

## 8b. Ampliación del verificador (ML-33)

Tres reglas nuevas, todas con re-derivación exacta y límites declarados:
`desigualdad_cadena` (cadenas racionales de 2–16 términos con dirección
monótona), `congruencia` (enteros acotados; decisión y transitividad con el
mismo módulo) y `por_casos` (1–64 valores racionales explícitos; cada conclusión
debe coincidir con un paso ya verificado). No se afirma exhaustividad fuera del
dominio finito declarado. 27 tests nuevos; las 6 trazas citadas siguen sin
verificación mecánica.

## 8. Triaje posterior de §3 y §4 (ML-30)

La fila 6 del inventario se amplió con dos reglas finitas y se corrigió un sello
falso en el camino heredado de demostraciones. La sección §4 se reclasificó con
evidencia en cuatro clases: resuelto en esta sesión, resuelto antes (inventario
obsoleto), imposible/decisión de alcance y factible acotado. Tres rechazos se
corrigieron: derivada direccional por definición, cambio directo curvilíneo y
`ln` de términos superexponenciales. Ninguna clase se afirma comprobada más allá
de los casos nombrados y los 373 tests dirigidos.
