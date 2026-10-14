# Gate: CI-2 ola 3 — El diodo cambia de estado en t* exacto

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.7.7 · Código: `solve_con_diodos` en `src/academic_core/domain/engineering/circuits/transitorio.py`

Tercera ola de CI-2: transitorio con diodos que conmutan solos. Estados por `solve_piecewise` en cada cambio, t* por despeje exacto, re-partido con continuidad y verificación numérica por subintervalo. Si x* nunca se alcanza, el estado es definitivo.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| t* por despeje exacto | ✔ | t* = tk + τ·ln[(u0−uinf)/(U*−uinf)]; el clamp parte en ln(5/4.3) ms |
| Frontera exacta por dirección | ✔ | en el umbral manda la trayectoria (el que empuja conduce) |
| Clavado sin dinámica | ✔ | x0 == xinf: τ no cuenta, `evalua` no divide |
| Subintervalos verificados | ✔ | gemelo lineal con `ic` por pieza |
| x* inalcanzable no parte | ✔ | emitido como definitivo en la traza |
| Anti-oscilación | ✔ | estados repetidos sin avanzar el tiempo → error |
| Determinismo | ✔ | mismo digest |

**6 pruebas** en `tests/test_circuits_ci2_diodo_t.py`.

## 2. Bugs cazados

| # | Bug |
|---|---|
| 1 | Signo del despeje: −τ·ln en vez de +τ·ln (el clamp no partía nunca) |
| 2 | Frontera exacta ping-pong: el re-estado volvía al anterior (OFF sugerido en 0.7 con subida). Dirección decide. |
| 3 | τ = 0 clavado tratado como error (el clamp ON es plano: x0 == xinf) |
| 4 | Sondas en plano chocaban con fuentes en paralelo (Vγ sobre C→V): sin sondas si no hay dinámica |
| 5 | Muestreo con suma en 28 cifras rompía el borde exacto (precisión + clamp a fin) |
| 6 | `fin=None` llegaba a `_D` en el borde (ini+s siempre vale a infinito) |

## 3. Límites honestos

1. **Sin impulso ideal.** Precargado contra ideal en directo es inconsistente (salto imposible): pide Vγ+Rs o Laplace con deltas.
2. **Sin Laplace todavía** (§4.8): orden 2, H(s) y antitransformada siguen pendientes.
3. **Sin fasores con pasos ni exámenes**: olas siguientes.
