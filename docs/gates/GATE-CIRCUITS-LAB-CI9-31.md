# Gate parcial: CI-9 ola 31 — camino exacto del op-amp real

Fecha: 2026-10-25 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Rama:
`claude/zealous-brown-h5q3fu`.

**Estado (2026-10-26): CERRADA en su alcance, con un defecto encontrado y corregido
al cerrarla (§5).** Lo que sigue hasta §4 es el registro de la ola tal como quedó
el 2026-10-25.

**Estado original: PARCIAL; no es un cierre de CI-9.** La petición de publicar el trabajo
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


## 5. Cierre (2026-10-26)

### 5.1 Defecto encontrado al ampliar la evidencia

El camino real multiplicaba **etapas aisladas**: cada etapa se resolvía con su
propia fuente ideal y la salida de la etapa `i` era el producto de las `i`
primeras. Eso solo vale si cada etapa sale por una fuente de tensión ideal; con
`ro` finita (ola 27) la etapa siguiente **carga** la salida de la anterior.

| Medida (Butterworth n = 4, A0 = 1e5, GBW = 100 kHz, `ro` = 10 kΩ, CMRR = 100) | Antes | Netlist completo (ngspice) | Después |
|---|---|---|---|
| Pico de la salida de la etapa 2 | 1,04747 V | 1,0568271545 V | 1,0568271561 V |
| Contraste motor de alterna frente a «producto» (bordes) | **falso**, 7,5 % | — | verdadero, 7·10⁻⁴⁹ |
| Fila «se sigue cumpliendo la especificación» | **verdadera** con datos del producto | — | verdadera, con la cascada |

El mismo supuesto estaba en `filtros._h_etapas_s` (verificación de la
especificación con op-amp real, ola 27) y en la estabilidad por etapas.

**Arreglo** (`filtros.py`, `filtros_opamp.py`, `filtros_mna_s.py`):

- `_hay_carga(etapas, opamp)`: hay `ro` y más de una etapa.
- Con carga, `analiza_opamps` lee la cascada **entera** (`circuito_cascada`): una
  función de red por salida de etapa con una sola eliminación por punto
  (`MnaS.funciones_de_red`, numerador de Cramer = `det·x`), aceptada solo si
  coincide con la resolución directa en la rejilla y sus puntos medios (si no,
  falla cerrado y se declara); el muestreo de los nudos de cada etapa también
  sale del netlist completo.
- Sin `circuito_cascada` y con carga, la lectura real **no se certifica** y se
  dice en `real_motivo` (falla cerrado).
- La especificación con op-amp real y la estabilidad usan la cascada entera
  con carga; sin carga, el producto (la matriz es triangular por bloques y es
  exacto) y la estabilidad por etapas.
- La fila de A0 y la etiqueta de la especificación dicen el macromodelo real
  (segundo polo, `ro`, CMRR) en vez de «un polo» siempre.

### 5.2 Evidencia nueva

| Prueba | Oráculo | Cubre | Resultado |
|---|---|---|---|
| `test_circuits_ci9_ola31_oraculos.py` (37) | **sympy**: ecuaciones nodales escritas a mano desde el esquema de libro y el macromodelo según su definición, Cramer exacto en QQ[s]; máximo por raíces reales de la derivada de \|H\|² (`mpmath.polyroots`, 80 cifras) + guarda de 4001 puntos | 7 topologías de un op-amp (SK, MFB, SK-PA, MFB-PA, MFB-PB, RC, CR) × 4 macromodelos (GBW; +ro; +ro+CMRR; +f2+ro+CMRR); cascadas de dos etapas cargadas (Butterworth y Chebyshev I) × 3 macromodelos; regresiones de la carga y de la especificación; falla cerrado sin netlist de cascada | 37 passed |
| `test_circuits_ci9_ola31_ngspice.py` (3, `external`) | **ngspice 42**: netlist completo, barrido logarítmico denso + refinado lineal | KHN×2 (elíptico), SK×3 + Tow-Thomas (Chebyshev I con `alta_q`), RC + SK×2 (Butterworth n = 5), macromodelo con segundo polo, `ro` y CMRR; pico de cada etapa y slew | 3 passed |

Tolerancias: sympy frente al dominio 1e-25 relativo en el pico, 1e-10 en su
frecuencia; ngspice frente al dominio 1e-6 (es un muestreo: nunca supera al
exacto en más de 1e-9).

Comandos (Linux, Python 3.13.17, sympy 1.14.0, mpmath 1.3.0, scipy 1.18.1,
ngspice 42):

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola31_oraculos.py tests/test_circuits_ci9_ola31_ngspice.py -q -n 4` | **40 passed** (93 s) |
| `python -m pytest -o addopts="" tests -k "filtros or mna_s or ci9_ola31 or osciladores" -q -n 3` | **610 passed** (355 s) |

### 5.3 Lo que sigue sin probarse

- El **offset y el ruido** siguen con op-amps ideales salvo la fuente que se
  estudia (declarado en el módulo): no hay prueba del error de segundo orden.
- La lectura exacta del OTA no ideal (ola 30) sigue por producto de etapas:
  es exacta porque cada etapa OTA sale por un seguidor ideal; si se combina con
  un op-amp real con `ro` en esos seguidores, entra en el camino de cascada.
- La reconstrucción de la función de red de cascadas largas puede no pasar la
  guarda de 1e-25 (grado alto): entonces se declara y se muestrea; no se ha
  medido a partir de qué orden ocurre.
- CI no se ha ejecutado (no hay PR abierto).

## 6. Cierre de §5.3 (ola 41, 2026-10-27)

- Offset y ruido con el op-amp real: `analiza_opamps` los calcula también con
  el macromodelo en todos los op-amps (`offset_real`, `ruido_rms_real`,
  `error_*_ideal`); contraste con la cerrada del seguidor y con ngspice
  `.op`/`.noise` (`test_circuits_ci9_ola41_filtros_real.py`).
- OTA no ideal con `ro` en los seguidores: entra en el camino de cascada y
  su pico coincide con ngspice a 1e-6.
- Orden de la guarda: barrido de todo el alcance (5 familias × n = 2…12 ×
  macromodelos `gbw_ro` y completo). Butterworth, Chebyshev I y Bessel pasan
  siempre; Chebyshev II y elíptico con el modelo completo superan el grado 32
  de Durand-Kerner desde **n = 7** y lo **declaran** (sin excursión real
  certificada; queda la muestreada). Detalle en `GATE-CIRCUITS-LAB-CI9-41.md`.
