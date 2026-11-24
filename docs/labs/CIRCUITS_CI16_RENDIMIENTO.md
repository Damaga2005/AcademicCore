# CI-16: rendimiento de §19.3 medido el 2026-11-24 (filas F6–F8 y F11–F15)

Máquina: el contenedor Linux de esta sesión (4 CPU, Python 3.13, Qt `offscreen`, sin pantalla).
**No es el «equipo de referencia» del spec** y no se ha medido en él ni en los runners de
GitHub. Las cifras son el mejor de 3 repeticiones, salvo donde se dice otra cosa.

## Pruebas `perf` (`tests/test_circuits_ci16_rendimiento.py`)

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

## F8: cada modo con las entradas de las pruebas (`tools/ci16_mide_transformaciones.py`)

Orden: `python tools/ci16_mide_transformaciones.py salida.json <36 ficheros que usan dibujo> -m "not perf and not external"`
(los ficheros son los que contienen `dibujo`, `_transform_pasos` o `_transform_modo`). Pytest
terminó con código 0.

**Los 11 modos** de `dibujo.MODOS` se midieron en caliente. Peor promedio por paso: `pequena_senal`
12,7 ms (3 pasos, 38 ms en total); `thevenin` 8,6; `dos_puertos` 5,6; el resto, por debajo de
1,5 ms. Ninguno se acerca a 200 ms. Límites: es el **promedio** de los pasos de una llamada (el
motor construye la secuencia entera de una vez), y los circuitos de las pruebas son pequeños.

## F13: cada calculadora con las entradas de las pruebas (`tools/ci16_mide_calculadoras.py`)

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

### Clasificación por causa (2026-11-24, después)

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
