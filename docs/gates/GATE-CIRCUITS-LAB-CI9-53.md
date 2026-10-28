# Gate: CI-9 — cargas de Gummel–Poon, rb(ib), rbb en el promediado, rbb pequeña, más circuitos y cotas rigurosas

Fecha: 2026-10-28 · Rama: `claude/ci9-53-pendientes-ci9-52`. Sigue al CI9-52
(§5, «Lo que no se ha probado»). Linux, Python 3.13, ngspice 42. Todo
local, **no es CI** (§8).

| Pendiente (CI9-52 §5) | Estado |
|---|---|
| Capacidades de unión que dependen de la tensión (CJE, CJC) y carga de difusión (TF) | **Hecho** en un motor nuevo por puertas (`osciladores_rf_gp`): balance y Floquet. Contra ngspice con el `.model` nativo: amplitud a 3·10⁻⁶ y f a 1,5·10⁻⁶ (1600 ppc); umbral a **+0,003 %** (100 ppc) y −0,0095 % (400 ppc), en **un** circuito (§3) |
| rbb que depende de la corriente (IRB, RBM) | **Hecho** en el mismo motor (Gummel–Poon con `qb = 1`); contrastado junto con las cargas (§3) |
| rbb en el promediado (`descriptiva`, `balance`) | **Hecho**: descriptiva con rbb (eliminación y bisección) y banda base con `δI/(1 + c_v·rbb/β)`. Colpitts β = 1e5: descriptiva −0,39 %, balance −0,085 % de ngspice. Con β = 100 el factor de banda base se nota: balance −0,068 %, sin él −0,305 % (§2) |
| rbb ≲ 0,1 Ω falla cerrado en la comprobación de polos | **Hecho**: Aberth desde el polígono de Newton cuando Durand-Kerner no converge; supernudo antes de pasar el MNA a coma flotante en el espectro. Balance comprobado hasta 1e-12 Ω y Floquet del Pierce hasta 1e-6 Ω (§1) |
| Umbral fuera de los 11 circuitos medidos | **Parcial**: familia de 9 circuitos muestreados (6 Colpitts, 3 Pierce); 6 medidos: 5 a ≤ 0,024 % y 1 a −0,10 % (sin explicar); 3 sin medida (§4). Fuera de esos, sin medir |
| Cotas rigurosas del espectro | **Hecho** para la matriz de Hill **guardada** del Floquet con parásitos constantes (`cotas_espectro`, aritmética de bolas en Decimal): grado certificado y discos de Gerschgorin–Weierstrass. **No** para el motor GP, ni cotas de la truncación o de la órbita (§5) |
| CI | No ejecutado (§8) |

## 1. rbb pequeña

**Causa.** Con rbb = 0,1 Ω (Cπ 20 pF) el polo `−1/(rbb·Cπ)` ≈ −4,6·10¹¹ 1/s
deja las raíces de `det(G + sC)` (en `u = s/ω`) entre 2·10⁻⁴ y 4·10⁴: 8
órdenes de magnitud. Durand-Kerner arranca desde una circunferencia y se
queda sin pasos (`MnaS.polos` y el polinomio de cruce de la eliminación).

**Arreglo** (`filtros_mna_s._aberth_poligono`): si DK no converge, Aberth en
Decimal con el arranque de Bini: por cada lado del casco convexo superior de
`(i, log|aᵢ|)`, `j − i` puntos en la circunferencia de radio
`(|aᵢ|/|aⱼ|)^{1/(j−i)}`. Puerta: error hacia atrás componente a componente
`|p(z)|/Σ|aᵢ||z|^i ≤ 1e-30` en cada raíz, o `None` (falla cerrado). El camino
de DK no cambia cuando converge.

**Espectro de Floquet** (`_Floquet._mna_flotante`): con 1/rbb ≫ s·C la LU en
coma flotante mezclaba 1/rbb con la fila y la columna de `b`: con 1e-3 Ω
Aberth no convergía y con 1e-9 Ω el cociente de completitud era 2,8·10⁻⁴.
Ahora, en Decimal y antes de pasar a coma flotante, el supernudo: fila
`b ← b + bi` y `vbi = vb + d` (congruencia `Tᵀ·A·T` con `det T = 1`; no
cambia `det A` ni `H`). Cociente ~7·10⁻¹³ de 200 Ω a 1e-9 Ω con la
tolerancia de paso de siempre (1e-11·ω).

