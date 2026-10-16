# Gate: CI-6 núcleo — Todos los análisis con pasos y segundo camino

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §8 (núcleo de dominio; sin instrumentos UI ni gráficas) · Código: `src/academic_core/domain/engineering/circuits/simulacion.py`

Orquesta los motores certificados (OP por CI-1, barridos, AC, transitorio, Monte Carlo, peor caso, sensibilidad) con traza común, medidas §8.9.4 y verificación independiente por análisis. Sin ruido (modelos CI-9) y sin gráficas (CI-7).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| 8 análisis despachados | ✔ | OP, DC, AC, TRAN, MC, WORST, SENS, PARAM |
| Medidas de forma de onda | ✔ | media, eficaz, max/min, subida 10–90, sobreoscilación |
| Segundo camino por análisis | ✔ | extremos-OP, fasorial, TR/TR/2, semilla repetida |
| Determinismo | ✔ | digest reproducible (MC con semilla) |

**10 pruebas** en `tests/test_circuits_ci6_sim.py`.

## 2. Bugs y decisiones

| # | Punto |
|---|---|
| 1 | Transfer con endpoints al revés (daba la inversa): orden (entrada, salida, fuente) |
| 2 | TR contra BE difieren a paso grueso (1.er orden): segundo camino por refinamiento TR/TR/2 |
| 3 | El numérico arranca del permanente: TRAN parte de reposo salvo `ic` pedidas (se dice) |
| 4 | 5 ms no son ∞: el max a 5τ es 4.966, no 5 |

## 3. Límites honestos

1. **Sin ruido**: densidades espectrales con modelos de CI-9.
2. **Sin gráficas ni instrumentos**: CI-7 (esta capa entrega puntos y medidas).
