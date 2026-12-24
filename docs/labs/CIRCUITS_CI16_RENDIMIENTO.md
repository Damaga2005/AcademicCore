# CI-16: rendimiento de §19.3 — equipo de referencia (2026-12-02) y contenedor (2026-11-24)

## Equipo de referencia (2026-12-02)

Máquina: **Intel Core i5-12500H** (12 núcleos, 16 hilos, 2,5 GHz), **16 GB RAM**,
**Windows 11 Home**, **Python 3.12.10**, **PySide6 6.11.2**, Qt `offscreen` (sin pantalla).
Este PC es, desde esta medición, el **equipo de referencia** del laboratorio.
Medido el 2026-12-02. En el motor, F1 y F3 son el **mejor de 3**; F2, F4 y F5 son **una sola
pasada** (`tools/ci16_mide_motor.py` pide `repeticiones=1` para ellas). En `perf`, la cifra es
la que imprime cada prueba (su `_mejor`, normalmente de 3 vueltas). Umbrales del spec,
**sin relajar**.

Comandos (raíz del repositorio, con `PYTHONUTF8=1` y `PYTHONIOENCODING=utf-8`):

```powershell
python -m pytest -m perf -s tests/test_circuits_ci16_rendimiento.py
python tools/ci16_mide_motor.py
python tools/ci16_mide_transformaciones.py salida.json <41 ficheros con dibujo> -m "not perf and not external"
python tools/ci16_mide_calculadoras.py salida.json <107 ficheros con calc_*> -m "not perf"
```

### Pruebas `perf` — 11/11 pasan

| Fila | Qué se mide | Objetivo | Medido |
|---|---|---|---|
| F6 | `resolver_dc` en escalera de 8 nudos | < 300 ms | 0,9–1,0 ms |
| F6 | `resolver_dc` en rejilla de 8 nudos | < 300 ms | 2,2 ms |
| F7 | resolver + tutor en 5 niveles + Markdown, rejilla de 8 nudos | < 500 ms | 24,5 ms (peor: «demostracion») |
| F8 | `dibujo.pasos`, rejilla de 8 nudos, `continua` / `thevenin` | < 200 ms por paso | 0,1 / 7,1 ms |
| F11 | Smith 10 000 puntos: motor + fijar + pintar | < 100 ms | 56,2 ms (motor 22 ms) |
| F12 | lectura de la base, 5 000 elementos | < 1 s | 176 ms |
| F12 | importación `circuits/1` 0,8 MB, 5 000 elementos, con escritura | < 1 s | 285 ms |
| F12 | `set_circuit` + primer pintado, 5 000 elementos (sin pantalla) | < 1 s | 673 ms |
| F14 | `templates.genera`: 16 plantillas × 5 niveles × 3 semillas | < 1 s cada una | 240/240, 0 rehusadas; peor 145 ms (`bjt-polarizacion`, nivel 5) |
| F15 | `corrige` RC de 7 secciones: continua + 5 frecuencias + transitorio | < 3 s | 961 ms |

### Motor F1–F5

| Fila | Qué se mide | Objetivo | Medido | ¿Cumple? |
|---|---|---|---|---|
| F1 | `corre(OP)` escalera R de 200 nudos | < 100 ms | 35 ms | Sí |
| F1 | `corre(OP)` rejilla 10×20 (200 nudos) | < 100 ms | 405 ms | **No** |
| F2 | `corre(OP)` no lineal, 50 etapas BJT (151 nudos) | < 1 s | 6 517 ms | **No** |
| F3 | `corre(AC)` escalera RC de 100 nudos, 1 000 puntos | < 1 s | 471 ms | Sí |
| F4 | `corre(TRAN)` escalera RC de 30 nudos, 100 000 pasos (motor de «auto») | < 3 s | **3 754 775 ms (~62,6 min)** | **No** |
| F5 | `corre(MC)` continua, escalera de 50 nudos, 1 000 muestras | < 5 s | 534 ms | Sí |

### F8: cada modo con las entradas de las pruebas

41 ficheros, `-m "not perf and not external"`. Los **11 modos** de `dibujo.MODOS` se
midieron en caliente y **ninguno** supera los 200 ms por paso:

| Modo | Peor por paso | Peor total | Llamadas |
|---|---|---|---|
| `pequena_senal` | 6,4 ms (4 pasos) | 25,4 ms | 47 |
| `dos_puertos` | 3,2 ms (1 paso) | 3,2 ms | 13 |
| `thevenin` | 2,9 ms (1 paso) | 2,9 ms | 20 |
| `laplace` | 0,7 ms (3 pasos) | 2,2 ms | 43 |
| `laplace_simbolico` | 0,6 ms (3 pasos) | 1,8 ms | 44 |
| `continua` | 0,4 ms (2 pasos) | 0,9 ms | 86 |
| `media_banda` | 0,4 ms (1 paso) | 0,4 ms | 21 |
| `diodo_tramos` | 0,3 ms (1 paso) | 0,3 ms | 16 |
| `fasores` | 0,2 ms (1 paso) | 0,2 ms | 15 |
| `transitorio` | 0,1 ms (2 pasos) | 0,1 ms | 13 |
| `conmutacion` | 0,1 ms (2 pasos) | 0,2 ms | 11 |

**Fallo de la ejecución (entorno, no umbral).** El pytest asociado terminó con código **1**
por 6 pruebas ajenas al rendimiento, todas dependientes de esta máquina (el de F13, en cambio,
terminó con código **0**):
- 4 × `test_no_escribe_a_traves_de_un_enlace_simbolico` (svg/pdf/gif) y
  `test_exportar_imagen_no_pisa_un_enlace_simbolico...`: `OSError [WinError 1314]`, el
  usuario no tiene el privilegio de crear enlaces simbólicos en Windows.
- `test_pdf_una_pagina_por_paso_con_la_lista_de_datos`: `pypdf` extrae texto vacío.
- `test_los_colores_del_gif_son_los_de_la_pantalla`: diferencia de color 192 con Qt
  `offscreen`.
Ninguna de las 11 medidas de F8 incumple; `no_cumplen` del informe es `[]`.

### F13: cada calculadora con las entradas de las pruebas

107 ficheros, `-m "not perf"`, pytest código **0**. Inventario: **211** registradas en
`CALC` y **213** funciones `calc_*`; ninguna sin llamar. **192** medidas en caliente;
**21** con una sola llamada (frío). **40 no cumplen** (< 50 ms), **35** tras los arreglos del
mismo día de `calc_bandgap_curvatura`, `calc_union_perfil`, `calc_sujetador`, `calc_cristal` y
`calc_buck_entrada_armonico` (abajo); **15 más** tienen arreglo del 2026-12-03/04, del
2026-12-05/06 y del 2026-12-06 medido contra `HEAD` en esta máquina (proyección a **20**, pendiente de repetir la
pasada de referencia);
mediana de los máximos: **1,07 ms**.

Las 40 que no cumplen:

