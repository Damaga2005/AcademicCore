# Diseño Digital: validación del motor contra soluciones oficiales (AGENTS.md, regla 11)

Catálogo creado el 2026-11-27 en la fase DL-0. Cada fila con «coincide» significa: **el motor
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

En los tres, la respuesta oficial se evalúa dos veces: con el lector del motor y con un oráculo de
Python escrito en la prueba (si discrepan, la prueba falla).

## 2. Recuento (medido el 2026-11-27)

Comando: `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider`

| Categoría | Casos |
|---|---:|
| En el alcance | 31 |
| Con soporte y coinciden | 31 |
| Con soporte y discrepan | 0 |
| Sin soporte | 0 |
| Excluidos (§4) | 8 grupos |

Historia: el 2026-11-27 (DL-0) eran 20 coincidencias y 6 «sin soporte» (pedían la SOP mínima).
Con DL-1 (`simplificar`) esos 6 y 5 más se resuelven y coinciden **exactamente** con la respuesta
oficial. El motor no certifica que su resultado sea mínimo (eso es DL-2): coincide con la
respuesta mínima oficial en estos ejercicios.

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

Nota: T04-P6A-MIN-P4 y -P2 son dos partes del mismo apartado; T04-P3B-P*-SIMP reutilizan la
tabla de P3.A con otra tarea (canónica frente a simplificada).

## 4. Excluidos (con motivo)

| Ejercicio | Motivo |
|---|---|
| Tut. 4 P1.C, P4.A–C, P5, P6.B–C | tiempos de propagación y contaminación: fuera de DL-0 (DL-5) |
| Tut. 4 P2.A | la entrada (esquema) y la respuesta son la misma expresión: sería tautológico |
| Tut. 4 P2.B–C, P7 | configuración de MUX/FPGA: respuesta en texto, no la produce el motor |
| Tut. 3 P1.A, P2.A, P4–P5, P7 | esquemas de transistores y cuestiones eléctricas: fuera del laboratorio lógico |
| Tut. 3 P1.B | la respuesta es la propia red de entrada negada; tautológico |
| Tut. 5 P3 | mapas de Karnaugh **manuscritos** con indiferentes: lectura ambigua de las etiquetas; los indiferentes son DL-2 |
| Tut. 5 P5–P6 | PLA y ROM dibujadas: pendientes de transcribir |
| Tut. 5 P2.B–E | preguntas teóricas de respuesta en texto |

## 5. Pendiente

- Casos de **exámenes** (quizzes de 6.004 2009 y otras fuentes, p. ej. de la universidad del
  usuario): este catálogo solo usa tutoriales resueltos.
- Tut. 5 P3 (mapas con indiferentes) cuando exista DL-2.
