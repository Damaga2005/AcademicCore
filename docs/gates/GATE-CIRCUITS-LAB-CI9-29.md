# Gate: CI-9 ola 29 — excursión y slew del OTA

Fecha: 2026-10-25 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Código:
`circuits/filtros.py`, `circuits/filtros_opamp.py`, servicio
`application/engineering.py` (`filtro`) y diálogo «Filtros…»
(`ui/engineering.py`). Rama: `claude/zealous-brown-h5q3fu`.

Cierra, de la lista de §3 de `GATE-CIRCUITS-LAB-CI9-21.md`, el punto del
OTA que seguía abierto: **límite de excursión y slew del OTA**. No cierra
CI-9.9 ni convierte C-08 en COMPLETO: sigue **PARCIAL** por lo que se
enumera en §2.

## 1. Matriz

| Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|
| Excursión del OTA | `ota_vsat` (V) activa el análisis de `analiza_opamps`; la salida de cada etapa se calcula **exacta** con `_extremo_etapa` (extremos de `A(ω²)/B(ω²)` por raíces de la derivada, guarda densa de 2048 puntos) y se muestrea la salida real del netlist gm-C | `test_ota_vsat_insuficiente_y_suficiente_se_declara`: con `ota_vsat=0.01` falla y con `100` pasa; las filas «OTA · excursión etapa i (out, exacta)» existen para las 4 etapas del Butterworth de orden 8 | Hecho en la ola 29 (exacto sobre la `H(s)` de diseño; la ola 30 añade el exacto del netlist real, ver §2) |
| Slew del OTA | `ota_sr` (V/s) compara con `op_info.sr_necesario = max(muestreo real, exacto de diseño)`; el exacto maximiza `ω²·A/B` en la banda | `test_ota_slew_rate_insuficiente_y_suficiente_se_declara`: con `ota_sr=1` falla y con `1e9` pasa; fila «OTA · slew rate necesario» = 5662,94 V/s en el caso de la prueba | Hecho en la ola 29 (cota de régimen senoidal; la ola 30 añade el exacto real) |
| Seguidor del OTA | El netlist gm-C registra un seguidor por etapa (`_ota_1`/`_ota_biquad`), así que `registro["opamps"]` contiene el nudo `out` y el muestreo de excursión/slew ya tiene salida | `test_ota_muestrea_la_salida_y_el_slew_no_es_cero`: la excursión muestreada es exactamente `{out}`, `sr_necesario > 0` y el exacto de cada etapa no es menor que el muestreo | Hecho (no hay tecnologías actuales sin op-amps; ver §4) |
| OTA no ideal | Con `ota_ro`/`ota_gbw` se conservan **las dos** lecturas: la exacta de diseño y la muestreada del netlist real (60 puntos logarítmicos), para que el modelo no ideal no quede oculto por la fila exacta | `disena_filtro(..., ota_ro="1e6", ota_gbw="1e7", ota_sr="1e9", ota_vsat="1e9")`: 4 filas muestreadas + 4 exactas; la muestreada de la etapa 1 da 0,9449 V frente a 0,9999 V de la ideal | Comprobado en el caso citado (no es una cota entre puntos) |
| Etiquetas | Filas y verificaciones usan «OTA · …» con `tecnologia="ota"` y conservan «Op-amp real · …» en el resto | Los tests de la ola 24 siguen pasando sin cambios (`test_slew_rate_y_saturacion_insuficientes_se_declaran`, `test_excursion_exacta_en_la_salida_de_la_etapa`) | Hecho |
| Validación | `ota_sr`/`ota_vsat` solo con `tecnologia="ota"`; con OTA se rechazan `sr`/`vsat` (ambigüedad op-amp/OTA) y `vos`/`ib`/`en`/`in_noise` (el modelo gm-C no los incluye; antes podían devolver un cero falso) | `test_ota_sr_vsat_y_offset_solo_se_admiten_donde_se_modelan`: 8 rechazos con `EntradaInvalida` | Hecho |
| Servicio y diálogo | `ota_sr` y `ota_vsat` en `_extras_filtro` (admite `V/us`) y en la sección OTA del diálogo | `test_el_servicio_lleva_slew_y_vsat_del_ota`: `"1 V/us"` → `1e6 V/s`, `"100 V"` → `100 V`, estado `SOLVED`, fila «OTA · slew rate necesario» presente | Hecho |

## 2. Lo que la ola 29 **no** demuestra

> **Actualizado en la ola 30** (`GATE-CIRCUITS-LAB-CI9-30.md`): el primer
> punto de esta lista (el exacto era solo de la `H(s)` de diseño) queda
> cerrado para el netlist real con `ota_ro`/`ota_gbw` mediante la función de
> red del MNA y sus extremos exactos por la derivada logarítmica por
> etapas. Siguen en pie los demás puntos, y la ola 30 añade sus propios
> límites (la guarda no es Sturm; la composición del máximo real no se
> ejerció con un OTA físico que pegue más que el diseño).

- **La excursión y el slew exactos son de la `H(s)` de diseño**, no del
  netlist con `ota_ro`/`ota_gbw`. Con el modelo no ideal se añade la lectura
  muestreada del netlist real en 60 puntos, pero **no** se certifica el
  máximo entre puntos: si el pico real cayera entre dos muestras, la fila
  exacta no lo vería. La verificación usa `max(muestreo, exacto)`, así que
  es conservadora solo hasta donde llega la rejilla.
- **El slew es una cota de régimen senoidal**, `máx 2πf·|Vout(f)|`, no una
  transitoria: no modela distorsión por slew, asentamiento no lineal,
  limitación de corriente ni recuperación.
