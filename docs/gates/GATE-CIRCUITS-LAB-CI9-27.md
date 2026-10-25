# Gate: CI-9 ola 27 — los límites de la ola 21–26 que se podían cerrar

Fecha: 2026-10-24 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Código:
`circuits/filtros.py`, `circuits/filtros_topologias.py`,
`circuits/filtros_opamp.py`, servicio `application/engineering.py`
(`filtro`) y diálogo «Filtros…» (`ui/engineering.py`). Rama:
`claude/zealous-brown-h5q3fu`.

Cierra, de la lista de §3 de `GATE-CIRCUITS-LAB-CI9-21.md`, lo que no
exigía rehacer la arquitectura: OTA con `ro` y GBW, polarización del FDNR,
op-amp con corriente de ruido, CMRR y resistencia de salida, excursión y
slew rate exactos en la salida de cada etapa (con guarda que falla cerrado)
y búsqueda de la serie E sobre el filtro entero. **No cierra CI-9.9** ni
convierte C-08 en COMPLETO: sigue **PARCIAL** por lo que se enumera en §3.

## 1. Matriz

| Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|
| OTA no ideal: `ro` | `OtaReal(ro, gbw)`; conductancia `1/ro` en el nudo de salida del OTA | `test_ota_no_ideal_cambia_la_respuesta_y_es_estable` (la respuesta cambia y los polos reales son estables bajo `con_precision()`); fila «con OTA no ideal (ro, GBW) se sigue cumpliendo la especificación» | Hecho (modelo declarado) |
| OTA no ideal: GBW | Capacidad `Cp = gm/(2π·GBW)` en el nudo de salida | Mismo test; con `ota_gbw` la respuesta se separa de la ideal; con `ota_ro` solo, la fila de OTA no aparece | Hecho (un polo dominante, no un polo parásito separado) |
| FDNR con resistencia de polarización | `Rg = 1000/(2π·f0·C)` en paralelo con `Ca`, solo en el netlist «real» (`bias=True`); fuera de la `H(s)` ideal | `test_offset_definido_en_el_fdnr_con_polarizacion` y `test_polarizacion_del_fdnr_quita_el_polo_en_el_origen`; el offset del FDNR deja de ser «no definido» y la estabilidad ya no falla por un polo en el origen | Hecho (corrección declarada, no forma parte del diseño ideal) |
| Op-amp: corriente de ruido `in` | Dos fuentes independientes en `+` y `−`; superposición en `jω` | `test_corriente_de_ruido_anade_ruido` (sin `in` el ruido es `None`; con `in` crece y `ruido_incluye_corriente` es cierto) | Hecho (misma integración por trapecios) |
| Op-amp: CMRR | `Acm = A0/CMRR`; salida `A0(V+−V−) + Acm(V++V−)/2`; el servicio acepta cociente o texto `dB` | `test_cmrr_finito_desvia_la_ganancia`; smoke del servicio con `cmrr="80 dB"` | Hecho (modelo lineal, sin PSRR) |
| Op-amp: resistencia de salida `ro` | Resistencia en serie tras la fuente interna; la realimentación se toma en `out`, después de `ro` | `test_ro_de_salida_desvia_la_ganancia` | Hecho (`ro` constante) |
| Excursión y slew rate exactos en la salida de etapa | `|H(jω)|² = A(ω²)/B(ω²)`; derivada en `y = x/x_ref`, recorte por cota de cancelación **por coeficiente**, raíces reales contrastadas contra la derivada original y guarda densa de 2048 puntos; aritmética a `prec + 32` dígitos | `test_excursion_exacta_en_la_salida_de_la_etapa` (Butterworth 2: `ω0/√2` a 1e-12) y `test_khn_registra_las_salidas_internas` (6 nudos internos muestreados + 2 salidas exactas); elíptico 4 y Chebyshev I 4 certifican excursión y slew en ambas etapas | Hecho **cuando la guarda certifica**; si no, muestreo declarado |
| Serie E sobre el filtro entero | `serie_global`: descenso coordenado sobre la cascada, desde el redondeo más próximo y desde el óptimo por sección, aceptando solo mejoras lexicográficas del coste | `test_serie_global_no_empeora_el_coste_del_filtro_entero` (coste global ≤ coste de partida y fila de verificación) | Hecho (no promete el óptimo global) |
| Servicio y diálogo | Campos `in_noise`, `cmrr`, `ro`, `ota_ro`, `ota_gbw`, `serie_global` | Smoke del servicio: `SOLVED` con `cmrr="80 dB"`, `ro`, `in_noise`, `en`, `sr`, `serie_global="si"`; OTA con `ota_ro`/`ota_gbw` `SOLVED` con solo la fila de especificación declarada | Hecho |

