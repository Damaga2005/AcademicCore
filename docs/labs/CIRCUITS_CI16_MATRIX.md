# CI-16: matriz trazable de «Pulido y certificación» (empezada el 2026-11-23)

Fuente: `CIRCUITS_LAB.md` §21.2 (fila CI-16), más los puntos que esa fila resume:
- §17.7 Accesibilidad y §17.8 Localización;
- §19.1 Seguridad, §19.2 Límites y §19.3 Rendimiento;
- §20.1, filas Accesibilidad, Seguridad, Rendimiento y Literales;
- §20.3, criterios globales de aceptación.

Hay una fila por punto del spec y ninguno queda sin clasificar.

Estados:
- **hecho**: implementado y probado, en el alcance de la columna «Límite».
- **parcial**.
- **no hecho**.
- **previo**: hay evidencia de otra fase, que se cita, pero **no se ha reauditado en CI-16**. No cuenta como hecho.
- **n/a**.

Pruebas en local: Linux, Python 3.13, Qt sin pantalla. **La CI de GitHub no se ha ejecutado** y no se ha usado ningún lector de pantalla real.

## A. Accesibilidad (§17.7, §20.1, §20.3.11)

| # | Punto | Implementación / evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| A1 | Todo el flujo principal solo con teclado | — | no hecho | no hay prueba que recorra el flujo enunciado → esquema → resolución con el teclado |
| A2 | Lienzo con foco por elemento; Tab en orden topológico | — | no hecho | sin auditar |
| A3 | Cableado por teclado (origen y destino por nombre) | — | no hecho | sin auditar |
| A4 | **Todo control tiene nombre accesible** (prueba automática del árbol de Qt) | `tests/test_circuits_ci16_accesibilidad.py` (6 pruebas, 2026-11-23). Recorre todos los controles de `engineering/circuits`, `engineering/analysis` y `engineering/lab`, también los de pestañas no activas, y con el registro abierto. Usa el nombre **efectivo** de `QAccessibleInterface`. Tiene un contraejemplo que debe salir | hecho | **3 defectos hallados y corregidos**: el resultado de Simulación, el registro del Laboratorio y la tabla de informes enlazados no tenían nombre. **No cubre** los diálogos que se crean al pulsar, si el nombre es bueno ni los subcontroles internos de Qt |
| A5 | Cada componente del lienzo con nombre y descripción («Resistencia R2, 4,7 kΩ, entre N2 y GND») | — | no hecho | sin auditar |
| A6 | Descripción textual del esquema / netlist legible | vista «Netlist» de Salidas (CI-4) | previo | no se ha comprobado como texto para lector de pantalla |
| A7 | Gráficas con tabla de datos y resumen verbal | tabla virtual (CI-7 ola 16), `test_circuits_ci7_ola16_tabla.py` | previo | el resumen verbal no se ha auditado; el gate CI-6 dejó «accesibilidad de gráficas» para esta fase |
| A8 | Contraste WCAG AA (texto ≥ 4,5:1, gráficos ≥ 3:1) | — | no hecho | sin medir en Circuitos |
| A9 | Nunca solo color: patrón de trazo, forma de marcador y etiquetas | §6 «colores semánticos con forma/trazo» | previo | sin auditar |
| A10 | Modos de alto contraste y daltonismo (protanopía, deuteranopía, tritanopía) | — | no hecho | sin auditar |
| A11 | Código de colores de resistencias siempre con el valor | — | no hecho | sin auditar |
| A12 | Escalado hasta el 200 % sin pixelar | — | no hecho | sin auditar |
| A13 | Movimiento reducido y botón de pausa | `TransformPage.reduced_motion`; la exportación usa los estados estáticos (ola 51) | previo | sin auditar el botón de pausa |
| A14 | Fórmulas en texto navegable | — | no hecho | sin auditar |
| A15 | Ninguna operación depende del tiempo de reacción | cronómetro del modo examen (ola 45), `test_circuits_ci7_ola45_cronometro.py` | previo | el spec lo da por hecho en la ola 45; aquí no se ha reauditado |
| A16 | Revisión manual con un lector de pantalla antes de certificar | — | no hecho | no hay lector de pantalla en este entorno |

