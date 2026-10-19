# Gate: CI-12.1 olas 1–4 — Control con pasos (Routh, LGR, Nyquist, respuesta y errores)

Fecha: 2026-10-18 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.3.2 (CI-CT-01, CI-CT-02),
§13.3.3 (CI-CT-03), §13.3.4 (CI-CT-04), §13.3.5 (CI-CT-05), §13.3.6 (CI-CT-06/07),
§13.10.4 (caso dorado), §21.2.1 (CI-12.1) · Código:
`src/academic_core/domain/engineering/control/stability.py`, `locus.py`, `margins.py`,
`response.py`, `steady_state.py` (nuevo) y `__init__.py`.

Primeras olas de `CI-12.1` («Control: Routh paramétrico, LGR con pasos, Nyquist»). El
motor SISO `control/` (F8-P1) ya existía; estas olas añaden lo que §13.1 declaraba como
**hueco**, verificado contra el caso dorado de §13.10.4.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Primer orden: `t_r = τ·ln 9`, `t_s(2 %) = τ·ln 50`, `t_95 = τ·ln 20` | ✅ | `test_f8p1_control_ci12_response.py` (`first_order_metrics`) |
| Inversión `ζ = −ln M_p/√(π² + ln² M_p)` | ✅ | idem (`zeta_from_overshoot`) |
| Especificaciones **medidas sobre la curva** y contrastadas con lo analítico | ✅ | idem (`step_specifications`) |
| Lazo cerrado inestable/marginal → declarado, no medido | ✅ | idem (`step_specifications`) |
| Polos dominantes y cancelación cero-polo | ✅ | idem (`dominant_poles`, `pole_zero_cancellation`) |
| Tipo del sistema (nº de integradores) | ✅ | `test_f8p1_control_ci12_steady.py` (`system_type`) |
| `Kp`/`Kv`/`Ka` por límites exactos (`"inf"` al divergir) | ✅ | idem (`error_constants`) |
| `e_ss` de escalón/rampa/parábola con la **hipótesis del valor final comprobada** | ✅ | idem (`steady_state_error` vs `routh_of_tf(feedback)`) |
| Lazo cerrado inestable → sin `e_ss` (`applicable = False`) | ✅ | idem |
| Rango de `K` por Routh **paramétrico** (`0 < K < 6`) | ✅ | `test_f8p1_control_ci12_routh.py` (`routh_gain_range`) |
| Primera columna simbólica `[1, 3, (6−K)/3, K]` | ✅ | idem (`first_column`) |
| `K_crit = 6` y polinomio auxiliar `A(s) = 3s²+6 → ±j√2` | ✅ | idem (`k_crit`, `aux_poly`, `aux_roots`) |
| Determinantes de **Hurwitz** Δ_k exactos | ✅ | idem (`hurwitz_determinants`) |
| Criterio de **Jury** (`|z| < 1`), grado alto declarado | ✅ | idem (`jury_of_poly`) |
| LGR **regla a regla** (ramas→…→módulo) | ✅ | `test_f8p1_control_ci12_locus.py` (`locus_steps`) |
| Asíntotas 60/180/300°, centroide `−1`; ruptura `−0,4226` (`K = 0,385`); cruce `ω = √2`, `K = 6` | ✅ | idem |
| **Nyquist** por el argumento, `n` horario, `z = p + n`, con indentaciones | ✅ | `test_f8p1_control_ci12_nyquist.py` (`nyquist`) |
| Nyquist **contrastado con Routh** (si disiente → `INCONSISTENT`) | ✅ | idem |
| Sin `float` en el dominio | ✅ | revisión + pruebas AST (todo `Fraction`/`Decimal`) |

**129 pruebas nuevas** en `tests/test_f8p1_control_ci12_routh.py` (22), `…_locus.py` (14),
`…_nyquist.py` (17), `…_response.py` (35) y `…_steady.py` (21): **129/129** en verde. Sin
regresiones: `tests/test_f8p1_control.py` (F8-P1) sigue verde.

## 2. Qué construye (y qué no)

1. **Respuesta temporal y especificaciones (ola 4, `response.py`).** `first_order_metrics`
   da las constantes de primer orden; `zeta_from_overshoot` la inversión; `step_specifications`
   **mide** `M_p`/`t_p`/`t_r`/`t_s` sobre la curva del escalón y las contrasta con
   `second_order_metrics`; `dominant_poles` y `pole_zero_cancellation` completan §13.3.2.