| Calculadora (función) | Llamadas | Peor (ms) |
|---|---|---|
| `calc_integrador.calc_derivador` | 49 | 25 181 |
| `potencia_ac.calc_spwm` | 6 | 20 604 |
| `sistemas_an.calc_pll` | 6 | 11 376 |
| `calc_integrador.calc_integrador` | 81 | 3 171 |
| `fisica_semiconductores.calc_portadores_fd` | 7 | 1 682 |
| `sistemas_an.calc_dac` | 5 | 1 612 |
| `convertidores.calc_aislado` | 8 | 1 476 |
| `convertidores.calc_dcdc` | 53 | 1 262 |
| `potencia_ac.calc_potencia_armonicos` † | 3 | 887 |
| `respuesta_general.calc_fourier_filtro` † | 18 | 752 |
| `magneticos.calc_perdidas_magneticos` † | 14 | 630 |
| `respuesta_general.calc_excitacion_general` | 15 | 481 |
| `amplificadores_an.calc_ota_cfa` | 5 | 370 |
| `inversor_mos.calc_inversor_mos` | 30 | 327 |
| `inversor_mos.calc_inversor_cmos_vm` | 4 | 242 |
| `amplificadores_an.calc_etapa_potencia` | 8 | 232 |
| `dispositivos_ext.calc_vt_cuerpo` † | 10 | 216 |
| `tecnologia.calc_bateria_thevenin` | 13 | 204 |
| `calc_tiempo.calc_rc_tau` | 2 | 201 |
| `polarizacion_bjt.calc_frecuencias_bjt` | 2 | 199 |
| `calc_tiempo.calc_valor_eficaz` † | 44 | 197 |
| `fisica_semiconductores.calc_cristal` | 31 | 168 |
| `amplificadores_an.calc_cascode` | 2 | 162 |
| `recortadores.calc_recortador` | 11 | 156 |
| `rf_lineas.calc_multiseccion` † | 3 | 132 |
| `calc_dispositivos_fisica.calc_diodo_tramos_polarizado` † | 3 | 112 |
| `tecnologia.calc_filtro_emi` † | 5 | 100 |
| `analisis_biquad.calc_mfb_pasabanda` ‡ | 33 | 98 |
| `tecnologia.calc_fiabilidad` † | 3 | 98 |
| `potencia_ac.calc_rectificador_3f` † | 8 | 93 |
| `calc_dispositivos.calc_bjt_q` † | 32 | 92 |
| `calc_potencia_conmutada.calc_buck_entrada_armonico` | 3 | 73 |
| `calc_potencia_conmutada.calc_rectificador_linea` † | 7 | 71 |
| `analisis_biquad.calc_biquad_estado` † | 22 | 70 |
| `analisis_filtros.calc_twin_t` † | 33 | 62 |
| `analisis_filtros.calc_sallen_key_relacion` | 3 | 62 |
| `diseno_banda.calc_diseno_tow_thomas` † | 3 | 60 |
| `recortadores.calc_sujetador` | 12 | 55 |
| `fisica_semiconductores.calc_union_perfil` | 218 | 54 |
| `no_lineales_an.calc_bandgap_curvatura` | 17 | 52 |

† y ‡ marcan entradas con arreglo posterior; se explican en «Arreglos del 2026-12-03/04» y en
los apartados de `calc_multiseccion`, `calc_diodo_tramos_polarizado`, `calc_potencia_armonicos`,
`calc_fourier_filtro` (2026-12-05/06) y `calc_perdidas_magneticos` (2026-12-06).

**Arreglado después de esta pasada (2026-12-02).** `calc_bandgap_curvatura` con la peor entrada
de las pruebas (`xti=3.5`, `α=2`) tardaba **51,5 ms**: recalculaba `I_s` y `V_BE` tres veces por
cada una de las 41 temperaturas (curva sin compensar, curva compensada, filas del segundo camino
y `δ`). Ahora memoriza `I_s` y `V_BE(T, α)` por temperatura: **10,3 ms** con el medidor de F13
(10,2–11,4 ms en las llamadas medidas), con la salida **idéntica bit a bit** en las 17 llamadas
(comparadas antes y después).
Prueba de regresión: `test_la_peor_entrada_baja_de_50_ms` (marca `perf`); el fichero
`test_circuits_ci_an48_bandgap_curvatura.py` pasa entero (25 pruebas).

**Arreglado después de esta pasada (2026-12-02).** `calc_union_perfil` en perfil gradual con
`a = 1e20 cm-4` tardaba **54,7 ms**: la bisección de `V_bi` daba 300 vueltas fijas, pero el
intervalo `[1 µV, 10 V]` a 50 cifras se agota en 187 (a partir de ahí `mid` cae siempre en un
extremo y `lo`/`hi` ya no cambian). Ahora sale al detectarlo y reutiliza `w0` en la comprobación
final, que recalculaba la misma raíz cúbica: **33,8 ms** con el medidor de F13, con la salida
**idéntica bit a bit** (comprobada contra `HEAD` en las 13 llamadas de las pruebas y en 200
combinaciones de `a`, `ε_r`, `n_i` y `T`).
Prueba de regresión: `test_la_union_gradual_baja_de_50_ms` (marca `perf`) en
`test_circuits_ci9_1_semiconductores.py`, que pasa entero (50 pruebas).

**Arreglado después de esta pasada (2026-12-02).** `calc_sujetador` (peor caso `negativo`,
`V_p = 4 V`, `V_γ = 0,7 V`, `V_ref = 1 V`) tardaba **55 ms**: la simulación evaluaba
`decimal_sin(2πk/400)` en cada una de las 1200 muestras (3 periodos), pero la señal solo
tiene **400** valores distintos. Ahora tabula un periodo y lo recorre con `k % n`: **23,6 ms**
con el medidor de F13. La salida es la misma en las 12 llamadas de las pruebas; las muestras
intermedias de los periodos 2 y 3 difieren como mucho ~5e-49 (redondeo de `k/n` a 50 cifras),
muy por debajo de la tolerancia de 1e-20 de la comprobación.
Prueba de regresión: `test_el_sujetador_baja_de_50_ms` (marca `perf`) en
`test_circuits_ci31_recortadores.py`, que pasa entero (39 pruebas).

**Arreglado después de esta pasada (2026-12-02).** `calc_cristal` (peor caso `bcc (211)` con
`a = 1 nm`) tardaba **168 ms**: el conteo de nodos del plano creaba una `Fraction` por cada
nodo de la ventana (13³ celdas × base, dos veces, ~26 000 objetos) solo para comprobar la
ecuación entera `hx + ky + lz = 0`. Ahora los desplazamientos de la base se llevan a una
escala entera común, la ecuación se comprueba con enteros y solo se construyen las `Fraction`
de los nodos que caen en el plano: **10,4 ms** con el medidor de F13 (23 ms la primera
llamada de esa entrada, con envoltorio). La salida es **idéntica** en las 21 llamadas de las
pruebas (incluidos `sigma` y `contado`).
Prueba de regresión: `test_el_cristal_baja_de_50_ms` (marca `perf`) en
`test_circuits_ci9_1_semiconductores.py`, que pasa entero (51 pruebas).

**Arreglado después de esta pasada (2026-12-02).** `calc_buck_entrada_armonico` (peor caso
`V1 ∈ [25, 50] V`, `V2 = 10 V`, `P_o ∈ [10, 20] W`, `n = 2`) tardaba **73 ms**: la malla de
comprobación recorría 11 filas de `I_L` × 201 de `D` y evaluaba el armónico 2211 veces, cada
una con un seno a 50 cifras. Como el armónico es **lineal en `I_L`** (amplitud positiva), el
máximo de la malla está siempre en la fila `I_L = I_L,max`: basta con 201 evaluaciones.
Medido: **17,4 ms** con el medidor de F13, con la salida **idéntica** en las 3 llamadas de
las pruebas (`D_peor`, `IL_peor`, `Ix_n_peor` y el sello).
Prueba de regresión: `test_el_buck_entrada_armonico_baja_de_50_ms` (marca `perf`) en
`test_circuits_capacidades_2026_11_30.py`, que pasa entero junto con el fichero de MIT.
Con los cinco arreglos del 2026-12-02 quedan **35** de las 40 por encima de 50 ms.

