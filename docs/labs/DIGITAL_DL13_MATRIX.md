# DL-13 «Pulido y certificación» — matriz de alcance (corte 1)

Fase DL-13 de `DIGITAL_DESIGN_LAB.md` §19: accesibilidad (§16.1), localización (§16.2),
rendimiento (§16.3), seguridad (§17), criterios globales (§18.2), documentación de usuario y
certificación final.

**Estado: corte 1 hecho; la fase NO está terminada ni certificada.** Este corte mide y corrige
lo que se podía comprobar de forma automática en la página «Diseño digital»: nombres accesibles,
textos en inglés y rendimiento. Quedan objetivos de rendimiento sin cumplir (QM de 8 variables,
fps con todo a la vista), varias partes de §16 sin hacer, la documentación de usuario y la
certificación final, que además depende de lo que falta de DL-11 (esquemas desde imagen) y de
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
| Descripción **textual** del circuito para lectores de pantalla | — | — | **pendiente** |
| `0/1/X/Z` distinguibles **no solo por color** | — | — | **no auditado** |
| Alto contraste y daltonismo | `ui/theme.py`, `ui/vision_color.py` (comunes a la app) | pruebas de UX de la app | existía (no específico de digital; no auditado en el lienzo digital) |
| Fuentes escalables | — | — | **no auditado** |
| Reducción de movimiento | `ui/motion.py` | `tests/test_ux_motion.py` | existía (común a la app) |
| Tablas y pasos como texto navegable | tablas `QTableWidget`/texto en DL-0/DL-1 | `test_dl1_ui_algebra.py` | existía (no auditado de forma exhaustiva) |
| Lector de pantalla real | — | — | **no probado** (solo el árbol de `QAccessible` en modo offscreen) |

### 1.2 Localización (§16.2)

| Punto | Implementación | Prueba | Estado |
|---|---|---|---|
| Ningún texto visible en inglés en la página digital | corregidos: flechas de las pestañas («Scroll Left/Right» de Qt → «Pestañas anteriores/siguientes»), «digests» → «huellas», nombre del editor de asignación | `test_dl13_accesibilidad_idioma.py::test_ningun_texto_visible_en_ingles` (930 textos medidos: texto, tooltip, marcador, nombre y descripción accesibles, pestañas, elementos de listas, cabeceras) | **hecho** con la lista de palabras de la prueba; excepciones documentadas en la prueba (`pull-up`, `pull-down`, identificadores de formato, `push`/`pop`, `pre`/`post`, códigos en MAYÚSCULAS del motor certificado) |
| Mensajes de dominio sin inglés | DL-0/DL-1 | `test_dl0_boolean.py::test_mensajes_sin_ingles`, `test_dl1_ui_algebra.py::test_nombres_accesibles_y_textos_en_espanol` | existía |
| Cadenas centralizadas en un único sitio; preparado para añadir inglés | — (las cadenas están en cada vista) | — | **pendiente** |
| Números con la configuración regional en la presentación | — | — | **pendiente** |

### 1.3 Rendimiento (§16.3)

Medido en el contenedor de desarrollo (no es el «portátil medio» del documento), con
`tests/test_dl13_rendimiento.py` (marca `perf`; las metas **no** se relajan para ponerlas en verde:
lo que no cumple es `xfail(strict=True)`, de modo que si un día cumple la prueba falla y obliga a
actualizar la matriz).

| Operación | Objetivo | Medido | Estado |
|---|---|---|---|
| Tabla de verdad de 16 variables | < 1 s | 2,2 ms | **hecho** (`test_r1_*`) |
| Quine-McCluskey de 8 variables | < 1 s | 125 s y sin certificar (supera `MAX_PETRICK`; resultado voraz) | **medido, no cumple** (`test_r2_*`, xfail estricto; se mata a los 10 s) |
| QM de 10 variables con progreso y cancelación | < 10 s | — | **pendiente** (no hay progreso ni cancelación en QM) |
| Simulación de 100 000 eventos | < 2 s | 101 100 eventos en 0,53 s | **hecho** (`test_r3_*`) |
| Lienzo de 5 000 elementos, desplazar a zoom 1 | ≥ 30 fps | 39–41 fps | **hecho** (`test_r4_desplazar_a_zoom_1`) |
| Lienzo de 5 000 elementos con todo a la vista | ≥ 30 fps | 17,5 fps | **medido, no cumple** (`test_r4_desplazar_con_todo_a_la_vista`, xfail estricto) |
| Reconocimiento de imagen local | < 10 s; barra de progreso | 2,9 s (tabla) y 3,4 s (Karnaugh dibujado) | **parcial**: el tiempo cumple en esas dos imágenes sintéticas (`test_r5_*`); la barra es de actividad, no de porcentaje |
| Carga de un diseño de 5 000 elementos | < 1 s | antes 1,22–1,32 s → ahora **0,07 s** | **hecho** (`test_r6_*`) tras el arreglo de §3 |

### 1.4 Seguridad y privacidad (§17)

