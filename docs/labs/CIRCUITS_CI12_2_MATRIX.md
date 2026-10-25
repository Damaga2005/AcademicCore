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
| **CI-CT-09** Z-N de oscilación sostenida | `pid.py::ultimate_gain` (bisección, **verificada**) y `ultimate_gain_routh` (Routh) | la planta debe tener cruce de fase | `…_pid_reaction` (19) | **sí**: la `K_u` exacta de Routh contra la numérica de la bisección, con plantas de **orden 1 a 5** (`…_oraculos`) | verde | con borde irracional el camino exacto lo dice como **raíz algebraica** (no como racional) |
| **CI-CT-09** PID con filtro derivativo y anti-windup | `pid.py::pid_with_derivative_filter`, `simulate_pid` | `N > 0`; `Tt > 0` en back-cálculo | `…_pid_reaction` (19) | — (el «sin anti-windup» se compara con el congelado) | verde | el back-cálculo se comprueba por su cota, no contra la solución continua |
| **CI-CT-10** exponencial de matriz, ZOH, Tustin | `discrete.py::matrix_exponential` (serie con escalado y cuadrado, cualquier espectro), `zoh` (Van Loan), `tustin` | `A` cuadrada finita, `‖A·t‖∞ ≤ 2^4096/2`; fuera → `ControlError` | `…_discrete` (19), `…_expm_dominio` (124) | **sí**: serie racional exacta, reducción mod 2π (π a 160 dígitos), formas cerradas, scipy para el lazo discreto; 5/5 mutantes detectados | verde | Evidencia por familias (n ≤ 5 pseudoaleatorias, Jordan n ≤ 12), no prueba universal; la cota de la cola (≤ 2× el último término) está comprobada con racionales exactos en 24 matrices, no demostrada para toda matriz; `decimal_cos` del módulo `math` pierde precisión con argumentos ≥ 1e21 (fuera de esta fila) |
| **CI-CT-11** realimentación de estado | `state_design.py::place_poles`, `ackermann_gain` | `(A, B)` controlable; un polo por estado | `…_statedesign` (25) | **sí**: los dos métodos son caminos independientes y coinciden; la forma canónica se comprueba por semejanza (`…_canonical`) | verde | — |
| **CI-CT-11** observador por dualidad | `state_design.py::observer_gain` | `(A, C)` observable | `…_statedesign` (25) | **sí**: `eig(A − LC)` = polos deseados | verde | — |
| **CI-CT-11** descomposición de Kalman | `kalman.py::kalman_decomposition` | matriz racional | `…_kalman` (12) | **sí**: semejanza `T·A' = A·T` y la invariancia de cada subespacio (`…_oraculos`) | verde | — |
| **CI-CT-11** formas canónicas (controlable, observable, modal) | `canonical.py` | el par debe ser controlable/observable | `…_canonical` (30) | **sí**: `T·A' = A·T` en las tres **y la ida y vuelta** (`rebuild` reconstruye el modelo original exactamente) (`…_canonical`) | verde | la forma modal numérica solo cuando el espectro es racional; si no, el motor de `mathlab` da la forma exacta sobre `Q(α)` en texto |
| **CI-CT-12** Lyapunov | `state_design.py::lyapunov`, `lyapunov_stability` | `A` cuadrada, `Q` simétrica | `…_statedesign` (25) | **sí**: el residuo `AᵀP + PA + Q = 0`, los menores de Sylvester recalculados y la solución contra el solucionador de `mathlab` (Rouché–Frobenius) (`…_oraculos`) | verde | — |
| **CI-CT-12** clasificación del origen | `statespace.py::classify_eigenvalues` | autovalores racional-complejos | `…_classification` (24) | **parcial**: los casos son conocidos (nodo/silla/foco/centro) | verde | los autovalores repetidos no se clasifican (se declara) |
| **CI-CT-12** linealización de no linealidades racionales | `nonlinear.py::linearize`, `static_linearization` | polinomios racionales exactos; denominador ≠ 0 en el punto | `…_nonlinear` (21) | — | verde | — |
| **CI-CT-12** linealización simbólica (trascendentales) | `symbolic.py::linearize_expresion` | el motor simbólico de `mathlab` sabe derivar la expresión | `…_canonical` (25) | **sí**: la derivada simbólica contra diferencias finitas (`…_oraculos`) | verde | el parser de `mathlab` no admite notación científica ni todas las funciones |
| **CI-CT-12** acción integral (estado aumentado) | `state_design.py::integral_action` | un polo por estado aumentado; par aumentable controlable | `…_statedesign` (25) | **sí**: los polos del lazo cerrado son los deseados | verde | — |
| **CI-CT-12** modo oculto y detectabilidad | `kalman.py::hidden_modes` | matriz racional | `…_kalman` (12) | **parcial**: el veredicto de Routh es exacto | verde | la observabilidad con autocancelación más allá del veredicto no está implementada |
| **CI-CT-12** plano de fases | `statespace.py::phase_portrait` | dos estados; RK4 truncado | `…_classification` (24) | **sí**: contra la solución analítica del oscilador armónico (`…_oraculos`) | verde | el retrato es numérico (RK4), no exacto: error del orden del paso⁴ |
| **CI-CT-13** emparejamiento polo-cero (MPZ) | `discrete.py::matched_pole_zero` | polos/ceros complejos: se emparejan con conjugados | `…_mpz` (13) | — | verde | — |
| **CI-CT-13** Jury y estabilidad discreta | `stability.py::jury_of_poly` | — | `…_routh` (22), `…_discrete` (19) | **parcial**: se contrasta con las raíces (Durand-Kerner) | verde | el signo del grado impar estaba corregido (ver el changelog) |
| **CI-CT-14** identificación por escalón (1.º y 2.º orden) | `identification.py::first_order_fit`, `second_order_fit` | tiempos crecientes; `T_f` declarado o estimado por regresión lineal | `…_identification` (14) | **sí**: contra un decayente geométrico analítico y **con ruido** (uniforme, gaussiana, AR(1), AR(2) y multiplicativo; 300 realizaciones cada uno: sesgo mediano y dispersión de `τ` y de la ganancia) (`…_oraculos`) | verde | con ruido **multiplicativo** (errores en las variables) el sesgo de `τ` es ≈ −2,4 %: es un límite **del método**, no del motor (ver §4.10) |
| — | robustez de la interfaz (la capa que el dominio no cubre) | la UI no recalcula y no se cae | `test_circuits_ci12_ui_robustez` (12) | — (es comportamiento de UI, no de dominio) | verde | la UI solo prueba 12 behaviours propios; el resto se contrasta con el dominio |
| **CI-CT-14** regresión ARX | `identification.py::arx_fit` | datos excitantes; sistema no singular | `…_arx` (10) | **parcial**: el residual es 0 sobre datos sintéticos | verde | el prefiltrado y la validación cruzada no están |
| — | interfaz de usuario (6 pestañas) | la UI no recalcula: llama al dominio | `test_circuits_ci12_disc_pid_ui` (45) | **sí**: cada lectura de la UI se contrasta con el dominio | verde | la UI solo prueba 45 de las 402+ del dominio |

