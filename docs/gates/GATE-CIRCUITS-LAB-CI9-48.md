# Gate: CI-9 — el balance armónico, completo: CB y CE, Hartley y squegging

Fecha: 2026-10-27 · Rama: `claude/ci9-vista-no-verificados`. Cierra lo que
el §2 del CI9-47 dejaba fuera del balance armónico: CB y CE en la red, el
Hartley y el squegging.

**Estado: hechos los tres, cada uno con su alcance y sus contrastes.**

| Pendiente (CI9-47) | Estado |
|---|---|
| CB y CE en la red | **Hecho**: x a ≤ 0,005 % y f a ≤ 3·10⁻⁶ de ngspice en el montaje del squegging (§1) |
| Solo Colpitts | **Hecho para el Hartley**: x a 0,003 % y f a 0,002 % de ngspice, donde la descriptiva falla un 0,8–6 % (§2). El cristal (Pierce) sigue fuera |
| Squegging con la descriptiva | **Hecho** (`modelo="balance"`): el pliegue con RE = 400 Ω, a −0,14 % de ngspice (la descriptiva, +2,5 %). El umbral con RE = 600 Ω cae en la horquilla medida (§3) |

Linux, Python 3.13, ngspice 42. Todo local, **no es CI**.

## 1. CB y CE en la red del balance

`_circuito_hb`: la red del dominio, más CB en serie con L (Colpitts) y el
emisor como nudo con CE (∥ RE) a masa. Los parásitos van referidos al emisor,
RB va de la base a masa, y ic e ib se inyectan hacia el emisor
(vbe = vb − ve). El solucionador pasa a ser un **Newton global** sobre
(x, ω, V2…V_N), con jacobiano por diferencias y paso amortiguado, en el núcleo
reutilizable `_NucleoBalance`.

Comprobaciones nuevas:

- truncación: con 4 armónicos más, x y f cambian < 10⁻⁴; si no, sale «no»;
- con un armónico, el par dominante de la red lineal (polos del MNA) con
  gm = G cae sobre jω, para cualquier CB/CE (otro camino que el Newton);
- sin CB ni CE, coincide con la descriptiva a 10⁻²⁰.

| ngspice (fuente de corriente) | x: balance | x: descriptiva | f: balance |
|---|---|---|---|
| 0,30 mA, CB 10 µF, CE 0,3 µF | +0,004 % | +0,17 % | 10⁻⁶ |
| 0,55 mA, CB 10 µF, CE 0,3 µF | +0,005 % | +0,23 % | 5·10⁻⁷ |
| 0,55 mA, CB 100 nF, CE 0,3 µF (el montaje del squegging) | +0,0014 % | — | 3·10⁻⁶ |

## 2. Hartley

La misma función acepta el Hartley: L2 de la base a la toma, L1 del colector
a la toma con M en T, y C de base a colector. Sin CB, porque la base va a la
toma por L2; se rechaza si se da. Los armónicos son fuertes (h2 ≈ 5 %,
h3 ≈ 3 %) y el punto fijo de la versión anterior no convergía: de ahí el
Newton global. Con 4 armónicos la truncación falla cerrada; con 12 pasa
(Δx = 5·10⁻⁷).

**Contra ngspice.** Hartley de la ola 37 (10 µH, 5 µH, M 2 µH, 1 nF,
R 1 kΩ, 0,1 mA) con VCC = 30 V para que el colector no sature:

| CE | ngspice | x: balance | x: descriptiva | f: balance |
|---|---|---|---|---|
| 10 nF | squegging (no hay régimen) | — | — | — |
| 3 nF | régimen | −0,003 % | −0,78 % | −0,002 % |
| 1 nF | régimen | −0,002 % | −6,07 % | −0,002 % |
| 300 pF | no arranca | — | — | — |

El squegging del Hartley (el criterio de estabilidad de la amplitud) **no**
está modelado: `estabilidad_amplitud` sigue siendo solo para el Colpitts.

## 3. Squegging con el balance armónico

`estabilidad_amplitud(..., modelo="balance", armonicos=6, puntos=128)`. El
promediado sustituye las piezas de la función descriptiva:

