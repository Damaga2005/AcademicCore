# SignalsLab — cota float ↔ Decimal de los adaptadores frontera

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Las cotas descritas no han cambiado; después se certificaron además Smith, la rejilla y Touchstone (nota en §6). El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4294 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

Estado a 2026-12-21, rama `claude/modest-heisenberg-2ash32`. Verificación local, sin CI.

Este documento separa lo **demostrado** (para toda entrada válida, bajo hipótesis explícitas) de lo **medido** (en muestras sembradas y casos adversos con nombre). Las pruebas citadas comprueban las premisas mecánicamente y prueban las esquinas de cada demostración, pero no sustituyen la demostración, ni esta a ellas.

**Desde la tercera ronda (2026-12-21)** los adaptadores de §6 devuelven el **redondeo correcto** del valor exacto (≤ ½ ulp, empates al par), certificado en cada llamada (Teorema C, §6). Los Teoremas F y V (§3-§4) siguen valiendo para la ruta del motor Decimal, que los adaptadores todavía llaman para el dominio y el estado; el valor devuelto ya es el de §6.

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

## 5. Lo medido en el motor Decimal

Antes de la tercera ronda, estas salidas del motor Decimal se medían en ≤ 1 ulp frente a mpmath, sin demostración: componentes de Γ, `calculate_vswr(Γ)` desde un Γ en float, Zin, RL/ML/IL (`decimal_log10`), FSPL, Q (`erfc` de comms), pulsos RC/RRC, BER y Shannon. El motivo era común: dependen de funciones trascendentes Decimal sin cota de error publicada, o de cancelaciones cuyo peor caso no se había acotado. El motor sigue igual y sigue sin esa cota; los adaptadores ya no devuelven su valor, sino el de §6. La prueba diferencial `test_engine_and_certified_values_agree_within_one_ulp` mide que ambos coinciden en ≤ 1 ulp en las muestras.

## 6. Teorema C — redondeo correcto certificado por llamada

Código: `circuits/certified/rigorous_interval.py` (núcleo de intervalos), `circuits/certified/correct_rounding.py` (bucle de Ziv), `circuits/certified/rf_lines.py`, `circuits/certified/comms_metrics.py` `circuits/certified/satcom_link.py`, `circuits/certified/rf_two_port.py` y `circuits/certified/rf_matching.py` (fórmulas). Pruebas: `tests/test_signals_certified_rounding.py` y `tests/test_signals_certified_two_port.py`. El paquete `circuits/certified` está aparte porque los motores Decimal (`rf`, `comms`, `satcom`, `math`) no admiten `float` por contrato.

**Hipótesis adicionales.**
- **H4.** `fractions.Fraction` hace +, −, ×, ÷ y comparaciones de forma exacta, y `Fraction(float)` y `Fraction(Decimal)` son conversiones exactas.
- **H5.** `math.isqrt(n)` es ⌊√n⌋ exacto.
- **H6.** `Decimal.exp`, `Decimal.ln` y `Decimal.log10` devuelven el valor exacto **correctamente redondeado** con `ROUND_HALF_EVEN` a la precisión del contexto (docstring de CPython: "always uses the ROUND_HALF_EVEN mode and the result is correctly rounded"; libmpdec). Además, la división de dos enteros Decimal se redondea en la dirección del contexto (H1).

**Lema M (monotonía).** RN, el redondeo al doble más próximo con empates al par, es monótono no decreciente sobre los racionales, con desbordamiento a ±∞. Si y ∈ [lo, hi] y RN(lo) = RN(hi), entonces RN(y) = RN(lo). `round_rational` implementa RN con enteros puros, subnormales (exponente ≥ −1074) incluidos; la prueba lo contrasta con la división int/int de CPython, que es correctamente redondeada, en 20 000 racionales, empates y bordes de desbordamiento.