**Arreglos del 2026-12-03/04 (medidos contra `HEAD` en la máquina actual).** La máquina repite
1,5–2× más lenta que la pasada de referencia (ver «Límites»), así que estas cifras absolutas no
son comparables con las de arriba; lo que sí se midió es el antes/después con el mismo código y
las mismas entradas. La columna «Referencia» es la cifra de la tabla del 2026-12-02.

| Calculadora (función) | Referencia (ms) | `HEAD` aquí (ms) | Ahora aquí (ms) | Salida |
|---|---:|---:|---:|---|
| `calc_tiempo.calc_valor_eficaz` (PWM D = 0,000005) | 197 | 365,1 | 0,07 | idéntica |
| `tecnologia.calc_filtro_emi` (con ESR) | 100 | 128,5 | 23,3 | 5 de 7 casos idénticos; 2 con diferencia relativa ≤ 2,8e-27 |
| `tecnologia.calc_fiabilidad` (serie + Arrhenius) | 98 | 134,6 | 0,34 | idéntica en 7 estructuras |
| `potencia_ac.calc_rectificador_3f` (solape, α = 30°) | 93 | 169,9 | 31,9 | valores idénticos en 20 casos; solo cambia el texto del sello (menciona el Newton) |
| `calc_dispositivos.calc_bjt_q` (tabla β(IC), peor entrada) | 92 | 108,3 | 45,8 | valores idénticos en 361 casos; el VCE del sello Ebers-Moll cambia ≤ 3,3e-14 rel. y 5 casos sintéticos antes divergentes ahora verifican |
| `dispositivos_ext.calc_vt_cuerpo` (peor de las 10 llamadas) | 216 | 372,7 | 35,6 | idéntica en las 10 llamadas de las pruebas (valor, veredicto y detalle) |
| `calc_potencia_conmutada.calc_rectificador_linea` (3 fases) | 71 | 112,9 | 31,4 | idéntica en 10 casos |
| `analisis_biquad.calc_biquad_estado` (Tow-Thomas) | 70 | 93,1 | 43,1 | idéntica en 44 casos |
| `analisis_filtros.calc_twin_t` (δ = 0,05) | 62 | 129,6 | 40,2 | idéntica en 44 casos |
| `diseno_banda.calc_diseno_tow_thomas` (1 kHz, Q = 5) | 60 | 93,3 | 44,9 | idéntica en 44 casos |
| `rf_lineas.calc_multiseccion` (Chebyshev, N = 3) | 132 | 128,3 | 41,9 | idéntica en 7 diseños (valor, detalle y digest) |
| `calc_dispositivos_fisica.calc_diodo_tramos_polarizado` (perfil gradual) | 112 | 115,4 | 11,1 | idéntica en 12 casos (valor, veredicto y traza) |
| `potencia_ac.calc_potencia_armonicos` (4 armónicos) | 887 | 773,8 | 10,1 | idéntica en 6 casos (valor, veredicto, método, detalle y traza) |
| `respuesta_general.calc_fourier_filtro` (1 MHz, sintonía) | 752 | 1 543,9 | 21,4 | `armonicos`, `K` y traza idénticos; las 8 muestras de entrada y salida cambian ≤ 2,8e-48 rel.; la desviación del sello cambia en sus últimas cifras y el ejercicio de 1 MHz pasa de «fuera_de_rango» a «verificado» |
| `magneticos.calc_perdidas_magneticos` (1 MHz, a = 0,5 mm) | 630 | 1 239,4 | 20,9 | idéntica en 20 casos válidos (valor, veredicto, método, detalle y traza) y en los 10 rechazos; el peor caso aquí es 24,1 ms (Steinmetz + Dowell) |

† Arreglo del 2026-12-03/04 o 2026-12-05; ver abajo. ‡ `calc_mfb_pasabanda` también bajó de 35,8 a 18,5 ms al
quitar el `decimal_atan2` de `_h`, pero en esta máquina `HEAD` ya estaba por debajo de 50 ms:
el 98 ms de la referencia no se reproduce y **no se cuenta** como arreglo (ver «Límites»).

Si se mantiene la reducción relativa medida aquí, las quince entradas de la tabla quedarían por
debajo de 50 ms y el recuento bajaría a **20**; es una **proyección**, no una medición: la pasada
de referencia del 2026-12-02 no se ha repetido y el recuento de la tabla sigue siendo **35**.

El medidor de F13 (máximo en caliente, no el mejor de 3) en esta misma máquina lenta da
`calc_valor_eficaz` **35,1 ms**, `calc_filtro_emi` **24,4**, `calc_fiabilidad` **0,7**,
`calc_rectificador_linea` **38,6**, `calc_rectificador_3f` **37,2**, `calc_bjt_q` **47,3**,
`calc_vt_cuerpo` **34,9**, `calc_multiseccion` **43,2**,
`calc_diodo_tramos_polarizado` **11,1**, `calc_potencia_armonicos` **17,0**, `calc_fourier_filtro` **33,8**, `calc_perdidas_magneticos` **33,9**, `calc_biquad_estado` **69,2**, `calc_twin_t` **64,7** y
`calc_diseno_tow_thomas` **58,4**; solo las tres de biquad, Twin-T y Tow-Thomas siguen por encima
de 50 ms en esta pasada. Por eso la proyección a 20 no se presenta como cumplimiento: falta
repetir la pasada de referencia.

**`calc_biquad_estado` y `calc_diseno_tow_thomas` (2026-12-03).** El contraste con el MNA
resolvía 8 frecuencias dos veces (paso banda y paso bajo, 16 `solve_ac`) sobre el mismo
circuito. Ahora se resuelve una vez por frecuencia y se leen las dos tensiones de la misma
solución (`_desviaciones_mna`): **93,1 → 43,1 ms** y **93,3 → 44,9 ms** en esta máquina. La
salida es idéntica en los 44 casos de la captura (MFB, Tow-Thomas, Twin-T, notch, Sallen-Key y
diseños). Pruebas: `test_el_biquad_de_estado_baja_de_50_ms` y
`test_el_diseno_tow_thomas_baja_de_50_ms`.

**`calc_twin_t` (y `calc_notch`) (2026-12-03).** `_minimo_modulo` hacía 400 puntos más dos
secciones áureas de 120 pasos y, en cada evaluación, `_modulo_fase` calculaba también
`decimal_atan2` a 50 cifras; ningún llamador usaba la fase. Ahora `_modulo` devuelve solo
`|H(jω)|`: **129,6 → 40,2 ms** en el Twin-T desajustado (`δ = 0,05`). `calc_notch` usa el mismo
barrido; su caso de valle ya era barato (0,2 ms) y no estaba en las 40. La salida es idéntica
en los 44 casos de la captura. Prueba: `test_el_twin_t_desajustado_baja_de_50_ms`.

**`calc_filtro_emi` (2026-12-03).** La rejilla geométrica de 601 puntos elevaba `Decimal(k)/600`
en cada punto; ahora se construye multiplicando por la razón (una sola potencia). **128,5 →
23,3 ms** con ESR. De 7 casos capturados, 5 son idénticos y 2 cambian solo por redondeo de la
rejilla: `f_antiresonancia` relativa ≤ 2,8e-27 y `Zpico` 6,1e-50 (la afinación posterior por
sección áurea absorbe la diferencia). Prueba: `test_el_filtro_emi_con_esr_baja_de_50_ms`.

