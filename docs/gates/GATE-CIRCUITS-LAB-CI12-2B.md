# Gate: CI-12.2 (segunda tanda, olas 21–38) — Linealización, descomposición de Kalman y acción integral (CI-CT-11/12)

Fecha: 2026-10-19 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.3.8 (CI-CT-10 a 12),
§21.2.2 · Código: `src/academic_core/domain/circuits/control/nonlinear.py`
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

Código: `src/academic_core/domain/circuits/control/nonlinear.py` (nuevo).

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

Código: `src/academic_core/domain/circuits/control/state_design.py`.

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

Código: `src/academic_core/domain/circuits/control/kalman.py` (nuevo).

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

**Suite completa**: los 56 ficheros `tests/test_circuits*.py` suman **1078/1078**
en verde; con la selección amplia `pytest tests/ -k circuits` son **1223/1223**.

## 7. Ola 25 — formas canónicas de estado (CI-CT-11)

Código: `src/academic_core/domain/circuits/control/canonical.py` (nuevo).

El spec §13.3.8 pide el paso `tf ↔ ss` con formas canónicas **controlable**,
**observable** y **modal**. Las tres, con la transformación que las produce:

* `controllable_canonical_form(ss)` → forma alcanzable: `B_c = e_1`, la
  subdiagonal de `A_c` es uno y su última columna lleva los coeficientes del
  polinomio característico. La base sale de `T = 𝒞·𝒞_c⁻¹`.
* `observable_canonical_form(ss)` → `C_o = e_1^T` y los coeficientes en la
  primera columna de `A_o`; la base sale de `T = 𝒪⁻¹·𝒪_o`.
* `modal_canonical_form(ss)` → forma modal real: bloques de 1×1 (autovalor real)
  y de 2×2 (par complejo), con la base de autovectores sobre `Q(i)`.

Dorado: `A = [[0,1],[-2,-3]]` → controlable `A_c = [[0,−2],[1,−3]]`,
observable `A_o = [[−3,1],[−2,0]]` y modal `diag(−1,−2)`, y en los tres casos
`T·A' = A·T` (el modelo transformado es semejante al original).

**Límite honesto**: la forma modal es exacta solo si los autovalores están en
`Q(i)` (el motor los **verifica** como raíces exactas del polinomio
característico) y son distintos; si no, declara `UNSUPPORTED` — nunca
aproxima un autovalor irracional ni inventa una cadena de Jordan.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Forma controlable y observable semejantes al original | ✅ | `test_f8p1_control_ci12_canonical.py` |
| `C_o = e_1^T` y `B_c = e_1` | ✅ | idem |
| Forma modal: diagonal y bloque 2×2 | ✅ | idem |
| Autovalores irracionales o repetidos → `UNSUPPORTED` | ✅ | idem |
| `(A, B)` no controlable o `(A, C)` no observable → `SINGULAR` | ✅ | idem |

## 8. Ola 26 — modos ocultos y detectabilidad (CI-CT-11)

Código: `src/academic_core/domain/circuits/control/kalman.py`.

`hidden_modes(ss)` → `HiddenModes`: los **modos ocultos** (la parte del estado
que la salida no ve: los subespacios «cu» y «uu» de la descomposición de
Kalman), su polinomio característico **exacto**, el veredicto de Routh y si el
sistema es **detectable**. Un modo oculto estable hace la autocancelación
inofensiva; uno inestable la hace dañina.

Dorado: con `C = 0` y `A = [[0,1],[-2,-3]]` los dos estados son ocultos y el
polinomio es `s² + 3s + 2` → `STABLE` → detectable; con `A = [[0,1],[2,−3]]` →
`s² − 3s − 2` → `UNSTABLE` → no detectable.

## 9. Ola 27 — linealización trascendental con series exactas (CI-CT-12)

Código: `src/academic_core/domain/circuits/control/jet.py` (nuevo).

