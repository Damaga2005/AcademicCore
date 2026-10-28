# Gate: CI-9 — exponentes de Floquet, squegging del Pierce y umbral lineal en 9 circuitos

Fecha: 2026-10-27 · Rama: `claude/ci9-50-floquet-pierce`. Cierra el §6 del
CI9-49. Linux, Python 3.13, ngspice 42. Todo local, **no es CI** (no se ha
ejecutado CI: ver §7).

| Pendiente (CI9-49 §6) | Estado |
|---|---|
| Squegging del Pierce | **Hecho** con `modelo="floquet"`: umbral a −0,035 % de ngspice; envolvente a 36 nF a 0,3 % (σ) y 7·10⁻⁵ (f). El promediado da +2,1 % y falla cerrado (§3) |
| Causa del desfase de ~900 1/s en las tasas del Hartley | **Aislada**: el promediado de primer orden (~1040 1/s) más el paso de ngspice (~60 1/s a 100 puntos por ciclo). Floquet a 0,05 % de ngspice con 3200 puntos por ciclo (§2) |
| Mutación de ∂lnK/∂I | **Detectada** por una comprobación nueva (piezas con la continua fija); 3/3 mutaciones de las piezas y 3/3 de Floquet detectadas; 3 mutantes equivalentes razonados (§5) |
| Umbral lineal fuera de los tres circuitos medidos | **Medido en 6 circuitos más** (9 en total): Floquet a ≤ 0,04 % de ngspice en los 9. Fuera de esos 9 no está medido (§4) |

## 1. `modelo="floquet"`

`estabilidad_amplitud(..., modelo="floquet")` linealiza la órbita periódica
del balance armónico **sin promediar la envolvente**. Con
`δvbe = Σ_k δv_k·e^{(λ + jkω)t}` (`|k| ≤ armónicos`), `δic = g(t)·δvbe`
(`g = ic/VT` de la forma de onda resuelta) y la misma red `H` del balance
(banda base incluida), los exponentes de Floquet son los ceros de
`f(λ) = det(I − D(λ)·T)`, `D = diag H(λ + jkω)`, `T` la Toeplitz de los
coeficientes de Fourier de `g` (`_Floquet`, Decimal de 50 dígitos).
Newton amortiguado desde los polos del promediado del balance (que solo dan
las semillas); el umbral, por secante sobre la parte real del modo que
manda en el umbral del promediado. El Pierce entra en `estabilidad_amplitud`
(`cristal=(C1, C2, Rs)`): banda base con `Ls` en corto y el cristal como
`C0 + Cs` de la base al colector (cuatro estados, como el Colpitts con CB).

Comprobaciones (si alguna falla, `estable = None`): las de la portadora del
balance (cierre, aliasing, truncación de la amplitud); el Newton converge
desde cada semilla; cada exponente queda más cerca de su semilla que de las
otras y son distintos; están en la banda central `|Im λ| < ω/2`; **el modo de
fase es raíz** (`det(diag(1/H) − T)` es lineal en λ cerca de 0: cociente
0,1 ± 10⁻³); con 4 armónicos más y el doble de puntos `|Δλ|/|λ| ≤ 10⁻⁴`;
la parte real cambia de signo en `CE_crít(1 ± 10⁻⁶)`; la truncación mueve el
umbral ≤ 10⁻³.

**Segundo camino independiente** (pruebas, numpy/scipy:
`tests/circuits_floquet_hill.py`): la matriz de Hill con las matrices `G` y
`C` del MNA (problema de autovalores generalizado, equilibrado), que da
**todos** los exponentes de la banda central, no solo los seguidos. Reproduce
`H` del dominio a 10⁻¹⁵ y los exponentes del Newton a ≤ 10⁻⁸ (Hartley) y
≤ 10⁻⁵ (Pierce, coma flotante); cuenta los inestables: 0 y 2 en el Hartley
(8,3 y 8,6 nF) y en el Pierce (36 y 39 nF), los mismos que sigue el dominio.

Se descartó un conteo por el principio del argumento en el dominio: en el
Pierce los polos poco amortiguados de la red (Re ≈ −3·10³ 1/s) forman
dipolos con los ceros lentos y el muestreo del contorno los saltaba (contó
0 donde hay 2). Una comprobación que puede dar «0 = 0» en falso es peor que
ninguna; queda como supuesto declarado (§6).

## 2. Causa del desfase de las tasas del Hartley

Hartley de la ola 37 a 8,3 nF (`test_circuits_ci9_floquet_ngspice.py`):