Evidencia (`test_circuits_ci9_53_rbb.py`):

- raíces conocidas de 1e-6 a 1e12 (1e-25) y `mpmath.polyroots` en el
  polinomio del caso que fallaba (DK no converge, Aberth sí: 1e-20);
- polos de `MnaS` con rbb = 1e-3 Ω frente al QZ de scipy de `(G, C)`;
- balance con rbb = 0,1, 1e-6, 1e-9 y 1e-12 Ω: todas las filas; el
  desplazamiento de x y f es lineal (razón 10⁻³ a 10⁻⁵ y 10⁻⁴) y con 1e-12 Ω
  queda en 1e-17;
- espectro del Pierce con rbb = 1e-3, 1e-6 y 1e-9 Ω: converge, cociente
  < 1e-11; el supernudo no cambia `H` (1e-12);
- Floquet completo del Pierce con rbb = 0,01, 1e-6 Ω: todas las filas;
  umbral 42,1047 nF (el de sin rbb).

## 2. rbb en la descriptiva y en el promediado

- `amplitud_estabilizada(..., r_bb=)` (Colpitts y Hartley): la red es la de
  `_circuito_hb` (rπ = β/G en la base interna, RB en la exterior). `det` es
  afín en `gm` (la fuente y rπ son un único cambio de rango uno controlado
  por `vbe` interna), así que el primer cruce de la eliminación ya es el
  punto fijo `G = gm_crít(rπ(G))`; segundo camino, la bisección del par
  dominante (fila). Con un armónico sin CB ni CE, el balance con rbb vuelve a
  exigir ser la descriptiva (fila restaurada): 10⁻³⁴.
- `_descriptiva_cristal(..., rbb=)` para el Pierce.
- `estabilidad_amplitud(..., modelo="descriptiva" | "balance", r_bb=)`: σ' con
  la red con rbb; portadora del balance con rbb; en banda base la corriente
  de base δI/β pasa por rbb: `δI = (c_v·(δvb − δve) + c_x·δx)/(1 + c_v·rbb/β)`.
  Fila nueva: `|λ|·rbb·(Cπ + Cμ) ≤ 1e-2` (Cπ y Cμ detrás de rbb, rápidos).
- Floquet con rbb: las semillas, la semilla del umbral y las filas de la
  portadora salen ya del promediado con rbb.

| Colpitts 1 mA, rbb 100 Ω, Cπ 20 pF, Cμ 2 pF | umbral | frente a ngspice |
|---|---|---|
| ngspice (CI9-52, 100 ppc) | 0,477769 µF | |
| descriptiva con rbb | 0,475893 µF | −0,39 % |
| balance con rbb (12 armónicos) | 0,477364 µF | −0,085 % |
| Floquet con rbb (CI9-52) | 0,477632 µF | −0,03 % |

Con β = 1e5 el factor de banda base es `1 + 4·10⁻⁵`: ninguna prueba lo ve.
Con **β = 100** (ngspice: RB = 100 Ω del modelo, CJE = 20 pF y CJC = 2 pF con
MJ = 0, que en ngspice son constantes): umbral 0,509856 µF. Balance con el
factor 0,509509 µF (−0,068 %), **sin el factor** (mutante) 0,508299 µF
(−0,305 %); descriptiva 0,497024 µF (−2,5 %; sin el factor −2,7 %). Floquet
con rbb y β = 100 da 0,509717 µF (−0,027 %) pero **falla cerrado** en dos
filas (un exponente que sigue al polo rápido del promediado, −1,1·10⁶ 1/s,
se va lejos de su semilla); el balance con β = 100 falla cerrado en «polos
lentos» (1,13·10⁶ frente a ω/10 = 1,12·10⁶). Ese umbral es informativo.

El Pierce con Cπ y Cμ y modelo «balance» ya fallaba cerrado sin rbb (polo
rápido del colector, CI9-50 §3): con rbb igual.

## 3. Gummel–Poon: cargas de unión, TF y rb(ib)

