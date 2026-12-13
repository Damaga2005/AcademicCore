# Diseño Digital, fase DL-14 cortes 1 (asíncronos en modo fundamental) y 2 (contadores): matriz de trazabilidad

Fecha: 2026-12-13. Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §22.3-A y §22.10 (DL-14, parte A): tablas de flujo,
estados estables e inestables, carreras críticas y no críticas, reducción de tablas
primitivas, asignación sin carreras, riesgos esenciales, ecuaciones de excitación y
realización con latches SR. Las partes B (análisis de circuitos secuenciales), C (ejercicios
MSI) y D (contadores) de DL-14 **no** están en este corte.

**Estado: corte 1 implementado en el dominio** (`src/academic_core/domain/digital/seq/fundamental.py`)
**y probado en local en Linux; sin interfaz**. 51 ejemplos oficiales en total: 47 coinciden
y 4 discrepan (1 excluido). Las 4 discrepancias se deben a la fuente: 3 son incoherencias de la propia
fuente y 1 es una elección entre varias soluciones válidas. Eso valida **solo esos
ejemplos** (§4). La CI de GitHub no se ha ejecutado (facturación de la cuenta).

**Corte 2 (parte D, contadores con secuencia arbitraria; solo dominio, sin interfaz):**
`src/academic_core/domain/digital/seq/contadores.py`, catálogo en §2.3. 22 ejemplos
oficiales: 16 coinciden y 6 discrepan (2 excluidos); las 6 discrepancias son erratas de las
soluciones o ecuaciones no mínimas de la fuente. El reservado 3 (14 casos) se pasó una vez
sin tocar el motor: 11 coinciden y 3 discrepan.

## 1. Comprobaciones (local, Linux, Python 3.13)

