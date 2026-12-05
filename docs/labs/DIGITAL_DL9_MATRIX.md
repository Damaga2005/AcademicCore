# Diseño Digital, fase DL-9 (biblioteca MSI y aritmética): matriz de trazabilidad

Fecha: 2026-12-05 (quinta vuelta). Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Mux, decodificadores, comparadores, sumadores
(ripple, lookahead), ALU, PLA/PAL, 7 segmentos; subcircuitos», con el detalle de §9.2–§9.6.

**Estado: hecha en su alcance, sin CI** (el pipeline «Diseño Digital» de GitHub sigue sin
arrancar por la facturación de la cuenta; ver la matriz de DL-8). Todo lo de abajo es local.
Lo que queda abierto está en §4; lo que no está demostrado, en §3.

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Comando (con `QT_QPA_PLATFORM=offscreen PYTHONPATH=src`, `-o addopts="" -p no:cacheprovider`) | Resultado |
|---|---|
| `pytest tests/test_dl9_msi.py tests/test_dl9_formal.py tests/test_dl9_formal_bdd2.py tests/test_dl9_formal_sat.py tests/test_dl9_bloques.py tests/test_dl9_retardos.py tests/test_dl9_visores.py tests/test_dl_pipeline_lista.py -n 4` | 1245 passed (102 s): msi 835, formal 113, segundo BDD 44, SAT 35, bloques 129, retardos 70, visores 18, lista del pipeline 1 |
| `pytest tests/test_dl9_formal_spec.py -n 4` | 74 passed (25 s): la especificación formal cumple el modelo entero en 62 puntos de cada una de las 3000 instancias (con control negativo) y en todos los puntos de las 1115 con ≤ 14 bits |
| `pytest tests/test_dl9_formal_cdcl.py -n 4` | 50 passed (63 s): las 3000 instancias decididas (68 en la segunda pasada), ninguna sin decidir ni con contraejemplo |
| `pytest tests/test_dl9_validacion_oficial.py` | 24 passed, 4 xfailed (HH2E-5-19-EXACTO, HH2E-5-43, HH2E-5-53A, HH2E-5-53C: discrepancias catalogadas) |
| Puerta del catálogo: `pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py tests/test_dl9_validacion_oficial.py -n 4` | 483 passed, 10 xfailed (458 en el alcance, 448 coinciden, 10 discrepan) |
| `ruff check` de los ficheros nuevos y tocados | sin hallazgos |
| Suite del laboratorio digital (lista de `digital.yml`, `-n 4`) | 3170 passed, 10 xfailed, 1 warning (§5) |

## 2. Inventario de alcance → implementación → pruebas

Leyenda:

- **B**: equivalencia demostrada por **BDD** (`tests/test_dl9_formal.py`) contra una
  especificación por palabras escrita en la prueba (suma, producto, comparación, elección…),
  en **todas** las instancias que admite el constructor (todo el dominio de parámetros;
  3000 instancias, de ellas 478 contadores nuevos en esta vuelta). Los biestables, por su
  función de siguiente estado y de salida. **B2**: las mismas 3000 instancias, otra vez con
  un segundo gestor de BDD escrito desde cero en la prueba (`test_dl9_formal_bdd2.py`,
  *apply* de Bryant recursivo, sin código común con `boolean/bdd.py`). **S**: tercer
  demostrador, SAT de sympy (DPLL, código de terceros) sobre un *miter* Tseitin
  (`test_dl9_formal_sat.py`), una o más instancias por familia hasta 8 bits. **C**: cuarto
  demostrador, un SAT CDCL escrito en la prueba (`test_dl9_formal_cdcl.py`; contrastado con
  fuerza bruta, con el DPLL de sympy, con el palomar y con contraejemplos de mutantes
  comprobados simulando) sobre el mismo *miter*, en las **3000** instancias: 1236 las iguala
  ya el AIG con *hashing* estructural y 1696 son insatisfacibles con 2000 conflictos; las 68
  restantes (Gray → binario, sumador/restador, CLA de dos niveles y Kogge-Stone grandes,
  rotadores de 5 bits) se deciden en una segunda pasada con XOR en forma canónica, partición
  por casos en las entradas de control (M del sumador/restador, S del desplazador; expansión
  de Shannon) y tope de 100 000 conflictos. **Ninguna queda sin decidir y ninguna da
  contraejemplo.** La segunda pasada tiene su propio contraste (tablas de verdad, mutantes).
