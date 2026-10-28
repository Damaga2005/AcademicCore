# Gate: CI-9 — espectro completo de Floquet en el dominio

Fecha: 2026-10-28 · Rama: `claude/ci9-51-espectro-floquet`. Cierra el primer
punto del §6 del CI9-50. Linux, Python 3.13, ngspice 42. Todo local, **no es
CI** (§6).

| Pendiente (CI9-50 §6) | Estado |
|---|---|
| Que no haya otros exponentes inestables que los seguidos (el dominio no lo comprobaba) | **Hecho en el dominio**: `_Floquet.espectro` da todos los ceros de `det(Hill)` y `modelo="floquet"` busca los no seguidos con Re λ ≥ −10⁻⁹·ω (§1). Contrastado con el QZ de scipy en los 9 circuitos del §4 del CI9-50, a ambos lados del umbral (§2) |
| Umbral lineal fuera de los 9 circuitos | **Sin cambios**: sigue medido solo en esos 9 |
| Convergencia en el paso de ngspice fuera del Hartley y el Pierce | **Sin cambios** |
| Transistor sin capacidades de unión ni rb | **Sin cambios** |
| CI | No ejecutado (§6) |

## 1. `_Floquet.espectro`

`P(λ) = det 𝓗(λ)`, con `𝓗` la matriz de Hill truncada (`K` armónicos) de la
red del balance, es un polinomio. Por la identidad de Sylvester
(bloques `δic = g(t)·rᵀX` de rango uno),

    P(λ) = Π_{k=−K..K} det A(λ + jkω) · det(I − D(λ)·T),   A(s) = G + s·C,

es decir, la `f(λ)` del CI9-50 por los determinantes de la red. Su grado es
`N = (2K + 1)·d` (`d`, el de `det(G + sC)`), y sus ceros son **todos** los
exponentes truncados, en todas las bandas.

- **Ceros**: Aberth (iteración simultánea) con la derivada logarítmica
  `P'/P = Σ_k Σ_i 1/(λ + jkω − p_i) + tr(M⁻¹·M')`, `M = I − D·T`,
  `M' = −diag(H')·T`, `H' = rᵀA⁻¹CA⁻¹q`. Los `p_i` son los ceros de
  `det(G + sC)` (coeficientes del MNA del dominio, Aberth de grado `d`).
  Semillas: `p_i + jkω` desplazadas. Coma flotante y Python puro (el dominio
  no depende de numpy). Parada: cada paso ≤ 10⁻¹¹·máx(|zᵢ|, ω).
- **Completitud**: si están los `N` ceros, `q(λ) = P(λ)/Π(λ − zᵢ)` es una
  constante. `P` se evalúa por las LU de los `A_k` y de `M` (no con los
  `p_i`) en seis puntos (radios 0,31·ω y (K + 1,7)·ω); se exige
  `máx |q/q₀ − 1| ≤ 10⁻⁶`. Si faltara un cero o el grado fuera otro, `q`
  variaría como `λ − z`.

Filas nuevas en `estabilidad_amplitud(..., modelo="floquet")` (en el CE de la
llamada; si alguna falla, `estable = None`):

| Fila | Qué comprueba |
|---|---|
| Aberth converge en los N = (2K + 1)·d ceros | la iteración |
| P(λ)/Π(λ − zᵢ) es constante | la completitud (y el grado) |
| cada exponente seguido está en el espectro (\|Δλ\| ≤ 10⁻⁶·\|λ\|) | Newton en Decimal frente a Aberth en coma flotante |
| un solo cero en \|λ\| ≤ 10⁻⁹·ω | el modo de fase |
| todo exponente de la banda central con Re λ ≥ −10⁻⁹·ω es seguido o se confirma | los no seguidos se pulen con el Newton en Decimal (`_Floquet.raiz`); si convergen al mismo punto, entran en los polos y deciden; si no, la fila es falsa |

`EstabilidadAmplitud.espectro` devuelve los ceros de la banda central.

**Lo que no hace**: no da cotas rigurosas (coma flotante; la completitud es un
cociente numérico, no un teorema de inclusión); solo mira la banda central
`|Im λ| ≤ ω/2` (los ceros de los bordes de la truncación no deciden; se
informa cuántos tienen Re > 0); no se calcula en los CE de la secante del
umbral, solo en el de la llamada.

## 2. Contraste con Hill (QZ de scipy)

`tests/test_circuits_ci9_floquet_espectro.py`: en los 9 circuitos del §4 del
CI9-50, con un CE a cada lado del umbral de ngspice (18 órbitas). Para cada
una: `H` del MNA en coma flotante = `H` del dominio en Decimal (10⁻¹²);
Aberth converge y el cociente ≤ 10⁻⁶ (medido: 2,3·10⁻¹³ … 2,1·10⁻¹²); **el
mismo número** de ceros en la banda central que el QZ y cada uno a
≤ 10⁻⁵·|z| + 10⁻⁹·ω; el mismo número de inestables; **0 inestables en el CE
estable y 2 (el par que cruza) en el inestable**; un solo modo de fase.

