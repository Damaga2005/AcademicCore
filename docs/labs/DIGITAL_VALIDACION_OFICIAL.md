# Diseño Digital: validación del motor contra soluciones oficiales (AGENTS.md, regla 11)

Catálogo creado el 2026-11-27 en la fase DL-0; ampliado con DL-1 y DL-2 el mismo día. Cada fila con «coincide» significa: **el motor
resuelve el ejercicio** por una entrada pública de `domain/digital/boolean` y su salida se compara
con la respuesta impresa en la solución oficial. Una coincidencia valida **solo ese ejercicio**,
no la corrección general del motor.

Prueba: `tests/test_dl0_validacion_oficial_mit6004.py` (`test_catalogo_sincronizado` exige que
esta tabla y la prueba digan lo mismo).

## 1. Fuente

MIT OpenCourseWare, **6.004 Computation Structures, primavera 2009** (licencia CC BY-NC-SA; los
PDF no se versionan en este repositorio MIT, igual que en `CIRCUITS_OCW_FUENTES_MANIFIESTO.md`).

- Curso: https://ocw.mit.edu/courses/6-004-computation-structures-spring-2009/
- Zip oficial: https://ocw.mit.edu/courses/6-004-computation-structures-spring-2009/6.004-spring-2009.zip
  — SHA-256 `3c7c8a80b3dbd238ba32156fe896b4ad6158a23b9f432781aaade2ba5c5f0f21` (descargado el 2026-11-27).

| PDF dentro del zip (`static_resources/`) | Contenido | SHA-256 |
|---|---|---|
| `dfc695aaff004043a032984f25a01e72_MIT6_004s09_tutor03_sol.pdf` | Tutorial 3, CMOS technology (sol.) | `39605116d932cf10d4df69c78695a80579b4c33b31ef24e22cf08dda122df8de` |
| `af678b59dc2296e4bd7b4302bd286922_MIT6_004s09_tutor04_sol.pdf` | Tutorial 4, Gates and Boolean logic (sol.) | `83dc3306f6552af860ad62b81fddb91bfb377ee82dd6ed7f61430a91f050986b` |
| `7ea55998597fbe0100a23f64355be589_MIT6_004s09_tutor05_sol.pdf` | Tutorial 5, Synthesis of combinational logic (sol.) | `7037ba21e0982779c5d2aba35f0917d7bcd74cf3bd77d1ef990f6e6f8d65c798` |
| `069499651244ea36ac78ef8e4c8f16dc_MIT6_004s09_quiz01_sol.pdf` | Quiz 1 (sol.); entra en la tercera vuelta de DL-6 (1.B y 1.C) | `9a88149ca4da58d4e255753220b9655a882a075e5f4672ae37e6517f6981d57a` |

Segunda fuente (DL-2): MIT OpenCourseWare, **6.004 Computation Structures, primavera 2017**
(CC BY-NC-SA; no se versiona).

- Curso: https://ocw.mit.edu/courses/6-004-computation-structures-spring-2017/
- Zip oficial: https://ocw.mit.edu/courses/6-004-computation-structures-spring-2017/6.004-spring-2017.zip
  — SHA-256 `f18647b1758bb01dd1330b449c501252ca75d20f5f4feb1e2fdda2494f4dd561` (descargado el 2026-11-27).

| PDF dentro del zip (`static_resources/`) | Contenido | SHA-256 |
|---|---|---|
| `a6ebd5243315913900601c535cdb7a52_combinational_worksheet.pdf` | *Combinational Logic Worksheet* (L04), enunciados | `3ba8b9188537114d508bd85e2d964578563e240439df11a688ae91e22de5f901` |
| `fab2a7e9e7c19e93ea73d7c7241ade7f_combinational_answers.pdf` | la misma hoja con las respuestas manuscritas | `a1c6e63e9d32f4b0b9c0d3fa175856c2f8ae5d7d6323bde3a3543edcb4e21326` |
| `5a0badac5e9b7a23d3ea8141e9d8379c_tjIFsdM-hBA.pdf` | transcripción del vídeo 04-02-08-04 (Karnaugh) | `fc4ae4c05125276246820649c99f932593a46729bd0da221d2f641a88cc3f81d` |

Fuentes de DL-6 (dentro de los mismos zips):

| PDF | Contenido | SHA-256 |
|---|---|---|
| 2009 `4d87494dc64eccf18d9e767059f32cc4_MIT6_004s09_tutor01_sol.pdf` | Tutorial 1, *Basics of information* (sol.) | `3c07d5e38f644bff8670971281a1906829e1465b38b8eb798ecbf023fb2ed4a8` |
| 2017 `79ff7fa28d6aec43d3b75fb24f278463_information_worksheet.pdf` | *Basics of Information Worksheet* (L01), enunciados | `3b6f2746c3c4a9573884f9daf542d2d33779b94d9d6259c40f6ae3bb4cc86764` |
| 2017 `2ad8dd9c7ad17f3801fcba36bf2bd57b_information_answers.pdf` | la misma hoja con las respuestas manuscritas (escaneo) | `8f20a2162d5d1657cbacf63743ab2258e5ae823fdd6331f9c49b05a21f02105a` |

Fuente añadida en el cierre de DL-6 (2026-11-29): CSE 351 *Hardware/Software Interface*,
Universidad de Washington, sección 3 «Integers and Floating Point», soluciones publicadas en
la web del curso (descargadas el 2026-11-29). Las de Berkeley CS61C se buscaron primero, pero
piden iniciar sesión (CalNet) y no se usan.

| PDF | Contenido | SHA-256 |
|---|---|---|
| https://courses.cs.washington.edu/courses/cse351/20au/sections/03/cse351_sec3_soln_20au.pdf | soluciones, otoño de 2020 (fuente de los casos) | `5c9d3be2657a62a6e2081292db8ffa20db68a87bd39491c55dbd37864a69e4c9` |
| https://courses.cs.washington.edu/courses/cse351/22au/sections/03/cse351_sec3_au22_solutions.pdf | soluciones, otoño de 2022: el mismo ejercicio 1 con los operandos visibles (en la de 2020 el texto extraído los pierde) | `05085e2bc4ca0b453a94c5998df534cd52849d474cb782c265f38a27726b48ae` |

Fuentes añadidas el 2026-11-29 (segunda vuelta de DL-6: códigos, Booth y división),
publicadas en las webs de los cursos y descargadas ese día:

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://www.ecs.csun.edu/~cov/comp222s16/quizzes/q3sol.pdf | CSUN COMP 222 (primavera de 2016), Quick Quiz 3 «Hamming Codes Solutions»: Hamming (12,8) | `092f3545b2be4796c18092ffd420105bb877f409a6498ef6a0bc4cf369e92ef1` |
| https://www.ecs.csun.edu/~cov/comp222s16/notes/exercise_booth.pdf | CSUN COMP 222, hoja de Booth: dos ejemplos resueltos (3 × 7 y 3 × −7, registros paso a paso); los dos ejercicios finales no traen solución | `6b465f254315e8833408627127c3971d87afa741ae964a6eae8aada2731c0671` |
| https://pages.cs.wisc.edu/~sohi/cs552/Homework/hw5/hw5_sol.html | UW-Madison ECE/CS 552, solución del HW5: Booth radix-2 y modificado (radix-4) de 41 × −101 y división restauradora y no restauradora de 181 ÷ 10 | `2d5bb75c3f5e05d2b2a595b2bc9d80120ba50ae63098ef4a8e0e2e773bc3171a` |
| https://people.cs.pitt.edu/~childers/CS0447/exam2/example-solutions-exam2-spring2011.pdf | Pitt CS 0447, examen 2 de ejemplo resuelto (primavera de 2011): Booth 17 × 3 en 6 bits, división 17 ÷ 3, negación en C1 y C2, recodificación de Booth | `049e330f09adfca55c13435d417f2fc7c1b4bb80cd6bb7037d15909751d3aa0f` |
| https://xinyangmtsu.github.io/3080/Quiz/Quiz8_Solution.pdf | MTSU CSCI 3080, solución del Quiz 8: Gray, Hamming (7,4), C2, BCD, exceso 3, código 2421 (las respuestas van en rojo; el Gray de 4 bits es una figura y se leyó sobre la página renderizada) | `9b8bb1953280774dc0af592bf856a6505610117d121d1a929755abd8e7cae9eb` |

Fuentes de la tercera vuelta de DL-6 (2026-11-29), publicadas en las webs de los cursos y
descargadas ese día:

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://cns.net.in.tum.de/tutorial05-solution.pdf | TU München, *Computer Networking and IT Security* (INHN0012), solución del tutorial 5: CRC con r(x) = x³ + 1 | `6a96aa583fface378e458e2eb66619ebc73363c85722e435568c75e6afdb9978` |
| https://faculty.kfupm.edu.sa/coe/ashraf/RichFilesTeaching/COE142_540/Quiz03_coe_142_540_sol_for_distribution.pdf | KFUPM COE-540, solución del quiz 3 (2015): división de la trama transmitida y de la recibida por G(x) = x⁴ + x + 1 | `25db3328a6fbc25caf7092f2a8283cabd446239f794ba6b23388e8229fd93441` |
| https://www.secs.oakland.edu/~llamocca/Courses/ECE5736/F18/Solutions%20-%20Homework%201.pdf | Oakland University ECE-4900/5900 (otoño de 2018), solución del HW1: coma fija (formato mínimo, representación, rango y resolución), formatos de coma flotante y decodificación de 6 single y 6 double (con subnormales y NaN) | `8d7d112a78da200bc4d4f801ccb06efc44528a941b7c8d0858f54cd73051765d` |
| https://people.ece.ubc.ca/~edc/3525.fall2022/quiz2sol.pdf | UBC ELEX 3525 (otoño de 2022), solución del quiz 2: Manchester diferencial y NRZI con relleno de bits (formas de onda leídas sobre la página renderizada) | `b8e40d049ebcce86bc59108ba165e2a7ac51d66961fd17f345e32cdc1707a84a` |
| https://cseweb.ucsd.edu/classes/fa14/cse123-a/hw/cs123-fa14-hw1-solns.pdf | UCSD CSE 123 (otoño de 2014), solución del HW1: distancia del código 2B/5B | `bb1ec4c69069653ed5302643e8d0ca5485bae6f1d75c7fe2f40b53441331559d` |
| https://www.ecs.csun.edu/~cov/comp222s16/quizzes/q1sol.pdf | CSUN COMP 222 (primavera de 2016), quiz 1 resuelto: cambios de base | `2de03abd636d9c9f07997e3f71eb8ab9031047a928f7c2eea4c06b526f9b271a` |

Fuentes de la cuarta vuelta de DL-6 (2026-11-29), descargadas ese día:

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://www.secs.oakland.edu/~llamocca/Courses/ECE4710/W24/Solutions%20-%20Midterm%20Exam.pdf | Oakland ECE-4710 (invierno de 2024), solución del parcial: aritmética en coma fija, truncado y saturación en [8 4], campos de 0xECE4710A, operaciones single (una con subnormal) | `a3d30d3f695e3a609a6969a28ae9ba99f5c5ba621a55b434e2a196acbf014118` |
| https://people.ece.ubc.ca/~edc/3525.fall2014/assignments/asg1sol.pdf | UBC ELEX 3525, solución de la tarea 1 (2014): UTF-8 de U+7334 y decodificación de un flujo con bytes inválidos | `d19725fab3e67554b6f37c41ff55f5ed4fd633416171f67d146623ececb3fd44` |
| https://people.ece.ubc.ca/~edc/3525.jan2015/assignments/sol1.pdf | UBC, solución de la tarea 1 (2015): U+1234 y E5 93 B2 | `767662f73f09c3d2cfb7618b7da5e51bc3c297c2cf1f71160205a740224f78b8` |
| https://people.ece.ubc.ca/~edc/3525.fall2017/examsol.pdf | UBC, solución del examen (2017): U+00B5 y U+00C6 | `979ba371c064cb5ddab849a70788f741f526fb02c0c720afd0467515d40aa9ba` |
| https://people.ece.ubc.ca/~edc/3525.fall2018/midtermsol1.pdf | UBC, solución del parcial (2018): U+263A y U+23F0 | `7fd94ca215e63389647fae3f90e79edbb46a079e589e65738666c9f73929aa54` |
| https://people.ece.ubc.ca/~edc/3525.fall2018/sol1.pdf | UBC, solución de la tarea 1 (2018): validación de E1 A2 84 BE E3 81 AE 45 8A D0 B7 | `d82320e7eec270170167ff0aa2d557221ecd228400bb0691d966f520ecfa26bf` |
| https://people.ece.ubc.ca/~edc/3525.fall2020/q1sol.pdf | UBC, solución del quiz 1 (2020): U+0416 | `42efb8218a0232f21be47e92c2af06898f7699a7785255cd6b221e59bb34efd2` |
| https://people.ece.ubc.ca/~edc/3525.fall2022/midterm1sol.pdf | UBC, solución del parcial 1 (2022): U+5353 y U+96FB | `35f8e1440721a8ef16f0ed3ed8d8ed94c0c5ad85cd56eced93e2833722437906` |
| https://people.ece.ubc.ca/~edc/3525.fall2022/quiz1sol.pdf | UBC, solución del quiz 1 (2022): U+16B4 y U+16E0 | `c42dadea9086c89d6a1158d570a50edd590ee73e8bb578b3c12a572ba5143968` |
| https://www.cs.cmu.edu/afs/cs.cmu.edu/academic/class/15213-f15/www/oldexams/exam1-f05-sol.txt (y `exam1-f05.pdf`, el enunciado) | CMU 15-213, examen 1 de otoño de 2005, problema 2: de un formato de 7 bits a otro **redondeando hacia arriba** | `23195ac3059aa6413c699c7cfee836d4444850a2abbd29afdf6ac5f90682d6d0` (enunciado `8783b54813cebd24e445d0a0b33b843ae32f2bc603c484547a0b564bc62065ff`) |
| …/oldexams/exam1-f10-sol.txt (y `exam1-f10-a.pdf`) | CMU 15-213 2010, problema 2: codificar en 5 bits con redondeo al par (con subnormales) | `062c99f6c23903f3e22ef4003cc47978a46787844e22b9d431796170673c1f87` (enunciado `d92e178f5545270cbe4b64260f9c74e16fe7d764acbecd4fd54f4d97a78fa591`) |
| …/oldexams/exam1-f11-sol.txt (y `exam1-f11.pdf`) | CMU 15-213 2011, problema 3: lo mismo con otros valores | `ae9993eb33bc79c2043fc448cfb076e630b599329e7331bb85cbdcfb7452acc2` (enunciado `72a660b303b301e3da4f3cfbf1ad2ad63dec9bc80363b64459e56f69475889f1`) |
| …/oldexams/exam1-f12-sol.txt (y `exam1-f12.pdf`) | CMU 15-213 2012, problema 3: dos formatos de 6 bits con signo, redondeo al par | `00bd0e65e4ef22714d1ff6a91082df0bf54f9edc4f7c1acf840231782eb9870a` (enunciado `ca502df71c2d381dbe905080d49a5d72f277d5d81ef7793ecbe211665c65266a`) |

Fuentes de la quinta vuelta de DL-6 (2026-11-29), descargadas ese día:

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://www.ant.uni-bremen.de/sixcms/media.php/102/12709/cc1_solutions.pdf | Universität Bremen, *Channel Coding I*, soluciones de los ejercicios (SS 2015), 3.1: las 10 palabras del código 2-de-5, su no linealidad y la matriz de distancias de Hamming | `85db432044e6d1e4eb6cd393ea805dc8d220c4821cd6ceed0f8932c4d89eac79` |
| https://ctools.ece.utah.edu/ECE1250/ECE1250_PracticeEx3p3asoln.pdf | University of Utah ECE 1250, solución del Practice Exam #3, Prob 3a: A3 + 7F en BCD y en binario | `687c93afb8ab9a139566ba93513ceb9933f32595451eff87f5f5732916acf04e` |

Fuente de DL-5: la misma solución del tutorial 4 de 6.004 (2009), P5, págs. 8–9: el esquema
y las dos figuras de formas de onda (rejilla de 2 ns por división). El esquema y los
instantes se leyeron sobre las páginas renderizadas (lectura **nuestra**, en píxeles: cada
borde cae en una línea de la rejilla). La zona sombreada es «salida no válida», que el motor
representa con `X`.

Fuentes de la segunda vuelta de DL-5 (en los mismos zips de OCW): solución del tutorial 6 de
6.004 (2009), P4 (`6dc66eea5a3c8e8a2787a6726fb6410e_MIT6_004s09_tutor06_sol.pdf`), y del
tutorial 11, A (`d15c03bc8c78e5a0d730179558f3a00a_MIT6_004s09_tutor11_sol.pdf`), con
respuestas en texto que se convierten en comprobaciones sobre el motor; y la hoja de 2017,
P3 (respuesta manuscrita ya transcrita para `W17-P3-LENIENT`). **Nota sobre P4.D/E/G**: las
cotas oficiales (tS > 2·tpd, tH > tpd) son condiciones suficientes que no usan el tcd; el
motor da como frontera exacta 2·tpd − tcd y tpd − tcd (la salida conserva su valor durante
tcd), que coincide con la oficial cuando tcd = 0; las pruebas comprueban la frontera con
tcd = 0 y la suficiencia con todo tcd. En la frontera exacta el motor acepta la igualdad
(«estables al menos tpd», como dice la propia definición de laxitud del tutorial).

Fuentes de la tercera vuelta de DL-5 (riesgos por análisis lógico, 2026-11-29): Purdue
University, **ECE 270 Introduction to Digital System Design** (primavera 2019), soluciones
manuscritas escaneadas de dos quizzes, preguntas 4 y 5 (circuito X → inversor → A; la puerta
combina A y X; tipo de riesgo al subir y al bajar X). La respuesta (letra rodeada) y el
cronograma se leyeron sobre la imagen (lectura **nuestra**).

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://engineering.purdue.edu/~meyer/DDU270/Quizzes/PDF/PQ6_soln.pdf | Practice Quiz 6 (sol.), 4–5: NAND(A, X); respuestas (B) static-one y (E) none | `179276ff855dc72cff027e72fcc0c3788e3f3a94af6f3f6161f87bee3f333c3b` |
| https://engineering.purdue.edu/~meyer/DDU270/Quizzes/PDF/LQ6_soln.pdf | Lab Quiz 6 (sol.), 4–5: NOR(A, X); respuestas (E) none y (A) static-zero | `535e55f13c27c63bc4a88b68489c8e575d05a08e968b5ec3eff655a87c8acba2` |

Cuarta vuelta de DL-5 (2026-11-29), del mismo curso de Purdue: exámenes de práctica A y B del
*Learning Outcome 2* con sus hojas de respuestas manuscritas, y dos cronogramas resueltos con
puertas de 10 ns (deberes de práctica del módulo 2, problema 9, y deberes 5, problema 6). Los
esquemas y los instantes de los cronogramas se leyeron sobre las imágenes, con rejilla de
10 ns (lectura **nuestra**; el de los deberes 5 es manuscrito). Como las soluciones suponen el
estado inicial estable desde antes del cronograma, en la prueba todo se desplaza 100 ns.

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://engineering.purdue.edu/~meyer/DDU270/Exams/PDF/LOut2_practice_A_soln.pdf | Examen de práctica A (respuestas), 5: (A) | `bc1ac16582764a4552bccf0e4653069458a0a312aaafa1487a8deff62d1be2d6` |
| https://engineering.purdue.edu/~meyer/DDU270/Exams/PDF/LOut2_practice_B.pdf | Examen de práctica B (enunciado: esquemas de 4 y de 15–16) | `528c6aa07843db086f7b9e8507518792e1cd6c6ae9e90a554ef128d5ddd3b069` |
| https://engineering.purdue.edu/~meyer/DDU270/Exams/PDF/LOut2_practice_B_soln.pdf | Examen de práctica B (respuestas y cronograma de 15–16): 4 (A), 15 (B), 16 (B) | `a5bf06de7b399bbed8111537a2a9e82a7ae3903eac48eb38ddd3c260cd798c5a` |
| https://engineering.purdue.edu/~meyer/DDU270/Homework/PDF/PH2_soln.pdf | Deberes de práctica del módulo 2 (sol.), 9, pág. 8: cronograma y «static 1 hazard» | `4e28efb86737a38757cbccf835e6df2d4a07214bd2a965e4dcdc018aed8926fc` |
| https://engineering.purdue.edu/~meyer/DDU270/Homework/PDF/LHW5_soln.pdf | Deberes 5 (sol.), 6, pág. 5: cronograma manuscrito y «static 1 hazard» | `8b9dc95c3c49299b0b917751e57a281c801ef28c1fcb512888cf09ab8af53d71` |

Quinta vuelta de DL-5 (2026-11-29): del mismo curso de Purdue, las preguntas 1–3 de los dos
quizzes 6 (puertas NAND de **drenador abierto** con resistencias de pull-up y salidas unidas:
AND cableado), que antes estaban excluidas, y de la Universidad de Maine, **ECE 275**, notas
de clase «Hazards» (un ejemplo resuelto y tres afirmaciones generales). En el Lab Quiz 6 las
puertas no llevan el rótulo «OD», pero sus salidas están unidas con pull-up: que sean de
drenador abierto es lectura **nuestra** (en el Practice Quiz 6 sí van rotuladas). El pin 2 de
la puerta superior del Lab Quiz 6 viene del nodo X' (salida 11), leído en la imagen ampliada.
Las afirmaciones de Maine se comprueban en un alcance finito declarado (todas las cubiertas de
1–3 términos sobre 3 variables), no en general.

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://web.eece.maine.edu/eason/ece275/classnotes200925-hazards.pdf | Maine ECE 275, notas «Hazards»: f = AC' + BC al pasar ABC de 111 a 110 («momentary 0»), arreglo con AB («hazard-free»), «SOP can only have static-1 hazards», «POS can only have static-0 hazards», «only circuits with more than two levels can have dynamic hazards» | `688e25175799256c1cd61ba8c1934a2475a43b0eb0de262ab4a8024dcd5aa668` |

**Nota sobre el modelo de retardo.** Las soluciones razonan con el retardo del inversor (el
cronograma de PQ6 lo dibuja) y cables ideales; con ese modelo («puertas») el motor da las
cuatro respuestas oficiales. Con retardo también en los cables, el motor encuentra riesgo en
las dos direcciones (si la rama directa de X llega tarde a la puerta): no contradice a la
solución, que no considera ese modelo, pero muestra que la respuesta depende de él.

**Transcripción.** Las barras de negación del PDF se pierden al extraer el texto (van en una línea
aparte), así que se leyeron sobre las páginas renderizadas y se escriben como `'`; el AND oficial
`*` se conserva. Los esquemas de puertas se escriben como expresión con funciones (`NAND(…)`):
esa lectura del dibujo es **nuestra**, no oficial. La respuesta oficial nunca se usa para
construir la entrada, así que una mala lectura daría «discrepa», no un acierto falso. En
T05-P2A-B la barra está en la página anterior a los literales: la posición se midió en píxeles.

**Comparación.** Tolerancia: ninguna (booleano exacto). Tipos:
- *canónica*: la SOP canónica del motor debe ser **el mismo árbol** que la respuesta oficial leída.
- *tabla*: la tabla del motor debe coincidir fila a fila con la tabla oficial.
- *equivalente*: mismos minitérminos que la respuesta oficial.
- *DL-1 exacta*: el resultado de `simplificar` (objetivo SOP) es el mismo árbol que la respuesta
  oficial, y tiene sus minitérminos.
- *DL-2 mínima*: `quine_mccluskey` calcula **todas** las soluciones mínimas certificadas; la
  respuesta oficial debe ser una de ellas (mismo árbol), con sus minitérminos. Si la fuente da
  todas las soluciones (vídeo), el conjunto debe coincidir exactamente.
- *DL-2 enumeración*: una afirmación oficial sobre todas las funciones (p. ej. «como mucho 4
  términos con 3 variables») se comprueba minimizando con el motor **todas** las funciones.
- *DL-2 multiplexor*: las entradas de datos que calcula `techmap.a_multiplexor` (Shannon)
  frente a las conexiones oficiales, entrada por entrada (mismo árbol).
- *DL-4 equivalencia*: `equiv.equivalencia` decide, por tabla, por BDD y por SAT, que la
  función del enunciado y la respuesta oficial son la misma función. Son los mismos
  ejercicios que los de tipo *equivalente* de DL-0, pasados por la entrada pública de DL-4:
  se cuentan aparte (sufijo `-DL4`) porque el motor que decide es otro.
- *DL-3 esquema dibujado*: el esquema del enunciado se dibuja con la API del editor usando
  buses, separadores, uniones, etiquetas de red, constantes y salidas explícitas; el editor
  lo aplana (`esquema.aplanar`) y el motor certificado F8-Q lo simula fila a fila frente a
  la tabla oficial impresa. Son ejercicios ya presentes en DL-0, contados aparte (sufijo
  `-DL3`) porque el camino que produce la respuesta (aplanado + F8-Q) es otro. La lectura del
  dibujo es nuestra, como en el resto de casos de esquema.
