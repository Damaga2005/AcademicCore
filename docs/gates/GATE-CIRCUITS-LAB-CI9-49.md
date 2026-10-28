# Gate: CI-9 — squegging del Hartley, balance del Pierce y umbral lineal en ngspice

Fecha: 2026-10-27 · Rama: `claude/ci9-vista-no-verificados`. Cierra el §6 del
CI9-48. Linux, Python 3.13, ngspice 42. Todo local, **no es CI**.

| Pendiente (CI9-48 §6) | Estado |
|---|---|
| Umbral lineal exacto del squegging en ngspice | **Medido** (polo de la envolvente tras una rampa de CE): Colpitts con fuente y con RE = 600 Ω (§1) |
| Squegging del Hartley | **Hecho** en modo balance: +0,4 % del umbral lineal de ngspice; la descriptiva falla cerrada (§2) |
| Balance armónico del cristal (Pierce) | **Hecho** (Pierce con BJT): x a −0,001 % y f a 1·10⁻⁸ de ngspice (§3) |
| Mutación de ∂lnK/∂I | sigue sin detectarse (el término mueve un 0,07 %) |

## 0. Cambio de modelo: CE en la portadora

En `modelo="balance"` la portadora (x, γ, K, S) se resuelve ahora con el CE
(∥ RE) **de cada punto**: la bisección usa las piezas del CE de la llamada y
una secante sobre máx Re(λ)(CE), con la portadora de cada CE, da el umbral.
Comprobación: la estabilidad cambia en CE_crít ± 10⁻⁶ con la portadora de
esos puntos; el umbral no depende del CE de la llamada (< 10⁻⁹). Sustituye
al supuesto 1/(ωCE) ≤ re/10 del CI9-48 (que el Hartley no cumple con margen:
ahí CE mueve la amplitud un ~1 %). La validez del primer armónico de la
descriptiva se sustituye por las comprobaciones de `amplitud_balance_armonico`
con ese CE (truncación incluida). Efecto en el Colpitts: el pliegue con
RE = 400 Ω pasa de −0,14 % a **+0,017 %** de ngspice (0,545021 frente a
0,544929 mA); RE = 600 Ω: balance/descriptiva 0,9929 → 0,9931.

## 1. Umbral lineal en ngspice

Desde el arranque solo se mide la frontera de la cuenca (sobreoscilación de
hasta 3×). Método (`tests/circuits_umbral_lineal_ngspice.py`): CE = CE0 real +
multiplicador de capacidad `k(t)·CU` (`EY`, `VS`, `BK`), con k subiendo
despacio desde un CE estable; envolvente ciclo a ciclo (primer armónico en
ventanas de un periodo); ajuste de c + A·e^{σt}·cos(Ωt + φ). El umbral es el
cruce de σ por cero entre dos CE.

Validación del método: CE = 0,45 µF real frente al multiplicador: σ −784,9 /
−785,25 1/s, 2022,88 / 2023,08 Hz.

| Caso | σ en ngspice | Umbral ngspice | Balance | Descriptiva |
|---|---|---|---|---|
| Colpitts, I = 1 mA | −85,15 (0,47 µF), +78,03 (0,475 µF) | 0,47261 µF | **−0,029 %** | +0,426 % |
| Colpitts, RE = 600 Ω, I = 0,51525 mA | −6,58 (0,60 µF), +149,1 (0,61 µF) | 0,60042 µF | **−0,005 %** | +0,689 % |

Envolvente a 0,47 µF: ngspice −85,15 1/s y 1997,5 Hz; balance −83,73 1/s y
1991,7 Hz. Exploración (no en pruebas): con RE = 600 Ω, a 0,59/0,61 µF
ngspice da −167/+149 1/s, el balance −171/+145 y la descriptiva −233/+79.

**Subcrítico con RE = 600 Ω**: a 0,988 × la descriptiva (por debajo del
umbral lineal) el régimen es estable desde la rampa (σ < 0) y el arranque da
ráfagas: coexisten. Por eso la horquilla del arranque del CI9-48
(0,980–0,985) quedaba por debajo.

