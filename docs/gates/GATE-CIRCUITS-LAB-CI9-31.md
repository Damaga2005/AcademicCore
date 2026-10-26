# Gate parcial: CI-9 ola 31 — camino exacto del op-amp real

Fecha: 2026-10-25 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Rama:
`claude/zealous-brown-h5q3fu`.

**Estado: PARCIAL; no es un cierre de CI-9.** La petición de publicar el trabajo
se detuvo a mitad de la ola. El código del camino exacto para `OpAmpReal` está
implementado y tiene pruebas dirigidas; faltan la verificación amplia de todos
los ficheros afectados, CI y una auditoría independiente del método. C-08 queda
**PARCIAL** y CI-9.9 sigue abierto.

## 1. Alcance y matriz de evidencia

| Elemento | Implementación | Evidencia observada | Estado / brecha |
|---|---|---|---|
| Netlist real del op-amp | `analiza_opamps(..., opamp=...)` construye `mnas_reales` con el macromodelo `gbw`/`ro`/`cmrr`; el netlist ideal se conserva para offset y ruido | `test_excursion_real_del_opamp_se_separa_del_diseno_y_coincide_con_el_muestreo` pasa; caso manual con `A0=1e5`, `GBW=100 kHz`, `ro=10 kΩ`, `CMRR=100` | Implementado y probado en este caso; no se afirma cobertura de todas las topologías/opciones |
| Función racional, excursión y slew reales | Reutiliza `_tf_real_de_mna` y `_extremos_cascada_real` sobre la respuesta de cada etapa con op-amp real | Caso manual: excursión de diseño 0,9999979542 V frente a real 1,0101365993 V; `sr_exacto=4398,2297 V/s`, `sr_real=61555,6152 V/s` | Evidencia de un caso; conserva los límites de reconstrucción y de la guarda descritos en la ola 30 |
| Muestreo de `out` | La lectura muestreada usa `mna_real` y el producto real de las etapas anteriores cuando hay TFs certificadas | En el caso manual, muestra de 1,0101088669 V a 80 Hz frente al máximo real exacto 1,0101365993 V a 117,4455 Hz (diferencia debida a la rejilla) | Comprobado solo para este caso y su rejilla |
| Activación del camino | Se necesita un campo del macromodelo (`gbw`, `ro` o `cmrr`) **y** que el análisis de límites/offset/ruido se active (`sr`, `vsat`, `vos`, `ib`, `en` o `in_noise`); sin el primero no se construye `OpAmpReal` | `test_sin_macromodelo_del_opamp_no_se_activa_el_camino_real` y comprobación de servicio pasan | Casos ejercidos; no inventaría exhaustiva de entradas |
| Servicio y filas | El servicio pasa el macromodelo al análisis y conserva también la muestra de `out` como contraste | `test_el_servicio_pasa_el_macromodelo_al_camino_real` pasa | Prueba de un Butterworth n=2 |
| Offset y ruido | Permanecen con el MNA de op-amps ideales, tal como declaran docstring y diseño | Revisión del código; no se añade una prueba de equivalencia nueva en esta ola | Suposición y límite explícitos; no demuestra el error de segundo orden |

## 2. Verificaciones ejecutadas