**`calc_fiabilidad` (2026-12-03).** El MTBF se integraba con 400 intervalos de Gauss (unas
6 000 `Decimal.exp` por llamada). Ahora `R(t)` se expande como polinomio en `e^{−λ_i t}` y se
integra término a término: es exacto para el modelo de λ constante y cuesta **134,6 → 0,34 ms**
(serie + Arrhenius). En las 7 estructuras capturadas (serie, paralelo, mixta y hasta 14
componentes) `R`, `MTBF` y `AF` coinciden dígito a dígito con `HEAD`; con λ de escalas muy
dispares el valor puede diferir del anterior, porque el nuevo es el exacto y la cuadratura era
la aproximada. En el peor caso de 14 componentes el método exacto sigue tardando ~1,2 s (no es
una entrada de F13). Prueba:
`test_la_fiabilidad_baja_de_50_ms`; el MTBF de un árbol de cuatro componentes se contrasta
además con `scipy.integrate.quad` en
`test_fiabilidad_mtbf_de_un_arbol_contra_integral_numerica`.

**`calc_valor_eficaz` (2026-12-03).** Dos costes distintos: el seno muestreaba 2 000 senos a 50
cifras para un contraste que acepta 1e-3 (con 400 el medio se desvía 2,1e-5 y el eficaz sigue
exacto), y el PWM de 200 000 puntos construía y sumaba la lista de unos para una comprobación
que solo necesita el conteo. Ahora el seno usa 400 puntos y el PWM calcula el número de unos en
O(1) sobre la malla alineada: **124,2 → 21,5 ms** (seno) y **365,1 → 0,07 ms** (PWM D =
0,000005, la entrada que fijaba los 197 ms de la tabla). Las cifras publicadas son idénticas en
los 9 casos capturados; solo cambia el texto del sello del seno («400 puntos» en vez de «2000»).
Pruebas: `test_el_valor_eficaz_del_seno_baja_de_50_ms` y
`test_el_valor_eficaz_del_pwm_en_el_borde_baja_de_50_ms`.

**`calc_rectificador_linea` (2026-12-04).** Los coeficientes de Fourier de la onda de línea
integraban cada tramo de 30° con 16 paneles de Gauss; el integrando es la onda (constante por
tramos) por un seno o un coseno, así que 3 paneles bastan: el error medido de `I₁` frente a la
fórmula es ≤ 9,4e-21 (tolerancia 1e-15) y el de `DPF` ≤ 1e-49, en α = 0–178° con 1 y 3 fases.
**112,9 → 31,4 ms** en esta máquina (la referencia era 71 ms) y las cifras publicadas son
idénticas en los 10 casos capturados. El medidor de F13 da 38,6 ms de máximo en caliente.
Prueba: `test_el_rectificador_linea_baja_de_50_ms`.

**`calc_rectificador_3f` (2026-12-04).** El contraste de solape resolvía μ con **120
bisecciones** sobre el área de Gauss de conmutación, y cada bisección volvía a integrar los 4
paneles. Ahora hace 10 bisecciones y un Newton acotado sobre la **misma** área (derivada
`(√2V_LL/2)·sen(α+μ)`): μ coincide con el de las 120 bisecciones a **1,2e-36** y con la fórmula
cerrada a **3e-19** (tolerancia 1e-20) en 945 casos del dominio (α = 0–90°, I = 1–200 A,
L_c = 0,05–2 mH). **169,9 → 31,9 ms** en esta máquina (la referencia era 93 ms) y los valores
publicados son idénticos en los 20 casos capturados, incluidos los de fuera de rango y error de
conmutación; solo cambia el texto del sello, que ahora dice «bisección y Newton acotado» en vez
de «bisección». El medidor de F13 da 37,2 ms de máximo en caliente. Prueba:
`test_el_rectificador_3f_con_solape_baja_de_50_ms`.

**`calc_bjt_q` con tabla β(IC) (2026-12-04).** El peor caso de las pruebas (tabla de cinco
puntos, IC ≈ 13 mA, **92 ms** de referencia) tenía dos costes. El muestreo del punto fijo
recalculaba **tres logaritmos por muestra**: los de los extremos del tramo son constantes de la
llamada y el de la muestra ya se conoce al generarla como `x = exp(la + (lb−la)·k/400)`; ahora
se reutilizan (con el logaritmo exacto solo si la muestra cae en el entorno del cero). El
contraste de Ebers-Moll arrancaba Newton en cero y gastaba **14 iteraciones**; ahora arranca en
las tensiones del divisor y gasta ~5, con vuelta al arranque certificado en cero si no converge.
**108,3 → 45,8 ms** en esta máquina (mejor de 5; el medidor de F13 da 47,3 ms de máximo en
caliente). En 361 casos capturados los valores publicados son idénticos; el VCE del sello
Ebers-Moll cambia en los últimos dígitos (≤ 3,3e-14 relativo) y 5 casos sintéticos de saturación
que antes daban `Newton: DIVERGED` ahora convergen y verifican. Prueba:
`test_el_punto_q_con_tabla_baja_de_50_ms`.

**`calc_vt_cuerpo` (2026-12-04).** La comprobación del efecto cuerpo era una doble bisección de
**250×200 iteraciones fijas** (50 000 raíces cuadradas a 50 cifras) para comparar con la forma
cerrada; a partir de ~166 pasos el intervalo ya es menor que un ulp del contexto, así que las
iteraciones sobrantes no añadían precisión. Ahora cada bucle para al llegar a **1e-20 relativo**
(cinco órdenes por debajo de la tolerancia 1e-15 del veredicto) y el intervalo inicial es el
físico [V_FB, V_FB + 2φ_F − V_BS + γ√(2φ_F − V_BS)] en vez de ±10 V. **372,7 → 35,6 ms** en esta
máquina; las 10 llamadas de las pruebas dan **resultado idéntico** (valor, veredicto y detalle) y
el medidor de F13 da 34,9 ms de máximo en caliente. Prueba:
`test_el_efecto_cuerpo_baja_de_50_ms`.

**`calc_multiseccion` (2026-12-05).** El rizado Chebyshev se comprobaba con **201 cascados
exactos de líneas** por pasada: cuatro pasadas del refinado más otros dos barridos completos en
el segundo camino (1 207 `_gamma_mod` por llamada). La red es simétrica
(`Z_1·Z_N = Z_0·Z_L`), así que `|Γ(θ)| = |Γ(π−θ)|`: se evalúan los 101 puntos de media banda y
se reflejan (la malla sigue teniendo 201 puntos; el candidato al máximo se recalcula directo
para no mover el último dígito). Además, si el refinado converge, su última pasada ya es el
rizado que comprueba el segundo camino y se reutiliza. **128,3 → 41,9 ms** en esta máquina (la
referencia era 132 ms; el medidor de F13 da **43,2 ms** de máximo en caliente). Los siete
diseños comparados (N = 2, 3 y 4, ambos sentidos y la rama de BW) dan valor, detalle y digest
idénticos. Prueba: `test_el_transformador_multiseccion_baja_de_50_ms`.

