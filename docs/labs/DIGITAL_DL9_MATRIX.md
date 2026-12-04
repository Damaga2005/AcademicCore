# Diseño Digital, fase DL-9 (biblioteca MSI y aritmética): matriz de trazabilidad

Fecha: 2026-12-04 (tercera vuelta). Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Mux, decodificadores, comparadores, sumadores
(ripple, lookahead), ALU, PLA/PAL, 7 segmentos; subcircuitos», con el detalle de §9.2–§9.6.

**Estado: hecha en su alcance, sin CI** (el pipeline «Diseño Digital» de GitHub sigue sin
arrancar por la facturación de la cuenta; ver la matriz de DL-8). Todo lo de abajo es local.
Lo que queda abierto está en §4; lo que no está demostrado, en §3.

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Comando (con `QT_QPA_PLATFORM=offscreen PYTHONPATH=src`, `-o addopts="" -p no:cacheprovider`) | Resultado |
|---|---|
| `pytest tests/test_dl9_msi.py -n 4` | 834 passed (61 s) |
| `pytest tests/test_dl9_formal.py -n 4` | 110 passed (46 s) |
| `pytest tests/test_dl9_retardos.py` | 46 passed |
| `pytest tests/test_dl9_bloques.py -n 4` | 85 passed |
| `pytest tests/test_dl9_visores.py` | 18 passed |
| `pytest tests/test_dl9_validacion_oficial.py` | 16 passed, 1 xfailed (HH2E-5-19-EXACTO, discrepancia catalogada) |
| Puerta del catálogo: `pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py tests/test_dl9_validacion_oficial.py -n 4` | 475 passed, 7 xfailed (448 en el alcance, 441 coinciden, 7 discrepan) |
| `ruff check` de los ficheros nuevos y tocados | sin hallazgos |
| Suite del laboratorio digital (lista de `digital.yml`, `-n 4`) | 2959 passed, 7 xfailed (§5) |

## 2. Inventario de alcance → implementación → pruebas

Leyenda:

- **B**: equivalencia demostrada por **BDD** (`tests/test_dl9_formal.py`) contra una
  especificación por palabras escrita en la prueba (suma, producto, comparación, elección…),
  en **todas** las instancias que admite el constructor (todo el dominio de parámetros;
  2522 instancias: 1514 antes de esta vuelta, 992 extensiones y 16 registros de exploración). Los biestables, por su función de siguiente estado y de salida.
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
  vectores; secuenciales: 25 ciclos contra `simular_ciclos`).

| Ítem (§) | Función | Pruebas | Estado |
|---|---|---|---|
| Multiplexor, demultiplexor, decodificador con habilitación (9.2) | `multiplexor`, `demultiplexor`, `decodificador` | B E X D M L | hecho |
| Codificador, prioridad con V (9.2) | `codificador`, `prioridad` | T/B E X D M O(5.7) L | hecho (codificador: dominio one-hot) |
| Comparador sin y con signo (9.2) | `comparador(n, signo)` | B E X D M L | hecho |
| Paridad, Gray, exceso 3, BCD ↔ binario (9.2) | `generador_paridad`, `detector_paridad`, `binario_a_gray`, `gray_a_binario`, `bcd_a_exceso3`, `binario_a_bcd`, `bcd_a_binario` | B/T E X D M L | hecho (BCD → binario fuera de 0–9: documentado) |
| Desplazador de barril: rotar, lógico, aritmético a la derecha (9.2) | `desplazador` | B E X D M O(5.13, 5.15) L | hecho |
| Extensión de signo o de ceros (9.2) | `extension(n, m, signo)` | B O(5.21) L | hecho |
| Semisumador, completo, rizado, CLA de uno y dos niveles, selección de acarreo, prefijos (Sklansky, Kogge-Stone), sumador/restador (9.3) | `semisumador` … `sumador_prefijo` | B E X D M V L | hecho |
| Multiplicador en matriz, Booth, divisor restaurador (9.3) | `multiplicador`, `multiplicador_booth`, `divisor` | T (n ≤ 8: todo su dominio) E X(n pequeños) D M V L | hecho |
| ALU con Z/N/C/V, SLT corregido o bit de signo (9.3) | `alu(n, slt)` | B E X D M V O(5.9, 5.11) L | hecho |
| ROM/LUT, PLA, PAL (9.4) | `rom`, `lut`, `pla`, `pal` | todas las funciones/contenidos en tamaños pequeños (ver §3) E D L | hecho |
| RAM, banco de registros, LUT4 + biestable, registro de exploración (9.4) | `ram`, `banco_registros`, `celda_logica`, `registro_scan` | B (siguiente estado y salidas) E D L O(5.47) | hecho |
| Retardos de componentes (H&H 5.1, 5.19, 5.41) | `msi_retardos`: STA simbólica, ec. 5.1/5.6/5.11, camino crítico | contra enumeración de caminos, contra DL-5, O(5.1, 5.19, 5.41c) | hecho; 1 discrepancia catalogada (5.19 exacto) |
| Redes de prefijos de las figuras (5.5, 5.41a) | `celdas_prefijo` | O | hecho |
| Decodificador a 7 segmentos (9.2) | `siete_segmentos` | T E X D M L | hecho |
| LED, barra, 7 segmentos, hex, sonda con base, matriz de LED (9.5) | `visores` + `OUTPUT.vista`; `DigitalEditorView.visor`, `_paint_visor` | `tests/test_dl9_visores.py`: dominio entero de vistas × anchuras, lecturas bit a bit hasta 12 bits, tabla hex contra `msi.SEGMENTOS` y el circuito, desconocidos sin inventar 0, en vivo en el lienzo | hecho |
| Declarativo, hecho de puertas (9.6) | `Componente`, `CATALOGO` (35 tipos), `PLANTILLAS` | D | hecho |
| Elemento en el lienzo, «abrir», subcircuitos (9.6, DL-3) | `esquema` MSI/SUB y `aplanar`; `DigitalDesign.add_msi/set_msi/add_sub/set_sub/abrir`; editor: lista de componentes, «Subcircuito…», «Abrir bloque», `VentanaBloque` | L: DRC-01/07/08/11, anidado y su límite (6), JSON, abrir de los 35 tipos sin errores y equivalente (ALU), Aplicar con deshacer, solo lectura | hecho |
| Símbolo y ayuda (9.6) | caja con pines y anchuras (`_paint_bloque`); `msi.ayuda` en la lista | todos documentados y con sus pines en la ayuda | hecho |
| Parámetros fuera de rango, mal formados, entradas que faltan | `_entero`, `interior` (falla cerrado con texto), `evaluar_lote` | `test_parametros_invalidos`, `test_errores_de_pines_y_parametros` | hecho |

