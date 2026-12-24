# Diseño Digital — Matriz de trazabilidad DL-14 (Partes B y C) y DL-15 a DL-23

**Fecha:** 2026-12-17  
**Rama:** `diseno-digital`  
**Reglas aplicadas:** `AGENTS.md` (evidencia antes que afirmaciones, oráculos independientes, dominio puro sin `float`, sin HDL según D11, cadenas en español según D12).

## 1. Matriz de trazabilidad

| Fase | Alcance (§22 `DIGITAL_DESIGN_LAB.md`) | Módulo de dominio | Supuestos / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| **DL-14 B** | Análisis circuito secuencial → ecuaciones `Q+`, tabla de transición, FSM Moore/Mealy, equivalencia y cronograma (§22.3-B) | `domain/digital/seq/analisis_circuito.py` | Biestables D/T/JK/SR síncronos, reloj común | `tests/test_dl14_analisis_msi.py` | Ecuaciones simbólicas `Q+` frente a tabla; cronograma circuito frente a `fsm.simular`; equivalencia contra FSM independiente | **Implementada y verificada (dominio)** |
| **DL-14 C** | Diseño guiado con MSI: MUX por Shannon, DEC+OR/NAND, ROM/LUT, expansión de módulos y comparativa de costes (§22.3-C) | `domain/digital/msi_diseno.py` | Tablas sin don't-care para síntesis exacta; potencias de 2 en expansión | `tests/test_dl14_analisis_msi.py` | Verificación exhaustiva sobre las $2^n$ filas de la tabla de verdad y todos los canales/códigos en expansión | **Implementada y verificada (dominio)** |
| **DL-15** | CMOS (familias editables, márgenes, compatibilidad, VTC analítica, redes duales PDN/PUN, fan-out, potencia, pull-up) y temporización (setup/hold, inverso, reset, sincronizador 2 etapas) (§22.3-E/F) | `domain/digital/cmos.py`, `domain/digital/temporizacion_avanzada.py` | Aritmética exacta `Decimal`; valores típicos didácticos con aviso explícito; modelo cuadrático Shichman–Hodges | `tests/test_dl15_cmos_temporizacion.py` | Valores analíticos exactos de libro (inversor simétrico/asimétrico, márgenes TTL/CMOS, $R_{\min}/R_{\max}$, holguras setup/hold) | **Implementada y verificada (dominio)** |
| **DL-16** | Cartas ASM (Moore/Mealy), conversión ASM→FSM, datapath+control (multiplicador sumas/desplazamientos, contador de unos), microprogramación y FSM concurrentes con detección de interbloqueo (§22.3-G, §22.4) | `domain/digital/seq/asm.py` | Cartas deterministas; operandos sin signo 1–16 bits | `tests/test_dl16_asm.py` | Simulación ASM frente a FSM sintetizada; multiplicador verificado exhaustivamente en $16 \times 16 = 256$ pares frente a `a * b` | **Implementada y verificada (dominio)** |
| **DL-17** | Expansión de memorias, mapa de direcciones (decodificación total/parcial, solapes, huecos, ecuaciones `CS`), temporización SRAM/ROM, programación PLA y mapeo a $k$-LUT (§22.3-I/J) | `domain/digital/memorias_pld.py` | Tamaños potencia de 2; buses 2–24 bits (hasta 2^20 bloques); $k \in [2, 6]$ | `tests/test_dl17_memorias_pld.py`, `tests/test_logic_memory.py` y `tests/test_logic_memory_timing.py` (pantalla nueva) | Simulación exhaustiva de planos AND/OR de PLA y árbol de LUTs frente a todas las filas de la tabla de verdad; 60 mapas al azar dirección a dirección; oficiales, § «Mapa de direcciones» | **Implementada y verificada (dominio)** |
| **DL-18** | Plantilla común de ejercicio con gráfica (§22.8), generador determinista sembrado para los 4 temas (§22.9) y corrector por eventos con tolerancia `Decimal` | `domain/digital/ejercicios_grafica.py` | Gráficas generadas siempre desde el motor (§22.11 #8); español (D12) | `tests/test_dl18_ejercicios_grafica.py` | Autoverificación determinista de todos los temas y casos de error/tolerancia | **Implementada y verificada (dominio)** |
| **DL-19** | Scan chain, BIST (LFSR + MISR), ahorro por clock gating, pipelining con diagrama espacio-tiempo y burbujas, cruce de dominios de reloj CDC (§22.4) | `domain/digital/test_consumo_pipe.py` | LFSR/MISR 2–16 bits; aritmética exacta `Decimal` | `tests/test_dl19_test_consumo_pipe.py` | Detección de fallo stuck-at por firma MISR; periodo/ciclos/CDC frente a cálculo exacto | **Implementada y verificada (dominio)** |
| **DL-20** | Coma fija `Qm.n`, SQNR, FIR directa/transpuesta, CORDIC rotación/vectorial, ADC flash/SAR, protocolos UART/SPI/I2C y paso MAC de LMS (§22.6) | `domain/digital/dsp_hw.py` | 100 % `int`/`Decimal` sin `float`; CORDIC 1–16 iteraciones | `tests/test_dl20_dsp_hw.py` | FIR directa ≡ transpuesta ≡ referencia exacta; CORDIC frente a $\cos(\pi/4),\sin(\pi/4),\|(3,4)\|$; round-trip UART + inyección de error | **Implementada y verificada (dominio)** |
| **DL-21** | CPU educativa 16 bits (D13), ensamblador/desensamblador, ejecución ciclo a ciclo, endianness, caché (directa/asociativa/LRU/AMAT), memoria virtual/TLB e interrupciones (§22.5) | `domain/digital/cpu_educativa.py`, `domain/digital/jerarquia_memoria.py` | ISA fija de 22 instrucciones, 4 registros, 256 palabras de memoria | `tests/test_dl21_arquitectura.py` | Intérprete independiente del ISA (`interpretar_isa_referencia`, criterio §22.11 #7) y round-trip ensamblar/desensamblar | **Implementada y verificada (dominio)** |
| **DL-22** | Hamming(7,4) y SECDED(8,4) por puertas XOR y decodificador de síndrome, CRC serie con LFSR y paridad (§22.7) | `domain/digital/codigos_hw.py` | Códigos binarios; polinomios CRC grado 1–32 | `tests/test_dl22_codigos_hw.py` | Exhaustivo 16 palabras × todos los errores simples y dobles en SECDED(8,4); CRC LFSR frente a división polinómica en GF(2) (§22.11 #6) | **Implementada y verificada (dominio)** |
| **DL-23** | Placa Terasic DE2 virtual (datos reales manual/pines), cronograma estilo Quartus y ejemplos dorados Prácticas 0, 1 (`Nucli_P1`), 2 (`calc`) y 3 (`jocDE2`) (§22.13–22.14) | `domain/digital/placa_de2.py` | Sin HDL (D11); 7-seg y `KEY` activos a nivel bajo; `jocDE2` con LFSR sembrado | `tests/test_dl23_placa_de2.py`, `tests/test_logic_board.py` (pantalla nueva) | `Nucli_P1` verificado en las **8 192 combinaciones** frente a reglas del ajedrez; `calc 5×3=15`; `jocDE2` y cronograma 800 ns | **Implementada y verificada (dominio)** |

## 2. Interfaz Qt, optimizaciones y lo que NO está demostrado

- **Vistas Qt dedicadas y bilingües (ES/EN)**:
  - `src/academic_core/application/digital_avanzado.py`: fachada de aplicación sin Qt para DL-14 A/B/C y DL-15…DL-23.
  - `src/academic_core/ui/digital_avanzado_view.py`: 10 sub-pestañas interactivas (DL-14 A/B, DL-14 C, DL-15…DL-22), cableada como pestaña principal en `ui/logic_analyzer.py`.
  - `src/academic_core/ui/digital_de2_view.py`: placa Terasic DE2 virtual interactiva (SW[17..0], KEY, LEDR/LEDG, HEX0..HEX7, Prácticas 0–3 y cronograma Quartus), cableada como pestaña principal en `ui/logic_analyzer.py`.
  - Pruebas Qt offscreen: `tests/test_dl14_dl23_ui.py` + `tests/test_dl13_idioma_en.py` (1 053 textos visibles en inglés sin fugas en español) + `tests/test_dl13_vocabulario_es.py`.
- **Optimizaciones exactas medidas (cero pérdida de cálculo)**:
  - `column_mask` memoizado con `@lru_cache(maxsize=256)` en `boolean/truth.py`: `truth_table(14v) ×10` pasa de **6,8 ms → 1,43 ms (4,8× más rápido)**.
  - Precomputado de `directo_izq_rot` fuera del bucle interno de segmentos en `lectura_esquema.py` y uso de `int.bit_count()` nativo en `memorias_pld.py` y `seq/asm.py`.
- **Lo que NO está demostrado**:
  - **Validación externa en CI**: todas las pruebas de esta matriz se han ejecutado localmente en Windows/Python 3.14; no se ha ejecutado CI remoto.
  - **Datos de familias lógicas (D15)**: los valores incorporados en `cmos.py` son típicos didácticos (marcados explícitamente como tales) y deben contrastarse con hojas de fabricante cuando se apliquen a hardware real.

## Mapa de direcciones: ejemplos publicados (2026-12-23)

Prueba: `tests/test_logic_memory.py`, por `application.logic_memory.chart` (entrada pública sobre
`memorias_pld.analizar_mapa_direcciones`). Comparación exacta. Transcripción nuestra.

- KSU: M. A. Arafah, *Memory Interface*, CEN433, King Saud University,
  <https://faculty.ksu.edu.sa/sites/default/files/part4_memory_interface_0.pdf> (bus de 20 líneas).
- TAMU: R. Gutierrez-Osuna, *Microprocessor-based System Design*, lección 16,
  <https://people.engr.tamu.edu/rgutier/lectures/mbsd/mbsd_l16.pdf> (bus de 24 líneas).
- UBC: E. Casas, ELEC 464, tarea 5 (1996), <https://people.ece.ubc.ca/~edc/464/solutions/sol5.pdf>.

| Caso | Se da | Oficial | Motor | Resultado |
|---|---|---|---|---|
| KSU, ejemplo 3 | 32K desde 10000 | hasta 17FFF; A19…A15 = 00010 | igual | coincide |
| KSU, ejemplo 5 | 64K desde F0000 | hasta FFFFF; A19…A16 = 1111 | igual | coincide |
| KSU, ejemplo 8 (3 chips) | 32K desde E8000, F0000 y F8000 | EFFFF, F7FFF, FFFFF; 11101, 11110, 11111 | igual | coinciden los 3 |
| TAMU, ejemplo 1 | RAM desde 480000, dos chips de 64K × 8 | hasta 49FFFF | igual | parcial: la prueba pone los 128K |
| TAMU, ejemplo 2 (EPROM y RAM) | 16K palabras desde 600000 y 700000 | hasta 607FFF y 707FFF | igual | 2 parciales: la prueba pone los 32K en bytes |
| UBC, tarea 5, EPROM | 64K en F8000 | se activa con A19…A16 = 1111 | lo rechaza: 64K no pueden empezar en F8000 | excluido: enunciado y solución no concuerdan |

En alcance, 8: 5 coinciden, 3 parciales, 0 fallan. Excluidos, 1. No prueba otros mapas.

## Cartas ASM: ejercicios publicados (2026-12-23)

D. Llamocca, ECE-378, Oakland University, invierno de 2015, Homework 4 resuelto,
<https://www.secs.oakland.edu/~llamocca/Courses/ECE378/Solutions%20-%20Homework%204.pdf> (SHA-256
`0ace21cb1163579bc86eaca0e5fc3e812ad3526c4d24adc5a593b60c4d4402c5`). Prueba: `tests/test_logic_asm.py`, por
`application.logic_asm` y `application.logic_states`. Comparación exacta; las figuras, transcritas por nosotros.

| Caso | Se da | Oficial | Resultado |
|---|---|---|---|
| Problema 2 | detector de 00110101 con solapamiento | carta de 8 estados | coincide, estado a estado |
| Problema 3, 1.ª parte | carta de 4 estados y las entradas de 13 ciclos | estados, `sclr`, `E`, `wt`, `done` | coincide |
| Problema 3, 2.ª parte | diagrama x/z y 9 ciclos | estados, `z`, «es Moore» | coincide |
| Problema 3, 3.ª parte | código VHDL y 16 ciclos | carta, estados, `x`, `z`, `w` | parcial: el código lo pasa a carta la prueba |

En alcance, 4: 3 coinciden, 1 parcial, 0 fallan. El problema de carta con
camino de datos del mismo documento está en el apartado siguiente.

## Control y datos: ejercicio publicado (2026-12-23)

Mismo documento. Prueba: `tests/test_logic_asmd.py`, por `application.logic_asmd`. Comparación exacta; la carta, el circuito y las
entradas del cronograma, transcritos por nosotros.

| Caso | Se da | Oficial | Resultado |
|---|---|---|---|
| Problema 4 | carta de 3 estados, registro con sumador y multiplexor, y las entradas de 16 ciclos | estado, `Q`, `z`, `p`, `sclr`, `E` y `done` en cada ciclo | coincide |

En alcance, 1: 1 coincide. No dice nada de otros algoritmos; los ejemplos de la pantalla se comprueban contra la aritmética de Python
(multiplicar y dividir, todos los valores de 4 bits; contar unos, los 256; máximo común divisor, 80 parejas al azar).

## Averías: ejemplos publicados (2026-12-23)

J.-H. R. Jiang, *Introduction to EDA: Testing*, National Taiwan University, primavera de 2014,
<https://cc.ee.ntu.edu.tw/~jhjiang/instruction/courses/spring14-eda/lec07.pdf> (SHA-256
`53e8fb698e075a11c681d57320c3b4754b0064e96e9700908ccac17ce087b2cf`). Son ejemplos resueltos de clase, no un examen. Prueba:
`tests/test_logic_faults.py`, por `application.logic_faults`. Comparación exacta; las figuras, transcritas por nosotros.

| Lámina | Se pide | Oficial | Resultado |
|---|---|---|---|
| 28 | si 100 descubre x2 a 1 en la primera puerta | sí, z1 pasa de 0 a 1 | coincide |
| 30 | si 1011 descubre G2 a 1 | sí, z pasa de 0 a 1 | coincide |
| 32 | si se puede descubrir G1 a 0 | no | coincide |
| 41 | qué entradas descubren la rama A a 1 y el tronco C a 1 | C=0, D=1; y 010 o 001 | coincide |
| 42 | tabla de averías de una puerta AND y cuáles son iguales | tabla | coincide |
| 65 a 68 | de B/1, F/0 y J/0, cuáles se ven con 101 y con 001 | F/0 y J/0; las tres | coincide |

En alcance, 6: 6 coinciden. Excluida la lámina 47 (30 averías, 12 primas): las conexiones de la figura no se leen con seguridad y las
«averías primas» no están en la pantalla. En la lámina 67 la lista final no lleva H/0, aunque la fórmula que la precede sí lo incluye; el
motor dice que se descubre. Se toma por errata y no se cuenta, porque el enunciado solo pide las otras tres.

## Caché y páginas: ejercicios publicados (2026-12-23)

Prueba: `tests/test_logic_cache.py`, por `application.logic_cache` y `application.logic_paging`. Comparación exacta; el tiempo medio,
redondeado a dos decimales como en la solución. Transcripción nuestra.

- MIT: 6.5900, otoño de 2023, *Problem Set 3 Solutions*, <https://csg.csail.mit.edu/6.5900F23/StudyMaterials/quiz1/pset3_sol.pdf>
  (SHA-256 `d47bc4cc7e68963ad9c20bc2e2124aece341345e5bfb814a7496fa22d85070bb`).
- CSU: CS270, Colorado State University, otoño de 2020, *Caches 2*, <https://www.cs.colostate.edu/~cs270/.Fall20/worksheets/Caches2Sol.pdf>
  (`fb7cbd9e5956c3a149ab697fc89b657cfd06132ce0200139fee5824f4e16fca5`).
- UCSD: CSE 120, otoño de 2007, tarea 3, <https://cseweb.ucsd.edu/classes/fa07/cse120/hw3solutions.pdf>
  (`a48476e99f82942645615a09e3efe11b0c59fa5cb6d61a68922916af16b279ce`).
- Chalmers: EDA092, 2011, *Page replacement example*,
  <https://www.cse.chalmers.se/edu/year/2011/course/EDA092/exercises/Page_replacement_example.pdf>
  (`c3795b9ce89d40bffe017fb648d2e95c35fdb294b753cfeb5a652241fb130dcb`).

| Caso | Se da | Oficial | Resultado |
|---|---|---|---|
| MIT, M3.1.C, directa / 4 vías LRU / 4 vías FIFO | 13 direcciones, 128 bytes, líneas de 16 | acierto o fallo en cada una; 10, 8 y 9 fallos | coinciden los 3 |
| MIT, M3.1.D, directa / 4 vías LRU | tiempos de 2 y 3 ciclos, y 20 al fallar | 17,38 y 15,31 ciclos | coinciden los 2 |
| CSU, ejercicio 2 | 32 KB, líneas de 64, 32 bits; 0xFA86A3D7 | 6, 9 y 17 bits; línea 143 y su etiqueta; 8 bits con 2 vías y 0 con todas | parcial: coincide, pero la prueba pone las 512 vías de «cualquiera» |
| UCSD, problema 1, óptimo / LRU / FIFO con 3 y 4 marcos | 12 direcciones, páginas de 1024 | fallos en cada una; 7, 6, 8, 7, 8 y 8 | coinciden los 6 |
| Chalmers, cuestión 5, LRU / óptimo / FIFO | 20 páginas, 4 marcos | los marcos en cada paso; 10, 8 y 14 fallos | coinciden los 3 |
| UCSD, problema 2 | tabla con permisos y páginas de 100 bytes | 5 traducciones | no soportado: ni permisos ni páginas que no sean potencia de 2 |
| MIT, M3.2.B, caché víctima | 17 accesos, 128 bytes directa, víctima de 32 | en cada acceso, si acierta en cada caché y qué guardan las dos | coincide |
| MIT, M3.2.A y M3.2.C | retardos de las puertas; un 15 % de accesos resueltos en la víctima | 12 800 ps; 7,5 ciclos menos | no soportado: aquí se escriben accesos, no porcentajes ni retardos |

En alcance, 19: 15 coinciden, 1 parcial (CSU), 3 sin soporte, 0 fallan. No prueba otras configuraciones.

## Segmentación: ejercicios publicados (2026-12-23)

Prueba: `tests/test_logic_pipeline.py`, por `application.logic_pipeline`. Comparación exacta. Transcripción nuestra.

- KFUPM: M. Mudawar, COE 501, *Problem Set 4* resuelto, <https://faculty.kfupm.edu.sa/coe/mudawar/coe501/exercises/PS4-Solution.pdf>
  (SHA-256 `22b62ea8402c30a6f7a2d18d6f01c3f9086f28c0d9b80a002642d12b8c546076`).
- MIT: 6.5900, otoño de 2023, *Problem Set 5 Solutions*, <https://csg.csail.mit.edu/6.5900F23/StudyMaterials/quiz1/pset5_sol.pdf>
  (`8406e89a6cef0cc49212039900d7cce43ed62b028e3fa33a961f390a580b5bc2`).
- UIUC: CS232, primavera de 2009, *Discussion 8*, <https://courses.grainger.illinois.edu/cs232/sp2009/section/Discussion8/disc8sol.pdf>
  (`27c10d40601114bec4de7f75ed91b2c5ba4fe9980b14c7fd78793b9a8bcfa5c0`).
- NKU: CSC462, apéndice C, <https://nku.edu/~foxr/CSC462/appc-sample-problems-part-2.pdf>
  (`105d6150a5257ce99f01539c663b2ecfe5d3fe88cc4daac1b33d4b28aaacb9f1`).

| Caso | Oficial | Resultado |
|---|---|---|
| KFUPM 1a, dependencias verdaderas | R1 (1→2), R1 (2→3), R4 (5→6) | coincide |
| KFUPM 1b, sin adelantar | diagrama y 17 ciclos por vuelta | coincide |
| KFUPM 1c, adelantando y con hueco de retardo | diagrama y 8 ciclos por vuelta | coincide |
| KFUPM 1d, siete etapas | 8 ciclos por vuelta | no soportado |
| KFUPM 2a y 2b, CPI con saltos | 1,31 y 1,93 | coinciden los 2 |
| KFUPM 3a y 3b, 5 y 12 etapas | 1,745 y 1,70 veces más rápido; CPI 1,22 y 1,435 | parciales: las esperas por instrucción (1/5 y 3/8) las pone la prueba en decimal |
| MIT M5.1.A, detrás de un LW | espera 1 ciclo | coincide |
| MIT M5.1.C, sin adelantar | 3, 2 y 1 ciclos | parcial: los programas los escribe la prueba |
| UIUC, 2.ª y 4.ª preguntas y tabla 1 | 3 ciclos en MEM; 1 en ID, y 1 o 2 más; `j` pierde 1 | parcial: los programas los escribe la prueba |
| NKU 2b, 12 etapas | CPI 1,425 | parcial, como KFUPM 3 |
| NKU 4 y 5, coma flotante | diagramas | no soportado |

En alcance, 14: 6 coinciden, 5 parciales, 3 sin soporte, 0 fallan. KFUPM usa 100 vueltas y la prueba 3: se compara el coste de cada una.

## Interrupciones: ejemplos publicados (2026-12-23)

Son problemas de tareas periódicas con prioridad fija, que es la misma cuenta. No se ha encontrado uno de interrupciones con solución
oficial. Prueba: `tests/test_logic_interrupts.py`, por `application.logic_interrupts`. Comparación exacta (la ocupación de A, a dos decimales).

- Linköping: TDDD07, *Example Exam, Jan 2019*, solución, <https://www.ida.liu.se/~TDDD07/lectures/TDDD07-Solution-ExamJan19.pdf>
  (SHA-256 `da9688473d3e7a887d5c0d6519e652ed74c72ecb284978fb1898efe7d44d1114`).
- Padua: T. Vardanega, *Real-time systems* 2010/11, lección 4, <https://www.math.unipd.it/~tullio/RTS/2011/L04.pdf>
  (`1e4b5d3e6578593415b45c813385e24b19f96b3896462b24476e50bb8ac6c614`).

| Caso | Oficial | Resultado |
|---|---|---|
| Linköping, apartado 3 | respuestas 13, 19,5, 45,5 y 39 ms; ocupación 0,79625 | coincide |
| Padua, conjunto D | 3, 6 y 20; vueltas 5, 11, 14, 17, 20, 20 | coincide |
| Padua, conjunto C | 80, 15 y 5; ocupación 1 | coincide |
| Padua, conjunto A | ocupación 0,82 | coincide |
| Linköping, apartado 4 | tiempos con recursos compartidos | no soportado |

En alcance, 5: 4 coinciden, 1 sin soporte, 0 fallan.

## Consumo: ejemplos publicados (2026-12-23)

D. Harris, transparencias de *CMOS VLSI Design*, 4.ª ed., tema 7, <https://pages.hmc.edu/harris/class/e158/lect7-power.pdf>
(SHA-256 `871e322108e883b80e5cf7cc1e108d429ba24b711212fcf3c3ef8ee40774713f`). Prueba: `tests/test_logic_power.py`, por `application.logic_power`.

| Caso | Oficial | Resultado |
|---|---|---|
| *Dynamic Power Example* | 27 nF, 171 nF y 6,1 W | coincide (la potencia, a un decimal); **parcial**: la suma 1 + 0,8 fF/µm la hace la prueba |
| *Static Power Example* | 584 mA, 275 mA y 859 mW | no soportado: las fugas no se calculan por anchura y tipo de transistor |

En alcance, 2: 0 resueltos enteros, 1 parcial, 1 sin soporte, 0 fallan.

## Tiempos de memoria: problemas publicados (2026-12-23)

Por `application.logic_memory_timing.study`, en `tests/test_logic_memory_timing.py`, donde están las direcciones y los SHA-256. Márgenes exactos.

| Fuente | En el alcance | Coinciden | No coinciden | Parciales | Sin soporte |
|---|---|---|---|---|---|
| UBC ELEC 464, 1996/97, tarea 4, pregunta 3 (tablas 3 a 6) | 23 | 14 | 0 | 0 | 9 |
| Ídem, pregunta 2 (tablas 1 y 2) | 8 | 0 | 0 | 0 | 8 |
| UMBC CMPE 310, 8088 y EPROM: una espera | 1 | 1 | 0 | 0 | 0 |
| Universidad Mustansiriyah, 8088: 460 y 660 ns | 2 | 2 | 0 | 0 | 0 |
| Renesas R01AN0941: dos esperas | 1 | 0 | 0 | 1 | 0 |

En la de la UBC, los 133 ns en alto del reloj y el mínimo de 0 de la dirección siguiente son supuestos de la propia solución.

## Placa DE2: pines (2026-12-23)

Los 105 pines de `placa_de2.PINES_DE2_BASE` y los dos relojes son los de *DE2 User Manual*, tablas 4.1 a 4.4
(<https://www.cs.columbia.edu/%7Esedwards/classes/2012/4840/DE2_UserManual.pdf>, SHA-256 `733460b221f078f606d6216b2606d79379fa2a6f4b955a03ee2bacdd1f12b65f`).
Sin contrastar con una segunda fuente ni con una placa.

## Recorrer la tabla de páginas (2026-12-23)

Por `application.logic_walk.study`, en `tests/test_logic_walk.py`. La prueba copia la memoria, la dirección de la tabla y lo que se pide.
Berkeley, CS 162, segundo parcial del 4 de abril de 2019, problema 5
(<https://people.eecs.berkeley.edu/~kubitron/courses/cs162-S19/sp19/static/exams/sp19-mt2-solutions.pdf>, SHA-256 `ee65a390a9aeec36b4b36bd4b3e49133cf6ae444e8f402e977a06597dd9b3a72`).

| Apartado | En el alcance | Coinciden | Resultado del motor |
|---|---|---|---|
| 5a, lo que ocupa la tabla entera | 1 | 1 | 4 198 400 bytes |
| 5d, traducciones, con sus entradas | 3 | 3 | 0x00001047, 0xEEFF0665 y 0x00004555 |
| 5e, instrucciones | 8 | 8 | 0x04, bien, solo lectura, 0x03, 0x50, no válida, 0x01 y solo lectura |

Exactas. Fuera, 5b y 5c: son de explicar. El examen no trae la página de un nivel, NX ni accesos del sistema.
Los formatos x86 de 64 bits, Sv32, Sv39 y de clase están **sin contrastar** con respuestas oficiales: solo con tablas y permisos escritos aparte en la prueba.
