# Gate: CI-9 — Colpitts nº 3 explicado, Gummel–Poon en más circuitos, cotas rigurosas del motor GP

Fecha: 2026-10-30 · Rama: `claude/ci9-54-nro3-gp-cotas`. Sigue al CI9-53 (§6, «Lo que no se ha
probado»). Linux, Python 3.13, ngspice 42, scipy 1.18. Todo local, **no es CI** (§8).

| Pendiente (CI9-53) | Estado |
|---|---|
| Colpitts nº 3 a −0,10 % de ngspice, sin explicar | **Explicado**: sesgo del protocolo de medida (§1). El umbral del dominio coincide con un shooting sin truncación a −6·10⁻⁶ (−1,4·10⁻¹⁰ con las mismas constantes). Sin aislar qué parte del protocolo lo causa; los otros 5 de la familia no se han vuelto a medir |
| GP contrastado en **un** circuito | **Parcial**: tres Colpitts (§2). Régimen frente a ngspice ≤ 1,8·10⁻⁵; umbral frente a un shooting sin truncación entre 6·10⁻⁸ y −1,65·10⁻⁵ (12 armónicos). Hartley y Pierce con GP: **no medidos**. Umbral de los dos circuitos nuevos frente a ngspice: **no medido** |
| Cotas rigurosas del motor GP | **Hecho** para la matriz de Hill **guardada**, con 2 y 3 armónicos (§3). Con 6 o 12 armónicos: **no ejecutado** (coste) |
| Cotas rigurosas de la truncación y de la órbita | **No hecho.** Solo hay convergencia medida contra el shooting (§4) |
| CI | No ejecutado (§8) |

## 1. Colpitts nº 3 (L 6,322 µH, C1 0,8732 nF, C2 3,839 nF, 0,6866 mA, R 778,2 Ω)

**Tercer método.** `tests/circuits_shooting.py`: órbita periódica por Newton sobre `(x₀, T)` y
monodromía de las ecuaciones variacionales (DOP853, 10⁻¹³; jacobiano por paso complejo);
exponentes `ln μ/T`. No comparte con el dominio ni la formulación, ni la truncación, ni el código.

| Medida | Resultado |
|---|---|
| Exponente a CE = 0,47 µF | shooting −1898,981 ± 8626,501j; dominio (6 arm.) −1898,990 ± 8626,443j |
| Umbral, shooting (constantes de ngspice) | 0,640945016 µF; dominio 0,640949052 µF (+6,3·10⁻⁶); ngspice (rampa) 0,641642 µF |
| Umbral, shooting con CODATA (las del dominio) | 0,6409484946 µF; dominio con 10 arm. 0,6409484945 µF: **−1,4·10⁻¹⁰** |
| Frecuencia de envolvente en el umbral | shooting 1208,87 Hz; ngspice 1208 Hz (no era una discrepancia: 1373 Hz era el exponente en 0,47 µF) |

**Descartado:** la truncación (10 arm.: 10⁻⁶), el paso de ngspice (400 ppc), las constantes de VT
de ngspice (mueven el umbral 5·10⁻⁶), la amplitud de la perturbación hasta 6·10⁻² (≤ 0,2 1/s).

**Causa (acotada).** El protocolo antiguo mide la relajación tras un transitorio grande y no
lineal, no el exponente de Floquet:

| Protocolo | σ en el umbral (exacto +0,033 1/s) |
|---|---|
| ngspice, rampa de CE, 40 000 ciclos (este gate) | −4,17 (gate CI9-53: −4,2) |
| gemelo en scipy (LSODA 10⁻¹⁰), mismo protocolo, 16 000 / 40 000 ciclos | −4,43 / −4,01 |
| ngspice con `uic` sobre la órbita exacta, perturbación 2·10⁻⁴ / 2·10⁻³ / 2·10⁻² / 0,3 / 1,0 | +0,09 / −0,05 / −0,17 / −1,16 / −9,30 |
| ngspice `uic`, CE·(0,99; 1; 1,01), perturbación 2·10⁻³ | −53,36 / −0,05 / +52,13 frente a shooting −53,13 / +0,03 / +52,17 |

Lo que se ha probado: el gemelo sin ngspice reproduce el sesgo, y el arranque pequeño sobre la
órbita lo elimina (resolución del ajuste ~0,5 1/s ≈ 0,01 % en CE). **No** se ha probado cuál
de las dos partes (arranque desde continua o rampa) lo produce, ni que los −0,024 % de los
nº 1, 5, 6, 7, 8 sean el mismo sesgo.

## 2. Gummel–Poon en más circuitos

`colpitts_gp` del oráculo: las ecuaciones de ngspice (`R(ib)` estática con 14,59025 y 2,4317,
`C_j(v)` con la extensión lineal, `TF·gm`, base interna como sexto estado y masa `M(x)`),
sin copiar el código del dominio. Integrador Radau (DOP853 gasta 3,4·10⁵ evaluaciones por
periodo por el modo `1/(rbb·Cπ)`).