## 2. Lo que la ola 27 **no** demuestra

- **Ruido**: sigue siendo integración por trapecios en una rejilla
  logarítmica, no una integral exacta ni una cota. Añadir `in` no cambia el
  método.
- **SC**: no se tocó en esta ola. Siguen fuera la inyección de carga, la GBW
  del op-amp dentro del SC, el asentamiento incompleto y el `z⁻¹` por etapa;
  el módulo `filtros_sc.py` no cambió. **Actualización (ola 28):** la
  inyección de carga y la GBW por fase se añadieron después
  (`GATE-CIRCUITS-LAB-CI9-28.md`); siguen fuera la resistencia de
  interruptor, `kT/C`, el slew y el `z⁻¹` por etapa.
- **Excursión/slew**: son exactos solo en la salida de cada etapa y solo
  si la guarda lo certifica. Los nudos internos (hp/bp/lp del KHN) siguen
  muestreados. Si la guarda encuentra un máximo mayor, la fila lo declara y
  se conserva el muestreo; no se convierte la duda en éxito. La rama en que
  la guarda **rechaza** el resultado está implementada, pero no tiene una
  prueba dedicada que la fuerce: los casos ejecutados certifican.
- **FDNR**: `Rg` es una corrección de polarización declarada; no está en la
  `H(s)` de diseño ni en el contraste ideal. Añade un polo/cero de baja
  frecuencia que se declara, no se cancela.
- **OTA**: `Cp = gm/(2π·GBW)` se suma a la capacidad del nudo de salida; no
  hay polo parásito separado, ni límite de excursión, ni slew del OTA.
- **Op-amp**: CMRR lineal y `ro` constante; sin PSRR, sin no linealidad y
  sin deriva térmica.
- **Serie E**: `serie_global` es un descenso coordenado, no una búsqueda
  exhaustiva ni una garantía de óptimo global. El Monte Carlo sigue siendo
  muestral y no demuestra el rendimiento de toda la distribución.
- **Sturm** demuestra la `H(s)` de coeficientes, no el circuito con op-amps
  reales.
- **CI-9.9** sigue abierto: la verificación independiente de los
  osciladores de RF y de cristal no se ha hecho. **C-08** sigue **PARCIAL**.

## 3. Comprobaciones ejecutadas

Local, Windows, Python 3.14.6, pytest 9.1.1. `PYTHONPATH=src`,
`QT_QPA_PLATFORM=offscreen`.

| Comando | Resultado observado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_opamp.py -q` | **16 passed** in 88.48s |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_reales.py -q` | **21 passed** in 136.31s |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_sc.py -q` | **30 passed** in 59.01s |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros.py tests/test_circuits_ci9_filtros_ceros.py tests/test_circuits_ci9_filtros_lc.py tests/test_circuits_ci9_filtros_opamp.py tests/test_circuits_ci9_filtros_pa_pb.py tests/test_circuits_ci9_filtros_reales.py tests/test_circuits_ci9_filtros_sc.py -q` | **127 passed, 2 skipped** in 422.76s |

No ejecutados en local:

- `tests/test_circuits_ci9_filtros_prueba_mc.py` y
  `tests/test_circuits_ci9_filtros_ota_gic.py`: importan `scipy`, que no
  está instalado en este entorno (`ModuleNotFoundError: No module named
  'scipy'`). No se afirma que pasen.
- `tests/test_circuits_ci9_filtros_ngspice.py`: marcado `external`, no se
  ejecutó.
- La suite completa y **CI** no se ejecutaron.

Comprobaciones manuales (no son pruebas de la suite):

- `app.engineering.filtro(...)` con `cmrr="80 dB"`, `ro`, `in_noise`,
  `en`, `sr="1 V/us"`, `serie_global="si"` → `SOLVED`, sin fallos de
  verificación.
- El mismo servicio con `tecnologia="ota"`, `ota_ro="1e6"`,
  `ota_gbw="1e7"` → `SOLVED`; solo falla la fila declarada «con OTA no
  ideal (ro, GBW) se sigue cumpliendo la especificación».
- Elíptico 4: excursión exacta de la etapa 2 en 429.8895 Hz
  (`4.60826655965` V) y slew exacto `27548.19` V/s; Chebyshev I 4:
  `1.05925372518` V en 382.6834 Hz y `6340.00` V/s.

## 4. Mutaciones

No se ejecutaron mutaciones nuevas en esta ola. Las 29 de la ola 21–26
siguen siendo la evidencia de mutación de ese bloque; no se extrapola a
los caminos nuevos (`ro`, `cmrr`, `in`, `bias`, `serie_global`, método
exacto). Es un hueco declarado, no cubierto.