| Punto | Implementación | Prueba | Estado |
|---|---|---|---|
| Lector de expresiones propio, nunca `eval` | `domain/digital/boolean` | `grep eval(` en código digital: 0 | existía |
| Topes de tamaño de ficheros | `MAX_TRACE_FILE_BYTES`, `LI.MAX_IMAGEN`, `MAX_ELEMENTS` | pruebas de DL-3/DL-10/DL-11 | existía |
| Exportación: nombres saneados, sin sobrescribir sin confirmar | `digital_intercambio.escribe_fichero` | pruebas DL-10 | existía |
| Imágenes solo locales (D1) | Tesseract/OpenCV locales | `test_architecture.py` (capas) | existía; **Ollama no instalado**: el aviso por host no local no se ha probado con él |
| Oráculos externos sin shell, con tiempo máximo y directorio temporal | `application/digital_externos.py` (`subprocess.run` con lista de argumentos, `timeout`) | `test_dl10_externos.py::test_tiempo_agotado_es_error` | existía |
| Entradas hostiles (JSON profundo, BLIF malicioso, imágenes corruptas) | — | pruebas dispersas por fase | **no auditado** en conjunto |
| Sin telemetría; sin compartir sin acción explícita | — | — | **no auditado** |

### 1.5 Criterios globales (§18.2)

Este corte **no** ha auditado los doce criterios. Se dejan enlazados a la matriz de su fase,
sin afirmar más de lo que esas matrices dicen.

| # | Criterio | Dónde está la evidencia | Estado en DL-13 |
|---|---|---|---|
| 1 | ≤ 6 variables con pasos verificados que coinciden con QM/Karnaugh | DL-1, DL-2 | no auditado |
| 2 | Ninguna demostración sin comprobar | DL-1 | no auditado |
| 3 | N puertas: dibujar, simular, comprobar, explicar | DL-3, DL-4, DL-7 | no auditado |
| 4 | Tabla desde expresión y desde circuito coinciden | DL-0, DL-4 | no auditado |
| 5 | Flujo completo en la UI sin salir de la página | — | no auditado |
| 6 | Deterministas con digest | varias | no auditado |
| 7 | Calculadoras exactas y verificadas por método alterno | DL-6 | no auditado |
| 8 | F8-Q y motor certificado intactos (manifiesto SHA-256) | `CIRCUITS_LAB.md` CI-R.2 | no auditado |
| 9 | Imagen nunca simula sin confirmación y publica su exactitud | DL-11 (`DIGITAL_DL11_MATRIX.md`) | no auditado aquí; DL-11 sin esquemas |
| 10 | Flujo principal solo con teclado | DL-3 | parcial (ver 1.1) |
| 11 | Toda la UI en español, con prueba automática | `test_dl13_accesibilidad_idioma.py` | **hecho** para la página digital tal como se abre (ver 1.2 y §4) |
| 12 | La suite completa pasa | CI | no comprobado en este corte |

### 1.6 Documentación de usuario y certificación final

| Punto | Estado |
|---|---|
| Documentación de usuario del laboratorio digital | **pendiente** |
| Certificación final | **pendiente**: requiere cerrar lo anterior, DL-11 esquemas (sin empezar) y que el usuario decida sobre Ollama y sobre el «umbral acordado» de §13.5 |

## 2. Recuento

Una fila por punto de las tablas 1.1–1.6.

| | Nº |
|---|---|
| Puntos inventariados | 42 |
| Hechos en este corte (con prueba) | 7: nombres accesibles, textos en español, R1, R3, R4 a zoom 1, R6, criterio 11 |
| Medidos y no cumplen | 2: R2 (QM 8 variables), R4 con todo a la vista |
| Parciales | 2: R5 (tiempo cumple; barra de actividad, no de porcentaje), criterio 10 |
| Existían (fases anteriores o comunes a la app) | 10 |
| Pendientes | 6 |
| No auditados / no probados / no comprobados | 15 |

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

## 4. Lo que NO está probado

- Diálogos, menús contextuales y textos que solo aparecen tras una acción (los tests miran la
  página tal como se abre).
- La **calidad** de los nombres accesibles (solo que existen) y el uso con un lector de pantalla real.
- La búsqueda de inglés usa una lista finita de palabras: una palabra inglesa que no esté en
  ella no se detecta.
- Rendimiento en un «portátil medio»: todas las cifras son del contenedor de desarrollo, que
  no es esa máquina. El R5 se mide con dos imágenes sintéticas, no con fotos.
- Los criterios §18.2 marcados «no auditado».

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

## 6. Siguientes cortes propuestos

1. QM: cobertura mínima exacta por ramificación y poda en lugar de Petrick con absorción
   cuadrática; objetivo < 1 s certificado a 8 variables, progreso y cancelación a 10.
2. Lienzo con todo a la vista ≥ 30 fps (nivel de detalle al alejar).
3. Descripción textual del circuito para lectores de pantalla; `0/1/X/Z` no solo por color.
4. Cadenas centralizadas y formato regional de números.
5. Documentación de usuario.
6. Auditoría de §18.2 y certificación final (tras DL-11 esquemas y la decisión sobre Ollama).
