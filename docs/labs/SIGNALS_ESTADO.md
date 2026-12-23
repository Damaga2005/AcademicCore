# SignalsLab: estado actual e índice de documentos (2026-12-23)

Punto de entrada. Si otro documento de SignalsLab dice algo distinto sobre el estado, vale este y, para el detalle, la última sección de [`SIGNALS_PENDING_GAPS.md`](SIGNALS_PENDING_GAPS.md). El 2026-12-23 la rama `claude/modest-heisenberg-2ash32` se integra en `main`. Todo lo de abajo es ejecución local: **la CI no se ha ejecutado**.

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

- **865 funciones públicas**, clasificadas por tipo en el inventario. Evidencia (clasificación automática del código de los tests): solución oficial 273, referencia externa (NumPy, SciPy, etc.) 244, valores o identidades escritos en el test 340, 8 con solo propiedades o errores, 0 sin test.
- **Mutación** (`tools/signals_mutation.py`, 2026-12-23, pasada completa sobre 858 funciones más otra sobre las nuevas y modificadas): 865 funciones: en 664 las alteraciones probadas (hasta 2 por función) hacen fallar algún test; en 171, sin operador que alterar, se perturbó el valor devuelto o se borró el cuerpo y algún test falla (prueba más débil); 30 son equivalentes (juicio propio, no demostración); 0 abiertas. La pasada encontró 6 huecos en los tests (ruido blanco y rosa, aliasing, una sección biquad y síntesis y decodificación DTMF), cerrados y comprobados con `--only`.
- **Endurecimiento (2026-12-23):** las entradas públicas fallan con `SignalsError`; alterando un argumento cada vez en llamadas válidas reales, 0 excepciones sin controlar (antes 715 casos en 301 funciones). Contrato en el [README](SIGNALS_LAB_README.md), método y límites en [`SIGNALS_PENDING_GAPS.md`](SIGNALS_PENDING_GAPS.md).
- **Defectos corregidos al hacerlo:** ver la última sección de [`SIGNALS_PENDING_GAPS.md`](SIGNALS_PENDING_GAPS.md).

**Lo que esto no demuestra:** que todos los cálculos sean correctos para toda entrada. El 96 % mide cuánto detectan los tests, no la probabilidad de que no queden errores. Gran parte de los valores esperados no son soluciones oficiales: son identidades o cálculos independientes escritos para estos tests.

## 3. Lo que queda

### 3.1 Descrito en la especificación — construido el 2026-12-23 (ampliación) y qué sigue sin construir

Comprobado contra el árbol el 2026-12-23 tras completar las piezas pendientes de dominio y UI:

- **Construido y verificado en local (sin CI):**
  - `AnalogFilterPrototype` completo (paso bajo, paso alto, paso banda, rechazo de banda y Bessel con orden explícito) + `AnalogFilterRealization` delegado en `circuits/filtros.py` con verificación MNA (`domain/signals/analog_filter_prototype.py`).
  - Suite completa de **25 calculadoras C1–C25** con pasos y sellos (`domain/signals/calculators_suite.py`).
  - Formato canónico de proyecto **`signals-lab/1`** con digest SHA-256 y rechazo cerrado (`domain/signals/project_document.py`).
  - Generador sembrado de ejercicios (10 familias de §21.4) + corrector determinista independiente (incluida corrección de filtros por propiedad y diagnóstico de errores comunes §21.5: `domain/signals/exercise_generator.py`, `domain/signals/exercise_corrector.py`).
  - Guiones de prácticas **P0–P11** (con **P3 y P8 explícitamente reservadas** por D22), verificador de dimensiones matriciales P0, generador de scripts MATLAB (`nc_fitxer.m`) e informes en Markdown/HTML (`domain/signals/practices_guide.py`).
  - Adaptador de entrada **WAV y MP3** vía `ffmpeg` con fallo cerrado `SignalsStatus.UNAVAILABLE` si no hay decodificador (`application/signals_audio_io.py`).
  - **20 pestañas** en `SignalsLabPanel` (23 mixins): añadidas **«18. Calculadoras (C1-C25) y Prototipos»**, **«19. Ejercicios y Correccion»** y **«20. Practicas P0-P11 e Informes»**, cableando también flat-top, sonificación y prototipo/realización analógica (`SIGNALS_UI_TABS.md`).
  - Corrección de portabilidad Windows (`.as_posix()`) en `tools/signals_lab_boundaries.py` (`77 nombres, 0 problemas`).

