# Registro consolidado de pendientes — Digital Design Lab

**Corte documental:** 2026-12-16.  
**Base auditada:** `main` en `fec4f921821d69689ed9a13e2e6f5e0c64f2279b`; seguimiento en `audit/digital-design-traceability`.  
**Fuentes:** [DIGITAL_DESIGN_LAB.md](DIGITAL_DESIGN_LAB.md) §§1–23, [DIGITAL_DESIGN_TRACEABILITY_AUDIT.md](DIGITAL_DESIGN_TRACEABILITY_AUDIT.md), [COVERAGE_CATALOG.md](COVERAGE_CATALOG.md) §6, [GATE-F8Q-FINAL.md](../gates/GATE-F8Q-FINAL.md).

> La certificación F8-Q es real para su alcance, pero no certifica el Digital Design Lab completo. Este registro conserva esa separación.

## 1. Estado implementado que no debe confundirse con el alcance total

- Motor F8-Q y analizador lógico: lógica combinacional de dos estados LOW/HIGH, eventos con tiempo Decimal y retardo cero, siete puertas básicas, trazas serializables, replay/digest y analizador lógico.
- Editor de circuitos combinacionales dibujados integrado con el servicio de análisis: entradas, siete tipos de puerta y cables; límite observado de 64 elementos y aridad máxima 8.
- JSON local `digital-design/1`, captura/replay y flujo integrado en la ventana principal.
- PR #322 endurece validación de coordenadas, aridad, pines, nombres, estímulos y JSON. Las pruebas nuevas no se han ejecutado en esta rama.

## 2. Funcionalidades pendientes por bloque curricular

### DDL-GAP-01 — Álgebra de Boole y representación (DL-0 / D-01 / D-02)
No está acreditado un motor de álgebra de Boole paso a paso. Falta:
- AST/representación canónica de expresiones y parser robusto.
- Normalización de expresiones, formas SOP/POS, minterms/maxterms y notación.
- Catálogo de leyes de Boole con justificación de cada reescritura y traza reproducible.
- Conversión entre expresión, circuito, tabla de verdad y representaciones canónicas.
- Simplificación con reglas de coste y explicación de por qué cada paso preserva equivalencia.

### DDL-GAP-02 — Tablas de verdad, Karnaugh y minimización (DL-2 / D-03 / D-04)
- Generación de tablas desde expresión, circuito, minitérminos y maxitérminos.
- Columnas intermedias, agrupaciones, don't-care y exportación.
- Mapas de Karnaugh para las variables permitidas, agrupaciones válidas y explicación paso a paso.
- Quine–McCluskey completo, selección de implicantes primos y Petrick para cobertura mínima.
- Manejo de múltiples soluciones mínimas, costes alternativos y casos de explosión combinatoria.
- Verificación de cada resultado contra tabla de verdad independiente.

### DDL-GAP-03 — Equivalencia, síntesis y hazards (DL-4 / D-05 / D-06 / D-07)
- Verificador general circuito↔expresión y circuito↔circuito.
- Contraejemplo mínimo cuando dos funciones difieren.
- Segundo método independiente (tabla exhaustiva, BDD, SAT u otro) y certificado verificable.
- Síntesis desde especificación a circuito, selección de arquitectura y minimización de puertas/profundidad.
- Detección de hazards estáticos/dinámicos, análisis de transiciones y propuestas de eliminación.
- DRC lógico/estructural: entradas flotantes, salidas sin uso, ciclos, fan-in/fan-out, pines incompatibles y conflictos.

### DDL-GAP-04 — Simulación ampliada y temporización (DL-5 / D-10 / D-12)
F8-Q actual es ideal, de dos estados y retardo cero. Falta:
- Valores lógicos X/Z/U y reglas de resolución de múltiples drivers.
- Retardos de propagación, inercia/transporte, setup/hold, glitches y hazards temporales.
- Modelos de puertas con retardos y cargas; análisis de caminos críticos.
- Estímulos de reloj, reset, enable, buses, vectores y testbench general.
- Trazas temporales con precisión, eventos simultáneos y límites de eventos bien definidos.
- Verificación contra simuladores/HDL de referencia para el subconjunto soportado.

### DDL-GAP-05 — Lógica secuencial y FSM (DL-8 / DL-9 / DL-14)
- Latches SR/D, flip-flops D/JK/T/SR y variantes de flanco.
- Contadores síncronos/asíncronos, registros, shift-registers, divisores y detectores de secuencia.
- FSM Moore/Mealy, codificación de estados, minimización, detección de estados inaccesibles y condiciones de reset.
- Síntesis de lógica siguiente estado/salida y diagramas de estados.
- Simulación de setup/hold, metastabilidad como límite del modelo y temporización.
- Biblioteca de bloques MSI: multiplexores, decodificadores, codificadores, comparadores, sumadores, ALU y buses.

