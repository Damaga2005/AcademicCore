# Gate: CI-9 ola 30 — excursión y slew exactos sobre el netlist real del OTA

Fecha: 2026-10-25 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Código:
`circuits/filtros_mna_s.py`, `circuits/filtros_opamp.py`,
`circuits/filtros.py`; servicio `application/engineering.py` (`filtro`) y
diálogo «Filtros…» (`ui/engineering.py`). Rama:
`claude/zealous-brown-h5q3fu`.

Cierra el primer punto de §2 de `GATE-CIRCUITS-LAB-CI9-29.md`: la excursión
y el slew exactos de la ola 29 eran de la `H(s)` **de diseño**, no del
netlist con `ota_ro`/`ota_gbw`. La ola 30 añade la función de red racional
del MNA real y calcula sus extremos exactos, con el muestreo como contraste.
No cierra CI-9.9 ni convierte C-08 en COMPLETO: sigue **PARCIAL** por lo que
se enumera en §2.

## 1. Matriz

| Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|
| Función de red del MNA | `MnaS.funcion_de_red(salida, fuente="V1", escala=None)`: determinante de `G + s·C` y numerador de Cramer en `m = reactivos + 1` puntos de una circunferencia; coeficientes por DFT inversa; normaliza por el mayor coeficiente del denominador; `SistemaSingular` si el determinante se anula en un punto | `test_funcion_de_red_coincide_con_el_mna_directo`: en el biquad gm-C con `ro=1e5`, `gbw=1e7`, la función coincide con `mna.resuelve` en 13, 137, 731, 2731 y 9127 Hz con error relativo ≤ `1e-25`; manualmente el error observado es ~`1e-49` en 10–1000 Hz y `4,6e-44` en 40 kHz | Hecho (dos algoritmos sobre las mismas ecuaciones de Kirchhoff; ver §2) |
| Contraste de la reconstrucción | `_tf_coincide_con_mna`: evalúa la función reconstruida y el MNA directo en los 60 puntos de la rejilla **y en sus puntos medios geométricos**, con tolerancia `1e-25` relativa | `test_funcion_de_red_coincide_con_el_mna_directo` comprueba que la puerta acepta la función buena y **rechaza** la misma con el numerador duplicado; `test_la_puerta_rechaza_una_reconstruccion_que_no_es_la_del_mna` duplica el numerador en los cinco radios que prueba `_tf_real_de_mna` y comprueba que la etapa se declara sin función de red (`tf is None`, motivo «no coincide») | Hecho (la puerta y su punto de llamada; mutar la llamada a `if True` ahora falla, ver §4) |
| Extremos exactos de la cascada real | `_extremos_cascada_real`: para la salida de cada etapa, `∏ A_j/B_j` (excursión) y `x·∏ A_j/B_j` (slew) con `x = ω²`; la derivada logarítmica se evalúa **por etapas** (no se expande el producto, que con `gbw` sube de grado y se cancela); raíces por cambio de signo en rejilla logarítmica de 2048 puntos + bisección; guarda densa de 4096 puntos que anula el resultado si ve más (falla cerrado); exige `A_j/B_j > 0` en toda la rejilla y lanza `EntradaInvalida` si hay un cero o un polo | `test_el_netlist_real_da_excursion_y_slew_distintos_del_diseno` (n=2, `ro=1e5`, `gbw=1e7`): exacto de diseño 0,9999999987 V y exacto real 0,728499528 V, ambos en 10 Hz; `test_la_guarda_densa_rechaza_un_maximo_que_la_derivada_no_vio` (guarda 0,6 > 0,5 → `None`); `test_un_cero_del_netlist_real_en_la_banda_no_se_certifica` (cero en `x = 2` con rejilla `[1, 2, 4]` → `EntradaInvalida`, y `analiza_opamps` lo declara sin fila real y con el diseño intacto) | Hecho para las etapas que la guarda certifica; la rama de cero/polo se ejerce con una `H(s)` sintética, no con un filtro físico (ver §2) |
| Muestreo con las etapas reales delante | El producto `delante` del muestreo usa las TFs **reales** de las etapas anteriores (`_producto_tfs`) cuando están disponibles, no las de diseño | `test_el_muestreo_de_la_segunda_etapa_usa_las_tfs_reales` (n=4, `ro=1e6`, `gbw=1e7`): la muestra de la etapa 2 (0,9321636993 V) coincide con su exacto real (≤ `1e-20` relativo) y **no** con el valor que daría el producto de diseño (0,9791417146 V) | Hecho (regresión de un defecto encontrado en la ola 30) |
| Composición del slew | `sr_necesario = max(muestreo, exacto de diseño, exacto real)`; `sr_real` solo se acepta si **todas** las etapas certifican su slew; si una no, `sr_real = None` y `real_motivo` lo declara | `test_sr_real_solo_se_acepta_si_todas_las_etapas_lo_certifican`: con el netlist real sustituido por valores conocidos (5 V, `1e9 V/s`) el necesario sube a `1e9`; con la última etapa sin slew, `sr_real is None` y el motivo dice «no se certificó» | Hecho (la composición se prueba con valores inyectados; ver §2) |
| Filas y verificación | Filas «(out, exacta real)» junto a «(out, exacta)» y a la muestreada; el detalle del slew lleva `diseño = …` y `real = …`; el máximo de Vsat incluye `excursion_real` | `test_el_netlist_real_da_excursion_y_slew_distintos_del_diseno`: la verificación de slew contiene `real = 4713,095… V/s`; `test_el_servicio_lleva_ro_y_gbw_del_ota`: el servicio acepta `100 kOhm` y `10 MHz`, estado `SOLVED` y la fila «exacta real» es menor que la de diseño | Hecho |
| Sin modelo no ideal | El camino real solo se activa con `ota_model is not None` (es decir, con `ota_ro` u `ota_gbw`); sin ellos se mantiene el exacto de diseño y no se emite fila real | `test_sin_ota_ro_ni_gbw_no_se_activa_el_netlist_real`: `excursion_real == ()`, `sr_real is None`, `real_motivo == ""` y `excursion_exacta` sigue | Hecho |
| Activación | El análisis de excursión/slew sigue pidiéndose con `ota_sr`/`ota_vsat`; `ota_ro`/`ota_gbw` solos cambian la respuesta (fila de contraste GBW) pero no activan el análisis de salida | Lectura del código (`pide_op` en `filtros.py`) y las pruebas de la ola 29, que no cambian | Decisión declarada (no es una omisión) |