- *DL-6 calculadora*: la calculadora pública (`domain/digital/calc`) recibe el enunciado y su
  resultado se compara con la respuesta oficial (bits, hexadecimal, decimal, banderas,
  posición del error, distancia mínima). Las respuestas de 2017 son manuscritas y se leyeron
  sobre las páginas renderizadas. Excluidos de este grupo: la teoría de la información y
  Huffman (P1–P3 de 2009, secciones 1 y 3 de 2017), que son de `MATH_LAB` (ML-17).
  En CSE 351 (filas `UW351-…`): el sesgo y los campos de exponente salen del formato
  `eXmY` del motor; las «propiedades» (no asociativa, no distributiva, no acumulativa) se
  comprueban encadenando operaciones single del motor (cada resultado entra como patrón en la
  siguiente). I2 e I3 piden el mayor o menor valor que cumple una condición: la prueba recorre
  los 256 candidatos y **el motor** decide el acarreo y el desbordamiento de cada uno.
  Excluidos de esa hoja: las preguntas de respuesta en texto (3.b, 6.b y 7: «qué limitación
  muestra», «dos razones por las que…»).
  Filas `CSUN222-…`, `W552-…`, `PITT0447-…` y `MTSU3080-…`: Booth se compara **registro a
  registro** (A, Q y Q₋₁ tras cada desplazamiento, de `booth(...).datos["registros"]`) y por
  el producto; el motor lleva A con un bit más (para que −M quepa siempre) y se comparan sus n
  bits bajos. La recodificación de Booth (Pitt 8, Wisconsin 1.b) es la de `datos["cifras"]`,
  que sale de las decisiones del propio algoritmo. En la división solo se comparan cociente y
  resto: los registros de las soluciones son de otro diseño de hardware (resto de 2n bits).
  Orden de bits en Hamming (convenio, no cálculo): el motor numera las posiciones de izquierda
  a derecha desde la 1 y recibe los datos D1, D2, …; CSUN escribe la palabra de la posición 12
  a la 1 y los datos de D8 a D1, así que la prueba invierte la cadena; MTSU numera como el
  motor.
  Tercera vuelta: el CRC se compara por el resto y el cociente de `division_mod2` (la
  división larga tal como la escriben TUM y KFUPM) y por el CRC del LFSR; coma fija por el
  patrón de `coma_fija` (con el formato [n p] de la solución: el motor no decide aquí el
  número mínimo de bits, salvo en P3.A–B, que usan `formato_minimo`) y por su rango y LSB;
  los formatos de coma flotante por `formato(eXmY)`. Los **decimales impresos** (Oakland P4 y
  P5) se comparan con el valor exacto del motor con tolerancia de **una unidad de la última
  cifra impresa**: la solución trunca unas veces y redondea otras, así que media unidad
  rechazaría respuestas bien calculadas. Temporización (tutorial 4): el esquema se dibuja con
  la API del editor (lectura nuestra) y `retardo` da t_pd, t_cd, el tiempo de subida y el
  periodo mínimo entre cambios de entrada para salidas estables 5 ns (t_pd − t_cd + 5). En
  T04-P4 el enunciado dice «cuatro NOR», pero el dibujo y la solución son NAND: se usa NAND.
  UBC Q2.2: el primer bit lo da el enunciado (0); se comparan los 7 siguientes.
  Cuarta vuelta: la aritmética en coma fija se compara por el patrón de `fx_operacion`. Su
  convenio de anchura (fraccionarios: el mayor en ±, la suma en ×, x en ÷ truncando hacia
  cero; enteros: los mínimos para el resultado exacto) **se dedujo de estas mismas
  soluciones**, así que la anchura no es evidencia independiente; el **valor** sí lo es (y en
  `test_dl6_tercera.py` se contrasta con `Fraction` en 2000 operaciones). En ECE-4710 P1.F la
  solución escribe 101.1101 sin el último 0: se compara el valor (−2.1875). Las operaciones
  single de ECE-4710 P3 se hacen con `operacion(..., "rtz")` (el enunciado pide truncar; los
  resultados son exactos). P3.D (división) usa un convenio que no es IEEE (cociente del
  significando truncado a 4 bits fraccionarios): entra solo esa división de significandos, en
  coma fija; la palabra de 32 bits queda excluida. UTF-8: `texto_a_bytes` y
  `bytes_a_texto(..., "saltar")`, que descarta los bytes que no empiezan un carácter válido
  como hacen las soluciones; en la tarea de 2014 la solución escribe los bytes binarios
  2.º y 3.º mal (1011 0001, 1011 0011) pero el hexadecimal bien (E7 8C B4): se compara el
  hexadecimal. CMU: los formatos sin bit de signo se codifican con el formato con signo del
  motor y se quita el bit de signo (que vale 0); en 2011 la solución pone «1» en la primera
  fila donde el enunciado da el valor 3 (la fila coincide con 3): se usa el enunciado.
- *cofactor*: el testigo oficial de universalidad (`G(A,1,C) = …`) frente al cofactor que
  calcula el motor.

En los tres, la respuesta oficial se evalúa dos veces: con el lector del motor y con un oráculo de
Python escrito en la prueba (si discrepan, la prueba falla).

Fuentes de DL-8 (secuencial, 2026-12-02), dentro de los mismos zips de 2009 y 2017 (las
respuestas de 2017 son manuscritas sobre la hoja escaneada: se leyeron en imagen):

| PDF | Contenido | SHA-256 |
|---|---|---|
| 2009 `b5e517f7fd3fe8efe85285a6de7515ca_MIT6_004s09_tutor07_sol.pdf` | Tutorial 7, *Finite State Machines* (sol.) | `95e56e3d6bfe26dbf43c472d49582a2fe812eaa89485e07d96c594ed62880e7a` |
| 2017 `927b51449d7edcb1c7c7319bb22d72a9_fsm_worksheet.pdf` | *Finite State Machines Worksheet* (L06), enunciados | `03ddb555219642e84e760ba4af5f498cb7a8422009dc99e8845700a3910e566b` |
| 2017 `560b3f7afaf7aab61c31d3763c4b6670_fsm_answers.pdf` | la misma hoja con las respuestas | `796f0e9dfc9c5dfca280a9824381dea21358670d85f63a59f00a5066cd4c8c02` |
| 2017 `8dee9b4a1d64daa3651f229739dcbf3a_sequential_worksheet.pdf` | *Sequential Logic Worksheet* (L05), enunciados | `d056f1105d39f30f70089071544cf4495aa0ff3f1f07c4880a374a02c1fdaa52` |
| 2017 `778bc70f7cb2efe51582d90a1228472c_sequential_answers.pdf` | la misma hoja con las respuestas | `e4211d6cc4215cc6fb8aba86a3ea6b4d8f69512a278e3ce89e88414380b9f98e` |
| 2009 `c9d995f67312634823b472696a250420_MIT6_004s09_quiz02_sol.pdf` | Quiz 2 (sol.); entra en DL-8b (P1.D y P3) | `a3b7d10847e7333bf3e2375bb9daac361ad3a032e2e8b0c36a4577c942248ada` |

Los diagramas y circuitos de esas figuras los **transcribimos nosotros** para dárselos al
motor (la transcripción no es un dato oficial); los valores esperados son los de la
solución. El tutorial 7 de 2009 (P8) y la hoja de 2017 (P4) dibujan casi la misma máquina:
en 2009 S5 vuelve a S4 con 1 y en 2017 a S1, y las dos soluciones son coherentes con su
dibujo (en 2009 solo S1 ≡ S3; en 2017 también S4 ≡ S5).

Fuentes de DL-8b (segunda vuelta, 2026-12-03): las hojas de ejercicios de Tony R. Kuphaldt
publicadas en All About Circuits bajo **CC BY 1.0** (el pie de página dice también
«© EETech Group, LLC»): *Counters* (12 páginas, 34 preguntas),
<https://www.allaboutcircuits.com/worksheets/counters/>; *Shift Registers* (8 páginas, 22),
<https://www.allaboutcircuits.com/worksheets/shift-registers/>; *Flip-Flop Circuits* (9
páginas, 26), <https://www.allaboutcircuits.com/worksheets/flip-flop-circuits/>. Son páginas
web, no PDF: **no hay SHA-256** y se leyeron con una herramienta de lectura web (citas
cortas y paráfrasis), así que la respuesta registrada es la de esa lectura, no una copia
archivada. Muchas figuras son imágenes sin texto alternativo; solo entran las preguntas cuyo
circuito queda fijado por el texto. Un intento de usar «31 Solved Problems» de Iowa State
(CPRE 281) no fue posible: el servidor rechaza la descarga automática.

Tercera vuelta (2026-12-03): se suman *Latch Circuits* (26 preguntas),
<https://www.allaboutcircuits.com/worksheets/latch-circuits/>, y *Memory Devices* (18),
<https://www.allaboutcircuits.com/worksheets/memory-devices/>, de la misma colección y
licencia. Las cinco hojas se descargaron ese día y el texto de **todas** las preguntas usadas
(las de la segunda vuelta también) está archivado, literal salvo espacios y sin figuras ni
notas, en `docs/labs/fuentes/kuphaldt/` (lo permite CC BY 1.0 con atribución, que va en cada
archivo). La prueba `test_kuphaldt_citas_en_el_archivo` exige que la cita de cada caso
`KUPH-*` esté, literal, en la respuesta archivada de esa pregunta. Los SHA-256 son de los
extractos (las páginas web cambian con la publicidad, así que el de su HTML no serviría):

| Extracto | SHA-256 |
|---|---|
| `counters.md` | `5903a5ae154e62854dd4e8f0ae0ea08d4da7e382c7cccf79a83850b6e1767c34` |
| `flip-flop-circuits.md` | `9339a13f73451d433d425acd5bffa20c40b8e8f68686d4326239713d8214947a` |
| `latch-circuits.md` | `72255dcc5a89a483f230bbbd8fd2880928dfa068652defcfc596936d60e7e1f7` |
| `memory-devices.md` | `d5a4d638d639dad4dd631212ecbd1b3c1a8a1d9f30417ec7adf411a8de4afd92` |
| `shift-registers.md` | `07f63f4e0debc3ece8e88e5186901225861a03533b253a6fbfc16bd75d57b5a3` |

Cuarta vuelta (2026-12-03): soluciones de exámenes de **Georgia Tech, ECE 2020/2030**
publicadas por el curso en `https://ece2020.ece.gatech.edu/exams/data/<examen>.pdf` (examen 3
y final de varios semestres, más un problema de práctica con solución). No llevan licencia
abierta, así que **no se archivan** en el repositorio: se registran el nombre y el SHA-256
del PDF descargado ese día. Entran las preguntas de memorias cuya respuesta es numérica
(dimensionado con la «organización cuadrada» que usa el curso: √(bits) columnas, decodificador
de columna y `ancho` MUX de palabras por columna a 1; y sistemas de memoria con bancos y
decodificador; «million» = 2^20) y un problema de temporización. Los PDF de verano su13/su14
son escaneos manuscritos y no se usaron.

| PDF | SHA-256 |
|---|---|
| `fa08-sl-s3.pdf` | `64fa5f705d6165551d5960df812dcab666b99f2d14fb0aa079b98ea613dace91` |
| `fa08-sl-sf.pdf` | `1db491dc2771861cc63c47e3546ef028277ab97157952f6df49ecac45fa27244` |
| `fa10-lw-s3.pdf` | `494a7709fa63c40d98266fbd2b4950c41eeea8da1f769ee290069e774c03c68c` |
| `fa10-lw-sf.pdf` | `1624ede0b707e536a498cb3b617d1b200f25bae167e5700694fe3e69f37dcd22` |
| `fa10-sw-s3.pdf` | `ace747ec79fe9d4020e396d68ef314ddf2375acfa11c9f437f194113f6c0855a` |
| `sp09-lw-s3.pdf` | `6ca078597785ca4f9bbf7a3ef452f0723f6dee59d0d8ddb94bb6417128c25391` |
| `sp09-sw-s3.pdf` | `8829bc1ab8a2f89f260c23f52721cebcfc20e1aead007778b321bcea8be1bf77` |
| `sp09-sw-sf.pdf` | `c2835018eb36c5ed87c910e48167ce4bc2415069ee4b7a3eb583c9706f02850c` |
| `sp10-lw-s3.pdf` | `053818cd12a1baa3de94849485dccbca5dbc928ce70b3bc37ebdeaa3d249600f` |
| `sp10-lw-sf.pdf` | `942dbe1e008997bb520fda4abc0c55e1765cca4b2fe68c3b2ade46a8c76bdbd0` |
| `sp10-sw-s3.pdf` | `2ee5dead43a85d8abb01052aafef8bca7cb5ec4010ff2da3147afae1e2afca93` |
| `sp11-sw-s3.pdf` | `8346545b918f2d4515e305b4b4ad1dd9a8a051f303f6de7084f6b6dc1189175a` |
| `sp11-sw-sf.pdf` | `17aa0433d03c93c5843ec9c16ca1bfb539be53bb61534d0cbc686051b992b9b9` |
| `sp12-lw-s3.pdf` | `0817cd5720e6dab932a1b407552351399011dd5c4c69b5f6067f8b8a23fe05e6` |
| `sp14-lw-s3.pdf` | `7f96a9f458edb4395150c4a01bf040501d7d3d5a8a3f9cd4e36f435b97547a73` |
| `sp19-lw-s3.pdf` | `497b29a47992c8ae2e410c23966a363fb63792207888360ea3ad24fcaee7d111` |
| `12st_03_soln.pdf` | `067aa01a4ba953b8b11755fde66c8296430a079698107b590ff334b844e180c8` |

Sexta vuelta (2026-12-03): soluciones oficiales de los ejercicios impares de D. M. Harris y
S. L. Harris, *Digital Design and Computer Architecture*, 2.ª ed. (Morgan Kaufmann/Elsevier,
2012), publicadas por los autores en
<https://pages.hmc.edu/harris/ddca/ddca2e/ddca2e_solutions_odd.pdf> («© 2012 by Elsevier
Inc.»: no se archivan). La edición RISC-V (2021) trae las mismas soluciones de esos ejercicios
(<https://pages.hmc.edu/harris/ddca/ddcarv/DDCArv_solutions_odd.pdf>); no se cuentan dos
veces. El enunciado no está en esos PDF: las entradas son los datos que escribe la propia
solución, y la topología del ej. 3.33 (caminos de 3 y de 1 XOR; 2 XOR en el mejorado) se
deduce de sus cálculos de tpd y tcd. En 3.35(a) y 5.59 la prueba busca la cadena más larga
que cabe en el periodo; cada periodo lo calcula el motor. En 3.37 la solución da dos cifras
significativas y el valor del motor se redondea a dos.

| PDF | SHA-256 |
|---|---|
| `ddca2e_solutions_odd.pdf` | `b7786fc4f61969c1156e0d5449e013cff19d66b4160389d07eadc52e6d36f5ef` |
| `DDCArv_solutions_odd.pdf` | `861d492bac16b89c6f7f84bbf2b714609d15abf51054ea144b8ba15d15319df5` |

Séptima tanda de DL-8b (2026-12-04): nota de aplicación **SDYA006** de Texas Instruments,
«Metastable Response in 5-V Logic Circuits» (febrero de 1997), <https://www.ti.com/lit/pdf/sdya006>
(sin licencia abierta: no se archiva), SHA-256
`1939be54b3a74938466bbbc28cd68202ae9d21fddceb26b4e7ed5d9178c76a0c`. Trae **medidas de
biestables reales** de diez familias lógicas (fig. 8: MTBF frente al tiempo de espera tx con
fclk = 1 MHz y fin = 500 kHz; tabla 1: las constantes ajustadas) y ejemplos resueltos: el MTBF
sin espera (ec. 2), el ajuste de T y To de la familia ALS (ec. 9 y 11) y un sincronizador con
SN74ALS74 y SN74AS74 (ec. 16). Erratas de la propia nota: la ec. (2) escribe «1 Hz» por 1 kHz;
la lista de datos del sincronizador dice 10 MHz y 25 ns y la ec. (15) usa 25 MHz y 15 ns (se
transcribe la ec. 15, con la que salen los resultados); la ec. (16) da 3273 s y sus propios
datos dan 32 729 s (caso TI-SDYA006-EQ16, «discrepa»). Las fórmulas de la nota son las del
MTBF; **no** miden el tiempo de resolución frente al instante del cambio del dato, así que
no validan el modelo continuo de `sincronizador_continuo` (ver DL8-20 en la matriz).

Duodécima vuelta (2026-12-04): transparencias «Timing» de **Washington University in St.
Louis, CSE 260M** (otoño de 2013; autor en los metadatos del PDF: «Roger»), en
<https://www.cse.wustl.edu/~roger/260M.f13/CSE260M-Timing> (sin licencia abierta: no se
archivan). Traen tres ejercicios con «Solutions» del profesor: periodo mínimo con desfase de
reloj (ej. 1 y 2), hold con desfase, requisito de una entrada, cambio de una salida (ej. 2) y
MTBF de un sincronizador (ej. 3). Las figuras de los ej. 1 y 2 se transcriben a mano (ver el
docstring de `_wustl_ex1` y `_wustl_ex2`); el ej. 1 dibuja un bloque «Flip-flops» (banco de
biestables de estado), que se transcribe como dos biestables, y no da retardos mínimos ni
hold, que se ponen a 0 porque no intervienen en el periodo por el lado del setup (con **un**
solo biestable el motor no sumaría desfase a un camino de un registro a sí mismo y daría 6,0).
En el ej. 3 la solución también da, «by trial and error», MTBF aproximados de 9,2, 15, 7 600 y
12 800 años para 53, 54, 66 y 67 ns; el motor da 9,04, 15,2, 7 487 y 12 531 (años de 365 días;
diferencias del 1 al 2 %). No se cuentan como casos: son aproximaciones intermedias sin
precisión declarada; lo preguntado son los periodos (54 y 67 ns), que coinciden.

| PDF | SHA-256 |
|---|---|
| `CSE260M-Timing` (PDF 1.5) | `51e387d7866d17b63467d9905b120ef01cbaa5ce99dadcd4210ab54cac89e9d4` |

En la misma vuelta se revisaron, sin poder usarlas, las soluciones impares de N. Weste y D.
Harris, *CMOS VLSI Design*, 3.ª ed.
(<https://pages.hmc.edu/harris/cmosvlsi/4e/solutions3eodd.pdf>, SHA-256
`a06467209462a8b39e22c96fc3c56c8d7322f438036f2a185fcbcc4307ae95b0`): traen respuestas de
latches y préstamo de tiempo (7.5, 7.9, 7.11, 7.19), pero los enunciados y figuras solo están
en el libro, así que no se pueden transcribir (§4). El 2026-12-23 se usaron las de la 4.ª ed., con los
enunciados del libro: `DIGITAL_DL8_MATRIX.md`, § 2 bis.

Prueba de DL-8: `tests/test_dl8_validacion_oficial.py` (`DL8_IDS`); el catálogo se sincroniza
desde `test_catalogo_sincronizado` de la prueba de DL-0.

Fuentes de DL-10 (formatos de intercambio), descargadas el 2026-12-05. Son las
especificaciones de los formatos y sus ejemplos resueltos (el texto da la traducción del
ejemplo), no exámenes:

| Documento | Contenido | SHA-256 |
|---|---|---|
| https://ddd.fit.cvut.cz/www/prj/BDS/blif.pdf | *Berkeley Logic Interchange Format (BLIF)*, University of California, Berkeley, 22 de febrero de 2005 (copia de la especificación) | `9563d675069d814226214ed63702ffaac84893cdeb1edecefcde97d647ec5b17` |
| https://people.eecs.berkeley.edu/~alanmi/research/espresso/espresso_5.html | espresso(5), formato PLA de Espresso 2.3 (página de manual) | `c080fc0644a034a6c869c993a21e8befe1fef4ec7a8b557c70f3966181a9f73d` |

Prueba de DL-10: `tests/test_dl10_validacion_oficial.py` (`DL10_IDS`). De espresso(5) no
entra ningún caso: sus tres ejemplos no traen resultado aparte de la propia entrada o usan
variables multivaluadas (§4).

## 2. Recuento (medido el 2026-12-06)

Comando: `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py tests/test_dl9_validacion_oficial.py tests/test_dl10_validacion_oficial.py tests/test_dl12_validacion_oficial.py -q -p no:cacheprovider`

| Categoría | Casos |
|---|---:|
| En el alcance | 496 |
| Con soporte y coinciden | 490 |
| Con soporte y discrepan | 10 |
| Sin soporte | 0 |
| Excluidos (§4) | 40 grupos |

