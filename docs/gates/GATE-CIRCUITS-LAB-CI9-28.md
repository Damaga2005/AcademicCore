# Gate: CI-9 ola 28 — las dos no idealidades del SC

Fecha: 2026-10-25 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Código:
`circuits/filtros_sc.py`, `circuits/filtros.py`, servicio
`application/engineering.py` (`filtro`) y diálogo «Filtros…»
(`ui/engineering.py`). Rama: `claude/zealous-brown-h5q3fu`.

Cierra, de la lista de §3 de `GATE-CIRCUITS-LAB-CI9-21.md`, el punto del
SC: la **inyección de carga** y la **GBW del op-amp dentro del SC**. No
cierra CI-9.9 ni convierte C-08 en COMPLETO: sigue **PARCIAL** por lo que se
enumera en §2.

## 1. Matriz

| Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|
| Inyección de carga | `RedSC.q_inyeccion`; cada interruptor **abierto** en la fase deja `+q/2` en la placa `a` y `−q/2` en la `b`; va a la columna afín de la conservación de carga del grupo que la recibe. Tierra, entrada y salida de op-amp la absorben (nudos impuestos). | `test_inyeccion_de_carga_desplaza_la_continua_en_q_entre_c1`: el punto fijo es `q/C1` a 1e-40 para tres cargas, derivado a mano de las dos fases del integrador con pérdidas; `test_inyeccion_de_carga_no_cambia_h_ni_los_polos` (H(z) y polos idénticos a 1e-45) | Hecho (modelo simétrico de primer orden) |
| Inyección nula / ideal | `q_inyeccion=None` y `q_inyeccion=0` | `test_inyeccion_nula_es_el_modelo_ideal` (desvío exactamente 0 y motivo «sin inyección»); los 29 tests previos de SC que se conservan siguen pasando sin tocar (el que afirmaba que la GBW no se modela se sustituyó) | Hecho (camino ideal bit a bit: la columna afín es cero) |
| Inyección sin punto fijo | `offset_sc` devuelve `(None, motivo)` si `I − A` es singular | `test_inyeccion_en_un_integrador_puro_no_tiene_punto_fijo`: integrador con polo en `z = 1` y sin interruptor de descarga en φ2 → se declara «no definida» | Hecho (falla cerrado, no inventa un número) |
| GBW finita en SC | `RedSC.gbw`; `α = 1 − exp(−π·GBW/fclk)` (fase de `T/2`, `τ = 1/(2π·GBW)`); sobre el mapa del periodo ya reducido: `A ← (1−α)I + αA`, `B ← αB`, `O ← αO`, y la fila de salida se recalcula del mapa atenuado | `test_gbw_finita_mueve_el_polo_a_uno_menos_alfa_por_la_perdida` (razones GBW/fclk = 0.5, 1 y 4: el polo es `1 − α·Csd/(C1+Csd)` a 1e-25, derivado a mano); `test_gbw_infinita_reproduce_el_modelo_ideal` (α = 1 exacto y H idéntica a 1e-45) | Hecho (un polo por fase, `β = 1`) |
| GBW y ganancia de continua | El retardo escala `B` y `1−A` por el mismo `α`; la salida se recalcula del mapa atenuado | `test_gbw_finita_no_cambia_la_ganancia_de_continua` (|H(0)| igual a 1e-40 para GBW/fclk = 0.1, 1 y 10); fila de verificación en el servicio. Comprobados además 6 diseños de paso bajo (Butterworth, Chebyshev I y elíptico) × GBW/fclk = 0.1 y 1: 12/12 filas verdaderas | Comprobado por filtro (no es un teorema general; la fila falla cerrado) |
| GBW visible | Con `GBW ≈ fclk` el asentamiento se nota y el polo se acerca al círculo | `test_gbw_finita_separa_la_respuesta_del_ideal` (diferencia > 1e-3 relativa y `|z|` mayor); `test_sc_con_gbw_baja_lo_dice_con_la_especificacion` (`gbw="20000"` con `fclk="20000"` falla la bilineal y Ap/As, y lo declara) | Hecho (declara el incumplimiento, no lo esconde) |
| GBW sin `fclk` | `alfa_asentamiento` exige `fclk > 0` | `test_gbw_sin_fclk_se_rechaza` | Hecho |
| Estado mínimo | `_reducido` quita los nudos con columna nula o con fila nula y sin entrada (los que cada fase fuerza); es exacto y evita que el retardo les invente memoria | Los 29 tests de SC anteriores que se conservan siguen pasando; `test_polos_en_z_son_la_bilineal_de_los_continuos` y los de integradores dan los mismos valores | Hecho (cambio estructural, sin cambio de H) |
| Servicio y diálogo | Campo `q_inj` (admite `pC`) en `_extras_filtro` y en el diálogo; `gbw` en SC ya no se anula: se guarda como `gbw_sc` y se pasa a `_analiza_sc`; la fila «GBW» dice «asentamiento por fase» | `test_el_servicio_acepta_q_inj_con_unidad_y_gbw_en_sc` (`"1 pC"` → `1e-12`, `"10 MHz"` → `1e7`, `SOLVED`); `test_sc_aplica_la_gbw_y_la_inyeccion_en_el_servicio` (20/20 filas de verificación) | Hecho |

