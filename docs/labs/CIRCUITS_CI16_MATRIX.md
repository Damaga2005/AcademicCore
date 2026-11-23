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
| D4 | `.include`/`.lib` desactivados por defecto y restringidos a una carpeta | — | no hecho | sin auditar en CI-16; la matriz de CI-15 2.2 los da por no contrastados |
| D5 | ngspice: lista blanca de argumentos, sin shell, tiempo máximo, directorio aislado | `infrastructure/ngspice.py` | previo | sin reauditar |
| D6 | Exportación: nombres saneados, no pisar sin confirmar, sin rutas ni usuario | CI-15 6.3–6.5, 2.7 | previo | la exportación «por paso» se reauditó el 2026-11-23 (CI-15) |
| D7 | Sin telemetría del contenido de los diseños | — | no hecho | sin auditar |
| D8 | LLM: solo la traza, sin datos personales; por defecto sin LLM | CI-14 | previo | sin reauditar |
| D9 | PDF de exámenes no incrustados; transcripciones `local-only` | — | no hecho | sin auditar el paquete de distribución |
| D10 | Dependencias científicas solo como oráculos opcionales de prueba | — | no hecho | sin auditar las importaciones de `src` |
| D11 | Netlists hostiles (`.include` del sistema, `.control shell`, recursión, números gigantes, GB, JSON profundo) | `test_eng_security.py`, `…ci15_previos.py` | previo | sin reauditar la lista completa de §20.1 |

## E. Límites de recursos (§19.2)

| # | Recurso (límite del spec) | Evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| E1 | Componentes por esquema: 5 000 (editor) y 2 000 (MNA) | **ninguno**: no hay tope de número de componentes ni en el editor ni en el MNA (búsqueda del 2026-11-23) | no hecho | pendiente de decisión (ver «Decisión pendiente» al final) |
| E2 | Nodos en MNA: 2 000 (dispersa) y 300 (densa con pasos) | **ninguno** | no hecho | pendiente de decisión |
| E3 | Puntos de un barrido AC: 100 000 | `mna/analysis.py` `MAX_SWEEP_POINTS` = **2 000** (barridos de `analysis`); `ac/bode.log_frequencies` sin tope | no hecho | no coincide con el spec: pendiente de decisión |
| E4 | Pasos de transitorio: 5 000 000 | `mna/transient.py` `MAX_TRANSIENT_STEPS` = **100 000** | no hecho | no coincide con el spec (50 veces menos): pendiente de decisión |
| E5 | Newton: 200 iteraciones por punto, con homotopía | `mna/nonlinear.py` `MAX_ITER` = **50** (más `MAX_BACKTRACK` = 10); homotopía gmin/fuentes de CI-6 | no hecho | no coincide con el spec: pendiente de decisión |
| E6 | Monte Carlo: 100 000 / 1 000 000 / 1 000 | `mna/analysis.py` `MAX_MC_ITERATIONS` = **10 000** (y `mc_config.MAX_ITERACIONES`, igual) | no hecho | no coincide con el spec: pendiente de decisión |
| E7 | Tamaño de fichero importado: 20 MB | **un solo tope**, `formato.MAX_CIRCUIT_FILE_BYTES` = 20 MiB, que usan SPICE, `.lib`, ejercicios B.2, biblioteca de componentes, Touchstone, `.raw`, `circuits/1`, proyecto, KiCad, LTspice y Falstad. Prueba: `tests/test_circuits_ci16_limites.py` (2026-11-23) | hecho | **decisión del 2026-11-23 (opción A, el código se ajusta al spec)**: antes había cinco topes (16 MiB, 20 MiB, 2 MiB, 2 MiB y 1 MB). Pruebas de frontera en tres importadores y en `lee_json_limitado`; 8 de las 9 pruebas fallan con los topes viejos. Dos pruebas previas fijaban el tope viejo de 2 MiB con un número escrito a mano (`test_circuits_ci13_importa.py::test_limite_de_tamano_y_tipo` y `test_circuits_ci4_lib_asistente.py::test_lib_falla_cerrado[mas-del-tope]`). Se adaptaron al tope común y siguen comprobando el rechazo por tamaño. Batería de los 77 ficheros que usan estos módulos: 3 517 pruebas, 471 saltadas, y 3 fallos, que son esas dos (ya corregidas) y `test_circuits_ci5_variantes_ngspice.py::…[diodo-pspice]`. Ese último **ya fallaba antes** (comprobado sobre `014df55`): ngspice 42 en modo PSpice rechaza el `AREA` posicional del diodo, y no tiene que ver con este cambio. **No medido**: el tiempo y la memoria de importar un fichero de 20 MiB |
| E8 | Profundidad de subcircuitos: 16 | `spice.MAX_PROFUNDIDAD_SUBCKT` = 16 y `bloques.LIMITE_PROFUNDIDAD` = 16. Pruebas: `test_circuits_ci5_cierre.py` (SPICE: 16 niveles se expanden y 17 se rechazan) y `test_circuits_ci16_limites.py` (bloques del editor con el límite por defecto: 16 se aplanan y 17 se rechazan, 2026-11-23) | hecho | |
| E9 | Longitud de una expresión: 4 096 | `spice_expr.MAX_LONGITUD` = 4 096: todas las expresiones de usuario (`.param`, `{…}` del editor y de `.MODEL`) pasan por `spice_expr.evalua`. Prueba: `test_circuits_ci16_limites.py` (4 095 y 4 096 se evalúan, 4 097 se rechaza, 3 000 pasa por `parse_spice`) | parcial | **corrección de esta matriz**: la versión anterior citaba `symbolic/expr.py` `MAX_TEXT = 4000`, pero ese es el tope del **crecimiento interno** de una expresión, no de la entrada. El tope real de entrada era **2 000** y ahora es 4 096 (opción A). **Queda parcial**: el motor simbólico (`symbolic/expr.py`, `MAX_SOURCE = 256`) lo comparte MathLab y cambiarlo sería tocar otro laboratorio sin alcance. Las respuestas de ejercicios tienen sus propios topes (64 caracteres), que son respuestas, no expresiones |
| E10 | Tiempo máximo de una operación: 60 s, cancelable | `ui/workers.py` (`ServiceWorker`) **no tiene tope de tiempo**; la cancelación cooperativa existe en algunos análisis (cola de CI-6) | no hecho | pendiente de decisión |
| E11 | Mensaje claro al alcanzar un límite, sin congelarse ni dar excepción cruda | `to_ui_error` | previo | sin auditar por límite |

