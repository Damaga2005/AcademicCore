# Gate: CI-2 ola 1 — Transitorios de primer orden con conmutación

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.7 (M-3C generalizado) · Código: `src/academic_core/domain/engineering/circuits/transitorio.py`

Primera ola de CI-2 (fase XL sin sub-olas en el spec; se entrega por olas y se dice). Cubre el tipo de ejercicio más frecuente de los parciales: RC/RL con conmutación por tramos. No cubre diodos con instante exacto (§4.7.7, ola 2 con §4.6), Laplace (§4.8), fasores con pasos (§4.9) ni exámenes reales (§5, ola 3+).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Tres constantes por tramo | ✔ | `solve_transitorio`: Rth por Thevenin, τ, x(0+), x(∞), fórmula |
| Conmutación como cambio de circuito | ✔ | `Tramo` con topología propia; continuidad exacta entre tramos |
| Permanente sin flotar | ✔ | C abierto → Vth del puerto; L en corto → In de Norton (el abierto flotaría en MNA) |
| Verificación numérica con `ic` | ✔ | gemelo con condición inicial, TR 1e-9, desvío < 0,1 % o no se muestra |
| Un solo almacenador | ✔ | dos C/L → orden 2 (Laplace/estado), con mensaje |
| Determinismo | ✔ | mismo digest en dos corridas |

**13 pruebas** en `tests/test_circuits_ci2_transitorio.py`.

## 2. Decisiones

1. **Sin componente interruptor.** La conmutación es una lista de circuitos (uno por tramo); el interruptor como elemento llega con el editor (CI-4). Menos modelo tocado, misma física.
2. **El numérico necesita `ic`.** `solve_transient` arranca del permanente; sin `ic` en parámetros solo compararía tramos que parten de reposo. Con `ic` compara todos (misma EDO, misma condición, tiempo desplazado).
3. **Rth negativa avisa, no para.** Solo posible con dependientes; la fórmula diverge y se dice en la traza.

## 3. Bugs cazados

| # | Bug |
|---|---|
| 1 | Permanente por circuito mutilado: el C abierto deja el nudo flotando (KCL 0=0). Va por puerto Thevenin/Norton. |
| 2 | Reducción de una sola R: `fusiones[-1]` inexistente. Camino `_directa`. |
| 3 | `traza or Traza()` con `__len__`: la traza vacía es falsa y se perdían los pasos. |
| 4 | Corto del L con unidad de henrios en la fuente de 0 V. |
| 5 | Corriente del corto negada de más (el V ocupa los nudos en orden). |
| 6 | `evalua` sumaba Fraction con Decimal (TypeError) y aceptaba float por `str()`. |

## 4. Límites honestos

1. **Sin diodos todavía**: el instante exacto de cambio de estado necesita §4.6 (ola 2).
2. **Sin energía disipada**: el balance ½CV² + R = fuentes queda para la ola 2.
3. **Sin segundo orden**: dos almacenadores se rehúsan con alternativa, no se aproximan.
4. **Sin UI**: dominio puro.
