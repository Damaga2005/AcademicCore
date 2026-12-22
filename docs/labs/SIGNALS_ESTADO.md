# SignalsLab: estado actual e índice de documentos (2026-12-22)

Punto de entrada. Si otro documento de SignalsLab dice algo distinto sobre el estado, vale este y, para el detalle, la última sección de [`SIGNALS_PENDING_GAPS.md`](SIGNALS_PENDING_GAPS.md). Rama `claude/modest-heisenberg-2ash32`. Todo lo de abajo es ejecución local: **la CI no se ha ejecutado**.

## 1. Documentos por tipo, en orden de lectura

| Nº | Tipo | Documento | Qué contiene | Cómo se mantiene |
|---:|---|---|---|---|
| 1 | Estado | este documento | resumen y orden | a mano |
| 2 | Especificación | [`SIGNALS_LAB.md`](SIGNALS_LAB.md) | diseño, decisiones D1–D24, convenciones | a mano; las cifras fechadas son históricas |
| 3 | Manual | [`SIGNALS_LAB_README.md`](SIGNALS_LAB_README.md) | módulos, fachada, interfaz | a mano |
| 4 | Manual | [`SIGNALS_UI_TABS.md`](SIGNALS_UI_TABS.md) | catálogo de pestañas | a mano, verificado por tests |
| 5 | Inventario | [`SIGNALS_FUNCTION_INVENTORY.md`](SIGNALS_FUNCTION_INVENTORY.md) | las funciones por 16 tipos, clase de evidencia y mutación | generado |
| 6 | Inventario | [`SIGNALS_LAB_BOUNDARIES.md`](SIGNALS_LAB_BOUNDARIES.md) | fronteras con otros Labs | generado |
| 7 | Inventario | [`SIGNALS_DATA_CONTRACT.md`](SIGNALS_DATA_CONTRACT.md) | adquisición y procedencia | generado en parte |
| 8 | Inventario | [`SIGNALS_MEDIA_PROFILES.md`](SIGNALS_MEDIA_PROFILES.md) | perfiles multimedia admitidos | generado (no editar a mano) |
| 9 | Cobertura | [`SIGNALS_COVERAGE_MATRIX.md`](SIGNALS_COVERAGE_MATRIX.md) | módulo → servicio → UI → tests | a mano |
| 10 | Cobertura | [`SIGNALS_EDGE_MATRIX.md`](SIGNALS_EDGE_MATRIX.md) | familia × caso de borde | generado (no editar a mano) |
| 11 | Cobertura | [`SIGNALS_MONTE_CARLO_INVENTORY.md`](SIGNALS_MONTE_CARLO_INVENTORY.md) | Monte Carlo frente a teoría | generado (no editar a mano) |
| 12 | Cobertura | [`SIGNALS_FLOAT_DECIMAL_BOUND.md`](SIGNALS_FLOAT_DECIMAL_BOUND.md) | redondeo certificado float ↔ Decimal | a mano |
| 13 | Exámenes (regla 11) | [`SIGNALS_ES_CASE_CATALOGUE.md`](SIGNALS_ES_CASE_CATALOGUE.md) | estado caso a caso | generado (no editar a mano) |
| 14 | Exámenes (regla 11) | [`SIGNALS_REGLA11_AUDITORIA.md`](SIGNALS_REGLA11_AUDITORIA.md) | «el motor resuelve, la prueba comprueba» | generado (no editar a mano) |
| 15 | Exámenes (regla 11) | [`TANDA1`](SIGNALS_EXAMENES_TANDA1.md), [`TANDA2`](SIGNALS_EXAMENES_TANDA2.md), [`TANDA3`](SIGNALS_EXAMENES_TANDA3.md), [`GLOBAL`](SIGNALS_EXAMENES_GLOBAL.md) | registro de cada tanda | histórico |
| 16 | Revisión | [`SIGNALS_RENDERER_AUDIT.md`](SIGNALS_RENDERER_AUDIT.md) | fidelidad de las gráficas | a mano |
| 17 | Revisión | [`SIGNALS_STIMULUS_REVIEW.md`](SIGNALS_STIMULUS_REVIEW.md) | estímulos de las pestañas (falta firma docente) | a mano |
| 18 | Auditorías fechadas | [`2026-12-11`](SIGNALS_LAB_AUDIT_2026-12-11.md), [`trazabilidad`](SIGNALS_TRACEABILITY_AUDIT.md) | foto de su fecha | histórico |
| 19 | Pendientes | [`SIGNALS_PENDING_GAPS.md`](SIGNALS_PENDING_GAPS.md) | huecos, correcciones y límites | a mano |