`osciladores_rf_gp` (`ModeloGP`, `balance_gummel_poon`, `floquet_gummel_poon`):
el transistor es una multipuerta entre `b`, `c` y `e` con `vbe` y `vbc`
internas; la red exterior da `Z(s)` (3 inyecciones → 2 tensiones). Cargas y
`R(ib)` como las carga ngspice (`bjtload.c`), `qb = 1`; continua de `vbc`
interna `−VCB − ⟨v_bb⟩` (`VCB` dato del punto de trabajo). Floquet por
puertas: `det(I − M(λ))` con las Toeplitz de `g`, `g/β`, `C_be(t)`,
`C_bc(t)`, `R(t)` y `(R + i_rb·R')·g/β`.

**Defecto encontrado y corregido.** La primera versión hacía `Tr·Tgb` para la
parte de `ib` de `δv_bb`, mientras el balance multiplica `R(t)` por la `ib(t)`
completa: la matriz de Hill no era el jacobiano del balance truncado y el
modo de fase salía en λ = −1,91 1/s (debe ser ~0). Con la Toeplitz del
producto, 1,2·10⁻⁵ 1/s (10⁻¹²·ω).

**Aliasing.** `Q_j(v)` es solo C² en `FC·VJ` (la extensión lineal de SPICE)
y `R(ib) ∝ √ib`: el espectro decae algebraicamente. Con x ≈ 17 la `vbe`
interna baja de `FC·VJE` = 0,375 V en parte del ciclo; con 6 armónicos la
truncación es 4,4·10⁻⁴ (falla cerrado), con 12, 1,7·10⁻⁶. El aliasing se
exige ≤ 1e-8 (residuo con el doble de puntos), no el suelo de 50 cifras.

Circuito: Colpitts del squegging (L 10 µH, C1 1 nF, C2 4 nF, R 1 kΩ, CB
100 nF, RB 1 kΩ), 1 mA, β = 100; `IS` 1e-15, `TF` 0,4 ns, `CJE` 20 pF, `CJC`
8 pF (VJ 0,75, MJ 0,33, FC 0,5), `RB` 100 Ω, `RBM` 10 Ω, `IRB` 0,1 mA;
`VCB` = 14,01 V. ngspice con el mismo `.model` (fuente del emisor `I·(1 + 1/β)`).

| CE = 0,2 µF (régimen) | \|V1\| b–e exterior | f |
|---|---|---|
| ngspice 100 / 400 / 1600 ppc | 0,451800 / 0,451942 / 0,451960 V | 1 777 726,5 / 773,4 / 806,1 Hz |
| balance GP (12 armónicos) | 0,451961 V (+3,4·10⁻⁶) | 1 777 808,8 Hz (+1,5·10⁻⁶) |
| equivalente lineal del punto Q (Cπ 48,1 pF, Cμ 2,99 pF, rbb 85,8 Ω) | | 1 777 959,5 Hz (+8,5·10⁻⁵) |

| Umbral lineal del squegging | CE | frente a ngspice |
|---|---|---|
| ngspice 100 ppc (σ −116,3 / +117,0 1/s en 0,50135 / 0,51148 µF) | 0,506401 µF | |
| ngspice 400 ppc (σ −117,4 / +115,1 1/s) | 0,506465 µF | |
| **Floquet GP** (12 armónicos; todas las filas; 17 min) | 0,506417 µF | **+0,003 %** (100 ppc), **−0,0095 %** (400 ppc) |
| promediado con el equivalente lineal (la semilla) | 0,512875 µF | +1,28 % |

Pruebas (`test_circuits_ci9_53_gp.py`, `test_circuits_ci9_53_ngspice.py`):

- **reducción**: con solo Cπ, Cμ y rbb constantes, la órbita del motor por
  puertas es la de `amplitud_balance_armonico` (otra formulación: los
  parásitos dentro de la red) a 10⁻⁴⁹ en el Colpitts y el Pierce, y los
  exponentes de Floquet los de `_Floquet` a 10⁻⁴⁵; espectro del mismo grado;
