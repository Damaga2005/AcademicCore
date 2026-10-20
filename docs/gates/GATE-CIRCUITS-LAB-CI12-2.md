# Gate: CI-12.2 olas 1–20 — Compensadores, PID (reacción/filtro/anti-windup/back-cálculo/oscilación sostenida), estado/Lyapunov, discretización (ZOH/Tustin/MPZ complejo), errores discretos, MPZ, identificación (escalón y ARX) y vistas UI de compensación/estado/discretización/PID/identificación (plano z, escalón discreto, error en régimen permanente, clasificación del origen y plano de fases)

Fecha: 2026-10-19 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.3.7 (CI-CT-08/09),
§13.3.8 (CI-CT-10/11/12), §13.3.9 (CI-CT-13/14), §21.2.2 (CI-12.2) · Código:
`src/academic_core/domain/engineering/control/compensators.py`,
`pid.py`, `state_design.py`, `discrete.py`, `discrete_analysis.py`,
`identification.py` (nuevos), `ui/control.py` y `__init__.py`
(+ corrección de `stability.jury_of_poly` y de `ArxFit.discrete_tf`).

Primeras olas de `CI-12.2` («Compensación, PID, estado, Ackermann, Lyapunov, ZOH»).
Ola 1: compensadores de primer orden de §13.3.7. Ola 2: realimentación de estado
(Ackermann y coeficientes), observador y Lyapunov. Ola 3: exponencial de matriz,
ZOH y Tustin. Ola 4: errores en régimen permanente discretos (tipo, `K_p`/`K_v`/`K_a`,
`e_ss`) y respuesta al escalón discreta exacta. Ola 5: emparejamiento polo-cero (MPZ).
Ola 6: identificación por escalón (1.er y 2.º orden). Ola 7: PID (curva de reacción
de Ziegler-Nichols, filtro derivativo y anti-windup). Ola 8: regresión ARX (mínimos
cuadrados exactos). Ola 9: MPZ con polos/ceros complejos. Ola 10: anti-windup por
back-calculation. Ola 11: pestañas «Discretización» y «PID» en la vista Control.
Ola 12: plano z y escalón discreto en la pestaña «Discretización». Ola 13: corrección
de `ArxFit.discrete_tf` (CI-CT-14). Ola 14: pestaña «Identificación» en la vista Control.
Ola 15: pestaña «Compensación» (diseño de adelanto/atraso/serie y su Bode).
Ola 16: corrección de `place_poles` (cascada de coeficientes) y pestaña «Estado»
(olos, observador y Lyapunov). Ola 17: error en régimen permanente discreto
(escalón/rampa/parábola) en la pestaña «Discretización». Ola 18: clasificación
del origen (nodo/silla/foco/centro) y matrices 𝒞/𝒪 explícitas, en el motor y
en la pestaña «Estado». Ola 19: plano de fases (RK4 exacto) y matriz de lazo
cerrado `A − B·K`. Ola 20: Ziegler-Nichols de oscilación sostenida (K_u, P_u) en
la pestaña «PID».
Todo con aritmética exacta (`Fraction`/`Decimal`).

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

## 7. Ola 3 — exponencial de matriz, ZOH y Tustin

Código: `src/academic_core/domain/engineering/control/discrete.py` (nuevo).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `e^{At}` por interpolación de Lagrange (autovalores reales distintos) | ✅ | `test_f8p1_control_ci12_discrete.py` (`matrix_exponential`) |
| `e^{A·0} = I` | ✅ | idem |
| `det e^{At} = e^{tr(A) t}` | ✅ | idem |
| Autovalores repetidos o complejos → declarados `UNSUPPORTED` | ✅ | idem |
| ZOH `Φ = e^{AT}`, `Γ = (∫₀ᵀ e^{Aτ}dτ)·B` | ✅ | idem (`zoh`) |
| Dorado `1/(s+1)` → `Φ = e^{−T}`, `Γ = 1 − e^{−T}` | ✅ | idem |
| Polos discretos `z = e^{λT}` | ✅ | idem (2.º orden `1/((s+1)(s+2))`) |
| Tustin `s = c(z−1)/(z+1)` y prewarping `c = ω_p/tan(ω_p T/2)` | ✅ | idem (`tustin`) |
| Dorado `1/(s+1)`, `T=1` → `(z+1)/(3z−1)` | ✅ | idem |
| Prewarping reproduce `H(jω_p)` en la rejilla (`z = e^{jω_p T}`) | ✅ | idem (módulo y fase) |
| Estabilidad discreta `\|z\| < 1` por Jury | ✅ | idem (`is_discrete_stable`) |
| Sin `float` en el dominio | ✅ | pruebas AST del módulo y del fichero de pruebas |

