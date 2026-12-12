# DL-13 «Pulido y certificación» — matriz de alcance (cortes 1 a 20)

Fase DL-13 de `DIGITAL_DESIGN_LAB.md` §19: accesibilidad (§16.1), localización (§16.2),
rendimiento (§16.3), seguridad (§17), criterios globales (§18.2), documentación de usuario y
certificación final.

**Estado: cortes 1 a 20 hechos; la fase NO está terminada ni certificada.** El corte 1 mide y
corrige lo que se podía comprobar de forma automática en la página «Diseño digital» (nombres
accesibles, textos en inglés y rendimiento). El corte 2 cambia el mínimo de Quine-McCluskey a
ramificación y poda (§3.2). El corte 3 añade cancelación y avance al cálculo del Álgebra, una
cota más fuerte para QM y un dibujo simplificado en caché para el lienzo (§3.3). El corte 4
lleva el hilo y la cancelación a síntesis, multisalida y otras realizaciones; el intento
de cota lagrangiana para QM de 10 variables no mejoró y se retiró (§3.4). El corte 5 arregla
un defecto del álgebra (DL-1): las sumas de más de 12 términos no se reducían (§3.5). El corte 6
añade la descripción textual del circuito y distingue 0/1/X/Z sin depender del color (§3.6). El
corte 7 empieza las cadenas centralizadas y el formato regional de los números, los dos **parciales** (§3.7). El
corte 8 añade la guía de usuario, atada a la app por una prueba (§3.8). El corte 9 lleva al
catálogo los textos de todas las vistas y acepta la coma decimal en los campos de un número
(§3.9); los dos puntos siguen **parciales**. El corte 10 audita los criterios globales de §18.2
con oráculos propios (§1.5 y §3.10) y extiende la coma decimal a las calculadoras. El corte 11
lleva al catálogo las 144 frases sueltas que quedaban en las vistas (§3.11). El corte 12
vuelve a la cota lagrangiana para QM, ahora sobre la clave entera: 8 variables cumple y 10
variables se certifica en 6 de 8 funciones medidas, aún por encima de 10 s (§3.12). El corte 13
lleva al catálogo los nombres de los registros del dominio y de la aplicación que muestran las
vistas (de 106 textos fijos a 4) y acepta la coma decimal en listas de pares, en listas de
números separadas con «;» y en los campos de un número que faltaban (§3.13). El corte 14 audita
tres puntos que nadie había revisado: entradas hostiles (arregla tres fallos que se escapaban
sin un error de la app), privacidad (sin red) y fuentes escalables (§3.14). El corte 15 cambia
la barra de «Desde imagen» de actividad a porcentaje (§3.15). El corte 16 lleva al catálogo la
descripción textual del circuito (lo que lee un lector de pantalla) y las cabeceras del
diagnóstico de un diagrama de estados (§3.16). El corte 17 añade a QM la dominancia de
filas en cada nodo y una cota incremental: la función de 10 variables de la prueba pasa de
~19 s a ~2 s y 7 de 8 funciones medidas quedan certificadas, 6 de ellas en menos de 10 s
(§3.17). El corte 18 crea los mensajes del dominio con los números aparte y migra a ellos
las calculadoras con decimales: con la región española, sus resultados y pasos salen con
coma (§3.18). El corte 19 termina las calculadoras: todos sus textos y errores tienen plantilla
y por el camino arregla tres fallos que ya existían (§3.19). El corte 20 da plantilla a los informes de temporización (un reloj, con fases y del lienzo), a la metaestabilidad y los sincronizadores y a sus errores; y después a las máquinas de estados, el contador, las memorias, la FIFO y el maestro-esclavo; arregla un prefijo «externas:» repetido y códigos de error que se colaban (§3.20). El corte 21 alinea las tablas en otro idioma y da plantilla al resto del dominio y de la aplicación digitales (editor, comprobación del esquema, MSI, lectura de imágenes, ejercicios): quedan 13 textos sin plantilla por el recuento de siempre y 27 por uno nuevo más amplio, todos a propósito; también las explicaciones de «Muéstrame por qué», salvo la del analizador (§3.21). El corte 22 da plantilla a la explicación de la captura del analizador, a los ficheros que se guardan (informes, exportación de pasos, descripciones del proyecto), al nombre de la ley en minúsculas y a las notas del álgebra, a las palabras sueltas que iban como campo y a los números que se escribían antes de la plantilla; arregla los sitios donde una operación con el texto perdía la plantilla y añade una auditoría dinámica y un tercer recuento (etiquetas de una palabra): 19, 24 y 0 (§3.22). El corte 23 añade el inglés (4 126 claves, `ACORE_IDIOMA_DIGITAL=en`), comprobado con un detector de español sobre el catálogo, las salidas y la página entera, y cierra lo que el corte 22 dejó sin demostrar: recorte de trazas, clases de estímulo, ayuda MSI del diálogo y palabras sueltas del motor con plantilla (§3.23). El corte 24 repasa lo que el corte 23 dejó sin demostrar. Añade un glosario de 52 términos y un vocabulario español sacado de un oráculo independiente (frecuencias de `wordfreq`), comprobados sobre todo el catálogo. Renderiza las 2 795 plantillas en los dos idiomas, lo que encontró y arregló 12 plantillas que mostraban `{{ }}`. El idioma se elige en Ajustes generales. «Estado», «Más acciones» y el nombre de la página en la barra pasan al catálogo. Los errores E0 y los valores entre comillas tienen prueba de que no cambian, a propósito (§3.24). Queda el objetivo de QM de 10 variables a medias (no en toda función), varias partes de
§16 sin hacer y la certificación final, que además depende de lo que falta de DL-11 (esquemas desde imagen) y de
una decisión del usuario sobre Ollama.

Leyenda: **hecho** (con la prueba que lo comprueba) · **parcial** · **medido, no cumple** ·
**existía** (de una fase anterior o común a la app; se cita la prueba) · **pendiente** ·
**no auditado** (este corte no lo ha revisado; no se afirma nada).

## 1. Inventario

### 1.1 Accesibilidad (§16.1)

| Punto | Implementación | Prueba | Estado |
|---|---|---|---|
| Lienzo operable solo con teclado | DL-3 | `test_dl3_ui_editor.py::test_solo_con_teclado_se_construye_y_cablea`; diálogos con teclado en `test_dl8b_*` | existía (para los gestos que esas pruebas recorren) |
| Nombres accesibles en **todos** los controles de la página digital (12 pestañas) | nombres añadidos en `digital_ejercicios_view.py` (6), `digital_check_view.py` (2), `digital_seq_view.py` (1), flechas de las pestañas en `logic_analyzer.py` | `test_dl13_accesibilidad_idioma.py::test_todo_control_de_la_pagina_digital_tiene_nombre_accesible` (nombre efectivo de `QAccessible`, ≥ 200 controles); contraejemplos en `test_las_comprobaciones_detectan_lo_que_tienen_que_detectar` | **hecho** para los controles construidos al abrir la página (antes de este corte faltaban 11) |
| Descripción **textual** del circuito para lectores de pantalla | `domain/digital/descripcion.py`; pestaña «Descripción» del editor (Ctrl+Mayús+D), resumen como descripción accesible del lienzo | `test_dl13_descripcion_valores.py` | **hecho** (corte 6), sin probar con un lector de pantalla real |
| `0/1/X/Z` distinguibles **no solo por color** | `_estilo_cable` y `etiqueta_valor` del editor: 1 grueso, 0 fino, X raya y punto, Z discontinuo; valor escrito junto al cable en el dibujo detallado | `test_dl13_descripcion_valores.py::test_cero_uno_x_z_se_distinguen_sin_color` | **hecho** (corte 6) en los cables del editor. Los visores (LED, 7 segmentos) ya marcaban lo desconocido con «?» y discontinuo |
| Alto contraste y daltonismo | `ui/theme.py`, `ui/vision_color.py` (comunes a la app) | pruebas de UX de la app | existía (no específico de digital; no auditado en el lienzo digital) |
| Fuentes escalables | las vistas digitales no fijan tamaños de letra salvo los rótulos del lienzo (siguen al zoom) y los de la onda (relativos a la letra actual); el tamaño lo da el tema común | `test_dl13_privacidad_entradas.py`: inventario de llamadas que fijan tamaños; la página con la letra del tema a 28 px | **parcial** (corte 14): más de 400 controles siguen la letra del tema; los que no, son componentes comunes con tamaño propio en `ui/theme.py` (títulos, etiquetas de clave, «píldoras»); la app no tiene ajuste de tamaño de letra; no se ha probado el escalado del sistema |
| Reducción de movimiento | `ui/motion.py` | `tests/test_ux_motion.py` | existía (común a la app) |
| Tablas y pasos como texto navegable | tablas `QTableWidget`/texto en DL-0/DL-1 | `test_dl1_ui_algebra.py` | existía (no auditado de forma exhaustiva) |
| Lector de pantalla real | — | — | **no probado** (solo el árbol de `QAccessible` en modo offscreen) |

### 1.2 Localización (§16.2)

| Punto | Implementación | Prueba | Estado |
|---|---|---|---|
| Ningún texto visible en inglés en la página digital | corregidos: flechas de las pestañas («Scroll Left/Right» de Qt → «Pestañas anteriores/siguientes»), «digests» → «huellas», nombre del editor de asignación | `test_dl13_accesibilidad_idioma.py::test_ningun_texto_visible_en_ingles` (930 textos medidos: texto, tooltip, marcador, nombre y descripción accesibles, pestañas, elementos de listas, cabeceras) | **hecho** con la lista de palabras de la prueba; excepciones documentadas en la prueba (`pull-up`, `pull-down`, identificadores de formato, `push`/`pop`, `pre`/`post`, códigos en MAYÚSCULAS del motor certificado) |
| Mensajes de dominio sin inglés | DL-0/DL-1 | `test_dl0_boolean.py::test_mensajes_sin_ingles`, `test_dl1_ui_algebra.py::test_nombres_accesibles_y_textos_en_espanol` | existía |
| Cadenas centralizadas en un único sitio; preparado para añadir inglés | `ui/textos_digital.py`: catálogo por clave e idiomas intercambiables (`t`, `tr`, `usar`, `faltan`); **1 292 claves** (corte 16), con los textos de las 18 vistas de la página (cortes 7, 9 y 11) y, desde el corte 13, los 268 nombres de los registros del dominio y de la aplicación que las vistas muestran (bloque `_DOMINIO`, traducidos con `TX.tr` al mostrarse) | `test_dl13_textos_regional.py`: claves usadas = claves del catálogo; ningún literal de texto en las llamadas de interfaz; la página entera construida con otro idioma; trinquete de frases; todo nombre de los registros está en el catálogo | **parcial** (corte 16): de 854 textos visibles al abrir la página, los que no cambian con otro idioma son símbolos, notación, datos o **2** enumerados con su motivo (106 en el corte 11, 4 en el 13): «Estado» y «Más acciones», de componentes comunes de la app. La descripción textual del circuito y las cabeceras del diagnóstico de un diagrama salen del catálogo (1 292 claves). Corte 18: mensajes del dominio con plantilla y números aparte (`domain/digital/mensajes.py`); 121 plantillas de las calculadoras (1 413 claves). Corte 19: todas las calculadoras y sus errores, 498 plantillas (1 794 claves); **1 698** textos del dominio y de la aplicación digitales siguen sin plantilla (trinquete en `test_dl13_mensajes.py`). Corte 21: 2 590 plantillas (3 886 claves), también «Muéstrame por qué»; quedan **13** (recuento de siempre) y **27** (recuento amplio), todos a propósito (§3.21). Corte 22: 2 758 plantillas (4 054 claves), también la captura del analizador y los ficheros que se guardan; recuentos **19** (el alcance crece con 6 errores E0 en inglés), **24** y **0** (etiquetas sueltas); auditoría dinámica sin textos perdidos en las llamadas que ejecuta (§3.22). Corte 23: **inglés** (`textos_digital_en.py`, 4 126 claves = las del español; 2 795 plantillas), elegido con `ACORE_IDIOMA_DIGITAL`; `test_dl13_idioma_en.py`: catálogo sin palabras españolas, más de 25 000 líneas de salidas en inglés sin español, página entera en inglés con 2 textos comunes en español; traducción sin revisión nativa (§3.23). Corte 24: 4 129 claves (+3 de textos comunes: «Estado», «Más acciones», nombre de la página), idioma elegido en Ajustes generales, página entera en inglés **sin** textos en español, las 2 795 plantillas renderizadas en los dos idiomas, glosario de 52 términos y vocabulario `wordfreq` sobre todo el catálogo; sigue sin revisión nativa (§3.24) |
| Números con la configuración regional en la presentación | `ui/regional.numero` (exacto, sin `float`): ejes de tiempo del analizador y de la onda de 5 valores, columna de tiempo de la tabla de transiciones, resumen accesible de la onda | `test_dl13_textos_regional.py` (16 casos de `numero`, ejes con y sin región, resumen) | **parcial** (corte 9): los campos de **un** número aceptan la coma de la región (`regional.entrada`: analizador, temporización y bloques de «Secuencial», estímulos y retardos del editor); y, desde el corte 10, 19 campos de un número de las calculadoras; desde el corte 13, retardo, tcd y «hasta» de «Comprobar» y «Paso a paso», retardo e incertidumbre del lienzo de «Secuencial» y un campo más de las calculadoras; listas de pares `NOMBRE=valor` (`regional.entrada_pares`: retardos por puerta y por tipo, fases, límites, metaestabilidad) y listas de números **separadas con «;»** (`regional.entrada_lista`: cambios del sincronizador). Corte 18: resultados y pasos de IEEE 754, bases (resultado en base 10), tamaños, memoria, dimensionado, reloj, frecuencia máxima y ancho de banda, con los separadores de la región (§3.18); corte 19: el resto de las calculadoras y sus mensajes de error (§3.19). Sigue fuera: los números de los demás textos del dominio, que se muestran con punto (§3.13) |

### 1.3 Rendimiento (§16.3)

Medido en el contenedor de desarrollo (no es el «portátil medio» del documento), con
`tests/test_dl13_rendimiento.py` (marca `perf`; las metas **no** se relajan para ponerlas en verde:
lo que no cumple es `xfail(strict=True)`, de modo que si un día cumple la prueba falla y obliga a
actualizar la matriz).

| Operación | Objetivo | Medido | Estado |
|---|---|---|---|
| Tabla de verdad de 16 variables | < 1 s | 2,2 ms | **hecho** (`test_r1_*`) |
| Quine-McCluskey de 8 variables | < 1 s | corte 1: 125 s y sin certificar. **Corte 2** (ramificación y poda): 30 funciones al azar, **todas certificadas**; mediana ≈ 0,2 s, 27/30 < 1 s, máximo 9–11 s. **Corte 3** (fijación por coste reducido): mediana 0,15 s, **28/30 < 1 s**, máximo 2,5 s. **Corte 12** (cota lagrangiana): mediana 0,16 s, **30/30 < 1 s**, máximo 0,39 s, todas certificadas | **hecho** en esas 30 funciones (`test_r2_quine_mccluskey_de_8_variables`, ya sin xfail) |
| QM de 10 variables con progreso y cancelación | < 10 s | corte 2: ~20 s; corte 3: ~15 s; **sin certificar** (supera `MAX_NODOS`; cobertura voraz verificada). **Corte 12**: la función de la prueba (semilla 10) **certificada** en 19,5 s (≈21 600 nodos; medido con la suite completa corriendo a la vez); de 8 funciones al azar, 6 certificadas (1,6–19,9 s) y 2 sin certificar a los ~31 s. **Corte 17**: dominancia de filas en cada nodo y cota incremental, §3.17 | Tiempo: **hecho en esas 8 funciones con `scipy` instalado** (corte 25, §3.25): las 8 certificadas en menos de 5 s, la 14 y la 16 por HiGHS; sin `scipy`, como en el corte 17. Antes, **parcial** (corte 17): la función de la prueba, certificada en ~2 s (`test_r2_quine_mccluskey_de_10_variables`, ya sin xfail); de las 8 funciones medidas, 6 certificadas en 1,1–2,1 s, la 16 certificada en 17,4 s y la 14 sin certificar (tope de nodos a los 6,6 s). Progreso y cancelación: **hecho** en la pestaña Álgebra y, desde el corte 4, en «Síntesis», «Multisalida» y «Otras realizaciones» de la pestaña Karnaugh (`test_dl13_cancelar.py`). «Resolver» y «Revisar mis grupos», también desde el corte 25 (§3.25); antes seguían sin hilo (el mapa llega a 6 variables). Corte 4: cota lagrangiana probada y retirada (más lenta, §3.4) |
| Simulación de 100 000 eventos | < 2 s | 101 100 eventos en 0,53 s | **hecho** (`test_r3_*`) |
| Lienzo de 5 000 elementos, desplazar a zoom 1 | ≥ 30 fps | 39–41 fps | **hecho** (`test_r4_desplazar_a_zoom_1`) |
| Lienzo de 5 000 elementos con todo a la vista | ≥ 30 fps | corte 1: 17,5 fps; **corte 3: 50 fps** al desplazar (28–32 fps si la caché se rehace en cada imagen, medido aparte) | **hecho** (`test_r4_desplazar_con_todo_a_la_vista`; caché comprobada en `test_dl13_lienzo_lod.py`) |
| Reconocimiento de imagen local | < 10 s; barra de progreso | 3,1 s (tabla) y 3,3 s (Karnaugh dibujado) | **hecho** (corte 15) en esas dos imágenes sintéticas: tiempo (`test_r5_reconocimiento_de_imagen`) y barra de porcentaje que sube durante la lectura (`test_r5_la_barra_avanza_durante_la_lectura`); el porcentaje va por fases y, dentro de una llamada a Tesseract, es una estimación por tiempo |
| Carga de un diseño de 5 000 elementos | < 1 s | antes 1,22–1,32 s → ahora **0,07 s** | **hecho** (`test_r6_*`) tras el arreglo de §3 |

### 1.4 Seguridad y privacidad (§17)

| Punto | Implementación | Prueba | Estado |
|---|---|---|---|
| Lector de expresiones propio, nunca `eval` | `domain/digital/boolean` | `grep eval(` en código digital: 0 | existía |
| Topes de tamaño de ficheros | `MAX_TRACE_FILE_BYTES`, `LI.MAX_IMAGEN`, `MAX_ELEMENTS` | pruebas de DL-3/DL-10/DL-11 | existía |
| Exportación: nombres saneados, sin sobrescribir sin confirmar | `digital_intercambio.escribe_fichero` | pruebas DL-10 | existía |
| Imágenes solo locales (D1) | Tesseract/OpenCV locales | `test_architecture.py` (capas) | hecho; la página digital **no llama a Ollama** (solo lo usa el tutor de circuitos); Ollama instalado y medido aparte en el corte 25 (`DIGITAL_DL11_MATRIX.md` §1.5), sin integrar |
| Oráculos externos sin shell, con tiempo máximo y directorio temporal | `application/digital_externos.py` (`subprocess.run` con lista de argumentos, `timeout`) | `test_dl10_externos.py::test_tiempo_agotado_es_error` | existía |
| Entradas hostiles (JSON profundo, BLIF malicioso, imágenes corruptas) | `domain/digital/json_seguro.py` (profundidad y tamaño antes de decodificar) en todo JSON que llega de fuera; cabecera del PNG y límite de píxeles de OpenCV antes de decodificar; topes que ya existían en BLIF, PLA, CSV y trazas | `test_dl13_privacidad_entradas.py`: 9 entradas × 9 textos hostiles, 6 imágenes hostiles, portapapeles, parámetros y ejercicios; inventario de `json.loads` | **hecho** (corte 14) en las entradas y los casos de la prueba; 3 defectos arreglados (§3.14) |
| Sin telemetría; sin compartir sin acción explícita | el código digital no importa nada de red | `test_dl13_privacidad_entradas.py`: ningún módulo de red en 100+ ficheros; la página construida y usada sin una sola conexión; procesos solo la consulta local de Tesseract; los oráculos y el OCR no se llaman al construir las vistas | **hecho** (corte 14) para la página digital y los flujos probados; la ventana principal comprueba Stirling PDF en `127.0.0.1` (común a la app, fuera de DL-13) |

### 1.5 Criterios globales (§18.2)

Auditados en el corte 10 (§3.10) con pruebas propias y oráculos de la prueba, no del motor
(`test_dl13_criterios_182.py`, `test_dl13_f8q_manifiesto.py`, `test_dl13_flujo_ui.py`). Cada
estado vale para los casos nombrados, no para «cualquier» entrada.

