# SignalsLab — cota float ↔ Decimal de los adaptadores frontera

Estado a 2026-12-20, rama `claude/modest-heisenberg-2ash32`. Verificación local, sin CI.

Este documento separa lo **demostrado** (para toda entrada válida, bajo hipótesis explícitas) de lo **medido** (en muestras sembradas y casos adversos con nombre). Las pruebas citadas comprueban las premisas mecánicamente y prueban las esquinas de cada demostración, pero no sustituyen la demostración, ni esta a ellas.

## 1. Hipótesis

- **H1 (aritmética Decimal).** Toda operación básica de `decimal` (suma, resta, producto, cociente y raíz cuadrada) devuelve el valor exacto redondeado a la precisión del contexto. Lo establece la *General Decimal Arithmetic Specification*, que implementa el módulo `decimal` de Python.
  - Los motores canónicos usan `make_context()`, con `prec = 50` y `ROUND_HALF_EVEN`, también dentro de `DecimalComplex` (`+`, `−`, `modulus`). El adaptador de Friis fija también `prec = 50` en sus operaciones propias. La prueba de premisas comprueba que un contexto global de 5 dígitos no cambia ningún resultado.
  - Si los operandos son exactos, el resultado es `exacto · (1 + δ)` con |δ| ≤ u = ½·10^(1−50) = 5·10⁻⁵⁰.
- **H2 (sin desbordamiento Decimal).** El rango de exponentes del contexto, ±999999, cubre todos los valores intermedios. Un producto de 64 dobles cabe en 10^±20000.
- **H3 (conversiones).**
  - `Decimal(float)` es exacta.
  - `float(Decimal)` redondea al más próximo, pasando por `str` y por el `strtod` correctamente redondeado de CPython.
  - Un valor por encima del máximo doble da ∞, que es el redondeo correcto del desbordamiento.

Notación: γ_k = k·u/(1 − k·u). Las cotas se comprueban en `tests/test_signals_float_bound_premises.py`.

## 2. Lema R (redondeo final)

Sea y el valor exacto, ŷ el resultado Decimal, con ŷ = y(1 + ε) y |ε| ≤ η, y fl(ŷ) el doble devuelto.

Entonces |fl(ŷ) − y| ≤ ½·ulp(y) + 2η|y|.

Como |y| < 2⁵³·ulp(y), tanto en el rango normal como en el subnormal, se obtiene:

**|fl(ŷ) − y| ≤ (½ + 2⁵⁴·η)·ulp(y).**

Si fl(ŷ) cruza una potencia de 2 por encima de y, el resultado es esa potencia, y su distancia a y es ≤ |ŷ − y|. Para η ≤ 10⁻⁴⁰ el error es menor que 1 ulp. Además, el resultado es el redondeo correcto de y salvo que y caiga a menos de 2⁵⁴η ulp de un punto medio entre dos dobles.

## 3. Teorema F — cascada de Friis (`trs_noise_link.compute_friis_cascade`)

**Entradas.**
- n ≤ 64 etapas, con G_i > 0 y Te_i ≥ 0 como dobles finitos, y t0 > 0.
- G_i y Te_i son los valores lineales que da `StageNoise`. Su conversión dB → lineal (10^(x/10) en float) **no está cubierta**: la cota se refiere a esos dobles.

**Operaciones.**
- En el adaptador: E_i = Te_i ⊘ t0.
- En el motor canónico (`satcom.noise.friis_excess_terms`):
  - P_1 = 1, P_{i+1} = P_i ⊗ G_i;
  - T_i = E_i ⊘ P_i.
- En el adaptador:
  - S = T_1 ⊕ … ⊕ T_n, en suma secuencial;
  - F = 1 ⊕ S;
  - Te = S ⊗ t0;
  - G_tot = G_1 ⊗ … ⊗ G_n.

