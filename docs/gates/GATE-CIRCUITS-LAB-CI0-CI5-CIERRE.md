# Gate: auditoría de cierre de CI-0 a CI-5

Fecha: 2026-10-31 · Rama: `claude/cierre-ci0-ci5` (desde `main` en `51f8602`) ·
Spec: `docs/labs/CIRCUITS_LAB.md` §21.2 (contenido de cada fase), §21.3
(criterios de cierre), §7 (editor y SPICE), Anexo B.1 y B.6 · Reglas: `AGENTS.md`.

Este gate **no certifica** el laboratorio. Audita cada fase de CI-0 a CI-5
contra los seis criterios de cierre de §21.3, corrige los defectos encontrados
por el camino y deja escrito qué sigue abierto y por qué.

## 1. Veredicto por fase

Criterios de §21.3: (a) pruebas unitarias y de propiedades pasan; (b) los
ejercicios **reales** de la asignatura se reproducen; (c) el flujo se hace en
la UI; (d) ninguna prueba F8 cambió; (e) documentación al día; (f) decisiones
cerradas o con valor por defecto.

| Fase | (a) | (b) | (c) | (d) | (e) | (f) | Estado tras esta auditoría |
|---|---|---|---|---|---|---|---|
| **CI-0** Cimientos | ✅ | n/a (sin asignatura propia) | n/a | ✅ | ✅ | ✅ | **Cerrada**, con un defecto corregido (§2.1) |
| **CI-1** Solvers DC | ✅ | ✅ (§3.2: 119 problemas resueltos de continua; fuente aceptada por el usuario el 2026-11-01) | ✅ «Calcular…» | ✅ | ✅ | ✅ | **Cerrada** (b dentro del alcance de §3.2) |
| **CI-2** CCE y AC | ✅ | ✅ dentro del alcance de §3.2 (234 de los 239 problemas de alterna de Mujal-Marín con prueba —209 con el motor y 25 con aritmética u oráculo propio—; 5 fuera por incoherencias del libro, nombrados; recuento revisado el 2026-11-07, §3.2; del cap. 15 solo lo que no depende de tablas del REBT; límites del motor en función de N en §3.3) | ✅ | ✅ | ✅ | ✅ | **Cerrada** (b dentro del alcance de §3.2; CI de GitHub no ejecutado) |
| **CI-3** Dibujo dinámico | ✅ | n/a (fase de dibujo) | ✅ | ✅ | ✅ | ✅ | **Cerrada** (sin cambios; reverificada) |
| **CI-4** Editor y biblioteca | ✅ | n/a | ✅ | ✅ | ✅ | ⏸ | **No cerrada**: quedan huecos propios (§4.3) |
| **CI-5** Netlist y SPICE | ✅ | ⏸ solo en la máquina del usuario | ✅ | ✅ | ✅ | ✅ | **Cerrada salvo `.param` reexportado** (§5.4): B.6 y §7.6.3 hechos; oráculo real de CCE pasado el 2026-10-31 (§5.3) |

«n/a» se justifica en cada sección. ⏸ = pendiente y nombrado. Ninguna fila
dice «certificada»: la suite pasa (§6) y CI de GitHub no se ha ejecutado.

## 2. CI-0 — cimientos

### 2.1 Defecto encontrado y corregido: `circuits/1` perdía los parámetros

`SchematicDoc.from_circuit` escribía cada parámetro con `str(v)`; para una
`Quantity` eso es su `repr` de Python (`"Quantity(value=Decimal('1E-14'), …)"`),
y `to_circuit` lo devolvía como **texto**. Resultado: un diodo, BJT, MOSFET o
JFET salía `INVALID` del motor tras la ida y vuelta por el formato del Anexo B.1
(que pide «valores en texto exacto»). Además, el nombre del modelo entraba en
`parameters`, que los motores exigen exactos.

| Arreglo | Evidencia |
|---|---|
| `schematic.param_a_texto` / `param_de_texto`: «valor unidad» exacto (`1E-14 A`, `25.85 mV`) o base@dimensión para Kp y Lambda (`0.0005 @-2,-4,6,3,0,0,0`); solo se leen como magnitud las claves del registro de parámetros del motor | `tests/test_circuits_ci0_cierre.py` (9): ida y vuelta de un circuito con D, Q, M y J da **exactamente** las mismas tensiones que antes (oráculo: el punto de trabajo previo al formato). Las 9 fallan con el código anterior y pasan con el nuevo |
| `spice_model_name` va a `metadata` en `schematic.to_circuit` y `editor.doc_componente_a` | misma prueba |

### 2.2 Criterios

(b) n/a: CI-0 entrega contrato, invariantes, banco canónico, ecuaciones y
formato; no resuelve ejercicios de una asignatura. (c) n/a: el formato no tiene
flujo propio en la UI (lo usan el editor y las salidas). Lo demás, en el gate
original `GATE-CIRCUITS-LAB-CI0.md` y `-CI0-CI5.md`.

## 3. CI-1 y CI-2 — el criterio (b)

> Estado al 2026-11-01: (b) **se cumple dentro del alcance de §3.2**
> (Mujal-Marín). El texto que sigue a esta nota es el hallazgo original de
> la auditoría y se conserva como historia.

`circuits/examenes.py` se describe como «casos dorados de exámenes reales» y el
gate `GATE-CIRCUITS-LAB-CI2-CIERRE.md` da (b) por cumplido con sus 22 casos.
Leído caso por caso (23 en `CASOS`), **ninguno cita un examen**: las fuentes son
ejemplos del propio spec (§9.8, §11.6, §11.13, §12), el catálogo de ecuaciones,
el Anexo A/E y el banco canónico. Son casos de regresión útiles, no ejercicios
reales de examen. Los exámenes de CCE y Análisis de Circuitos están en el
OneDrive del usuario (spec §5), no en el repositorio; sin su enunciado y su
solución oficial no hay oráculo para reproducirlos aquí.

Por eso CI-1 y CI-2 quedan **cerradas salvo (b)**. Se añade una nota de
corrección al gate de CI-2. Lo que haría falta: incorporar enunciados y
soluciones oficiales (con permiso de uso) como casos con su procedencia.

### 3.1 Material real aportado el 2026-10-31

| Material | Qué cubre | Referencia | Prueba |
|---|---|---|---|
| CCE, práctica 1.2 (`Circuito 2.cir/.out`, PSpice) | DC lineal con fuentes dependientes `H` y `G`, Tellegen | **salida de PSpice** + tabla del informe del usuario | `test_circuits_spice.py` (§5.3) |
| CCE, **Examen Final 12-01-2024** (PDF, SHA-256 `a625a5dc…25a3`, no está en el repo) | P1 amplificador con modelo `A·Vd` y AO ideal; P2 característica `Vs(Vg)` con zener en tres estados; P3 polarización por divisor, `x` del potenciómetro de emisor y margen dinámico | **sin solución oficial**: resolución a mano en fracciones (escrita en la prueba) contra MNA exacto, enumeración a tramos y las calculadoras de BJT | `test_circuits_examen_cce_20240112.py` (22) |
| CCE, **Transistores_Resueltos.pdf** (35 p., `e0a3da6e…156c`) y **Transistor_MOS_Resuelto.pdf** (8 p., `1d2c7fa1…7b3a`), no están en el repo | problemas 4/5 de exámenes 02/03 P … 14-15 T: 9 de BJT (polarización, pequeña señal, R_i/R_o, márgenes dinámicos, rediseño, β máx.) y 5 de MOS (Q con R_S, diseño del divisor, g_m, ganancias) | **resolución manuscrita con puntuación por apartado** (de corrección; autoría no declarada) contra la red completa en MNA exacto (modelo `V_BE,on + β·I_B`, híbrido-π, gran señal con condensadores como pilas), `calc_bjt_polarizacion`, `calc_mos_q_rs`/`calc_mos_diseno` y un Newton de producción con el MOS de nivel 1 | `test_circuits_ejercicios_cce_resueltos.py` |
| CCE, **Ejercicios_Transistor_BJT.pdf** (`ac769e33…de41`) | «Sol» impresas de los problemas 4 y 5 | mismas redes | ídem |
| CCE, **Ejercicios_Diodes(_v2).pdf** (`230318f6…1548`, `5b1cbe00…4d07`) | problema 2 (zener con `R_s`, `R_z`) | resolución manuscrita contra `solve_piecewise` | ídem |
| **Base común** y **Emisor común** (`e87113ac…58cb`, `3703ff47…5a14`) | deducciones simbólicas (G_v, r_in, r_out; I_BQ, V_CEQ, G_U, recta dinámica con R_e1) | las fórmulas evaluadas contra el MNA con valores arbitrarios | ídem |
| CCE, **Condensadores_y_Bobinas.pdf** (32 p., `53cf75ca…defa`) y 9 resoluciones escaneadas de la colección (C i L P2/P3/P5/P7, D i C P1–P4, P4 de condensadores), con los enunciados `Ejercicios_Condensadores` y `Ejercicios_Diodes_y_Condensadores` | transitorios de 1.er orden RC y RL con conmutadores de 2 y 3 posiciones, fuentes por tramos, diodos y zéner que cambian de estado, y dos resoluciones simbólicas | `solve_transitorio` / `solve_con_diodos` (tres constantes con DC exacto y contraste interno con el transitorio numérico) | `test_circuits_ejercicios_cce_transitorios.py` (21) |

El examen es el primer **enunciado de examen real** con procedencia en el
repositorio. No cumple (b): sin solución oficial, la referencia es una
resolución propia (independiente del motor, pero no del criterio de quien la
hace: las convenciones de P1 y P3 están declaradas en la prueba), y cubre tres
problemas de CCE, no todos los temas de CI-1/CI-2. Sigue haciendo falta la
solución oficial de este examen y más exámenes (y los de Análisis de
Circuitos).

**Problemas resueltos de transistores y diodos (2026-10-31).** De las
soluciones contrastadas, todas coinciden con el motor dentro del redondeo
escrito salvo diez puntos que el test nombra uno a uno (`DISCREPANCIAS`):
aproximaciones de la asignatura que la resolución no declara (`I_E ≈ I_C`,
`V_CE,sat ≈ 0` en el margen de saturación, 3-4 % en 10/11 T), truncados
(MOS P1) y tres errores de la resolución: 13/14 T suma `V_GS` en lugar de
`R_S` en `V_DSQ` (6,77 V; son 7,24 V), 12/13 T eleva al cuadrado `V_GS` ya
redondeada (`I_D` 12,25 mA; son 12,83 mA, y arrastra `V_DS`, `g_m` y las
ganancias) y 11/12 P usa `g_m = 0,63 mA/V` cuando el enunciado manda suponer
1 mA/V (−3,15 en vez de −5). La resolución manuscrita del problema 2 de diodos
omite `R_s = 2 Ω` y `R_z = 5 Ω` del enunciado. Cinco mutaciones (g_m y diseño
del MOS, `R_s` del diodo, `V_CE,sat` y β del oráculo) las detectan las pruebas.

**Transitorios resueltos (2026-10-31).** 19 problemas. Coinciden con el motor
salvo nueve puntos nombrados en el test: errores de la resolución (12/13 P
escribe 1,2 kΩ·5 mA = 3 V y son 6 V; D+C P4 toma 0,5 kΩ ∥ 1 kΩ = 0,4 kΩ y es
1/3 kΩ, con lo que v_C(∞) y τ salen 9,96 V y 0,4 ms en vez de 8,3 V y 0,333 ms;
la clase de C i L P2 suma 0,6 + 3 = 3,7), datos distintos del enunciado
(11/12 P: I_G = 4 mA en el enunciado, 5 mA en la resolución; D+C P2: diodo
ideal en el enunciado, V_γ = 0,7 V en la resolución) y redondeos. Transcribirlos
destapó **tres defectos del motor**, corregidos con regresión y mutación:

- **CI-1, mallas:** si una cuerda unía los mismos dos nudos que una rama del
  árbol (fuente con R en paralelo), la malla usaba la cuerda dos veces; el
  sistema salía singular o daba V(x) = 4 V donde son 3 V. El segundo camino lo
  rechazaba (no se mostraba nada erróneo), pero circuitos válidos quedaban sin
  solución. `test_circuits_ci1_mallas_paralelo.py`.
- **CI-2, contraste numérico:** el error era relativo punto a punto y, si x(t)
  cruza por cero, rechazaba fórmulas buenas; ahora es relativo al pico del tramo.
- **CI-2, diodos:** tras un cruce de umbral el estado se re-deducía con x(t*)
  redondeado y el diodo no cambiaba (v_C seguía bajando con V_D > V_γ); al
  arreglarlo apareció una partición espuria de 1e-55 s por el mismo redondeo.
  `test_circuits_ci2_transitorio_regresiones.py`.

**Exámenes resueltos de Teoria/Anàlisi de Circuits (2026-11-01).** 13 PDF
(Finals 12-13 a 19-20, Reavaluacions 13 a 20 y la de Anàlisi de Circuits de
5-7-2024), con unos 45 apartados contrastables, en
`test_circuits_examenes_tc_resueltos.py` (49 pruebas). Cada problema va al
motor que le toca:

- `H(s)` con op-amp o fuentes dependientes: MNA simbólico, con igualdad exacta
  en puntos racionales. Por encima de su tope de 8 incógnitas, `MnaS` en `s`
  real a 50 cifras.
- `V(s)` con condiciones iniciales y ecuaciones de estado: Laplace exacto, con
  igualdad de razones normalizadas.
- RPS y potencias: `solve_fasorial`.
- Transitorios con diodo: `solve_con_diodos`.
- Fourier: `calc_fourier_filtro`.

Las resoluciones tienen **16 discrepancias** nombradas en el test. Errores:
- R13 P2: escribe `i_L(0)·C` donde va `i_L(0)/C`.
- F13-14 P3: falta `+V_A` en V_O.
- R19 P7 y R20 P6: signos de la transformada y de B.
- F16-17 P5: fase del 5.º armónico.
- F17-18 P5: «K ≪ 1» cuando K = 1 + R4/R3 → 1.
- R18 P3: armónicos corridos un índice.
- R24 P1: t1 = t0 + 5,24 ms cuando es 26,94 ms.

El resto son datos distintos del enunciado (F16-17: R = 10 Ω frente a 100 Ω),
aproximaciones, truncamientos y formas generales sobredimensionadas. Lo
cualitativo y lo que no tiene resolución queda en `FUERA` (8 entradas), con
el motivo.

Tres mutaciones de fórmulas oficiales se detectan.

No apareció ningún defecto del motor. Sí una **trampa de convenio**: el
parser SPICE guarda negada la ganancia de F/G (paso al convenio canónico, y
lo avisa). Un símbolo puesto sobre esa F en `transferencia_mna` vale −β, y el
segundo camino, coherente con el valor guardado, «coincide». No se ha
cambiado; queda anotada como límite.

**Parciales de Anàlisi de Circuits y Final 23-24 (2026-11-01).** 6 PDF más:
los parciales 18-19, 20-21, 21-22, 22-23 y 23-24, y el Final 23-24. Están en
`test_circuits_parciales_ac_resueltos.py` (23 pruebas). Las páginas 1–11 del
Final 23-24 son el mismo examen que la Reavaluació 24, ya cubierta por
`test_r24_*`. Las páginas 12–19 resuelven otra variante que no trae
enunciado: se contrastan con los datos que da la propia resolución.

Cada apartado va al motor que le toca:
- Punto Q del MOS: `calc_mos_q_rs`.
- Diseño del divisor: `calc_mos_diseno`.
- Desacoplo en A o en B: `calc_efecto_desacoplo`.
- Recta ac y margen dinámico: `calc_margen_dinamico_mos`.
- Pequeña señal MOS/BJT (ganancias, `r_in`, `r_out`): MNA exacto de
  `_cce_red`.
- RC/RL con dos conmutaciones y diodos: `solve_transitorio` /
  `solve_con_diodos`.
- Seguidor RC, Sallen-Key y cascada de tres polos: MNA simbólico / `MnaS`.

Hay **8 discrepancias** nombradas:
- P23-24 P1 toma `v_C(t1) = 9 V` donde, por continuidad, es 8,4 V.
- P21-22 P1 da `Δi_D` hasta tríodo 6,5 mA; el exacto es 6,61.
- La variante del Final 23-24 trunca `v_C(∞)`: 5,8 en vez de 5,85. De ahí
  sale `t1 − t0` = 5,4 ms (exacto 5,27) e `i_C(t1)` = 2,2 mA (exacto 2,45).
- El resto son redondeos encadenados: V_G = 7 V, 9,85 mA, 13,88 V y 4,4 mA.

Lo cualitativo queda en `FUERA` (6 entradas). Tres mutaciones de fórmulas
oficiales se detectan. No apareció ningún defecto del motor.

Esto acerca (b) para **BJT, MOS y diodos de CCE**, pero no lo cumple: la
autoría de las resoluciones no consta (hay puntuaciones, que sugieren una
corrección, pero no es una solución oficial firmada), faltan los temas de
análisis de circuitos lineales (CI-1) y los exámenes de Análisis de Circuitos.
Con los exámenes de TC/AC (2026-11-01) hay ya material de AC con resolución,
pero tampoco consta como solución oficial firmada y solo uno es de Anàlisi de
Circuits: (b) sigue **sin cumplir**.

### 3.2 Problemas resueltos de la UPC en abierto (2026-11-01)

El usuario pidió buscar más material en Internet. Los exámenes con solución de
UPCommons y Aprèn piden usuario UPC (HTTP 401 en las cuatro descargas
probadas). En abierto se encontraron tres obras de profesores de la UPC, y el
usuario las **aceptó como prueba** para (b):

| obra | SHA-256 (16 primeras) | qué se hizo |
|---|---|---|
| Mujal y Marín, *Teoría de circuitos. Problemas* (UPC, 2016), 359 problemas | `3bf82bb9cc823467` | cap. 1–6 (continua, 120 problemas): `tests/test_circuits_mujal_marin_cc.py` |
| Altet, *Exercicis d'anàlisi de circuits* (ETSETB, 2011) | `94d5bfadb439abc8` | Treball 1–4 con el motor (`tests/test_circuits_altet.py`, 11 pruebas) y con ngspice 42 real como oráculo externo (`tests/test_circuits_altet_ngspice.py`, 7 pruebas, simulación con interruptores PWL). Treball 5 (Zener): sin solución impresa disponible (el enlace ya no resuelve); se comprueba contra la función `Vo = min(max(Vi, 5), 10,7)` derivada a mano, con ngspice y con el motor (Zener compuesto con dos diodos). Las soluciones son trabajos de estudiantes (el PDF dice «Revisió: Josep Altet»; no verificado). Hallado: dos tablas impresas con errores (§1.1 del documento de fuentes). URL y SHA de los RAR: `docs/labs/CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md` §1.1 |
| Boix y Rull, *Circuits elèctrics* (ETSEIB) | `488322d2f71e8904` | 92 problemas de la colección (p. 72–158): 71 con motor, 12 aritmética exacta sin circuito, 8 con oráculo numérico propio, 1 fuera (TR21: enunciado sin datos). `tests/test_circuits_boix_rull.py` (112 pruebas); inventario por problema en `docs/labs/CIRCUITS_BOIX_RULL_INVENTARIO.md`; 10 soluciones impresas con cifras que no cuadran con el valor exacto |
| García (UPC, AC II), 3 exámenes con solución declarada en UPCommons (2117/142525, 2117/142870, 2117/155171) | copias locales no reproducibles (portada sellada; SHA-256 en el docstring) | `tests/test_circuits_ac2_upc_garcia.py` (78 pruebas): A) RC con condición inicial, B) RC con fuente y C inicial, C) bobinas acopladas con interruptor; oráculos sympy (mallas), mpmath 50 dígitos, numpy y ngspice. Parcial: 3 exámenes, no el resto de AC/CCE/CIDE |
| MIT OCW 6.101, 6.622, 6.013 y TU Delft ET4119 (CC BY-NC-SA), soluciones oficiales | zips oficiales de OCW, copia local no versionada | `tests/test_circuits_mit_ocw_{6101,6622,6013,6012,6003}.py` y `tests/test_circuits_tudelft_et4119.py` (118 pruebas); inventario y huecos en `docs/labs/CIRCUITS_OCW_MIT_TUDELFT_INVENTARIO.md`. Parcial: parte de 6.003 y 6.012; manuscritos sin leer; 2 discrepancias documentadas |

Mujal-Marín, cap. 1–6. De los 120 problemas, 119 se comprueban. El 2.8 queda
fuera: su solución impresa (R_eq = 4 Ω) no responde a lo pedido (V₀). Las
figuras se transcriben a mano a 130–300 ppp, y las 13 lecturas dudosas están en
`LECTURAS`. En una de ellas (1.13) se eligió la lectura del cruce que
reproduce el libro, y se dice. Cada problema:

- se resuelve con `resolver_dc` en automático y forzando cada método que acepta
  el circuito, y todos dan las mismas tensiones; con dependientes solo aplica
  MNA;
- cumple Tellegen (Σ P = 0);
- se compara con el valor impreso, redondeado a sus cifras; si el libro da un
  entero, se exige igualdad exacta;
- en Thévenin/Norton, vacío y corto por separado (In·Rth = Vth), y el circuito
  completo con la carga frente a Vth·Rc/(Rth + Rc);
- y duplicar algún valor (R, V o I) hace fallar alguna comprobación.

13 discrepancias del libro, con el valor exacto:

- P = 141 W donde los generadores entregan 201 W (4.3);
- I₀ = −4 A, incompatible con I₁ = 0,5 A por la 1.ª ley (5.13);
- V_x = −1,85 V donde la figura da 26 V (5.11);
- I₂ e I₃ intercambiadas (5.15);
- la fórmula del 2.4, que no es adimensional;
- el resto son truncados y signos.

**Defecto del motor hallado y corregido.** Forzando `SUPERPOSICION` en 4.5 y
4.14, una corriente exactamente nula salía −2·10⁻²⁸ (suma de aportes en
Decimal). El segundo camino (NODAL, exacto: 0) la rechazaba porque su error
*relativo* frente a cero es enorme: `InvarianteRota` sobre una solución
correcta. `verificacion.verifica` añade ahora un suelo absoluto de
10⁻²⁰ × la mayor magnitud de su clase (tensiones o corrientes). Hay regresión,
y una prueba de que una diferencia real (10⁻¹⁵ frente a 0, o relativa
> 10⁻⁹) se sigue rechazando.

**Mujal-Marín, cap. 7–15 (alterna; 239 problemas, el 12.15 impreso como «2.15»)** en
`tests/test_circuits_mujal_marin_ca.py`; el recuento lo fija `test_inventario_ca`:

| clase | problemas |
|---|---|
| con el motor: `solve_fasorial`, `analyze_ac_thevenin`, `solve_transitorio` (el cap. 15, con `solve_fasorial` sobre la red resistiva equivalente de la línea) | 192 |
| aritmética de señales o fasores sin circuito (no ejercita el motor), u oráculo propio (MNA complejo mínimo del test) para acoplos múltiples | 30 |
| fuera: datos ausentes, lectura dudosa o enunciado incoherente (9.5, 11.10, 12.23, 14.27, 15.4), o fuera del alcance del motor (12 transitorios con fuente sinusoidal u orden > 1) | 17 |
| pendientes | 0 |

Cómo se prueban los bloques añadidos en esta tanda:

- **13.28–13.51** (problemas inversos de lecturas de aparatos): hacia delante.
  Con las incógnitas de la solución se monta el circuito y el motor debe dar
  las lecturas del enunciado y las pedidas, con tolerancia relativa porque la
  solución viene redondeada a 3–4 cifras.
- **14.10–14.33** (trifásica, Aron, desequilibrada): con el motor; el 14.27
  queda fuera (tensión incoherente con la de línea).
- **Cap. 15** (distribución): la línea se modela como red resistiva
  (R = longitud, o longitud/sección) con fuentes de corriente iguales a las
  cargas. El motor da así los momentos eléctricos (caída en cada nudo) y, en
  los anillos, el reparto I_X/I_Y por Kirchhoff, no por la fórmula de momentos
  del libro. Se comprueban también, con aritmética, I de servicio,
  I_cc = S_cc/(√3·U), S_cc = I_cc·√t/k e I_arranque = 1,15·I. Supuestos:
  γ_Cu = 56 y γ_Al = 35 (los del enunciado); k = 94 (Al-XLPE), 115 (Cu-PVC) y
  143 (Cu-XLPE/EPR); serie normalizada IEC 60228. **No se prueba** nada que
  dependa de tablas ITC-BT-06/07/19 o de catálogo: factores f_t, intensidades
  admisibles, sección térmica y adoptada, tubos, calibres e I magnética de
  interruptores y poder de corte (`TABLAS_ITC`, un registro por problema).
  El 15.4 queda fuera: el enunciado dice cobre y la solución adopta aluminio,
  y ningún γ reproduce sus cifras.

Hay muchas discrepancias del libro, cada una con su valor exacto en `DISCREPANCIAS`.
Entre ellas:

- f₀ calculada con 0,4 µF donde la figura dice 4 µF (11.1);
- ω₀ = 1000 rad/s donde es 7071 (11.2);
- unidades MHz/µH por Hz/H (9.3);
- polaridades invertidas (7.27, 13.8);
- t sin desplazar tras la segunda conmutación (12.24);
- A_g = 10,428 A donde sus propios datos dan 10,248 A (13.50) y C₂ = 1,519 mF
  por 1,5915 mF (13.48);
- I_cc = 44 330 A por 4330 A (15.2), S_cc con t = 0,2 s donde el enunciado
  dice 0,1 s (15.20) y 71 kW con cos φ = 0,8 que no dan los 126,3 A impresos (15.15).

El libro mezcla los convenios de potencia de pico y eficaz; `POT` dice cuál
reproduce cada valor.

**Dos defectos del motor más, hallados y corregidos:**

- `spice.py`: la fase de «AC mag fase» se guardaba solo en `ac_phase`, pero el
  RPS lee `phase`, así que se perdía en silencio. Afectaba a cualquier circuito
  con fuentes desfasadas.
- `transitorio.py`: si el circuito previo tenía el almacenador en otros nudos,
  el permanente previo se medía en los nudos del tramo 0, y x(0⁺) salía falso
  sin aviso. Ahora falla cerrado.

Ambos tienen regresión, y la de la fase falla sin el arreglo. Límites del motor
registrados, que no son defectos (la tabla completa, con su evidencia, está en
`docs/labs/CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md` §2):

- una bobina en dos K se rechaza, queda en el informe del parser, y la prueba
  lo convierte en fallo;
- el motor de tramos es de orden 1 y solo admite continua.

(Estado al 2026-11-01. Desde el 2026-11-02 los dos están levantados en parte
por caminos aparte; el estado vigente de cada límite, expresado en función de
N, está en §3.3.)

Con esto, **CI-1 cumple (b) dentro de este alcance**: 119 circuitos resistivos
de continua, con fuentes independientes y dependientes, mallas, nudos,
superposición, sustitución, reciprocidad, Millman, Thévenin, Norton y máxima
potencia. No prueba la continua en general. **CI-2 cumple (b) dentro de este alcance**: de
los 239 problemas de alterna, 234 tienen prueba (209 con el motor y 25 con
aritmética u oráculo propio), 5 quedan fuera con su motivo y no queda ninguno
pendiente. Cubre alterna, filtros, acoplados (también con varias `K` sobre la
misma bobina, por `acoplos.py`), resonancia, transitorios de orden 1 en
continua y con fuente sinusoidal de una frecuencia, el orden 2 con polos
racionales por Laplace, potencias monofásicas (directas e inversas), trifásica
equilibrada y desequilibrada, y distribución sin tablas. No cubre la parte
reglamentaria del cap. 15 ni la alterna en general; lo que el motor rehúsa por
tamaño u orden está en §3.3.

**Recuento revisado el 2026-11-07.** La versión del 2026-11-01 de este
párrafo decía 222 con prueba (192 + 30) y 17 fuera. Los commits `e8c55cd`,
`1184ce5` y `29c10f2` (2026-11-02) reincorporaron los problemas que estaban
fuera por límites del motor (`FUERA_MOTOR` quedó vacío) y pasaron al motor los
5 de acoplos múltiples que usaban un oráculo propio. La cifra vigente es la que
fija `test_inventario_ca` en `tests/test_circuits_mujal_marin_ca.py`:
`(motor, sin motor, fuera, pendientes) = (209, 25, 5, 0)`, que suma 239.

- **Los 5 fuera** (`FUERA`): no son límites del motor, son incoherencias del
  libro. 9.5 (el enunciado no da R₁ ni L₂, solo su cociente); 11.10 (no da ω₀
  ni L, y la solución impresa es incoherente con C = 20 µF); 12.23 (lectura
  dudosa de la figura: con la lectura directa no sale el −1,034 mA impreso);
  14.27 («U_RT = 229∠120° V» no cuadra con 400 V de línea); 15.4 (el enunciado
  dice cobre y la solución usa aluminio; no se reproduce con ningún γ dado).
- **Los 25 sin motor** (`SIN_MOTOR`): 7.1–7.4, 7.6–7.9, 7.12, 7.14, 7.32,
  8.2, 13.1–13.4, 13.13, 13.14, 13.17–13.20 y 13.23–13.25. Tienen prueba con
  aritmética de fasores o potencias, o con un oráculo propio, pero no ejercitan
  el motor.
- **Evidencia:** las 226 pruebas de `tests/test_circuits_ci2_*.py` y
  `tests/test_circuits_mujal_marin_ca.py` pasaron el 2026-11-07 en `9fdef35`,
  en Linux sin pantalla (`QT_QPA_PLATFORM=offscreen python -m pytest
  tests/test_circuits_ci2_*.py tests/test_circuits_mujal_marin_ca.py
  -p no:cacheprovider -q`). Al actualizar este gate no se volvió a ejecutar
  nada. Ni la suite completa ni la CI de GitHub se han ejecutado.

### 3.3 Límites del motor de CI-2 en función de N (2026-11-07)

Lista hecha leyendo el código en `9fdef35` (constantes y `raise` de cada
módulo). Cada cota está escrita como la condición general que comprueba el
código, no como el ejemplo con el que se encontró. N es el tamaño que mide el
propio módulo. Lo que supera la cota **se rehúsa en voz alta**
(`EntradaInvalida`, `UnsupportedElementError` o `LIMIT_EXCEEDED`); no hay
truncado silencioso, al menos en lo que ejercitan las pruebas. Donde la tabla
dice «sin tope», el código no comprueba ningún tamaño: eso **no** quiere decir
que esté verificado para cualquier N. Solo se ha ejercitado con los circuitos
de las pruebas citadas, y ni el tiempo ni la memoria están medidos para N
grande.