## 2. Qué se ha comprobado sobre el motor

- **855 funciones públicas**, clasificadas por tipo en el inventario. Evidencia (clasificación automática del código de los tests): solución oficial 269, referencia externa (NumPy, SciPy, etc.) 239, valores o identidades escritos en el test 341, 6 con solo propiedades o errores, 0 sin test.
- **Mutación:** 694 funciones tienen algún operador o constante que alterar; en 666 (96,0 %) las alteraciones probadas (hasta 2 por función) hacen fallar algún test y en las otras 28 no cambian el resultado (motivo anotado, juicio propio). En las 161 restantes se perturbó el valor devuelto o se borró el cuerpo y algún test falla; es una prueba más débil.
- **Mutación, pasada con `tools/signals_mutation.py` (2026-12-22, motor optimizado):** 855 funciones: 649 detectadas, 164 comprobadas por la salida, 25 equivalentes y **17 abiertas**. Sustituye a las cifras de la línea anterior. La herramienta excluye algunos ficheros de test (`boundaries`, `media_profiles`, entre otros), Reejecutadas las 17 contra esos ficheros: 3 sí las caza un test de comportamiento excluido (`media_profiles:profile`, `s_parameters:s_matrix_series_z`, `s_parameters:s_matrix_shunt_y`) y **14 no las caza ningún test de comportamiento** de esa selección; no se ha decidido si alguna es equivalente.
- **Defectos corregidos al hacerlo:** ver la última sección de [`SIGNALS_PENDING_GAPS.md`](SIGNALS_PENDING_GAPS.md).

**Lo que esto no demuestra:** que todos los cálculos sean correctos para toda entrada. El 96 % mide cuánto detectan los tests, no la probabilidad de que no queden errores. Gran parte de los valores esperados no son soluciones oficiales: son identidades o cálculos independientes escritos para estos tests.

## 3. Pendiente

| Pendiente | Qué falta |
|---|---|
| Mutación | 14 funciones abiertas sin test que las cace y 3 por ficheros que la herramienta excluye (§2) |
| CI | no ejecutada (bloqueo de facturación de GitHub) |
| Regla 11: FIR por ventanas | sin caso oficial de coeficientes para Blackman, Kaiser y triangular |
| Regla 11: casos ES | ES-33 y ES-40 necesitan audios; P3 y P8 sin material; los excluidos, en el catálogo |
| Regla 11: resto de funciones | las que no están en clase A no tienen solución oficial que las respalde |
| Interfaz y exportación | lectores de pantalla (solo Orca), Safari, impresora, revisión visual por una persona |
| Docencia y equipo | firma de la revisión de estímulos; hardware |

## 4. Últimas comprobaciones (2026-12-22, local)

| Comprobación | Resultado |
|---|---|
| `pytest` sobre `tests/test_signals*.py`, en 3 partes | 4025 pasan, 3 saltados, 6 fallos esperados (erratas de la fuente) y 2 fallos por documentos generados desfasados, ya regenerados |
| `pytest` sobre los 18 ficheros que leen documentos, más `test_architecture.py`, tras regenerarlos | 1117 pasan, 3 saltados |
| `python tools/signals_cert_gate.py` | certificado en esa estructura |
| `python -m compileall -q src` | sin errores |
| `tools/signals_lab_boundaries.py` | 77 nombres, 0 problemas |
| `pytest` sobre `tests/test_signals*.py` tras la optimización del motor | 4026 pasan, 3 saltados, 6 fallos esperados y 1 fallo por el documento de fronteras desfasado, ya regenerado |
| Mutación | reproducible con `python tools/signals_mutation.py --progress FICHERO` (unas 3 horas); repetida sobre el motor optimizado: 17 abiertas (§2) |
| CI | no ejecutada |