**Lemas del núcleo** (cada función devuelve un intervalo de extremos racionales que contiene el valor exacto):
- **K1 (aritmética).** +, −, × y ÷ de intervalos, con extremos tomados del mínimo y el máximo de los productos exactos (H4). ÷ falla (`IntervalError`) si el divisor contiene 0. Un punto 0 por cualquier intervalo da el punto 0, así que los ceros estructurales son exactos.
- **K2 (exp, ln, log10).** El argumento se redondea hacia fuera, hacia abajo el extremo inferior y hacia arriba el superior (H1). Por H6, el valor exacto f(x) está estrictamente entre `r.next_minus()` y `r.next_plus()` del resultado r: si no, uno de esos vecinos estaría al menos tan cerca como r. f es creciente. log10 de 10^k exacto y 10^k con k entero son puntos exactos.
- **K3 (raíz).** ⌊√(q·4^e)⌋/2^e ≤ √q ≤ ⌈√(q·4^e)⌉/2^e (H5), exacto si q es un cuadrado racional.
- **K4 (π).** Machin, π = 16·atan(1/5) − 4·atan(1/239), en punto fijo, con el error de cada truncamiento acotado por inducción y el resto de la serie alternada acotado por el primer término omitido.
- **K5 (sen, cos).** Serie de Taylor en un centro diádico |y| ≤ 2, con error acotado por inducción y resto alternado decreciente. Reducción exacta por k·π/2 con π de K4 y bits extra según el tamaño del argumento (`pi_times`). Radio por Lipschitz (|sen′|, |cos′| ≤ 1). Para |x| ≤ 2: sen x = x·sinc x, que conserva la precisión relativa cerca de 0, y cos se toma de los extremos de |x|, porque es par y decreciente en [0, 2].
- **K6 (expm1).** h(y) = Σ yⁿ/(n+1)! para |y| ≤ ½, con cola geométrica de razón ≤ ¼ si y > 0, o alternada si y < 0. Para |y| > ½, exp − 1 (K2). El argumento se redondea en sentido relativo hacia el lado seguro.
- **K7 (Q).** Para 0 < a ≤ 5, Q = ½ − φ(a)·S(a) con S(a) = Σ a^(2n+1)/(1·3·…·(2n+1)), de términos positivos y cola geométrica de razón ≤ ½ cuando a²/(2n+3) ≤ ½. Para 5 < a < 40, Q = φ(a)·R(a), con R la fracción continua de Laplace 1/(a + 1/(a + 2/(a + …))). Sus elementos son positivos, así que dos convergentes consecutivos encierran el valor (Jones y Thron; Cuyt et al., *Handbook of Continued Fractions for Special Functions*, cap. 13). Los convergentes salen exactos de la recurrencia hacia delante, en enteros. Para a ≥ 40, 0 < Q ≤ φ(a)/a < 2^−1154. Q es decreciente y Q(−a) = 1 − Q(a).
- **K8 (sinc).** sen w/w por su serie para |w| ≤ 2, sin división; es par y decreciente en [0, 2] (2 < π).
- **K9 (atan, cuarta ronda).** Para q > 1, atan q = π/2 − atan(1/q). Dos pasos de ángulo mitad, y ← y/(1 + √(1 + y²)), llevan el argumento por debajo de 0,2. Después, serie alternada en punto fijo con error acotado y resto menor que el primer término omitido. La escala sigue la magnitud del argumento, así que un ángulo diminuto conserva la precisión relativa. atan2 suma los cuadrantes como fracciones exactas de vuelta.
- **K10 (sen πr, cos πr con r racional).** r = n/2 + f con |f| ≤ ¼, reducción exacta. Los múltiplos de π/2 dan puntos exactos.
- **K11 (10^−y, y ≥ 0).** Para y > p + 2200 se usa [0, 10^−(p+2200)].

**Teorema C.** Si `certify(enclose)` devuelve un doble y, entonces y = RN(f(x)), el redondeo correcto del valor exacto de la fórmula para las entradas dadas, leídas como los racionales exactos que son. *Prueba:* `enclose(p)` contiene f(x) por K1-K8 compuestos (inclusión de intervalos), y `round_interval` sólo devuelve un valor si RN(lo) = RN(hi). Se aplica el Lema M. ∎ Si ninguna precisión hasta 1000 dígitos separa los extremos, la llamada falla cerrada con `CertificationError`: nunca devuelve un valor sin certificar.

**Clasificación exacta.** |Γ|² se calcula como racional exacto: |Γ|² = 1 da VSWR y ML = ∞, y |Γ|² > 1 da NaN. Ya no hay banda de 8ε. Un Γ escrito en decimal se redondea al pasar a float: 0.6 + 0.8j tiene |Γ|² = 1 + 4.4·10⁻¹⁷ exacto, luego es una carga activa. La reflexión total se da desde la carga, donde Re Z_L = 0 es exacto (`calculate_vswr_from_load`, `calculate_return_loss_db_from_load`, `load_reflection_summary`). El atenuador pasivo de Friis se decide con |NF − L| < 1e-3 exacto (el literal 1e-3 leído como su valor binario), no con una resta float.

**Fórmulas certificadas** (dB de entrada como 10^(dB/10) exacto):