## 2. Lo que la ola 30 **no** demuestra

- **La función de red no es un oráculo independiente**: sale de la misma
  matriz MNA y de la misma eliminación (`_elimina`) que `resuelve`; se
  contrastan **dos algoritmos** (Cramer + DFT inversa frente a eliminación
  con término independiente), no dos modelos físicos. Además la DFT se
  evalúa en `reactivos + 1` puntos, así que la exactitud depende del
  redondeo de 50 cifras: se observó ~`1e-49` en 10–1000 Hz y `4,6e-44` en
  40 kHz, no exactitud simbólica.
- **El máximo real se certifica solo si la guarda lo ve**: el aislamiento
  por cambio de signo de la derivada logarítmica puede perder dos extremos
  dentro de una celda de la rejilla; la guarda de 4096 puntos lo detecta
  solo si cae cerca de un punto de guarda. Si no lo ve, el resultado se
  acepta. No es una demostración por Sturm del máximo real (a diferencia de
  las bandas de la ola 25, que sí lo son para la `H(s)` de diseño).
- **La composición `max(muestreo, diseño, real)` no se ejerció con un OTA
  físico que pegue más que el diseño**: en todos los modelos probados
  (`ro` de `1e3` a `1e6`, `gbw` de `1e6` a `1e7`) el exacto real es menor
  que el de diseño, así que el máximo lo fija el diseño. La regla se prueba
  inyectando valores en `_extremos_cascada_real`; no hay evidencia de que
  exista un caso físico donde `sr_real` domine.
