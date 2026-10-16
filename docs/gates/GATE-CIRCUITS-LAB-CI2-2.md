# Gate: CI-2 ola 2 — Diodos a tramos con estados comprobados

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.6 (solo D; Q/M/J/O con CI-9) · Código: `src/academic_core/domain/engineering/circuits/tramos.py`

Segunda ola de CI-2: enumeración de estados de diodo (ideal, Vγ, Vγ+Rs) con comprobación numérica por estado. De paso endurece CI-1: el segundo camino NODAL fallaba con dos fuentes (corrientes acopladas) y con nudos fijos (KCL combinada inválida).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Enumeración 2^n con tope | ✔ | n ≤ 8 o Newton sin pasos; 9 diodos → error con alternativa |
| Orden con heurística justificada | ✔ | Vth con el diodo quitado; el que supera Vγ va primero |
| ON/OFF comprobados con números | ✔ | ON: i(A→K) ≥ 0; OFF: Vth ≤ Vγ por puerto (quitar flota: no confirma) |
| REFUTADA con contraejemplo | ✔ | cada estado fallido lleva el valor que lo contradice |
| INCONSISTENT_MODEL con intentos | ✔ | `ModeloInconsistente` con los 2^n motivos |
| Frontera exacta avisa | ✔ | v == Vγ cuadra por los dos lados → alternativas = 1 |
| Vγ+Rs con nudo medio propio | ✔ | (10−0.7)/1100 exacto |

**12 pruebas** en `tests/test_circuits_ci2_tramos.py`.

## 2. Decisiones

1. **OFF por puerto, no por mutilado.** Quitar el diodo flota nudos y flotar no confirma nada; la Vth en sus bornes sí decide.
2. **Sustitutas rastreadas.** La corriente A→K se lee de la fuente sustituta (+ en A), no por KCL posterior.
3. **Sin exponencial aquí.** Shockley va por Newton (existe); el puente tramos↔Newton con tolerancia informada queda anotado (§4.12).

## 3. Endurecimiento de CI-1 (de regalo, exigido por los tests)

| # | Fallo | Arreglo |
|---|---|---|
| 1 | NODAL: dos V compartiendo nudo bloqueaban el punto fijo | KCL en cualquiera de los dos terminales |
| 2 | NODAL: KCL combinada con miembro fijo incluía corrientes desconocidas | propagar fijos primero; KCL solo donde cierra; resto aplazado a post-chequeo |
| 3 | NODAL: ramas V que ni tocan el nudo entraban en su KCL | guarda de toque |
| 4 | `analyze_thevenin/norton` no lanzan: devuelven estado | `_exige` mapea estado→excepción (incluido INCONSISTENT) en thevenin, tramos y transitorio |

## 4. Límites honestos

1. **Sin t* todavía** (§4.7.7): el instante de cambio de estado en transitorios es la ola 3.
2. **Sin BJT/MOS**: §4.6 completo llega con CI-9.
3. **Sin característica vo(vi)**: barridos con rupturas, para CI-13.