| Adaptador | Fórmula exacta |
|---|---|
| `load_reflection_coefficient`, `load_reflection_summary` (Γ) | Γ = (Z_L − Z0)/(Z_L + Z0), racional: cada componente se redondea una vez |
| `reflection_polar_deg` (ángulo) | 360·atan2(im, re)/2π, en (−180, 180] |
| `fractional_bandwidth_pct` | 100·B/f0 |
| `reflection_polar_deg` (módulo), `load_reflection_summary` (módulo) | √(re² + im²); desde la carga, del Γ exacto |
| `calculate_vswr`, `calculate_vswr_from_load`, `load_reflection_summary` (VSWR) | (1 + √q)²/(1 − q), q = \|Γ\|² exacto, sin cancelación |
| `calculate_return_loss_db`, `calculate_insertion_loss_db`, `calculate_return_loss_db_from_load` | −10·log10 q |
| `calculate_mismatch_loss_db` | −10·log10(1 − q) |
| `input_impedance_line` | Z0(Z_L + Z0 t)/(Z0 + Z_L t), t = tanh(γd) = (−w(2 + w) + j·4u·sen b·cos b)/(w² + 4u·cos² b), w = e^(−2a) − 1, u = 1 + w, a = αd, b = βd |
| `reflection_at_distance` | Γ_L·e^(−2a)·(cos 2b − j sen 2b) |
| `calculate_propagation_constant` | α = α_dB·ln10/20, β = 2πf/vp |
| `calculate_wavelength`, `normalized_impedance`, `impedance_from_normalized` | racionales: vp/f, Z/Z0, z·Z0 |
| `compute_free_space_path_loss` | 20·log10(4π·d·f/c) |
| `compute_friis_cascade`, `StageNoise` | E_i = 10^(NF/10) − 1 (atenuador: (10^(L/10) − 1)·Tp/t0), T_i = E_i·10^(−S_i/10) con S_i la suma exacta de las ganancias previas; F = 1 + ΣT, NF = 10·log10 F, Te = t0·ΣT, G = 10^(ΣG_dB/10), G_dB = suma exacta, contribuciones 10·log10(1 + T_1) y 10·log10 T_i (−∞ si T_i = 0 exacto) |
| `compute_link_budget` | EIRP = Ptx − Ltx + Gtx; Prx = EIRP − FSPL − Lmisc + Grx − Lrx; Tsys = Ta + 290·(10^(NF/10) − 1); G/T = Grx − Lrx − 10·log10 Tsys; N = 10·log10(k·Tsys·B) + 30, k = 1,380649·10⁻²³ exacto; margen = Prx − N − SNR. Viable: signo del margen redondeado, que es el del exacto |
| `s_to_abcd`, `abcd_to_s`, `s_to_z`, `z_to_s`, `s_to_y`, `y_to_s`, `cascade_abcd`, `cascade_s_matrices`, `SMatrix.renormalized`, `s_matrix_series_z`, `s_matrix_shunt_y` | fórmulas de Frickey con referencias complejas. Cada elemento es (racional complejo exacto)·ρ^(±½), ρ = Re Z1·Re Z2 (producto en cascadas). Un único redondeo final; singularidad y ceros exactos |
| `SMatrix.delta`, `SMatrix.stability_k_factor` | S11·S22 − S12·S21; K = (1 − \|S11\|² − \|S22\|² + \|Δ\|²)/(2\|S12·S21\|) |
| `s_matrix_transmission_line` | E = e^(−2γl), D = (Zc + Z0)² − (Zc − Z0)²E: S11 = (Zc² − Z0²)(1 − E)/D, S21 = 4ZcZ0·e^(−γl)/D |
| `s_matrix_stub`, `simulate_stub_matched_network` | stub como cociente homogéneo n/σ de sen y cos de βl = π·(2fl/vp): el corto y el abierto exactos no son casos singulares |
| `s_matrix_attenuator`, `design_t_attenuator`, `design_pi_attenuator` | k = 10^(−A/20) y las de `rf.attenuators` |
| `solve_single_stub_matching` | β = ±√(((r − 1)² + x²)/r); d/λ = (arg Γ_L − arg Γ_d)/4π mod ½; longitud por atan β; d = 0 y d = λ/4 decididos en racionales |
| `solve_double_stub_matching` | g_max = 1/sen²θ; w = ±√(g/sen²θ − g²); b_s1 = cot θ − w − b; b_s2 = cot θ − w/g |
| `q_func` | Q(x) = P(N(0,1) > x), x de cualquier signo |
| `raised_cosine_pulse`, `root_raised_cosine_pulse` | las de `comms.pulse`, con sus límites en t = 0 y en las singularidades evitables |
| `compute_ber`, `ber_square_qam`, `theoretical_ber_by_name` | BPSK/QPSK Q(√(2x)); BFSK Q(√x); 8-PSK (sólo `compute_ber`) densidad de la fase integrada en float, no certificada: 1e-11 relativo hasta 20 dB; M-QAM BER Gray exacta, Σ wₙ·Q((2n+1)√(3kx/(M − 1))), con las constantes exactas 4/5 y 2/7 en 16/64-QAM |
| `es_n0_db_from_eb_n0` | dB + 10·log10 k |
| `shannon_spectral_efficiency` | raíz positiva de η = log2(1 + ηx) si x > ln 2; si no, 0. Se certifica con el signo de g(η) = η − log2(1 + ηx), convexa, en los dos puntos medios de redondeo alrededor del resultado |