Las trascendentales no se pueden derivar en aritmética exacta… salvo en su
centro. El módulo representa la función por su **serie de Taylor** en los
incrementos del punto de operación, con coeficientes racionales, y compone las
series con las operaciones de álgebra (suma, producto, inversa por series,
potencias) y con `sin`, `cos`, `tan`, `exp` y `log(1+t)`.

La condición de exactitud es explícita: la serie de `sin` que el motor conoce es
la de su centro, así que `sin(g(x))` **solo es exacta si `g` se anula en el
punto de operación**; si no, el motor declara `UNSUPPORTED` en vez de devolver
una aproximación.

Dorado: `sin'(0) = 1`, `cos'(0) = 0`, `exp'(0) = 1`, `tan'(0) = 1`,
`log(1+t)'|₀ = 1`; y el péndulo `ẋ1 = x2`, `ẋ2 = −sin(x1)` linealizado en el
origen da `A = [[0,1],[−1,0]]` (la linealización de ángulo pequeño clásica).

## 10. Ola 28 — todo en la vista Control

Código: `src/academic_core/ui/control.py`. La pestaña «Estado» suma los métodos
«Formas canónicas» (las tres, con la base y los polos), «Modos ocultos» (el
polinomio, el veredicto de Routh y la detectabilidad) y el tipo «Trascendental»
en la linealización (`sin`, `cos`, `exp`, `tan`, `log(1+t)`), que declara cuando
el punto no es el centro de la serie.

## 11. Ola 29 — los números algebraicos de `mathlab` en el motor de control

Código: `src/academic_core/domain/circuits/control/canonical.py`.

El repo **ya tenía** el motor de números algebraicos: `mathlab/numeros_algebraicos.py`
(«Números algebraicos exactos en torres de extensiones cuadráticas») y
`mathlab/algebra_lineal.py` (`autovalores`, `autovectores`, `diagonalizar`,
`descomponer` con las cadenas de Jordan). El control lo **reutiliza** en vez de
duplicar aritmética:

* `mathlab.algebra.autovalores(A)` da el espectro **exacto**: racionales
  (`Fraction`), cuadráticas en `Q(√r)`, cúbicas por **Cardano** y cuarticas por
  **Ferrari**; un factor irreducible de grado ≥ 5 se declara `UNSUPPORTED`.
* `mathlab.algebra.descomponer(A)` da la **forma modal o de Jordan exacta** sobre
  `Q(α)`: los bloques y las cadenas de la base, como texto.

Con eso, `modal_canonical_form` deja de declarar «autovalores no racionales»:
la forma modal es exacta siempre que el motor algebraico la sepa escribir, y el
caso racional se sigue dando además en forma numérica (diagonal con bloque 2×2
por par complejo). Dorado: `A = [[0,1],[-1,-1]]` → polos exactos
`−1/2 ± 1/2·√3·i` y las cadenas exactas en `Q(√3)`; `A` con característica
`λ³ − λ − 1` → bloques y cadenas exactas sobre `Q(λ)`.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Forma modal exacta con espectro cuadrático (`Q(√3)`) | ✅ | `test_f8p1_control_ci12_canonical.py` |
| Forma de Jordan exacta con autovalor repetido | ✅ | idem |
| Cúbica irreducible: bloques y cadenas en `Q(λ)` | ✅ | idem |
| Las formas controlable y observable no dependen del espectro | ✅ | idem |

**1 prueba nueva** (26 en total): `tests/test_f8p1_control_ci12_canonical.py`, 26/26 en verde.

## 12. Ola 30 — la linealización simbólica exacta (motor de `mathlab`)

Código: `src/academic_core/domain/circuits/control/symbolic.py` (nuevo).

Búsqueda en el repo antes de escribir: el motor simbólico de `mathlab` ya sabia
esto. `mvexpr` trae el **parser** de expresiones y guarda las trascendentales
como **expresiones exactas** (`sen(1)` no es un decimal: es el valor exacto), y
`derive_mv` trae las derivadas exactas. Así que la linealización trascendental
deja de declarar «solo en el centro de la serie» y es exacta en **cualquier**
punto:

* `linearize_expresion(expresiones, x0, u0, variables_estado, variables_entrada)`
  → `SymbolicLinearization`: `A = ∂f/∂x`, `B = ∂f/∂u` y `f(x₀, u₀)` como
  **expresiones exactas** (`cos(1)`, `sen(1)`, `1/2·sen(3)`) o como número
  racional cuando lo hay.
* `linearize_taylor(...)` → la misma linealización por **series de Taylor
  exactas** (`mathlab.serie_formal`), expandidas en el punto de operación.

Dorado: `sen(x)` en `x = 1` → `A = cos(1)` y `f = sen(1)` (exactos, no
aproximados); `-x + u²` en `(1; 3)` → `A = −1`, `B = 6`, `f = 8`; el péndulo
`ẋ1 = x2`, `ẋ2 = −sen(x1)` → `A = [[0, 1], [−cos(x1), 0]]`.

**El módulo `control/jet.py`, escrito a mano en la ola 27, se borra**: duplicaba
el álgebra de series que `mathlab.serie_formal` ya tenía, y con menos alcance.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `sen(x)` en `x = 1` → `A = cos(1)`, `f = sen(1)` (exacto) | ✅ | `test_f8p1_control_ci12_canonical.py` |
| Expresión racional → el número, con su valor racional | ✅ | idem |
| Derivada respecto a la entrada | ✅ | idem |
| Camino por series de Taylor | ✅ | idem |
| Expresión que no se analiza → `INVALID` | ✅ | idem |

**25 en total**: `tests/test_f8p1_control_ci12_canonical.py`, 25/25 en verde.

## 13. Pruebas (CI-12.2, olas 21–30)

`tests/test_f8p1_control_ci12_nonlinear.py` (21), `…_kalman.py` (12),
`…_statedesign.py` (25), `…_canonical.py` (25), `…_oraculos.py` (30) y
`tests/test_circuits_ci12_disc_pid_ui.py` (45). Verde: **125/125** en el dominio
nuevo y **45/45** en la UI, sin regresiones (motor CI-12: **430/430**; con
`test_f8p1_control.py`, **481/481**).

### 13.1 Oráculos independientes

`tests/test_f8p1_control_ci12_oraculos.py` añade la evidencia que faltaba: un
cálculo **distinto** del que usa el motor para el escalón discreto (forma cerrada
y simulación del modelo de estado), el plano de fases (solución analítica del
oscilador armónico), la descomposición de Kalman (semejanza `T·A' = A·T` e
invariancia de cada subespacio), la linealización simbólica (diferencias
finitas), la identificación (decayente geométrico analítico), la `K_u` (Routh
exacto contra la bisección numérica) y la solución de Lyapunov (residuo
`AᵀP + PA + Q = 0`, menores de Sylvester recalculados y el solucionador de
`mathlab`, que es Rouché–Frobenius).

### 13.2 Lo que se corrigió al escribir los oráculos

* **El sesgo de `T_f` en la identificación**: el ajuste log-lineal amplifica el
  error de `v_k` por `1/(T_f − v_k)`, de modo que los últimos puntos mandaban
  sobre la recta (con datos exactos `y[k] = 1 − 2^{−k}` y `T_f` por la cola,
  `τ = 1,3135` en vez de `1/ln 2 = 1,4427`, ≈ 9 %). Ahora el ajuste es de
  **mínimos cuadrados ponderados** con pesos `w_k = (T_f − T_k)²` (la inversa de
  la varianza de `z_k`) **y** el `T_f` estimado por **regresión lineal sobre toda
  la curva** (la media de la cola está sesgada por el hueco que falta por
  converger). Con datos exactos el ajuste sale **exacto**; con ruido uniforme
  ±1 % y 300 realizaciones, el sesgo de `τ` es **−0,16 %** (desviación 1,46 %).
* **`K_u` exacta por Routh**: `pid.ultimate_gain_routh(planta)` da el borde
  superior del intervalo de estabilidad (racional, sin bisección) y la
  frecuencia por el polinomio auxiliar; para `1/((s+1)(s+2)(s+3))` da
  `K_u = 60` y `ω_u = √11` exactos, frente a los `60,00000000003` de la
  bisección. La vista «K_u del lazo» usa ahora el camino exacto.