**`calc_diodo_tramos_polarizado` (2026-12-05).** El segundo camino del salto de potencial en la
zona neutra p integraba d ln|N| con **4 000 muestras** y dos logaritmos de 50 cifras por muestra
(**8 000 `ln`** por llamada). En cada tramo del perfil N es lineal, así que ln|N| es una primitiva
exacta y la suma de los saltos telescopa a ln|N(XP)| − ln|N(x0)| sea cual sea el muestreo: los
puntos intermedios se cancelaban entre sí y no aportaban ni un dígito. Se recorre cada tramo del
perfil (los mismos valores en los extremos y en los nudos), que es la misma integral exacta con
dos logaritmos por tramo. **115,4 → 11,1 ms** de peor llamada aquí (la referencia era 112 ms); el
medidor de F13 da **11,1 ms** de máximo en caliente. Los 12 casos comparados (los 3 de las
pruebas y 9 variantes de perfil, polarización, `ni`, `eps_s`, `vt` y regla de 60 mV) dan **valor,
veredicto, método, detalle y traza idénticos**. Prueba:
`test_el_diodo_tramos_polarizado_baja_de_50_ms`.

**`calc_potencia_armonicos` (2026-12-05).** El segundo camino integraba v·i e i² en un periodo
con **60 paneles de Gauss por armónico de orden máximo** (480 paneles y 2 400 nodos para 4
armónicos), recalculando en cada nodo √2, π y la fase de cada armónico (más de 21 000
`decimal_sin` por llamada), y repetía la onda de corriente en las dos integrales. La onda es una
suma finita de armónicos: i² llega al orden 2·n_máx y v·i a n_máx+1. La regla del trapecio con
**M = 4·n_máx+2 puntos espaciados** es exacta para todo armónico de orden |k| < M, así que integra
ambos sin error de cuadratura (el contraste medido queda ≥30 órdenes por debajo de la tolerancia
1e-12 en 132 juegos de armónicos, 1–40 órdenes y fases de 0 a 180°), y una sola pasada evalúa los
dos integrandos. **773,8 → 10,1 ms** de peor llamada aquí (la referencia era 887 ms; el A/B en el
mismo proceso da ~30× y la máquina oscila 1,5–2× entre estados); el medidor de F13 da
**11,2–17,0 ms** de máximo en caliente según el estado. Los 6 casos comparados (los de las pruebas y variantes de 1 a 25
armónicos) dan **valor, veredicto, método, detalle y traza idénticos**. Prueba:
`test_la_potencia_con_armonicos_baja_de_50_ms`.

**`calc_fourier_filtro` (2026-12-05/06).** Las ocho muestras de entrada y salida se sumaban término
a término: 8 muestras × 2 sumas × ~200 armónicos = **3 200 `decimal_sin`/`decimal_cos` por llamada**
(con reducción de ángulo y serie de Taylor a 50 cifras), y la comprobación ZOH gastaba hasta **400
periodos de 400 pasos** esperando el régimen permanente. Ahora se usa que los muestreos son
t_j = (2j+1)T/16: n·ω₀·t_j = n(2j+1)π/8, así que seno y coseno solo dependen de n(2j+1) módulo 16.
Sumando por n mod 16, cada muestra es una combinación de **16 sumas parciales** con una tabla de 16
senos y cosenos, y (Re H, Im H) sale gratis de `_h_jw` (antes se calculaban |H| y la fase y se
volvía a seno y coseno). El régimen permanente se resuelve como el **punto fijo del mapa de un
periodo**, (I − A_p)x = b_p, en vez de iterarlo: un transitorio con τ = 20·T no llega a 1e-12 en 400
periodos y el ejercicio de 1 MHz se quedaba en «no llegó a régimen». **1 543,9 → 21,4 ms** en la peor
llamada aquí (la referencia era 752 ms); el medidor de F13 da **33,8 ms** de máximo en caliente con
las 31 llamadas (la primera, 20,1 ms). Las 8 muestras de `entrada` y `salida` difieren de las
anteriores en **≤ 2,8e-48 relativo** (oráculo nuevo: `test_muestras_contra_la_suma_directa`, que
vuelve a sumar término a término a 1e-40); `armonicos`, `K`, `w0`, `dc_in`, `dc_out` y la traza son
idénticos. La `desviación` del sello cambia en sus últimas cifras (≤ 2,6e-4 relativa a un valor de
~2e-8) porque la simulación pasa a dar el punto fijo exacto en vez del periodo 9–174; el ejercicio de
1 MHz pasa de **fuera_de_rango** (no llegaba a régimen) a **verificado** (desviación 7,8e-6) y el pasa
alto de las pruebas sigue en **difiere** (5,0059e-3 frente al umbral 5e-3). Prueba:
`test_el_filtro_por_fourier_baja_de_50_ms`.

**`calc_perdidas_magneticos` (2026-12-06).** Los dos contrastes numéricos gastaban casi todo el
tiempo. El pelicular evaluaba tres integrales radiales de J₀ con **60 paneles de Gauss × 5 puntos ×
2 Bessel por nodo** (el mismo J₀(γr) se recalculaba tres veces y J₀(γa) en cada nodo) y la serie de
J_n llamaba a `abs()` —una raíz— solo para comprobar la convergencia del término (73 188 raíces en
la peor llamada). La difusión de Dowell resolvía `H'' = γ²H` con **40 + 8Δ paneles por capa** y dos
`exp` complejas por nodo (cada una con su seno y coseno). Ahora las tres integrales radiales
comparten la evaluación de J₀ y una sola pasada de Gauss, la serie compara el módulo al cuadrado y la
difusión calcula e^{±g} con un único `exp`/`seno`/`coseno`. Los paneles bajan a **16** en la radial
(regla `max(16, min(60, 2⌈a/δ⌉))`) y a **⌈1,5Δ⌉** en la difusión: un barrido contra 300 y 160
paneles, para a/δ de 0,01 a 40 (y hasta 60 con el tope de 60 paneles) y Δ de 0,02 a 20 con m =
1, 5 y 10, deja el error en **≤ 7e-12** y **≤ 1e-11** frente a tolerancias de contraste de **1e-8**
y **1e-9** respectivamente; no se recorta
la verificación por debajo de lo que esas tolerancias piden. **1 239,4 → 20,9 ms** en la peor
llamada de `HEAD` (la referencia era 630 ms) y **441,6–1 239,4 → 8,9–24,1 ms** en los ocho casos
medidos; el medidor de F13 da **33,9 ms** de máximo en caliente con 26 llamadas (la primera, 19,2).
Las **20 salidas válidas son idénticas** en valor, veredicto, método, detalle y traza (comparadas
contra `HEAD` con el mismo banco de entradas) y los **10 rechazos** lanzan el mismo error. Prueba:
`test_las_perdidas_magneticas_bajan_de_50_ms`.

Las 21 con una sola llamada (frío, no comparable): `amplificadores_an.calc_polos_inferiores`
(134,9 ms), `calc_ac.calc_transformador` (2,6), `calc_analogico.calc_espejo` (0,1),
`calc_analogico.calc_opamp_real` (0,2), `calc_analogico.calc_realimentacion` (0,1),
`calc_analogico.calc_sallen_key` (0,1), `calc_dc.calc_divisor_diseno` (42,7),
`calc_dc.calc_thevenin_carga` (0,2), `calc_dispositivos.calc_rectificador` (0,1),
`calc_dispositivos_fisica.calc_barra` (0,1), `calc_dispositivos_fisica.calc_campo_lineal`
(0,1), `calc_dispositivos_fisica.calc_mos_lineal` (0,2), `calc_unidades.calc_cifras` (0,1),
`calc_unidades.calc_dimensional` (0,1), `dispositivos_ext.calc_mos_ron` (0,2),
`inversor_mos.calc_inversor_energia` (68,5), `magneticos.calc_perdidas_semiconductor` (1,0),
`polarizacion_bjt.calc_bjt_diseno` (15,0), `rf_lineas.calc_linea_inversa` (1,0),
`rf_lineas.calc_pulso_linea` (0,1), `sistemas_an.calc_interruptor_sh` (10,0).

