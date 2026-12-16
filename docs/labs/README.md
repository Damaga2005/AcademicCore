# Laboratorios: especificaciones de diseño

> **Revisión documental: 2026-10-18.** Los estados de esta tabla distinguen implementación de certificación. No se ha ejecutado CI en esta revisión; los recuentos históricos deben contrastarse con una ejecución actual antes de declararse vigentes. Se excluye expresamente `CIRCUITS_LAB.md` de esta actualización.
>
> **Actualización 2026-10-23.** La suite completa se ha ejecutado en local (Linux, Python 3.13 y 3.12) y pasa sin fallos: 186 pruebas de Señales (`tests/test_signals*.py`) y 5409 de MathLab (`tests/test_mathlab*.py`). Eso es evidencia de que esas pruebas pasan, no una certificación: el gate de MathLab se ha vuelto a ejecutar después (125 en esa fecha; 131 al 2026-11-19, ver el gate) y CI no ha corrido. Circuitos se documenta en `CIRCUITS_LAB.md` y `docs/gates/GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.
>
> **Actualización 2026-12-16.** Filas de Digital Design Lab y AerospaceLab revisadas (implementación parcial y acotada; ver `DIGITAL_DESIGN_LAB.md`, `docs/gates/GATE-F8Q-FINAL.md` y `COVERAGE_CATALOG.md` §6; y `AEROSPACE_LAB.md`, `AEROSPACE_ESTADO_Y_LIMITACIONES.md` y `COVERAGE_CATALOG.md` §7). Esas revisiones documentales no ejecutaron la suite completa ni CI de GitHub; no declaran certificación nueva.
>
> **Actualización 2026-12-16 (registros de pendientes).** Añadidos a los documentos de SignalsLab, CircuitsLab, PhysicsLab y Digital Design Lab los registros consolidados de pendientes y las auditorías de trazabilidad de sus ramas de auditoría (`*_PENDING_GAPS.md`, `*_TRACEABILITY_AUDIT.md`); los documentos de laboratorio y este índice los enlazan. No se ejecutó la suite completa ni CI de GitHub en esta revisión, y no se declara certificación nueva.

Especificaciones de los laboratorios de la aplicación. Son **documentos de
diseño**, no código: describen qué resuelve cada calculadora, qué pasos muestra,
cómo se verifica cada resultado y en qué fases se entrega. La implementación
vive en `src/academic_core/domain/circuits/`.

| Documento | Laboratorio | Estado de la implementación |
|---|---|---|
| `MATH_LAB.md` | Matemáticas (20 bloques temáticos) | **Implementación amplia, certificación por reconciliar**: 121 era el índice original y 80/125 son ejecuciones históricas del gate (2026-10-09 y 2026-10-23). **Vigente 2026-11-19**: 131 operaciones registradas, `pulido.certifica()` 131/0/0; los estados de familia se reconciliaron en `COVERAGE_CATALOG.md` como `IMPLEMENTADO_SIN_CERTIFICAR` / `IMPLEMENTADO_PARCIAL` salvo M-06 y M-08, certificados en alcance acotado. Sin CI remoto. |
| `CIRCUITS_LAB.md` | Circuitos y dispositivos electrónicos | **En implementación activa; ninguna fase certificada** (fila revisada el 2026-12-08 contra `CIRCUITS_LAB.md` §21.2.2, que prevalece; no se ha ejecutado ninguna suite para esta revisión). Cerradas: CI-0, CI-1, CI-2, CI-3, CI-5; CI-R con salvedades; **CI-4 y CI-7 cerradas con desviaciones el 2026-12-07** (`GATE-CIRCUITS-LAB-CI4-CIERRE.md`: §7.12 con 2 000 piezas en 4 de 5 ejecuciones; `GATE-CIRCUITS-LAB-CI7-CIERRE.md` §8: p90 de §8.15 por encima del tope, aceptado por el usuario). **No cerradas**: CI-6, CI-8, CI-9 (sub-olas hechas; ejercicios reales de DE y CA pasados por el motor en `ci9_ejercicios_reales/`: 1.ª tanda 12 de 44 coinciden, 2.ª tanda 11 más 1 revisión de 67 ejecuciones, 1 discrepancia; catálogos en markdown, no pruebas de pytest; falta el cierre formal), CI-10 y CI-11 (sin gate propio), CI-12 (parcial), CI-13 (conjunto dorado de exámenes reales bloqueado), CI-14 y CI-15 (hechas en su alcance, no cerradas), CI-16 (62 filas: 60 hechas, 2 sin hacer que solo puede hacer el usuario). Regla 11: `CIRCUITS_VALIDACION_OFICIAL.md` (2026-11-29). Familias del catálogo maestro reconciliadas el 2026-12-08 (`COVERAGE_CATALOG.md` §4), con inventario ítem a ítem en `CIRCUITS_INVENTARIO_FAMILIAS.md` (128 viñetas: 117 enlazadas, 49 de ellas con límite; 9 parciales; 2 sin enlace). La última suite completa de Circuitos se detuvo al 37 % el 2026-12-07 (`_cierre_2026-12-07/README.md`): no hay recuento completo vigente. Guía de usuario: `CIRCUITS_GUIA_USUARIO.md`. Ninguna fase tiene la CI de GitHub ejecutada. Registro consolidado de pendientes: [`CIRCUITS_PENDING_GAPS.md`](CIRCUITS_PENDING_GAPS.md) y auditoría de trazabilidad [`CIRCUITS_TRACEABILITY_AUDIT.md`](CIRCUITS_TRACEABILITY_AUDIT.md) (2026-12-16; solo documentación, sin certificación). |
| `SIGNALS_LAB.md` | Señales y sistemas | **Implementado y verificado en la rama `signals/lab-complete`**: 373 tests de señales en verde (0 fallos, 2 skipped), gate global `tools/signals_cert_gate.py` conectado en CI y matriz trazable `SIGNALS_COVERAGE_MATRIX.md` (módulo → servicio → UI → tests → oráculo). Pendiente formal: push/PR a `main` y CI remota. Registro consolidado de pendientes: [`SIGNALS_PENDING_GAPS.md`](SIGNALS_PENDING_GAPS.md) y auditoría de trazabilidad [`SIGNALS_TRACEABILITY_AUDIT.md`](SIGNALS_TRACEABILITY_AUDIT.md) (2026-12-16; solo documentación, sin certificación). |
| `DIGITAL_DESIGN_LAB.md` | Diseño digital y álgebra de Boole | **Especificación aprobada con implementación parcial (revisión documental 2026-12-16; sin suite completa ni CI en esa revisión)**: motor F8-Q de simulación combinacional de 2 estados y retardo cero, analizador lógico, `digital-trace/1`, `digital-circuit/1` y editor combinacional básico con JSON local `digital-design/1` (`tests/test_digital_editor.py`, 6 pruebas; commit `1a079c09` del 2026-10-01, fuera del gate histórico F8-Q). Certificación histórica F8-Q en su alcance (`GATE-F8Q-FINAL.md`). Pendientes: álgebra de Boole simbólica, tabla de verdad y formas canónicas, Karnaugh, Quine-McCluskey/Petrick/Espresso, equivalencia lógica, síntesis, hazards, lógica secuencial, FSM, timing, calculadoras digitales e importación/exportación (ver `COVERAGE_CATALOG.md` §6). Registro consolidado de pendientes: [`DIGITAL_DESIGN_PENDING_GAPS.md`](DIGITAL_DESIGN_PENDING_GAPS.md) y auditoría de trazabilidad [`DIGITAL_DESIGN_TRACEABILITY_AUDIT.md`](DIGITAL_DESIGN_TRACEABILITY_AUDIT.md) (2026-12-16; solo documentación, sin certificación). |
| `AEROSPACE_LAB.md` | Aeroespacial y telecomunicación espacial | **Implementación parcial y amplia, sin certificación (revisión documental 2026-12-16; sin suite completa ni CI)**: 35 requisitos del spec maestro en `AEROSPACE_SPEC_MATRIX.json` (26 IMPLEMENTADO (básico), 5 IMPLEMENTADO, 3 ORÁCULO, 1 PARCIAL); puertas de certificación A-01…A-07 en **NO CERTIFICADO** (`AEROSPACE_CERTIFICACION_A01_A03.md`: 51 pendientes de 151, 87 OFICIAL; `AEROSPACE_CERTIFICACION_A04_A07.md`: 14 de 64, 44 OFICIAL). Estado, límites y detalle por capa: `AEROSPACE_ESTADO_Y_LIMITACIONES.md`; reconciliación: `AEROSPACE_SPEC_RECONCILIACION.md`; familias: `COVERAGE_CATALOG.md` §7. Validación oficial parcial por fuente en `AEROSPACE_VALIDACION_OFICIAL*.md`. Sin CI de GitHub (los jobs no arrancan por billing de la cuenta). |
| `PHYSICS_LAB.md` | Física clásica, moderna y de la ingeniería | **Implementado y auditado** (331 operaciones (auditoría 331/331 el 2026-12-14; matriz de validación externa de 46 casos en `PHYSICS_LAB.md` §9.80) registradas; `audita_laboratorio_fisica()` 309/309 sin fallos, verificado el 2026-12-13): cinemática, dinámica, oscilaciones y ondas, termodinámica, electromagnetismo, óptica y fundamentos cuánticos. Integrado con `units.py` y `mathlab`. Registro consolidado de pendientes: [`PHYSICS_PENDING_GAPS.md`](PHYSICS_PENDING_GAPS.md) y auditoría de trazabilidad [`PHYSICS_TRACEABILITY_AUDIT.md`](PHYSICS_TRACEABILITY_AUDIT.md) (2026-12-16; solo documentación, sin certificación). |

## Cómo se relacionan

Las especificaciones se cruzan entre sí a propósito, y el reparto está escrito
en `MATH_LAB.md` §16 («qué va dónde»). La regla que lo gobierna:

> **El laboratorio de matemáticas ofrece la capa matemática genérica; los demás
> laboratorios no aportan modelos a cambio.** La dependencia va
> `digital → math`, `signals → math`, `circuits → math`, `physics → math`. Nunca al revés.

Para que eso no se rompa, el motor de matemáticas expone el contrato estable de
`MATH_LAB.md` §5.9 (`mathlab.contract.calcular`) y acepta que otro laboratorio
registre su motor como **plug-in de verificación**. La puerta de arquitectura
está en `tests/test_mathlab_arch.py`: si un módulo de `mathlab` llegara a
importar `dsp`, `ac`, `rf` o cualquier otro laboratorio, la prueba falla.

## Dos reglas que atraviesan todas las especificaciones

1. **Nada se muestra como correcto sin un segundo camino independiente**
   (`MATH_LAB.md` §5.3). Un resultado que no se puede comprobar lleva un sello
   `⚠ Solo numérico`, y uno que se contradice lleva `✘ Discrepa`.
2. **La honestidad por encima de la respuesta** (§5.4). Si el motor no sabe
   resolver algo de forma exacta, lo dice y ofrece el valor numérico con su
   error acotado. Nunca redondea un resultado a una fracción «exacta» que no
   sale del cálculo.

## Fases

El orden de entrega de cada laboratorio está en su propio §10. El de matemáticas
es el único con una fase terminada, y su documento de estado es
[`docs/architecture/MATH_LAB_ML0.md`](../architecture/MATH_LAB_ML0.md), que
incluye también la lista explícita de lo que **no** existe todavía.

## Catálogo maestro de cobertura

La cobertura de este laboratorio se audita también en `docs/labs/COVERAGE_CATALOG.md`. Ese catálogo fija el contrato común de familia temática, estados y criterio de completitud; documentar una capacidad no implica que esté implementada.
