# Diseño Digital, fase DL-5 (motor ampliado): matriz de trazabilidad

Fecha: 2026-11-29. Rama: `claude/determined-goldberg-40feca`.
Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Modo con retardos, valores `X/Z/U`, buffers de
tres estados, `digital-trace/2`, equivalencia con el motor certificado, glitches y riesgos.
Cubre R2 avanzado.» Diseño en §7.1 (motor nuevo y opcional **al lado** del certificado, otro
*schema* de traza, certificado contra el motor ideal) y §7.5 (riesgos y glitches).

**Estado: DL-5 hecha en su alcance de dominio, con una vista de texto; no certificada (sin CI
de GitHub).** El motor certificado F8-Q (`domain/circuits/digital/`) **no se toca**: el
ampliado está en `src/academic_core/domain/digital/digital2/` y los riesgos en
`domain/digital/boolean/hazards.py`. Fachada: `application/digital_lab.py` (`riesgos`,
`simular_con_retardos`); interfaz: subpestaña «Temporización» de la pestaña «Comprobación»
(`ui/digital_check_view.py`).

## 1. Comprobaciones (local, Linux x86-64, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl5_motor.py tests/test_dl5_riesgos.py tests/test_dl5_ui_temporizacion.py -p no:cacheprovider` | 159 passed (146 + 10 + 3) |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` | 276 passed, 2 xfailed (las 2 discrepancias de siempre) |
| Todo el laboratorio digital, `tests/test_dl*.py` (24 ficheros, `-n 4`, offscreen) | 1041 passed, 2 xfailed, en 2 de 2 ejecuciones |
| Motor certificado, `tests/test_f8q*.py` (8 ficheros, `-n 4`) | 577 passed; `git diff -- src/academic_core/domain/circuits` vacío |
| `ruff check` de los ficheros nuevos y tocados | limpio |
| Mutaciones manuales (§3) | 13 de 13 detectadas |

## 2. Matriz

| Id | Elemento del alcance | Implementación | Supuestos / convenio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| DL5-01 | Valores `U X 0 1 Z` y puertas de N entradas | `digital2/valores.py` | IEEE 1164 restringido a 5 valores; `Z` en una entrada se lee `X`; N entradas = pliegue de la tabla de 2 | `test_tablas_de_dos_entradas…`, `…n_entradas…` (todas las combinaciones hasta 4 entradas) | tablas del **cuerpo oficial** de `std_logic_1164` (IEEE P1076 WG, copia de GHDL, SHA-256 en la prueba), transcritas | hecho |
| DL5-02 | Varios conductores por red (resolución) | `valores.resolver`, `motor.Simulador._resolver` | `resolved` de IEEE 1164 (sin valores débiles) | `test_resolucion_igual…` (hasta 4 conductores), `test_bus_con_dos_buffers…` | función `resolved` oficial reproducida en la prueba | hecho |
| DL5-03 | Buffers de tres estados | `valores.triestado` (`BUFIF1`, `BUFIF0`), `Puerta` | **convenio propio**: `en` = `X`/`Z` → `X`, `en` = `U` → `U` (Verilog daría `L`/`H` débiles) | `test_buffer_de_tres_estados…`, bus de dos buffers (16 casos) | resolución oficial | hecho en el dominio; **no hay elemento de tres estados en el editor** |
| DL5-04 | Retardo inercial | `motor._reevaluar` | un pendiente por conductor; impulso de ancho < retardo se filtra, = retardo pasa (como VHDL) | `test_inercial_filtra…` (anchos 1–8 × retardos 0–5) | enumeración del criterio de ancho | hecho |
| DL5-05 | Retardo de transporte | `motor._reevaluar` | borra los pendientes del conductor en su instante o después (`transport` de VHDL) | `test_transporte_deja_pasar…`, `test_transporte_anula_lo_programado…` | enumeración | hecho |
| DL5-06 | tplh / tphl distintos; hacia `X/U/Z` el menor | `Puerta.retardo` | declarado | `test_retardos_de_subida_y_bajada…`, `test_el_cambio_a_desconocido…` | — | hecho |
| DL5-07 | Modelo de ventana tcd/tpd (6.004), puertas laxas y no laxas | `motor._ventana` | no laxa: `X` a tcd de cualquier cambio de entrada y valor a tpd si todas las entradas son válidas; laxa: en la ventana la entrada que cambia cuenta como `X` | `test_ventana_cambia_solo_entre…` (200 DAG), `test_laxa_es_valida_al_menos…` (150), `T04-P5-NOLAXA/LAXA` | caminos tcd/tpd por programación dinámica en la prueba; **figura oficial** de 6.004 | hecho |
| DL5-08 | `digital-trace/2` (JSON canónico, digest, ida y vuelta) | `motor.Traza` | guarda también los cambios de ancho cero (ciclos delta) | `test_traza_json_ida_y_vuelta…` | — | hecho; **sin repetición paso a paso ni retroceso** (DL-7) |
| DL5-09 | Equivalencia con el motor certificado (§7.1) | `puente.desde_certificado`, `desde_plano` | retardo 0 y solo 0/1 → mismos valores asentados en cada instante de estímulo | 120 circuitos aleatorios (1–4 entradas, 1–11 puertas de las 7 clases, aridad 1–3, estímulos alternante y patrón) + un esquema del editor | el motor F8-Q, sin tocarlo | hecho en esa muestra; no es una demostración |
| DL5-10 | Bucles y topes | `MAX_DELTA`, `MAX_EVENTOS` | bucle de retardo 0 → `INVALID_CYCLE`; `ejecutar(hasta=…)` para osciladores | `test_bucle_de_retardo_cero_y_oscilador…` (periodo 6 con 3 etapas de retardo 1) | periodo = 2 × suma de retardos | hecho |
| DL5-11 | Riesgos estáticos en SOP/POS y término de consenso | `boolean/hazards.py` | un solo cambio de entrada; sobre la cubierta tal como se escribe | `test_riesgos_iguales_que_la_fuerza_bruta…` (400 SOP y 400 POS al azar), clásicos, entradas inválidas | fuerza bruta término a término con `evaluate`; tabla de verdad del arreglo | hecho |
| DL5-12 | Glitches por simulación (estáticos y dinámicos) | `digital2/analisis.py` | cambios efectivos (sin los de ancho cero); estático = vuelve al valor con ≥ 2 cambios, dinámico = ≥ 3 cambios | `test_cada_riesgo_predicho_se_ve…`, `test_glitch_dinamico…`, `test_los_cambios_de_ancho_cero…` | cada riesgo predicho por el análisis lógico se ve al simular; la cubierta arreglada no da glitches con retardos al azar | hecho; **no encontrar glitches no demuestra que no haya riesgos** |
| DL5-13 | SOP sin riesgos estáticos → sin glitches en cambios de una variable | — | — | `test_sop_sin_riesgos_no_da_glitches…` (> 500 transiciones con retardos al azar) | **muestral**: no es una demostración | observado |
| DL5-14 | Simulación del circuito del editor | `digital_lab.simular_con_retardos`, `puente.desde_plano` | un retardo común (`tplh = tphl`) para todas las puertas desde la interfaz; por puerta solo desde el dominio (`retardos`) | `test_fachada_simulacion…`, `test_vista_temporizacion` | — | hecho; **sin retardos por puerta en la interfaz** |
| DL5-15 | Vista «Temporización» | `ui/digital_check_view.py` | salida en texto (cambios, glitches, digest) | `test_vista_temporizacion` (offscreen) | — | hecho; **sin forma de onda con `X/Z`** (§7.4) |

