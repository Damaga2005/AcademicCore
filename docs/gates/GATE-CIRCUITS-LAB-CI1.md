# Gate: CI-1 Motor de pasos y solvers DC

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §4 · Código: `src/academic_core/domain/engineering/circuits/{pasos,perfil,selector,metodo_*,verificacion,solver}.py`

Este gate certifica el motor de resolución DC con pasos: clasificar, elegir método con justificación, hipótesis, resolver, verificar por segundo camino y sellar. No certifica transitorios (CI-2), dispositivos (CI-9) ni simbólico (§4.11, laguna declarada).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Tubería §4.2 completa en DC | ✔ | `solver.resolver_dc`: CLASSIFY→CHOOSE→ASSUME→FORMULATE→SOLVE→RESULT→VERIFY |
| 7 métodos DC con interfaz común | ✔ | SERIE_PARALELO, MILLMAN, NODAL, MALLAS, MNA, SUPERPOSICION, THEVENIN/NORTON |
| Justificación de método (§4.5) | ✔ | `motivo` + `motivo_no` (descartados con coste) en cada elección |
| Hipótesis registradas | ✔ | linealidad CONFIRMADA; Thevenin anula fuentes (paso explícito) |
| Segundo camino + sello (§4.12) | ✔ | NODAL↔MNA cruzados; KCL/KVL/Tellegen por `invariantes`; discrepancia = error interno, nunca se muestra |
| Traza E0 | ✔ | `Traza.a_e0()` a `symbolic/steps.py` sin tocarlo |
| Determinismo | ✔ | mismo digest en dos corridas, probado |
| Mensajes en castellano con alternativa | ✔ | C→CI-2, D/Q/M/J→CI-9, sin ref→dónde, forzado imposible→propuesta |

**30 pruebas** en `tests/test_circuits_ci1.py`.

## 2. Decisiones tomadas al hacerlo

1. **Las mallas son ciclos fundamentales, no ventanas planas.** Cualquier base de ciclos vale para mallas; la planaridad solo decide qué dibujaría un alumno. Se dice en la traza. Sin fuentes de corriente (harían falta supermallas: se rehúsa con alternativa).
2. **NODAL con supernudo y restricciones aplazadas.** Una V entre nudos no referencia funde KCL; si un miembro quedó fijo por fuente a ref, la restricción sobrante se comprueba post-resolución y el conflicto es `INCONSISTENT`.
3. **Las corrientes de fuente salen por KCL hasta punto fijo** (cualquiera de los dos terminales vale), no de una en una: dos V compartiendo nudo bloqueaban el cálculo secuencial.
4. **Thevenin es del puerto tal cual** (con carga si la hay): 6 V/1 k con R3 cargando, 8 V/4.3 k sin ella. Quitar la carga sería presumir la intención del ejercicio.
5. **MNA y superposición dan Decimal de presentación**: la comparación usa tolerancia 1e-9; los exactos (nodal, mallas, reducción, Millman) clavan la fracción.
6. **Los equivalentes usan los exactos del motor** (`_v_th_exact`), no los Quantity de presentación.

## 3. Bugs cazados por la propia red

Seis, todos en código nuevo, cuatro con signo equivocado (la familia cara):

| # | Bug |
|---|---|
| 1 | KCL nodal con factor de pin-orden inventado: n2=48 en vez de 16/3 |
| 2 | Término mutuo de mallas restado en vez de sumado (el error de `doble_malla` del gate CI-0, otra vez: 7/3 y 13/9) |
| 3 | Nudo medio de Millman con signo mal cuando la R va primera |
| 4 | Corriente de fuente V en Millman al revés (KCL en el medio lo fija) |
| 5 | Chequeo KCL de reducción con doble negación |
| 6 | `SLEW_RATE` heredado de la vuelta anterior (ya anotado en CHANGELOG) |

Los tests que fijaban valores intermedios malos (`In=1/500`, `Vth=8` con carga) se corrigieron contra el MNA, no al revés: el oráculo manda.

## 4. Límites honestos

1. **Sin simbólico (§4.11).** Todo es numérico exacto; las expresiones (`R1//R2`, `Av0`) llegan con el MNA simbólico de CI-2/CI-9.
2. **MALLAS sin fuentes de corriente ni dependientes**; NODAL sin dependientes/op-amp. Lo general es MNA y el selector lo dice con costes.
3. **MILLMAN y REDUCCION en su dominio estricto** (par con referencia / una fuente reducible); fuera, se rehúsan con alternativa, no aproximan.
4. **KVL solo en lazos sin ambigüedad** (un par de nudos, una rama) y sin fuentes de corriente; el resto lo cubren KCL y Tellegen.
5. **NUMERICO existe y no se produce** en DC exacto: está para CI-2 en adelante.
6. **Sin UI**: dominio puro, como CI-0. La primera pantalla sale con CI-8/CI-14.
