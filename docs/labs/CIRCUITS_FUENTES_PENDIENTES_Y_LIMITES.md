# Circuitos: fuentes de oráculos pendientes y límites del motor

Fecha: 2026-11-01 · Gate: `docs/gates/GATE-CIRCUITS-LAB-CI0-CI5-CIERRE.md` §3.

Este documento sirve para retomar el trabajo más adelante. Dice de dónde
descargar las dos obras que el usuario aceptó como prueba para el criterio (b)
y que no se han incorporado. También reúne los límites del motor que
aparecieron al contrastarlo con problemas resueltos. Los PDF no se suben al
repositorio: se citan por su SHA-256.

## 1. Altet y Boix-Rull: de dónde sacarlos

Todas las URL son de UPCommons (repositorio abierto de la UPC). Se
descargaron sin usuario el 2026-11-01. El cliente HTTP debe seguir
redirecciones (`curl -sSL`). En la misma búsqueda, los exámenes con solución
de UPCommons y Aprèn devolvieron HTTP 401 (piden usuario UPC).

### 1.1 Altet, *Exercicis d'anàlisi de circuits* (ETSETB, 2011)

- Autor: Josep Altet Sanahujes. Ficha: `https://upcommons.upc.edu/entities/publication/b6e286d7-9949-46b6-8fe2-484fe5f54501`
- Metadatos y lista de ficheros por la API:
  `https://upcommons.upc.edu/server/api/core/items/b6e286d7-9949-46b6-8fe2-484fe5f54501?embed=bundles/bitstreams`.
  El paquete `ORIGINAL` es el que contiene los ficheros.
- **Enunciados** (PDF de 4 páginas, solo enunciados):
  `https://upcommons.upc.edu/server/api/core/bitstreams/0fe2aa66-0be6-4485-adde-ca2fdf83ab86/content`.
  - Nombre: `treballs_estudiants_fonaments_electronica-4316.pdf`.
  - SHA-256: `94d5bfadb439abc822a8a6c11f6f69d9517c430056d8db893971c69ba46b4813`.
- **Soluciones**: cuatro RAR con los trabajos resueltos.

  | fichero | bytes | URL |
  |---|---|---|
  | `treball_1-4293.rar` | 10 074 016 | `https://upcommons.upc.edu/server/api/core/bitstreams/55c09c3a-3509-45e7-9cf4-fc45cf8d1b97/content` |
  | `treball_estudiants_2-4293.rar` | 10 558 116 | `https://upcommons.upc.edu/server/api/core/bitstreams/05b4f6bd-b736-4c9c-8d97-70a016dc465a/content` |
  | `treball_estudiants_3-4293.rar` | 15 052 056 | `https://upcommons.upc.edu/server/api/core/bitstreams/4c734e0b-94c0-4543-813c-fed91b7d6eb7/content` |
  | `treball_estudiants_4-4293.rar` | 12 770 513 | `https://upcommons.upc.edu/server/api/core/bitstreams/31a9c5d6-dabc-42a9-9d56-1ca0285f10a2/content` |

  - Los RAR no tienen hash registrado: no se descargaron enteros.
  - Hay una ficha hermana, «Exercicis d'anàlisi de circuits, concebuts per a
    ser emprats en l'assignatura de Fonaments» (2011-12), con el id
    `d13bfcbc-f09f-4681-9e45-09fcdb7cff01`.
- **Estado (2026-11-01, actualizado):** Treball 1–4 incorporados en
  `tests/test_circuits_altet.py` (11 pruebas pasan en local; 9 de 9 mutaciones
  de datos detectadas). Treball 5 (Zener) **fuera**: su solución no está en los
  RAR, solo en un enlace externo (iWork).
- **Hashes verificados** (los cuatro RAR, descargados el 2026-11-01; el PDF de
  enunciados coincide con el SHA-256 de arriba):
  `treball_1-4293.rar` `162f1bd18378fdb14ee71f54795337d75141af82d2825fa7f5c3d9365495761a`,
  `treball_estudiants_2-4293.rar` `c69bd5403564f917bdedd09ec021249177d18ab88d2ee740a5dc16e3f3674312`,
  `treball_estudiants_3-4293.rar` `9376f01ba40c337cba618423c110921d9d1715f81880f2b1b11ff488e545d1fe`,
  `treball_estudiants_4-4293.rar` `decef86292f026ffcc18facbf4c355ca6ccc6dcf0c2230777ae8b0a26b351ecf`.