- **T**: simulación **exhaustiva** de todos los vectores (56 instancias con ≤ 16 bits de entrada
  cuyo BDD no se escribió) contra una especificación entera.
- **E**: especificación entera de `tests/test_dl9_msi.py` (exhaustiva hasta 17 bits; por
  encima, 4000 vectores con semilla fija y valores frontera).
- **X**: segundo evaluador por expresiones con DRC (hasta su tope de nodos; por encima, la
  prueba comprueba que falla cerrado).
- **D**: DRC sin errores, aridad 2–8, sin lógica muerta. **M**: mutaciones de una puerta
  detectadas. **V**: contra el motor de eventos de DL-5. **O**: caso oficial.
- **L**: en el esquema y el lienzo (`tests/test_dl9_bloques.py`): el bloque cableado en un
  diseño da lo mismo que el componente (combinacionales: exhaustivo hasta 10 bits, si no 300
  vectores; secuenciales: 25 ciclos contra `simular_ciclos`), y en **todas** las instancias
  del dominio formal y del exhaustivo más 20 PLA/PAL/ROM/LUT/celdas al azar, el aplanado del
  bloque es, puerta a puerta, el propio componente (comparación estructural, con un mutante
  que la rompe). Los diálogos del lienzo (parámetros, salida, subcircuito de fichero) se
  ejercitan con sus `QInputDialog`/`QFileDialog` sustituidos.
- **A**: los constructores de PLA, PAL, ROM y celda lógica **se autocomprueban**: al construir,
  simulan el circuito en todas sus entradas (la celda registrada, ciclo a ciclo) contra la
  tabla pedida y no devuelven nada si no coincide (validación de la traducción por instancia).