- **`Vsat` es simétrica y constante**: no hay recorte por riel positivo y
  negativo distinto, ni oscilación dependiente de la carga, ni límite de
  corriente de salida.
- **Un solo `ota_sr`/`ota_vsat` para todos los OTAs** del filtro; no hay
  valores por etapa ni dispersión.
- **No hay offset, ruido de entrada, CMRR ni PSRR del OTA**. Offset y
  ruido de entrada se **rechazan** con OTA; `cmrr`/`ro` no se usan en el
  netlist gm-C (no se convierten en una fila del OTA) y `ota_ro` es el
  parámetro correcto para la resistencia de salida. No se implementan.
- **El seguidor del OTA** es un op-amp ideal en el netlist, no un modelo
  gm-C de salida diferencial; el muestreo de `out` es la salida de ese
  seguidor.
- **Mutaciones**: se ejecutaron 4 sobre el código nuevo; 3 se detectaron.
  La cuarta pretendía quitar un respaldo `or ["out"]` que resultó **código
  muerto** (el OTA ya registra su seguidor) y se retiró del árbol final; no
  es una prueba de que el muestreo del OTA falle en abierto.
- **CI-9.9** sigue abierto (verificación independiente de osciladores de RF
  y de cristal). **C-08** sigue **PARCIAL**.

## 3. Comprobaciones ejecutadas

Local, Windows, Python 3.14, pytest 9.1.1. `PYTHONPATH=src`,
`QT_QPA_PLATFORM=offscreen`.

| Comando | Resultado observado |
|---|---|
| `python -m pytest tests/test_circuits_ci9_filtros_reales.py -k "ota" -q` | **5 passed** |
| `python -m pytest tests/test_circuits_ci9_filtros_reales.py tests/test_circuits_ci9_filtros_opamp.py -q` | **42 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros.py tests/test_circuits_ci9_filtros_ceros.py tests/test_circuits_ci9_filtros_lc.py tests/test_circuits_ci9_filtros_opamp.py tests/test_circuits_ci9_filtros_pa_pb.py tests/test_circuits_ci9_filtros_reales.py tests/test_circuits_ci9_filtros_sc.py` | **146 passed, 2 skipped** in 360.29s (árbol final, tras retirar el respaldo muerto) |
| `python "C:\Users\dmart\AppData\Local\Temp\opencode\mutar_ota.py"` | **3/4 detectadas** en la corrida original; la no detectada era el respaldo muerto, retirado después (el script final reproduce 3/3) |

No ejecutados en local:

- `tests/test_circuits_ci9_filtros_prueba_mc.py` y
  `tests/test_circuits_ci9_filtros_ota_gic.py`: importan `scipy`, que no
  está instalado en este entorno. No se afirma que pasen.
- `tests/test_circuits_ci9_filtros_ngspice.py`: marcado `external`, no se
  ejecutó.
- La suite completa y **CI** no se ejecutaron.

Comprobación manual (no es una prueba de la suite):

- `disena_filtro("butterworth", "1000", "1", "2000", "40",
  tecnologia="ota", ota_sr="1", ota_vsat="0.01")`: las dos filas de
  verificación del OTA fallan; con `ota_sr="1e9"` y `ota_vsat="1e9"` pasan
  las dos. `sr_necesario = 5662,9385647… V/s`.
- El mismo con `ota_ro="1e6"` y `ota_gbw="1e7"`: se emiten las 4 filas
  muestreadas y las 4 exactas; la muestreada de la etapa 1 es 0,944897… V
  y la exacta 0,999922… V.

## 4. Mutaciones

Se ejecutaron 4 mutaciones sobre el código nuevo (`filtros.py` y
`filtros_opamp.py`). Cada una se aplicó al fichero, se corrió
`tests/test_circuits_ci9_filtros_reales.py -k ota` (5 pruebas) y se
restauró el original byte a byte (`sha256` comprobado antes y después).

| Mutación | Qué rompe | Resultado |
|---|---|---|
| `nudos = ... or []` (quitar el respaldo `out`) | El muestreo cuando `registro["opamps"]` está vacío | **No detectada** (5 passed). Al investigarlo se comprobó que el OTA **sí** registra un seguidor por etapa: el respaldo era código muerto. Se retiró del árbol final; la mutación ya no aplica. |
| `sr_lim = sr_d` (ignorar `ota_sr`) | La verificación de slew del OTA | **Detectada**: 2 pruebas fallan (la del slew y la del servicio) |
| `if False:` en la validación del OTA | El rechazo de `sr`/`vsat`/offset/ruido con OTA | **Detectada**: `test_ota_sr_vsat_y_offset_solo_se_admiten_donde_se_modelan` |
| `sujeto = "de op-amp"` siempre | La etiqueta de la verificación de Vsat | **Detectada**: `test_ota_vsat_insuficiente_y_suficiente_se_declara` |

**3/4 detectadas**. La no detectada no fue un fallo de la prueba: expuso un
supuesto equivocado en el diseño de la ola (el OTA no está «sin op-amps»;
tiene un seguidor por etapa). El respaldo se retiró en vez de añadir una
prueba artificial para código muerto; el script `mutar_ota.py` conserva solo
las 3 mutaciones aplicables al árbol final. Límite: son mutaciones elegidas a
mano, no un operador exhaustivo; no cubren el cálculo exacto de
`_extremo_etapa` ni la lectura del netlist con `ota_ro`/`ota_gbw`.