- carga de unión frente a la integral de su capacidad (`mpmath.quad`),
  `C = dq/dv` por diferencias, continuidad en `FC·VJ`; `R(ib)` en sus
  límites (RB y → RBM), monótona, y frente a la fórmula de ngspice con sus
  constantes redondeadas (14,59025 y 2,4317): ≤ 2,3·10⁻⁵;
- entradas inválidas (CJE sin IS, CJC sin VCB, RBM > RB, MJ ≥ 1, FC ≥ 1);
- **mutaciones** frente a ngspice: sin TF·ic (8·10⁻⁴, 1,3·10⁻³), R(ic)
  (1,1·10⁻³, 1,7·10⁻³), exponente de la unión (−4,7·10⁻², −2,8·10⁻²), +VCB
  en la continua (jacobiano singular: falla cerrado) — 4/4. **No detectada**:
  la continua de vbc sin ⟨v_bb⟩ (⟨v_bb⟩ ≈ 0,6 mV frente a 14 V mueve Cjc
  ~10⁻⁵; casi equivalente en este circuito). `-gp.vcb → gp.vcb` en `formas`
  es código muerto con RB y CJC (la continua es incógnita).

## 4. Umbral en más circuitos

Familia muestreada (`random.Random(53)`): Colpitts con L, C1, C2, I y R
multiplicados por `2^U(−1,1)`, `2^U(−0,7,0,7)`, `2^U(−0,5,0,5)`,
`2^U(−1,1)`, `2^U(−0,5,0,5)`; Pierce con C1, C2 e I por `2^U(−0,6,0,6)`.
Floquet del dominio (6 armónicos; 10 o 12 si falla cerrado) y umbral lineal
de ngspice (100 ppc) entre CE·(1 ± 1 %); se exige residuo del ajuste < 0,05.

| nº | Circuito | Armónicos | Floquet | ngspice | Error |
|---|---|---|---|---|---|
| 0 | Colpitts L 11,76 µH, C1 1,46 nF, C2 3,881 nF, 1,341 mA, R 1354 Ω | 12 | inestable a 0,47 µF; sin umbral en el barrido | aborta («timestep too small») | **sin medida** |
| 1 | Colpitts 10,29 µH, 1,255 nF, 4,685 nF, 1,643 mA, 725,4 Ω | 6 | 0,515333 µF | 0,515456 µF | −0,024 % |
| 2 | Colpitts 6,323 µH, 1,62 nF, 4,746 nF, 0,718 mA, 1183 Ω | 6 | 55,94 nF (modo real) | residuo del ajuste 0,999 | **sin medida** |
| 3 | Colpitts 6,322 µH, 0,8732 nF, 3,839 nF, 0,6866 mA, 778,2 Ω | 6 (10: 10⁻⁶) | 0,640949 µF | 0,641642 (100 ppc), 0,641617 (400 ppc) µF | **−0,108 % / −0,104 %** |
| 4 | Colpitts 10,11 µH, 1,153 nF, 3,527 nF, 1,249 mA, 1397 Ω | 12 | 31,85 nF (modo real) | residuo ~1 | **sin medida** |
| 5 | Colpitts 5,397 µH, 0,8064 nF, 3,012 nF, 1,279 mA, 941,2 Ω | 10 | 0,445211 µF | 0,445169 µF | +0,009 % |
| 6 | Pierce C1 95,09 pF, C2 81,03 pF, 50,37 µA | 6 | 35,9410 nF | 35,9495 nF | −0,024 % |
| 7 | Pierce 124,0 pF, 95,72 pF, 52,41 µA | 6 | 45,6203 nF | 45,6315 nF | −0,024 % |
| 8 | Pierce 79,96 pF, 87,85 pF, 58,53 µA | 10 | 26,0916 nF | 26,0977 nF | −0,023 % |

**6 de 9 medidos**: 5 a ≤ 0,024 %; el nº 3 a −0,10 %, **sin explicar**. No
es la truncación (10 armónicos: 10⁻⁶) ni el paso de ngspice (400 ppc:
−3,9·10⁻⁵). Con una ventana 2,5 veces más larga (40 000 ciclos), σ = −55,2,
−4,2 y +41,4 1/s en CE·(0,99; 1; 1,01): el umbral cuadrático de ngspice queda
a +0,086 % del de Floquet; la frecuencia de la envolvente de ngspice es
~1208 Hz y la del modo que sigue el dominio 1373 Hz (12 %), lo que apunta a
que el ajuste de una sola sinusoide amortiguada no aísla ese modo (sin
comprobar). **3 sin medida**: el método (rampa de CE y ajuste de la
envolvente) no vale cuando manda un modo real rápido (~10⁴ 1/s: tras la rampa
ya decayó) y en el nº 0 ngspice aborta. La prueba externa exige ≤ 2·10⁻³ (por
el nº 3) en los 6 medidos.