| Ítem (§) | Función | Pruebas | Estado |
|---|---|---|---|
| Multiplexor, demultiplexor, decodificador con habilitación (9.2) | `multiplexor`, `demultiplexor`, `decodificador` | B E X D M L | hecho |
| Codificador, prioridad con V (9.2) | `codificador`, `prioridad` | T/B E X D M O(5.7) L | hecho (codificador: dominio one-hot) |
| Comparador sin y con signo (9.2) | `comparador(n, signo)` | B E X D M L | hecho |
| Paridad, Gray, exceso 3, BCD ↔ binario (9.2) | `generador_paridad`, `detector_paridad`, `binario_a_gray`, `gray_a_binario`, `bcd_a_exceso3`, `binario_a_bcd`, `bcd_a_binario` | B/T E X D M L | hecho (BCD → binario fuera de 0–9: documentado) |
| Desplazador de barril: rotar, lógico, aritmético a la derecha (9.2) | `desplazador` | B E X D M O(5.13, 5.15) L | hecho |
| Extensión de signo o de ceros (9.2) | `extension(n, m, signo)` | B O(5.21) L | hecho |
| Semisumador, completo, rizado, CLA de uno y dos niveles, selección de acarreo, prefijos (Sklansky, Kogge-Stone), sumador/restador (9.3) | `semisumador` … `sumador_prefijo` | B B2 S C E X D M V O(5.41b) L | hecho |
| Multiplicador en matriz, Booth, divisor restaurador (9.3) | `multiplicador`, `multiplicador_booth`, `divisor` | T (todo su dominio: n ≤ 8; divisor n ≤ 9) E X(n pequeños) D M V L | hecho |
| División en coma fija (H&H 5.23) | `dividir_fijo` (sobre `divisor`, hasta 9 bits) | contra `Fraction` (todos los operandos de ≤ 4 bits con 0/1 cifras fraccionarias y 400 al azar), errores, O(5.23) | hecho |
| Contadores: ascendente/descendente y con paso y carga (H&H 5.43, 5.45) | `contador(n)`, `contador_carga(n, paso)` | B B2 S L O(5.43 discrepa, 5.45) | hecho |
| ALU con Z/N/C/V, SLT corregido o bit de signo (9.3) | `alu(n, slt)` | B B2 S C E X D M V O(5.9, 5.11) L | hecho |
| ROM/LUT, PLA, PAL (9.4); ROM de funciones y su tamaño (H&H 5.51, 5.53) | `rom`, `lut`, `pla`, `pal`, `rom_de_funciones`, `tamano_rom` | A (cada instancia construida); todas las funciones/contenidos en tamaños pequeños (ver §3) E D L; `rom_de_funciones` contra Python (60 juegos al azar), O(5.51X, 5.51Z, 5.53) | hecho |
| RAM, banco de registros, LUT4 + biestable, registro de exploración (9.4) | `ram`, `banco_registros`, `celda_logica`, `registro_scan` | B (siguiente estado y salidas) E D L O(5.47) | hecho |
| Retardos de componentes (H&H 5.1, 5.19, 5.41) | `msi_retardos`: STA simbólica, ec. 5.1/5.6/5.11, camino crítico | contra enumeración de caminos, contra DL-5, O(5.1, 5.19, 5.41c); segmentación (`ciclo_segmentado`) contra la STA por etapa y la enumeración de caminos, O(5.41d) | hecho; 1 discrepancia catalogada (5.19 exacto) |
| Redes de prefijos de las figuras (5.5, 5.41a) | `celdas_prefijo` | O | hecho |
| Decodificador a 7 segmentos (9.2) | `siete_segmentos` | T E X D M L | hecho |
| LED, barra, 7 segmentos, hex, sonda con base, matriz de LED (9.5) | `visores` + `OUTPUT.vista`; `DigitalEditorView.visor`, `_paint_visor` | `tests/test_dl9_visores.py`: dominio entero de vistas × anchuras, lecturas bit a bit hasta 12 bits, tabla hex contra `msi.SEGMENTOS` y el circuito, desconocidos sin inventar 0, en vivo en el lienzo | hecho |
| Declarativo, hecho de puertas (9.6) | `Componente`, `CATALOGO` (37 tipos), `PLANTILLAS` | D | hecho |
| Elemento en el lienzo, «abrir», subcircuitos (9.6, DL-3) | `esquema` MSI/SUB y `aplanar`; `DigitalDesign.add_msi/set_msi/add_sub/set_sub/abrir`; editor: lista de componentes, «Subcircuito…», «Abrir bloque», `VentanaBloque` | L: DRC-01/07/08/11, anidado y su límite (6), JSON, abrir de los 37 tipos sin errores y equivalente (ALU), Aplicar con deshacer, solo lectura | hecho |
| Símbolo y ayuda (9.6) | caja con pines y anchuras (`_paint_bloque`); `msi.ayuda` en la lista | todos documentados y con sus pines en la ayuda | hecho |
| Parámetros fuera de rango, mal formados, entradas que faltan | `_entero`, `interior` (falla cerrado con texto), `evaluar_lote` | `test_parametros_invalidos`, `test_errores_de_pines_y_parametros` | hecho |

## 3. Evidencia independiente y sus límites (qué **no** está demostrado)

- **BDD y segundo demostrador**: las especificaciones por palabras están escritas en la
  prueba, no salen de las puertas, y son **comunes** a los cuatro demostradores (BDD del
  repositorio, segundo BDD, SAT de sympy, CDCL). Se contrastan con una especificación
  **escrita aparte**: la biblioteca de palabras contra enteros en
  `test_la_biblioteca_de_la_prueba`, y la especificación de cada instancia, evaluada en
  puntos concretos, contra el modelo entero de `test_dl9_msi` (combinacionales) y modelos de
  siguiente estado (secuenciales) en `test_dl9_formal_spec.py`: las 3000 instancias, 62
  puntos cada una (los dos extremos y 60 aleatorios), con un control negativo (un bit
  cambiado del modelo se nota); y en las **1115 instancias con ≤ 14 bits de entrada y
  estado, en todos los puntos** (exhaustivo). En las 1885 mayores son puntos: un error de
  especificación que solo se manifestara fuera de ellos seguiría sin verse. El segundo BDD
  cubre las 3000 instancias; el SAT de sympy, solo una o varias instancias por familia hasta
  8 bits (con 16 se queda sin memoria); el CDCL propio, las 3000 (68 de ellas solo con la
  segunda pasada: XOR canónicas y partición por casos, reescrituras correctas pero que ya no
  son el *miter* tal cual). El CDCL y el segundo BDD son código escrito en las pruebas, no
  de terceros; el único de terceros (sympy) llega a 8 bits. z3 y Lean no se instalaron (rechazados en la sesión). Las relaciones
  (divisor, Gray → binario, sumador/restador) se demuestran como relaciones.