### DDL-GAP-06 — Calculadoras y bloques aritméticos (DL-6 / DL-11 / D-11)
- Calculadoras de bases, complemento a dos, rangos, overflow, códigos y conversiones.
- Aritmética binaria, sumadores/restadores, comparadores, multiplicación/división y ALU con pasos.
- Verificación cruzada con MathLab y segundo camino independiente.
- Historial, unidades cuando proceda, casos límite y explicación de errores.

### DDL-GAP-07 — Importación, formatos y persistencia (DL-10 / DL-11 / DL-12)
- Importación/exportación de formatos de diseño (BLIF, PLA, CSV, VCD y los formatos definidos por el spec).
- Persistencia integrada en proyectos académicos, versionado/migración, historial y sincronización; el JSON local actual no lo acredita.
- Importación de imagen de circuitos: pipeline local, detección de símbolos/cables, overlay de confianza, corrección humana y dataset de evaluación.
- Seguridad de importación, validación de esquema, límites de recursos y preservación de la topología.

### DDL-GAP-08 — Hardware, CMOS, ASM y CPU educativa (DL-15 a DL-23)
No está acreditada la implementación de:
- Modelos CMOS y temporización eléctrica/consumo.
- ASM, datapaths y controladores.
- Memorias, ROM/RAM, lógica programable y bloques configurables.
- Test, consumo, segmentación y arquitectura de sistemas digitales.
- Procesado digital implementado como hardware, enlazado con SignalsLab sin duplicar sus algoritmos.
- CPU educativa, conjunto de instrucciones, registros, ALU, memoria y ejecución paso a paso.
- Códigos como hardware, integrados con el motor matemático de MathLab y sin duplicar su teoría.
- Placa DE2 virtual y periféricos/entradas/salidas del entorno educativo.

### DDL-GAP-09 — Editor y experiencia de usuario
El editor existente es un primer corte combinacional. Faltan, según el spec:
- Biblioteca MSI, buses y terminales de entrada/salida dedicados.
- Operaciones avanzadas de edición, selección múltiple, alineación, agrupación, cableado y reglas de diseño.
- Vista sincronizada circuito ↔ tabla ↔ expresión ↔ forma de onda.
- Explicación causal con resaltado del camino y retroceso paso a paso.
- Accesibilidad, atajos, mensajes de error, proyectos y ejercicios integrados.

## 3. Verificación y certificación que faltan

1. Un test de replay/digest no demuestra equivalencia lógica. Añadir oráculos para la función implementada.
2. Cada simplificación debe tener prueba de equivalencia y certificado de cada paso.
3. Añadir pruebas exhaustivas para pocas variables y métodos independientes para tamaños mayores.
4. Cubrir entradas límite: cero variables, una variable, don't-care, redundancias, múltiples mínimos, ciclos, fan-out, buses, pines inválidos, estados inaccesibles y estímulos contradictorios.
5. Añadir pruebas de temporización y secuencial frente a un simulador HDL de referencia.
6. Evaluar el reconocimiento desde imagen con corpus etiquetado, precisión/recall por símbolo y cable, y revisión humana.
7. Verificar import/export con round-trip y fixtures externos.
8. Mantener F8-Q intacto como motor certificado; las capacidades nuevas deben tener contratos/versionado separados y no degradar la certificación histórica.

## 4. Correcciones de esta rama que no deben volver a figurar como pendientes

- Validación estricta de coordenadas finitas, aridad entera, índices de pin, nombre y estructura JSON.
- Rechazo de campos desconocidos, conexiones mal formadas y pines destino duplicados.
- Estímulos LOW/HIGH estrictos, tipos correctos de `count` y validación atómica antes de mutar.
- Pruebas de regresión añadidas para estos contratos.

PR #322. No se han ejecutado tests ni CI en esta rama.

## 5. Orden recomendado de documentación/entrega

1. DL-0: AST/parser + tabla de verdad + representación canónica.
2. DL-1/2: álgebra paso a paso, Karnaugh, Quine–McCluskey/Petrick.
3. DL-4: equivalencia y contraejemplos antes de exponer síntesis como correcta.
4. DL-3/5/8: editor avanzado, simulación temporal y secuencial.
5. DL-6/11: calculadoras y bloques MSI.
6. DL-10/11/12: formatos, imagen y persistencia.
7. DL-14…23: hardware, CPU y placa educativa.

## 6. Regla de estado

Marcar cada capacidad como **implementada y verificada**, **implementada sin verificar**, **parcial con límite**, **pendiente de implementación**, **bloqueada por datos/permiso** o **fuera de alcance**. No usar la certificación F8-Q como sello del laboratorio completo.
