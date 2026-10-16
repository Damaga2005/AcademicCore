# Gate: CI-2 ola 5 — RPS con convenio declarado y sello

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.9 · Código: `src/academic_core/domain/engineering/circuits/fasores.py`

Quinta ola de CI-2: el `solve_ac` certificado con pasos (convenio, impedancias, vuelta al tiempo, potencia con balance) y segundo camino EXACT contra HIGH_PRECISION más conservación. Sin no lineales.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Convenio declarado | ✔ | `declara(valor_efectivo, exponencial)`; eficaz = pico/√2 |
| Impedancias con pasos | ✔ | Z_R, jωL, 1/(jωC) por rama |
| Vuelta al tiempo | ✔ | v(t) = módulo·cos(ωt+fase) por nudo |
| Potencia con balance | ✔ | `analyze_power`: ΣS ≈ 0 o no se muestra |
| Segundo camino | ✔ | EXACT contra HIGH_PRECISION; si EXACT no aplica, conservación+residuales |
| Determinismo | ✔ | mismo digest |

**7 pruebas** en `tests/test_circuits_ci2_fasores.py`.

## 2. Límites honestos

1. **Sin e^(−jωt)**: el motor es e^(+jωt); pedir otro es error con motivo.
2. **Sin no lineales**: diodos y transistores van a CI-9 (pequeña señal).
3. **Sin Bode ni exámenes**: olas siguientes.