## B. Localización (§17.8, §20.3.12)

| # | Punto | Implementación / evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| B1 | Toda la UI en español, claves en un sitio y glosario consistente | — | no hecho | no hay prueba de glosario en Circuitos |
| B2 | Términos dobles (ripple/rizado, drain/drenador…) indexados para la búsqueda | — | no hecho | sin auditar |
| B3 | Números regionales solo en presentación, nunca en lo guardado | CI-15 fila 3.6 (`es_ES` contra `C`) | previo | probado en CI-15 para las salidas de fichero |
| B4 | Alternativa ASCII (`ohm`, `u`, `deg`) en exportaciones según el formato | — | no hecho | sin auditar |

## C. Literales (§20.1)

| # | Punto | Implementación / evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| C1 | Búsqueda automática de literales en inglés en etiquetas visibles | `tests/test_circuits_ci16_literales.py` (2026-11-23): todos los textos de las tres páginas (también pestañas no activas, opciones de desplegables, menús de botón, avisos emergentes y nombres accesibles) y el título de la ventana, contra **70 palabras de interfaz en inglés**; contraejemplos que deben salir | hecho | **por lista**, no un detector de idioma; no cubre diálogos, el texto pintado en el lienzo ni los mensajes de error; admitido «Back-cálculo» (término técnico, §17.8); sin defectos hallados (1 368 textos) |
| C2 | Ni «Ingeniería» ni «engineering» en etiquetas visibles | la misma prueba, más el nombre de la sección («Circuitos electrónicos») y de las rutas de Circuitos | hecho | la ruta interna `engineering/*` no se ve; los «ingeniería» de la portada y de «Módulos de ingeniería» son de otras partes de la aplicación, fuera de Circuitos, y no se han tocado |

## D. Seguridad (§19.1, §20.1, §20.3.13)

| # | Punto | Implementación / evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| D1 | Entrada no fiable validada con límites (longitud, profundidad, nodos, tamaño de número) | `test_eng_security.py`, CI-15 6.1/6.2/2.17 | previo | sin reauditar en conjunto |
| D2 | Analizadores propios, nunca `eval`/`exec`; expresiones en un lenguaje cerrado | CI-15 6.6 (`…ci15_robustez.py`) | previo | |
| D3 | Ficheros: tope de tamaño y rechazo de esquemas desconocidos con mensaje seguro | CI-15 6.1, 6.2 | previo | |
| D4 | `.include`/`.lib` desactivados por defecto y restringidos a una carpeta; ninguna orden de control (`.control`, `shell`, `source`, `write`) llega a ngspice | **2026-11-23.** El importador SPICE rechaza **siempre** `.INCLUDE`/`.LIB` («lee ficheros») y descarta los bloques `.control` (ya era así; fijado de nuevo en la prueba). **Defecto demostrado con ngspice 42 real y corregido**: un nombre de red (o el título) con saltos de línea pasaba por `Circuit.to_netlist()` y metía `.control … shell … .endc`; ngspice **ejecutó la orden** (creó un fichero marca). Arreglo en dos capas: el modelo (`circuit.py`) no admite caracteres de control en el título, las redes ni la hoja de un bloque; y `NgSpiceBackend.run` rechaza (`deck_prohibido`) caracteres de control y las líneas `.control`, `.endc`, `.include`, `.inc`, `.lib` y `.exec`, por donde pasan todas las ejecuciones de ngspice del programa. Prueba: `test_circuits_ci16_ngspice_inyeccion.py` (el ataque real ya no ejecuta; por la vía sin filtro sí, como control) | hecho | **más estricto que el spec**: no se ofrece activar `.include`/`.lib` en una carpeta aprobada (siempre desactivados). Las pruebas de plazo y cancelación de F7-A usan un `.control` propio por el método interno `_ejecuta` (addendum en `GATE-F7A.md`). No cubre un `.spiceinit` del usuario que ngspice lea por su cuenta |
| D5 | ngspice: lista blanca de argumentos, sin shell, tiempo máximo, directorio aislado | `infrastructure/ngspice.py` | previo | sin reauditar |
| D6 | Exportación: nombres saneados, no pisar sin confirmar, sin rutas ni usuario | CI-15 6.3–6.5, 2.7 | previo | la exportación «por paso» se reauditó el 2026-11-23 (CI-15) |
| D7 | Sin telemetría del contenido de los diseños | — | no hecho | sin auditar |
| D8 | LLM: solo la traza, sin datos personales; por defecto sin LLM | CI-14 | previo | sin reauditar |
| D9 | PDF de exámenes no incrustados; transcripciones `local-only` | — | no hecho | sin auditar el paquete de distribución |
| D10 | Dependencias científicas solo como oráculos opcionales de prueba | **2026-11-23.** `pyproject.toml` no las declara (ni opcionales). Con numpy, scipy, sympy y mpmath **bloqueadas** se importan los 900 módulos de `academic_core` (`circuits_sin_cientificas.py`): solo fallan `ciclo_limite_opamp` y `ciclo_limite_real` (CI-AN-36), que **ningún módulo de `src` importa** (solo pruebas). **Defecto corregido**: `laplace._parte_en_cuadraticas` importaba mpmath al llamarse; sin él, «Laplace…» rompía con `ModuleNotFoundError`. Ahora falla cerrado: el factor se rehúsa con `EntradaInvalida`, como cuando las raíces no salen. Prueba: `test_circuits_ci16_dependencias.py` (5 pruebas; la de Laplace falla con el código anterior) | parcial | **los dos motores de ciclo límite necesitan numpy** y no son usables sin él (reescribirlos sin numpy es otra tarea). Solo se comprueba la importación y el caso de Laplace, no cada función sin las dependencias. `signals/` y `physics/` son de otros laboratorios |
| D11 | Netlists hostiles (`.include` del sistema, `.control shell`, recursión, números gigantes, GB, JSON profundo) | `test_eng_security.py`, `…ci15_previos.py` | previo | sin reauditar la lista completa de §20.1 |