| Pieza | Descriptiva | Balance |
|---|---|---|
| amplitud de régimen | x de G(x) = gm_crít | x del balance (portadora con CB; emisor a masa de señal) |
| ganancia | (I/VT)·g(x), g = 2I1/(xI0) | (I/VT)·γ(x, I), γ = Ic1·VT/(I·V1) complejo (los armónicos a x fija dependen de I) |
| rectificación | ∂I/∂x = I·I1/I0 | I = Is·e^{vdc/VT}·K(x, I), K = ⟨e^{vbe_ac/VT}⟩, con ∂lnK/∂x y ∂lnK/∂I |
| envolvente | δx′ = σ′·x·δG (G real) | δx′/x = Re(S·δG), S = dp/dG = −H/(G·H′) en el cruce |

CE no entra en la portadora del squegging: es la variable del barrido, y su
efecto ahí (+0,014 % en G, CI9-46) lo acota el supuesto comprobado
1/(ωCE) ≤ re/10. Si entrara, el umbral dependería del CE de la llamada (se
vio: 0,08 %).

**Comprobaciones internas:**

- el régimen cierra (|G·H − 1| ≈ 10⁻⁴⁸);
- S no depende del paso;
- con un armónico y la portadora sin CB es la descriptiva: CE_crít igual a
  1,6·10⁻¹⁶;
- la forma cerrada sin CB se generaliza a CE = (c_v/α + 1/RE)/(a_x·c_x + b_x);
  con la descriptiva es la del CI9-43.

**Contra ngspice:**

| Prueba | ngspice | Descriptiva | Balance |
|---|---|---|---|
| Pliegue con RE = 400 Ω (mínimo de VEE(I), medida limpia) | 0,54493 mA | 0,55851 (+2,49 %) | **0,54418 (−0,14 %)** |
| Umbral con RE = 600 Ω, I = 0,5145 mA (en unidades del umbral descriptivo) | converge a 0,980, no a 0,985 | 1,000 | 0,9929 |
| Otros cuatro puntos del CI9-43 (horquillas de ±25 %) | dentro | dentro | 0,996–0,997 × la descriptiva |

En el umbral con RE = 600 Ω el balance reduce el error a la mitad, de
+1,5…2,0 % a +0,8…1,3 %. **Esa horquilla se mide desde el arranque**, con
una sobreoscilación de hasta 3 veces la amplitud de régimen: es la frontera
de la cuenca y no el umbral lineal (si la bifurcación es subcrítica, el
umbral lineal queda por encima). Se intentó medir la tasa lineal de la
envolvente para extrapolar el umbral; las tasas no salieron monótonas y no se
usan.

**Mutaciones** (pliegue con RE = 400 Ω, banda ±0,5 %):

| Mutación | Pliegue | ¿Detectada? |
|---|---|---|
| sin la parte imaginaria de S·A | +3,26 % | sí |
| b_x sin la parte imaginaria | −2,35 % | sí |
| sin ∂lnK/∂I | −0,07 % | **no**: aquí ese término es despreciable |

## 4. Pruebas y comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" -q -s -n 4 tests/test_circuits_ci9_balance_armonico.py` | **11 passed** (Colpitts con y sin CB/CE, Hartley, dominio, truncación) |
| `python -m pytest -o addopts="" -q -s -n 3 tests/test_circuits_ci9_squegging_balance.py` | **9 passed** |
| regresión: squegging (con ngspice), osciladores, ola 37, matriz | **149 passed** + matriz regenerada (§5) |

## 5. Regresión

`python -m pytest -o addopts="" -q -n 4 tests/test_circuits_ci9_cierre_squegging_ngspice.py
tests/test_circuits_ci9_cierre_squegging.py tests/test_circuits_matriz_trazable.py <osciladores> <ola 37>`
(con ngspice 42): **149 passed, 1 failed** (22 min 54 s). El fallo era la matriz
trazable sin regenerar (los ficheros de prueba nuevos añaden enlaces). Regenerada
(fila CI-AN-41): `tests/test_circuits_matriz_trazable.py` **10 passed**. Las pruebas
del modo descriptivo y de squegging contra ngspice no cambian.

## 6. Lo que no se ha probado

- El umbral lineal exacto del squegging en ngspice (solo horquillas desde el arranque).
- El squegging del Hartley y el balance del cristal (Pierce).
- La mutación de ∂lnK/∂I (no se detecta en los puntos probados).
- CI.
