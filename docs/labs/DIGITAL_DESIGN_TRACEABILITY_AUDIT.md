# Auditoría integral de trazabilidad — Digital Design Lab

Registro consolidado de pendientes funcionales: [DIGITAL_DESIGN_PENDING_GAPS.md](DIGITAL_DESIGN_PENDING_GAPS.md).
**Base:** `main` en `fec4f921821d69689ed9a13e2e6f5e0c64f2279b` (2026-12-16).  
**Tipo:** auditoría documental y estática; no se ejecutaron tests, generadores ni CI.  
**Autoridad:** `DIGITAL_DESIGN_LAB.md` §§1–23; `GATE-F8Q-FINAL.md`; módulos F8-Q y editor actual.

## 1. Resultado ejecutivo

Hay que separar dos productos que la documentación a veces presenta juntos:

1. **Motor F8-Q + analizador lógico:** implementación real, con certificación histórica Q7 y pruebas específicas.
2. **Digital Design Lab completo:** álgebra de Boole paso a paso, tablas de verdad, Karnaugh, Quine–McCluskey/Petrick, síntesis, verificación de equivalencia, temporización avanzada, lógica secuencial/FSM, calculadoras, importación de imagen y persistencia. La propia cabecera de `DIGITAL_DESIGN_LAB.md` dice que la implementación integral **no está acreditada**.

La existencia de F8-Q no acredita DL-0…DL-23. Tampoco se debe confundir reproducibilidad de una traza con corrección lógica de un circuito.

## 2. Estado real por requisitos del usuario

| ID | Requisito | Especificación | Motor / contrato | Servicio / UI | Visualización | Verificación / oráculo | Evidencia y veredicto |
|---|---|---|---|---|---|---|---|
| R1 | Dibujar circuitos con N puertas | §6; objetivo general | `application/digital_design.py`, schema `digital-design/1`; máximo 64 elementos y aridad 8 | `ui/digital_editor.py`; editor de entradas, 7 puertas y cables | Lienzo editable básico | Pruebas específicas de edición: POR AUDITAR en esta pasada | **Parcial.** No equivale a editor ilimitado ni a todas las funciones avanzadas |
| R2 | Simular | §7 | F8-Q `DigitalCircuit`/`DigitalSimulator`, dos estados, eventos, Decimal y retardo cero | `DigitalDesign.build()` → `DigitalAnalysisService.register_design()` → `_circuit()` → `capture()`; el editor añade el diseño a la lista del analizador | `ui/digital_editor.py` y pestaña del analizador | `test_drawn_half_adder_captures_and_replays` y `test_panel_lists_and_captures_a_drawn_circuit` | **Implementado en alcance combinacional F8-Q.** No cubre lógica secuencial, retardos físicos, X/Z ni HDL |
| R3 | Comprobar resultados | §11 | F8-Q verifica integridad/replay de traza; no hay motor de equivalencia de funciones acreditado | Servicio de análisis lógico, no corrector circuito↔expresión | Tabla de transiciones/forma de onda | Repetición/digest no es oráculo de corrección lógica | **No cubierto como requisito completo** |
| R4 | Explicación paso a paso | §12 | `application/explain_service.py` y trazas E0/F8-Q | Integración de explicación genérica; flujo didáctico digital completo: POR AUDITAR | Traza y resaltado causal completo: POR AUDITAR | Tests E0/F8-Q verifican trazas/replay, no catálogo de leyes de Boole | **Parcial / no equivalente a demostración algebraica** |
| R5 | Reconocer circuito desde imagen | §13 | Pipeline local OpenCV/Ollama descrito como diseño; no se acredita motor completo | Importador de imagen y revisión humana: no acreditados | Overlay/confianza por elemento: no acreditados | Dataset de evaluación y métrica: no acreditados | **No implementado según la evidencia localizada** |
| R6 | Tabla de verdad | §5 | Generador desde expresión/circuito/minitérminos: no localizado | UI/edición de tabla: no localizada | Exportación y columnas intermedias: no localizadas | Pruebas de tabla: no acreditadas | **No implementado según la evidencia localizada** |
| R7 | Álgebra de Boole con pasos | §4 | `BoolExpr`, lector, motor de reescritura y verificador: no localizados | Vista de leyes/pasos: no localizada | Traza de demostración: no localizada | Equivalencia por tabla/QM/BDD/SAT: no acreditada | **No implementado según la evidencia localizada** |
| R8 | Calculadoras digitales | §10 | Catálogo de calculadoras previsto; no se localizó paquete `calc/*` | Pestaña/historial: no acreditados | Resultados con pasos: no acreditados | Verificación cruzada: no acreditada | **No implementado según la evidencia localizada** |
| R9 | Cobertura avanzada del tema | §§7–9, 22 | Motor actual de dos estados y retardo cero; sin X/Z/U, retardos, biestables o FSM | Editor básico + analizador F8-Q | Ondas lógicas H/L | Q7 certifica el alcance F8-Q, no el temario completo | **Parcial, alcance muy acotado** |
| R10 | Sugerir capacidades no contempladas | §21 y decisiones | Requisito de producto/documentación | No es una capacidad de motor | N/A | N/A | **Cubierto como especificación, no como función de software** |