- **PLA/PAL/ROM/LUT**: el contenido es arbitrario (una ROM de 2^8 × 16 admite 2^4096
  contenidos), así que no hay «dominio entero» enumerable: lo que
  está demostrado es (a) todas las funciones y contenidos en tamaños pequeños (§2) y (b) que
  **cada instancia que se construye** coincide con su tabla en todas sus entradas
  (autocomprobación; el constructor no devuelve nada si no). No está demostrado *a priori*
  que el constructor acierte para todo contenido de tamaño grande: se comprueba cuando se
  construye.
- **Retardos**: la red del divisor es nuestra reconstrucción de la fig. 5.20 (no está en el
  PDF). La ecuación 5.6 del libro solo es cota del camino estructural si 4·t_FA ≥ t_puerta
  (comprobado). 5.41(c) toma 100 ps por puerta del enunciado, que no está en el PDF de
  soluciones (la solución es coherente con ese dato).
- **Casos oficiales**: 26 filas de H&H cap. 5 por DL-9 (22 coinciden, 4 discrepan:
  5.19-EXACTO, 5.43, 5.53A y 5.53C; en 5.53 a y c el componente del motor saca también V). Validan esos ejercicios, no la biblioteca. El caso 5.7 no mira la
  salida V. La ALU de serie (SLT corregido) difiere de la de la 2.ª ed. cuando la resta
  desborda: elección documentada. 5.23: los operandos salen de la cuenta resuelta (el
  enunciado no está en el PDF). 5.43 y 5.45: las figuras no dicen si la puesta a 0 es
  síncrona; se transcribe síncrona.
- **Lienzo**: el dibujo de las cajas y los visores se comprueba solo con que pinte sin fallar
  y con capturas revisadas a mano, no con una prueba de píxeles. Los diálogos se ejercitan con
  sus funciones de Qt sustituidas (no con clics reales).
- **Bloques en el esquema**: la igualdad estructural aplanado = componente está comprobada en
  todas las instancias de los dominios formal y exhaustivo y en muestras de los programables;
  la simulación del bloque dentro de un diseño, en las plantillas y algunos tamaños.

## 4. Cierre y pendiente (DL-9)

**Cerrada el 2026-12-05 por decisión del usuario, validada solo en local, sin CI.** Decisiones
del usuario en esa fecha:

- CI: el pipeline no ha corrido (facturación de la cuenta). Se acepta el cierre sin CI; el CI
  queda pendiente para cuando se desbloquee.
- Discrepancias 5.43 y 5.53 (a, c): se quedan catalogadas como discrepancias (no se cambia el
  diseño del motor para que coincida).
- Enunciados de 5.51 y 5.53: se quedan con la procedencia de terceros documentada en el
  catálogo; la Y de 5.51 sigue excluida.
- Prueba general de los programables (cualquier contenido): no se hace (haría falta un
  demostrador de código); queda como límite: cada instancia se comprueba al construirse.
- Especificación común: contrastada con el modelo entero en todos los puntos de las 1115
  instancias pequeñas y en 62 puntos de las demás (§3); no en todo el dominio.
- Fuera de este alcance: exportar imagen del interior (DL-10).

## 5. Suite amplia

`QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest <la lista de digital.yml> -q -rs -p no:cacheprovider -n 4 -o addopts=""` (local, 2026-12-05, quinta vuelta, con la segunda pasada del CDCL): **3170 passed, 10 xfailed, 1 warning** (las 10 discrepancias catalogadas; el aviso es un desbordamiento a infinito esperado en el oráculo numpy de DL-6), 27 min 3 s. En la cuarta vuelta: 3115 passed, 8 xfailed. No es CI. En la tercera vuelta fueron 2959 passed y 7 xfailed; una ejecución anterior falló en DL-8b por una prueba de DL-6 que dejaba la precisión global de `Decimal` en 60 dígitos (corregido con un contexto local).