## 3. Evidencia independiente y sus límites (qué **no** está demostrado)

- **BDD**: las especificaciones por palabras están escritas en la prueba, no salen de las
  puertas; un mutante que se introduce a mano se detecta. El BDD del propio repositorio
  (`boolean/bdd.py`) es la herramienta: un fallo suyo que diera «iguales» a dos funciones
  distintas pasaría desapercibido (no hay un segundo demostrador; instalar z3 fue rechazado
  en esta sesión). Las relaciones (divisor, Gray → binario, sumador/restador) se demuestran
  como relaciones, no como fórmula cerrada.
- **PLA/PAL/ROM/LUT**: el contenido es arbitrario, así que no hay «dominio entero»: se prueban
  todas las funciones (con indiferencias) de 1 a 3 entradas, todos los pares de funciones de
  2 y 3 entradas en la PLA, todos los contenidos de ROM pequeñas y las 65 536 tablas de la
  celda. Por encima, solo muestras.
- **Retardos**: la red del divisor es nuestra reconstrucción de la fig. 5.20 (no está en el
  PDF). La ecuación 5.6 del libro solo es cota del camino estructural si 4·t_FA ≥ t_puerta
  (comprobado). 5.41(c) toma 100 ps por puerta del enunciado, que no está en el PDF de
  soluciones (la solución es coherente con ese dato).
- **Casos oficiales**: 16 filas de H&H cap. 5 por DL-9 (15 coinciden, 1 discrepa). Validan
  esos ejercicios, no la biblioteca. El caso 5.7 no mira la salida V (la solución no la
  tiene). La ALU de serie (SLT corregido) difiere de la de la 2.ª ed. cuando la resta
  desborda: elección documentada; el caso usa la variante de la figura.
- **Lienzo**: las pruebas usan los métodos que llaman los diálogos (`insertar_bloque`,
  `set_msi_params`, `set_vista`, `abrir_bloque`, `aplicar`); los propios diálogos de Qt
  (`edit_output`, el de parámetros, el de abrir fichero) no se ejercitan. El dibujo de las
  cajas y los visores se comprueba solo con que pinte sin fallar y con capturas revisadas a
  mano, no con una prueba de píxeles.
- **Bloques en el esquema**: se prueban los 35 tipos con sus parámetros de ejemplo más
  algunos tamaños; no todas las instancias dentro de un esquema (la expansión es la misma
  para todas, pero no está demostrado).

## 4. Pendiente (DL-9)

- CI: el pipeline no ha corrido (facturación). Hasta que corra, nada de esto está en CI.
- Casos oficiales que no entran (catálogo, §4): 5.23 (división en coma fija), 5.41(b) (HDL
  estructural no transcrito), 5.41(d) (segmentación), 5.43/5.45 (contadores dibujados),
  5.51/5.53 (el enunciado no está en el PDF).
- Fuera de este alcance: exportar imagen del interior (DL-10), segmentación (no hay fase).

## 5. Suite amplia

`QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest <la lista de digital.yml> -rs -p no:cacheprovider -n 4 -o addopts=""` (local, 2026-12-04): **2959 passed, 7 xfailed** (las 7 discrepancias catalogadas), 19 min 49 s. Una ejecución anterior dio 1 fallo en DL-8b (`test_probabilidad_sin_resolver_es_la_ley_exponencial`) por una prueba de DL-6 que dejaba la precisión global de `Decimal` en 60 dígitos; corregida con un contexto local (reproducido antes y después). No es CI.