**19 pruebas nuevas**: `tests/test_f8p1_control_ci12_discrete.py`, 19/19 en verde.

### Corrección en `stability.jury_of_poly`

La condición de Jury `(−1)^n F(−1) > 0` se calculaba como `F(−1)` (sin el factor
`(−1)^n`), lo que **invertía el veredicto para grado impar**. La estabilidad discreta de la
ola 3 (`3z−1`, grado 1) lo destapó. Corregido a `Σᵢ (−1)^i cᵢ` (idéntico para grado par,
correcto para impar); se añade la regresión de grado impar y las 22 pruebas de Routh/Jury
siguen verdes.

### Qué **no** entra (aún)

- **Emparejamiento polo-cero** y errores en régimen permanente discretos: ola siguiente.
- **Identificación por escalón y ARX (CI-CT-14)**: ola siguiente.
- **`e^{At}` con autovalores repetidos o complejos**: declarado (`UNSUPPORTED`), no se adivina.

## 8. Pruebas (CI-12.2 olas 1–3)

`tests/test_f8p1_control_ci12_compensators.py` (22), `…_statedesign.py` (17) y
`…_discrete.py` (19). Verde: **58/58** (0 fallos, 0 errores, 0 skips). Sin regresiones:
`test_f8p1_control.py` (51/51), Routh/Jury y el resto del motor `control/` siguen verdes.

## 9. Ola 4 — errores en régimen permanente discretos y escalón

Código: `src/academic_core/domain/engineering/control/discrete_analysis.py` (nuevo).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Tipo = multiplicidad del polo en `z = 1` | ✅ | `test_f8p1_control_ci12_discrete_analysis.py` (`discrete_system_type`) |
| `K_p = lim_{z→1} G(z)` | ✅ | idem (`discrete_error_constants`) |
| `K_v = lim_{z→1} (z−1)/T·G(z)`, `K_a = lim_{z→1} (z−1)²/T²·G(z)` | ✅ | idem |
| `e_ss`: escalón `1/(1+K_p)`, rampa `1/K_v`, parábola `1/K_a` | ✅ | idem (`discrete_steady_state_error`) |
| Teorema del valor final **discreto**, condicionado a bucle cerrado dentro del círculo unidad | ✅ | idem (Jury + Durand-Kerner) |
| Bucle inestable → `applicable=False`, sin `e_ss` inventado | ✅ | idem |
| Respuesta al escalón discreta exacta (ecuación en diferencias) | ✅ | idem (`discrete_step_response`) |
| Sin `float` en el dominio | ✅ | pruebas AST del módulo y del fichero de pruebas |

**21 pruebas nuevas**: `tests/test_f8p1_control_ci12_discrete_analysis.py`, 21/21 en verde.
Dorados: Tustin de `1/(s+1)` → `K_p = 1`, `e_ss` escalón `= 1/2` y respuesta exacta
`(1/4, 1/2, 1/2, …)`; doble integrador (tipo 2) con bucle inestable → declarado
no aplicable; `1/(z−1)` → `K_p = inf`, `K_v = 1` (con `T = 1`).

### Qué **no** entra (aún)

- **Emparejamiento polo-cero (matched pole-zero)**: ola siguiente.
- **Identificación por escalón y ARX (CI-CT-14)**: ola siguiente.

## 10. Pruebas (CI-12.2 olas 1–4)

`tests/test_f8p1_control_ci12_compensators.py` (22), `…_statedesign.py` (17),
`…_discrete.py` (19) y `…_discrete_analysis.py` (21). Verde: **79/79** (0 fallos,
0 errores, 0 skips). Sin regresiones: `test_f8p1_control.py` (51/51), Routh/Jury y
el resto del motor `control/` siguen verdes.