## 2. Squegging del Hartley

En banda base L1 y L2 fijan la base y el colector a la toma: dos estados
(ve, x) y forma cerrada (comprobada con las piezas de CE_crít). CB se rechaza.
Hartley de la ola 37 (VCC 30 V, 0,1 mA): la descriptiva falla cerrada
(armónicos en la base 7,5 % > 5 %) y daría 7,739 nF.

| | ngspice | Balance (12 armónicos) | Descriptiva |
|---|---|---|---|
| Umbral lineal | 8,595 nF (σ entre 8,5 y 8,6 nF) | 8,631 nF (**+0,415 %**) | 7,739 nF (−9,96 %) |
| Envolvente a 8,3 nF | −7252 1/s, 42 690 Hz | −8233 1/s, 42 929 Hz | (squegging) |
| Desde el arranque | 8 nF converge, 9 nF squegging | — | — |

Las tasas del balance quedan ~900 1/s por debajo de las de ngspice (8,0–8,6 nF);
no se ha aislado la causa (envolvente 27 veces más lenta que la portadora: el
promediado es de primer orden).

## 3. Balance armónico del Pierce

`amplitud_balance_armonico(..., cristal=(C1, C2, Rs))`: resonador (C0 ∥
Ls–Rs–Cs) de la base al colector, C1 en la base, C2 en el colector, R en el
colector. La descriptiva de partida sale de una bisección sobre los polos de
la red lineal (G con rπ = β/G); con un armónico y sin CE el Newton la
reproduce a 10⁻²⁰. Sin CB; falla cerrado si no arranca.

Cristal de prueba: Ls 25 mH, Cs 1 pF, C0 5 pF, Rs 160 Ω (Q ≈ 990);
C1 = C2 = 100 pF, R 2 kΩ, RB 1 MΩ, I 40 µA, CE 10 nF. ngspice con 800 y 1600
puntos por ciclo y Richardson (error del paso ∝ h²; corrección 1,3·10⁻⁶):

| | Balance | Descriptiva |
|---|---|---|
| x | **−0,0013 %** | −4,22 % |
| f | **+1,0·10⁻⁸** | +1,6·10⁻⁴ |

El squegging del Pierce no está modelado.

## 4. Mutaciones

| Mutación | Detectada por |
|---|---|
| portadora sin CE (como el CI9-48) | ngspice: Hartley +5,3 % |
| secante con las piezas fijas | comprobaciones internas (ngspice no: +0,25 %) |
| C1 y C2 del Pierce cambiadas (×1,2) | ngspice: x +24 % |
| sin C0 en el Pierce | dominio y ngspice: x −7 % |

## 5. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" -q -n 4 tests/test_circuits_ci9_cierre_squegging.py tests/test_circuits_ci9_squegging_balance.py tests/test_circuits_ci9_balance_armonico.py -m "not external"` | **30 passed** |
| regresión con ngspice: `-n 4` sobre squegging_balance, balance_armonico, umbral_lineal_ngspice, squegging_hartley, cierre_squegging(_ngspice), ola37 (×2) y osciladores (×4) | **171 passed** (24 min 41 s) |
| las externas nuevas en serie con `-s` (números de §1–§3) | **13 passed** |
| `python tests/circuits_matriz_logica.py --write`; `tests/test_circuits_matriz_trazable.py` | matriz regenerada (CI-AN-41); **10 passed** |

## 6. Lo que no se ha probado

Cerrados en el CI9-50 (`GATE-CIRCUITS-LAB-CI9-50.md`), con lo que allí queda sin probar.

- El squegging del Pierce.
- La causa del desfase de ~900 1/s en las tasas del Hartley.
- La mutación de ∂lnK/∂I.
- El umbral lineal fuera de los tres circuitos medidos.
- CI (no hay PR); la suite completa no se ha vuelto a pasar.