Entorno local Windows, Python 3.14; `PYTHONPATH=src`,
`QT_QPA_PLATFORM=offscreen`.

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_opamp.py -q -k "macromodelo or camino_real or excursion_real"` | **3 passed, 16 deselected** (46,51 s; corrida final sobre el árbol antes del commit) |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_opamp.py -q` | **19 passed** (790,16 s), sobre el código antes de los retoques finales de docstring/documentación |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros_reales.py tests/test_circuits_ci9_filtros.py -q` | **50 passed** (207,87 s), antes de los experimentos de mutación; el código se restauró y las pruebas dirigidas se volvieron a ejecutar |
| Mutación manual: sustituir `mnas_reales` por `mnas` | Detectada: la prueba exacta-real pasa a devolver la respuesta de diseño y falla la separación esperada |
| Mutación manual: no conservar la muestra de `out` con op-amp real | Detectada: falla la prueba de filas del servicio |
| `python -c "import academic_core.domain.engineering.circuits.filtros"` | Importación correcta antes de los últimos cambios de documentación |

Las mediciones manuales y mutaciones no son pruebas exhaustivas. El análisis
completo de siete ficheros de filtros no se ejecutó para esta ola; CI y la suite
completa tampoco.

## 3. Límites y trabajo pendiente

- La función racional procede del mismo MNA y no es un oráculo físico
  independiente; el contraste por muestras y la guarda densa de la ola 30 no
  constituyen una prueba simbólica global del máximo.
- La rejilla de frecuencias puede no incluir el máximo exacto; la prueba del
  servicio constata que conserva ambas lecturas, no igualdad entre ellas.
- La evidencia de ola 31 cubre un Sallen-Key de segundo orden, no todas las
  topologías, respuestas, órdenes ni macromodelos con segundo polo.
- El camino exacto se calcula solo cuando se puede reconstruir y certificar la
  TF conforme a las guardas heredadas; en el resto se informa el motivo y el
  cálculo de diseño/muestreo permanece como fallback.
- Falta repetir el conjunto amplio de filtros sobre el árbol final, revisar
  integralmente el diff y ejecutar CI. No se afirma cierre ni certificación.

## 4. Verificación ampliada (2026-10-25, sesión de cierre)

Entorno: Windows, Python 3.14.6, `scipy 1.18.1` (instalado desde
`requirements-test-oracles.txt`), ngspice 47, `PYTHONPATH=src`,
`QT_QPA_PLATFORM=offscreen`.

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests -k circuits -q` (árbol de la ola 31, antes de los arreglos de abajo) | **1975 passed, 14 failed**, 11595 deselected (49 min 54 s) |
| Mismo comando, ficheros `_ota_gic`, `_ceros`, `_ngspice` tras los arreglos | **107 passed** (6 min 7 s) + `-k fdnr` **3 passed** |
| `_ngspice.py` + `test_circuits_ngspice_real.py` | **14 passed** |
| `python -m pytest -o addopts="" tests -k circuits -q` sobre el commit `2536103` (suite completa tras los arreglos) | **1990 passed, 0 failed**, 11595 deselected (1 h 11 min 16 s) |

Los 14 fallos eran de **pruebas desfasadas o del ayudante**, no del motor:
8 de `_ngspice.py` (ngspice 47 no escribe `print` en stdout con `-b`; ahora se
lee el log con `-o`), 4 de `_ceros.py` (exigían |H| − 1 ≤ 1e-25 sobre un
`complex` de doble precisión; ahora 1e-14) y 2 de `_ota_gic.py` (etiqueta de
estabilidad renombrada y FDNR ya polarizado desde la ola 27, de modo que el
modelo real es estable con Re(p) máx ≈ −4,12 rad/s).

**Integración en `main` (2026-10-26).** En `main` esos arreglos se hicieron de
otra forma (PR #12 y `3b92e4f`) y son los que quedan: `_ngspice.py` usa
`ngspice_con` cuando existe (la versión gráfica `ngspice.exe` a veces sale con 0
y stdout vacío) y `_ceros.py` mantiene la cota 1e-25, comprobada en Decimal
(prec 50) en vez de relajarla a 1e-14 sobre `complex`. De esta rama solo se
integran el oráculo nuevo (con el mismo ejecutable) y esta documentación.

**Oráculo independiente nuevo**
(`test_excursion_real_del_opamp_contra_barrido_denso_de_ngspice`): el pico del
Sallen-Key n=2 real (1,0101365993 V) frente al máximo de un barrido de 7001
puntos en 50–400 Hz en ngspice (1,010136599314 V), tolerancia relativa 1e-6.
Es independiente del solucionador y de la búsqueda del máximo, **no** del
macromodelo (ambos reciben el mismo `circuito_etapa`) y cubre un único caso.

**Sigue sin hacerse:** CI, y la prueba simbólica global del
máximo. C-08 sigue **PARCIAL** y CI-9.9 abierto.