## 11. Ola 5 — emparejamiento polo-cero (MPZ)

Código: `src/academic_core/domain/engineering/control/discrete.py` (`matched_pole_zero`).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Polos y ceros finitos mapean por `z = e^{sT}` | ✅ | `test_f8p1_control_ci12_mpz.py` |
| Los `n − m` ceros en el infinito → `n − m` ceros en `z = −1` | ✅ | idem |
| Ganancia por coincidencia de `H(0)` en `z = 1` | ✅ | idem (`1/(s+1)`, `1/((s+1)(s+2))`) |
| Polo en `s = 0` exige `match_at` (frecuencia) → `\|H(jω)\|` en `z = e^{jωT}` | ✅ | idem (integrador `1/s`) |
| Sistema estable → polos discretos dentro del círculo unidad | ✅ | idem (`is_discrete_stable`) |
| Polos/ceros complejos soportados (pares conjugados → factor cuadrático real) | ✅ | idem (`1/(s²+2s+2)`, `(s+1)/(s²+2s+2)`) |
| Sin `float` en el dominio | ✅ | pruebas AST |

**13 pruebas nuevas**: `tests/test_f8p1_control_ci12_mpz.py`, 13/13 en verde.

### Qué **no** entra (aún)

- Raíz compleja sin pareja conjugada: declarada `UNSUPPORTED` (un polinomio real no
  puede tenerla).

## 12. Ola 6 — identificación por escalón (CI-CT-14)

Código: `src/academic_core/domain/engineering/control/identification.py` (nuevo).
Cierra el apartado de identificación de §13.3.9 (modelos de 1.er y 2.º orden a la
respuesta al escalón).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| 1.er orden: mínimos cuadrados sobre `ln((T_f−T_i)/(T_f−T_k)) = (t−t_s−L)/τ` | ✅ | `test_f8p1_control_ci12_identification.py` |
| Recupera `τ = 2` y `L = 0` de `1 − e^{−t/2}` | ✅ | idem (`1e-20`) |
| Recupera el retardo `L = 1` de un 1.er orden con retardo | ✅ | idem |
| `K` desde la amplitud de entrada (`K = (T_f−T_i)/A`) | ✅ | idem (`A = 2` → `K = 0.5`) |
| `T_f` estimado del tramo final si no se da | ✅ | idem (horizonte largo) |
| 2.º orden: `ζ` del sobrepaso del primer pico, `ω_n = π/(t_p√(1−ζ²))` | ✅ | idem (recupera `ζ = 0.5`, `ω_n = 2`) |
| Respuesta monótona (sin sobrepaso) → declarada `UNSUPPORTED` | ✅ | idem |
| Sin `float` en el dominio | ✅ | pruebas AST |

**14 pruebas nuevas**: `tests/test_f8p1_control_ci12_identification.py`, 14/14 en verde.

### Qué **no** entra (aún)

- **Regresión ARX** (modelo discreto `y[k] = a y[k−1] + b u[k−1]`): ola 8.
- La identificación depende de un buen `T_f`; si no se da, la precisión de `τ` está
  limitada por la estimación del tramo final (documentado).

## 13. Ola 7 — PID: curva de reacción, filtro derivativo y anti-windup (CI-CT-09)

Código: `src/academic_core/domain/engineering/control/pid.py` (ampliado).
Completa el apartado PID de §13.3.7.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Z-N curva de reacción: `P: Kp=τ/(KL)`, `PI: 0.9τ/(KL), Ti=L/0.3`, `PID: 1.2τ/(KL), Ti=2L, Td=0.5L` | ✅ | `test_f8p1_control_ci12_pid_reaction.py` |
| Filtro derivativo `Td s/(1 + (Td/N)s)` como TF propio exacto | ✅ | idem (`Kp=Ti=Td=1, N=8` → num `(9/8,9/8,1)`, den `(1/8,1,0)`) |
| Ganancia en alta frecuencia → `Kp(1+N)`; polo del filtro en `−N/Td` | ✅ | idem |
| Anti-windup (integración condicional): congela el integrador al saturar | ✅ | idem (`simulate_pid`) |
| Sin anti-windup el integrador «se enrolla» (windup) | ✅ | idem |
| Sin `float` en el dominio | ✅ | pruebas AST |