## 3. Mutaciones

Script temporal no versionado (`run.sh` en el directorio de trabajo): cada mutación se aplica,
se ejecutan `test_dl5_motor`, `test_dl5_riesgos`, `test_dl5_ui_temporizacion` y la validación
oficial, y se restaura el fichero. **13 de 13 detectadas** (3 sobrevivían a la primera tanda
y obligaron a añadir pruebas: transporte con tplh ≠ tphl, retardo hacia `X`, cambios de ancho
cero):

AND con `U` antes que `0`; resolución sin contención; buffer deshabilitado que conduce;
inercial que anula lo que madura en el mismo instante; transporte sin anular lo posterior;
hacia `X` el retardo mayor; ventana no laxa que no invalida; ventana laxa sin tratar como `X`
la entrada que cambia; consenso que conserva el literal de la variable; cobertura con «o» en
vez de «y»; glitch estático que exige 3 cambios; cambios efectivos con el primer valor del
instante; entradas del esquema siempre a 0.

## 4. Lo que no está demostrado

- **Sin CI.** El workflow `.github/workflows/digital.yml` (ahora con los ficheros de DL-5) no
  ha llegado a ejecutarse en ningún sistema (los runs se cancelan sin máquina asignada).
  Probado solo en Linux x86-64.
- La equivalencia con el motor certificado se comprobó en 120 circuitos aleatorios y un
  esquema, no para todos los circuitos.
- Casos oficiales: solo **dos** (tutorial 4 de 6.004, P5, puertas no laxas y laxas), y el
  esquema y los instantes se leyeron sobre la figura (lectura nuestra). No hay caso oficial de
  riesgos estáticos con consenso ni de tres estados (las soluciones encontradas de la U. de
  Washington exigen inicio de sesión; el resto eran apuntes sin solución).
- Fuera de esta fase: riesgos dinámicos por análisis lógico y riesgos de varios cambios a la
  vez (solo se observan simulando), camino crítico dibujado sobre el esquema, paso a paso y
  retroceso (DL-7); setup/hold, skew y metaestabilidad (DL-8); consumo dinámico; exportar VCD
  (DL-10); esquinas mínimo/típico/máximo por puerta (solo hay tcd/tpd en el modelo de
  ventana); elemento de tres estados y `X/Z` en el editor y en la forma de onda.