- **La guarda de la puerta es muestral**: `_tf_coincide_con_mna` compara en los
  60 puntos de la rejilla y en sus puntos medios; una función de red que
  discrepe **solo** entre esos puntos no se detectaría. La mutación `if True`
  en la llamada sí se detecta ahora (la prueba duplica el numerador en los
  cinco radios), pero eso no convierte la comprobación en una igualdad
  simbólica.
- **Límite de esta ola**: el camino real de la ola 30 cubría solo el OTA
  (`ota_ro`/`ota_gbw`, netlist gm-C); `OpAmpReal` (`gbw`/`ro`/`cmrr`) quedaba
  fuera. La ola 31 añade un segundo netlist y el camino exacto para ese
  macromodelo, pero su gate es **PARCIAL**, no un cierre certificado (ver
  `GATE-CIRCUITS-LAB-CI9-31.md`).
- **La rama de cero o polo en la banda se ejerce con una `H(s)` sintética**
  (`(s² + x)/(s² + 3s + 1)` con el cero en un punto de la rejilla), no con un
  filtro físico que tenga ese cero o polo dentro de la banda: se prueba que
  la exigencia `A_j/B_j > 0` lanza `EntradaInvalida` y que `analiza_opamps`
  lo declara sin fila real, pero no que exista un filtro real en ese caso.
- **El slew sigue siendo una cota de régimen senoidal**, `máx 2πf·|Vout|`,
  no una transitoria; `Vsat` es simétrica y constante; hay un solo
  `ota_sr`/`ota_vsat` para todos los OTAs. Nada de esto cambia en la ola 30.
- **Coste**: el camino real no está optimizado. Medido en esta máquina, el
  análisis completo pasa de 0,49 s a 1,35 s (n=2, `ro=1e5`, `gbw=1e7`) y de
  1,01 s a 2,19 s (n=4, `ro=1e6`, `gbw=1e7`) al añadir `ota_model`. La
  rejilla de la derivada es 2048 y la guarda 4096, fijas.
- **CI-9.9** sigue abierto (verificación independiente de osciladores de RF
  y de cristal). **C-08** sigue **PARCIAL**.

## 3. Comprobaciones ejecutadas

Local, Windows, Python 3.14, pytest 9.1.1. `PYTHONPATH=src`,
`QT_QPA_PLATFORM=offscreen`.

| Comando | Resultado observado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_reales.py -q` | **35 passed** (3:06, sobre el contenido final del fichero) |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_opamp.py -q --collect-only` | 16 pruebas (todas incluidas, sin fallos, en la corrida de los siete ficheros) |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros.py tests/test_circuits_ci9_filtros_reales.py tests/test_circuits_ci9_filtros_opamp.py tests/test_circuits_ci9_filtros_lc.py tests/test_circuits_ci9_filtros_ceros.py tests/test_circuits_ci9_filtros_pa_pb.py tests/test_circuits_ci9_filtros_sc.py -q` | **155 passed, 2 skipped** (5:59). El docstring del módulo de `_reales.py` se retocó después de esa corrida (solo texto); el fichero se volvió a correr solo: 35 passed |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_reales.py -k "funcion_de_red or netlist_real or segunda_etapa or guarda_densa or sin_ota_ro or sr_real_solo or servicio_lleva_ro or puerta_rechaza or cero_del_netlist" -q` | **9 passed** (36,4 s) |

No ejecutados en local:

- `tests/test_circuits_ci9_filtros_prueba_mc.py` y
  `tests/test_circuits_ci9_filtros_ota_gic.py`: importan `scipy`, que no
  está instalado en este entorno. No se afirma que pasen.
- `tests/test_circuits_ci9_filtros_ngspice.py`: marcado `external`, no se
  ejecutó.