- **Contenido real de los RAR:** presentaciones Prezi (Flash) con un PDF de
  imágenes cada una. Se extrajeron con `unar` y no se ejecutó nada; se leyó el
  texto de `content.xml` y se miraron las imágenes.
- **Hallazgos:**
  - Treball 2 e): la tabla impresa da Vc(44 ms) = 5,71 V; con su propia fórmula
    es 5,4715 V. El resto de la tabla sigue su fórmula (truncada), que usa
    Vc(t1) = 8 V en vez del valor exacto 7,946 V (diferencia < 10 mV).
  - Treball 2 f): la tabla es una copia de las filas de e) con otros tiempos:
    cinco de sus ocho filas no cuadran con su fórmula. Valores exactos en
    `DISCREPANCIAS["2f"]` de la prueba.
  - Las tablas llevan «Temps (µs)» pero son milisegundos.
  - Treball 1, 3 y 4: las cifras impresas coinciden con el motor.
- **Lecturas de figura sin verificación independiente:** polaridades de VA y VB
  (Treball 1) y sentido de la dependiente (Treball 3). Se eligió la lectura que
  reproduce las cifras impresas, y se dice en `LECTURAS`. Para el Treball 1 la
  lectura reproduce además la fórmula general de los estudiantes con valores
  distintos.
- **Advertencia (matizada):** son trabajos de estudiantes. El PDF de enunciados
  dice «Revisió de les solucions: Josep Altet» y las diapositivas «Supervisió:
  Josep Altet». Es lo que los ficheros afirman; no se ha verificado por otra
  vía. Aun así, dos tablas impresas tienen errores (arriba).
- **Pasos originales (histórico; el 1–3 ya se hicieron):**
  1. Instalar un extractor de RAR, por ejemplo `unar` o `7z` con soporte
     RAR.
  2. Descargar los cuatro RAR en un directorio vacío y propio. Son datos no
     fiables: no ejecutar nada de su interior.
  3. Registrar el SHA-256 de cada fichero.
  4. Comprobar que las soluciones son las de los ejercicios del PDF de
     enunciados.
  5. Transcribir siguiendo el mismo patrón que
     `tests/test_circuits_mujal_marin_c{c,a}.py`: inventario fijado por
     prueba, `FUERA` con motivo, `DISCREPANCIAS` con el valor exacto.
- **Advertencia:** son *trabajos de estudiantes*, como dice el propio nombre
  del fichero. El usuario los aceptó como prueba, pero su autoría y revisión
  no constan. Hay que declararlo en el gate cuando se incorporen.

### 1.2 Boix y Rull, *Circuits elèctrics* (ETSEIB / ETSECCPB)

- Autores: Oriol Boix Aragonès y Joan Rull Duran. Texto de teoría en catalán con
  una colección de problemas resueltos a partir de la p. 72 del PDF (se anotó
  antes, por error, que no era un libro de problemas).
- Ficha en UPCommons: `https://upcommons.upc.edu/handle/2117/171707`.
- PDF (159 páginas): `https://upcommons.upc.edu/server/api/core/bitstreams/20373a26-c1fd-4343-87ef-7b3517c3a2e7/content`.
- SHA-256: `488322d2f71e89046db72d3a9690bc6159c2bddfda073016df4d457078428786`
  (verificado el 2026-11-01).
- **Estado (2026-11-01):** incorporado. 92 problemas: 71 con motor, 12 de
  aritmética sin circuito, 8 con oráculo numérico propio y 1 fuera (TR21: el
  enunciado no da datos). Detalle por problema en
  `docs/labs/CIRCUITS_BOIX_RULL_INVENTARIO.md`; pruebas en
  `tests/test_circuits_boix_rull.py` (112 pruebas pasan en local; 13 de 13
  mutaciones de datos detectadas, no exhaustivas). CI no ejecutado.
