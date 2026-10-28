# Gate: CI-9 — barra de Ge con temperatura y balance armónico del Colpitts

**Estado: los dos pendientes del CI9-46 hechos con su alcance. La barra de Ge con T está implementada y contrastada con su fórmula; la dispersión física a baja T es de decenas de %. El balance armónico mejora unas 8 veces la amplitud frente a ngspice, pero no se ha llevado al squegging.**

Fecha: 2026-10-27 · Rama: `claude/ci9-vista-no-verificados`. Revisa los dos
pendientes del CI9-46: la resistencia de la barra de Ge con T (faltaba µn(T))
y el balance armónico propuesto para la amplitud del Colpitts.

## 1. µn(N, T) del Ge y la barra con temperatura

**Elección entre 3900 y 3500 para µ_máx de electrones.** La tabla 3.2 de
Bradley dice 3900 y el texto 3500. Evidencia, con las curvas de la fig.
3.8(a) de la misma tesis digitalizadas (color de píxel, 300 ppp):

| | 3900 | 3500 |
|---|---|---|
| curvas poco dopadas (1,4·10¹⁴ y 1,7·10¹⁵) a 298 K | −1 % y −4 % | −12 % y −14 % |
| la figura a 298 K con 1,4·10¹⁴ | 3945 cm²/V·s | — |
| µ0 de Hilsum (la tabla de 300 K del dominio) | 3900 | — |
| rms en toda la figura (20–300 K) | 24,8 % | 22,4 % |

Cerca de 300 K manda 3900; a baja T ninguno de los dos reproduce la figura,
igual que pasaba con los huecos (CI9-45). Se toma **3900 (la tabla)**.
θ = 1,65 casa con el T^−1,66 de Morin (1954, vía arXiv:1908.08246) a 0,03.

**Cambios en `dispositivos_ext`:**

- `GE_BRADLEY` con los dos portadores.
- `movilidad(..., temperatura=)` usa Bradley para el Ge con cualquier T de
  20 a 300 K, **también a 300 K**. Para huecos coincide con la tabla
  (1e-40). Para electrones la tabla es Hilsum, y Bradley queda −3,6 %
  (10¹⁵), −8,8 % (10¹⁶) y −7,3 % (10¹⁷) por debajo: dos leyes publicadas
  de 300 K, diferencia declarada. Sin temperatura, todo sigue como antes.
- El umbral de ionización (150 K) vale para los dos portadores. Fig. 3.1(a)
  digitalizada: electrones 7,5·10¹⁵ con 0,988 ionizado a 150 K y 0,918 a
  100 K.
- `calc_resistencia_barra(..., temperatura=, ionizada=)`, solo Ge: µ de
  Bradley para mayoritario y minoritario, n_i(T) del modelo «práctica» con
  E_g de Varshni (Sze) y el dopaje como concentración ionizada. Si no es
  Ge, o la T está fuera de 20–300 K, o falta `ionizada` por debajo de 150 K,
  falla cerrado.

**Pruebas** (`test_circuits_ci9_movilidad_ge_temperatura.py`):

| Prueba | Oráculo | Resultado |
|---|---|---|
| transcripción de electrones (4 T × 5 N) | ecs. de la tesis en mpmath | 1e-40 |
| a 300 K, electrones | Hilsum (la otra ley) | diferencias medidas, en banda |
| forma en T de electrones | Morin T^−1,66 | exponente a 0,03 |
| figura 3.8(a) | curvas digitalizadas | −45 … +77 % en toda la figura; < 5 % a 298 K poco dopado |
| barra con T (2 tipos × 4 T) | n_i(T), µ de los dos portadores y R escritos en mpmath | 1e-15 |
| barra, fallos cerrados | — | 4 casos |

Mutaciones: µ_máx de electrones 3500 (28 fallan), n_i sin Varshni (2), el
minoritario a 300 K (8): 3/3 detectadas.

**No contrastado:** resistividades medidas del Ge frente a T (la fig. 2.17
de la tesis no da el dopaje exacto de cada muestra); el modelo a baja T
tiene la dispersión de las figuras (decenas de %).

## 2. Balance armónico del Colpitts

`osciladores_rf_real.amplitud_balance_armonico(osc, r, I, ..., armonicos=6, puntos=128)`,
función nueva. `amplitud_estabilizada` y el squegging no cambian.

**Modelo:**

- vbe(θ) = Re Σ_{n=1..N} V_n·e^{jnθ}, con V_1 real como referencia de fase.
- ic(θ) = I·e^{vbe/VT}/⟨e^{vbe/VT}⟩ (la corriente media la fija la
  polarización); la corriente de base es ic/β.
- La red lineal del dominio (los mismos parásitos, rπ solo con R_base) da
  V_n = H(jnω)·Ic_n, con H = H_c + H_b/β.
- La convención queda calibrada con la identidad lineal H(jω_c)·gm_c = 1 a
  10⁻³⁶.
- Armónicos por punto fijo; (x, ω) por Newton sobre la fundamental,
  arrancando de la función descriptiva. Todo en Decimal (≈ 2 s por punto).

**Comprobaciones internas** (las tres en `verificacion`):

- el residuo máx |V_n − H_n·Ic_n|/V1 queda en ~10⁻⁴²;
- con el doble de puntos de cuadratura el residuo no crece (sin aliasing);
- con un solo armónico se recupera la función descriptiva a 10⁻²⁰.

**Contra ngspice 42** (CB = 10 µF, CE = 0,3 µF; x = 1.er armónico de vbe a la
frecuencia real):

| I | x: balance | x: descriptiva | f: balance | f: descriptiva |
|---|---|---|---|---|
| 0,30 mA | −0,027 % | +0,17 % | +0,012 % | −0,04 % |
| 0,55 mA | −0,030 % | +0,230 % | +0,016 % | −0,073 % |

(ngspice/modelo − 1.) El error baja unas 8 veces en x y 4–5 en f. La G
compleja del balance (4,2555 − j0,0623 mS a 0,3 mA) casa con la medida
(4,2564 − j0,0584 mS). El resto es del orden de lo que CB y CE, que no están
en la red, mueven la frecuencia (≈ +0,01 %, CI9-46 §1); no se ha separado
más.

**Pruebas** (`test_circuits_ci9_balance_armonico.py`): cierre y
comprobaciones en dos corrientes; N = 1 = descriptiva; dominio (armónicos,
puntos, Hartley); contra ngspice (`external`: |error de x| < 0,05 %,
|error de f| < 0,03 %, y la descriptiva al menos 4× peor en x y 2× en f).
Mutaciones: armónicos a cero (2 fallan) y signo de Im Ic_n (2 fallan): 2/2.

**Lo que no hace:** no se ha llevado al squegging (σ', g(x) y el pliegue
siguen con la descriptiva); no incluye CB ni CE en la red; solo Colpitts.

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" -q tests/test_circuits_ci9_movilidad_ge_temperatura.py tests/test_circuits_ci9_ola38_semiconductores.py` | **155 passed** |
| `python -m pytest -o addopts="" -q -s tests/test_circuits_ci9_balance_armonico.py` (ngspice 42) | **5 passed** (1 min 04 s) |
| regresión: matriz, osciladores, ola 37, squegging sin ngspice (`-m "not external"`, 4 procesos) | **124 passed** |
| mutaciones §1 y §2 | 5/5 detectadas |

Todo local, **no es CI** (no hay PR).