## E. Límites de recursos (§19.2)

| # | Recurso (límite del spec) | Evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| E1 | Componentes por esquema: 5 000 (editor) y 2 000 (MNA) | **decisión del 2026-11-23: añadir**. Editor: `EngineeringRepository.save_circuit` rehúsa más de `formato.MAX_COMPONENTES_ESQUEMA` = 5 000 antes de escribir; por ahí pasan las ediciones, `add_component`, los importadores y las restauraciones. MNA: `mna/problem.check_size` (2 000), llamado desde `_validate_components` (todo análisis que monta el MNA) y desde `resolver_dc` (la tubería con pasos, que no lo monta). Pruebas: `test_circuits_ci16_limites.py` | hecho | fronteras 2 000/2 001 y 5 000/5 001, y el mensaje dice qué hacer; **no medido** el tiempo de un esquema de 5 000 componentes |
| E2 | Nodos en MNA: 2 000 (dispersa) y 300 (densa con pasos) | `check_size`: 2 000 nudos en el MNA y `MAX_NODES_STEPS` = 300 en `resolver_dc`; el recuento incluye la tierra. Pruebas: fronteras 2 000/2 001 y 300/301 | hecho | el motor no distingue «dispersa» de «densa»: el tope de 2 000 vale para todos los análisis que montan el MNA |
| E3 | Puntos de un barrido AC: 100 000 | **2026-11-23**: `ac/response.MAX_AC_SWEEP_POINTS` = **100 000**, comprobado en las tres entradas: la lista de `frequency_response` (también un iterable sin fin, que se para en el tope), `linear_frequencies`, `ac/bode.log_frequencies` y la configuración `AC_SWEEP` del laboratorio (`LabConfigError`). Se rechaza **antes** de resolver ningún punto, con el mensaje del spec («el barrido supera 100 000 puntos; reduce la densidad o el intervalo»). Medido en un RC: ~1,35 ms y ~4 KB por punto. Pruebas: `test_circuits_ci16_limites.py` (100 000 se acepta, 100 001 se rechaza; extremo a extremo con el tope bajado a 5). **Defecto hallado y corregido**: `decimal_nth_root` no convergía con índices ≥ ~500, así que `log_frequencies` con 500 o más puntos por década lanzaba `ArithmeticError` en bruto (también Bode y márgenes de control). Ahora reintenta desde `exp(ln x / n)` con las mismas compuertas; 2 251 pares (x, n) que ya convergían dan el mismo `repr` que la versión anterior. Prueba: `test_circuits_ci16_raiz_enesima.py` (residuo a 120 dígitos) | hecho | **en el tope, un barrido de 100 000 puntos tarda ~135 s**, más que los 60 s de E10 (sin hacer). El barrido DC y paramétrico (`mna/analysis.MAX_SWEEP_POINTS` = 2 000) no es un barrido AC y el spec no le da cifra: no se ha cambiado. Los parámetros S (`parametros_s.MAX_FRECUENCIAS` = 200) tampoco. No medido en el equipo de referencia |
| E4 | Pasos de transitorio: 5 000 000 | **decisión del 2026-11-23: punto intermedio tras optimizar el motor**. `MAX_TRANSIENT_STEPS` 100 000 → **1 000 000**, más `MAX_TRANSIENT_SAMPLES` = 4 000 000 (pasos × incógnitas), porque la memoria medida es de unos 450–480 B por paso e incógnita (~2 GB en el tope). Optimización: `hp_solve` reutiliza la eliminación de la misma matriz, con resultados idénticos bit a bit (`test_circuits_ci16_factorizacion.py`, 124 pruebas, comparación por representación), y `DecimalComplex` con constructor interno: 0,37 → 0,25 ms por paso en un RC de 3 nudos y OP de 100 nudos unas 2 veces más rápido (`test_circuits_ci6_perf.py`) | parcial | **no llega a los 5 000 000 del spec**: con el motor exacto serían ~6 GB y ~20 min en 3 nudos. Un circuito de 30 nudos se para hacia los 130 000 pasos por memoria. No se ha medido en el equipo de referencia |
| E5 | Newton: 200 iteraciones por punto, con homotopía | **decisión del 2026-11-23: subir**. `mna/nonlinear.py` `MAX_ITER` 50 → **200** (y por tanto cada paso del transitorio); homotopía gmin/fuentes de CI-6. Addendum en `GATE-F8H.md`. Pruebas: `test_f8h…::test_q1_constants_frozen` (200), `test_circuits_ci6_op.py` (las dos de rescate fijan 50 para seguir probando el rescate; una nueva comprueba que el diodo de 50 V / 10 mΩ converge sin rescate al valor de Lambert W) | hecho | un cálculo que no converge tarda más en decir `DIVERGED`; no medido cuánto |
| E6 | Monte Carlo: 100 000 / 1 000 000 / 1 000 | **decisión del 2026-11-23**. `MAX_MC_ITERATIONS` 10 000 → **100 000** (OP/AC); `mc_config` lo lee de `analysis`. Medido en un divisor: ~0,9 ms y ~3 KB por muestra (~90 s y ~300 MB en el tope). Pruebas: `test_circuits_ci16_limites.py`, `test_f8m_analysis.py`, `test_circuits_ci7_ola26_mc_config.py` | parcial | OP/AC cumple. La cópula de F8-O lee la misma constante (100 000, dentro del 1 000 000 de incertidumbre), pero el **GUM-S1** de 1 000 000 no se ha auditado. El Monte Carlo de transitorio (1 000) está fuera del alcance de F8-M |
| E7 | Tamaño de fichero importado: 20 MB | **un solo tope**, `formato.MAX_CIRCUIT_FILE_BYTES` = 20 MiB, que usan SPICE, `.lib`, ejercicios B.2, biblioteca de componentes, Touchstone, `.raw`, `circuits/1`, proyecto, KiCad, LTspice y Falstad. Prueba: `tests/test_circuits_ci16_limites.py` (2026-11-23) | hecho | **decisión del 2026-11-23 (opción A, el código se ajusta al spec)**: antes había cinco topes (16 MiB, 20 MiB, 2 MiB, 2 MiB y 1 MB). Pruebas de frontera en tres importadores y en `lee_json_limitado`; 8 de las 9 pruebas fallan con los topes viejos. Dos pruebas previas fijaban el tope viejo de 2 MiB con un número escrito a mano (`test_circuits_ci13_importa.py::test_limite_de_tamano_y_tipo` y `test_circuits_ci4_lib_asistente.py::test_lib_falla_cerrado[mas-del-tope]`). Se adaptaron al tope común y siguen comprobando el rechazo por tamaño. Batería de los 77 ficheros que usan estos módulos: 3 517 pruebas, 471 saltadas, y 3 fallos, que son esas dos (ya corregidas) y `test_circuits_ci5_variantes_ngspice.py::…[diodo-pspice]`. Ese último **ya fallaba antes** (comprobado sobre `014df55`): ngspice 42 en modo PSpice rechaza el `AREA` posicional del diodo, y no tiene que ver con este cambio. **No medido**: el tiempo y la memoria de importar un fichero de 20 MiB |
| E8 | Profundidad de subcircuitos: 16 | `spice.MAX_PROFUNDIDAD_SUBCKT` = 16 y `bloques.LIMITE_PROFUNDIDAD` = 16. Pruebas: `test_circuits_ci5_cierre.py` (SPICE: 16 niveles se expanden y 17 se rechazan) y `test_circuits_ci16_limites.py` (bloques del editor con el límite por defecto: 16 se aplanan y 17 se rechazan, 2026-11-23) | hecho | |
| E9 | Longitud de una expresión: 4 096 | `spice_expr.MAX_LONGITUD` = 4 096: todas las expresiones de usuario (`.param`, `{…}` del editor y de `.MODEL`) pasan por `spice_expr.evalua`. Prueba: `test_circuits_ci16_limites.py` (4 095 y 4 096 se evalúan, 4 097 se rechaza, 3 000 pasa por `parse_spice`) | parcial | **corrección de esta matriz**: la versión anterior citaba `symbolic/expr.py` `MAX_TEXT = 4000`, pero ese es el tope del **crecimiento interno** de una expresión, no de la entrada. El tope real de entrada era **2 000** y ahora es 4 096 (opción A). **Queda parcial**: el motor simbólico (`symbolic/expr.py`, `MAX_SOURCE = 256`) lo comparte MathLab y cambiarlo sería tocar otro laboratorio sin alcance. Las respuestas de ejercicios tienen sus propios topes (64 caracteres), que son respuestas, no expresiones |
| E10 | Tiempo máximo de una operación: 60 s, cancelable | **2026-11-23**: `application/plazo.py` (`MAX_OPERACION_S` = 60, `ejecuta_con_plazo`, `Detenedor`). Un temporizador o «Cancelar» inyectan una excepción `BaseException` en el hilo del cálculo (el mecanismo de MathLab, escrito aparte): corta **dentro** del motor, también donde un `except Exception` se traga los fallos, y en la frontera sale como `SimulacionTiempoAgotado` (AC-SIM-003, con qué hacer) o `SimulacionCancelada` (AC-SIM-004). `ServiceWorker.limita`; botón «Cancelar» y plazo en **Análisis** (`SimulationPanel`) y **Laboratorio** (ejecutar y las dos explicaciones); **2026-11-24**: el botón pasó de la cabecera a una fila del panel «Experimento» que solo se ve mientras ejecuta (en la cabecera rompía `test_single_primary`, §8.3); la cola de CI-6 pasa de 120 a 60 s. `to_ui_error` da mensaje propio a los dos códigos. Pruebas: `test_circuits_ci16_plazo.py` (transitorio real de 1 000 000 de pasos detenido a 0,5 s; la caché de `hp_solve` del hilo sigue dando el mismo `repr` tras detenerla; mutación `_Detener(Exception)` detectada) y `test_circuits_ci16_plazo_ui.py` (las dos páginas: cancelar y plazo) . **Página «Circuitos»** (2026-11-23, después): `ui/calculo_en_hilo.calcula` lleva a un hilo aparte, con el plazo y un diálogo modal con «Cancelar» (aparece a los 0,4 s), las 11 acciones de cálculo de la página: H(s), H(jω), Barrido, Laplace, Thévenin/Norton, Mason, parámetros S, curva I-V, punto de trabajo con ngspice, Calcular y el banco de un componente nuevo. **Defecto corregido**: Mason, parámetros S, Thévenin/Norton y curva I-V dejaban escapar los errores del motor fuera del slot (sin mensaje). Prueba: `test_circuits_ci16_plazo_circuitos.py` (la ventana sigue viva mientras calcula, cancelar con el botón real, plazo, la acción «H(s)…» de extremo a extremo y los tres `try` nuevos, que fallan con el código anterior) | parcial | **siguen en el hilo de la interfaz** los diálogos de calculadoras que llaman al dominio por su cuenta (Filtros, Osciladores, Conmutación, Smith, GUM, Realimentación, Estabilidad, Compensación, Etapa, Punto Q, Hipótesis, Ruido, Trazador, CI-9…), la clasificación automática al elegir un circuito (`analyze_circuit`) y las importaciones y exportaciones. Tampoco una sola operación de C larga (se interrumpe al volver). Los barridos de 100 000 puntos (~135 s, E3) y transitorios largos se cortan a los 60 s: el tope de tiempo manda sobre los de tamaño |
| E11 | Mensaje claro al alcanzar un límite, sin congelarse ni dar excepción cruda | `to_ui_error` | previo | sin auditar por límite |