- Diez soluciones impresas tienen cifras que no cuadran con el valor exacto
  (tabla del inventario): redondeos intermedios, un denominador 200 en lugar de
  220 (CA28), una unidad errónea (TR3) y un valor rotulado con el instante
  equivocado (BC3).

### 1.3 La obra ya incorporada, como referencia

- Mujal y Marín, *Teoría de circuitos. Problemas* (UPC, 2016).
  - PDF: `https://upcommons.upc.edu/server/api/core/bitstreams/32d85aa0-c7b2-4d50-b716-85e7be5aba9c/content`.
  - SHA-256: `3bf82bb9cc823467944c6ffdc99344e342c766eef12202de18a990c79ffccf7a`.
  - Pruebas: `tests/test_circuits_mujal_marin_cc.py` (cap. 1–6) y
    `tests/test_circuits_mujal_marin_ca.py` (cap. 7–15).

### 1.4 Exámenes AC II de García (UPCommons), 3 con solución declarada

`tests/test_circuits_ac2_upc_garcia.py`. Hallazgos acotados:

- El motor coincide con la solución impresa en A, B y C (mallas, denominador, ZSR), contra sympy/mpmath/ngspice.
- **Límite abierto del motor**: `bode.fase_asintotica` ignora Q en un par subamortiguado (ζ=0,05): −54° frente a −94° exactos y −90° impresos. No se ha modificado el motor.
- La marca impresa de −59 dB (A-200) es solo la del cero (+3 dB); el valor exacto es −57,4 dB.
- Signo de i2(0) en el corchete impreso del examen C: ilegible/cortado en el escaneo; no se afirma error (consistente con KCL en 0⁺ con el signo «−»).
- No probado: el resto de exámenes descargados (sin solución declarada), ni la fiabilidad de las copias locales (no reproducibles).

## 2. Límites del motor hallados con los oráculos

Son **límites, no defectos**: el motor rehúsa en voz alta o la entrada queda
fuera de su dominio declarado. Ninguno da un resultado falso en silencio, al
menos según lo que ejercitan las pruebas citadas. Los defectos que sí se
hallaron están corregidos y tienen regresión; se listan en el gate, §3.1 y
§3.2.

