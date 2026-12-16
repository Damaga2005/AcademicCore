# Auditoría integral de trazabilidad — Digital Design Lab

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
| R2 | Simular | §7 | F8-Q `DigitalCircuit`/`DigitalSimulator`, 0/1, eventos, Decimal, retardo cero | `DigitalAnalysisService` integra demos del analizador; el editor construye un circuito pero la UI del analizador se documenta con demos | `ui/logic_analyzer.py`, `ui/waveform.py` | Q5/Q6/Q7 y replay | **Parcial.** El motor está certificado; el flujo de simulación arbitraria desde editor no queda acreditado como integrado |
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