| # | Criterio | Evidencia | Estado |
|---|---|---|---|
| 1 | ≤ 6 variables con pasos verificados que coinciden con QM/Karnaugh | 100 expresiones sembradas de 2–6 variables (60 al azar, 40 canónicas); mínimo por fuerza bruta propio hasta 4 variables; si no es mínima, el aviso da un mínimo equivalente y más corto | **hecho en esos 100 casos**: 87 llegan al mínimo y 13 lo declaran; un defecto hallado y arreglado (§3.10) |
| 2 | Ninguna demostración sin comprobar | Los mismos 100: cada paso, antes y después, equivale al original con un evaluador propio; sello «✔ Verificado» | **hecho en esos 100 casos** |
| 3 | N puertas: dibujar, simular, comprobar, explicar | 1 024 redes y 5 000 elementos (límite del editor): dibujar, evaluar en vivo, simular con retardos, comprobar frente a la expresión y explicar. Cadenas de 402, 403 y 4 000 NOT: comprobación por tabla puerta a puerta y explicación | **hecho en esos circuitos**, con dos límites declarados y probados: la captura en el analizador (motor certificado) se queda en 1 024 redes, porque ese motor no se toca (criterio 8); un circuito de más de 400 niveles **y** más de 12 entradas no se compara con una expresión |
| 4 | Tabla desde expresión y desde circuito coinciden | 24 funciones sembradas de 2–4 variables × 4 síntesis (AND-OR, OR-AND, NAND, NOR): tabla del motor desde la expresión, desde el circuito y simulación propia puerta a puerta | **hecho en esos 24 casos** |
| 5 | Flujo completo en la UI sin salir de la página | Un enunciado de 3 variables tecleado: tabla, canónicas, álgebra, síntesis y «abrir en el editor», simulación con retardos y comprobación frente a la reducción (y una función distinta que no pasa); con clics, también en las subpestañas | **hecho para ese enunciado** |
| 6 | Deterministas con digest | Karnaugh, traza del álgebra (SHA-256) y reducción POS en 3 procesos con distinta `PYTHONHASHSEED` | **hecho en esas 3 operaciones**; no todas las operaciones del laboratorio |
| 7 | Calculadoras exactas y verificadas por método alterno | Las 36 calculadoras sin circuito, con su ejemplo: 36 con «✔ Verificado», ninguna «Discrepa» ni sin segundo método | **hecho con los ejemplos**; el segundo método es del propio laboratorio (DL-6), no de esta prueba; las 2 de circuito quedan fuera |
| 8 | F8-Q y motor certificado intactos (manifiesto SHA-256) | `tests/f8q_manifiesto.json` (8 ficheros, desde `0cf3554`); comparación sin git, contraste con el commit cuando está y contraejemplos; con el commit disponible, las pruebas F8-Q y E0 que usan git: 810 passed | **hecho** |
| 9 | Imagen nunca simula sin confirmación y publica su exactitud | Estructural (AST): lo leído solo sale de «Desde imagen» por `confirmar_*`, conectados a botones; comportamiento: `test_se_confirma_lo_corregido_no_lo_leido` (DL-11). Exactitud medida en `DIGITAL_DL11_MATRIX.md` §1.2 y §3, resumida en la guía §6 | **hecho** para expresiones, tablas y mapas; DL-11 sin esquemas (no hay nada que confirmar ahí) |
| 10 | Flujo principal solo con teclado | `test_dl13_flujo_teclado.py`: el flujo del criterio 5 sin clics: foco con Tab y Mayús+Tab, pestañas y subpestañas con flechas, botones con Espacio, campos tecleados. Lienzo: `test_dl3_ui_editor.py::test_solo_con_teclado_se_construye_y_cablea` | **hecho para ese enunciado**; el punto de partida (foco en la barra de pestañas) se pone desde la prueba; no mide si el orden de tabulación es cómodo |
| 11 | Toda la UI en español, con prueba automática | `test_dl13_accesibilidad_idioma.py` | **hecho** para la página digital tal como se abre (ver 1.2 y §4); desde el corte 10, con la página **a la vista** |
| 12 | La suite completa pasa | CI | **hecho en local** (§5, «Criterio 12»): 33 295 pruebas en 10 tandas, 2 fallos causados por DL-13 y arreglados (los dos ficheros, de nuevo: 134 passed); segunda pasada con el corte 16: 33 415 pruebas, 1 fallo causado por DL-13 (el pipeline digital no listaba un fichero) y arreglado. La CI de GitHub no se ha comprobado |

### 1.6 Documentación de usuario y certificación final

| Punto | Estado |
|---|---|
| Documentación de usuario del laboratorio digital | **hecho** (corte 8): `docs/labs/DIGITAL_GUIA_USUARIO.md` (pestañas, funciones, editor y teclado, en vivo, descripción textual, álgebra, Karnaugh, desde imagen, región, límites, lo que falta). `tests/test_dl13_guia_usuario.py`: cada control citado existe, cada límite es la constante del código y las teclas son las del editor. No prueba que la guía sea clara ni completa |
| Certificación final | **pendiente**: requiere cerrar lo anterior, DL-11 esquemas (cortes 5 y 6: IEC y ANSI medidos con PNG sintéticos de la app; oficiales ANSI: MIT 1 de 2 coincide, 1 discrepa en un nombre; UW CSE 369 18 de 18 coinciden, con ajuste sobre ellos; reservado 2 de fuentes nuevas: 0 de 2, fallan cerrados; sin fotos ni manuscritos) y alcanzar el umbral de §13.5, fijado por el usuario en **80 %** el 2026-12-12: hoy DL-11 **no** lo alcanza (esquemas a mano 0 %; antes de ajustar con los reservados 5 y 6: los mapas llegaban desde el 2026-12-12 con los 18 de UW CSE 369; expresiones y tablas 85,6 %, 77/90, con 17 tablas de UW, 36 expresiones/tablas de Georgia Tech ECE 2020 y las del reservado 4 ajustadas sobre ellas; mapas 88,1 %, 37/42, con los de Georgia Tech y del reservado 4 también ajustados y 2 de la guía de 6.004 por el criterio del usuario; esquemas impresos 80,0 %, 20/25; reservado 3 sin ajustar: 0 de 4 en su primera pasada, hoy 4 de 4 ajustados; reservado 4 sin ajustar: 1 de 12, hoy 9 de 12 ajustados; reservado 5 sin ajustar: 2 de 12, con 1 error silencioso, hoy 8 de 12 ajustados y el error marcado; reservado 6 —KTH IE1204— sin ajustar: 2 de 19, hoy 18 de 19 ajustados; reservado 7 —Bristol, LSU, KTH— sin ajustar: 5 de 31 (3 discrepancias sin marcar y 1 excepción), hoy 22 de 31 ajustados; latches, biestables y MUX 4:1/8:1 en esquemas desde el 2026-12-12, con 0 de 6 secuenciales oficiales —reservado 8, UCSD y UCI— leídos. **Hoy**: expresiones y tablas 88,7 %, 94/106; mapas 96,6 %, 57/59; esquemas impresos **62,5 %, 30/48, no llegan** (con el reservado 9 de LSU y Toronto, bloques MSI: 0 de 6 sin ajustar, 1 de 6 ajustado); esquemas secuenciales **0/6, no llegan**; asíncronas, constantes, MUX sin «MUX», decodificadores y carreras de lazos sin ningún caso oficial salvo ese MUX; `DIGITAL_DL11_MATRIX.md` §3.7–§3.17) |

## 2. Recuento

Una fila por punto de las tablas 1.1–1.6.

| | Nº |
|---|---|
| Puntos inventariados | 42 |
| Hechos (con prueba) | 26: R5 con barra de porcentaje (corte 15), entradas hostiles y sin red (corte 14), nombres accesibles, descripción textual, guía de usuario, 0/1/X/Z no solo por color, textos en español, R1, R2 con 8 variables (corte 12, en las 30 funciones de la prueba), R3, R4 a zoom 1, R4 con todo a la vista, R6, criterios 1 a 11 (cada uno en los casos que dice 1.5), criterio 12 (en local) |
| Medidos y no cumplen | 0 (R2 con 10 variables pasa a parcial en el corte 17) |
| Parciales | 4: R2 con 10 variables (6 de 8 funciones medidas en < 10 s), cadenas centralizadas, formato regional, fuentes escalables |
| Existían (fases anteriores o comunes a la app) | 10 |
| Pendientes | 1: certificación final |
| No auditados / no probados / no comprobados | 1: lector de pantalla real (los otros 3 se auditaron en el corte 14) |

## 3. Defectos encontrados y arreglados en el corte 1

| Defecto | Causa | Arreglo | Prueba de regresión |
|---|---|---|---|
| 11 controles sin nombre accesible | nunca se nombraron | `setAccessibleName` en cada uno | `test_todo_control_…` |
| Flechas de las pestañas con nombre en inglés | Qt las crea con «Scroll Left/Right» | `_flechas_en_espanol` en `logic_analyzer.py` | `test_flechas_de_las_pestanas_en_espanol` |
| «digests» en un tooltip | texto en inglés | «huellas» | `test_ningun_texto_visible_en_ingles` |
| Abrir un diseño de 5 000 elementos tardaba 1,2 s | `from_json` hacía dos recorridos O(n) de la lista de cables por elemento (`set_arity` y `connect` reconstruyen la lista): O(n²) | `_revalidar_por_elemento` (cada elemento solo ve sus cables; las reglas solo quitan cables del propio elemento) y `_validar_cable` + `append` (el pin aún no tenía cable, así que `connect` daba lo mismo) | `test_r6_*` y la prueba diferencial `test_dl13_carga_equivalente.py` |

**Evidencia independiente del arreglo de carga.** `tests/test_dl13_carga_equivalente.py` compara
el resultado nuevo (elementos, cables **y su orden**, o el mensaje de error) con el algoritmo
anterior reproducido con la API pública (`_revalidar` sobre todos los cables y `connect` uno a
uno): 150 diseños aleatorios con cables a pines fuera de la aridad y fuentes que son puertas,
los 9 ejemplos de la galería (buses, separadores, uniones, etiquetas, constantes), el diseño de
5 000 elementos, la aridad que recorta cables y dos cables al mismo pin. No prueba la
equivalencia para cualquier diseño: los aleatorios solo tienen entradas y puertas; biestables,
MSI y subcircuitos solo entran por los ejemplos que los contengan.

### 3.2 Corte 2: mínimo de Quine-McCluskey por ramificación y poda

**Causa del R2.** El método de Petrick multiplicaba el producto de sumas con absorción
cuadrática hasta su tope (20 000 productos) y entonces daba una cobertura voraz sin certificar.

**Arreglo** (`domain/digital/boolean/qm.py`, `_cobertura_minima`). Si Petrick pasa de
`MAX_PETRICK_ESCRITO` = 300 productos, el núcleo cíclico se resuelve por ramificación y poda.
Petrick se sigue mostrando, como en el libro, cuando cabe; la multisalida conserva
`MAX_PETRICK` = 20 000.

- **Ramificación:** sobre la columna con menos filas; en la rama *i* se prohíben las filas
  anteriores, así que cada conjunto aparece una vez. Las filas obligadas se toman sin ramificar.
- **Poda:** solo con cota **estrictamente** mayor que la mejor clave, para conservar los empates.
- **Cota inferior, componente a componente** (y por tanto lexicográfica):
  - literales: ascenso dual del problema de cobertura (toda solución dual factible acota);
  - términos, puertas y entradas: columnas sin filas comunes, cada una con su fila más barata.
  - Todo en enteros, sin coma flotante.
- **Topes que fallan cerrado:**
  - `MAX_NODOS` = 600 000 (≈ 10 s aquí): al superarlo, sin certificado y con la cobertura
    voraz verificada.
  - `MAX_SOLUCIONES` = 64: se listan como mucho 64 soluciones mínimas. El mínimo sigue
    certificado; `todas_las_soluciones` es falso y el sello dice «puede haber más».

`progreso`/`cancelar` (excepción `QMCancelado`) se consultan cada 2 000 nodos.

**Evidencia** (`tests/test_dl13_qm_poda.py`, 113 pruebas):

| Comprobación | Oráculo | Alcance |
|---|---|---|
| Mismo mínimo y **mismas soluciones**, todo por la poda | fuerza bruta de DL-2 (coberturas con cualquier implicante) | las 256 funciones de 3 variables; 40 de 4 variables con X, SOP y POS |
| Mismas soluciones que Petrick | Petrick sin tope | 60 funciones de 4–6 variables; los 5 criterios, SOP/POS, NOT gratis o no |
| Mismo mínimo de literales y términos | programación lineal entera (`scipy.optimize.milp`/HiGHS) sobre **todos** los implicantes, sacados de los 3^n cubos sin QM | 8 funciones de 8 variables |
| Topes, cancelación, progreso, lista recortada | — | casos dirigidos |

**Mutación manual** (4 defectos sembrados en la búsqueda):
- muertos (3): podar con «≥», no prohibir las filas hermanas, cota inflada en 1;
- sobrevive (1): no reiniciar el indicador «puede haber más» al mejorar el mínimo. Ese
  defecto solo debilita la afirmación (dice «puede haber más» de sobra), nunca la hace falsa,
  y ninguna prueba puede exigir lo contrario porque el algoritmo no garantiza «todas» cuando
  recorta.

**Cambio en una prueba existente.** `test_dl2_karnaugh_qm.py::test_petrick_con_tope_falla_cerrado`
ahora también fija `MAX_NODOS = 1`: superar el tope de Petrick ya no deja el resultado sin
certificar por sí solo.

### 3.3 Corte 3: cancelación en el Álgebra, cota más fuerte y lienzo en caché

**Cancelación y avance.** `domain/digital/control.py` (`bajo_control`, `comprobar`,
`Cancelado`, en una `ContextVar`: cada hilo lleva el suyo). Se comprueba:
- en la tabulación y en Petrick de QM, y cada 2 000 nodos de la poda (`QMCancelado` es
  ahora el mismo `Cancelado`);
- en cada nodo que visita `coincidencias` (leyes) y en cada paso del álgebra.

La pestaña «Álgebra» calcula con `digital_lab.reducir_controlado` en un `ServiceWorker`.
- Si acaba en 300 ms, el resultado se pinta antes de volver, como antes; las pruebas
  existentes no cambian.
- Si no, la ventana sigue respondiendo con «Calculando… N pasos del álgebra / N nodos» y
  el botón «Cancelar».
- Medido aquí: cancelación atendida en 0,01 s.

**Defecto encontrado, no arreglado (DL-1).** Reducir por álgebra una función de 8 variables
al azar (40 % de unos) tarda **192 s** y acaba en `EXPRESSION_LIMIT` (un campo de la traza
pasa de 3 000 caracteres). Ahora se puede cancelar y la ventana no se congela, pero el
álgebra sigue sin dar resultado en ese caso.

**Cota de QM.** Fijación por coste reducido: con la solución dual del ascenso, toda
cobertura que use la fila *r* cuesta al menos lo elegido + Σy + holgura(*r*) literales. Si
eso supera la mejor clave (con «>», sin perder empates), *r* se prohíbe en el subárbol y el
nodo se reevalúa.
- Resultado: máximo de 9–11 s a 2,5 s; 28/30 funciones < 1 s.
- Mutantes: «≥» en vez de «>» y la holgura inflada en 1 → los dos muertos por
  `test_dl13_qm_poda.py`.

**Lienzo.** En el dibujo simplificado los cables (agrupados por estilo) y las cajas se
guardan como `QPainterPath` en celdas y se pintan con una transformación y plumas
cosméticas. Al desplazar no se recalcula nada.
- La caché se rehace si cambia la geometría (`_rev_geom`, también en el arrastre parcial)
  o el estilo de algún cable.
- Las cajas con color (selección, error, aviso) se pintan encima, una a una.
- El estilo de un cable sale de una sola función (`_estilo_cable`), la misma del dibujo
  detallado.
- Evidencia (`test_dl13_lienzo_lod.py`): tras cada clase de cambio la imagen con caché es
  **idéntica píxel a píxel** a la de la misma vista con la caché borrada. Cambios
  probados: mover con deshacer, arrastre parcial, valores en vivo, selección, resaltado,
  cable bajo el ratón y otro diseño.
- Mutantes: quitar la revisión de geometría, no recalcular estilos, no subir la revisión
  en el arrastre parcial → 3 muertos.

### 3.4 Corte 4: hilo en síntesis y multisalida; intento de cota lagrangiana

**Hilo y cancelación en la pestaña Karnaugh.** `digital_lab.controlado(fn, …, cancelar,
progreso)` ejecuta cualquier servicio bajo el control común. «Sintetizar», «Minimizar
juntas» y «Calcular» (otras realizaciones) usan el mismo esquema que el Álgebra: hilo,
espera de 300 ms, «Calculando…» con el avance, botón «Cancelar» con nombre accesible, y un
solo cálculo a la vez.

Medido antes del cambio, en el hilo de la interfaz: síntesis de 10 variables 16,3 s;
multisalida de dos salidas de 8 variables 122 s; con 10 variables, 348 s.

**Defecto encontrado:** la multisalida pasaba hasta 9,6 s sin consultar `cancelar`. La
absorción de Petrick es cuadrática y no tenía punto de cancelación. Se añaden puntos:
- en la absorción, cada 64 productos;
- en la expansión, cada 1 024;
- en el bucle interior de la tabulación;
- en el recorrido de combinaciones de la multisalida, cada 1 024, con avance «multisalida».

Resultado: el hueco máximo medido entre dos consultas baja a 0,38 s. El tiempo total no
empeora (118 s frente a 122 s; una sola medida por versión).

**Cota lagrangiana para QM (intento retirado).** Se probó una relajación lagrangiana:
- subgradiente en la raíz, con multiplicadores enteros en unidades de 1/65 536;
- heurística de cobertura a partir de ellos;
- unas pocas iteraciones en cada nodo, arrancando de los multiplicadores del padre;
- fijación por coste reducido lagrangiano;
- orden de los hijos por coste reducido.

Con la función de 10 variables de la prueba (semilla 10), la cota de la raíz fue 941,8.
La mejor cobertura heurística fue 944 y el óptimo encontrado 943. Aun así, la búsqueda
fue **más lenta**: 71,7 s (semilla 10) y 70,7 s (semilla 11), sin certificar, frente a
unos 15 s del corte 3, también sin certificar. La primera mejora de la cota superior
apareció tras unos 191 000 nodos. Fijando filas en la raíz con esa cota solo se pasa de
417 a 287 filas. El código se retiró y `qm.py` vuelve a la poda del corte 3, más los
puntos de cancelación de arriba.

Con el código lagrangiano **no** se midieron las 30 funciones de 8 variables ni se
pasaron las pruebas de exactitud. Por eso no hay datos de si ayudaba con 8 variables.
R2 con 10 variables sigue en **medido, no cumple** (xfail estricto).

Evidencia (`test_dl13_cancelar.py`, 6 pruebas nuevas):
- `controlado` cancela la multisalida lenta en menos de 13 s, con un hueco entre consultas
  menor de 3 s (margen para CI);
- `controlado` devuelve lo mismo que la llamada directa;
- la síntesis rápida se pinta antes de volver;
- los errores siguen en la salida;
- la multisalida lenta no bloquea, avanza, no deja lanzar otro cálculo y se cancela (en
  0,01 s aquí), y después se puede seguir;
- los botones «Cancelar» tienen nombre accesible.

### 3.5 Corte 5: el álgebra con sumas de más de 12 términos (defecto de DL-1)

**Defecto.** `laws.coincidencias` solo probaba subconjuntos de operandos en nodos de hasta
12 operandos (`MAX_ARGS_MATCH + 3`). En una suma mayor, la raíz no casaba con ninguna ley:
ni absorción, ni adyacencia, ni consenso. Solo actuaba «añadir el consenso» del motor, que
hacía **crecer** la expresión. Era un defecto de DL-1, no solo de rendimiento:
- `F(A,B,C,D) = Σm(0..12)` acababa en 49 términos en vez de `A' + B' + C'D'`;
- 5 de las 40 funciones de la métrica de 4 variables no se reducían (las de 13 y 14
  mintérminos);
- con 8 variables (113 unos): 238 pasos de consenso, 192 s y `EXPRESSION_LIMIT` (un paso de
  más de 3 000 caracteres en la traza común de MathLab).

**Arreglo** (`laws.py`):
- `_indices`: en nodos de más de 12 operandos se prueban solo los subconjuntos que cumplen
  una condición **necesaria** del patrón de la ley; el emparejamiento de siempre decide. Las
  16 leyes que se prueban así son idempotencia, complemento, nulo, identidad, absorción,
  adyacencia, absorción generalizada y consenso, con sus duales. Las demás siguen sin
  probarse en nodos grandes, como antes. Hasta 12 operandos el camino no cambia.
- Velocidad, sin cambiar la salida:
  - caché de las coincidencias locales de cada ley en cada nodo (`_locales`) y de cada
    subexpresión (`_sustituciones`), con tope de 200 000 entradas;
  - poda de las asignaciones imposibles en el emparejamiento AC (`_asignaciones`, mismo
    orden que antes);
  - `coincidencias` deja de buscar al llegar a `limite`.
- El límite de 3 000 caracteres de la traza de MathLab **no** se toca (es de otro Lab). Ya
  no se alcanza en el caso medido: el paso más largo tiene 1 719 caracteres.

**Resultado** (contenedor de desarrollo, una medida por caso):

| Función (40 % de unos) | Antes | Ahora | Literales: canónica → álgebra (mínimo QM) |
|---|---|---|---|
| 6 variables, semilla 1 | 11,4 s* | 0,22 s | 144 → 61 (56) |
| 7 variables, semilla 2 | 255 s* | 1,3 s | 350 → 138 (122) |
| 8 variables, semilla 1026 | 192 s y `EXPRESSION_LIMIT` | 9,8 s, 237 pasos | 904 → 374 (297) |
| 8 variables, semilla 1025 | — | 7,4 s, 229 pasos | 904 → 353 (318) |

\* Medido con el filtro de `_indices` pero sin las cachés ni la poda. Sin el filtro, el
resultado de 6 y 7 variables tampoco era reducido.

El álgebra **no** llega al mínimo con 6–8 variables: es una heurística por fases (§4.4) y lo
dice («Reducida, no mínima», con el mínimo de QM).

Métrica de DL-1 con 4 variables: 38/40 funciones llegan al mínimo, frente a 33/40 antes. Las 5
que mejoran son exactamente las de más de 12 mintérminos. Se actualizaron
`test_metrica_muestra_de_4_variables` y su gemela de DL-2, y las matrices DL-1 (DL1-04,
DL1-09) y DL-2 (DL2-18).

**Evidencia** (`test_dl13_algebra_grande.py`, 9 pruebas):
- el filtro frente a la enumeración de **todos** los subconjuntos, en 120 nodos de 13–18
  operandos generados al azar: constantes, repetidos, negaciones de productos, absorciones
  y adyacencias forzadas. Mismas coincidencias en el mismo orden.
  - Mutantes: absorción con «⊂» en vez de «⊆», y quitar la rama `Not(producto)` de
    `_complementa` → los dos muertos. Para el segundo hizo falta añadir al generador el caso
    `A·(CD)'` junto a `A·C·D`.
- el emparejamiento AC nuevo frente al algoritmo exhaustivo anterior, copiado en la prueba
  como oráculo: subpatrones n-arios del catálogo, con y sin metavariable ligada. Mismas
  sustituciones, mismo orden.
  - Mutantes que podan de más (cupo menos uno, un hueco menos) → muertos.
  - Los que podan de menos son equivalentes: solo cuestan tiempo.
- casos con resultado conocido, certificado por QM: `Σm(0..12)` de 4 variables → `A' + B' +
  C'D'`; `Σm(0..15)` de 5 variables → `A'`; 12 términos → `A' + B'` (sin cambios).
- 8 variables (`perf`): termina sin `EXPRESSION_LIMIT`, reducida y declarada no mínima,
  en menos de 60 s.

Fuera de la prueba, con dos scripts del corte: `coincidencias` antigua (sacada de git)
frente a la nueva, en 800 expresiones al azar de 4 variables, con todas las leyes y límites
1, 2, 3 y 200. Las 118 400 comparaciones son idénticas cuando ningún nodo pasa de 12
operandos; con algún nodo mayor (296), lo antiguo está contenido en lo nuevo.

### 3.6 Corte 6: descripción textual y valores no solo por color (§16.1)

**Descripción textual.** `domain/digital/descripcion.py` (puro, sin Qt) da una línea por
elemento, en el orden del diseño. Dice qué es, de dónde viene cada entrada (con el nombre del
pin: «D», «CLK», «EN» en el latch, «dato» y «habilitación» en el buffer de tres estados, los
pines de un MSI o subcircuito) y adónde va cada salida. Sigue el formato de §16.1:

> Puerta AND «and1»: entrada 0 desde «A», entrada 1 desde «B»; salida a «Co».

- Con el modo en vivo añade lo que vale cada señal, en palabras: «vale 1», «vale X,
  desconocido», «vale Z, en alta impedancia», «vale Ah (10)».
- Los pines sin cable se dicen «sin conectar». Una etiqueta que lee una red «toma la señal
  de la red».
- En el editor:
  - pestaña lateral «Descripción», un texto en solo lectura que se puede recorrer con el
    teclado, con nombre accesible;
  - Ctrl+Mayús+D la abre y le pone el foco;
  - el texto se rehace solo si la pestaña está visible, como el árbol, y también al cambiar
    los valores en vivo (señal nueva `vivo_actualizado`);
  - el lienzo lleva el resumen («Circuito con 6 elementos (2 entradas, 2 salidas, 2 puertas)
    y 6 conexiones.») como descripción accesible.

**Valores no solo por color.** En los cables de 1 bit:

| Valor | Trazo |
|---|---|
| 1 | continuo, 1,4 px más grueso (`GROSOR_UNO`) |
| 0 | continuo, fino |
| X, U, «?» | raya y punto (antes, continuo como 0 y 1) |
| Z | discontinuo, como ya era |

- Antes solo había rótulo para X, Z y los buses. Ahora, en el dibujo detallado, todo cable
  con valor lleva el valor escrito: «0», «1», «X», «Z» o «Ah» (`etiqueta_valor`).
- En el dibujo simplificado (miles de elementos) quedan el grosor y el patrón; los rótulos,
  como antes, solo para X/Z y buses.
- Al activar el modo en vivo, la línea de estado y la ayuda del botón dicen la leyenda en
  palabras.

**Evidencia** (`test_dl13_descripcion_valores.py`, 17 pruebas):
- formato de §16.1 con el semisumador;
- **comprobación cruzada en los 9 ejemplos de la galería**: para cada cable, la línea del
  destino nombra el origen y la del origen nombra el destino; los pines sin cable se dicen;
- todos los tipos de `esquema.TIPOS` tienen nombre propio: ninguno cae en «Elemento»;
- valores en palabras;
- en la interfaz:
  - la pestaña, el atajo y el foco;
  - la descripción accesible del lienzo;
  - que el texto se rehace al cambiar de diseño;
  - el modo en vivo;
- 0/1/X/Z: las cuatro combinaciones (grosor, patrón) son distintas, quitado el color, y los
  rótulos son «0», «1», «X», «Z».
  - Mutantes: grosor del 1 igual al del 0, y X continuo → los dos muertos.

### 3.7 Corte 7: cadenas centralizadas y números regionales (§16.2), los dos parciales

**Números.** `ui/regional.numero(valor)` escribe un entero, un `Decimal`, una fracción
decimal exacta o un texto numérico con los separadores de `QLocale()`.
- La parte entera, con las reglas de agrupación de Qt: «1234» y «12.345» en `es_ES`.
- La decimal se copia tal cual: no pasa por `float`, no redondea y conserva los ceros
  dados.
- Lo que no es un número se devuelve igual: «X», «1e3», «1.2.3».
- Se usa **solo al mostrar**: ejes de tiempo del analizador (`waveform.py`) y de la onda de
  cinco valores, columna de tiempo de la tabla de transiciones y resumen accesible de la
  onda.
- `inspect()`, las trazas y los ficheros siguen con punto.
- No se localizan los números **dentro** de textos del dominio (temporización,
  calculadoras, explicaciones): con expresiones regulares se estropearían «§16.2» o
  «1.2.3». Pendiente: que el dominio entregue los números aparte.

**Cadenas.** `ui/textos_digital.py`: `t(clave, **campos)`, un diccionario por idioma y
`usar(idioma)`, que se niega si al idioma le falta alguna clave del español (`faltan`).
Están migradas 34 claves:
- los 12 títulos de las pestañas de la página;
- los textos del cálculo en segundo plano de Álgebra y Karnaugh: «Calculando…», avance,
  «Cancelar» y sus nombres accesibles, cancelado, error;
- la descripción textual y la leyenda de valores del editor.

**No** hay textos en inglés: la estructura está preparada, el contenido no (el inglés llega en el corte 23, §3.23).

**Inventario con trinquete.** Un criterio fijo (AST) cuenta los literales de texto pasados a
`setText`, `QPushButton`, `addTab`, `setToolTip`, `setAccessibleName`… en `ui/digital_*.py`,
`logic_analyzer.py` y `waveform.py`.
- Quedan **551**; la prueba falla si sube (texto nuevo fuera del catálogo) y pide que se
  actualice la cifra si baja.
- Es un indicador, no un recuento exacto: no ve los textos armados en el dominio ni en
  tablas de datos.

**Evidencia** (`test_dl13_textos_regional.py`, 28 pruebas):
- 16 casos de `numero` en `es_ES` y `en_US`, más uno de 45 cifras que no pierde ninguna;
- ejes con región española (coma) y con la región C (punto), y el resumen de la onda;
- toda clave usada existe y ninguna sobra; campos de formato; un idioma incompleto no se
  puede usar;
- con un «idioma» de prueba (el español entre corchetes), los botones, los nombres
  accesibles, la pestaña «Descripción» y la leyenda cambian: no están fijos en el código;
- los 12 `addTab` de la página leen el catálogo;
- el trinquete, y un caso que muestra que el inventario detecta un literal.

### 3.8 Corte 8: guía de usuario

`docs/labs/DIGITAL_GUIA_USUARIO.md`, en español, para quien usa la página. Cubre:
- las doce pestañas;
- cómo escribir funciones;
- el editor con su teclado, el modo en vivo y la descripción textual;
- álgebra, Karnaugh y síntesis (con el cálculo en segundo plano y sus límites conocidos);
- desde imagen;
- números y región;
- una tabla de 16 límites y lo que la aplicación aún no hace.

**Evidencia** (`test_dl13_guia_usuario.py`, 7 pruebas, mismo método que la guía de Circuitos):
- cada cita «…» de la guía (54) es el texto, el título o el nombre accesible de un control de la
  página, salvo 7 excepciones con motivo; tres de ellas (textos que solo aparecen al calcular, al
  leer una imagen o en el sello de un resultado) se comprueban aparte en el catálogo y en el código;