Circuitos: `base` (CI9-53 §3); `A`: L 10 µH, C1 1 nF, C2 4 nF, R 1 kΩ, 1 mA, β 150, TF 0,8 ns,
CJE 10 pF, CJC 4 pF, RB 50, RBM 5, IRB 50 µA; `B`: el LC del nº 3, β 100, TF 0,3 ns, CJE 15 pF,
CJC 6 pF, RB 80, RBM 8, IRB 200 µA. Un tercer circuito (L 4 µH, β 80) tiene un exponente real
inestable a 0,47 µF y el motor **falla cerrado** (como debe); no se usa.

Umbral (µF), shooting con CODATA y dominio:

| | dominio 12 arm. | dominio 16 arm. | shooting (ctes. ngspice) | shooting (CODATA) | dom.12 / sh. − 1 | dom.16 / sh. − 1 |
|---|---|---|---|---|---|---|
| base | 0,506416852 | 0,506426461 | 0,506424062 | 0,506425212 | −1,65·10⁻⁵ | +2,5·10⁻⁶ |
| A | 0,493101422 | 0,493099701 | 0,493096227 | 0,493097287 | +8,4·10⁻⁶ | +4,9·10⁻⁶ |
| B | 0,695696126 | no medido | 0,695692216 | 0,695696086 | +5,7·10⁻⁸ | — |

Base: ngspice 100 / 400 ppc 0,506401 / 0,506465 µF. σ en 0,50135 µF: ngspice −116,3 (100 ppc),
−117,4 (400 ppc); shooting −117,70: ngspice converge al shooting al afinar el paso.

Régimen con CE = 0,2 µF, ngspice a 200 y 400 ppc extrapolado en h²:

| | |V1| ngspice (R) | f ngspice (R) | dominio | shooting |
|---|---|---|---|---|
| A | 0,45426522 V / 1 781 588,5 Hz | +1,8·10⁻⁵ / +1,1·10⁻⁵ | 0,45427351 / 1 781 608,76 | 0,45427513 / 1 781 607,20 |
| B | 0,21716577 V / 2 371 677,0 Hz | +8,6·10⁻⁶ / +7,1·10⁻⁶ | 0,21716764 / 2 371 693,84 | 0,21716811 / 2 371 693,81 |

Dominio frente a shooting: A −3,6·10⁻⁶ y +8,8·10⁻⁷; B −2,2·10⁻⁶ y +1,0·10⁻⁸.

## 3. Cotas rigurosas del motor GP

`cotas_espectro_gp` (módulo nuevo; `cotas_espectro` se factorizó en `_discos_de_weierstrass`).
`P(λ) = Π det A(λ + jkω)·det(I − M(λ))` **no** es `det(𝒢 + λ𝒞)` de la forma de CI9-53, pero `I − M` es
el complemento de Schur de un pencil afín `Ĥ(λ)` de dimensión `D = n·L + g·L`: `det Ĥ = P`
(comprobado a 10⁻¹³ con numpy) y el grado no pasa de D. Se evalúa `P` en **fracciones** en
D + 1 nodos racionales, se interpola exacto y un nodo más de control debe reproducirse; el grado
es el del último coeficiente no nulo. Discos de Weierstrass sobre los coeficientes exactos.

| K | Grado exacto | Motor (N) | Radios | Componentes | Ceros exactos (mpmath 150 cifras) en discos | Tiempo |
|---|---|---|---|---|---|---|
| 2 | 30 | 30 | 2·10⁻⁹ … 4,4·10⁻⁶ 1/s (≤ 4·10⁻¹³·ω) | 30 de un cero | 30 / 30 | 48 s |
| 3 | 42 | 42 | 9,1·10⁻⁹ … 1,2·10⁻⁵ 1/s (≤ 1,1·10⁻¹²·ω) | 42 de un cero | 42 / 42 | 285 s |

Con K = 3 el motor y las raíces del polinomio exacto coinciden a 4·10⁻¹⁵ (coma flotante). Los
únicos ceros con Re > 0 son el modo de fase (≈ +4·10⁻³ 1/s, 3·10⁻¹⁰·ω) y un par a 4,06·ω, **fuera
de la banda central**: ceros de borde de la truncación, no exponentes de Floquet. Una falsa
alarma intermedia (leí un grado 42 como exceso sobre 35 = 7·5; con d = 6 es el N del motor)
quedó resuelta comparando contra el motor. `floquet_gummel_poon(..., cotas_rigurosas=True)`
añade tres filas y falla cerrado; probado con K = 2.