| # | Límite | Dónde está declarado o rehusado | Evidencia | Qué dejó fuera |
|---|---|---|---|---|
| 1 | Los transitorios por tramos son **de orden 1**: un solo almacenador tras la reducción. Con dos almacenadores no reducibles a uno, se rehúsa | `transitorio.py`, docstring del módulo y error «almacenadores es orden 2» | `FUERA_MOTOR` en `test_circuits_mujal_marin_ca.py` | Mujal 12.40 (orden 3) y 12.45 (orden 2) |
| 2 | Los transitorios por tramos **solo admiten fuentes de continua**: no hay transitorio con fuente sinusoidal. **Levantado parcialmente (2026-11-02)** solo para un almacenador, un tramo en t = 0 y una frecuencia: ver `transitorio_senoidal.py` y la nota tras la tabla | `transitorio.py` (x(∞) sale del DC de CI-1) | `FUERA_MOTOR` | Mujal 12.33, 12.35–12.39 y 12.41–12.44: 9 reincorporados (ver nota); 12.42 era de orden 2 |
| 3 | El **Laplace exacto** trabaja con coeficientes `Fraction`. Rehúsa lo que no sale exacto, como grado alto sin raíces racionales. Una ω irracional (100π) no es representable, así que tampoco cubre los casos del límite 2. **Levantado en `laplace.fracciones_parciales` (2026-11-11)**: un factor de grado ≥ 3 sin raíces racionales va como suma exacta sobre sus raíces y los coeficientes admiten π y irracionales algebraicos reales exactos (`laplace_raices`); el circuito (`resolver_laplace`) sigue leyendo valores racionales, así que una fuente de 100π rad/s en un circuito sigue yendo por `transitorio_general` (L6), no por aquí. Desde la vigesimosegunda tanda (`laplace_certifica`): cota demostrada del error de la evaluación con coeficientes racionales (con π o algebraicos, sin cota) e irreducibilidad de `raiz_real` demostrada sobre ℚ (sin umbral heurístico) | `laplace.py`, docstring | `FUERA_MOTOR` | los mismos 10 problemas |
| 4 | El parser SPICE **rechaza una bobina que aparece en dos K** (acoplos múltiples). Queda en el informe de líneas ignoradas | `spice.py` («acoplos múltiples fuera del alcance») | `test_acoplos_multiples_se_rechazan_en_voz_alta` | Mujal 10.2, 10.5, 10.17, 10.19 y 10.20: se prueban con un MNA complejo propio del test (`_mna_mutuas`), no con el motor |
| 5 | El **MNA simbólico** tiene un tope de 8 incógnitas (`TOPE_MNA`). Con 10 incógnitas, medido, tarda 14 s | `mna_simbolico.py` | `GATE-CIRCUITS-LAB-CI2-LIMITES.md` | exámenes TC/AC por encima del tope: se resuelven con `MnaS` en `s` real a 50 cifras |
| 6 | **Convenio F/G:** el parser guarda negada la ganancia de F y G (paso al convenio canónico, y lo avisa). Un símbolo puesto sobre esa F en `transferencia_mna` vale −β, y el segundo camino «coincide» porque usa el mismo valor guardado | `spice.py` | gate §3.1 (exámenes TC/AC) | nada; es una trampa para quien escribe pruebas |
| 8 | **Zener nativo (añadido 2026-11-01)** con límites: ruptura vertical (sin resistencia dinámica, `Rs ≠ 0` se rechaza), sin corriente de fuga inversa; **no hay transitorio con Zener** (`solve_con_diodos` lo rechaza con `EntradaInvalida`); como mucho 256 combinaciones de estados | `tramos.py` (`ModeloDiodo(kind="ZENER", vgamma, vz)`, estado `BRK`) | `tests/test_circuits_zener.py` (13 pruebas); `tests/test_circuits_altet_ngspice.py` | el barrido `barrido_caracteristica` y el panel de hipótesis sí lo admiten; `application/circuits.py` sigue creando solo VGAMMA (la UI no lo expone) |
| 9 | **Trampa de pruebas:** `parse_spice` no lanza ante un valor ilegible (p. ej. `21/2`): anota la línea en `InformeSpice.ignoradas` y resuelve el circuito sin esa fuente. El `red()` de `test_circuits_examenes_tc_resueltos` descarta ese informe | `spice.py`; helper laxo | `red()` estricto en `tests/test_circuits_altet.py` y `test_circuits_boix_rull.py` | nada; hay que usar el `red()` estricto o comprobar `ignoradas` |
| 7 | **No hay modelo de línea de distribución** (γ, sección, momentos eléctricos) ni tablas reglamentarias (ITC-BT-06/07/19, catálogos) | no existe en el motor | `TABLAS_ITC` en `test_circuits_mujal_marin_ca.py` (un registro por problema) | en el cap. 15, todo lo que depende de tablas. La parte eléctrica se prueba modelando la línea como red resistiva con `solve_fasorial` |

Notas:

- **Límite 7, levantado en parte (2026-11-10).** `circuits/rebt.py` trae las tablas
  de la ITC-BT-07 y las caídas de tensión de las ITC-BT-14, 15 y 19, extraídas por
  programa del texto consolidado del BOE (`tests/circuits_rebt_extrae.py`; URL,
  fecha y SHA-256 en `rebt.FUENTE`). Su API pública: `tabla_intensidades`,
  `intensidad_admisible`, `temperatura_maxima`, `factor_temperatura`,
  `factor_resistividad`, `factor_profundidad`, `factor_agrupacion`,
  `densidad_cortocircuito`, `k_cortocircuito` y `caida_maxima`. La Tabla 1 de la
  ITC-BT-19 es una imagen en el BOE y sigue fuera, igual que la ITC-BT-06 y los
  catálogos. Los problemas del cap. 15 de Mujal-Marín anotados en `TABLAS_ITC`
  **no** se han vuelto a contrastar con estas tablas. Detalle en el gate, §3.3
  (L15).