## 3. Separación de certificación F8-Q

La documentación de `GATE-F8Q-FINAL.md` declara Q7 como certificación del motor digital + analizador lógico. El gate registra históricamente 3.011 tests pasados, 134 omitidos y 0 fallidos en aquella ejecución completa. Incluye auditoría AST, determinismo con varios `PYTHONHASHSEED`, round-trip de trazas, límites y seguridad.

Eso respalda el alcance F8-Q, que incluye:
- lógica de dos estados LOW/HIGH;
- simulación dirigida por eventos, tiempo Decimal y retardo cero;
- puertas NOT/AND/OR/XOR/NAND/NOR/XNOR;
- estímulos alternantes y patrones;
- `digital-trace/1`, serialización, replay y digest;
- analizador lógico con trigger de flanco de un canal;
- UI de captura, tabla de transiciones y forma de onda.

**Límites explícitos del gate:**
- trigger de un canal y solo flancos RISING/FALLING/BOTH;
- el presupuesto de eventos cuenta los estímulos programados al inicio;
- la UI del analizador captura cuatro circuitos demo;
- no existe en ese alcance un formato de circuito arbitrario persistible `digital-circuit/1`;
- no se cubren X/Z, retardos físicos, glitches, biestables ni FSM.

## 4. Inventario de implementación observado

| Capa | Evidencia localizada | Alcance que sí permite afirmar |
|---|---|---|
| Dominio | `domain/circuits/digital/core.py`, `components.py`, `stimuli.py`, `trace.py`, `replay.py`, `serialization.py`, `analyzer.py` | Motor ideal de dos estados y analizador |
| Aplicación | `application/digital_service.py`, `digital_design.py`, `explain_service.py` | Servicio del analizador, representación editable y explicación genérica |
| UI | `ui/logic_analyzer.py`, `ui/waveform.py`, `ui/digital_editor.py` | Analizador y editor visual básico |
| Tests/gates | `test_f8q1_digital_core.py`, `test_f8q4_digital_trace_serialization.py`, `test_f8q5_logic_analyzer.py`, `test_f8q6_f15_logic_analyzer.py`, `test_f8q7_certification.py` | Certificación F8-Q, no todas las fases DL |
| Diseño pendiente | `DIGITAL_DESIGN_LAB.md` §§4–18 | Contrato objetivo, no prueba de implementación |

## 5. Estado de fases DL-0…DL-23