## 3. Lo que los oráculos SÍ cubre y lo que NO

`tests/test_f8p1_control_ci12_oraculos.py` (28 pruebas) añade un camino de
cálculo distinto para: el escalón discreto, el plano de fases, la descomposición
de Kalman, la linealización simbólica, la identificación por escalón (con y sin
ruido), la `K_u` (Routh contra bisección, con plantas de orden 1 a 5), la
solución de Lyapunov (residuo, menores y otro solucionador) y la forma de
Jordan.

`tests/test_circuits_ci12_ui_robustez.py` (12) cubre lo que **no** tiene
contrapartida en el dominio: la UI no se cae con entradas inválidas (un barrido
de basura en todas las pestañas), declara en vez de inventar, y sus reglas de
visibilidad.

`tests/test_circuits_ci12_ui_render.py` (6) cubre el **renderizado**: los lienzos
dibujan de verdad (no son planos), el dibujo es determinista y los controles no se
solapan.

**No** cubre: el comportamiento del motor ante datos con ruido de **otra
distribución** (las caracterizadas son uniforme, gaussiana, AR(1), AR(2) y
multiplicativa), las plantas de la Z-N con **más de veinte** estados (§4.11), y la
apariencia de la UI más allá de que los lienzos pinten (§4.12: el color exacto,
la tipografía y la composición **no** son comprobables con pytest — harían falta
pruebas de regresión visual con imágenes de referencia).

## 4. Limitaciones medidas (no son fallos, son supuestos que hay que conocer)

### 4.1 La identificación: el sesgo de `T_f` está **corregido** (olas 32 y 33)

El ajuste log-lineal `z = −ln((T_f − T_i)/(T_f − T_k))` amplifica el error de
`v_k` por `1/(T_f − v_k)`: los últimos puntos (donde `T_f − v_k` es diminuto)
dominaban la recta y `τ` se sesgaba. Con datos exactos `y[k] = 1 − 2^{−k}` y
`T_f` estimado por la media de la cola, el ajuste daba `τ = 1,3135` frente al
exacto `1/ln 2 = 1,4427` (≈ 9 % de error).

Se corrigió por dos vías:

1. **Ponderación** (ola 32): mínimos cuadrados con pesos `w_k = (T_f − T_k)²`
   (la inversa de la varianza de `z_k`).
2. **Estimador lineal del valor final** (ola 33): la media de la cola está
   sesgada *a la baja* por el hueco que falta por converger (≈ 15 % del span con
   20 muestras de `r = 0,9`), y ese sesgo se amplificaba en el ajuste
   log-lineal. Ahora `T_f` se estima por **regresión lineal sobre toda la curva**
   (la relación `y_{k+1} = T_f(1 − r) + r·y_k` es lineal: la recta da `r` y
   `T_f = a/(1 − b)`), con la media de la cola como repliegue.

Resultado con datos exactos: `T_f`, `τ` y `L` salen **exactos** (antes `τ`
sesgaba un 30 %). El sesgo se **caracterizó con tres distribuciones de ruido**
(300 realizaciones cada una, con la potencia del ruido igualada y el sesgo
medido por la **mediana**, que es robusta con cola pesada):

| Ruido | Sesgo mediano de `τ` | Dispersión | Retardo medio |
|---|---|---|---|
| uniforme ±1 % | −0,09 % | 1,51 % | +0,0005 |
| gaussiana (12 sumas) | −0,22 % | 1,40 % | +0,0037 |
| autocorrelacionado (AR(1), φ = 0,8) | −0,43 % | 1,89 % | +0,0011 |

Es decir: el ajuste es **insesgado con ruido** en las tres distribuciones (el
sesgo no depende de la forma del ruido sino de que `T_f` esté bien estimado) y
su dispersión es la esperada (crece con la potencia del ruido). Con `T_f`
declarado, el sesgo es **−0,00 %**. Cubierto por
`…_oraculos::TestOraculoIdentificacionConRuido` (ruido con LCG propio,
determinista y reproducible).

### 4.2 La aritmética exacta trabaja a 50 dígitos
Dos caminos de cálculo que dan el mismo resultado coinciden a ~`1e-28` relativo,
no bit a bit: las comparaciones entre caminos distintos usan `1e-25`, no
igualdad exacta.

### 4.3 `step_response` opera sobre un TF *discreto*

Cierra el lazo y resuelve la ecuación en diferencias; darle un TF continuo da la
respuesta del lazo cerrado continuo muestreada, no la discreta.

### 4.4 El plano de fases es numérico

RK4 con aritmética `Decimal`: el error es del orden del paso⁴, no exacto.

### 4.5 El parser de `mathlab` no admite notación científica

`1e-06` no se parsea: en las expresiones hay que escribir `0.000001`.

### 4.6 La `K_u` numérica se **verifica** antes de darla por buena (ola 33)

La bisección de fase daba por bueno un cruce espurio en plantas cuya fase solo
*se acerca* a −180° (un integrador: `1/(s(s+1))` devolvía `K_u = 1e-12` con
`ω = 1e-6`). Ahora el cruce se **verifica**: el polinomio del lazo cerrado
`den(jω) + K·num(jω)` debe anularse ahí (relativo a los coeficientes); si no,
se declara. Con esa verificación, `1/(s(s+1))` no da ganancia crítica ✗ (que es
lo correcto: su lazo cerrado `s² + s + K` es estable para todo `K > 0`).

Y el camino exacto hace lo mismo desde el otro lado: comprueba con **Hurwitz**
(criterio exacto, determinantes en `Fraction`) que el lazo cerrado sea estable
para una ganancia por debajo de la crítica; si no lo es para ninguna —una
planta con dos polos en el semiplano derecho, que la ganancia proporcional no
puede estabilizar—, se **declara** en vez de dar una `K_u` sin sentido
(fijado por `…_oraculos::test_el_lazo_no_estabilizable_se_declara`).

### 4.7 Con orden ≥ 5 el borde de estabilidad puede ser irracional

En `1/(s(s+1)(s+2)(s+3)(s+4))` el borde sale de `K² + 10020K − 302400 = 0`:
es irracional, así que **no** se puede escribir como racional. El camino exacto
(Routh) lo dice con la fórmula de la eliminación de ω —«`K_u = −(−50·x + 10)/1` con
`x` la raíz de `−24·x² + 35·x − 1 = 0` en `(0,6997023828…, 0,6997023842…)`»—, que es
una definición exacta de un número algebraico (la misma convención que usa la
forma modal con «λ [p(λ) = 0]»); el numérico lo da aproximado
(`30,0892849234`) y ambos coinciden. Es el máximo exacto que se puede decir
sin un cuerpo de números algebraicos.

### 4.8 El sesgo con ruido se mide con la **mediana**