## 5. Cotas rigurosas del espectro

`cotas_espectro.cotas_espectro(fl, raices)` y
`estabilidad_amplitud(..., modelo="floquet", cotas_rigurosas=True)`:

1. **Bolas** complejas `(re, im, radio)` en Decimal a 60 cifras: cada
   operación redondea correctamente y su error se acota con `u = 10^{1−p}`;
   los radios se redondean hacia +∞ y los denominadores hacia −∞; los signos
   y valores absolutos con `copy_negate`/`copy_abs` (exactos).
2. **Grado**: `P = det(𝒢 + λ𝒞)`, `grado ≤ (2K + 1)·rango(C)` (rango exacto
   en fracciones); el coeficiente de `λ^N` por diferencias divididas en
   `N + 1` nodos exactos; si su bola excluye el cero, el grado es `N`.
3. **Inclusión**: `Wᵢ = P(zᵢ)/(c_N·Π(zᵢ − zⱼ))`; discos de centro `zᵢ − Wᵢ`
   y radio `(N − 1)·|Wᵢ|` (Gerschgorin sobre `diag(z) − W·1ᵀ`); una
   componente conexa de `k` discos tiene `k` ceros. Las componentes se unen
   con restas exactas y redondeo dirigido (unir de más es conservador).

Filas nuevas (con `cotas_rigurosas=True`; si fallan, `estable = None`):
grado certificado y discos; en la banda central el modo de fase es una
componente de un cero y las demás quedan enteras en Re < 0 o en Re > 0; los
ceros con Re > 0 encerrados son tantos como los inestables de la decisión.

Pierce 40 µA (C1 = C2 = 100 pF): N = 65 certificado; radios entre 10⁻¹⁴·ω y
5·10⁻¹²·ω; 4 s. A 43 nF: 2 ceros inestables (2060,558 ± 19 030j 1/s, radio
~10⁻⁵), el modo de fase en un disco de radio 4,8·10⁻⁶ y 2 estables; a 36 nF,
0 inestables. Umbral 37,5208 nF (el del CI9-50).

**Defecto encontrado por las pruebas.** La primera versión usaba `-x` y
`abs(x)` de Decimal, que redondean al contexto activo (28 o 50 cifras), no al
de 60: a 60 cifras un determinante quedaba fuera de su bola por ~10⁻²⁷. La
prueba con fracciones exactas lo detectó; corregido.

Pruebas (`test_circuits_ci9_53_cotas.py`): el valor exacto (fracciones) cae
en la bola en sumas, productos, inversas, Horner de grado 40 y
determinantes de hasta 7×7, a 8 y a 60 cifras; dos mutaciones del redondeo
detectadas con entradas exactas; los ceros del Newton en Decimal (otro
método) dentro de sus discos y el QZ de scipy en la unión (±1e-8·ω, coma
flotante); una aproximación desplazada 3·10⁻⁴·ω da un disco 100 veces mayor
que sigue conteniendo el cero; falla cerrado con aproximaciones repetidas o
de menos; integrado en `estabilidad_amplitud`.

**Qué es riguroso y qué no.** Los ceros de `P` para las matrices **tal como
están guardadas** (G, C, q, r, 1/β, los gₙ de la órbita y ω, tomados como
exactos). No: la truncación a K armónicos, el error de la órbita, el
redondeo al guardar 1/R o gₙ, ni el motor GP (su `P` tiene otra estructura).