**19 pruebas nuevas**: `tests/test_f8p1_control_ci12_pid_reaction.py`, 19/19 en verde.

### Qué **no** entra (aún)

- **Anti-windup por back-calculation**: ola 10.

## 14. Ola 8 — regresión ARX (CI-CT-14)

Código: `src/academic_core/domain/engineering/control/identification.py` (`arx_fit`).
Cierra el apartado «mínimos cuadrados con regresión ARX» de §13.3.9.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| ARX exacto `y[k] = Σ aᵢ y[k−i] + Σ bⱼ u[k−j]` por mínimos cuadrados | ✅ | `test_f8p1_control_ci12_arx.py` |
| Ecuaciones normales resueltas exactamente (Gauss-Jordan sobre `Fraction`) | ✅ | idem |
| Recupera el modelo ZOH de `1/(s+1)` (`a₁ = e^{−T/2}`, `b₁ = 1−e^{−T/2}`) | ✅ | idem |
| `first_order_gain_tau` → `(K, τ)` de un 1.er orden discreto | ✅ | idem (`K = 1`, `τ = 1`) |
| `discrete_tf` reproduce `G(z) = B(z)/A(z)` y su estabilidad | ✅ | idem (`is_discrete_stable`) |
| 2.º orden recuperado exactamente (`a = (0.5, 0.2)`, `b = (0.3)`) | ✅ | idem |
| Datos no excitantes (normales singulares) → `UNSUPPORTED` | ✅ | idem |
| Sin `float` en el dominio | ✅ | pruebas AST |

**9 pruebas nuevas**: `tests/test_f8p1_control_ci12_arx.py`, 9/9 en verde.

## 15. Ola 9 — MPZ con polos/ceros complejos (CI-CT-13)

Código: `src/academic_core/domain/engineering/control/discrete.py`
(`matched_pole_zero`, `_discrete_map`, `_poly_from_complex_roots`).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Cada polo/cero complejo mapea por `z = e^{sT}` (módulo y fase) | ✅ | `test_f8p1_control_ci12_mpz.py` |
| Pares conjugados → factor cuadrático real `z² − 2 Re(r) z + |r|²` | ✅ | idem (`1/(s²+2s+2)` → den exacto) |
| Ceros complejos del numerador soportados | ✅ | idem (`(s+1)/(s²+2s+2)`, DC = 1/2) |
| Raíz compleja sin pareja → declarada `UNSUPPORTED` | ✅ | idem |
| El campo `poles`/`zeros` reales siguen siendo `Decimal`; los complejos `DecimalComplex` | ✅ | idem |

**2 pruebas nuevas** (13 en total): `tests/test_f8p1_control_ci12_mpz.py`, 13/13 en verde.

## 16. Ola 10 — anti-windup por back-calculation (CI-CT-09)

Código: `src/academic_core/domain/engineering/control/pid.py` (`simulate_pid`).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `mode="backcalc"`: corrección `(dt/Tt)(u_sat − u_raw)` | ✅ | `test_f8p1_control_ci12_pid_reaction.py` |
| El integrador queda acotado (frente al windup sin anti-windup) | ✅ | idem |
| `Tt` requerido y `> 0`; modo desconocido → `INVALID` | ✅ | idem |
| Se conserva el modo condicional y el «sin anti-windup» | ✅ | idem |

**4 pruebas nuevas** (19 en total): `tests/test_f8p1_control_ci12_pid_reaction.py`, 19/19 en verde.

## 17. Ola 11 — pestañas «Discretización» y «PID» en la vista Control

Código: `src/academic_core/ui/control.py`. La vista Control pasa a tener tres
pestañas: «Lugar de las raíces» (la clásica), «Discretización» y «PID». La UI
**no recalcula nada**: llama a `tustin`/`zoh`/`matched_pole_zero` y a
`ziegler_nichols_reaction`/`pid_with_derivative_filter`/`simulate_pid` y muestra
el resultado y el `ControlStatus` tal cual.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Tres pestañas: raíces, discretización, PID | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| Discretización Tustin/ZOH/MPZ coincide con el dominio | ✅ | idem (coeficientes idénticos) |
| MPZ sin `match_at` con polo en el origen declara `INVALID` | ✅ | idem |
| `T` no numérico declara `INVALID` | ✅ | idem |
| El deslizador de `K` mueve también la discretización (`L(s) = K·N/D`) | ✅ | idem |
| PID: curva de reacción coincide con el dominio | ✅ | idem |
| Anti-windup condicional / back-cálculo / sin él (windup) | ✅ | idem |
| Entrada PID inválida se declara sin caer | ✅ | idem |
| La vista clásica sigue intacta | ✅ | idem + `test_circuits_ci12_ola5_ui.py` |