Con ruido gaussiano la muestra de errores tiene cola pesada (el ajuste puede
dispararse si un punto cae fuera del rango), así que la **media** del sesgo es
un mal estimador: con la misma distribución da −0,74 % o −2,59 % según la
semilla. La caracterización usa la **mediana**, que es estable (aquí: −0,22 %).


### 4.9 Las trascendentales: exactas **como expresión**, y eso es el tope

Una no linealidad trascendental **sí** se linealiza exactamente: el camino
simbólico (`control/symbolic.py`, sobre el motor de `mathlab`) devuelve la
expresión exacta, no un decimal — ``∂/∂x sen(x) = cos(1)``, y para una mezcla
racional y trascendental ``f(x) = (−sen(x) + x²)/(1 + x)`` da
``A = −1/2·cos(1) + 1/4·sen(1) + 3/4`` (simplificado).

**Lo que no existe no es un hueco del motor, es mathematics**: por
Lindemann–Weierstrass, ``sen(1)`` es **trascendente**, así que no tiene forma
cerrada con radicales ni es un número algebraico. La expresión exacta *es* la
respuesta exacta, y el motor no la sustituye por un decimal (su filosofía es no
aproximar en el dominio). Si se quiere un valor numérico, el motor de
`mathlab` lo da (`valor_real`) como aproximación **etiquetada**.

Cubierto por `…_oraculos::TestOraculoTranscendental`.

### 4.10 El ruido **multiplicativo** sí sesga (límite del método, no del motor)

Con ruido **proporcional a la señal** (errores en las variables, el caso clásico
de EIV) el sesgo mediano de `τ` es de **≈ −2,4 %** y la ganancia se va
**≈ −1,5 %**, frente a ≤ 0,5 % con ruido aditivo (uniforme, gaussiana, AR(1) y
AR(2) medidos). Es el sesgo clásico de la identificación con errores en las
variables: **no lo arregla el motor**, es una propiedad del método; lo que sí hace
el motor es **decirlo** (la matriz lo recoge y la prueba lo fija). Con este
ruido, la identificación **no** es insesgada y hay que decirlo en el informe.

### 4.11 La Z-N con plantas de orden alto: aguanta, y rápido

El camino exacto (Routh) se reconstruyó sobre la **eliminación de ω** (la
condición de margen `den(j·w) + K·num(j·w) = 0`, separando partes real e
imaginaria y eliminando `K`), que da un polinomio racional `q(x)` en `x = w^2`:
sus raíces **racionales** dan la `K_u` exacta y, si no hay ninguna, la `K_u` es
algebraica y se nombra como tal.

Antes ese camino reconstruía la tabla de Routh simbólica sobre `Q` y su coste
**se disparaba**: 7,9 s en orden 12, 54 s en orden 15 y **266 s en orden 20**
✗. Con la eliminación de ω: **0,11 s**, **0,51 s** y **1,53 s** respectivamente
 (175× más rápido). Se ha medido hasta orden 20 y los dos caminos
(Routh exacto y bisección numérica) coinciden a ~`1e-12` relativo; con orden 8
el borde —de grado alto— lo nombra el camino exacto como raíz algebraica.

Por encima de veinte estados no se ha medido: el coste crece con el orden y el
beneficio es académico. Queda como límite declarado.

### 4.12 La UI: el **renderizado** sí es comprobable

Lo que la UI muestra ya está contrastado con el dominio, pero faltaba
comprobar que los lienzos **dibujan de verdad** (un `pinta_*` que se ejecutara
sin pintar pasaría las pruebas de dominio ✗). Con
`tests/test_circuits_ci12_ui_render.py` se renderizan los lienzos a imagen y se
comprueba que: no son planos, que el dibujo es **determinista** (la misma
imagen dos veces) y que los controles **no se solapan**.

Hallazgo menor al escribirlo: el **primer render de un widget recién mostrado
sale incompleto** (17 colores frente a 110 ✗) porque el layout todavía no está
asentado; hay que hacer un render de calentamiento (queda anotado en el
propio test).

Lo que **no** llega: el color exacto, la tipografía y la composición (harían
falta imágenes de referencia, es decir, pruebas de regresión visual).

## 5. Comandos y resultados de la última corrida

```
python -m pytest tests/ -k "f8p1_control" -q        # 483/483
python -m pytest tests/test_circuits_ci12_disc_pid_ui.py -q   # 45/45
python -m pytest tests/test_circuits_ci12_ui_robustez.py -q  # 12/12
python -m pytest tests/test_circuits_ci12_ui_render.py -q     # 6/6
python -m pytest tests/ -k "circuits" -q             # 1241/1241
```

El recuento por fichero (483 en el motor de control, 432 de ellos CI-12) está
en `docs/gates/GATE-CIRCUITS-LAB-CI12-2.md` §28 y `…-2B.md` §13.