**Lo que no está demostrado.**
- **Terminación.** No se ha demostrado que toda entrada se certifique antes de 1000 dígitos. Un punto medio exacto de una expresión trascendente no se separaría nunca. Si ocurre, la llamada falla cerrada, no devuelve un valor dudoso. Ninguna entrada de las pruebas lo provoca, salvo el caso construido a propósito.
- **Ceros.** Un cero exacto se certifica a la precisión que meta su intervalo dentro de (−2^−1075, 2^−1075), donde todo valor redondea a ±0. Los atajos estructurales (nodos de RC, carga adaptada, línea sin pérdidas con carga reactiva) sólo ahorran tiempo. El **signo** de un cero no se certifica.
- **H6** se toma de la documentación de CPython y libmpdec, no se verifica de forma independiente. Las pruebas lo contrastan con mpmath en muestras.
- **Transcripción de las fórmulas.** Que los evaluadores de `circuits.certified` implementen la misma fórmula que el motor canónico se comprueba con pruebas diferenciales y con oráculos mpmath escritos aparte, no con una demostración.
- **Tiempo.** De 0.3 a 3 ms por valor en las muestras (Shannon, unos 20 ms sin candidato). Peor caso no acotado. Medido en una ejecución: las curvas BER de 6 esquemas × 121 puntos pasan de 0,39 s a 1,71 s y el diagrama de ojo RC de 0,02 s a 0,1 s.
- **Ejecución registrada.** En `SIGNALS_PENDING_GAPS.md`, ampliaciones 3 y 4. Sin CI (bloqueada por la facturación de GitHub).
- **Sin certificar** (a 2026-12-21): los puntos de las trayectorias dibujadas en la carta de Smith, la rejilla de frecuencias del barrido, la lectura y escritura de Touchstone y los adaptadores no listados en la tabla. *(Hoy: las trayectorias de Smith, la rejilla y la lectura MA/DB/Z/Y/H/G y escritura MA/DB de Touchstone sí están certificadas, desde el 2026-12-22: `certified/smith_paths.py`, `certified/touchstone_values.py`, `tests/test_signals_certified_touchstone_smith.py`. Los adaptadores no listados siguen sin certificar.)*
- **Tolerancias que siguen siendo una decisión:** `is_reciprocal` e `is_symmetric` (1e-4) e `is_lossless` (1e-3) son tolerancias de medida; ahora se deciden sobre los valores exactos, pero su valor es una elección. Igual el suelo de −120 dB de los niveles dibujados del barrido.

**Pruebas de mutación** (2026-12-21, `tests/test_signals_certified_rounding.py`):
- Núcleo: 23 mutantes, 18 muertos.
  - 4 de los 5 supervivientes son la elección floor/ceil de un extremo diádico (en cos, sinc y expm1) y el radio de reducción `ry`. Desplazan como mucho 2^−bits, y la holgura de la cota de la serie lo absorbe.
  - El quinto es la guarda `ratio_small` de la serie de Q, redundante para a ≤ 5 con bits ≥ 6.
  - Ninguna prueba de contención los distingue. Son posibles debilitamientos del rigor que las pruebas no ven, no errores observados.
- Fórmulas: 25 mutantes, 2 sin cambio y 14 muertos (15 tras añadir el caso límite de 1e-3).
  - Los 8 supervivientes son equivalentes: formas algebraicamente iguales de la VSWR, atajos de ceros que la certificación a alta precisión cubre igual, umbrales de método, guardas de precisión y un mín(½, ·) que nunca actúa en estas modulaciones.
- Cuarta ronda (`tests/test_signals_certified_two_port.py`): 45 mutantes, 41 muertos. Dos supervivientes quitan un sumando del error acotado de la serie de atan; la holgura lo absorbe, luego las pruebas no ven ese debilitamiento. Los otros dos quitan atajos (stub que corta el paso, numerador nulo de K) que la certificación cubre.
