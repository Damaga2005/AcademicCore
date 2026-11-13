# Gate: CI-7 ola 24 — dispersión de Monte Carlo (§8.9.1)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §8.9.1 («Histograma/dispersión |
Monte Carlo | normal ajustada, percentiles, límites de especificación, `yield`») · Gate previo
`GATE-CIRCUITS-LAB-CI7-22.md` (el histograma; la dispersión quedó abierta).

## 1. Veredicto

**Hecha la dispersión. CI-7 sigue sin cierre formal.**

- `circuits/dispersion_mc.dispersion(xs, ys)`: dos magnitudes de la **misma** corrida, emparejadas
  por iteración. Los pares con un fallo (`None`) se omiten y se cuentan.
  - Pearson `r` e intervalo al 95 % por Fisher (`n ≥ 4`, `|r| < 1`), con aviso de que supone
    normalidad bivariante.
  - Recta de mínimos cuadrados y `R²`. Con `x` constante no hay recta; con `y` constante, recta
    plana sin `r`. Las dos cosas se dicen.
  - El texto avisa de que la pendiente es **empírica y total**: no es la sensibilidad parcial,
    porque los demás parámetros también varían.
- Vista `ui/dispersion.py`: puntos por iteración, recta discontinua y selector del eje x. El eje
  elegido se conserva al repintar.
- **Página**: el `MONTE_CARLO` añade sondas de parámetro de R1 y R2 (el laboratorio ya daba el
  valor muestreado en cada iteración). El histograma sigue saliendo del observable `V(n2)`. La
  dispersión cruza `V(n2)` con R1 o con R2, y se oculta si la corrida trae un solo visor.

## 2. Evidencia

`tests/test_circuits_ci7_ola24_dispersion.py`: **23** pruebas.

| Qué | Oráculo |
|---|---|
| pendiente, ordenada, extremos de la recta, r² (5 semillas) | `Fraction` exacta (r² = Sxy²/(Sxx·Syy)) a 1e-34 |
| r y pendiente | `statistics.correlation` y `linear_regression` (float, 1e-12) |
| intervalo de Fisher (n = 4, 10, 200) | `mpmath` `atanh`/`tanh` a 1e-35 |
| recta exacta | r = −1, sin intervalo |
| omitidos, degenerados, rechazos | casos construidos |
| página: alineación por iteración | `V(n2) = 5·R2/(R1+R2)` exacto (1e-30) en las 200 iteraciones |
| página: estadística | r = −1/√2 y b = −5/4000 V/Ω de primer orden, ±3 errores típicos (n = 200) |

Resultado en la página (semilla 2026): r ≈ −0,707 y pendiente ≈ −1,18 mV/Ω.

La tolerancia estadística vale para **este** ejemplo y esta semilla. No prueba el muestreo en
general (eso es del motor de Monte Carlo, `mna.analysis`, con sus propias pruebas).

Mutaciones a mano: **15**.
- Dominio: pendiente, ordenada, r, n − 3 de Fisher, el umbral n ≥ 4, la omisión de pares con
  fallo, su recuento, el extremo de la recta, `tanh` y el signo del texto.
- Vista: conservar el eje, y x/y cruzados.
- Página: visibilidad con un solo visor, ocultar al pasar a un barrido, y qué visor es el
  principal.

La primera tanda dejó 2 supervivientes: el extremo derecho de la recta y la visibilidad con un
solo visor. Ahora tienen prueba, y la tanda final detecta las **15**.

**Defecto del procedimiento, no del producto.** El guion restauraba el fichero original con la
misma marca de tiempo (al segundo) y el mismo tamaño que el mutante, y Python reutilizaba el
`.pyc` del mutante. Las tandas válidas de esta ola corrieron con `-B` y
`PYTHONDONTWRITEBYTECODE`, tras borrar `__pycache__`. Los recuentos de mutaciones de olas
anteriores **no se han revisado** frente a este riesgo.

## 3. Lo que queda abierto

- Elegir en la vista las distribuciones, las iteraciones y los parámetros del Monte Carlo (la
  página usa un ejemplo fijo).
- Dispersión de dos observables (no solo parámetro frente a observable): el dominio la admite,
  pero la página no ofrece un segundo observable.
- CI de GitHub: las ejecuciones #248–#252 acaban en unos 3 s sin log (404 al pedirlo). Parece un
  problema de la cuenta o de los runners, no comprobado.

> **Nota posterior (2026-11-13):** en la primera batería conjunta (CI-7, laboratorio y arquitectura)
> fallaron dos pruebas de esta ola, `test_intervalo_de_fisher_contra_mpmath[4]` y `[10]`, que solas
> pasaban. Otros ficheros cambian `mpmath.mp.dps` al importarse y el oráculo se quedaba con menos
> cifras. Corregido fijando la precisión en cada prueba (`mpmath.workdps`), también en las olas 22
> y 23. Esa batería dio 14 fallos en total, pero el resumen se perdió por recortar la salida; la
> repetición completa está en `GATE-CIRCUITS-LAB-CI7-25.md`.

> **Nota posterior (2026-11-13):** elegir las iteraciones, la tolerancia, la distribución y la semilla del Monte Carlo de la página se hizo en `GATE-CIRCUITS-LAB-CI7-26.md`.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 24 a 28: **18 959 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf`
ni `external` (detalle en `docs/testing/TEST-SUITE.md`).
