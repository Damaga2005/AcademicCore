# Diseño Digital, fase DL-5 (motor ampliado): matriz de trazabilidad

Fecha: 2026-11-29. Rama: `claude/determined-goldberg-40feca`.
Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Modo con retardos, valores `X/Z/U`, buffers de
tres estados, `digital-trace/2`, equivalencia con el motor certificado, glitches y riesgos.
Cubre R2 avanzado.» Diseño en §7.1 (motor nuevo y opcional **al lado** del certificado, otro
*schema* de traza, certificado contra el motor ideal) y §7.5 (riesgos y glitches).

**Estado: DL-5 hecha en su alcance, con el elemento de tres estados en el editor, `X`/`Z` en
vivo, exportación VCD y retardos guardados (cuarta vuelta); no certificada (sin CI de
GitHub).** El motor certificado F8-Q (`domain/circuits/digital/`) **no se toca**: el
ampliado está en `src/academic_core/domain/digital/digital2/` y los riesgos en
`domain/digital/boolean/hazards.py`; el análisis de transiciones para cualquier retardo, en
`digital2/carreras.py` (tercera vuelta). Fachada: `application/digital_lab.py` (`riesgos`,
`simular_con_retardos`, `analizar_transicion`); interfaz: subpestaña «Temporización» de la pestaña «Comprobación»
(`ui/digital_check_view.py`).

## 1. Comprobaciones (local, Linux x86-64, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl5_*.py -p no:cacheprovider` | 215 passed (quinta vuelta; 205 en la cuarta) |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` | 309 passed, 2 xfailed (las 2 discrepancias de siempre); 35 casos de DL-5 (12 de 6.004, 18 de Purdue, 5 de Maine) |
| Todo el laboratorio digital, `tests/test_dl*.py` (27 ficheros, `-n 4`, offscreen) | 1130 passed, 2 xfailed (quinta vuelta; 1108 en la cuarta) |
| Motor certificado y otras pruebas del editor y del DRC (`test_f8q*.py`, `test_digital_editor.py`, `test_circuits_ci16_*.py`) | 872 passed |
| Motor certificado, `tests/test_f8q*.py` (8 ficheros, `-n 4`) | 577 passed; `git diff -- src/academic_core/domain/circuits` vacío |
| `ruff check` de los ficheros nuevos y tocados | limpio |
| Mutaciones manuales (§3) | 13 de 13, 7 de 7, 8 de 11 (3 equivalentes), 11 de 11 y 8 de 9 en la quinta (1 equivalente) |

## 2. Matriz