| Fase | Entregable previsto | Evidencia actual | Estado de auditoría |
|---|---|---|---|
| DL-0 | BoolExpr, parser, tabla, canónicas, DRC básico | Editor y motor F8-Q no aportan esos componentes | **No acreditada** |
| DL-1 | Álgebra paso a paso y leyes | No se localizó motor de reescritura | **No acreditada** |
| DL-2 | Karnaugh, QM/Petrick y síntesis | No se localizó implementación | **No acreditada** |
| DL-3 | Editor avanzado | Existe editor básico; faltan varias operaciones descritas | **Parcial** |
| DL-4 | Equivalencia, contraejemplos, testbench | Replay F8-Q no es equivalencia lógica | **No acreditada** |
| DL-5 | Retardos y lógica X/Z/U | F8-Q es 0/1, retardo cero | **No acreditada** |
| DL-6 | Calculadoras | No se localizó paquete | **No acreditada** |
| DL-7 | Explicación/retroceso general | Existe explicación E0, no flujo digital integral | **Parcial / no acreditada como fase** |
| DL-8 | Latches, flip-flops, contadores y FSM | No se localizaron componentes secuenciales | **No acreditada** |
| DL-9 | Biblioteca MSI y aritmética | Solo puertas básicas en el editor | **No acreditada** |
| DL-10 | BLIF/PLA/CSV/VCD y exportación | Serialización de traza no equivale a import/export de diseño | **No acreditada** |
| DL-11 | Imagen → circuito local | No se localizó pipeline ejecutable | **No acreditada** |
| DL-12 | Persistencia y ejercicios | JSON/manual no acredita proyectos/versionado/corrector | **No acreditada** |
| DL-13 | Pulido y certificación integral | F8-Q certificado, DL completo no | **No acreditada** |
| DL-14 | Secuencial avanzado | No localizado | **No acreditada** |
| DL-15 | CMOS y temporización eléctrica | No localizado como flujo DL | **No acreditada** |
| DL-16 | ASM y camino de datos | No localizado | **No acreditada** |
| DL-17 | Memorias y lógica programable | No localizado | **No acreditada** |
| DL-18 | Plantilla de ejercicios | Especificación | **No acreditada** |
| DL-19 | Test, consumo y segmentación | Especificación | **No acreditada** |
| DL-20 | Procesado digital | Dependencias con Signals descritas, realización DL no acreditada | **No acreditada** |
| DL-21 | CPU educativa | Especificación | **No acreditada** |
| DL-22 | Códigos como hardware | Matemática delegada a MathLab; realización DL no acreditada | **No acreditada** |
| DL-23 | Placa DE2 virtual | Especificación | **No acreditada** |

## 6. Hallazgos y prioridades

1. No presentar el estado F8-Q como «Diseño Digital completo».
2. La primera fase con valor real es DL-0: parser/AST de expresiones, tabla de verdad y contrato canónico.
3. Implementar equivalencia antes de publicar simplificaciones como correctas: la reproducibilidad de la traza no basta.
4. Mantener el motor F8-Q certificado intacto; ampliar mediante un motor nuevo versionado, tal como prescribe §7.
5. Integrar el editor con un servicio que simule diseños arbitrarios, en lugar de limitar el analizador a demos.
6. Añadir pruebas de UI para el editor y verificar guardado/carga de `digital-design/1`.
7. Añadir matrices de límites, dominios y oráculos por cada fase DL, con criterios de aceptación medibles.

## 7. Alcance de esta entrega

- Auditoría documental/estática y nuevo ledger; no cambia el motor ni el gate F8-Q.
- No se ejecutaron tests ni CI.
- «No acreditada» significa que no se encontró evidencia suficiente en la documentación/código inspeccionados; no es una afirmación metafísica de inexistencia en cualquier rama no fusionada.


## 8. Segunda pasada: integración y calidad de pruebas

### 8.1 Corrección de un hallazgo anterior
La primera versión de esta auditoría decía que el flujo de simulación de circuitos arbitrarios no estaba integrado. Esa afirmación era demasiado amplia y se corrige aquí:
- `DigitalAnalysisService.register_design()` valida el diseño con `build()`, crea una copia aislada mediante JSON y lo registra como `usr:<nombre>`.
- `_circuit()` reconstruye el `DigitalCircuit` del diseño registrado; `capture()` lo envía a `LogicAnalyzer`.
- `DigitalEditorPage.apply()` emite la clave para que el selector del analizador la ofrezca.
- `tests/test_digital_editor.py` contiene una prueba de medio sumador que captura y verifica replay, y una prueba de integración con `AcademicMainWindow` que aplica un diseño, lo selecciona y captura desde la UI.
- Por tanto, la simulación de diseños combinacionales dibujados **sí está integrada** en el alcance del motor F8-Q.

