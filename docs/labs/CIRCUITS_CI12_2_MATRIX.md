# Matriz trazable de CI-12.2 (control: compensación, PID, estado y control digital)

Fecha: 2026-10-20 · Gates: `docs/gates/GATE-CIRCUITS-LAB-CI12-2.md` (olas 1–20) y
`docs/gates/GATE-CIRCUITS-LAB-CI12-2B.md` (olas 21–30) · Spec:
`docs/labs/CIRCUITS_LAB.md` §13.3.7–§13.3.9 (CI-CT-08 a CI-CT-14) y §21.2.2.

Esta matriz es el **inventario** de lo que la fase cubre, con la evidencia de
cada punto. Un punto «verde» significa que sus pruebas se ejecutaron y pasaron
en la última corrida; **no** significa que el comportamiento esté agotado: la
columna « Huecos » dice lo que queda sin cubrir.

## 1. Cómo leer la matriz

* **Implementación**: el módulo del dominio que lo resuelve.
* **Supuestos**: las hipótesis que la función exige (si no se cumplen, declara).
* **Pruebas**: el fichero y el número de tests que lo cubren.
* **Oráculo independiente**: una comprobación que **no** usa el mismo camino de
  cálculo que el motor (otra fórmula, otro modelo o un método numérico
  distinto). «—» significa que la evidencia es autorreferencial: el motor
  concuerda consigo mismo o con quien lo llama.
* **Resultado**: la última corrida observada (comando y número al pie).

## 2. Inventario por ítem del spec

| Ítem | Implementación | Supuestos | Pruebas | Oráculo independiente | Resultado | Huecos |
|---|---|---|---|---|---|---|
| **CI-CT-08** compensador de adelanto | `compensators.py::lead_compensator` | `0 < φ_m < 90`; exactamente uno de `ω_m` o `T` | `…_compensators` (22) | — (compara con la fórmula del spec: `α = (1−sin φ)/(1+sin φ)`) | verde | el atraso (`β > 1`) se declara, pero no tiene oráculo propio |
| **CI-CT-08** retardo y retardo-avance | `compensators.py::lag_compensator` + `tf.series` | `β > 1`, `T > 0` | `…_compensators` (22) | — | verde | la composición serie se prueba por sus coeficientes, no por respuesta |
| **CI-CT-09** Z-N de curva de reacción | `pid.py::ziegler_nichols_reaction` | `K, τ, L ≥ 0`; tipo en {P, PI, PID} | `…_pid_reaction` (19) | — | verde | — |
| **CI-CT-09** Z-N de oscilación sostenida | `pid.py::ultimate_gain` + `ziegler_nichols` | la planta debe tener cruce de fase | `…_pid_reaction` (19) | **parcial**: `K_u` por bisección de fase, sin contrastar con Routh | verde | `K_u` **no** se contrasta con el criterio de Routh (que es el camino exacto) |
| **CI-CT-09** PID con filtro derivativo y anti-windup | `pid.py::pid_with_derivative_filter`, `simulate_pid` | `N > 0`; `Tt > 0` en back-cálculo | `…_pid_reaction` (19) | — (el «sin anti-windup» se compara con el congelado) | verde | el back-cálculo se comprueba por su cota, no contra la solución continua |
| **CI-CT-10** exponencial de matriz, ZOH, Tustin | `discrete.py::matrix_exponential`, `zoh`, `tustin` | autovalores reales distintos (la exponencial por polinomio) | `…_discrete` (19) | **sí**: el escalón discreto contra la forma cerrada y contra la simulación del modelo de estado (`…_oraculos`) | verde | la exponencial con autovalores complejos o repetidos se declara, sin oráculo |
| **CI-CT-11** realimentación de estado | `state_design.py::place_poles`, `ackermann_gain` | `(A, B)` controlable; un polo por estado | `…_statedesign` (25) | **sí**: los dos métodos son caminos independientes y coinciden; la forma canónica se comprueba por semejanza (`…_canonical`) | verde | — |
| **CI-CT-11** observador por dualidad | `state_design.py::observer_gain` | `(A, C)` observable | `…_statedesign` (25) | **sí**: `eig(A − LC)` = polos deseados | verde | — |
| **CI-CT-11** descomposición de Kalman | `kalman.py::kalman_decomposition` | matriz racional | `…_kalman` (12) | **sí**: semejanza `T·A' = A·T` y la invariancia de cada subespacio (`…_oraculos`) | verde | — |
| **CI-CT-11** formas canónicas (controlable, observable, modal) | `canonical.py` | el par debe ser controlable/observable | `…_canonical` (25) | **sí**: `T·A' = A·T` en las tres | verde | la forma modal numérica solo cuando el espectro es racional; si no, el motor de `mathlab` da la forma exacta sobre `Q(α)` en texto |
| **CI-CT-12** Lyapunov | `state_design.py::lyapunov`, `lyapunov_stability` | `A` cuadrada, `Q` simétrica | `…_statedesign` (25) | **parcial**: `P > 0` por Sylvester (menores) y veredicto exacto | verde | la solución se contrasta con la ecuación, no con otro solucionador |
| **CI-CT-12** clasificación del origen | `statespace.py::classify_eigenvalues` | autovalores racional-complejos | `…_classification` (24) | **parcial**: los casos son conocidos (nodo/silla/foco/centro) | verde | los autovalores repetidos no se clasifican (se declara) |
| **CI-CT-12** linealización de no linealidades racionales | `nonlinear.py::linearize`, `static_linearization` | polinomios racionales exactos; denominador ≠ 0 en el punto | `…_nonlinear` (21) | — | verde | — |
| **CI-CT-12** linealización simbólica (trascendentales) | `symbolic.py::linearize_expresion` | el motor simbólico de `mathlab` sabe derivar la expresión | `…_canonical` (25) | **sí**: la derivada simbólica contra diferencias finitas (`…_oraculos`) | verde | el parser de `mathlab` no admite notación científica ni todas las funciones |
| **CI-CT-12** acción integral (estado aumentado) | `state_design.py::integral_action` | un polo por estado aumentado; par aumentable controlable | `…_statedesign` (25) | **sí**: los polos del lazo cerrado son los deseados | verde | — |
| **CI-CT-12** modo oculto y detectabilidad | `kalman.py::hidden_modes` | matriz racional | `…_kalman` (12) | **parcial**: el veredicto de Routh es exacto | verde | la observabilidad con autocancelación más allá del veredicto no está implementada |
| **CI-CT-12** plano de fases | `statespace.py::phase_portrait` | dos estados; RK4 truncado | `…_classification` (24) | **sí**: contra la solución analítica del oscilador armónico (`…_oraculos`) | verde | el retrato es numérico (RK4), no exacto: error del orden del paso⁴ |
| **CI-CT-13** emparejamiento polo-cero (MPZ) | `discrete.py::matched_pole_zero` | polos/ceros complejos: se emparejan con conjugados | `…_mpz` (13) | — | verde | — |
| **CI-CT-13** Jury y estabilidad discreta | `stability.py::jury_of_poly` | — | `…_routh` (22), `…_discrete` (19) | **parcial**: se contrasta con las raíces (Durand-Kerner) | verde | el signo del grado impar estaba corregido (ver el changelog) |
| **CI-CT-14** identificación por escalón (1.º y 2.º orden) | `identification.py::first_order_fit`, `second_order_fit` | tiempos crecientes; `T_f` conocido o estimable por la cola | `…_identification` (14) | **sí**: contra un decayente geométrico analítico (`…_oraculos`) | verde | **el ajuste se sesga si `T_f` no se declara** (τ ~9 % con la cola; ver §4) |
| **CI-CT-14** regresión ARX | `identification.py::arx_fit` | datos excitantes; sistema no singular | `…_arx` (10) | **parcial**: el residual es 0 sobre datos sintéticos | verde | el prefiltrado y la validación cruzada no están |
| — | interfaz de usuario (6 pestañas) | la UI no recalcula: llama al dominio | `test_circuits_ci12_disc_pid_ui` (45) | **sí**: cada lectura de la UI se contrasta con el dominio | verde | la UI solo prueba 45 de las 402+ del dominio |