## F. Rendimiento (§19.3, §20.3.14)

Medido antes en `GATE-CIRCUITS-LAB-CI6-3.md` y `-CI6-4.md` (4 de 5 objetivos medidos cumplían; el OP sellado, 13–16 ms tras optimizar), CI-4 §7.12 (no cumplía, optimizado después sin medir en pantalla real) y CI-7 (60 fps en la mediana, no en el peor fotograma). Ninguna medida es del «equipo de referencia» del spec. Las de F6–F8 y F11–F15 (2026-11-24) están en `CIRCUITS_CI16_RENDIMIENTO.md`, con las órdenes y los límites.

| # | Operación (objetivo) | Evidencia | Estado |
|---|---|---|---|
| F1 | MNA DC, 200 nodos lineales (< 100 ms) | CI-6-3 | previo |
| F2 | DC no lineal, 50 transistores (< 1 s) | CI-6-3 | previo |
| F3 | AC de 1 000 puntos, 100 nodos (< 1 s) | CI-6-3 | previo |
| F4 | Transitorio de 100 000 pasos, 30 nodos (< 3 s) | CI-6-3 | previo |
| F5 | Monte Carlo de 1 000 muestras (< 5 s, con progreso) | CI-6-3 | previo |
| F6 | Solver con pasos de 8 nodos (< 300 ms) | **2026-11-24**, `test_circuits_ci16_rendimiento.py` (`perf`): `resolver_dc` en una escalera y una rejilla de 8 nudos, 1,1 y 2,8 ms (`CIRCUITS_CI16_RENDIMIENTO.md`). Dos redes concretas; no en el equipo de referencia | hecho |
| F7 | Traza y render de la explicación (< 500 ms) | **2026-11-24**, misma prueba: resolver + `explica` en los 5 niveles + Markdown en un `QTextBrowser`, peor 14–22 ms. Una red; sin la vista del tutor completa | hecho |
| F8 | Transformación de modo (< 200 ms por paso) | **2026-11-24**: `tools/ci16_mide_transformaciones.py` envuelve `dibujo.pasos` en 36 ficheros de pruebas: **los 11 modos** medidos, peor promedio por paso 12,7 ms (`pequena_senal`); más la rejilla de 8 nudos en la prueba `perf` (8,4 ms). Es el promedio de los pasos de una llamada, con circuitos pequeños | hecho |
| F9 | Lienzo con 5 000 elementos (≥ 30 fps) | CI-4 §7.12 (no cumplía; optimizado ×2,6–2,8 sin pantalla) | previo |
| F10 | Gráfica de 1 000 000 de puntos (≥ 30 fps) | `test_circuits_ci7_ola31_espectro_zoom.py` | previo |
| F11 | Smith con 10 000 puntos (< 100 ms) | **2026-11-24**, prueba `perf`: `SmithPlot.fijar` (con la ROE) + pintado de 10 000 puntos, 73–75 ms. **Pero** la trayectoria de 10 000 puntos calculada por el motor (`trayectoria_smith`, `Decimal`) tarda ~0,85 s (la página pide 24). Al medirla salieron **dos defectos, corregidos**: el botón «Carta de Smith…» lanzaba siempre `TypeError` y la carta Y era la Z (`test_circuits_ci16_smith_dialogo.py`) | parcial |
| F12 | Carga de un diseño de 5 000 elementos (< 1 s) | **2026-11-24**, prueba `perf`: **no cumplía** (abrir uno guardado 2 585 ms, importar `circuits/1` 1 546 ms): la carga era cuadrática (`Circuit.add` por pieza). **Corregido** con `Circuit._add_en_bloque` en los tres cargadores: 232 ms y 306 ms; `set_circuit` + primer pintado 711–741 ms. Equivalencia: `test_circuits_ci16_carga_en_bloque.py` (9). Sin pantalla real | hecho |
| F13 | Calculadoras (< 50 ms) | **2026-11-24**: `tools/ci16_mide_calculadoras.py` envuelve las 188 funciones `calc_*` (186 en `CALC`) en 85 ficheros de pruebas: de 167 medidas en caliente, **133 cumplen y 34 no** (peor `calc_derivador`, 27 s; lista en `CIRCUITS_CI16_RENDIMIENTO.md`); 21 solo en frío. Sin optimizar | parcial |
| F14 | Ejercicio generado con verificación (< 1 s) | **2026-11-24**, prueba `perf`: `templates.genera` en **las 16 plantillas × 5 niveles × 3 semillas** (240): todas generadas, peor 152 ms | hecho |
| F15 | Corrección de un esquema entregado (< 3 s) | **2026-11-24**, prueba `perf`: `corrige` de una pregunta `circuito` (RC de 7 secciones) con continua, 5 frecuencias y transitorio, 1,1–1,2 s. Una red; las no lineales quedan `no_verificado` y no se han medido | hecho |