**Límite de la completitud en coma flotante (encontrado aquí).** El cociente
`P/Π(λ − zᵢ)` (CI9-51) no ve raíces espurias **lejanas**: con `MnaS.polos`
fuera de `con_precision` salían dos polos en ±5·10¹⁹ y el espectro GP
«completo» tenía grado 104 en vez de 78 con el cociente a 1,8·10⁻¹². Las
cotas rigurosas sí lo detectan (exigen `N = (2K + 1)·rango(C)`). Las entradas
públicas corren a 50 cifras; `_polos_equivalente` fija la suya.

## 6. Lo que no se ha probado

- Gummel–Poon: TR y la carga inversa, Early y alta inyección en `qb`
  (VAF, IKF), XTF/VTF/ITF, PTF, XCJC < 1, sustrato, temperatura ≠ TNOM, GMIN.
  Contraste con ngspice en **un** circuito (Colpitts, β = 100); Hartley y
  Pierce con GP: no medidos.
- Cotas rigurosas: solo el Floquet con parásitos constantes; ni el GP, ni la
  truncación ni la órbita.
- Umbral: fuera de los circuitos del §4 y de los 11 anteriores, sin medir.
- rbb con β = 100: Floquet y balance fallan cerrado en ese circuito (§2).
- CI (§8).

## 7. Mutaciones

| Mutación | Detectada por |
|---|---|
| sin el factor `1/(1 + c_v·rbb/β)` | ngspice con β = 100 (balance −0,305 % frente a −0,068 %; descriptiva también más lejos) |
| sin el término de redondeo del producto en bolas | valor exacto fuera de la bola |
| sin el término de redondeo de la suma en bolas | valor exacto fuera de la bola |
| GP: sin TF·ic, R(ic), exponente de la unión, +VCB | ngspice (4/4) |
| GP: continua de vbc sin ⟨v_bb⟩ | **no** (casi equivalente aquí) |

## 8. Comandos

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q tests/test_circuits_ci9_53_cotas.py` | **16 passed** (3 min 24 s) |
| `… -q tests/test_circuits_ci9_53_gp.py tests/test_circuits_ci9_53_rbb.py -k "not promediado_del_balance"` | 24 passed y 2 fallos (el grado del espectro GP fuera de `con_precision` y la cota de `R(ib)` frente a las constantes de ngspice); corregidos y repetidos: **2 passed** |
| `… -q tests/test_circuits_ci9_53_gp.py::test_floquet_gp_colpitts_umbral tests/test_circuits_ci9_53_rbb.py::test_promediado_del_balance_con_rbb_colpitts` (lentas) | **2 passed** (24 min) |
| `… -q -n 2 -m "not external"` sobre 13 ficheros de osciladores y filtros que usan `MnaS` (`_balance_armonico`, `_cierre_squegging`, `_floquet`, `_floquet_espectro`, `_mutaciones_floquet`, `_ola37_osciladores_reales`, `_squegging_balance`, `_squegging_hartley`, `_floquet_rbb`, `_osciladores_rf`, `_filtros_reales`, `_filtros_ota_gic`, `_cierre_grado32`) | **226 passed** (30 min 26 s) |
| `… -q -n 3 -rP` sobre `test_circuits_ci9_53_ngspice.py` y las externas de osciladores (`_floquet_rbb_ngspice`, `_floquet_ngspice`, `_cierre_squegging_ngspice`, `_ola37_ngspice`, `_umbral_lineal_ngspice`), ngspice 42 | **44 passed** (1 h 7 min 44 s); números de §2–§4 |
| suite completa `QT_QPA_PLATFORM=offscreen python -m pytest -m "not external" -qq -n 4` | **15 561 passed, 35 skipped, 1 xfailed, 3 failed** (recuento de la salida `-qq`). Fallos: `test_circuits_matriz_trazable` (la matriz no estaba regenerada tras añadir pruebas: regenerada, **10 passed**) y los 2 del CI9-51/52 en `test_circuits_ci9_lab_no_verificados_oraculos.py` (`pytest.approx` con `Fraction`, pytest 9.2.0), que también fallan en `main` |
| `python tests/circuits_matriz_logica.py --write` | matriz regenerada (CI-AN-41) |

Durante la regresión de osciladores se hizo un `git stash` momentáneo (~1 s)
con las pruebas en marcha; las de mutación leen el fuente del disco. Esa
tanda pasó entera y la suite completa posterior la repite.

CI de GitHub: **no ejecutado**.
