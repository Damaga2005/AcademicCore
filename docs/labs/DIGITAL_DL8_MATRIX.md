# Diseño Digital, fase DL-8 (secuencial): matriz de trazabilidad

Fecha: 2026-12-02. Rama: `claude/determined-goldberg-40feca`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Latches, flip-flops, registros, contadores, LFSR,
memorias, FSM (editor, tabla, minimización, síntesis, equivalencia)», con el detalle de §8.1–§8.4.

**Estado: DL-8 primer corte, de dominio. No certificado (sin CI de GitHub).** Lo que hay es
el motor secuencial en `src/academic_core/domain/digital/seq/` (funciones puras), con oráculos
independientes y 43 casos oficiales que coinciden. **No hay todavía interfaz** (ni pestaña
«Secuencial», ni editor de diagramas de estados, ni biestables en el lienzo del editor), ni
memorias, ni traza E0 `digital.fsm-synthesis`: §4. El motor F8-Q no se toca (`git diff` de
`src/academic_core/domain/circuits/` vacío).

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl8_secuencial.py -p no:cacheprovider` | 53 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl8_validacion_oficial.py -p no:cacheprovider` | 43 passed (43 casos oficiales, §3) |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` | 320 passed, 2 xfailed (las 2 discrepancias de siempre; el catálogo ya incluye los casos de DL-8) |
| Mutaciones manuales de los seis módulos (`biestables`, `fsm`, `sintesis`, `circuito`, `bloques`, `temporizacion`) | 39 de 39 detectadas tras añadir pruebas (5 sobrevivían, §3) |
| `ruff check` sobre los ficheros nuevos y tocados | sin hallazgos |
| Suite amplia (laboratorio digital, E0, F8-Q, interfaz) | ver §5 |

## 2. Matriz

| Id | Requisito (§) | Implementación | Supuestos / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| DL8-01 | Tablas características y de excitación D, T, JK, SR (§8.1) | `seq/biestables.py` | SR con S = R = 1 prohibido (`None`); tabla de excitación escrita a mano | `test_excitacion_es_la_inversa_de_la_caracteristica` (4 tipos × 4 transiciones), `test_caracteristicas_y_latches` | inversión por fuerza bruta de la característica | hecho |
| DL8-02 | Latch SR (NOR, NAND) y latch D (§8.1) | `latch_sr_nor`, `latch_sr_nand`, `latch_d` | valor estable, sin retardos; la carrera y la oscilación del latch son de DL-5 (`carreras.py`) | `test_caracteristicas_y_latches` | casos escritos a mano | hecho (solo nivel lógico) |
| DL8-03 | Maestro-esclavo desde puertas, preset/clear asíncronos, flanco de bajada (§8.1) | — | — | — | — | **pendiente** |
| DL8-04 | Modelo FSM Moore/Mealy, completo y determinista (§8.3) | `seq/fsm.py`: `FSM`, `desde_arcos`, `desde_tabla` | combinación = entero con la primera entrada como bit de más peso; ≤ 12 entradas, ≤ 4096 estados | `test_entradas_invalidas_fsm` | — | hecho |
| DL8-05 | Detección de problemas: arcos que se solapan (no determinismo), no exhaustivos, salidas sin definir, inalcanzables (§8.3) | `diagnosticar`; `desde_arcos` **rechaza** (fail closed) | condiciones con 0/1/- sobre las entradas | `test_diagnostico_de_buena_forma`, `test_diagnostico_contra_fuerza_bruta` (200 diagramas); oficiales W17FSM-P1A-A/B/C | recuento de arcos por combinación escrito en la prueba | hecho |
| DL8-06 | Simulación de la FSM (§8.3) | `simular` | Moore: salida del estado actual | usada en casi todas | — | hecho |
| DL8-07 | Minimización por particiones, paso a paso (§8.3) | `minimizar` (P0 por salida, refinamiento) | — | `test_minimizacion_tres_caminos` (250 FSM al azar, Moore y Mealy, 0–2 entradas, 1–7 estados) | tabla de implicación (código aparte) y **fuerza bruta** de todas las secuencias de longitud ≤ n − 1 (teorema de Moore); la reducida es equivalente y ya mínima | hecho |
| DL8-08 | Tabla de implicación con X inicial, condiciones y rondas (§8.3) | `tabla_implicacion`, `clases_desde_pares` | pares (Si, Sj) con i < j | la misma prueba; oficiales T07-P8A/B/C/D (las tres tablas de la solución), W17FSM-P4C, P6A | las tablas de la solución oficial | hecho |
| DL8-09 | Equivalencia FSM ↔ FSM con contraejemplo (§8.3) | `distinguir` (anchura sobre la máquina producto), `equivalentes` | mismo número de entradas y salidas | `test_distinguir_es_correcto_y_minimo` (300 pares) | el contraejemplo distingue al simular y ninguna secuencia más corta lo hace (enumeración); si no hay, ninguna de longitud ≤ mín(|a|·|b|, 6) | hecho (la cota 6 de la prueba es un recorte, no la teórica) |
| DL8-10 | Asignación de estados binaria, Gray, one-hot o dada (§8.3) | `sintesis.codificar` | — | `test_codificaciones_y_errores_de_sintesis` | valores escritos a mano | hecho; **sin** criterios de coste para elegir la asignación |
| DL8-11 | Síntesis con D/T/JK/SR: ecuaciones de excitación con Quine-McCluskey (§8.3) | `sintesis.sintetizar` (tabla codificada + `qm.quine_mccluskey` de DL-2) | ≤ 10 variables (bits + entradas); Moore: salidas solo con los bits | `test_sintesis_simulada_contra_la_fsm` (4 biestables × 40 FSM × 3 asignaciones × 2 tratamientos), `test_verificar_detecta_*`; oficiales T07-P2B/C, W17FSM-P4B, P6B | el circuito de las **ecuaciones** simulado con secuencias al azar frente a la FSM; `verificar` evalúa las ecuaciones (no la tabla) | hecho; el circuito generado son ecuaciones, **no** un esquema dibujado |
| DL8-12 | Estados ilegales de la asignación y recuperación (§8.3) | `no_usados` = `indiferente` / `inicial`; `recuperacion` | — | `test_recuperacion_por_el_palomar` (120), `test_codigos_no_usados_son_indiferentes_o_van_al_inicial` | palomar: con L = nº de no usados, alguna secuencia de longitud L se queda fuera ⇔ hay ciclo de no usados | hecho |
| DL8-13 | Análisis circuito con registros → FSM (§8.3, §22.10 B) | `seq/circuito.py`: `crear`, `paso`, `simular`, `analizar` (todos los códigos o solo los alcanzables) | ecuaciones con el lector de DL-0 (nombres de una letra y subíndice); reloj común, flanco de subida; SR prohibido → `DomainError` | `test_analisis_y_errores_de_circuito`; oficiales W17FSM-P2, T07-P7D/E | siguiente estado JK calculado a mano en la prueba | hecho; los circuitos se describen por ecuaciones, **no** desde el lienzo |
| DL8-14 | Registros de desplazamiento (§8.2) | `bloques.desplazamiento` (SISO) | — | oficiales T07-P7D/E | — | parcial: solo SISO (faltan SIPO/PISO/PIPO/universal) |
| DL8-15 | Contadores síncronos, módulo N asc/desc, BCD, Johnson, anillo (§8.2) | `contador_t`, `fsm_contador`, `johnson`, `anillo`, `periodo` | contador asíncrono (de rizado) **no**: necesita retardos (DL-5) | `test_contador_t_cuenta_en_binario`, `test_johnson_y_anillo`, `test_contador_modulo_sintetizado` (5 módulos × 2 sentidos × 4 biestables); oficial W17SEQ-P5C | k mod 2^n; 2n y n | hecho para síncronos |
| DL8-16 | LFSR con polinomio elegido (§8.2) | `bloques.lfsr` (Fibonacci) | c0 = 1, semilla no nula | `test_lfsr_periodo_igual_al_orden_de_x` (todo p irreducible de grado 2–7, 3 semillas) | **orden de x módulo p(x)** con aritmética de polinomios en enteros, escrita en la prueba | hecho; el CRC con LFSR y el contraste con `MATH_LAB` son de DL-22 |
| DL8-17 | Dimensionado: bits para N estados, cota de una composición, ROM (§10) | `bits_estado`, `cota_estados`, `tamano_rom`, `serie` | — | `test_serie_coincide_con_las_dos_simulaciones` (80); oficiales T07-P3A/B, P6A, W17FSM-P1C, P3 | simulación paso a paso de las dos máquinas en la prueba | hecho |
| DL8-18 | Preguntas de diagrama: estados previos, combinación válida desde cualquier estado | `estados_previos`, `secuencias_desde_cualquier_estado` | Moore | `test_preguntas_de_diagrama`, `test_secuencias_desde_cualquier_estado_contra_fuerza_bruta` (150); oficiales W17FSM-P4A, P5A | enumeración en la prueba | hecho |
| DL8-19 | Temporización: periodo mínimo, hold, setup/hold de entradas, tpd/tcd de salidas, desfase de reloj, tcd mínimo (§8.4) | `seq/temporizacion.py` | un solo reloj, flanco de subida; parte combinacional acíclica (si no, error); tiempos exactos (`Decimal`, sin `float`); si falla un hold **no hay periodo** | `test_temporizacion_contra_enumeracion_de_caminos` (300 redes), `test_tcd_de_salida_contra_enumeracion` (200), `test_tcd_minimo_es_la_frontera` (300), `test_temporizacion_entradas_invalidas`; 20 oficiales (T07-P6B, P7A–C, W17SEQ-*) | enumeración de **todos** los caminos por DFS frente a la programación dinámica; tcd mínimo: con él se cumple y con 0.5 menos no | hecho |
| DL8-20 | Metaestabilidad (modelo), cruce de dominios de reloj (§8.4) | — | — | — | — | **pendiente** |
| DL8-21 | Memorias (ROM, RAM, FIFO), detector de flancos, antirrebote, divisores de frecuencia (§8.2) | — (solo `tamano_rom`) | — | — | — | **pendiente** |
| DL8-22 | Editor de diagramas de estados, tabla editable, simulación sobre el diagrama, pestaña «Secuencial» (§8.3, §3.1) | — | — | — | — | **pendiente** (siguiente corte) |
| DL8-23 | Biestables en el lienzo del editor y en el motor de eventos (DL-5) | — | — | — | — | **pendiente** |
| DL8-24 | Traza E0 `digital.fsm-synthesis` («Muéstrame por qué» de la síntesis) | — (los pasos ya existen: `Minimizacion.pasos`, `TablaImplicacion.pasos`, `SintesisFSM.pasos`) | — | — | — | **pendiente** |
| DL8-25 | Plantillas (detector de secuencia, semáforo, ascensor, expendedora) | — | — | — | — | **pendiente** |
| DL8-26 | Validación oficial (regla 11) | `tests/test_dl8_validacion_oficial.py`, filas `DL-8` de `DIGITAL_VALIDACION_OFICIAL.md` | entradas = nuestra transcripción de las figuras | 43 casos | respuestas de la solución oficial | 43 coinciden, 0 discrepan, 0 sin soporte; excluidos con motivo en su §4 |

## 3. Mutaciones

Script en el scratchpad de la sesión (no versionado): cada mutante se aplica a una copia del
fichero, se ejecutan `tests/test_dl8_secuencial.py` y `tests/test_dl8_validacion_oficial.py`
con `-x` y se restaura el original (comprobado al final: los seis ficheros, sin restos).

Primera pasada: 41 mutantes, 2 no aplicables (uno idéntico al original y uno cuyo texto
aparecía dos veces), 34 detectados y **5 vivos**:

| Mutante vivo | Por qué vivía | Prueba añadida |
|---|---|---|
| `secuencias_desde_cualquier_estado` con «alguno» en vez de «todos» | en el caso oficial las dos cosas dan lo mismo | `test_secuencias_desde_cualquier_estado_contra_fuerza_bruta` |
| códigos no usados marcados como 1 en vez de indiferentes | el comportamiento en los códigos usados no cambia | `test_codigos_no_usados_son_indiferentes_o_van_al_inicial` |
| «recuperación» hacia el código 0 en vez del inicial | en binaria el inicial era siempre el código 0 | la misma, con un inicial que no es 0 |
| `verificar` sin comparar salidas | solo se falseaba una ecuación de estado | `test_verificar_detecta_salida_falseada` |
| tcd de salida con máximo en vez de mínimo | no se comparaba con la enumeración | `test_tcd_de_salida_contra_enumeracion` |

Segunda pasada sobre esos 5: detectados. Total: **39 de 39** mutantes aplicables.

## 4. Huecos y lo que no está demostrado

- **Interfaz**: no hay pestaña «Secuencial», editor de diagramas, tabla editable ni
  simulación sobre el diagrama; los biestables no están en el lienzo ni en el motor de eventos
  de DL-5. Todo lo de esta fase se usa hoy desde el dominio (y las pruebas).
- **Memorias** (ROM rellenada desde tabla, RAM, FIFO), detector de flancos, antirrebote,
  divisores de frecuencia, registros SIPO/PISO/PIPO/universal, contadores asíncronos,
  maestro-esclavo desde puertas, preset/clear asíncronos y flanco de bajada: pendientes.
- **Metaestabilidad** y cruce de dominios de reloj: no se modelan (el tutorial 8 de 2009 y
  P7 de la hoja de 2017 quedan excluidos por eso).
- Asignación de estados: no hay criterios de coste para elegirla (se dan las tres y la
  dada); la síntesis es en dos niveles por función (sin compartir términos entre funciones).
- La síntesis da **ecuaciones**; dibujar el circuito en el editor es parte de la interfaz.
- Temporización: un solo reloj y flanco de subida; el desfase es un número por registro, no
  un árbol de reloj; no hay latches en el análisis temporal.
- `distinguir`: la prueba exhaustiva de «no distinguibles» recorta en longitud 6 (la cota
  teórica es |a|·|b|); con las máquinas de la prueba (≤ 7 estados) el recorte casi nunca
  actúa, pero no es una demostración.
- Las entradas de los casos oficiales son **nuestra transcripción** de las figuras; en
  W17FSM-P1A-C dos flechas no se leen con seguridad y se prueban las cuatro orientaciones; en
  W17FSM-P5A y P6B la entrada es la tabla o la asignación de la propia solución (se valida el
  apartado siguiente, no el que la da). En T07-P3B, P7A, P7B, P7D y W17SEQ-P5C la respuesta
  oficial es una regla y se comprueba sobre una rejilla o sobre todas las secuencias.
- Traza E0 `digital.fsm-synthesis`: pendiente (los pasos existen en el dominio).

## 5. Suite amplia (local)

Comando: `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl*.py
tests/test_e0*.py tests/test_e01*.py tests/test_f8q*.py tests/test_ui.py tests/test_ux_shell.py
tests/test_ux_engineering.py tests/test_product_navigation.py -q -p no:cacheprovider`

Resultado (sobre el commit 538eb3b1): 2406 pasan, 1 falla, 2 xfail. La que falla es
`tests/test_dl0_boolean.py::test_paquete_digital_puro_y_sin_float`: `seq/temporizacion.py`
nombraba `float` en un `isinstance` (solo para rechazarlo, pero la regla del paquete prohíbe
el nombre). Arreglado quitando ese nombre: el rechazo ya lo hacía la lista blanca
`(int, str, Decimal)`, y se comprobó a mano que `1.5` sigue dando `INVALID_TIMING`. Tras el
arreglo se repitieron `test_dl0_boolean.py`, `test_dl8_secuencial.py` y
`test_dl8_validacion_oficial.py` (228 pasan); la suite amplia entera **no** se ha repetido.