## G. Documentación, tutorial y certificación

| # | Punto | Evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| G1 | Documentación de usuario de Circuitos | — | no hecho | `CIRCUITS_LAB_README.md` es documentación técnica, no de usuario |
| G2 | Tutorial | — | no hecho | |
| G3 | Certificación final: los 15 criterios de §20.3 con evidencia | — | no hecho | requiere el resto de la matriz, la CI de GitHub y el equipo de referencia; el criterio 6 (exámenes reales) está bloqueado en CI-13 |

## Defectos hallados fuera de las filas (2026-11-24)

Al ejecutar la batería entera (`pytest -m "not external and not perf"`) en este entorno, instalado con `requirements-lock.txt` + `requirements-dev.txt` (lo mismo que CI, más las herramientas de prueba), fallaron **6 pruebas** de `test_circuits_ci15_informe_ui.py` y `test_circuits_ci4_informe_docx_pdf.py`, todas por `python-docx` o Pillow, que solo están en el extra opcional `reports` de `pyproject.toml`:

* **Defecto del producto, anterior a CI-16 (desde CI-15), corregido**: «Guardar informe» en DOCX desde la página «Circuitos» siempre lleva el esquema, y `_docx_con_esquema` importaba `python-docx`: sin el extra (CI y el ejecutable, que se construyen desde `requirements-lock.txt`), lanzaba `ModuleNotFoundError`. Ahora inserta la imagen con la biblioteca estándar sobre el paquete de `documents/render_docx` (determinista; 14 cm de ancho y la proporción de la cabecera IHDR; rechaza un PNG sin IHDR o de dimensiones nulas). Prueba: `test_circuits_ci16_informe_docx_sin_extra.py` (7, simulan la ausencia de `python-docx` y leen con `zipfile`/`xml.etree` y el adaptador DOCX del repositorio; 3 fallan con el código anterior). Con el extra instalado, la lectura con `python-docx` de `test_circuits_ci15_informe_ui.py` (ancho, blob, orden de encabezados) también pasa.
* **Dependencia solo de la prueba**: `test_el_pdf_lleva_la_imagen_del_esquema` usaba `pagina.images` de `pypdf`, que exige Pillow para descodificar. Ahora cuenta los XObject `/Image` (también en formularios anidados) sin descodificarlos. `test_el_informe_con_pasos_y_resultados…` lee el DOCX con `zipfile` y, si está `python-docx`, también con él.
* **Hueco que queda**: sin el extra `reports`, 4 lecturas con `python-docx` se saltan (`importorskip`), y en la CI de GitHub, que no instala el extra, **no se ejecutan**. Que Word o LibreOffice abran el DOCX con imagen **no está verificado** (no están en este entorno).
* **Cómo se ejecutó**: la batería entera no termina en este contenedor dentro del tope de 2 h (4 procesos; tres ejecuciones cortadas al 94–96 %; hay pruebas de hasta 1 354 s). Se completó en tres tandas sobre los mismos 25 261 identificadores recogidos con `-m "not external and not perf"`: la ejecución completa cortada y dos tandas con solo los que faltaban. Resultado: **6 fallos** (los de arriba, con el código anterior al arreglo; con el arreglo pasan sus dos ficheros), **220 omitidas** (ngspice, kicad-cli, scikit-rf, pdflatex, bases de datos reales y demás herramientas que no están), y el resto pasan o son `xfail` esperados. Es una ejecución **local** troceada, no la CI de GitHub; las pruebas `perf` y `external` no entran.