**Qué es riguroso y qué no.** Los ceros de `P` para las matrices guardadas (coeficientes de
Fourier de `g`, `C_be`, `C_bc`, `R`, `R·g/β`, `G`, `C`, `ω`, tomados como exactos). **No**: la
truncación, el error de la órbita del balance, el redondeo al guardar, ni la relación con los
exponentes del circuito sin truncar. Con K = 6 o 12 el coste es ~10²–10³ evaluaciones exactas
(estimado, **no ejecutado**).

## 4. Truncación: evidencia, no cota

Nº 3 con el dominio, frente al shooting (error de Re λ a 0,47 µF y del umbral con las constantes
de ngspice; con CODATA el suelo desaparece, §1):

| K | 3 | 4 | 6 | 8 | 10 |
|---|---|---|---|---|---|
| Re λ − shooting (1/s) | −0,369 | −0,084 | −0,0094 | −0,0080 | −0,0080 |
| umbral / shooting − 1 | +2,4·10⁻⁴ | +5,6·10⁻⁵ | +6,3·10⁻⁶ | +5,4·10⁻⁶ | +5,4·10⁻⁶ |

GP: de 12 a 16 armónicos el umbral se mueve +1,9·10⁻⁵ (base) y −3,5·10⁻⁶ (A): a 12 armónicos
el umbral GP tiene un error de truncación de ~10⁻⁵. Eso es lo medido en tres circuitos; **no**
hay cota rigurosa ni garantía fuera de ellos.

## 5. Defectos encontrados

- `orbita` del shooting daba por válido un **equilibrio** (sistema amortiguado: Newton cierra en
  x = 0). Ahora exige velocidad no nula y `Φ·g = g` y lanza `RuntimeError`. Lo vio la prueba de
  fallo cerrado.
- Errores míos en pruebas, corregidos: `t_eval` fuera de `t_span` del gemelo; mutante `P·λ²` que
  no rompe la cota D (holgura: el grado exacto es 18 < 21; se usa `P·λ⁴`); una aserción «≥ 10×»
  que era falsa (3,5×).
- En el motor del dominio **no se encontró ningún defecto** en esta ronda.

## 6. Lo que no se ha probado

- GP: Hartley y Pierce; umbral de A y B frente a ngspice (el protocolo de rampa sesga, y el `uic`
  no puede fijar la base interna); TR, Early, alta inyección, XTF, PTF, XCJC < 1, sustrato.
- Cotas rigurosas del GP con K ≥ 4; de la truncación y de la órbita.
- Los nº 1, 5, 6, 7, 8 de la familia con el protocolo limpio; los nº 0, 2, 4 siguen sin medida.
- Umbral fuera de los circuitos medidos.
- CI de GitHub.

## 7. Mutaciones

| Mutación | Detectada por |
|---|---|
| shooting sin el término cruzado del jacobiano | exponente distinto o Newton no converge |
| `P` con grado > D (`P·λ⁴`) | nodo de control exacto (`ValueError`) |
| `P·λ²` | **no** (cabe en D: la cota tiene holgura) |
| coeficiente `C_be` guardado × 1,000001 | discos ≥ 10³ veces más anchos |
| aproximaciones de menos | `valido = False` |

## 8. Comandos

Prefijo: `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q`.

| Comando | Resultado |
|---|---|
| `tests/test_circuits_ci9_54_shooting.py` | 8 passed (13 s) |
| `tests/test_circuits_ci9_54_cotas_gp.py` | 7 passed y 1 fallo (mutante mal dimensionado, §5); corregido: 1 passed (11 s) |
| `-m "not slow and not external"` sobre `ci9_54_shooting`, `ci9_54_cotas_gp`, `ci9_53_gp`, `ci9_53_rbb`, `ci9_53_cotas` | **58 passed**, 2 deselected (14 min 28 s) |
| `tests/test_circuits_ci9_53_cotas.py` (tras el refactor) | 16 passed (108 s) |
| `-m "external and not slow" tests/test_circuits_ci9_54_ngspice.py` | 4 passed (7 min 59 s) y 2 de régimen GP (23 s) |
| `-m slow tests/test_circuits_ci9_54_ngspice.py` (gemelo) | 1 passed (228 s) |
| `python tests/circuits_matriz_logica.py --write`; `tests/test_circuits_matriz_trazable.py` | matriz regenerada; 10 passed |
| Dominio GP en A y B (12 arm.), shooting GP y K = 16 | medidos con scripts auxiliares (no en el repositorio); los valores van fijos en `test_circuits_ci9_54_gp_shooting.py`, cuyas pruebas `slow` los repiten |
| Suite completa `-m "not external" -qq -n 4` | **no completada**: lanzada, iba por el 6 % sin fallos cuando se hizo el merge (se pidió sin esperar). Las pruebas `slow` nuevas de `test_circuits_ci9_54_gp_shooting.py` (dominio A/B y shooting A/B) **no se han ejecutado por pytest**; sus valores salen de los scripts auxiliares |

CI de GitHub: **no ejecutado**.