| | σ (1/s) | f (Hz) |
|---|---|---|
| Promediado del balance (CI9-49) | −8232,7 | 42 929 |
| **Floquet** | **−7190,44** | **42 701,81** |
| ngspice, 100 puntos por ciclo | −7251,7 (+0,85 %) | 42 689,93 (−2,8·10⁻⁴) |
| ngspice, 800 | −7197,77 (+0,10 %) | 42 700,38 (−3,4·10⁻⁵) |
| ngspice, 3200 | −7194,09 (+0,05 %) | 42 700,73 (−2,5·10⁻⁵) |

Con el paso más fino ngspice converge a Floquet y no al promediado. El
desfase del CI9-49 (−8233 frente a −7252) se reparte en ~−1040 1/s del
promediado de primer orden (la envolvente va 27 veces más lenta que la
portadora: `|λ|²/ω ≈ 10⁴ 1/s`) y ~+60 1/s del paso de 100 puntos por ciclo
de ngspice. Umbral: Floquet 8,59246 nF frente a 8,59504 nF de ngspice
(−0,030 %); el promediado +0,415 %.

## 3. Squegging del Pierce

Pierce con BJT del CI9-49 (Ls 25 mH, Cs 1 pF, C0 5 pF, Rs 160 Ω; C1 = C2 =
100 pF, R 2 kΩ, RB 1 MΩ, 40 µA). Medida en ngspice
(`polo_pierce`): arranque con CE = 10 nF, rampa del multiplicador de
capacidad, patada de 0,2 µA en la base y ajuste desde 600 ciclos después
(la patada excita también el modo real de −9,5·10³ 1/s, que el ajuste no
modela). Defecto del CI9-49 encontrado: el multiplicador de capacidad usaba
los nudos `y`/`z` y el cristal ya tenía un nudo `y` (ngspice se atascaba);
ahora son `cmy`/`cmz` (el Colpitts y el Hartley no tienen esos nudos).

| | Umbral | σ y f a 36 nF |
|---|---|---|
| ngspice | 37,5339 nF (entre 37 y 38 nF) | −684,81 1/s; 3326,65 Hz |
| **Floquet** | 37,5208 nF (**−0,035 %**) | −682,89 1/s; 3326,89 Hz |
| Promediado del balance | 38,330 nF (+2,12 %) | (sin veredicto) |

El promediado del Pierce **falla cerrado**: el polo rápido del colector
(−5,5·10⁶ 1/s) no es lento frente a la portadora y la rama del cristal no es
`Cs` en banda base (`|λ|²·Ls·Cs = 0,77`). Floquet no necesita esos supuestos.

## 4. Umbral lineal en 9 circuitos

Umbral de ngspice interpolado entre dos CE a ambos lados (100 puntos por
ciclo); Floquet y el promediado del dominio. Los tres primeros, del CI9-49.

| Circuito | ngspice | Floquet | Promediado |
|---|---|---|---|
| Colpitts 1 mA (fuente) | 0,472609 µF | −0,0026 % | −0,029 % |
| Colpitts RE = 600 Ω (0,515 mA) | 0,600423 µF | −0,0022 % | −0,005 % |
| Hartley 0,1 mA | 8,59504 nF | −0,030 % | +0,415 % |
| Pierce 40 µA, C1 = C2 = 100 pF | 37,5339 nF | −0,035 % | +2,12 % |
| Colpitts 0,5 mA | 0,516992 µF | −0,023 % | −0,040 % |
| Colpitts 2 mA (10 armónicos; patada) | 0,454195 µF | −0,036 % | −0,073 % |
| Pierce C1 = C2 = 150 pF | 64,5798 nF | −0,037 % | +0,889 % |
| Pierce 60 µA (8 armónicos) | 31,5383 nF | −0,038 % | +2,43 % |
| Hartley 0,13 mA (patada 5 µA) | 7,52592 nF | −0,015 % | +0,657 % |

Error de la interpolación lineal en el CE (estimado con Floquet en el Pierce,
37–38 nF): +0,018 %. Con la patada de 20 µA el Hartley de 0,13 mA da
7,52681 nF (+0,012 %): la amplitud de la patada mueve el umbral ~10⁻⁴.