- cada fila de límites es el valor de la constante nombrada;
- la tabla de teclas es `KEYS` del editor, y **Ctrl+Mayús+D**, **F2** y **/** están registrados;
- **comprobado por mutación a mano:** cambiar un control citado, un límite o una tecla en la
  guía hace fallar la prueba correspondiente.

### 3.9 Corte 9: el catálogo cubre las vistas; coma decimal en las entradas

**Hallazgo.** El trinquete del corte 7 (551 literales) solo veía los textos pasados
**directamente** a ciertas llamadas. Con la página entera construida en un «idioma» de prueba
(el español entre corchetes), **792 de 863** textos visibles no cambiaban: llegaban por
tuplas, funciones auxiliares, constantes de módulo, cabeceras o el dominio. El «≈ 6 %» del
corte 7 era, por tanto, optimista.

**Qué se hizo.** Seis pasadas de un migrador, con revisión a mano de lo dudoso:
1. literales en las llamadas de interfaz (534, f-strings incluidas, como plantillas con
   campos con nombre);
2. constantes que **se ven** en la página (oráculo en ejecución: las que no cambian con el
   idioma de prueba), dentro de funciones;
3. constantes de módulo: la etiqueta se traduce donde se muestra con `TX.tr(texto)`, que
   falla si el texto no está en el catálogo;
4. prefijos, sufijos y textos armados con `+`;
5. y 6. frases de diálogos, etiquetas de deshacer y avisos tras una acción.

**Excluidos a propósito:**
- datos y símbolos (`sop`, `iec`, `tpd`, extensiones de fichero, siglas);
- los códigos de error (`INVALID_DESIGN:`), que el editor quita del texto;
- el contenido inicial de campos que el motor lee como datos (`inv=3 g1=2`, órdenes de la
  FIFO).

**Defecto encontrado y arreglado.** Karnaugh sacaba el número de celda **del texto de
ayuda** («celda N»). Con otro idioma, «celdas seleccionadas» dejaba de funcionar. Ahora el
número va como dato del elemento.

**Coma decimal.** `regional.entrada(texto)` pasa «0,5» → «0.5» y «1.234,5» → «1234.5» solo
si la región usa coma y el texto es un número completo. El punto vale siempre.
- Se aplica en los campos de **un** número: ventana y disparo del analizador; sincronizador,
  temporización y contador de «Secuencial»; inicio, periodo y paso de los estímulos y
  retardos del editor.
- No se aplica en campos de listas, donde la coma separa elementos.

**Evidencia** (`test_dl13_textos_regional.py`):
- ningún literal de texto en las llamadas de interfaz salvo 12 datos enumerados;
- con la página entera en el idioma de prueba, ningún texto visible que no cambie es una
  constante de las vistas. Las excepciones están enumeradas con su motivo: «Estado», de un
  componente común; notación como «4k × 8»; datos de ejemplo. Los 106 fijos restantes
  (dominio y aplicación) tienen trinquete;
- trinquete de **144** frases sueltas en las vistas;
- toda clave del catálogo se usa;
- la regresión de Karnaugh con otro idioma;
- 11 casos de `entrada` en `es_ES` y `en_US`, y el editor guardando retardos escritos con
  coma.

### 3.10 Corte 10: auditoría de los criterios §18.2

**Método.** Pruebas nuevas por las entradas públicas y oráculos escritos en la prueba:
- un evaluador de expresiones propio, para la equivalencia de cada paso;
- un mínimo de dos niveles por fuerza bruta (primos y cobertura exacta), hasta 4 variables;
- una simulación puerta a puerta propia, para las tablas desde circuito;
- un recuento de unos, para el circuito de 5 000 elementos.

Las expresiones salen de semillas fijas. Estado de cada criterio: tabla 1.5.

**Defecto 1, en el motor (DL-1).** Un resultado constante se declaraba «Reducida, no mínima
… F = 1». El álgebra contaba 0 términos en la constante y Quine-McCluskey, 1 (el producto
vacío). Ahora `_n_terminos` cuenta como QM: `1` en suma y `0` en producto son un término; la
otra constante, ninguno. Regresión: `test_c1_una_constante_es_minima` (4 casos).

**Defecto 2, en las pruebas de DL-13.** El fixture de `test_dl13_accesibilidad_idioma.py` iba a
la ruta `engineering/digital`, que no existe (es `engineering/digital-logic`). La página se
construía pero **no se mostraba**: las comprobaciones de nombres accesibles y de inglés
miraban una página oculta. Corregido; el fixture exige ahora que la página se vea, y los
contraejemplos se muestran (un hijo nuevo de una página visible nace oculto). Con la página a
la vista siguen pasando.

**Hallazgo de alcance (criterio 3).**
- El editor admite 5 000 elementos (`MAX_ELEMENTS`); el motor certificado, 1 024 redes
  (`MAX_NETS`), y la simulación con retardos, 4 096 (`MAX_REDES`). Más allá de 1 024, el
  editor lo dice en sus problemas y `build()` (captura en el analizador) se niega; con 5 000,
  la simulación con retardos también se niega («NET_LIMIT»). El modo en vivo, la comprobación
  y la explicación sí funcionan con 5 000.
- La comprobación circuito↔expresión pasa por la expresión del circuito, con profundidad
  máxima 400. Una cadena de 402 NOT se dibuja y se simula, pero la comprobación se niega con
  un error claro, sin sello falso.

Los dos límites quedan como prueba.

**Después, en el mismo corte:**
- La comprobación circuito↔expresión de un circuito más hondo que una expresión ya no se
  niega: con hasta 12 entradas (`MAX_ENTRADAS_PROFUNDO`) enumera la tabla evaluando el
  circuito puerta a puerta (`circuit_expr.evaluar_plano`, sin expresiones), y el detalle lo
  dice. «Muéstrame por qué» tampoco pasa ya por la expresión y lo explica con su oráculo
  independiente. Prueba: cadenas de 402, 403 y 4 000 NOT tras una XOR de 3 entradas
  (equivale, difiere con contraejemplo real, indiferentes, explicación con verificación
  PASS); con 13 entradas, el error de siempre.
- El motor ampliado (simulación con retardos) pasa de 4 096 a 8 192 redes: el diseño de
  5 000 elementos se simula en 0,74 s. El motor certificado sigue en 1 024: es F8-Q y no se
  toca (criterio 8).
- Criterio 10: `test_dl13_flujo_teclado.py` recorre el flujo solo con teclado. Para llegar a
  «Sintetizar» y a «Simular con retardos» hay que cambiar de subpestaña (Karnaugh y
  Comprobación); la prueba del criterio 5 pulsaba esos botones con la subpestaña oculta, y
  ahora hace clic en la subpestaña antes.
- Criterio 9: prueba estructural de que lo leído de una imagen solo sale al confirmar, y la
  guía resume la exactitud medida de DL-11.

**Optimización.** «Muéstrame por qué» de una equivalencia enumera las filas con un oráculo
independiente que evaluaba puerta a puerta **fila a fila**. Ahora `evaluar_plano_columnas`
evalúa todas las filas a la vez: cada red es un entero cuyo bit *i* es la fila *i*. Las
reglas por puerta, el forzado de fallos y los errores (bucle, tipo desconocido) son los
mismos; el recorrido es iterativo, sin límite de recursión.
- Con el circuito de 5 000 elementos y 12 entradas, la llamada pasa de **38,7 s a 1,5 s**
  (medido aquí, una vez cada una).
- Prueba diferencial: 40 circuitos al azar, con los siete tipos de puerta, constantes,
  aridades de 2 a 4 y fallos forzados, contra el evaluador fila a fila.

**Criterio 8 sin git.** `tests/f8q_manifiesto.json` guarda el SHA-256 de los 8 ficheros del
paquete en `0cf3554`, con la normalización de `f8q_intacto.py` (CRLF→LF y prefijo
renombrado). `cambios_por_manifiesto` lo compara sin git, donde esté el paquete.
`test_dl13_f8q_manifiesto.py` incluye:
- la comparación sin git;
- el contraste del manifiesto con el commit, cuando está; no puede regenerarse desde el
  árbol actual para que pase;
- contraejemplos: un byte cambiado, un fichero de más y uno de menos se notan; un CRLF, no.

Las tres pruebas E0 y F8-Q que usan git siguen omitiéndose en un clon superficial. Con el
commit disponible (`git fetch --unshallow`), pasan: 810 passed.

**Coma decimal en las calculadoras.** `DigitalCalcView.UN_NUMERO` enumera los 19 campos de un
número (valor IEEE 754, coma fija, tiempos y frecuencias con unidad pegada…); en ellos se
aplica `regional.entrada`. Prueba: la lista nombra campos que existen; con coma y con punto
dan el mismo resultado en 5 calculadoras; un campo de lista no se toca.

**Prueba intermitente del corte 6.** Cuatro pasadas del mismo conjunto con `-rfE`. Falló una
vez `test_r4_desplazar_a_zoom_1`: 29,6 fps frente a ≥ 30, bajo `-n 4`. Las otras tres pasadas:
866 passed. La medida era una sola tanda de 60 imágenes. Ahora es la mejor de 3 tandas, como
`_mejor` en las demás medidas de tiempo, porque la carga de otros procesos solo resta. **El
umbral no cambia.**

### 3.11 Corte 11: las frases sueltas de las vistas, al catálogo

El trinquete del corte 9 contaba **144** constantes con forma de frase en las vistas que no
estaban en el catálogo: trozos de textos armados con `+` o f-strings fuera de las llamadas de
interfaz. Un guion (`migrar7.py`, fuera del repositorio) llevó 109 al catálogo como plantillas
con campos (`TX.t("clave", campo=…)`), en 13 ficheros de vistas. El resto se revisó a mano:

- tres textos armados del analizador y de la onda («Disparó en t = … s», «Canal … transición
  #…») pasan a plantillas enteras (`captura.disparo_t_s_transicion`, `captura.canal_transicion`,
  `onda.t_s_transicion`); el guion había confundido el «#» con un comentario;
- tres cadenas con forma de frase **no** son texto de la interfaz y vuelven a su sitio: el
  contenido inicial de dos campos que el motor lee como datos (`inv=3 g1=2` y la secuencia
  `push`/`pop`) y un trozo de marcado del SVG exportado (` data-tipo=`). La prueba las enumera
  en `FRASES_QUE_SON_DATOS`, con su motivo;
- los prefijos de código de error (`INVALID_INPUT:`, `TRACE_LIMIT:`) se quedan en el código,
  fuera del catálogo: son códigos que otras partes leen, no texto que se traduzca;
- las constantes de módulo que se muestran con `TX.tr` (veredictos y filtro) llevan su clave
  en `_MODULO`, para que la prueba de «toda clave se usa» las cuente.

Resultado: catálogo de 834 a **949 claves**; trinquete `FRASES_RESTANTES` de 144 a **0**.

**Evidencia:** `test_dl13_textos_regional.py`, **44 passed**. Incluye la página entera
construida con el idioma de prueba (ningún texto de las vistas se queda fijo), «toda clave se
usa», «ninguna clave usada falta» y el trinquete en 0.

**Lo que no cubre:**
- la búsqueda de frases es la expresión regular del corte 9 (una palabra de 3 letras y un
  espacio); un texto visible sin esa forma (una palabra suelta) no lo detecta;
- los textos del dominio (los 106 fijos) siguen fuera del catálogo (corte 13: los nombres de
  los registros entran; los mensajes no, §3.13);
- no hay inglés ni otro idioma real (el inglés, en el corte 23, §3.23).

### 3.12 Corte 12: cota lagrangiana sobre la clave entera para QM

El corte 4 probó una relajación lagrangiana y la retiró: con la función de 10 variables
de R2, la cota de la raíz (941,8) quedaba a un literal del óptimo, pero la búsqueda tardaba
71,7 s sin certificar. Al medirlo de nuevo se vio por qué no podaba: la cota acotaba solo
los **literales**. Con muchas coberturas empatadas en literales, la clave (literales,
términos) solo se podía podar por la segunda componente, y su cota (columnas sin filas en
común) es débil. Cambios en `_cobertura_minima` (solo con los criterios `literales` y
`terminos`; los otros tres siguen como en el corte 3):

- **peso lexicográfico entero**: cada fila pesa W·primera + segunda, con W mayor que
  cualquier incremento posible de la segunda (el número de filas, o la suma de literales).
  Así ordena igual que la clave, y una sola cota acota la clave entera;
- **subgradiente** en la raíz: 2 000 iteraciones, paso inicial 2, que se reduce a la mitad
  tras 50 sin mejora (la raíz pasa de 937,6 a 941,9; la programación lineal da 942). En cada
  nodo, 60 iteraciones desde los multiplicadores del padre;
- **fijación por coste reducido en los dos sentidos**: se prohíbe una fila si con ella la cota
  supera la mejor clave, y se **impone** si sin ella la supera. Siempre con «>», así que los
  empates se conservan;
- **heurística primal** (filas de coste reducido negativo, más la más barata por columna,
  quitando las que sobran) en la raíz y cada 64 nodos. Solo propone coberturas; se valoran
  con la clave exacta;
- los hijos se recorren de menor a mayor coste reducido;
- todo en **enteros**: los multiplicadores van en unidades de 1/65 536 (`LAG_ESCALA`) y el
  paso del subgradiente se trunca. Cualquier u ≥ 0 da una cota válida, así que truncar no
  la invalida. La cota y su redondeo hacia arriba al entero son exactos, sin coma flotante
  (el paquete digital la prohíbe: `test_dl0_boolean.py::test_paquete_digital_puro_y_sin_float`.
  La primera versión usaba `float` y la suite completa lo detectó);
- **tope propio** de nodos, `MAX_NODOS_LAG = 40 000` (cada nodo cuesta ~0,5–1 ms frente a
  ~20 µs). Con el tope de 600 000, una función sin certificar tardaba 447 s; ahora ~31 s.
  Pasado el tope, falla cerrado igual que antes (cobertura voraz verificada, sello «no
  certificada»);
- la cancelación y el avance se consultan cada **128** nodos (antes 2 000): con nodos más
  caros, 2 000 serían ~2 s sin responder.

**Resultados medidos** (con la suite completa corriendo a la vez en la misma máquina de
4 núcleos: los tiempos son peores que en una máquina libre):

| 10 variables, semilla | Antes (corte 3) | Corte 12 | Mínimo (literales, términos) | Programación lineal entera |
|---|---|---|---|---|
| 10 | 14,9 s, sin certificar | **19,5 s, certificada** (21 632 nodos) | (1152, 140) | (1152, 140) |
| 11 | 20,1 s, sin certificar | **19,9 s, certificada** (19 072 nodos) | (1142, 140) | (1142, 140) |
| 12 | 5,8 s, sin certificar | **1,6 s, certificada** | (1119, 139) | (1119, 139) |
| 13 | 13,0 s, sin certificar | **1,8 s, certificada** | (1244, 151) | (1244, 151) |
| 14 | 23,2 s, sin certificar | 30,9 s, sin certificar (tope) | — | (1199, 148) |
| 15 | 14,8 s, sin certificar | **2,4 s, certificada** | (1229, 149) | (1229, 149) |
| 16 | 15,0 s, sin certificar | 31,1 s, sin certificar (tope) | — | no calculado |
| 17 | 26,2 s, sin certificar | **2,6 s, certificada** | (1163, 143) | (1163, 143) |

En las 6 certificadas, la lista de soluciones mínimas se recorta a 64 (hay más empates; el
sello lo dice). 8 variables, las 30 funciones de R2: mediana 0,16 s, máximo 0,39 s (antes
2,55 s), el mismo mínimo de literales en las 30.

**Diferencial frente al corte 3** (400 funciones al azar de 4 a 8 variables, los cinco
criterios, SOP y POS, NOT gratis o no; guion `qmdiff.py`, fuera del repositorio):
- 355 resultados idénticos (soluciones, certificado y «todas»);
- 40 con la lista recortada a 64 en las dos versiones, con el mismo mínimo y otro
  subconjunto de los empates;
- 5 que el corte 3 no certificaba y ahora sí (cuatro con el criterio de términos, una con el
  de literales). Las 5 coinciden con un ILP de HiGHS con el peso de su criterio;
- ninguna otra diferencia.

**Pruebas nuevas o cambiadas:**
- `test_dl13_qm_poda.py`: 10 variables frente a programación lineal entera (semillas 12
  y 13); criterio de términos frente a un ILP con peso «términos primero» (6 funciones de 8
  variables, SOP y POS). `_minimo_ilp` acepta ese peso.
- `test_cancelar_y_progreso` y `test_cancelar_quine_mccluskey_por_el_control_comun` usaban
  funciones de 8 variables que ahora acaban antes del segundo aviso. Pasan a una que necesita
  más nodos (8 variables, semilla 1026, ~900 nodos; y la de 10 variables de R2, cancelada en
  menos de 15 s).
- R2 con 8 variables deja de ser xfail. R2 con 10 variables sigue en xfail estricto, con el
  motivo nuevo.

### 3.13 Corte 13: nombres de los registros al catálogo; coma decimal en listas

**Textos.** Los 106 textos fijos del corte 11 venían de registros del dominio y de la
aplicación que las vistas muestran tal cual: objetivos, formas, criterios, síntesis,
realizaciones, métodos, modelos de retardo y de carrera, niveles de explicación
(`application/digital_lab.py`), tipos de imagen, nombres de las leyes, grupos, títulos,
ayudas, etiquetas y opciones de las 41 calculadoras, demos del analizador, plantillas de FSM,
galería del editor y tipos de ejercicio. Ahora:
- los 268 nombres que no estaban ya en el catálogo van en un bloque `_DOMINIO` de
  `ui/textos_digital.py` (claves `dominio.<grupo>.<nombre>`); los registros no cambian;
- cada vista los traduce **al mostrarlos** con `TX.tr`, que falla con `KeyError` si un nombre
  no está en el catálogo. Las listas guardan la clave como dato (`addItem(texto, clave)`), así
  que ninguna lógica depende del texto. Un cambio necesario: «Secuencial» cargaba la plantilla
  por `currentText()`; ahora por `currentData()`;
- las leyes se muestran como «nombre traducido: enunciado» (`digital_lab.leyes_por_partes`);
  el enunciado es notación (sin minúsculas) y no se traduce;
- las opciones del formato IEEE (`half`, `single`, …) son identificadores en un selector
  editable y se dejan tal cual;
- los nombres de los conceptos (`domain/digital/conceptos.py`) **no** van: se guardan en la base
  académica como datos y ninguna vista digital los muestra.
- los circuitos que el usuario dibuja aparecen en la lista de demos del analizador como
  «Mi diseño: nombre»; su nombre no se traduce y el resto sale de una plantilla
  (`captura.mi_diseno`). Defecto encontrado al pasar las pruebas: `TX.tr` fallaba con ellos
  (`test_digital_editor.py::test_panel_lists_and_captures_a_drawn_circuit`); arreglado.

Resultado: catálogo de 949 a **1 219 claves**; textos fijos al abrir la página de **106 a 4**.
Los 4 están enumerados en la prueba con su motivo (`COMPARTIDOS` y `MENSAJES`); un número con
su sufijo traducido («600[ ms/evento]») cuenta como traducido.

**Coma decimal en listas.** En una región con coma decimal, la coma de una lista es ambigua.
Reglas elegidas para no cambiar el sentido de lo que ya se escribía:
- pares `NOMBRE=valor` (`regional.entrada_pares`): es decimal la coma de un número que va justo
  tras «=», «/» o «@» y al que sigue un separador o el final. «AND=2,5 OR=3» → «AND=2.5 OR=3»;
  «and1=2, not1=3» y «and1=2,not1=3» no cambian. Antes, «AND=2,5» era un error, así que ninguna
  entrada válida cambia de sentido;
- listas de números (`regional.entrada_lista`): la coma solo es decimal si la lista se separa
  con «;». «9,9; 30,5» → «9.9 30.5»; «1,2» se sigue leyendo como la lista 1 y 2.

Campos que ahora aceptan la coma:
- de pares: retardos por puerta de «Comprobar», retardos del maestro-esclavo, fases, entradas
  y salidas externas y metaestabilidad del lienzo de «Secuencial», y tiempos, t_cd y t_subida
  por tipo de la calculadora de camino crítico;
- de lista con «;»: cambios del dato del sincronizador (dos botones);
- de un número que faltaban: retardo, tcd y «hasta» de «Comprobar» (simular y «por qué») y de
  «Paso a paso»; retardo e incertidumbre del lienzo de «Secuencial»; «salidas estables» de la
  calculadora de camino crítico.

**Números dentro de textos del dominio: no se cambian.** Los resultados mezclan notaciones: en
«Conversor de bases», «0.0(0011)» es una fracción **binaria**; hay patrones IEEE, versiones y
bits. Reescribir con la coma cualquier «d.d» de un texto los corrompería. Hacerlo bien pide que
el dominio entregue los números como datos aparte del texto. Queda como hueco.

**Evidencia** (`test_dl13_textos_regional.py`, **64 passed**; los 45 ficheros de pruebas que
usan las vistas, el catálogo o `regional`: 2 000 passed, 68 skipped, 1 xfailed y el fallo de
«Mi diseño», que tras arreglarlo pasa):
- todo nombre de los registros (292, 291 distintos, recogidos de los propios registros) está en el catálogo;
  «toda clave se usa» cuenta las de `_DOMINIO` solo si su texto sigue en un registro;
- la página entera con el idioma de prueba: solo quedan fijos los 4 enumerados;
- 10 casos de `entrada_pares` y 5 de `entrada_lista`, con región española y con punto decimal;
- el sincronizador da lo mismo con «9,9; 30,5» que con «9.9, 30.5»;
- «Comprobar» y «Paso a paso» pasan al motor «1,5», «0,5», «20,25» y «and1=2,5, not1=1,5/2» con
  punto (se captura lo que llega al servicio);
- la calculadora de camino crítico da el mismo resultado con «AND=2,5 OR=1,5 XOR=3» que con
  punto, sobre el sumador completo de la galería.

**Lo que no cubre:**
- la prueba de página entera mira lo visible al abrir; los nombres que solo aparecen tras una
  acción se cubren por la prueba de registros (están en el catálogo y la vista llama a `TX.tr`),
  no se ven en ejecución uno a uno;
- los mensajes, pasos y resultados del dominio siguen fuera del catálogo y con punto decimal;
- la regla de pares no distingue «a=1,2» (decimal) de una lista mal separada; se elige decimal;
- no se ha probado con un idioma real ni con usuarios.

### 3.14 Corte 14: entradas hostiles, privacidad y fuentes

Tres puntos de la tabla 1 que ningún corte había revisado.

**Entradas hostiles.** Un banco de textos hostiles contra cada entrada que lee datos de fuera:
diseño (abrir archivo), BLIF, PLA, CSV, traza del analizador, marca de imagen, diagrama de
estados, traza y circuito de 5 valores. Los textos: vacío, NUL, 200 000 «[» anidados, 50 000
objetos anidados, 5 millones de caracteres, Latin-1, número enorme, tipos cambiados y una
lista en lugar de un objeto. Además, imágenes: PNG que dice 100 000 × 100 000, PNG «bomba» de
14 000 × 14 000 (200 MB de ceros en 190 kB), JPEG que dice 60 000 × 60 000, basura, PNG
truncado y un SVG con entidad externa. La regla: o devuelve algo o da un error de la app
(`AcademicCoreError`), y en menos de 5 s.

Defectos encontrados y arreglados:
1. **JSON profundo**: `json.loads` es recursivo y lanza `RecursionError`, que no es
   `ValueError` y se escapaba de los `except`. Pasaba al abrir un diseño, un ejercicio, un
   contenido de proyecto o al pegar del portapapeles. Ahora todo JSON que llega de fuera pasa
   por `domain/digital/json_seguro.cargar`: mide la profundidad sin recursión (máx. 200) y el
   tamaño (máx. 20 millones de caracteres) **antes** de decodificar, y rechaza con
   `JSONDecodeError`. Una prueba inventaría los `json.loads` que quedan: solo los de textos
   que escribió la propia app (historial, deshacer, la base de datos y dos copias internas).
2. **PNG con cabecera gigante**: OpenCV lanzaba `cv2.error`. Ahora la cabecera del PNG se lee
   antes de decodificar, OpenCV recibe el mismo límite de píxeles
   (`OPENCV_IO_MAX_IMAGE_PIXELS`, si aún no estaba importado) y su error pasa a ser uno de la
   app. Antes, la «bomba» se decodificaba entera (196 MB) antes de rechazarse.
3. **Traza de 5 valores que es una lista**: `AttributeError` (no tiene `.get`); ahora es una
   traza no válida.

**Privacidad.** Ningún fichero del código digital (dominio, aplicación, vistas, catálogo, región,
visión) importa un módulo de red. En ejecución: se construye la página, se recorren las
pestañas y se ejecutan una calculadora y una captura con las conexiones prohibidas: ninguna
conexión. El único proceso que se lanza al abrir la página es `tesseract --list-langs`, la
consulta local de «Desde imagen» para decir si el OCR está instalado. Los oráculos externos y
el OCR no se llaman desde ningún constructor de vista: solo desde botones. Fuera de DL-13: la
ventana principal comprueba al arrancar el servicio de Stirling PDF en `127.0.0.1:8080`
(común a la app, solo la propia máquina).

**Fuentes.** Las vistas digitales no fijan tamaños de letra, salvo dos casos enumerados:
- los rótulos del lienzo, que siguen al zoom;
- los de la onda, un punto menos que la letra actual.

Con la letra del tema a 28 px, más de 400 controles de la página la siguen. Los que no son
componentes comunes con tamaño propio en `ui/theme.py`: títulos de página y tarjeta, etiquetas
de clave y «píldoras». La app no tiene un ajuste de tamaño de letra; cambiarlo sería tocar el
tema común, fuera del alcance de DL-13.

**Evidencia:** `test_dl13_privacidad_entradas.py`, **97 passed**.

**Lo que no cubre:**
- las entradas de la lista y los casos del banco; no es un fuzzing exhaustivo ni prueba la
  ausencia de otros fallos;
- los límites de memoria se miden por tamaño y píxeles, no por la memoria real del proceso;
- la prueba de red espía `socket` en este proceso: no ve hilos de bibliotecas nativas ni
  conexiones abiertas antes de la prueba, y recorre solo los flujos nombrados;
- el escalado del sistema (`QT_SCALE_FACTOR`, DPI) no se ha probado; ni un usuario con baja
  visión.

### 3.15 Corte 15: la barra de «Desde imagen», en porcentaje

R5 pedía una barra de progreso; la pestaña tenía una de actividad (sin porcentaje). Ahora:
- la `Cancelacion` que ya compartían la vista y el hilo lleva también el avance (0–100, solo
  sube). El hilo marca fases con `tramo(desde, hasta)`: carga y marca incrustada 0–10, OCR
  de celdas, rótulos y relecturas, interpretación 95–100;
- los bucles de OCR avanzan con `parte(hecho, total)`: celdas por filas, rótulos por grupo,
  tablas de texto por franja, relecturas del mapa por fila;
- una sola llamada a Tesseract no se puede trocear: mientras dura, `estimar` avanza por el
  tiempo transcurrido sin pasar del 90 % del paso en curso. Es una **estimación**;
- la vista consulta el avance cada 100 ms y lo pone en la barra (`QProgressBar` de 0 a 100).

Medido en las dos imágenes de R5, con el avance muestreado cada 5 ms mientras lee el hilo:
- tabla: 0, 15, 16, 17, 23, 32, 41, 50, 59, 68, 77, 86, 100 (antes de marcar las relecturas
  por filas se quedaba en 15–18 y saltaba a 100: el tiempo estaba en 37 relecturas de celdas,
  no en el OCR inicial);
- Karnaugh: 0, 10, 16, 22, 28, 35, 38 … 66, 70, 100. El último tramo (70 a 100: esquina y
  relecturas) aún salta.

**Evidencia** (`test_dl13_rendimiento.py`): `test_r5_avance_por_fases_de_la_cancelacion` (tramos,
monotonía, tope de la estimación) y `test_r5_la_barra_avanza_durante_la_lectura` (sube sin
bajar, al menos 3 valores intermedios, termina en 100), 3 passed con R5; DL-11 y DL-13
juntos: 593 passed, 37 skipped, 1 xfailed.

**Lo que no cubre:** el porcentaje no mide el trabajo real (las fases tienen pesos fijos y las
relecturas no se conocen de antemano); solo se ha medido en dos imágenes sintéticas.

### 3.16 Corte 16: la descripción textual del circuito, al catálogo

La descripción para lectores de pantalla (`domain/digital/descripcion.py`, corte 6) armaba
sus frases con f-strings en español; con otro idioma, el lector seguiría leyéndolas en
español. Ahora:
- el dominio define sus 70 plantillas en un diccionario `TEXTOS` (español) y cada función
  (`describir`, `resumen`, `nombre`, `nombre_salida`, `nombres_entradas`, `texto_valor`)
  acepta otro juego con las mismas claves. El dominio sigue sin depender de la interfaz;
- el catálogo incorpora esas claves como `descripcion.<clave>`, y
  `TX.textos_descripcion()` da las del idioma en uso. El editor las pasa al construir la
  descripción y el resumen que el lienzo da como descripción accesible;
- de paso: «quién» de cada salida se sacaba **cortando el texto** ya armado
  (`split("» ", 1)`); ahora sale de una función propia, sin depender de la forma de la frase;
- lo mismo con las tres cabeceras del diagnóstico de un diagrama de estados
  (`digital_seq.TEXTOS_DIAGNOSTICO`, en el catálogo como `diagnostico_fsm.*`). Los mensajes
  concretos de `fsm.diagnosticar` siguen fuera.

Resultado: catálogo de 1 219 a **1 292 claves**; textos fijos al abrir la página con otro
idioma de 4 a **2** («Estado» y «Más acciones», de componentes comunes).

**Evidencia:** las 17 pruebas de `test_dl13_descripcion_valores.py` pasan sin cambios (el texto
español es idéntico); `test_la_descripcion_del_circuito_sale_del_catalogo` comprueba que el
catálogo da las mismas plantillas que el dominio y que, con el idioma de prueba, cada línea y
el resumen cambian (también «Circuito vacío.» y los valores «X, desconocido»). Con
`test_dl13_textos_regional.py`, `test_dl8b_secuencial.py` y la guía: 278 passed.

**Lo que no cubre:** los números de la descripción (anchuras, cuentas) van sin separador
regional; los nombres de los elementos y de los pines (`AND`, `D`, `CLK`) no se traducen; los
mensajes del diagnóstico, del resto del dominio y los pasos de las explicaciones siguen fuera.

### 3.18 Corte 18: mensajes del dominio con los números aparte (calculadoras)

**El problema** (§3.13): los textos del dominio llegan armados, en español y con el punto
decimal; reescribir la coma en un texto ya hecho corrompería la notación («0.0(0011)» es una
fracción binaria). Hace falta que el dominio entregue la plantilla y los números por separado.

**Diseño** (`domain/digital/mensajes.py`):
- un `Mensaje` es una subclase de `str` con el texto español de siempre: se guarda, se compara y
  se copia igual, así que ningún resultado, fichero ni prueba cambia. Además guarda `clave` y
  `campos`; `pickle` y `copy` los conservan;
- campos numéricos: `int`, `Decimal` o `Fraction` con desarrollo decimal finito; en el texto
  español van con punto y exactos. Lo demás (cifras en otra base, patrones, fracciones «a/b»)
  va como texto y no se toca. Un campo puede ser otro `Mensaje`;
- cada módulo registra sus plantillas (`TEXTOS` + `registrar`); una clave repetida con otro texto
  es un error. El catálogo (`ui/textos_digital.py`) las lleva como `mensaje.<clave>`;
- `TX.mensaje(x)` muestra un `Mensaje` con la plantilla del idioma en uso y los números con
  `regional.numero`; un texto que no es `Mensaje` se devuelve igual.

Límite declarado: cualquier operación de `str` (`+`, `join`, `strip`) devuelve un `str` sin
plantilla, que se muestra en español y con punto. Por eso los textos se dejan sin componer y
un valor compuesto se arma con plantillas anidadas («a; b; c» de «Tamaños»).

**Migrado:** sellos de todas las calculadoras; títulos, pasos, avisos, métodos y resultados de
IEEE 754 (decodificar, codificar, operar), conversor y aritmética de bases, tamaños, memoria,
dimensionado, reloj, frecuencia máxima y ancho de banda: 121 plantillas. La pestaña de
calculadoras muestra valor, sello, avisos, pasos y la entrada del historial con `TX.mensaje`.
«Copiar» y «Copiar historial» copian lo mismo que se ve (idioma y región); con el español y el
punto decimal, exactamente el `Resultado.texto()` de antes (`test_copiar_copia_lo_que_se_ve`).
Los ficheros guardados siguen con el punto.

**No migrado:** las demás calculadoras (enteros, códigos, líneas, multiplicación, coma fija,
lógica, costes y retardos), los mensajes de error y el resto del dominio y de la aplicación
digitales: **1 918** textos armados sin plantilla (f-strings y literales con palabras, sin
docstrings), contados por `test_inventario_de_textos_del_dominio`, que solo deja bajar la cifra.
En la coma fija los valores se escriben como fracciones («3/8»), que no dependen de la región.

**Evidencia** (`tests/test_dl13_mensajes.py`, **24 passed**):
- un `Mensaje` es el texto de siempre; `pickle`/`copy` conservan clave y campos; componerlo da
  `str` (comprobado, es el límite declarado);
- qué campo es número (10 casos, incluidos `bool`, «1/3» y notación) y su texto exacto;
- la expansión decimal de `mensajes` frente a la de `ieee754.decimal_exacto` (dos caminos) en 4
  patrones extremos; 1 000 números al azar con la región española: quitar los separadores
  devuelve el valor exacto;
- catálogo = plantillas registradas (importando todo el paquete digital); toda plantilla se usa;
- 23 cálculos de las calculadoras migradas: título, valor (si tiene palabras), sello, pasos y
  avisos son `Mensaje` y en español el catálogo da el mismo texto que el dominio (más de 100
  textos); con el idioma de prueba todos cambian;
- con la región española: «0,100000001490116119384765625», «5,5», «4,166666… ns»,
  «17,06624 Gbit/s», «65.536»; la notación («0.0(0011)», «1/10», «13421773/8388608») no cambia;
- la pestaña de calculadoras, con región española e idioma de prueba, muestra valor, sello y
  pasos desde el catálogo.

Las baterías afectadas (DL-6, DL-7, DL-10 informes, DL-12, textos y región, criterios, flujo e
idioma): **851 passed**.

### 3.25 Corte 25: QM de 10 variables con un solver entero opcional, y Karnaugh en un hilo

**Decisión del usuario (2026-12-11):** usar `scipy` como opcional para certificar QM.
- No se declara como extra en `pyproject.toml`: la regla D10 del proyecto
  (`test_circuits_ci16_dependencias.py`, del Lab de circuitos) prohíbe `numpy`/`scipy` entre las
  dependencias de la aplicación, también las opcionales. No se ha cambiado.
- La aplicación usa `scipy` **si está instalado** (`pip install scipy`), con importación
  perezosa dentro de la función; todo `src` sigue importándose sin él (lo comprueba la misma
  prueba D10).

**Por qué hacía falta.** Medido con HiGHS (`scratchpad/lp14.py`, fuera del repositorio): la relajación
lineal de la función 14 vale 1192,5 literales y su mínimo entero, 1199. Ninguna cota
lagrangiana (que como mucho llega a la relajación lineal) cierra ese hueco de 6,5 literales,
así que la ramificación y poda propia no la certificaba ni con 400 000 nodos (§3.17).

**Cambio en `domain/digital/boolean/qm.py`.** Solo con los criterios de literales y de
términos, y solo cuando Petrick no basta:
1. `_cobertura_highs` resuelve el núcleo cíclico por programación lineal entera (HiGHS,
   `scipy.optimize.milp`). Usa los mismos pesos enteros que la cota lagrangiana, con
   `mip_rel_gap = 0` y 10 s como máximo.
2. Falla cerrado: devuelve `None` si no hay `scipy`, si el estado no es «óptimo», si el hueco
   no es 0, si la cota dual no demuestra el valor entero (pesos enteros: hace falta cota dual
   > valor − 1), o si la solución no cubre todas las columnas. Además el motor verifica la
   cobertura (`_verificar`).
3. Esa cobertura es la cota de partida de la ramificación y poda propia, con un tope de
   `MAX_NODOS_CON_HIGHS` = 3 000 nodos (nunca más que el tope normal). Si la poda termina,
   el certificado es **propio** y se listan los empates, como siempre.
4. Si no termina, el mínimo queda certificado por HiGHS: `certificado_por = "highs"`, una
   solución y `todas_las_soluciones` falso. El sello lo dice: «demostrada con programación
   lineal entera, HiGHS; se lista una solución y puede haber más».
5. Sin `scipy`, o si HiGHS no demuestra el óptimo, todo es como en el corte 17.

**Resultados** (8 funciones de 10 variables de §3.17, una medida, contenedor de desarrollo):

| Semilla | Corte 17 | Corte 25 con `scipy` | Certifica |
|---|---|---|---|
| 10 | 2,1 s | 1,6 s | propio (64 soluciones) |
| 11 | 1,1 s | 1,2 s | propio |
| 12 | 1,3 s | 1,2 s | propio |
| 13 | 1,4 s | 1,3 s | propio |
| 14 | 6,6 s, **sin certificar** | **1,2 s** | HiGHS (1199, 148) |
| 15 | 1,1 s | 1,1 s | propio |
| 16 | 17,4 s | **4,1 s** | HiGHS (1163, 144) |
| 17 | 2,1 s | 1,2 s | propio |

**Evidencia** (`tests/test_dl13_qm_highs.py`, 20 pruebas):
- las 8 funciones, certificadas y con el mínimo de la tabla de §3.17; la 14 y la 16 por HiGHS,
  las demás por el motor, con 64 soluciones;
- `test_r2_diez_variables_menos_de_10_s`: las 8 en menos de 10 s (en un proceso aparte);
- **independiente de HiGHS para la 14**: la ramificación y poda del motor, con la cobertura de
  HiGHS como cota y su tope normal de 40 000 nodos, termina la búsqueda (unos 4 s). Es decir,
  el motor demuestra por sí mismo que no hay cobertura más barata. Para la 16 no hay prueba
  independiente en la batería: la poda propia la certificaba en el corte 17 (17,4 s) con el
  mismo mínimo, y el oráculo de `test_dl13_qm_poda` también es HiGHS;
- con y sin HiGHS, mismas soluciones donde la poda propia ya certificaba (semillas 10 y 12);
- sin `scipy` (bloqueado en `sys.modules`), la 14 vuelve a quedar sin certificar;
- falla cerrado con un `milp` falso: estado no óptimo, hueco, cota dual baja, cobertura vacía o
  sin solución. En cada caso, sin certificado. Mutaciones a mano: sin la comprobación de la
  cota dual, o sin la de cobertura, falla su caso;
- con un tope propio de 1 nodo, certifica HiGHS sin que la poda pase de ese tope;
- solo con criterios aditivos (con «puertas» no se llama).

Diferencial fuera del repositorio (`scratchpad/dif_highs.py`): 300 funciones de 5 a 8 variables,
literales y términos, SOP y POS, con Petrick forzado a la poda. Con HiGHS nunca se pierde un
certificado y el mínimo es el mismo; en las 211 en que las dos versiones dan todas las
soluciones, son las mismas.

Dos pruebas que comprobaban que superar el tope deja sin certificado
(`test_dl2_karnaugh_qm.py::test_petrick_con_tope_falla_cerrado` y
`test_dl13_qm_poda.py::test_tope_de_nodos_falla_cerrado`) quitan ahora el solver opcional: con
él, HiGHS certifica, que es el comportamiento nuevo.

**«Resolver» y «Revisar mis grupos» en un hilo** (`ui/digital_karnaugh_view.py`). La guía ya
decía que «Resolver» iba en segundo plano, pero no era así. Ahora los dos usan el mismo
`_lanzar` que síntesis, multisalida y realizaciones:
- si el cálculo termina en 300 ms, se pinta antes de volver;
- si no, la ventana sigue respondiendo con «Calculando…», el avance y un botón «Cancelar»
  (nombres accesibles «Cancelar la resolución del mapa» y «Cancelar la revisión de tus
  grupos»);
- solo hay un cálculo a la vez: los cinco botones se desactivan mientras tanto.

Medido (fuera del repositorio, `scratchpad/k6.py`): 150 funciones de 6 variables con los 5
criterios y las dos formas (1 500 resoluciones); la más lenta tarda 0,3 s. El hilo cubre
casos peores que no se han encontrado.

Pruebas, en `test_dl13_cancelar.py`, 5 nuevas:
- rápido, se pinta antes de volver;
- un error va al estado o al veredicto;
- lento, no bloquea y se cancela, con «Resolver» y con «Revisar» (con un cálculo falso que
  consulta el control);
- los nombres accesibles.

**Lo que no cubre.**
- Cuando certifica HiGHS, el mínimo depende de que HiGHS sea correcto (coma flotante con
  tolerancias). Se comprueba la cobertura y la coherencia de su cota dual, pero no se
  re-demuestra el óptimo, salvo en la función 14.
- Sin `scipy` no cambia nada: la 14 sigue sin certificar y la 16 tarda 17 s.
- Los criterios de puertas, entradas y ponderado no usan HiGHS.
- No hay garantía de tiempo para cualquier función de 10 o más variables; HiGHS tiene un
  máximo de 10 s.
- La CI digital instala `scipy` (oráculos de pruebas), así que allí se ejercita el camino con
  HiGHS. El camino sin `scipy` se prueba bloqueando el módulo.

**Defecto encontrado en la batería completa.** La primera versión dejaba literales `float`
en `qm.py`, y la prueba de pureza del dominio (`test_dl0_boolean.py::
test_paquete_digital_puro_y_sin_float`) fallaba. Ahora la respuesta de HiGHS se lee con
`Fraction` (brecha exactamente 0, tolerancia `1/10**6` en la cota dual). Después:
`test_dl0_boolean`, `test_dl13_qm_highs`, `test_dl13_qm_poda` y `test_dl2_karnaugh_qm`,
349 pasan.

**Esquemas desde imagen.** El otro alcance elegido en este corte es el corte 5 de DL-11
(`DIGITAL_DL11_MATRIX.md` §1.4, §1.5 y §3.3).

### 3.24 Corte 24: lo que el corte 23 dejó sin demostrar del inglés

Repaso, punto por punto, de la lista «Lo que no cubre» de §3.23.

**1. Calidad del inglés.** Sigue sin revisión de un hablante nativo ni de un profesor (no se
puede hacer aquí). Lo que se añade son comprobaciones mecánicas sobre **todo** el catálogo, no
una muestra (`test_dl13_glosario_en.py`, 5 pruebas):
- *Glosario:* 52 términos técnicos (biestable, minitérmino, acarreo, indiferente, flanco,
  tabla de verdad, complemento a 2, coma fija…) con su traducción fijada. Toda entrada
  española que use uno, fuera de citas, código y campos, debe llevar la traducción en
  inglés. Hay 8 excepciones, listadas una a una con su motivo. Son «acarreo de salida/entrada»
  → carry out/in, las palabras clave `entradas:`/`salidas:` del formato de red, «Coma fija y
  flotante» y «captura de unos» → ones catching. La prueba falla si aparece una nueva o si
  sobra una. Tiene control (cada término se usa en el catálogo) y una mutación (una
  traducción que pierde «flanco» se detecta). Al revisarlo se mejoró una entrada:
  «Truth-table checks limited» → «Limited truth-table checks».
- *Forma:* mismo número de citas «…» y de llaves en las dos lenguas, salvo
  `mensaje.fpl.e.tipo`. Ahí el inglés cita «tipo» porque es sintaxis española dentro de una
  frase inglesa.
- Revisadas a mano, sin dejarlas como prueba, dos cosas:
  - las 24 entradas que citan el nombre de un mando: coinciden con la traducción de ese
    mando;
  - las entradas con la mayor y la menor razón de longitud inglés/español: todas correctas.

**2. El detector era una lista finita.** Ahora hay además un **oráculo independiente**: las
frecuencias de uso de `wordfreq` 3.1.1 en español y en inglés.
- `tools/dl13_vocabulario_es.py` clasifica cada palabra del catálogo español: 1 679 españolas
  y 613 neutras (siglas, inglés técnico, notación). Lo guarda en
  `tests/fixtures/dl13_vocabulario_es.json`; las pruebas leen el JSON y no necesitan
  `wordfreq`.
- Regla: es española si su zipf en español es ≥ 1,5, su zipf en inglés < 2,5 y el español
  supera al inglés en más de 1; o si lleva tilde o ñ con zipf en inglés < 2,5. Se excluyen la
  sintaxis de §3.23 y 6 palabras de inglés técnico (Booth, Gray, Mealy, Moore, subnormal, tcq).
- `test_dl13_vocabulario_es.py` (4 pruebas):
  - toda palabra del catálogo está clasificada (si se añade una, hay que regenerar);
  - el tokenizador separa código y palabras;
  - ninguna entrada inglesa tiene una palabra del vocabulario español;
  - control: el mismo detector marca más del 80 % de las entradas españolas.
- `restos()` de `test_dl13_idioma_en.py` usa ahora la lista de siempre más este vocabulario.
  Con él pasan el catálogo, más de 25 000 líneas de salidas y la página entera.
- Para que la auditoría de salidas pasara con el detector nuevo se añadieron dos cosas:
  - los campos internos que no se muestran (`gravedad`, `criterio`, `id`, `familia`; se
    comprobó que la vista muestra símbolo, etiqueta del combo o nada);
  - una lista de código que no se traduce: firmas de parámetros MSI, nombres de plantilla del
    generador, nombres de circuitos con guiones y la propiedad `flanco` en un aviso.

**3. Las 580 plantillas que la batería no instancia.** `test_dl13_todas_las_plantillas.py` (5
pruebas) renderiza las **2 795** plantillas en español y en inglés, con campos sintéticos (un
número `Decimal("1234.5")` y un texto). Cada salida debe:
- ser igual a la plantilla formateada con `numero()`;
- no dejar llaves sueltas;
- en inglés, no tener español.

Se comprueba también que el número sale con la región.

**Defecto encontrado y arreglado:** las 12 plantillas sin campos y con llaves dobladas salían
con `{{ }}` en pantalla, porque `TX.mensaje` no formateaba si no había campos. Desde los cortes
22 y 23 estaban así 7 ayudas MSI (BIN2GRAY, GRAY2BIN, ADDSUB, ALU, PREFIX, BOOTH, SCAN) y 5
descripciones de proyectos (banco de pruebas, calculadora, informe…). Ahora siempre se
formatea; hay prueba de regresión.

**4. El idioma solo con una variable de entorno.** Ahora se elige en **Ajustes generales**:
combo «Idioma de «Lógica digital»» (Español/English).
- Se guarda en `ui-state.ini` (`digital/idioma`, `TX.guardar_idioma`/`idioma_guardado`).
- Se aplica al volver a abrir la aplicación: los textos se leen al construir la página.
- `ACORE_IDIOMA_DIGITAL`, si está puesta, manda sobre el ajuste.
- Un idioma que no existe o al que le faltan claves no se guarda; si el valor guardado está
  roto, se ignora.
- Pruebas: `test_dl13_idioma_ajustes.py`, 8, con la ventana real.
- Sigue sin haber más idiomas que español e inglés.

**5. «Estado», «Más acciones» y el nombre en la barra.** Arreglado de la forma mínima que pidió
el usuario: solo esos 3 textos.
- Claves `comun.estado`, `comun.mas_acciones` y `comun.pagina`.
- El panel digital pone el título del estado y el nombre y la ayuda del botón de acciones.
- La ventana pone el nombre de la página en la barra (`nombre_de_la_pagina()`).
- En español no cambia nada; «Circuitos» y el resto de Labs, igual (comprobado en la prueba de
  la ventana).
- Con eso, la página entera en inglés no deja ningún texto común en español
  (`COMUNES` vacío en `test_dl13_idioma_en.py`; `FIJOS_RESTANTES = 0` en
  `test_dl13_textos_regional.py`).
- La tarjeta y la lista de módulos de la página de inicio (`ui/dashboard.py`, `modules.py`)
  siguen diciendo «Lógica digital»: no son de la página digital.

**6 y 7. Errores E0 y valores entre comillas: decisión de diseño, ahora con prueba.**
- `test_dl13_errores_e0_y_citas.py` provoca los 6 errores `ex.dig.e.*` por las entradas
  públicas de `execution/digital.py`.
- `str(exc)` sigue en inglés y no cambia con el idioma: es el contrato E0, con el texto que
  leen otros consumidores y las pruebas E0.
- `TX.error(exc)` da el texto en español o en inglés.
- La vista del analizador usa `TX.error` y no `str(exc)`.
- Un valor escrito por la persona entre comillas («a=0.5») no se toca. El número que pone el
  motor sí sale con la coma de la región («0,5»).
- Documentado en la guía (§7).

**Órdenes y resultados** (contenedor de desarrollo, 2026-12-11):
- `pytest tests/test_dl13_glosario_en.py`: 5 passed; `test_dl13_todas_las_plantillas.py`: 5
  passed; `test_dl13_errores_e0_y_citas.py`: 4 passed; `test_dl13_guia_usuario.py`: 7 passed;
  pruebas de idioma (`idioma_en`, `todas_las_plantillas`, `vocabulario_es`, `idioma_ajustes`,
  `plantillas_corte23`, `mensajes`, `textos_regional`, `accesibilidad_idioma`,
  `guia_usuario`): 200 passed.
- `python tools/dl13_vocabulario_es.py` regenera el JSON idéntico (1 679 españolas, 613
  neutras).
- La orden de §3.21 con `tests/test_architecture.py`: **5 374 passed, 39 skipped, 10 xfailed**,
  salida 0, 35 min 43 s.
- `ruff`: sin avisos nuevos (los 30 de `main_window.py`, los 5 `BLE001` de `logic_analyzer.py` y
  el `FURB167` de `test_dl13_mensajes.py` ya estaban).
- No ejecutados: la CI de GitHub (bloqueada por facturación) y la batería del proyecto entero;
  `test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia` ya fallaba antes
  (§3.23) y no se toca.

### 3.23 Corte 23: inglés de verdad y lo que el corte 22 dejó sin demostrar

**Inglés.** Nuevo `ui/textos_digital_en.py`: el catálogo entero en inglés (**4 126 claves**, las
mismas que el español, con los mismos campos `{…}`). Se elige con la variable de entorno
`ACORE_IDIOMA_DIGITAL=en` al abrir la página (`TX.usar_el_del_entorno()`, llamada por
`LogicAnalyzerPanel`); sin ella, o con un idioma que no existe o al que le faltan claves, sigue
el español. La sintaxis que la persona escribe y leen los motores (`sí`/`no`, `asc`/`desc`,
`subida`/`bajada`, `par`/`impar`, `tau=`, nombres de campos JSON) se deja en español también en
inglés: traducirla haría que lo que muestra la ayuda no lo aceptara el motor. La traducción es
manual, por bloques, con dos comprobaciones mecánicas (mismos campos en cada plantilla; un
bloque desalineado se encontró por una regla de símbolos y longitudes y se corrigió) y una
muestra de 70 entradas revisada a mano.

**Detector de español** (`test_dl13_idioma_en.py::restos`): palabras españolas frecuentes y
tildes, sin la sintaxis anterior, sin siglas en mayúsculas, sin trozos pegados a cifras (un
resumen hexadecimal) y sin lo que va entre «», en código o en `{campos}`. Tiene prueba propia
con frases de los dos idiomas. Con él:

- ninguna de las 4 126 entradas inglesas tiene palabras españolas;
- menos del 3 % son iguales al español (símbolos, siglas, nombres propios);
- los casos de la auditoría del corte 22 (dominio, «Muéstrame por qué», salidas de las vistas)
  ejecutados en inglés dan **más de 25 000 líneas** visibles sin español;
- la página entera construida en inglés (`test_la_pagina_entera_en_ingles`, más de 500 textos
  visibles) solo deja en español «Estado» y «Más acciones», de componentes comunes de la
  aplicación (`ui/workspace.py`, fuera de DL-13).

**Palabras que iban como dato.** La auditoría en inglés encontró «ninguno» (avisos de
indiferentes) y «expresión» (motor del banco de pruebas) dentro de frases traducidas, y la
vigilancia dinámica (abajo) listó 140 pares plantilla-campo con palabras. Se separaron las que
escribe la persona o son nombres (redes, opciones, claves JSON: se quedan) de las que pone el
motor, que pasan a plantilla: nuevo `mensajes.palabra()` con un vocabulario fijo (`w.*`:
columnas, filas, minitérmino, indiferente, esencial, inexacto, invalida, antes, después, desde,
hasta, y los modelos de retardo inercial, transporte y ventana), `carreras.nombre()` (estático,
dinámico, función, lógico), y claves propias en `simplify` («ninguno»), `testbench`
(«expresión»), `analisis`, `techmap` y `equiv` (el método «tabla»). Las banderas IEEE 754 van
como lista de palabras (`Compuesto`).

**Lo que el corte 22 dejó sin demostrar.**
- *Recorte de las trazas.* `mensajes.Recorte`/`recorta`: igual a `t[:497] + "…"` en español,
  guarda el texto entero con su plantilla y la interfaz lo traduce y lo recorta después (los 5
  módulos de trazas E0). `partir_lineas` parte un informe sin perder las plantillas.
- *Clases de estímulo.* `ex.dig.clase.*` (4 plantillas) para el nombre de la clase en las
  trazas del analizador; una clase sin plantilla sale tal cual.
- *Ayuda MSI.* Las 37 docstrings ya eran plantillas (`dd.msi.doc.*`) y están en inglés; el
  diálogo de parámetros del editor aún mostraba la primera línea de la docstring en crudo
  (cortada a media frase): ahora muestra la plantilla en el idioma en uso, recortada a 160
  caracteres (`_resumen_msi`, `msi.ayuda_doc`).
- *Textos que arma la interfaz.* Revisados con la página en inglés (arriba) y con la vigilancia
  dinámica sobre la batería: en las vistas digitales solo quedan `t_setup`/`t_hold` (símbolos,
  iguales en inglés) y una expresión resaltada en HTML (notación). Otros textos de la interfaz
  que pasaban por el texto español: el sello de la reducción (`_sello_texto`), las etiquetas de
  versión y la nota «desde la versión N», el enunciado de un ejercicio guardado en JSON
  (`DigitalExercisesService.enunciado`, que lo regenera desde su id si sale el mismo texto), los
  tipos de contenido del proyecto, el tramo de la onda, el botón «Corregir».
- *La auditoría solo ve lo que ejecuta.* Medido: la batería digital instancia
  **2 215 de las 2 795** plantillas (79,2 %; en el corte 22, sin medir). Las que no se instancian no están comprobadas por ejecución (sí
  por los recuentos estáticos y por el detector sobre el catálogo inglés).

**Pruebas nuevas.** `test_dl13_idioma_en.py` (8: claves y campos, detector, catálogo sin
español, fracción sin traducir, uso, variable de entorno, salidas en inglés, página en inglés) y
`test_dl13_plantillas_corte23.py` (18: recortes, líneas, clases de estímulo, ayuda MSI en un
idioma vacío y en el diálogo, sello, versiones, enunciado, tipos de contenido, tramo de onda,
palabras sueltas, «ninguno», motor del banco, vocabulario de `palabra` y tres frases del motor
en inglés). Las dos, en `.github/workflows/digital.yml`.

**Lo que no cubre.**
- La traducción no la ha revisado un hablante nativo ni un profesor: revisada a mano por
  bloques y por muestreo. El detector es una lista finita: una palabra española que no esté en
  ella y sin tilde no se detecta.
- El idioma se elige con una variable de entorno, no desde la aplicación; no hay más idiomas.
- Las plantillas que la batería no instancia (580) no se han visto renderizadas.
- Las opciones que escribe la persona (sintaxis) siguen en español también en inglés, a
  propósito.
- «Estado» y «Más acciones» (componentes comunes) y el nombre de la página en la barra de la
  aplicación («Lógica digital», `ui/shell.py`) siguen en español: fuera de DL-13.
- Los 6 mensajes `str(exc)` de `execution/digital.py` siguen en inglés (contrato E0) y los
  valores que escribe la persona entre comillas no se adaptan a la región.

**Órdenes y resultados** (contenedor de desarrollo, 2026-12-11):
- `pytest tests/test_dl13_idioma_en.py tests/test_dl13_plantillas_corte23.py tests/test_dl13_mensajes.py tests/test_dl13_textos_regional.py`: 171 passed.
- Pruebas de los motores tocados y de la documentación (`test_dl13_auditoria_plantillas.py`,
  `test_dl0_boolean.py`, `test_dl2_karnaugh_qm.py`, `test_dl6_ieee754.py`, `test_dl11_lectura.py`,
  `test_dl11_karnaugh.py`, `test_dl5_carreras.py`, `test_dl5_motor.py`, `test_dl5_riesgos.py`,
  `test_dl4_equivalencia.py`, `test_dl8_secuencial.py`, `test_e0_execution_trace.py`,
  `test_dl13_guia_usuario.py`, `test_dl13_criterios_182.py`, `test_dl13_accesibilidad_idioma.py`,
  `test_dl0_cierre.py`, `test_dl_pipeline_lista.py`, `test_dl12_proyectos.py`,
  `test_dl12_ui_ejercicios.py`): 1 160 passed.
- La orden de §3.21 con `tests/test_architecture.py` (y la vigilancia dinámica como plugin):
  **5 348 passed, 39 skipped, 10 xfailed**, salida 0, 36 min.
- `ruff` sin avisos nuevos en los ficheros cambiados (los 5 `BLE001` de `logic_analyzer.py` y el
  `FURB167` de `test_dl13_mensajes.py` ya estaban).
- Batería del proyecto sobre `a7096edb` (`pytest -n 3 -m "not external and not slow"`, la
  misma máquina): salida 1, sin la línea final de recuento (la de `a7935da3` se había cortado al
  99 % al reiniciarse el contenedor). 8 fallos listados, todos del Lab de circuitos: 7 de plazo y
  rendimiento (cancelar un análisis, Smith de 10 000 puntos, lienzo de 5 000, fps) **pasan
  ejecutados solos** (carga de la máquina); y `test_circuits_matriz_trazable.py::
  test_el_documento_generado_esta_al_dia`, que **ya fallaba en `a7935da3`** con la misma
  diferencia (un recuento «+59» frente a «+58» del documento generado de circuitos): no se toca
  aquí por ser de otro Lab. La prueba de la página en inglés usa el ayudante de DL-13
  (`test_dl13_accesibilidad_idioma.textos_visibles`), no el de circuitos.
- **No ejecutada:** la CI de GitHub (cancelada por la facturación de la cuenta; un trabajo, por
  una máquina macOS no admitida).

### 3.22 Corte 22: la captura del analizador, los ficheros, el porqué del álgebra y lo que se perdía al operar con el texto

**Explicación de la captura del analizador** (`domain/execution/digital.py`, motor F8-Q, común
con el servicio de explicaciones). Sus textos pasan a plantillas `ex.dig.*` (el contexto, la
configuración, lo capturado, «examinada sin captura», los pines, la transición no detallada, la
traza sin causa…); el porqué del paso delta se arma con `junto`. `application/explain_service.py`
usa las mismas plantillas y arma cada comprobación con `junto`, sin cambiar su texto, así que el
otro servicio ve el mismo `str`. Los 6 errores de ese módulo guardan su texto en español con
plantilla en el `detalle` (`ex.dig.e.*`) y dejan `str(exc)` en inglés, como pide el contrato E0
(las pruebas E0.1 buscan ese texto); `TraceError.from_exception` (`domain/execution/model.py`,
común) conserva el `detalle` solo cuando su texto es exactamente el mensaje de siempre: el texto
no cambia. La vista del analizador (`ui/logic_analyzer.py`) muestra la transición, sus
comprobaciones y el error con `TX.mensaje`/`TX.error` y escribe con la región los instantes del
disparo, de la ventana y el tiempo de la transición. Comparado con `84bb4669` en 24
explicaciones de captura: **idénticas**.

**Ficheros que se guardan.** Los informes (`application/digital_informe.py`, Markdown, LaTeX y
PDF) llevan títulos, etiquetas y cabeceras como plantillas `app.informe.*` y reciben una
función `texto` (por omisión `str`: el texto de siempre); la pestaña de intercambio, el PDF y el
informe de un ejercicio (`digital_proyectos.guarda_informe(..., texto_de=…)`) pasan
`TX.mensaje`, así que el informe sale en el idioma en uso y con la región. Lo mismo la
exportación del paso a paso (`digital2/pasos.exportar(..., texto=…)`, los tres niveles) y las
descripciones de los contenidos del proyecto (`TIPOS_CONTENIDO`). VCD, BLIF y PLA no llevan
texto para personas (solo directivas del formato y nombres de señales): no cambian. Comparado
con `84bb4669` en 128 ficheros (informes en los 3 formatos, exportaciones en los 3 niveles, BLIF,
VCD, descripciones del proyecto, ayuda MSI): **idénticos**.

**Porqué del álgebra.** Nuevo `mensajes.NombreEnMinusculas`: el nombre de la ley dentro de la
frase («… por idempotencia») se traduce con el catálogo y se pasa a minúsculas en la interfaz
(5 sitios de `boolean/rewrite.py` y el modelo de carreras de `digital_lab.py`); la nota de la
ley va con `junto`. `.ljust(36)` se cambia por `_relleno`, que conserva la plantilla.

**Operaciones con el texto.** Un detector estático (herramienta de trabajo) busca `+`, `%`,
f-strings, métodos de `str` e índices aplicados al resultado de una plantilla en el dominio y la
aplicación digitales. Se arreglaron los sitios reales: `BoolParseError` al desplazar la posición
(`_desplaza`), los `_bad` de riesgos, carreras, motor, CSV, BLIF y PLA (`con_detalle`), el
`texto()` de QM, el título del resultado de las calculadoras, `_DETALLE_PROFUNDO.format` (y la
plantilla, que tenía las llaves dobladas), «Prueba …» con mayúscula inicial (`Capital`, que
sustituye a `p1[0].upper() + p1[1:]`). Quedan **31** avisos, clasificados: 15 de las líneas
«viejas» de las tablas maestro-esclavo, FIFO y equivalencia (`digital_seq.py`: el texto español
que la `Tabla` guarda tal cual; en otro idioma la interfaz vuelve a maquetarla),
11 falsos (atributos de un resultado de QM y la notación
`s = expr`), 3 códigos de error en inglés de `str(exc)` (el `detalle` lleva la plantilla), 1 de
la exportación de pasos sobre bloques ya traducidos y 1 `encode` para un hash. El detector no ve
lo que pasa entre funciones; por eso hay además una auditoría dinámica (abajo).

**Palabras sueltas como campo.** Las palabras que iban como campo de un mensaje («con»/«sin»,
«combinación»/«combinaciones», «unos»/«ceros», «vale»/«valen», «pasa»/«falla», «ascendente»,
« negada», «(nada)», el plural «s»…) pasan a plantillas (`msi`, `ejercicios`, `kmap`,
`carreras`, `digital_lab`, `ejercicios_seq`, `digital_verif`, `drc`). Nuevo tercer recuento
(`TOPE_ETIQUETAS_SUELTAS`): literales de una palabra sin campos que parecen texto para personas
(pegados con `+`, campo de un `Mensaje`, o con mayúscula/espacios/«:» alrededor), fuera del
catálogo y de las docstrings; queda en **0**.

**Ayuda MSI.** La docstring de cada constructor se registra como plantilla `dd.msi.doc.<TIPO>` y
`ayuda` la usa como campo; el editor la muestra con `TX.mensaje`. También pasan por
`TX.mensaje` la pista de arreglo del DRC del editor y los avisos al importar de la pestaña de
intercambio.

**Números escritos antes de la plantilla.** 90 campos `repr(x)` y 124 `str(x)` pasan a
`campo(x, repr)`/`campo(x)`, que guarda el número como dato con el mismo texto español; la
confianza de la lectura de imágenes usa `fijo(x, ".0f")`. Nuevos `mensajes.campo` (que deja tal
cual un texto o un `Mensaje`), `fijo` (solo especificadores `f`/`F`/`d`: un patrón binario no es
un número) y `Capital`. Lo que escribe la persona entre comillas (`repr` de un texto) se queda
como lo escribió.

**Líneas largas.** Un partidor (herramienta de trabajo, comprueba que el AST no cambia) parte
las líneas de más de 120 columnas que dejó la conversión en `domain/digital/**`,
`application/digital*` y `execution/digital*`: de 408 (en `84bb4669`; 50 antes de las
conversiones) a **59**, de las que 11 llevan una plantilla (la más larga, 145 columnas); las
demás ya estaban (datos y el fichero extraído de Coq, `seq/_distinguir_extraido.py`, que no
se toca: se regenera con `tools/coq_a_python.py` y una prueba exige que sea idéntico).

**Auditoría dinámica** (`tests/test_dl13_auditoria_plantillas.py`, nueva): con un idioma de
prueba que encierra cada plantilla entre corchetes, ejecuta unas 1 100 llamadas (dominio,
«Muéstrame por qué», ficheros, transición del analizador, ayuda MSI) y clasifica cada línea con
letras de la salida: con plantilla (29 460), del catálogo de la interfaz (542), excepción interna
esperada (201) y tres clases malas (texto español sin plantilla, plantilla perdida al operar,
campo de palabras), que deben ser **0**. Mutaciones: quitar el arreglo de `NombreEnMinusculas`, o
el `junto` del título de las calculadoras, hace fallar la prueba.

**Comparado con `84bb4669`** en 897 casos del dominio, 134 de «Muéstrame por qué», 24
explicaciones de captura y 128 ficheros: **idénticos** (texto español y digest de la traza).

**Recuentos.** Plantillas: 2 590 → **2 758** (catálogo: 3 886 → **4 054** claves; 85 módulos
registran plantillas). El recuento de siempre pasa de 13 a **19**: el alcance crece con
`execution/digital.py` y sus 6 errores en inglés del contrato E0; lo que ya estaba sigue en 13.
El amplio baja de 27 a **24** (los 5 textos de los informes, el de la exportación de pasos y las
3 descripciones del proyecto ya tienen plantilla; entran los 6 errores E0). El de etiquetas
sueltas, nuevo, en **0**. Los tres solo pueden bajar.

Pruebas nuevas: `test_ley_en_minusculas_y_notas_con_plantilla`,
`test_capital_fijo_y_campo_de_un_mensaje`,
`test_errores_del_dominio_llevan_plantilla_tambien_en_la_traza`,
`test_ficheros_e_informes_en_el_idioma`, `test_explicacion_de_la_captura_en_el_idioma`,
`test_ayuda_msi_y_palabras_sueltas_en_el_idioma` y la auditoría dinámica.

**Lo que no cubre.**
- La auditoría dinámica solo ve las llamadas que ejecuta; el detector estático, solo lo que
  pasa dentro de una función.
- Los textos que arma la interfaz al juntar varias piezas no se auditan línea a línea.
- La ayuda MSI son las docstrings: otro idioma tendría que traducirlas en el catálogo.
- Los nombres de las clases de estímulo y las firmas son código y no se traducen.
- El recorte a 500 caracteres de los textos muy largos de las trazas E0 (`t[:497] + "…"`, 5
  módulos) pierde la plantilla.
- Los 6 mensajes `str(exc)` de `execution/digital.py` siguen en inglés (contrato E0).
- Los valores que escribe la persona entre comillas no se adaptan a la región.
- Quedan 59 líneas de más de 120 columnas.
- No hay un segundo idioma real: lo comprueba el idioma de prueba.

**Defectos de este corte, encontrados por la batería y arreglados antes de publicar:** el
partidor de líneas había partido también el fichero extraído de Coq (mismo AST, pero la prueba
exige el texto regenerado: restaurado); `TraceError.from_exception` usaba `getattr`, que la
regla E0-X01 prohíbe en el modelo de trazas (cambiado por `try`/`except AttributeError`); la
prueba nueva de auditoría faltaba en la lista de `.github/workflows/digital.yml` (añadida).

**Órdenes y resultados** (contenedor de desarrollo, 2026-12-11), con la orden de §3.21:
**3 failed, 5 305 passed, 39 skipped, 10 xfailed**, 33 min (los tres defectos de arriba);
tras arreglarlos, los ficheros afectados (`test_dl8b_distinguir_coq.py`,
`test_e0_execution_trace.py`, `test_dl_pipeline_lista.py`, `test_e01r_limitations.py`,
`test_e01_explainable_expansion.py`, `test_dl13_mensajes.py`,
`test_dl13_auditoria_plantillas.py`): 331 passed y el de la lista, aparte, passed;
`test_architecture.py`: 14 passed; pruebas de la documentación (`test_dl13_guia_usuario.py`,
`test_dl13_criterios_182.py`, `test_dl13_accesibilidad_idioma.py`, `test_dl0_cierre.py`,
`test_dl13_mensajes.py`, `test_dl13_auditoria_plantillas.py`): 301 passed. `ruff` sin avisos
nuevos en los ficheros cambiados. Después, la orden de §3.21 con `tests/test_architecture.py`
añadido: **5 322 passed, 39 skipped, 10 xfailed**, salida 0, 33 min. **No ejecutados:** la
batería completa del proyecto y la CI de GitHub.

### 3.21 Corte 21: tablas que se alinean en otro idioma y el resto de textos del dominio

**Tablas.** Nuevo `mensajes.Tabla` (y `maquetar`): cabecera y celdas aparte, alineación por
columna y anchos mínimos. El texto español es el que escribía el código (anchos fijos), así
que no cambia; la interfaz traduce cabeceras y celdas, escribe los números con la región y
vuelve a medir cada columna. Pasan a `Tabla`: simulación, equivalencia, tabla de transición
codificada de la síntesis, FIFO, tabla característica de los biestables («prohibido») y las dos
simulaciones maestro-esclavo. Las cabeceras de las columnas son plantillas sueltas
(`app.seq.col.*`). Comparado con la versión anterior en los 226 casos de §3.20: idénticos.
Prueba: `test_tablas_alineadas_en_otro_idioma` (con el idioma de prueba, cada celda acaba donde
acaba su cabecera).

**Ejemplo de dos fases.** La línea de comentario es una plantilla; el resto es el lenguaje de la
red (palabras clave «reloj», «latch», «nivel=alto»), que no se traduce.

**`seq/bloques.py` y `seq/registros.py`** (los usan los ejercicios), con el convertidor de abajo:
9 textos, todos errores.

**Convertidor** (herramienta de trabajo, no del repositorio): recorre el AST de un módulo y
pasa cada f-string con palabras a `_m(clave, campos)`; cada campo con `mensajes.valor`, que da
exactamente el texto de `f"{v}"` (número como campo solo si su texto es ese; especificador de
formato y `!r` como texto ya formateado). Un `Cls("CODIGO: …")` pasa a
`mensajes.error(Cls, "CODIGO", _m(…))`, que guarda el `detalle`. Deja fuera los textos de
comparaciones, claves de diccionario, argumentos de `split`/`replace`/`re…`, `assert` y
errores internos (`TypeError`, `KeyError`…).

**El resto del dominio y de la aplicación digitales.** El convertidor pasa a `Mensaje` los
textos de `boolean/*` (expresiones, álgebra, Karnaugh, Quine-McCluskey, síntesis,
equivalencia, riesgos…), `msi`, `msi_retardos`, `drc`, `esquema`, `lectura`, `ejercicios`,
`ejercicios_seq`, `generador`, `testbench`, `testability`, `circuit_expr`, `visores`,
`conceptos`, `adaptativo`, `control`, `json_seguro`, `digital2/*`, `formatos/blif|pla|tabla_csv`
y `application/digital_*`. Tres pasadas: (1) f-strings con dos palabras y literales con tres
(el recuento de siempre); (2) amplia: textos cortos («usa sí o no», «la red») y f-strings cuyas
palabras separan los campos («Grupo {n}: celdas {c}», «{tipo} con {n} entradas»), salvo
literales idénticos a un texto del catálogo (etiquetas que ya traduce `TX.tr`), claves, nombres
sin espacios y líneas de formatos de fichero; (3) etiquetas de una palabra con campos
(«Método: {m} — {d}», «Columna {k}:»). Después, `a + _m(…)` → `junto(…)`, `"\n".join(…)` →
`lineas(…)` y `sep.join(<mensajes>)` → `Compuesto(…, sep)`. A mano: el número de operandos de
`And`/`Or` (dos mensajes en un `if`), la entrada prohibida S = R = 1 de `seq/circuito.py`, «no
es una fuente» del editor, «Hace lo que se pide, pero incumple», «tras k flancos» y «Prueba la
secuencia» de los ejercicios secuenciales, el título, «Red:» e «Informe:» de la síntesis y los
nombres de sus objetivos, el aviso de las dos lecturas del OCR. `BoolParseError` guarda el
`detalle`. Plantillas: 1 019 → 2 417.

**El catálogo** importa cada módulo con `registrar(TEXTOS)` desde la lista
`TX.MODULOS_CON_PLANTILLAS` (79 módulos), sin depender de importaciones indirectas; lo comprueba
`test_el_catalogo_importa_todo_modulo_que_registra_plantillas`.

**Vistas.** Nuevo `TX.error(exc)`: el `detalle` del error en el idioma en uso, o el mensaje sin
el código. Lo usan los errores de Álgebra, Karnaugh, tabla de verdad, comprobación, paso a
paso, ejercicios, intercambio, desde imagen, calculadoras, secuencial y las pistas del editor.
Pasan por `TX.mensaje` los resultados que muestran Álgebra (avisos, pasos, corrección),
Karnaugh (grupos, explicación, revisión de tus grupos, síntesis, multisalida, realizaciones),
comprobación (equivalencia, banco, aserciones, riesgos, transición, testabilidad), paso a paso,
tabla de verdad («Muéstrame por qué»), ejercicios (motivo, incumplimientos, resultado,
comparación de versiones), desde imagen (notas) y la lista de comprobación del editor.

**Comparado con la versión anterior** (`a74a2b36`) en 883 casos del dominio (errores de 21
expresiones mal escritas, Karnaugh/QM/síntesis con 6 objetivos/simplificación/revisión de
grupos en 40 funciones al azar de 2 a 5 variables, equivalencia y riesgos, todos los bloques
MSI con 7 juegos de parámetros, generador, banco de pruebas, comprobación del esquema y del
diseño en 9 diseños mal formados, lectura de 7 textos): **idénticos** (345 de ellos por el
camino de error). El texto español no cambia por construcción (`valor`, `format`, `repr`), y la
batería de §5 lo confirma.

**Defectos de este corte, encontrados por las pruebas y arreglados antes de publicar:** un campo
llamado `clave` chocaba con el parámetro de `m()` (BLIF/PLA: `TypeError` en 8 pruebas); la
composición convertía `lista += [...]` en un texto (11 sitios, `AttributeError`); una segunda
ejecución del convertidor sobre ficheros ya convertidos tradujo líneas que había que dejar
(órdenes de Yosys/ABC, netlists de ejemplo, registros de captura): deshecho a mano y comprobado
contra `a74a2b36`.

**Recuento.** El de siempre (`TOPE_TEXTOS_SIN_PLANTILLA`): 1 237 → **13**, todos a propósito
(errores de programación de `mensajes.py` y `seq/_distinguir_extraido.py`, VCD, salidas de
herramientas externas, metadato XML, el `TEXTOS` anotado de `descripcion.py`). Ese recuento no
veía los textos cortos ni los f-strings con las palabras entre campos: se añade un segundo
recuento amplio (`TOPE_TEXTOS_CORTOS_SIN_PLANTILLA`) que queda en **27**, todos a propósito
(2 errores de programación, 1 excepción interna del BDD, 6 líneas de cabecera del VCD, 7
líneas de informes Markdown/LaTeX que se guardan, 2 órdenes de herramientas externas, 2 netlists
de ejemplo, 3 descripciones del formato de proyecto, 4 registros de captura en inglés). Los
dos solo pueden bajar. Ninguno de los dos ve las etiquetas de una sola palabra sin campos ni
los textos que se arman con `%` o `.format`; no se ha medido cuántos hay.

Pruebas nuevas: `test_resto_del_dominio_con_plantilla`, `test_vistas_muestran_el_resto_con_plantilla`,
`test_inventario_amplio_de_textos_del_dominio` y la del catálogo.

**«Muéstrame por qué».** Las trazas E0 del laboratorio (`domain/execution/digital2.py`,
`digital_calc.py`, `digital_fsm.py`, `digital_logica.py`, `digital_verif.py`) pasan por el mismo
convertidor (prefijo `ex.`); `execution/digital.py`, la del motor F8-Q, la usa también el
servicio común de explicaciones y queda fuera. Los títulos, porqués y comprobaciones de la traza
son `Mensaje` (el modelo de trazas pide `str`, y lo es); `_corta` ya no los pasa por `str()`, y
los cuatro `por_que` de la aplicación (lógica, comprobación, secuencial, calculadoras) arman las
líneas con `junto`/`lineas` y «Resultado: …» con plantilla. Nuevo `mensajes.Nombre`: un nombre
que la interfaz traduce con su catálogo (`TX.tr`), usado para la ley de cada paso del álgebra.
`Paso.texto` de las canónicas y la justificación de una reescritura ya no pierden la plantilla.
Las vistas (tabla de verdad, Karnaugh, álgebra, comprobación, secuencial, calculadoras) lo
muestran con `TX.mensaje`. Comparado con `a74a2b36` en 134 casos (5 explicaciones × 6
expresiones × 2 formas, filas sueltas, comprobación, síntesis de FSM, todas las calculadoras),
**texto y digest de la traza idénticos** (8 por el camino de error). Prueba:
`test_muestrame_por_que_con_plantilla`: en 53 explicaciones, ninguna línea con palabras queda
fuera del catálogo; `test_nombre_del_catalogo_como_campo`. Plantillas: 2 590 (3 886 claves en el
catálogo). Los dos recuentos incluyen ahora estas cinco trazas y siguen en 13 y 27.

**Lo que no cubre.**
- En «Muéstrame por qué», el nombre de la ley en minúsculas dentro del porqué («… por
  idempotencia») y las notas de las leyes siguen en español; las filas de los pasos de las
  calculadoras que son notación (sumas en columna, Gray, BCD) no cambian.
- La explicación de la captura del analizador (motor F8-Q, `execution/digital.py`) sigue en
  español: es común con otro servicio.
- Los ficheros que se guardan (informes, VCD, BLIF/PLA, proyectos) siguen en español.
- Donde el código opera con el texto (`.rstrip()`, `+ "\n"`, `.format`, `in`), el resultado
  es un `str` sin plantilla: se ve en español. No se ha medido cuántos de estos hay.
- No todas las salidas de las vistas pasan por `TX.mensaje`: las del analizador lógico, la
  pestaña de intercambio (salvo los errores) y las pistas sueltas del editor no se han
  revisado una a una.
- Los números que el código convierte a texto antes de la plantilla (`repr`, especificador de
  formato) no llevan la coma de la región; los que van como campo sí.
- Las líneas generadas son largas (hasta ~250 columnas).

**Órdenes y resultados** (contenedor de desarrollo, 2026-12-11):

```
QT_QPA_PLATFORM=offscreen OMP_THREAD_LIMIT=1 python -m pytest -n 4 -o addopts="" \
    -p no:cacheprovider -q -rf tests/test_dl*.py tests/test_digital_editor.py \
    tests/test_e01_explainable_expansion.py tests/test_e01r_hardening.py \
    tests/test_e01r_limitations.py tests/test_e0_execution_trace.py \
    tests/test_f8q6_f15_logic_analyzer.py tests/test_f8q7_certification.py
```

**5 295 passed, 39 skipped, 10 xfailed**, salida 0, 31 min; con «Muéstrame por qué», **5 297 passed, 39 skipped, 10 xfailed**, salida 0, 33 min (después de arreglar los dos defectos
de arriba; la tanda anterior, sin la pasada amplia: 4 970 passed y 8 failed por el campo
`clave`). `tests/test_dl13_mensajes.py` solo: 73 passed. Diferencial: 883/883 idénticos en el dominio y 134/134 en «Muéstrame por qué».
`ruff` sin avisos nuevos en los ficheros cambiados (quedan los que ya había: RUF046 ×2 en
`digital_seq.py`, RUF007 en `seq/asincrono.py`, RUF100 en `seq/registros.py`). **No
ejecutados:** la batería completa del proyecto y la CI de GitHub.

### 3.20 Corte 20: los informes de temporización

**Migrado:** `seq/sta.py` (análisis con fases: errores, «qué dato» y motivos) y
`seq/temporizacion.py` (red de un reloj: errores, motivos y el detalle de cada restricción, con
los tiempos como campos); en `application/digital_seq.py`, los lectores de texto
(`red_de_texto`, `red_sta_de_texto`, metaestabilidad), el informe con fases (`_informe_sta`,
con las líneas del sincronizador y el MTBF), la red del lienzo (`red_sta_de_esquema`,
`_externas_de_texto`, `temporizacion_lienzo`) y el informe de un reloj (`temporizacion`). La
pestaña «Bloques» muestra la salida con `TX.mensaje` y los errores con su `detalle`. El resto
de `digital_seq.py` se migró después en este mismo corte (abajo, «Máquinas de estados y
bloques»).

**Piezas nuevas en `mensajes.py`:**
- `Compuesto` (`lineas`, `junto`): un texto unido (`str`, el de siempre) que guarda sus partes;
  la interfaz muestra cada parte con su plantilla. Un informe de varias líneas ya no pierde las
  plantillas al unirse. Se copia y se serializa con sus partes;
- `campo(v, como)`: el número como campo solo si su texto español es el que escribía el código
  (`como(v)`); si no, el texto. Así el español no cambia ni un carácter (p. ej. un tiempo que es
  una fracción que no termina, «1/3», va como texto);
- `detalle(exc)` y `con_detalle(exc, msg)`: el `Mensaje` de un error, para anidarlo («línea 3:
  …», «externas: …») sin quitar el código con una expresión regular.

**Un fallo que ya existía**, hallado con la comparación: en la red del lienzo, los errores de
«externas» que daba la propia aplicación salían con el prefijo repetido («externas: externas:
la entrada A necesita min= y max=»): el `except` buscaba el código del dominio
(`INVALID_TIMING`) y los de la aplicación son `INVALID_SEQ`. Ahora las comprobaciones van antes
del `try`. Prueba de regresión: `test_externas_mal_escritas_no_repiten_el_prefijo`.

**Evidencia:**
- comparación con la versión anterior (independiente de las pruebas: el mismo código antes y
  después, sobre las mismas entradas): 563 casos (los dos ejemplos de la pestaña con varios
  periodos y tcd, una red con dos relojes, latch, entradas y salidas externas e incertidumbre,
  el sincronizador con y sin metaestabilidad, 50 redes mal escritas, 150 redes de un reloj y
  150 con fases al azar, y 31 llamadas sobre esquemas del lienzo, con errores). Texto o mensaje
  de error **idéntico** en 560; los 3 restantes son el fallo de arriba. Es una comparación sobre
  entradas elegidas, no una prueba de todas;
- `test_los_informes_de_temporizacion_son_plantillas`: 9 informes (un reloj, fases, lienzo con
  MTBF); cada parte es un `Mensaje` (más de 100), el texto es el de siempre y sobrevive a
  `pickle` y `deepcopy`; con el idioma de prueba, cada línea sale del catálogo;
- `test_informe_de_temporizacion_con_la_coma_de_la_region`: «7,75», «2,5», «0,5» con la región
  española; una fracción que no termina («1/3») no se toca;
- `test_errores_de_temporizacion_con_plantilla` (5 errores) y
  `test_la_vista_secuencial_muestra_la_temporizacion_en_el_idioma` (el botón de la pestaña, con
  el idioma de prueba y la región española, informe y error).

674 plantillas (176 nuevas) y 1 970 claves en el catálogo. El inventario baja de 1 698 a
**1 511**.

**Notación científica (P y MTBF del informe con fases):** campo `Cientifico`
(`mensajes.cientifico(v)`): el texto español es exactamente el de antes, `format(v, ".4E")`
(«6.1705E-6»), y la interfaz escribe la mantisa con la región («6,1705E-6») y deja el
exponente; `Infinity`/`NaN` quedan como texto. Pruebas: `test_notacion_cientifica_con_la_region`
(6 valores: texto español igual al de `format`, vista con coma, `pickle` y `deepcopy`) y
`test_mtbf_del_sincronizador_con_la_region` (P y MTBF del informe calculados aparte con
`seq.metaestabilidad`: en español iguales que antes y en la vista con coma).

**Metaestabilidad y sincronizadores (pestaña «Bloques»)**, añadido después al corte:
- `seq/metaestabilidad.py`: todos sus errores (31) y los avisos de cruces de dominio son
  `Mensaje`; los nombres de datos con palabras («periodo del reloj», «objetivo»…) van como
  `Mensaje` anidado y los símbolos (τ, T0, f_clk) tal cual;
- `digital_seq.py`: las calculadoras «MTBF del sincronizador», «Sincronizador: salidas
  posibles» y «Resolución en tiempo continuo». Las cifras científicas con `cientifico` (6 o 4
  decimales, como antes), `t_r/τ` y las probabilidades con 4 decimales como número y `t_res`
  (`.6g`) como número solo si no lleva exponente (si no, el texto de siempre). Las listas de
  instantes y de flancos y los patrones de bits van como texto;
- **fallo que ya existía:** un objetivo en años que no es un número («x») dejaba escapar
  `decimal.InvalidOperation`; ahora es un error de la app (`test_objetivo_que_no_es_un_numero`);
- comparación con la versión anterior: 2 039 casos (1 178 informes y 861 errores; también
  funciones del dominio, `cruces` y el informe con fases con metaestabilidad). Idénticos 2 038;
  el otro es el fallo de arriba. Todas las clases de línea salen en algún caso salvo «fuera de
  la ventana» de la resolución continua, que no se alcanza (el motor solo resuelve cambios
  con |Δ| < T0/2, que son metaestables; igual en las dos versiones);
- pruebas: `test_los_informes_de_sincronizadores_son_plantillas` (8 informes),
  `test_sincronizadores_con_otro_idioma`, `test_sincronizadores_con_la_coma_de_la_region`
  (cifras comprobadas frente a `seq.metaestabilidad`), `test_errores_de_metaestabilidad_con_plantilla`
  (5 errores, también traducidos) y `test_la_vista_muestra_el_mtbf_en_el_idioma` (el botón de
  la pestaña);
- 740 plantillas y 2 036 claves en el catálogo; el inventario baja de 1 511 a **1 451**.

**Listas de números y valores escritos**, añadido después:
- `mensajes.Lista` (`lista(elementos, sep)`): en español, el texto de siempre (el `join`); en la
  interfaz, cada número con la región y, si la coma es decimal, «; » como separador
  (`regional.separador_lista`), que es lo que acepta `entrada_lista` al escribir. Las listas de
  flancos e índices de los sincronizadores van como `Lista`;
- un valor que escribe el usuario (objetivo en años, σ) va como número solo si su texto es
  exactamente el escrito (`_escrito`); si no («1e6», espacios), tal cual;
- **cambio deliberado del español:** «Flancos en …; la 2.ª etapa…» pasa a «Flancos en ….
  La 2.ª etapa…», para que ese «;» no se confunda con el de la lista;
- pruebas: `test_lista_de_numeros_con_la_region`, `test_lista_con_punto_decimal`,
  `test_sincronizadores_listas_y_valores_escritos`.

**Máquinas de estados y bloques**, añadido después:
- **motores:** `seq/fsm.py` (errores, diagnóstico de un diagrama, pasos de las dos
  minimizaciones), `seq/sintesis.py` (errores y pasos), `seq/texto.py` (lector de la tabla de
  estados), `seq/circuito.py`, `seq/plantillas.py`, `seq/asincrono.py` (errores, avisos de pulsos
  estrechos con los tiempos como campos), `seq/memorias.py` (también FIFO_UNDERFLOW/OVERFLOW),
  `seq/maestro_esclavo.py` y `seq/biestables.py` (también UNSTABLE_LATCH). Todo `_bad` guarda su
  `Mensaje` en `detalle`; las etiquetas con palabras («el estado», «bits de dirección», «Q
  inicial») son `Mensaje` anidados y los símbolos (S, R, D[k]) van tal cual;
- **aplicación** (`digital_seq.py`): edición y lectura del diagrama (`Diagrama`), diagnóstico
  (devuelve `lineas`; las cabeceras de `TEXTOS_DIAGNOSTICO` son ya `Mensaje`), plantillas,
  minimización, síntesis, simulación, equivalencia, circuito dibujado y `fsm_de_esquema` /
  `distinguir_esquema`, contador asíncrono, memoria, FIFO, tablas de biestables, ventana y
  simulaciones maestro-esclavo. Las filas de las tablas (estados, códigos, bits) son notación y
  quedan como texto; las cabeceras, frases y «sí»/«no»/«prohibido», con plantilla. La vista
  muestra cada informe con `TX.mensaje`;
- **arreglos deliberados** (el español cambia): el código del error interior ya no se cuela
  en el mensaje («INVALID_FSM_TEXT: INVALID_FSM: …» → «INVALID_FSM_TEXT: …»; «Q0.T:
  INVALID_EXPR: …» → «Q0.T: …» en `asincrono` y `circuito`; la FIFO dice «✘ pop con la FIFO
  vacía» en vez de «✘ FIFO_UNDERFLOW: pop…»), y la errata «hay estados repetidas» pasa a
  «repetidos». Prueba de regresión: `test_regresion_codigos_internos_y_errata`. Una prueba
  anterior dependía del código en el texto de la FIFO (`test_servicio_calculadoras` buscaba
  «OVERFLOW»/«UNDERFLOW»); ahora comprueba la frase («✘ push con la FIFO llena») y que el código
  ya no sale;
- comparación con la versión anterior (mismo guion sobre HEAD y sobre el código nuevo): 226
  casos (las 9 plantillas con minimización, síntesis en 3 codificaciones × 4 biestables,
  simulación, equivalencia y diagnóstico; FSM y diagramas mal escritos, contador con y sin
  módulo y pulsos estrechos, memorias, FIFO con desbordes, tablas de biestables, ventana y
  simulaciones maestro-esclavo, errores de los motores). Idénticos 222; los 4 restantes son el
  arreglo de la FIFO. Las 9 minimizaciones, comparadas además como texto, idénticas;
- pruebas: `test_informes_de_fsm_con_plantilla`, `test_bloques_con_plantilla` (con el idioma de
  prueba), `test_bloques_con_la_coma_de_la_region` («tpd = 1,5», instantes con coma,
  «16.777.216 palabras»), `test_errores_de_fsm_y_bloques_con_plantilla` (9 errores) y
  `test_vista_de_fsm_muestra_las_plantillas` (los botones de la pestaña);
- 996 plantillas y 2 292 claves en el catálogo; el inventario baja de 1 451 a **1 246**.

**Lo que no cubre:** las explicaciones de «Muéstrame por qué» (títulos de la traza, que son
datos); el texto de ejemplo de la red de dos fases (es una entrada); los nombres de los
componentes y los tipos del lienzo («reg», «ff», «ent»), tal cual; las filas de las tablas;
`seq/bloques.py` y `seq/registros.py`, que no usa la pestaña (los usan los ejercicios). Con
otro idioma las columnas de las tablas pueden no quedar alineadas con sus cabeceras. Fuera de
la pestaña secuencial siguen 1 246 textos sin plantilla (editor, DRC, MSI, lectura, ejercicios…).
Batería DL (`tests/test_dl8*`, `test_dl13*`, `test_dl6*`, `-n 4`): 1 444 passed, 4 xfailed y 2
fallos: la prueba de la FIFO de arriba (corregida; `test_dl8b_secuencial.py` después: 189 passed)
y `test_r4_desplazar_a_zoom_1`, de rendimiento, que pasa sola (falla con la carga de 4 procesos;
no tocada por este corte). Las de DL-12 que usan estos motores: 94 passed. La suite completa y
la CI no se han vuelto a pasar tras los cortes 17 a 20.

### 3.19 Corte 19: el resto de las calculadoras y sus errores

**Migrado** (mismo diseño que §3.18): coma fija Qm.n, operar en coma fija, formato mínimo,
lógica proposicional, costes, camino crítico y convertidor de expresión (`calc/varias.py`);
Gray, BCD, paridad, paridad 2D, distancia, capacidad de un código, Hamming, CRC, división mod 2
y checksum (`calc/codigos.py`); representaciones de enteros, extensión de signo, suma/resta en
C2 y bits necesarios (`calc/enteros.py`); códigos de línea y UTF-8 (`calc/lineas.py`);
multiplicación y división (`calc/multiplicacion.py`). También **los mensajes de error** de
todas las calculadoras: `comun.error` guarda el `Mensaje` en `detalle` (el texto del error no
cambia: `INVALID_CALC: …`) y la pestaña lo muestra con `TX.mensaje`; los textos comunes de
`entero`, `racional` y `bits_de` y los errores de la fachada `application/digital_calc`. Las
etiquetas «qué número» (`el número de bits`, `el divisor`…) son `Mensaje` anidados. En total
498 plantillas (377 nuevas) y 1 794 claves en el catálogo. El inventario baja de 1 918 a
**1 698**.

**Tres fallos que ya existían**, hallados al comparar la versión anterior con la nueva:
- `coma_fija` con un modo de redondeo desconocido y un valor exacto acababa en `KeyError`; ahora
  el modo se valida antes de calcular;
- `decodificar` en signo-magnitud con 1 bit acababa en `ValueError` de Python; ahora es un error
  de la calculadora («necesitan al menos 2 bits», como ya decía `rango`);
- en «Aritmética en cualquier base», un operando vacío acababa en `IndexError` y una operación
  vacía o «+-» se tomaba por suma o resta (en Python `"" in "+-"` es verdadero); ahora son
  errores de validación.
Cada uno tiene su prueba de regresión (`test_dl6_varias.py`, `test_dl6_numeros.py`).

**Evidencia:**
- comparación con la versión anterior (independiente de las pruebas: el mismo código antes y
  después, sobre las mismas entradas, incluidas inválidas): `varias` 2 363 casos, `codigos` 556,
  `enteros` 785, `lineas` y `multiplicacion` 784, errores de `bases` e `ieee754` 495. El texto
  español (`Resultado.texto()`, mensaje de error y, en códigos y enteros, los datos) es
  **idéntico** en todos, salvo los casos de los tres fallos, que pasan de excepción de Python a
  error de validación. Es una comparación sobre entradas elegidas, no una prueba de todas;
- `test_todas_las_calculadoras_dan_mensajes`: las 38 calculadoras del registro con sus valores
  por defecto (las del circuito, con el sumador de 4 bits): título, valor, sello, pasos y avisos
  son `Mensaje` o notación sin palabras (272 textos), salvo el valor del convertidor (una
  expresión);
- 22 cálculos más en `test_en_espanol_el_catalogo_da_el_mismo_texto_que_el_dominio`;
- `test_errores_con_plantilla` (6 errores: texto de siempre y `detalle` con plantilla) y
  `test_la_vista_muestra_los_errores_en_el_idioma` (con el idioma de prueba, el sello del error
  sale del catálogo, también la etiqueta anidada).

**Lo que no cubre:** los pasos de la síntesis NAND/NOR del convertidor vienen de
`boolean/synth` (sin plantilla): van como campo de texto dentro de un `Mensaje` y la última
línea, suelta (`test_sintesis_nand_nor_lo_que_falta` lo fija). Las etiquetas de los formularios
ya estaban en el catálogo (se traducen con `TX.tr`); el inventario las sigue contando: de los
1 698, **47** son literales idénticos a un texto del catálogo (la prueba lo informa aparte, sin
cambiar el tope). Los números dentro de un texto de lista ya unido («k = v, …», listas de
posiciones) van con su escritura de siempre.

Las 16 baterías que usan las calculadoras, con todas las de DL-6 y DL-13: **1 435 passed, 2
xfailed** (los dos xfail son los ya conocidos de QM, §3.17). La suite completa y la CI no se han
vuelto a pasar tras los cortes 17 a 19.

**Lo que no cubre:** lo no migrado (arriba); no se ha probado con un idioma real ni con
usuarios; los enteros de 5 o más cifras salen agrupados («65.536»), como manda la región, y
eso no se ha consultado con usuarios.

### 3.17 Corte 17: QM de 10 variables, de ~19 s a ~2 s

**Dónde iba el tiempo** (perfil de la función de la prueba, semilla 10, 19 857 nodos): el 85 %
en la cota lagrangiana de cada nodo, unas 54 iteraciones del subgradiente por nodo, cada una
recalculando el coste reducido de unas 400 filas.

**Cambios en `domain/digital/boolean/qm.py`:**
1. **Cota incremental.** Los costes reducidos, Σu, la suma de los negativos, el subgradiente y
   su norma se actualizan solo en las filas de las columnas cuyo multiplicador cambia. Los
   números son los mismos (enteros, sin coma flotante): mismos nodos (19 840) y misma
   solución; de 18,9 s a 12,0 s.
2. **Dominancia de filas en cada nodo** (`DOMINANCIA_EN_NODOS`, solo con los criterios de
   literales y términos, cuyo coste es aditivo por fila). Si lo que la fila r cubre de lo que
   falta lo cubre también una fila s disponible que no cuesta más, toda cobertura con r se
   puede cambiar por otra con s sin coste mayor. Con coste estrictamente menor, r no está en
   ninguna cobertura mínima y se quita siempre. Con coste igual solo se quita cuando ya hay
   `MAX_SOLUCIONES` empates (se busca una estrictamente mejor, que el cambio conserva). La
   relación es un orden estricto (a igual coste y cobertura decide el índice), así que
   siempre queda una fila de cada cadena. De 12,0 s a 2,1 s y de 19 840 a 7 936 nodos.

**Defecto encontrado con el diferencial y arreglado antes de publicar.** Quitar filas con
empate cuando la lista está llena de una clave que **luego** se mejora puede perder empates
de la clave nueva: en una función de 7 variables (criterio «términos», POS) se listaba 1
solución de 12 y se decía que eran todas. Arreglo:
- quitar una fila con «≤» marca la búsqueda (`perdidos`), y esa marca no se borra al
  encontrar una clave mejor: «todas las soluciones» deja de afirmarse;
- si al final hay marca, menos de `MAX_SOLUCIONES` soluciones y la clave mejoró, se busca
  otra vez desde el mínimo ya demostrado: la dominancia con «≤» solo actúa entonces con la
  lista del mínimo llena. En ese caso, de nuevo 12 soluciones y «todas».

**Resultados** (una medida por función, máquina libre; antes = corte 16 con la misma máquina
en la función de la prueba, y las cifras del corte 12 en las demás):

| 10 variables, semilla | Corte 12 | Corte 17 | Mínimo (literales, términos) | Programación lineal entera |
|---|---|---|---|---|
| 10 (la de R2) | 19,5 s (18,9 s libre) | **2,1 s**, certificada (7 936 nodos) | (1152, 140) | (1152, 140) |
| 11 | 19,9 s | **1,1 s**, certificada | (1142, 140) | (1142, 140) |
| 12 | 1,6 s | **1,3 s**, certificada | (1119, 139) | (1119, 139) |
| 13 | 1,8 s | **1,4 s**, certificada | (1244, 151) | (1244, 151) |
| 14 | 30,9 s, sin certificar | 6,6 s, **sin certificar** (tope de 40 000 nodos); con 400 000 nodos, 274 s y tampoco | — | (1199, 148) |
| 15 | 2,4 s | **1,1 s**, certificada | (1229, 149) | (1229, 149) |
| 16 | 31,1 s, sin certificar | 17,4 s, **certificada** (más de 10 s) | (1163, 144) | no calculado |
| 17 | 2,6 s | **2,1 s**, certificada | (1163, 143) | (1163, 143) |

Sin certificado, el resultado sigue siendo la cobertura voraz verificada (como antes; en la
14, 1283 literales frente al mínimo de 1199 que da la programación lineal entera).

**Evidencia:**
- `test_dl13_rendimiento.py::test_r2_quine_mccluskey_de_10_variables` pasa (antes, xfail estricto);
- `test_dl13_qm_poda.py`: programación lineal entera con 10 variables en las semillas 10, 11,
  12, 13, 15 y 17 (antes 12 y 13); `test_dominancia_no_pierde_empates` (la función de 7
  variables del defecto, 12 soluciones con y sin dominancia) y
  `test_dominancia_igual_que_sin_ella` (48 funciones de 5 a 8 variables: mismo mínimo, ningún
  certificado perdido y mismas soluciones cuando las dos versiones las tienen todas):
  **136 passed**. Con el defecto reintroducido a mano, las dos pruebas nuevas fallan;
- diferencial fuera del repositorio frente al corte 16 (600 funciones de 4 a 8 variables,
  literales y términos, SOP y POS): mismo mínimo cuando las dos certifican, ningún certificado
  perdido, y en las 422 en que las dos tienen todas las soluciones, las mismas soluciones;
- las 12 baterías de pruebas que usan QM, el Karnaugh o el álgebra: **857 passed, 2 xfailed**
  (los dos xfail no son de QM).

**Lo que no cubre:** la función 14 sigue sin certificar y la 16 tarda más de 10 s; no hay
garantía de tiempo para una función cualquiera de 10 variables. Con los criterios de
puertas, entradas y ponderado no cambia nada (no se usa la cota lagrangiana ni la
dominancia).

## 4. Lo que NO está probado

- Diálogos, menús contextuales y textos que solo aparecen tras una acción (los tests miran la
  página tal como se abre).
- La **calidad** de los nombres accesibles (solo que existen) y el uso con un lector de pantalla real.
- La búsqueda de inglés usa una lista finita de palabras: una palabra inglesa que no esté en
  ella no se detecta.
- Rendimiento en un «portátil medio»: todas las cifras son del contenedor de desarrollo, que
  no es esa máquina. El R5 se mide con dos imágenes sintéticas, no con fotos.
- Criterios §18.2: cada «hecho» de la tabla 1.5 vale para los casos sembrados o nombrados,
  no para cualquier entrada. El 9 se audita por estructura y por la prueba de DL-11, no con fotos nuevas. El 12 (suite completa) se ha
  pasado en local y por tandas, con dos versiones del código (§5, «Criterio 12»), no en la CI
  de GitHub. El mínimo por fuerza bruta solo llega a 4 variables: para 5 y 6, el
  «Mínima: coincide» es la palabra de QM del propio motor.
- Lienzo (corte 3): el dibujo simplificado nuevo **no** es idéntico al anterior (antes en
  píxeles, ahora en celdas con transformación); solo se prueba que la caché no queda vieja y
  que los colores de selección y de valores en vivo siguen ahí. Los 50 fps son desplazando
  con la caché válida.
- Cancelación (cortes 3 y 4): en el Álgebra y en síntesis, multisalida y otras
  realizaciones. «Resolver» y «Tus grupos» de Karnaugh, las tablas de verdad y el resto de
  pestañas siguen en el hilo de la interfaz. Que no queden bucles largos sin punto de
  cancelación solo está medido con las funciones de las pruebas: una de álgebra y una
  multisalida. Espresso, multiplexor, decodificador y ROM no tienen puntos de cancelación
  propios; solo se cancelan si pasan por QM.
- Catálogo y coma (corte 9):
  - la prueba de página entera mira lo visible **al abrir** la página. Los textos que solo
    aparecen tras una acción se cubren por el criterio de las llamadas y el trinquete de
    frases, no en ejecución;
  - quedan los mensajes y resultados del dominio (las 144 frases de las vistas pasaron al
    catálogo en el corte 11, §3.11, y los nombres de los registros en el 13, §3.13);
  - no se ha probado un idioma real;
  - los campos de listas aceptan la coma decimal solo desde el corte 13, en pares
    `NOMBRE=valor` y en listas separadas con «;» (§3.13); los números dentro de textos del
    dominio se muestran con punto.
- Guía de usuario (corte 8):
  - la prueba mira que lo citado **exista**, no que la explicación sea correcta, clara o
    completa;
  - no cubre cada calculadora ni cada opción;
  - no la ha leído ningún usuario real.
- Cadenas y números (corte 7):
  - migración **parcial**: ≈ 6 % de los literales de las vistas y nada del dominio;
  - el inventario es un indicador con un criterio fijo, no un recuento exacto;
  - no se ha probado la app con otro idioma real ni con la región de un usuario real;
  - las entradas numéricas no aceptan coma decimal.
- Descripción y valores (corte 6):
  - no se ha probado con un lector de pantalla real (NVDA, Orca) ni la calidad del texto
    leído en voz alta;
  - el texto de un diseño de 5 000 elementos no se ha medido; se rehace solo si la pestaña
    está a la vista;
  - la legibilidad del trazo grueso frente al fino solo está comprobada en los estilos, no
    en un monitor;
  - el diagrama de tiempos (cronograma) y el analizador no se han revisado para este punto.
- Álgebra (corte 5): el filtro de nodos grandes solo cubre las 16 leyes de §3.5; otra ley
  con patrón n-ario no se prueba en nodos de más de 12 operandos. La completitud del filtro
  está comprobada con nodos generados de 5 variables y 13–18 operandos, no demostrada. Los
  tiempos son de 4 funciones al azar, una medida cada una. `test_dl13_cancelar.py` usa la
  función de 8 variables como «lenta»: ahora tarda ~10 s, que sigue bastando para
  cancelarla.
- QM (corte 12): la cota lagrangiana solo se usa con los criterios de literales y de
  términos. Las 10 variables se han medido en 8 funciones al azar (40 % de unos); tras el
  corte 17, 1 de las 8 sigue sin certificar y otra tarda 17,4 s. Con 10 variables, el
  oráculo lineal se ha pasado en 6 funciones (corte 17: 10, 11, 12, 13, 15 y 17) y compara
  solo el mínimo, no la lista de empates (recortada a 64). Los tiempos del corte 17 son de
  una medida por función, con la máquina libre.
- QM (corte 17): la dominancia de filas en los nodos se contrasta con la búsqueda sin ella
  (la del corte 12, que es la que tiene los oráculos de fuerza bruta, Petrick y programación
  lineal entera): 600 funciones al azar de 4 a 8 variables fuera del repositorio y 48 en
  `test_dl13_qm_poda.py`. No hay prueba de que la dominancia sea exacta en toda función;
  el argumento está en el código y en §3.17.
- QM (corte 2): la exactitud de la poda solo está comprobada en las funciones enumeradas o
  generadas en `test_dl13_qm_poda.py`. Con 8 variables el oráculo lineal compara **solo el
  mínimo** (literales y términos, criterio por defecto) en 8 funciones, no la lista de
  soluciones ni los otros criterios. Las cifras de tiempo son de funciones al azar con 40 % de
  unos; las funciones de clase (pocas variables, estructuradas) no se han medido aparte.

- Inglés (corte 24, §3.24):
  - sin revisión de un hablante nativo ni de un profesor; el glosario y la forma son
    comprobaciones de coherencia, no de calidad ni de naturalidad;
  - el vocabulario depende de las frecuencias de `wordfreq`: una palabra española que también
    es frecuente en inglés (o al revés) cuenta como neutra y no se detecta;
  - las 2 795 plantillas se renderizan con campos sintéticos, no con los valores que pone cada
    motor: que el motor las llame con los campos correctos solo está comprobado para las 2 215
    que instancia la batería;
  - el cambio de idioma en Ajustes se aplica al volver a abrir la aplicación; solo hay español
    e inglés;
  - la tarjeta y la lista de módulos de la página de inicio siguen diciendo «Lógica digital»;
  - `str(exc)` de los 6 errores E0 sigue en inglés y los valores entre comillas no se adaptan
    a la región, por diseño.

## 5. Órdenes y resultados

```
OMP_THREAD_LIMIT=4 QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -rxX \
    tests/test_dl13_rendimiento.py tests/test_dl13_accesibilidad_idioma.py \
    tests/test_dl13_carga_equivalente.py
```

Resultado en el contenedor de desarrollo, 2026-12-08: **164 passed, 2 xfailed** (R2 y R4 con
todo a la vista), salida 0, 35 s.

Regresión del arreglo de `from_json`: los 44 ficheros `tests/test_dl*.py` que usan
`DigitalDesign` o `from_json` (sin los de metaestabilidad), con
`OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -q -n 4 …`:
salida 0, 2096 pruebas recogidas sin fallos. La batería completa `tests/test_dl*.py` se lanzó
pero superó el tiempo límite de la sesión y se detuvo: **no** se ha visto terminar. CI de
GitHub y CI local: **no** ejecutados en este corte.

### Corte 2 (2026-12-08)

```
OMP_THREAD_LIMIT=1 python -m pytest -p no:cacheprovider -n 4 tests/test_dl13_qm_poda.py
OMP_THREAD_LIMIT=4 python -m pytest -p no:cacheprovider -s -rxX tests/test_dl13_rendimiento.py -k r2
```

- `test_dl13_qm_poda.py`: **113 passed**, 22 s.
- R2: los dos xfail estrictos esperados. 8 variables: 30/30 certificadas, mediana 0,19 s,
  ≥ 1 s: semillas 1015 (2,1 s), 1025 (7,7 s), 1026 (10,6 s). 10 variables: 22,8 s, sin certificar.
- Regresión: los 36 ficheros `tests/test_dl*.py` que nombran QM, Karnaugh, simplificación o
  mínimos (sin los de metaestabilidad), con `-n 4` y `QT_QPA_PLATFORM=offscreen`: salida 0;
  1847 pasan, 39 omitidas y 9 xfail. No se registró el motivo de las omisiones ni se
  compararon con la línea base.
- `test_architecture.py` y `test_dl_pipeline_lista.py`: pasan.
- **No ejecutados:** la batería completa, la CI de GitHub y la CI local.

### Corte 3 (2026-12-08)

- **Lienzo, cancelación y pruebas nuevas.** 18 ficheros: `test_dl3_*`, editor de tres
  estados, `test_dl7_*`, lienzo de latch y STA, visores y bloques DL-9, imagen e intercambio
  DL-10, `test_dl13_*`. Con `-n 4` y offscreen: **770 passed, 2 xfailed** (los dos R2),
  salida 0, 51 s.
- **Consumidores de QM y del álgebra.** Los 36 ficheros del corte 2 más
  `test_dl13_cancelar.py`: salida 0: 1 856 pasan, 39 omitidas y 8 xfail (uno menos que en el
  corte 2: el R4 dejó de serlo). No se registró el motivo de las omisiones.
- **Rendimiento:**
  - R2 con 8 variables: 30/30 certificadas, mediana 0,15 s, ≥ 1 s solo las semillas 1025
    (1,03 s) y 1026 (2,47 s);
  - R2 con 10 variables: 15,1 s, sin certificar;
  - R4 con todo a la vista: 50,3 fps (XPASS → xfail retirado);
  - R4 a zoom 1: 40,3 fps.
- **No ejecutados:** la batería completa, la CI de GitHub y la CI local.

### Corte 4 (2026-12-08)

```
OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 \
    tests/test_dl2_karnaugh_qm.py tests/test_dl2_ui_karnaugh.py tests/test_dl7_cierre.py \
    tests/test_dl2_cierre.py tests/test_dl13_qm_poda.py tests/test_dl13_cancelar.py
QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -rxX tests/test_dl13_rendimiento.py
```

- Primera orden, antes de las 6 pruebas nuevas: **285 passed**, salida 0, 26 s.
- `test_dl13_cancelar.py` con las nuevas: **14 passed**, 11 s.
- Rendimiento: **6 passed, 2 xfailed** (los dos R2, con las cifras del corte 3).
- **No ejecutados:** la batería completa, la CI de GitHub y la CI local.

### Corte 5 (2026-12-08)

```
OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 \
    <los 36 ficheros de tests/ que nombran simplificar, reducir(, laws o coincidencias> \
    tests/test_dl13_algebra_grande.py tests/test_dl13_cancelar.py tests/test_architecture.py
```

- Primera pasada, antes de actualizar la métrica: 2 fallos, las dos pruebas que fijaban
  33/40 (ahora 38/40, §3.5).
- Después: **2951 passed, 9 skipped, 2 xfailed**, salida 0, 115 s. No se registró el motivo
  de las omisiones.
- **No ejecutados:** la batería completa, la CI de GitHub y la CI local.

### Corte 6 (2026-12-08)

```
OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 -rf \
    tests/test_dl3_*.py tests/test_dl5_tres_estados_editor.py tests/test_dl7_*.py \
    tests/test_dl8b_latch_lienzo.py tests/test_dl8b_sta_lienzo_externas.py \
    tests/test_dl9_visores.py tests/test_dl9_bloques.py tests/test_dl10_imagen.py \
    tests/test_dl10_ui_intercambio.py tests/test_dl13_*.py tests/test_architecture.py
```

- Cuatro pasadas. La primera: **1 failed**, 815 passed y 2 xfailed. **No** se registró qué
  prueba falló.
- Las otras tres: **816 passed, 2 xfailed**, salida 0, unos 92 s.
- Hay, por tanto, una prueba intermitente sin identificar en este conjunto. **Identificada
  en el corte 10** (§3.10): `test_r4_desplazar_a_zoom_1`, 29,6 fps frente a 30 en 1 de 4
  pasadas bajo `-n 4`.
- **No ejecutados:** la batería completa, la CI de GitHub y la CI local.

### Corte 7 (2026-12-08)

```
OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 -rf \
    tests/test_dl13_*.py tests/test_dl1_ui_algebra.py tests/test_dl2_ui_karnaugh.py \
    tests/test_dl3_ui_editor.py tests/test_f8q*.py tests/test_architecture.py \
    tests/test_dl_pipeline_lista.py
```

- **1017 passed, 2 xfailed**, salida 0, 114 s. Incluye las pruebas F8-Q del analizador
  (`waveform.py`, `logic_analyzer.py`).
- **No ejecutados:** la batería completa, la CI de GitHub y la CI local.

### Corte 8 (2026-12-08)

```
QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -q tests/test_dl13_guia_usuario.py
```

**7 passed.** Mutaciones a mano (un control, un límite, una tecla): cada una hace fallar su prueba.

```
OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 -rf \
    tests/test_dl13_*.py tests/test_dl1_ui_algebra.py tests/test_dl2_ui_karnaugh.py \
    tests/test_dl3_ui_editor.py tests/test_architecture.py tests/test_circuits_ci16_guia_usuario.py
```

**451 passed, 2 xfailed** (los dos xfail estrictos de R2), salida 0, 92 s. **No ejecutados:** la
batería completa y la CI de GitHub.

### Corte 9 (2026-12-08)

CI del laboratorio digital: los ficheros de `.github/workflows/digital.yml`, ejecutados aquí
con `-n 4`.

```
OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -n 4 -p no:cacheprovider -rfE <ficheros de digital.yml>
```

- **Antes** (HEAD 1ca21c0, sin el corte): **4571 passed, 39 skipped, 12 xfailed**, salida 0, 29 min 42 s.
- **Después: 4586 passed, 39 skipped, 12 xfailed**, salida 0, 29 min 25 s: las 15 pruebas
  nuevas, mismas omisiones y mismos xfail estrictos.
- Las omisiones son de lo que no hay aquí: espresso sin instalar (2) y el zip oficial de
  6.004 de 2009 de DL-11 (37).

Otras áreas que tocan las vistas (F8-Q del analizador, `test_digital_editor`, CI-16 de
Circuitos, UX, producto, arquitectura), con `-o addopts="" -n 4`:
- **1421 passed, 3 skipped, 4 errors**;
- los 4 errores son del fixture de `test_circuits_ci16_guia_usuario.py`: «QMenu already
  deleted» cuando `test_circuits_ci16_literales.py` corre antes en el mismo proceso;
- **ya ocurre en HEAD sin este corte** (comprobado con `git stash`: 295 passed, 4 errors);
- es de otro laboratorio: no se toca aquí; queda anotado como tarea aparte.

**Nota de método.** Con el `-q` de `pyproject.toml` más otro `-q`, pytest no imprime el
resumen de fallos aunque se pida `-rf`. Las comprobaciones de este corte se hicieron con
`-o addopts=""` o sin `-q`. El fallo «sin identificar» del corte 6 pudo quedarse sin nombre
por esto.

**No ejecutados:** la batería completa del proyecto y la CI de GitHub.

### Corte 10 (2026-12-08)

CI del laboratorio digital: los ficheros de `.github/workflows/digital.yml` (con los tres
nuevos), aquí con `-n 4`:

```
OMP_THREAD_LIMIT=1 QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -n 4 -p no:cacheprovider -rfEs <ficheros de digital.yml>
```

- **1 failed, 4765 passed, 39 skipped, 12 xfailed**, salida 1, 31 min 21 s. Las omisiones
  son las mismas 39 del corte 9.
- El fallo lo causó este corte: `test_r4_desplazar_con_todo_a_la_vista`, con 2 870 pintados
  en vez de 5 000. Las 3 tandas de `_fps` desplazaban el triple y parte del diseño salía de
  la vista. Arreglado: cada tanda vuelve al punto de partida. Después, 3 pasadas de R4 en
  serie: 36–39 fps a zoom 1 y 48–50 fps con los 5 000 a la vista.
- Esa pasada larga se lanzó **antes** de los últimos cambios del corte: tiempos y límites de
  `test_dl13_criterios_182.py`, coma de las calculadoras, filas nuevas de la guía y el
  arreglo de `_fps`. Los ficheros afectados, de nuevo con `-n 4` (rendimiento, criterios,
  textos y región, guía, flujo, accesibilidad, manifiesto, calculadoras de DL-6,
  arquitectura): **271 passed, 2 xfailed**, salida 0. **No** se ha repetido la pasada
  entera con la versión final.

Otras áreas que usan `digital_verif` o el motor F8-Q (`test_e0*`, `test_e01*`, `test_f8q*`,
`test_digital_editor*`), con el commit certificado disponible: **947 passed**, salida 0.

**No ejecutados:** la batería completa del proyecto (criterio 12) y la CI de GitHub.

### Cortes 11 y 12 (2026-12-08)

En una copia de trabajo aparte (la suite completa del criterio 12 corría a la vez sobre el
commit del corte 10, con `-n 4` en los mismos 4 núcleos: los tiempos están cargados).

```
QT_QPA_PLATFORM=offscreen OMP_THREAD_LIMIT=1 PYTHONPATH=src python -m pytest -n 2 -o addopts="" -p no:cacheprovider -q \
  tests/test_dl13_textos_regional.py tests/test_dl13_guia_usuario.py tests/test_dl13_accesibilidad_idioma.py \
  tests/test_dl13_flujo_ui.py tests/test_dl13_flujo_teclado.py
```
Corte 11: **58 passed**, salida 0 (`test_dl13_textos_regional.py` solo: 44 passed).

```
QT_QPA_PLATFORM=offscreen OMP_THREAD_LIMIT=1 PYTHONPATH=src python -m pytest -n 2 -o addopts="" -p no:cacheprovider -q \
  <los 8 ficheros de tests/ que importan qm> tests/test_dl13_guia_usuario.py tests/test_dl13_criterios_182.py
QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest -o addopts="" -p no:cacheprovider -q -s tests/test_dl13_rendimiento.py -k r2
```
Corte 12:
- **880 passed, 2 xfailed**, salida 0. Antes de ajustar las dos pruebas de cancelación
  (§3.12) fallaban esas dos: sus funciones ya acababan antes del segundo aviso;
- R2: 8 variables **passed** (30/30, mediana 0,15 s, máximo 0,41 s); 10 variables
  **xfailed** (certificada en 19,4 s);
- con la versión en enteros, las pruebas de QM más `test_dl0_boolean.py`, guía y criterios:
  **1012 passed, 2 xfailed**;
- diferencial de 400 funciones frente al corte 3, con la versión en enteros: 355 iguales,
  40 recortadas a 64 con el mismo mínimo, 5 certificadas de nuevo (comprobadas con HiGHS) y
  ninguna otra diferencia;
- `ruff` sin avisos nuevos en los ficheros cambiados. `mypy` de `qm.py`: el mismo único
  error que ya había (línea de la multisalida, `cubiertos` sin anotar).

**No ejecutados** con estos dos cortes: la CI del laboratorio digital entera, la batería
completa del proyecto y la CI de GitHub.

### Criterio 12: la suite completa (2026-12-09)

Toda `tests/` (1 084 ficheros) en 10 tandas de ficheros consecutivos, con `-v` para que cada
fallo quede con su nombre aunque el contenedor se reinicie (se reinició dos veces; un primer
intento entero, sobre el corte 10, se perdió al 97 % sin el resumen final):

```
QT_QPA_PLATFORM=offscreen OMP_THREAD_LIMIT=1 python -m pytest -n 4 -o addopts="" -p no:cacheprovider -v -rfE <ficheros de la tanda>
```

| Tanda | Resultado | Duración |
|---|---|---|
| 1 | 3 572 passed, 270 skipped | 7 min |
| 2 | 2 547 passed, 97 skipped, 3 xfailed | 35 min |
| 3 | 2 450 passed, 418 skipped, 1 xfailed | 4 min |
| 4 | 2 254 passed, 61 skipped | 58 min |
| 5 | **1 failed**, 1 890 passed, 19 xfailed | 73 min |
| 6 | **1 failed**, 1 981 passed, 7 skipped, 75 xfailed | 3 min |
| 7 | 5 769 passed, 47 skipped, 10 xfailed | 32 min |
| 8 | 4 828 passed, 11 skipped | 3 min |
| 9 | 4 415 passed, 1 skipped | 2 min |
| 10 | 2 558 passed, 9 skipped | 12 min |

Total: **32 264 passed, 921 skipped, 108 xfailed, 2 failed** (33 295). Los dos fallos los causó
DL-13 y están arreglados:
- `test_circuits_ci_r_sin_referencias.py::test_sin_referencias_a_domain_engineering`: el
  manifiesto F8-Q del corte 10 guarda las rutas del commit certificado, anteriores al
  renombrado. Pasa a las excepciones con su motivo, como `f8q_intacto.py` (d1e5f2ea);
- `test_dl0_boolean.py::test_paquete_digital_puro_y_sin_float`: la cota lagrangiana del corte
  12 usaba `float`. Ahora se calcula en enteros (5b9e1e65, §3.12).

Los dos ficheros, de nuevo con los arreglos: **134 passed**.

**Límites de esta pasada:**
- las tandas 1 a 6 corrieron con f315c493 (cortes 11 y 12, cota en `float`) y las 7 a 10
  con 5b9e1e65 (cota en enteros). Lo que cambió entre medias (`qm.py` y una excepción de
  prueba) se volvió a pasar aparte: las pruebas de QM, `test_dl0_boolean.py`, la guía y los
  criterios dieron 1 012 passed, 2 xfailed;
- las 921 omitidas y los 108 xfail son los que las pruebas declaran (herramientas externas
  ausentes, rendimiento no cumplido…); no se han revisado uno a uno en esta pasada;
- es en local; la CI de GitHub no se ha comprobado.

### Criterio 12, segunda pasada: con el corte 16 (2026-12-09)

La misma orden, en 10 tandas, toda con 06c0b8a0 (cortes 13 a 16):

| Tanda | Resultado | Duración |
|---|---|---|
| 1 | 3 572 passed, 270 skipped | 8 min |
| 2 | 2 553 passed, 97 skipped, 3 xfailed | 27 min |
| 3 | 2 444 passed, 418 skipped, 1 xfailed | 5 min |
| 4 | 2 283 passed, 61 skipped | 54 min |
| 5 | cortada a los 90 min (`timeout 5400`) en `test_circuits_laplace_tramos_ondas.py::test_sffm_lento_sobre_el_clamp_con_condensador` (~37 min, marcada `slow`): 1 861 passed, 19 xfailed, 0 failed | 90 min |
| 5 bis | las 178 pruebas sin línea de resultado reconocible en el log de la tanda 5 (incluida la SFFM; las demás tienen espacios en su id y ya habían corrido): 173 passed, 5 xfailed | 20 min |
| 6 | 2 003 passed, 7 skipped, 75 xfailed | 3 min |
| 7 | **1 failed**, 5 867 passed, 47 skipped, 10 xfailed | 34 min |
| 8 | 4 828 passed, 11 skipped | 4 min |
| 9 | 4 415 passed, 1 skipped | 2 min |
| 10 | 2 558 passed, 9 skipped | 14 min |

Contando cada prueba una vez (la tanda 5 deja 1 880 con resultado; la SFFM, de la 5 bis):
**32 385 passed, 921 skipped, 108 xfailed, 1 failed** (33 415). El fallo lo causó DL-13 y
está arreglado: `test_dl_pipeline_lista.py::test_pipeline_digital_lista_todas_las_pruebas_dl`,
porque `test_dl13_privacidad_entradas.py` (corte 14) no estaba en la orden de pytest de
`.github/workflows/digital.yml`. Añadido (599bbd0b); la prueba, de nuevo: 1 passed.

**Límites:** en local; la CI de GitHub no se ha comprobado. Las omitidas y los xfail son los
que declaran las pruebas y no se han revisado uno a uno.

## 6. Siguientes cortes propuestos

1. QM de 10 variables: con `scipy` instalado, las 8 funciones medidas, certificadas en menos de
   5 s (corte 25, §3.25; la 14 y la 16, por HiGHS). Sin `scipy`, sigue **parcial**, como en el
   corte 17 (§3.17): la de la prueba en ~2 s y 6 de
   8 funciones medidas en < 10 s; la 16 tarda 17,4 s y la 14 no se certifica. Antes (corte
   12): la de la prueba tardaba ~20 s (objetivo < 10 s). Medido: con la poda «≥» (solo demostrar el
   mínimo, sin buscar empates) los nodos no bajan, así que separar en dos fases no ayuda; el
   coste está en el propio cálculo por nodo (~1 ms en Python). La dominancia dentro de cada
   nodo se hizo en el corte 17. Quedan, para la 14 y la 16: dominancia de columnas en los
   nodos, cortes o un solver lineal o entero, que hoy no es dependencia de la app.
2. ~~Álgebra con 8 variables: 192 s y `EXPRESSION_LIMIT`~~: hecho en el corte 5 (§3.5).
3. ~~Descripción textual del circuito; `0/1/X/Z` no solo por color~~: hecho en el corte 6 (§3.6).
4. Cadenas centralizadas y formato regional: **parciales** (cortes 7 y 9, §3.7 y §3.9).
   Falta:
   - ~~convertir en plantillas las 144 frases sueltas de las vistas~~: hecho en el corte 11 (§3.11);
   - ~~los nombres de los registros del dominio y de la aplicación~~: hecho en el corte 13
     (§3.13); ~~coma decimal en listas~~: hecho en el corte 13 para pares y listas con «;»;
   - ~~la descripción textual del circuito~~: hecha en el corte 16 (§3.16);
   - un catálogo para los demás mensajes, pasos y resultados del dominio, que los entregue
     sin texto armado y con los números como datos (para mostrarlos con la región): el
     mecanismo y las calculadoras con decimales, hechos en el corte 18 (§3.18); el resto de
     las calculadoras y sus errores, en el corte 19 (§3.19); quedan 1 698 textos (trinquete),
     los más visibles en el análisis temporal, la secuencial y QM/Karnaugh;
   - ~~los textos en inglés~~: hechos en el corte 23 (§3.23); el idioma se elige desde
     Ajustes generales desde el corte 24 (§3.24). Falta revisión de un hablante nativo, cambiar
     de idioma sin reabrir la aplicación y más idiomas.
5. ~~Documentación de usuario~~: hecho en el corte 8 (§3.8), `DIGITAL_GUIA_USUARIO.md`.
6. ~~Auditoría de §18.2~~: hecha en el corte 10 (§3.10); el criterio 12 (suite completa), en local tras los cortes 11 y 12.
   Certificación final: tras DL-11 esquemas y la decisión sobre Ollama.
7. ~~Auditar entradas hostiles, privacidad y fuentes~~: hecho en el corte 14 (§3.14); fuentes
   **parcial**: un ajuste de tamaño de letra sería del tema común de la app.