## F. Rendimiento (§19.3, §20.3.14)

Medido antes en `GATE-CIRCUITS-LAB-CI6-3.md` y `-CI6-4.md` (4 de 5 objetivos medidos cumplían; el OP sellado, 13–16 ms tras optimizar), CI-4 §7.12 (no cumplía, optimizado después sin medir en pantalla real) y CI-7 (60 fps en la mediana, no en el peor fotograma). Ninguna medida es del «equipo de referencia» del spec.

| # | Operación (objetivo) | Evidencia | Estado |
|---|---|---|---|
| F1 | MNA DC, 200 nodos lineales (< 100 ms) | CI-6-3 | previo |
| F2 | DC no lineal, 50 transistores (< 1 s) | CI-6-3 | previo |
| F3 | AC de 1 000 puntos, 100 nodos (< 1 s) | CI-6-3 | previo |
| F4 | Transitorio de 100 000 pasos, 30 nodos (< 3 s) | CI-6-3 | previo |
| F5 | Monte Carlo de 1 000 muestras (< 5 s, con progreso) | CI-6-3 | previo |
| F6 | Solver con pasos de 8 nodos (< 300 ms) | — | no hecho |
| F7 | Traza y render de la explicación (< 500 ms) | — | no hecho |
| F8 | Transformación de modo (< 200 ms por paso) | — | no hecho |
| F9 | Lienzo con 5 000 elementos (≥ 30 fps) | CI-4 §7.12 (no cumplía; optimizado ×2,6–2,8 sin pantalla) | previo |
| F10 | Gráfica de 1 000 000 de puntos (≥ 30 fps) | `test_circuits_ci7_ola31_espectro_zoom.py` | previo |
| F11 | Smith con 10 000 puntos (< 100 ms) | — | no hecho |
| F12 | Carga de un diseño de 5 000 elementos (< 1 s) | — | no hecho |
| F13 | Calculadoras (< 50 ms) | — | no hecho |
| F14 | Ejercicio generado con verificación (< 1 s) | — | no hecho |
| F15 | Corrección de un esquema entregado (< 3 s) | — | no hecho |

## G. Documentación, tutorial y certificación

| # | Punto | Evidencia | Estado | Límite / hueco |
|---|---|---|---|---|
| G1 | Documentación de usuario de Circuitos | — | no hecho | `CIRCUITS_LAB_README.md` es documentación técnica, no de usuario |
| G2 | Tutorial | — | no hecho | |
| G3 | Certificación final: los 15 criterios de §20.3 con evidencia | — | no hecho | requiere el resto de la matriz, la CI de GitHub y el equipo de referencia; el criterio 6 (exámenes reales) está bloqueado en CI-13 |

## Recuento (2026-11-23)

Hay **62** filas: hecho 5, parcial 1, no hecho 35, previo 21 y n/a 0 (contadas con un script sobre esta tabla).

Las filas «hechas» son cinco: A4 (nombres accesibles en las tres páginas), C1 y C2 (literales), E7 (un solo tope de fichero de 20 MiB) y E8 (16 niveles de subcircuito). La parcial es E9: el tope de expresiones de usuario ya es de 4 096, pero el motor simbólico compartido con MathLab sigue en 256. **CI-16 está empezada, no hecha.**

## Decisión pendiente (2026-11-23): límites de §19.2 que no coinciden con el spec

E1–E6 y E10 no se cambian sin decisión. A diferencia de E7 y E9, cambiarlos **cambia lo que hace el motor**:
- **E4 y E6** (transitorio de 5 000 000 de pasos y Monte Carlo de 100 000 muestras): el motor trabaja en `Decimal` exacto y guarda la historia entera. Con esos topes, una simulación puede quedarse sin memoria o tardar horas. No se ha medido.
- **E5** (Newton de 200 iteraciones): más circuitos convergerían, pero tardarían más en fallar los que no convergen.
- **E1, E2 y E10** (topes de componentes y nodos, 60 s): no existen. Añadirlos hace que se rechace lo que hoy se intenta.