## Recuento (2026-11-24)

Hay **62** filas: hecho 16, parcial 7, no hecho 18, previo 21 y n/a 0 (contadas con un script sobre esta tabla).

Las filas «hechas» son dieciséis: A4 (nombres accesibles), C1 y C2 (literales), D4 (`.include`/`.lib` y órdenes de ngspice, con un defecto de inyección corregido), E1 y E2 (topes de componentes y nudos), E3 (barrido AC de 100 000 puntos), E5 (Newton de 200), E7 (fichero de 20 MiB), E8 (16 niveles de subcircuito) y, desde el 2026-11-24, F6, F7, F8, F12, F14 y F15 (rendimiento medido en esta máquina, no en el equipo de referencia; F12 cumple tras corregir una carga cuadrática). Las parciales son siete: D10 (numpy en los dos motores de ciclo límite), E4 (transitorio a 1 000 000 de pasos, no a 5 000 000), E6 (Monte Carlo de 100 000, sin auditar el GUM de 1 000 000), E9 (el motor simbólico de MathLab sigue en 256), E10 (plazo de 60 s en Análisis, Laboratorio y las 11 acciones de cálculo de la página «Circuitos»; los diálogos de calculadoras siguen en el hilo de la interfaz), F11 (la carta cumple; la trayectoria de 10 000 puntos del motor, no) y F13 (34 de 167 calculadoras superan los 50 ms con alguna entrada de prueba). **CI-16 está empezada, no hecha.**

## Decisiones del 2026-11-23 sobre los límites de §19.2

- **Transitorio (E4):** buscar un punto intermedio y optimizar el motor. Hecho: 1 000 000 de pasos, más un tope de memoria; la reutilización de la factorización es idéntica bit a bit.
- **Newton (E5):** subir a 200. Hecho.
- **Componentes y nodos (E1, E2):** añadir los topes de tamaño. Hecho.
- **60 s (E10):** se dejó para otra porción; hecha el 2026-11-23 («sigue con lo que queda pendiente»), parcial.
- **Barrido AC (E3):** no entró en la pregunta; el 2026-11-23 («sigue con lo que queda pendiente») se aplica la misma regla de la opción A, el código se ajusta al spec. Hecho: 100 000 puntos.