Corrección del 2026-12-03: hasta ahora el recuento decía 25 grupos excluidos y la tabla de §4
tenía 29 filas (no se contaban); la prueba de sincronía las cuenta desde entonces.
En la cuarta vuelta de DL-8b entran 29 casos de Georgia Tech (14 de organización cuadrada,
14 de sistemas de memoria, 1 de temporización) y 3 grupos excluidos. En la sexta entran 13
de Harris & Harris (temporización, desfase de reloj y MTBF): 12 coinciden y 1 discrepa; 1 grupo excluido más.
En la duodécima (2026-12-04) entran 8 de WUSTL CSE 260M (periodo y hold con desfase de reloj,
requisito de una entrada, cambio de una salida y MTBF): 7 coinciden y 1 discrepa
(WUSTL-T-EX2C); 2 grupos excluidos más. En la quinta tanda del mismo día entran 3 filas
`-STA`: los ejercicios HH2E-3-33A, HH2E-5-57B y WUSTL-T-EX2B otra vez, por el análisis con
fases (`sta.periodo_exacto`, el último con incertidumbre de reloj 0,3). **Coinciden.** Son los
mismos ejercicios por otra entrada del motor, no ejercicios nuevos, y no tienen latches ni
varias fases. En la sexta, 2 filas `-STA` más con el periodo solo por el lado del setup
(`periodo_exacto(..., solo_setup=True)`): WUSTL-T-EX1 y HH2E-5-57C-TC. **Coinciden.** En la
séptima tanda entran 5 de la nota de aplicación SDYA006 de Texas Instruments (MTBF, ajuste de
τ y T0 a medidas reales, dos sincronizadores): 4 coinciden y 1 discrepa (TI-SDYA006-EQ16, un
factor 10 en la propia nota); 1 grupo excluido más. El 2026-12-04 (tarde) entran 4 de síntesis
de FSM de Harris & Harris (ej. 3.23, 3.25, 3.27 y 3.29): 3 coinciden y 1 discrepa
(HH2E-3-29: la ecuación impresa de S'1 contradice la tabla de la propia solución). HH2E-3-23 es
el primer caso oficial con indiferentes **y** respuesta mínima impresa (el código no usado);
HH2E-3-25 solo se compara en los códigos usados porque la solución no aprovecha los libres.
En la misma tarde entran 6 de coma flotante de Harris & Harris (5.29 a–c y 5.35 a–c):
**coinciden**. Para 5.29 la calculadora lee ahora reales en binario con el subíndice del libro
(«−1101.1001₂»; antes no se podía escribir el dato sin convertirlo a mano). No tocan los
huecos de DL-6 (división, otros modos de redondeo, subnormales, carga de NaN). 5.25, 5.27 y
5.31 no entran: su enunciado (el número de partida) no está en el PDF de soluciones.
Con DL-9 (2026-12-04) entran 5 casos de Harris & Harris, cap. 5 (5.7, 5.9, 5.11, 5.13 y
5.15), de `tests/test_dl9_validacion_oficial.py`: **coinciden**. La respuesta oficial de
estos ejercicios es un diseño (esquema y SystemVerilog), no un número: el caso transcribe
ese código como función y lo compara con el componente de puertas del motor (exhaustivo en
5.7 y 5.15; en la ALU y el desplazador de 32 bits, muestras con semilla fija y valores
frontera). Validan esos cinco diseños en esos vectores, no la biblioteca entera. El caso 5.7
no mira la salida V del motor (la solución no la tiene): 2 de los 26 mutantes de puerta del
codificador, los de V, no los detecta. En la segunda vuelta de DL-9 entran 6 filas de retardos (5.1 a–c, la nota de 5.1(b) y
5.19 dos veces): 5 coinciden y **1 discrepa**. HH2E-5-19-EXACTO: el camino exacto de la red
del divisor es 13 t_FA + 4 t_MUX con N = 4, menor que el 16 t_FA + 4 t_MUX de la solución,
que suma N·t_FA en todas las filas. La misma cifra sale del modelo por filas (HH2E-5-19),
que es como razona la solución y es una cota del camino exacto. La red del divisor es
nuestra reconstrucción de la figura 5.20, que no está en el PDF de soluciones: si la figura
llevara a la celda del bit 0 algo que llega tarde, el camino exacto sería otro. En la tercera
vuelta entran 5 más (5.5, 5.41 a y c, 5.21 y 5.47): **coinciden**. En 5.5 y 5.41(a) la
respuesta es el dibujo de la red de prefijos; el caso transcribe sus celdas fila a fila y el
motor las lee de su propia red. 5.41(c) toma del enunciado 100 ps por puerta de 2 entradas
(la solución usa t_pg = t_XOR = 100 ps y t_pg_prefix = 200 ps, coherentes con ese dato; el
enunciado no está en el PDF de soluciones). 5.21 y 5.47 trajeron dos componentes nuevos
(`extension` y `registro_scan`). En la cuarta vuelta entran 5 más: 5.41(b) (el SystemVerilog
estructural, transcrito línea a línea), 5.41(d) (registros entre filas: `ciclo_segmentado`),
5.23 (`dividir_fijo`, coma fija sobre el divisor de puertas; los operandos salen de la cuenta
resuelta porque el enunciado no está en el PDF) y los contadores 5.43 y 5.45 (componentes
nuevos `contador` y `contador_carga`): 4 coinciden y **1 discrepa**. HH2E-5-43: la figura
5.7 lleva C_in a VDD, así que con UP = 0 suma (2^N − 1) + 1 ≡ 0 y no baja; el motor baja.
Con UP = 1 coinciden (`test_5_43_discrepa_solo_al_bajar`). Las figuras no dicen si la puesta
a 0 es síncrona o asíncrona: la transcripción la toma síncrona, como el motor.
En la quinta vuelta entran 5.51 (X y Z) y 5.53 (a–c), cuyo enunciado **no** está en el PDF
de soluciones: se transcribe de listados de terceros encontrados por búsqueda (Vaia,
«problem 51 … implement the following functions using a single 16 × 3 ROM»; Numerade,
«Specify the size of a ROM that you could use to program each of the following combinational
circuits»), que no se pudieron descargar (Vaia responde 403) y no tienen huella. El de 5.53
se leyó literal el 2026-12-05 en SolutionInn
(https://www.solutioninn.com/study-help/digital-design-computer/specify-the-size-of-a-rom-that-you-could-use-826492:
«(a) a 16-bit adder/subtractor with Cin and Cout (b) an 8 × 8 multiplier (c) a 16-bit priority
encoder»), pero la página pide un captcha a una descarga directa y tampoco hay huella. El de
5.51 no se pudo leer en ninguna página (403, 404 o 503). Es una fuente
más débil que las demás filas. 5.51 trae `rom_de_funciones` y 5.53 `tamano_rom`; 3
coinciden y **2 discrepan** (5.53 a y c: los componentes del motor sacan además la salida V,
que la solución no cuenta). La Y de 5.51 queda excluida (§4).

Historia: el 2026-11-27 (DL-0) eran 20 coincidencias y 6 «sin soporte» (pedían la SOP mínima).
Con DL-1 (`simplificar`) esos 6 y 5 más se resuelven y coinciden **exactamente** con la respuesta
oficial. Con DL-2 se añaden 25 casos de la hoja de 2017, del vídeo y de los apartados
teóricos del tutorial 5 (P2.C–E, que ahora el motor puede comprobar por enumeración). En el
cierre de DL-2 (2026-11-28) entran 7 más: multiplexores (T04 P2.B–C, W17 P9.C, T05 P1.C) y la
PLA y la ROM del tutorial 5 (P5.A, P6.B, P6.D). Con DL-4 (2026-11-28) los 10 ejercicios de
equivalencia se repiten por `equivalencia` con tres métodos (filas `-DL4`); en W17-P10-C los
tres dan la misma discrepancia y el mismo contraejemplo (A=0, C=1). Con DL-3 (2026-11-28)
entran 3 esquemas oficiales dibujados con buses, etiquetas y constantes y simulados con F8-Q
(filas `-DL3`). Con DL-6 (2026-11-29) entran 43 casos de calculadoras: 20 del tutorial 1 de
2009 (complemento a 2 de 32 y 6 bits, hexadecimal, paridad, paridad por filas y columnas,
código 2-de-5, síndrome de Hamming) y 23 de la hoja L01 de 2017 (complemento a 2 y
desbordamiento, distancia de Hamming y capacidad de corrección, paridad impar con bit global).
En el cierre de DL-6 (2026-11-29) entran 18 de CSE 351 (U. de Washington): IEEE 754 single y
un minifloat de 8 bits (codificar, decodificar, −0, NaN, sesgo, desbordamiento, el valor más
negativo) y sumas en complemento a 2 con desbordamiento. **Coinciden todos.** En la segunda
vuelta del mismo día entran 23 de códigos y aritmética de hardware (CSUN COMP 222, UW-Madison
ECE/CS 552, Pitt CS 0447, MTSU CSCI 3080): Hamming (12,8) y (7,4), Gray, BCD, exceso 3,
2421, complemento a 1 y a 2, Booth radix-2 (registro a registro) y radix-4, recodificación de
Booth y división restauradora y no restauradora. **Coinciden todos.** En la tercera vuelta
entran 37 más (TUM, KFUPM, Oakland, UBC, UCSD, CSUN y 6.004 2009 tutorial 4 y quiz 1): CRC
(cálculo, trama, comprobación, error no detectable), coma fija (formato mínimo, patrones,
rango y resolución), formatos de coma flotante, **decodificación de subnormales, double y
NaN**, Manchester diferencial, NRZI con relleno y **temporización** (t_pd, t_cd, subida,
periodo de entradas). Coinciden 36; **discrepa** OAK5736-HW1-P5-S6 (ver la nota bajo la
tabla). En la cuarta vuelta entran 45 (Oakland ECE-5736 y ECE-4710, UBC ELEX 3525, CMU
15-213): aritmética en coma fija, rango dinámico en dB, truncado y saturación, operaciones
single con truncado y con un **subnormal**, **UTF-8** (codificar, decodificar y validar con
bytes inválidos) y **codificación de subnormales** con redondeo al par y **hacia arriba**.
**Coinciden todos.** Con DL-7 (2026-11-30) los tres cronogramas oficiales de Purdue se
recorren otra vez por el paso a paso (`preparar_paso_a_paso`, filas `-PASOS`): los cambios
salen del estado que repone la historia causal al final de cada instante. **Coinciden.** En el
cierre de DL-7, 6 ejercicios de canónicas y 2 de tabla de verdad pasan por las trazas E0 de
«Muéstrame por qué» (filas `-E0`). **Coinciden.** Son los mismos ejercicios por otra entrada
pública, no ejercicios nuevos.
Con DL-8 (2026-12-02) entran 43 casos de lógica secuencial (tutorial 7 de 2009 y las hojas
L05 y L06 de 2017): síntesis de FSM, tabla de implicación paso a paso, minimización, buena
forma de diagramas, análisis de circuitos con registros, dimensionado y temporización
(periodo mínimo, setup/hold de entradas, salidas, tcd mínimo, desfase de reloj). **Coinciden
todos.** Siete se comprueban como regla sobre una rejilla o sobre todas las secuencias
(T07-P3B, P7A, P7B, P7D, W17SEQ-P5C) porque la respuesta oficial es simbólica.
Con DL-8b (2026-12-02) entran 7 del **quiz 2 de 2009** (primer examen del catálogo): la cota
de estados de P1.D y la cerradura de P3 (combinación desde cualquier estado, la máquina que
genera la plantilla de detector de secuencia comparada con la tabla oficial, tamaño de la
ROM, tcd mínimo de la ROM, periodo mínimo y setup de B con los tiempos de la figura).
**Coinciden todos.** Para P3.E y P3.F se fija el tcd de la ROM en 0.1 ns (la respuesta de
P3.D: el enunciado da la disciplina por cumplida); con tcd 0 el motor no da periodo porque
falla el hold, y lo comprueba una prueba aparte.
En la segunda vuelta de DL-8b (2026-12-03) entran 10 de las hojas de Kuphaldt: módulo de
contadores de rizado de 4 y 8 bits, truncado a BCD y divisor por 60 con borrado asíncrono,
preset/clear en paralelo, división de frecuencia de un biestable, D con realimentación de
Q', condiciones de set/reset/toggle de SR y JK (activas a 1 y a 0), desplazamiento a la
derecha como mitad y el antirrebote de 4 ciclos. **Coinciden todos.** Tres de ellos (CNT-Q10,
FF-Q24 y el divisor de CNT-Q20) se montan en el lienzo o en el simulador de eventos
siguiendo la descripción del texto; el montaje es nuestro y la respuesta, la de la hoja.
Uno
**discrepa**: W17-P10-C (ver la nota bajo la tabla). Primera lectura errónea, corregida: en
W17-P8 leí la puerta inferior del esquema como OR; la tabla oficial no coincidía y, al mirar
de nuevo el dibujo, es una XOR (la lectura del esquema es nuestra, no un dato oficial).
En la tercera vuelta (2026-12-03) entran 11 más de Kuphaldt: dimensionado de memorias (4k × 8;
7500 caracteres → 8k × 8), ampliación de 1k × 4 a 4k × 4 con decodificador, multiplexado de
direcciones de una DRAM de 16M × 1, el latch SR de NOR al encender (motor de cinco valores),
el SR con habilitación, el latch D (muestreo y transparencia), el registro universal, el
contador en anillo y las condiciones de tiempo de dos biestables síncronos. **Coinciden
todos.** Matices: en MEM-Q10 el ancho 8 (un carácter por byte) lo ponemos nosotros (la
pregunta dice «ASCII», que es de 7 bits; el «× 8» es de la respuesta), así que solo se valida
la parte de direcciones; en FF-Q22 la respuesta habla de «propagation delay» y el motor usa
el retardo de contaminación (tcd) para el hold; se toma tcd = tpd y se prueban valores a un
lado y otro, no la igualdad (el motor admite holgura 0 y la respuesta pide «larger»).

Con DL-10 (2026-12-05) entran 6 casos de la especificación de BLIF (Berkeley, 2005): la
traducción a suma de productos de su puerta de muestra, las dos constantes, la equivalencia
de sus dos modelos de ejemplo, la traducción del ejemplo de `.exdc` y el biestable de §4.
**Coinciden.** Son ejemplos de un formato, no exámenes: validan esos seis textos, no el
importador entero. 2 grupos excluidos más (el segundo ejemplo de latch, contradictorio en la
fuente, y los ejemplos de espresso(5)).

## 3. Casos

| Id | Fuente / ejercicio | Entrada al motor | Oficial | Motor | Tipo | Resultado |
|---|---|---|---|---|---|---|
| `T04-P1A` | Tut. 4, P1.A | esquema `NAND(NOR(NOR(A,B'),AND(A,B)),OR(A,B))` → `truth_table` | H = 1,1,0,1 | Σm(0,1,3) | tabla | coincide |
| `T04-P1B` | Tut. 4, P1.B | tabla H → `sop_canonica` | A'B' + A'B + AB | A'B' + A'B + AB | canónica | coincide |
| `T04-P2D-a` | Tut. 4, P2.D (a) | esquema `NAND(NAND(A',B),AND(B,C'))` | A'B + B' + C | Σm(0,1,2,3,4,5,7) | equivalente | coincide |
| `T04-P2D-b` | Tut. 4, P2.D (b) | esquema `NAND(NAND(A',C),NAND(B',C))` | A'C + B'C | Σm(1,3,5) | equivalente | coincide |
| `T04-P2D-c` | Tut. 4, P2.D (c) | esquema `OR(NAND(A',C)',NAND(B,C')')` | A'C + BC' | Σm(1,2,3,6) | equivalente | coincide |
| `T04-P2D-d` | Tut. 4, P2.D (d) | esquema de tres AND y un OR | A'B + AC'D + AB'C | Σm(4,5,6,7,9,10,11,13) | equivalente | coincide |
| `T04-P2D-e` | Tut. 4, P2.D (e) | esquema X, Y, Z, W, Q | A'D' + BC + BD' | Σm(0,2,4,6,7,12,14,15) | equivalente | coincide |
| `T04-P2E-F` | Tut. 4, P2.E, tabla F | tabla del enunciado → `sop_canonica` | A'B'C' + AB'C' + AB'C + ABC | A'B'C' + AB'C' + AB'C + ABC | canónica | coincide |
| `T04-P2E-G` | Tut. 4, P2.E, tabla G | tabla del enunciado → `sop_canonica` | A'BC + AB'C + ABC' + ABC | A'BC + AB'C + ABC' + ABC | canónica | coincide |
| `T04-P3B-P1` | Tut. 4, P3.B, P1 | tabla oficial de P3.A → `sop_canonica` | 6 minitérminos (= A + B) | A'BC' + A'BC + AB'C' + AB'C + ABC' + ABC | canónica | coincide |
| `T04-P3B-P0` | Tut. 4, P3.B, P0 | tabla oficial de P3.A → `sop_canonica` | 5 minitérminos (= A + B'C) | A'B'C + AB'C' + AB'C + ABC' + ABC | canónica | coincide |
| `T04-P4D` | Tut. 4, P4.D | tabla oficial OUT → canónica | OUT = B' | Σm(0,2) | equivalente | coincide |
| `T04-P6A` | Tut. 4, P6.A, circuito X | esquema (multiplicador 2×2) → tabla de 4 salidas | tabla de 16 filas | P8 Σm(15), P4 Σm(10,11,14), P2 Σm(6,7,9,11,13,14), P1 Σm(5,7,13,15) | tabla | coincide |
| `T04-P6A-EXPR` | Tut. 4, P6.A, expresiones | tabla del esquema frente a P8, P4, P2, P1 oficiales | 4 expresiones SOP | mismos minitérminos | equivalente | coincide |
| `T03-P2B` | Tut. 3, P2.B (SOP) | `NOT(OR(AND(A,D),AND(B,C)))` (red de desconexión de P2.A) | A'B' + A'C' + B'D' + C'D' | Σm(0,1,2,3,4,5,8,10,12) | equivalente | coincide |
| `T03-P2B-POS` | Tut. 3, P2.B (producto) | ídem | (A' + D')(B' + C') | Σm(0,1,2,3,4,5,8,10,12) | equivalente | coincide |
| `T03-P3A` | Tut. 3, P3.A | `NOT(OR(AND(A,B),C))` | A'C' + B'C' | Σm(0,2,4) | equivalente | coincide |
| `T03-P6B` | Tut. 3, P6.B | tabla oficial Y → canónica | Y = XOR(A,B) | Σm(1,2) | equivalente | coincide |
| `T05-P1A` | Tut. 5, P1.A | tabla del enunciado → `sop_canonica` | A'B'C' + A'BC + AB'C' + AB'C + ABC | ídem | canónica | coincide |
| `T05-P1C` | Tut. 5, P1.C | MUX 4:1 (sel. A,B; datos C', C, 1, C) → tabla | tabla de P1 | Σm(0,3,4,5,7) | tabla | coincide |
| `T05-P1B` | Tut. 5, P1.B | tabla → canónica → `simplificar` | B'C' + AB' + BC | AB' + B'C' + BC | DL-1 exacta | coincide |
| `T05-P1D` | Tut. 5, P1.D (NOT F) | tabla de NOT F → canónica → `simplificar` | BC' + A'B'C | A'B'C + BC' | DL-1 exacta | coincide |
| `T05-P2A-A` | Tut. 5, P2.A (A) | `(A + B)'` → `simplificar` | A'B' | A'B' | DL-1 exacta | coincide |
| `T05-P2A-B` | Tut. 5, P2.A (B) | suma de 6 minitérminos → `simplificar` | B + C | B + C | DL-1 exacta | coincide |
| `T04-P6A-MIN-P4` | Tut. 4, P6.A (P4 mínima) | tabla oficial de P4 → `simplificar` | A2B2B1' + A2A1'B2 | A1'A2B2 + A2B1'B2 | DL-1 exacta | coincide |
| `T04-P6A-MIN-P2` | Tut. 4, P6.A (P2 mínima) | tabla oficial de P2 → `simplificar` | 4 términos | los mismos 4 términos | DL-1 exacta | coincide |
| `T04-P3B-P1-SIMP` | Tut. 4, P3.B (P1) | tabla → `simplificar` | A + B | A + B | DL-1 exacta | coincide |
| `T04-P3B-P0-SIMP` | Tut. 4, P3.B (P0) | tabla → `simplificar` | A + B'C | A + B'C | DL-1 exacta | coincide |
| `T03-P2B-SOP` | Tut. 3, P2.B | forma producto oficial `(A'+D')(B'+C')` → `simplificar` | A'B' + A'C' + B'D' + C'D' | ídem | DL-1 exacta | coincide |
| `T03-P3A-SOP` | Tut. 3, P3.A | red de desconexión `NOT(OR(AND(A,B),C))` → `simplificar` | A'C' + B'C' | A'C' + B'C' | DL-1 exacta | coincide |
| `T05-P4B` | Tut. 5, P4.B | red de desconexión leída del dibujo `NOT(OR(AND(A,OR(B,C)),AND(C,D)))` → `simplificar` | A'C' + A'D' + B'C' | A'C' + A'D' + B'C' | DL-1 exacta | coincide |

| `W17-P1` | Hoja 2017, P1 | tabla de 16 filas → `quine_mccluskey` | A' + D' + B'C' | A' + D' + B'C' (única) | DL-2 mínima | coincide |
| `W17-P3-F` | Hoja 2017, P3 (F) | tabla → QM | A'B' + BC + B'C' | 2 soluciones; la oficial es una | DL-2 mínima | coincide |
| `W17-P3-G` | Hoja 2017, P3 (G) | tabla → QM | A'B' + C' | A'B' + C' | DL-2 mínima | coincide |
| `W17-P3-LENIENT` | Hoja 2017, P3 (lenient) | `primos_de` (suma de todos los primos) | F: A'B' + BC + B'C' + A'C; G: «SAME» | ídem | DL-2 mínima | coincide |
| `W17-P5-C` | Hoja 2017, P5.C (forma simplificada) | `(A + B*C)'` → QM, POS | A'·(B' + C') | A'(B' + C') | DL-2 mínima | coincide |
| `W17-P5-E` | Hoja 2017, P5.E (forma simplificada) | `(A+B)' + (B+C)' + (A+C)'` → QM | A'B' + B'C' + A'C' | ídem | DL-2 mínima | coincide |
| `W17-P5-F` | Hoja 2017, P5.F (forma simplificada) | `((A + C)*B)'` → QM | A'C' + B' | ídem | DL-2 mínima | coincide |
| `W17-P6-A` | Hoja 2017, P6.A | `A' + B'C' + ABC'` → QM | A' + C' | ídem | DL-2 mínima | coincide |
| `W17-P6-B` | Hoja 2017, P6.B y Tut. 5 P2.C | QM sobre las 256 funciones de 3 variables | 4 términos | máximo 4 | DL-2 enumeración | coincide |
| `W17-P7-A` | Hoja 2017, P7.A (minoría) | tabla de la definición → QM | A'B' + A'C' + B'C' | ídem | DL-2 mínima | coincide |
| `W17-P7-B` | Hoja 2017, P7.B | cofactor C = 1 de la minoría | NOR(A, B) | (A + B)' | cofactor | coincide |
| `W17-P8-A` | Hoja 2017, P8.A | esquema (MUX; B·C' y B ⊕ C) → tabla | 0,0,1,0,0,1,1,0 | Σm(2,5,6) | tabla | coincide |
| `W17-P8-B` | Hoja 2017, P8.B | tabla oficial → QM | AB'C + BC' | ídem | DL-2 mínima | coincide |
| `W17-P8-C-1` | Hoja 2017, P8.C | cofactor A = 1, B = 1 | C' | C' | cofactor | coincide |
| `W17-P8-C-2` | Hoja 2017, P8.C | cofactor B = 0 | A·C | AC | cofactor | coincide |
| `W17-P9-A` | Hoja 2017, P9.A (B_OUT) | tabla → QM | X'·B_IN + Y·B_IN + X'·Y | ídem | DL-2 mínima | coincide |
| `W17-P9-B-OR` | Hoja 2017, P9.B | cofactor X = 0 de B_OUT | OR(Y, B_IN) | Y + B_IN | cofactor | coincide |
| `W17-P9-B-AND` | Hoja 2017, P9.B | cofactor X = 1 de B_OUT | AND(Y, B_IN) | Y·B_IN | cofactor | coincide |
| `W17-P9-B-NOT` | Hoja 2017, P9.B | cofactor X = 0, Y = 1 de D | NOT(B_IN) | B_IN' | cofactor | coincide |
| `W17-P10-A` | Hoja 2017, P10.A | `A'C' + AB' + B'C'` → tabla | 4 unos | 4 | tabla | coincide |
| `W17-P10-B` | Hoja 2017, P10.B | ídem → QM | A'C' + AB' | ídem | DL-2 mínima | coincide |
| `W17-P10-C` | Hoja 2017, P10.C | cofactor B = 1 de G | G(A,1,C) = NAND(A, C) | A'C' = NOR(A, C) | cofactor | discrepa |
| `V17-KMAP` | Vídeo 04-02-08-04 | SOP del enunciado → QM | BC + AB' + B'C' y BC + AC + B'C' | exactamente esas dos | DL-2 mínima | coincide |
| `T05-P2D` | Tut. 5, P2.D (y hoja 2017 P10.D) | QM sobre todas las funciones de 1 a 4 variables | «True»: nunca más de 2^(N-1) términos | máximo 1, 2, 4, 8 | DL-2 enumeración | coincide |
| `T05-P2E` | Tut. 5, P2.E | `sintetizar(objetivo="nand")` de las 16 funciones de 2 entradas | «Yes»: 5 NAND bastan | máximo 5 NAND | DL-2 enumeración | coincide |

| `T04-P2B` | Tut. 4, P2.B | XOR → `a_multiplexor` (selección A, B) | C0..C3 = 0, 1, 1, 0 | 0, 1, 1, 0 | DL-2 multiplexor | coincide |
| `T04-P2C` | Tut. 4, P2.C | las 16 funciones de A, B → `a_multiplexor` | «Yes»: cualquiera, con constantes | las 16 con entradas constantes | DL-2 enumeración | coincide |
| `W17-P9-C` | Hoja 2017, P9.C | tabla de B_OUT → `a_multiplexor` (selección X, Y) | B_IN, 1, 0, B_IN | B, 1, 0, B | DL-2 multiplexor | coincide |
| `T05-P1C-MUX` | Tut. 5, P1.C | tabla de P1 → `a_multiplexor` (selección A, B) | C', C, 1, C | C', C, 1, C | DL-2 multiplexor | coincide |
| `T05-P5A` | Tut. 5, P5.A (PLA) | términos oficiales A + A'·B·C → QM | A + B·C | A + BC | DL-2 mínima | coincide |
| `T05-P6B` | Tut. 5, P6.B (ROM) | ROM leída del dibujo (lectura nuestra) → `sop_canonica` | 5 minitérminos | los mismos | canónica | coincide |
| `T05-P6D` | Tut. 5, P6.D | Z oficial → QM | B + AC: quedan 2 líneas de palabra | B + AC, 2 términos | DL-2 mínima | coincide |
| `T04-P2D-a-DL4` | Tut. 4, P2.D (a) | `NAND(NAND(A', B), AND(B, C'))` frente a la respuesta oficial → `equivalencia` | equivalentes: A'*B + B' + C | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T04-P2D-b-DL4` | Tut. 4, P2.D (b) | `NAND(NAND(A', C), NAND(B', C))` frente a la respuesta oficial → `equivalencia` | equivalentes: A'*C + B'*C | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T04-P2D-c-DL4` | Tut. 4, P2.D (c) | `OR(NAND(A', C)', NAND(B, C')')` frente a la respuesta oficial → `equivalencia` | equivalentes: A'*C + B*C' | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T04-P2D-d-DL4` | Tut. 4, P2.D (d) | `OR(AND(A', B), AND(A, C', D), AND(A, B', C))` frente a la respuesta oficial → `equivalencia` | equivalentes: A'*B + A*C'*D + A*B'*C | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T04-P2D-e-DL4` | Tut. 4, P2.D (e) | `OR(AND(A', D'), OR(AND(B, C), AND(D', B)))` frente a la respuesta oficial → `equivalencia` | equivalentes: A'*D' + B*C + B*D' | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T04-P4D-DL4` | Tut. 4, P4.D (tabla oficial A B | OUT = 1,0,1,0) | tabla oficial 1010 frente a la respuesta oficial → `equivalencia` | equivalentes: B' | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T03-P2B-DL4` | Tut. 3, P2.B (desconexión PARALLEL(SERIES(A,D),SERIES(B,C))) | `NOT(OR(AND(A, D), AND(B, C)))` frente a la respuesta oficial → `equivalencia` | equivalentes: A'*B' + A'*C' + B'*D' + C'*D' | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T03-P2B-POS-DL4` | Tut. 3, P2.B (forma producto) | `NOT(OR(AND(A, D), AND(B, C)))` frente a la respuesta oficial → `equivalencia` | equivalentes: (A' + D')*(B' + C') | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T03-P3A-DL4` | Tut. 3, P3.A (desconexión SERIES(A,B) en paralelo con C) | `NOT(OR(AND(A, B), C))` frente a la respuesta oficial → `equivalencia` | equivalentes: A'*C' + B'*C' | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T03-P6B-DL4` | Tut. 3, P6.B (tabla oficial Y = 0,1,1,0) | tabla oficial 0110 frente a la respuesta oficial → `equivalencia` | equivalentes: A*B' + A'*B | equivalentes por tabla, BDD y SAT | DL-4 equivalencia | coincide |
| `T04-P6A-DL3` | Tut. 4, P6.A, circuito X | esquema dibujado con entradas de bus A[2:1], B[2:1], separadores, etiqueta `p8`, unión y salida de bus P[8:1] → aplanado + F8-Q | tabla oficial de 16 filas (P8 P4 P2 P1) | 16/16 filas iguales | DL-3 esquema dibujado | coincide |
| `T04-P1A-DL3` | Tut. 4, P1.A | `NAND(NOR(NOR(A,B'),AND(A,B)),OR(A,B))` dibujado con etiquetas de red `a`, `b` y salida explícita → aplanado + F8-Q | tabla oficial F = 1,1,0,1 | 4/4 filas iguales | DL-3 esquema dibujado | coincide |
| `T05-P1C-DL3` | Tut. 5, P1.C (MUX 4:1, selección A,B; datos C', C, 1, C) | MUX en puertas con una constante 1 y salida explícita → aplanado + F8-Q | tabla oficial 1,0,0,1,1,1,0,1 | 8/8 filas iguales | DL-3 esquema dibujado | coincide |
| `T01-P4A` | Tut. 1, P4.A | valores distintos en 32 bits | 2^32 | 2^32 = 4294967296 | DL-6 calculadora | coincide |
| `T01-P4B-CERO` | Tut. 1, P4.B (cero) | 0 en C2 de 32 bits | 0000…0000 | 32 ceros | DL-6 calculadora | coincide |
| `T01-P4B-MAX` | Tut. 1, P4.B (máximo) | 2^31 − 1 en C2 de 32 bits y rango | 0111…1111 = 2^31 − 1 | igual | DL-6 calculadora | coincide |
| `T01-P4B-MIN` | Tut. 1, P4.B (mínimo) | −2^31 en C2 de 32 bits y rango | 1000…0000 = −2^31 | igual | DL-6 calculadora | coincide |
| `T01-P4C-37` | Tut. 1, P4.C | 37 en C2 de 32 bits, hex | 00000025 | 00000025 | DL-6 calculadora | coincide |
| `T01-P4C-32768` | Tut. 1, P4.C | −32768 en C2 de 32 bits, hex | FFFF8000 | FFFF8000 | DL-6 calculadora | coincide |
| `T01-P4C-BIN` | Tut. 1, P4.C | 1101 1110 … 1111₂ a base 16 | DEADBEEF | DEADBEEF | DL-6 calculadora | coincide |
| `T01-P4D-1` | Tut. 1, P4.D | 13 + 10 en C2 de 6 bits | 010111 = 23 | 010111 = 23 | DL-6 calculadora | coincide |
| `T01-P4D-2` | Tut. 1, P4.D | 15 − 18 en C2 de 6 bits | −18 = 101110; 111101 = −3 | igual | DL-6 calculadora | coincide |
| `T01-P4D-3` | Tut. 1, P4.D | 27 − 6 en C2 de 6 bits | −6 = 111010; 010101 = 21 | igual | DL-6 calculadora | coincide |
| `T01-P4D-4` | Tut. 1, P4.D | −6 − 15 en C2 de 6 bits | −15 = 110001; 101011 = −21 | igual | DL-6 calculadora | coincide |
| `T01-P4D-5` | Tut. 1, P4.D | 21 + (−21) en C2 de 6 bits | −21 = 101011; 000000 | igual | DL-6 calculadora | coincide |
| `T01-P4D-6` | Tut. 1, P4.D | 31 + 12 en C2 de 6 bits | 101011, desbordamiento | 101011, V = 1 | DL-6 calculadora | coincide |
| `T01-P5A` | Tut. 1, P5.A | paridad par de 4 cadenas | errores en 1 y 3 | errores en 1 y 3 | DL-6 calculadora | coincide |
| `T01-P5B-1` | Tut. 1, P5.B (1) | bloque 1011/0110/0011/011 | error simple: 0011/0110/0011/011 | igual | DL-6 calculadora | coincide |
| `T01-P5B-2` | Tut. 1, P5.B (2) | bloque 1100/0000/0101/100 | sin errores | sin errores | DL-6 calculadora | coincide |
| `T01-P5B-3` | Tut. 1, P5.B (3) | bloque 000/111/10 | error simple: 000/101/10 | igual | DL-6 calculadora | coincide |
| `T01-P5B-4` | Tut. 1, P5.B (4) | bloque 0111/1001/0110/100 | error en un bit de paridad: 0110/1001/0110/100 | error en la paridad de la fila 0, igual | DL-6 calculadora | coincide |
| `T01-P5D` | Tut. 1, P5.D | distancia mínima del código 2-de-5 (tabla del enunciado) | 2 | 2 | DL-6 calculadora | coincide |
| `T01-P6B` | Tut. 1, P6.B | fallan p0, p2, p3 (Hamming de 16 datos) | índice 13 | 13 | DL-6 calculadora | coincide |
| `W17-L01-2A` | Hoja L01 2017, 2.A | −21 en C2 de 6 bits | 101011 | 101011 | DL-6 calculadora | coincide |
| `W17-L01-2B` | Hoja L01 2017, 2.B | −51 en C2 de 8 bits, hex | 0xCD | CD | DL-6 calculadora | coincide |
| `W17-L01-2C` | Hoja L01 2017, 2.C | 0xD6 en C2 de 8 bits | −42 | −42 | DL-6 calculadora | coincide |
| `W17-L01-2D` | Hoja L01 2017, 2.D | bits en C2 para 172 | 9 | 9 | DL-6 calculadora | coincide |
| `W17-L01-2E` | Hoja L01 2017, 2.E | 0xB3 + 0x47 en 8 bits | 0xFA (cabe) | FA, V = 0 | DL-6 calculadora | coincide |
| `W17-L01-2F` | Hoja L01 2017, 2.F | 0xB3 + 0xB1 en 8 bits | NO (desbordamiento) | V = 1 | DL-6 calculadora | coincide |
| `W17-L01-2G` | Hoja L01 2017, 2.G | 0xBB − 8 en C2 de 8 bits | −77 | −77 | DL-6 calculadora | coincide |
| `W17-L01-2H` | Hoja L01 2017, 2.H | mínimo de C2 de 8 bits | −128 | −128 | DL-6 calculadora | coincide |
| `W17-L01-2I-1` | Hoja L01 2017, 2.I | 0xF0 + 0x34 en un sumador de 8 bits | 0x24 | 24 | DL-6 calculadora | coincide |
| `W17-L01-2I-2` | Hoja L01 2017, 2.I | 0xF0 + 0x80 en un sumador de 8 bits | 0x70 | 70 | DL-6 calculadora | coincide |
| `W17-L01-2J` | Hoja L01 2017, 2.J | rango de C2 de 5 bits | −16 a 15 | (−16, 15) | DL-6 calculadora | coincide |
| `W17-L01-2K` | Hoja L01 2017, 2.K | 10101 − 00011 en C2 de 5 bits | −14 | −14 | DL-6 calculadora | coincide |
| `W17-L01-4A` | Hoja L01 2017, 4.A | código {000, 011, 101, 110} | HD 2: detecta 1, corrige 0 | (2, 1, 0) | DL-6 calculadora | coincide |
| `W17-L01-4B` | Hoja L01 2017, 4.B | código {00000, 11001, 10111, 01011}: error simple no corregible | 11011 o 01001 | ambas en la lista de ambiguas | DL-6 calculadora | coincide |
| `W17-L01-4C` | Hoja L01 2017, 4.C | código {11111, 01101, 00000} | detecta 1, corrige 0 | (2, 1, 0) | DL-6 calculadora | coincide |
| `W17-L01-4D` | Hoja L01 2017, 4.D | código de 4 palabras de 7 bits | HD 4: corrige 1 | (4, 3, 1) | DL-6 calculadora | coincide |
| `W17-L01-4E` | Hoja L01 2017, 4.E | código {00000, 11100, 11011, 10111} | no corrige (NO) | corrige 0 | DL-6 calculadora | coincide |
| `W17-L01-4F` | Hoja L01 2017, 4.F | HD(010010, 110101) y capacidad | HD 4, detecta 3, corrige 1 | igual | DL-6 calculadora | coincide |
| `W17-L01-4G` | Hoja L01 2017, 4.G | distancia mínima del código 3×3 con paridad impar y global (512 palabras) | 4 | 4 | DL-6 calculadora | coincide |
| `W17-L01-4H` | Hoja L01 2017, 4.H | bloque recibido 1011/0111/1101/1111 (impar) | sin errores | sin errores | DL-6 calculadora | coincide |
| `W17-L01-4I` | Hoja L01 2017, 4.I | bloque recibido 1011/1101/0111/1011 (impar) | P_x1 mal | paridad de la columna 1 | DL-6 calculadora | coincide |
| `W17-L01-4J` | Hoja L01 2017, 4.J | bloque recibido 0101/0010/1101/1100 (impar) | D00 mal | dato (0, 0) | DL-6 calculadora | coincide |
| `W17-L01-4K` | Hoja L01 2017, 4.K | bloque recibido 0100/1011/0111/0111 (impar) | P_xx mal | esquina | DL-6 calculadora | coincide |
| `UW351-S3-I1A` | CSE 351 sec. 3 (20au/22au), 1 | 001001 + 110110 en 6 bits C2 | 111111, sin desbordamiento | 111111, V = 0 | DL-6 calculadora | coincide |
| `UW351-S3-I1B` | CSE 351 sec. 3, 1 | 110001 + 111011 | (1)101100, sin desbordamiento | 101100, V = 0 | DL-6 calculadora | coincide |
| `UW351-S3-I1C` | CSE 351 sec. 3, 1 | 011001 + 001100 | 100101, desbordamiento | 100101, V = 1 | DL-6 calculadora | coincide |
| `UW351-S3-I1D` | CSE 351 sec. 3, 1 | 101111 + 011111 | (1)001110, sin desbordamiento | 001110, V = 0 | DL-6 calculadora | coincide |
| `UW351-S3-I2` | CSE 351 sec. 3, 2 | mayor c de 8 bits con c + 0x80 sin desbordamiento con ni sin signo | 0x7F | 0x7F | DL-6 calculadora (búsqueda) | coincide |
| `UW351-S3-I3` | CSE 351 sec. 3, 3 | menor c con c + 0x71 que desborda con signo y no sin signo | 0xF | 0xF | DL-6 calculadora (búsqueda) | coincide |
| `UW351-S3-F1` | CSE 351 sec. 3, FP 1 | sesgo con 4 bits de exponente | 7 | 7 (`e4m3`) | DL-6 calculadora | coincide |
| `UW351-S3-F2` | CSE 351 sec. 3, FP 2 | campo E de los exponentes 1, 0, −1 con 4 y 8 bits | 1000/0111/0110 y 10000000/01111111/01111110 | iguales | DL-6 calculadora | coincide |
| `UW351-S3-F3` | CSE 351 sec. 3, FP 3.a | 3145728.125 en single | 0 10010100 100…0 | 0x4A400000 (redondea el 2^−3) | DL-6 calculadora | coincide |
| `UW351-S3-F4A` | CSE 351 sec. 3, FP 4 | 0x80000000 | −0 | −0 | DL-6 calculadora | coincide |
| `UW351-S3-F4B` | CSE 351 sec. 3, FP 4 | 0xFF94BEEF | NaN | NaN (señalizador) | DL-6 calculadora | coincide |
| `UW351-S3-F4C` | CSE 351 sec. 3, FP 4 | 0x41180000 | +9.5 | 9.5 | DL-6 calculadora | coincide |
| `UW351-S3-F5E` | CSE 351 sec. 3, FP 5.E (Summer 2018 MT) | 0b10101000 en el formato 1/3/4 | −0.75 | −0.75 (`e3m4`) | DL-6 calculadora | coincide |
| `UW351-S3-F5F` | CSE 351 sec. 3, FP 5.F | real más negativo en 1/3/4 | 0b11101111 | 11101111 (−15.5) | DL-6 calculadora | coincide |
| `UW351-S3-F5G` | CSE 351 sec. 3, FP 5.G | −88 en 1/3/4 | desbordamiento | bandera overflow (→ −∞) | DL-6 calculadora | coincide |
| `UW351-S3-F6-ASOC` | CSE 351 sec. 3, FP 6 | (2 + 2^50) − 2^50 frente a 2 + (2^50 − 2^50) en single | 0 y 2 | 0 y 2 | DL-6 calculadora | coincide |
| `UW351-S3-F6-DIST` | CSE 351 sec. 3, FP 6 | 100 × (0.1 + 0.2) frente a 100 × 0.1 + 100 × 0.2 | distintos | 30.0000019… y 30 | DL-6 calculadora | coincide |
| `UW351-S3-F6-CUM` | CSE 351 sec. 3, FP 6 | 2^25 + 1 + 1 + 1 + 1 frente a 2^25 + 4 | distintos (el primero se queda en 2^25) | 33554432 y 33554436 | DL-6 calculadora | coincide |
| `HH2E-5-29A` | Harris & Harris, *DDCA* 2.ª ed., soluciones impares, ej. 5.29(a) | −1101.1001₂ en single → `ieee754.codificar` (real en binario con subíndice, lectura nueva) | 0xC1590000 | 0xC1590000 | DL-6 calculadora | coincide |
| `HH2E-5-29B` | ídem, 5.29(b) | 101010.0101₂ en single | 0x42294000 | 0x42294000 | DL-6 calculadora | coincide |
| `HH2E-5-29C` | ídem, 5.29(c) | −10001.00101₂ en single | 0xC1894000 | 0xC1894000 | DL-6 calculadora | coincide |
| `HH2E-5-35A` | ídem, 5.35(a) | 0xC0D20004 + 0x72407020 en single → `ieee754.operacion` (el primero desaparece al alinear) | 0x72407020 | 0x72407020 | DL-6 calculadora | coincide |
| `HH2E-5-35B` | ídem, 5.35(b) | 0xC0D20004 + 0x40DC0004 (cancelación) | 0x3EA00000 | 0x3EA00000 | DL-6 calculadora | coincide |
| `HH2E-5-35C` | ídem, 5.35(c) | (0x5FBE4000 + 0x3FF80000) + 0xDFDE4000, en dos operaciones como en la solución | 0xDE800000 (el segundo sumando no cuenta) | 0xDE800000 | DL-6 calculadora | coincide |
| `HH2E-5-7` | Harris & Harris, *DDCA* 2.ª ed., soluciones impares, ej. 5.7 | codificador de prioridad de 8 entradas → `msi.prioridad(3)` (puertas, simulado), las 256 entradas | módulo `priorityckt` de la solución (z = índice del 1 de más peso; 0 si no hay ninguno) | iguales en las 256 | DL-9 MSI | coincide |
| `HH2E-5-9` | ídem, ej. 5.9 | ALU de 32 bits de la fig. 5.15 (F2 invierte B, F1:0 = AND, OR, suma, S31) → `msi.alu(32, slt="bit_signo")`, Y | módulo `alu32` de la solución | iguales en 17 248 vectores (16 000 aleatorios con semilla 55, 1152 de frontera y 96 cerca del desbordamiento, repartidos entre los 8 F) | DL-9 MSI | coincide |
| `HH2E-5-11` | ídem, ej. 5.11 | la misma ALU con Zero y Overflow → `msi.alu(32, slt="bit_signo")`, Z y V | `alu32` de la solución (Zero = Y == 0; Overflow con F2:1 = 01 o 11) | iguales en los mismos vectores | DL-9 MSI | coincide |
| `HH2E-5-13` | ídem, ej. 5.13 | desplazamiento fijo de 2 a la izquierda en 32 bits → `msi.desplazador(5, "logico")` con S = 2 | `assign y = {a[29:0], 2'b0}` | iguales en 5012 palabras (5000 aleatorias con semilla 513 y 12 de frontera) | DL-9 MSI | coincide |
| `HH2E-5-15` | ídem, ej. 5.15 | desplazador a la izquierda de 8 bits (24 MUX 2:1) → `msi.desplazador(3, "logico", "izquierda")` | fig. 5.4 de la solución, etapa a etapa | iguales en las 2048 combinaciones | DL-9 MSI | coincide |
| `HH2E-5-1A` | Harris & Harris, *DDCA* 2.ª ed., soluciones impares, ej. 5.1(a) | sumador de rizado de 64 bits, t_FA = 450 ps → `msi_retardos.sta(red_rizado(64))` | 28.8 ns | 28 800 ps | DL-9 retardos | coincide |
| `HH2E-5-1B` | ídem, 5.1(b) | anticipación de acarreo de 64 bits en bloques de 4, puerta de 2 entradas 150 ps, t_FA 450 ps → ec. 5.6 del libro (`formula_cla`) con sus magnitudes en puertas (`en_puertas`) | 7.35 ns | 7350 ps | DL-9 retardos | coincide |
| `HH2E-5-1B-NOTA` | ídem, 5.1(b), nota de la solución | la misma red, analizada camino a camino (`sta(red_cla_bloques(64, 4))`) | «the actual delay is only 7.2 ns because the first AND_OR gate only has a 150 ps delay» | 7200 ps | DL-9 retardos | coincide |
| `HH2E-5-1C` | ídem, 5.1(c) | sumador de prefijos de 64 bits (puertas de 150 ps) → `sta(red_prefijo(64))` | 2.1 ns | 2100 ps | DL-9 retardos | coincide |
| `HH2E-5-19` | ídem, 5.19 | divisor en matriz de N bits en función de t_FA y t_MUX → `por_etapas(red_fila_divisor(N), N)` (modelo fila a fila, como razona la solución) | tpd_DIV4 = 16 tFA + 4 tMUX; tpd_DIVN = N² tFA + N tMUX | 16 t_FA + 4 t_MUX; N² y N para N = 1 … 16 | DL-9 retardos | coincide |
| `HH2E-5-19-EXACTO` | ídem, 5.19 | la misma pregunta por el camino exacto de la red completa (`sta(red_divisor(4))`) | 16 tFA + 4 tMUX | 13 t_FA + 4 t_MUX: en cada fila salvo la primera, la celda del bit 0 recibe un bit del dividendo que está desde el principio, así que el préstamo empieza antes; la cifra de la solución es la cota por filas | DL-9 retardos | discrepa |
| `HH2E-5-5` | ídem, ej. 5.5 | sumador de prefijos de 16 bits → las celdas negras de `msi_retardos.red_prefijo(16)` por filas (`celdas_prefijo`, leídas de la red) | la figura de la solución, fila a fila (14:13 … 0:−1; 14:11 … 1:−1; 14:7 … 3:−1; 14:−1 … 7:−1) | las mismas 32 celdas en las mismas 4 filas | DL-9 retardos | coincide |
| `HH2E-5-41A` | ídem, ej. 5.41(a) | sumador de prefijos de 32 bits → `celdas_prefijo(32)` | la figura de la solución, filas 1 a 5 (80 celdas) | las mismas | DL-9 retardos | coincide |
| `HH2E-5-41C` | ídem, ej. 5.41(c) | el mismo sumador con puertas de 2 entradas de 100 ps → `sta(red_prefijo(32))` | t_PA = 1.2 ns | 1200 ps | DL-9 retardos | coincide |
| `HH2E-5-21` | ídem, ej. 5.21 | extensión de signo de 4 a 8 bits → `msi.extension(4, 8)`, las 16 entradas | `assign y = { {4{a[3]}}, a};` | iguales en las 16 | DL-9 MSI | coincide |
| `HH2E-5-47` | ídem, ej. 5.47 | registro de exploración de 4 bits → `msi.registro_scan(4)` simulado ciclo a ciclo (`simular_ciclos`) | módulo `scanflop4` de la solución (TEST carga D; si no, desplaza con SIN; SOUT = q[3]) | iguales en 3000 ciclos (semilla 547) | DL-9 MSI | coincide |
| `HH2E-5-41B` | ídem, ej. 5.41(b) | sumador de prefijos de 32 bits → `msi.sumador_prefijo(32)` (puertas, simulado) | el SystemVerilog estructural de la solución (`pandg`, cinco filas de `blackbox`, la suma), transcrito línea a línea | iguales en 3000 vectores (semilla 541) y todas las parejas de valores frontera con C_in 0 y 1 | DL-9 MSI | coincide |
| `HH2E-5-41D` | ídem, ej. 5.41(d) | el mismo sumador con registros entre cada fila → `msi_retardos.ciclo_segmentado(red_prefijo(32), etapas_prefijo(32), 80, t_puerta=100)` | «each cycle is 280 ps and the design can run at 3.57 GHz» | 280 ps; 3.5714… GHz (tolerancia ±0,005 GHz: media unidad de la última cifra impresa) | DL-9 retardos | coincide |
| `HH2E-5-23` | ídem, ej. 5.23 | división en coma fija 111001.000 / 1100 → `msi.dividir_fijo` (divisor de puertas de 9 bits); los operandos salen de la cuenta resuelta, el enunciado no está en el PDF | 100.110, resto 0 | 100.110, resto 0.000 | DL-9 MSI | coincide |
| `HH2E-5-43` | ídem, ej. 5.43 | contador ascendente/descendente de N bits → `msi.contador(N)`, N = 1 … 8, 400 ciclos cada uno (semillas 544 … 551) | fig. 5.7 de la solución: mux 1 = tierra, 0 = VDD, selección UP; Q + mux con C_in a VDD; registro con puesta a 0 (tomada síncrona) | con UP = 1 iguales; con UP = 0 la figura suma (2^N − 1) + 1 y se queda quieta, el motor baja (Q − 1) | DL-9 MSI | discrepa |
| `HH2E-5-45` | ídem, ej. 5.45 | contador de 32 bits que suma 4 o carga D → `msi.contador_carga(32, 4)` simulado ciclo a ciclo | fig. 5.8 de la solución: Q + 4, mux con PCSrc (1 = D), registro con puesta a 0 (tomada síncrona) | iguales en 3000 ciclos (semilla 545, con valores de D cerca del desbordamiento) | DL-9 MSI | coincide |
| `HH2E-5-51X` | ídem, ej. 5.51 (enunciado de listados de terceros, §nota) | X = AB + BC̄D + ĀB̄ en una ROM de 16 × 3 → `msi.rom_de_funciones` (analizador del laboratorio), puntos leídos simulando la ROM | figura de la solución: puntos de X en 0000–0011, 0101, 1100–1111 | los mismos 9 | DL-9 MSI | coincide |
| `HH2E-5-51Z` | ídem | Z = A + B + C + D | puntos de Z en 0001–1111 | los mismos 15 | DL-9 MSI | coincide |
| `HH2E-5-53A` | ídem, ej. 5.53(a) (enunciado de listados de terceros) | ROM para un sumador/restador de 16 bits → `msi.tamano_rom(sumador_restador(16))` | 2^33 × 17 | 2^33 × 18: el del motor saca también V | DL-9 MSI | discrepa |
| `HH2E-5-53B` | ídem, 5.53(b) | multiplicador de 8 × 8 → `tamano_rom(multiplicador(8))` | 2^16 × 16 | 2^16 × 16 | DL-9 MSI | coincide |
| `HH2E-5-53C` | ídem, 5.53(c) | codificador de prioridad de 16 bits → `tamano_rom(prioridad(4))` | 2^16 × 4 | 2^16 × 5: el del motor saca también V | DL-9 MSI | discrepa |
| `BLIF-1-SIMPLE` | BLIF (2005), §1, ejemplo de `.model simple` y del modelo sin nombre con `\` | los dos textos → `blif_a_diseno` → `equivalencia_de_circuitos` | «describe the same circuit» | equivalentes (miter) | DL-10 BLIF | coincide |
| `BLIF-2-SOP` | ídem, §2, puerta de muestra `.names v3 v6 j u78 v13.15` | texto → `blif_a_diseno` → `evaluar` (16 combinaciones) | v13.15 = (v3 u78') + (v6 u78) + (v3' j u78) | la misma función | DL-10 BLIF | coincide |
| `BLIF-2-CERO` | ídem, §2, `.names j` | texto → `blif_a_diseno` | j = 0 | 0 | DL-10 BLIF | coincide |
| `BLIF-2-UNO` | ídem, §2, `.names j` / `1` | texto → `blif_a_diseno` | j = 1 | 1 | DL-10 BLIF | coincide |
| `BLIF-3-EXDC` | ídem, §3, `.exdc` con `.subckt` | texto → `blif_a_diseno` (función) y `leer_blif` (indiferentes) | j = x * y; external d.c. for j = x | j = xy; exdc de j = x | DL-10 BLIF | coincide |
| `BLIF-4-FF` | ídem, §4, `.latch d q re c 0` con `.clock c` | texto → `blif_a_diseno` | «a clocked flip-flop», flanco de subida, inicial 0 | DFF ascendente, Q₀ = 0, D = d, CLK = c | DL-10 BLIF | coincide |
| `CSUN222-Q3-P1` | CSUN COMP 222 Quiz 3, 1 | dato 0x57 en Hamming (12,8) | 0x536 | 0x536 | DL-6 calculadora | coincide |
| `CSUN222-Q3-P2` | CSUN COMP 222 Quiz 3, 2 | dato 0xAB | 0xA5F | 0xA5F | DL-6 calculadora | coincide |
| `CSUN222-Q3-P3` | CSUN COMP 222 Quiz 3, 3 | palabra 0x7C1 | error en el bit 6; dato corregido 0x7C | síndrome 6; 0x7C | DL-6 calculadora | coincide |
| `CSUN222-Q3-P4` | CSUN COMP 222 Quiz 3, 4 | palabra 0x9DD | error en el bit 9; dato corregido 0x8B | síndrome 9; 0x8B | DL-6 calculadora | coincide |
| `CSUN222-BOOTH-3X7` | CSUN COMP 222, hoja de Booth, ej. 1 | 3 × 7 en 4 bits | 4 filas A/Q/Q₋₁; 00010101 = 21 | mismas filas; 21 | DL-6 calculadora | coincide |
| `CSUN222-BOOTH-3XM7` | CSUN COMP 222, hoja de Booth, ej. 2 | 3 × −7 en 4 bits | 4 filas; 11101011 = −21 | mismas filas; −21 | DL-6 calculadora | coincide |
| `W552-HW5-P1A` | UW-Madison 552 HW5, 1.a | 41 × −101 Booth en 8 bits | 8 filas; 1110111111010011 = −4141 | mismas filas; −4141 | DL-6 calculadora | coincide |
| `W552-HW5-P1B` | UW-Madison 552 HW5, 1.b | el mismo con Booth modificado | ternas 110, 101, 011, 100 (−M, −M, +2M, −2M); −4141 | cifras −1, −1, +2, −2; mismos bits | DL-6 calculadora | coincide |
| `W552-HW5-P2A` | UW-Madison 552 HW5, 2.a | 181 ÷ 10 restauradora | cociente 18, resto 1 | 18, 1 | DL-6 calculadora | coincide |
| `W552-HW5-P2B` | UW-Madison 552 HW5, 2.b | 181 ÷ 10 no restauradora | cociente 18, resto 1 | 18, 1 | DL-6 calculadora | coincide |
| `PITT0447-E2-Q2` | Pitt CS 0447 examen 2 (2011), 2 | 17 × 3 Booth en 6 bits | 6 filas; 000000110011 | mismas filas; 51 | DL-6 calculadora | coincide |
| `PITT0447-E2-Q4` | Pitt CS 0447 examen 2, 4 | 17 ÷ 3 restauradora en 5 bits | 5, resto 2 | 5, 2 | DL-6 calculadora | coincide |
| `PITT0447-E2-Q6` | Pitt CS 0447 examen 2, 6 | negar 5, 10, −15 en C1 de 5 bits | 11010, 10101, 01111 | iguales | DL-6 calculadora | coincide |
| `PITT0447-E2-Q7` | Pitt CS 0447 examen 2, 7 | negar 11, 15, −13 en C2 de 5 bits | 10101, 10001, 01101 | iguales | DL-6 calculadora | coincide |
| `PITT0447-E2-Q8` | Pitt CS 0447 examen 2, 8 | recodificación de Booth de −19, 27, 62 (8 bits) | 00-110-11-1, 0010-110-1, 010000-10 | iguales | DL-6 calculadora | coincide |
| `MTSU3080-Q8-1` | MTSU CSCI 3080 Quiz 8, 1 | Gray reflejado de 4 bits | 0000 … 1000 (16 palabras) | igual | DL-6 calculadora | coincide |
| `MTSU3080-Q8-2` | MTSU Quiz 8, 2 | Gray 10011010 a binario | 11101100 | 11101100 | DL-6 calculadora | coincide |
| `MTSU3080-Q8-3` | MTSU Quiz 8, 3 | binario 10011010 a Gray | 11010111 | 11010111 | DL-6 calculadora | coincide |
| `MTSU3080-Q8-4` | MTSU Quiz 8, 4.2–4.6 | recibido 0101101 (Hamming 7,4) | posición 4; 0100101; mensaje 0101 = 5 | síndrome 4; 0100101; 0101 | DL-6 calculadora | coincide |
| `MTSU3080-Q8-5` | MTSU Quiz 8, 5 | −15 en C2 de 8 bits | 11110001 | 11110001 | DL-6 calculadora | coincide |
| `MTSU3080-Q8-6` | MTSU Quiz 8, 6 | 11110001 (C2) a decimal | −15 | −15 | DL-6 calculadora | coincide |
| `MTSU3080-Q8-7` | MTSU Quiz 8, 7 | 4 en binario, BCD, Gray, exceso 3 y Hamming (7 bits) | 0100, 0100, 0110, 0111, 1001100 | iguales | DL-6 calculadora | coincide |
| `MTSU3080-Q8-8` | MTSU Quiz 8, 8.1–8.3 | 7 en código 2421 y su complemento | 1101; 0010 = 2 | 1101; el 2 es 0010 | DL-6 calculadora | coincide |
| `TUM-T5-1B` | TUM INHN0012 tut. 5, 1.b | CRC de 10101100 con x³ + 1 | 10101100000 : 1001 = 10111011 resto 011 | CRC 011; cociente 10111011, resto 011 | DL-6 calculadora | coincide |
| `TUM-T5-1C` | TUM tut. 5, 1.c | trama transmitida | 10101100 011 | 10101100011 | DL-6 calculadora | coincide |
| `TUM-T5-1E` | TUM tut. 5, 1.e | recibida 10001100011 | resto 100 (error detectado) | 100 | DL-6 calculadora | coincide |
| `TUM-T5-1F` | TUM tut. 5, 1.f | patrón de error 10010000000 | múltiplo del generador: no se detecta | resto 0 | DL-6 calculadora | coincide |
| `TUM-T5-1G` | TUM tut. 5, 1.g | errores 00001000000 y 00000001000 | el mismo resto, 001 | 001 y 001 | DL-6 calculadora | coincide |
| `KFUPM540-Q3-B` | KFUPM COE-540 quiz 3, b | T(X) = 11010111110010 ÷ 10011 | cociente 1100001110, resto 0 | iguales | DL-6 calculadora | coincide |
| `KFUPM540-Q3-D` | KFUPM COE-540 quiz 3, d | recibida 11110111110110 ÷ 10011 | cociente 1110010100, resto 1010 | iguales | DL-6 calculadora | coincide |
| `OAK5736-HW1-P3A` | Oakland ECE-5736 HW1, 3.a | [−128.87, 127.12], resolución ≤ 0.0015 | [19 10] | [19 10] | DL-6 calculadora | coincide |
| `OAK5736-HW1-P3B` | Oakland HW1, 3.b | [−255.12, 256.91], resolución ≤ 0.0025 | [19 9] | [19 9] | DL-6 calculadora | coincide |
| `OAK5736-HW1-P3C` | Oakland HW1, 3.c | −128.1875, −78.1255, −34.625, 207.3125 (formato de la solución) | 101111111.1101, 10110001.111, 1011101.011, 011001111.0101 | iguales | DL-6 calculadora | coincide |
| `OAK5736-HW1-P4A` | Oakland HW1, 4.a | [12 9], [16 11], [24 15] | rangos [−4, 3.998046875], [−16, 15.99951171], [−256, 255.999969]; resoluciones 2^−9, 2^−11, 2^−15 | iguales (tolerancia: última cifra impresa) | DL-6 calculadora | coincide |
| `OAK5736-HW1-P4B` | Oakland HW1, 4.b | coma flotante con E = 8, 10, 15 y p = 6, 13, 32 | mín., máx., rango de e y del significando | iguales (exactos para E = 15) | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-S1` | Oakland HW1, 5 | 0x90DBD800 (single) | −8.6713 × 10^−29 | −8.67134…e−29 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-S2` | Oakland HW1, 5 | 0x800BEEF0 (single, subnormal) | −1.09590508 × 10^−39 | subnormal, −1.095905…e−39 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-S3` | Oakland HW1, 5 | 0x3CF398C0 | 0.029735922 | 0.0297359…| DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-S4` | Oakland HW1, 5 | 0x7F85B0AC | NaN | NaN (señalizador) | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-S5` | Oakland HW1, 5 | 0x70DECADE | 5.5160738 × 10^29 | 5.516073…e29 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-S6` | Oakland HW1, 5 | 0x90BEE950 | −7.53008094 × 10^−29 | −7.5301260820e−29 | DL-6 calculadora | discrepa |
| `OAK5736-HW1-P5-D1` | Oakland HW1, 5 | 0xDECAFC0FFEE80000 (double) | −4.3130468 × 10^148 | −4.313046…e148 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-D2` | Oakland HW1, 5 | 0x49A5DEAF8FAD8000 | 6.24274325 × 10^46 | 6.242743…e46 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-D3` | Oakland HW1, 5 | 0xFFFACADE19801990 | NaN | NaN | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-D4` | Oakland HW1, 5 | 0xACCEDE90BEAD5000 | −7.3994507 × 10^−93 | −7.399450…e−93 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-D5` | Oakland HW1, 5 | 0x8009BEBEFACE8000 (double, subnormal) | −1.35522317 × 10^−308 | subnormal, −1.355223…e−308 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P5-D6` | Oakland HW1, 5 | 0x70800FEDCAB09000 | 7.97980496 × 10^233 | 7.979804…e233 | DL-6 calculadora | coincide |
| `UBC3525-Q2-2` | UBC ELEX 3525 quiz 2, 2 | forma de onda Manchester diferencial (primer bit 0) | 0 0 1 0 1 0 0 1 | los 7 siguientes: 0 1 0 1 0 0 1 | DL-6 calculadora | coincide |
| `UBC3525-Q2-3A` | UBC quiz 2, 3 | 0 0 1 1 0 0 0 0 0 0 0 1 0 1 en NRZI, relleno tras 6 ceros | 0 0 1 1 000000 S 0 1 0 1 y su forma de onda | mismo relleno y niveles | DL-6 calculadora | coincide |
| `UBC3525-Q2-3B` | UBC quiz 2, 3 (variante) | 0 1 0 1 0 0 0 0 0 0 0 1 0 1 | 0 1 0 1 000000 S 0 1 0 1 y su forma de onda | iguales | DL-6 calculadora | coincide |
| `T04-P1C` | Tut. 4, P1.C | t_cd, t_pd y t_r del esquema de P1 con la tabla de tiempos | 15 ps, 110 ps, 11 ps | 15, 110, 11 | DL-6 calculadora | coincide |
| `T04-P4ABC` | Tut. 4, P4.A–C | t_pd, t_cd y t_r del circuito de 4 NAND y un inversor | 6 ns, 1 ns, 1.2 ns | 6, 1, 1.2 | DL-6 calculadora | coincide |
| `T04-P4D-TPD` | Tut. 4, P4.D | t_pd del circuito equivalente más rápido | OUT = B', un inversor: 1 ns | `simplificar` → B'; un NOT: 1 | DL-1 + DL-6 | coincide |
| `T04-P6B` | Tut. 4, P6.B | circuito X: t_cd, t_pd, entradas para salidas estables 5 ns | 1 ns, 7 ns, cada 11 ns | 1, 7, 11 | DL-6 calculadora | coincide |
| `T04-P6C` | Tut. 4, P6.C | circuito X con 3 AND más | 3 ns, 7 ns, cada 9 ns | 3, 7, 9 | DL-6 calculadora | coincide |
| `UCSD123-HW1-7` | UCSD CSE 123 HW1, 7 | código 2B/5B {00000, 10101, 11010, 01111} | distancia 3: detecta 2, corrige 1 | 3, 2, 1 | DL-6 calculadora | coincide |
| `CSUN222-Q1-1A4` | CSUN COMP 222 quiz 1, 1–4 | 1111000 en decimal, octal y hex | 120, 170, 78 | iguales | DL-6 calculadora | coincide |
| `CSUN222-Q1-5A6` | CSUN quiz 1, 5–6 | FE4A en binario y octal | 1111111001001010, 177112 | iguales | DL-6 calculadora | coincide |
| `Q09-1B` | 6.004 2009 quiz 1, 1.B | −6 en C2 de 4 bits | 1010 | 1010 | DL-6 calculadora | coincide |
| `Q09-1C` | 6.004 2009 quiz 1, 1.C | palabras de 8 bits a distancia 1 de w | 8 | 8 (el motor mide las 256) | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-U1` | Oakland ECE-5736 HW1, 1 (sin signo) | 1.10010 + 0.101001 | 10.001101 | 10.001101 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-U2` | Oakland HW1, 1 | 1.10101 − 0.0100111 | 1.0101101 | 1.0101101 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-U3` | Oakland HW1, 1 | 10.1011 + 1.1101 | 100.1000 | 100.1000 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-U4` | Oakland HW1, 1 | 100.1 + 0.0100101 | 100.1100101 | 100.1100101 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-S1` | Oakland HW1, 1 (con signo) | 10.101 + 1.10101 | 10.01001 | 10.01001 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-S2` | Oakland HW1, 1 | 0.0011 − 1.101101 | 0.011111 | 0.011111 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-S3` | Oakland HW1, 1 | 1001.0111 − 111.01001 | 1010.00101 | 1010.00101 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P1-S4` | Oakland HW1, 1 | 101.1101 + 1.1010011 | 101.0111011 | 101.0111011 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-M1` | Oakland HW1, 2 | 01.101 × 1.101001 | 1.011010101 | 1.011010101 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-M2` | Oakland HW1, 2 | 100.001 × 01.10001 | 1010.00010001 | 1010.00010001 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-M3` | Oakland HW1, 2 | 110.000 × 10.10101 | 010.10110000 | 010.10110000 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-M4` | Oakland HW1, 2 | 0.11001 × 11.11011 | 1.1110000011 | 1.1110000011 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-D1` | Oakland HW1, 2 (x = 4) | 101.0101 ÷ 1.101 | 0111.0010 | 0111.0010 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-D2` | Oakland HW1, 2 | 1.1011 ÷ 1.01101 | 0.1000 | 0.1000 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-D3` | Oakland HW1, 2 | 10.0101 ÷ 01.11 | 1.0001 | 1.0001 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P2-D4` | Oakland HW1, 2 | 0.10100 ÷ 110.101 | 1.1001 | 1.1001 | DL-6 calculadora | coincide |
| `OAK5736-HW1-P4A-DB` | Oakland HW1, 4.a | rango dinámico de [12 9], [16 11], [24 15] | 66.2266, 90.3089, 138.4738 dB | 66.2266, 90.3090, 138.4738 (última cifra impresa) | DL-6 calculadora | coincide |
| `OAK4710-MT-P1A` | Oakland ECE-4710 parcial 2024, 1 | 1.0111 + 1.101010 | 1.000110 | 1.000110 | DL-6 calculadora | coincide |
| `OAK4710-MT-P1B` | ECE-4710 parcial, 1 | 1.010110 − 1000.0101 | 0111.000010 | 0111.000010 | DL-6 calculadora | coincide |
| `OAK4710-MT-P1C` | ECE-4710 parcial, 1 | 01.11111 + 0.10011 | 010.10010 | 010.10010 | DL-6 calculadora | coincide |
| `OAK4710-MT-P1D` | ECE-4710 parcial, 1 | 10.101 × 1.01101 | 0.11010001 | 0.11010001 | DL-6 calculadora | coincide |
| `OAK4710-MT-P1E` | ECE-4710 parcial, 1 | 0.111 × 1.0101 | 1.0110011 | 1.0110011 | DL-6 calculadora | coincide |
| `OAK4710-MT-P1F` | ECE-4710 parcial, 1 (x = 5) | 01.011 ÷ 1.011 | 101.1101 (−2.1875) | 101.11010 = −2.1875 | DL-6 calculadora | coincide |
| `OAK4710-MT-P2A` | ECE-4710 parcial, 2 | −33.375 en [8 4], truncar y saturar | 1000.0000 | 10000000 | DL-6 calculadora | coincide |
| `OAK4710-MT-P2B` | ECE-4710 parcial, 2 | 17.875 en [8 4] | 0111.1111 | 01111111 | DL-6 calculadora | coincide |
| `OAK4710-MT-P2C` | ECE-4710 parcial, 2 | [10 4]: rango y resolución | [−2^5, 2^5 − 2^−4], 2^−4 | iguales | DL-6 calculadora | coincide |
| `OAK4710-MT-P2D` | ECE-4710 parcial, 2 | campos de 0xECE4710A | 1 · 11011001 · 1.11001000111000100001010 | iguales | DL-6 calculadora | coincide |
| `OAK4710-MT-P3A` | ECE-4710 parcial, 3 | 0x4F480000 + 0xD0A90000 (truncar) | 0xD0900000 | 0xD0900000 | DL-6 calculadora | coincide |
| `OAK4710-MT-P3B` | ECE-4710 parcial, 3 | 0xC1500000 − 0xC36A0000 | 0x435D0000 | 0x435D0000 | DL-6 calculadora | coincide |
| `OAK4710-MT-P3C` | ECE-4710 parcial, 3 | 0xFABC0000 × 0x80400000 (subnormal) | 0x3B3C0000 | 0x3B3C0000 | DL-6 calculadora | coincide |
| `OAK4710-MT-P3D-SIG` | ECE-4710 parcial, 3 (división) | significandos 1.0111 ÷ 1.1 con 4 bits fraccionarios | 0.1111 | 0.1111 | DL-6 calculadora | coincide |
| `UBC3525-A1-14-Q3` | UBC ELEX 3525 tarea 1 (2014), 3 | U+7334 en UTF-8 | E7 8C B4 | E7 8C B4 | DL-6 calculadora | coincide |
| `UBC3525-A1-14-Q4` | UBC tarea 1 (2014), 4 | flujo 95 94 D3 82 81 | solo D3 82 = U+04C2 (95, 94 y 81 no valen) | U+04C2; saltados 95, 94, 81 | DL-6 calculadora | coincide |
| `UBC3525-S1-15-Q3` | UBC tarea 1 (2015), 3 | U+1234 | E1 88 B4 | E1 88 B4 | DL-6 calculadora | coincide |
| `UBC3525-S1-15-Q4` | UBC tarea 1 (2015), 4 | E5 93 B2 | U+54F2 | U+54F2 | DL-6 calculadora | coincide |
| `UBC3525-EX-17-1` | UBC examen (2017), 1 | U+00B5 y U+00C6 | C2 B5; C3 86 | iguales | DL-6 calculadora | coincide |
| `UBC3525-M1-18-2` | UBC parcial (2018), 2 | U+263A y U+23F0 | E2 98 BA; E2 8F B0 | iguales | DL-6 calculadora | coincide |
| `UBC3525-S1-18-3` | UBC tarea 1 (2018), 3 | E1 A2 84 BE E3 81 AE 45 8A D0 B7 | U+1884, U+306E, U+0045, U+0437; BE y 8A se saltan | iguales | DL-6 calculadora | coincide |
| `UBC3525-Q1-20-3` | UBC quiz 1 (2020), 3 | U+0416 | D0 96 | D0 96 | DL-6 calculadora | coincide |
| `UBC3525-M1-22-2` | UBC parcial 1 (2022), 2 | U+5353 y U+96FB | E5 8D 93; E9 9B BB | iguales | DL-6 calculadora | coincide |
| `UBC3525-Q1-22-1` | UBC quiz 1 (2022), 1 | U+16B4 y U+16E0 | E1 9A B4; E1 9B A0 | iguales | DL-6 calculadora | coincide |
| `CMU213-F05-P2` | CMU 15-213 examen 1 (2005), 2 | 4 patrones del formato A (3+4 bits) al B (4+3), **redondeando hacia arriba** | 1001111 = 15/2, 0110101 = 13/16, 1011000 = 16, 0001000 = 1/64 | iguales (`rup`) | DL-6 calculadora | coincide |
| `CMU213-F10-P2` | CMU 15-213 (2010), 2 | 1, 12, 11, 1/8, 7/32 en 3+2 bits, redondeo al par | 01100, 11010, 11010 (12), 00010 (subnormal), 00100 (1/4) | iguales | DL-6 calculadora | coincide |
| `CMU213-F11-P3` | CMU 15-213 (2011), 3 | 3, 9, 3/16, 15/2 en 3+2 bits | 10010, 11000 (8), 00011 (subnormal), 11000 (8) | iguales | DL-6 calculadora | coincide |
| `CMU213-F12-P3` | CMU 15-213 (2012), 3 | 1, 1/2, 11/8 en s+3+2 y s+2+3 bits | A: 0 011 00, 0 010 00, 0 011 10; B: 0 01 000, 0 00 100 (subnormal), 0 01 011 | iguales | DL-6 calculadora | coincide |
| `BREMEN-CC1-31A` | Bremen *Channel Coding I* (SS 2015), 3.1 a) | código 2-de-5 | 10 palabras (11000 … 00011); no lineal: 11000 ⊕ 00011 = 11011 no es palabra | el conjunto de `bcd(d, "2de5")` para d = 0…9 es el mismo; `codigo` dice «no lineal» | DL-6 calculadora | coincide |
| `BREMEN-CC1-31B` | Bremen (SS 2015), 3.1 b) | distancias entre las 10 palabras | matriz 10 × 10; cada palabra tiene 6 vecinas a distancia 2 y 3 a distancia 4 | la misma matriz (`distancia`), d_min = 2 | DL-6 calculadora | coincide |
| `UTAH1250-PX3-3A` | Utah ECE 1250, Practice Exam #3, 3a | A3 + 7F (hex) en BCD y en binario | 290 = 0010 1001 0000 BCD; 1 0010 0010 | 0x122 = 290; 0010 1001 0000; 100100010 | DL-6 calculadora | coincide |
| `T04-P5-NOLAXA` | Tut. 4, P5.A (puertas no laxas) | circuito de la figura dibujado con el editor; tpd 10 ns, tcd 1 ns; D baja con A = B = C = 1 → motor ampliado, modelo de ventana | X: no válida de 2 a 20 ns, luego 0; Y: 1–10, luego 0; Z: 2–20, luego 1; W: 2–30, luego 1; Q: 3–40, luego 1 | los mismos intervalos y valores | DL-5 motor ampliado | coincide |
| `T04-P5-LAXA` | Tut. 4, P5.A (puertas laxas) | lo mismo con puertas laxas | igual, salvo que X no cambia (A basta para fijarla) | igual; X sin cambios | DL-5 motor ampliado | coincide |
| `T06-P4A` | Tut. 6, P4.A | MUX laxo (modelo ventana): d0 = d1 estables, s cambia | salida válida y estable si d0 y d1 son iguales, válidos y estables tpd | sin cambios; y si una lleva menos de tpd, se invalida | DL-5 motor ampliado | coincide |
| `T06-P4B` | Tut. 6, P4.B | s = 0 con d0 fijo y d1 cambiando; s = 1 con d1 fijo y d0 cambiando | salida estable sin depender de la otra entrada | sin cambios en los dos | DL-5 motor ampliado | coincide |
| `T06-P4C` | Tut. 6, P4.C | latch con G = 1; D cambia | Q = D tras tpd con G y D estables | Q = D en c + tpd; cambios solo en [c + tcd, c + tpd] | DL-5 motor ampliado | coincide |
| `T06-P4D` | Tut. 6, P4.D | latch: D cambia ts antes de que baje G | tS > 2·tpd | con tcd = 0, frontera en 2·tpd (2·tpd + 1 vale, 2·tpd − 1 no); 2·tpd + 1 vale con todo tcd de 0 a tpd | DL-5 motor ampliado | coincide |
| `T06-P4E` | Tut. 6, P4.E | latch: D cambia th después de que baje G | tH > tpd | con tcd = 0, frontera en tpd; tpd + 1 vale con todo tcd | DL-5 motor ampliado | coincide |
| `T06-P4F` | Tut. 6, P4.F | latch con MUX **no** laxo | todo depende de la laxitud | Q se invalida al bajar G aunque ts = th = 10·tpd | DL-5 motor ampliado | coincide |
| `T06-P4G` | Tut. 6, P4.G | ¿depende del tcd? | no: basta con la laxitud y tS, tH | tS > 2·tpd y tH > tpd valen con tcd = 0, 1, 3, 5 y 10 | DL-5 motor ampliado | coincide |
| `T11-A` | Tut. 11, A | bus con tres buffers de tres estados (DRA, DRB, DRALU) | como mucho una habilitación activa a la vez | con ≤ 1 nunca hay contención (X); con ≥ 2 algún dato da X; con ninguna el bus flota (Z) | DL-5 motor ampliado | coincide |
| `W17-P3-F-DL5` | Hoja 2017, P3 (lenient de F) | SOP mínima oficial A'B' + BC + B'C' → `riesgos_estaticos` | «No»; laxa: A'B' + BC + B'C' + A'C | riesgo al cambiar B (A = 0, C = 1); añade A'C | DL-5 riesgos | coincide |
| `W17-P3-G-DL5` | Hoja 2017, P3 (lenient de G) | A'B' + C' → `riesgos_estaticos` | «SAME» | sin riesgos | DL-5 riesgos | coincide |
| `PURDUE270-PQ6-4` | Purdue ECE 270 (2019), Practice Quiz 6, 4 | inversor + NAND(A, X) dibujado en el editor; X sube → `analizar_transicion` (retardo en puertas) | (B) a static-one hazard | riesgo estático (lógico) 1 → 1, hasta 2 cambios | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-PQ6-5` | Purdue ECE 270 (2019), Practice Quiz 6, 5 | lo mismo; X baja | (E) none of the above | sin riesgo | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-LQ6-4` | Purdue ECE 270 (2019), Lab Quiz 6, 4 | inversor + NOR(A, X); X sube | (E) none of the above | sin riesgo | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-LQ6-5` | Purdue ECE 270 (2019), Lab Quiz 6, 5 | lo mismo; X baja | (A) a static-zero hazard | riesgo estático (lógico) 0 → 0, hasta 2 cambios | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-EXA-5` | Purdue ECE 270 (2019), examen de práctica A, 5 | inversor + AND(A, X); X sube | (A) a static-zero hazard | riesgo estático (lógico) 0 → 0 | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-EXB-4` | Purdue ECE 270 (2019), examen de práctica B, 4 | NOR(X, A) con A = X'; X baja (entre las opciones hay riesgos dinámicos) | (A) a static-0 hazard | riesgo estático (lógico) 0 → 0 | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-EXB-15` | Purdue ECE 270 (2019), examen de práctica B, 15 | XOR con NAND (A = X', B = Y', C = NAND(A, Y), D = NAND(X, B), F = NAND(C, D)) en el editor; X e Y cambian a la vez con X ≠ Y | (B) always be high | F = 1 al principio y al final de la transición (`analizar_transicion`) | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-EXB-16` | Purdue ECE 270 (2019), examen de práctica B, 16 | lo mismo: X e Y cambian **a la vez**, en las dos direcciones | (B) a static «1» hazard whenever X and Y transition simultaneously | riesgo estático de 1 (de función) en las dos direcciones; sin riesgo si cambia solo una | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-EXB-16-ONDA` | Purdue ECE 270 (2019), examen de práctica B, cronograma de 15–16 | el mismo circuito con puertas de 10 ns; X: 0→1 en 30 y 1→0 en 70; Y al revés → `simular_con_retardos` (inercial) | A: 40, 80; B: 40, 80; C: 40, 90; D: 50, 80; F: baja en 50–60 y en 90–100 | los mismos instantes en las cinco redes | DL-5 motor ampliado | coincide |
| `PURDUE270-PH2-9-ONDA` | Purdue ECE 270, deberes de práctica del módulo 2, 9 | F = A'B + B'C con dos inversores, dos AND y una OR de 10 ns; A baja, B y C suben en 40; B baja en 70 | W: 50; X: 60–80; Y: 0 en 50–80; Z: 50–60 y desde 90; F: 1 desde 60, baja en 90–100 | los mismos instantes en las cinco redes | DL-5 motor ampliado | coincide |
| `PURDUE270-PH2-9` | lo mismo, «identify the hazard» | cambio de B (1 → 0) con A = 0 y C = 1 → `carreras` | static 1 hazard | riesgo estático (lógico) 1 → 1 | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-LHW5-6-ONDA` | Purdue ECE 270 (2019), deberes 5, 6 | el mismo circuito; A baja en 20 y sube en 90, B sube en 30 y baja en 60, C sube en 50 y baja en 80 | W: 30–100; X: 40–70; Y: 0 en 40–70; Z: 80–90; F: 50–80 y 90–100 (static 1 hazard) | los mismos instantes en las cinco redes | DL-5 motor ampliado | coincide |
| `PURDUE270-PQ6-1` | Purdue ECE 270 (2019), Practice Quiz 6, 1 | X' con NAND OD y pull-up; F = AND cableado de NAND(X', Z), NAND(X, Y), NAND(X, Z) con pull-up, dibujado en el editor → `evaluar5` en las 8 entradas | (A) Σ(0,2,4) | ON = {0, 2, 4} | DL-5 motor ampliado (drenador abierto) | coincide |
| `PURDUE270-PQ6-2` | lo mismo, 2 | SOP mínima de la tabla del motor (Quine-McCluskey) | (B) X'·Z' + Y'·Z' | (B) entre las mínimas | DL-5 motor ampliado (drenador abierto) | coincide |
| `PURDUE270-PQ6-3` | lo mismo, 3 | POS mínima | (C) Z'·(X'+Y') | (C) entre las mínimas | DL-5 motor ampliado (drenador abierto) | coincide |
| `PURDUE270-LQ6-1` | Purdue ECE 270 (2019), Lab Quiz 6, 1 | Z' y X' con NAND OD y pull-up; F = AND cableado de NAND(Z', X'), NAND(X', Y), NAND(X, Z) | (C) Π(0,2,3,5,7) | OFF = {0, 2, 3, 5, 7} | DL-5 motor ampliado (drenador abierto) | coincide |
| `PURDUE270-LQ6-2` | lo mismo, 2 | SOP mínima | (A) X·Z' + X'·Y'·Z | (A) entre las mínimas | DL-5 motor ampliado (drenador abierto) | coincide |
| `PURDUE270-LQ6-3` | lo mismo, 3 | POS mínima | (B) (X+Y')·(X+Z)·(X'+Z') | (B) entre las mínimas | DL-5 motor ampliado (drenador abierto) | coincide |
| `MAINE275-A` | Maine ECE 275, notas «Hazards», ejemplo | f = AC' + BC en dos niveles; ABC de 111 a 110 → `carreras` | «momentary 0» (riesgo estático de 1) | riesgo estático (lógico) 1 → 1 | DL-5 riesgos (carreras) | coincide |
| `MAINE275-B` | lo mismo, arreglo | f = AC' + BC + AB; misma transición; y `riesgos_estaticos` de AC' + BC | «solid 1», «hazard-free»; añadir AB | sin riesgo; arreglo AC' + BC + AB | DL-5 riesgos | coincide |
| `MAINE275-C-SOP` | lo mismo, afirmación | todas las SOP de 1–3 términos sobre A, B, C, todos los cambios de una variable | «SOP can only have static-1 hazards» | solo «ninguno» o «estático de 1» | DL-5 riesgos (carreras) | coincide |
| `MAINE275-C-POS` | lo mismo, afirmación | lo mismo en POS | «POS can only have static-0 hazards» | solo «ninguno» o «estático de 0» | DL-5 riesgos (carreras) | coincide |
| `MAINE275-D` | lo mismo, afirmación | dos niveles (lo anterior, sin dinámicos) y f = x·(x' + x'') en tres niveles | «only circuits with more than two levels can have dynamic hazards» | ningún dinámico en dos niveles; dinámico en el de tres | DL-5 riesgos (carreras) | coincide |
| `PURDUE270-EXB-16-PASOS` | el mismo cronograma que `PURDUE270-EXB-16-ONDA` | el mismo circuito y estímulos → `preparar_paso_a_paso` (DL-7); los cambios salen del estado de todas las redes al final de cada instante (`Historia.tabla`), no de la traza | A: 40, 80; B: 40, 80; C: 40, 90; D: 50, 80; F: 50, 60, 90, 100 | los mismos instantes en las cinco redes | DL-7 paso a paso | coincide |
| `PURDUE270-PH2-9-PASOS` | el mismo cronograma que `PURDUE270-PH2-9-ONDA` | lo mismo por el paso a paso | W: 50; X: 60, 80; Y: 50, 80; Z: 50, 60, 90; F: 60, 90, 100 | los mismos instantes en las cinco redes | DL-7 paso a paso | coincide |
| `PURDUE270-LHW5-6-PASOS` | el mismo cronograma que `PURDUE270-LHW5-6-ONDA` | lo mismo por el paso a paso | W: 30, 100; X: 40, 70; Y: 40, 70; Z: 80, 90; F: 50, 80, 90, 100 | los mismos instantes en las cinco redes | DL-7 paso a paso | coincide |
| `T04-P1B-E0` | el mismo ejercicio que `T04-P1B` | Σm de las filas a 1 de la tabla del enunciado → `digital_lab.por_que("canonica")` (traza E0 `digital.canonical`); se lee la SOP del RESULT | la canónica oficial | la misma (igualdad de árbol) | DL-7 traza E0 | coincide |
| `T04-P2E-F-E0` | el mismo ejercicio que `T04-P2E-F` | Σm de las filas a 1 de la tabla del enunciado → `digital_lab.por_que("canonica")` (traza E0 `digital.canonical`); se lee la SOP del RESULT | la canónica oficial | la misma (igualdad de árbol) | DL-7 traza E0 | coincide |
| `T04-P2E-G-E0` | el mismo ejercicio que `T04-P2E-G` | Σm de las filas a 1 de la tabla del enunciado → `digital_lab.por_que("canonica")` (traza E0 `digital.canonical`); se lee la SOP del RESULT | la canónica oficial | la misma (igualdad de árbol) | DL-7 traza E0 | coincide |
| `T04-P3B-P1-E0` | el mismo ejercicio que `T04-P3B-P1` | Σm de las filas a 1 de la tabla del enunciado → `digital_lab.por_que("canonica")` (traza E0 `digital.canonical`); se lee la SOP del RESULT | la canónica oficial | la misma (igualdad de árbol) | DL-7 traza E0 | coincide |
| `T04-P3B-P0-E0` | el mismo ejercicio que `T04-P3B-P0` | Σm de las filas a 1 de la tabla del enunciado → `digital_lab.por_que("canonica")` (traza E0 `digital.canonical`); se lee la SOP del RESULT | la canónica oficial | la misma (igualdad de árbol) | DL-7 traza E0 | coincide |
| `T05-P1A-E0` | el mismo ejercicio que `T05-P1A` | Σm de las filas a 1 de la tabla del enunciado → `digital_lab.por_que("canonica")` (traza E0 `digital.canonical`); se lee la SOP del RESULT | la canónica oficial | la misma (igualdad de árbol) | DL-7 traza E0 | coincide |
| `T04-P1A-E0` | el mismo ejercicio que `T04-P1A` | el circuito → `digital_lab.por_que("tabla")` (traza E0 `digital.truth-table`); se leen los valores de las filas | 1,1,0,1 | los mismos | DL-7 traza E0 | coincide |
| `T05-P1C-E0` | el mismo ejercicio que `T05-P1C` | el circuito → `digital_lab.por_que("tabla")` (traza E0 `digital.truth-table`); se leen los valores de las filas | tabla de P1 | los mismos | DL-7 traza E0 | coincide |
| `T07-P2B` | Tut. 7 (2009), P2.B | diagrama oficial de P2.A (estados = N mod 3, N' = 2N + b) → `sintesis.sintetizar` (binaria, D) | tabla de 6 filas S1 S0 b → S1' S0' luz | las mismas 6 filas | DL-8 síntesis | coincide |
| `T07-P2C` | Tut. 7 (2009), P2.C | lo mismo; ecuaciones minimizadas del motor | luz = S1'S0', S1' = S1'S0b' + S1S0'b, S0' = S1'S0'b + S1S0'b' | iguales en las 6 filas usadas (el motor usa el código 11 como indiferente: S0b' + S1b, S0'S1'b + S1b') | DL-8 síntesis | coincide |
| `T07-P3A` | Tut. 7, P3.A | FSM de 3 estados alimenta otra de 9 → `cota_estados`, `bits_estado` | 27 estados, 5 bits | 5 | DL-8 dimensionado | coincide |
| `T07-P3B` | Tut. 7, P3.B | M máquinas de N estados en serie (N ≤ 5, M ≤ 4) | N^M | N^M en las 20 combinaciones | DL-8 dimensionado | coincide |
| `T07-P5B` | Tut. 7, P5.A–B | especificación «U = 1 si y solo si las 4 últimas pulsaciones son 0,1,1,0» como máquina ingenua de 16 estados (las 4 últimas) → `minimizar` | 5 estados, no menos | 5 clases | DL-8 minimización | coincide |
| `T07-P6A` | Tut. 7, P6.A | 3 biestables, 3 entradas, 1 salida → `tamano_rom` | 256 bits (2^6 × 4) | 256 | DL-8 dimensionado | coincide |
| `T07-P6B` | Tut. 7, P6.B | ROM (tcd 3, tpd 11) + 3 D (tcd 2, tpd 4, ts 3, th 3) → `temporizacion.analizar` | 14 ns | setup de la entrada 14 | DL-8 temporización | coincide |
| `T07-P7A` | Tut. 7, P7.A | 4 D en cadena; rejilla tcd, th ∈ 0…4 | tH ≤ tCD | hold cumplido ⇔ th ≤ tcd en las 25 | DL-8 temporización | coincide |
| `T07-P7B` | Tut. 7, P7.B | lo mismo; tpd ∈ 1…5, ts ∈ 0…3 | tCLK = tPD + tS | igual en las 20 | DL-8 temporización | coincide |
| `T07-P7C` | Tut. 7, P7.C | F1 recibe el flanco 1 ns antes (desfase −1) | el periodo mínimo sube 1 ns | +1 | DL-8 temporización | coincide |
| `T07-P7D` | Tut. 7, P7.D | el registro como circuito (`bloques.desplazamiento(4)`), las 128 secuencias de 7 bits | OUT = IN de cuatro flancos antes | igual en todas (se comprueba la regla, no el valor 0 de la figura) | DL-8 análisis | coincide |
| `T07-P7E` | Tut. 7, P7.E | el mismo circuito → `circuito.analizar` → `minimizar` | 16 estados no equivalentes | 16 | DL-8 análisis | coincide |
| `T07-P8A` | Tut. 7, P8.A | diagrama de 5 estados (S5 vuelve a S4 con 1) → `tabla_implicacion` | X en (S1,S2), (S2,S3), (S1,S4), (S1,S5), (S3,S4), (S3,S5) | los mismos 6 | DL-8 minimización | coincide |
| `T07-P8B` | Tut. 7, P8.B | lo mismo; condiciones de cada casilla | (S1,S3): S2,S2 S4,S4; (S2,S4): S1,S5 S3,S3; (S2,S5): S1,S5 S3,S4; (S4,S5): S5,S5 S3,S4 | las mismas | DL-8 minimización | coincide |
| `T07-P8C` | Tut. 7, P8.C | lo mismo; tabla final | solo (S1,S3) sin X | (S1,S3) | DL-8 minimización | coincide |
| `T07-P8D` | Tut. 7, P8.D | `minimizar(...).reducida` | la máquina sin S3 | estados S1, S2, S4, S5 | DL-8 minimización | coincide |
| `W17FSM-P1A-A` | Hoja FSM 2017, P1.A (A) | diagrama A → `diagnosticar` | Not Well Formed | mal formada (dos arcos con 1 en un estado) | DL-8 buena forma | coincide |
| `W17FSM-P1A-B` | Hoja FSM 2017, P1.A (B) | diagrama B (Mealy) | Well Formed | bien formada | DL-8 buena forma | coincide |
| `W17FSM-P1A-C` | Hoja FSM 2017, P1.A (C) | diagrama C con las 4 orientaciones posibles de los dos arcos que no se leen con seguridad | Not Well Formed | mal formada en las 4 | DL-8 buena forma | coincide |
| `W17FSM-P1C` | Hoja FSM 2017, P1.C | 2 bits de estado, 1 entrada, 1 salida → `tamano_rom` | 8 posiciones × 3 bits | (8, 3) | DL-8 dimensionado | coincide |
| `W17FSM-P2` | Hoja FSM 2017, P2 | REG0.D = IN, REG1.D = S0, OUT = S0·S1 → `circuito.analizar` | tabla S0 S1 IN → S0' S1' OUT (8 filas) | las mismas 8 | DL-8 análisis | coincide |
| `W17FSM-P3` | Hoja FSM 2017, P3 | tres FSM de 4 estados → `cota_estados` | 4·4·4 = 64 | 64 | DL-8 dimensionado | coincide |
| `W17FSM-P4A` | Hoja FSM 2017, P4.A | diagrama de 5 estados (S5 va a S1 con 1); tras «000» se ve P = 0 → `estados_previos` | S2 | (S2) | DL-8 diagrama | coincide |
| `W17FSM-P4B` | Hoja FSM 2017, P4.B | codificación del enunciado (S1 = 001 … S5 = 101) → `sintetizar` | 011,0 → 010,0; 011,1 → 100,0; 100,0 → 101,1; 100,1 → 011,1 | las mismas | DL-8 síntesis | coincide |
| `W17FSM-P4C` | Hoja FSM 2017, P4.C | → `minimizar` | (S1,S3) (S4,S5) | las mismas clases | DL-8 minimización | coincide |
| `W17FSM-P5A` | Hoja FSM 2017, P5.A | **la tabla completada de la solución** (apartado B) → `secuencias_desde_cualquier_estado(3, "1")` | combinación 010 | solo «0 1 0» | DL-8 diagrama | coincide |
| `W17FSM-P6A` | Hoja FSM 2017, P6.A | diagrama W, N, E, S → `tabla_implicacion` | S, E | (E,S) | DL-8 minimización | coincide |
| `W17FSM-P6B` | Hoja FSM 2017, P6.B | la asignación de la solución (E 00, S 01, N 10, W 11) → `sintetizar` | tabla de 8 filas S1 S0 B → S1' S0' light | las mismas 8 | DL-8 síntesis | coincide |
| `W17SEQ-P1A` | Hoja secuencial 2017, P1.A | dos D (0.1/1.6/0.4/0.2) y dos XOR2 (0.15/2.1) del dibujo → `temporizacion.analizar` | tCLK = 6.2 ns | 6.2 | DL-8 temporización | coincide |
| `W17SEQ-P1B` | Hoja secuencial 2017, P1.B | lo mismo | setup IN 4.6 ns, hold IN 0.05 ns | 4.6, 0.05 | DL-8 temporización | coincide |
| `W17SEQ-P1C` | Hoja secuencial 2017, P1.C | XOR2 con tcd 0.05 y tpd 0.7 | NONE (no se cumple el hold) | sin periodo (falla el hold) | DL-8 temporización | coincide |
| `W17SEQ-P2A` | Hoja secuencial 2017, P2.A | R1, R2, R3 y CL1–CL3 del dibujo → `tcd_minimo("CL2")` | 2 ns | 2 | DL-8 temporización | coincide |
| `W17SEQ-P2B` | Hoja secuencial 2017, P2.B | lo mismo con tcd(CL2) = 2 | 12 ns | 12 | DL-8 temporización | coincide |
| `W17SEQ-P2C` | Hoja secuencial 2017, P2.C | lo mismo | setup IN 10 ns, hold IN 0 ns | 10, 0 | DL-8 temporización | coincide |
| `W17SEQ-P2D` | Hoja secuencial 2017, P2.D | lo mismo | tpd OUT 2 ns, tcd OUT 0 ns | 2, 0 | DL-8 temporización | coincide |
| `W17SEQ-P4A` | Hoja secuencial 2017, P4.A | R1, NAND, R2 del dibujo (tcd de R1, «??» en el enunciado, = 2) | setup IN 8 ns, hold IN 1.5 ns | 8, 1.5 | DL-8 temporización | coincide |
| `W17SEQ-P4B` | Hoja secuencial 2017, P4.B | lo mismo | 12 ns | 12 | DL-8 temporización | coincide |
| `W17SEQ-P4C` | Hoja secuencial 2017, P4.C | lo mismo → `tcd_minimo("R1")` | 1.5 ns | 1.5 | DL-8 temporización | coincide |
| `W17SEQ-P4D` | Hoja secuencial 2017, P4.D | dos copias en serie (OUT de la primera = IN de la segunda) | 16 ns | 16 | DL-8 temporización | coincide |
| `W17SEQ-P5A` | Hoja secuencial 2017, P5.A | TFlop = XOR2 (40/400) + DREG (100/300/80/40) | tcd 100, tpd 300, tSETUP 480, tHOLD 0 ps | 100, 300, 480, 0 | DL-8 temporización | coincide |
| `W17SEQ-P5B` | Hoja secuencial 2017, P5.B | lo mismo con T = 1 | 780 ps | 780 | DL-8 temporización | coincide |
| `W17SEQ-P5C` | Hoja secuencial 2017, P5.C | contador de 4 bits con T (`bloques.contador_t(4)`), N = 8, 16 y 40 ciclos | el T del último vale 1 en N/8 ciclos | N/8 en los tres | DL-8 bloques | coincide |
| `W17SEQ-P5D` | Hoja secuencial 2017, P5.D | 4 TFlop y AND2 (40/200) en cadena | 1180 ps | 1180 | DL-8 temporización | coincide |
| `Q09B-P1D` | 6.004 2009 quiz 2, 1.D | 3 FSM de 4 estados interconectadas → `fsm.cota_estados` | 64 | 64 | DL-8b dimensionado | coincide |
| `Q09B-P3A` | quiz 2, 3.A | tabla completada de la solución (S1 S0 B → S1' S0' U) → `secuencias_desde_cualquier_estado(·, 3, "1")` | combinación 010 | 0 1 0 (única) | DL-8b | coincide |
| `Q09B-P3B` | quiz 2, 3.B | especificación «U = 1 si y solo si las 3 últimas pulsaciones son 010» → `plantillas.detector_secuencia("010")`, comparada con `distinguir` | la tabla de la solución | equivalente (ninguna secuencia los distingue) | DL-8b plantillas | coincide |
| `Q09B-P3C` | quiz 2, 3.C | 4 estados, 1 entrada, 1 salida → `bits_estado` y `tamano_rom` | 24 bits | 24 | DL-8b dimensionado | coincide |
| `Q09B-P3D` | quiz 2, 3.D | figura: registro tcd 0.5, tpd 3.5, ts 1.0, th 0.6 y ROM tpd 7.5 → `tcd_minimo(·, "ROM")` | 0.1 ns | 0.1 | DL-8b temporización | coincide |
| `Q09B-P3E` | quiz 2, 3.E | la misma red, tcd de la ROM 0.1 → `analizar().periodo_minimo` | 12 ns | 12 | DL-8b temporización | coincide |
| `Q09B-P3F` | quiz 2, 3.F | la misma red → `analizar().setup_entrada` | 8.5 ns | 8.5 | DL-8b temporización | coincide |
| `KUPH-CNT-Q10` | Kuphaldt, *Counters* p. 4, Q10 | 4 JK de rizado con PRE' y CLR' en paralelo, en el lienzo → `evaluar_secuencial` | «force the counter to zero (0000) or full count (1111)» | 1111 con PRE' = 0; 0000 con CLR' = 0 | DL-8b lienzo | coincide |
| `KUPH-CNT-Q18` | *Counters* p. 6, Q18 | contador de rizado de 4 y de 8 bits → `asincrono.simular`, periodo de los estados asentados | módulo 16 y 256 | 16 y 256 | DL-8b asíncrono | coincide |
| `KUPH-CNT-Q19` | *Counters* p. 7, Q19 | contador de 4 bits truncado a BCD con NAND al reset asíncrono → `asincrono.contador(4, modulo=10)` | cuenta 0000…1001; la NAND usa Q1 (respuesta de la parte 2: «from output Q1 to Q0») | 0…9 repetido; Q1 en el borrado | DL-8b asíncrono | coincide |
| `KUPH-CNT-Q20` | *Counters* p. 7, Q20 | dos décadas en cascada con reset asíncrono y NAND que decodifica 60 → `asincrono.simular` | un pulso cada 60 | periodo 60, cuenta 0…59 | DL-8b asíncrono | coincide |
| `KUPH-FF-Q10` | *Flip-Flop Circuits* p. 4, Q10 | SR de flanco de subida → `paso_asincrono` | S = 1, R = 0 pone a 1; R = 1, S = 0 pone a 0 | lo mismo desde Q = 0 y Q = 1 | DL-8b biestables | coincide |
| `KUPH-FF-Q13` | *Flip-Flop Circuits* p. 5, Q13 | JK activas a 1 (flanco ↑) y activas a 0 (flanco ↓) → `paso_asincrono` | set, reset y toggle con las entradas dadas | set, reset y toggle | DL-8b biestables | coincide |
| `KUPH-FF-Q21` | *Flip-Flop Circuits* p. 7, Q21 | reloj de 240 Hz a un biestable que conmuta → `asincrono.simular` | fout = 120 Hz | 120 | DL-8b asíncrono | coincide |
| `KUPH-FF-Q24` | *Flip-Flop Circuits* p. 8, Q24 | D con D = Q' (inversor), en el lienzo → `evaluar_secuencial` | cambia de estado en cada pulso | 1 0 1 0 1 0 | DL-8b lienzo | coincide |
| `KUPH-SR-Q16` | *Shift Registers* p. 6, Q16 | carga paralela de 4 bits y un desplazamiento a la derecha → `registros.desplazamiento(4, "PIPO")` | «one-half (or approximately one-half)» | ⌊v/2⌋ para los 16 valores | DL-8b registros | coincide |
| `KUPH-SR-Q17` | *Shift Registers* p. 6, Q17 | antirrebote → `plantillas.antirrebote(4)` | la salida sube tras ≥ 4 pulsos seguidos con la entrada a 1 | 4 | DL-8b plantillas | coincide |
| `KUPH-MEM-Q9` | Kuphaldt, *Memory Devices* p. 3, Q9 | «4k × 8» → `memorias.organizacion` | 4096 direcciones, 32768 bits, 12 bits de dirección y 8 de datos | 4096, 32768, 12, 8 | DL-8b memorias | coincide |
| `KUPH-MEM-Q10` | *Memory Devices* p. 4, Q10 | 7500 caracteres de 8 bits → `memorias.organizacion_para` | «8k × 8, thirteen address bits» | 8k × 8, 13 | DL-8b memorias | coincide |
| `KUPH-MEM-Q13` | *Memory Devices* p. 5, Q13 | 4k × 4 con chips 1k × 4 → `memorias.ampliacion` | cuatro chips, diez líneas de dirección en paralelo, decodificador 2 a 4 con A10 y A11 | 4, 10, «2 a 4», (A10, A11) | DL-8b memorias | coincide |
| `KUPH-MEM-Q14` | *Memory Devices* p. 5, Q14 | DRAM 16M × 1 con 12 líneas → `memorias.multiplexado_direcciones` | las líneas se usan dos veces, 12 de los 24 bits cada vez | 24, 2, (12, 12) | DL-8b memorias | coincide |
| `KUPH-LAT-Q10` | *Latch Circuits* p. 4, Q10 | latch SR de dos NOR sin valor inicial, S = R = 0 y luego S = 1 → motor de DL-5 | al encender, impredecible mientras las entradas estén inactivas | U (desconocido) y, tras S = 1, Q = 1 | DL-5 motor / DL-8b latches | coincide |
| `KUPH-LAT-Q11` | *Latch Circuits* p. 4, Q11 | SR con habilitación → `biestables.latch_sr_habilitado` | con E = 0 no hace caso de S ni de R | Q conserva su valor en las 8 combinaciones | DL-8b latches | coincide |
| `KUPH-LAT-Q17` | *Latch Circuits* p. 6, Q17 | latch D de muestreo → `biestables.latch_d` (200 secuencias) | con la habilitación a 0 conserva el último valor válido | conserva | DL-8b latches | coincide |
| `KUPH-LAT-Q26` | *Latch Circuits* p. 9, Q26 | latch D habilitado → `biestables.latch_d` | la salida sigue a la entrada en el acto | Q = D en cada paso | DL-8b latches | coincide |
| `KUPH-SR-Q13` | *Shift Registers* p. 5, Q13 | registro universal de 4 bits → `registros.universal` (carga, desplazamiento, lectura) | entrada serie o paralelo, salida serie o paralelo | las cuatro, comprobadas con los 16 valores | DL-8b registros | coincide |
| `KUPH-SR-Q18` | *Shift Registers* p. 6, Q18 | contador en anillo de 10 → `bloques.anillo` | uno de diez en secuencia; lo difícil es el 1 inicial al encender | uno de diez; desde 0…0 se queda en 0…0 | DL-8b bloques | coincide |
| `KUPH-FF-Q22` | *Flip-Flop Circuits* p. 8, Q22 | FF1 → FF2 síncronos → `temporizacion.analizar` y `asincrono.simular(ancho_minimo)` | retardo de FF1 > hold de FF2; reloj lento para el setup; pulso de reloj ancho | hold sí/no a cada lado; periodo mínimo crece con ts; aviso de semiperiodo estrecho | DL-8b temporización | coincide |
| `GT-FA08SL-E3-2A` | Georgia Tech ECE 2020/2030, fall 2008 (SL), examen 3, problema 2.A | DRAM «32M × 8» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | columnas 16384; palabras por columna 2048; decodificador de columnas 14 a 16384; MUX 2048 a 1; líneas de columna 14; líneas de desplazamiento 11 | lo mismo | DL-8b memorias | coincide |
| `GT-FA10LW-E3-1A` | Georgia Tech ECE 2020/2030, fall 2010 (LW), examen 3, problema 1.A | DRAM «4M × 16» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | bits de dirección 22; columnas 8192; decodificador de columnas 13 a 8192; palabras por columna 512; MUX 512 a 1; líneas de desplazamiento 9 | lo mismo | DL-8b memorias | coincide |
| `GT-FA10SW-E3-2A` | Georgia Tech ECE 2020/2030, fall 2010 (SW), examen 3, problema 2.A | DRAM «64M × 16» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | columnas 32768; decodificador de columnas 15 a 32768; MUX 2048 a 1; MUX en paralelo 16; líneas de columna 15; líneas de desplazamiento 11 | lo mismo | DL-8b memorias | coincide |
| `GT-SP09LW-E3-1A` | Georgia Tech ECE 2020/2030, spring 2009 (LW), examen 3, problema 1.A | DRAM «4M × 64» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | columnas 16384; palabras por columna 256; decodificador de columnas 14 a 16384; bits de dirección 22; MUX 256 a 1; líneas de desplazamiento 8 | lo mismo | DL-8b memorias | coincide |
| `GT-SP09SW-E3-3A` | Georgia Tech ECE 2020/2030, spring 2009 (SW), examen 3, problema 3.A | DRAM «512M × 8» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | columnas 65536; decodificador de columnas 16 a 65536; MUX 8192 a 1; MUX en paralelo 8; líneas de columna 16; líneas de desplazamiento 13 | lo mismo | DL-8b memorias | coincide |
| `GT-SP10LW-E3-1A` | Georgia Tech ECE 2020/2030, spring 2010 (LW), examen 3, problema 1.A | DRAM «128M × 8» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | bits de dirección 27; columnas 32768; decodificador de columnas 15 a 32768; palabras por columna 4096; MUX 4096 a 1; líneas de desplazamiento 12 | lo mismo | DL-8b memorias | coincide |
| `GT-SP10SW-E3-1A` | Georgia Tech ECE 2020/2030, spring 2010 (SW), examen 3, problema 1.A | DRAM «32M × 8» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | columnas 16384; decodificador de columnas 14 a 16384; MUX 2048 a 1; MUX en paralelo 8; líneas de columna 14; líneas de desplazamiento 11 | lo mismo | DL-8b memorias | coincide |
| `GT-SP11SW-E3-2A` | Georgia Tech ECE 2020/2030, spring 2011 (SW), examen 3, problema 2.A | DRAM «512M × 8» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | columnas 65536; decodificador de columnas 16 a 65536; MUX 8192 a 1; MUX en paralelo 8; líneas de columna 16; líneas de desplazamiento 13 | lo mismo | DL-8b memorias | coincide |
| `GT-SP11SW-F-3A` | Georgia Tech ECE 2020/2030, spring 2011 (SW), final, problema 3.A | DRAM «64M × 16» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | columnas 32768; decodificador de columnas 15 a 32768; MUX 2048 a 1; MUX en paralelo 16; líneas de columna 15; líneas de desplazamiento 11 | lo mismo | DL-8b memorias | coincide |
| `GT-SP12LW-E3-1A` | Georgia Tech ECE 2020/2030, spring 2012 (LW), examen 3, problema 1.A | DRAM «32M × 32» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | bits de dirección 25; columnas 32768; decodificador de columnas 15 a 32768; palabras por columna 1024; MUX 1024 a 1; líneas de desplazamiento 10 | lo mismo | DL-8b memorias | coincide |
| `GT-SP14LW-E3-1A` | Georgia Tech ECE 2020/2030, spring 2014 (LW), examen 3, problema 1.A | DRAM «16M × 16» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | bits de dirección 24; columnas 16384; decodificador de columnas 14 a 16384; palabras por columna 1024; MUX 1024 a 1; líneas de desplazamiento 10 | lo mismo | DL-8b memorias | coincide |
| `GT-SP19LW-E3-1A` | Georgia Tech ECE 2020/2030, spring 2019 (LW), examen 3, problema 1.A | DRAM «128M × 32» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | bits de dirección 27; columnas 65536; decodificador de columnas 16 a 65536; palabras por columna 2048; MUX 2048 a 1; líneas de desplazamiento 11 | lo mismo | DL-8b memorias | coincide |
| `GT-FA10LW-F-4A` | Georgia Tech ECE 2020/2030, fall 2010 (LW), final, problema 4.A | DRAM «8M × 32» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | bits de dirección 23; columnas 16384; decodificador de columnas 14 a 16384; palabras por columna 512; MUX 512 a 1; líneas de desplazamiento 9 | lo mismo | DL-8b memorias | coincide |
| `GT-SP10LW-F-4A` | Georgia Tech ECE 2020/2030, spring 2010 (LW), final, problema 4.A | DRAM «64M × 64» con la organización cuadrada de clase → `memorias.organizacion_cuadrada` | bits de dirección 26; columnas 65536; decodificador de columnas 16 a 65536; palabras por columna 1024; MUX 1024 a 1; líneas de desplazamiento 10 | lo mismo | DL-8b memorias | coincide |
| `GT-FA08SL-E3-2B` | Georgia Tech ECE 2020/2030, fall 2008 (SL), examen 3, problema 2.B | sistema 128M x 64 con chips 32M x 8 → `memorias.ampliacion` | 27 líneas de dirección, 8 chips por banco, 4 bancos, decodificador 2 a 4, 32 chips | lo mismo | DL-8b memorias | coincide |
| `GT-FA10LW-E3-1B` | Georgia Tech ECE 2020/2030, fall 2010 (LW), examen 3, problema 1.B | sistema 256M x 128 con chips 4M x 16 → `memorias.ampliacion` | 28 líneas de dirección, 8 chips por banco, 64 bancos, decodificador 6 a 64, 512 chips | lo mismo | DL-8b memorias | coincide |
| `GT-FA10SW-E3-2B` | Georgia Tech ECE 2020/2030, fall 2010 (SW), examen 3, problema 2.B | sistema 512M x 64 con chips 64M x 16 → `memorias.ampliacion` | 29 líneas de dirección, 4 chips por banco, 8 bancos, decodificador 3 a 8, 32 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP09LW-E3-1B` | Georgia Tech ECE 2020/2030, spring 2009 (LW), examen 3, problema 1.B | sistema 16M x 32 con chips 2M x 8 → `memorias.ampliacion` | 24 líneas de dirección, 4 chips por banco, 8 bancos, decodificador 3 a 8, 32 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP09SW-E3-3B` | Georgia Tech ECE 2020/2030, spring 2009 (SW), examen 3, problema 3.B | sistema 256M x 128 con chips 64M x 16 → `memorias.ampliacion` | 28 líneas de dirección, 8 chips por banco, 4 bancos, decodificador 2 a 4, 32 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP10LW-E3-1B` | Georgia Tech ECE 2020/2030, spring 2010 (LW), examen 3, problema 1.B | sistema 128M x 64 con chips 4M x 16 → `memorias.ampliacion` | 27 líneas de dirección, 4 chips por banco, 32 bancos, decodificador 5 a 32, 128 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP10SW-E3-1B` | Georgia Tech ECE 2020/2030, spring 2010 (SW), examen 3, problema 1.B | sistema 128M x 64 con chips 16M x 16 → `memorias.ampliacion` | 27 líneas de dirección, 4 chips por banco, 8 bancos, decodificador 3 a 8, 32 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP11SW-E3-2B` | Georgia Tech ECE 2020/2030, spring 2011 (SW), examen 3, problema 2.B | sistema 2G x 32 con chips 512M x 8 → `memorias.ampliacion` | 31 líneas de dirección, 4 chips por banco, 4 bancos, decodificador 2 a 4, 16 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP11SW-F-3B` | Georgia Tech ECE 2020/2030, spring 2011 (SW), final, problema 3.B | sistema 512M x 32 con chips 64M x 16 → `memorias.ampliacion` | 29 líneas de dirección, 2 chips por banco, 8 bancos, decodificador 3 a 8, 16 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP12LW-E3-1B` | Georgia Tech ECE 2020/2030, spring 2012 (LW), examen 3, problema 1.B | sistema 1G x 64 con chips 32M x 32 → `memorias.ampliacion` | 30 líneas de dirección, 2 chips por banco, 32 bancos, decodificador 5 a 32, 64 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP14LW-E3-1B` | Georgia Tech ECE 2020/2030, spring 2014 (LW), examen 3, problema 1.B | sistema 256M x 64 con chips 16M x 16 → `memorias.ampliacion` | 28 líneas de dirección, 4 chips por banco, 16 bancos, decodificador 4 a 16, 64 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP19LW-E3-1B` | Georgia Tech ECE 2020/2030, spring 2019 (LW), examen 3, problema 1.B | sistema 8M x 128 con chips 2M x 16 → `memorias.ampliacion` | 23 líneas de dirección, 8 chips por banco, 4 bancos, decodificador 2 a 4, 32 chips | lo mismo | DL-8b memorias | coincide |
| `GT-FA08SL-F-C` | Georgia Tech ECE 2020/2030, fall 2008 (SL), final, problema .C | sistema 512M x 64 con chips 64M x 16 → `memorias.ampliacion` | 29 líneas de dirección, 4 chips por banco, 8 bancos, decodificador 3 a 8, 32 chips | lo mismo | DL-8b memorias | coincide |
| `GT-SP09SW-F-D` | Georgia Tech ECE 2020/2030, spring 2009 (SW), final, problema D | 256M × 8 bytes con chips 16M × 32 → `memorias.ampliacion` | 28 líneas, 2 chips por banco, 16 bancos, decodificador 4 a 16, «2 GBytes» | lo mismo (2^31 bytes) | DL-8b memorias | coincide |
| `GT-12ST-03` | Georgia Tech ECE 2020, problema de práctica `12st_03` (con solución) | acumulador: sumador 100 ns, biestables D (tpd 20, ts 5, th 2), puerta 10 ns → `temporizacion.analizar` | X estable de −105 a −98 ns; Z correcta a 30 ns; periodo mínimo 125 ns | −105, −98, 30, 125 | DL-8b temporización | coincide |
| `HH2E-3-23` | Harris & Harris, *DDCA* 2.ª ed., soluciones impares, ej. 3.23 | tabla 3.2 de la solución (3 estados en 2 bits: 00, 01, 10; entradas A, B; salida Q de Mealy) → `sintesis.sintetizar` (D, códigos no usados como indiferentes) | S'1 = S0B + S1AB, S'0 = S̄1S̄0A, Q = S1AB (mínimas usando 11 como indiferente) | las mismas: iguales en las 16 filas (también las del código 11) y con el mismo número de literales | DL-8 síntesis con indiferentes | coincide |
| `HH2E-3-25` | ídem, ej. 3.25 | tabla 3.4 (5 estados en 3 bits; 011, 110 y 111 libres; entrada A, salida Q de Mealy) → `sintetizar` | S'2 = S̄2S1S̄0 + S2S̄1S0, S'1 = S̄2S̄1S0A, S'0 = A(S̄2S̄0 + S2S̄1), Q = S2S̄1S̄0A + S2S̄1S0Ā | iguales en los 5 códigos usados (la solución no aprovecha los libres; el motor sí: sus ecuaciones son más cortas) | DL-8 síntesis | coincide |
| `HH2E-3-27` | ídem, ej. 3.27 | tabla 3.5: contador Gray de 3 bits (8 estados, salidas = estado) → `sintetizar` | S'2 = S1S̄0 + S2S0, S'1 = S̄2S0 + S1S̄0, S'0 = NOT(S2 ⊕ S1), Q = S | iguales en las 8 filas | DL-8 síntesis | coincide |
| `HH2E-3-29` | ídem, ej. 3.29(c) | tabla 3.6 (4 estados, entradas B, A; salida Z de Mealy) → `sintetizar` | S'1 = B̄A(S̄1 + S0) + BĀ(S1 + S̄0), S'0 = A(S̄1 + S0 + B), Z = BA + S0(A + B) | S'0 y Z iguales; S'1 distinta en 2 filas (00 y 01 con BA = 10), donde el motor sigue la tabla de la solución | DL-8 síntesis | discrepa |
| `HH2E-3-33A` | Harris & Harris, *DDCA* 2.ª ed., soluciones impares, ej. 3.33(a) | red de biestables (tpcq 70, tccq 50, ts 60, th 20 ps) con caminos de 3 XOR y de 1 XOR (100/55 ps) → `temporizacion.analizar` | Tc = 430 ps | 430 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-33B` | ídem, ej. 3.33(b) | la misma red a 2 GHz → `temporizacion.desfase_tolerable` (setup) | t_skew ≤ 70 ps | 70 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-33C` | ídem, ej. 3.33(c) | la misma red → `desfase_tolerable` (hold) | t_skew < 85 ps | 85 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-33D` | ídem, ej. 3.33(d) | circuito mejorado, 2 XOR en todos los caminos → `analizar` y `desfase_tolerable` | Tc = 330 ps; t_skew < 140 ps | 330; 140 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-35A` | ídem, ej. 3.35(a) | cadenas de N CLB (0,61 ns) entre biestables (tpcq 0,72, ts 0,53 ns) a 40 MHz → `analizar` de cada cadena | N = 38 | 38 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-35B` | ídem, ej. 3.35(b) | un CLB (tcd 0,3 ns), tccq 0,5, th 0 → `desfase_tolerable` (hold) | t_skew < 0,8 ns | 0,8 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-37` | ídem, ej. 3.37 | 1 GHz, N = 0,5, T0 = 110 ps, ts = 70 ps, τ = 100 ps, MTBF de 50 años → `mtbf_sincronizador`, `etapas_necesarias` | 5,0·10⁻⁶ y 4,6·10⁻¹⁰ fallos/s; 2 ciclos de espera | 5,0·10⁻⁶; 4,6·10⁻¹⁰; 3 etapas = 2 ciclos | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-39` | ídem, ej. 3.39 | MTBF × 10 con τ = 30 ps → `resolucion_para_mtbf` (diferencia) | el ciclo crece 69 ps | 69,08 → 69 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-5-57B` | ídem, ej. 5.57(b) | LE + cable (381 + 246 ps) entre biestables (tpcq 199, ts 76 ps) → `analizar` | Tc = 902 ps | 902 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-5-57C-SKEW` | ídem, ej. 5.57(c) | el mismo camino (tccq 199, tcd 627, th 0) → `desfase_tolerable` (hold) | t_skew < 826 ps | 826 | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-5-57C-HOLD` | ídem, ej. 5.57(c) | el mismo camino con 3 ns de desfase → `analizar(...).hold_ok` | «3 ns is less than 826 ps, so there is no hold time violation» | hold incumplido (3000 > 826) | DL-8b temporización y metaestabilidad | discrepa |
| `HH2E-5-57C-TC` | ídem, ej. 5.57(c) | el mismo camino con 3 ns de desfase por el lado del setup → restricción de setup de `analizar` | Tc = 3,902 ns | 3902 ps | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-5-59` | ídem, ej. 5.59 | cadenas de N LE + cable a 100 MHz → `analizar` de cada cadena | N = 15 | 15 | DL-8b temporización y metaestabilidad | coincide |
| `WUSTL-T-EX1` | WUSTL CSE 260M (2013), «Timing», ejercicio 1 | máquina de estados: lógica de estado siguiente 3 ns, banco de biestables (1,5 ns, setup 1,5 ns), desfase 0,5 ns → `temporizacion.con_desfase` | 1,5 + 3 + 1,5 + 0,5 = 6,5 ns | 6,5 | DL-8b temporización con desfase | coincide |
| `WUSTL-T-EX2A` | ídem, ejercicio 2 | figura: s0 y s1 (setup 2, hold 0,5, 1–3 ns), bloques 1–5, 0–3 y 2–4 ns, desfase 0,3 → `con_desfase(...).hold_ok` | «There are no hold time violations» | sin violaciones | DL-8b temporización con desfase | coincide |
| `WUSTL-T-EX2B` | ídem, ejercicio 2 | la misma red → `con_desfase(...).periodo_minimo` | 3 + 5 + 2 + 0,3 = 10,3 ns | 10,3 | DL-8b temporización con desfase | coincide |
| `WUSTL-T-EX2C` | ídem, ejercicio 2 | la misma red → `analizar(...).setup_por_entrada["B"]` | «it must be stable by 3+2=5 ns before the clock rises» | 7 ns (camino de 5 ns + setup 2) | DL-8b temporización con desfase | discrepa |
| `WUSTL-T-EX2D` | ídem, ejercicio 2 | la misma red → `analizar(...).tpd_salida["X"]` | 3 + 4 = 7 ns después del flanco | 7 | DL-8b temporización con desfase | coincide |
| `WUSTL-T-EX3A` | ídem, ejercicio 3 | α = 50 µs, T0 = 3 ns, τ = 2 ns, T = 10 ns → `metaestabilidad.mtbf_periodos` | 24 735 × 10⁻⁶ s (tolerancia 1 × 10⁻⁶ s: la solución trunca la última cifra) | 0,0247355 s | DL-8b temporización y metaestabilidad | coincide |
| `WUSTL-T-EX3B` | ídem, ejercicio 3 | los mismos datos, MTBF de 10 años, al ns → `metaestabilidad.periodo_para_mtbf` | unos 54 ns | 54 ns | DL-8b temporización y metaestabilidad | coincide |
| `WUSTL-T-EX3C` | ídem, ejercicio 3 | ídem con 10 000 años | unos 67 ns | 67 ns | DL-8b temporización y metaestabilidad | coincide |
| `HH2E-3-33A-STA` | ídem HH2E-3-33A, por otra entrada | la misma red con `sta.ff`/`sta.comb` y un reloj P de referencia → `sta.periodo_exacto` | Tc = 430 ps | 430 | DL-8b temporización con fases | coincide |
| `HH2E-5-57B-STA` | ídem HH2E-5-57B, por otra entrada | el mismo camino con `sta` → `periodo_exacto` | Tc = 902 ps | 902 | DL-8b temporización con fases | coincide |
| `WUSTL-T-EX2B-STA` | ídem WUSTL-T-EX2B, por otra entrada | la misma figura con `sta` e incertidumbre de reloj 0,3 → `periodo_exacto` | 10,3 ns | 10,3 | DL-8b temporización con fases | coincide |
| `WUSTL-T-EX1-STA` | ídem WUSTL-T-EX1, por otra entrada | la misma figura con `sta`, incertidumbre 0,5 → `periodo_exacto(..., solo_setup=True)` | 6,5 ns | 6,5 | DL-8b temporización con fases | coincide |
| `HH2E-5-57C-TC-STA` | ídem HH2E-5-57C-TC, por otra entrada | el mismo camino con `sta`, incertidumbre 3000 ps → `periodo_exacto(..., solo_setup=True)` | Tc = 3,902 ns | 3902 ps | DL-8b temporización con fases | coincide |
| `TI-SDYA006-EQ2` | Texas Instruments, SDYA006 «Metastable Response in 5-V Logic Circuits» (feb. 1997), ec. (1)–(2) | fclk = 1 MHz, fin = 1 kHz, td = 30 ps, sin tiempo de espera → `metaestabilidad.mtbf` (t_r = 0, sin τ) | 33,3 s (la ec. escribe «1 Hz»: errata; el resultado es el de 1 kHz) | 33,3 s | DL-8b temporización y metaestabilidad | coincide |
| `TI-SDYA006-EQ9` | ídem, ec. (8)–(9) | lecturas de la recta 74ALS de la fig. 8 (medidas, fclk 1 MHz, fin 500 kHz): 10⁻² s a 10,5 ns y 10² s a 19,5 ns → `metaestabilidad.ajustar_mtbf` (pendiente) | T = 1,02/ns | 1,02/ns (1,0234 sin redondear) | DL-8b temporización y metaestabilidad | coincide |
| `TI-SDYA006-EQ11` | ídem, ec. (10)–(11) y tabla 1 | las mismas lecturas → `ajustar_mtbf` (T0) | To = 8,7 × 10⁻⁶ s (tolerancia relativa 11 %: TI redondea T a 1,02 antes, lo que mueve To hasta un 10,2 %, más un 0,6 % de redondeo de To) | 9,28 × 10⁻⁶ s (6,7 %) | DL-8b temporización y metaestabilidad | coincide |
| `TI-SDYA006-EQ16` | ídem, ec. (14)–(16) | SN74ALS74 (T = 1,0/ns, To = 8,8 × 10⁻⁶ s), fclk 25 MHz y tsu 15 ns como en la ec. (15), fin 10 kHz → `mtbf_sincronizador(..., pendiente=)` | 3273 s ≈ 54 min | 32 729 s | DL-8b temporización y metaestabilidad | discrepa |
| `TI-SDYA006-AS74` | ídem, tras la ec. (16) | los mismos datos con SN74AS74 (tabla 1: T = 4,0/ns, To = 1,4 × 10³ s) | 2,4 × 10²¹ años | 2,4 × 10²¹ años (2,435) | DL-8b temporización y metaestabilidad | coincide |

DL-12 (corrector «circuito digital», `domain/digital/ejercicios.py`; prueba `tests/test_dl12_validacion_oficial.py`). Las transcripciones son las de DL-0, DL-1 y DL-2 (se importan). En los circuitos el esquema del enunciado se entrega como circuito y la salida pedida es la respuesta oficial; en las expresiones el dato del enunciado es la salida pedida y la respuesta oficial es la entrega, con forma mínima. Coincide = veredicto «correcto».

| Id | Fuente / ejercicio | Entrada al motor | Oficial | Motor | Tipo | Resultado |
|---|---|---|---|---|---|---|
| `T04-P1A-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P1.A | esquema `NAND(NOR(NOR(A, B'), AND(A, B)), OR(A, B))` dibujado puerta a puerta → `corregir_circuito` | 1101 | correcto (6 puertas) | DL-12 corrector | coincide |
| `T05-P1C-DL12` | MIT 6.004 S09, tutorial 5 (Synthesis of combinational logic) sol. P1.C (MUX 4:1, selección A,B; datos C', C, 1, C) | esquema `A'*B'*C' + A'*B*C + A*B'*1 + A*B*C` dibujado puerta a puerta → `corregir_circuito` | 10011101 | correcto (10 puertas) | DL-12 corrector | coincide |
| `T04-P2D-a-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P2.D (a) | esquema `NAND(NAND(A', B), AND(B, C'))` dibujado puerta a puerta → `corregir_circuito` | A'*B + B' + C | correcto (5 puertas) | DL-12 corrector | coincide |
| `T04-P2D-b-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P2.D (b) | esquema `NAND(NAND(A', C), NAND(B', C))` dibujado puerta a puerta → `corregir_circuito` | A'*C + B'*C | correcto (5 puertas) | DL-12 corrector | coincide |
| `T04-P2D-c-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P2.D (c) | esquema `OR(NAND(A', C)', NAND(B, C')')` dibujado puerta a puerta → `corregir_circuito` | A'*C + B*C' | correcto (7 puertas) | DL-12 corrector | coincide |
| `T04-P2D-d-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P2.D (d) | esquema `OR(AND(A', B), AND(A, C', D), AND(A, B', C))` dibujado puerta a puerta → `corregir_circuito` | A'*B + A*C'*D + A*B'*C | correcto (7 puertas) | DL-12 corrector | coincide |
| `T04-P2D-e-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P2.D (e) | esquema `OR(AND(A', D'), OR(AND(B, C), AND(D', B)))` dibujado puerta a puerta → `corregir_circuito` | A'*D' + B*C + B*D' | correcto (7 puertas) | DL-12 corrector | coincide |
| `T03-P2B-DL12` | MIT 6.004 S09, tutorial 3 (CMOS) sol. P2.B (desconexión PARALLEL(SERIES(A,D),SERIES(B,C))) | esquema `NOT(OR(AND(A, D), AND(B, C)))` dibujado puerta a puerta → `corregir_circuito` | A'*B' + A'*C' + B'*D' + C'*D' | correcto (4 puertas) | DL-12 corrector | coincide |
| `T03-P2B-POS-DL12` | MIT 6.004 S09, tutorial 3 (CMOS) sol. P2.B (forma producto) | esquema `NOT(OR(AND(A, D), AND(B, C)))` dibujado puerta a puerta → `corregir_circuito` | (A' + D')*(B' + C') | correcto (4 puertas) | DL-12 corrector | coincide |
| `T03-P3A-DL12` | MIT 6.004 S09, tutorial 3 (CMOS) sol. P3.A (desconexión SERIES(A,B) en paralelo con C) | esquema `NOT(OR(AND(A, B), C))` dibujado puerta a puerta → `corregir_circuito` | A'*C' + B'*C' | correcto (3 puertas) | DL-12 corrector | coincide |
| `W17-P1-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P1 (tabla de 16 filas) | dato `T:1111111111101010`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A' + D' + B'*C' | correcto (4 literales) | DL-12 corrector | coincide |
| `W17-P3-F-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P3 (F) | dato `T:11011001`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*B' + B*C + B'*C' | correcto (6 literales) | DL-12 corrector | coincide |
| `W17-P3-G-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P3 (G) | dato `T:11101010`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*B' + C' | correcto (3 literales) | DL-12 corrector | coincide |
| `W17-P5-C-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P5.C (forma simplificada) | dato `(A + B*C)'`; entrega la respuesta oficial, forma `pos_minima` → `corregir_expresion` | A'*(B' + C') | correcto (3 literales) | DL-12 corrector | coincide |
| `W17-P5-E-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P5.E (forma simplificada) | dato `(A + B)' + (B + C)' + (A + C)'`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*B' + B'*C' + A'*C' | correcto (6 literales) | DL-12 corrector | coincide |
| `W17-P5-F-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P5.F (forma simplificada) | dato `((A + C)*B)'`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*C' + B' | correcto (3 literales) | DL-12 corrector | coincide |
| `W17-P6-A-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P6.A | dato `A' + B'*C' + A*B*C'`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A' + C' | correcto (2 literales) | DL-12 corrector | coincide |
| `W17-P7-A-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P7.A (puerta de minoría) | dato `T:11101000`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*B' + A'*C' + B'*C' | correcto (6 literales) | DL-12 corrector | coincide |
| `W17-P8-B-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P8.B | dato `T:00100110`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A*B'*C + B*C' | correcto (5 literales) | DL-12 corrector | coincide |
| `W17-P9-A-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P9.A (B = B_IN) | dato `T:01110001`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | X'*B + Y*B + X'*Y | correcto (6 literales) | DL-12 corrector | coincide |
| `W17-P10-B-DL12` | MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas P10.B | dato `A'*C' + A*B' + B'*C'`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*C' + A*B' | correcto (4 literales) | DL-12 corrector | coincide |
| `T05-P1B-DL12` | MIT 6.004 S09, tutorial 5 (Synthesis of combinational logic) sol. P1.B | dato `Σ:10011101`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | B'*C' + A*B' + B*C | correcto (6 literales) | DL-12 corrector | coincide |
| `T05-P1D-DL12` | MIT 6.004 S09, tutorial 5 (Synthesis of combinational logic) sol. P1.D (NOT F) | dato `Σ:01100010`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | B*C' + A'*B'*C | correcto (5 literales) | DL-12 corrector | coincide |
| `T05-P2A-A-DL12` | MIT 6.004 S09, tutorial 5 (Synthesis of combinational logic) sol. P2.A (A) | dato `(A + B)'`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*B' | correcto (2 literales) | DL-12 corrector | coincide |
| `T05-P2A-B-DL12` | MIT 6.004 S09, tutorial 5 (Synthesis of combinational logic) sol. P2.A (B) | dato `A*B*C + A'*B*C + A'*B'*C + A'*B*C' + A*B'*C + A*B*C'`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | B + C | correcto (2 literales) | DL-12 corrector | coincide |
| `T04-P6A-MIN-P4-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P6.A (SOP mínima de P4) | dato `Σ:0000000000110010`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A2*B2*B1' + A2*A1'*B2 | correcto (6 literales) | DL-12 corrector | coincide |
| `T04-P6A-MIN-P2-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P6.A (SOP mínima de P2) | dato `Σ:0000001101010110`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A2*B2'*B1 + A2*A1'*B1 + A1*B2*B1' + A2'*A1*B2 | correcto (12 literales) | DL-12 corrector | coincide |
| `T04-P3B-P1-SIMP-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P3.B (P1 = A + B) | dato `Σ:00111111`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A + B | correcto (2 literales) | DL-12 corrector | coincide |
| `T04-P3B-P0-SIMP-DL12` | MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol. P3.B (P0 = A + B'C) | dato `Σ:01001111`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A + B'*C | correcto (3 literales) | DL-12 corrector | coincide |
| `T03-P2B-SOP-DL12` | MIT 6.004 S09, tutorial 3 (CMOS) sol. P2.B (de la forma producto a la SOP) | dato `(A' + D')*(B' + C')`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*B' + A'*C' + B'*D' + C'*D' | correcto (8 literales) | DL-12 corrector | coincide |
| `T03-P3A-SOP-DL12` | MIT 6.004 S09, tutorial 3 (CMOS) sol. P3.A | dato `NOT(OR(AND(A, B), C))`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*C' + B'*C' | correcto (4 literales) | DL-12 corrector | coincide |
| `T05-P4B-DL12` | MIT 6.004 S09, tutorial 5 (Synthesis of combinational logic) sol. P4.B (red de desconexión A·(B+C) en paralelo con C·D) | dato `NOT(OR(AND(A, OR(B, C)), AND(C, D)))`; entrega la respuesta oficial, forma `sop_minima` → `corregir_expresion` | A'*C' + A'*D' + B'*C' | correcto (6 literales) | DL-12 corrector | coincide |

DL-12, ejercicios **secuenciales** (`digital-seq-exercise/1`, `application/digital_ejercicios_seq.py`; prueba `tests/test_dl12_validacion_oficial_seq.py`). Enunciado: la FSM de la fuente (las mismas transcripciones que DL-8, escritas en texto). Entrega: el circuito de las ecuaciones oficiales de biestables D y salidas, una puerta por operador, con los biestables en el código que la solución da al estado inicial. Respuesta oficial: el circuito implementa la máquina (veredicto «correcto»); el corrector lo decide con `fsm_de_esquema` y `distinguir_esquema`. Hay además un control negativo (otro código inicial y otra ecuación de salida → «incorrecto»), que no es un caso oficial.

| Id | Fuente / ejercicio | Entrada al motor | Oficial | Motor | Tipo | Resultado |
|---|---|---|---|---|---|---|
| `T07-P2C-DL12` | MIT 6.004 S09, tutorial 7, P2 (diagrama de P2.A, ecuaciones de P2.C) | FSM Moore N0/N1/N2 (entrada b, luz L) y circuito de L = S1'S0', S1' = S1'S0b' + S1S0'b, S0' = S1'S0'b + S1S0'b' (inicial 00) → `corregir` | correcto | correcto | DL-12 corrector secuencial | coincide |
| `HH2E-3-23-DL12` | Harris & Harris, *DDCA* 2.ª ed., ej. 3.23 (soluciones impares) | FSM Mealy S0/S1/S2 (A, B; Q) y circuito de S'1 = S0B + S1AB, S'0 = S̄1S̄0A, Q = S1AB (inicial 00) → `corregir` | correcto | correcto | DL-12 corrector secuencial | coincide |
| `HH2E-3-25-DL12` | ídem, ej. 3.25 (tabla 3.4) | FSM Mealy de 5 estados (A; Q) y circuito de S'2 = S̄2S1S̄0 + S2S̄1S0, S'1 = S̄2S̄1S0A, S'0 = A(S̄2S̄0 + S2S̄1), Q = S2S̄1S̄0A + S2S̄1S0Ā (inicial 000) → `corregir` | correcto | correcto | DL-12 corrector secuencial | coincide |
| `HH2E-3-27-DL12` | ídem, ej. 3.27 (contador Gray de 3 bits) | FSM Moore de 8 estados sin entradas (Q2 Q1 Q0 = estado) y circuito de S'2 = S1S̄0 + S2S0, S'1 = S̄2S0 + S1S̄0, S'0 = (S2 ⊕ S1)' (inicial 000) → `corregir` | correcto | correcto | DL-12 corrector secuencial | coincide |

Excluido: HH2E-3-29 (su ecuación impresa de S'1 contradice la tabla de la propia solución; no hay una respuesta oficial única). En alcance 4, coinciden 4, discrepan 0, sin soporte 0, excluido 1.
Nota: T04-P6A-MIN-P4 y -P2 son dos partes del mismo apartado; T04-P3B-P*-SIMP reutilizan la
tabla de P3.A con otra tarea (canónica frente a simplificada). En W17-P9 la variable B_IN se
escribe `B` en la prueba (el lector no admite nombres de varias letras).

**Discrepancia W17-P10-C.** El enunciado define G = A'·C' + A·B' + B'·C'. Con B = 1 los dos
últimos términos valen 0 y queda G(A,1,C) = A'·C' = NOR(A, C); la respuesta manuscrita dice
`G(A,1,C) == NAND(A,C)`. El oráculo de Python de la prueba da lo mismo que el motor. Parece un
desliz de la solución (la conclusión, «G es universal», sigue siendo cierta porque NOR también
lo es), pero se cuenta como discrepancia y la prueba queda como `xfail` estricto: si algún día
coincidiera, la prueba fallaría y habría que revisarla.

**Discrepancia OAK5736-HW1-P5-S6.** Para 0x90BEE950 la solución escribe la mantisa
1.0111110111010010101 y la valora en 1.491486191, de donde −1.491486191 × 2^−94 =
−7.53008094 × 10^−29. Pero 1.0111110111010010101₂ = 1.4914951324…, y el valor es
−7.5301260820 × 10^−29: lo da el motor y lo da también la FPU (`struct`). Parece un desliz de
la solución al pasar la mantisa a decimal; se cuenta como discrepancia y la prueba queda como
`xfail` estricto.

**Discrepancia HH2E-5-57C-HOLD.** La solución calcula bien la cota de hold, t_skew < 826 ps,
y luego concluye «3 ns is less than 826 ps, so there is no hold time violation». Pero
3 ns = 3000 ps > 826 ps: con ese desfase el hold falla (lo dice el motor y lo dice la propia
cota). Parece un desliz de la solución; se cuenta como discrepancia y la prueba queda como
`xfail` estricto. El periodo que da después (3,902 ns, solo por el lado del setup) sí coincide
(HH2E-5-57C-TC).

**Discrepancia WUSTL-T-EX2C.** En la figura del ejercicio 2 la línea de B tiene un punto de
unión con la que entra al bloque de arriba (1–5 ns), y la propia solución dice «Input B has a
maximum delay path of 5 ns». Con ese camino y setup 2, B tiene que estar estable 5 + 2 = 7 ns
antes del flanco, que es lo que da el motor; la solución escribe «3+2=5 ns», que es el camino
de B por el bloque de abajo (3 ns). Parece un desliz de la solución (si el punto de unión no
existiera, el 5 sería correcto, pero entonces lo sería también su «maximum delay path» de
3 ns, no de 5). Se cuenta como discrepancia y la prueba queda como `xfail` estricto.

## 4. Excluidos (con motivo)

| Ejercicio | Motivo |
|---|---|
| Tut. 4 P2.A | la entrada (esquema) y la respuesta son la misma expresión: sería tautológico |
| Tut. 4 P7 | configuración de una FPGA: respuesta en texto, no la produce el motor (P2.B–C entran desde el cierre de DL-2) |
| Tut. 3 P1.A, P2.A, P4–P5, P7 | esquemas de transistores y cuestiones eléctricas: fuera del laboratorio lógico |
| Tut. 3 P1.B | la respuesta es la propia red de entrada negada; tautológico |
| Tut. 5 P3 | mapas de Karnaugh con indiferentes: la solución publicada **no imprime la respuesta** (revisado en las dos copias del PDF en el zip); sin respuesta oficial no hay caso |
| Hoja 2017 P2 | la función sale de una red de transistores (lectura eléctrica, fuera del laboratorio lógico) |
| Hoja 2017 P4, P5 (elección de PU/PD) | la respuesta es qué red de transistores comprar; solo las formas simplificadas de P5.C, E y F entran como casos |
| Hoja 2017 P9.C | conexión de un MUX: respuesta en un dibujo, no la produce el motor |
| Tut. 5 P6.A, C, E y P7 | P6.A y P6.C tratan de la lectura de líneas y de picos (tiempos, DL-5); P6.E compara transistores; P7 pide dibujar transistores |
| Tut. 5 P2.B–E | preguntas teóricas de respuesta en texto |
| UW-Madison 552 HW5, 3 | coma flotante de 12 bits con exponente en exceso 16 y el exponente 00000 tratado como normal: no es un formato tipo IEEE (el motor usa sesgo 2^(X−1) − 1 y subnormales), así que el motor no puede plantearlo sin cambiar de semántica |
| CSUN COMP 222 hoja de Booth, ejercicios 6 × 4 y 6 × −4 | la hoja no trae la solución |
| Pitt CS 0447 examen 2, 1, 3, 5, 9 y siguientes | respuestas en texto o sobre hardware de la ALU (no las produce el motor) |
| MTSU Quiz 8, 4.1 y 8.4 | «rodea los bits de paridad» y una condición en texto |
| TUM tut. 5, 1.a y 1.g (argumento) y problema 2 | la longitud del CRC es la definición (grado del generador); el argumento de 1.g y el problema 2 (conmutadores) son texto |
| Oakland ECE-4710 parcial, 3.D (palabra de 32 bits) | divide los significandos truncando a 4 bits fraccionarios: no es IEEE 754 (la división IEEE de 0x7BB80000 entre 0xC9400000 no da 0xF1F00000); entra solo la división de significandos (P3D-SIG) |
| Oakland ECE-4710 parcial, 4 | máquina de estados y cronograma (otros laboratorios) |
| UBC parcial 1 (2022), 4 y quiz 1 (2022), 3 | orden de transmisión lsb-first de bytes: la calculadora no serializa |
| CMU 15-213, resto de problemas de esos exámenes | enteros en C, ensamblador, pila, cachés (otros cursos) |
| UBC lec5 (ejercicios rellenados a mano) | formas de onda dibujadas a mano: no se transcriben con seguridad |
| UBC quiz 2, 1 | probabilidad de error con ruido gaussiano: no es de este laboratorio |
| UCSD CSE 123 HW1, 2–6 y 8 | tiempos de red, Shannon, capas y entramado HDLC: fuera del laboratorio (en 6 las formas de onda no vienen dibujadas en la solución) |
| Tut. 7 (2009) P1, P4, P5.C–D, P6.C–G | P1 y P6 son rompecabezas sobre dibujos o ROM parciales (respuesta = completar el dibujo); P4 pide longitudes de secuencias sobre un diagrama con arcos omitidos; P5.C–D son decisiones de diseño (qué hacer con los estados no usados) |
| Hoja FSM 2017, P1.B y P5.B | completar un diagrama y una tabla a partir de pistas: la respuesta es la propia máquina (el motor no adivina el dibujo) |
| Hoja FSM 2017, P7 (metaestabilidad) y tutorial 8 de 2009 | preguntas conceptuales de metaestabilidad y sincronizadores con respuesta en texto (fiabilidad sí/no, por qué). DL-8b calcula el MTBF con la fórmula de los libros, pero ninguna de estas fuentes trae un MTBF numérico que comparar |
| Kuphaldt, *Latch Circuits* y *Memory Devices*, el resto | respuestas solo en imagen (tablas de verdad, cronogramas, montajes 1k × 8 y 2k × 4), preguntas de definición o de investigación («I’ll let you research»), averías, relés y elección de tecnología (EPROM, Flash) |
| Kuphaldt, el resto de las tres hojas | respuestas solo en imagen (cronogramas, circuitos), preguntas de averías o de texto, y divisores (Counters Q21, Q34) cuyos módulos solo se deducen de la propia respuesta (sería tautológico). Q31–Q33 (sentido y sincronía de contadores de 2 bits) tienen respuesta en texto pero el circuito es una imagen sin describir |
| 6.004 2009 quiz 2, 1.A–C, 2, 3.B (como dibujo) y 4 | 1.A setup de un latch de MUX (no hay latch de MUX laxo en el motor); 1.B–C y 4 son de segmentación (pipelines, otro tema); 2 es de fiabilidad con respuesta sí/no en texto. De 3.B entra la comparación de la máquina (Q09B-P3B), no el dibujo |
| Hoja secuencial 2017, P3 | contador descendente con decrementador en cadena: el camino de la solución depende de la estructura interna del decrementador, que no se transcribió con seguridad |
| CSUN quiz 1, 7–8 y 6.004 2009 quiz 1, resto | preguntas de fórmula o de texto, o teoría de la información y CMOS (otros laboratorios) |
| Georgia Tech ECE 2020/2030, partes C de memoria (dibujos) | la respuesta es marcar en un dibujo («place a star») o completar un esquema: no la produce el motor |
| Georgia Tech, sp19 problema 2.A y otras tablas de latches | la tabla de verdad está en una imagen; no se transcribió con seguridad |
| Georgia Tech, resto de los exámenes y PDF su13/su14 | otros temas (camino de datos, Karnaugh, ensamblador: otros laboratorios) y escaneos manuscritos |
| WUSTL CSE 260M «Timing», ejemplo del comparador secuencial y transparencias «Question» | el comparador es un ejemplo resuelto cuya figura (puertas y conexiones) no se lee con seguridad en el PDF; las preguntas «Question» (tipo test y de razonar) no traen respuesta |
| Weste y Harris, *CMOS VLSI Design*, 3.ª ed., soluciones impares 7.5, 7.9, 7.11 y 7.19 (latches y préstamo) | la solución está publicada pero el enunciado y la figura solo están en el libro: no se pueden transcribir los datos, y una respuesta sin enunciado no es un caso |
| Harris & Harris, *DDCA* 2.ª ed., resto de las soluciones impares del cap. 3 y 5.55 | diagramas de estados por dibujar (la respuesta es el dibujo; 3.23–3.29 sí entran por sus tablas y ecuaciones), tamaños de ROM cuyo número de entradas sale del enunciado (no está en el PDF) y respuestas en texto o en HDL |
| Texas Instruments SDYA006, tabla 1 (las otras nueve familias) y fig. 8 | constantes ajustadas por TI a las rectas de la figura sin cálculo mostrado: la única forma de contrastarlas sería leer la figura a ojo, y eso no es una respuesta oficial; tampoco se transcribe la ec. (12), que repite las constantes de la ec. (11) |
| Harris & Harris, *DDCA* 2.ª ed., cap. 5: 5.3, 5.17 y la Y de 5.51 | 5.3 y 5.17 son texto; la función Y de 5.51 aparece en los listados de terceros como «AB + BD» sin que se vea si lleva barra (la figura corresponde a AB + B̄D): sin el libro no se puede transcribir (5.55, con el cap. 3, en la fila anterior). De 5.25 a 5.39 son de números (5.29 y 5.35 entran por DL-6). 5.1, 5.5, 5.7–5.15, 5.19, 5.21, 5.23, 5.41(a–d), 5.43, 5.45, 5.47, 5.51 (X, Z) y 5.53 entran por DL-9 |
| BLIF (2005), §4, segundo ejemplo de `.latch` («a very simple sequential circuit») | contradictorio en la fuente: declara `in` en `.inputs` y a la vez lo conduce `.latch out in 0` (dos conductores para una red). El motor lo rechaza (falla cerrado; `test_ejemplo_del_lazo_se_rechaza`) |
| espresso(5), ejemplos 1–3 | el 1 (sumador de 2 bits en mintérminos) no trae resultado aparte de la propia tabla de entrada (sacar la suma la haría el test); su variante con `.pair` y los ejemplos 2 y 3 (`.mv`, `.kiss`) usan variables multivaluadas, que el lector no admite (error explícito) |

## 5. Pendiente

- DL-11 (lectura de imágenes) tiene su propio catálogo de regla 11, aparte de este recuento: `DIGITAL_DL11_MATRIX.md` §3 (22 recortes de los mismos PDF de 2009: 20 coinciden, 2 discrepan; 6 fuera del alcance del lector que no dan lectura). No se suma aquí porque lo que se valida es la lectura de la imagen, no el álgebra; su prueba (`tests/test_dl11_validacion_oficial.py::test_recuento`) comprueba que aquel catálogo y la prueba digan lo mismo.

- DL-6: IEEE 754 tiene 12 casos oficiales (CSE 351), pero solo de codificar, decodificar
  y suma/resta/producto en single y en un minifloat con redondeo al par: ninguno de división,
  de otros modos de redondeo, de subnormales ni de NaN con carga. Gray, BCD (8421, 2421,
  exceso 3), Hamming, Booth y la división entera ya tienen casos oficiales; en la tercera
  vuelta entran coma fija, CRC, códigos de línea (Manchester diferencial, NRZI con relleno),
  temporización y la decodificación de subnormales, double y NaN; en la cuarta, aritmética en
  coma fija, rango dinámico, UTF-8, la codificación de subnormales, el redondeo hacia arriba,
  el truncado y una operación con un subnormal. **Sin caso oficial** siguen la suma BCD, el
  la asignación de pesos 7-4-2-1-0 del código 2-de-5 (en la quinta vuelta entran sus 10
  palabras, su no linealidad y sus distancias, de Bremen, y una codificación BCD de Utah), la división IEEE correctamente redondeada, los modos «hacia −∞» y
  «al más cercano, empates lejos del cero», y la propagación de la carga de un NaN en una
  operación (búsquedas del 2026-11-29: apuntes sin solución, soluciones de pago o de usuarios;
  las páginas de deberes de Iowa State rechazan la descarga automática); se validan con
  oráculos internos (``struct``, ``numpy``, ``binascii``, aritmética entera).

- Casos de **exámenes**: desde DL-8b entra el quiz 2 de 2009 (7 casos); siguen faltando
  exámenes de otras fuentes (p. ej. de la universidad del usuario).
- DL-8b **sin caso oficial** tras la cuarta vuelta: frecuencia máxima de un contador de
  rizado con tpd dados (solo se encontró en páginas comerciales de preparación de exámenes, no
  oficiales; 2026-12-04, otra búsqueda: Testbook y Byju's son comerciales; el apunte de
  contadores de WUSTL JEE 2600 da 403; el parcial 2 de Berkeley CS 150 de 1991 (HKN) solo
  trae enunciados, y su frecuencia máxima es de una máquina genérica en símbolos; la
  práctica de Georgia Tech ECE 2020 «12st_03» pide la de un sumador, en símbolos; la hoja 5
  de UBC ELEC 379 es análisis de tiempos de un bus CPU–RAM–Flash, fuera del motor; las hojas
  de respuestas de laboratorio de Iowa State CPRE 281 rechazan la descarga automática),
  estados transitorios con tiempos, maestro-esclavo de puertas (D y JK), el
  comportamiento de RAM/ROM/FIFO ciclo a ciclo, el modelo de salidas posibles
  del sincronizador, el modelo de resolución en tiempo continuo (`sincronizador_continuo`,
  séptima tanda: modelo propio, solo comprobado contra la ley exponencial y el MTBF; las
  medidas de TI SDYA006 no miden el tiempo de resolución frente al instante del cambio) y
  el modelo de ruido (`resolucion_con_ruido`), las lecturas conservadora y enumerada de pulsos estrechos (la
  séptima vuelta volvió a buscar la frecuencia máxima de rizado sin encontrar fuente
  oficial), la temporización con latches y fases (novena vuelta: el único problema
  resuelto encontrado, Berkeley EE251B 2024, pide inicio de sesión y no se usó), los
  relojes de periodos distintos y el latch D del lienzo (décima vuelta: no se buscó caso
  nuevo; solo oráculos internos), las entradas y salidas externas con restricción **de
  `sta`** (`entrada_ext`, `salida_ext`) y el periodo exacto con fases (2026-12-04: en las
  soluciones impares de Harris & Harris, 2.ª ed., no hay ejercicios de ese tipo; solo
  oráculos internos y el motor de eventos; en la duodécima vuelta WUSTL valida el requisito
  de una entrada y el cambio de una salida, pero en `temporizacion`, de un reloj y sin
  restricción externa, no en `sta`; desde la quinta tanda tres ejercicios de biestables
  pasan también por `sta`, filas `-STA`, sin latches ni varias fases; en la sexta, dos más
  con el periodo solo por el setup; la búsqueda de la sexta tanda —UBC ELEX 7660, cuya
  solución son sentencias SDC y no tiempos, y Berkeley EE251B, tras CalNet— no dio casos de
  `set_input_delay`/`set_output_delay` ni de latches), los **latches** (desde el 2026-12-23, diez respuestas de la 4.ª ed. de Weste y Harris, fuera de este recuento: `DIGITAL_DL8_MATRIX.md`, § 2 bis; antes, las únicas soluciones encontradas,
  Weste y Harris 7.5–7.19, no traen enunciado; §4; búsqueda del 2026-12-04 por la tarde:
  la solución de Berkeley EE251B HW3 2024 sigue pidiendo inicio de sesión, la de Purdue
  ECE559 (2009, examen 2) y la de UC Davis EEC118 (2011, hw5) son de latches a nivel de
  transistor, y la hoja ps9 de Harris (HMC) no trae solución), la incertidumbre de reloj de `sta`
  (WUSTL valida el desfase en `temporizacion.con_desfase`, de un reloj), la red
  leída del lienzo, la ventana exacta del maestro-esclavo y las plantillas de
  enunciado propio. Desde la cuarta vuelta la organización cuadrada de DRAM, los sistemas de
  memoria con bancos y un problema de temporización sí tienen casos (Georgia Tech).
  Quinta vuelta (2026-12-03): se revisaron los problemas de contadores de los exámenes de
  Georgia Tech descargados (contadores «divide by N» con celdas de conmutación): la
  respuesta es un dibujo (el detector de cuenta máxima), así que no entran. Una búsqueda de
  soluciones oficiales de MTBF solo encontró enunciados sin solución y apuntes.
  Sexta vuelta: el **MTBF numérico** y el desfase de reloj tolerable ya tienen casos
  oficiales (Harris & Harris, ej. 3.37, 3.39, 3.33, 3.35 y 5.57). Contadores de
  rizado, preset/clear, desplazamiento, antirrebote, registro universal (solo sus cuatro
  modos de entrada/salida), anillo, latches y el dimensionado y la ampliación de memorias sí
  tienen casos (Kuphaldt).
  Lo demás se valida solo con los oráculos internos de `tests/test_dl8b_secuencial.py`.
- Ejercicios oficiales **con indiferentes** y respuesta impresa: desde el 2026-12-04 hay uno,
  HH2E-3-23 (indiferente por un código de estado no usado, en síntesis de FSM). Sigue sin
  haber un mapa de Karnaugh oficial con indiferentes explícitos y respuesta impresa (la de
  Tut. 5 P3 no la trae).
- **Testabilidad (fallos stuck-at, ATPG)**: no se ha encontrado un ejercicio oficial resuelto
  verificable (búsqueda del 2026-11-28: solo enunciados sin solución o soluciones subidas por
  usuarios). La ATPG se valida solo con oráculos internos (simulación exhaustiva de fallos).
- Multisalida y síntesis NAND/NOR con un circuito oficial de referencia (solo T05-P2E cuenta
  puertas, y como cota).