- **Laplace a tramos con ondas (L7), nota del 2026-11-11.** `pwl`, `exp`, `am` y `sffm`
  ya tienen oráculo independiente (EDO por scipy o forma cerrada con `mp.quad`) en
  `tests/test_circuits_laplace_tramos_ondas.py`; el bloque de q > 1 periodos solo con un
  subarmónico forzado. Detalle en el gate, §3.3 (vigesimotercera tanda). Desde la
  vigesimocuarta, `pwl` y `exp` también a 50 cifras (forma cerrada en mpmath) y `pwl`
  con `td` y `r`, cuyo régimen periódico quedaba acotado por el cierre numérico del
  ciclo (`TOL_REPITE` = 10⁻²⁵). Desde la vigesimoquinta, `laplace_tramos` refina ese
  régimen (punto fijo por Newton y resto lineal del transitorio): ~10⁻⁵⁰. También
  `am` y `sffm` con un condensador, `pwl` con `r` cortado a mitad de periodo y un
  subarmónico verdadero de orden 2. Desde la vigesimosexta, también el ciclo límite
  con fuentes constantes se refina (Newton sobre estado y periodo con condición de
  fase) y la cola de Bessel del SFFM baja a 10⁻⁵⁵·va (el SFFM, a 10⁻⁴⁰). Desde la
  vigesimoséptima, el ciclo arranca con su fase asintótica (los instantes de cambio
  reales tienden a los guardados; queda la deriva del periodo a 50 cifras, ~10⁻⁵¹ s
  por vuelta), las senoides del SFFM se suman por recurrencia (el coste baja a la
  mitad; domina el segundo camino numérico) y `trig` reduce los ángulos grandes sin
  perder cifras. La CI no cabe en su tope de 60 min con las `perf` de L7 (gate §7.4).
- **Límite 8 (Zener), nota del 2026-11-10.** «No hay transitorio con Zener» dejó
  de ser cierto el 2026-11-07 (gate §3.3, L10); la fila se conserva como
  histórico.