| # | Motor (módulo) | Qué admite, en función de N | Qué rehúsa | Estado |
|---|---|---|---|---|
| L1 | DC exacto: tubería `resolver_dc` y los 7 métodos (`metodo_*.py`, MNA `Fraction`) | N nudos, N ramas y N fuentes independientes o dependientes: **sin tope** en el código | `resolver_dc` sigue rehusando lo de siempre: matriz singular o incompatible (con la causa que da el DRC), reactivos, no lineales y una rama colgante de su reducción, porque otras partes del motor cuentan con ese rechazo. **Desde el 2026-11-08, `dc_completo.resuelve_dc_completo` no rehúsa**: reactivos → punto de trabajo (C abiertas, L en corto); D/Q/M/J → Newton de CI-9 (numérico, rotulado); singular y compatible → **conjunto exacto** de soluciones (lo determinado, una particular y una base de lo libre, con `valor()` para combinaciones como una diferencia de potencial de lo que flota). Solo se rehúsa lo **incompatible**, con un certificado de Fredholm (combinación de ecuaciones con nombre que da 0 = c ≠ 0): no hay solución | sin tope ≠ verificado: ni la escala ni el tiempo están medidos para N grande. `dc_completo`: eliminación exacta en `Fraction` sobre el MNA de `mna.problem`; lo que flota se ata a masa para montarlo y luego se quitan su fila y su columna. Contrastado a mano (V iguales en paralelo, I en serie, parte que flota, V distintas en paralelo, RL en DC), contra Lambert W (diodo) y por una diferencial de 300 circuitos contra `resolver_dc` y `mna.solver` |
| L2 | RPS fasorial (`fasores.py` sobre `solve_ac`) | N nudos y N ramas de los tipos `R L C V I E G H F O T` (dependientes, op-amp ideal y transformador ideal), **sin tope**; **una sola ω** por resolución en `solve_fasorial`; **desde el 2026-11-08, `solve_fasorial_multi`** con una frecuencia por fuente (0 Hz es DC, por `resuelve_dc_completo` desde L2: un RC con offset ya no se rehúsa por la rama que cuelga): una resolución por frecuencia con cada fuente a su componente, y la suma en el tiempo, el eficaz y la potencia media (frecuencias distintas). **Desde el 2026-11-08 (L2), D, Q, M y J** van por **pequeña señal** alrededor del punto de trabajo (Newton de CI-9, numérico y rotulado; convenio de `solve_small_signal_ac`: el valor de la fuente polariza y `ac`/`ac_mag` excita), con segundo camino (la red incremental montada aparte, el diodo como r_d y cada transistor como fuentes G de su jacobiano, por `solve_ac`, a 10⁻³⁰); en `solve_fasorial_multi`, un punto de trabajo y una pequeña señal por frecuencia. **Una fuente sin frecuencia asignada** toma su espectro de su onda `sine`, `sffm` (cola ≤ 10⁻³⁰ de `va`), `am` o `dc` | con no lineales, la gran señal (una onda sobre un diodo: armónicos que se mezclan) se rehúsa en `solve_fasorial_multi` y se manda al transitorio (L10) **o, desde el 2026-11-10 (decimoséptima tanda, L2), a `fasores_gran_senal.solve_gran_senal`** para **diodos a tramos y una fuente senoidal**: media, eficaz, armónicos (a_k, b_k) y distorsión del régimen permanente. Sin almacenadores, por la característica afín a tramos (rupturas de `tramos._recorre`, α y β exactos por el DC completo) y las primitivas en forma cerrada de cada trozo del periodo; con C o L, por el cierre periódico del transitorio con diodos y cuadratura de Gauss-Legendre por trozos con dos órdenes que tienen que coincidir, solo para una variable de estado. **Desde el 2026-11-10 (decimoctava tanda, L2)** `solve_gran_senal` cubre además: **Shockley y transistores** (Q, M, J) y **varias fuentes con ondas periódicas de periodo común** (`sine`, `pulse` y `pwl` que se repiten, `sffm`, `am`) sin almacenadores, por el **muestreo** del DC del instante (con diodos a tramos, `solve_piecewise` y DC exacto con los cambios de estado localizados por bisección a 10⁻⁴⁴ del periodo; con Shockley o transistores, el Newton de CI-9) y Gauss-Legendre adaptativo (órdenes 16 y 24 por panel); con diodos a tramos y almacenadores, **cualquier número de fuentes periódicas, de C y L y de diodos**, los **subarmónicos** (fundamental f/q) y una **salida que no es variable de estado** (un transitorio por almacenador y el DC de la red del instante); con Shockley o transistores **y** almacenadores, el **tiro** numérico sobre el mapa de un periodo (`solve_transient`, TR a paso fijo de 400 y 800 pasos, Newton con jacobiano por diferencias, órbita estable). **Desde el 2026-11-10 (decimonovena tanda, L2)**, la **mezcla de diodos a tramos con Shockley o transistores sin almacenadores**: en cada instante se prueban todos los estados de los diodos a tramos (2^N; 3 por Zener), cada uno con el Newton de CI-9 sobre su equivalente, y vale el que cumple sus holguras (ON: i ≥ −10⁻¹² A; OFF: v_AK ≤ Vγ + 10⁻⁸ de la mayor fuente); si valen varios tienen que dar la misma salida. **Desde la vigésima tanda (2026-11-10), esa mezcla también con almacenadores**, por el **tiro** con un transitorio numérico que lleva los dos modelos (`_corre_mixto`): `solve_transient` integra la red con los diodos a tramos fijos en un estado; sus holguras se vigilan en cada paso (OFF por los nudos; ON por una H de 1 Ω que lee la corriente de la fuente del equivalente, sin cambiar la red) y el cambio se sitúa por interpolación lineal dentro del paso; el estado inicial, probando los 2^N. Numérico (TR a paso fijo, 400 contra 800 pasos; estimado, no acotado). Contra la EDO a mano por Radau de scipy y `brentq` en un caso (D a tramos + Shockley + C: medido 2·10⁻⁵ del eficaz, estimación del motor 7,9·10⁻⁵); sin oráculo con transistores, con L, con varios almacenadores o varios diodos a tramos. Rehúsa más de 12 cambios de estado dentro de un paso. Sigue rehusando: ondas que no se repiten (`exp`, `step`, `pwl` sin `r`, un pulso sin periodo); una característica que salta (histéresis); un estado de los diodos no único en un intervalo (en un instante aislado vale si los dos lados dan la misma salida); con almacenadores, una salida que el estado no fija (la tensión de una L o la corriente de un C que solo da su derivada: p. ej. el nudo entre un diodo OFF y una L); en el tiro, una órbita inestable (subarmónico o caos con transistores o Shockley), un tiro que no cierra y un estado de partida que no sea `valores`; una onda sin frecuencia que no es suma finita de senos (`pulse`, `pwl`, `exp`, `step`); una fuente sin frecuencia y sin onda (no hay de dónde sacarla); en 0 Hz, un DC que no queda determinado; un dispositivo sin modelo (`Is`, `n`, `Vt`) | sin tope ≠ verificado. Pequeña señal **numérica** (el punto de trabajo por Newton: medido 10⁻¹⁶ relativo contra Lambert W). Contrastado: diodo + C contra Lambert W y r_d = nVt/(I + Is) a 10⁻¹²; emisor común contra un Newton propio de Ebers-Moll, su jacobiano y un MNA propio en mpmath a 10⁻¹²; las cuatro ondas en un divisor contra el evaluador de ondas de `solve_transient` a 10⁻²⁵ y el RC con seno contra la forma cerrada a 10⁻²⁵. **Gran señal (decimoséptima tanda)**: nunca exacta (π, asin y senos a 50 cifras; las rupturas, del DC de CI-1 a 28 cifras, entran al cuadrado porque la salida es continua en ellas; con almacenadores, el cierre del transitorio a 10⁻²⁵ relativo). Contrastado: las series de Fourier de libro de la media onda y del puente de onda completa ideales (10⁻⁴⁵, con la distorsión por Parseval a mano), la función a mano con `mpmath.quad` en la media onda con Vγ, Rs, offset y `td`, el recortador de dos niveles y el Zener en paralelo (10⁻⁴²), una fuente de corriente, dos metamórficas (`td`; va → −va) y, con condensador, la media onda con Rs y filtro RC contra un tiro propio sobre los dos instantes de conmutación con las formas cerradas de cada fase (10⁻²⁰); mutaciones 32/33 sobre el módulo nuevo (23 del camino sin almacenadores contra las 13 pruebas rápidas, 10 del de almacenadores contra sus tres pruebas); la superviviente, el signo de la primitiva de sin φ·cos φ, es equivalente: solo entra en a_1, que sin almacenadores es ∮ g(u) du = 0 para cualquier característica. La histéresis, el estado de partida no único, la discrepancia del segundo camino, la cuadratura que no cierra y el régimen sin cierre se prueban **inyectados** (no hay un circuito que los dé). **Decimoctava tanda** (`tests/test_circuits_fasores_gran_senal_general.py`, 13, y 2 reescritas en el fichero anterior): Shockley contra **Lambert W** y `quad` (10⁻⁹; el criterio de parada del Newton es RTOL 10⁻⁹, la discrepancia de la cuadratura medida 3·10⁻¹⁶); MOSFET de fuente común en corte, saturación y tríodo contra la ley cuadrática a mano (10⁻⁹); dos senos sobre un diodo ideal y un pulso trapezoidal sobre un recortador contra la función a mano con `findroot` y `quad` (10⁻³⁰; la media del pulso también contra 5,7·(5 ms − t_c)/10 ms); diferencial muestreo contra característica (10⁻²⁶); media onda **RL** de libro (ángulo de extinción por `findroot`; i_L y el nudo R·i a 10⁻²⁵) y **dos ramas RL** (dos diodos, dos L; cada corriente y el par b1 − b2 a 10⁻²⁴); en el filtro RC, el nudo o contra la tensión de C1 (10⁻³⁰) y el nudo d contra el tiro a mano (10⁻²⁰); el **subarmónico como metamórfica** (el régimen real escrito como bloque de dos periodos: fundamental f/2, impares nulos, el 2k igual al k, 10⁻²⁵); el **tiro** con Shockley y C contra la EDO a mano por Radau de scipy y `brentq` (medido ~10⁻⁵ del eficaz, por debajo de la estimación del motor). Inyectados: bloques que no coinciden entre almacenadores, órbita inestable, tiro que no cierra, contraste de pasos, profundidad de la cuadratura, estado no único, histéresis (dentro de un panel y en su borde). **Defecto hallado y corregido en la tanda**: un cambio de estado justo en el borde de un panel (los nudos de Gauss son interiores) se saltaba la comprobación de continuidad; ahora se miran también los extremos. **Decimonovena tanda** (`tests/test_circuits_fasores_gran_senal_mixto.py`, 8): D a tramos en serie con un Shockley ∥ R contra la **W de Lambert** y `quad` (media, eficaz, 5 armónicos y la onda a 10⁻⁹; medido 10⁻¹⁶) y un MOSFET con recortador a tramos contra la ley cuadrática a mano (10⁻⁸). No probado en la mezcla: BJT, JFET, Zener a tramos, más de un diodo a tramos. No probado: un subarmónico verdadero; BJT y JFET en gran señal (mismo Newton, sin oráculo propio); el tiro con más de un almacenador o con transistores; `sffm`/`am` en estos caminos; la unicidad del punto de trabajo con Newton (no se demuestra); el error del tiro se estima (O(h²), 400 contra 800 pasos), no se acota; la UI |
| L3 | Acoplos magnéticos con el parser (`spice.py`) | N pares `K`; **desde el 2026-11-08 también una bobina en varias `K`**: el grupo conexo se sustituye por su equivalente exacto por modos (L = Λ·D·Λᵀ: una bobina D_j por modo, a masa, y transformadores ideales de razón Λ_kj en serie en cada bobina; un modo nulo, |k| = 1, no lleva nada), válido en DC, alterna y transitorio; y `K` dentro de `.subckt` (antes se rehusaba). La exportación vuelve a escribir las L y las K | una matriz de inductancias que no es semidefinida positiva (no es física); |k| > 1. Defecto corregido de paso: una `K` que nombraba una bobina renombrada (`LA` → `L9200`) no la encontraba | contrastado con `acoplos.solve_rps_acoplada` y con un MNA propio (problemas 10.17, 10.19 y 10.20 del libro, a 10⁻⁹), con la inductancia total a mano en serie y con un RLC serie en transitorio contra la forma cerrada a 10⁻¹² |
| L4 | Acoplos múltiples (`acoplos.py`) | N bobinas con matriz de inductancias N×N, **sin tope** de N (el tope de 10 bobinas de la comprobación por menores, 2^n, se quitó el 2026-11-08: LDLᵀ exacta en `Fraction`, n³, decide la semidefinición); acepta \|k\| = 1. **Desde el 2026-11-08 (L4)**, por el equivalente exacto por modos (`equivalente_acoplado`: L = Λ·D·Λᵀ racional, una bobina por modo y transformadores ideales, un amperímetro de 0 V por bobina): dependientes E, G, H, F (también controladas por la corriente de una bobina acoplada), op-amp ideal y T en alterna; varias frecuencias (`solve_rps_acoplada_multi`); DC (`solve_dc_acoplada`: las M no cuentan, i' = 0); transitorio (`solve_transitorio_acoplado`, por L5/L7, con el estado inicial pasado a los modos, m = Λᵀ·i, y la corriente de una bobina acoplada como i = Λ⁻ᵀ·m) | matriz de inductancias no semidefinida positiva (no es física); no lineales con acoplos **salvo** diodos (desde el 2026-11-09: diodos a tramos en el transitorio con `solve_transitorio_acoplado(..., modelos=)`, y en DC el diodo de Shockley por el Newton de CI-9, que ya pasaba porque en DC las M no cuentan; en alterna, pequeña señal con diodos por `solve_rps_acoplada_multi`, contrastada el 2026-11-09, y **desde el 2026-11-09 también a una ω** (`solve_rps_acoplada` con D, Q, M o J: pequeña señal sobre el equivalente, f = ω/2π a 50 cifras); **transistores con acoplos** en DC, alterna y transitorio **numérico** (`solve_transient_acoplado`, nuevo; el exacto solo cubre diodos a tramos); **MOSFET con acoplos probado el 2026-11-09** en DC y en alterna (pequeña señal) contra las mallas a mano (I_D = Kp/2·V_ov², g_m = Kp·V_ov; 10⁻¹⁴, tres ω; con M de signo cambiado fallan las de alterna: `tests/test_circuits_acoplos_mosfet.py`); **desde el 2026-11-09 (cuarta tanda) el JFET con acoplos en DC y alterna** (mismas mallas a mano, I_D = Idss·(1 + V_GS/Vp)², g_m = 2·Idss/Vp·(1 + V_GS/Vp); 10⁻¹⁴) **y el transitorio del MOSFET con acoplos** (`solve_transient_acoplado`: con λ = 0 y en saturación i1 = Kp/2·v_ov(t)² exacta y el secundario L2·i2' + R·i2 = −M·i1' por `mpmath.odefun`, 0,2 ms; tolerancias 10⁻¹² A en i1 y 10⁻⁵ del pico en v_o, medido 10⁻¹⁸ A y 3·10⁻⁷); **el transitorio del JFET con acoplos**, igual (i1 = Idss·(1 + v_GS/Vp)² exacta, 0,1 ms, 38 s; con M de signo cambiado falla); **λ ≠ 0 en el transitorio con acoplos desde el 2026-11-09 (sexta tanda)**, MOSFET y JFET en saturación con λ = 0,02: v_DS = (i1/k(t) − 1)/λ y las dos mallas dan una EDO rígida en (i1, i2), integrada con Radau de scipy a rtol 10⁻¹¹ (otro integrador, float); medido en el MOSFET i1 a 4,8·10⁻¹¹ A, v_o a 3·10⁻⁷ del pico y v_d a 6·10⁻⁷ V; **λ en tríodo con acoplos desde el 2026-11-09 (séptima tanda)**: una RD en el drenador lleva el MOSFET (RD 5 kΩ) y el JFET (RD 15 kΩ) a tríodo; v_DS sale de i1 por `brentq` sobre la i_D de tríodo (monótona) y la misma EDO de mallas va por Radau a rtol 10⁻¹¹; medido v_o a 6,8·10⁻⁹ V y 6,3·10⁻⁹ V con picos de 1,6·10⁻⁴ a 4,9·10⁻⁴ V (cota 3·10⁻⁸ V absoluta); 3/3 mutaciones; la corriente de una bobina acoplada con modos nulos (\|k\| = 1: no es variable de estado) sigue sin salir de `solve_transitorio_acoplado` (su `ref` solo admite almacenadores), pero **desde el 2026-11-10 (decimoquinta tanda) sí por tramos** con `acoplos.corriente_acoplada_tramos`: Laplace tramo a tramo (fuentes DC por tramo como escalón en su t_ini), con el estado al final de cada tramo (tensión de cada C, corriente de cada L sin acoplar y de cada acoplada, evaluadas a 50 cifras y pasadas como racionales: `exacto = False` con más de un tramo) como condición del siguiente; rehúsa ondas no DC, diodos y transistores; contra la forma cerrada a mano de dos tramos con k = 1 (φ = V − 2·φ', i1 salta en t = 1; 10⁻⁴⁵, medido 10⁻⁵⁰) y una diferencial `slow` con k < 1 contra `solve_transitorio_acoplado` (3 tramos, un C y una L sin acoplar, condiciones en todos; 10⁻⁴⁰, medido 10⁻⁴⁹, 137 s); 6/6 mutaciones (4 rápidas: estado no pasado, evaluado a mitad de tramo, sin tiempo local, frontera del tramo; 2 que solo ve la diferencial: signo de la tensión del C y estado de la L sin acoplar perdido); **la red que fuerza un salto de flujo** (fuente de corriente en serie con una acoplada) contrastada en la misma tanda: i2(0⁺) = M/L2 y el impulso −(L1 − M²/L2)·δ en la tensión de L1 a mano, que se anula con k = 1, con 4 valores de M (también negativa); 3/3 mutaciones del término δ de `laplace.py`; impulsos de orden superior (δ'): rehusados hasta la decimoquinta tanda, **exactos desde la decimosexta** (L8); **con ondas no DC y con diodos a tramos desde el 2026-11-10 (decimosexta tanda)** por `acoplos.corriente_acoplada_estado`: el transitorio por tramos da x(t) de cada almacenador del equivalente por modos y, en cada t, el DC exacto de la red del instante (cada C como una V, cada L como una I, las fuentes a su valor en t y cada diodo en el estado que decidió el transitorio) da la corriente de cualquiera de las acopladas (`evalua(t, bobina)`); nunca exacta (estado a 50 cifras); rehúsa transistores, diodos sin modelo, almacenadores que cambian entre tramos y la corriente que el estado y las fuentes no fijan; contra la EDO escalar del flujo a mano con k = 1 (seno con 3 juegos de i(0⁻), dos con el mismo flujo; escalón; rampa PWL; dos tramos con cambio de red; 10⁻⁴⁵), un nodal propio en sympy con las M directas invertido por Talbot (tres bobinas de rango 1, dos modos nulos, con una C y una L sin acoplar; 10⁻¹⁸, medido 10⁻⁴², `slow`), el diodo a mano con el cambio ON → OFF en t* (10⁻⁴⁵ antes de t*, 10⁻²⁵ después) y dos diferenciales con otros caminos del motor (`corriente_acoplada_tramos` con k = 1, 10⁻⁴⁰; `solve_transitorio_acoplado` con k < 1, seno y pulso, `slow`); 13/13 mutaciones, cada una contra la prueba que la apunta, no contra el fichero entero (una, quitar el rechazo de transistores, sobrevivió a la primera prueba, que casaba el mensaje de otro rechazo; se corrigió la prueba); el signo de la V de una C solo lo ven las `slow`, sin mutar; **con diodos solo está contrastado con una variable de estado (el modo)**: con un C más (camino general del transitorio con diodos) se ejecutó un caso, sin oráculo; el coste es un transitorio por almacenador (medido: 20 s por variable en la red de dos bobinas, 265 s en la de tres con C y L, en esta máquina y con carga); **por Laplace en un tramo desde el 2026-11-10 (decimotercera tanda)**: `acoplos.corriente_acoplada` lleva la corriente a un nudo por una H de 1 Ω y la resuelve `resolver_laplace_acoplado` (fuentes como escalón); contra el nodal en sympy con M directas que tiene la corriente como incógnita (igualdad exacta en el caso a mano con k = 1 y en 6 redes sembradas de 2 y 3 bobinas con L de rango 1, comprobado que hay nb − 1 modos nulos), x(t) contra Talbot a 10⁻²⁰; 5/5 mutaciones; **corrientes iniciales incompatibles con |k| = 1 desde la decimocuarta tanda**: lo que se conserva es el flujo ψ = L·i(0⁻); la parte de i(0⁻) en el modo nulo está en ker L, no lleva flujo y salta en 0 sin impulso (la afirmación anterior, «se pierde: no se modela el impulso», era errónea: no hay impulso que modelar); contra las dos mallas a mano (i1 = ψ(0⁻)/2·e^(−t/2), i2 = i1/2) con 4 juegos de i(0⁻), dos de ellos que difieren en un vector de ker L, igualdad exacta, sin término polinómico en s, y contra el nodal en sympy; 3/3 mutaciones de m = Λᵀ·i (el salto de flujo forzado por la red, probado en la decimoquinta tanda: arriba) | sin tope ≠ verificado. Defecto corregido: el camino directo montaba los coeficientes a 28 cifras y rechazaba en falso redes con M = 1/3 («EXACT y HIGH_PRECISION no coinciden»). El equivalente es exacto si Λ y D son decimales finitos; si no, va a 50 cifras y `exacto = False`. Contrastado contra un MNA propio en mpmath que estampa las M directas (convenios de E/G/H/F calibrados antes contra el motor sin acoplo), una diferencial de 25 redes aleatorias por los tres caminos, LDLᵀ contra los menores principales en 60 matrices, 14 bobinas, el transitorio contra la exponencial de matriz y la forma cerrada a 10⁻³⁵ |
| L5 | Transitorio por tramos (`transitorio.py` + `transitorio_orden_n.py`) | N tramos, N resistencias y N fuentes **DC** por tramo. **Un almacenador** tras reducir N C o N L en serie/paralelo (`reduccion_almacenadores.py`): tres constantes, como antes. **Desde el 2026-11-07, N almacenadores**: lo que no se reduce a uno (un C y un L, C separados por R, puentes) y el grupo que cambia entre tramos van a `transitorio_orden_n`, que resuelve cada tramo con el circuito transformado (L7) y el vector de estado de **todos** los C y L (`EstadoInicial('valores')` o `'permanente'`); la redistribución de carga al conmutar sale de las condiciones en 0⁻ | en orden N: diodos y K **ya tienen camino** (diodos por `con_diodos_orden_n` desde el 2026-11-07; K por `solve_transitorio_acoplado` desde el 2026-11-08; **los dos a la vez desde el 2026-11-09**, con `modelos=`); **Q, M, J desde el 2026-11-09 (L5), numérico**: `transitorio_numerico` pasa cada tramo por `solve_transient` con el estado de cada C y L como `ic` del siguiente (estado inicial por valores, un valor si hay un solo almacenador, o el permanente previo por `dc_completo`), rotulado `exacto = False` y con el error estimado repitiendo cada tramo con el paso a la mitad (falla cerrado si pasa de 10⁻⁴ relativo; no es una cota: medido 1,6·10⁻⁷ estimado frente a 2,3·10⁻⁷ real). Contrastado con formas cerradas (NMOS en saturación y en corte a 10⁻⁹, NPN de Ebers-Moll en activa a 10⁻⁸, L con estado inicial y permanente previo a 10⁻⁷) y un RK4 propio con onda (10⁻⁵); 11/11 mutaciones detectadas (`tests/test_circuits_transitorio_transistores.py`); **desde el 2026-11-09 (cuarta tanda) una onda en un tramo que no empieza en 0 va en tiempo absoluto** (`TransientConfig.t_origin`: el integrador cuenta desde 0 y la fuente vale s(t + t₀); contra un RK4 propio con la onda absoluta a 10⁻⁵, que separa la lectura relativa por 10⁻², y contra la forma cerrada de una rampa en RC partida en dos corridas, con V y con I; 7/8 mutaciones detectadas: sobrevive quitar `t_origin` de la sonda BE que inicia TR, que solo mueve la derivada del primer paso) y **el JFET probado** (N, saturación y corte contra la forma cerrada a 10⁻⁹); fuera: un almacenador nuevo a mitad, un tramo sin final sin `horizonte`; más incógnitas o almacenadores que L7; una sola condición inicial con varios almacenadores (no se supone reposo); permanente previo que no fija cada estado (C en serie flotantes); una L con corriente que sale del circuito; en todos: Rth no pasiva. Desde el 2026-11-07, las fuentes `sine`, `sffm`, `step`, `pulse`, `pwl` y `exp` (y `am` desde el 2026-11-08) van a `transitorio_ondas` (ver L6) | en orden N, x(t) es exacta si las raíces lo son (L8); si no, numérica de Aberth (L9, `exacto = False`; sin tope de grado desde el 2026-11-08, medido hasta grado 30); el estado pasa entre tramos redondeado a 50 cifras; el contraste con `solve_transient` falta donde las `ic` forman lazos de C (se dice en la traza) |
| L6 | Transitorio con fuente sinusoidal (`transitorio_senoidal.py` + `transitorio_general.py`) | 1 almacenador tras la reducción de L5 y una sola ω: tres constantes, como antes. **Desde el 2026-11-07, N almacenadores y N frecuencias**: `transitorio_general` resuelve por superposición, con el régimen senoidal por fasores (`solve_ac`, una resolución por fuente) y lo demás por Laplace (L7) con el estado de todos los C y L menos el del régimen en t₀. **Desde el 2026-11-07 también N tramos y ondas `step`/`pulse`** (`transitorio_ondas.py`): cada tramo se parte en los quiebres de sus ondas y en cada trozo la fuente es `V₀ + k·(t − t₀)` (escalón más rampa: `V₀/s + k/s²` en L7); el estado de todos los C y L pasa de trozo en trozo a 50 cifras; así se conmuta con fuente alterna (`solve_transitorio` con varios `Tramo`). **Segunda ronda del 2026-11-07**: `pwl` y `exp` también a trozos (la `exp` como `Σ A/(s + α)` en L7); el SFFM por su serie de Bessel truncada con la cola ≤ 10⁻³⁰·`va` (una senoide más por componente); el pulso periódico en un tramo **sin final** (o con ≥ 4 periodos) por el **mapa de un periodo** (`transitorio_periodico.py`: N + 1 resoluciones de un periodo y `z_k = M^k·z_0` por potencias binarias), sin tope de trozos; las tres ondas nuevas también en `solve_transient` | (el `r=` del PWL entra desde el 2026-11-09: `"r"` en la onda, repite `[r, t_n]` desde `t_n`; con final se parte en las repeticiones, sin final va por el mapa de un periodo; el `td=` de ngspice, también desde el 2026-11-09: `"td"` retrasa toda la onda, se aplica al validar desplazando los puntos y `r` con suma exacta; la `am`, desde el 2026-11-08); una `exp` junto a un pulso periódico en un tramo sin final **ya no se rehúsa desde el 2026-11-10 (decimonovena tanda)**: sin diodos va por **superposición** (`transitorio_ondas._superpone`: las periódicas y el estado inicial por el mapa de un periodo, la que no se repite desde reposo por trozos, y la suma contrastada con el TR de la red entera si el tramo empieza en 0); contra la EDO del RC a mano intervalo a intervalo con la fuente entera, a 10⁻³⁸ (`tests/test_circuits_transitorio_superposicion.py`, 18) (el tope de 10⁴ en la razón de periodos se quitó el 2026-11-08); resonancia: **con L, C y f racionales no puede darse** (ω = 2πf es trascendente y los polos, algebraicos); lo que sí se rehúsa es una f a menos de ~10⁻⁴⁵ relativo de una resonancia, porque `solve_ac` va a 50 cifras y, aunque el fasor se sacara exacto de H(s) en jω (probado el 2026-11-09 y retirado), el régimen (~10⁶⁰) y la parte libre se cancelan y a 50 cifras no queda nada: el contraste numérico lo rechaza (falla cerrado). Quitarlo pide evaluar el tramo entero a precisión variable; con varios almacenadores, una sola condición inicial; lo que L7 no cubre | `td` se trata como desfase puro, no como retardo de arranque; con senoides o trozos la respuesta no es exacta (π, 50 cifras; el estado entre trozos redondeado a 50 cifras); contraste con `solve_transient` por trozo cuando arranca; cada trozo se contrasta con el evaluador de ondas de `solve_transient`. **Dos defectos hallados y corregidos el 2026-11-10 (decimosexta tanda)**: (1) **rechazo en falso**: el contraste con `solve_transient` iba siempre con 600 pasos de TR, para 40 periodos en un tramo sin final con un polo lento o para todo el tramo con final (15 y 6 pasos por periodo); un RC de 1 kΩ con 1 mF o 100 µF y un seno de 50 Hz se apartaba 1,5·10⁻² y 5,7·10⁻³ del numérico y **se rehusaba una respuesta correcta** («se aparta del numérico»). Ahora `transitorio_general.ventana_senoidal` pide 150 pasos por periodo de la senoide más rápida que pesa (amplitud ≥ 10⁻⁴ de la mayor) y, si pasan de 1500, se contrastan solo los primeros 10 periodos y la traza lo dice («contraste numérico parcial»): la ventana del contraste es **más corta** que antes en esos casos (antes fallaba); contra la forma cerrada del RC (10⁻⁴⁵, con final y sin final), el paso espiado en `solve_transient` y `ventana_senoidal` a mano; 6/6 mutaciones. **Resonancia de Q alto, medido y arreglado el 2026-11-10 (decimonovena tanda)**: un RLC serie de Q = 100, 1 000 y 10 000 a 0,1 % y 0,003 % de su resonancia se rehusaba en falso (desvío 4,2·10⁻³ a 4,4·10⁻³). `contrasta_numerico` hace ahora una segunda corrida al doble de pasos y decide de quién es el desvío: si las dos corridas coinciden entre sí y no con la respuesta, se rehúsa (como antes); si el desvío baja como h² y el extrapolado de Richardson cuadra a 10⁻³, se acepta (medido 3,5·10⁻⁶); si el numérico no converge, ventana 4 veces más corta (hasta 3 veces) y la traza dice «parcial». Contra v_C(t) por residuos a mano a 10⁻³⁸; una respuesta mal en todo el tramo, mal solo al final o desfasada se sigue rehusando (`tests/test_circuits_transitorio_resonancia.py`, 10). Afecta a los tres llamadores de `contrasta_numerico`; los otros dos (senoidal de orden N desde t = 0 y diodos) no tienen prueba propia del camino nuevo. No medido: Q > 10⁴. (2) **precisión**: `resuelve_tramo` sumaba los fasores con el contexto decimal ambiente (28 cifras) y el transitorio con senoides quedaba en ~10⁻²⁹ aunque aquí se dice 50 cifras (medido 1,6·10⁻²⁹ en un RL con seno; tras corregirlo, 10⁻⁵⁰); las pruebas anteriores toleraban 10⁻²⁵ y no lo veían |
| L7 | Circuito transformado de Laplace (`laplace_circuito.py`) | R, L, C, V, I y, desde el 2026-11-07, las dependientes E, G, H, F, el op-amp ideal O y el transformador ideal T (estampado de `mna/problem.py`; la corriente de control de una L o un C va en `s` con su condición inicial); **incógnitas = (nudos − 1) + fuentes V, sin tope desde el 2026-11-08** (antes ≤ 24, `TOPE_INCOGNITAS`; y antes del 2026-11-07, 8). Hasta 8 (`TOPE_GAUSS`), Gauss-Jordan sobre funciones racionales, sin cambios; por encima, solo la incógnita pedida por **Bareiss sin fracciones** sobre polinomios, con un mcd al final; sin tope de almacenadores desde el 2026-11-08 (antes ≤ 24 con más de 8 incógnitas). **Desde el 2026-11-08 (L7)**, por `normaliza_controles` (reescritura exacta antes de estampar, con la nota en la traza): razón de T igual a 0 (como en DC); H o F controlada por un devanado de un T con `control_ref = "T1:1"` (primario, 1→2) o `"T1:2"` (secundario, 3→4), por un amperímetro de 0 V intercalado; control circular F → … → F con Π(−β) ≠ 1, que solo admite corriente 0 en el ciclo (cada F del ciclo pasa a 0 A) | diodos **que cambian de estado**: `resolver_laplace_con_diodos` los sigue rehusando (no hay *una* función racional) y remite a **`laplace_tramos.resolver_laplace_a_tramos` (2026-11-10, decimonovena tanda)**, que da la transformada como suma de trozos con retardo, V(s) = Σ_k e^{−s·t_k}·∫₀^{Δ_k} v_k(τ)·e^{−sτ} dτ, con la transformada truncada de cada modo en forma cerrada (`en_s(s)` en s real o complejo, `evalua(t)`); un **ciclo límite** entra con 1/(1 − e^{−sP}). Nunca exacta con más de un trozo (los t_k son numéricos). **Desde la vigésima tanda (2026-11-10)**: **fuentes con onda** (`sine`, `sffm`, `am`, `step`, `pulse`, `pwl`, `exp`: cada trozo por `transitorio_general.resuelve_tramo`, con el régimen senoidal pasado a modos locales), **régimen periódico** con diodos (también subarmónico) con 1/(1 − e^{−s·qT}), **redes sin almacenadores** (con una C de relleno sin conexión con la red) y, con `horizonte=T`, la transformada **finita** ∫₀^T, que es lo que se da cuando el transitorio sigue **bajo demanda** (la entera no tiene forma finita: sin `horizonte` se sigue rehusando; `cota_cola` acota lo que falta solo si quien llama da una cota de |v|). Contra `quad` (media onda sin almacenadores, 10⁻⁴⁰), a mano (un pulso sobre el clamp, cinco trozos, t* a 10⁻⁴⁴ y V(s) a 10⁻³⁰; el clamp finito, 10⁻⁴⁰) y la EDO por Radau con el peso e^{−st} (rectificador con filtro, cierre periódico y finita, 10⁻⁹; medido 10⁻¹³). Sin oráculo: `sffm`, `am`, `pwl`, `exp`, un subarmónico, y un circuito real que vaya bajo demanda (el rechazo se prueba inyectado y `horizonte`, en circuitos que no lo necesitan). Contra V(s) a mano en s reales y complejos (un cambio y dos cambios con dos diodos, 10⁻⁴²), la escala en el tiempo, la truncada contra `mpmath.quad` (10⁻⁴⁵) y, `slow`, el Van der Pol a tramos contra un RK4 propio (`tests/test_circuits_laplace_tramos.py`); sin oráculo: Zener, polos numéricos, impulsos en un trozo; **diodos de estado fijo desde el 2026-11-09 (duodécima tanda)** por `resolver_laplace_con_diodos`: el transitorio con diodos sobre un tramo sin final decide el estado (un solo segmento con la cola certificada) y V(s) es la del equivalente lineal; contra V(s) a mano en sympy (carga por el diodo, con R2 y con Rs, en inversa siempre, sin almacenadores; igualdad exacta), el instante del cambio OFF → ON a mano (R2·C·ln(6/4,3), a 10⁻¹²) y x(t); 6/6 mutaciones (una, aceptar una cola sin certificar, solo la detecta una prueba que inyecta ese resultado: no hay un caso físico a mano); **Zener en ruptura desde la decimocuarta tanda** (Vz = 5,1 V, Rz = 100 Ω en paralelo con la C): en ruptura siempre, V(s) = v∞/s + (6 − v∞)/(s + 1/(C·R1‖Rz)) con v∞ = 63/11 V a mano, igualdad exacta, y x(t); entrada en ruptura (t* = −R1·C·ln(1 − 5,1/12)) y salida de ella (BRK → OFF) rehusadas con el instante a mano a 10⁻¹²; 4/4 mutaciones del estampado y la comprobación de BRK (polaridad, Vz por Vγ, Rz ignorada, signo de la corriente; una quinta, en `_holguras`, sobrevive porque es del barrido vo(vi) de L13 y Laplace no la usa); **K desde el 2026-11-09 (quinta tanda)** por `acoplos.resolver_laplace_acoplado` (equivalente por modos L = Λ·D·Λᵀ con T ideales, que el transformado ya estampa; condiciones iniciales de las acopladas pasadas a los modos, m = Λᵀ·i; |k| = 1 con modo nulo; exacto si Λ y D son decimales finitos, si no `exacto = False` y lo dice). Contra un nodal propio en sympy con las M **directas** (igualdad de funciones racionales en el primario/secundario a mano, 12 redes sembradas de 2 y 3 bobinas con condiciones iniciales y |k| = 1; 10⁻⁴⁰ en tres s donde Λ o D no son decimales) y x(t) contra Talbot (`mpmath.invertlaplace`) a 10⁻²⁰; 6/7 mutaciones detectadas (sobrevive dejar las condiciones de las acopladas también en el diccionario: son refs que el equivalente ya no tiene y se ignoran, mutante equivalente); el sello del informe es el MNA en s real **del mismo equivalente**, no independiente de él (`tests/test_circuits_laplace_acoplado.py`); `control_ref = "T1"` a secas (ambiguo: se rehúsa diciendo T1:1/T1:2); un ciclo de F con Π(−β) = 1 (la corriente queda indeterminada); ganancia con la dimensión equivocada; **impropia con cociente de grado ≥ 1 desde el 2026-11-10 (decimosexta tanda)**: `resolver_laplace` ya no la da por `UNSUPPORTED`, el cociente exacto da los impulsos δ^(k) (L8); **la H/F controlada por un devanado de un T (`T1:1`/`T1:2`) ya no es solo de aquí desde el 2026-11-09**: DC exacto, AC, Newton no lineal, pequeña señal, sensibilidad y transitorio la estampan como la incógnita auxiliar del devanado (`mna.dependent.transformer_leg`; contrastado contra la misma red con un amperímetro de 0 V explícito, a mano y con v_c = 0,4·v_a en cada paso del transitorio; 9/9 mutaciones detectadas, `tests/test_circuits_control_por_devanado.py`) (los topes de 24 incógnitas y 24 C + L se quitaron el 2026-11-08) | medido una vez, en esta máquina: escalera de 24 incógnitas en 0,12 s; red densa de 13 incógnitas y 25 almacenadores en 2,8 s (Gauss-Jordan tardaba 49,7 s con 9 incógnitas y 11 almacenadores) |
| L8 | Fracciones parciales exactas (`laplace.py`) | denominador de grado N con raíces racionales y, **desde el 2026-11-08 (L8), cualquier número de cuadráticas racionales, repetidas o no, de raíces complejas o reales irracionales** (`factoriza_completa`: libre de cuadrados por Yun, raíces racionales, y cada cuadrática separada por un candidato redondeado desde las raíces numéricas **y comprobado dividiendo exacto**; cada bloque `q^m` por Taylor exacto en Q(√d), con términos `t^p·e^{σt}·(kc·cos + ks·sin/ω)` o con cosh/sinh, coeficientes racionales); antes, como mucho 1 cuadrática irreducible simple. Raíces racionales: divisores si los coeficientes enteros son ≤ 10¹²; por encima, **aislamiento exacto por Sturm** (cadena primitiva entera) y bisección hasta `< 1/(2a²)`, con comprobación exacta (desde el 2026-11-07; antes, la división por tentativa hasta √n no acababa con 40 cifras) | **desde el 2026-11-11 (vigesimoprimera tanda), ninguna N/D con D ≠ 0** por defecto: un factor de grado ≥ 3 sin raíces racionales ni cuadráticas racionales (s³ + s + 1, s⁴ + 3s² + 1) va como **suma exacta sobre sus raíces** (`laplace_raices`: Σ_{P(r)=0} e^{rt}·Σ_j c_j(r)·t^{j−1}/(j−1)!, con los c_j polinomios en r de coeficientes exactos, calculados en Q[r]/(P) y comprobados por la identidad de la traza; la fórmula es exacta, la evaluación en un t usa las raíces certificadas por discos de Smith y los momentos x^(k)(0⁺) exactos); los **impulsos** son el comportamiento por defecto; y los coeficientes admiten **π** (`PI`) e **irracionales algebraicos reales** (`raiz_cuadrada`, `raiz_n`, `raiz_real`), exactos, así que ω = 100π entra. Se rehúsa solo lo que no es una entrada: D = 0, un `float`, constantes que no son independientes (√2 junto a √8: falla cerrado) y otras trascendentes (e, ln 2: no tienen símbolo). Con `raices=False` o `impulsos=False` se conserva el rechazo de antes (lo usan `respuesta_general` y `transitorio_orden_n`; `resolver_laplace(numerico=True)` deja ese factor en el camino numérico). Historia: un factor irreducible de grado ≥ 3 sin raíces racionales se rehusaba (iba a L9); **impropia más allá de δ: desde el 2026-11-10 (decimosexta tanda) solo se rehusaba sin `impulsos=True`** (opcional porque `respuesta_general` y `transitorio_orden_n` cuentan con el rechazo); con ella, y en `resolver_laplace`, el cociente exacto N = q·D + R da `q_k·δ^(k)(t)` exactos (término `delta_n`; valen 0 en t > 0 y `evalua` no los suma); ω irracional (100π no era un `Fraction`: la senoide iba, y sigue pudiendo ir, por fasores en L6) | lo rehusado pasa a L9 si se pide `numerico=True`; medido: grado 22 en 5,2 s. Impulsos: pesos contra `sp.div` en 7 cocientes de grado 1 a 5 (con huecos, raíces múltiples y complejas), recombinación exacta en s, la parte regular contra `inverse_laplace_transform` de sympy (10⁻⁴⁰), dos y tres derivadores inversores ideales en cascada contra H = −Z_f·Y_in a mano (δ', δ'' y, con una carga R-L, una exponencial; igualdad exacta de V(s) y de los pesos) y los pesos de `laplace_numerico`; 9/9 mutaciones (`tests/test_circuits_laplace_impulsos.py`) |
| L9 | Laplace numérico (`laplace_numerico.py`, Aberth, `exacto = False`) | grado del denominador **sin tope desde el 2026-11-08** (antes ≤ 24, `_TOPE_GRADO`): empieza a 60 cifras y dobla la precisión hasta la que la cota de separación de raíces de Mahler da por suficiente, con complejos de precisión variable propios (`DecimalComplex` va a 50 fijas); estrictamente propia, **polos simples**. Desde el 2026-11-07: radio inicial por la cota de Fujiwara (la de Cauchy llegaba a 10⁵² con raíces de 10⁶) y parada **relativa** al módulo de la raíz (`< 10⁻³²`); la recombinación a 10⁻³⁰, que falla cerrado, sigue igual | **desde el 2026-11-09 (L9) ni polos múltiples no racionales ni impropias**: Yun exacto separa D = c·Π P_k^k, Aberth va sobre cada P_k (raíces simples) y los coeficientes de 1/(s − p)^j salen de la serie de Taylor de N/Q en p (respuesta con t^m·e^{pt}, `potencias`); el cociente exacto de una impropia da impulsos δ^(k) exactos (`impulsos`, no se suman en t > 0). Contrastado con formas cerradas a mano (1/(s² ∓ 2)², 1/(s² + 1)³, impropias) a 10⁻²⁸ y, sin forma cerrada, (s + 1)/(s³ + s + 1)² contra raíces de `mpmath.polyroots` y residuos por `mpmath.diff` a 10⁻²⁵ y Talbot a 10⁻¹⁵; `cruces` (modos, cota, derivada) lleva la potencia; 12/12 mutaciones detectadas (`tests/test_circuits_laplace_numerico_multiples.py`). Se sigue rehusando lo que no pase la recombinación ni a la cifra de la cota (falla cerrado). **Medido (2026-11-08): la escalera RLC de grado 22, que antes no convergía, pasa a 60 cifras; la de grado 30 sube sola a 120** (103 s en esta máquina), contrastadas con `mpmath.invertlaplace` | aproximado y rotulado como tal; el techo real depende del condicionamiento, no solo del grado |
| L10 | Diodos a tramos (`tramos.py` + `tramos_lcp.py`) | **Hasta 8 diodos y 256 estados**: enumeración exhaustiva (decide cuántos estados son consistentes). **Desde el 2026-11-07, N diodos sin tope en el código**: por encima, complementariedad lineal (LCP) desde un estado base resoluble, con q y M medidos con N + 1 DC exactos (un par por diodo y dos por Zener), Lemke lexicográfico y el estado comprobado con el mismo comprobador de hipótesis. **Transitorio con diodos** (`solve_con_diodos`): un almacenador con DC, por despeje exacto de t* como antes; **desde el 2026-11-07, N almacenadores, fuentes senoidales, `step`/`pulse` y Zener** (`transitorio_general.con_diodos_orden_n`; el Zener con su estado de ruptura BRK: dos holguras en OFF), por segmentos lineales con el cambio de estado localizado por muestreo (1/16 de la escala más rápida que sigue viva: desde el 2026-11-08 un polo que ha decaído e^{−80} deja de marcar el paso, sin el tope de 20000 muestras) y bisección a 50 cifras | **desde la séptima ronda (2026-11-08) ninguno por el régimen ni por la frontera**: un tramo sin final que no se cierra (Poincaré o periódico sin converger, cola de varias frecuencias sin pérdidas que no se decide, senoides junto a una onda que no se repite) sigue **bajo demanda** (cada trozo se resuelve cuando se pide un t en él; coste ∝ t; el periódico sigue buscando el cierre con todo q ≤ n/4); en la frontera (cambios que dan vueltas, estado sin solución, cambios que se acumulan sin avanzar t, o varios diodos que cambian a la vez) se prueban **todos** los estados y vale el que cumple cada holgura ≥ 0 o, si es 0, con la primera derivada no nula positiva. Se rehúsa solo lo que el modelo no tiene: en la frontera **ningún** estado vale (comprobado con los 2^N / 3^k estados: el modelo a tramos no tiene solución que avance). Antes (sexta ronda): se rehusaban el régimen sin cierre, la convergencia lenta, los órdenes > n/4, la cola indecidible y el castañeteo | **unicidad decidida** desde la séptima ronda: con matriz P, `probada`; si no, `enumerada` (todos los estados del LCP por ramas, poda por LP exacto en `Fraction` con holgura 10⁻²² relativa, porque q y M salen de DC a 28 cifras; un estado con el reparto indeterminado no cuenta, como en la enumeración; `alternativas` exacto); antes `no_comprobada`. En el transitorio, `continuacion_unica = False` si en una frontera varios estados valen con respuestas distintas (se sigue con el de menos cambios). Zener sin fuga (con `Rs` desde el 2026-11-08). Sin tope ≠ verificado: la enumeración del LCP es exponencial en el peor caso (medido: 40 en serie 14 s, 81 nodos; 10 ideales en paralelo 0,5 s). t* es **numérico** (bisección a 10⁻⁴⁵) con cada intervalo certificado (`cruces.py`); el cierre periódico, el ciclo límite y la elección en la frontera son numéricos a 50 cifras (derivadas de `cruces.chorro`). Medido en circuitos reales: sexta ronda (Lemke en rayo, ciclo límite, subarmónico de orden 3, régimen sin periodo, castañeteo) y séptima (diodos iguales en paralelo, cambios que dan vueltas, tres estados que valen, LC sin pérdidas forzado y dos tanques sin pérdidas bajo demanda). **Defecto corregido el 2026-11-10 (decimosexta tanda)**: `solve_con_diodos` con un solo almacenador tomaba un estado inicial «valores» por «permanente» y reventaba con `AttributeError` (no era un rechazo: era una excepción sin tratar); ahora lo trata como `solve_transitorio` (contra la forma cerrada del RC con diodo; 2/2 mutaciones). **t* a 50 cifras desde el 2026-11-10 (decimonovena tanda)**: (1) en el camino de un almacenador, x(0) y el segundo punto de la recta de cada sonda se pasaban a decimal en el contexto ambiente (28 cifras): t* se apartaba 8,7·10⁻²⁹ relativo; ahora 2·10⁻⁴⁹; (2) en el camino general, la bisección localizaba a 10⁻⁴⁵ el punto donde la holgura baja de **−tol** (10⁻³⁰), no su cero: t* quedaba desplazado tol/|h'| (medido 3·10⁻³¹ relativo); `cruces.Holgura._afina` da ahora unos pasos de Newton hasta el cero si el cruce es transversal (en una tangencia se deja como estaba): medido 10⁻⁴⁹; (3) el periodo de un ciclo límite se restaba a 28 cifras. Lo fijan las pruebas de `tests/test_circuits_laplace_tramos.py` (t* a mano a 10⁻⁴⁵); el camino de un almacenador se midió a mano y no tiene prueba propia a esa tolerancia |
| L11 | Equivalente simbólico serie/paralelo (`simbolico.py`) | **sin tope de símbolos desde el 2026-11-08** (antes ≤ 12, `TOPE_SIMBOLOS`): la reducción es lineal en las ramas | lo que no es serie/paralelo (va a L12) | — |
| L12 | MNA simbólico (`mna_simbolico.py`) | hasta 12 incógnitas (`TOPE_DP`), determinante por programación dinámica (`2^N·N`; medido una vez: 10 en 0,3 s, 12 en 1,4 s); **por encima, sin tope desde el 2026-11-08** (antes `TOPE_MNA` = 12): Bareiss sin fracciones sobre polinomios de Laurent (filas llevadas a exponentes ≥ 0 por un monomio; división exacta que falla cerrado), coste polinómico | — (el segundo camino, Thévenin o MNA del motor en `s` real, sigue decidiendo) | tiempos de una sola medición, sin garantía |
| L13 | Característica vo(vi) con diodos (`tramos.barrido_caracteristica`) | N ≥ 2 valores de la entrada, **sin tope** de puntos; cada punto hereda L10. **Desde la séptima ronda las rupturas salen de recorrer todo el intervalo**: con el estado fijo la red es lineal en vi, cada holgura es α + β·vi y la ruptura es −α/β (despeje sobre DC a 28 cifras); el estado siguiente es el que vale justo a la derecha. Antes: bisección de 60 pasos entre puntos con estados distintos | menos de 2 valores. Si el recorrido no puede seguir (un estado sin solución o un nudo flotante con todo apagado), se vuelve a la bisección de antes y `detalle` lo dice (desde la séptima ronda, el cambio que va y vuelve entre dos puntos ya se ve) | los barridos de `mna/analysis.py` (≤ 2 000 puntos, Monte Carlo ≤ 10 000, peor caso ≤ 10 parámetros) son de CI-6, no de CI-2 |
| L14 | Síntesis desde Bode (`sintesis.py`, `sketch_rc`, **`materializa` desde el 2026-11-09**) | N esquinas reales de orden 1, cada una como una etapa RC o CR desacoplada. **Desde el 2026-11-09 (L14)**, `materializa` monta el circuito con valores: polos y ceros reales de cualquier orden (una etapa por factor), pares de polos con Q (Sallen-Key de ganancia 1) y de ceros con Q (no inversor con R + L y C), integradores/derivadores y K de cualquier signo, todo con op-amps ideales (sin carga entre etapas por construcción); `sketch_rc` ya no deja orden ≥ 2 ni Q como «biquad activo, CI-9» | valores ideales; **desde el 2026-11-09**, `normaliza` y `valor_e` los llevan a E6, E12 o E24 (el más cercano en cociente) y recalculan H(s) exacta con el desvío de módulo y fase; **E48, E96 y E192 desde el 2026-11-09 (novena tanda)**: por la fórmula de 3 cifras con comparaciones enteras exactas ((2r − 1)^n ≤ 200^n·10^i, sin coma flotante) y la única excepción documentada (E192, i = 185: 9,20 y no 9,19); contrastadas contra las listas de una fuente **secundaria** (Wikipedia inglesa, texto bruto descargado el 2026-11-09, cuya lista y tabla coinciden entre sí), no contra la norma IEC 60063, que no está a mano; contra el redondeo de mpmath a 60 cifras (solo difiere i = 185) y diferencial con `filtros.valores_serie` (que gana E192 con la misma excepción); 7/7 mutaciones; **sensibilidad a tolerancias desde el 2026-11-09** (`sintesis_tolerancias.sensibilidad_tolerancias`): a ω fija H es de Möbius en cada R, C o L (estampado de rango 1), así que tres evaluaciones exactas del MNA en s dan S = ∂ln H/∂ln x **exacta** (dos más de control, falla cerrado); peor caso por frecuencia en la esquina de primer orden evaluada exacta o, con `exhaustivo=True`, en las 2^n esquinas (sin tope). Contrastado con el RC a mano (S con igualdad de racionales, dB a 10⁻⁴⁰) y con `mp.diff` sobre el Sallen-Key de Q = 5 a 10⁻¹⁰; 8/8 mutaciones detectadas. **Defecto corregido de paso**: `normaliza` ponía el valor en base con la unidad original (1,2 kΩ salía 1,2 MΩ con un `Materializado` en kΩ; los de `materializa` van en base y no se veían afectados). **Desde el 2026-11-09 (cuarta tanda), op-amps reales** (`sintesis_opamp`: cada O por el macromodelo de un polo A(s) = A0/(1 + s·A0/GBW) con E, R y C, H exacta si A0 y A0/GBW son decimales finitos; GBW en rad/s; `efecto_opamp` da ΔdB y Δfase y `sensibilidad_tolerancias(..., opamp=(A0, GBW))` analiza con él; contra el seguidor A/(1 + A) y el Sallen-Key por sus ecuaciones de nudos a mano, con igualdad exacta; 12/12 mutaciones) **y Monte Carlo** (`monte_carlo_tolerancias`: uniforme en una rejilla 10⁻⁶ de la tolerancia, con semilla, H exacta por muestra; **estadístico, no una cota**: banda DKW-Massart para la CDF y Hoeffding para el rendimiento, ε = √(ln(2/α)/(2n)); contra la CDF exacta del RC por `mp.quad`, error medido por debajo de ε/2 con n = 1500; 10/10 mutaciones). **Desde el 2026-11-09 (quinta tanda)**: segundo polo (`polo2`, A(s) = A0/((1 + s·A0/GBW)(1 + s/ω₂)), otra celda R-C y un seguidor), resistencia de entrada diferencial (`rin`) y de salida (`rout`), también por un dict en `opamp=`; contra el seguidor con carga por su nudo de salida a mano y el Sallen-Key con la A de dos polos, igualdad exacta (10⁻⁴⁰ con 1/ω₂ no decimal y `exacto = False`); 10/10 mutaciones (una de la frontera R = 0 sobrevivía y se añadió la prueba). Monte Carlo con **normal truncada** a ±t, σ = t/3 (`distribucion="normal"`): contra la CDF exacta del RC por `mp.quad` con la densidad truncada, error medido por debajo de ε/2 (n = 1500), y una prueba determinista de las colas (n = 3000: nada pasa de ±t y algo pasa de ±0,7·t); 6/6 mutaciones (dos del truncamiento sobrevivían con solo la banda y se añadió esa prueba). **Saturación y slew rate del op-amp desde el 2026-11-09 (décima tanda)**, fuera de H(jω) (son de gran señal): `sintesis_opamp.con_limites` monta el macromodelo de un polo (E de A0 → 1 Ω → b → 1 Ω → c con C = A0/(2·GBW); sin límites activos, la misma H(jω) que `con_opamp_real`, igualdad exacta) con c sujeto a [Vsat−, Vsat+] y b a c ± SR·C (sobre una copia de c, para que la corriente del diodo no vuelva a la C) por diodos ideales; `dc_con_limites` por `tramos.solve_piecewise` (el resolver DC de CI-1, a 28 cifras) y `transitorio_con_limites` por el transitorio con diodos general (50 cifras, no exacto; su contraste numérico interno con `solve_transient` es casi todo el coste: 12 s la saturación, 384 s el slew rate); contra formas cerradas a mano: DC lineal y saturado (también asimétrico), el escalón que satura (t* medido a 1,7·10⁻³⁰ relativo del de mano, v(t) a < 10⁻³⁰), sin saturar y con salida inicial, y el escalón en el seguidor limitado por slew (rampa SR·t hasta t₁ y luego la exponencial); 8/8 mutaciones; **defecto de diseño hallado al contrastar**: con las fuentes del límite sobre c, la corriente del diodo volvía a la C y no limitaba (la salida subía 8 veces más deprisa); **desde la undécima tanda**, `rout` con saturación (la tensión sujeta es la interna: con carga satura por debajo de Vsat; DC contra V = k·c a mano, 4 entradas, lineal y saturado) y **varios O con límites en el tiempo** (dos seguidores en cascada: O1 satura y O2 lo sigue, contra la forma cerrada a mano con el término t·e^{−αt} antes de t* y la relajación después; 69 s); 4/4 mutaciones; **saturación con `polo2` y `rin` desde la duodécima tanda** (la sujeción en el primer polo y la segunda celda detrás, sin límites activos igual H(jω) que `con_opamp_real` con igualdad exacta; DC con Rin y resistencia de fuente contra Gauss a mano, lineal y saturado; el escalón con dos polos que satura contra la solución por `mp.expm` y `findroot` del sistema 2×2 a mano, t* y v(t) a 10⁻²⁵, 179 s, `slow`; 5/5 mutaciones); **la recuperación de saturación con retardo, desde el 2026-11-10 (decimonovena tanda)**: `transitorio_con_recuperacion(..., t_rec=)`: al dejar de estar sobreexcitado, el nudo interno sigue sujeto a su Vsat durante `t_rec` (un dato de quien llama, el mismo para los dos límites y todos los O) y después se suelta; por fases, con el estado de todos los almacenadores pasando de una a otra; contra las formas cerradas de un comparador en lazo abierto (un escalón, dos salidas una de cada límite, un hueco más corto que `t_rec`, y la tensión de una carga RC por su EDO a mano; 10⁻⁴⁰) y diferencial con `transitorio_con_limites` (`t_rec = 0`) (`tests/test_circuits_opamp_recuperacion.py`, 19); sin oráculo junto a slew rate, `polo2`, `rin`, `rout` o varios O; **deriva térmica del offset desde el 2026-11-10 (decimotercera tanda)**: `offset_opamp(..., tc_vos=, tc_ib=, tc_ios=, delta_t=)`, cada máximo pasa a valor + |tc|·ΔT y el peor caso sigue exacto por linealidad (la deriva lineal la da quien llama: no es un modelo térmico); contra el no inversor a mano en sus 4 combinaciones de signos; 4/4 mutaciones; **el offset de DC, desde el 2026-11-09 (octava tanda)**: `sintesis_opamp.offset_opamp` con Vos en serie con la entrada + e Ib± = Ib ± Ios/2 entrando en cada entrada, la señal anulada y el MNA en s exacto en s = 0 (una resolución por fuente), coeficientes exactos y peor caso exacto Σ|c|·valor por linealidad; rehúsa sin camino de DC (integrador ideal); valores por O (`por_opamp`) y con el macromodelo (A0 finita); contra el no inversor a mano (4 juegos de R), la compensación Rp = Rin‖Rf (∂V/∂Ib = 0), A0 finita por Cramer (3 A0 × 3 GBW, también A0/GBW no decimal), dos etapas a mano en las 64 combinaciones de signos (cada una exacta y el máximo); 10/10 mutaciones tras quitar una rama muerta (el factor s común: `Racional` ya es canónica, la mutante era equivalente); fuera la deriva térmica, la impedancia de modo común, otras distribuciones las tolerancias **por op-amp desde el 2026-11-09 (octava tanda)**: claves `O1:A0`, `O1:GBW`, `O1:POLO2` (solo ese O; H es de Möbius en ellas porque 1/A(s) es afín en 1/A0, 1/GBW y 1/ω₂, así que grado 1 con 5 puntos), valores nominales distintos por O (`por_opamp` en `opamp=`), cada O con su valor en el peor caso y su muestra independiente en Monte Carlo; contra dos seguidores en cascada con O1 y O2 distintos a mano (H = k₁·k₂, igualdad exacta de H y de las seis S), la identidad de la regla de la cadena (S del lote = S_O1 + S_O2, exacta), las 4 esquinas a mano (10⁻⁴⁰) y Monte Carlo muestra a muestra (reproduciendo la semilla, 10⁻⁴⁰); 9/10 mutaciones (la superviviente, quitar el rechazo de una ref que no es un O, es equivalente: `aplica_opamp` rechaza la misma ref con el mismo mensaje antes de calcular); siguen fuera la correlación entre O y una tolerancia de lote sobre un parámetro que `por_opamp` cambia (se rehúsa); **sensibilidad exacta a A0, GBW y ω₂ desde el 2026-11-09 (séptima tanda)**: con n op-amps del mismo lote H es racional de grado ≤ n en z = A0, 1/GBW o 1/ω₂, así que se ajusta con 2n + 1 puntos z₀(1 + δ) decimales y se comprueba en 2n + 3 (falla cerrado si no cuadra), S = p₁/p₀ − q₁ con Q(0) = 1 y S_GBW = S_ω₂ = −S_z; rehúsa («no hay ajuste exacto») si la C nominal ya está redondeada; las esquinas de peor caso con A0/GBW/ω₂ se rehacen con el op-amp y se marcan si alguna C va a 50 cifras; contra el seguidor (grado 1) y dos seguidores en cascada (grado 2) a mano con igualdad de racionales, y el peor caso exhaustivo contra las esquinas a mano a 10⁻⁴⁰; 8/8 mutaciones; **en Monte Carlo sí desde el 2026-11-09 (sexta tanda)**: `tolerancias` con `A0`, `GBW`, `POLO2` y `opamp=`, el mismo valor en todos los O por muestra (un lote; no por op-amp), las C no decimales a 50 cifras y contadas; contra la CDF exacta del seguidor (|1/H|² = (1 + 1/A0)² + (ω/GBW)², monótona) por `mp.quad`, error por debajo de ε/2 con n = 1200; 6/6 mutaciones; un par de ceros usa una L (un GIC no se monta) | contrastado: la H(s) del circuito por el MNA en s exacto contra la de la forma (igualdad exacta en 37 de 40 formas sembradas; en las otras 3, valores no decimales redondeados a 50 cifras y `exacto = False`, a 10⁻⁴⁰ en jω). Defecto corregido de paso: `bode._h_compleja` ignoraba Q |
| L15 | Distribución (cap. 15) | la parte eléctrica, modelando la línea como red resistiva de N tramos con `solve_fasorial`. **Desde el 2026-11-09 (L15), `circuits/linea.py`**: R = L/(γS) por conductor, X en Ω/km, caída por momentos (monofásica y trifásica, con reactancia y cargas inductivas o capacitivas), sección mínima por caída máxima con las secciones normalizadas de la IEC 60228, y la caída de la línea como red en escalera resuelta con `solve_fasorial` (contraste de la aproximación) | las tablas del REBT (ITC-BT-06/07/19: intensidades admisibles, factores, caídas máximas) y γ por material y temperatura **no** están (datos normativos que no se escriben de memoria: γ y e_max los da quien llama); **criterios térmico y de cortocircuito desde el 2026-11-09**, con los datos normativos puestos por quien llama: `intensidad` (P/(U·cos φ), P/(√3·U·cos φ)), `seccion_por_intensidad` (tabla {S: I_z} del que llama), `seccion_por_cortocircuito` (adiabática S ≥ I·√t/k, k del que llama; su rango de validez en t no se comprueba), `perdidas` y `seccion_minima` (la que manda); a mano, metamórfica (t × 4 → S × 2) y 6/6 mutaciones. **Defecto corregido de paso**: `seccion_por_caida` devolvía la sección calculada redondeada a 28 cifras. **Tablas del REBT desde el 2026-11-10 (decimonovena tanda), `circuits/rebt.py`**: lo que el BOE publica como tabla HTML o como frase en el texto consolidado del RD 842/2002 (descargado el 2026-11-10; URL, SHA-256 del HTML y huella de los datos en `rebt.FUENTE`), **extraído por programa** (`tests/circuits_rebt_extrae.py` → `rebt_datos.py`), no de memoria: ITC-BT-07, intensidades admisibles de cables de Cu y Al (XLPE, EPR, PVC) enterrados (tablas 4 y 5) y al aire en galerías (11 y 12), factores de corrección (6, 7, 8, 9 y 13; **sin interpolar**: fuera de lo tabulado se rehúsa), temperaturas máximas (2) y densidades de cortocircuito (16 y 17); y las caídas de tensión máximas de las ITC-BT-14, 15 y 19, leídas de su frase. **Dos filas anómalas en la fuente** (70 mm² tripolar: Al enterrado y Cu al aire dan más para EPR que para XLPE): no se sabe cuál es la errata y se rehúsan las dos casillas (con `tal_cual=True`, lo publicado). **Siguen fuera**: la Tabla 1 de la ITC-BT-19 (en el BOE es una **imagen**: no se transcribe a ojo), la ITC-BT-06, la UNE 20460-5-523, la IEC y los catálogos; γ por material y temperatura | momentos contra fórmulas a mano; la escalera de `solve_fasorial` contra una escalera propia en mpmath a 10⁻²⁵; la aproximación converge a la escalera con la carga (error ∝ P) |

**Cambio del motor (2026-11-07): L5 y L6 sin tope de N en serie/paralelo.**
`circuits/reduccion_almacenadores.py` reduce, hasta el punto fijo, los grupos
de C o de L en paralelo (mismo par de nudos) y en serie (nudo interno que solo
tocan esos dos y que no es la referencia). Lo usan las tres entradas:
`solve_transitorio`, `solve_con_diodos` y `solve_transitorio_senoidal`. Si el
almacenador pedido no forma grupo, el circuito vuelve sin tocar.

- **Segundo camino** (falla cerrado): el |Z| del grupo original en el MNA de
  alterna (`solve_ac`, 50 cifras), en 1 Hz, 1 kHz y 1 MHz, tiene que coincidir
  con el del equivalente a 10⁻³⁰ relativo.
- **No se contrasta con el transitorio numérico del circuito original**:
  `solve_transient` pasa cada `ic` a una fuente en t = 0, y C en paralelo (o L
  en serie) forman lazos de fuentes con matriz singular (`inconsistent initial
  conditions`). Es un límite del motor numérico, medido.
- **Defecto previo corregido**: `SolucionTransitorio.evalua` convertía `t` a
  `Decimal` con la precisión ambiente (28 cifras); con un `t` no decimal exacto
  (1/6000) perdía 22 cifras. Ahora la conversión va a 50 cifras.
- **Evidencia local** (`tests/test_circuits_ci2_reduccion_almacenadores.py`,
  17 pruebas): C en paralelo con N = 2, 5 y 40 y en serie con N = 2, 3 y 6
  (orientaciones mezcladas), anidado `(C1 ∥ C2) + C3` con τ exacto, L en serie
  y en paralelo; oráculos: forma cerrada a mano y `resolver_laplace` sobre el
  circuito **original sin reducir** (otro motor, que ve cada elemento por
  separado); senoidal y con diodos frente al camino de un solo almacenador
  equivalente; rechazos (C y L, nudo interno con otra conexión, `ic` propio,
  grupo que cambia entre tramos); y una reducción falseada que el segundo
  camino detecta. Regresión (2026-11-07, Linux sin pantalla): los 55 ficheros
  de `tests/` que usan `transitorio`/`solve_con_diodos` más todos los
  `test_circuits_ci2_*.py` y `test_circuits_mujal_marin_*.py`, con
  `QT_QPA_PLATFORM=offscreen python -m pytest <ficheros> -p no:cacheprovider
  -o addopts="" -q -m "not external"`: **1954 pasan, 0 fallan, 103
  deseleccionadas** (`external`: ngspice y similares, no ejecutadas), 42 min.
  Ni la suite completa ni la CI de GitHub se han ejecutado.
- **No cubierto**: N > 40, fuentes dependientes dentro del grupo, puentes y
  estrellas (no son serie/paralelo y siguen rehusados), la UI y `application/`.

**Cambio del motor (2026-11-07): L7 de 8 a 24 incógnitas.**
`laplace_circuito._resuelve_una` resuelve solo la incógnita pedida por
eliminación de Bareiss sin fracciones (división exacta por el pivote anterior,
comprobada: si deja resto, falla cerrado); hasta 8 incógnitas se queda la
Gauss-Jordan de siempre. Al subir el tope aparecieron dos cuellos de botella
que ya existían y que ahora se ven:

- **L8, raíces racionales**: `_divisores` divide por tentativa hasta √n; con
  coeficientes de 40 cifras no acababa (más de 500 s con 12 incógnitas, cortado).
  Por encima de 10¹² se usa el aislamiento por Sturm con comprobación exacta;
  `factoriza` las busca una sola vez.
- **L9, Aberth**: no convergía con grado 14 por el radio de Cauchy y el
  criterio absoluto (medido: la corrección se queda en 3·10⁻³⁵ absoluto en
  raíces de 5·10⁵).

Evidencia local (`tests/test_circuits_ci2_laplace_bareiss.py`, 22 pruebas):
Bareiss da la **misma** `V(s)` que Gauss-Jordan, como dato, en cada nudo de 7
redes (escaleras de 3 a 12 etapas y redes densas de 4 a 7 nudos); escaleras de
9, 16 y 22 etapas contra el MNA exacto en `s` real (otro motor) a 10⁻¹²; la
tubería numérica con 10, 14 y 18 almacenadores contra `mpmath.invertlaplace`
(Talbot) a 10⁻¹²; grado 22 rehusado en voz alta; tope de almacenadores; sistema
singular; raíces racionales por Sturm en polinomios construidos (raíz doble,
cuadrática irreducible, ±√2, coeficientes de 7³⁰) y coincidencia con el método
de divisores donde valen los dos.

Regresión (2026-11-07, Linux sin pantalla, `-m "not external"`): los 44
ficheros de `tests/` que usan `laplace`/`factoriza`/`fracciones_parciales` más
todos los de CI-2 y Mujal-Marín. **Primera ejecución: 15 fallos** por un defecto
de este mismo cambio (`factoriza` buscaba las raíces racionales una sola vez y,
con término independiente 0, el método de divisores solo propone 0: la raíz
−1000 de `s(s+1000)` se perdía); corregido en el commit siguiente. **Segunda
ejecución: 2225 pasan, 0 fallan.** Además, los 58 ficheros que ejercitan de
forma indirecta los módulos que llaman a Laplace (`application/circuits.py`,
`dibujo`, `grafo_simbolico`, `respuesta_general`, `circuitos_basicos`,
`analisis_filtros`; `-m "not external and not perf"`): 1949 pasan, 26 omitidas
y **1 falla**, `test_circuits_ci12_ui_render.py::test_un_lienzo_sin_datos_no_dibuja_nada`.
Esa prueba **falla igual en `9fdef35`** (antes de estos cambios) ejecutada sola,
y en esta rama pasa sola: es previa, inestable y ajena a este cambio; no se ha
tocado. Ni la suite completa ni la CI de GitHub se han ejecutado.

**No cubierto**: más de 24 incógnitas o almacenadores, grado ≥ 22 por la vía
numérica en redes mal condicionadas, tiempos garantizados (todos son de una
medición en esta máquina), la UI y la CI.

**Cambio del motor (2026-11-07): L5 sin límite de orden.**
`solve_transitorio` sigue resolviendo por tres constantes lo que se reduce a un
almacenador (sin cambios). Lo demás ya no se rehúsa: si tras reducir queda más
de un C o L, o si el grupo serie/paralelo cambia entre tramos, pasa a
`transitorio_orden_n.solve_transitorio_orden_n`. Por tramo: MNA en `s` con las
condiciones de **todos** los almacenadores como fuentes; `v_C(s) = V_a − V_b` e
`i_L(s) = (V_a − V_b)/(s·L) + i_L(0⁻)/s`; antitransformada exacta (L8) o
numérica (L9, rotulada); el estado de todos al final del tramo pasa al siguiente
a 50 cifras. Condición inicial: `EstadoInicial('valores', valores={...})` con
todos (no se supone reposo) o `'permanente'` (un DC con los C abiertos y las L
en corto). Segundos caminos: las `V(s)` de los nudos de los almacenadores contra
el MNA exacto en `s` real (otro motor) y la recombinación exacta, que fallan
cerrado; y `x(t)` contra `solve_transient` con todas las `ic` cuando ese motor
arranca (si no, la traza lo dice).

- Evidencia local (`tests/test_circuits_ci2_transitorio_orden_n.py`, 13 pruebas):
  RLC serie sub y sobreamortiguado contra la forma cerrada a mano (v_C e i_L, a
  10⁻¹²); escaleras RC de 2, 3 y 5 etapas con conmutación contra la
  **exponencial de matriz** de las ecuaciones de estado escritas a mano
  (`mpmath.expm`, a 10⁻²⁵; con 3 y 5 etapas la vía es la numérica y se
  comprueba que lo rotula); un condensador que entra en paralelo con otro
  contra la **conservación de la carga**; el permanente previo de un C y un L
  contra el cálculo a mano; un problema de orden 1 resuelto por los dos motores
  (tres constantes y Laplace) a 10⁻⁴⁰; rechazos (una sola condición inicial,
  faltan condiciones, L que sale con corriente, dependientes, C en serie que el
  permanente no fija).
- Cuatro pruebas antiguas esperaban «orden 2» rehusado (en
  `test_circuits_ci2_transitorio.py` y `test_circuits_ci2_reduccion_almacenadores.py`):
  ahora comprueban que el caso pasa al orden N (y que con una sola condición
  inicial lo dice).
- No cubierto: fuentes no DC y diodos en orden N, el senoidal (L6, sin cambios),
  tramos con más incógnitas que L7, la UI.

**Cambio del motor (2026-11-07): L10 sin tope de diodos.**
Hasta 8 diodos y 256 combinaciones, la enumeración de siempre. Por encima,
`tramos_lcp.resuelve_lcp`: cada diodo es un par complementario (`i ≥ 0`,
`w ≥ 0`, `i·w = 0`; el Zener, dos); desde un estado base que resuelve en DC (un
bosque de diodos ON que ata a masa los nudos que solo llegan por diodos) lo
dependiente es `y = q + M·u`, con q y M medidos con N + 1 DC exactos; Lemke
lexicográfico (no cicla) da un estado y el comprobador de hipótesis de siempre
(`_prueba_mixto`, circuito equivalente nuevo) lo confirma o no se muestra. Un
rayo con la parte simétrica de M semidefinida prueba que no hay estado
(`ModeloInconsistente`); sin semidefinida, se rehúsa sin conclusión.

- **Lo que no se sabe**: la enumeración dice cuántos estados cuadran; Lemke da
  uno. La unicidad del **punto** solo se afirma con matriz P (parte simétrica
  definida positiva); diodos ideales en paralelo y Zener dan `no_comprobada`. La
  etiqueta puede no ser única ni con matriz P: un diodo con `i = 0` y `v = Vγ` a
  la vez cuadra ON y OFF (lo encontró la prueba aleatoria, semilla 30).
- **Etiquetas de frontera**: un mismo punto de Lemke puede leerse con varias
  etiquetas si hay diodos con `i = 0` y `w = 0`. «Todos OFF» en una cadena en
  serie deja nudos flotando y el comprobador no lo puede confirmar; se prueba
  primero la etiqueta del estado base (que resuelve en DC) y después la otra.
  Si ninguna se confirma, falla cerrado (`InvarianteRota`).
- **Defecto previo encontrado y corregido** (`solve_con_diodos`, también con
  la enumeración): tras un cruce, `x(t*)` llegaba redondeado a 50 cifras
  (6,999… en vez de 7) y el estado enclavado (Rth = 0, τ = 0) se rehusaba por
  «movimiento». Pasaba con **un** diodo a 10 V; con 5 V el redondeo caía justo
  y la prueba de siempre no lo veía. Ahora, justo tras un cruce, una diferencia
  ≤ 10⁻⁴⁰ relativa cuenta como enclavado (y se anota en la traza).
- Evidencia local (`tests/test_circuits_ci2_diodos_lcp.py`, 11 pruebas): **200
  circuitos aleatorios** de 2 a 6 diodos (ideal, Vγ, Vγ+Rs, Zener) con el LCP
  forzado contra la enumeración exhaustiva (otro algoritmo): mismo resultado
  (estado o inconsistente) en los 200; mismo estado y tensiones exactas cuando
  es único; uno de los consistentes, y las mismas corrientes si la unicidad es
  «probada», cuando no; cadenas de 9, 20 y 40 diodos y un banco de 12 Zener
  contra la forma cerrada; unicidad probada y no comprobada; inconsistencia
  por rayo; Lemke en LCP pequeños con solución conocida; el transitorio con
  1, 3 y 10 diodos en serie sobre un C (10 por el LCP) contra `t*` a mano
  (`τ·ln(10/(10 − 0,7·n))`, a 10⁻¹²) y el valor enclavado exacto. Mutación: invertir el
  sentido de la fuente de corriente de los pares inactivos hace fallar 5 de las
  8.
- No cubierto: más de 40 diodos, dependientes por encima de 8 diodos, el
  transitorio con diodos por encima de 8 más allá de la cadena en serie
  (medido una vez: 10 diodos, unos 50 s, por los DC del LCP en cada instante
  de cambio), la UI.

Regresión (2026-11-07, Linux sin pantalla, `9325983`, `-m "not external and not perf"`): los 78 ficheros de `tests/` que nombran `transitorio`, `tramos`, `solve_con_diodos`, `solve_piecewise`, `ModeloDiodo`, `examenes` o `transitorio_senoidal`, más todos los de CI-2 y Mujal-Marín: **2729 pasan, 2 fallan**, 117 deseleccionadas, 49 min. Los dos fallos eran esperables y se corrigieron en el commit siguiente: `test_circuits_ci2_tramos.py::test_mas_de_ocho_en_circuito_va_por_newton` comprobaba el rechazo antiguo con 9 diodos (ahora comprueba el LCP contra la forma cerrada de cada rama) y `test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia` pedía regenerar `CIRCUITS_MATRIX.md` (solo cambian las listas de pruebas enlazadas). Esos dos ficheros, repetidos: 22 pasan. La regresión completa no se ha repetido tras la corrección; ni la suite completa ni la CI de GitHub se han ejecutado.

**Cambio del motor (2026-11-07): dependientes y op-amp ideal en L7.**
`_mna_en_s` estampa E (VCVS), G (VCCS), H (CCVS), F (CCCS) y O (op-amp ideal,
nulador) con los convenios de `mna/problem.py`. La corriente de control de H y
F es una forma lineal en las incógnitas ya en `s`: en una L,
`(V_a − V_b)/(s·L) + i_L(0⁻)/s`; en un C, `s·C·(V_a − V_b) − C·v_C(0⁻)`; en una
fuente I, `−I(s)`; las F encadenadas se resuelven en orden y el control
circular se rechaza. La ganancia con la dimensión equivocada (una E de «2 V»)
se rechaza con el motivo; antes de este cambio esa entrada quedaba con el sello
«no verificado», porque el MNA de continua la rechazaba. Segundo camino:
`circuito_en_s` deja E, G y O tal cual (sus ganancias son reales) y, cuando H o F
miden la corriente de una L o un C, inserta un amperímetro de 0 V en serie
(en `s` real la L es una R con su fuente de c.i. en paralelo). `TIPOS`, que usan el
dibujo y el grafo simbólico en `s`, no cambia: ahí las dependientes siguen
fuera. El transitorio de orden N (L5) las hereda.

- Evidencia local (`tests/test_circuits_ci2_laplace_dependientes.py`, 7
  pruebas): integrador con op-amp ideal, Sallen-Key de ganancia 1, H controlada
  por una L con corriente inicial, G y F controladas por un C, F encadenadas,
  todos contra la forma cerrada a mano y con el sello del MNA exacto en `s` real;
  control circular rechazado; transformador ideal todavía fuera; transitorio de
  orden 2 con un seguidor E entre etapas contra `mpmath.expm` (10⁻²⁵). Dos
  pruebas antiguas esperaban el rechazo de la E y ahora comprueban la solución
  (y el rechazo de la ganancia en voltios). Mutaciones: cambiar el signo del
  estampado de G o de la condición inicial en la corriente de control de la L
  hace fallar una prueba cada una.
- No cubierto: el dibujo y el grafo simbólico en `s` con dependientes, `T`,
  dependientes con ganancia que dependa de `s` (no existen en el modelo), la UI.

Regresión (2026-11-07, Linux sin pantalla, `021bc43`, `-m "not external and not perf"`): los 98 ficheros de `tests/` que nombran los módulos de Laplace, transitorio, tramos y sus usuarios indirectos (`dibujo`, `grafo_simbolico`, `respuesta_general`, `circuitos_basicos`, `analisis_filtros`), más todos los de CI-2 y Mujal-Marín: **3365 pasan, 1 falla**, 131 deseleccionadas, 51 min. El fallo es `test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia` (`CIRCUITS_MATRIX.md` sin el fichero de pruebas nuevo); regenerada, ese fichero pasa entero. La regresión no se repitió después; ni la suite completa ni la CI de GitHub se han ejecutado.

**Cambio del motor (2026-11-07): transformador ideal en L7 y dependientes en el
dibujo en `s`.** `_mna_en_s` estampa T con dos incógnitas de rama («T1:1»,
«T1:2») y las filas `V3 − V4 − n·(V1 − V2) = 0` e `i1 + n·i2 = 0`, como
`mna/problem.py`; la razón 0 se rechaza y una H o F controlada por un T se
rehúsa (tampoco lo admite el motor de DC). `dibujo.a_laplace`,
`dibujo.a_laplace_simbolico` y `grafo_simbolico.construye_laplace` admiten E, G,
H, F, O y T: en `s` no cambian (la etiqueta simbólica es su símbolo; la del O
es «ideal», sin valor que comprobar) y conservan sus parámetros de control. El
amperímetro de 0 V que mide la corriente de control de una L o un C queda
atribuido a ese almacenador (en la sustitución y en el origen del grafo).

- Evidencia local: `tests/test_circuits_ci2_laplace_dependientes.py` (9
  pruebas; nuevas: transformador con RC en el secundario contra Thevenin a
  mano, con L y condición inicial en el primario contra la carga reflejada,
  razón 0 y control por T rechazados) y `tests/test_circuits_ci3_laplace_dependientes.py`
  (4 pruebas: un circuito con E, G, H, F, O y T y condiciones iniciales en el
  dibujo numérico, cuyas tensiones en `s = 8` coinciden con `tension_en_s` del
  motor en seis nudos; el simbólico certificado en 4 puntos, con las etiquetas
  y el origen de los amperímetros; los pasos; el diodo sigue fuera). Una prueba
  de orden N que usaba el T como ejemplo de rechazo usa ahora un diodo.
  Mutación: cambiar el signo de `n` en `i1 + n·i2 = 0` hace fallar 2.
- No cubierto: cómo pinta el lienzo (Qt) esos símbolos en el modo M6, la UI.

Regresión (2026-11-07, Linux sin pantalla, `c118c7b` con `CIRCUITS_MATRIX.md` regenerada, `-m "not external and not perf"`): los 102 ficheros de `tests/` de Laplace, transitorios, tramos, el dibujo en `s` y sus usuarios (incluidas las pruebas de UI que piden los modos `laplace` y `laplace_simbolico`), más todos los de CI-2 y Mujal-Marín: **3445 pasan, 0 fallan**, 131 deseleccionadas, 50 min. Ni la suite completa ni la CI de GitHub se han ejecutado.

**Cambio del motor (2026-11-07): senoidal y diodos con N almacenadores (L6, L10).**
`transitorio_general.resuelve_tramo` resuelve un tramo lineal con N almacenadores
por superposición: `x(t) = x_p(t) + x_L(t − t₀)`, con `x_p` el régimen senoidal
(una resolución fasorial por fuente, a 50 cifras; frecuencias distintas en
resoluciones distintas) y `x_L` el circuito con cada senoide cambiada por su
offset, por Laplace desde `t₀` con el estado `x(t₀) − x_p(t₀)` de todos. La
parte de Laplace se contrasta con el MNA exacto en `s` real (tensiones y
corrientes de rama, por el método MNA para que una fuente colgada no lo pare) y
la recombinación; el tramo, con `solve_transient` (td corrido a `t₀`, todas las
`ic`) cuando arranca. `solve_transitorio_senoidal` pasa ahí lo que tiene más de
un almacenador o senoides a varias ω; `solve_con_diodos`, lo que tiene más de
uno, el grupo que cambia entre tramos o fuentes senoidales.

- **Defecto previo grave, corregido**: `solve_con_diodos` **ignoraba en
  silencio** la onda senoidal (el DC tomaba el valor de la fuente). Un
  rectificador de media onda daba «D1 OFF, v_C = 0» sin avisar. Ahora va al
  camino general.
- **Diodos, por segmentos**: en cada estado la red es lineal; las holguras
  (ON: `i(A→K) ≥ 0`; OFF: `Vγ − v_AK ≥ 0`) se muestrean con un paso de 1/16 de
  la escala más rápida (polos y ω) y el cruce se localiza por bisección a 50
  cifras. **Es numérico, no un despeje**; un cambio que entra y sale entre dos
  muestras no se ve. En una frontera exacta al empezar, manda la dirección.
  Con senoides, el tramo necesita `t_fin`.
- Evidencia local (`tests/test_circuits_ci2_transitorio_general.py`, 9
  pruebas, oráculos de mpmath a 30 cifras): RLC serie senoidal (v_C e i_L)
  contra la EDO integrada (`odefun`, a 10⁻¹²); escalera RC con dos frecuencias
  y offset contra la EDO; el primer orden a una ω sigue por tres constantes;
  rechazos (condiciones que faltan, una sola condición); **rectificador de media
  onda con filtro RC**: los instantes de conducción y corte contra `findroot`
  sobre las ecuaciones escritas a mano (a 10⁻²⁰) y los valores en carga y
  descarga; tramo infinito con senoides rechazado; escalera RC con
  enclavamiento en el segundo condensador contra la exponencial de matriz y
  `findroot` (t* a 10⁻²⁰); el caso de un almacenador con DC sigue por el despeje
  exacto; Zener y `pulse` siguen fuera. En `test_circuits_transitorio_senoidal.py`,
  las dos pruebas que esperaban el rechazo de dos almacenadores y de dos
  frecuencias comprueban ahora la solución contra tres constantes y contra la
  superposición de dos problemas de una frecuencia (a 10⁻²⁵). Mutaciones: el
  giro −j del fasor y el signo de la holgura OFF hacen fallar 1 prueba cada uno.
- No cubierto: varios tramos en el senoidal, Zener en el transitorio, ondas
  `step`/`pulse`, cambios de estado más cortos que el paso, la UI.
- Regresión (2026-11-07, Linux sin pantalla, `4b9b269`, `-m "not external and not perf"`): los 80 ficheros de `tests/` de transitorios, diodos, Laplace, CI-2 y Mujal-Marín (incluida la matriz trazable): **2749 pasan, 0 fallan**, 117 deseleccionadas, 47 min. Ni la suite completa ni la CI de GitHub se han ejecutado.

**Cambio del motor (2026-11-07): ondas `step`/`pulse`, conmutación con alterna y
Zener en el transitorio (L5, L6, L10).** `transitorio_ondas.a_tramos` parte cada
tramo en los quiebres de sus ondas `step` (`t0`) y `pulse` (`td + n·T + {0, tr,
tr + w, tr + w + tf}`) y en cada trozo cambia la fuente por `V₀ + k·(t − t₀)`
(parámetro interno ``rampa``); `laplace_circuito` la estampa como `V₀/s + k/s²`
en el MNA en `s` y en el transformado en `s` real. Cada trozo va por
`resuelve_tramo` (N almacenadores, senoides superpuestas) o, con diodos, por
`con_diodos_orden_n`. `solve_transitorio` pasa ahí toda fuente con onda que no
sea `dc` (varios `Tramo` con senoides = conmutar con alterna); el senoidal, las
`step`/`pulse`; `solve_con_diodos`, las ondas y los Zener.

- **Zener**: el estado BRK (la sustituta es Vz con + en K) se suma a ON/OFF; en
  OFF hay dos holguras (`Vγ − v_AK ≥ 0` hacia ON, `v_AK + Vz ≥ 0` hacia BRK) y
  en BRK una (`i(K→A) ≥ 0` hacia OFF). Un segmento sin polos ni senoides (el C
  en paralelo con el Zener en ruptura) es constante y se da por definitivo.
- **Segundos caminos**: cada trozo, contra `mna.transient._wave_value` (el
  evaluador de ondas de `solve_transient`, que no parte nada) en dos puntos; la
  parte de Laplace, contra el MNA exacto en `s` real; cada trozo, contra
  `solve_transient` con la rampa como un `pulse` de una sola subida.
- **Defectos corregidos de paso**: `contrasta_numerico` sumaba `t₀ + s` con la
  precisión ambiente (28 cifras) y el instante caía fuera del tramo; con diodos,
  un C que salía del circuito perdía su estado (ahora lo conserva); una onda
  `pwl` iba al camino DC y la rechazaba el gemelo numérico con un mensaje
  confuso (ahora se rechaza por su nombre). Antes, `solve_transitorio` con una
  senoide o un escalón no daba resultado falso: el contraste numérico lo
  rechazaba (`InvarianteRota`).
- Evidencia local (`tests/test_circuits_ci2_transitorio_ondas.py`, 14 pruebas,
  oráculos escritos a mano): RC con escalón retrasado, con la rampa de un pulso y
  con un tren de pulsos cuadrados de 5 periodos contra formas cerradas (a
  10⁻¹²); RLC con pulso trapezoidal e `ic` no nulas contra `mpmath.odefun` con
  la onda partida por la prueba (a 10⁻¹⁵); `k/s²` en el MNA en `s`; quiebres y
  trozos de un pulso periódico, y la barrera de la partición dispara con una
  pendiente corrupta; rechazos (pulso periódico sin `t_fin`, `pwl`, más de 4000
  trozos); senoide con dos tramos (R cambia) y senoide más escalón de corriente
  contra `odefun` (a 10⁻¹⁵); senoide por `solve_transitorio` igual que las tres
  constantes (a 10⁻²⁵); C desconectado que conserva su tensión; **Zener**:
  regulador con senoide (pasa por OFF, BRK y ON) y con escalón contra un RK4 con
  la característica a mano (< 10⁻⁷ V), y C en paralelo con el Zener contra la
  forma cerrada (t* = τ·ln 1,5 a 10⁻³⁰, 5 V después). Mutación: `k/s²` → `k/s`
  la atrapa el contraste en `s` real. Tres pruebas que esperaban rechazos
  (Zener en el transitorio, `step` en el senoidal) comprueban ahora el resultado
  o el rechazo de lo mal formado.
- No cubierto: `pwl`/`exp`/`sffm`; cambios de estado más cortos que el paso de
  muestreo; el coste con muchos trozos (un tren de 10 trozos tarda ~6 s); la UI.
- Regresión (2026-11-07/08, Linux sin pantalla, `1f6f58f`, `-m "not external and not perf"`): **los 228 ficheros `tests/test_circuits*.py`**: 4907 pasan, 2 saltadas, 0 fallan (salida 0; recuento leído de la barra de progreso porque `-q` doble suprime el resumen; las deseleccionadas no se contaron). Ni la suite completa del repositorio ni la CI de GitHub se han ejecutado.

**Cambio del motor (2026-11-07, segunda ronda): `pwl`, `exp`, `sffm`, pulso
periódico sin final y sin tope de trozos (L6, L10).**

- **Ondas nuevas** en el contrato de `solve_transient` (`mna/transient.py`:
  validación y `_wave_value`): `pwl` (`points`, tiempos crecientes ≥ 0),
  `exp` (SPICE: `v1, v2, td1, tau1, td2, tau2`) y `sffm` (`vo, va, fc, mdi, fs`
  y las fases opcionales `phc`, `phs` en radianes). El numérico las simula; el
  camino exacto, `pwl` y `exp` a trozos (`V₀ + k·(t − t₀) + Σ A·e^{−α(t − t₀)}`)
  y el SFFM como `va·Σ J_n(m)·sin((ωc + nωs)t + φc + nφs)`, con `J_n` por su
  serie a 50 + m cifras y `|n| ≤ N` tal que la cola es ≤ 10⁻³⁰·`va` (la
  componente de frecuencia 0, si `fc/fs` es entero, va a la continua).
- **Pulso periódico sin final, sin diodos** (`transitorio_periodico.py`): desde
  el instante `t_p` en que todo se repite con el periodo común `T`, el estado al
  empezar el periodo `k` es `z_k = M^k·z_0` con `M = [[Φ, g], [0, 1]]` medida
  con N + 1 resoluciones de un periodo (estado nulo con fuentes; estado unidad
  sin fuentes); las senoides se superponen aparte. Sirve con `I − Φ` singular.
  Un tramo **finito** con ≥ 4 periodos usa el mismo mapa, así que el número de
  trozos no crece con la duración. Segundo camino: los dos primeros periodos
  trozo a trozo (cada trozo contra `solve_transient`) contra el mapa, a 10⁻²⁰.
- **Con diodos**: el tramo sin final con pulsos periódicos o senoides (periodo
  común racional) se resuelve periodo a periodo hasta que el estado se repite a
  10⁻²⁵ con la misma secuencia de estados; desde ahí se repite el último
  periodo (cierre numérico declarado; se rehúsa si no ocurre en 5000 periodos).
- **Sin tope de 4000**: ni de trozos ni de cambios de estado de diodos. Queda
  una guarda contra el castañeteo de Zeno: 50 cambios seguidos de duración
  ≤ 10⁻³⁰·t paran con el motivo.
- Evidencia local (`tests/test_circuits_ci2_transitorio_ondas.py`, 25 pruebas,
  11 nuevas): PWL en RC y EXP en RLC contra `mpmath.odefun` con la onda escrita
  a mano (a 10⁻¹⁵); `A/(s + α)` en el MNA en `s`; `J_n` contra
  `mpmath.besselj` (a 10⁻³⁸, `n` negativos y `m = 20`) y la serie del SFFM contra
  la fórmula directa (a 10⁻²⁹); SFFM en RC contra `odefun` (a 10⁻¹⁴);
  `_wave_value` de `pwl`/`exp` contra la fórmula a mano y 8 ondas mal formadas
  rechazadas; tren de pulsos sin final contra el permanente periódico a mano en
  t = 123456 s y 10⁸ s (a 10⁻²⁰); pulsos con senoide superpuesta sin final contra
  el permanente a mano y contra `odefun`; un millón de periodos en un tramo de
  1 s y la descarga después; el periodo que empieza al acabar un escalón contra
  `odefun`; rectificador con senoide sin final contra un RK4 en la misma fase a
  100 s (< 10⁻⁶ V). Mutaciones: el signo de `J_{−n}` hace fallar 2 pruebas; `g`
  duplicado en `M` lo atrapa la comprobación de dos periodos.
- No cubierto: la guarda de Zeno (ninguna prueba la dispara); el cierre
  periódico con diodos y pulsos (solo se probó con senoide); la UI.
- Regresión (`PYTHONPATH=src python -m pytest -o addopts="" -q -p no:cacheprovider
  -m "not external and not perf"` sobre `tests/test_circuits*.py` y los 11
  ficheros que usan `solve_transient`: 5263 pruebas recogidas). La primera
  pasada se paró por tiempo tras 4984: 4981 pasan, 2 saltadas y 1 falla
  (`test_diodo_con_senoide_y_tramo_infinito_pide_t_fin`, que exigía el
  rechazo levantado; se sustituye por un contraste con oráculo independiente,
  findroot de t_off y descarga cerrada a 10⁻²⁰ en t = 0,0123, 1000,0123 y
  123456,0123 s; con τ mutado falla). Los 10 ficheros restantes, completos: 311
  pasan y 1 saltada; el fichero corregido, 9 pasan. No se repitió la pasada
  completa tras el cambio; sin CI.

**Cambio del motor (2026-11-08, tercera ronda): onda `am`, cierre periódico
con pulsos, guarda de Zeno probada y dos defectos corregidos (L6, L10).**

- **Defecto corregido (grave, cerrado por el contraste):** un segmento con
  diodos que empieza a mitad de un trozo con rampa o exponencial (el diodo que
  entra en la subida de un pulso o de una `exp`) arrancaba la rampa de cero. El
  contraste numérico lo rechazaba (no salía nada falso), pero el caso no se
  resolvía. `rebasa_fuentes` (`transitorio_general.py`) corre el origen a `t₀`:
  `V₀ → V₀ + k·(t₀ − t_r)`, `A → A·e^{−a(t₀ − t_r)}`. Su primera versión sumaba
  la exponencial dos veces; lo atrapó la prueba unitaria antes de subir.
- **Hueco previo cerrado:** con senoides, el gemelo numérico de todo segmento
  que empieza después de `td` llevaba `td − t₀ < 0`, que `solve_transient`
  rechaza: el contraste se saltaba («sin contraste numérico», declarado pero sin
  evidencia). Ahora `td − t₀` se reduce módulo el periodo (exacto en
  `Fraction`; en `am`, el mínimo común múltiplo de los dos periodos; si ese
  periodo pasa de 10⁶ veces el segmento, se declara sin contraste).
- **Onda `am`** (`va, oc, fm, fc, td`): `va·(oc + sin 2πfm·τ)·sin 2πfc·τ`, con
  `τ = t − td` y, como la `sine` de este motor, sin apagar antes de `td` (en
  SPICE vale 0 antes de `td`: diferencia declarada). En el camino exacto, tres
  senoides (portadora y dos bandas; `fc = fm` da la continua `va/2`).
- Evidencia local (`tests/test_circuits_ci2_transitorio_ondas.py`, 36 pruebas):
  tren de pulsos con diodo sin final contra el permanente periódico despejado a
  mano (a 10⁻²⁰, t = 1000 s y 98765 s); con flancos de 0,2 ms (cambio a mitad de
  trozo) contra un RK4 a 1000 s (< 10⁻⁶ V); `exp` con diodo que entra a mitad
  contra un RK4; `rebasa_fuentes` contra la fuente original en el tiempo; el tope
  de 5000 periodos (bajado a 3) rehúsa; la guarda de Zeno con un `_segmento`
  falso: 51 cambios seguidos sin avanzar paran con el motivo y 50 dejan seguir
  hasta la solución real (0,7 V); `am` contra el producto a mano (a 10⁻²⁵ y la
  serie a 10⁻³⁰, cuatro casos incluidos `fc = fm` y `oc` negativo), 6 mal
  formadas rechazadas, RC contra `mpmath.odefun` (a 10⁻¹⁴) y con diodo contra un
  RK4, sin ningún segmento sin contraste. Mutaciones: sin `rebasa_fuentes` y con
  la exponencial doble fallan 1 y 2 pruebas; el signo de la banda superior, 4;
  `td` del gemelo corrido T/4, el contraste rompe.
- No cubierto: un castañeteo real (la guarda solo se probó con un segmento
  falso; no se conoce un circuito de este modelo que lo produzca); `am` con
  diodos en un tramo sin final (solo finito); la UI.
- Regresión tras el cambio (`PYTHONPATH=src python -m pytest -o addopts="" -q
  -p no:cacheprovider -m "not external and not perf"` sobre los 228
  `tests/test_circuits*.py` y los 11 ficheros que usan `solve_transient`, en
  cuatro trozos en paralelo): 5271 pasan, 3 saltadas, 0 fallan (5274 = 5263
  de la ronda anterior + 11 nuevas). Esta sí es la pasada completa de ese
  conjunto; no es la suite del repositorio ni la CI.

**Cambio del motor (2026-11-08, cuarta ronda): sin topes de tamaño (L7, L9, L10,
L11, L12).**

- **L9, Laplace numérico, sin tope de grado** (antes 24): complejos de precisión
  variable propios (`laplace_numerico._C`; `DecimalComplex`, compartido, va a 50
  cifras fijas y no se toca), π y cos/sen a esa precisión; se empieza a 60 cifras
  y se dobla si Aberth no converge o la recombinación (10⁻³⁰, falla cerrado) no
  pasa, hasta la cota de separación de Mahler para un polinomio libre de
  cuadrados (`2c + 60` cifras). Hallazgo: el grado 22 de la escalera RLC, que
  «no convergía», converge a 60 cifras; el límite era `DecimalComplex`.
- **L7 sin tope de incógnitas ni almacenadores** (antes 24 y 24): Bareiss ya valía.
- **L12 sin tope** (antes 12): por encima de `TOPE_DP` = 12, Bareiss sin
  fracciones sobre polinomios de Laurent en `s` y los símbolos (cada fila por el
  monomio que deja sus exponentes ≥ 0; división exacta por término líder en
  orden lexicográfico, que rompe si sobra resto); Cramer solo de la incógnita
  pedida. **L11 sin tope de símbolos** (antes 12).
- **L10/transitorio:** el muestreo de cada segmento es adaptativo (1/16 de la
  escala más rápida que sigue viva; un polo que ha decaído e^{−80} deja de
  marcar el paso) en vez de recortarse a 20000 muestras; el cierre periódico con
  diodos sigue mientras el mayor cambio por periodo de cada ventana de 50 baje
  (antes, 5000 periodos); la razón mcm/menor periodo no tiene tope (antes 10⁴).
- **Se quedan, y por qué:** las guardas que no son de tamaño (Zeno, convergencia
  del cierre periódico, iteraciones de Aberth por precisión, cota de Mahler):
  sin ellas el motor podría no acabar; `_PASOS_MAX` del contraste senoidal
  (presupuesto de verificación, ver arriba); los topes de entrada y seguridad
  (`MAX_BYTES`, profundidad de subcircuitos, longitud de expresiones) y los de
  otras fases (CI-6: barridos, Monte Carlo; `MAX_TRANSIENT_STEPS` de
  `solve_transient`; la UI), fuera de este alcance.
- Evidencia local: escalera RLC de grado 22 (60 cifras) y 30 (sube a 120; 103 s)
  contra `mpmath.invertlaplace` (a 10⁻¹²); `1/(sⁿ + 1)` con n = 25 y 40 contra la
  suma de residuos con las raíces de −1 a mano (a 10⁻³⁰); cadena de 41 incógnitas
  contra el divisor a mano (exacto); red densa de 13 incógnitas y 25
  almacenadores contra el MNA exacto en `s` real; malla completa de 13 y 16
  incógnitas contra eliminación gaussiana en `Fraction` (exacto) y K₁₄ contra
  2R/m; escalera RC simbólica de 15 incógnitas contra `laplace_circuito`;
  Bareiss contra la DP y la expansión ingenua en 472 matrices de Laurent; 30
  símbolos en serie; red rígida (τ = 1 s y 1 ns) con t* contra la forma cerrada
  a 10⁻³⁰; cierre periódico lento (ρ = 0,99, > 5000 periodos) y uno que no
  converge, ambos con un `con_diodos_orden_n` falso; el plan con razón 10⁵.
  Mutaciones: sin la subida de precisión el grado 30 se rehúsa; sin el cambio
  de signo al permutar filas en Bareiss fallan 2 pruebas.
- No cubierto: el coste para N grande (solo los casos citados: sin tope ≠
  rápido); una razón de periodos de 10⁵ resuelta entera (~10⁵ trozos por
  periodo); un circuito real que no converja al régimen periódico (solo con el
  falso); la cota de Mahler alcanzada (es muy pesimista: miles de cifras para
  grado 22, solo se usa como techo).
- Regresión (2026-11-08, Linux sin pantalla, código de `167f5ba`,
  `QT_QPA_PLATFORM=offscreen`, `PYTHONPATH=src python -m pytest -o addopts="" -q
  -p no:cacheprovider -m "not external and not perf"`, en 4 trozos): los 228
  `tests/test_circuits*.py` y los 11 ficheros que usan `solve_transient`:
  **5278 pasan, 3 saltadas, 1 falla**. El fallo es
  `test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia`
  (cambió el texto de CI-AC-24); con `CIRCUITS_MATRIX.md` regenerada, ese fichero:
  10 pasan. La regresión completa no se repitió; ni la suite completa ni la CI de
  GitHub se han ejecutado.

**Cambio del motor (2026-11-08, quinta ronda): diodos sin límites (L10).**

- **Zener con `Rs`** (antes rehusado): `Vγ + Rs` en directo y `Vz + Rs` en ruptura, en
  el equivalente de cada estado y en el LCP (par inverso `w = Vz + Rs·i + v_AK`).
  `VGAMMA` con `Rs ≠ 0` ahora usa la `Rs` también en la enumeración (antes solo en el LCP).
- **Lemke sin conclusión** (rayo con M no semidefinida, ningún estado base que resuelva,
  o un punto que no pasa el comprobador): enumeración exhaustiva de respaldo, sin tope
  (coste exponencial). `solve_piecewise(..., exhaustivo=True)` la pide siempre y decide
  la unicidad por encima de 8 / 256.
- **Cruces entre muestras** (`cruces.py`): cada intervalo se certifica con cotas de |h'|
  y |h''| por modos; antes un cambio que entraba y salía entre dos muestras no se veía.
  Se busca el **primer** cruce (antes, uno cualquiera del intervalo). Si a 10⁻⁴⁵ no se
  certifica, se rehúsa.
- **Cola del tramo sin final**: certificado en vez del supuesto de 40 constantes de tiempo,
  y ya no se rehúsan los polos que no decaen (LC sin pérdidas, rampas, modos que crecen):
  `seguro`, `cruza` (se sigue buscando), `sigue` (se dobla el horizonte) o `indecidible`
  (varias frecuencias sin pérdidas cuyo mínimo no se conoce: se rehúsa). Con polos sin
  pérdidas, el contraste numérico se limita a 600 pasos con ωh = 1/64.
- **Zeno**: un estado que se repite sin que avance t (antes, 50 cambios); en la frontera,
  igual (antes, 2N + 1). En el camino de un almacenador, más de 2N + 3 particiones pasan
  al camino general (antes se rehusaba).
- **Cierre periódico con diodos**: subarmónicos de orden q (bloque de q periodos que se
  repite; se buscan q ≤ n/4 cuando el de orden 1 no baja); SFFM sin final con
  T = mcm(1/fc, 1/fs).
- Evidencia local (`tests/test_circuits_ci2_diodos_sin_limites.py` y los ficheros de
  transitorio): Zener con `Rs` en 36 puntos contra la forma cerrada del regulador, y 9
  Zener por LCP; la holgura inversa y el par activo del LCP contra el cálculo a mano;
  9 diodos con `exhaustivo=True` (512 estados); Lemke falso que no concluye y punto falso;
  un cruce de ~3·10⁻⁶ s entre dos muestras positivas contra arccos(−c₀/A); derivada contra
  diferencia finita y cota contra la derivada en una malla; 12 veredictos de cola;
  LC sin pérdidas sin final (nunca conduce; conduce una vez y luego roza el umbral)
  contra la forma cerrada hasta t = 12345 s; subarmónico de orden 2 y rotación irracional
  con un `con_diodos_orden_n` falso; cascada de 63 cambios sin avanzar ni repetir (seis
  diodos, código Gray) y castañeteo con un `_segmento` falso; SFFM sin final con diodo
  contra RK4 hasta 80 ms (marcada `perf`: ~8 min; pasó una vez aparte). Mutaciones: sin la
  `Rs` inversa del LCP, sin la rama de ruptura con `Rs`, con el certificado siempre
  verdadero (vuelve el muestreo ciego) y con la cola siempre «segura», fallan 1, 1, 1 y 4.
  Ficheros de diodos (los 11 que usan `solve_con_diodos` más los de tramos, LCP y Zener):
  267 pasan, 1 deseleccionada (`perf`).
- Regresión (sin `external` ni `perf`): los `tests/test_circuits*.py` y los ficheros de las
  pasadas anteriores, en cuatro trozos: 5342 pasan, 3 saltadas y 1 falla
  (`test_el_documento_generado_esta_al_dia`: `CIRCUITS_MATRIX.md` sin regenerar). Regenerada,
  su fichero pasa (10 pasan). La pasada completa no se repitió.
- No cubierto: que Lemke falle de verdad en un circuito real (solo con el falso); un
  subarmónico o un régimen que no converge en un circuito real; un castañeteo real; el
  coste de la enumeración exhaustiva y de la búsqueda certificada para N grande; la
  decisión «indecidible» en un circuito real; la UI; la CI.

**Cambio del motor (2026-11-08, sexta ronda): los huecos de L10 en circuitos reales.**
Los tres «no verificado» de la quinta ronda (Lemke solo falla con un falso; ningún
subarmónico, caos ni castañeteo en un circuito real; el coste para N grande) se
prueban ahora en circuitos reales. Salen tres defectos, corregidos:

- **Defecto 1 (no acababa):** con fuentes constantes y un ciclo límite (oscilador
  LC con resistencia negativa, una G, limitado por dos diodos con `Rs`) los diodos
  conmutan para siempre y el bucle no terminaba (ninguna guarda: el cierre
  periódico solo existía con fuentes periódicas). Ahora cada cambio de estado es
  una sección de Poincaré (`_Poincare`): si el estado en la misma sección se repite
  a 10⁻²⁵ con la misma secuencia de cambios, se repite el último ciclo (`_Ciclo`,
  cierre numérico, no un despeje del periodo); cada q vueltas también; y con la
  guarda de convergencia, se rehúsa lo que no converge.
- **Defecto 2 (guarda que no saltaba):** la guarda de convergencia (`CONTRAE` =
  0,999999 sobre el mayor cambio de cada ventana de 50) la pasaba por azar el
  ruido de una rotación irracional, y al vaciarse los órdenes vigilados se
  volvían a buscar todos: el bucle podía no acabar. Ahora `CONTRAE` = 0,9 en cada
  ventana (un orden vivo cierra en ≤ 546 ventanas), los órdenes q > 1 se buscan
  **una vez** (q ≤ n/4 la primera vez que q = 1 no baja) y un descartado no
  vuelve: candidatos finitos y vida acotada, así que el bucle acaba. Precio: un
  régimen que converge más despacio que 0,9 cada 50 periodos (multiplicador
  > 0,9979 por periodo) y un subarmónico de orden mayor que n/4 en esa búsqueda se
  rehúsan (falla cerrado). Un primer intento con `CONTRAE` = 1/2 rompía la prueba
  existente de convergencia lenta (r = 0,99 por periodo): se descartó.
- **Defecto 4 (descartaba lo ya repetido):** `_converge` exigía que el cambio
  bajara aunque ya fuera ≤ 10⁻²⁵: un subarmónico ya cerrado con una deriva de
  redondeo constante se descartaba al buscar órdenes y se rehusaba. Ahora un
  cambio ≤ 10⁻²⁵ cuenta como convergido.
- **Defecto 3 (rechazo falso):** el contraste numérico con 600 pasos fijos de TR se
  apartaba 1,3·10⁻³ en una oscilación que crece y rechazaba un tramo correcto.
  Ahora los pasos salen del error de fase (≈ |p|³h²·dur/12 ≤ 10⁻⁴, mínimo 600) con
  un presupuesto de 20000 pasos: si no caben, se contrasta solo el principio del
  tramo y la traza lo dice.
- **Hallazgo:** una red pasiva de R, L, C ≥ 0 y diodos (característica monótona)
  forzada por una senoide es incrementalmente pasiva, con régimen único del
  periodo de la fuente; un barrido en float (RLC con diodo de recorte y con diodo
  + `Rs`, 4 frecuencias × 5 amplitudes × 6 combinaciones) solo dio q = 1. Los
  subarmónicos, el caos y el castañeteo piden elementos activos (fuentes
  dependientes). El convenio de G en `Component` es el canónico (entrega por «+»);
  el de SPICE lo niega el parser.
- Evidencia (en `tests/test_circuits_ci2_diodos_sin_limites.py`):
  - **Lemke real:** tres núcleos de dos diodos con G cruzadas (M no semidefinida)
    más 7 ramas de relleno: `resuelve_lcp` acaba en un rayo (sin falso), la
    enumeración da el estado y las tensiones de las 4 combinaciones a mano en
    `Fraction` (sistema 2×2 propio) y `alternativas` = 0; prueba de sensibilidad
    del oráculo al signo de G.
  - **Ciclo límite** del oscilador autónomo: cierra tras 57 tramos (t ≈ 0,105 s);
    periodo contra los cruces por cero de un RK4 propio (h = 10⁻⁷) a 10⁻⁸ s
    (≈ 6,5068 ms) y la onda a 2·10⁻⁶ V hasta 50 ms después del cierre (~4 min).
  - **Subarmónico real de orden 3:** el mismo oscilador forzado a 460 Hz y 30 V por
    100 Ω cierra «cada 3 periodos» tras 101 periodos (1357 s como guion); prueba
    `perf` contra RK4 a 10⁻⁵ V: pasa (2385 s, con la CPU compartida).
  - **Sin régimen periódico real:** a 307 Hz y 3 V se rehúsa tras 200 periodos
    (2108 s como guion); el RK4 propio, 2000 periodos, no repite ningún q ≤ 200
    mejor que 0,05 V en la sección. Prueba `perf` (no se ha corrido como prueba;
    el motor y el RK4 sí, por separado).
  - **Castañeteo real en la frontera:** I = 1 mA en C1 ∥ (R2 + C2) con un diodo y
    una F que inyecta 2·i_D: ON pide i_D < 0 y OFF pide v > Vγ; se rehúsa («los
    estados oscilan») en t = 0,97162 ms, el de la mano
    (v = 500t + (1 − e^(−2000t))/4 = 0,7) a 10⁻¹²; con β = −2 conduce.
  - **Guardas** (unidad, con mapas falsos): Poincaré cierra q = 1 y q = 2 y rehúsa
    una rotación irracional; el periódico forzado rehúsa una convergencia de 0,995
    por ventana, rehúsa un periodo 30 > n/4 y cierra q = 3 con deriva de 3·10⁻⁴⁰.
    Mutaciones: `CONTRAE` = 0,999999 falla 1; `CONTRAE` = 1/2 falla 1 (la lenta);
    sin la tolerancia en `_converge` falla 1; **buscar órdenes cada vez no la atrapa
    ninguna prueba** (solo importa si un orden hallado muere después).
  - **Coste medido** (una vez, esta máquina, con otros procesos): enumeración
    exhaustiva 8/9/10/11 diodos en 0,76/1,66/4,09/7,98 s (×2 por diodo); Lemke
    10/20/40/80 diodos en 0,12/0,63/3,92/28,5 s (≈ N^2,8); transitorio con N
    rectificadores D–R–C a 50 Hz, 2 periodos: N = 1/2/4/8 en 5,0/15,6/66,8/441,7 s
    (5/8/14/26 segmentos, ≈ N^2,7).
- Regresión (sin `external` ni `perf`, local, 4 trozos en paralelo):
  `PYTHONPATH=src python -m pytest -o addopts="" -q -m "not external and not perf"`
  → 5356 pasan, 3 saltadas, 0 fallan (**corrección de la séptima ronda: solo sobre los
  240 ficheros de pruebas de circuitos y afines, no sobre los 583 del repositorio**).
  De las `perf` nuevas solo se pasó como prueba
  la del subarmónico de orden 3 (pasa, 2385 s); la de 307 Hz solo como guion.
- No cubierto: un castañeteo de acumulación (infinitos cambios en tiempo finito);
  que buscar los órdenes una sola vez lo fije una prueba;
  el caos autónomo (pide ≥ 3 almacenadores, Poincaré-Bendixson); la convergencia
  lenta que la guarda nueva rehúsa; el coste por encima de lo medido; la UI; la CI.

**Cambio del motor (2026-11-08, séptima ronda): los rechazos de diodos que quedaban.**
Lo que L10 y L13 aún rehusaban o dejaban sin decidir pasa a resolverse; solo queda el
rechazo de lo que el modelo no tiene (ningún estado vale en la frontera).

- **Frontera (`transitorio_general._elige`).** Antes se cambiaban a ciegas los diodos
  cuya holgura fallaba y se rehusaba si eso daba vueltas («los estados oscilan»),
  llevaba a un estado sin solución («sistema singular») o un estado se repetía sin
  avanzar t («Zeno»). Ahora, en esos tres casos y siempre que **varios diodos cambian a
  la vez**, se prueban todos los estados (2^N, 3 por Zener): vale el que cumple cada
  holgura ≥ 0 o, si es 0, con la primera derivada no nula positiva (`cruces.chorro`:
  derivadas sucesivas por modos, hasta el orden 2·modos + 1, a 50 cifras). Si valen
  varios, se comparan las respuestas de los almacenadores (sus derivadas hasta
  m_a + m_b + 1): iguales, la x(t) es única (el reparto de corriente no); distintas,
  `continuacion_unica = False` y se sigue con el de menos cambios. Si no vale
  ninguno, se rehúsa diciendo que se probaron todos (el modelo no tiene solución que
  avance). Dos **rechazos falsos** de circuitos reales corregidos: dos diodos iguales
  en paralelo (pasivo: «sistema singular») y dos C cargadas a la vez con F cruzadas
  (K = [[1, −2], [2, −3]]: «oscilan» aunque D1 ON–D2 OFF vale).
- **Tramo sin final sin cierre (bajo demanda).** El periódico forzado que no converge
  (guarda de la sexta ronda), el autónomo cuya sección de Poincaré no converge, la cola
  de varias frecuencias sin pérdidas que no se decide y las senoides junto a una onda
  que no se repite (exponencial) ya no se rehúsan: el resto del tramo es un término que
  resuelve cada periodo (`transitorio_periodico._Continua`) o cada trozo
  (`transitorio_general._Sigue`) cuando se pide un t en él, con los mismos segmentos
  certificados y contraste; el periódico sigue buscando el cierre con todo q ≤ n/4, así
  que un subarmónico de orden > n/4 en la primera búsqueda se cierra después. Coste
  proporcional a t, declarado en la traza.
- **Unicidad (`tramos_lcp.enumera_estados`).** Sin matriz P, en vez de `no_comprobada`,
  se enumeran todos los estados del LCP por ramas, diodo a diodo, con poda por LP
  (fase 1 del símplex en `Fraction`, regla de Bland) y reutilizando el punto del padre.
  q y M salen de DC redondeados a 28 cifras: con un LP exacto un estado de frontera
  (i = 0) se perdía por 10⁻²⁸ (lo destapó la diferencial); se usa una holgura relativa
  de 10⁻²². Un estado cuyo circuito no tiene solución única no cuenta, como en la
  enumeración directa. `unicidad = "enumerada"`, `alternativas` exacto.
- **Barrido vo(vi) (`tramos._recorre`).** Se recorre todo el intervalo: con el estado
  fijo cada holgura es afín en vi (dos DC) y la ruptura es −α/β; el estado siguiente es
  el que vale justo a la derecha entre los cambios de los diodos justos. Antes, una
  ruptura por bisección solo entre puntos con estados distintos: en un circuito real
  (ventana con dos E) daba **una** ruptura en ≈ 0,7 con el diodo equivocado donde hay
  tres (0,7 / 1 / 1,3).
- Evidencia (`tests/test_circuits_ci2_diodos_sin_limites.py`, `…_diodos_lcp.py`,
  `…_barrido.py`, `…_transitorio_ondas.py`):
  - diodos iguales en paralelo: t* y v_C2(t) contra la forma cerrada a 10⁻¹²;
    «2 de 4 estados que valen», x única;
  - cambios que dan vueltas: «1 de 4», v1 = 0,7 y v2 = 0,7 − 1000·(t − 0,7 ms) a 10⁻³⁰,
    y el LCP de velocidades a mano en `Fraction` (solo ON–OFF);
  - tres estados que valen (K = [[1, 2], [2, 1]]): `continuacion_unica = False` y la
    solución seguida (ON–ON) a 10⁻³⁰;
  - castañeteo real con β = 2: ahora «ningún estado … probados los 2», en el t de la
    mano a 10⁻¹²;
  - `chorro` contra `deriva` y diferencias finitas a 50 cifras (órdenes 1–4);
  - LC sin pérdidas forzado (sin régimen periódico): bajo demanda tras 100 periodos,
    contra la forma cerrada en mpmath a 10⁻²⁵, también en un periodo ya bajo demanda
    (218 s);
  - dos tanques sin pérdidas (ω1/ω2 = √2): cola indecidible → bajo demanda; antes del
    cruce contra la forma cerrada a 10⁻²⁵ y el primer cruce (t ≈ 18,2 ms) contra una
    bisección propia en mpmath a 10⁻²⁰ (128 s);
  - mapas falsos: rotación irracional, convergencia 0,9999 y orden 30 > n/4 siguen bajo
    demanda contra sus formas cerradas; el orden 30 se cierra con n = 120 y no se
    resuelven más periodos; el Zeno falso elige el estado y sigue (C1 → 0,7 V);
  - LCP: 300 circuitos aleatorios (la mitad con una G): el conjunto de estados del LCP
    enumerado igual al de la enumeración directa en los 298 comparables (2 sin estado
    base, que ya iban a la enumeración); 10 ideales en paralelo: 9 alternativas, igual
    que `exhaustivo=True`; frontera de Zener (Vz = 9 V con 9 V): 2 estados;
  - barrido: la ventana (tres rupturas a mano a 10⁻²⁵) y un recortador con dos Zener
    (−7,5 y 0,9 a mano); en los dos, el estado del recorrido igual al de
    `solve_piecewise` en 401 puntos;
  - senoide + exponencial sin final con un rectificador (D con `Rs`, R ∥ C): desde que
    acaba la `exp` (30 ms) bajo demanda en trozos de 2 periodos, contra un RK4 propio a
    6·10⁻¹⁰ V en 13, 47 y 73 ms (guion; prueba `perf`, tolerancia 10⁻⁸). Con `td2` = 10⁹ s
    el trozo [0, 10⁹) es finito y se calcula entero (no se cortó en 50 min): bajo demanda
    solo va el último tramo sin final;
  - Mutaciones (cada una contra sus pruebas): aceptar cualquier signo en la frontera,
    LP siempre factible, `_regular` siempre, sin la holgura ε, el recorrido que corta en
    la primera ruptura, bajo demanda sin avanzar, `chorro` sin Leibniz, bajo demanda sin
    buscar el cierre, «respuestas iguales» siempre y sin comprobar los cambios dobles:
    **las 10 atrapadas**. (Una primera versión de «LP siempre factible» mutaba una rama
    que la enumeración no usa y no fallaba nada: se rehízo.)
  - Coste medido (una vez, esta máquina): unicidad enumerada con 9/20/40 diodos en
    serie 0,09/1,1/14 s (19/41/81 nodos), 12 Zener 1,1 s (49 nodos), 10 ideales en
    paralelo 0,5 s (la enumeración directa, 0,5 s); el periódico bajo demanda del LC,
    ≈ 1 s por periodo.
- Regresión (sin `external` ni `perf`, local, **los 583 ficheros de `tests/`**, en cuatro
  trozos): `PYTHONPATH=src python -m pytest -o addopts="" -q -m "not external and not perf"`
  → 16862 pasan, 148 saltadas, 1 xfail y 1 falla (`test_el_documento_generado_esta_al_dia`:
  `CIRCUITS_MATRIX.md` sin regenerar); regenerada, su fichero pasa (10 pasan). La pasada
  completa no se repitió. `perf`: las tres que toca el cambio pasan (subarmónico de orden 3, 2357 s; 307 Hz sin régimen periódico, ahora bajo demanda contra RK4 a 10⁻⁴, 3770 s; senoide + exponencial contra RK4 a 10⁻⁸, 843 s; las tres a la vez, con la CPU compartida).
- No cubierto: un castañeteo de acumulación real (el camino «se repite sin avanzar t»
  solo lo ejercita un `_segmento` falso: con la propiedad P no hay Zeno, y no se halló
  un circuito activo que lo dé); el caos autónomo real (≥ 3 almacenadores); que el
  bajo demanda sea barato para t grande (es ∝ t); la enumeración del LCP en el peor
  caso (exponencial); la elección en la frontera con muchos diodos (2^N segmentos); la
  UI; la CI.

**Cambio del motor (2026-11-08, L1–L3): DC, fasores y K sin los rechazos de antes.**

- **L3** (`spice._acopla_grupo`): una bobina en varias `K` ya no se rechaza; el grupo
  conexo va a un equivalente exacto por modos (L = Λ·D·Λᵀ con transformadores ideales).
  También `K` dentro de `.subckt`. Defecto encontrado: una `K` con bobinas renombradas
  no las encontraba (ahora se traducen con `renombrados`).
- **L2** (`fasores.solve_fasorial_multi`): una frecuencia por fuente; superposición
  automática (0 Hz como DC), suma en el tiempo, eficaz y potencia media.
- **L1** (`dc_completo.resuelve_dc_completo`): reactivos (C abiertas, L en corto), no
  lineales (Newton de CI-9, numérico), singular y compatible (conjunto exacto), y
  rama colgante (que `resolver_dc` rehúsa por su reducción); solo lo incompatible se
  rehúsa, con certificado de Fredholm. `resolver_dc` no cambia (el motor cuenta con sus
  rechazos).
- Evidencia: `tests/test_circuits_spice_k_multiples.py`, `…_mujal_marin_ca.py` (10.17,
  10.19, 10.20 y la inductancia total por SPICE), `…_fasores_multifrecuencia.py` (RC
  con DC + 50 + 150 Hz a mano, RLC contra un MNA propio en `complex`, eficaz y
  potencia por integral), `…_dc_completo.py` (casos a mano, Lambert W, diferencial de
  300 circuitos: 148 únicos, 61 familias, 91 sin solución, 52 atados, 3 con rama
  colgante). Mutaciones: 9, todas atrapadas (razón de modo con el signo cambiado,
  modos nulos, K internas perdidas, sin traducir renombradas, sin anular fuentes,
  eficaz sin /2, sin certificado, base con el signo cambiado, L abierta en DC).
- Regresión (sin `external` ni `perf`, local, los 583 ficheros de `tests/` más los 3 nuevos, en cuatro trozos): 16881 pasan, 148 saltadas, 1 xfail y 1 falla, `test_k_doble_sobre_la_misma_bobina_se_rechaza`, que esperaba el rechazo antiguo. Actualizada a la aceptación por modos, su fichero pasa (62 pasan) y la matriz trazable también (10). La pasada completa no se repitió.
- No cubierto: la UI (no llama a las entradas nuevas); `resolver_dc` sigue rehusando
  (a propósito); el coste para N grande; la CI.

**Motor y pruebas (2026-11-11, vigesimoséptima tanda): L7, lo que dejó la vigesimosexta (fase del ciclo límite, deriva, coste del SFFM, la ejecución que murió) y un defecto de `trig` hallado de paso.**

| Hueco | Qué se hizo | Oráculo independiente | Resultado (local) | Lo que queda |
|---|---|---|---|---|
| los instantes de cambio del ciclo límite, desplazados una fase constante O(10⁻²⁵) de los reales | **motor**: `_refina_ciclo` descompone el error en la mitad del trozo, e_m = c·f + r (f, el campo: autovector de la monodromía con autovalor 1; c = w·e_m con w el autovector izquierdo, de [[Mᵀ − I, f], [fᵀ, 0]]·[w; μ] = [0; 1]) y arranca el ciclo en t_m − c; el resto lineal parte del estado real en ese instante. Falla cerrado si c saca el arranque de su trozo o |μ| > 10⁻²⁰ (autovalor 1 no simple) | `_vdp_cerrado(forzado=False)`, como antes | fase c = 7,1·10⁻³⁰ s. Cambios reales menos guardados, vuelta k: 1,3·10⁻²⁸ (k = 0), 1,8·10⁻³⁰ (1), 2,6·10⁻³² (2), 3,6·10⁻⁴⁷ (10), ≤ 2,5·10⁻⁵⁰ (30), 9·10⁻⁵⁰ (100), 2,7·10⁻⁴⁹ (290); antes, todos 7,1·10⁻³⁰ (medido con la mutación que anula c). V(s) ≤ 1,3·10⁻⁴⁸, v(t) ≤ 1,4·10⁻⁴⁶ hasta 1,9 s. La prueba exige convergencia geométrica (÷10 por vuelta hasta la 5.ª) y 10⁻⁴⁰ desde la 30.ª | las primeras vueltas: el transitorio aún no ha muerto (multiplicador ~0,014), es la física, no un error |
| v(t) pierde ~10⁻⁴⁸ por vuelta | medido de nuevo con el arranque corregido, hasta 10 s (~1500 vueltas; prueba `perf` nueva `test_ciclo_limite_deriva_del_periodo_hasta_10_s`): la deriva de los cambios es lineal, 9,2·10⁻⁵² s por vuelta (dispersión 2 %), 1,4·10⁻⁴⁹ relativa a P: el cuanto de un periodo guardado con 50 cifras (P* = 0,00650678117027202894073970487051…, cuanto 10⁻⁵²) | `_vdp_cerrado(forzado=False)` hasta 10 s (~17 min) | cambios: 2,6·10⁻⁴⁹ (vuelta 290), 4,6·10⁻⁴⁹ (500), 9,2·10⁻⁴⁹ (1000), 1,4·10⁻⁴⁸ (1500); v(t) 6,5·10⁻⁴⁷ (1,9 s), 1,9·10⁻⁴⁶ (3 s), 1,6·10⁻⁴⁵ (5 s), 1,0·10⁻⁴⁵ (7,5 s), 8·10⁻⁴⁶ (9,9 s). La prueba exige 10⁻⁴³ en v, 10⁻⁴⁰ en los cambios, < 10⁻⁵⁰ por vuelta y linealidad al 20 %: **pasa** (1029 s) | **suelo de la aritmética a 50 cifras**, no se quita sin más cifras. Extrapolación (no medida más allá de 10 s): cambios a ~10⁻⁵¹·N s, por debajo de 10⁻⁴⁰ hasta ~10¹¹ vueltas; v(t) ≈ \|v'\|·10⁻⁵¹·N |
| el coste del SFFM | perfil (cProfile) de 12 ms del SFFM lento sobre el clamp: 385 s, el 64 % en `decimal_sin`/`decimal_cos` de `Respuesta.evalua` (dos llamadas por senoide de Bessel y por instante; 75 senoides). **motor**: `transitorio_general.suma_senos`, recurrencia e^{jω₀t}·(e^{jΔt})^k·(1 + j·d·t) con 15 cifras de guarda cuando las frecuencias están en progresión (|d·t| ≤ 10⁻³⁰, k ≤ 4096); lo demás, seno a seno | suma directa en mpmath a 90 cifras (`test_suma_senos_por_recurrencia_contra_mpmath`: progresión, negativas, repetidas, irregular, mixta, 3 senoides, desviada 10⁻²⁰; 6 instantes hasta 123 s) | 10⁻⁴⁸ en todos los casos. Los mismos 12 ms: 385 s → 179 s; el resto (78 %) es el segundo camino numérico del motor (`solve_transient` con solves certificados), que se deja intacto. SFFM lento completo (la prueba `perf`, con su oráculo de ~2 min): 4550 s → **2236 s** (30,7 min de CPU, con la máquina compartida), pasa | el segundo camino numérico domina el coste; acelerarlo es tocar `mna/transient` (otro subsistema) |
| la primera ejecución del SFFM lento murió sin traza | relanzada **igual** (`setsid nohup … & disown`, el mismo script, el código de la vigesimosexta) vigilando memoria | — | terminó: 4873 s (la segunda, 4674 s), con V(s), v(t), trozos y ciclo **idénticos** carácter a carácter a los de la segunda. La muerte **no se reproduce**. No quedó código de salida de la primera (se lanzó sin envoltorio que lo anotara); `dmesg` no registra ningún OOM y la máquina no se reinició (arriba desde las 13:40) | la causa de la primera muerte: no hallada |
| (de paso, al correr la suite entera) el intérprete abortaba al salir tras `tests/test_circuits_ci12_ola5_ui.py` («malloc_consolidate(): unaligned fastbin chunk detected», código 134, con todas las pruebas pasadas) | el fixture de módulo `pagina` creaba un `ControlPage` que nunca se destruía y moría después de la `QApplication`; ahora se cierra y se destruye (`deleteLater` + `sendPostedEvents`) al acabar el módulo. Solo la prueba cambia | — | sin el arreglo, abortos en 4/10 pasadas del fichero con el código de esta tanda y 3/10 con el de la vigesimosexta (`ad29ac1`): **no** lo causó esta tanda. Con el arreglo, 0/20 pasadas del fichero y 0/3 de los 36 ficheros de UI del trozo | otros fixtures de UI con el mismo patrón: buscados, ninguno |
| (de paso) `trig._reduce_angle` usaba π a 50 cifras dentro del contexto con guarda | **motor** (`domain/circuits/math/trig.py`): π con tantas cifras más como dígitos enteros tenga x/2π (`_pi_guard`, Machin con guarda) y la reducción a esa precisión | mpmath a 120 cifras (`test_large_arguments_against_mpmath`) | antes: sin(900) 1,1·10⁻⁴⁹, sin(10⁵) 1,9·10⁻⁴⁶, sin(10⁸) 6,7·10⁻⁴⁴, sin(10²⁰) 2·10⁻⁴⁵ (tras el primer arreglo, a 65 cifras fijas); ahora ≤ 5·10⁻⁵¹ hasta 1,2·10⁴⁰ | — |

* Mutaciones (copia del árbol por mutación): 6 inyectadas, **6 detectadas**. c = 0 (el arranque sin la fase: la prueba de convergencia, 7,1·10⁻³⁰ constante en la vuelta 2); el arranque sin la fase pero los trozos movidos (V(60) a 7·10⁻²⁹ relativo); `_DESVIO_MAX` = 10¹⁰ (la recurrencia acepta frecuencias irregulares: 9·10⁻⁵); el seno de la recurrencia con el signo cambiado (97); la recurrencia sin el factor (1 + j·d·t) (7·10⁻⁴⁸ > 10⁻⁴⁸: la detecta por poco); la reducción con el π de 50 cifras (sin(900) a 1,1·10⁻⁴⁹).
* Regresión local, **suite entera** por primera vez en esta línea de trabajo (con `libegl1` instalado para que carguen las pruebas de UI; `QT_QPA_PLATFORM=offscreen`):
  * sin `slow`/`perf`/`external` (17 800 pruebas recogidas), en tres trozos de 207 ficheros: `python3 -m pytest -p no:cacheprovider -q -rfE -m 'not slow and not perf and not external' <trozo>` → **17 651 «.», 148 «s», 1 «x», ninguna F ni E**; salida 0 en los tres (el trozo 0, tras el arreglo del fixture de UI: antes, las mismas 5197 «.» y aborto 134 al salir).
  * `slow`/`perf` sin `external` (46 pruebas): las 34 de los otros 21 ficheros, uno a uno (`-m "(slow or perf) and not external"`), **34 pasan**, salida 0 en todos (las cuatro `perf` de `ci2_diodos_sin_limites`: 1716, 1966, 3029 y 687 s); las 12 de `test_circuits_laplace_tramos_ondas.py`, **12 pasan** (las 7 `slow` sin el ciclo, las 2 del ciclo, el SFFM lento 2236 s, el subarmónico 3474 s, la deriva 1029 s).
  * Las `external` (3 con `slow`/`perf`) no se ejecutaron. La CI no se ha ejecutado: la rama no es `main` y el job solo corre en `main` y en PR hacia `main`.
* **CI (decisión para el usuario, §7):** `ci.yml` ejecuta `pytest -m "not external"`, que incluye `slow` y `perf`, con `timeout-minutes: 60`. Las dos `perf` de L7 (el subarmónico, 3474 s en esta tanda, y el SFFM lento, 2236 s) superan juntas ese tope, y no son las únicas: las cuatro `perf` de `test_circuits_ci2_diodos_sin_limites.py`, anteriores, midieron aquí 7397 s (con la máquina compartida). Tal como está, el job `test` caducaría. No se ha cambiado la CI ni excluido nada.
* No probado ni afirmado: el ciclo límite más allá de 10 s (1500 vueltas); un ciclo límite con más de dos estados o en otro circuito; la UI; la CI.

**Motor y pruebas (2026-11-11, vigesimosexta tanda): L7, ciclo límite refinado, cola de Bessel del SFFM y el SFFM lento con C.**

| Hueco | Qué se hizo | Oráculo independiente | Resultado (local) | Lo que queda |
|---|---|---|---|---|
| el ciclo límite con fuentes constantes cerrado a 10⁻²⁵ | **motor**: `laplace_tramos._refina_ciclo`. El bloque empieza en la mitad t_m del primer trozo del ciclo (perturbar ahí no cambia los diodos); Newton sobre (x, T) con F(x, T) = x y la condición de fase normal·(x − x_m) = 0, derivadas por diferencias (h = 10⁻²⁵·escala; en T, 10⁻²⁵·P), hasta 4 pasos; el ciclo desde x* durante T*; el resto lineal con la monodromía (autovalor 1: la fase asintótica), en `_Lineal`. Falla cerrado como `_refina` | `_vdp_cerrado(forzado=False)`: exponencial de matriz a mano, 60 cifras, truncado en 2 s | Newton: un paso, residuo 4·10⁻⁴⁸. V(s) en 3 puntos y v(t) hasta 1,9 s tras el cierre a 10⁻⁴⁰; medido V(s) ≤ 5·10⁻⁴⁸ y v(t) ≤ 1,5·10⁻⁴⁵ hasta 3,9 s (antes 10⁻²⁴ y 10⁻²², creciente con t). Los cambios del ciclo, contra los del oráculo 250 vueltas después: todos desplazados la misma fase φ (a 10⁻⁴⁰), con |φ| < 10⁻²⁵ | los instantes de cambio guardados del ciclo son los de la órbita γ (la fase asintótica de la trayectoria real, O(10⁻²⁵), no está en ellos; sí en v(t) y V(s)); v(t) pierde ~10⁻⁴⁸ por vuelta (periodo a 10⁻⁴⁸·P): a t = 3,9 s, 1,5·10⁻⁴⁵ |
| el SFFM limitado a 10⁻²⁸ por la cola de Bessel | **motor**: `transitorio_general.COLA_SFFM` de 10⁻³⁰ a 10⁻⁵⁵ (por debajo de las 50 cifras): con m = 1, N de 25 a 37 | los mismos de antes (`mp.quad` con la fórmula; `_clamp_quad`) | media onda (fc = 50, fs = 10, mdi = 1) y clamp con C (fc = 100, fs = 50, mdi = 0,5): V(s), cruces y v(t) a 10⁻⁴⁰ | más términos: más coste por trozo |
| el SFFM fs = 10 Hz, mdi = 1 sobre el clamp con C, sin parar | el motor, sin tope de tiempo: la primera ejecución murió sin traza (causa no hallada); relanzada vigilando memoria (estable en ~78 MB), acabó en **4674 s**; el régimen se cierra a los 2 periodos (0,2 s) y se refina. Prueba `perf` `test_sffm_lento_sobre_el_clamp_con_condensador` | `_clamp_quad` hasta 0,35 s (117 s) | V(1000) 1,5·10⁻⁵⁰, V(1200 + 2500j) 1,9·10⁻⁵⁰, V(300) 3,5·10⁻⁴⁶ (el truncado del oráculo, e^{−105}); v(t) en 7 instantes ≤ 1,4·10⁻⁴⁸; los 10 cruces previos al cierre 1,5·10⁻⁵¹; la prueba exige 10⁻⁴⁰: **pasa** (4550 s) | el coste (~78 min) |

* Defectos hallados en esta tanda, en lo nuevo (corregidos antes de cerrar): en `_refina_ciclo`, `T + h_T` y `t_m − t_a` se calculaban fuera del contexto de 50 cifras y se redondeaban a 28 (Newton convergía solo linealmente, ×3·10⁻⁴ por paso); en la prueba, una resta de instantes a 28 cifras y una igualdad exacta que el redondeo a 50 no cumple.
* Prueba anterior ajustada: `test_circuits_laplace_tramos.test_ciclo_limite_factor_geometrico_contra_rk4_propio` afirmaba |v(t + 3P) − v(t)| < 10⁻³⁰ tras el cierre, un artefacto del ciclo sin refinar (periódico exacto); refinado, v(t) lleva el resto del transitorio (~10⁻²⁵) y la cota pasa a 10⁻²⁰. El contraste a 50 cifras está en la prueba nueva.
* Pruebas nuevas: `test_ciclo_limite_refinado_contra_la_exponencial_de_matriz` y `test_ciclo_limite_sin_residuo_aceptable_no_se_refina` (`slow`, ~6 y ~4 min); las dos del SFFM, a 10⁻⁴⁰. Todas pasan (local); las demás `slow` del fichero se repitieron tras los cambios: 5 pasan.
* Mutaciones: 3/3 en `_refina_ciclo`: e₀ con el signo cambiado (oráculo, V(60) a 5·10⁻²⁶ relativo), el ciclo con el periodo sin refinar (la prueba del periodo frente a los trozos, 2·10⁻²⁸), Newton sin actualizar T (fallo cerrado: no se refina y la prueba lo exige).
* Regresión local (sin `slow`, `perf` ni `external`): Laplace (15 ficheros) + matriz + arquitectura, 383 «.» y salida 0; los 8 ficheros de SFFM y régimen periódico (los 7 de la tanda anterior y `fasores_no_lineales`), 232 «.» y salida 0. Suite entera y CI no ejecutadas.

**Pruebas y motor (2026-11-11, vigesimoquinta tanda): L7, los cuatro huecos que dejó la vigesimocuarta.** Un cambio en el motor (`laplace_tramos._refina`, más `_Periodos.simula` y el campo `simula` de `_Bloque` en `transitorio_periodico`); el resto, pruebas.

| Hueco | Qué se hizo | Oráculo independiente | Resultado (local) | Lo que queda |
|---|---|---|---|---|
| las 50 cifras del régimen periódico (cierre a `TOL_REPITE` = 10⁻²⁵) | **motor**: `_refina` halla el punto fijo x* del mapa del bloque (Newton, jacobiana por diferencias con h = 10⁻²⁵·escala desde x_a, n + 1 bloques más) y suma el resto lineal del transitorio, DB(s)·(I − e^{−sL}·J)^{−1}·e₀ en `en_s` y DB·J^m·e₀ en `evalua` (`_Lineal`); la cuadratura interna lo incluye. Falla cerrado (no refina y lo dice) si un bloque rehecho cambia la secuencia de estados o si |F(x*) − x*| > 10⁻⁴⁰ | la forma cerrada del clamp (`_clamp_cerrado`) truncada en 0,9 s | PWL periódico: V(s) 7·10⁻⁵⁰ / 10⁻⁴⁹ / 2·10⁻⁵⁰ (antes 10⁻³⁶ con s = 150), v(t) tras el cierre ≤ 6·10⁻⁵⁰ (antes 1,4·10⁻²⁶); residuo del punto fijo 4·10⁻⁵¹; la prueba exige 10⁻⁴⁰ | los trozos del ciclo son los de la órbita x*: sus instantes de cambio difieren O(10⁻²⁵) de los del primer bloque del transitorio (se comparan contra el oráculo muchos periodos después); el ciclo límite con fuentes constantes (`_Ciclo`, `_TOL_CICLO` = 10⁻²⁵) **no** se refina: el periodo depende del estado (fase asintótica) y no se ha hecho |
| `pwl` con `r` en un tramo que acaba a mitad de periodo | horizonte a 0,5 ms de empezar la rampa (0,025 s y 0,121 s): con diodos y tramo con final no hay mapa de periodos, todo va por `quiebres` con b finito | la forma cerrada truncada en T | cruces, V(s) (también Re s < 0) y v(t) hasta T a 10⁻⁴⁰; medido ≤ 2,5·10⁻⁴⁹ | — |
| `am` y `sffm` con almacenadores | clamp con τ = 0,1 ms (R1 = 100 Ω, C = 1 µF, R2 = 200 Ω): el régimen se cierra en un periodo (sobre el clamp de τ = 3 ms el motor no acabó en 17–25 min; con fs = 10 Hz y mdi = 1, tampoco en 18 min y se paró) | `_clamp_cerrado` con la AM en exponenciales complejas escritas a mano; `_clamp_quad` (variación de constantes con `mp.quad` y la fórmula de la fuente, sin series): los dos coinciden a 10⁻⁵⁰ | AM: cruces, V(s) en 3 puntos y v(t) en 6 instantes a 10⁻⁴⁰ (~460 s); SFFM (fc = 100, fs = 50, mdi = 0,5): V(s) en 2 puntos, cruces y v(t) a 10⁻²⁸, la cota de la cola de Bessel del motor (~940 s) | el SFFM no llega a 10⁻⁴⁰ (serie de Bessel truncada a 10⁻³⁰·va: límite del motor, ya declarado) |
| un subarmónico verdadero | el oscilador de resistencia negativa (`_vdp`) forzado por una cuadrada de ±12 V, T = 3,25 ms, por 100 Ω: un barrido en float da |x(t+T) − x(t)| ≈ 3,4 y |x(t+2T) − x(t)| en el ruido. Una red de un solo estado no puede dar periodo 2 (mapa de Poincaré monótono) | `_vdp_cerrado`: exponencial de matriz a mano (`mp.expm`), cruces por muestreo y `findroot`; validado contra scipy (10⁻⁹) | se cierra tras 261 periodos «cada 2 periodos (subarmónico)» y se refina con dos estados (residuo 1,3·10⁻⁴⁸); V(s) en 3 puntos, v(t) en 8 instantes antes y después del cierre y los instantes de cambio, a 10⁻⁴⁰; en el oráculo, |v(t + T) − v(t)| > 0,1 y |v(t + 2T) − v(t)| < 10⁻⁴⁰ en t ≈ 4,5 s | `perf`: 3656 s una pasada; un solo circuito y un solo orden (2) |

* Fichero: `tests/test_circuits_laplace_tramos_ondas.py`, ahora 17 casos (16 funciones; la del horizonte, con 2 parámetros): 9 nuevos y 1 reescrito (el PWL periódico, de 10⁻³⁰/10⁻²⁴ a 10⁻⁴⁰). `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -p no:cacheprovider -q -rA -m "not perf" tests/test_circuits_laplace_tramos_ondas.py`, en dos procesos (AM y SFFM con C aparte): **16 pasan, 0 fallos**; el `perf` aparte, con la validación de su oráculo (`-k "subarmonico_verdadero or oscilador_contra_scipy"`): **2 pasan**.
* Mutaciones (copia del árbol por mutación): 6 inyectadas, **6 detectadas**. Por el oráculo: v(t) tras el cierre con el bloque m + 1 (3·10⁻²⁷ en t = 0,15) y la corrección quitada a la vez de `en_s` y del contraste interno (V(150) a 3·10⁻³⁸). Por la comprobación interna (cuadratura, 10⁻³⁰): la corrección quitada solo de `en_s`, con el signo cambiado, y la J traspuesta en la corrección con dos estados (subarmónico; 4·10⁻²⁵). Por el fallo cerrado: el paso de Newton con el signo cambiado (el residuo no baja, no se refina y la prueba exige `lineal`). Además, el muestreo de cruces de `_vdp_cerrado` se comprobó con pasos de 20 µs y 2 µs hasta 1 s: los mismos 616 cambios y la misma V(20) a 60 cifras.
* Defecto de la prueba hallado y corregido: la primera pasada del subarmónico falló (V(20) a 2·10⁻¹⁵) porque los parámetros del oráculo se creaban al importar el módulo, con las 15 cifras por defecto de mpmath. Con un volcado del motor (`sub_dump`) contra el oráculo a 60 cifras: V(s) en 5 puntos, v(t) en 292 instantes de 0 a 4,9 s y los 519 cambios previos al cierre coinciden a ≤ 2·10⁻⁴⁸. Ahora se construyen dentro de la función.
* Regresión local (sin `slow`, `perf` ni `external`): los 15 ficheros `test_circuits_*laplace*`, la matriz y la arquitectura, 382 «.» y salida 0; los 7 ficheros que usan `transitorio_periodico` (`ci2_diodos_sin_limites`, `ci2_transitorio_ondas`, `cierre_no_verificados_oraculos`, `fasores_gran_senal`, `fasores_gran_senal_general`, `pwl_repite`, `transitorio_superposicion`), 220 «.» y salida 0. pytest con `-q` doble no imprime el resumen: se cuentan los caracteres. Suite entera y CI no ejecutadas.
* No probado ni afirmado: el ciclo límite con fuentes constantes a 50 cifras; el SFFM por debajo de la cola de Bessel; la UI; la CI.

**Pruebas (2026-11-11, vigesimocuarta tanda): L7, `pwl` con `td`/`r` y las 50 cifras de `pwl`/`exp` en Laplace a tramos.** Sin cambios en el motor.

| Hueco de la vigesimotercera tanda | Oráculo independiente | Resultado (local) | Lo que queda |
|---|---|---|---|
| las 50 cifras de V(s) con `pwl`/`exp` (el oráculo era de doble) | `_clamp_cerrado`: el clamp resuelto a mano en mpmath a 60 cifras (solución particular a + b·t + Σ d·e^{−βt} y homogénea por estado; cruces por muestreo, 600 puntos por tramo, y `findroot`; ∫ v·e^{−st} por su primitiva). Validado antes contra la forma a mano del pulso único: cruces y V(s) a 10⁻⁴⁵, v(t) a 10⁻⁵⁰ | `pwl` y `exp`: cruces, V(s) en 3 puntos (uno complejo) y v(t) en 5–6 instantes a 10⁻⁴⁰ | el muestreo de cruces podría perder dos cruces muy juntos dentro de un mismo paso (no ocurre en estos casos: los cruces del motor y del oráculo se emparejan uno a uno) |
| `pwl` con `r` (repetición) y `td` | trapecio de 12 ms con `td` = 0,5 ms y `r` = 0 sobre el clamp: la EDO por scipy con la fuente a mano (retardo y módulo, no `quiebres`) y la forma cerrada truncada en 0,9 s (e^{−135}) | el ciclo se cierra con P = 12 ms; estados y quiebres desplazados td; primer cruce a 10⁻⁴⁰ (`findroot`); contra la EDO V(s) y v(t) a 10⁻¹⁰; contra la forma cerrada V(s) a 10⁻³⁰, v(t) antes del cierre a 10⁻⁴⁰ y después a 10⁻²⁴. Medido: V(s) 7·10⁻⁵⁰ (s = 1000), 2·10⁻⁴⁶ (300 + 2000j), 10⁻³⁶ (150); v(t) tras el cierre 1,5·10⁻²⁷ y 1,4·10⁻²⁶; cruces 5·10⁻⁵¹ | **no** son 50 cifras tras el cierre: el régimen se da por periódico cuando el estado cambia ≤ `TOL_REPITE` = 10⁻²⁵ en un periodo, y lo que queda del transitorio entra en el error (cierre numérico ya declarado en `transitorio_periodico`) |

* Fichero: `tests/test_circuits_laplace_tramos_ondas.py`, ahora 8 pruebas (+1 validación del oráculo cerrado, +1 `pwl` con `td`/`r`, `slow`, ~75 s); las de `pwl` y `exp` ganan las aserciones a 50 cifras. `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -p no:cacheprovider -q -rA tests/test_circuits_laplace_tramos_ondas.py`: **8 pasan, 0 fallos**.
* Mutaciones (copia del árbol por mutación): 5 inyectadas. Detectadas 4: `r` sin desplazar por `td` (`mna/transient.py`; la aserción del periodo), la fase de la repetición desplazada 0,5 ms en `pwl_tiempo_base` y el trozo leído desde su punto medio (`_trozo`) (las dos, por la comprobación interna del motor, `InvarianteRota`), y la suma de V(s) sin ciclo escalada (1 + 10⁻³⁵) en `en_s` — esta pasa la comprobación interna (10⁻³⁰) y el oráculo de doble, y **solo** la para el oráculo cerrado a 50 cifras, en `pwl` y en `exp`. Equivalente 1: quitar el desplazamiento 0 de `quiebres` del PWL repetido (coincide con el desplazamiento P de la repetición anterior).
* Regresión: ver el changelog. Suite entera y CI no ejecutadas.
* No probado ni afirmado: `am`/`sffm` con almacenadores; un subarmónico verdadero; las 50 cifras del régimen periódico (acotado por `TOL_REPITE`); `pwl` con `r` en un tramo con final que corte un periodo a medias; la UI.

**Pruebas (2026-11-11, vigesimotercera tanda): L7, oráculos de las ondas de Laplace a tramos.** Sin cambios en el motor: se cierran los «sin oráculo» de la vigésima tanda.

| Hueco de la vigésima tanda | Oráculo independiente | Resultado (local) | Lo que queda |
|---|---|---|---|
| `pwl` sin oráculo | clamp RC con diodo: la EDO C·v' = (v_s − v)/R1 − [v > Vγ]·(v − Vγ)/R2 integrada con DOP853 de scipy (rtol 10⁻¹³, cruces como eventos, ∫ v·e^{−st} a la vez); el oráculo se valida antes contra la forma cerrada del pulso único (≤ 3·10⁻¹³). El primer cruce, además, por `findroot` sobre la fórmula de la rampa | V(s) en 3 puntos (uno complejo) a 10⁻¹⁰ relativo; v(t) en 6 instantes a 10⁻¹⁰; cruce a 10⁻⁴⁰. Medido: ≤ 3·10⁻¹³ | el oráculo es de doble precisión: las 50 cifras del motor solo se contrastan en el cruce |
| `exp` sin oráculo | el mismo, con la fuente escrita a mano (dos exponenciales) | ídem; medido ≤ 3·10⁻¹³ | ídem |
| `am` sin oráculo | media onda sin almacenadores: v = max(0, v_s − Vγ) con v_s a mano, cruces por `mp.findroot`, un periodo por `mp.quad` dividido por 1 − e^{−sT} | V(s) en 3 puntos y v(t) en 3 instantes a 10⁻³⁵; los instantes de cambio del primer periodo a 10⁻⁴⁰ | con almacenadores (clamp) el motor tardó más de 25 min y se paró: no medido |
| `sffm` sin oráculo | ídem, con la fórmula sin(ωc·t + m·sin ωs·t), no la serie de Bessel del motor | V(s) en 2 puntos y v(t) en 3 instantes a 10⁻²⁸ (lo que deja la cola de Bessel, ≤ 10⁻³⁰·va) | ídem |
| subarmónicos (bloque de q > 1 periodos) sin oráculo | **forzado**: con q = 1 oculto (`_cambio`), el AM se cierra cada 2 periodos; V(s) debe coincidir con la del periódico (10⁻⁴⁰) y con el oráculo de quad | pasa | **no** es un subarmónico verdadero: el único circuito del repositorio que lo da (oscilador forzado, `perf`) tarda 23–40 min solo en el transitorio y no se ejecutó con Laplace |

* Fichero: `tests/test_circuits_laplace_tramos_ondas.py` (6 pruebas; `pwl`, `exp` y `sffm` marcadas `slow`: ~45, ~145 y ~320 s medidos una vez en esta máquina). `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -p no:cacheprovider -q -rA tests/test_circuits_laplace_tramos_ondas.py`: **6 pasan, 0 fallos**.
* Mutaciones (una copia del árbol por mutación, contra las pruebas que la apuntan): 7 inyectadas, **7 detectadas**: largo del bloque = un periodo (`laplace_tramos`), factor 1/(1 + e^{−sP}), transformada de cada trozo escalada 10⁻²⁰, banda inferior del AM con el signo cambiado (`componentes_am`), fc − k·fs en el SFFM (`componentes_sffm`), τ1 en la segunda exponencial de `exp` y la rampa del `pwl` desde el valor final (`transitorio_ondas._trozo`). Motivo del fallo, mirado uno por uno (`--tb`): el largo del bloque, el signo del AM y el SFFM los paran las aserciones de los oráculos nuevos; el factor geométrico y el escalado de la transformada, el contraste interno por cuadratura (`InvarianteRota`); `exp` y `pwl`, el contraste interno de la partición de la onda (`InvarianteRota`). Esos cuatro son detección por el fallo cerrado del motor, no por el oráculo.
* Regresión local de los 15 ficheros `test_circuits_*laplace*`, la matriz y la arquitectura (sin `slow`, `perf` ni `external`): 377 pasan, 0 fallos (todos «.»; el resumen de pytest no se guardó). Suite entera y CI no ejecutadas.
* No probado ni afirmado: `am`/`sffm` con almacenadores; `pwl` con `r` (repetición) y `td`; un subarmónico verdadero; las 50 cifras de V(s) con `pwl`/`exp` (el oráculo es de doble); la UI. Suite entera y CI no ejecutadas en esta tanda (ver la regresión del changelog).

**Cambios del motor (2026-11-11, vigesimosegunda tanda): L8, certificados de la suma sobre raíces.**

Los tres huecos que dejó abiertos la vigesimoprimera tanda:

| Hueco | Hecho | Evidencia | Lo que queda |
|---|---|---|---|
| No había cota demostrada del error de `evalua` | `BloqueRaices.cota_error(t)` y `evalua_con_cota(t)` (`laplace_certifica.encierra_bloque`): encierro del valor verdadero con aritmética de bolas (centros `Decimal`, cada redondeo inexacto suma \|c\|·10^(1−p) al radio; radios con redondeo hacia +∞; π por Machin con la cola acotada; e^x con `Decimal.exp`; cos/sen por reducción y Taylor con resto de Lagrange), raíces en discos de Smith con el radio calculado en **aritmética racional exacta**, y real/par conjugado decidido por los discos (no por la tolerancia 10⁻⁴⁵ de `modos`). Cota = \|v − centro\| + radio | contra la suma de residuos de mpmath a 120 cifras: 6 denominadores (grados 3, 3, 4, 12, 16 y 20) × 4 instantes (0 a 17): el error real ≤ la cota y la cota ≤ 10⁻⁴⁶·max(1, \|x\|); polo triple contra `odefun` a 90 cifras; raíces casi dobles (cancelación de ~40 cifras) con los dos signos; un valor alterado en 10⁻²⁰ da cota ≥ 10⁻²⁰; raíces guardadas empeoradas en 10⁻³⁰ dan cota mayor y aún válida (metamórfica); discos que no se separan → `InvarianteRota`; bolas de π, exp, cos y sen contra mpmath (9 argumentos hasta 3·10⁷, con y sin radio, extremos incluidos) y 300 operaciones al azar | **hipótesis, no demostradas aquí**: el teorema de Smith, el redondeo correcto de `decimal` (`+ − · /`, `exp`), la fórmula exacta de los c_j (comprobada por la identidad de la traza). Con π o algebraicos en P o en los c_j: **sin cota** (None). `Termino.evalua` y `fracciones_parciales` no llevan la cota: hay que pedirla al bloque |
| `raiz_real` no comprobaba la irreducibilidad (umbral heurístico 10⁻⁴⁵) | `laplace_certifica.irreducible_q`: grados posibles de un factor por la factorización por grados distintos módulo hasta 25 primos buenos; si queda alguno, **todos** los subconjuntos de raíces cerrados por conjugación de ese tamaño (raíces de la transformada mónica entera, discos exactos): si una bola de coeficiente no contiene un entero, no es factor; si todas, decide la división exacta. `compuesto_irreducible`: Res_y(M(x − c·y), m(y)) libre de cuadrados (elemento primitivo) e irreducible ⇔ grado completo. `raiz_real` lo exige al crear; `Alg` al combinar extensiones (`_une`, con caché por conjunto). La igualdad pasa a ser exacta; el umbral se quita | 400 polinomios al azar (grado 2 a 12, 40 % productos forzados) contra `sympy.Poly.is_irreducible`, y cada factor devuelto divide (`sympy.div`); 15 ciclotómicos (hasta grado 32); Swinnerton-Dyer de grado 4 y 8 (factorizan módulo todo primo: lo decide la búsqueda por raíces) y su producto por x² − 7; 60 de Eisenstein; x⁴ + 4, x⁸ − 1, 4x² − 1, (x² − 2)²; 8 compuestos contra `primitive_element` de sympy (√2 con √3, √8, ∛2, ⁴√2; ∛2 con ∛16; √2, √3, √6; √2, √3, √5; una cúbica con √2); (√2 − 1)²⁰⁰ ≈ 10⁻⁷⁷ ya no se rehúsa (falso positivo del umbral) | topes: grado ≤ 32, ≤ 200 000 subconjuntos; por encima, `NoDemostrable` → rechazo. `m` con coeficientes no racionales: **ya no entra** (antes entraba sin comprobar). La raíz elegida sigue certificada solo por el cambio de signo |
| Grados > 12 sin probar; tiempos sin medir | — | grados 16 y 20 en las pruebas de la cota (arriba); `tests/circuits_laplace_raices_tiempos.py`, familia sⁿ + 3s + 1 con N = s + 2, una pasada en la máquina de la sesión (tabla abajo) | una sola familia, de raíces bien separadas y coeficientes pequeños: **no** mide el peor caso (coeficientes grandes, raíces agrupadas); grados > 40 sin medir; > 20 sin contrastar en pruebas |

Tiempos (segundos, una pasada; `err/cota` es el error frente a mpmath dividido por la cota, ≤ 1 si la cubre; casi 1 porque la cota es a posteriori y el centro de la bola está a ~10⁻⁷⁰ del valor):

| grado | formula (s) | modos (s) | evalua (s) | cota (s) | cota | err/cota | prec |
|---|---|---|---|---|---|---|---|
| 3 | 0.003 | 0.003 | 0.0002 | 0.002 | 1.56E-50 | 1.000000 | 70 |
| 4 | 0.004 | 0.003 | 0.0002 | 0.003 | 4.20E-50 | 1.000000 | 70 |
| 6 | 0.008 | 0.005 | 0.0004 | 0.005 | 2.38E-51 | 0.999996 | 70 |
| 8 | 0.016 | 0.012 | 0.0006 | 0.009 | 2.47E-52 | 0.999999 | 70 |
| 12 | 0.051 | 0.021 | 0.0008 | 0.046 | 8.30E-55 | 0.999999 | 70 |
| 16 | 0.103 | 0.035 | 0.0019 | 0.057 | 1.76E-55 | 0.999997 | 70 |
| 20 | 0.116 | 0.048 | 0.0013 | 0.090 | 1.31E-55 | 0.999996 | 70 |
| 24 | 0.252 | 0.064 | 0.0024 | 0.139 | 5.13E-56 | 1.000000 | 70 |
| 32 | 0.634 | 0.192 | 0.0031 | 0.352 | 2.14E-55 | 0.999997 | 70 |
| 40 | 1.130 | 0.168 | 0.0030 | 0.507 | 1.68E-57 | 0.999969 | 70 |

Defecto hallado por las pruebas y corregido antes de cerrar: la primera versión de las bolas usaba `-x` y `abs(x)` de `Decimal`, que redondean al contexto por defecto (28 cifras); los productos de raíces quedaban a 10⁻²⁷ con radio 10⁻⁷⁰ y `irreducible_q` daba por irreducibles (x² − 2)(x² − 3) y (x⁴ − 10x² + 1)(x⁴ − 2). Prueba de regresión: `test_neg_no_redondea_a_28_cifras`.

Otros dos defectos hallados al probar y corregidos: `cota_error` doblaba la precisión de las raíces sin tope al reintentar (una prueba con `cifras` alterado se quedaba calculando a 2·10⁶ cifras); ahora para en `_PREC_TOPE` (2240). Y con raíces casi dobles la cota era válida pero ancha (8·10⁻³⁹: las bolas iban a 120 cifras y la cancelación de ~40 se comía el margen); ahora las cifras de las bolas se doblan, hasta 4 veces, mientras el radio pase de 10^-(p+5) de la escala (2·10⁻⁵¹ en ese caso). Dos oráculos de las pruebas estaban mal y se corrigieron, no el código: s¹⁶ + s² + 1 tiene el factor s² + s + 1 (el bloque no era todo N/D), y los residuos de mpmath a 120 cifras erraban en 10⁻⁴¹ con raíces a 10⁻⁴⁰ (a 250 y 400 cifras coinciden entre sí y con `evalua` a 2·10⁻⁵¹). `sympy.resultant` tampoco sirvió de oráculo del signo (da −64 en los dos órdenes para A = 2x − 2, B = 2x³ + 3x² + 3; Sylvester y la definición dan 64): se usa el determinante de Sylvester.

Pruebas: `tests/test_circuits_laplace_certifica.py` (82, una marcada `perf`) y 2 de `tests/test_circuits_laplace_raices.py` reescritas (el rechazo de √4 y de (x² − 2)² llega al crear la constante). Los dos ficheros: 122 pasan, 0 fallos. Mutaciones: 19 inyectadas (16 en `laplace_certifica.py`, 3 en `laplace_raices.py`); a la primera pasada sobrevivían 7. Con 4 pruebas añadidas (radio de Smith a mano, pareja ambigua, raíces movidas en la parte imaginaria, resultante contra Sylvester): **14 detectadas, 5 sobreviven**: 3 equivalentes (un solo primo en los patrones: solo cambia el coste; sin reintento de c en el elemento primitivo: con extensiones independientes c = 1 no colisiona y con dependientes el veredicto es el mismo; sin la cola de Machin, ~10⁻⁽ᵖ⁺⁵⁾, por debajo del radio de redondeo), 1 tapada por una comprobación redundante (pareja ambigua: la involución la rechaza igual) y **1 que las pruebas no distinguen**: no ensanchar la parte imaginaria de la bola de la raíz (por analiticidad el ensanchamiento de la parte real cubre el error en los casos probados; el código lo conserva, pero no está probado que haga falta ni que baste sin él). Regresión local de los 90 ficheros `test_circuits*` que tocan Laplace, cruces, transitorios o gran señal (sin `slow`, `external` ni `perf`; un fichero por proceso, 4 en paralelo): 2252 pasan; 5 fallos y 38 errores, todos en 9 ficheros de interfaz por el entorno de este contenedor (`libEGL.so.1` ausente para Qt, y `pytest-qt` sin instalar), no por el motor; 10 ficheros sin resultados (8 solo tienen pruebas `slow`/ngspice y 2 de interfaz fallan al importar). Por eso la regresión **no** es comparable a la de la tanda anterior (2289 pasan, con la interfaz disponible). Matriz y arquitectura: 24 pasan. Suite entera y CI **no ejecutadas**.

No probado ni afirmado: el teorema de Smith y el redondeo correcto de `decimal` (hipótesis); la cota con π o algebraicos (no hay); la cota a nivel de `Termino`/`fracciones_parciales` (hay que pedirla al bloque); el peor caso de tiempos (coeficientes grandes, raíces agrupadas, grados > 40); irreducibilidad con `m` de coeficientes no racionales (ahora se rehúsa) o compuestos de grado > 32; que los tiempos medidos valgan en otra máquina.

**Cambios del motor (2026-11-11, vigesimoprimera tanda): L8, fracciones parciales exactas, sin rechazos.**

Los tres rechazos de la fila L8 y lo hecho con cada uno:

| Rechazo de L8 | Hecho | Evidencia | Lo que queda |
|---|---|---|---|
| Factor de grado ≥ 3 sin raíces racionales ni cuadráticas racionales | `laplace_raices.bloque_raices`: término `raices`, la suma exacta sobre las raíces del factor, Σ_{P(r)=0} e^{rt}·Σ_j c_j(r)·t^{j−1}/(j−1)!, con los c_j en Q[r]/(P) (serie de Laurent en una raíz genérica; el factor solo tiene que ser libre de cuadrados). Comprobación propia exacta por otro camino (identidad de la traza: P^m divide a N − B_n·E). `factoriza_total` da los tres tipos de factor | la EDO que cumple la antitransformada, integrada por `mpmath.odefun` (sin raíces ni residuos): cúbica, cúbica repetida (m = 2 y 3), con polos racionales y cuadrática, tres raíces reales irracionales, grado 6 no irreducible, grados 8 y 12, y 40 denominadores sembrados de grado 3 a 6 (los que dan término `raices`; se exigen ≥ 20), a 10⁻³⁶ o mejor; el coeficiente de 1/(s³ + s + 1) contra el inverso a mano, (6r² − 9r + 4)/31; el bloque en s contra raíces y residuos de `mpmath.polyroots` | la fórmula es exacta; la **evaluación** en un t es numérica (raíces por Aberth, certificadas por discos de Smith disjuntos a 10⁻⁵⁵, y los modos guardados tienen que dar x^(k)(0⁺) = h_k exactos para todo k < grado). Grados > 12 sin probar; tiempos sin medir |
| Impropia más allá de δ sin `impulsos=True` | `impulsos=True` es el valor por defecto | el cociente a mano con una cúbica, (2s² − 1) y resto −2s² + s + 4; las pruebas de la decimosexta tanda | — |
| ω irracional (100π no es un `Fraction`) | constantes exactas en los coeficientes: `PI` (π como símbolo trascendente, fracciones racionales en π) y `raiz_cuadrada`, `raiz_n`, `raiz_real` (un irracional algebraico real, cociente K[x]/(m); varios a la vez y con π). Con ellas va todo por `inversa_por_raices` (Yun sobre el cuerpo y la suma sobre raíces; no se factoriza) | formas cerradas a mano: sen(100πt), RC con senoide de 100π, Butterworth de orden 2 con √2, polos −√2 y −√3, −∛2 y −1, −π y −√2, polo doble en −√2, s/(s² + π²)² (10⁻⁴³ o mejor); una cúbica con √2 y π contra la EDO (10⁻³⁸); identidades de la aritmética (1/(√2 + √3) = √3 − √2, (π + 1)(π − 1) = π² − 1, …) | otras trascendentes (e, ln 2) no tienen símbolo; `raiz_real` no comprueba que su polinomio sea irreducible: falla cerrado al invertir un divisor de cero o al ver un elemento exacto ≠ 0 que numéricamente vale 0 (umbral 10⁻⁴⁵, heurístico), probado en dos casos (√2 con √8; √4); la raíz es la que alcanza Newton desde `cerca`, certificada solo por el cambio de signo |

Inventario de entradas de `fracciones_parciales` tras la tanda: N/D con D ≠ 0 y coeficientes racionales o con las constantes de arriba → términos; D = 0, `float`, constantes dependientes → rechazo. Con `raices=False` o `impulsos=False`, los rechazos de antes (los piden `respuesta_general`, 4 llamadas, y `transitorio_orden_n`, que manda ese caso a su camino numérico). `resolver_laplace` da ahora `SOLVED` exacto donde daba `UNSUPPORTED` (escalera RC de tres etapas contra la exponencial de la matriz de estado a mano, 10⁻⁴⁰); con `numerico=True` sigue por el camino numérico, como antes. `cruces` (cotas, derivada y modos) acepta el término.

**Dos defectos del módulo nuevo hallados por sus pruebas y corregidos antes de cerrar** (no estaban en ninguna versión subida como terminada):

1. con dos raíces a 10⁻⁴⁰ una de otra, `evalua` devolvía −3,5·10³⁶ donde el valor es 0,13: los coeficientes (~10⁴⁰) se cancelan y a 50 cifras no queda nada. Ahora se miden las cifras de cancelación (`guarda`: el mayor |c| frente a max |x^(k)(0⁺)|), los modos se guardan y se suman con esas cifras de más, y `modos_complejos` (50 cifras) rehúsa con más de 20 de cancelación;
2. la primera comprobación de las raíces (que coincidieran a dos precisiones) **no certificaba nada**: el mismo algoritmo se equivocaba igual a 70 y a 140 cifras y Σc en t = 0 daba −2·10³⁶ en vez de 0. Sustituida por los discos de Smith y los momentos exactos.

Pruebas: `tests/test_circuits_laplace_raices.py` (40) y 5 pruebas antiguas reescritas porque esperaban los rechazos retirados (`test_circuits_ci2_laplace.py`, 2; `test_circuits_laplace_impulsos.py`, `test_circuits_laplace_l7_l8.py` y `test_circuits_laplace_numerico.py`, 1 cada una; conservan el rechazo con la opción explícita). Mutaciones: 38 inyectadas (26 en `laplace_raices.py`, 7 en `laplace.py`, 2 en `laplace_circuito.py`, 3 en `cruces.py`); a la primera pasada, 1 sobrevivía (las cifras de guarda de `evalua`: el caso casi doble probado era un par complejo, que plegado no cancela) y 2 no se aplicaron (texto mal copiado); con el caso de dos raíces reales casi dobles añadido y las dos corregidas, **38 de 38 detectadas**. Regresión local de los 90 ficheros `test_circuits*` que tocan Laplace, cruces, transitorios o gran señal (sin `slow`, `external` ni `perf`; un fichero por proceso): 2289 pasan, 0 fallos, 0 saltadas; 8 de los 90 no tienen ninguna prueba fuera de esos marcadores y no ejecutaron nada. Aparte, la matriz y la arquitectura: 24 pasan.

No probado ni afirmado: el coste con grados altos (la aritmética exacta módulo P crece con el grado y con el tamaño de los coeficientes); un `m` reducible que no llegue a disparar el fallo cerrado; que el umbral de 10⁻⁴⁵ no rehúse un elemento legítimo muy pequeño; que una raíz real y un par complejo con parte imaginaria < 10⁻⁴⁵ se distingan (se toma por real); la cota de error de `evalua` (raíces certificadas y momentos comprobados, pero no hay una cota demostrada del error en t). El circuito (`resolver_laplace`, `transitorio_orden_n`) sigue leyendo valores racionales: las constantes exactas entran por `fracciones_parciales`, no por un netlist. La UI no llama a nada de esto.

**Cambios del motor (2026-11-10, vigésima tanda): los dos rechazos que quedaban de la decimonovena (L2 y L7).**

| Rechazo | Hecho | Evidencia | Lo que sigue fuera |
|---|---|---|---|
| Mezcla de diodos a tramos con Shockley o transistores **con almacenadores** (L2) | `fasores_gran_senal._corre_mixto`: el tiro con un transitorio numérico por trozos de estado fijo, holguras vigiladas en cada paso y el cambio situado por interpolación | `tests/test_circuits_fasores_gran_senal_mixto.py` (11 en total; 4 nuevas): un circuito contra scipy (Radau y `brentq`), 2·10⁻⁵ del eficaz | numérico, error estimado; un solo circuito con oráculo; transistores, L, varios almacenadores o varios diodos a tramos sin oráculo; castañeteo (> 12 cambios en un paso) rehusado |
| Laplace a tramos con **fuentes con onda** (L7) | cada trozo por `resuelve_tramo`; régimen periódico con factor geométrico; redes sin almacenadores | `tests/test_circuits_laplace_tramos.py` (34: 33 rápidas y 1 `slow`): media onda contra `quad` (también con offset, que empieza conduciendo), pulso a mano, rectificador con filtro contra Radau | `sffm`, `am`, `pwl`, `exp` y subarmónicos sin oráculo |
| Laplace a tramos con un transitorio **bajo demanda** (L7) | `horizonte=T`: la transformada finita ∫₀^T, y `cota_cola` | finita a mano (clamp) y contra Radau (rectificador) | **la transformada entera sigue sin darse** (infinitos trozos sin periodo: no hay forma finita); sin `horizonte` se rehúsa; ningún circuito real bajo demanda probado; la cota de la cola depende de una cota de \|v\| que no se demuestra |

* Cambio en código ya probado: `_tiro` recibe `modelos` y, con ellos, cambia su `corre`; sin ellos no cambia. `resolver_laplace_a_tramos` pasa siempre por `a_tramos` (antes, sin almacenadores, por `solve_piecewise`).
* Mutaciones (cada una contra las pruebas que la apuntan): tiro mixto 7/7; Laplace con ondas y horizonte 6/6 tras añadir una prueba (mover un trozo el arranque del bloque periódico sobrevivía: en la media onda ese trozo vale 0 y en el rectificador pesa e^{−24}; la prueba con offset la detecta).
* Regresión local (no CI): los 39 ficheros de `tests/` que nombran `gran_senal`, `laplace_tramos`, `fasores`, `solve_fasorial` o `resolver_laplace_con_diodos`, más arquitectura, seguridad y la matriz, con `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"` en 3 bloques con junit: **1478 pasan, 0 fallos, 0 errores, 0 saltadas** (304 + 274 + 900). Aparte, la `slow` del ciclo límite: 1 pasa. Después se añadió una prueba (la del offset: pasa). Los cambios de esta tanda están en `fasores_gran_senal.py` y `laplace_tramos.py`; el resto de los 200 ficheros de la decimonovena no se repitió. Suite entera y CI no ejecutadas.

**Cambios del motor (2026-11-10, decimonovena tanda): lo que las tandas anteriores dejaban «sin cambiar» (L2, L6, L7, L10, L14, L15).**

Inventario de lo que la decimoctava tanda dejaba fuera, uno por uno, con lo hecho y lo que no:

| Límite pendiente | Hecho en esta tanda | Evidencia | Lo que sigue fuera |
|---|---|---|---|
| Diodos que cambian de estado en Laplace (L7) | `laplace_tramos.resolver_laplace_a_tramos`: la transformada como suma de trozos con retardo; ciclo límite con 1/(1 − e^{−sP}) | `tests/test_circuits_laplace_tramos.py` (28: 27 rápidas y 1 `slow`); V(s) a mano con uno y dos cambios (10⁻⁴²), truncada contra `quad` (10⁻⁴⁵), modos complejos a mano contra `quad` (10⁻⁴⁰), Van der Pol contra RK4 propio (2·10⁻⁶, `slow`) | (fuentes con onda y bajo demanda: ver la vigésima tanda, arriba); no es una racional (por definición); Zener y polos numéricos sin oráculo |
| t* a 28 cifras con un almacenador y diodos (L10) | conversión a 50 cifras en `transitorio._sondas` y `_a_decimal`; además, hallado al medir: el t* del camino general iba a ~10⁻³⁰ (umbral −tol, no el cero) → `cruces.Holgura._afina`; y el periodo del ciclo límite a 28 cifras | medido a mano: 8,7·10⁻²⁹ → 2·10⁻⁴⁹ (un almacenador) y 3·10⁻³¹ → 10⁻⁴⁹ (general); pruebas de t* a 10⁻⁴⁵ en el fichero de arriba | el camino de un almacenador no tiene prueba propia a 10⁻⁴⁵ (medido, no fijado); en una tangencia el cruce queda como antes |
| Rechazo en falso cerca de una resonancia de Q alto (L6) | medido (se rehusaba con Q ≥ 100) y arreglado: segunda corrida, Richardson o ventana parcial en `contrasta_numerico` | `tests/test_circuits_transitorio_resonancia.py` (10): residuos a mano (10⁻³⁸), Q = 100 a 10 000; tres respuestas malas siguen rehusándose | Q > 10⁴ no medido; si ni la ventana más corta converge, se rehúsa |
| `exp` junto a un pulso periódico en un tramo sin final (L6) | superposición en `transitorio_ondas._superpone` (sin diodos) | `tests/test_circuits_transitorio_superposicion.py` (18): EDO a mano con la fuente entera (10⁻³⁸) | con diodos sigue bajo demanda (no hay superposición); un tramo que no empieza en 0 no contrasta la suma dentro del motor |
| Recuperación de la saturación con retardo (L14) | `sintesis_opamp.transitorio_con_recuperacion` | `tests/test_circuits_opamp_recuperacion.py` (19): formas cerradas del comparador (10⁻⁴⁰) | `t_rec` es un dato; sin oráculo junto a slew, `polo2`, `rin`, `rout` o varios O |
| Mezcla de diodos a tramos con Shockley o transistores (L2) | muestreo mixto en `fasores_gran_senal` (sin almacenadores) | `tests/test_circuits_fasores_gran_senal_mixto.py` (8): W de Lambert (10⁻⁹) y ley cuadrática (10⁻⁸) | (con almacenadores: ver la vigésima tanda, arriba); BJT, JFET y Zener en la mezcla sin oráculo |
| Tablas normativas (L15) | `circuits/rebt.py` + `rebt_datos.py`, extraídos por programa del texto consolidado del BOE | `tests/test_circuits_rebt.py` (22 y 1 `external` contra el BOE del día, ejecutada a mano el 2026-11-10: pasa) | Tabla 1 de la ITC-BT-19 (imagen en el BOE), ITC-BT-06, UNE 20460-5-523, IEC, catálogos; dos filas anómalas rehusadas |
| La norma IEC 60063 misma (L14) | **nada**: la norma es de pago y no está a mano | — | E48/E96/E192 siguen contrastadas con una fuente secundaria |
| La UI no llama a los caminos nuevos | **nada** | — | ninguna de las entradas de las tandas 13 a 19 se usa desde la UI |

* Mutaciones (cada una contra las pruebas que la apuntan, no contra la suite): `rebt` 11/11; `cruces._afina` 1/1; `laplace_tramos` 7/7 (una, el signo del término conjugado, sobrevivió a las pruebas rápidas porque solo tenían polos reales: se añadió la prueba de modos complejos y cae); contraste de resonancia 4/4; superposición 3/4 (sobrevive quitar la segunda guarda de la mitad B, que solo salta si la primera no lo hace: sin caso que la alcance); recuperación 5/5; mezcla 4/5 (sobrevive quitar la firma del estado: sin ella no se localizan los cortes ni se comprueba la continuidad, y la cuadratura adaptativa converge igual en los dos circuitos probados; **la detección de un salto en la mezcla no está probada**). `transitorio._sondas` sin mutar.
* Errores propios hallados al contrastar (de las pruebas, no del motor): constantes de mpmath a nivel de módulo, que se quedaban a 15 cifras; los cortes del oráculo del MOSFET; un tiempo calculado a 28 cifras en la prueba del ciclo límite. Un defecto de diseño hallado por una prueba inyectada: la superposición se llamaba a sí misma sin fin si la mitad B conservaba una fuente periódica (ahora hay guarda).
* Pruebas anteriores cambiadas porque esperaban rechazos que ya no existen: `test_lo_que_sigue_fuera_se_rechaza` (exp con pulso), `test_rechazos` de gran señal (dos casos) y `test_muestreo_rechazos` (la mezcla).
* Regresión local (no CI): los 200 ficheros de `tests/` que nombran `acoplos`, `laplace`, `transitorio`, `fasores`, `gran_senal`, `sintesis`, `tramos`, `cruces`, `linea`, `rebt` u `opamp`, más `test_eng_security.py` y `test_architecture.py`, con `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"` en 4 bloques con junit: **4425 pruebas, 4422 pasan, 1 falla, 2 saltadas** (1278 + 1051 + 855 + 1241). El fallo era `test_el_documento_generado_esta_al_dia` (la matriz sin regenerar: se regeneró y pasa); las saltadas, `test_el_latex_compila[iec|ansi]` (no hay `pdflatex` en esta máquina). Después de los últimos cambios (solo de pruebas, de la matriz y de la huella de `rebt_datos.py`) se repitieron `test_circuits_rebt.py`, `test_circuits_laplace_tramos.py`, la matriz, arquitectura y seguridad: 82 pasan, 0 fallos. Aparte: la `slow` del ciclo límite, 1 pasa; la `external` del REBT contra el BOE, 1 pasa. **No** se ejecutaron las demás `slow` ni la suite entera (639 ficheros); CI no ejecutada.
* Sin cambiar: la norma IEC 60063, la Tabla 1 de la ITC-BT-19, (la mezcla de modelos con almacenadores y Laplace con ondas o bajo demanda: vigésima tanda), `control_ref = "T1"` a secas y el ciclo de F con Π(−β) = 1 (ambiguos o indeterminados por definición), una sola condición inicial con varios almacenadores (no se supone reposo), un GIC para los pares de ceros, la impedancia de modo común y la correlación entre O (L14), histéresis y órbitas inestables en gran señal. La UI no llama a nada de esto.

**Cambios del motor (2026-11-10, decimoctava tanda): gran señal general (L2).**

* `circuits/fasores_gran_senal.py`: `solve_gran_senal` reparte ahora en cinco caminos (`metodo`): "caracteristica" (el de la decimoséptima, sin cambios), "muestreo" (nuevo: sin almacenadores, varias fuentes y ondas periódicas, Shockley y transistores), "transitorio" (generalizado: fuentes, C, L y diodos en cualquier número; subarmónicos), "transitorio_estado" (nuevo: salidas que no son de estado) y "tiro" (nuevo: Shockley o transistores con almacenadores). `InformeGranSenal` gana `q` y `periodo_fuentes`; `frecuencia` es la fundamental 1/(q·T). Rechazos que se quitan: transistores, Shockley, varias fuentes con onda, ondas que no son `sine`, subarmónico, salida que no es de estado con almacenadores.
* Pruebas: `tests/test_circuits_fasores_gran_senal_general.py` (nuevo) y dos pruebas reescritas en `tests/test_circuits_fasores_gran_senal.py` (las que esperaban los rechazos quitados: ahora contrastan la salida que no es de estado y el subarmónico metamórfico); `test_rechazos` ajustado (sin modelo a tramos un diodo cuenta como Shockley; un pulso ya no se rehúsa, una `exp` sí).
* Defecto hallado al probar y corregido: cambio de estado en el borde de un panel sin comprobación de continuidad (arriba). Errores del oráculo corregidos (no del motor): el corte de bajada del pulso sin `td`.
* Regresión local (no CI): los 37 ficheros de `tests/` que usan `fasores`, `solve_fasorial` o `gran_senal` (los dos de gran señal incluidos), más `test_eng_security.py`, `test_architecture.py` y la matriz trazable (regenerada), `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"` en 4 bloques con junit: **1426 pasan, 0 fallos, 0 errores, 0 saltadas** (138 + 299 + 240 + 749). Aparte, los dos ficheros de gran señal enteros: 29 pasan. Mutaciones 23/25 sobre el código nuevo, cada una contra la prueba que la apunta; supervivientes: quitar los quiebres del pulso como bordes iniciales (solo eficiencia: el adaptativo parte igual) y la comparación de los dos lados de una frontera (redundante con la continuidad en el corte). Una tercera superviviente (la fase del tiro sin t_p) destapó que ninguna prueba tenía t_p ≠ 0: se añadió una metamórfica y la mutación cae; al escribirla apareció que el tiro desde reposo con la fuente en su pico no arrancaba (el DC inicial de `solve_transient` diverge): el arranque por defecto es ahora el punto de trabajo en t_p. La suite entera no se repitió; CI no ejecutada.
* Sin cambiar: diodos que cambian de estado en Laplace (por diseño), t* a 28 cifras en el camino de un almacenador con diodos, el rechazo en falso cerca de una resonancia de Q alto, la recuperación de saturación, la norma IEC 60063 misma, tablas normativas (L15). La UI no llama a los caminos nuevos.

**Cambios del motor (2026-11-10, decimoséptima tanda): gran señal en régimen permanente con diodos a tramos (L2).**

* `circuits/fasores_gran_senal.py` (nuevo): `solve_gran_senal`, `InformeGranSenal` (media, eficaz, armónicos, `distorsion` por Parseval con todos los armónicos, `evalua` de la onda y `serie` truncada) y `Armonico`. El rechazo de `fasores._multi_pequena_senal` remite a él. No cambia ningún camino existente.
* Pruebas: `tests/test_circuits_fasores_gran_senal.py` (16; el transitorio del filtro se resuelve una vez con el motor, 155 s, y lo comparten tres pruebas por un espía que comprueba los argumentos). mutaciones 32/33 sobre el módulo nuevo (23 del camino sin almacenadores contra las 13 pruebas rápidas, 10 del de almacenadores contra sus tres pruebas); la superviviente, el signo de la primitiva de sin φ·cos φ, es equivalente: solo entra en a_1, que sin almacenadores es ∮ g(u) du = 0 para cualquier característica.
* Regresión local (no CI): los 36 ficheros de `tests/` que usan `fasores`, `solve_fasorial` o `gran_senal` (el nuevo incluido), más `test_eng_security.py`, `test_architecture.py` y la matriz trazable (regenerada), `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"` en 4 bloques: **1413 pasan, 0 fallos** (145 + 651 + 310 + 307; 13 deseleccionadas por `slow`). Una primera pasada con las `slow` se paró sin terminar (límite de tiempo de la sesión): no cuenta. La suite entera no se repitió.
* Sin cambiar: Shockley y transistores en gran señal (siguen por el transitorio numérico), varias senoides o otras ondas, subarmónicos, salidas que no son de estado con almacenadores; diodos que cambian de estado en Laplace (por diseño), el rechazo en falso cerca de una resonancia de Q alto, t* a 28 cifras en el camino de un almacenador con diodos, la recuperación de saturación, la norma IEC 60063 misma, tablas normativas (L15). La UI no llama a la entrada nueva.

**Cambios del motor (2026-11-10, decimosexta tanda): impulsos de orden superior exactos (L8/L7), la corriente con |k| = 1 con ondas y diodos (L4) y tres defectos previos (L6, L10).**

* **L8/L7**: `laplace.fracciones_parciales(..., impulsos=True)` y el término `delta_n` (peso, orden); `resolver_laplace` lo usa; `cruces` y `transitorio_general._escalas` lo saltan como a la δ. Pruebas: `tests/test_circuits_laplace_impulsos.py` (15). Mutaciones 9/9.
* **L4**: `acoplos.corriente_acoplada_estado` y `CorrienteAcopladaEstado` (nuevos); los rechazos de `solve_transitorio_acoplado` y `corriente_acoplada_tramos` remiten también a la función nueva. Pruebas: `tests/test_circuits_acoplos_corriente_estado.py` (21, 2 de ellas `slow`). Mutaciones 13/13 (tras corregir una prueba que casaba el mensaje de otro rechazo).
* **Defectos previos hallados al contrastar, corregidos con su regresión en el mismo fichero**: (1) L6, rechazo en falso del transitorio con senoides cuando el polo es lento frente al periodo o el tramo dura muchos periodos (`ventana_senoidal`; 6/6 mutaciones); apareció porque la red de tres bobinas de rango 1 se rehusaba, y el nodal independiente coincidía con la respuesta analítica a 30 cifras; (2) L6, suma de fasores a 28 cifras (1/1); (3) L10, `solve_con_diodos` con estado «valores» y un almacenador (2/2).
* Regresión local (no CI): los 76 ficheros de `tests/` que usan `acoplos`, `laplace_circuito`, `resolver_laplace`, `fracciones_parciales`, `transitorio_general`/`_ondas`/`_senoidal`/`_periodico`, `solve_transitorio`, `solve_con_diodos`, `cruces`, `ModeloDiodo`, `con_limites` o `respuesta_general` (entre ellos `test_eng_security.py`, `test_architecture.py` y la matriz trazable), `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"` en 3 bloques con junit: **1805 pasan, 0 fallos, 0 errores, 0 saltadas** (794 + 482 + 529; 44 deseleccionadas por los marcadores); aparte, `tests/test_circuits_acoplos_corriente_estado.py` entero, con sus dos `slow`: **21 pasan** (42 min con la máquina cargada: 1769 s la diferencial con k < 1 y 470 s la de tres bobinas). Una pasada anterior, con el código a medias, dio 1 fallo: la matriz trazable sin regenerar (regenerada con `python tests/circuits_matriz_logica.py --write`). La suite entera no se repitió. Las mutaciones (31/31) van cada una contra la prueba que la apunta, no contra el fichero entero, y las de L8 y L4 no se repitieron tras el arreglo del contraste.
* Sin cambiar: L2 (gran señal con no lineales), diodos que cambian de estado en Laplace (por diseño), el rechazo en falso cerca de una resonancia de Q alto (no medido), los otros llamadores de `contrasta_numerico`, t* a 28 cifras en el camino de un almacenador con diodos, transistores en la corriente con |k| = 1, la recuperación de saturación, la norma IEC 60063 misma, tablas normativas (L15). La UI no llama a las entradas nuevas.

**Cambios del motor (2026-11-10, decimoquinta tanda): la corriente con |k| = 1 por tramos y el salto de flujo forzado (L4).**

* `acoplos.corriente_acoplada_tramos` y `CorrienteAcopladaTramos` (nuevos); `_con_sonda` sale de `corriente_acoplada` (sin cambio de comportamiento); el rechazo de `solve_transitorio_acoplado` remite también a la función nueva. Pruebas nuevas en `tests/test_circuits_laplace_acoplado.py`: el salto de flujo forzado a mano (4), la corriente por tramos con k = 1 a mano, la diferencial con el transitorio (`slow`) y las entradas inválidas. Mutaciones: 3/3 del término δ y 6/6 mutaciones (4 rápidas: estado no pasado, evaluado a mitad de tramo, sin tiempo local, frontera del tramo; 2 que solo ve la diferencial: signo de la tensión del C y estado de la L sin acoplar perdido) de la función nueva.
* Regresión local (no CI): los mismos 49 ficheros que en la decimocuarta tanda, `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"` en 2 bloques: **1108 pasan, 0 fallos** (506 + 602; 16 deseleccionadas por `slow`); aparte, `tests/test_circuits_laplace_acoplado.py` con las `slow`: **37 pasan** (la diferencial incluida). La suite entera no se repitió.
* Sin cambiar: L6, L2, diodos que cambian de estado en Laplace, ondas no DC y diodos en la corriente por tramos con |k| = 1, la recuperación de saturación, la norma IEC 60063 misma, tablas normativas (L15).

**Cambios del motor (2026-11-10, decimocuarta tanda): corrientes iniciales incompatibles con |k| = 1 (L4) y Zener en ruptura en Laplace (L7).**

* Sin código nuevo del motor: dos docstrings de `acoplos.py` corregidos (decían que la parte de i(0⁻) en el modo nulo «se pierde» y que faltaba un impulso; está en ker L, no lleva flujo y salta sin impulso, y el motor ya lo hacía bien). Pruebas: 4 nuevas en `tests/test_circuits_laplace_acoplado.py` (oráculo de mallas a mano con flujos incompatibles) y 2 en `tests/test_circuits_laplace_diodos.py` (Zener a mano); mutaciones 3/3 y 4/4 alcanzables (sobre copias en el scratchpad con las pruebas y el `pyproject.toml` copiados: con solo `src` copiado, el `pythonpath = ["src"]` de pytest importa el del repositorio y las mutantes «sobreviven» en falso; lo vi al sobrevivir una que quita las condiciones iniciales).
* Regresión local (no CI): los 46 ficheros de `tests/` que usan `acoplos`, `laplace_circuito`, `resolver_laplace` o `ModeloDiodo`, más `test_eng_security.py`, `test_architecture.py` y la matriz trazable (49), `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"` en 2 bloques: **1102 pasan, 0 fallos, 0 errores, 0 saltadas** (contado en la salida: con `addopts = "-q"` y otro `-q` no sale la línea de resumen). Sin las `slow`; la suite entera no se repitió. Un primer intento con `-n 4` no llegó a correr: xdist no está instalado en este contenedor.
* Sin cambiar: L6, L2, diodos que cambian de estado en Laplace, el transitorio por tramos de la corriente con |k| = 1 (exige una salida algebraica: hoy `ref` solo es un almacenador; cerrado por Laplace a tramos en la decimoquinta tanda), la recuperación de saturación, la norma IEC 60063 misma, tablas normativas (L15).

**Cambios del motor (2026-11-10, decimotercera tanda): corriente de una bobina acoplada con |k| = 1 por Laplace (L4) y deriva térmica del offset (L14).**

* `acoplos.corriente_acoplada`; `offset_opamp(..., tc_vos=, tc_ib=, tc_ios=, delta_t=)`. Pruebas: 11 nuevas en `tests/test_circuits_laplace_acoplado.py`, 2 en `tests/test_circuits_opamp_offset.py`; mutaciones 5/5 y 4/4. Corregido de paso el docstring de `sintesis_opamp`, que en la duodécima tanda quedó contradictorio (ponía la saturación con `polo2`/`rin` en «Fuera»).
* Regresión local (no CI): los 36 ficheros de `tests/` que usan `acoplos`, `sintesis_opamp`, `laplace_circuito` o `resolver_laplace`, más `test_eng_security.py`, `test_architecture.py` y la matriz trazable, `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf"` (con las `slow`) en 4 bloques con junit: **872 pasan, 2 fallan**, las dos en `test_circuits_laplace_numerico.py::test_contra_talbot_y_polyroots_de_mpmath` (`quinto` y `mixto`, Talbot a 10⁻²⁵; el fichero solo pasa, 13/13). **Causa: defecto previo de aislamiento entre pruebas**, no del motor ni de esta tanda: ese fichero fijaba `mp.dps = 40` solo al importarse y el fixture `autouse` de `test_circuits_ci2_transitorio_ondas.py` dejaba `mp.dps = 25` sin restaurar; en el mismo proceso Talbot corría a 25 cifras. Reproducido con las versiones anteriores de los dos ficheros (fallan los mismos dos casos); corregido con un fixture que fija y restaura la precisión en cada uno: los dos ficheros en ese orden, 57 pasan; el bloque que fallaba, repetido, **273 pasan, 0 fallos**. Total tras la corrección: **874 pasan, 0 fallos**. La suite entera no se repitió.
* Sin cambiar: L6, L2, diodos que cambian de estado en Laplace, el transitorio por tramos de la corriente con |k| = 1, la recuperación de saturación, la norma IEC 60063 misma, tablas normativas (L15).

**Cambios del motor (2026-11-09, duodécima tanda): diodos de estado fijo en Laplace (L7) y saturación con segundo polo y Rin (L14).**

* `laplace_circuito.resolver_laplace_con_diodos`; `con_limites(..., polo2=, rin=)`. Pruebas: `tests/test_circuits_laplace_diodos.py` (7) y 4 nuevas en `tests/test_circuits_opamp_limites.py` (una `slow`); mutaciones 6/6 y 5/5.
* Regresión local (no CI): los 27 ficheros de `tests/` que usan `laplace_circuito`, `resolver_laplace`, `tension_en_s` o la síntesis, más `test_eng_security.py`, `test_architecture.py` y la matriz trazable, `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf"` (con las `slow`) en 4 bloques con junit: **635 pasan, 0 fallos, 0 errores, 0 saltadas**. La suite entera no se repitió.
* Sin cambiar: L6, L2, diodos que cambian de estado en Laplace (por diseño: no hay una V(s)), recuperación de saturación con retardo, deriva térmica, la norma IEC 60063 misma, tablas normativas (L15).

**Cambios del motor (2026-11-09, undécima tanda): Rout con saturación y varios op-amps con límites en el tiempo (L14).**

* `con_limites(..., rout=)` (también en `dc_con_limites` y `transitorio_con_limites`). `tests/test_circuits_opamp_limites.py`: 5 pruebas nuevas (DC con Rout y carga a mano, dos O en cascada contra la forma cerrada); 4/4 mutaciones (Rout ignorada, Rout a la mitad, solo el primer O con límites, el polo pedido siempre el del primer O).
* Regresión local (no CI): los 7 ficheros de `tests/` que usan la síntesis, `test_eng_security.py`, `test_architecture.py` y la matriz trazable, `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"`: **189 pasan, 0 fallos** (la lenta del slew rate no se repitió: el código que ejercita no cambia salvo la rama de `rout`, que no usa). La suite entera no se repitió.
* Sin cambiar: L6, L2, diodos en Laplace, deriva térmica, saturación con `polo2`/`rin`, la norma IEC 60063 misma, tablas normativas (L15).

**Cambios del motor (2026-11-09, décima tanda): saturación y slew rate del op-amp (L14).**

* `sintesis_opamp.con_limites`, `dc_con_limites`, `transitorio_con_limites` (lineal a trozos con diodos ideales). `tests/test_circuits_opamp_limites.py`: 13 pruebas contra formas cerradas a mano (una, el slew rate, marcada `slow`: 384 s); 8/8 mutaciones.
* Regresión local (no CI): los 6 ficheros de `tests/` que usan la síntesis, `test_circuits_opamp_limites.py` (sin la lenta, que pasó aparte), `test_eng_security.py`, `test_architecture.py` y la matriz trazable, `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf and not slow"`: **184 pasan, 0 fallos**. La suite entera no se repitió tras esta tanda.
* Sin cambiar: L6, L2, diodos en Laplace, deriva térmica, la norma IEC 60063 misma, tablas normativas (L15).

**Cambios del motor (2026-11-09, novena tanda): series E48, E96 y E192 (L14).**

* `sintesis.SERIES_E` y `valor_e`/`normaliza` con E48, E96 y E192; `filtros.valores_serie("E192")`. Fuente de contraste: secundaria (Wikipedia), no la norma. `tests/test_circuits_sintesis_series_e.py` (las búsquedas exhaustivas y la comprobación de valores normalizados, extendidas a las tres series; 4 pruebas nuevas); 7/7 mutaciones.
* Regresión local (no CI) con el código de `8ef0235`: los 34 ficheros de `tests/` que usan `filtros` o la síntesis (incluidos los CI-9), `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf"` en 4 bloques con junit: **1009 pasan, 0 fallos, 0 errores, 0 saltadas** (37 deseleccionadas por los marcadores). La suite entera no se repitió tras esta tanda.
* Sin cambiar: L6, L2, diodos en Laplace, saturación/slew rate del op-amp, deriva térmica, la norma IEC 60063 misma, tablas normativas (L15).

**Cambios del motor (2026-11-09, octava tanda): op-amps distintos, tolerancias por op-amp y offset de DC (L14).**

* `con_opamp_real(..., por_opamp={"O2": {...}})` y `opamp={"a0": ..., "por_opamp": ...}`; tolerancias `O1:A0`, `O1:GBW`, `O1:POLO2` en `sensibilidad_tolerancias` (exacta, Möbius) y `monte_carlo_tolerancias` (independiente por O). `tests/test_circuits_sintesis_opamp.py`: 13 pruebas nuevas; 9/10 mutaciones (la superviviente, equivalente).
* Regresión local (no CI): los 5 ficheros de `tests/` que usan la síntesis, `python -m pytest -p no:cacheprovider -m "not external and not perf"`: **118 pasan, 0 fallos**; `test_eng_security.py`, `test_architecture.py` y la matriz trazable: 33 pasan; `circuits_matriz_logica.py --check`: al día. La suite entera no se repitió tras esta tanda.
* Offset de DC del op-amp: `offset_opamp` (Vos, Ib, Ios; coeficientes y peor caso exactos por linealidad; rehúsa sin camino de DC). `tests/test_circuits_opamp_offset.py` (12, a mano); 10/10 mutaciones (antes 10/11: la superviviente era una rama muerta, quitada).
* Regresión local tras el offset: los 6 ficheros de `tests/` que usan la síntesis más `test_eng_security.py`, `test_architecture.py` y la matriz trazable: **163 pasan, 0 fallos**.
* Sin cambiar: L6, L2, diodos en Laplace, saturación/slew rate del op-amp, deriva térmica, E48/E96/E192, tablas normativas.

**Cambios del motor (2026-11-09, séptima tanda): sensibilidad exacta a A0/GBW/ω₂ (L14) y λ en tríodo con acoplos (L4).**

* `sensibilidad_tolerancias(..., {"A0": t, "GBW": t, "POLO2": t}, opamp=...)`: ajuste racional exacto de grado ≤ n (n op-amps) con puntos de control; contra el seguidor y dos seguidores a mano (igualdad exacta) y el peor caso exhaustivo a 10⁻⁴⁰; 8/8 mutaciones. `tests/test_circuits_sintesis_opamp.py`.
* λ en tríodo con acoplos (MOSFET y JFET con RD) contra Radau con v_DS por `brentq`; v_o medido a 6,8·10⁻⁹ y 6,3·10⁻⁹ V; 3/3 mutaciones. `tests/test_circuits_acoplos_mosfet.py` (11 pasan, 269 s).
* **Regresión local completa (no CI)** sobre `cc64776` (antes de la prueba de tríodo y de la sensibilidad, que se pasaron aparte después), `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -m "not external and not perf"`, los 604 ficheros `tests/test_*.py` (incluidos los 10 `ci9_filtros_*`) en 4 bloques con junit más `test_circuits_ci9_filtros.py` aparte: **17260 pasan, 148 saltadas, 1 xfail, 0 fallos, 0 errores**, los cinco con código 0. Sobre el HEAD final: `test_circuits_sintesis*.py` y la matriz trazable, 107 pasan; `circuits_matriz_logica.py --check`: al día. La suite entera no se repitió sobre el HEAD final. CI no lanzado.
* Sin cambiar: L6 (resonancia), L2 (gran señal), diodos en Laplace, saturación/slew/offset del op-amp, tolerancias por op-amp, E48/E96/E192, tablas normativas.

**Cambios del motor (2026-11-09, sexta tanda): tolerancias de A0/GBW en Monte Carlo (L14) y λ ≠ 0 en el transitorio con acoplos (L4).**

* `monte_carlo_tolerancias(..., {"A0": t, "GBW": t, "POLO2": t}, opamp=...)`: contra la CDF exacta del seguidor por `mp.quad`; 6/6 mutaciones. La sensibilidad exacta a A0/GBW sigue fuera (ver L14).
* λ ≠ 0 en el transitorio del MOSFET y del JFET con acoplos contra Radau (`tests/test_circuits_acoplos_mosfet.py`, 2 pruebas, 141 s); mutaciones 3/3 (quitar el factor (1 + λ·v_DS) de la saturación del MOSFET o del JFET, y λ·1,01·v_DS: la prueba falla en los tres).
* Regresión local (no CI), sobre `027db43`: los 36 ficheros de `tests/` que usan `sintesis`, `acoplos`, `mosfet` o `jfet`, `python -m pytest -p no:cacheprovider -m "not external and not perf"` en 4 bloques: **1085 pasan, 6 saltadas, 0 fallos**. Un bloque abortó (código 134) al crear la `QApplication` de pytest-qt sin pantalla; sus 9 ficheros se repitieron uno a uno: 8 pasan tal cual y `test_circuits_ci4_lib_asistente.py` aborta igual sin pantalla y pasa (42) con `QT_QPA_PLATFORM=offscreen` (`test_circuits_ci5_traduccion_real.py` no tiene pruebas seleccionadas con esos marcadores). La suite entera no se ha repetido tras esta tanda.

**Cambios del motor (2026-11-09, quinta tanda): Laplace con bobinas acopladas (L7), segundo polo, Rin y Rout del op-amp y Monte Carlo normal truncado (L14).**

* `acoplos.resolver_laplace_acoplado`: las K entran en el circuito transformado por el equivalente por modos; contra un nodal propio en sympy con las M directas (igualdad de funciones racionales) y Talbot; 6/7 mutaciones (la superviviente es equivalente).
* `sintesis_opamp.con_opamp_real(..., polo2=, rin=, rout=)` y `aplica_opamp` (dict en `opamp=`); igualdad exacta contra el seguidor con carga y el Sallen-Key a mano; 10/10 mutaciones.
* `monte_carlo_tolerancias(..., distribucion="normal")`; contra la CDF exacta por `mp.quad`; 6/6 mutaciones.
* Sin cambiar: L6 (resonancia a menos de 10⁻⁴⁵), L2 (gran señal con diodos en fasores), diodos en Laplace, λ ≠ 0 con acoplos, saturación/slew/offset del op-amp, tablas normativas (L15), E48/E96/E192.
* Regresión local (no CI), sobre `3864fdc`: los 31 ficheros de `tests/` que usan `acoplos`, `laplace_circuito`, `resolver_laplace`, `tension_en_s` o `sintesis`, `python -m pytest -p no:cacheprovider -m "not external and not perf"` en 4 bloques con junit: **756 pruebas, 0 fallos, 0 errores, 0 saltadas**; la matriz trazable regenerada no cambia. La suite entera no se ha repetido tras esta tanda.

**Cambios del motor (2026-11-09, cuarta tanda): ondas en tiempo absoluto en los tramos numéricos (L5), JFET en tramos y con acoplos, transitorio del MOSFET con acoplos (L4), op-amps reales y Monte Carlo en la síntesis (L14).**

* `mna.transient.TransientConfig.t_origin` (por defecto 0): el integrador cuenta desde 0 y cada onda vale s(t + t_origin), también en el estado de t = 0 y en la sonda de TR; `transitorio_numerico` lo pone a t_ini de cada tramo y deja de rehusar una onda en un tramo que no empieza en 0. Pruebas: RK4 propio con la onda absoluta (10⁻⁵; la lectura relativa se separa por 10⁻²), rampa en RC con V y en R ‖ C con I partidas en dos corridas contra la forma cerrada (10⁻⁵, y > 0,5 V sin `t_origin`), primer punto = onda en t_origin. 7/8 mutaciones detectadas (sobrevive la sonda de TR).
* JFET N por tramos (saturación con V_GS = 0 y corte con −3 V, forma cerrada a 10⁻⁹) y con acoplos en DC y alterna (mallas a mano, 10⁻¹⁴).
* Transitorio del MOSFET con acoplos (`solve_transient_acoplado`) contra `mpmath.odefun`: i1 = Kp/2·v_ov(t)² exacta (medido 10⁻¹⁸ A) y v_o (medido 3·10⁻⁷ del pico), 0,2 ms, 85 s.
* Transitorio del JFET con acoplos contra `mpmath.odefun` (igual que el MOSFET; con M cambiada de signo falla).
* Sin cambiar: L6 (resonancia), L2 (gran señal con diodos en fasores).
* L14: op-amps reales (macromodelo de un polo, exacto) y Monte Carlo (estadístico, rotulado, con banda DKW/Hoeffding) en `sintesis_opamp.py` y `sintesis_tolerancias.py`; `tests/test_circuits_sintesis_opamp.py` (10) y `tests/test_circuits_sintesis_tolerancias.py` (11); 12/12 y 10/10 mutaciones detectadas (3 de las 10 tras añadir una prueba de conteos a mano).
* Regresión local (no CI): los 78 ficheros de `tests/` que usan `solve_transient`, `TransientConfig`, `transitorio` o `acoplos` (sin `test_circuits_ci9_filtros.py`, que no usa el transitorio), `pytest -m "not external and not perf"` en 4 bloques con junit: **2666 pruebas, 0 fallos, 0 errores, 1 saltada**; la matriz (`tests/circuits_matriz_logica.py --write`) no cambia y sus pruebas pasan. Después, **regresión local completa** sobre `db527ca` (`python -m pytest -p no:cacheprovider -m "not external and not perf"`, los 604 ficheros `tests/test_*.py` en 4 bloques más `test_circuits_ci9_filtros.py` aparte y, en una segunda pasada, los 10 `test_circuits_ci9_filtros_*.py` que el filtro del primer reparto dejó fuera): **17229 pasan, 148 saltadas, 1 xfail, 1 fallo, 0 errores**. El fallo fue `test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia` (los recuentos de CI-AC-25 y CI-AC-38 subían con los ficheros nuevos); se regeneró `docs/labs/CIRCUITS_MATRIX.md` y sus 10 pruebas pasan. Un bloque terminó con código 134 (`malloc_consolidate(): unaligned fastbin chunk detected`) **al cerrar el intérprete, después del resumen** (5207 pasan, 0 fallos): no se investigó la causa. CI no lanzado.

**Cambios del motor (2026-11-09, tercera tanda): devanado de T como control en todos los motores (L7), polos múltiples no racionales e impropias en el Laplace numérico (L9), transistores en el transitorio por tramos (L5), tolerancias en la síntesis (L14), criterios térmico y de cortocircuito (L15), MOSFET con acoplos (L4).**

- Cada cambio está en su fila de §3.3 con su evidencia (oráculo, mutaciones). Totales de mutaciones de la tanda: 9/9 (L7), 12/12 (L9; 3 sobrevivían en la primera pasada, se añadieron las pruebas que faltaban), 11/11 (L5), 8/8 (L14), 6/6 (L15). Las mutaciones prueban que esas pruebas notan esos cambios, no que el código sea correcto en todo su dominio.
- Defectos encontrados de paso y corregidos, con prueba: `sintesis.normaliza` ponía el valor en base con la unidad original (solo con un `Materializado` en unidades con prefijo; los de `materializa` van en base); `linea.seccion_por_caida` devolvía la sección redondeada a 28 cifras (`+x` fuera de `con_precision`).
- L5 es **numérico**: el error que se da es una estimación (paso a la mitad), no una cota; medido una vez: 1,6·10⁻⁷ estimado frente a 2,3·10⁻⁷ real. Coste medido: un tramo de 0,2 s con una L, ~13 s (dos integraciones).
- Sin cambios: la resonancia a menos de 10⁻⁴⁵ (L6) y la gran señal con diodos en fasores (L2).
- Regresión local completa (`pytest -m "not external and not perf"`, 599 de los 600 ficheros en 4 bloques; el bloque 00 se paró a 70 min, atascado en `test_circuits_ci9_filtros.py`, y se repitió en 4 sub-bloques con junit): **17171 pasan, 148 saltadas, 1 xfail, 0 fallos, 0 errores**. `test_mathlab_ui.py` aparte: 25 pasan. Los bloques 01–03 arrancaron antes de los cambios de L14, L15 y la prueba del MOSFET; los ficheros afectados (`test_circuits_sintesis_*`, `test_circuits_linea.py`, `test_circuits_acoplos_mosfet.py`, la matriz) se corrieron después: 63, 14, 4 y 10 pasan. CI no lanzado.

**Cambios del motor (2026-11-09, segunda tanda): no lineales a una ω y transistores con acoplos, claves desconocidas, series E, modelo de línea; la violación de segmento de la UI, investigada.**

- **L4 a una ω** (`acoplos.solve_rps_acoplada`): con D, Q, M o J, pequeña señal sobre el equivalente por modos (antes rehusaba el D). Contrastado: diodo y acoplo contra la malla a mano (10⁻¹⁴); BJT (Ebers-Moll) con acoplo en DC y alterna a tres ω contra un **Ebers-Moll y un MNA propios** en mpmath con la M estampada directamente (10⁻¹⁵; medido 10⁻²⁴).
- **Transistores con acoplos en el transitorio** (`acoplos.solve_transient_acoplado`, nuevo): `solve_transient` (numérico) sobre el equivalente; `corriente(bobina)` = Λ⁻ᵀ·m. Contrastado con un **RK4 propio** (Ebers-Moll a mano, Newton 2×2 por evaluación): v_o a 10⁻⁵ del pico e i_L1 a 10⁻⁶ en 0,2 ms (en 1 ms se midió 1,3·10⁻⁷). Coste: ~160 s el de 0,2 ms y 257 s el de 1 ms; la prueba lleva `slow`.
- **Claves desconocidas en una fuente** (`mna/claves_fuente.py`, nuevo): DC, no lineal, transitorio, alterna, pequeña señal, varias frecuencias y Laplace del circuito rehúsan una clave que no conocen y sugieren la parecida (`ac_magnitude` → «¿'ac_mag'?»). La lista es el esquema del Lab (`lab/serialize._VI_KEYS`) más las de frecuencia de `ac/problem` y las internas (`spice_extra`, `spice_model_name`, `rampa`, `exps`). Solo fuentes V/I.
- **Series E para la síntesis** (`sintesis.normaliza`, `valor_e`, `SERIES_E`): ver la fila L14. Contrastado contra una búsqueda exhaustiva en 31 décadas (900+ valores), la H(s) de un Sallen-Key normalizado escrita a mano (igualdad exacta) y el desvío contra mpmath en una rejilla 10 veces más fina.
- **Modelo de línea** (`circuits/linea.py`): ver la fila L15.
- **Regresión** (local, `python -m pytest -q -p no:cacheprovider -m "not external and not perf" -rfE`, los 597 ficheros `tests/test_*.py` menos `test_mathlab_ui.py` en 4 trozos, sobre `d9f30dd`): **17127 pasan, 148 saltadas, 1 xfail, 1 fallo**. El fallo, `test_circuits_acoplos.py::test_omega_no_positiva_y_elemento_fuera_de_alcance`, esperaba el rechazo antiguo del D a una ω; se cambió al comportamiento nuevo (un D sin parámetros de Shockley se rehúsa por eso) y su fichero pasa (13). `test_mathlab_ui.py` aparte: 25 pasan, sin violación de segmento esta vez. CI no lanzado.
- **Pruebas**: `test_circuits_acoplos_transistores.py` (6, una `slow`), `test_circuits_claves_fuente.py` (21), `test_circuits_sintesis_series_e.py` (7), `test_circuits_linea.py` (10).
- **Mutaciones**: acoplos 4/4 (sin la rama no lineal, f = ω/π, signo de Λ⁻ᵀ, amperímetros ignorados); claves 2/2; series E 4/4; línea 5/6. La que vive (quitar la recomprobación de la sección elegida) es equivalente: la sección calculada sale de la misma fórmula y la recomprobación no puede dispararse.
- **Resonancia (L6): no se quitó**. Solo afecta a una red sin pérdidas con f a menos de 10⁻⁴⁵ relativo de f₀ (f con ≥ 45 cifras), y hoy se rehúsa (no da un resultado falso). Quitarla pide (a) precisión variable en todo el tramo (`con_precision`/`make_context` dinámicos y ~20 sitios con 50 cifras fijas) o (b) combinar la parte forzada y la libre del polo cercano como diferencia dividida estable, e^{pt}·t·φ₁((jω − p)t) con φ₁(z) = (eᶻ − 1)/z. Queda como tarea aparte.
- **Violación de segmento de `test_mathlab_ui.py`, investigada (causa no confirmada)**. Tres volcados, siempre igual: el hilo que cae es el del worker de cálculo (`ui/workers.ServiceWorker.run` → `mathlab.contract.calcular` → `_derivar` → `verify.numeric_agreement` → `mvexpr._compilar`) y está **en «Garbage-collecting»**: el recolector cíclico de Python se disparó en ese hilo mientras el principal estaba en el bucle de eventos de Qt (`qtbot.waitUntil`). La recursión de `mvexpr._comp` es solo lo que ese hilo hacía (la expresión, `x^3+2*x`, es poco profunda). Pruebas: `test_pasos_navegables_y_reproducir` (2) y `test_exportar_grafica_a_png` (1), siempre en pasadas largas o con la máquina cargada. **No se reprodujo a voluntad**: 0 de 8 pasadas del fichero con carga, 0 de 6 forzando `gc.collect()` en el worker al empezar cada cálculo, 0 de 3 con además 3·10⁶ objetos rastreados de lastre (recolecciones largas), 0 en ~610 ciclos de un estrés que crea y destruye el panel real con 30 recolecciones por cálculo, y 0 en una reproducción mínima (widgets en ciclos recogidos desde otro hilo). En la basura cíclica recogida en el worker no apareció ningún objeto Qt. Hipótesis que encaja con los volcados y no se ha probado: una carrera entre el recorrido del recolector en el worker y objetos de PySide (shiboken 6.12.0) que el hilo principal toca dentro de Qt; el remedio habitual (recolector automático desactivado y `gc.collect()` desde un QTimer en el hilo de la GUI, como hace pyqtgraph) **no se aplicó**, porque sin reproducción no se puede comprobar que lo arregle.

**Regresión de los cuatro cambios del 2026-11-09 (L4/L5 diodos con acoplos, `td=` del PWL, L14, L2/L4 pequeña señal).**

- Orden: `python -m pytest -q -p no:cacheprovider -m "not external and not perf" -rfE <ficheros>`, local, los 594 ficheros `tests/test_*.py` menos `test_mathlab_ui.py` (593; ese, aparte, ver abajo), repartidos en 4 trozos (`split -n r/4`) a la vez, sobre `c583ed0`: **17083 pasan, 148 saltadas, 1 xfail, 1 fallo**.
- El fallo, `test_circuits_twin_t_notch_mpmath.py::test_calc_notch_sobre_una_h_activa_reconoce_el_cero_y_el_q`, era una **fuga de precisión de una prueba mía** de la ronda L6 anterior: `test_circuits_pwl_repite.py` ponía `mp.mp.dps = 25` dentro de la prueba sin restaurarlo, y `twin_t` corría después con 25 cifras. Reproducido con los dos ficheros juntos (1 fallo) y resuelto con `mp.workdps` (0 fallos), en `97d7ada`. Repetición del trozo afectado (148 ficheros, el mismo orden) sobre `97d7ada`: 5116 pasan, 46 saltadas, 1 xfail, **0 fallos**. Total con esa repetición: 17084 pasan, 148 saltadas, 1 xfail, 0 fallos (los otros tres trozos, sobre `c583ed0`, no cambian con `97d7ada`, que solo toca esa prueba).
- Antes, en una primera pasada sobre `1bee21a` (abandonada a medias porque el código siguió avanzando): 42 fallos en `test_circuits_acoplos_sin_limites.py` dentro de su trozo, que no salían con el fichero solo. Causa: fijaba `mp.mp.dps = 60` solo al importarse y otro fichero recogido después la bajaba (reproducido con `test_mathlab_oraculo_calculadoras.py`, que fija 30). Arreglado con un fixture por prueba (`c583ed0`). Siguen **14 ficheros** de `tests/` que fijan `mp.dps` solo al importarse, sin fixture: el mismo riesgo según el orden; no se tocaron (varios son de otros Labs).
- `test_mathlab_ui.py` (MathLab, UI): **violación de segmento intermitente**, en 2 de 5 ejecuciones (las dos con la máquina cargada), siempre en una recursión profunda de `mvexpr._comp` dentro de un hilo de Qt. Pasó en las otras 3, entre ellas 2 de 2 sobre `c583ed0` y 1 en `2776032`, anterior a esta ronda. Lo cambiado no toca MathLab ni la UI, pero eso no prueba que el defecto sea previo: no se investigó la causa.
- `test_e01_explainable_expansion.py::test_e01_u03_logic_analyzer_transition_panel` agotó una vez su `waitUntil` de 20 s con la máquina cargada; solo, pasa.
- CI no lanzado.

**Cambio del motor (2026-11-09, L2/L4): pequeña señal con diodos y acoplos; amplitud ambigua rehusada.**

- **Defecto corregido** (`fasores._multi_pequena_senal`): con no lineales, una fuente con frecuencia asignada y sin `ac`/`ac_mag`/`phase` daba **0 en silencio** a esa frecuencia (la pequeña señal sale de esas claves), mientras que sin no lineales la misma llamada toma el valor como amplitud. Ahora se rehúsa y se dice dónde va la amplitud; una fuente de valor 0 (p. ej. los amperímetros del equivalente por modos) vale 0 en los dos caminos y pasa.
- `acoplos.solve_rps_acoplada_multi` con un diodo ya resolvía (punto de trabajo y pequeña señal sobre el equivalente por modos); se contrasta ahora.
- **Pruebas** (`tests/test_circuits_acoplos_pequena_senal.py`, 7): malla serie con diodo y acoplo aditivo (L_eq = 5 H) y sustractivo (1 H) a 1 Hz y 0,05 Hz contra la impedancia a mano con r_d = n·V_T/I_D (mpmath, 40 cifras; a 10⁻¹⁴, el punto de trabajo es del Newton); la llamada ambigua se rehúsa (con y sin acoplo); el camino lineal sigue usando el valor (contra RL a mano a 10⁻²⁰); fuente de 0 V sin `ac` aceptada. Las pruebas existentes de fasores (`test_circuits_ci2_fasores.py`, `test_circuits_fasores_multifrecuencia.py`, `test_circuits_fasores_no_lineales.py`) siguen pasando.
- **Mutaciones**: 2, atrapadas (sin la comprobación; sin la excepción de la fuente de valor 0).
- No cubierto: `solve_rps_acoplada` a una ω con no lineales; claves desconocidas en los parámetros de una fuente (p. ej. `ac_magnitude`) se siguen ignorando sin aviso; la UI y la CI.

**Cambio del motor (2026-11-09, L14): la síntesis se materializa con valores; Q en `bode`.**

- `sintesis.materializa(h, r0)` → `Materializado(circuito, entrada, salida, etapas, exacto)`: una V de 1 V en `in` y una etapa con salida de op-amp ideal por factor (ver la fila L14). Los valores salen exactos en `Fraction` y se escriben en Decimal; si alguno no es decimal finito va a 50 cifras y `exacto = False`. `sketch_rc` describe ya las esquinas de orden ≥ 2 (n etapas) y con Q (Sallen-Key o no inversor con R + L y C).
- **Defecto corregido** (`bode.py`): `_h_compleja`, y con ella `magnitud_real` y `errores`, ignoraba Q: un par se evaluaba como dos polos reales en ω (6 dB abajo en ω0 con cualquier Q; `errores` daba por bueno Q ≈ 2 por casualidad y fallaba con Q = 0,7). Ahora el factor es `1 + s/(Q·ω) + (s/ω)²`, `orden/2` veces, y `Esquina` rehúsa Q con orden impar (el orden cuenta factores de primer orden, como en las asintóticas). En el código no había ninguna `Esquina` con Q antes de esto.
- **Pruebas** (`tests/test_circuits_sintesis_materializa.py`, 50): 40 formas sembradas (1 a 4 esquinas reales de orden 1–3 o pares con Q ∈ {1/2, 7/10, 1, 5, 10}, polos y ceros, K ∈ {−3, −1/2, 1/4, 1, 7}, integradores −2…2) con la H(s) del circuito por `laplace_circuito.tension_en_s` (MNA en s exacto, otro motor) igual a la de la forma escrita en la prueba (37 exactas; 3 con valores redondeados, a 10⁻⁴⁰ en jω); ω = 3 (valores no decimales, se dice); solo ganancia; R0 ≤ 0 rehusado; Sallen-Key con valores a mano; `magnitud_real` con Q a mano (|H(jω0)| = Q y 1/Q) y contra mpmath; `errores` con Q = 0,7; Q con orden impar rehusado; `sketch_rc` sin «CI-9». `test_circuits_ci2_bode.py` sigue pasando.
- **Mutaciones**: 8, todas atrapadas (C1/C2 del Sallen-Key cambiados, Q ignorado en `bode`, R·Q por R/Q en los ceros, signo del integrador no pasado a K, divisor al revés, R y C del cero cambiados, orden impar sin validar, `exacto` siempre verdadero).
- No cubierto: series E (CI-8), op-amps reales, sensibilidad, un GIC en vez de la L, la UI y la CI.

**Cambio del motor (2026-11-09, L6): el `td=` del PWL.**

- `mna/transient.py`: el PWL admite `"td"` (opcional, tiempo ≥ 0 finito, por defecto 0), el retardo de toda la onda de ngspice: antes del primer punto retardado vale el primer valor; con `r`, la repetición también se retrasa. Se aplica en `_validate_wave` sumando `td` a cada instante y a `r` en Decimal exacto (si la suma no fuese exacta se rehúsa) y la clave no queda en la spec, así que el evaluador, `transitorio_ondas` y `transitorio_periodico` lo heredan sin cambios y nadie lo aplica dos veces.
- **Pruebas** (`tests/test_circuits_pwl_retardo.py`, 15): el evaluador en instantes elegidos a mano (con y sin `r`); metamórfica en 9 combinaciones de `r` y `td` (retardar = desplazar los puntos a mano), 120 instantes cada una, igualdad exacta; `td` negativo, `float` e infinito se rehúsan; RC con un diente de sierra retardado y repetido, con y sin final, contra la EDO (`mpmath.odefun`) con la fuente escrita a mano, a 10⁻¹⁵.
- **Mutaciones**: 5 válidas, todas atrapadas (td ignorado, r sin mover, td doble, r movido al revés, td sin validar). Una sexta no cambiaba el comportamiento (`_WAVE_FREE` no interviene en la validación) y no se cuenta.
- No cubierto: el lector SPICE (guarda las formas como texto y no las simula), la UI, la CI.

**Cambio del motor (2026-11-09, L4/L5): diodos con bobinas acopladas en el transitorio.**

- `acoplos.solve_transitorio_acoplado` admite `modelos` (diodos a tramos): cada tramo va por `transitorio.solve_con_diodos` sobre el equivalente por modos, que es lineal (bobinas de modo y transformadores ideales); los diodos quedan como estaban. La corriente de una bobina acoplada sigue saliendo de i = Λ⁻ᵀ·m, ahora con una resolución con diodos por modo. Cada modo deja ya sus pasos en la traza (antes se descartaban y los cambios de estado no se veían).
- Defecto corregido de paso: `tramos._mapea` pedía la corriente de cada componente a la solución DC, y un T (dos corrientes) no la tiene: `KeyError: 'T9500'` con cualquier diodo junto a un transformador ideal. Ahora se copia solo la que existe.
- DC: `solve_dc_acoplada` con un diodo de Shockley ya funcionaba (las M no cuentan en DC; el diodo va por el Newton de CI-9). Se añade la prueba; el Newton para en ~10⁻¹⁶ relativo (medido 3,5·10⁻¹⁶ A en 1,84 A).
- **Pruebas** (`tests/test_circuits_acoplos_diodos.py`, 5): rectificador acoplado (primario RL, secundario con diodo ideal y carga, M = 1 H) en dos tramos (10 V y 0 V) con el cambio ON→OFF hacia t ≈ 1,0912, corriente de L1 y de L2 contra la EDO de dos estados resuelta aparte (exponencial de matriz de mpmath a 40 cifras y `findroot` en i2 = 0; no usa el equivalente por modos, ni Laplace, ni el MNA) a 10⁻²⁰; diodo al revés (siempre OFF): L1 es un RL sin acoplo a 10⁻³⁰ y L2 = 0; corriente inicial en el secundario que se apaga sola (un modo, contra la EDO); diodos sin `modelos` no se resuelven en silencio; DC con Shockley contra KVL y la ecuación del diodo. La primera lleva `@pytest.mark.slow` (≈ 330 s: el contraste con `solve_transient` a 50 cifras en cada segmento y modo).
- **Coste**: con un tramo sin final el contraste numérico llega a 20000 pasos a 50 cifras y tarda minutos (medido: 10 min 27 s en una red de 2 modos y 15 incógnitas). No se cambió el presupuesto del contraste.
- No cubierto: Q, M, J con acoplos en el transitorio; el lector SPICE con D y K a la vez (no se probó); el Zener con acoplos (va por el mismo camino, no se probó); la UI; la CI.

**Cambio del motor (2026-11-09, L6): el `r=` del PWL; la resonancia, analizada.**

- `mna/transient.py`: el PWL admite `"r"` (opcional; uno de los instantes y anterior al último, si no se rehúsa). `pwl_tiempo_base` lleva cada t tras el último punto a `[r, t_n]` con periodo `t_n − r`; el final de cada vuelta vale el último punto, como `t_n`. `transitorio_ondas` parte las repeticiones en un tramo con final; `transitorio_periodico` toma el periodo `t_n − r` desde `t_n` en uno sin final.
- **Pruebas** (`tests/test_circuits_pwl_repite.py`, 6): evaluador en instantes elegidos a mano; `r` mal puesto se rehúsa; RC con triángulo y diente de sierra (que salta en cada vuelta), con y sin final, contra la EDO (`mpmath.odefun`) trozo a trozo con la fuente escrita a mano, a 10⁻¹⁵. El tramo sin final va por el mapa de un periodo (lo dice la traza).
- **Mutaciones**: 6, todas atrapadas (fin de vuelta que vale r, periodo t_n, repeticiones sin partir, trozo sin mover su origen, periodo del plan mal, r sin validar).
- **Resonancia**: no se quitó (ver la fila L6). Se probó sacar el fasor de H(s) exacta en jω con precisión creciente: el fasor salía bien (igual que `solve_ac` a 10⁻⁴⁰ en un RLC), pero en el tanque a 10⁻⁶⁰ de la resonancia el tramo se cancela a 50 cifras y el contraste numérico lo rechaza. Se retiró el cambio.
- **Regresión**: Regresión: solo los ficheros de transitorio (`tests/test_circuits_ci2_transitorio*.py`, `test_f8l_transient.py`, `test_f7b3_transient.py`, `test_circuits_ci2_tramos.py`, el nuevo y la matriz): 178 pasan, 5 saltadas, 1 fallo (la matriz trazable, regenerada; después pasa, 10/10). La regresión completa **no** se lanzó tras este cambio (la última, de L7/L8, es anterior). CI no lanzado.

**Cambio del motor (2026-11-08, L7 y L8): cuadráticas exactas sin tope y controles que antes se rehusaban en Laplace.**

- **L8** (`laplace.py`): `factoriza_completa` separa el denominador entero: libre de cuadrados por Yun, raíces racionales como antes, y **todas** las cuadráticas racionales (repetidas o no, de raíces complejas o reales irracionales), cada una por un candidato redondeado desde las raíces numéricas **y comprobado dividiendo exacto** (un candidato falso no pasa; lo que no se separe así se rehúsa, no se aproxima). Cada bloque `q^m` sale por Taylor exacto en Q(√d) en la raíz y su conjugada: términos `t^p·e^{σt}·(kc·C + ks·S/ω)` con C, S = cos, sin o cosh, sinh y coeficientes racionales. Término nuevo `"modo"` (con `modos_complejos()`); `cruces`, `transitorio_general`, `laplace_circuito` y `respuesta_general` lo leen. `factoriza` conserva su forma antigua y rehúsa lo que no cabe en ella. Sigue fuera: un factor irreducible de grado ≥ 3 (va a L9), ω irracional.
- **L7** (`laplace_circuito.normaliza_controles`): razón 0 de un T; H/F controlada por `T1:1`/`T1:2` (amperímetro de 0 V intercalado); ciclo de F con Π(−β) ≠ 1 → 0 A en el ciclo. Se rehúsa `T1` a secas (ambiguo) y Π(−β) = 1 (indeterminado). Solo en Laplace: DC y AC no cambian.
- **Pruebas** (`tests/test_circuits_laplace_l7_l8.py`, 27): Talbot de `mpmath` en 12 denominadores sembrados a 10⁻²⁰, formas cerradas a mano, reconstrucción exacta del denominador, recombinación exacta en `s`, exponencial de matriz en la escalera RC (polos reales irracionales), dos tanques LC (cuadrática repetida y dos distintas), divisor reflejado por el T, `cruces.deriva`/`chorro`/`cota` con el término nuevo. Se cambiaron dos pruebas antiguas que esperaban los rechazos de L7 (`test_circuits_ci2_laplace_dependientes.py`).
- **Mutaciones**: 12, todas atrapadas (signo de ks, sin el 2 de la conjugada, (s − ᾱ) mal, multiplicidad ignorada, cosh por cos, t^p olvidado, modo hiperbólico con signo cambiado, Π(β) por Π(−β), amperímetro al revés, secundario por el pin 1, sin (−1)^p en `s`, derivada sin m·τ^(m−1)).
- **Regresión**: Regresión local completa (`python -m pytest -q -p no:cacheprovider -m "not external and not perf" tests/test_*.py`, 589 ficheros en 4 trozos, con el orden de raíces ascendente de un primer intento): 17017 pasan, 148 saltadas, 1 xfail, 6 fallos. Tres eran el orden de las raíces en el texto (`test_circuits_ci2_laplace_circuito.py`), corregido volviendo al orden de antes. Dos esperaban los rechazos de L7 y se cambiaron (`test_circuits_ci2_laplace_dependientes.py`). Uno era la matriz trazable, regenerada. Un trozo terminó con código 139 (violación de segmento) **al cerrar el intérprete, después del resumen y con todas sus pruebas ejecutadas**: no se investigó la causa. Segunda pasada con el código final de los 19 ficheros de Laplace, transitorio, respuesta general y la matriz: 357 pasan, 0 fallos. CI no lanzado.

**Cambio del motor (2026-11-08, L2 y L4): no lineales en fasores, fuentes sin frecuencia y acoplos sin los rechazos de antes.**

- **L2** (`fasores`): D, Q, M y J van por pequeña señal (`_pequena_senal`, sobre
  `solve_small_signal_ac`) con un segundo camino propio (la red incremental montada
  aparte y resuelta por `solve_ac`); `solve_fasorial_multi` con no lineales da un
  punto de trabajo y una pequeña señal por frecuencia. Una fuente sin frecuencia toma
  su espectro de su onda (`_espectro`: `sine`, `sffm`, `am`, `dc`). En 0 Hz,
  `resuelve_dc_completo` (antes `resolver_dc`, que rehusaba la rama colgante de un
  RC con offset). La gran señal con no lineales sigue siendo del transitorio (L10).
- **L4** (`acoplos`): PSD por LDLᵀ exacta (sin el tope de 10 bobinas); el
  equivalente exacto por modos (`equivalente_acoplado`) lleva a dependientes, op-amp
  ideal y T en alterna, a varias frecuencias, a DC y al transitorio (con lo que la
  «K» de las filas L5/L7 tiene camino: `solve_transitorio_acoplado`). Defecto
  corregido: el camino directo montaba los coeficientes a 28 cifras y rechazaba en
  falso (M = 1/3).
- Evidencia: `tests/test_circuits_acoplos_sin_limites.py` y
  `tests/test_circuits_fasores_no_lineales.py` (oráculos en la fila de cada límite);
  `test_circuits_ci2_fasores.py`: la prueba del rechazo del diodo pasa a la del
  diodo sin modelo. Mutaciones: 11 mutaciones, todas atrapadas (PSD sin el pivote nulo, PSD que tolera un pivote negativo, m = Λ·i en vez de Λᵀ·i, razón de los T alterada, control_ref sin traducir, Λ⁻ᵀ por filas, coeficientes otra vez a 28 cifras, G del jacobiano al revés, seno tomado por coseno, las demás fuentes conservan su `ac`, SFFM sin su continua).
- Regresión local completa (`python -m pytest -q -p no:cacheprovider -m "not external and not perf" tests/test_*.py`, 588 ficheros en 4 trozos): 16998 pasan, 148 saltadas, 1 xfail, 1 fallo: `test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia` (el recuento de pruebas de `CI-AC-32` pasó de +4 a +5 con el fichero nuevo); se regeneró `docs/labs/CIRCUITS_MATRIX.md` con `python tests/circuits_matriz_logica.py --write` y esa puerta pasa (10/10). CI no lanzado.
- No cubierto: no lineales con acoplos; gran señal con no lineales en fasores; la UI
  (no llama a las entradas nuevas); el coste para N grande; la CI.

**Límites que ya no lo son por tamaño.** Los «2 almacenadores», «2 `K` sobre
una bobina» y «8 incógnitas en el MNA simbólico» de las versiones anteriores
eran cotas fijas que se citaban por el ejemplo con el que aparecieron. Hasta el 2026-11-08:
el orden ≥ 2 va por L7–L9 (y, desde el 2026-11-07, el transitorio por tramos de L5 también), con N incógnitas ≤ 24 (antes 8) y grado ≤ 24 (en la práctica ≤ 20 por la vía numérica en redes mal condicionadas); los acoplos
múltiples van por L4, con N bobinas; y el MNA simbólico llega a 12. **Desde el
2026-11-08 ya no queda ninguna cota fija de tamaño** en L7 (24 incógnitas y 24
almacenadores), L9 (grado 24), L11 y L12 (12 símbolos o incógnitas), ni en el
transitorio (razón de periodos 10⁴, 5000 periodos con diodos, 20000 muestras por
segmento). Los 2400 pasos del contraste del senoidal de un almacenador
(`_PASOS_MAX`) se quedan: son un presupuesto de verificación (cuánto de la fórmula
exacta se contrasta, unos 3 periodos), no un tope de lo que se resuelve; con paso
adaptativo el fichero de pruebas pasaba de 1,5 a más de 13 min. Quedan **guardas
que no son de tamaño**: la de Zeno (desde el 2026-11-08, un estado de los diodos que
se repite sin que avance t; antes, 50 cambios), la de convergencia del cierre
periódico (el cambio deja de bajar en q periodos para todo q ≤ n/4), las iteraciones de Aberth por precisión y la
cota de cifras de Mahler (lo que no pase con ellas se rehúsa, no se aproxima).
Sin tope ≠ rápido ni verificado para N grande: solo están medidos los casos de
las pruebas. L10 ya no tiene tope de diodos desde el 2026-11-07; por encima
de 8 / 256 la unicidad solo se decide con `exhaustivo=True` (coste exponencial).

**Lo que esta tabla no prueba:** que la lista sea exhaustiva (salió de leer
constantes y `raise` de los módulos citados; puede haber rechazos implícitos
en otros caminos); que las cotas «sin tope» funcionen para N grande; ni ningún
tiempo salvo la medición única de L12. No se ejecutó ninguna prueba nueva para
escribirla.

CI-1 (a): `tests/test_circuits_ci1.py` y las de auditoría pasan (§6). Cambio
en esta rama: `resolver_dc`, ante una matriz singular o incompatible, añade al
error la causa en lenguaje de circuito que da el DRC (§4.2), sin cambiar la
clase de la excepción (prueba en `test_circuits_ci4_drc_electrico.py`).

## 4. CI-4 — editor y biblioteca (§7)

### 4.1 Hallazgo de la auditoría

`GATE-CIRCUITS-LAB-CI4-13.md` dice «no queda ningún punto declarado del editor
por cerrar». Es cierto de los límites **que se habían declarado**, pero el
inventario contra §7 completo encuentra huecos que nunca se declararon (§4.3).

### 4.2 Hecho en esta rama

| Ítem de §7 | Implementación | Pruebas | Evidencia independiente |
|---|---|---|---|
| §7.8 DRC: flotante, corte de corriente, lazo de fuentes y bobinas, dos salidas, op-amp sin realimentación, valores imposibles, modelo incompleto, AC sin análisis | `circuits/drc_electrico.py`, llamado desde `editor.drc` (y del DRC en vivo de la UI) | `test_circuits_ci4_drc_electrico.py` (22) | **contraste diferencial con el MNA exacto** en 600 circuitos sembrados de R, C, L, V, I: error estructural del DRC **si y solo si** el MNA no resuelve (C como 0 A, L como 0 V); 7 mutaciones, todas detectadas (una sobrevivió y motivó una prueba nueva) |
| §7.8 «traducir LinAlgError a lenguaje de circuito» | `resolver_dc` añade la causa del DRC al error | idem | — |
| §7.11 / §17.6 teclado: `F` refleja, `V` valores, flechas mueven (un paso de deshacer), `Intro` edita, `Ctrl+0/+/-`, `/` paleta, `Ctrl+F` buscar, `F5` calcular | `ui/schematic.py`, `ui/circuits.py` | `test_circuits_ci4_cierre_ui.py` | UI con `pytest-qt` sin pantalla, no con una persona |
| §7.2 «Ayudas»: paleta de órdenes con autocompletado, búsqueda por referencia/tipo/red/**magnitud**, árbol de la jerarquía | `circuits/editor_ayudas.py`; árbol en «Salidas…» | idem | la búsqueda compara la magnitud exacta (`4k7` = 4700 Ω) |
| §7.2 «Salida»: LaTeX `circuitikz`, esquema a SVG/PNG | `application/circuitikz.py`; `SchematicView.exporta_imagen` | idem | el LaTeX **compila con `pdflatex`** (TeX Live 2023, circuitikz) en IEC y ANSI; el SVG es XML válido; el PNG tiene cabecera PNG |

### 4.3 Lo que queda de §7 (por eso CI-4 no se cierra)

| Ítem | Estado | Motivo / qué haría falta |
|---|---|---|
| §7.3 biblioteca de componentes (`circuit-library/1`, piezas con nombre: 2N3904, 741, …, con procedencia) | **no hecho** | la regla de §7.3 prohíbe inventar parámetros de hoja de datos; no hay hojas verificadas en el repositorio |
| §7.2 «Parámetros»: `.param` globales y por instancia en el editor, expresiones `{Rf/Ri}` | **no hecho** | el evaluador seguro ya existe (`spice_expr`, CI-5); falta guardarlos en el circuito y en `circuits/1` |
| §7.2 «Jerarquía»: biblioteca de bloques **de serie** (etapa EC, par diferencial, espejo, Sallen-Key) | **no hecho** | la biblioteca de bloques del proyecto existe; faltan los bloques de serie |
| §7.2 deshacer/rehacer | `LIMITE_HISTORIAL = 200` (decisión del usuario 2026-10-31; §7.2 corregido) | `test_circuits_ci4_historial.py` (9: tope 200, rehacer vuelve exacto tras 1/2/37/200 pasos, deshacer otra vez tras rehacer, rama descartada, Ctrl+Z/Ctrl+Y/Ctrl+Mayús+Z en el panel); 4 mutaciones detectadas |
| §7.9 informe en PDF/DOCX | parcial: Markdown, HTML y LaTeX sí | reutilizar `documents/` |
| §7.12 rendimiento: 2 000 elementos a 60 fps, 5 000 a ≥ 30 fps | **no cumplido en la medida hecha** (§4.4) | — |
| §7.8 «dispositivo fuera de límites tras el OP» | no hecho | necesita los límites (Vmax, Imax, Pmax) de §7.3 |
| §7.8 «τ ≪ paso» | de CI-6 | necesita el paso del transitorio |
| §7.2 «Elementos»: potenciómetro, NTC/PTC, LDR, fusible, cristal, S/W, B, IGBT, tiristor, UJT, línea, sondas, puertos | de otras fases | el editor no coloca lo que ningún motor resuelve (CI-6, CI-9, CI-11) |
| §7.2 «Ejemplos» (galería) | de CI-13 | §15 |
| §7.10 importar desde imagen | excluido | D14: posterior a CI-0..CI-16 |
| §7.12 autoguardado | de CI-15 | §18 |

### 4.4 Medida de rendimiento (§7.12)

`SchematicView.grab()` sin pantalla, 1400×900, rejilla de resistencias,
mediana de 5 repeticiones, **con la máquina cargada** (la suite completa
corría a la vez con 8 procesos en 4 núcleos):

| Piezas | Todo a la vista | Con zoom (recorte activo) |
|---|---|---|
| 2 000 | ~194 ms (≈ 5 fps) | ~38 ms (≈ 26 fps) |
| 5 000 | ~416 ms | ~73 ms |

Es una medida en estas condiciones, no un perfil: el pintado sin pantalla no es
el de una tarjeta gráfica y la carga lo infla. Aun así, el pintado de todo el
circuito queda lejos de 60 fps.

Repetida con la máquina casi libre (carga media ≈ 1 de 4 núcleos: una sola
prueba corría a la vez), mismo guion, mediana de 5:

| Piezas | Todo a la vista | Con zoom ×8 (recorte activo) |
|---|---|---|
| 2 000 | 221 ms (≈ 4,5 fps) | 21 ms (≈ 48 fps) |
| 5 000 | 371 ms | 53 ms |

Conclusión acotada: con zoom el recorte funciona y el coste baja un orden de
magnitud, pero **ni con zoom se llega a 60 fps a 2 000 piezas** en esta
máquina sin pantalla; el objetivo de §7.12 no está cumplido.

## 5. CI-5 — netlist y SPICE

### 5.1 Defectos encontrados contra B.6 y corregidos

| # | Defecto (antes) | Arreglo | Pruebas |
|---|---|---|---|
| S1 | `.param` y `{expr}` no se sustituían: la pieza quedaba fuera («valor malo») | `circuits/spice_expr.py`: analizador propio sin `eval`, lista blanca (`sqrt abs exp ln log log10 min max pow pwr`, `pi`), resolución en cualquier orden, ciclos detectados | `test_circuits_ci5_cierre.py` |
| S2 | `TC=` / `IC=` se perdían **sin aviso** | se guardan, se avisan («no simulado») y se reexportan | idem |
| S3 | `X` dentro de un `.subckt` y `.subckt` declarado tras usarse fallaban | dos pasadas; expansión recursiva con nudos `X1_X2_n`, ciclos y tope de 16 niveles (§7.14) | idem |
| S4 | las líneas de un bloque `.control` se leían como elementos | el bloque se descarta entero, con motivo | idem |
| S5 | `GND` pasaba sin aviso y se exportaba tal cual | `GND` → `0` con aviso (ngspice 42 trata `gnd` como tierra: comprobado); la tierra se exporta siempre como `0` | idem |
| S6 | `M` (mili) sin aviso (§7.5, §7.6.4); sin tope de tamaño | aviso donde es sospechosa; tope de 20 MB (§19.2) | idem |
| S7 | `K` se rechazaba (B.6 lo incluye) | equivalente exacto: fuga `(1−k²)L1`, magnetizante `k²L1` y `T` ideal con `n = √(L2/L1)/k`; se reexporta como `L1`, `L2`, `K` | igualdad con las dos ecuaciones de las bobinas acopladas resueltas a mano (4 valores de k, incluido negativo y 1) |
| S8 | `AC mag fase` se guardaba como `"1 0"`, formato que el motor de pequeña señal no lee | claves `ac_mag` y `ac_phase` | idem |
| S9 | un `D`/`Q`/`M`/`J` importado con `.MODEL` salía `INVALID` (parámetros SPICE mezclados) o sin parámetros (`VT` nunca está en un `.MODEL` real) | `circuits/spice_modelos.py`: valores por defecto de ngspice, `Vt = kT/q` a 27 °C, `AREA`, `Kp = KP·W/L`, `Idss = BETA·VTO²`, parásitas `RS/RB/RC/RE/RD` como R en serie que no se duplican al exportar; avisos de lo que cambia el DC y no se modela; rechazo con motivo de lo que el motor no admite (MOS de vaciamiento, `LEVEL≠1`, KP derivado de U0·Cox) | `test_circuits_ci5_cierre.py`, `_ngspice.py` |
| S10 | la UI de importar solo enseñaba recuentos («N líneas ignoradas»), no el porqué que pide B.6 | `InformeSpice.detalle()` en el aviso; el netlist exportado lleva `* AVISO:` de lo que no reproduce (op-amp ideal, `T` suelto) | `test_circuits_spice_ui.py` (2 nuevas) |
| S11 | trampas de §7.6.4 sin decir | avisos de `.tran` sin `TMAX`, `UIC`, puntos por década/octava; `.ic`/`.nodeset` explicados | `test_circuits_ci5_cierre.py` |

`test_circuits_spice.py::test_k_sin_soporte_con_motivo` fijaba la limitación
antigua de `K`; pasa a `test_k_se_trae_como_equivalente_con_motivo`. No es una
prueba F8.

### 5.2 Contraste con ngspice real (`external`)

`tests/test_circuits_ci5_cierre_ngspice.py` (14), ngspice 42 de Debian: ngspice
lee el netlist **original** con su propio analizador y el laboratorio lo importa
y lo resuelve con sus motores.

* `.param` + subcircuitos anidados + `gnd`: tensiones DC a < 1e-9 V.
* `K` en AC (k = 0,9; 0,3; −0,6): fasores a 1e-9 relativo.
* Lo exportado por el laboratorio, simulado por ngspice, da lo mismo que el
  original (DC y AC con `K`).
* Siete `.MODEL` (diodo con RS y AREA, diodo por defecto, BJT EC con RB/RE/RC,
  PNP, NMOS con W/L, PMOS con efecto cuerpo, JFET N): con las tolerancias de
  serie de ngspice (RELTOL = 1e-3) el BJT difería hasta 4·10⁻⁴ V; con
  `reltol=1e-9 vntol=1e-12 abstol=1e-18` todo queda por debajo de 10⁻⁶ V y la
  prueba exige 10⁻⁵ V. Cinco mutaciones del mapeo (TNOM, W/L, BETA·VTO, RS/AREA,
  IS·AREA): todas detectadas.

Siete mutaciones del analizador (n·k, fuga, GND, `.param`, nudos de hijos,
ciclos, fase AC): todas detectadas.

### 5.3 Lo que queda de CI-5

| Ítem | Estado |
|---|---|
| Oráculo real `CCE\PSPICE\Circuito 2.cir/.out` | **hecho (2026-10-31)**: el usuario aportó los ficheros; están en `tests/fixtures/cce_pspice/` con procedencia y SHA-256. La prueba lee los valores esperados de la `.out` de PSpice Lite (8 nudos a < 1e-7 V; corrientes de V1, VHELP, G1, H1 y tensión de H1 a media unidad de la última cifra impresa), contrasta la tabla de Tellegen del informe del usuario (`PSPICE.pdf` p. 1, 12 elementos: V, I y P absorbida; ΣP = 0) y ngspice da lo mismo que PSpice (< 1e-7 V, `external`). Tres mutaciones del netlist (ganancia de H1, sentido del control de G1, sentido de I1) detectadas. Es **un** circuito real de CCE: no cumple por sí solo el criterio (b) de CI-1/CI-2 |
| §7.6.3 variantes `ltspice`/`pspice` con tabla de traducción y `.subckt` | **hecho** (§5.4); contrastado solo con ngspice en modo compatible, **no** con LTspice ni PSpice |
| §7.6.3 `.param` en la exportación | **no hecho**: la importación evalúa las expresiones y el modelo canónico guarda números; el netlist exportado es el mismo circuito pero sin la expresión. Guardarla exige ampliar B.1 |
| §7.6.2 fuera de B.6: `.func`, `B`, `S`/`W`, `T`/`O` (líneas), `PARAMS:` de subcircuito, `.lib`/`.include` del proyecto | fuera del subconjunto declarado (B.6); se rechazan con motivo |
| Touchstone (B.7) | de CI-15/CI-10 (§21.2) |

### 5.4 §7.6.3 exportación (añadido el 2026-10-31, tras la auditoría)

* `spice.VARIANTES = ("ngspice", "ltspice", "pspice")` y `spice.TRADUCCION`
  (tabla de traducción: tema, ngspice, LTspice, PSpice, qué hace el
  exportador). Solo recoge lo que el exportador emite. Reglas: W/L del
  MOSFET explícitos fuera de ngspice; LAMBDA/GAMMA nulos omitidos fuera de
  ngspice; avisos de `.MODEL` importados y extras de R/C/L copiados tal cual;
  aviso de nudo con una conexión (PSpice) y de nudo sin camino DC (las tres).
  Las variantes llevan en la cabecera que no están contrastadas.
* `genera_spice_jerarquico(circuito, biblioteca, variante)`: los bloques del
  editor salen como `.subckt` (antes se aplanaban), con los pines en el orden
  de la interfaz, la tierra global y los `.MODEL` generados con el nombre de
  la hoja (`M_ETAPA_D1`). «Salidas…» y la exportación lo usan.
* UI: «Exportar…» de la pestaña SPICE pregunta el simulador de destino.
* Pruebas: `test_circuits_ci5_variantes.py` (55: reglas, ida y vuelta de
  cada variante con 5 dispositivos importados y dibujados, jerarquía de dos
  niveles, UI) y `test_circuits_ci5_variantes_ngspice.py` (24, `external`:
  cada variante en ngspice con `ngbehavior=lt`/`ps` frente al original y
  frente al motor; jerarquía en las tres). Mutaciones: 7 (W/L, nulos, aviso
  PSpice, signo VTO del JFET, LAMBDA no nula, orden de pines del `.subckt`,
  prefijo de modelo): todas detectadas.
* **Límite**: la regla de W/L no la distingue el oráculo (ngspice usa 100 µm
  en todos sus modos); la detecta solo la prueba de texto. Que LTspice y
  PSpice reales acepten estos netlists **no está probado**.

## 6. Comprobaciones ejecutadas

Local, Linux, Python 3.13.18, `requirements-lock.txt` + `requirements-dev.txt`
+ `pytest-xdist`, ngspice 42 (Debian), TeX Live 2023 con circuitikz. **No es CI.**

| Comando | Resultado |
|---|---|
| Línea base en `main` limpio con `-n 8` (xdist) | **no terminó**: dos veces se quedó parada hacia el 95 % (los trabajadores desaparecen sin error ni OOM; causa no encontrada). No hay línea base completa de `main`. |
| Esta rama: `QT_QPA_PLATFORM=offscreen python -m pytest -m "not external" -q -p no:cacheprovider -o addopts="" -rfE <trozo>` en 4 trozos por fichero, sin xdist | 15 716 pasan, 35 omitidas, 1 xfail, **3 fallan**: (1) `test_ux_dialogs::test_every_form_the_app_opens_has_copy` — el formulario «Buscar» nuevo no tenía texto en `FORM_COPY`: **arreglado**; (2) `test_circuit_outputs_ui::test_el_dialogo_muestra_las_salidas` — esperaba 4 salidas y ahora hay 6 (árbol, circuitikz): **prueba actualizada**; las dos pasan después (`14 passed`). (3) `test_circuits_ci9_53_gp::test_mutaciones_gp_las_ve_ngspice[sin TF·ic en la carga]` — **falla igual en `main` limpio** (51f8602): la línea mutada cambió con XTF y la mutación ya no la encuentra. Es de CI-9, fuera del alcance de este gate; no se toca. |
| Tras los arreglos: la suite completa no se volvió a pasar | solo los dos ficheros afectados y las pruebas nuevas (abajo) |
| `python -m pytest -m external tests/test_circuits_ci5_cierre_ngspice.py` | 14 pasan |
| pruebas nuevas: `test_circuits_ci0_cierre.py` (9), `_ci4_drc_electrico.py` (22), `_ci4_cierre_ui.py` (23), `_ci5_cierre.py` (62), `_ci5_cierre_ngspice.py` (14), 2 nuevas en `_spice_ui.py` | 130 + 2 |
| `python tests/circuits_matriz_logica.py --write` y `test_circuits_matriz_trazable.py` | matriz regenerada (indicio de oráculo por nombre: 78 → 80); 10 pasan |
| `git diff main -- tests/test_f8*` | vacío: ninguna prueba F8 cambió |

## 7. Decisiones que quedan para el usuario

1. ~~Deshacer ilimitado~~ — **decidido** (2026-10-31): 200 pasos con rehacer; §7.2 corregido.
2. **Exámenes reales** para (b) de CI-1, CI-2 (y CI-9): traer enunciados y
   soluciones oficiales al repositorio, o aceptar el cierre sin (b).
   **En parte decidido** (2026-11-01): el usuario acepta como prueba los
   problemas resueltos de Mujal-Marín, Altet y Boix-Rull. CI-1 cumple (b) con
   Mujal-Marín cap. 1–6 (§3.2). CI-2 cumple (b) con Mujal-Marín cap. 7–15
   (234 de 239 con prueba, recuento revisado el 2026-11-07, §3.2). Altet: los 5 trabajos con evidencia
   (4 contra solución impresa, ngspice y motor; el 5 sin solución impresa).
   Boix-Rull: 92 problemas, 91 probados y 1 fuera
   (`docs/labs/CIRCUITS_BOIX_RULL_INVENTARIO.md`). Detalle en
   `docs/labs/CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md` §1.
3. **Biblioteca de piezas con nombre** (§7.3): de qué hojas de datos salen los
   parámetros (regla de procedencia).
4. **Presupuesto de la CI** (añadido el 2026-11-11, vigesimoséptima tanda): el job
   `test` corre `slow` y `perf` (`-m "not external"`) con un tope de 60 min, y las
   `perf` de L7 en `tests/test_circuits_laplace_tramos_ondas.py` (el subarmónico
   verdadero, 3474 s; el SFFM lento sobre el clamp con C, 2236 s; la deriva del ciclo
   límite, 1029 s) lo superan, igual que las cuatro `perf` anteriores de
   `test_circuits_ci2_diodos_sin_limites.py` (7397 s medidos en esta máquina).
   Opciones: subir el tope, sacar `perf` del job por defecto (los documentos de
   pruebas dicen que `perf` se corre aparte con `pytest -m perf`), o quitar esas dos
   pruebas. No se ha tocado la CI.

## 8. Lo que este gate no prueba

- CI de GitHub (Windows incluido): no ejecutado.
- La UI se ha probado sin pantalla; nadie la ha usado.
- El contraste con ngspice cubre los netlists nombrados, no todo SPICE.
- El contraste diferencial del DRC cubre R, C, L, V, I; las reglas de fuentes
  dependientes, transformador, op-amp y bloques solo tienen casos con nombre.
- El dibujo `circuitikz` compila, pero su trazado no se ha revisado más allá
  de una figura (cables ortogonales directos, ver el módulo).

## 9. Nota de estado posterior (2026-12-16)

Este gate es el veredicto histórico del 2026-10-31 y no se reescribe. Después: CI-4 cerró con desviaciones el 2026-12-07 (`GATE-CIRCUITS-LAB-CI4-CIERRE.md`; §7.12 en pantalla real y CI de GitHub como desviaciones), el `.param` reexportado se hizo el 2026-11-03 y CI-5 quedó cerrada; CI-6 cerró con desviaciones el 2026-12-14 (`GATE-CIRCUITS-LAB-CI6-CIERRE-2.md`, sin CI de GitHub, con adendas del 14–15 de diciembre) y CI-7 cerró con desviaciones el 2026-12-07 (`GATE-CIRCUITS-LAB-CI7-CIERRE.md`). El estado vigente por fase está en `CIRCUITS_LAB.md` §21.2.2 y por familia en `COVERAGE_CATALOG.md` §4.
