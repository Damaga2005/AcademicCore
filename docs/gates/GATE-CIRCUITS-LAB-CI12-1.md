# Gate: CI-12.1 olas 1–3 — Control con pasos (Routh paramétrico, LGR, Nyquist)

Fecha: 2026-10-18 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.3.4 (CI-CT-04),
§13.3.5 (CI-CT-05), §13.3.6 (CI-CT-06/07), §13.10.4 (caso dorado), §21.2.1 (CI-12.1)
· Código: `src/academic_core/domain/engineering/control/stability.py`,
`locus.py`, `margins.py` y `__init__.py`.

Primeras olas de `CI-12.1` («Control: Routh paramétrico, LGR con pasos, Nyquist»). El
motor SISO `control/` (F8-P1) ya existía; estas olas añaden lo que §13.1 declaraba como
**hueco**, verificado contra el caso dorado de §13.10.4.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Rango de `K` por Routh **paramétrico** (`0 < K < 6`) | ✅ | `test_f8p1_control_ci12_routh.py` (`routh_gain_range`) |
| Primera columna simbólica `[1, 3, (6−K)/3, K]` | ✅ | idem (`first_column`) |
| `K_crit = 6` y polinomio auxiliar `A(s) = 3s²+6 → ±j√2` | ✅ | idem (`k_crit`, `aux_poly`, `aux_roots`) |
| Determinantes de **Hurwitz** Δ_k exactos | ✅ | idem (`hurwitz_determinants`) |
| Criterio de **Jury** (`|z| < 1`), grado alto declarado | ✅ | idem (`jury_of_poly`) |
| LGR **regla a regla** (ramas→…→módulo) | ✅ | `test_f8p1_control_ci12_locus.py` (`locus_steps`) |
| Asíntotas 60/180/300°, centroide `−1` | ✅ | idem |
| Ruptura `−0,4226` válida (`K = 0,385`), `−1,577` rechazada | ✅ | idem |
| Cruce `jω` `ω = √2`, `K = 6` | ✅ | idem |
| **Nyquist** por el argumento, `n` horario, `z = p + n` | ✅ | `test_f8p1_control_ci12_nyquist.py` (`nyquist`) |
| Indentación de polos en `jω` | ✅ | idem (caso `1/(s(s+1))`) |
| Nyquist **contrastado con Routh** (si disiente → `INCONSISTENT`) | ✅ | idem |
| Sin `float` en el dominio | ✅ | revisión + pruebas (todo `Fraction`/`Decimal`) |

**53 pruebas nuevas** en `tests/test_f8p1_control_ci12_routh.py` (22),
`…_locus.py` (14) y `…_nyquist.py` (17): **53/53** en verde. Sin regresiones:
`tests/test_f8p1_control.py` (F8-P1) sigue verde.

## 2. Qué construye (y qué no)

1. **Routh paramétrico (ola 1, `stability.py`).** `routh_gain_range(den, num)` arma la
   tabla de Routh del polinomio característico `den(s) + K·num(s)` con cada entrada como
   **función racional de `K`** (coeficientes `Fraction`); las condiciones de la primera
   columna se resuelven hallando las raíces reales (exactas hasta grado 2, si no
   Durand-Kerner) y probando el signo en cada intervalo. Devuelve `ranges`, `k_crit`,
   `first_column`, `aux_poly`/`aux_roots` y `steps`. `hurwitz_determinants` da los Δ_k
   exactos; `jury_of_poly` da el criterio discreto con su tabla.
2. **LGR con pasos (ola 2, `locus.py`).** `locus_steps(loop)` produce `LocusSteps` con
   `LocusStep(regla, texto, datos, status)` en orden: `ramas`, `simetria`, `eje_real`,
   `asintotas` (solo si `n ≠ m`), `ruptura` (válidos y rechazados), `salida`/`llegada`,
   `cruce_jw` y `modulo`, reutilizando las funciones ya existentes (no las duplica).
3. **Nyquist (ola 3, `margins.py`).** `nyquist(loop)` recorre el contorno de Nyquist
   (eje `jω`, arco grande, **indentaciones** en los polos imaginarios), cuenta las
   vueltas alrededor de `−1` por el índice de rotación (cambio de fase desenvuelto/2π),
   con `n` = vueltas horarias y `z = p + n`, y **contrasta** `z` con `routh_of_tf` del
   lazo cerrado.

## 3. Qué **no** entra (y así se declara)

- **Nichols / círculos M**: no en estas olas (márgenes y Nyquist sí); se declara.
- **Grado fuera de rango**: Jury declara `UNSUPPORTED` en vez de asumir estabilidad; el
  rango de `K` que no se puede acotar se declara, nunca se adivina.
- **LGR sin regla calculable** (p. ej. ángulo de salida sin polos complejos): el paso se
  marca `UNSUPPORTED` y se explica; no se omite en silencio.
- **Capa de pasos lab/UI y CI-CT-01/02/03** (respuesta temporal como especificación y
  errores en régimen permanente): pendientes dentro de CI-12.1.
- Aritmética exacta (`Fraction`/`Decimal`), sin `float`.

## 4. Pruebas

`tests/test_f8p1_control_ci12_routh.py` (22), `…_locus.py` (14),
`…_nyquist.py` (17): caso dorado de §13.10.4 (rango de `K`, `K_crit`, `A(s)`, asíntotas,
ruptura, cruce `jω`), segundo ejemplo, casos `INVALID`/`UNSUPPORTED` e indentación de
Nyquist.

Verde: **53/53** (0 fallos, 0 errores, 0 skips). El caso dorado da el triple contraste
declarado en la spec: `K_crit = 6 = K(cruce jω) = 1/GM`.