2. **Errores en régimen permanente (ola 4, `steady_state.py`, nuevo).** `system_type`,
   `error_constants` (`Kp`/`Kv`/`Ka`) y `steady_state_error`; la hipótesis del teorema del
   valor final se comprueba contra Routh del lazo cerrado y, si falla, no se devuelve `e_ss`.
3. **Routh paramétrico (ola 1, `stability.py`).** `routh_gain_range(den, num)` arma la
   tabla de Routh del polinomio característico `den(s) + K·num(s)` con cada entrada como
   **función racional de `K`** (coeficientes `Fraction`); las condiciones de la primera
   columna se resuelven hallando las raíces reales (exactas hasta grado 2, si no
   Durand-Kerner) y probando el signo en cada intervalo. `hurwitz_determinants` da los Δ_k
   exactos; `jury_of_poly` da el criterio discreto con su tabla.
4. **LGR con pasos (ola 2, `locus.py`).** `locus_steps(loop)` produce `LocusSteps` con
   `LocusStep(regla, texto, datos, status)` en orden: `ramas`, `simetria`, `eje_real`,
   `asintotas` (solo si `n ≠ m`), `ruptura` (válidos y rechazados), `salida`/`llegada`,
   `cruce_jw` y `modulo`, reutilizando las funciones ya existentes (no las duplica).
5. **Nyquist (ola 3, `margins.py`).** `nyquist(loop)` recorre el contorno de Nyquist
   (eje `jω`, arco grande, **indentaciones** en los polos imaginarios), cuenta las
   vueltas alrededor de `−1` por el índice de rotación, con `n` = vueltas horarias y
   `z = p + n`, y **contrasta** `z` con `routh_of_tf` del lazo cerrado.

## 3. Qué **no** entra (y así se declara)

- **Nichols / círculos M**: implementado en `margins.nichols` (`NicholsReport`, 15 tests) — ya no se declara.
- **Error por perturbación en escalón** (§13.3.3): implementado en `steady_state.disturbance_error` (`DisturbanceError`, 13 tests) — ya no se declara.
- **Grado fuera de rango**: Jury declara `UNSUPPORTED` en vez de asumir estabilidad; el
  rango de `K` que no se puede acotar se declara, nunca se adivina.
- **LGR sin regla calculable** (p. ej. ángulo de salida sin polos complejos): el paso se
  marca `UNSUPPORTED` y se explica; no se omite en silencio.
- **Lazo cerrado inestable/marginal**: `step_specifications` y `steady_state_error` lo
  declaran en vez de devolver una medida o un `e_ss` sin sentido.
- **CI-CT-15 (Mason orientado a control)**: cubierto por TR-S-2 en el laboratorio; el motor `control/` no lo duplica.
- **Puente circuito -> H(s) de control** (13.3.1): implementado en `circuits/control_bridge.py` (`circuito_a_transferencia`, `ControlBridgeReport`, 6 tests) — exacto, sin `float`.
- **Integracion de la vista 'Control' en el panel de ingenieria** (5a pestana): hecha (`btn_view_control` → `EngineeringPanel.control`, 3 tests).
- Aritmética exacta (`Fraction`/`Decimal`), sin `float`.

## 4. Pruebas

`tests/test_f8p1_control_ci12_routh.py` (22), `…_locus.py` (14), `…_nyquist.py` (17),
`…_response.py` (35) y `…_steady.py` (21): casos dorados de §13.3.2/§13.3.3/§13.10.4,
medición frente a analítico, tipos de sistema y gating del valor final, asíntotas,
ruptura, cruce `jω`, indentación de Nyquist y los casos `INVALID`/`UNSUPPORTED`.

Verde: **129/129** (0 fallos, 0 errores, 0 skips). El caso dorado da el triple contraste
declarado en la spec: `K_crit = 6 = K(cruce jω) = 1/GM`.


## 5. Extensiones posteriores (Nichols, perturbacion en escalon, puente)

- margins.nichols(loop) (15 tests): carta de Nichols con circulos M/N, margenes y estabilidad.
- steady_state.disturbance_error(loop, kind) (13 tests): error por perturbacion en escalon.
- circuits/control_bridge.circuito_a_transferencia(...) (6 tests): H(s) exacta desde un circuito.
- Vista Control en ui/engineering.py (3 tests): btn_view_control y EngineeringPanel.control.
- Total de pruebas nuevas del bloque: 166/166 (129 + 15 + 13 + 6 + 3).