### Errores y avisos de esta medición

- **F1 rejilla 10×20**: 405 ms (objetivo < 100 ms). No cumple.
- **F2 50 BJT**: 6 517 ms, una sola pasada (objetivo < 1 s). No cumple. **2026-12-24**: 0,14 s en el contenedor Linux, cumple; la prueba ya no va como fallo esperado. Sin repetir en el equipo de referencia.
- **F4 transitorio**: 3 754 775 ms, una sola pasada (objetivo < 3 s). No cumple. Ojo: con
  «auto», `corre` elige el motor **exacto** (31 nudos < 40) y no hay plazo de 60 s en el
  medidor; **no es la cifra de 8,8 s** del contenedor, que pidió `motor=rapido`. La fila mide
  lo que hace la simulación por defecto con 100 000 pasos.
- **F13**: 40 de 192 calculadoras en caliente superan 50 ms (tabla arriba); **35** después de
  arreglar `calc_bandgap_curvatura` (52 → 10,3 ms), `calc_union_perfil` (54 → 33,8 ms),
  `calc_cristal` (168 → 10,4 ms) y `calc_buck_entrada_armonico` (73 → 17,4 ms), con salida
  idéntica, y `calc_sujetador` (55 → 23,6 ms, misma salida en las pruebas). **13 más** tienen
  arreglo del 2026-12-03/04 y del 2026-12-05 medido contra `HEAD` en esta máquina lenta: la
  proyección es **22**, pero la pasada de referencia no se ha repetido (ver «Arreglos del
  2026-12-03/04»).
- **F8**: pytest código 1 por los 6 fallos de entorno listados; ningún umbral de F8 falla.
- **F14, primera pasada**: `UnicodeEncodeError` al imprimir «≥» en consola cp1252; con
  `PYTHONUTF8=1` la suite pasa 11/11. Es un fallo de la consola, no de la medición.

### Límites

- **No se ejecutó** `tests/test_circuits_ci16_rendimiento_motor.py` en esta máquina (las
  filas F1–F5 salen del medidor, no de sus `xfail(strict=True)`); tampoco las pruebas marcadas
  `external` (pintado en pantalla real) ni la CI de GitHub.
- Todo se midió con Qt `offscreen`; el pintado real de pantalla no se midió aquí (lo mide
  `test_circuits_ci4_rendimiento.py`, marca `external`).
- F2, F4 y F5 son una sola pasada; el ruido de la máquina puede moverlas y no se repitieron.
- F1–F5 y F8–F13 miden los circuitos de las pruebas, no «todo circuito» de ese tamaño.
- Las cifras son de esta máquina concreta; no se extrapolan a otros equipos.
- **Comprobación posterior (2026-12-03)**: al repetir la suite `perf` ya registrada, F11 y F12
  fallan (F12: 1 288 ms frente a 1 s) y los tiempos salen **1,5–2× más lentos** que en la pasada
  del 2026-12-02 (medido con el mismo código sin tocar esas filas, carga de CPU ~6 %, plan de
  energía «Equilibrado»). La causa no se ha identificado; las cifras de esta sección son las de
  la pasada del 2026-12-02 y no se han reemplazado por las de una máquina más lenta.

- **Arreglos del 2026-12-03/04, 2026-12-05/06 y 2026-12-06**: las quince entradas se midieron contra `HEAD` en
  esta máquina lenta; las pruebas `perf` de biquad, Tow-Thomas y Twin-T superaron los 50 ms en algunas
  repeticiones (51–67 ms) pese a quedar ~2× por debajo de `HEAD`. En varias pasadas de las 8
  pruebas `perf` de estos ficheros, una dio **8/8** y las demás **5/8** (biquad, Tow-Thomas y
  Twin-T); la variación es de la máquina. No se ha repetido la pasada de referencia, así que no
  se declaran cumplidas hasta esa medición. Las pruebas `perf` de los dos rectificadores
  (2026-12-04) sí pasan aquí: `calc_rectificador_linea` **31,4 ms** de mejor de 3 y **38,6 ms**
  de máximo en caliente; `calc_rectificador_3f` **31,9 ms** de mejor de 3 y **37,2 ms** de máximo
  en caliente; `calc_bjt_q` **45,8 ms** de mejor de 5 y **47,3 ms** de máximo en caliente (pasa
  por poco: es la prueba `perf` más justa de esta máquina); `calc_vt_cuerpo` **35,6 ms** de mejor
  de 3 y **34,9 ms** de máximo en caliente. `calc_multiseccion` (2026-12-05) da **41,9 ms** de
  mejor de 3 y **43,2 ms** de máximo en caliente; pasa, pero es la segunda prueba `perf` más
  justa de esta máquina tras `calc_bjt_q`. `calc_diodo_tramos_polarizado` (2026-12-05) da
  **10,9 ms** de mejor de 3 y **11,1 ms** de máximo en caliente. `calc_potencia_armonicos`
  (2026-12-05/06) da **10,1 ms** de mejor de 20 y **11,2–17,0 ms** de máximo en caliente.
  `calc_fourier_filtro` (2026-12-05/06) da **21,4 ms** de mejor de 9 y **33,8 ms** de máximo en
  caliente; es la única de las nuevas que cambia valores visibles (muestras ≤ 2,8e-48 relativo), el
  texto de la desviación y el veredicto de un ejercicio («no llegó a régimen» → verificado), como se
  detalla arriba. `calc_perdidas_magneticos` (2026-12-06) da **9,0–24,1 ms** de mejor de 3 y
  **33,9 ms** de máximo en caliente; sus 20 salidas son idénticas.

## Contenedor Linux (2026-11-24, histórico)

Máquina: el contenedor Linux de esta sesión (4 CPU, Python 3.13, Qt `offscreen`, sin pantalla).
**No es el equipo de referencia** (la medición del equipo de referencia está arriba); tampoco se
midió en los runners de GitHub. Las cifras son el mejor de 3 repeticiones, salvo donde se dice
otra cosa.

### Pruebas `perf` — contenedor, 2026-11-24 (`tests/test_circuits_ci16_rendimiento.py`)

Orden: `QT_QPA_PLATFORM=offscreen python -m pytest -m perf -s tests/test_circuits_ci16_rendimiento.py`
→ **11 pasan** (2026-11-24). Umbrales del spec, sin relajar.