* **La `K_u` numérica se verifica**: el cruce de fase se acepta solo si
  `den(jω) + K·num(jω)` se anula ahí; una planta cuya fase solo se acerca a
  −180° (`1/(s(s+1))`) ya no devuelve una `K_u` espurio.
* **El borde irracional se dice exacto** (ola 34): cuando la `K_u` no es
  racional (orden ≥ 5), el camino exacto la describe con la eliminación de ω
  («`K_u = −(−50·x + 10)/1` con `x` la raíz de `−24·x² + 35·x − 1 = 0` en
  `(0,6997023828…, 0,6997023842…)`»), que es una definición exacta de un número
  algebraico; el numérico la da aproximada y ambos coinciden.
* **El sesgo con ruido, caracterizado con tres distribuciones** (ola 34):
  uniforme, gaussiana (12 sumas) y autocorrelacionada (AR(1)), con la potencia
  del ruido igualada y el sesgo medido por la **mediana** (robusta con cola
  pesada): −0,09 %, −0,22 % y −0,43 % respectivamente, con dispersión ≤ 1,9 %.

Cuatro cosas que conviene tener presentes (documentadas en
`docs/labs/CIRCUITS_CI12_2_MATRIX.md` §4):

* `step_response` opera sobre un TF **discreto** (cierra el lazo y resuelve la
  ecuación en diferencias); con un TF continuo da otra cosa.
* La aritmética exacta trabaja a 50 dígitos: dos caminos coinciden a ~`1e-28`
  relativo, no bit a bit.
* El plano de fases es numérico (RK4): el error es del orden del paso⁴.
* El parser de `mathlab` no admite notación científica (`1e-06`).

### 13.3 Robustez de la interfaz (lo que el dominio no cubre)

`tests/test_circuits_ci12_ui_robustez.py` (12) barre entradas inválidas en
**todas** las pestañas (la UI debe declarar, no caerse ni inventar), comprueba
que tiene nombre accesible cada lienzo y cada panel, y fija las reglas de
visibilidad (qué campos se ven según el método). Al escribirlo apareció un
defecto real de la UI: el selector «Datos Z-N» (racional / expresión exacta) no
estaba conectado, así que cambiarlo no actualizaba nada.

## 14. Política de reutilización

Al cerrar esta puerta queda escrito el criterio que se aplicó en las olas 25–30
y que se sigue: **antes de escribir aritmética nueva en el dominio `control/`,
se busca en los módulos de `mathlab`** (`numeros_algebraicos.py`, `algebra_lineal.py`,
`coeficientes_taylor_formal.py`, `mvexpr.py`, `derive_mv.py`, `raices.py`, `taylor_lagrange.py`,
`lineal_sobre_cuerpo.py`) y en `domain/circuits/math/`; si ya existe, se **reutiliza**, y
si no, se declara el hueco. Así se avoided duplicar el motor de números
algebraicos, el de series formales y el simbólico, que ya estaban certificados.

## 15. Matriz trazable

`docs/labs/CIRCUITS_CI12_2_MATRIX.md` inventaría el alcance de la fase
(ítem del spec → implementación → supuestos → pruebas → oráculo independiente
→ resultado → huecos) y recoge las limitaciones medidas.

### 15.1 Lo que se cerró en la ola 36

* **Las tres formas canónicas como modelos, con ida y vuelta**: `canonical_forms(ss)` devuelve
  controlable, observable y modal con su transformación, y `rebuild(forma)` reconstruye el modelo
  original **exactamente** (`A = T·A'·T⁻¹`, `B = T·B'`, `C = C'·T⁻¹`): la comprobación de que la
  forma canónica describe el mismo sistema. Si una forma no existe (par no controlable u
  observable), se dice en vez de fallar.