- La suite completa y **CI** no se ejecutaron.

Comprobaciones manuales (no son pruebas de la suite):

- n=2, `ro=1e5`, `gbw=1e7`: exacto de diseño 0,9999999987 V; exacto real
  0,728499528 V; muestra de `out` 0,728499528 V (coincide con el real);
  slew de diseño 6228,324 V/s, real 4713,095 V/s, necesario 6228,324 V/s.
- n=4, `ro=1e6`, `gbw=1e7`: exacto real de la etapa 1 0,95197321 V y de la
  etapa 2 0,93216370 V (ambos en 10 Hz); la muestra de la etapa 2 es
  0,93216370 V (antes del arreglo de `delante` daba 0,97914171 V, el valor
  del producto de diseño); slew real 5066,622 V/s frente a 5615,954 V/s de
  diseño. Tiempo del análisis completo: 2,19 s en la medición final (ver el
  coste en §2).
- `funcion_de_red` frente a `resuelve` en 10, 100, 1000, 10 000 y 40 000 Hz:
  error relativo `1,4e-49`, `1,4e-49`, `8,2e-50`, `1,6e-46`, `4,6e-44`.

## 4. Mutaciones

Se aplicaron una a una al árbol, se corrió la prueba indicada y se restauró
el fichero desde la copia en memoria (`filtros_opamp.py`).

| Mutación | Qué rompe | Resultado |
|---|---|---|
| Quitar `sr = max(sr, sr_real)` | La composición del slew necesario | **Detectada**: `test_sr_real_solo_se_acepta_si_todas_las_etapas_lo_certifican` falla |
| `delante = _producto(etapas, i, s)` (diseño) | El muestreo de una etapa con las anteriores reales | **Detectada**: `test_el_muestreo_de_la_segunda_etapa_usa_las_tfs_reales` falla |
| Quitar la comparación de la guarda densa | El cierre en falso de `_max_cascada_real` | **Detectada**: `test_la_guarda_densa_rechaza_un_maximo_que_la_derivada_no_vio` falla |
| `if True:` en la llamada a `_tf_coincide_con_mna` | El contraste de la reconstrucción con el MNA directo | **Detectada** (tras añadir `test_la_puerta_rechaza_una_reconstruccion_que_no_es_la_del_mna`): la etapa se aceptaría con el numerador duplicado y la prueba falla |
| Quitar la exigencia `A_j/B_j > 0` de `_extremos_cascada_real` | El cierre en falso ante un cero/polo en la banda | **Detectada**: `test_un_cero_del_netlist_real_en_la_banda_no_se_certifica` falla (en vez de declarar, la división por cero revienta) |

**5/5 detectadas** sobre el árbol final (después de retirar el parámetro
muerto `prod` de `_max_cascada_real` y los arrays `ratios`/`prod` que solo lo
alimentaban). No es un conjunto exhaustivo: no cubre el cálculo de la DFT, la
elección del radio, la guarda con una función racional patológica ni la
precisión de la bisección.

## 5. Pruebas nuevas

`test_funcion_de_red_coincide_con_el_mna_directo`,
`test_el_netlist_real_da_excursion_y_slew_distintos_del_diseno`,
`test_el_muestreo_de_la_segunda_etapa_usa_las_tfs_reales`,
`test_la_guarda_densa_rechaza_un_maximo_que_la_derivada_no_vio`,
`test_la_puerta_rechaza_una_reconstruccion_que_no_es_la_del_mna`,
`test_un_cero_del_netlist_real_en_la_banda_no_se_certifica`,
`test_sin_ota_ro_ni_gbw_no_se_activa_el_netlist_real`,
`test_sr_real_solo_se_acepta_si_todas_las_etapas_lo_certifican` y
`test_el_servicio_lleva_ro_y_gbw_del_ota`, todas en
`tests/test_circuits_ci9_filtros_reales.py` (9 nuevas; el fichero pasa de
26 a 35 pruebas).
