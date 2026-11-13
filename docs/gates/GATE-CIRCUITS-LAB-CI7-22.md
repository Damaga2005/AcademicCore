# Gate: CI-7 ola 22 — histograma de Monte Carlo (§8.9.1)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §8.9.1 («Histograma/dispersión |
Monte Carlo | normal ajustada, percentiles, límites de especificación, `yield`»).

## 1. Veredicto

**Hecho el histograma; la dispersión (x-y de dos observables) no. CI-7 sigue sin cierre formal.**

- `circuits/histograma_mc.histograma`, a partir de los valores del visor de barrido sobre un
  `MONTE_CARLO`:
  - clases de igual anchura (Sturges, máx. 50; `[a, b)` y la última cerrada);
  - media y σ muestral (n − 1) y normal ajustada escalada a recuentos;
  - percentiles 1/5/25/50/75/95/99 (tipo 7);
  - rendimiento empírico con intervalo de Wilson al 95 %, y el de la normal ajustada, con aviso
    de que solo vale si la distribución es aproximadamente normal;
  - las iteraciones fallidas no cuentan y se dicen.
- Vista `ui/histograma.py`: escalera de recuentos, normal superpuesta, cursores P5/P50/P95 y
  LIE/LSE (que se escriben en la vista; si no son válidos, se dice).
- **Página**: `MONTE_CARLO` en el selector de análisis. Es un divisor de 1 kΩ/1 kΩ a 5 V con R1 y
  R2 uniformes al ±5 %, 200 iteraciones y semilla fija (2026). `SimulationService.run_analysis`
  acepta ahora `seed` y el análisis `MONTE_CARLO`; sin semilla, el laboratorio lo rehúsa.
- `Φ` es la de `mathlab.probabilidad`, en coma flotante (~1e-15), y se declara.

## 2. Evidencia

`tests/test_circuits_ci7_ola22_histograma.py`: **29** pruebas.

| Qué | Oráculo |
|---|---|
| recuentos (5 semillas) | fuerza bruta con `Fraction` |
| percentiles, media y varianza (4 semillas) | `statistics.quantiles(method="inclusive")`, `mean` y `variance` sobre `Fraction`: iguales |
| Wilson (5 casos, incluidos k = 0 y k = n) | `mpmath`, < 1e-35 |
| rendimiento normal | `mpmath.ncdf`, < 1e-12 |
| área de la normal superpuesta | n·anchura·(Φ(4) − Φ(−4)), 1e-3 |
| Sturges, valores iguales, todo fallido, rechazos | — |
| la página: σ del Monte Carlo | √2·(5/4000)·(100/√12) ≈ 0,0510 V de primer orden, ±15 % (3 errores típicos de σ con n = 200) |
| la página: repetible | mismo digest con la misma semilla |

Mutaciones a mano: **14** (clase de un borde, percentil, n − 1, Wilson ×2, límite inclusivo,
normal, escala, Sturges ×2, fallidas, escalera, coma decimal y selección de la vista):
**14 detectadas**.

Primer fallo de prueba: era mío (comparaba con `D(31)/61` a 28 cifras).

## 3. Lo que queda abierto

- Diagrama de **dispersión** de dos observables del Monte Carlo.
- Elegir en la vista las distribuciones y el número de iteraciones (la página usa un ejemplo fijo).
- CI de GitHub, no ejecutada.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 22 y 23: **18 852 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`,
`perf` ni `external` (detalle en `docs/testing/TEST-SUITE.md`).

> **Nota posterior (2026-11-13):** la dispersión se hizo en `GATE-CIRCUITS-LAB-CI7-24.md`.

> **Nota posterior (2026-11-13):** elegir las iteraciones, la tolerancia, la distribución y la semilla del Monte Carlo de la página se hizo en `GATE-CIRCUITS-LAB-CI7-26.md`.