| Circuito | CE (estable / inestable) | N | Iter. (est. / inest.) | Par lento (1/s), lado inestable |
|---|---|---|---|---|
| Colpitts 1 mA | 0,46 / 0,485 µF | 65 | 10 / 9 | 407,7 ± j12 324 |
| Colpitts RE = 600 Ω (0,515 mA) | 0,57 / 0,63 µF | 65 | 13 / 14 | 444,4 ± j5 066 |
| Hartley 0,1 mA (12 arm.) | 8,3 / 8,6 nF | 100 | 29 / 29 | 178,7 ± j263 534 |
| Pierce 40 µA | 36 / 39 nF | 65 | 7 / 10 | 613,2 ± j20 087 |
| Colpitts 0,5 mA | 0,50 / 0,535 µF | 65 | 14 / 12 | 312,0 ± j9 344 |
| Colpitts 2 mA (10 arm.) | 0,44 / 0,47 µF | 105 | 11 / 11 | 799,5 ± j14 864 |
| Pierce C1 = C2 = 150 pF | 63 / 66 nF | 65 | 6 / 7 | 227,0 ± j13 122 |
| Pierce 60 µA (8 arm.) | 31 / 32 nF | 85 | 7 / 7 | 374,2 ± j26 422 |
| Hartley 0,13 mA (12 arm.) | 7,4 / 7,65 nF | 100 | 26 / 26 | 4626,8 ± j322 805 |

Independencia: Aberth y el QZ comparten la formulación (matrices del MNA, `q`,
`r` y los `g_n` de la órbita del balance), no el algoritmo; la `H` del dominio
(Decimal, `MnaS.resuelve`) se contrasta aparte. Un error común a la
formulación (p. ej., en la órbita) no lo vería esta comparación; lo ven los
umbrales frente a ngspice del CI9-50.

## 3. Que la comprobación sirve

Mutante que **deja de seguir el par complejo** del Pierce a 39 nF (solo las
semillas reales del promediado):

- con la lógica del CI9-50 (sin las filas del espectro) da `estable = True`
  — falso: Hill da 2 inestables y ngspice sitúa el umbral en 37,53 nF;
- con el CI9-51 el espectro encuentra `613,23 ± j20 087 1/s`, el Newton en
  Decimal lo confirma (a 10⁻⁶ en Re y 10⁻⁸ en Im del valor seguido en el
  CI9-50), todas las filas pasan y `estable = False`.

## 4. Mutaciones del espectro

Cada una sobre el Pierce a 39 nF; detectada si Aberth no converge o el
cociente pasa de 10⁻⁶ (5/5 detectadas):

| Mutación | Detectada por |
|---|---|
| sin los polos de la red en `P'/P` | cociente |
| grado `N − 1` | cociente |
| `H'` con el signo cambiado | cociente |
| `T` traspuesta en `M'` | cociente |
| el cociente sin `det(I − D·T)` | cociente |

Además: Aberth sobre un polinomio de raíces conocidas (10⁻¹²) y el
`log det` de la LU frente a `numpy.linalg.det` (10⁻¹³).

## 5. Lo que no se ha probado

El modelo del transistor (rbb, Cπ y Cμ constantes) y el paso de ngspice en el Colpitts se tratan en el CI9-52 (`GATE-CIRCUITS-LAB-CI9-52.md`).

- **Cotas rigurosas** de los ceros: la completitud es numérica (cociente en
  seis puntos), en coma flotante. Un cero con Re λ entre −10⁻⁹·ω y 0 que no
  se siga hace la fila falsa (sin veredicto), no lo decide.
- Los exponentes de la **truncación** fuera de la banda central no se miran.
- El espectro se calcula solo en el CE de la llamada, no a lo largo de la
  secante del umbral (el umbral sigue siendo el del modo seguido).
- El umbral lineal **fuera de los 9 circuitos** del CI9-50 (muestreo finito);
  la convergencia en el paso de ngspice fuera del Hartley y el Pierce; el
  modelo del transistor (exponencial sin memoria, sin capacidades de unión ni
  rb). Sin cambios respecto al CI9-50.
- CI (§6).

## 6. Comandos

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q -n 4 tests/test_circuits_ci9_floquet.py -m "not external"` | **7 passed** (2 min 53 s): las filas nuevas pasan en el Hartley (8,3 nF) y el Pierce (36 nF) |
| `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q -n 4 -rP` sobre los 12 ficheros de osciladores (`test_circuits_ci9_balance_armonico`, `_cierre_squegging`, `_cierre_squegging_ngspice`, `_floquet`, `_floquet_espectro`, `_floquet_ngspice`, `_mutaciones_floquet`, `_ola37_ngspice`, `_ola37_osciladores_reales`, `_squegging_balance`, `_squegging_hartley`, `_umbral_lineal_ngspice`), externas con ngspice 42 incluidas | **160 passed** (32 min 33 s); números de §2 |
| `python tests/circuits_matriz_logica.py --write`; `tests/test_circuits_matriz_trazable.py` | matriz regenerada (CI-AN-41); **10 passed** |
| `python -m compileall -q src` | sin errores |
| suite completa `QT_QPA_PLATFORM=offscreen python -m pytest -m "not external" -q -n 4` (local) | **15 507 passed, 35 skipped, 1 xfailed, 2 failed** (recuento de la salida `-qq`). Los 2 fallos (`test_circuits_ci9_lab_no_verificados_oraculos.py::test_galgas_tres_hilos_con_fraction` y `::test_red_termica_pico_por_superposicion_de_pulsos`) **también fallan en `main` (72f2c09)** con el mismo error: `pytest.approx` con tolerancia `Fraction` (`TypeError`) en pytest 9.2.0, instalado en esta sesión. No los toca este cambio; no se corrigen aquí |

CI de GitHub: **no ejecutado**.