### 8.2 Persistencia y alcance del editor
- El editor permite guardar/abrir JSON `digital-design/1` mediante diálogos locales; el test cubre round-trip y rechazo de JSON/schema inválidos.
- No se ha acreditado integración con la persistencia de proyectos académicos, versionado de diseños, historial de ejercicios o sincronización entre dispositivos. Es persistencia local de fichero.
- Límites observados: 64 elementos, aridad máxima 8, siete tipos de puerta más INPUT; no hay biblioteca MSI, buses, terminales de salida dedicados ni editor con el conjunto avanzado del spec.

### 8.3 Robustez de entradas del formato
`DigitalDesign.set_stimulus()` valida el modo, los números temporales, el recuento de estímulos toggle y el alfabeto de patrones. Sin embargo:
- no valida que `initial` y `first` sean exactamente LOW/HIGH; otros valores se interpretan silenciosamente como LOW al construir el circuito;
- `count` se convierte con `int()` sin normalizar todos los errores a `ValidationError`, y no se valida con la misma regla en modos const/pattern;
- las coordenadas y otros campos cargados del JSON merecen un esquema estricto adicional.
Estas son brechas de validación del editor, no fallos demostrados del simulador F8-Q.

### 8.4 Verificación: separar tres preguntas
1. **¿La traza se reproduce?** Sí: F8-Q Q4 verifica serialización/replay/digest y la UI presenta la captura.
2. **¿El circuito implementa la tabla de verdad esperada?** No hay todavía un verificador general de equivalencia circuito↔expresión/circuito↔circuito para el laboratorio completo.
3. **¿El procedimiento algebraico es correcto y está demostrado?** No está acreditado un motor de leyes de Boole con certificado de cada paso.
La prueba `verify()` de `DigitalAnalysisService` pertenece al punto 1, no sustituye 2 ni 3.

### 8.5 Suite observada
`tests/test_digital_editor.py` contiene seis pruebas: rechazo de diseños incompletos, reglas de edición, JSON round-trip, captura/replay de medio sumador, gestos del lienzo y flujo integrado en la ventana principal. Es evidencia de integración real, pero no una suite de equivalencia lógica, álgebra, lógica secuencial o DRC avanzado.

### 8.6 Documentación F8-Q desactualizada
`GATE-F8Q-FINAL.md` todavía afirma en sus limitaciones que la UI solo captura cuatro demos y que hace falta un editor. Esa frase describe el estado anterior a la extensión del editor digital. Se añade una nota de supersesión con las pruebas actuales; no se reescribe retroactivamente la certificación histórica Q7.

## 6. Correcciones de validación añadidas en la rama de seguimiento (2026-12-16)

Se endurece el contrato de estímulos:
- `initial` y `first` deben ser exactamente `LOW` o `HIGH`; no se permite que valores arbitrarios se conviertan implícitamente en LOW.
- `count` del modo toggle debe ser un entero real (no booleano, float, decimal textual ni otro tipo coercible) dentro de 1…1000.
- Los campos ausentes del estímulo serializado se rechazan con `ValidationError` en lugar de propagar `KeyError`.
- La actualización se valida antes de mutar el elemento, preservando el estado ante entradas inválidas.

Se añaden pruebas para valores lógicos incorrectos, límites y tipos de count, atomicidad y JSON incompleto. **No se han ejecutado tests ni CI.** Esto no amplía las capacidades del editor ni certifica la equivalencia lógica.


## 7. Validación estricta del documento digital-design/1 (2026-12-16)

La carga JSON ahora valida la estructura raíz, los campos permitidos, nombre, tipos de contenedor, IDs, coordenadas finitas, aridad entera, formato de cada conexión y unicidad de pin destino. Se eliminan coerciones silenciosas como convertir un pin decimal a entero o aceptar coordenadas textuales. Las operaciones de acceso y desconexión de pines también validan tipo y rango.

Las actualizaciones de estímulos rechazan campos desconocidos y mantienen la atomicidad: el estado solo cambia después de validar la entrada completa. Se añaden pruebas para coordenadas no finitas, IDs mal formados, campos extra, topologías con pin duplicado y operaciones de pin inválidas. No se han ejecutado.