- **Límite 2, levantado parcialmente (2026-11-02).** `solve_transitorio_senoidal`
  (`circuits/transitorio_senoidal.py`) resuelve `x(t)` para un C o L con
  fuentes DC y senoidales (`wave` `sine`, una sola frecuencia; `td` se trata
  como desfase puro, igual que en `solve_transient`).
  - **Evidencia local:** `tests/test_circuits_transitorio_senoidal.py` (38
    pruebas, oráculo de forma cerrada en mpmath, 5 mutaciones detectadas) y
    `tests/test_circuits_mujal_marin_ca.py`; los dos ficheros juntos dan 132
    pruebas pasadas, 0 fallos (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest
    ...`; pytest-qt no carga aquí por falta de libEGL). La CI no se ha consultado.
  - **Mujal, 9 de los 10:** 12.33, 12.35–12.39, 12.41, 12.43 y 12.44 salen de
    `FUERA_MOTOR` y se contrastan con los valores impresos (libro leído del PDF,
    SHA-256 `3bf82bb9…`). Las figuras con dos almacenadores se reducen al lazo
    de cada uno tras conmutar. **12.42 no era sinusoidal**: es DC con C y L
    (orden 2) y sigue fuera con el motivo corregido.
  - **Discrepancias del libro** (en `DISCREPANCIAS`): 12.38 (la solución
    corresponde a ig = 2√2, el enunciado dice 20√2; y la condición de energía
    no distingue ±Imáx), 12.43 e) (iR3(0+) impreso ≈ 0, KVL da 0,3309 A), y
    diferencias de redondeo en 12.33, 12.36, 12.37 y 12.39. En 12.39 «25,905 Ω»
    es con coma decimal.
  - **No verificado:** la orientación de la fuente de corriente en 12.36 y
    12.38 se fijó comparando con el libro (no es independiente); varias
    frecuencias, ondas `step`/`pulse` (se rehúsan), orden ≥ 2, la UI y
    `application/`. Los límites 1, 3, 4 y 5 siguen abiertos.

- **Estado de los límites 1, 3, 4 y 5 (2026-11-02).** Ninguno queda cerrado del todo; esto es lo medido.
  - **Evidencia local:** 544 pruebas pasadas y 0 fallos en los ficheros tocados y sus vecinos
    (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest ...`: Mujal CC y CA, acoplos, MNA simbólico y
    límites, dependientes, transformador, exámenes y parciales, transitorio senoidal, Laplace exacto,
    de circuito y numérico). pytest-qt no carga aquí (libEGL): 3 pruebas de UI de
    `test_circuits_simbolico.py` no se ejecutaron. La CI no se ha consultado.
  - **Límite 1 (orden ≥ 2), parcial.** El orden 2 con polos racionales ya lo resolvía
    `laplace_circuito.resolver_laplace` con condiciones iniciales dadas; se probó con Mujal 12.42
    (`i0 = 2 + e^(−10⁵t) − e^(−10⁴t)`, igual que el libro). Mujal 12.40 y 12.45 solo piden estados de
    continua (0⁺ y ∞) y salen por el DC. **No se ejerció ningún transitorio de orden 3**, y
    `transitorio.py` (tramos) sigue siendo de orden 1. Discrepancias del libro: signos de 12.40 y vL2(0⁺) de 12.45
    (−136 V, no −68 V).
  - **Límite 3 (Laplace), parcial.** Con `resolver_laplace(..., numerico=True)`, el denominador sin raíces
    racionales o con varias cuadráticas se resuelve por Aberth a 50 cifras, **rotulado `exacto = False`**
    (`laplace_numerico.py`). Contrastado con `mpmath.invertlaplace` y `polyroots`, con el camino exacto
    donde existe y con `solve_transient` en una red de orden 4. **No cubre** polos múltiples no racionales,
    impropias ni ω irracional de orden ≥ 2 (el primer orden con ω irracional va por `transitorio_senoidal.py`).
    Hallazgo: la primera versión perdía precisión (~10⁻³⁰) por convertir `Fraction → Decimal` con la
    precisión ambiente; las pruebas lo detectaron y está corregido.
  - **Límite 4 (acoplos múltiples), parcial.** `circuits/acoplos.py` resuelve RPS con varias `K` por mutuas
    directas en el MNA (acepta |k| = 1; rechaza matrices de inductancias no semidefinidas positivas; EXACT frente
    a HIGH_PRECISION cuando los datos son racionales). Mujal 10.2, 10.5, 10.17, 10.19 y 10.20 pasan por él, con el
    oráculo flotante como segundo camino; 4 pruebas detectan una mutación. **`parse_spice` sigue rechazando
    varias `K` a propósito** (es un camino explícito) y no hay transitorio ni DC con acoplos.
  - **Límite 5 (tope del MNA simbólico), mejorado, no eliminado.** El determinante pasa a programación dinámica
    sobre subconjuntos de columnas (`2^n·n`), contrastado con la expansión ingenua y la anterior en 472
    matrices y con una eliminación gaussiana exacta en mallas completas. `TOPE_MNA` pasa de 8 a 12. Medido
    en esta máquina (malla completa): 10 incógnitas 14 s → 0,3 s; 12 → 1,4 s (antes ~24 min); 14 → 8 s; 16 → 44 s.
    Es una medición única, no un tiempo garantizado.

- Los límites 1–3 juntos son la razón de que la alterna de CI-2 cumpla (b)
  solo «dentro de este alcance»: no cubre transitorios de orden > 1 ni con
  fuente sinusoidal.
- El límite 4 obliga a usar un oráculo propio. Ese oráculo es independiente
  del motor, pero **no** ejercita el motor: esos 5 problemas cuentan entre los
  30 «sin motor» del inventario.
- Las tolerancias relajadas de 2·10⁻⁴ a 5·10⁻⁴ (15.5, 15.12, 15.16, 15.20)
  se deben al redondeo del libro, no a una imprecisión del motor.

## 3. Lo que este documento no prueba

- Que las URL sigan vivas: se comprobaron el 2026-11-01.
- Que las soluciones de Altet sean correctas: dos tablas impresas tienen
  errores. Treball 1–4 se contrastan con el motor, no con una fuente oficial
  adicional.
- Que Boix-Rull esté demostrado en general: 71 circuitos con el motor, 21 sin él
  (aritmética y oráculo numérico propio), 1 fuera.
- Que la lista de límites sea exhaustiva. Solo recoge lo que apareció al
  contrastar los problemas citados. Otros límites del motor están en los
  gates de cada fase, por ejemplo `GATE-CIRCUITS-LAB-CI2-LIMITES.md`.
