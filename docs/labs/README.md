# Laboratorios: especificaciones de diseño

> **Revisión documental: 2026-10-18.** Los estados de esta tabla distinguen implementación de certificación. No se ha ejecutado CI en esta revisión; los recuentos históricos deben contrastarse con una ejecución actual antes de declararse vigentes. Se excluye expresamente `CIRCUITS_LAB.md` de esta actualización.
>
> **Actualización 2026-10-23.** La suite completa se ha ejecutado en local (Linux, Python 3.13 y 3.12) y pasa sin fallos: 186 pruebas de Señales (`tests/test_signals*.py`) y 5409 de MathLab (`tests/test_mathlab*.py`). Eso es evidencia de que esas pruebas pasan, no una certificación: el gate de MathLab se ha vuelto a ejecutar después (125 en esa fecha; 131 al 2026-11-19, ver el gate) y CI no ha corrido. Circuitos se documenta en `CIRCUITS_LAB.md` y `docs/gates/GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.

Especificaciones de los laboratorios de la aplicación. Son **documentos de
diseño**, no código: describen qué resuelve cada calculadora, qué pasos muestra,
cómo se verifica cada resultado y en qué fases se entrega. La implementación
vive en `src/academic_core/domain/circuits/`.

| Documento | Laboratorio | Estado de la implementación |
|---|---|---|
| `MATH_LAB.md` | Matemáticas (20 bloques temáticos) | **Implementación amplia, certificación por reconciliar**: 121 era el índice original y 80/125 son ejecuciones históricas del gate (2026-10-09 y 2026-10-23). **Vigente 2026-11-19**: 131 operaciones registradas, `pulido.certifica()` 131/0/0; los estados de familia se reconciliaron en `COVERAGE_CATALOG.md` como `IMPLEMENTADO_SIN_CERTIFICAR` / `IMPLEMENTADO_PARCIAL` salvo M-06 y M-08, certificados en alcance acotado. Sin CI remoto. |
| `CIRCUITS_LAB.md` | Circuitos y dispositivos electrónicos | **En implementación activa** (revisado 2026-11-13). El estado por fase está en su §21.2.2, que prevalece. Cerradas o hechas: CI-0, CI-1, CI-2, CI-3, CI-5; CI-R cerrada con salvedades. **No cerradas**: CI-4, CI-6, CI-7 (inventario `CIRCUITS_CI7_MATRIX.md`: tras la ola 43, 51 hechas, 1 parcial, 1 hueco, 3 fuera, 1 no verificable), CI-8, CI-9 (sub-olas hechas, falta el cierre formal), CI-10, CI-11, CI-12 (parcial), CI-13 (olas 1–12 y cierre de lo abierto, 2026-11-15; bloqueado el conjunto dorado de exámenes reales), CI-14 (hecha en su alcance el 2026-11-15, no cerrada; `GATE-CIRCUITS-LAB-CI14.md`), CI-15 (hecha en su alcance el 2026-11-15, no cerrada: CI de GitHub sin ejecutar, Windows/macOS y OneDrive sin probar, ficheros reales de otras marcas, una fila «parcial» tras el 2026-11-23; `GATE-CIRCUITS-LAB-CI15.md`), CI-16 (empezada el 2026-11-23: matriz `CIRCUITS_CI16_MATRIX.md`, 31 de 62 filas hechas, 9 parciales, 2 sin hacer y 20 «previo» el 2026-11-25). Guía de usuario: `CIRCUITS_GUIA_USUARIO.md`. Ninguna fase tiene la CI de GitHub ejecutada. |
| `SIGNALS_LAB.md` | Señales y sistemas | **Implementado; recuento y certificación actual pendientes de reconciliar**: la ficha histórica registraba 91 tests el 2026-10-16, pero hubo integración/cambios el 2026-10-17. No se publica un total vigente hasta repetir la suite. Capacidades documentadas: STFT, multirate, cuantización, DTMF y estimador Welch PSD. |
| `DIGITAL_DESIGN_LAB.md` | Diseño digital y álgebra de Boole | **DL-0, DL-1, DL-2, DL-3, DL-4 y DL-6 hechas en su alcance (2026-11-27/29), no certificadas (sin CI)**: expresiones, lector con notación de origen, tabla de verdad (desde expresión y desde circuito), canónicas, DRC, catálogo de leyes autovalidado, reducción algebraica con pasos verificados (SOP/POS), modo asistido, pestaña «Álgebra»; mapas de Karnaugh de 2 a 6 variables, Quine-McCluskey + Petrick con mínimo certificado y todas las soluciones, multisalida, síntesis AND-OR/OR-AND/NAND/NOR/AOI/OAI con fan-in, Espresso, multinivel, MUX/decodificador/ROM, pestañas «Tabla de verdad» y «Karnaugh y síntesis» (matrices `DIGITAL_DL0_MATRIX.md`, `DIGITAL_DL1_MATRIX.md`, `DIGITAL_DL2_MATRIX.md`, `DIGITAL_DL3_MATRIX.md` (editor avanzado: deshacer, zoom, selección múltiple, portapapeles, buses, etiquetas, salidas, IEC/ANSI, DRC en vivo, galería), `DIGITAL_DL4_MATRIX.md` (equivalencia tabla/BDD/SAT, banco de pruebas, aserciones, ATPG, pestaña «Comprobación»); `DIGITAL_DL6_MATRIX.md` (calculadoras de §10: bases, enteros con signo, Booth, Gray, BCD, paridad, Hamming, CRC, coma fija, IEEE 754 exacto, códigos de línea, UTF-8, tiempos, costes); regla 11: 137 casos oficiales, 136 coinciden y 1 discrepa por un error de la solución oficial, `DIGITAL_VALIDACION_OFICIAL.md`). Pendiente: subcircuitos y bloques MSI (DL-9), motor con retardos (DL-5), secuencial y FSM. |
| `AEROSPACE_LAB.md` | Aeroespacial y telecomunicación espacial | **Especificación de diseño**: mecánica orbital (Kepler, Hohmann, perturbaciones $J_2$), balance de enlace y satcom. |
| `PHYSICS_LAB.md` | Física clásica, moderna y de la ingeniería | **Especificación de diseño**: cinemática, dinámica, oscilaciones y ondas, termodinámica, electromagnetismo, óptica y fundamentos cuánticos. Integrado con `units.py` y `mathlab`. |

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