## 2. Lo que la ola 28 **no** demuestra

- **Inyección de carga**: la carga es constante, igual en todos los
  interruptores y **no depende de las tensiones** ni del reloj ni del
  proceso. El signo es una convención (todos con la misma polaridad); en
  silicio depende del proceso y se recorta. Solo el módulo es
  representativo. No hay reparto dependiente de la impedancia de cada nudo,
  ni cancelación con interruptores complementarios, ni ruido `kT/C`.
- **GBW**: es un polo por fase con `β = 1`, sin slew, sin limitación de
  corriente, sin segundo polo y con el mismo `α` en φ1 y φ2. No es una
  transitoria completa ni un `pz` del lazo. La conclusión que sí se
  sostiene: con `GBW ≫ fclk` el modelo da α = 1 y el ideal es suficiente;
  con `GBW ≲ fclk` el asentamiento incumple la especificación y el
  programa lo dice.
- **Invariancia de continua**: no se demuestra para toda red. Se comprueba
  por filtro con una fila de verificación; en los 6 diseños de paso bajo
  probados (12 combinaciones de GBW) se cumple, y en paso alto/banda la
  comprobación es trivial porque `|H(0)| = 0`. Si fallara en otra red, la
  fila lo diría (falla cerrado).
- **Interruptores**: siguen sin resistencia, sin capacidad parásita y sin
  tiempo de solapamiento; el retardo `z⁻¹` por etapa y la entrada S/H no
  cambian.
- **Ruido del SC**: no se modela (ni `kT/C` ni el ruido del op-amp dentro
  del SC). El ruido del op-amp continuo sigue siendo integración por
  trapecios.
- **Estado mínimo**: el criterio es exacto con aritmética exacta; si una
  columna o fila fuera «casi cero» en vez de cero, el nudo se conservaría.
  No hay prueba de que el criterio sea robusto a perturbaciones.
- **Mutaciones**: se ejecutaron 6 sobre `filtros_sc.py` (inyección, `α`,
  atenuación, poda del estado mínimo, fallo cerrado del offset y orden de
  fases); las 6 se detectaron. No es un conjunto exhaustivo y no cubre
  `respuesta_sc` ni `estabilidad_sc` por separado.
- **CI-9.9** sigue abierto (verificación independiente de osciladores de RF
  y de cristal). **C-08** sigue **PARCIAL**.

## 3. Comprobaciones ejecutadas

Local, Windows, Python 3.14, pytest 9.1.1. `PYTHONPATH=src`,
`QT_QPA_PLATFORM=offscreen`.