**Cota.**
- Todos los operandos son ≥ 0, así que no hay cancelación.
- P_i acumula i − 1 redondeos. T_i acumula como mucho i + 1.
- En la suma secuencial, cada término recibe como mucho n − 1 redondeos más. Una suma de términos no negativos tiene un error relativo no mayor que el máximo de los términos: S = exacto·(1 + ε) con |ε| ≤ γ_{2n}.
- F y Te añaden un redondeo cada uno, con operandos no negativos: γ_{2n+1}. G_tot: γ_n.
- Con n ≤ 64: η ≤ γ_129 < 6.5·10⁻⁴⁸.
- Por el Lema R: **F, Te y G_tot salen con error ≤ (½ + 1.2·10⁻³⁰) ulp para toda entrada válida.**

Las contribuciones en dB pasan por `decimal_log10` (ver §5).

Hasta el 2026-12-20 el adaptador formaba F_i = 1 + Te_i/t0 y luego Te = t0·(F − 1). La resta cancela cuando F ≈ 1, así que la cota no era demostrable.

## 4. Teorema V — VSWR desde la carga (`transmission_lines.load_reflection_summary`, `rf.margins.vswr_from_load`)

**Entradas.** z = x + jy normalizada, con x, y dobles finitos.

**Clasificación exacta por el signo de x**, comparación de dobles sin redondeo:
- x > 0: VSWR finita;
- x = 0: |Γ| = 1 exactamente, VSWR = ∞;
- x < 0: carga activa, NaN;
- z = −1 exactamente: Γ indefinido.

**Valor para x > 0.** Usa 1 − |Γ|² = 4x/|z + 1|², de donde VSWR = (|z + 1| + |z − 1|)² / (4x).

**Cota.**
- x ± 1: 1 redondeo cada una.
- |w| = √(Re² + Im²): los cuadrados de operandos ya redondeados acumulan 3 redondeos; la suma de no negativos, 1; la raíz cuadrada reduce el error a la mitad y añade 1. En total γ_3 para cada módulo.
- La suma de los dos módulos, no negativos: γ_4. El cuadrado: γ_9.
- 4x: γ_1. El cociente: η ≤ γ_11 < 5.6·10⁻⁴⁹.
- Por el Lema R: **VSWR con error ≤ (½ + 10⁻³²) ulp para todo x > 0.** Si la VSWR supera el máximo doble, el resultado es ∞, redondeo correcto del desbordamiento.

Ejemplo: z = 10⁻³⁰ + 0.3j da 1.09·10³⁰. Antes daba ∞: la banda de 10⁻¹² de la versión anterior tomaba |Γ| = 1.

## 5. Lo medido, no demostrado

Estas operaciones se miden en ≤ 1 ulp frente a mpmath, con 80 a 700 dígitos, en `tests/test_signals_boundary_precision.py`. No se demuestran:
- Componentes de Γ: el cociente complejo de libro puede cancelar en una componente.
- `calculate_vswr(Γ)` desde un Γ en float: forma 1 − |Γ|.
- Zin.
- RL, ML e IL (`decimal_log10`).
- FSPL (`decimal_log10`, π).
- Q (`erfc` de comms).
- Pulsos RC y RRC (seno, coseno y π).
- BER.
- Eficiencia espectral de Shannon: Newton en Decimal con log2 de comms; se mide ≤ 1 ulp frente a la forma cerrada de Lambert W₋₁ en 408 puntos.

Motivo común: dependen de funciones trascendentes Decimal (`decimal_log10`, `decimal_cos`/`decimal_sin`, `decimal_pi`, `erfc`), sin una cota de error publicada. O bien, en las componentes de Γ, Zin y `calculate_vswr(Γ)`, de una cancelación cuyo peor caso sobre los dobles no se ha acotado.

Para `calculate_vswr(Γ)` se mantiene la banda de 8ε. Un Γ en float ya viene redondeado, y |Γ| a menos de 8 ulp de 1 no distingue una carga reactiva de una casi reactiva. Se recomienda la ruta desde la carga, que es exacta.