**13 pruebas nuevas**: `tests/test_circuits_ci12_disc_pid_ui.py`, 13/13 en verde.

## 18. Ola 12 — vista gráfica de la discretización (plano z y escalón discreto)

Código: `src/academic_core/ui/control.py`. La pestaña «Discretización» gana dos
lienzos: el **plano z** (círculo unidad, polos `×` y ceros `○` del modelo, de
`tf_to_zpk`) y el **escalón discreto de lazo cerrado**
(`discrete_analysis.step_response`). Se añade la función pura `pinta_plano_z`;
el círculo unidad se dibuja en coordenadas de datos. De nuevo la UI no
recalcula: pinta lo que devuelve el motor.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| El plano z y el escalón discreto se pintan sin caer | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| El escalón dibujado es el del dominio (`step_response`) | ✅ | idem |
| Un modelo inválido/declarado limpia ambos lienzos | ✅ | idem |
| El círculo unidad y los polos/ceros mapean en coordenadas de datos | ✅ | idem (`pinta_plano_z`) |

**2 pruebas nuevas** (15 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 15/15 en verde.

## 19. Ola 13 — corrección de `ArxFit.discrete_tf` (CI-CT-14)

Código: `src/academic_core/domain/engineering/control/identification.py`. El
`discrete_tf` de la ola 8 invertía el numerador y solo coincidía con `na = nb = 1`;
para `na ≠ nb` producía un coeficiente líder cero y `make_tf` lo rechazaba. Ahora
`B(z) = b₁·z^{n−1} + …` con `n = max(na, nb)` (ceros líderes descartados).
Dorado: `na = 2, nb = 1` con `(a = 0.5, 0.2)`, `b = 0.3` → `num = (0.3, 0)`,
`den = (1, −0.5, −0.2)`.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `discrete_tf` correcto para `na ≠ nb` | ✅ | `test_f8p1_control_ci12_arx.py` |
| `num`/`den` en orden descendente y estables | ✅ | idem |
| Se conserva el caso dorado `na = nb = 1` | ✅ | idem |

**1 prueba nueva** (10 en total): `tests/test_f8p1_control_ci12_arx.py`, 10/10 en verde.

## 20. Ola 14 — pestaña «Identificación» en la vista Control

Código: `src/academic_core/ui/control.py` (pestaña «Identificación»). Entrada de datos de dos
columnas (`t y` para escalón, `u y` para ARX), y el motor identifica el modelo:
`first_order_fit`/`second_order_fit` (con `A`, `t_s`, `T_f` opcional) o `arx_fit`
(con `na`, `nb`, `dt`); muestra parámetros, `G(z)` y el equivalente continuo de 1.er
orden. La UI no recalcula; los datos inválidos se declaran con la línea.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Escalón 1.er orden coincide con el dominio | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| ARX recupera los coeficientes exactos y muestra `G(z)` | ✅ | idem |
| Los campos se muestran/ocultan según el método | ✅ | idem |
| Datos no numéricos o con pocas muestras → `INVALID` | ✅ | idem |
| Pestaña «Identificación» | ✅ | idem |

**5 pruebas nuevas** (20 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 20/20 en verde.

## 21. Ola 15 — pestaña «Compensación» en la vista Control (CI-CT-08)

Código: `src/academic_core/ui/control.py` (segunda pestaña). El motor diseña el
compensador de primer orden: **adelanto** (`lead_compensator(φ_m, ω_m|T)`),
**atraso** (`lag_compensator(β, T)`) o **adelanto + atraso** (compuesto con
`tf.series`). Muestra ceros, polos, `α`/`β`, `ω_m` y `|C(jω_m)|`, los pasos y el
`C(s)` resultante, y dibuja el **Bode del compensador** (`plots.bode_sweep`). Los
campos se muestran/ocultan según el método; la UI no recalcula.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| El adelanto coincide con el dominio (TF, cero, polo, `α`) | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| El atraso usa `β`; la serie es `C_adelanto(s)·C_atraso(s)` | ✅ | idem |
| Bode del compensador dibujado | ✅ | idem |
| Los campos se muestran/ocultan según el método | ✅ | idem |
| Adelanto sin `ω_m` ni `T`, o número inválido → `INVALID` | ✅ | idem |

**4 pruebas nuevas** (24 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 24/24 en verde.

## 22. Ola 16 — corrección de `place_poles` y pestaña «Estado» (CI-CT-11/12)

Código: `src/academic_core/domain/engineering/control/state_design.py` y
`src/academic_core/ui/control.py` (tercera pestaña). La UI de estado (A, B, C, Q
y polos deseados) destapó un **bug**: `place_poles` (ajuste por coeficientes)
ignoraba la cascada `k_j = d_j − c_j − Σ_{i<j} c_i·k_{j−i}` de la base alcanzable,
de modo que solo coincidía con Ackermann cuando `A` ya estaba en esa base
(`c_1 = … = 0`). Con `A = [[0,1],[−2,−3]]`, `B = [0;1]` y polos `−4, −5` devolvía
`K = (36, 6)` en vez de `(18, 6)`; ahora ambos métodos coinciden y `eig(A − BK)`
son los polos deseados.

La pestaña **«Estado»** ofrece colocar polos (coeficientes), Ackermann, observador
por dualidad (`L = Kᵀ`) y Lyapunov (`AᵀP + PA = −Q`, con `Q` opcional y
veredicto de `P` definida positiva). La UI no recalcula: muestra lo que devuelve
el motor.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `place_poles` = `ackermann_gain` fuera de la base canónica | ✅ | `test_f8p1_control_ci12_statedesign.py` |
| `eig(A − BK)` = polos deseados con `A` genérica | ✅ | idem |
| El observador por dualidad también coloca los polos (`L = Kᵀ`) | ✅ | idem |
| La UI coloca polos, Ackermann y observador como el dominio | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| Lyapunov: `P`, menores principales y estabilidad como el dominio | ✅ | idem |
| Los campos se muestran/ocultan según el método | ✅ | idem |
| Matriz no rectangular o no numérica → `INVALID` | ✅ | idem |

**3 pruebas nuevas** (20 en total): `tests/test_f8p1_control_ci12_statedesign.py`, 20/20 en verde.
**5 pruebas nuevas** (29 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 29/29 en verde.

## 23. Ola 17 — error en régimen permanente discreto en la vista Control (CI-CT-12)

Código: `src/academic_core/ui/control.py`. La pestaña «Discretización» gana un
selector de entrada (**escalón**, **rampa**, **parábola**) y muestra el error en
régimen permanente que declara el motor (`discrete_analysis.steady_state_error`):
tipo de sistema (polos en `z = 1`), `K_p`/`K_v`/`K_a`, `e_ss`, si es aplicable y
los pasos (Jury, Durable-Kerner y la hipótesis del teorema del valor final). Con
lazo cerrado inestable el motor declara `e_ss` **no aplicable** en vez de inventar
un número. La UI no recalcula.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `e_ss` y las constantes coinciden con el dominio | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| La entrada cambia el error (escalón / rampa / parábola) | ✅ | idem |
| Lazo cerrado inestable → «no aplica» | ✅ | idem |

**3 pruebas nuevas** (32 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 32/32 en verde.

## 25. Ola 18 — clasificación del origen y matrices de controlabilidad/observabilidad (CI-CT-12)

Código: `src/academic_core/domain/engineering/control/statespace.py` y
`src/academic_core/ui/control.py`. El spec §13.3.8 pide clasificar el origen
(**nodo**, **silla**, **foco**, **centro**) por autovalores y exponer 𝒞 y 𝒪; el
motor solo tenía los rangos. Ahora:

* `classify_eigenvalues(ss)` → `EigenClassification` (`kind`, `eigenvalues`,
  `stable`, `marginal`, `detail`): autovalores reales de signo mixto → silla;
  del mismo signo → nodo; par complejo → foco, o centro si su parte real es
  nula (neutral, marginal); autovalor nulo → caso degenerado declarado.
* `controllability_matrix(ss)` y `observability_matrix(ss)` devuelven 𝒞 y 𝒪
  explícitos (los rangos ya existían y no cambian).
* La pestaña **«Estado»** gana el método «Clasificación y controlabilidad»:
  autovalores, tipo de origen, estabilidad y los rangos de 𝒞 y 𝒪.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Nodo / silla / foco / centro / degenerado bien clasificados | ✅ | `test_f8p1_control_ci12_classification.py` |
| 𝒞 y 𝒪 explícitos y coherentes con sus rangos | ✅ | idem |
| La UI muestra la clasificación del dominio | ✅ | `test_circuits_ci12_disc_pid_ui.py` |

**16 pruebas nuevas**: `tests/test_f8p1_control_ci12_classification.py`, 16/16 en verde.
**2 pruebas nuevas** (34 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 34/34 en verde.

## 26. Ola 19 — plano de fases y matriz de lazo cerrado (CI-CT-12)

Código: `src/academic_core/domain/engineering/control/statespace.py` y
`src/academic_core/ui/control.py`. El spec §13.3.8 pide el **plano de fases** junto
a la clasificación. Ahora:

* `phase_portrait(ss, t_end, steps, seeds)` → `PhasePortrait`: integra `ẋ = A x`
  con **RK4 en aritmética exacta** (`Decimal`, sin `float`) y devuelve las
  trayectorias del plano de fases; solo se acepta un sistema de **dos estados**
  (si no, `INVALID`) y una trayectoria que sale del recuadro (`PHASE_LIMIT`) se
  corta y se declara como divergencia.
* `closed_loop_matrix(a, b, k)` → `A − B·K` (matriz de lazo cerrado, exacta).
* La pestaña **«Estado»»** pinta el plano de fases (ejes, origen y trayectorias);
  con el campo opcional «K (opcional)» superpone la trayectoria del lazo cerrado.

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| La trayectoria de un nodo decae al origen | ✅ | `test_f8p1_control_ci12_classification.py` |
| Un centro conserva el radio (RK4) | ✅ | idem |
| Una silla divergente se declara | ✅ | idem |
| Un sistema de tres estados se declara `INVALID` | ✅ | idem |
| `A − B·K` exacto | ✅ | idem |
| El plano de fases se pinta y coincide con el motor | ✅ | `test_circuits_ci12_disc_pid_ui.py` |

**8 pruebas nuevas** (24 en total): `tests/test_f8p1_control_ci12_classification.py`, 24/24 en verde.
**2 pruebas nuevas** (36 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 36/36 en verde.

## 27. Ola 20 — Ziegler-Nichols de oscilación sostenida en la vista Control (CI-CT-09)

Código: `src/academic_core/ui/control.py`. El motor ya tenía
`ultimate_gain(plant)` (bisección del cruce de fase) y `ziegler_nichols(K_u, P_u,
tipo)`; la pestaña «PID» solo ofrecía la curva de reacción. Ahora el selector
«Datos Z-N» alterna entre **curva de reacción** (`K`, `τ`, `L`) y **oscilación
sostenida** (`K_u`, `P_u`), con el botón «K_u del lazo» que pide al motor el
punto crítico de la planta actual (si no hay cruce de fase, lo declara
`UNSUPPORTED`; para `1/((s+1)(s+2)(s+3))` da `K_u = 60`, `ω_u = √11`, `P_u = 2π/√11`).

### Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| La Z-N de oscilación sostenida coincide con el dominio | ✅ | `test_circuits_ci12_disc_pid_ui.py` |
| «K_u del lazo» usa el motor y declara cuando no hay cruce | ✅ | idem |
| Los campos se muestran/ocultan según la zona | ✅ | idem |

**3 pruebas nuevas** (39 en total): `tests/test_circuits_ci12_disc_pid_ui.py`, 39/39 en verde.

## 28. Pruebas (CI-12.2 olas 1–20)

`tests/test_f8p1_control_ci12_compensators.py` (22), `…_statedesign.py` (20),
`…_discrete.py` (19), `…_discrete_analysis.py` (21), `…_mpz.py` (13),
`…_identification.py` (14), `…_arx.py` (10), `…_pid_reaction.py` (19) y
`…_classification.py` (24). Verde: **162/162** (0 fallos, 0 errores, 0 skips).
Sin regresiones: `test_f8p1_control.py` (51/51), Routh/Jury y el resto del motor
`control/` siguen verdes (motor CI-12: **432/432**; con `test_f8p1_control.py`,
**483/483**; el reparto por fichero y la evidencia, en
`docs/labs/CIRCUITS_CI12_2_MATRIX.md`). UI:
`test_circuits_ci12_ola5_ui.py` (20) y `test_circuits_ci12_disc_pid_ui.py` (45)
en verde, más `test_circuits_ci12_control_ui.py` (3) del panel de ingeniería.

**Suite completa**: los 56 ficheros `tests/test_circuits*.py` suman **1072/1072**
en verde (dominio, aplicación y UI); con la selección amplia
`pytest tests/ -k circuits` son **1217/1217** (añade `test_mathlab_circuits_ci0.py`,
los semiconductores y demás).

## 29. Cierre de CI-12.2

Con la ola 20 queda **cerrado** `CI-12.2`: las siete familias de `CI-CT-08` a
`CI-CT-14` están en el motor exacto, con aritmética `Fraction`/`Decimal`, sus
casos no soportados declarados en vez de aproximados, y su superficie completa
en la vista Control.

| Ítem | Funciones | Motor | Pestaña |
|---|---|---|---|
| CI-CT-08 | `lead_compensator`, `lag_compensator` | `control/compensators.py` | Compensación |
| CI-CT-09 | `ziegler_nichols_reaction`, `ultimate_gain` + `ziegler_nichols`, `pid_with_derivative_filter`, `simulate_pid` | `control/pid.py` | PID |
| CI-CT-10 | `make_statespace`, `tf_to_ss`, `matrix_exponential`, `zoh`, `tustin` | `control/statespace.py`, `control/discrete.py` | Estado / Discretización |
| CI-CT-11 | `place_poles`, `ackermann_gain`, `observer_gain`, `controllability_matrix`, `observability_matrix` | `control/state_design.py`, `control/statespace.py` | Estado |
| CI-CT-12 | `lyapunov`, `lyapunov_stability`, `classify_eigenvalues`, `phase_portrait`, `closed_loop_matrix` | `control/state_design.py`, `control/statespace.py` | Estado |
| CI-CT-13 | `matched_pole_zero` (polos/ceros complejos), `is_discrete_stable` (Jury) | `control/discrete.py` | Discretización |
| CI-CT-14 | `first_order_fit`, `second_order_fit`, `arx_fit` | `control/identification.py` | Identificación |

**Bugs corregidos** al cerrar la puerta — los tres los destapó la propia UI:
`stability.jury_of_poly` (signo en grado impar), `ArxFit.discrete_tf` (numerador
invertido, solo válido con `na = nb = 1`) y `place_poles` (cascada de coeficientes
de la base alcanzable; arrastraba también a `observer_gain`, que se apoya en él).

**Fuera de alcance** (al cerrar esta puerta): la linealización por jacobianos de un sistema no
lineal arbitrario (con `sin` o `exp`) no es representable con aritmética exacta; quedan para una
fase con representación simbólica. El resto del spec §13.3.8 (formas de Kalman y acción integral
por estado aumentado) sigue abierto para CI-12.3.

> **Actualización**: esas tres cosas se abordaron después en
> `docs/gates/GATE-CIRCUITS-LAB-CI12-2B.md` (segunda tanda de `CI-12.2`, olas 21–34):
> linealización de no linealidades **racionales** exactas, descomposición de Kalman y acción
> integral por estado aumentado; y en la ola 34, la linealización **simbólica** con sus
> trascendentales exactas (la expresión *es* la respuesta exacta, porque por
> Lindemann–Weierstrass `sen(1)` no tiene forma cerrada con radicales). Lo que sigue abierto son
> las formas de Kalman **canónicas**, el ruido correlacionado más allá del AR(1) medido y las
> plantas de la Z-N con más de cinco estados.