| Comando | Resultado observado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_sc.py` | **44 passed** in 68.66s; re-ejecutado tras sincronizar la documentación: **44 passed** in 150.75s |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros.py tests/test_circuits_ci9_filtros_ceros.py tests/test_circuits_ci9_filtros_lc.py tests/test_circuits_ci9_filtros_opamp.py tests/test_circuits_ci9_filtros_pa_pb.py tests/test_circuits_ci9_filtros_reales.py tests/test_circuits_ci9_filtros_sc.py` | **141 passed, 2 skipped** in 557.71s (árbol final; la corrida previa, antes de añadir la prueba del servicio, dio 140 passed, 2 skipped en 278.28s) |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_sc.py tests/test_ux_engineering.py` | **78 passed** in 309.22s |
| `python -m pytest -o addopts="" tests/test_ux_engineering.py tests/test_signals_transfer_function_and_ui.py` | **1 failed, 42 passed** in 243.88s: `test_simulation_default_transient_runs_and_plots` agota `waitUntil` a los 60 s. La misma prueba pasó dentro de la ejecución anterior de 78; no toca filtros ni `filtros_sc.py`. Se declara **inestable/ambiental**, no se cuenta como pasada. |

No ejecutados en local:

- `tests/test_circuits_ci9_filtros_prueba_mc.py` y
  `tests/test_circuits_ci9_filtros_ota_gic.py`: importan `scipy`, que no
  está instalado en este entorno (`ModuleNotFoundError: No module named
  'scipy'`). No se afirma que pasen.
- `tests/test_circuits_ci9_filtros_ngspice.py`: marcado `external`, no se
  ejecutó.
- La suite completa y **CI** no se ejecutaron.

Comprobaciones manuales (no son pruebas de la suite):

- `disena_filtro("butterworth", "1000", "1", "2000", "40",
  tecnologia="sc", fclk="20000", gbw="1e6", q_inj=Decimal("1e-12"))`:
  20/20 filas de verificación, `gbw_real = ()`, desvío de continua
  `0.1377125559723…` V.
- El mismo con `gbw="20000"`: α = `0.956786…` y fallan exactamente las dos
  filas declaradas (bilineal y Ap/As); el resto pasa.
- Integrador con pérdidas aislado (`sc-1`, `fclk = 20 kHz`): desvío
  `q/C1 = 1e-4` V con `q = 1 pC` y `C1 = 10 nF`, idéntico para
  `GBW = 20 kHz` (α = 0.9568) y para `GBW = 1e9`.
- 6 diseños SC de paso bajo (Butterworth, Chebyshev I y elíptico) con
  `GBW/fclk = 0.1` y `1`: las 12 filas «la GBW finita no cambia la ganancia
  de continua» salen verdaderas.

## 4. Mutaciones

Se ejecutaron 6 mutaciones sobre `filtros_sc.py`. Cada una se aplicó al
fichero, se corrió la suite completa de `_sc.py` (44 pruebas) y se restauró
el original byte a byte (`sha256` comprobado antes y después).

| Mutación | Qué rompe | Resultado |
|---|---|---|
| `mitad = q` en vez de `q/2` | La magnitud de la inyección | **Detectada**: `test_inyeccion_de_carga_desplaza_la_continua_en_q_entre_c1` |
| `π → 2π` en `alfa_asentamiento` | La constante de tiempo del asentamiento | **Detectada**: los 3 casos de `test_gbw_finita_mueve_el_polo_a_uno_menos_alfa_por_la_perdida` |
| `_atenua` sin el término `(1−α)I` | El asentamiento por fase | **Detectada**: 6 pruebas (polo, continua, separación y servicio) |
| `_reducido` sin poda de nudos | El estado mínimo | **Detectada**: 5 pruebas (polos y servicio) |
| `offset_sc` devuelve `0` si `I−A` es singular | El fallo cerrado | **Detectada**: `test_inyeccion_en_un_integrador_puro_no_tiene_punto_fijo` |
| `_periodo` con las fases invertidas | El orden φ1/φ2 | **Detectada**: 6 pruebas (bilineal, paso todo y servicio) |

**6/6 detectadas**, ≈ 19,7 min en total. Límite: son mutaciones elegidas a
mano, no un operador exhaustivo; no cubren `respuesta_sc` ni
`estabilidad_sc` por separado.

La ola 29 (`GATE-CIRCUITS-LAB-CI9-29.md`) añade los límites de excursión y
slew del OTA (`ota_sr`, `ota_vsat`) sin cambiar el modelo SC de esta ola.
