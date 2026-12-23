# Diseño Digital, fase DL-8 (secuencial): matriz de trazabilidad

Fecha: 2026-12-02. Rama: `claude/determined-goldberg-40feca`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Latches, flip-flops, registros, contadores, LFSR,
memorias, FSM (editor, tabla, minimización, síntesis, equivalencia)», con el detalle de §8.1–§8.4.

**Estado: DL-8 + DL-8b (segundo corte). No certificado: el pipeline «Diseño Digital» de
GitHub no ha arrancado nunca sobre estos commits (2026-12-04: facturación de la cuenta; ver §1).** Primer corte: el motor secuencial en
`src/academic_core/domain/digital/seq/` (funciones puras), con oráculos independientes y 43
casos oficiales. DL-8b (2026-12-02) añade preset/clear y flanco de bajada, maestro-esclavo D
de puertas, registros SIPO/PISO/PIPO/universal, contadores asíncronos simulados por eventos,
ROM/RAM/FIFO, MTBF y cruces de dominio, plantillas, formato de texto de FSM, la traza E0
`digital.fsm-synthesis`, biestables en el motor ampliado y en el lienzo, y la pestaña
«Secuencial» (editor de diagramas de estados). 7 casos oficiales más (quiz 2 de 2009). Lo que
falta está en §4. El motor F8-Q no se toca (`git diff` de `src/academic_core/domain/circuits/`
vacío).

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl8_secuencial.py -p no:cacheprovider` | 53 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl8_validacion_oficial.py -p no:cacheprovider` | 43 passed (43 casos oficiales, §3) |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` | 320 passed, 2 xfailed (las 2 discrepancias de siempre; el catálogo ya incluye los casos de DL-8) |
| Mutaciones manuales de los seis módulos (`biestables`, `fsm`, `sintesis`, `circuito`, `bloques`, `temporizacion`) | 39 de 39 detectadas tras añadir pruebas (5 sobrevivían, §3) |
| `ruff check` sobre los ficheros nuevos y tocados | sin hallazgos |
| Suite amplia (laboratorio digital, E0, F8-Q, interfaz) | ver §5 |
| DL-8b: `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl8b_secuencial.py -p no:cacheprovider` | 79 passed |
| DL-8b: `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py -p no:cacheprovider` | 371 passed, 2 xfailed (50 casos oficiales de DL-8, 7 nuevos) |
| DL-8b: la lista de pruebas del pipeline `digital.yml`, local | 1497 passed, 2 xfailed (antes de sincronizar el catálogo fallaba `test_catalogo_sincronizado`: es la puerta de la regla 11 y faltaban las 7 filas) |
| DL-8b: mutaciones manuales (§3 bis) | 34 de 34 detectadas tras añadir 3 pruebas (5 sobrevivían) |
| DL-8b segunda vuelta (2026-12-03): `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl8b_secuencial.py tests/test_dl8b_ui_secuencial.py tests/test_dl8_validacion_oficial.py -p no:cacheprovider` | 91 + 8 + 61 passed (61 casos oficiales de DL-8, 10 nuevos de Kuphaldt) |
| DL-8b segunda vuelta: `tests/test_dl0_validacion_oficial_mit6004.py` (puerta del catálogo) | 320 passed, 2 xfailed |
| DL-8b segunda vuelta: mutaciones manuales (§3 ter) | 17 de 17 detectadas tras añadir 2 pruebas (2 sobrevivían) |
| DL-8b tercera vuelta (2026-12-03): `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl8b_secuencial.py tests/test_dl8b_ui_secuencial.py tests/test_dl8_validacion_oficial.py -p no:cacheprovider` | 125 + 11 + 73 passed (72 casos oficiales de DL-8, 21 de Kuphaldt, y la prueba de citas archivadas) |
| DL-8b tercera vuelta: `tests/test_dl0_validacion_oficial_mit6004.py` (puerta del catálogo, ahora también cuenta los excluidos) | 320 passed, 2 xfailed |
| DL-8b tercera vuelta: mutaciones manuales (§3 quater) | 16 de 16 detectadas tras añadir 1 prueba (2 sobrevivían) |
| DL-8b cuarta vuelta (2026-12-03): `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl8b_secuencial.py tests/test_dl8b_ui_secuencial.py tests/test_dl8_validacion_oficial.py -p no:cacheprovider -o addopts=""` | 133 + 12 + 102 passed (247) |
| DL-8b cuarta vuelta: `tests/test_dl0_validacion_oficial_mit6004.py` + `tests/test_dl8_validacion_oficial.py` (puerta del catálogo) | 422 passed, 2 xfailed (391 en el alcance, 389 coinciden; 101 casos de DL-8, 29 nuevos de Georgia Tech) |
| DL-8b cuarta vuelta: rejilla exhaustiva del JK maestro-esclavo, `PYTHONPATH=src python tests/herramientas/rejilla_maestro_esclavo.py N` | 12 secuencias por asignación: 19 683 asignaciones; las 19 206 que cumplen C, sin carrera; 9 de las 477 que la incumplen, con carrera. Con 100 secuencias, lo mismo (las mismas 9) |
| DL-8b quinta vuelta (2026-12-03): `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl8b_secuencial.py tests/test_dl8b_ui_secuencial.py tests/test_dl8_validacion_oficial.py -p no:cacheprovider -o addopts=""` | 250 passed |
| DL-8b quinta vuelta: rejilla exhaustiva del D maestro-esclavo, `PYTHONPATH=src python tests/herramientas/rejilla_maestro_esclavo_d.py 6` | 59 049 asignaciones de {1, 2, 3}^10, 6 secuencias cada una: D estable lejos del flanco → igual al modelo de retardo nulo en las 59 049; cota de hold (h ≥ inv) y cota de setup (s ≥ asentamiento del maestro − inv) bastan en las 59 049 (probadas en cota, cota + ½, cota + 2 y 10) |
| DL-8b quinta vuelta: mutaciones del servicio `sincronizador` | 6 de 6 detectadas |
| DL-8b sexta vuelta (2026-12-03): `tests/test_dl0_validacion_oficial_mit6004.py` + `tests/test_dl8_validacion_oficial.py` | 433 passed, 3 xfailed (404 en el alcance, 401 coinciden, 3 discrepan; 13 casos nuevos de Harris & Harris, 1 discrepa) |
| DL-8b sexta vuelta: mutaciones de `desfase_tolerable` y `resolucion_para_mtbf` | 8 de 8 detectadas tras añadir 1 prueba (2 sobrevivían) |
| DL-8b sexta vuelta: suite amplia (`-n 4`, antes del commit) | 2629 passed, 3 xfailed, 0 fallan (244 s) |
| DL-8b novena vuelta (2026-12-03): análisis con fases y latches (`tests/test_dl8b_sta.py`) | con un reloj y biestables de subida, mismas holguras que `temporizacion` en 300 redes y el periodo mínimo dentro del intervalo de la bisección (en todas las que tienen periodo mínimo, el valor más sencillo del intervalo es el exacto; las que fallan el hold dan «no hay» en los dos); punto fijo = recorrido desenrollado en tiempo absoluto en 250 redes aleatorias con varias fases y latches (incluidas las que no convergen); fórmulas de dos fases de Harris (lazo 2·tpdq + tpd1 + tpd2, hold tccq + tcd ≥ th − t_nonoverlap) en 150 casos; viabilidad monótona en T en una rejilla de 400 periodos en 150 redes |
| DL-8b novena vuelta: red leída del lienzo contra el motor de eventos (`test_red_del_lienzo_contra_el_motor_de_eventos`) | 200 esquemas aleatorios (biestables D de subida y bajada, puertas con retardos de subida y bajada distintos, ts = th = 0): en todos los que el análisis da holguras estrictamente positivas, el motor de DL-5 coincide con la captura ideal ciclo a ciclo; en más de 10 de los que no, la diferencia se ve |
| DL-8b novena vuelta: ventana exacta del D maestro-esclavo, `PYTHONPATH=src python tests/herramientas/rejilla_maestro_esclavo_d.py --exactos` | 59 049 asignaciones (4 contextos, paso ½): la ventana exacta nunca supera las cotas; en hold sobran 1 (19 933), 2 (22 697) o 3 (16 419); en setup, de 1 (162) a 6 (2 187). Ninguna de las fórmulas cerradas sencillas probadas coincide en todas (la mejor, h = máx(0, inv − g1), en 41 567) |
| DL-8b novena vuelta: `QT_QPA_PLATFORM=offscreen pytest -q -n 4 tests/test_dl*.py` + pruebas de catálogo/cobertura (antes del commit) | código de salida 0: 1784 pasan, 14 saltadas, 3 xfail (las 3 discrepancias oficiales); la suite completa del repositorio no se ejecutó |
| DL-8b novena vuelta: mutaciones (análisis con fases, red del lienzo, ventana exacta) | 20 de 20 detectadas tras añadir 2 pruebas (sobrevivían «latch con reloj bajo tratado como alto», porque el oráculo desenrollado comparte la función `ventana`, y «solo contextos con Q anterior = 0») |
| DL-8b décima vuelta (2026-12-03): relojes de periodos distintos (`tests/test_dl8b_sta_periodos.py`) | 200 redes aleatorias con 2–3 relojes de periodos 4–12 (latches y biestables de los dos flancos): en todas las que convergen (al menos 120), salidas por ventana, peor holgura de setup y de hold de cada par y mayor préstamo de cada latch iguales a los de un recorrido desenrollado con lista explícita de ventanas en tiempo absoluto (las que no convergen no se comparan con el desenrollado); reloj dividido por dos a mano (holguras 0, 1, 7, 0; periodo mínimo 10); con periodos iguales, una sola ventana (las pruebas de la novena vuelta pasan sin cambios); viabilidad monótona en la escala en 120 redes; tope de 64 ventanas |
| DL-8b décima vuelta: lienzo con relojes T y 2T contra el motor de eventos (`test_lienzo_con_dos_periodos_contra_el_motor_de_eventos`) | 200 esquemas aleatorios: en todos los que el análisis da holguras estrictamente positivas (más de 40), el motor captura como el modelo ideal en cada flanco; en más de 10 sin holgura se ve el fallo |
| DL-8b décima vuelta: latch D (`DLATCH`) en el motor y en el lienzo (`tests/test_dl8b_latch_lienzo.py`) | 300 ondas escalonadas aleatorias de D y EN (los dos niveles activos, retardo 1–3): Q(t) = L(t − d) del latch ideal en cada punto medio; D cambiando en un cierre da X en los dos órdenes de la cola (también al cerrar desde EN = X); cinco valores (EN = X); ida y vuelta en JSON; la FSM del lienzo lo rechaza; temporización del lienzo con latches contra el motor: 200 esquemas, en los que tienen holgura estricta (más de 60, más de 30 con préstamo) se captura como el modelo ideal en cada cierre; en más de 10 sin holgura se ve el fallo; clics reales en vivo (`test_latch_d_en_vivo_con_clics`) |
| DL-8b décima vuelta: `QT_QPA_PLATFORM=offscreen pytest -q tests/test_dl*.py` + pruebas de catálogo/cobertura (antes de las 2 pruebas de mutación y de la documentación) | código de salida 0: 1800 pasan, 14 saltadas, 3 xfail (las 3 discrepancias oficiales), contadas en la barra de progreso; la suite completa del repositorio no se ejecutó |
| DL-8b décima vuelta: mutaciones (hiperperiodo, servicio, latch en el motor) | 18 de 18 detectadas tras añadir 2 pruebas (sobrevivían «préstamo solo de la primera ventana» y «cierre desde EN desconocido no cuenta») |
| DL-8b octava vuelta (2026-12-03): mínimos empíricos del D maestro-esclavo, `PYTHONPATH=src python tests/herramientas/rejilla_maestro_esclavo_d.py 6 --minimos` | 59 049 asignaciones, 6 secuencias, paso ½: distancia cota − mínimo empírico en hold: ½ (174), 1 (19 759), 1½ (4 428), 2 (18 253), 2½ (11 160), 3 (5 275); en setup: de ½ (162) a 6 (495), la más frecuente 3 (18 145). La cota nunca está por debajo del mínimo empírico y solo en 174 y 162 asignaciones queda a ½ (el paso) de él |
| DL-8b octava vuelta: `QT_QPA_PLATFORM=offscreen pytest -q -n 4 tests/test_dl*.py` + pruebas de catálogo/cobertura (antes del commit) | código de salida 0: 1730 pasan, 14 saltadas, 3 xfail (las 3 discrepancias oficiales); la suite completa del repositorio no se terminó (se cortó a los 20 min, al 47 %, sin fallos hasta ahí) |
| DL-8b octava vuelta: mutaciones del servicio de temporización | 10 de 10 detectadas tras añadir 2 pruebas de borde (3 sobrevivían: T igual al periodo mínimo, periodo 0, holgura de hold exactamente 0) |
| DL-8b séptima vuelta (2026-12-03): suite amplia (`-n 4`, antes del commit) | 2635 passed, 3 xfailed, 0 fallan (205 s) |
| DL-8b séptima vuelta: lectura enumerada contra un enumerador por subconjuntos (`test_lecturas_enumeradas_contra_subconjuntos_y_conservadora`) | 120 circuitos asíncronos aleatorios (47 con pulsos estrechos, 17 con más de una secuencia posible): mismas secuencias en los 120; ningún bit garantizado por la conservadora cambia; bits con X: 374 (conservadora) frente a 61 (enumerada) |
| DL-8b séptima vuelta: mutaciones de la lectura enumerada | 11 de 12 detectadas tras añadir 1 prueba; 3 mutantes vivían en código redundante, que se quitó; el que queda es equivalente (solo cambia el número de simulaciones) |
| DL-8b cuarta vuelta: mutaciones manuales (§3 quinquies) | 24 de 25 detectadas tras añadir 2 pruebas (6 sobrevivían; el que queda es equivalente) |
| 2026-12-04 (rama `claude/peaceful-shannon-ge2ab1`, fusión de la décima vuelta con `main` + CI-6): `distinguir` sin recorte (`test_distinguir_sin_recorte_de_longitud`, `test_distinguir_contraejemplos_largos`) | 600 pares al azar contra el refinamiento por particiones de la unión disjunta (sin longitud máxima) y, donde cabe (≤ 2^16 secuencias), contra la enumeración de **todas** las secuencias hasta la cota teórica \|a\| + \|b\| − 1; anillos de 1–7 estados con contraejemplos de hasta 11 pasos (los del azar no pasan de 4) |
| 2026-12-04: mutantes de `distinguir` que se rinden a profundidad d | d = 3, 5, 8, 10: detectados (con las pruebas de antes, d = 5 sobrevivía); d = 11: no detectado (el contraejemplo más largo de las pruebas mide 11) |
| 2026-12-04: entradas/salidas externas y holgura por ventana (`tests/test_dl8b_sta_externas.py`, y la prueba del desenrollado de `test_dl8b_sta_periodos.py` ampliada) | 300 redes de un reloj contra `seq.temporizacion` (requisitos de entrada, tpd/tcd de salida y caminos entrada → salida trasladados a holguras); 200 redes con 2–3 periodos, latches y entradas/salidas externas en relojes y flancos al azar contra el desenrollado, **ventana a ventana**; las 200 de la décima vuelta también ventana a ventana (más de 5 pares cumplen en unas ventanas y no en otras); caso a mano (holguras 1, 5, 1, 0; periodo mínimo 9) |
| 2026-12-04: mutaciones (externas, por ventana, servicio) | 12 de 12 detectadas; 3 mutantes de control sin efecto, vivos como debe ser |
| 2026-12-04: `QT_QPA_PLATFORM=offscreen python -m pytest <lista de digital.yml> -o addopts="" -n 4 -q` sobre la fusión (antes de los cambios del día) | 1731 passed, 3 xfailed (88 s; Linux, Python 3.13) |
| 2026-12-04, tras los cambios: la lista de `digital.yml` (`-o addopts="" -n 4`) | 1738 passed, 3 xfailed (84 s). La primera ejecución dio 1 fallo: la prueba nueva de la lista detectó que faltaba `test_dl8b_sta_externas.py` en `digital.yml`; se añadió y se repitió |
| 2026-12-04, tras los cambios: suite amplia del §5 (`-o addopts="" -n 4`) | 2729 passed, 3 skipped, 3 xfailed, 0 fallan (261 s). La suite completa del repositorio no se ejecutó |
| 2026-12-04 (segunda tanda): periodo exacto (`tests/test_dl8b_sta_periodo_exacto.py`) | 400 redes de cuatro generadores (incluido uno con salidas de máximo negativo): `analizar` cumple en una rejilla de 133 periodos si y solo si el periodo está en [mínimo, máximo], y en los extremos exactos y no justo fuera; más de 30 con periodo máximo; las que tienen todo ts ≥ 0, sin máximo (corolario); evaluación por rectas = peor holgura de `analizar` en más de 500 escalas al azar; caso a mano [13,75; 40] (la bisección anterior daba «no hay periodo»); mínimo 0 y vacío; dos fases: mínimo exacto = 2·tpdq + tpd1 + tpd2; servicio con «Periodo máximo» |
| 2026-12-04 (segunda tanda): E/S externas en el lienzo (`tests/test_dl8b_sta_lienzo_externas.py`, `test_externas_del_lienzo_en_la_pestana`) | caso a mano igual a la misma red en texto; 150 cadenas de puertas con una entrada que cambia d después de cada flanco (estímulo de patrón) en el motor de eventos: en todas las de holguras estrictamente positivas (más de 40) captura como el modelo ideal; en más de 15 sin holgura se ve el fallo; 9 entradas de error; campo de la pestaña con clics reales |
| 2026-12-04 (segunda tanda): certificado de `distinguir` (`test_certificado_de_distinguir`, `test_distinguir_falla_cerrado_si_la_busqueda_miente`) | 400 pares: el comprobador acepta las respuestas de la búsqueda y rechaza conjuntos sin cerrar (quitando cada par), secuencias que no distinguen (todas las más cortas) y secuencias no mínimas; si la búsqueda devuelve algo falso, `distinguir` da error |
| 2026-12-04 (segunda tanda): mutaciones | 20 de 21 detectadas tras añadir 1 prueba (vivía «informe sin periodo máximo»); el que queda quita la comprobación en tiempo de ejecución de `periodo_exacto`, que solo actúa si el cálculo está mal (equivalente mientras sea correcto) |
| 2026-12-04 (segunda tanda): lista de `digital.yml` y suite amplia del §5 (`-o addopts="" -n 4`) | 1750 passed, 3 xfailed; 2741 passed, 3 skipped, 3 xfailed, 0 fallan. Local; la suite completa del repositorio no se ejecutó |
| 2026-12-04 (tercera tanda): casos oficiales de WUSTL CSE 260M (`WUSTL-*` en `tests/test_dl8_validacion_oficial.py`) | 8 casos pasados por el motor: periodo con desfase (6,5 y 10,3 ns), hold con desfase, cambio de la salida X (7 ns) y MTBF (24 735 × 10⁻⁶ s; 54 y 67 ns): **7 coinciden, 1 discrepa** (WUSTL-T-EX2C: la solución escribe 3 + 2 = 5 ns para un camino que ella misma dice de 5 ns; el motor da 7). Para que la prueba no haga cuentas se añadieron al motor `temporizacion.con_desfase`, `Informe.setup_por_entrada`/`hold_por_entrada`, `metaestabilidad.mtbf_periodos` y `periodo_para_mtbf` |
| 2026-12-04 (tercera tanda): incertidumbre de reloj y variación de retardos (`tests/test_dl8b_sta_robustez.py`) | `sta` con incertidumbre u contra `temporizacion.con_desfase` (300 redes de un reloj, más de 30 con autolazos); cada holgura pierde exactamente u salvo de un elemento a sí mismo (200 redes); periodo exacto con u contra la rejilla de `analizar` (120); **motor de eventos** con retardos de subida y bajada sorteados dentro del rango declarado y relojes desplazados de 0 a u por elemento (250 circuitos con latches y biestables): en los 70 con holguras > 0 coincide con el modelo ideal (69 con retardos distintos, 52 con desfases distintos); en 4 que el análisis sin u daba por buenos, el desfase se ve. La primera versión metía el desfase con un buffer en el reloj y falló: el buffer arranca en U hasta que pasa su retardo (artefacto de la prueba, no del análisis); se cambió a una entrada de reloj propia desplazada |
| 2026-12-04 (tercera tanda): comprobador de `distinguir`, exhaustivo en un alcance finito (`tests/test_dl8b_distinguir_exhaustivo.py`) | **todas** las máquinas de 1 y 2 estados con 0 o 1 bit de entrada y 1 de salida, Moore y Mealy (66 + 260 con 1 bit, 18 + 18 sin entrada), **todos** los pares con las mismas entradas (107 572, mezclas incluidas), **todos** los conjuntos de pares como certificado y **todas** las secuencias de longitud 0 a 5: acepta(P) ⇒ equivalentes; el conjunto alcanzable se acepta si lo son; acepta(s) ⇔ s distingue y es de longitud mínima; `distinguir` da `None` exactamente si son equivalentes y, si no, una secuencia mínima. Oráculo: la semántica por fuerza bruta con la cota del palomar |Qa|·|Qb|. 17 s |
| 2026-12-04 (tercera tanda): mutaciones | comprobador de `distinguir`: 8 de 8 detectadas por la prueba exhaustiva; `con_desfase`, requisitos por entrada, incertidumbre de `sta` y MTBF por periodos: 11 de 11 |
| 2026-12-04: demostración mecanizada del comprobador de `distinguir` (`formal/coq/Distinguir.v`, `tests/test_dl8b_distinguir_coq.py`, `external`) | Coq 8.18 (apt; Lean no se pudo instalar). Teoremas `check_none_sound`, `check_none_complete` y `check_seq_correct` para estados, salidas y número de entradas cualesquiera, Moore y Mealy/mezcla; `Print Assumptions`: sin axiomas. Diferencial modelo Coq (`vm_compute`) contra `verificar_distincion`: 1600 certificados en 200 pares aleatorios (1–4 estados, 0–2 bits, semilla fija), 1600 coinciden (260 aceptados, 1340 rechazados, las dos ramas). Mutantes del modelo Coq: 6 de 6 rompen la demostración; mutantes de Python: 6 de 6 detectados (4 por el diferencial, 2 por excepción antes de comparar). **No demostrado**: que el modelo sea el código Python (solo contrastado), la especificación `dist` (base de confianza) y la búsqueda `_distinguir_bfs` (no hace falta: su respuesta pasa por el comprobador) |
| 2026-12-04: búsqueda de `distinguir` y especificación demostradas en Coq; diferencial contra el modelo extraído | `_distinguir_bfs` pasa a ser por capas con la secuencia testigo de cada par (mismo resultado que la de cola en todas las parejas probadas). Teoremas nuevos sin axiomas: `bfs_correct` (la secuencia de la búsqueda la acepta el comprobador; si no hay, devuelve exactamente los pares alcanzables), `bfs_termina`, `spec_equivalentes` y `spec_mas_corta` (la definición `dist` es la de libro: misma sucesión de salidas con toda sucesión de entradas, cada máquina por separado), `check_none_libro`, `check_seq_libro`. Modelo = código: huella SHA-256 de las dos funciones y diferencial contra el modelo **extraído a OCaml**: todas las parejas de 1–2 estados y 0–1 bits (107 572 parejas, 3 378 168 certificados) y 3000 aleatorias de 1–6 estados (30 000), todas coinciden. Mutantes: 14 de 14 en el modelo Coq rompen la demostración; 6 de 6 en la búsqueda Python los detecta el diferencial. **No demostrado**: que Python ejecute el código como dice el modelo (no hay semántica formal de Python: contrastado, no demostrado); base de confianza, la definición de libro (`wordM`/`wordS`) y el convenio de la mezcla |
| 2026-12-04: el código de `distinguir` pasa a ser la **extracción** de la demostración | `tools/coq_a_python.py` compila `Distinguir.v` (falla si hay axiomas), lo extrae con `Extraction Language JSON` y lo traduce a Python sin optimizar (`_distinguir_extraido.py`, generado, no editar). `verificar_distincion` y `_distinguir_bfs` solo validan, pasan las máquinas a tablas y llaman a `tabla_check_none`/`tabla_check_seq`/`tabla_bfs`. Pruebas: regeneración idéntica desde cero; el traductor rechaza construcciones desconocidas; diferencial extracción Python vs extracción OCaml vs código anterior escrito a mano (todas las parejas de 1–2 estados y 0–1 bits; 3000 aleatorias de 1–6 estados): todo coincide. Se quitan las huellas SHA-256 (ya no hace falta: no hay código a mano que modelar). Coste: ~20× más lento (64 estados, 8 combinaciones: ~2 s). `coqchk` (verificador independiente) vuelve a comprobar la demostración. **El núcleo de Coq confirma cada respuesta** de la API pública (`distinguir`, `verificar_distincion`) por cómputo (`eq_refl`, sin extracción ni traductor, y luego `coqchk`) en todas las parejas de 1–2 estados y 0–1 bits y en las 3000 aleatorias; una respuesta falseada se rechaza. **No verificado**: fuera de esas respuestas, la extracción, el traductor y el puente siguen siendo de confianza (contrastados, no demostrados); el núcleo de Coq y `coqchk` a la vez; CPython y el hardware; la definición de libro se da por buena |
| 2026-12-04 (tercera tanda): lista de `digital.yml` y suite amplia del §5 (`-o addopts="" -n 4`) | 1775 passed, 4 xfailed (95 s); 2766 passed, 3 skipped, 4 xfailed, 0 fallan (237 s). El xfail nuevo es WUSTL-T-EX2C (discrepancia de la solución). Local; la suite completa del repositorio no se ejecutó |
| 2026-12-04 (cuarta tanda): incertidumbre en el texto, el lienzo y la pestaña (`test_incertidumbre_en_el_texto`, `test_incertidumbre_en_el_lienzo`, `test_incertidumbre_del_lienzo_en_la_pestana`) | el texto con `incertidumbre U` da lo mismo que construir la red en el dominio con u; B → B (autolazo) no pierde holgura y A → B sí; periodo mínimo 3,5 a mano; 5 entradas de error; 40 lienzos con u al azar iguales a la red del dominio; en la pestaña, con clics reales, u = 2 cambia la holgura de setup de 18 a 16 y deja el hold en −1 ✘. Mutaciones: 5 de 5 detectadas. Búsqueda de un caso oficial de latches: nada usable (ver `DIGITAL_VALIDACION_OFICIAL.md` §5) |
| 2026-12-04 (quinta tanda): retardo distinto en cada suceso (`test_retardo_distinto_en_cada_suceso_contra_el_motor_de_eventos`, `test_retardo_de_*`) | el motor de eventos (DL-5) admite `retardo_de` (opcional; sin él, la traza es idéntica, comprobado por digest): cada cambio de cada puerta, latch o biestable toma su propio retardo, sorteado en el rango [lo, hi] que ve el análisis, con relojes desplazados hasta u. 150 circuitos, 52 seguros según el análisis, 8 sorteos cada uno (416 simulaciones): todas coinciden con el modelo ideal; estirando el rango hasta hi + T/2, 24 fallan (la prueba distingue) |
| 2026-12-04 (quinta tanda): puntos de metaestabilidad (`tests/test_dl8b_sta_metaestabilidad.py`) | `sta.puntos_de_metaestabilidad`: elementos que capturan una entrada sin restricción (y si son la primera etapa de un sincronizador de dos); contra un recorrido hacia atrás en 400 redes; casos a mano; aviso «⚠ Posible metaestabilidad» en el informe; motor de eventos: la entrada que cambia justo en el flanco da X en el elemento señalado (si el motor procesa antes el dato que el reloj: el X del motor depende del orden de la cola), la misma a mitad de periodo no, y si no llega a ningún biestable, ninguno ve X |
| 2026-12-04 (quinta tanda): los mismos ejercicios oficiales por `sta` (`HH2E-3-33A-STA`, `HH2E-5-57B-STA`, `WUSTL-T-EX2B-STA`) | `periodo_exacto` da 430, 902 y 10,3 (este con incertidumbre 0,3), los de la solución. Son ejercicios ya catalogados, por otra entrada del motor; sin latches ni varias fases |
| 2026-12-04 (quinta tanda): mutaciones | 8 de 8 detectadas tras añadir 3 pruebas (vivían: retardo por suceso en un biestable, «directa» con una entrada directa y otra por lógica); 1 equivalente (latch como primera etapa) quitado del código. Lista de `digital.yml`: 1790 passed, 4 xfailed |
| 2026-12-04 (sexta tanda): periodo solo por el setup (`periodo_exacto(..., solo_setup=True)`, `InformeSTA.cumple_setup`) | 300 redes de cuatro generadores: cumple el setup en la rejilla de `analizar` si y solo si el periodo está en el intervalo; contiene al intervalo completo; en más de 20 solo el hold impedía todo periodo. El informe da «Solo por el setup …» cuando difiere. Oficiales por `sta`: WUSTL-T-EX1-STA (6,5) y HH2E-5-57C-TC-STA (3902), coinciden. Mutaciones 7 de 7. Búsqueda de casos oficiales de latches y de `set_input_delay`/`set_output_delay`: UBC ELEX 7660 (solución con sentencias SDC, no tiempos), hoja de ejercicios sin respuestas, Berkeley EE251B HW3 (CalNet, no pública): nada usable. Lista de `digital.yml`: 1794 passed, 4 xfailed |
| 2026-12-04 (séptima tanda): metaestabilidad en tiempo continuo (`tests/test_dl8b_metaestabilidad_continua.py`, 10 pruebas) | **modelo propio, sin caso oficial**: t_res(Δ) = τ·ln(T0/(2|Δ|)) si |Δ| < T0/2 (`resolucion`), (T0/Tc)·e^(−t/τ) (`probabilidad_sin_resolver`) y sincronizador de dos etapas con fallo si tcq + t_res > T − ts (`sincronizador_continuo`). Fórmula contra `math.log` (200 casos, 1e-12 relativo); bordes; rejilla determinista de 4000 desplazamientos del dato en 4 configuraciones: fallos a ±1 de N·p, y 1/(f_dato·p) = MTBF de `mtbf` (1e-20 relativo); rejilla de 2000 Δ: fracción con t_res > t a ±1/N de e^(−t/τ); 300 casos al azar: sin fallos, la salida es una de las de `sincronizador_posibles` (t_setup = t_hold = T0/2) y los flancos metaestables son sus violaciones; un caso a mano. Mutaciones: 14 de 16; las 2 vivas son equivalentes (un cambio justo en el flanco siempre está en la ventana; t_res = T − tcq − ts exacto no es alcanzable). Lista de `digital.yml` (con `QT_QPA_PLATFORM=offscreen`, como el workflow): 1804 passed, 4 xfailed (333 s); suite amplia del §5: 2795 passed, 3 skipped, 4 xfailed (281 s). No valida el modelo contra un biestable real; no está en la pestaña |
| 2026-12-04 (séptima tanda, 2.ª parte): medidas reales, ruido y conexión con el análisis | **Casos oficiales con medidas de biestables reales**: Texas Instruments SDYA006 (1997), 5 casos por el motor (`mtbf` con t_r = 0, `ajustar_mtbf` nuevo: τ y T0 a partir de dos medidas, `mtbf_sincronizador(..., pendiente=)` nuevo): 4 coinciden y 1 discrepa (TI-SDYA006-EQ16: la nota se equivoca en un factor 10 con sus propios datos; xfail estricto). Esas medidas son de MTBF frente al tiempo de espera; **no** miden t_res frente a Δ, así que no contrastan el modelo continuo: solo confirman, en biestables reales, la ley exponencial que el modelo reproduce. **Ruido**: `resolucion_con_ruido` (Δ efectivo = Δ + n, n normal de desviación σ; erfc propia en `Decimal`, contra `math.erfc` en [−8, 8] a 1e-13 relativo): 5 casos contra un Monte Carlo independiente de 4000 sorteos (5σ), y el promedio sobre Δ uniforme da la misma probabilidad que sin ruido (1e-3 relativo: el ruido no cambia el MTBF). **Análisis de tiempos**: `sta.resolucion_disponible` (t_r = T − tpd₁ − ts₂ − u de la primera etapa de un sincronizador) igual a la holgura de setup que da `analizar` en 300 redes; el informe la da y, con la línea `metaestabilidad tau=.. t0=.. intervalo=..` (o el campo «Lienzo: metaestabilidad»), la probabilidad por cambio y el MTBF. **Pestaña**: bloque «Sincronizador: resolución en tiempo continuo» (con ruido opcional). Mutaciones: 25 de 26 detectadas (3 vivían y tienen prueba nueva; el que queda, el umbral entre la serie y la fracción continua de erfc, es equivalente). Lista de `digital.yml` (offscreen): 1818 passed, 5 xfailed (342 s); suite amplia: 2809 passed, 3 skipped, 5 xfailed (322 s). La primera pasada falló `test_paquete_digital_puro_y_sin_float` (el ruido usaba `math.erfc`): de ahí la erfc en `Decimal` |
| 2026-12-04 (séptima tanda, 3.ª parte): latch CMOS en ngspice (`tests/test_dl8b_metaestabilidad_ngspice.py`, `external`) | ngspice 42 instalado con permiso del usuario. Latch maestro de un biestable D con puertas de transmisión, MOS de nivel 1 genéricos, 10 fF por nodo. **Sin ruido**: Δ0 por bisección hasta la resolución del `double`; a 10⁻¹³ … 10⁻²⁰ s de Δ0 por los dos lados captura el valor nuevo antes y el viejo después (como `resolucion`), y el retardo sigue tcq + τ·ln(T0/(2|Δ|)) con τ = 13,56 ps ajustada con dos puntos de un lado: los otros 14 puntos, a 0,5 ps o menos de `resolucion`; la τ del otro lado, 13,55 ps (0,08 %). Fuera de ese rango no se cumple y no se pide (10⁻¹²: zona no lineal; 10⁻²²: límite numérico). **Con ruido** (muestras gaussianas de 1 µA cada 1 ps en el nodo X, generadas en la prueba con semilla fija: ngspice 42 no deja fijar la semilla de `trnoise`, probado con `set rndseed`, `.options seed`, `.spiceinit` y `setseed`): 300 simulaciones; σ = 1,02·10⁻¹⁴ s por máxima verosimilitud; `resolucion_con_ruido` predice la proporción de capturas del valor nuevo (cada punto a 4σ binomiales y desviación conjunta < 23,51, χ² de 4 grados al 0,9999) y los cuantiles 10–90 % de t_res en Δ0, que no se usaron para ajustar. Mutantes del motor: 5 de 5 detectados (σ/2 y 2σ en P(nuevo), σ/2 en P(sin resolver), valor al revés, τ un 3 % mayor; el de 2σ solo lo detecta el contraste conjunto). 80 s por prueba (`lentos_medidos.txt`). En `digital.yml`, ngspice se instala en Ubuntu; en Windows y macOS la prueba se salta con motivo. Lista de `digital.yml` (offscreen): 1820 passed, 5 xfailed; suite amplia: 2811 passed, 3 skipped, 5 xfailed. **No es un biestable real**: nivel 1, una geometría, sin parásitos ni variación de proceso |
| 2026-12-04 (séptima tanda, 4.ª parte): latches con modelos de un proceso real en ngspice (`tests/test_dl8b_metaestabilidad_sky130.py`, `external`) | Modelos BSIM4 de SKY130 (SkyWater, 130 nm, esquina tt; subconjunto de bins en `tests/spice/sky130/`, procedencia y SHA-256 en su README, extraído con `tools/sky130_subconjunto.py`). **Seis circuitos**: latch con puertas de transmisión con W normales, W mínimas, con resistencias y capacidades parásitas de interconexión **estimadas** (300 Ω, 1–1,5 fF) y con L = 0,5 µm; latch C²MOS; latch SR de NAND habilitado. Δ0 por bisección hasta 10⁻¹⁹ s; a 10⁻¹² … 10⁻¹⁶ s por los dos lados el valor capturado sigue al lado (`resolucion`), y en 10⁻¹³ … 10⁻¹⁶ el retardo sigue tcq + τ·ln(T0/(2|Δ|)) con una τ por circuito (ajustada con dos décadas de un lado; las demás y el otro lado, predichas). τ medidas: 33,7 / 44,9 / 41,6 / 243,5 / 26,9 / 29,4 ps (TG, TG mínimo, TG con parásitos, L = 0,5 µm, C²MOS, NAND). **Variación de proceso y entorno**: 8 instancias del TG con desajuste de Vth por transistor (σ = 15 mV, semilla fija), −40 / 27 / 85 / 125 °C y Vdd 1,62 / 1,8 / 1,98 V: Δ0 cambia 11 ps entre instancias y τ va de 22,2 a 44,9 ps; la ley y el valor por el lado se cumplen en todas (en esta simulación τ crece al enfriar y al bajar Vdd). **Ruido** blanco, coloreado (lorentziano, τc = 50 ps) y 1/f (100 MHz … 200 GHz), corriente gaussiana por síntesis espectral con semilla fija: 200 simulaciones por espectro; σ por máxima verosimilitud 27 / 44 / 47 fs; `resolucion_con_ruido` predice la proporción de capturas (4σ binomiales por punto y desviación conjunta < 23,51) y los cuantiles 10–90 % de t_res en Δ0 con los tres espectros. **Tolerancias medidas, no supuestas**: con BSIM4 el aumento por década varía hasta ±5 % y la τ del otro lado difiere hasta un 3,6 % (TG con W mínimas); se pide 15 % de una década y 4 %. La década 10⁻¹² → 10⁻¹³ no cumple la ley (0,83–1,13 décadas: borde de la zona de pequeña señal) y por debajo de 10⁻¹⁶–10⁻¹⁷ s el ruido numérico de ngspice con BSIM4 cambia el lado: no se piden. Mutantes del motor: τ ×1,2, τ ×0,85, sin el factor 2, valor al revés y ley lineal, detectados en los 6 circuitos; σ ×2 y σ ×½ en la predicción de capturas, detectados en los 3 espectros. 6 min (`lentos_medidos.txt`). Lista de `digital.yml` (offscreen): 1825 passed, 5 xfailed. **No es silicio**: ningún biestable real medido frente a Δ (no se ha encontrado ninguna medida publicada con datos numéricos); desajuste solo de Vth (no de β ni esquinas ss/ff); parásitos estimados, no extraídos; ruido sintético, no el de los dispositivos |
| 2026-12-04: CI de GitHub | **no disponible**: los jobs de `digital.yml` no arrancan («recent account payments have failed or your spending limit needs to be increased»; el de macOS, «The configuration 'macos-14-arm64-us-xl' is not supported»). Las 100 últimas ejecuciones del repositorio: 69 fallidas y 31 canceladas, ninguna con éxito |
| 2026-12-04: lista de pruebas de `digital.yml` | faltaban `test_dl8b_sta.py`, `test_dl8b_sta_periodos.py` y `test_dl8b_latch_lienzo.py` (el pipeline, aunque arrancase, no las habría ejecutado); añadidas, y `test_dl_pipeline_lista.py` falla si un `tests/test_dl*.py` no está en la lista (comprobado: falla con la lista anterior) |

## 2. Matriz

| Id | Requisito (§) | Implementación | Supuestos / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| DL8-01 | Tablas características y de excitación D, T, JK, SR (§8.1) | `seq/biestables.py` | SR con S = R = 1 prohibido (`None`); tabla de excitación escrita a mano | `test_excitacion_es_la_inversa_de_la_caracteristica` (4 tipos × 4 transiciones), `test_caracteristicas_y_latches` | inversión por fuerza bruta de la característica | hecho |
| DL8-02 | Latch SR (NOR, NAND) y latch D (§8.1) | `latch_sr_nor`, `latch_sr_nand`, `latch_sr_habilitado` (cuatro NAND, punto fijo), `latch_d` | valor estable, sin retardos; la carrera y la oscilación del latch son de DL-5 (`carreras.py`) | `test_caracteristicas_y_latches`, `test_latch_sr_habilitado_contra_la_tabla`; oficiales KUPH-LAT-Q10 (motor de DL-5), Q11, Q17, Q26 | casos y tabla escritos a mano | hecho (solo nivel lógico) |
| DL8-03 | Maestro-esclavo desde puertas, preset/clear asíncronos, flanco de bajada (§8.1) | `biestables.paso_asincrono`, `simular_biestable`, `maestro_esclavo_d` (dos latches D de 4 NAND, relajados a punto fijo), `maestro_esclavo_jk` (JK disparado por pulso, NAND con realimentación del esclavo) | PRE'/CLR' activas a 0; las dos a 0 → Q = Q' = 1 y se marca; en cada instante cambia D antes que CLK | `test_paso_asincrono_exhaustivo` (todas las combinaciones, 4 tipos × 2 flancos), `test_simular_biestable_aleatorio_contra_referencia`, `test_maestro_esclavo_igual_al_d_de_flanco` (200 secuencias), `test_jk_maestro_esclavo_de_puertas_contra_captura_de_unos` (400), `test_jk_maestro_esclavo_difiere_del_de_flanco_solo_por_la_captura`, `test_jk_maestro_esclavo_con_retardos` (las mismas puertas en el motor de DL-5 con retardos), `test_condicion_c_del_maestro_esclavo_en_muestra_de_la_rejilla` (120 asignaciones de la rejilla con la condición C, sin carrera; 3 que la incumplen, con carrera) y la rejilla exhaustiva `tests/herramientas/rejilla_maestro_esclavo.py` (fuera de pytest); oficiales KUPH-FF-Q10, Q13, KUPH-CNT-Q10 | ecuaciones características escritas en la prueba; el D de comportamiento como oráculo del D de puertas; la regla de «captura de unos» escrita en la prueba para el JK | hecho con retardo nulo; con retardos (DL-5), en la rejilla {1, 2, 3}^9 de retardos enteros, coincide en todas las asignaciones que cumplen la condición C (inv − (ga + gm) < gc y inv − (gb + gmn) < gd: el pulso que el desfase del reloj deja pasar al esclavo es más corto que su retardo inercial) con las secuencias probadas. C es **suficiente**, no necesaria: de las 477 asignaciones que la incumplen solo 9 dieron carrera con 12 secuencias; fuera de la rejilla y de esas secuencias no está demostrado. D maestro-esclavo con retardos (quinta vuelta): `test_d_maestro_esclavo_con_retardos` y la rejilla exhaustiva {1, 2, 3}^10 (ver §1); las cotas de setup/hold son **suficientes**, no los valores mínimos, y la prueba enseña violaciones reales por debajo de ellas |
| DL8-04 | Modelo FSM Moore/Mealy, completo y determinista (§8.3) | `seq/fsm.py`: `FSM`, `desde_arcos`, `desde_tabla` | combinación = entero con la primera entrada como bit de más peso; ≤ 12 entradas, ≤ 4096 estados | `test_entradas_invalidas_fsm` | — | hecho |
| DL8-05 | Detección de problemas: arcos que se solapan (no determinismo), no exhaustivos, salidas sin definir, inalcanzables (§8.3) | `diagnosticar`; `desde_arcos` **rechaza** (fail closed) | condiciones con 0/1/- sobre las entradas | `test_diagnostico_de_buena_forma`, `test_diagnostico_contra_fuerza_bruta` (200 diagramas); oficiales W17FSM-P1A-A/B/C | recuento de arcos por combinación escrito en la prueba | hecho |
| DL8-06 | Simulación de la FSM (§8.3) | `simular` | Moore: salida del estado actual | usada en casi todas | — | hecho |
| DL8-07 | Minimización por particiones, paso a paso (§8.3) | `minimizar` (P0 por salida, refinamiento) | — | `test_minimizacion_tres_caminos` (250 FSM al azar, Moore y Mealy, 0–2 entradas, 1–7 estados) | tabla de implicación (código aparte) y **fuerza bruta** de todas las secuencias de longitud ≤ n − 1 (teorema de Moore); la reducida es equivalente y ya mínima | hecho |
| DL8-08 | Tabla de implicación con X inicial, condiciones y rondas (§8.3) | `tabla_implicacion`, `clases_desde_pares` | pares (Si, Sj) con i < j | la misma prueba; oficiales T07-P8A/B/C/D (las tres tablas de la solución), W17FSM-P4C, P6A | las tablas de la solución oficial | hecho |
| DL8-09 | Equivalencia FSM ↔ FSM con contraejemplo (§8.3) | `distinguir` (anchura sobre la máquina producto), `equivalentes` | mismo número de entradas y salidas | `test_distinguir_es_correcto_y_minimo` (300 pares), `test_distinguir_sin_recorte_de_longitud` (600), `test_distinguir_contraejemplos_largos` (anillos), `test_certificado_de_distinguir` (400) | el contraejemplo distingue al simular y ninguna secuencia más corta lo hace (enumeración); refinamiento por particiones de la unión disjunta (otro algoritmo, sin longitud máxima); enumeración completa hasta la cota teórica \|a\| + \|b\| − 1 donde cabe | hecho; desde 2026-12-04 cada respuesta se comprueba con un certificado en tiempo de ejecución (falla cerrado); el comprobador tiene demostración escrita (corrección y completitud, en `seq/fsm.py`) y verificación **exhaustiva** en el alcance de `test_dl8b_distinguir_exhaustivo.py` (1–2 estados, 0–1 bits de entrada, 1 de salida); fuera de ese alcance, demostración mecanizada en Coq de comprobador, búsqueda y especificación sobre un modelo contrastado con el código (huella y diferencial contra el modelo extraído; `formal/README.md`); antes, solo el argumento escrito |
| DL8-10 | Asignación de estados binaria, Gray, one-hot o dada (§8.3) | `sintesis.codificar` | — | `test_codificaciones_y_errores_de_sintesis` | valores escritos a mano | hecho; **sin** criterios de coste para elegir la asignación |
| DL8-11 | Síntesis con D/T/JK/SR: ecuaciones de excitación con Quine-McCluskey (§8.3) | `sintesis.sintetizar` (tabla codificada + `qm.quine_mccluskey` de DL-2) | ≤ 10 variables (bits + entradas); Moore: salidas solo con los bits | `test_sintesis_simulada_contra_la_fsm` (4 biestables × 40 FSM × 3 asignaciones × 2 tratamientos), `test_verificar_detecta_*`; oficiales T07-P2B/C, W17FSM-P4B, P6B | el circuito de las **ecuaciones** simulado con secuencias al azar frente a la FSM; `verificar` evalúa las ecuaciones (no la tabla) | hecho; el circuito generado son ecuaciones, **no** un esquema dibujado |
| DL8-12 | Estados ilegales de la asignación y recuperación (§8.3) | `no_usados` = `indiferente` / `inicial`; `recuperacion` | — | `test_recuperacion_por_el_palomar` (120), `test_codigos_no_usados_son_indiferentes_o_van_al_inicial` | palomar: con L = nº de no usados, alguna secuencia de longitud L se queda fuera ⇔ hay ciclo de no usados | hecho |
| DL8-13 | Análisis circuito con registros → FSM (§8.3, §22.10 B) | `seq/circuito.py`: `crear`, `paso`, `simular`, `analizar` (todos los códigos o solo los alcanzables) | ecuaciones con el lector de DL-0 (nombres de una letra y subíndice); reloj común, flanco de subida; SR prohibido → `DomainError` | `test_analisis_y_errores_de_circuito`; oficiales W17FSM-P2, T07-P7D/E | siguiente estado JK calculado a mano en la prueba | hecho; los circuitos se describen por ecuaciones, **no** desde el lienzo |
| DL8-14 | Registros de desplazamiento (§8.2) | `bloques.desplazamiento` (SISO); `registros.paralelo`, `desplazamiento` (SISO/SIPO/PISO/PIPO), `universal` | desplaza hacia Q0; universal: 00 conserva, 01 derecha, 10 izquierda, 11 carga (convenio propio); límite de 8 entradas | `test_desplazamiento_contra_lista` (4 modos), `test_universal_contra_lista` (500 pasos), `test_paralelo_y_limites`; oficiales T07-P7D/E, KUPH-SR-Q16 y KUPH-SR-Q13 (los cuatro modos del universal) | lista de Python desplazada a mano | hecho |
| DL8-15 | Contadores síncronos, módulo N asc/desc, BCD, Johnson, anillo (§8.2) | `contador_t`, `fsm_contador`, `johnson`, `anillo`, `periodo` | contador asíncrono (de rizado) **no**: necesita retardos (DL-5) | `test_contador_t_cuenta_en_binario`, `test_johnson_y_anillo`, `test_contador_modulo_sintetizado` (5 módulos × 2 sentidos × 4 biestables); oficiales W17SEQ-P5C y KUPH-SR-Q18 (anillo; desde 0…0 no sale) | k mod 2^n; 2n y n | hecho para síncronos |
| DL8-16 | LFSR con polinomio elegido (§8.2) | `bloques.lfsr` (Fibonacci) | c0 = 1, semilla no nula | `test_lfsr_periodo_igual_al_orden_de_x` (todo p irreducible de grado 2–7, 3 semillas) | **orden de x módulo p(x)** con aritmética de polinomios en enteros, escrita en la prueba | hecho; el CRC con LFSR y el contraste con `MATH_LAB` son de DL-22 |
| DL8-17 | Dimensionado: bits para N estados, cota de una composición, ROM (§10) | `bits_estado`, `cota_estados`, `tamano_rom`, `serie` | — | `test_serie_coincide_con_las_dos_simulaciones` (80); oficiales T07-P3A/B, P6A, W17FSM-P1C, P3 | simulación paso a paso de las dos máquinas en la prueba | hecho |
| DL8-18 | Preguntas de diagrama: estados previos, combinación válida desde cualquier estado | `estados_previos`, `secuencias_desde_cualquier_estado` | Moore | `test_preguntas_de_diagrama`, `test_secuencias_desde_cualquier_estado_contra_fuerza_bruta` (150); oficiales W17FSM-P4A, P5A | enumeración en la prueba | hecho |
| DL8-19 | Temporización: periodo mínimo, hold, setup/hold de entradas, tpd/tcd de salidas, desfase de reloj, tcd mínimo, desfase tolerable (§8.4) | `seq/temporizacion.py` (`desfase_tolerable` desde la sexta vuelta) | un solo reloj, flanco de subida; parte combinacional acíclica (si no, error); tiempos exactos (`Decimal`, sin `float`); si falla un hold **no hay periodo** | `test_temporizacion_contra_enumeracion_de_caminos` (300 redes), `test_tcd_de_salida_contra_enumeracion` (200), `test_tcd_minimo_es_la_frontera` (300), `test_temporizacion_entradas_invalidas`, `test_desfase_tolerable_contra_el_desfase_del_analisis` (150 redes), `test_bordes_de_desfase_y_de_resolucion`; desde 2026-12-04, entradas y salidas externas con restricción (`sta.entrada_ext`, `sta.salida_ext`, como `set_input_delay`/`set_output_delay`; en el texto, `entrada` y `salida`) y la holgura de cada ventana (`setup_ventanas`, `hold_ventanas`; el informe dice «falla en m de n ventanas»): `tests/test_dl8b_sta_externas.py`; desde la novena vuelta, `seq/sta.py` (varias fases, desde la décima también de periodos distintos sobre el hiperperiodo, biestables de bajada, latches con préstamo de tiempo, periodo mínimo por bisección exacta) con `tests/test_dl8b_sta.py`, la red construida desde el lienzo (`digital_seq.red_sta_de_esquema`) y `tcd_minimo` en la pestaña (`test_servicio_temporizacion_con_fases_y_tcd_minimo`, `test_temporizacion_con_fases_tcd_y_lienzo_en_la_pestana`); servicio y pestaña (octava vuelta): `test_red_de_texto_equivale_a_construirla_en_el_dominio` (300 redes aleatorias), `test_servicio_temporizacion_con_los_valores_oficiales_de_harris` (el circuito de HH2E-3-33 escrito en texto da 430, 70, 85, 330 y 140 ps, los de la solución), `test_servicio_temporizacion_errores` (11 entradas malas), `test_servicio_temporizacion_casos_de_borde`, `test_bloque_de_temporizacion_en_la_pestana`; 20 oficiales (T07-P6B, P7A–C, W17SEQ-*) y 10 de Harris & Harris (HH2E-3-33A–D, 3-35A–B, 5-57B–C, 5-59; 5-57C-HOLD discrepa por un desliz de la solución); desde 2026-12-04 (tercera tanda), `con_desfase` (desfase como dato; sin desfase de un registro a sí mismo), requisitos **por entrada** e incertidumbre de reloj en `sta` (`crear_red(..., incertidumbre=u)`), con `tests/test_dl8b_sta_robustez.py` y 5 oficiales de WUSTL CSE 260M (WUSTL-T-EX1, EX2A–D; EX2C discrepa por un desliz de la solución) | enumeración de **todos** los caminos por DFS frente a la programación dinámica; tcd mínimo: con él se cumple y con 0.5 menos no | hecho |
| DL8-20 | Metaestabilidad (modelo), cruce de dominios de reloj (§8.4) | `seq/metaestabilidad.py`: `mtbf`, `resolucion_sincronizador`, `mtbf_sincronizador`, `etapas_necesarias`, `cruces` | MTBF = e^(t_r/τ)/(T_w·f_clk·f_dato) en `Decimal`; t_r = (N−1)(T − tpd − ts); sincronizado = conexión directa a un registro del otro dominio que alimenta directamente a otro del mismo | `test_mtbf_formula_contra_math` (200 casos, 1e-12 relativo), `test_mtbf_monotonia_y_sincronizador`, `test_cruces_de_dominio`, `test_resolucion_para_mtbf_inversa_y_contra_math` (200); oficiales HH2E-3-37 (MTBF numérico y etapas) y HH2E-3-39 (tiempo de resolución para MTBF × 10) | fórmula reescrita con `math.exp` | parcial: fórmula y análisis estructural; el simulador de contadores asíncronos avisa de pulsos más estrechos que un mínimo y da una **lectura conservadora** (X en los biestables que reciben un pulso estrecho y en los que dependen de ellos: `test_modulo_con_borrado_estrecho_deja_de_estar_garantizado`, `test_incierto_solo_aguas_abajo`, `test_incierto_por_reloj_interno_y_por_pines`, `test_inciertos_crecen_con_el_ancho_minimo`); desde la séptima vuelta, **lectura enumerada** `asincrono.lecturas_posibles` (supuesto: cada pulso estrecho actúa del todo o no actúa; se simulan todas las combinaciones coherentes): `test_lecturas_enumeradas_contra_subconjuntos_y_conservadora`, `test_lectura_enumerada_del_modulo_10`, `test_lectura_enumerada_flanco_estrecho_y_asincrona_suprimida`, `test_lectura_enumerada_sin_estrechos_y_errores`, `test_servicio_contador_lectura_enumerada`; el servicio del contador la muestra junto a la conservadora; desde la séptima tanda, **modelo propio** del tiempo de resolución en tiempo continuo, t_res = τ·ln(T0/(2|Δ|)) (`resolucion`, `probabilidad_sin_resolver`, `sincronizador_continuo`; coherente con la ley e^(−t/τ) y con el MTBF de `mtbf`, sin caso oficial; §1), con ruido opcional (`resolucion_con_ruido`), en el informe del análisis con fases (`sta.resolucion_disponible`) y en la pestaña; contrastado con un latch CMOS simulado en ngspice (ley logarítmica en siete décadas, valor por el lado, ruido) y con seis latches y ocho instancias PVT con modelos BSIM4 de SKY130 (ruido blanco, coloreado y 1/f); casos oficiales con medidas de biestables reales para el MTBF y su ajuste (TI SDYA006, 4 coinciden, 1 discrepa), que no miden t_res frente a Δ; desde la cuarta vuelta `sincronizador_posibles` enumera las salidas posibles de una cadena de N etapas cuando el dato cambia en la ventana de setup/hold (la 1.ª etapa se resuelve al valor viejo o al nuevo, **supuesto**: antes de que muestree la 2.ª; con 1 etapa marca la salida como posiblemente metaestable): `test_sincronizador_contra_oraculo` (300 casos contra una formulación aparte «cada cambio se captura en su flanco o en el siguiente»), `test_sincronizador_bordes_de_la_ventana`, `test_sincronizador_errores`; desde la quinta vuelta también en la pestaña (bloque «Sincronizador: salidas posibles»; `test_servicio_sincronizador`, `test_bloque_del_sincronizador_en_la_pestana`); MTBF numérico con casos oficiales desde la sexta vuelta (Harris & Harris; su convenio es t_r = Tc − ts, sin tpcq); el modelo de salidas posibles, sin caso oficial |
| DL8-21 | Memorias (ROM, RAM, FIFO), detector de flancos, antirrebote, divisores de frecuencia (§8.2) | `seq/memorias.py` (`ROM`, `RAMAsincrona`, `RAMSincrona` lectura/escritura primero, `FIFO`; dimensionado `organizacion`, `organizacion_para`, `ampliacion`, `MemoriaAmpliada`, `multiplexado_direcciones`); `plantillas.detector_flanco`, `antirrebote`, `divisor` | RAM empieza desconocida (`None`); FIFO: desbordes son error; push y pop a la vez: sale primero | `test_ram_asincrona_y_sincrona_contra_dict` (2000 operaciones), `test_fifo_contra_deque`, `test_antirrebote_contra_referencia`, `test_divisor_y_flanco`, `test_memoria_ampliada_igual_que_una_ram_del_tamano_final` (6 planes × 400 accesos), `test_organizacion_*`, `test_organizacion_cuadrada_invariantes`, `test_multiplexado_de_direcciones`, `test_servicio_memoria`, `test_bloque_de_memoria_en_la_pestana`; oficiales KUPH-MEM-Q9, Q10, Q13, Q14 y 29 de Georgia Tech (organización cuadrada de DRAM, sistemas con bancos y decodificador) | `dict`, `deque` y referencias escritas en la prueba | hecho (modelo de comportamiento; sin tiempos de acceso). Desde la cuarta vuelta el dimensionado, la ampliación, el chip cuadrado y el multiplexado están en la pestaña (bloque «Memoria: dimensionar y ampliar»); RAM/FIFO ciclo a ciclo sin caso oficial |
| DL8-22 | Editor de diagramas de estados, tabla editable, simulación sobre el diagrama, pestaña «Secuencial» (§8.3, §3.1) | `application/digital_seq.py` (servicio), `ui/digital_seq_view.py` (`DiagramaEstados`, `Cronograma`, `DigitalSeqView`), pestaña en `ui/logic_analyzer.py` | el diagrama se convierte en FSM y se diagnostica (solapes, huecos) antes de usarlo | `test_servicio_diagrama_ida_y_vuelta` (9 plantillas), `test_servicio_diagrama_incompleto_diagnostica`, `test_ui_pestana_secuencial_se_construye`; `tests/test_dl8b_ui_secuencial.py`: dibujar un detector con clics, arrastrar (con recorte al borde), borrar estado y arco, doble clic para renombrar/salida/inicial, nombre repetido; diálogos reales de estado y de arco rellenados con el teclado (Ctrl+A, texto, flechas, Intro) y cancelados con Escape | la máquina dibujada se compara con `distinguir` contra la plantilla | hecho (el aspecto de los diálogos no se prueba; offscreen) |
| DL8-23 | Biestables en el lienzo del editor y en el motor de eventos (DL-5) | `digital2/valores.biestable` (cinco valores), `digital2/motor` (`Puerta.es_biestable`, flanco, asíncronas), `drc` (DRC-11/14, lazos por biestable permitidos), `esquema`, `puente`, `application/digital_design` (`set_flipflop`, `evaluar_secuencial`), `ui/digital_editor`; desde la décima vuelta el latch D por nivel `DLATCH` (pin CLK = EN, `flanco` asc/desc = transparente con EN = 1/0) | inicial 0 por defecto, 1 o X (desconocido, como sin reset); con datos o reloj desconocidos se prueban todas las completaciones y si discrepan sale X/U; la tabla de verdad, las expresiones y `build()` rechazan biestables (DRC-14) | `test_valores_biestable_binario_y_conservador`, `test_lienzo_biestable_d_en_vivo`, `test_lienzo_json_y_asincronas`, `test_motor_contador_sincrono_y_clear`, `test_drc_lazo_por_biestable_permitido_y_atributos`, `test_lienzo_refusa_tabla_y_expresiones`, `test_lienzo_valor_inicial_desconocido`, `test_biestable_d_en_vivo_con_clics` (clics reales en modo en vivo), `tests/test_dl8b_latch_lienzo.py` y `test_latch_d_en_vivo_con_clics` (latch); oficiales KUPH-CNT-Q10, KUPH-FF-Q24 | `paso_asincrono` (otro módulo) como oráculo binario; completaciones para X | hecho (en el motor ampliado no hay anchura mínima de pulso ni metaestabilidad; el simulador de contadores asíncronos sí avisa de pulsos estrechos). **Corregido en DL-10 (2026-12-05):** con un dato que cambia en el mismo ciclo delta que el flanco, el resultado dependía del orden de la cola y no era conservador (p. ej. T 1→0 en el flanco daba «se queda» seguro). Ahora el motor numera los ciclos delta y prueba el dato con su valor de antes y el de ahora (X si discrepan), en los dos órdenes: `test_carrera_dato_reloj_da_x_sea_cual_sea_el_orden` (8 casos, fallan con el motor anterior), `test_carrera_que_no_cambia_el_resultado_y_dato_por_puerta` y el diferencial de carreras de DL-10 |
| DL8-24 | Traza E0 `digital.fsm-synthesis` («Muéstrame por qué» de la síntesis) | `domain/execution/digital_fsm.py` (`explicar_sintesis`, `reproducir`) | tabla en trozos de 500 caracteres (límite 512 de E0); un solo RESULT | `test_e0_sintesis_pasa_y_reproduce` (6 plantillas × 4 biestables, todas las comprobaciones PASS, `replay` EQUIVALENT), `test_e0_tabla_larga_en_trozos_y_error` | particiones frente a tabla de implicación; misma clase ⇔ `distinguir`; `verificar`; cada ecuación fila a fila | hecho |
| DL8-25 | Plantillas (detector de secuencia, semáforo, ascensor, expendedora) | `seq/plantillas.py` (9: detector de secuencia Moore/Mealy con o sin solapamiento, flanco, antirrebote, divisor, semáforo, ascensor, expendedora, protocolo) | semáforo, ascensor, expendedora y protocolo son modelos didácticos con enunciado propio (docstring) | `test_detector_de_secuencia_contra_subcadenas` (150 patrones × 4 variantes), `test_plantillas_validas_y_texto_ida_y_vuelta`; oficial Q09B-P3B | búsqueda de subcadenas | hecho (las de enunciado propio solo se prueban como bien formadas, no contra una especificación independiente) |
| DL8-26 | Validación oficial (regla 11) | `tests/test_dl8_validacion_oficial.py`, filas `DL-8` de `DIGITAL_VALIDACION_OFICIAL.md` | entradas = nuestra transcripción de las figuras | 114 casos (2026-12-03) | respuestas de la solución oficial; las de Kuphaldt, contra el extracto archivado (`test_kuphaldt_citas_en_el_archivo`); las de Georgia Tech, contra el PDF del curso (no archivado: sin licencia abierta; SHA-256 en el catálogo) | 113 coinciden, 1 discrepa (HH2E-5-57C-HOLD, desliz de la solución), 0 sin soporte; excluidos con motivo en su §4. 2026-12-04: + 4 de síntesis de FSM de Harris & Harris (3.23, 3.25, 3.27, 3.29): 3 coinciden y 1 discrepa (HH2E-3-29: la ecuación impresa de S'1 contradice la tabla de la propia solución); HH2E-3-23 es el primer caso con indiferentes (código no usado) y respuesta mínima impresa. Recuento total al día en `DIGITAL_VALIDACION_OFICIAL.md` §2 |

## 2 bis. Latches y préstamo de tiempo: respuestas publicadas (2026-12-23)

N. Weste y D. Harris, *CMOS VLSI Design*, 4.ª ed., cap. 10. Respuestas:
<https://pages.hmc.edu/harris/cmosvlsi/4e/solutions4eodd.pdf> (soluciones impares, SHA-256
`709b026f3c8923bc1c0e5a34cf4b3576511922233a880491559185ac4fa0a93e`). Figuras 10.54 y 10.55:
<https://pages.hmc.edu/harris/cmosvlsi/4e/figures/cmos10.ppt>. Los enunciados están en el libro.
Prueba: `tests/test_logic_phases.py`, por `application.logic_phases` (entrada pública sobre
`seq.sta`). Comparación exacta, sin tolerancia: son sumas de enteros. Es transcripción nuestra
de las figuras y de la tabla 10.5. Como pide el enunciado de 10.9 y 10.11, los retardos de los
latches van dentro de la lógica (0 en el circuito). Este recuento va aparte del de
`DIGITAL_VALIDACION_OFICIAL.md`.

| Caso | Pregunta | Oficial | Motor | Resultado |
|---|---|---|---|---|
| `WH4-10.5b` | lo más que se puede tomar prestado, dos fases al 50 %, 500 ps | 225 ps | 225 ps | coincide |
| `WH4-10.9a-1200` | 550, 580, 450, 200; quién toma prestado | nadie | nadie | coincide |
| `WH4-10.9a-1000` | lo mismo a 1000 ps | 50 L1, 130 L2, 80 L3 | igual | coincide |
| `WH4-10.9a-800` | lo mismo a 800 ps | 150 L1, 330 L2; L3 no llega | igual | coincide |
| `WH4-10.9b-1200` | 300, 600, 400, 550 | nadie | nadie | coincide |
| `WH4-10.9b-1000` | lo mismo a 1000 ps | 100 L2, 50 L4 | igual | coincide |
| `WH4-10.9b-800` | lo mismo a 800 ps | 200 L2, 200 L3, 350 L4, 250 L1; L2 no llega | igual | coincide |
| `WH4-10.11a` | periodo mínimo con 100 ps de desfase; 300, 400, 200, 350 | 700 ps | 700 ps | coincide |
| `WH4-10.11b` | lo mismo; 300, 400, 400, 550 | 825 ps | 825 ps | coincide |
| `WH4-10.11c` | lo mismo; 300, 900, 200, 350 | 1200 ps | 1200 ps | coincide |
| `WH4-10.1a` | lo más que puede tardar la lógica con biestables, 500 ps | 385 ps | 385 ps | coincide |
| `WH4-10.1c` | lo mismo con latches de pulso de 80 ps | 460 ps | 460 ps | coincide |
| `WH4-10.3a` | lo menos que tiene que tardar la lógica, biestables | 0 | 0 | coincide |
| `WH4-10.3b` | lo mismo, dos fases al 50 % | 0 | 0 | coincide |
| `WH4-10.3d` | lo mismo, latches de pulso de 80 ps | 75 ps | 75 ps | coincide |
| `WH4-10.5d` | lo más que se puede tomar prestado, pulso de 80 ps | 55 ps | 55 ps | coincide |

En alcance 19: 16 coinciden, 0 discrepan, 0 sin soporte, 3 parciales.

- **Parciales, no cuentan como resueltas:** `WH4-10.1b`, `10.3c` y `10.5c`. Para que el motor dé
  la respuesta, la prueba tendría que elegir cómo se reparte la lógica o calcular cuándo baja
  cada fase.
- **Fuera:** 10.5a es de biestables, que no toman prestado. 10.7 es una demostración, y del 10.13
  al 10.25 son de otros temas (dominó, simulación de transistores, metaestabilidad).

Esto valida esos 16 casos, no el análisis en general. Aparte, 1200 circuitos al azar, 600 de ellos
con latches de pulso, coinciden con una cuenta ciclo a ciclo escrita en la prueba. Esa prueba
encontró un fallo de `periodo_exacto`: con un lazo justo y otro demasiado lento a la vez podía
acabar en «error interno». Corregido.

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

## 3 bis. Mutaciones de DL-8b

34 mutantes a mano sobre `biestables` (asíncronas, flanco, maestro-esclavo), `registros`,
`asincrono`, `memorias`, `metaestabilidad`, `plantillas`, `texto`, `digital2/valores`
(biestable de cinco valores), `application/digital_seq` (`fsm_de_esquema`,
`distinguir_esquema`) y `execution/digital_fsm`, contra `tests/test_dl8b_secuencial.py` y
`tests/test_dl8_validacion_oficial.py`. Primera pasada: 29 detectados, 5 vivos:

| Mutante vivo | Por qué vivía | Prueba añadida |
|---|---|---|
| `cruces` sin mirar si la conexión al primer registro es directa (dos mutantes) | las pruebas solo tenían cruces con todas las conexiones directas o ninguna | `test_cruces_exige_conexiones_directas_en_las_dos_etapas` |
| texto: sin rechazar una cabecera repetida | el caso de error daba antes «clave desconocida» | `test_texto_cabecera_y_estado_repetidos` |
| texto: sin rechazar un estado repetido | `desde_tabla` también lo rechaza; ahora se comprueba el mensaje propio | la misma |
| `distinguir_esquema` sin permutar las entradas | todas las FSM de prueba tenían las entradas en orden alfabético | `test_servicio_entradas_fuera_de_orden_alfabetico` |

Segunda pasada sobre esos 5: detectados todos. Un mutante detectado dice que la prueba
distingue ese cambio, no que el código sea correcto (regla 5).

## 3 ter. Mutaciones de la segunda vuelta de DL-8b

17 mutantes sobre `maestro_esclavo_jk`, los avisos de `asincrono.simular`, el valor inicial
X (`digital_design`, `drc`, `fsm_de_esquema`), las ampliaciones de `fsm_de_esquema` (flanco
de bajada, asíncronas atadas) y los textos del servicio. Primera pasada: 15 detectados.

| Mutante vivo | Por qué vivía | Prueba añadida |
|---|---|---|
| muestra sin asentar solo con cambios simultáneos (sin mirar los pendientes) | con tpd 1 y medio periodo entero siempre había un cambio en el mismo instante | `test_aviso_de_rizado_con_cambios_aun_por_llegar` (tpd 2, medio periodo 5) |
| sin aviso de pulso estrecho en un reloj interno | solo se comprobaban los avisos del borrado | `test_aviso_de_pulso_estrecho_en_un_reloj_interno` |

Una repetición intermedia dio «detectado» porque la prueba nueva fallaba también sin
mutante; se corrigió la prueba y se repitió: los 17 detectados con la base en verde.

## 3 quater. Mutaciones de la tercera vuelta de DL-8b

16 mutantes sobre el dimensionado y la ampliación de memorias, el multiplexado de
direcciones, `latch_sr_habilitado` y la lectura conservadora de `asincrono.simular`.
Primera pasada: 14 detectados.

| Mutante vivo | Por qué vivía | Prueba añadida |
|---|---|---|
| sin incertidumbre por un pulso estrecho en un reloj interno | en las pruebas, el biestable que daba el pulso ya era incierto y su dependiente lo heredaba | `test_incierto_por_reloj_interno_y_por_pines` (el pulso sale de un borrado ancho) |
| sin propagación por pines ni asíncronas | los dependientes por CLR también recibían el pulso | la misma prueba (Q3 copia Q2 por su pin D) |

La prueba nueva pasa sin mutantes y detecta los dos; los 16 detectados.

## 3 quinquies. Mutaciones de la cuarta vuelta de DL-8b

25 mutantes sobre `organizacion_cuadrada`, `ChipCuadrado`, `Ampliacion.decodificador_nm`,
el servicio `memoria` y `sincronizador_posibles`. Primera pasada: 19 detectados.

| Mutante vivo | Por qué vivía | Prueba añadida |
|---|---|---|
| `decodificador_nm` sin el caso «sin decodificador» | ningún caso ampliaba solo en ancho | `test_ampliacion_sin_decodificador_y_cuadrado_con_ancho_raro` |
| sin exigir ancho potencia de 2 en el chip cuadrado | los anchos raros probados daban un exponente impar | la misma prueba (`8 × 3`: 24 bits, exponente 4) |
| ventana sin «cambio justo en el flanco» | con ts, th > 0 ese caso ya está dentro de la ventana | `test_sincronizador_bordes_de_la_ventana` (ventana nula) |
| ventana cerrada por el lado del setup | ningún cambio caía justo en t − ts | la misma prueba |
| valor ideal contando el cambio justo en el flanco | ídem | la misma prueba |
| columnas = 2^((e + 1) // 2) | **equivalente**: solo difiere con e impar, que se rechaza antes | ninguna |

Tras las dos pruebas: 24 de 25 detectados, y el que queda es equivalente.

## 4. Huecos y lo que no está demostrado

- **CI**: ninguna ejecución de GitHub Actions sobre DL-8/DL-8b ha llegado a arrancar (2026-12-04:
  facturación de la cuenta; el runner de macOS además no se admite). Todas las cifras de este
  documento son locales (Linux, contenedor). Windows y macOS no se han probado.
- **Interfaz** (DL-8b): hay pruebas con eventos de ratón reales del editor de diagramas y de
  un biestable en vivo en el lienzo, y desde la tercera vuelta los diálogos de estado y de
  arco se abren de verdad y se rellenan con el teclado (`test_dl8b_ui_secuencial.py`). Todo
  offscreen: el aspecto no se prueba, y la simulación paso a paso de la pestaña solo se
  construye. Desde la cuarta vuelta el dimensionado y la ampliación de memorias sí están en
  la pestaña, y desde la quinta el sincronizador.
- **Biestables en el lienzo**: valor inicial 0 por defecto, 1 o X (desconocido); en el motor
  ampliado no hay anchura mínima de pulso ni metaestabilidad; el modo en vivo vuelve a
  simular toda la historia (hasta 2000 pasos). `fsm_de_esquema` admite un solo reloj, todos
  los biestables del mismo flanco (subida o bajada), asíncronas solo atadas a 1 constante,
  ningún inicial X y biestables + entradas ≤ 10; recorre solo los códigos alcanzables.
- **Contadores asíncronos**: los avisos no cambian la simulación, que sigue siendo binaria.
  La lectura conservadora marca X lo que deja de estar garantizado tras un pulso estrecho
  (sin recuperarse nunca: es una cota que puede marcar de más). Desde la séptima vuelta la
  lectura enumerada da las secuencias posibles y marca X solo lo que cambia entre ellas (en
  120 circuitos aleatorios, 61 bits X frente a 374), pero descansa en un **supuesto**: un
  pulso estrecho actúa del todo o no actúa (no hay estados intermedios duraderos ni
  metaestabilidad). Crece exponencialmente con el número de pulsos estrechos: se rinde a
  las 512 simulaciones (un contador de módulo 10 con 30 pulsos ya no cabe) y no admite un
  semiperiodo de CLK menor que el ancho mínimo; en esos casos queda la conservadora.
- **Maestro-esclavo**: la hipótesis de la tercera vuelta («coincide salvo si el inversor de
  CLK tarda más que el camino del maestro») era incorrecta: en la rejilla exhaustiva
  {1, 2, 3}^9 hay asignaciones con el inversor más lento y sin carrera. En la rejilla, la
  condición C (DL8-03) es suficiente para que no haya carrera: 19 206 de 19 683
  asignaciones la cumplen y ninguna dio carrera; de las 477 restantes, 9 la dieron (todas
  con inv = 3 y las puertas del esclavo y gb, gmn a 1), con 12 secuencias aleatorias por
  asignación (`rej9`, 114 s). Con 100 secuencias por asignación el resultado es el mismo: 0 carreras con C y las mismas 9 sin C (entre 77 y 95 de las 100 secuencias difieren). Es una rejilla de retardos enteros y unas
  secuencias concretas, no una demostración para retardos reales; tampoco se modela la
  anchura mínima de pulso aparte del retardo inercial. El D maestro-esclavo con retardos
  (quinta vuelta) coincide con el de retardo nulo en toda la rejilla {1, 2, 3}^10 cuando D
  está estable lejos del flanco; para D cerca del flanco solo se dan cotas suficientes de
  setup y hold (no los mínimos: estos dependen de la carrera dentro del latch y de los
  retardos inerciales), comprobadas en cuatro puntos por asignación y 6 secuencias. La
  octava vuelta midió cuánto sobran con secuencias aleatorias; la novena da el **mínimo
  exacto en el modelo de eventos** (`seq/maestro_esclavo.ventana_d_maestro_esclavo`, en la
  pestaña): 4 contextos (Q y D anteriores), un cambio de D, rejilla de paso G/2 con G el mcd
  de los retardos (el resultado solo cambia en múltiplos de G; en el múltiplo exacto depende
  del orden de sucesos simultáneos y se declara «>»). Es exacto para ese modelo (retardo
  inercial fijo, sin anchura mínima aparte ni metaestabilidad), para un único cambio de D y
  hasta el máximo barrido; por encima se apoya en las cotas suficientes. No hay fórmula
  cerrada: depende de casi todas las puertas, también de las del esclavo.
- **Metaestabilidad**: desde la sexta vuelta el MTBF numérico coincide con dos ejercicios
  oficiales (Harris & Harris 3.37 y 3.39; dos cifras significativas y 69 ps). Fórmula del MTBF, análisis estructural de cruces y (cuarta vuelta)
  las salidas posibles de un sincronizador con el supuesto de resolución antes de la etapa
  siguiente; el tiempo de resolución no se simula y la probabilidad de que el supuesto
  falle solo la da la fórmula del MTBF. El tutorial 8 de 2009 y P7 de la hoja de 2017 son conceptuales; los casos numéricos son los de Harris & Harris. DL-14
  (circuitos asíncronos: tabla de flujo, carreras críticas) no forma parte de DL-8b.
- **Casos oficiales de DL-8b**: el quiz 2 de 2009 (7), Georgia Tech ECE 2020/2030 (29:
  organización cuadrada de DRAM, sistemas de memoria con bancos y un problema de
  temporización; los PDF no se archivan) y las hojas de Kuphaldt (21:
  contadores de rizado, preset/clear, desplazamiento, antirrebote, condiciones de SR y JK,
  registro universal, anillo, latches, dimensionado y ampliación de memorias, condiciones de
  tiempo). Siguen **sin** caso oficial: frecuencia máxima de un contador de rizado con tpd
  dados, maestro-esclavo de puertas y el comportamiento ciclo a ciclo de RAM/ROM/FIFO (el MTBF
  numérico tiene casos desde la sexta vuelta: Harris & Harris). Los extractos de Kuphaldt están archivados con SHA-256 (tercera vuelta); varias
  respuestas son cualitativas («must be larger», «unpredictable») y el caso comprueba la
  regla a un lado y otro, no un número; en algunos casos el montaje es nuestro.
- Asignación de estados: no hay criterios de coste para elegirla (se dan las tres y la
  dada); la síntesis es en dos niveles por función (sin compartir términos entre funciones).
- La síntesis da ecuaciones y, desde DL-8b, el **circuito dibujado** (biestables y puertas
  en el lienzo), que se comprueba simulándolo en el motor ampliado contra la FSM
  (`distinguir_esquema`); las mutaciones de puertas del circuito se detectan
  (`test_servicio_circuito_dibujado_mutado_se_detecta`).
- Temporización: un solo reloj y flanco de subida; el desfase es un número por registro, no
  un árbol de reloj; no hay latches en el análisis temporal. `desfase_tolerable` usa el
  convenio de peor caso de los libros (cualquier flanco puede adelantarse o retrasarse
  t_skew respecto a cualquier otro). Desde la octava vuelta el análisis está en la pestaña
  «Secuencial» (red en texto); desde la novena, también `tcd_minimo`, el análisis con
  **varias fases** (`seq/sta.py`: relojes del **mismo periodo** con su subida y bajada,
  biestables de flanco de bajada, **latches** con préstamo de tiempo) y la red **leída del
  lienzo** (puertas con su retardo, biestables con ts/th comunes). Desde la décima,
  relojes de **periodos distintos** (hiperperiodo; en el lienzo, `NOMBRE=s/b@periodo`) y
  **latches en el lienzo** (`DLATCH`, D → Q y EN → Q con el mismo retardo). Límites que
  quedan: como mucho 64 ventanas de un reloj por hiperperiodo (si no, falla cerrado); las
  fases de todos los relojes son fijas (sin relación de fase variable ni relojes
  asíncronos entre sí: se supone que todos arrancan alineados como se dan); un reloj que
  pasa por puertas o se usa como dato,
  tres estados, drenador abierto y asíncronas usadas fallan cerrado; en el motor, un latch
  transparente en un bucle sin retardo suficiente oscila (no se avisa aparte). Desde
  2026-12-04 hay holgura por ventana y entradas/salidas externas con restricción, en el
  texto de la pestaña y en la red leída del lienzo (campo «entradas y salidas externas»;
  la entrada, contrastada con el motor de eventos), **sin caso oficial** (los de
  `temporizacion` cubren entradas y salidas de un reloj como requisitos, no como
  restricciones externas; la salida del lienzo solo se contrasta con la misma red en
  texto, no con un circuito externo simulado). Periodo mínimo con fases: desde 2026-12-04
  **exacto** (`periodo_exacto`), sin el supuesto de monotonía, que era **falso** en general:
  la viabilidad es convexa en la escala (intervalo [mínimo, máximo]) y monótona si todo
  ts ≥ 0; con una salida de máximo negativo hay redes con periodo máximo, en las que la
  bisección anterior decía «no hay periodo» (defecto corregido). La demostración está en el
  comentario de la sección de `seq/sta.py`; descansa en que la estructura de captura solo
  depende del orden de las fases. Cada extremo se comprueba además con `analizar` en tiempo
  de ejecución (falla cerrado si no cuadra). **Alcance de la demostración** (tercera tanda,
  2026-12-04): incluye la **incertidumbre de reloj** u (constante: desplaza las rectas, el
  intervalo sigue siendo exacto) y la **variación de los retardos** dentro de [tcd, tpd]
  como argumento de monotonía (comentario en `seq/sta.py`: holgura ≥ 0 en el modelo ⇒
  ningún dato real cambia en la ventana de una captura), contrastado con el motor de eventos
  con retardos de subida y bajada distintos y relojes desplazados (una muestra, no la
  demostración). Lo que sigue **fuera**: la **metaestabilidad** (el análisis da condiciones
  suficientes para que no la haya; si una holgura es negativa o el dato viene de otro
  dominio no dice qué pasa: eso es el MTBF, un modelo estadístico; desde la quinta tanda
  `puntos_de_metaestabilidad` y el informe dicen **dónde** puede pasar —elementos que
  capturan entradas sin restricción— y si hay un sincronizador de dos etapas; desde la séptima tanda hay un **modelo propio** del tiempo de resolución en tiempo continuo, `sincronizador_continuo`, sin caso oficial; en su segunda parte el informe da el tiempo de resolución disponible de cada sincronizador y, con τ y T0, su MTBF, y la pestaña tiene el bloque del modelo continuo, con ruido opcional. en la tercera parte, t_res(Δ), el valor por el lado y el modelo de ruido se contrastan con un latch CMOS simulado en ngspice (nivel 1; §1): la ley logarítmica se cumple en siete décadas con una τ para los dos lados, y el ruido gaussiano predice la proporción de capturas y la distribución de t_res. en la cuarta parte, con modelos BSIM4 del proceso SKY130: seis latches (puertas de transmisión con varias geometrías y con parásitos estimados, C²MOS, NAND), ocho instancias con desajuste de Vth, temperatura y tensión, y ruido blanco, coloreado y 1/f; la ley se cumple en 10⁻¹³ … 10⁻¹⁶ s con tolerancias medidas (±5 % por década). **No demostrado**: nada de eso se ha medido en un biestable real (TI SDYA006 da MTBF frente al tiempo de espera, no t_res(Δ), y no se ha encontrado ninguna medida publicada de t_res frente a Δ con datos numéricos); las simulaciones no cubren esquinas globales ss/ff, desajuste de β, parásitos extraídos de un trazado ni el ruido propio de los dispositivos; fuera de 10⁻¹³ … 10⁻¹⁶ s (SKY130) o 10⁻¹³ … 10⁻²⁰ s (nivel 1) de Δ0 los latches simulados se apartan de la ley o llegan al límite numérico; y el análisis con fases sigue sin decidir qué captura un elemento metaestable: da el tiempo disponible y una estimación estadística); el jitter de ciclo a
  ciclo mayor que u; retardos fuera del rango declarado (la variación
  suceso a suceso **dentro** del rango sí se ha simulado desde la quinta tanda: 416
  simulaciones, una muestra; el argumento de que vale siempre es el comentario de `sta`); y la cota es conservadora (los caminos falsos cuentan). La
  incertidumbre está en el dominio (`crear_red`) y, desde la cuarta tanda, también en el
  texto de la pestaña (`incertidumbre U`) y en el lienzo (campo «Lienzo: incertidumbre de
  reloj»). Sin caso oficial de las E/S externas de `sta`; de latches, los de § 2 bis (hasta el 2026-12-23, ninguno: el único problema
  resuelto de latches encontrado con enunciado (Berkeley EE251B, 2024) pide inicio de
  sesión, y las soluciones de Weste y Harris (7.5–7.19) no traen el enunciado); WUSTL valida
  el desfase, el requisito de una entrada y el cambio de una salida en `temporizacion` (un
  reloj), no en `sta`.
- `distinguir`: desde 2026-12-04 cada respuesta lleva un **certificado** que se comprueba
  antes de devolverla (`verificar_distincion`, código aparte sin la búsqueda): si son
  equivalentes, un conjunto de pares con el de partida, cerrado por las transiciones y con
  salidas iguales (por inducción, ninguna secuencia distingue); si no, la secuencia se
  simula y las capas de pares alcanzables por secuencias más cortas no difieren (es la más
  corta). Si el certificado no cuadra, error (falla cerrado). Así **cada** respuesta
  devuelta está demostrada para esa entrada, siempre que el comprobador sea correcto (unas
  40 líneas; probado contra certificados falsos y con 4 mutantes, todos detectados). Desde
  la tercera tanda el comprobador tiene una **demostración escrita** de corrección y
  completitud (comentario sobre `verificar_distincion`: acepta(s) ⇔ s distingue y es de
  longitud mínima; acepta(P) ⇒ equivalentes, y el conjunto alcanzable se acepta si lo son)
  y una verificación **exhaustiva en un alcance finito** (todas las máquinas de 1 y 2
  estados con 0 o 1 bit de entrada y 1 de salida, todos los certificados candidatos; 8
  mutantes más, todos detectados). Desde el 2026-12-04 (con permiso del usuario) hay una
  **demostración mecanizada en Coq 8.18** (`formal/coq/Distinguir.v`; Lean no se pudo
  instalar: el instalador lo bloqueó el control de permisos y las descargas de GitHub dan
  403): corrección y completitud de las dos ramas para máquinas de cualquier tamaño, sin
  axiomas. Después también la búsqueda (termina; su respuesta la acepta siempre el
  comprobador) y la especificación, igualada a la definición de libro de equivalencia. Desde
  la misma fecha el código que se ejecuta **es la extracción** de esas definiciones
  (`tools/coq_a_python.py` → `_distinguir_extraido.py`), no un modelo escrito a mano. Queda
  sin demostrar, y no se puede reducir a cero: el núcleo y la extracción de Coq, el traductor
  JSON → Python (contrastado con la extracción a OCaml, exhaustivo en 1–2 estados y 0–1 bits
  y 3000 parejas aleatorias), el puente de tablas de `fsm.py`, CPython y la propia
  definición de libro (`formal/README.md`). Además, el veredicto se contrasta con el
  refinamiento por particiones y con la enumeración completa hasta |a| + |b| − 1.
- Las entradas de los casos oficiales son **nuestra transcripción** de las figuras; en
  W17FSM-P1A-C dos flechas no se leen con seguridad y se prueban las cuatro orientaciones; en
  W17FSM-P5A y P6B la entrada es la tabla o la asignación de la propia solución (se valida el
  apartado siguiente, no el que la da). En T07-P3B, P7A, P7B, P7D y W17SEQ-P5C la respuesta
  oficial es una regla y se comprueba sobre una rejilla o sobre todas las secuencias.
- Traza E0 `digital.fsm-synthesis`: hecha (DL-8b); con más de 2000 pares de estados la
  comprobación por pares queda `NOT_APPLICABLE` y con más de 256 filas no se detallan todas.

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

DL-8b, el mismo comando sobre el commit cdf51c5b (2026-12-02): **2494 pasan, 0 fallan, 2 xfail**
(las dos discrepancias oficiales de siempre), en 19 min 33 s. El pipeline «Diseño Digital» de
GitHub no se ha ejecutado sobre los commits de DL-8b (los últimos que aparecen, hasta 538eb3b1,
salen cancelados), así que no hay evidencia de CI.

Tercera vuelta de DL-8b (2026-12-03), el mismo comando con `-o addopts="" -x -n 4` sobre los
cambios de esa vuelta (antes del commit): **2573 pasan, 2 xfail, 0 fallan** (180 s). Es una
ejecución local; no hay CI.

Cuarta vuelta de DL-8b (2026-12-03), el mismo comando con `-o addopts="" -n 4` sobre los
cambios de esa vuelta (contenido del commit db8ccb93): **2611 pasan, 2 xfail, 0 fallan**
(257 s). Es una ejecución local; no hay CI.

Quinta vuelta de DL-8b (2026-12-03), el mismo comando con `-o addopts="" -n 4` sobre el
commit 1004d6c2 más la documentación: **2614 pasan, 2 xfail, 0 fallan** (172 s). Local; sin CI.