**Fallo cerrado** en circuitos fuera de lo medido: el Colpitts con
C1 = C2 = 2 nF a 1 mA no se comprueba con 6 armónicos (truncación de
Floquet 3·10⁻⁴; `estable = None`); con 12 armónicos da inestable con 0,4 µF
(exponente real de +9,7·10⁵ 1/s) y ngspice deja el ciclo límite (colector
a −0,68 V, base a −13,8 V; con 10 nF oscila regular a ±0,97 V). El Hartley
con 0,2 mA no pasa la truncación ni con 16 armónicos (1,5·10⁻⁴): sin veredicto.

## 5. Mutaciones

`tests/test_circuits_ci9_mutaciones_floquet.py` carga el fuente con un
cambio de texto como otro módulo del paquete y exige la detección.

| Mutación | Detectada por |
|---|---|
| sin ∂lnK/∂I (`den = 1`) | piezas con la continua fija (I·∂lnK/∂I = −1,6 % en el Pierce, −3,9 % en el Hartley) |
| sin ∂γ/∂I en ∂G/∂I | piezas con la continua fija |
| ∂lnK/∂x con el signo cambiado | piezas con la continua fija |
| g_n del fasor (×2) | Floquet (`estable = None`) |
| g sin normalizar la media | Floquet (`estable = None`) |
| H con −Re λ | Floquet (`estable = None`) |

La comprobación nueva (`balance: c_v, c_x y ∂G son los de la continua
fija`) resuelve los armónicos con la continua de vbe fija en vez de la
corriente media (`_NucleoBalance.armonicos_vdc`) y compara ∂I/∂vdc, ∂I/∂x,
∂G/∂vdc y ∂G/∂x por diferencias centradas: acuerdo de 10⁻¹⁸. Antes la
mutación de ∂lnK/∂I solo movía el umbral un 0,07 % (c_v y c_x cambian en la
misma proporción y se compensan en el umbral).

**Mutantes equivalentes** (no se prueban: ninguna comprobación puede verlos):
conjugar los `g_n`, trasponer `T` o evaluar `H(λ − jkω)` dan
`det(I − D·Tᵀ) = det(I − T·D) = det(I − D·T)` (Sylvester; `g` real). Se
comprobó en el Hartley: el mismo λ en los tres.

## 6. Lo que no se ha probado

El primer punto se cierra en el CI9-51 (`GATE-CIRCUITS-LAB-CI9-51.md`), con lo que allí queda sin probar.

- **Que no haya otros exponentes inestables** que los seguidos desde el
  promediado: el dominio no lo comprueba; las pruebas lo comprueban con Hill
  solo en el Hartley (8,3 y 8,6 nF) y el Pierce (36 y 39 nF).
- El umbral lineal **fuera de los 9 circuitos** de §4 (un muestreo finito,
  no una prueba general); el Colpitts con C1 = C2 y el Hartley de 0,2 mA
  fallan cerrado.
- La convergencia en el paso de ngspice solo se estudió en el Hartley (§2) y
  en el Pierce (100 y 400 puntos por ciclo: 10⁻⁴ en el umbral).
- El modelo del transistor es el de las pruebas anteriores (exponencial sin
  memoria, sin capacidades de unión ni rb), igual en ngspice.
- CI (§7).

## 7. Comandos

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q -n 2 tests/test_circuits_ci9_floquet.py tests/test_circuits_ci9_mutaciones_floquet.py tests/test_circuits_ci9_cierre_squegging.py tests/test_circuits_ci9_squegging_balance.py tests/test_circuits_ci9_balance_armonico.py tests/test_circuits_ci9_squegging_hartley.py -m "not external"` | **47 passed** (8 min 39 s) |
| externas nuevas y las del CI9-49 tocadas, `-n 2 -rP` (`test_circuits_ci9_floquet_ngspice.py`, `test_circuits_ci9_umbral_lineal_ngspice.py`, `test_circuits_ci9_squegging_hartley.py`, `-m external`) | **12 passed** (14 min 38 s); números de §2–§4 |
| regresión de osciladores con ngspice (`-n 4`, 15 ficheros de `test_circuits_ci9_*` de osciladores y `test_circuits_matriz_trazable.py`) | **202 passed** (38 min 23 s) |
| `python tests/circuits_matriz_logica.py --write`; `tests/test_circuits_matriz_trazable.py` | matriz regenerada (CI-AN-41); **10 passed** |
| `python -m compileall -q src` | sin errores |
| suite completa `QT_QPA_PLATFORM=offscreen python -m pytest -m "not external" -q -n 4` (local) | **15 483 passed, 35 skipped, 1 xfailed**, 0 fallos (recuento de la salida `-qq`) |

CI de GitHub: **no ejecutado** (fusión a `main` sin esperar a CI, por
decisión del usuario).
