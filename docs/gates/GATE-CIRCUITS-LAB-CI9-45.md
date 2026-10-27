# Gate: CI-9 — µp(N, T) del Ge fuera de 300 K

Fecha: 2026-10-27 · Rama: `claude/ci9-vista-no-verificados`. Cierra el §4 de
`GATE-CIRCUITS-LAB-CI9-44.md` (bloqueado por la red; ahora con acceso).

**Estado: implementado tal como lo publica la fuente, entre 20 y 300 K y
solo para huecos del Ge. Transcripción verificada. La exactitud física
tiene una dispersión declarada de decenas de por ciento.** El resto de
materiales y portadores sigue siendo solo de 300 K y falla cerrado con
otra T.

## 1. Fuente

L. J. Bradley, *Modelling the Cryogenic Properties of Germanium for
Emerging Liquid Hydrogen Power Applications*, tesis, Newcastle University,
2020 (theses.ncl.ac.uk, handle 10443/4888), §3.4.3, págs. 75–79.

- Ec. (3.52): 1/µ = 1/µ_L + 1/µ_A.
- Ec. (3.53): µ_L = µ_máx·(T/300)^−θ.
- Ec. (3.54): µ_A = µ_N·(N_sc/N_sc,eff)·(N_ref/N_sc)^α + µ_c·(n + p)/N_sc,eff.
- Ec. (3.55a): µ_N = µ_máx²/(µ_máx − µ_mín)·(T/300)^(3α − 1,5).
- Ec. (3.55b): µ_c = µ_máx·µ_mín/(µ_máx − µ_mín)·(300/T)^0,5.
- Tabla 3.2, huecos: µ_máx 2100, µ_mín 100 cm²/V·s, θ 2, α 0,55, N_ref 4·10¹⁷ cm⁻³.
- Validez: «from room temperature down to 20 K».

Supuesto de la implementación: mayoritario sin compensar e ionización
total (N_sc = N_sc,eff = n + p = N), el mismo que a 300 K. A 300 K se reduce
exactamente a la Caughey–Thomas que ya había.

**Incoherencias de la fuente** (encontradas al contrastar):

- Electrones: la tabla 3.2 da µ_máx = 3900 y el texto dice que el ajuste
  dio 3500. No se implementan electrones en T.
- La figura 3.8(b) (modelo frente a datos de Brown y Bray 1962 y Ho) no
  se puede haber hecho con la tabla 3.2 tal como está impresa: la curva de
  1,2·10¹³ cm⁻³ vale ~2650 cm²/V·s a 290 K, por encima de µ_máx = 2100.
  Las curvas dopadas tienen además un máximo a ~30–40 K que las ecs.
  (3.52)–(3.55) con ionización total no dan.

## 2. Matriz

| Ítem | Implementación | Dominio | Pruebas | Oráculo independiente | Resultado | Hueco |
|---|---|---|---|---|---|---|
| µp(N, T) Ge | `dispositivos_ext.movilidad(..., temperatura=)` (`_philips_ge_p`) | huecos del Ge, 20 ≤ T ≤ 300 K; ionización total | 54 de transcripción (9 T × 6 N); 300 K; 6 de dominio; tendencias; Morin; figura | ecs. de la tesis escritas en **mpmath** | 1e-40 | — |
| | | | 300 K | la ley de 300 K existente | idéntica | — |
| | | | forma en T | Morin 1954: T^−2,33 en 100–300 K (vía arXiv:1908.08246) | exponente del modelo 2,0; µ(100)/µ(300) un **32 % por debajo** | declarado |
| | | | figura 3.8(b) | curvas digitalizadas (color de píxel, 300 ppp, ~1 %/px) | **−25 % … +37 %**; el peor, 1,6·10¹⁶ a 50–100 K | declarado; la figura no corresponde a la tabla impresa |

Lo que **no** se ha contrastado: datos experimentales de µp(N, T) tabulados.
Brown y Bray 1962 y Ho son de pago o están solo en figura. Una copia de
Morin y Maita 1954 en un servidor universitario no se descargó porque es
contenido de pago.

## 3. Pruebas de mutación

| Mutación | Pruebas que fallan |
|---|---|
| θ = 1,5 | 56 |
| signo de 3α − 1,5 | 46 |
| µ_c con (T/300)^0,5 | 45 |
| intervalo 4–400 K | 3 |

## 4. Comandos

Linux, Python 3.13; todo local, **no es CI**.

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" -q tests/test_circuits_ci9_movilidad_ge_temperatura.py tests/test_circuits_ci9_ola38_semiconductores.py` | **121 passed** (la primera vez, 1 fallo: la banda de Morin era una estimación a mano, −30 %, y el valor es −32,2 %) |
| mutaciones (§3) | 4/4 detectadas |
| `python tests/circuits_matriz_logica.py --write` y `tests/test_circuits_matriz_trazable.py` | matriz regenerada (CI-DEV-04); **10 passed** |

## 4 bis. Suite completa (local, rama entera: vista CI-9, CI9-44 y CI9-45)

`QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" tests -q -n 4 -p no:cacheprovider`
con ngspice 42, incluidas las `external`: **15530 passed, 3 failed, 37 skipped, 1 xfailed**
(1 h 05 min). Los 3 fallos son los mismos del CI9-41 (`test_f7a_runtime.py` ×2,
`test_f7b1_simulation.py` ×1): exigen literalmente `version == "47"` y aquí está la 42.
Esta rama no toca esos ficheros. **No es CI** (no hay PR).

## 5. Lo que no se ha probado

- Electrones del Ge en T (la fuente se contradice).
- Ionización incompleta: por debajo de ~50 K, con dopaje ≥ 10¹⁵, el supuesto
  de ionización total puede no valer. Es una candidata a explicar parte de
  la diferencia con la figura, no comprobada.
- `calc_resistencia_barra` sigue siendo de 300 K (n_i y el minoritario no
  tienen T); la UI no expone la temperatura.
- CI (no hay PR). La suite completa local tiene los 3 fallos de versión de ngspice de §4 bis.