| Orden | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen OMP_THREAD_LIMIT=1 python -m pytest -n 3 -o addopts="" -p no:cacheprovider -q tests/test_dl14_*.py tests/test_dl13_mensajes.py tests/test_dl13_idioma_en.py tests/test_dl13_vocabulario_es.py tests/test_dl13_todas_las_plantillas.py tests/test_dl13_auditoria_plantillas.py tests/test_dl13_glosario_en.py tests/test_dl13_textos_regional.py tests/test_dl13_errores_e0_y_citas.py tests/test_dl13_plantillas_corte23.py tests/test_dl_pipeline_lista.py tests/test_architecture.py` | **481 passed, 4 xfailed** (las 4 discrepancias marcadas), 0 failed. Las pruebas DL-14 son 236 unitarias, 24 + 2 de desarrollo y 13 + 2 del reservado 1 |
| Tras añadir el reservado 2: `QT_QPA_PLATFORM=offscreen python -m pytest -n 3 -o addopts="" -p no:cacheprovider -q tests/test_dl14_*.py tests/test_dl_pipeline_lista.py` | **287 passed, 4 xfailed**, 0 failed |
| Tras añadir la verificación con retardos: `QT_QPA_PLATFORM=offscreen python -m pytest -n 3 -o addopts="" -p no:cacheprovider -q tests/test_dl14_*.py` | **335 passed, 19 skipped, 4 xfailed**, 0 failed (los 19 *skips* son semillas de la relación Unger-retardos con estados de paso o sin asignación) |
| Mutaciones del código de la verificación con retardos y de `unger_inconclusos` (7) | 5 detectadas de entrada; las 2 vivas (no informar las oscilaciones; no mirar el tercer cambio) las detectan 2 pruebas añadidas: 7/7 |
| Corte 2: `QT_QPA_PLATFORM=offscreen OMP_THREAD_LIMIT=1 python -m pytest -n 3 -o addopts="" -p no:cacheprovider -q tests/test_dl14_*.py` + mensajes DL-13 + `test_dl_pipeline_lista.py`, `test_architecture.py`, `test_dl8_secuencial.py`, `test_dl8_validacion_oficial.py`, `test_dl8b_secuencial.py` | **1107 passed, 19 skipped, 14 xfailed**, 0 failed (los xfail: 4 del corte 1, 6 de contadores y 4 de DL-8) |
| Mutaciones de `seq/contadores.py` (12) | 9 detectadas. 3 vivas: no preferir en la búsqueda voraz los candidatos que dejan menos no usados sin entrar (el resultado sigue arrancando solo: es una preferencia, no una propiedad comprobable), y quitar las comprobaciones de código repetido y de nombres raros (los errores los da igual otra capa, `fsm` o el analizador de expresiones, como `ValidationError`) |
| `ruff check src/academic_core/domain/digital/seq/fundamental.py tests/test_dl14_*.py` | sin avisos |
| Mutaciones a mano (19 escritas; 17 aplicables) sobre `fundamental.py`, con las tres pruebas DL-14 | 13 detectadas. De las 4 vivas, 3 son equivalentes: un estado final de una sola casilla nunca tiene sucesores; el requisito de una casilla estable es trivial; `puede_fijar` solo poda, porque una ruta errónea la rechaza después el requisito de su propia fila. La cuarta (quitar la guarda de ciclos al seguir una ruta ya fijada) no se ha podido provocar con una tabla. En la primera tanda sobrevivieron 3 más (verificación que nunca falla, búsqueda que se queda con la primera asignación y rutas por casillas «-» de otra fila); las detectan 3 pruebas añadidas |

## 2. Fuentes (material de curso sin licencia abierta: no se versionan)

| Prefijo | Fuente | URL | SHA-256 |
|---|---|---|---|
| `WAT-` | M. Sachdev, E&CE 223, Univ. de Waterloo, «Asynchronous Sequential Circuits» (ejemplos de Mano, cap. 9) | https://ece.uwaterloo.ca/~msachdev/ECE223/OH_async.pdf | `a1637a1304249bd3edfc8c6429c0223ae5ce98aa6f95cca580a2165dc6dd5355` |
| `NCU-` | «Chapter 9 Asynchronous Sequential Logic», DSD06, National Central University | https://staff.ee.ncu.edu.tw/jimmy/public_html/courses/DSD06/02_async.pdf | `1b18b8a68028b9a5649801e9f878f4f97fa9a59effb385fdd6b6df487ded945b` |
| `KTH-F12-` | IE1204 *Digital Design*, KTH, «F12: Asynchronous Sequential Machines» (ejemplos de Brown y Vranesic, cap. 9) | https://www.kth.se/social/files/5614f276f276540f414f32ae/F12en.pdf | `7e6c48b3930a4252a0e71d324ffd96d817b5463a19ee705bae94c2d777e7001d` |
| `KTH-F13-` | IE1205, KTH, «F13: Asynkron FSM 2», transp. 42–54 (latch SR con SET dominante) | https://kth.se/social/files/5450bda1f276546195d3c4b3/ie1205-f13-asynkron-fsm-2.pdf | `22eedff4f4d5d7fd7c091260ec5cec54942e24571f04196da471ac866ab03a36` |
| `KTH-O7-` | W. Sandqvist, IE1204, KTH, ejercicios resueltos 7, ej. 11.5 (DETFF) y 11.6 (análisis) | https://www.kth.se/social/files/544bee5ff276542be7e12b8f/DigDesO7_eng.pdf | `bd27754896eff3e63d1fd9fcabd6276e0a26f5b1d1fb7d03e365b13082187efc` |
| `UNIVR-` | «Asynchronous Control Circuit Design - L4», Univ. de Verona (2016), transp. 17–18 | https://docs.univr.it/documenti/OccorrenzaIns/matdid/matdid916151.pdf | `bbbdf79000731d67221de4733a7ada66fefb2f91338ea8e45a6ed450c284222f` |
| `UCSD-` | A. Benso, CSE142, UC San Diego (verano de 2003), «1.2 Synthesis», transp. 17–38 | https://cseweb.ucsd.edu/classes/su03/cse142/slide/1/1.2%20-%20Synthesis.pdf | `5fc41af511eb33feaa5cf28a3eb7638d27887f38af24fc93c69b575d5749903b` |

### 2.1 Catálogo (regla 11)

Cada caso pasa el enunciado transcrito (ecuaciones, latches o tabla, en el orden de columnas
de la figura) por una entrada pública del motor y compara con la respuesta impresa.

**Conjunto de desarrollo** (`tests/test_dl14_validacion_oficial.py`). Estos ejemplos se
miraron mientras se escribía el motor, así que **no** son una primera pasada sin ajustar.

| Caso | Qué se pide | Entrada del motor | Respuesta oficial (resumen) | Estado |
|---|---|---|---|---|
| `WAT-220-tabla` | tabla de transición de Y2, Y1 | `excitacion`, `analizar` | tabla de la p. 221 | coincide |
| `WAT-224-no-critica` | tipo de carrera de 00 con x 0 → 1 | `excitacion_de_tabla`, `analizar_tabla` | no crítica, acaba en 11 | coincide |
| `WAT-224-critica` | ídem, segunda tabla | `excitacion_de_tabla`, `analizar_tabla` | crítica: 11, 01 o 10 | coincide |
| `WAT-225-oscila` | Y = x1'x2 + x2y' | `excitacion`, `analizar` | tabla; la columna 11 oscila | coincide |
| `WAT-229-latches` | latches NOR (Waterloo p. 228–229) | `desde_latches`, `analizar` | S·R = 0; Y1, Y2 y tabla | coincide |
| `NCU-922-carrera-critica` | carrera crítica del mismo circuito | `desde_latches`, `analizar` | 11 con x 01 → 00: 00 o 01 | coincide |
| `NCU-922-estables` | estados totales estables | `desde_latches`, `analizar` | 9 estados rodeados | coincide |
| `WAT-230-sr` | latch SR para una tabla dada | `excitacion_de_tabla`, `excitacion_sr` | S = x1x2', R = x1' | coincide |
| `WAT-234-reduccion` | reducir la tabla primitiva del latch D | `tabla_flujo`, `reducir` | (a, c, d), (b, e, f) | coincide |
| `WAT-235-ecuacion` | ecuación del latch D | `reducir`, `asignar`, `ecuaciones` | Y = DG + G'y | coincide |
| `WAT-241-implicacion` | tabla de implicación de 7 filas | `tabla_flujo`, `reducir` | pares y clases (a, b), c, (d, e, g), f | coincide |
| `NCU-910-mano` | Mano fig. 9-3: tabla y estables | `excitacion`, `analizar` | tabla; 000, 011, 110, 101 | coincide |
| `NCU-934-reduccion` | equivalentes | `tabla_flujo`, `reducir` | (a, b), (c, d) | coincide |
| `KTH-F12-sr-nor` | latch de dos NOR | `excitacion`, `analizar` | tabla y estables | coincide |
| `KTH-F12-maestro-esclavo` | biestable de dos latches D | `excitacion`, `analizar` | tabla, estables, Q | coincide |
| `KTH-F12-imposibles` | casillas que no se alcanzan | `tabla_flujo`, `imposibles` | S3/00 y S2/01 | coincide |
| `KTH-F12-paridad-codigos` | asignación sin carreras | `asignar` | A 00, B 01, C 11, D 10 | coincide |
| `KTH-F12-paridad-ecuaciones` | ecuaciones sin riesgos | `ecuaciones(sin_riesgos=True)` | Y2, Y1 y z = y1 | coincide |
| `KTH-F12-estado-de-paso` | B&V fig. 9.21a con estado de paso | `asignar` | tabla con 11 de paso | coincide |
| `KTH-F12-golosinas-clases` | clases de equivalencia | `equivalencias` | (A) (B) (CF) (D) (E) | coincide |
| `KTH-F12-golosinas-moore` | compatibles Moore | `compatibles` | solo (C, E) | coincide |
| `KTH-F12-ilustrativo-clases` | particiones P1, P2 | `equivalencias` | P1 y P2 de la p. 45 | discrepa |
| `KTH-F12-ilustrativo-estados` | número de estados finales | `reducir` | 4 | coincide |
| `KTH-F12-ilustrativo-tabla` | tabla final | `reducir` | tabla de la p. 47 | discrepa |
| `KTH-F13-idiotsaker` | ¿el circuito Y2 = S'y2 + S'Ry1' + Ry2y1', Y1 = Ry1 + SR es «idiotsäker»? | `ecuaciones_dadas`, `verificar_con_retardos` | sí (transp. 50) | coincide |
| `KTH-F13-idiotsaker-kompakt` | ídem con Y2 = S'y2 + Ry1' | `ecuaciones_dadas`, `verificar_con_retardos` | sí, «Idiotsäker och kompakt» (transp. 54) | coincide |
| `UNIVR-18-circuito` | ¿el circuito del ejemplo, sin los retardos δ0, δ1, puede acabar mal? | `ecuaciones_dadas`, `verificar_con_retardos` | sí: es el «Essential Hazard Example» y lleva retardos en los lazos | coincide |

Los tres últimos casos se añadieron con `verificar_con_retardos`, después de los reservados
1 y 2. Las fuentes ya se habían visto, así que no cuentan como pasada sin ajustar.

Las dos discrepancias del conjunto de desarrollo vienen de la misma casilla. La tabla
primitiva impresa (pág. 45) tiene la fila C con «G - C -», mientras que la tabla reducida
de la pág. 46 pone D en X = 11. Con lo impreso, C y J son equivalentes y la solución los
separa. No se ha cambiado el enunciado.

**Reservado 1** (`tests/test_dl14_validacion_oficial_reservado1.py`). Estos ejemplos se
transcribieron después de escribir el motor y se pasaron **una sola vez sin tocarlo**.

| Caso | Qué se pide | Entrada del motor | Respuesta oficial (resumen) | Estado |
|---|---|---|---|---|
| `KTH-F13-sr-equivalencias` | ¿estados equivalentes? | `equivalencias` | ninguno | coincide |
| `KTH-F13-sr-reduccion` | reducir la tabla primitiva | `reducir` | 3 estados: a(ab), e(ef), c(cd) entre las cubiertas mínimas | coincide |
| `KTH-F13-sr-tabla` | tabla reducida | `reducir` | a: a c e a; c: c c e a; e: a e e a | discrepa |
| `KTH-F13-sr-bits` | variables y estados de paso | `asignar` | 2 variables, 1 estado de paso | coincide |
| `KTH-F13-sr-transicion` | tabla Y2Y1 con a 00, e 01, c 10 | `asignacion_dada` | tabla de la transp. 48 | coincide |
| `KTH-F13-sr-ecuaciones` | ecuaciones | `ecuaciones` | Y2 = S'y2 + S'Ry1' + Ry2y1', Y1 = Ry1 + SR, Q = y2' | coincide |
| `KTH-F13-sr-alternativa-carrera` | 11 inestable en la casilla 3 | `excitacion_de_tabla`, `analizar_tabla` | doble cambio no crítico, acaba en 01 | coincide |
| `KTH-F13-sr-alternativa-ecuaciones` | ecuaciones de la alternativa | `ecuaciones` | Y2 = S'y2 + Ry1', Y1 = Ry1 + SR | coincide |
| `UCSD-27-compatibles` | equivalentes y compatibles | `equivalencias`, `compatibles` | ninguno equivalente; solo (A, B) compatibles | coincide |
| `UCSD-27-reducida` | tabla reducida | `reducir` | D: D,0 D,0 C,- F,0; C: D,- C,1 C,1 F,-; F: D,0 F,0 F,0 F,0 | coincide |
| `UCSD-30-carrera-critica` | 00 con ab 00 → 10 | `excitacion_de_tabla`, `analizar_tabla` | crítica: 01, 10 (o 11) | coincide |
| `UCSD-38-transicion` | tabla Y1Y0 con D 10, F 11, C 00 | `asignacion_dada` | tabla de la transp. 38 | discrepa |
| `UCSD-38-salida` | mapa de u por código | `asignacion_dada` | mapa de la transp. 38 | coincide |

Primera pasada del reservado 1, sin tocar el motor: **11 coinciden y 2 discrepan, ninguno
sin soporte**. Después no se ha cambiado nada.

- `KTH-F13-sr-tabla`: la fuente dice «Många valmöjligheter». Hay tres cubiertas mínimas
  cerradas y el motor da las tres; la oficial está entre ellas (`KTH-F13-sr-reduccion`).
  Para construir la tabla, el motor elige (a) (bef) (cd) y la solución elige (ab) (ef) (cd).
  Se probó a preferir las cubiertas sin estados repetidos: (a) (bef) (cd) también es una
  partición, así que no cambiaba nada y se deshizo. No hay una regla de libro que elija la
  de la solución.
- `UCSD-38-transicion`: la fuente se contradice. Su tabla Y1Y0 pone 10 en la fila 00 (C) con
  ab = 01, pero su tabla de estados dice que C es estable allí (C: D C C E). El motor da 00.

**Reservado 2** (`tests/test_dl14_validacion_oficial_reservado2.py`). Buscado después del
reservado 1, para cubrir sobre todo los riesgos esenciales, que no tenían ningún caso. Se
pasó **una sola vez sin tocar el motor**.

| Caso | Qué se pide | Entrada del motor | Respuesta oficial (resumen) | Estado |
|---|---|---|---|---|
| `KTH-O7-115-equivalencias` | ¿estados equivalentes? (DETFF, 8 estados) | `equivalencias` | ninguno | coincide |
| `KTH-O7-115-reduccion` | minimizar | `reducir` | 4 estados: (AC)(EG)(BD)(FH) entre las cubiertas mínimas | coincide |
| `KTH-O7-115-tabla` | tabla nueva | `reducir` | A: A A F E /0; B: B B F E /1; E: A B E E /0; F: A B F F /1 | coincide |
| `KTH-O7-115-codificacion` | codificación sin carreras | `asignar` | 2 variables en un cuadrado de Gray, sin estados de paso | coincide |
| `KTH-O7-115-excitacion` | tabla de excitación con A 10, F 11, B 01, E 00 | `asignacion_dada` | tabla de la transp. «11.5 Exitation table» | coincide |
| `KTH-O7-115-salida` | ecuación de la salida | `ecuaciones` | Q = q0 | coincide |
| `KTH-O7-116-excitacion` | tabla de excitación de Y1⁺, Y0⁺ | `excitacion`, `analizar` | tabla de «11.6 Exitation table» | coincide |
| `KTH-O7-116-imposibles` | casillas tachadas | `flujo_de_excitacion`, `imposibles` | fila 01 e IC = 01; fila 10 e IC = 01 | coincide |
| `KTH-O7-116-flujo` | tabla de flujo A…D | `flujo_de_excitacion`, `sin_imposibles` | A: A A A D /0; B: C - A B /1; C: C C C B /1; D: A - C D /0 | coincide |
| `UNIVR-18-ecuaciones` | ecuaciones con 1 = 00, 2 = 01, 3 = 11, 4 = 10 | `asignacion_dada`, `ecuaciones` | Y0 = xy1' + x'y0, Y1 = xy1 + x'y0 | coincide |
| `UNIVR-18-riesgo-esencial` | la tabla es un ejemplo de riesgo esencial | `riesgos_esenciales` | tiene alguno | coincide |

Primera pasada del reservado 2, sin tocar el motor: **11 coinciden, 0 discrepan y ninguno
sin soporte**. Hay 1 excluido: la conclusión de 11.6 (es un biestable T disparado por
flanco de subida). Es una interpretación en palabras y el motor no identifica tipos de
biestable.

Para los riesgos esenciales, la fuente solo dice que el ejemplo tiene uno, no desde qué
estado ni con qué cambio. Es una evidencia débil: el motor podría señalar las casillas
equivocadas y el caso pasaría igual. Las ecuaciones de q1⁺ y q0⁺ de 11.5 no se comparan:
con todas las casillas especificadas, la función ya está fijada por la tabla de excitación
(caso `KTH-O7-115-excitacion`). Las expresiones impresas son cubiertas «sin islas» con
términos de consenso, una elección de la fuente.

### 2.2 Recuento

| Conjunto | En el alcance | Coinciden | Discrepan | Sin soporte | Excluidos |
|---|---|---|---|---|---|
| desarrollo | 27 | 25 | 2 | 0 | 0 |
| reservado 1 (primera pasada = actual) | 13 | 11 | 2 | 0 | 0 |
| reservado 2 (primera pasada = actual) | 11 | 11 | 0 | 0 | 1 |
| **total** | **51** | **47** | **4** | **0** | **1** |

Las discrepancias son `xfail(strict=True)`: si dejaran de discrepar, la prueba fallaría.
`test_recuento` y `test_catalogo_sincronizado` comprueban que esta tabla y las pruebas
dicen lo mismo.

### 2.3 Parte D: contadores con secuencia arbitraria (corte 2)

`tests/test_dl14_validacion_contadores.py`. El test transcribe la secuencia del enunciado,
el biestable, los nombres de los bits (A, B, C, D, como en las tablas de la solución) y la
respuesta impresa. El motor diseña con `disenar_contador` (no usados como indiferencias,
como en las soluciones) o analiza con `analizar_contador`. Las ecuaciones se comparan como
funciones sobre los 2^n códigos, los no usados incluidos, porque de ellos depende el
autoarranque; no se comparan como texto. Los casos `*-circuito` toman como **dato** el
circuito de la propia solución oficial y comparan lo que la solución dice que hace: validan
el análisis, no el diseño.

Fuentes:

| Prefijo | Fuente | URL | SHA-256 |
|---|---|---|---|
| `WUN-` | J. Wunderlich, «DESIGN of Counters», Elizabethtown College (rev. 11/19/21), ejemplos 1 y 2 | https://users.etown.edu/w/wunderjt/COUNTERS8.pdf | `5fa4cb390c5ed156c068dadb2da4e3293e2097ca9412f45fb862639e60e270e3` |
| `UAH-10fT3-` | B. E. Gaede, EE 202, Univ. of Alabama in Huntsville, Fall 2010, Test 3 Solution | https://ece.uah.edu/~gaede/ee202/Fall_2010/10f_ee202_test3_solution.pdf | `053a6667358c4572747635aaa5ff37392b094f3cb2459f9736012b80428cae5d` |
| `UAH-10fSF-` | id., Fall 2010, Sample Final Exam Solution | https://ece.uah.edu/~gaede/ee202/Fall_2010/10f_ee202_sample_final_solution.pdf | `60cc023f9c2d5b4e8fe7c8e07aa87711c885b9bf132f92d75dab84e32fe08500` |
| `UAH-10fF-` | id., Fall 2010, Final Exam Solution | https://ece.uah.edu/~gaede/ee202/Fall_2010/10f_ee202_final_solution.pdf | `e05777f94afd74af4ec4a7b646b96b10d803d15570c762cdff059f08f520a60b` |
| `UAH-10fST3-` | id., Fall 2010, Sample Test 3 Solution | https://ece.uah.edu/~gaede/ee202/Fall_2010/10f_ee202_sample_test3_solution.pdf | `efb9833ca5cc6ca755b0043c078a3c0b8b0c0706bf2a51333117f6a213a2a1eb` |
| `UAH-13fF-` | id., Fall 2013, Final Exam Solution | https://ece.uah.edu/~gaede/ee202/Fall_2013/13f_ee202_final_solution.pdf | `6fa5753535066cbe0393c6bb73b23fa2e49301b4696e573444234feab44d5cc2` |
| `UAH-13fT3-` | id., Fall 2013, Test 3 Solution | https://ece.uah.edu/~gaede/ee202/Fall_2013/13f_ee202_test3_solution.pdf | `d620e155a3e51a520ab31595cfe6ef4d51717a964eac8225e18ce395554fca8a` |
| `UAH-14sF-` | id., Spring 2014, Final Exam Solution | https://ece.uah.edu/~gaede/ee202/Spring_2014/14s_ee202_final_solution.pdf | `03403f8e481d1a724e2cc186e762b7a5f03fb9c7e1dd85667d16a2fd11b4aee3` |
| `UAH-14sT2-` | id., Spring 2014, Test 2 Solution | https://ece.uah.edu/~gaede/ee202/Spring_2014/14s_ee202_test2_solution.pdf | `846b451b4f6e3f0b62a2b55467694a031891411c620cec778e3d200566be13fc` |
| `UAH-16fT2-` | id., Fall 2016, Test 2 Solution | https://ece.uah.edu/~gaede/ee202/Fall_2016/16f_ee202_test2_solution.pdf | `a511d84d7d242f286b74e26af7837838a4672d0fd98e535e2d99e60c87c33ad6` |
| `UAH-17sT2-` | id., Spring 2017, Test 2 Solution | https://ece.uah.edu/~gaede/ee202/Spring_2017/17s_ee202_test2_solution.pdf | `5d0628c06d287be84c655890bbdbdba07d8ccd04de392997783b034b4760cd27` |

**Conjunto de desarrollo** (vistos mientras se escribía `seq.contadores`):

| Caso | Pregunta | Entrada del motor | Respuesta oficial | Estado |
|---|---|---|---|---|
| `WUN-1-ecuaciones` | contador BCD con T | `disenar_contador` | Ta = AD + BCD, Tb = CD, Tc = A'D, Td = 1 | coincide |
| `WUN-1-no-usados` | a dónde van 1010–1111 | `disenar_contador` | 1010→1011, 1011→0110, 1100→1101, 1101→0100, 1110→1111, 1111→0010 | coincide |
| `WUN-2-ecuaciones` | 000, 001, 010, 100, 101, 110 con JK | `disenar_contador` | Ja = Ka = B, Jb = C, Kb = 1, Jc = B', Kc = 1 | coincide |
| `WUN-2-no-usados` | a dónde van 011 y 111 | `disenar_contador` | 011→100, 111→000 | coincide |
| `UAH-10fT3-9-ecuaciones` | 001, 011, 010, 110, 100, 000 con T | `disenar_contador` | TA = AB' + A'BC', TB = AB + B'C, TC = BC + A'B'C' | coincide |
| `UAH-10fSF-11-ecuaciones` | 0000, 0001, 0011, 0111, 1111, 1110, 1100, 1000 con D | `disenar_contador` | DA = AB + BC, DB = C, DC = BD + A'C, DD = A'B' + A'C | discrepa |
| `UAH-10fSF-11-autoarranque` | «Is the counter self-correcting…?» | `disenar_contador` | sí («correcting») | discrepa |
| `UAH-10fSF-11-circuito` | el circuito de la solución recorre la secuencia | `analizar_contador` | (se da por hecho) | discrepa |
| `UAH-10fT3-9-desde-111` | «What will happen if … started in state 111?» | — | la solución no lo contesta | excluido |

**Reservado 3** (transcrito después de escribir el motor y pasado **una vez** sin tocarlo;
la primera pasada es el estado actual). De `UAH-10fST3-9` se vio la última línea de la
solución («For 000 … 011 … self-corrected») en un listado de búsqueda antes de
transcribirlo.

| Caso | Pregunta | Entrada del motor | Respuesta oficial | Estado |
|---|---|---|---|---|
| `UAH-10fF-11-ecuaciones` | 12 códigos con D | `disenar_contador` | DA = AC + CD, DB = C'D' + BD + A'CD, DC = B + A'C + CD', DD = AB' + B'C + A'CD | discrepa |
| `UAH-10fF-11-no-usados` | a dónde van 0101, 1000, 1100, 1101 | `disenar_contador` | 1110; 0101, 1110; 0110; 1110 | coincide |
| `UAH-10fF-11-autoarranque` | «self-correcting?» | `disenar_contador` | sí | coincide |
| `UAH-10fF-11-circuito` | lo mismo con el circuito impreso | `analizar_contador` | recorre la secuencia y los caminos de arriba | discrepa |
| `UAH-10fST3-9-ecuaciones` | 001, 011, 010, 110, 101, 100 con D | `disenar_contador` | DA = BC' + AC, DB = A', DC = AC' + A'B' | coincide |
| `UAH-10fST3-9-desde-000` | «started in state 000?» | `disenar_contador` | va a 011 y se corrige | coincide |
| `UAH-13fF-12-ecuaciones` | 000, 010, 011, 111, 110, 100 con D | `disenar_contador` | DA = AB + BC (impreso «AB + Bx»; el lazo del mapa es B·C), DB = A' + C, DC = A'B | discrepa |
| `UAH-13fF-12-autoarranque` | «self-correcting?» | — | la solución no lo contesta | excluido |
| `UAH-13fT3-7-ecuaciones` | 000, 010, 100, 110 con JK | `disenar_contador` | JA = KA = B, JB = KB = 1, JC = KC = 0 | coincide |
| `UAH-13fT3-7-desde-101` | «started in state 101?» | `disenar_contador` | 111 | coincide |
| `UAH-14sF-13-ecuaciones` | 000…101 con D | `disenar_contador` | DA = AC' + BC, DB = A'B'C + BC', DC = C' | coincide |
| `UAH-14sF-13-no-usados` | 110 y 111 | `disenar_contador` | 110→111→100, 111→100; se corrige | coincide |
| `UAH-14sT2-7-ecuaciones` | 000, 101, 010, 111, 100, 001, 110, 011 con JK | `disenar_contador` | JA = KA = B' + C', JB = KB = C, JC = KC = 1 | coincide |
| `UAH-16fT2-7-ecuaciones` | 000, 001, 011, 010, 110, 111, 101, 100 con JK | `disenar_contador` | JA = BC', KA = B'C', JB = A'C, KB = AC, JC = A'B' + AB, KC = AB' + A'B | coincide |
| `UAH-17sT2-7-ecuaciones` | 000, 111, 001, 110, 010, 101, 011, 100 con JK | `disenar_contador` | JA = KA = 1, JB = KB = A' + C, JC = KC = A' | coincide |

Motivo de cada discrepancia (todas `xfail(strict=True)`):

- `UAH-10fSF-11-*`: la DC impresa (BD + A'C) da 0 en 0001, que tiene que ir a 0011, de modo
  que el circuito de la solución no recorre la secuencia. Además, DA y DD no son mínimas.
  El motor da DA = B, DB = C, DC = D, DD = A' (un contador Johnson), que realiza la
  secuencia y tiene menos literales. Con esas ecuaciones los 8 códigos no usados forman un
  ciclo propio, así que no arranca solo; el «correcting» oficial se refiere a su circuito.
- `UAH-10fF-11-ecuaciones` y `-circuito`: la DA impresa (AC + CD) da 1 en 0011, que va a
  0111. La tabla de no usados de la misma solución pone DA = 1 en 0101, lo que cuadra con
  AC + BD, la ecuación del motor (errata C/B). Por eso los caminos de los no usados
  coinciden con el diseño del motor y no con el circuito impreso.
- `UAH-13fF-12-ecuaciones`: la DA oficial, AB + BC (4 literales), no aprovecha las
  indiferencias 001 y 101. El motor da AB + C (3 literales), que también es correcta.

| Conjunto | En el alcance | Coinciden | Discrepan | Sin soporte | Excluidos |
|---|---|---|---|---|---|
| desarrollo (contadores) | 8 | 5 | 3 | 0 | 1 |
| reservado 3 (primera pasada = actual) | 14 | 11 | 3 | 0 | 1 |
| **total parte D** | **22** | **16** | **6** | **0** | **2** |

Total DL-14 (cortes 1 y 2): 73 ejemplos oficiales en el alcance, 63 coinciden, 10 discrepan
y 3 excluidos.

## 3. Matriz: alcance → implementación → pruebas → estado

| §22.3-A | Implementación | Pruebas oficiales | Evidencia independiente (`tests/test_dl14_fundamental.py`) | Estado |
|---|---|---|---|---|
| Tablas de flujo y de transición | `tabla_flujo`, `excitacion`, `desde_latches`, `excitacion_de_tabla`, `flujo_de_excitacion`, `analizar` | WAT-220, WAT-229, NCU-910, KTH-F12-sr-nor, maestro-esclavo | errores que fallan cerrado (13 entradas inválidas) | hecho |
| Estados estables e inestables; columnas sin estable | `Analisis.estables`, `columnas_sin_estable` | NCU-922-estables, WAT-225 | — | hecho |
| Carreras críticas y no críticas, oscilaciones | `destinos` (todas las órdenes, también simultáneas; finales = componentes terminales) | WAT-224 ×2, NCU-922, KTH-F13-alternativa, UCSD-30 | 40 funciones al azar: los estables y los finales coinciden con una búsqueda en anchura y unas componentes terminales calculadas aparte; caminos aleatorios; los caminos testigo se reproducen paso a paso | hecho, en el modelo de retardo concentrado |
| Estados imposibles | `imposibles`, `sin_imposibles` | KTH-F12-imposibles | — | hecho |
| Equivalencias (B&V) | `equivalencias` | KTH-F12-golosinas, ilustrativo (discrepa por la fuente), KTH-F13, UCSD-27 | refina las clases de `seq.fsm.minimizar` en 40 tablas completas | hecho |
| Reducción de tablas primitivas | `compatibles`, `reducir` (cubierta cerrada mínima exacta) | WAT-234, WAT-241, NCU-934, KTH-F12, KTH-F13, UCSD-27 | 60 tablas incompletas: el mínimo coincide con una fuerza bruta sobre familias de subconjuntos (desde la definición); 40 completas: mismo número de estados que `fsm.minimizar`; la tabla reducida cubre la original casilla a casilla | hecho; con la tabla de elección propia (KTH-F13-sr-tabla) |
| Asignación sin carreras | `asignar`, `asignacion_dada`, `verificar_asignacion` | KTH-F12-paridad, estado de paso, KTH-F13-sr-bits, transición, UCSD-38 | 30 tablas normales: `verificar_asignacion` vacía y caminos aleatorios llegan al destino; 25: el mínimo de ciclos frente a todas las asignaciones; ruta por la casilla «-» de otra fila; la verificación señala un doble cambio hecho a mano | hecho, con los límites de §4 |
| Riesgos esenciales | `riesgos_esenciales` (Unger) | UNIVR-18-riesgo-esencial (solo existencia) | contador de paridad (4 riesgos) y latch de 2 estados (ninguno), hechos a mano | hecho; validación oficial débil (la fuente no dice qué casilla) |
| Ecuaciones de excitación (y sin riesgos) | `ecuaciones` | WAT-235, KTH-F12-paridad-ecuaciones, KTH-F13 ×2 | 20 tablas: cada función cubre sus unos y ningún cero; sin riesgos, ninguno entre unos adyacentes según `boolean.hazards` | hecho |
| Verificación con retardos de puertas (§22.3-A: «simulación con retardos en ambos órdenes») | `realizar` (NOT, AND, OR/BUF con el lazo en la salida de la OR), `ecuaciones_dadas`, `verificar_con_retardos` (`digital2.carreras`: **todos** los órdenes de retardo de las puertas, modelo GMW de DL-5), `FalloRetardos.solo_oscila` | KTH-F13-idiotsaker ×2, UNIVR-18-circuito | latch D: DG + G'y falla al bajar G con D = 1 y con Dy no (hecho de libro); 60 tablas al azar sin estados de paso (41 se ejecutan; 19 se saltan por tener estados de paso o no tener asignación): lo que falla está entre los avisos de Unger o sus casos sin decidir (relación observada, no demostrada) | hecho para un cambio de entrada cada vez y el modelo «puertas»; con «puertas_y_cables» el espacio de estados pasa del tope y falla cerrado |
| Unger sin decidir | `unger_inconclusos`: casos en que la segunda o la tercera casilla no está especificada | — | una tabla hecha a mano; la relación anterior (sin ellos fallaba en 7 de 241 tablas: el valor que la realización da a la «-» crea el riesgo) | hecho |
| Realización con latches SR | `excitacion_sr`, `desde_latches` | WAT-229, WAT-230, KTH-F12 | S·R = 0 en el contador de paridad | hecho |
| Mensajes | `fund.e.*` registrados; inglés en `ui/textos_digital_en.py`; módulo en `TX.MODULOS_CON_PLANTILLAS` | — | pruebas DL-13 de mensajes, idioma y vocabulario | hecho |
| Interfaz | — | — | — | **no hecho** (solo dominio) |
| Contador con secuencia arbitraria (parte D) | `contadores.fsm_secuencia`, `disenar_contador` (D, T, JK, SR con `seq.sintesis`; la asignación es «estado = su código») | WUN-1/2, UAH (10 ejercicios) | 144 diseños al azar (12 semillas × 4 biestables × 3 modos): una simulación propia de las ecuaciones (características escritas en la prueba) recorre la secuencia | hecho (corte 2) |
| Códigos no usados y autoarranque | `AnalisisContador` (`siguiente`, `no_usados` con camino y `entra_en`, `ciclos_ilegales`, `autoarranque`; SR prohibido = `None` y no arranca) | WUN-1/2-no-usados, UAH-10fF-11, UAH-10fST3-9, UAH-13fT3-7, UAH-14sF-13 | siguientes, destinos y ciclos frente a un recorrido por fuerza bruta; Johnson de 3 bits (ciclo 010/101) y anillo de 4, hechos a mano | hecho |
| Forzar el autoarranque | `disenar_contador(no_usados="inicial" \| "autoarranque")`; el segundo fija, de forma voraz, el siguiente de un no usado cada vez, hasta que todos entran | — (las soluciones oficiales no lo piden) | en los 48 diseños «autoarranque» arranca solo y recorre la secuencia; si ya arrancaba, las ecuaciones no cambian (40 secuencias) | hecho; no se garantiza el mínimo global (§4) |
| Análisis de un contador dado | `analizar_contador`, `funciones_excitacion` | UAH-10fSF-11-circuito, UAH-10fF-11-circuito (los dos discrepan por erratas de la fuente) | SR con S = R = 1 en un no usado; un contador que no recorre la secuencia se detecta | hecho |
| División de frecuencia, contadores asíncronos (de rizado), registros, carga/borrado | — | — | — | **no hecho** en este corte |


## 4. Lo que no está demostrado

- **Modelo.** Retardo concentrado en cada variable de estado; la parte combinacional es
  ideal. Los retardos de puertas y cables (riesgos dentro de la parte combinacional, riesgos
  dinámicos) no entran en el análisis de carreras. Para eso están `ecuaciones(sin_riesgos=True)`
  (solo riesgos estáticos de 1 en SOP) y `digital2.carreras`.
- **Riesgos esenciales.** La prueba de Unger se aplica sobre la tabla de flujo, no sobre un
  circuito con retardos medidos. El único caso oficial (UNIVR-18) solo afirma que existe
  un riesgo, no dónde; las casillas que señala el motor solo se comprueban con tablas hechas
  a mano.
- **Verificación con retardos.** Modelo «puertas» de DL-5: los cables son ideales y la red
  es la de `realizar` (otra realización con NAND o con otra factorización puede comportarse
  distinto). Solo se comprueban cambios de una entrada cada vez. Con estados de paso, la
  cubierta sin riesgos no cubre los riesgos de varios cambios de variable: allí
  `verificar_con_retardos` puede señalar fallos que la prueba de Unger no explica (visto en
  5 de 60 tablas). Una oscilación sin otro final (`solo_oscila`) solo ocurre con retardos
  adversos repetidos; se informa aparte, no se toma por un fallo del destino.
- **Asignación.** Usa solo pasos de un bit (no aprovecha a propósito carreras no críticas ni
  divide estados), un máximo de 4 bits y 200 000 permutaciones por número de bits
  (`busqueda_completa` lo dice). Una tabla sin asignación en este modelo da `None`, aunque un
  libro podría resolverla con carreras no críticas o con más variables (*one-hot*).
- **Reducción.** Busca con un tope de nodos (`certificada` lo dice) y con un máximo de 12
  estados. Si hay varias cubiertas mínimas, la tabla se construye con la primera
  (KTH-F13-sr-tabla).
- **Pruebas aleatorias.** Las semillas son fijas y las tablas pequeñas (≤ 6 estados, ≤ 2
  entradas): son ejemplos, no una demostración general. En las comprobaciones de asignación
  y ecuaciones, la fuerza bruta usa `asignacion_dada`, que comparte el código de rutas con
  `asignar`.
- **Validación oficial.** 48 ejemplos de 6 cursos (Waterloo, NCU, KTH, UCSD, Verona). 24
  de ellos se vieron al escribir el motor; los 13 del reservado 1 y los 11 del reservado 2
  se pasaron sin ajustar. No se pudo leer el artículo de Unger («Hazards, Critical Races,
  and Metastability») ni el boletín L7 de Tesalia: los servidores respondieron 403 y 503, y
  no se ha intentado sortear el bloqueo. No hay exámenes con soluciones de
  más cursos ni ejercicios de Roth, Mano o B&V con su manual de soluciones (no se han usado
  copias no autorizadas).
- **Contadores (corte 2).** Modelo síncrono ideal: un flanco por paso, biestables con su
  característica, sin entradas asíncronas, sin retardos ni temporización. Con no usados
  indiferentes, el siguiente de un no usado depende de la cubierta mínima que elige
  Quine-McCluskey cuando hay varias; una solución oficial con otra cubierta puede dar otros
  caminos sin que ninguna esté mal (pasa con `UAH-13fF-12`). El modo «autoarranque» es
  voraz y tiene un tope de 5 bits: arranca solo (comprobado), pero puede no ser el diseño
  autoarrancable con menos literales. Solo hay secuencias sin entradas (no hay contadores
  arriba/abajo ni con habilitación con secuencia arbitraria). La validación oficial son 22
  casos de dos fuentes (Wunderlich y UAH, un mismo profesor en varios años); no se han
  encontrado soluciones oficiales del modo autoarranque ni de divisores de frecuencia.
- **Plataformas y CI.** Solo se ha probado en Linux. La CI está en `digital.yml`, pero no se
  ha ejecutado (facturación de GitHub).