| Fila | Qué se mide | Objetivo | Medido |
|---|---|---|---|
| F6 | `resolver_dc` (clasificar, elegir, ejecutar, segundo camino, sello) en una escalera y una rejilla de 8 nudos | < 300 ms | 1,1 ms y 2,8 ms |
| F7 | resolver + `CircuitTutorService.explica` en los 5 niveles + Markdown en un `QTextBrowser`, rejilla de 8 nudos | < 500 ms | peor nivel («detallado») 14–22 ms |
| F8 | `dibujo.pasos` en la rejilla de 8 nudos, modos `continua` y `thevenin` | < 200 ms por paso | 0,1 y 8,4 ms |
| F11 | trayectoria del motor (`trayectoria_smith`) + `SmithPlot.fijar` (con la comprobación de ROE) + pintado, 10 000 puntos | < 100 ms | 72–81 ms (motor 26–27 ms; antes, solo el motor, ~0,93 s) |
| F12 | abrir un diseño guardado de 5 000 elementos (`repo.load_circuit`) | < 1 s | **2 585 ms antes**, 232–236 ms después del arreglo |
| F12 | importar un `circuits/1` de 5 000 elementos (0,8 MB), con la escritura en la base | < 1 s | **1 546 ms antes**, 306–318 ms después |
| F12 | `SchematicView.set_circuit` + primer pintado, 5 000 elementos | < 1 s | 711–741 ms |
| F14 | `templates.genera` en las **16 plantillas × 5 niveles × 3 semillas** (240) | < 1 s cada una | 240 generadas, 0 rehusadas; peor 152 ms (`bjt-polarizacion`, nivel 5) |
| F15 | `corrige` de una pregunta `circuito` (RC de 7 secciones, 8 nudos): continua, 5 frecuencias y transitorio | < 3 s | 1 087–1 179 ms |

**Defecto de F12, corregido.** `Circuit.add` rehace el conjunto de referencias en cada pieza
(O(n)), y `from_netlist`, `from_storage` y `SchematicDoc.to_circuit` lo llamaban por cada pieza:
cargar era cuadrático (`from_storage` hasta lo hacía dos veces). Ahora usan
`Circuit._add_en_bloque`, con la misma comprobación y el mismo mensaje. `add` no ha cambiado.
Pruebas: `test_circuits_ci16_carga_en_bloque.py` (9: el resultado es el mismo que el de `add`
pieza a pieza en 5 circuitos al azar, y los duplicados se rechazan igual en los tres cargadores).
Con el código anterior, las dos pruebas `perf` de F12 fallan (2 585 y 1 546 ms).

**Defecto hallado al medir F11, corregido.** El botón «Carta de Smith…» de la página Circuitos
lanzaba siempre `TypeError` (`SmithDialog` no aceptaba `admisible`), y la carta «Admitancia (Y)»
era idéntica a la «Z». Prueba: `test_circuits_ci16_smith_dialogo.py`.

Límites:
- F11 (actualizado el 2026-11-24, después): la trayectoria del motor tardaba ~0,93 s con
  10 000 puntos (un coseno y un seno en `Decimal` por punto). Ahora multiplica por el giro de un
  paso y vuelve a la evaluación directa cada 256 puntos y en el último: 26–27 ms. Diferencia con
  la evaluación directa < 1,1e-23 en los casos medidos (incluido βl = 10⁶ grados); contra
  `cmath`, < 1e-12. Además, `comprueba_roe` compara |Γ|² (una raíz en vez de 10 000: de 38 a
  ~10 ms) y trata como empate lo que difiere en menos de una parte en 10³⁰, así que en una
  línea sin pérdidas el máximo es la carga y no un punto cualquiera (antes, el 748). Pruebas:
  `test_circuits_ci16_smith_trayectoria.py`. La cifra es de este contenedor (pintado sin
  pantalla), no del equipo de referencia.
- F12: el pintado es sin pantalla; el de pantalla real lo mide `test_circuits_ci4_rendimiento.py`
  (marca `external`).
- F6, F7 y F15 usan dos redes concretas, no «todo circuito de 8 nudos».

### F8 — contenedor, 2026-11-24: cada modo con las entradas de las pruebas (`tools/ci16_mide_transformaciones.py`)

Orden: `python tools/ci16_mide_transformaciones.py salida.json <36 ficheros que usan dibujo> -m "not perf and not external"`
(los ficheros son los que contienen `dibujo`, `_transform_pasos` o `_transform_modo`). Pytest
terminó con código 0.

**Los 11 modos** de `dibujo.MODOS` se midieron en caliente. Peor promedio por paso: `pequena_senal`
12,7 ms (3 pasos, 38 ms en total); `thevenin` 8,6; `dos_puertos` 5,6; el resto, por debajo de
1,5 ms. Ninguno se acerca a 200 ms. Límites: es el **promedio** de los pasos de una llamada (el
motor construye la secuencia entera de una vez), y los circuitos de las pruebas son pequeños.

### F13 — contenedor, 2026-11-24: cada calculadora con las entradas de las pruebas (`tools/ci16_mide_calculadoras.py`)

Orden: `python tools/ci16_mide_calculadoras.py salida.json <85 ficheros que llaman a calc_*> -m "not perf"`.
Pytest terminó con código 0.

Inventario: **186** calculadoras en `CALC` y **188** funciones `calc_*` en
`domain/circuits/circuits` (ninguna sin llamar). En caliente (2 llamadas o más) se midieron
**167**: **133 cumplen** (< 50 ms con todas sus entradas de prueba) y **34 no cumplen** con
alguna. Mediana de los máximos: 1,4 ms. Otras **21** solo tienen una llamada (en frío, con las
importaciones): su cifra no es comparable y quedan **sin medir en caliente**.

El máximo es el de la entrada más lenta de las pruebas, que puede ser un caso extremo puesto a
propósito. No se han optimizado: es otra tarea. Todas ellas corren en el hilo de la interfaz
cuando se abren desde un diálogo (E10).

| Calculadora (función) | Llamadas | Peor (ms) |
|---|---|---|
| `calc_integrador.calc_derivador` | 49 | 27 099 |
| `potencia_ac.calc_spwm` | 6 | 22 508 |
| `sistemas_an.calc_pll` | 6 | 10 693 |
| `calc_integrador.calc_integrador` | 81 | 3 195 |
| `fisica_semiconductores.calc_portadores_fd` | 7 | 1 782 |
| `convertidores.calc_dcdc` | 55 | 1 567 |
| `sistemas_an.calc_dac` | 5 | 1 533 |
| `convertidores.calc_aislado` | 8 | 1 464 |
| `respuesta_general.calc_fourier_filtro` | 18 | 1 020 |
| `potencia_ac.calc_potencia_armonicos` | 3 | 843 |
| `magneticos.calc_perdidas_magneticos` | 14 | 594 |
| `calc_tiempo.calc_valor_eficaz` | 44 | 490 |
| `respuesta_general.calc_excitacion_general` | 15 | 456 |
| `amplificadores_an.calc_ota_cfa` | 5 | 361 |
| `tecnologia.calc_bateria_thevenin` | 13 | 282 |
| `inversor_mos.calc_inversor_mos` | 24 | 239 |
| `calc_tiempo.calc_rc_tau` | 2 | 231 |
| `polarizacion_bjt.calc_frecuencias_bjt` | 2 | 231 |
| `fisica_semiconductores.calc_cristal` | 31 | 192 |
| `amplificadores_an.calc_etapa_potencia` | 8 | 186 |
| `recortadores.calc_recortador` | 11 | 168 |
| `diseno_banda.calc_fliege` | 61 | 166 |
| `amplificadores_an.calc_cascode` | 2 | 162 |
| `rf_lineas.calc_multiseccion` | 3 | 130 |
| `tecnologia.calc_fiabilidad` | 3 | 124 |
| `calc_dispositivos.calc_bjt_q` | 26 | 104 |
| `analisis_biquad.calc_biquad_estado` | 22 | 95 |
| `potencia_ac.calc_rectificador_3f` | 8 | 82 |
| `recortadores.calc_sujetador` | 12 | 72 |
| `tecnologia.calc_filtro_emi` | 5 | 69 |
| `diseno_banda.calc_diseno_tow_thomas` | 3 | 67 |
| `analisis_filtros.calc_twin_t` | 33 | 66 |
| `analisis_filtros.calc_sallen_key_relacion` | 3 | 63 |
| `no_lineales_an.calc_bandgap_curvatura` | 17 | 51 |