| Id | Elemento del alcance | Implementación | Supuestos / convenio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| DL5-01 | Valores `U X 0 1 Z` y puertas de N entradas | `digital2/valores.py` | IEEE 1164 restringido a 5 valores; `Z` en una entrada se lee `X`; N entradas = pliegue de la tabla de 2 | `test_tablas_de_dos_entradas…`, `…n_entradas…` (todas las combinaciones hasta 4 entradas) | tablas del **cuerpo oficial** de `std_logic_1164` (IEEE P1076 WG, copia de GHDL, SHA-256 en la prueba), transcritas | hecho |
| DL5-02 | Varios conductores por red (resolución) | `valores.resolver`, `motor.Simulador._resolver` | `resolved` de IEEE 1164 (sin valores débiles) | `test_resolucion_igual…` (hasta 4 conductores), `test_bus_con_dos_buffers…` | función `resolved` oficial reproducida en la prueba | hecho |
| DL5-03 | Buffers de tres estados | `valores.triestado` (`BUFIF1`, `BUFIF0`), `Puerta` | **convenio propio**: `en` = `X`/`Z` → `X`, `en` = `U` → `U` (Verilog daría `L`/`H` débiles) | `test_buffer_de_tres_estados…`, bus de dos buffers (16 casos), `T11-A` | resolución oficial; **caso oficial** 6.004 T11 A (regla de una sola habilitación) | hecho en el dominio; **no hay elemento de tres estados en el editor** |
| DL5-03b | Multiplexor `MUX2(d0, d1, s)` | `valores.puerta` | con datos 0/1 = SOP sin riesgos con tablas IEEE; con `s` desconocido y datos iguales, ese valor; con dato desconocido y `s` conocido, buffer del elegido (convenio) | `test_mux2_igual_que_la_sop…` | tablas oficiales compuestas | hecho |
| DL5-04 | Retardo inercial | `motor._reevaluar` | un pendiente por conductor; impulso de ancho < retardo se filtra, = retardo pasa (como VHDL) | `test_inercial_filtra…` (anchos 1–8 × retardos 0–5) | enumeración del criterio de ancho | hecho |
| DL5-05 | Retardo de transporte | `motor._reevaluar` | borra los pendientes del conductor en su instante o después (`transport` de VHDL); si se reevalúa en el mismo ciclo delta (entradas simultáneas), retira antes lo que programó en ese ciclo (2026-12-05, defecto encontrado en DL-10: con tplh ≠ tphl dejaba un impulso que dependía del orden de la cola) | `test_transporte_deja_pasar…`, `test_transporte_anula_lo_programado…`, `test_transporte_con_entradas_simultaneas_no_depende_del_orden` (los dos órdenes; falla con el motor anterior) | enumeración | hecho |
| DL5-06 | tplh / tphl distintos; hacia `X/U/Z` el menor | `Puerta.retardo` | declarado | `test_retardos_de_subida_y_bajada…`, `test_el_cambio_a_desconocido…` | — | hecho |
| DL5-07 | Modelo de ventana tcd/tpd (6.004), puertas laxas y no laxas | `motor._ventana`, `_salida_ventana` | la salida es función de la historia: una entrada está fija si lleva estable ≥ tpd; no laxa: todas fijas y válidas → función, si no `X`; laxa: la función con las no fijas como `X`; se recalcula en c + tcd y c + tpd de cada cambio c (antes de c + tcd conserva su valor). Aproximación conservadora declarada: con un cambio irrelevante menos de tcd antes de uno relevante, la `X` puede empezar antes | `test_ventana_cambia_solo_entre…` (200 DAG), `test_laxa_es_valida_al_menos…` (150), `T04-P5-*`, `T06-P4A…G` | caminos tcd/tpd por programación dinámica; **figura oficial** de 6.004 T04 P5 y **respuestas oficiales** de T06 P4 (latch con MUX laxo: tS > 2·tpd, tH > tpd, independencia de tcd) | hecho; la frontera exacta del motor es 2·tpd − tcd y tpd − tcd (la oficial es la suficiente con tcd = 0) |
| DL5-08 | `digital-trace/2` (JSON canónico, digest, ida y vuelta) | `motor.Traza` | guarda también los cambios de ancho cero (ciclos delta) | `test_traza_json_ida_y_vuelta…` | — | hecho; **sin repetición paso a paso ni retroceso** (DL-7) |
| DL5-09 | Equivalencia con el motor certificado (§7.1) | `puente.desde_certificado`, `desde_plano` | retardo 0 y solo 0/1 → mismos valores asentados en cada instante de estímulo | **exhaustivo** en un alcance finito: los 1 508 circuitos de 1 y 2 puertas sobre 2 entradas (7 clases, cualquier conexión) × 4 estados iniciales con una secuencia de Gray (6 032 casos); más 120 circuitos aleatorios mayores (hasta 4 entradas y 11 puertas, aridad 3) y un esquema del editor | el motor F8-Q, sin tocarlo | hecho: exhaustivo en ese alcance, muestral fuera de él |
| DL5-10 | Bucles y topes | `MAX_DELTA`, `MAX_EVENTOS` | bucle de retardo 0 → `INVALID_CYCLE`; `ejecutar(hasta=…)` para osciladores | `test_bucle_de_retardo_cero_y_oscilador…` (periodo 6 con 3 etapas de retardo 1) | periodo = 2 × suma de retardos | hecho |
| DL5-11 | Riesgos estáticos en SOP/POS y término de consenso | `boolean/hazards.py` | un solo cambio de entrada; sobre la cubierta tal como se escribe | `test_riesgos_iguales_que_la_fuerza_bruta…` (400 SOP y 400 POS al azar), clásicos, entradas inválidas, `W17-P3-F/G-DL5` | fuerza bruta término a término con `evaluate`; tabla de verdad del arreglo; **respuesta oficial** de la hoja de 2017, P3 (SOP laxa) | hecho |
| DL5-12 | Glitches por simulación (estáticos y dinámicos) | `digital2/analisis.py` | cambios efectivos (sin los de ancho cero); estático = vuelve al valor con ≥ 2 cambios, dinámico = ≥ 3 cambios | `test_cada_riesgo_predicho_se_ve…`, `test_glitch_dinamico…`, `test_los_cambios_de_ancho_cero…` | cada riesgo predicho por el análisis lógico se ve al simular; la cubierta arreglada no da glitches con retardos al azar | hecho; **no encontrar glitches no demuestra que no haya riesgos** |
| DL5-13 | SOP sin riesgos estáticos → sin glitches en cambios de una variable | — | — | `test_sop_sin_riesgos_no_da_glitches…` (> 500 transiciones con retardos al azar) | **muestral**: no es una demostración | observado |
| DL5-14 | Simulación del circuito del editor | `digital_lab.simular_con_retardos`, `puente.desde_plano` | un retardo común y, opcionalmente, retardos por puerta (`and1=2, not1=3/5`, por id del esquema) | `test_fachada_simulacion…`, `test_retardos_por_puerta`, `test_vista_temporizacion` | — | hecho; los retardos no se guardan en el diseño |
| DL5-15 | Vista «Temporización» y forma de onda de cinco valores | `ui/digital_check_view.py`, `ui/digital_onda5.py` | texto (cambios, glitches, digest) y ondas: 0/1 líneas, `X`/`U` banda rayada rotulada, `Z` línea a media altura rotulada; resumen accesible en texto | `test_vista_temporizacion`, `test_geometria_de_la_onda…` (geometría exacta), `test_widget_de_onda_pinta…` (píxeles), `test_vista_muestra_la_onda` | — | hecho (offscreen); sin cursores ni zoom (§7.4, núcleo de gráficas compartido) |
| DL5-16 | Riesgos de una transición (uno o varios cambios a la vez) **para cualquier retardo**: estáticos, dinámicos, carreras y oscilaciones | `digital2/carreras.py` (`carreras`, modelo de carreras binario GMW: cualquier subconjunto de elementos excitados cambia en cada paso; búsqueda exhaustiva del grafo de estados y camino más largo por componentes fuertemente conexas) | dos modelos: retardo solo en las puertas (cables ideales) o también en cada pin; las entradas que cambian llegan en cualquier orden; retardos **inerciales** (un impulso de transporte que sobrevive a una entrada que ya volvió queda fuera del modelo); MUX2 atómico; sin tres estados; topes `MAX_ESTADOS` = 200 000 y `MAX_EXCITADOS` = 12 → `DomainError` | `test_x_y_no_x_por_direcciones`, `test_abc_…`, `test_dinamico_…`, `test_simulacion_nunca_supera_el_analisis` (150 circuitos × 6 retardos aleatorios, con y sin retardos de cable), `test_latch_nor_carrera_y_oscilacion`, `test_entradas_no_validas_y_topes`; **casos oficiales** `PURDUE270-PQ6-4/5`, `PURDUE270-LQ6-4/5` | motor de eventos (inercial) con retardos y desfases al azar: nunca ve más cambios que el máximo ni un final no previsto (cota contrastada, no demostrada); rejilla de retardos que **alcanza** el máximo en A'B + AC y en un riesgo dinámico (3 cambios); análisis por cubiertas de `hazards.py` en SOP con un cambio (coinciden en todas las transiciones probadas) | hecho; el máximo es exacto **respecto al modelo**, alcanzado con retardos reales solo en los circuitos con nombre |
| DL5-17 | Riesgo de **función** frente a riesgo **lógico** | `carreras.cambios_de_funcion` (máximo de cambios de la función a lo largo de los órdenes de llegada, programación dinámica sobre subconjuntos) | solo sin realimentación | `test_funcion_estatica_coincide…` (180 transiciones), `test_abc_un_cambio_y_varios` | caracterización clásica del riesgo estático de función (alguna celda del cubo de la transición tiene el otro valor) | hecho; para el dinámico no hay oráculo independiente (solo paridad y cota) |
| DL5-18 | Simulación ternaria (Eichelberger, algoritmos A y B) | `carreras.ternario` | valores 0/1/X con las tablas IEEE (que son la extensión ternaria exacta de AND/OR/XOR/NOT y del MUX2) | `test_ternario_coincide_con_carreras_con_cables` (160 circuitos al azar), latch NOR | coincide con las carreras **con cables** en todos los casos probados (A = X ⇔ la red puede moverse; B = el valor final si es único); con cables ideales es conservadora (p. ej. NAND(X', X) al bajar X) | hecho; la equivalencia general es un resultado de la literatura que aquí solo se contrasta |
| DL5-19 | Análisis de transición del circuito del editor | `digital_lab.analizar_transicion`; botón «Analizar transición» en «Temporización» | `desde`: todas las entradas; `hasta`: solo las que cambian; constantes fijas | `test_fachada_y_vista_analizan_una_transicion` | — | hecho (offscreen) |
| DL5-20 | Buffer de tres estados en el editor y bus compartido | `esquema.py` (`BUFIF1`/`BUFIF0`, nodo plano `BUS` para etiquetas con varias fuentes de tres estados), `drc.py` (DRC-13 informativo; DRC-03 si una fuente del bus no es de tres estados), `puente.desde_plano`, paleta y dibujo en `ui/digital_editor.py` | pin 0 dato, pin 1 habilitación; solo varias salidas de tres estados comparten red; la tabla de verdad y el motor certificado no lo admiten (mensaje) | `test_dl5_tres_estados_editor.py` (10 pruebas) | bus de 3 buffers frente a `resolved` de IEEE 1164 escrito en la prueba, **todas** las 64 combinaciones; cada capa (aplanado y DRC) detecta sola el cortocircuito | hecho (offscreen) |
| DL5-21 | `X`/`Z` en vivo en el lienzo | `DigitalDesign.evaluar5` (motor ampliado, retardo 0), `live_value` y pintado del editor | se usa con circuitos de tres estados; `X`/`U` en rojo de error, `Z` discontinuo, rótulo «= X/Z» | `test_lienzo_coloca_dibuja_y_muestra_x_y_z_en_vivo` | píxeles del cable en conflicto (rojo) frente a un 1 limpio (sin rojo) | hecho (offscreen) |
| DL5-22 | Exportar VCD | `digital2/vcd.py` (`a_vcd`), `digital_lab.exportar_vcd`, botón «Exportar VCD…» | IEEE 1364 §18; `U` → `x`; escala mínima que hace enteros los instantes; lo de t = 0 en `$dumpvars`; determinista | `test_dl5_vcd.py` (8 pruebas: bus con U/X/Z y tiempos fraccionarios, 60 circuitos aleatorios, nombres, errores) | lector escrito en la prueba desde la gramática (que también rechaza VCD mal formados): en cada instante y punto medio, el mismo valor que la traza | hecho; sin visor de terceros |
| DL5-23 | Retardos guardados en el diseño | `DigitalDesign.set_delay` (`retardo`: `[tplh, tphl]`, `digital-design/2`), `puente.desde_plano`, `digital_lab.guardar_retardos`, botón «Guardar en el diseño» | precedencia: «por puerta» > guardado > común; todo o nada al guardar | `test_retardos_guardados_en_el_diseno…`, `test_json_ida_y_vuelta_y_v2`, `test_vista_guarda_retardos…` | glitch de A'B + AC que aparece y desaparece con el retardo guardado | hecho |
| DL5-24 | Cota de cambios con retardos de **transporte** | `carreras.cambios_transporte` (máximo de cambios de la función sobre todas las intercalaciones de los cambios de sus entradas; con cables ideales, los pines de una misma red avanzan juntos) | sin realimentación; es una **cota**, no el máximo exacto | `test_transporte_supera_al_inercial…`, `test_ninguna_simulacion_de_transporte_supera_la_cota` (80 circuitos × 5 retardos, con y sin cables), `test_cota_de_transporte_distingue_cables_ideales` | contraejemplo real (MUX2 + OR) donde el transporte da 3 cambios y el inercial 1, alcanzado con retardos concretos; búsqueda previa: ninguna de ~58 000 observaciones supera la cota | hecho |
| DL5-25 | **Drenador abierto** y resistencia de **pull-up** (AND cableado) | `valores.drenador_abierto`, `Puerta.od`, `Circuito.pullup` (red en `Z` → `1`, el `H` débil leído con `to_X01`), `PULLUP` y `NAND_OD`/`NOT_OD` en el editor, salidas compartidas por etiquetas | sin valores débiles: solo la regla «nadie la fija → 1»; `X` sigue siendo `X` | `test_drenador_abierto_y_pullup_en_el_motor` (16 entradas × con/sin pull-up), `test_and_cableado_en_el_editor_y_drc`, `test_lienzo_coloca_pullup…` | AND cableado frente al oráculo de la prueba (AND de las NAND); **casos oficiales** Purdue PQ6/LQ6 1–3 | hecho |

## 3. Mutaciones

Script temporal no versionado (`run.sh` en el directorio de trabajo): cada mutación se aplica,
se ejecutan `test_dl5_motor`, `test_dl5_riesgos`, `test_dl5_ui_temporizacion` y la validación
oficial, y se restaura el fichero. Primera vuelta: **13 de 13 detectadas** (3 sobrevivían a la primera tanda
y obligaron a añadir pruebas: transporte con tplh ≠ tphl, retardo hacia `X`, cambios de ancho
cero):

AND con `U` antes que `0`; resolución sin contención; buffer deshabilitado que conduce;
inercial que anula lo que madura en el mismo instante; transporte sin anular lo posterior;
hacia `X` el retardo mayor; ventana no laxa que no invalida; ventana laxa sin tratar como `X`
la entrada que cambia; consenso que conserva el literal de la variable; cobertura con «o» en
vez de «y»; glitch estático que exige 3 cambios; cambios efectivos con el primer valor del
instante; entradas del esquema siempre a 0. (Las dos mutaciones de la ventana corresponden al
modelo por eventos de la primera vuelta, que se sustituyó.)

Segunda vuelta (modelo de ventana por historia, MUX2, retardos por puerta, onda): **7 de 7
detectadas** — «fija» sin exigir tpd de estabilidad; «fija» con < en vez de ≤; sin el punto
de control en c + tcd; no laxa que no exige entradas fijas; MUX2 sin el caso de datos
iguales con selección desconocida; tplh/tphl intercambiados al leer los retardos por puerta;
la onda dibuja los tramos de ancho cero.

Tercera vuelta (`carreras.py`, script temporal en el directorio de trabajo): **8 de 11
detectadas** — un solo ganador por paso (sin oscilación en el latch); sin detectar
oscilaciones; función sin contar cambios; cables ignorados; umbral de «de función»; entradas
que cambian todas juntas; algoritmo B con los valores iniciales; camino más largo desactivado.
Sobreviven 3 **equivalentes** (se razona por qué, no se prueba): umbral estático ≥ 1 en vez de
≥ 2 y dinámico ≥ 2 en vez de ≥ 3 (con el mismo valor inicial y final el número de cambios es
par, y con distinto, impar); y el algoritmo A sin la unión con `X` (partiendo de un estado
estable y con puertas monótonas, f(s) solo puede dar el valor anterior o `X`).

Cuarta vuelta (tres estados, VCD, retardos guardados): **11 de 11 detectadas** tras añadir
una prueba (en la primera tanda sobrevivían 2: la comprobación de «todas las fuentes son de
tres estados» del aplanado y la del DRC se tapaban una a otra; ahora se prueba cada capa
sola): aplanado que acepta cualquier fuente compartida; DRC que no mira las fuentes del bus;
puente que no une los buffers en la red del bus; `Z` exportado como `x`; sin plegar t = 0;
escala de tiempo mal calculada; nodo `BUS` con retardo 1 en el camino crítico; cable en
conflicto sin color de error; retardo negativo aceptado; retardo guardado ignorado; tabla de
verdad que acepta tres estados.

Quinta vuelta (transporte, drenador abierto, pull-up): **8 de 9 detectadas** — red con
pull-up que no sube; drenador abierto que conduce el 1; drenador abierto que no puede
compartir red; sin registrar el pull-up en t = 0; cota de transporte que no cuenta los
cambios; puente que olvida el pull-up o el drenador abierto; tabla de verdad que acepta el
drenador abierto. Sobrevive 1 **equivalente** (razonado): con cables ideales, contar los
pines de una misma red por separado no cambia la cota, porque el valor se calcula con la
posición de la red y el pin repetido no añade cambios.

## 4. Lo que no está demostrado

- **Sin CI.** El workflow `.github/workflows/digital.yml` (ahora con los ficheros de DL-5) no
  ha llegado a ejecutarse en ningún sistema (los runs se cancelan sin máquina asignada).
  Probado solo en Linux x86-64.
- La equivalencia con el motor certificado es exhaustiva solo en el alcance finito de DL5-09
  (circuitos de 1 y 2 puertas sobre 2 entradas); fuera de él, muestral.
- Casos oficiales: **35**: 12 de 6.004, 18 de Purdue ECE 270 (2019) y 5 de Maine ECE 275 (notas de clase); los de 6.004 son T04 P5, T06 P4, T11 A y la hoja de 2017, P3. En
  T04 P5 el esquema y los instantes se leyeron sobre la figura; T06 P4 y T11 A son respuestas
  en texto convertidas en comprobaciones (la conversión es nuestra). En T06 P4.D/E/G las cotas
  oficiales son suficientes y el motor da una frontera exacta algo menor cuando tcd > 0 (ver
  `DIGITAL_VALIDACION_OFICIAL.md`). La regla de T11 A habla de contención; con ninguna
  habilitación el bus flota (`Z`), cosa que la respuesta oficial no trata.
- Riesgos de transiciones (`carreras.py`): el máximo es exacto **respecto al modelo de
  carreras binario con retardos inerciales**; que la simulación nunca lo supere se ha
  contrastado (150 circuitos × 6 retardos), no demostrado, y que se **alcance** con retardos
  concretos solo se ha comprobado en circuitos con nombre. Con retardos de **transporte** sí
  puede haber más cambios (contraejemplo real en DL5-24); para ellos hay una **cota**
  (`cambios_transporte`) que ninguna simulación ha superado, sin demostración, y que no
  siempre se alcanza. La relación ternario ↔ carreras con cables se
  contrasta en 160 circuitos, sin demostrarla. El riesgo dinámico de función no tiene oráculo
  independiente. Hay **un** caso oficial de varios cambios a la vez (Purdue, examen B, 16: XOR
  con NAND, riesgo estático de 1). **Ningún** caso oficial tiene como respuesta un riesgo
  dinámico concreto: lo más cerca es la afirmación de Maine («solo los circuitos de más de
  dos niveles pueden tener riesgos dinámicos»), comprobada en un alcance finito (sin
  dinámicos en todas las SOP/POS de 1–3 términos sobre 3 variables) y con un circuito propio
  de tres niveles que sí lo tiene; ese circuito no es oficial. Búsquedas del 2026-11-29 sin
  más resultado: apuntes sin solución, preguntas de pago o de usuarios. Los cronogramas oficiales
  (3) se leyeron sobre las imágenes, uno manuscrito. Circuitos grandes: `DomainError` por tope
  de estados (crecimiento exponencial).
- Tres estados en el editor (DL5-20): el bus se comprueba frente a `resolved` en las 64
  combinaciones de tres buffers; el dibujo, solo por píxeles en un caso (sin imagen de norma).
  Solo salidas de **tres estados** o de **drenador abierto** pueden compartir red (por
  etiquetas). El pull-up se modela sin valores débiles (red sin conductor que la fije → `1`);
  la mezcla de una salida tótem con un pull-up da el valor de la tótem. El drenador abierto
  se coloca desde la paleta (NAND y NOT) o con `set_od`; no hay diálogo de propiedades para
  cambiarlo en una puerta ya colocada. La
  tabla de verdad, la equivalencia, el banco, la ATPG, los costes y el motor certificado
  rechazan estos circuitos (con mensaje); el análisis de transiciones también.
- VCD (DL5-22): validado con un lector **escrito en la prueba** a partir de la gramática de
  IEEE 1364 §18, no con un visor de terceros (instalar `pyvcd` fue denegado en este entorno);
  no se ha abierto en GTKWave. `U` se exporta como `x` (VCD no tiene `U`). En este entorno
  no hay ningún lector VCD instalado (ni iverilog, ni GTKWave, ni bibliotecas de Python).
- Convenios propios sin tabla oficial: buffer de tres estados con habilitación desconocida
  (`X`, el conservador: IEEE 1164 no define buffers; Verilog daría valores débiles `L`/`H`,
  que este motor no tiene) y MUX2 con datos desconocidos.
- Fuera de esta fase: camino crítico dibujado sobre el esquema, paso a paso y
  retroceso (DL-7); setup/hold, skew y metaestabilidad (DL-8); consumo dinámico; el resto de
  exportaciones de DL-10 (imagen, informes); esquinas mínimo/típico/máximo por puerta (solo hay
  tcd/tpd en el modelo de ventana).