- **Sigue sin construir o fuera de alcance:**
  - Contenido de **P3 y P8** (reservadas por D22 hasta disponer del material docente).
  - Decodificador MP3 puro en Python sin `ffmpeg` externo; reproducción QtMultimedia multiplataforma (en local sigue `winsound`).
  - Integración del tipo de pregunta «señales» en el banco de preguntas/maestría global (`application/exercise_service.py`) y barra de cadena común entre pestañas.
  - Arquitectura alternativa de nombres de fichero de §3.2 (`generator.py`, `ui/signals_page.py`, `ui/plot/`): existe organizada por tema en `domain/signals/` y `ui/signals_*_tab.py`.

### 3.2 Límites de lo construido

| Ámbito | Límite |
|---|---|
| `AnalogFilterPrototype` | coma flotante, orden ≤ 30; la plantilla se comprueba en rejillas de 4001 puntos, no en toda la banda |
| `waveform_to_signal` | interpolación lineal, sin filtro antialias: lo que supere `fm/2` se pliega |
| Sonificación | nadie la ha escuchado; solo se mide la frecuencia sobre las muestras |
| Flat-top | lóbulo y primer cero medidos en los `L` de las pruebas; con `L` pequeño el lateral empeora (−78 dB con `L = 16`) |
| Lectura inversa de espectros | en el bin de Nyquist solo se recupera `A·|cos φ|`; con Blackman, Kaiser o flat-top no deduce `L` de un cero |
| Cálculo en general | float64 salvo las cadenas RF certificadas ([cota](SIGNALS_FLOAT_DECIMAL_BOUND.md)); el endurecimiento alteró un argumento cada vez, no combinaciones |

### 3.3 Validación y revisiones

| Pendiente | Qué falta |
|---|---|
| CI | no ejecutada ni en la rama ni al integrar en `main` |
| Regla 11: FIR por ventanas | sin caso oficial de coeficientes para Blackman, Kaiser, triangular ni flat-top (búsqueda del 2026-12-23 sin resultado; no exhaustiva) |
| Regla 11: casos ES | de 178 casos: 131 coinciden, 12 erratas de la fuente, 12 parciales, 21 excluidos y 2 sin fuente (cada parcial dice qué falta en el catálogo); ES-33 y ES-40 necesitan audios; ES-85 necesita el PDF del segundo parcial del 23-12-2025; P3 y P8 sin material |
| Regla 11: resto de funciones | las que no están en clase A no tienen solución oficial que las respalde; las cuatro piezas nuevas no la tienen |
| Interfaz y exportación | lectores de pantalla (solo Orca), Safari, impresora, revisión visual por una persona |
| Docencia y equipo | firma de la revisión de estímulos; hardware |

## 4. Últimas comprobaciones (2026-12-23, local)

| Comprobación | Resultado |
|---|---|
| `pytest` sobre `tests/test_signals*.py` y `test_architecture.py` | 4294 ejecutados, 0 fallos, 9 omitidos o con fallo esperado |
| Comparación bit a bit con el código anterior al endurecimiento | 44 935 filas, 0 valores distintos; 1320 filas con entradas extremas pasan a rechazarse. Después se corrigió la amplitud en el bin de Nyquist de la lectura inversa, que sí cambia resultados |
| `python tools/signals_cert_gate.py` | certificado en esa estructura |
| `python -m compileall -q src` | sin errores |
| `tools/signals_lab_boundaries.py` | 77 nombres, 0 problemas |
| Mutación | 865 funciones medidas, 0 abiertas (§2); reproducible con `python tools/signals_mutation.py --progress FICHERO` |
| CI | no ejecutada |