Solo una llamada (cifra en frío): 
`amplificadores_an.calc_polos_inferiores` (136 ms), `calc_ac.calc_transformador` (3 ms), `calc_analogico.calc_espejo` (0 ms), `calc_analogico.calc_opamp_real` (0 ms), `calc_analogico.calc_realimentacion` (0 ms), `calc_analogico.calc_sallen_key` (0 ms), `calc_dc.calc_divisor_diseno` (45 ms), `calc_dc.calc_thevenin_carga` (0 ms), `calc_dispositivos.calc_rectificador` (0 ms), `calc_dispositivos_fisica.calc_barra` (0 ms), `calc_dispositivos_fisica.calc_campo_lineal` (0 ms), `calc_dispositivos_fisica.calc_mos_lineal` (0 ms), `calc_unidades.calc_cifras` (0 ms), `calc_unidades.calc_dimensional` (0 ms), `dispositivos_ext.calc_mos_ron` (0 ms), `dispositivos_ext.calc_umbral_mos` (1 ms), `magneticos.calc_perdidas_semiconductor` (1 ms), `polarizacion_bjt.calc_bjt_diseno` (13 ms), `rf_lineas.calc_linea_inversa` (1 ms), `rf_lineas.calc_pulso_linea` (0 ms), `sistemas_an.calc_interruptor_sh` (17 ms)

#### Clasificación por causa (2026-11-24, después)

Cada una de las 34 se volvió a medir **sola**, en un proceso aparte, con la entrada de prueba
que más tardó (registrada con un complemento de pytest durante las 85 pruebas), la mejor de 3
llamadas en caliente. **32 siguen sin cumplir** con esa entrada. Las otras 2,
`diseno_banda.calc_fliege` (20 ms) y `no_lineales_an.calc_bandgap_curvatura` (46 ms), cumplen
con la entrada que esta vez fue la más lenta, pero la medida de arriba (166 y 51 ms) fue con
otra entrada que no se registró: **siguen contadas como no cumplidas** hasta medir esa. Esta
segunda pasada corrió con 4 procesos en paralelo, así que «la más lenta» puede no ser la misma
que en un solo proceso. La causa es lo que más tiempo propio se lleva con `cProfile`.

| Calculadora | En caliente (ms) | Dónde se va el tiempo |
|---|---|---|
| `calc_integrador.calc_derivador` | 25827 | seno, coseno y exponencial en `Decimal` (simulación híbrida con slew-rate: ~127 000 evaluaciones para buscar los cruces) |
| `potencia_ac.calc_spwm` | 22192 | seno y coseno en `Decimal` (~620 000 llamadas) |
| `sistemas_an.calc_pll` | 11256 | seno en `Decimal` (~384 000 llamadas, simulación del lazo) |
| `calc_integrador.calc_integrador` | 2791 | exponencial en `Decimal` (~120 000, simulación por tramos) |
| `fisica_semiconductores.calc_portadores_fd` | 1825 | exponencial en `Decimal` (~97 000, integral de Fermi-Dirac) |
| `sistemas_an.calc_dac` | 1549 | aritmética de `Fraction` (~1,4 millones de operaciones) |
| `convertidores.calc_aislado` | 1385 | simulación discreta en `control/discrete.py` (~490 000 accesos a matriz) |
| `convertidores.calc_dcdc` | 1168 | simulación discreta en `control/discrete.py` (~400 000 accesos a matriz) |
| `respuesta_general.calc_fourier_filtro` | 835 | bucles de Python de la simulación (`_simulacion`, 480 000 sumas) |
| `potencia_ac.calc_potencia_armonicos` | 809 | seno en `Decimal` (~21 600) |
| `magneticos.calc_perdidas_magneticos` | 599 | serie de Bessel (`_jn`) con complejos propios y raíces en `Decimal` |
| `respuesta_general.calc_excitacion_general` | 445 | seno, coseno y exponencial en `Decimal` (~14 000) |
| `amplificadores_an.calc_ota_cfa` | 324 | barrido en frecuencia: `DecimalComplex` y resolución lineal de alta precisión (122 sistemas) |
| `tecnologia.calc_bateria_thevenin` | 278 | bucle de Python (400 000 evaluaciones de una lambda) |
| `calc_tiempo.calc_valor_eficaz` | 226 | aritmética de `Fraction` (~200 000 comparaciones) |
| `inversor_mos.calc_inversor_mos` | 213 | barrido de la característica (`_i_nmos`, ~195 000 llamadas) |
| `calc_tiempo.calc_rc_tau` | 212 | transitorio del motor MNA (`solve_transient`) con `DecimalComplex` |
| `polarizacion_bjt.calc_frecuencias_bjt` | 203 | aritmética de `Fraction` (~110 000 operaciones) |
| `rf_lineas.calc_multiseccion` | 176 | seno y coseno en `Decimal` (~2 400) y complejos propios |
| `amplificadores_an.calc_etapa_potencia` | 173 | seno en `Decimal` (5 000) en el **segundo camino** (integrales de Gauss del periodo) |
| `amplificadores_an.calc_cascode` | 169 | barrido en frecuencia: `DecimalComplex` y resolución lineal (126 sistemas) |
| `recortadores.calc_recortador` | 142 | seno en `Decimal` (2 000) en el **segundo camino** (fracción recortada por muestreo) |
| `tecnologia.calc_fiabilidad` | 137 | exponencial en `Decimal` (~6 000) |
| `fisica_semiconductores.calc_cristal` | 135 | aritmética de `Fraction` (~140 000 operaciones) |
| `potencia_ac.calc_rectificador_3f` | 124 | seno en `Decimal` (~2 400, cuadraturas) |
| `calc_dispositivos.calc_bjt_q` | 103 | logaritmo en `Decimal` (~2 000) |
| `analisis_filtros.calc_twin_t` | 80 | arcotangente en `Decimal` (649 series) |
| `analisis_filtros.calc_sallen_key_relacion` | 79 | `DecimalComplex` y resolución lineal (36 sistemas) |
| `tecnologia.calc_filtro_emi` | 68 | bucle propio de la función (barrido de impedancia con complejos propios) |
| `analisis_biquad.calc_biquad_estado` | 59 | `DecimalComplex` y resolución lineal (16 sistemas) |
| `diseno_banda.calc_diseno_tow_thomas` | 58 | `DecimalComplex` y resolución lineal (16 sistemas) |
| `recortadores.calc_sujetador` | 57 | seno en `Decimal` (1 200) en el **segundo camino** (simulación de la carga de C) |

**No hay una causa común que se pueda quitar sin cambiar resultados.** Son bucles numéricos:
simulaciones, cuadraturas, muestreos, barridos en frecuencia y aritmética de `Fraction`, a 50
cifras. En las que se han leído a fondo (`calc_etapa_potencia`, `calc_recortador`,
`calc_sujetador`) el coste es el **segundo camino** de comprobación, no el resultado. No se ha
tocado el núcleo `math/trig.py` (`decimal_sin`, `decimal_cos`): lo comparten otros laboratorios,
y otro algoritmo podría cambiar las últimas cifras y con ellas los digest de las trazas. Bajar
de 50 ms pide decidir cómo comprobar (menos muestras, comprobación en coma flotante como oráculo
independiente, o dar el resultado antes y la comprobación después en un hilo).