## 3. Lo que los oráculos SÍ cubre y lo que NO

`tests/test_f8p1_control_ci12_oraculos.py` (14 pruebas) añade un camino de
cálculo distinto para: el escalón discreto, el plano de fases, la descomposición
de Kalman, la linealización simbólica y la identificación por escalón.

**No** cubre: la Z-N de oscilación sostenida (su `K_u` no se contrasta con
Routh), la forma de Jordan cuando hay autovalores repetidos, la estabilidad de
Lyapunov frente a otro solucionador, y todo el comportamiento de la UI que no
tenga contrapartida en el dominio.

## 4. Limitaciones medidas (no son fallos, son supuestos que hay que conocer)

1. **La identificación sesga si no se declara `T_f`.** Con datos exactos
   `y[k] = 1 − 2^{−k}` y `T_f` estimado por la cola, el motor da
   `τ = 1,3135` frente al exacto `1/ln 2 = 1,4427` (≈ 9 % de error). Declarando
   `final_value` el ajuste es exacto. Cubierto por
   `…_oraculos::TestOraculoIdentificacion`.
2. **La aritmética exacta trabaja a 50 dígitos.** Dos caminos de cálculo que
   dan el mismo resultado coinciden a ~`1e-28` relativo, no bit a bit: las
   comparaciones entre caminos distintos usan `1e-25`, no igualdad exacta.
3. **`step_response` opera sobre un TF *discreto*.** Cierra el lazo y resuelve la
   ecuación en diferencias; darle un TF continuo da la respuesta del lazo
   cerrado continuo muestreada, no la discreta.
4. **El plano de fases es numérico.** RK4 con aritmética `Decimal`: el error es
   del orden del paso⁴, no exacto.
5. **El parser de `mathlab` no admite notación científica** (`1e-06`): en las
   expresiones hay que escribir `0.000001`.

## 5. Comandos y resultados de la última corrida

```
python -m pytest tests/ -k "f8p1_control" -q        # 453/453
python -m pytest tests/test_circuits_ci12_disc_pid_ui.py -q   # 45/45
python -m pytest tests/ -k "circuits" -q             # 1223/1223
```

El recuento por fichero (453 en el motor de control, 402 de ellos CI-12) está
en `docs/gates/GATE-CIRCUITS-LAB-CI12-2.md` §28 y `…-2B.md` §13.
