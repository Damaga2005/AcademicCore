# Gate: CI-9 ola 41 — filtros con el op-amp real y oráculos de las fichas CI-AN

Fecha: 2026-10-27 · Spec: §10.11, §10.17 · Rama: `claude/ci9-cierre-subolas`.
Cierra el §5.3 del gate CI9-31 y el §5 del gate CI9-36.

**Estado: hecha en su alcance.**

## 1. Offset y ruido con el op-amp real

`analiza_opamps` calcula, con `opamp`, el offset y el ruido con el
macromodelo en todos los op-amps sobre el netlist de la cascada
(`offset_real`, `ruido_densidad_real`, `ruido_rms_real`) y el error del
cálculo ideal (`error_offset_ideal`, `error_ruido_ideal`). Las resistencias
internas del macromodelo (polos y `ro`) no aportan ruido térmico (registro
`internos` en `filtros_topologias`).

| Prueba | Oráculo | Resultado |
|---|---|---|
| Seguidor SK con A0 finita | cerrada `Vos·A0/(1+A0)`, error ideal `1/A0` | 1e-25 |
| Butterworth n = 4, 3 macromodelos | ngspice `.op` con Vos en cada op-amp | 1e-6 |
| Idem | ngspice `.noise` (en como resistencia de ruido; in por F sin cargar; macromodelo `noisy=0`) en la rejilla | 1e-3 |
| OTA no ideal con ro en los seguidores | ngspice: pico de cada etapa en la cascada | 1e-6 |

## 2. Guarda de la reconstrucción de cascadas (medida en todo el alcance)

Barrido: 5 familias × n = 2…12 × macromodelos `gbw_ro` (A0, GBW, ro) y
completo (+ segundo polo y CMRR).

| Familia | `gbw_ro` | completo |
|---|---|---|
| Butterworth, Chebyshev I, Bessel | pasa en todos los órdenes | pasa en todos los órdenes |
| Chebyshev II | pasa hasta n = 11; n = 12 **declara** | pasa hasta n = 6; **declara** desde n = 7 |
| Elíptico | pasa hasta n = 10 | pasa hasta n = 6; **declara** desde n = 7 |
| Elíptico n = 11, 12 | no se diseña (Q > máximo de la topología) | idem |

«Declara» = la función de red de la cascada supera el grado 32 de
Durand-Kerner: no hay excursión real certificada y se da la muestreada con
el motivo (falla cerrado, no se inventa). Es una medición puntual (`tests/circuits_barrido_guarda.py`, ~2 h de
cómputo), no una prueba de la suite.

## 3. Oráculos de las 33 fichas CI-AN sin ejemplo

`test_circuits_ci9_ola41_catalogo_oraculos.py` (36 pruebas): CI-AN-03, 05,
06, 07, 08, 09, 10, 11, 13, 14, 15, 19, 20, 23, 24, 26, 27, 28, 30, 31, 32,
34, 35, 38, 40, 44, 45, 47, 49, 54, 55, 56, 57, con ngspice, sympy/mpmath o
numpy/scipy. Aproximaciones declaradas medidas y acotadas: fT sin el cero de
Cμ (< (Cμ/(Cπ+Cμ))²), Rout del espejo VA/I (< 5 %), ganancia del cascodo de
libro (< 1e-3 frente al MNA = ngspice), fH del cascodo por Miller (< 25 %),
fL estimada (su error declarado). Hallazgo de entorno: ngspice 42 usa
k = 1,38064852e-23 (CODATA 2014); las pruebas lo compensan en la
temperatura.

## 4. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola41_filtros_real.py -q -n 4` | **8 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola41_catalogo_oraculos.py -q -n 4` | **36 passed** |
| regresión `ola31_oraculos`, `ola31_ngspice`, `filtros_opamp` + ola 41 | **67 passed** |

## 5. Lo que no está probado

Cascadas con función de red de grado > 32 (se declaran); las plantillas del
generador (CI-13, fase no empezada).

## 6. Suite completa (local, olas 37–41 y F8-L 1.2)

`QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" tests -q -n 4 -p no:cacheprovider`
(ngspice 42): **15298 passed, 3 failed, 37 skipped, 1 xfailed** en 33 min 14 s.
Los 3 fallos son los mismos de la suite anterior (`test_f7a_runtime.py` ×2,
`test_f7b1_simulation.py` ×1): exigen literalmente ngspice 47 y el entorno
tiene la 42; esta rama no toca esos ficheros. **No es CI** (no hay PR).

> Revisado en `GATE-CIRCUITS-LAB-CI9-42.md` (cierre de CI-9): estado actual de esta limitación allí.