* **Ruido correlacionado más allá del AR(1)**: se caracterizó el **AR(2)** (sesgo mediano de `τ` =
  −0,18 %) y el **ruido multiplicativo** (errores en las variables), que **sí** sesga: ≈ −2,4 % en
  `τ` y ≈ −1,5 % en la ganancia, frente a ≤ 0,5 % con ruido aditivo. Es el sesgo clásico de EIV:
  un límite **del método**, no del motor (y ahora dicho y fijado por una prueba).
* **Plantas de la Z-N de orden 3 a 7**: los dos caminos (Routh exacto y bisección numérica)
  coinciden a ~`1e-12` relativo en todos ellos.

### 15.2 Y de orden 8 a 10 (ola 37)

Los dos caminos siguen coincidiendo a ~`1e-12` relativo y, con orden 8, el borde —de grado
alto— lo nombra el camino exacto como raíz algebraica: «`K_u = −(40320·x⁴ − 118124·x³ + 22449·x² −
546·x + 1)` con `x` la raíz de `−109584·x³ + 67284·x² − 4536·x + 36 = 0` en
`(1.8579692027…, 1.8579692064…)`». El camino exacto tarda ~1,3 s en órdenes 9–10 (anotado en
la matriz, §4.11).

## 16. Ola 38 - la Z-N hasta orden 20 (y rápida) y el renderizado de la UI

### 16.1 El camino exacto, rehecho sobre la eliminación de ω

El camino exacto de la `K_u` reconstruía la **tabla de Routh simbólica** sobre `Q` y su coste se
disparaba con el orden: 7,9 s (orden 12), 54 s (orden 15) y **266 s (orden 20)** ✗. Ahora usa la
**eliminación de ω** sobre la condición de margen `den(j·w) + K·num(j·w) = 0`: separando las
partes real e imaginaria y eliminando `K` sale un polinomio racional `q(x)` en `x = w^2`, cuyas
raíces **racionales** dan la `K_u` exacta (y, si no hay ninguna, la `K_u` algebraica se nombra
como raíz).

Coste nuevo: **0,11 s** (orden 12), **0,51 s** (orden 15) y **1,53 s** (orden 20) — **175× más
rápido**. Verificado hasta orden 20, con los dos caminos (exacto y bisección numérica)
coincidiendo a ~`1e-12` relativo.

### 16.2 El renderizado de la UI, comprobado

`tests/test_circuits_ci12_ui_render.py` (6) renderiza los lienzos y comprueba que **dibujan**
(no son planos), que el dibujo es **determinista** (la misma imagen dos veces) y que los controles
no se solapan: la evidencia que el dominio no puede dar (un `pinta_*` que se ejecutara sin
pintar pasaría las pruebas de dominio ✗).

Hallazgo menor al escribirlo: el **primer render de un widget recién mostrado sale incompleto**
(17 colores frente a 110 ✗) porque el layout todavía no está asentado → hace falta un render de
calentamiento (queda anotado en el propio test).

### 16.3 Recuento

Pruebas: `…_oraculos.py` (40, +1: el orden 20 y el lazo no estabilizable) y `…_ui_render.py`
(6, nuevo). Verde: motor CI-12
**432/432**; con `test_f8p1_control.py`, **483/483**; UI **45/45** + **12/12** + **6/6**;
circuitos **1241/1241** (`-k circuits`).

## 17. Lo que queda abierto

La linealización cubre lo racional exacto y **cualquier** expresión del motor
simbólico, con sus trascendentales **exactas**: la expresión *es* la respuesta
exacta (por Lindemann–Weierstrass, `sen(1)` no tiene forma cerrada con
radicales, así que no cabe en un racional ni en un algebraico). Quedan:

- el ruido de la identificación **proporcional a la señal** (errores en las
  variables), que sesga ≈ 2,4 %: es un límite **del método**, no del motor, y
  está asumido y dicho;
- las plantas de la Z-N con **más de veinte** estados (no medido: el coste
  crece con el orden);
- la **apariencia** de la UI más allá de que los lienzos pinten (el color exacto
  y la composición no son comprobables con pytest; harían falta imágenes de
  referencia).

La matriz trazable completa está en `docs/labs/CIRCUITS_CI12_2_MATRIX.md`.
