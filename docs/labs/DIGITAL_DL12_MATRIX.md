# Diseño Digital, fase DL-12 (ejercicios y persistencia): matriz de trazabilidad

Fecha: 2026-12-06. Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Proyectos, versionado, autoguardado, tipo de
pregunta "circuito digital", corrector por equivalencia, generador sembrado, enlace con
maestría». El detalle está en §15.1–§15.4.

**Estado: implementada en todo el alcance de §15.1–§15.4 y probada en local en Linux.**
Cada elemento tiene implementación y pruebas (§2). Eso **no** demuestra que sea correcta
en general (§4). La CI de GitHub no se ha ejecutado (facturación de la cuenta). Tampoco
hay pruebas en Windows ni en macOS.

## 1. Comprobaciones (local, Linux, Python 3.13)

| Orden | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider tests/test_dl12_*.py tests/test_architecture.py` (antes del último corte) | 245 passed: corrector 59, generador y maestría 36, validación oficial combinacional 35, contenidos 27, secuencial 22, proyectos 21, UI 13, adaptativo 6, banco 6, validación oficial secuencial 6, arquitectura 14. El último corte añadió 3 pruebas (comparación secuencial ×2 y buses) más los cambios en las de UI; esas pasan en la orden de la fila siguiente |
| La misma orden con `test_dl12_proyectos.py`, `test_dl12_secuencial.py` y `test_dl12_ui_ejercicios.py` tras el último corte | pasa (código 0) |
| Núcleo tocado (banco D6, corrector F9, práctica, migraciones): `tests/test_d6_question_bank.py`, `test_f9_*.py`, `test_f11_adaptive.py`, `test_f12_tutor.py`, `test_practice_service.py`, `test_ux_practice.py`, `test_migration.py`, `test_persistence.py`, `test_circuits_ci15_*` y `test_circuits_ci6_enlaces_bd.py`, junto con las de DL-12 | 462 passed en la primera tanda; `test_migration.py` pasa tras corregir la cuenta de migraciones (§3) |
| Suite completa del repositorio, en dos mitades (`QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -n 4 <ficheros de la mitad>`, en un *worktree* limpio) | Mitad 1, sobre `2303a4b`: 2 failed, el resto pasa. Las 2 son anteriores a DL-12 y están corregidas en `a36a76e`: `test_circuits_ci16_contraste` (relleno de resaltado con `warning_bg`) y `test_ux_dialogs` (`QMessageBox` en la pestaña de intercambio). Mitad 2, sobre `a36a76e`, interrumpida con SIGINT al ~94 % tras 5432 s: 5 failed, 15 695 passed, 573 skipped, 44 xfailed. Las 5: (a) `test_dl0_validacion_oficial_mit6004.py::test_catalogo_sincronizado`, causada por DL-12 (las filas secuenciales nuevas no se contaban), ya corregida; (b) `test_theme_no_hex.py`, por el color literal `LUZ` de los visores (DL-9), ya corregida con el token `error_ink`; (c) `test_dl3_ui_editor.py::test_minimapa_aparece_y_recentra`, que pasa sola: **inestable con carga**, sin corregir; (d, e) `test_circuits_ci4_cierre_ui.py::test_el_latex_compila[iec|ansi]`, porque falta `circuitikz.sty` en este contenedor: es del entorno y del Lab de Circuitos, no se toca. El ~6 % que no llegó a ejecutarse: ver la fila siguiente |
| Cola de la mitad 2 | COLA_PENDIENTE |
| CI local (`tools/ci_local.py`, trabajo de Linux de `digital.yml` en Docker) | la última vez, sobre `7d77bb8`: código 0; 3694 passed, 0 skipped, 10 xfailed. **No se ha repetido** con los cortes posteriores |
| Validación oficial combinacional (regla 11): `tests/test_dl12_validacion_oficial.py` | 32 casos de MIT 6.004: 32 coinciden, 0 discrepan, 0 sin soporte |
| Validación oficial secuencial (regla 11): `tests/test_dl12_validacion_oficial_seq.py` | 4 en alcance (MIT 6.004 T07-P2C; Harris & Harris 3.23, 3.25 y 3.27): 4 coinciden, 0 discrepan, 0 sin soporte. Hay 1 excluido: HH2E-3-29, cuya solución se contradice a sí misma. Catálogo: `DIGITAL_VALIDACION_OFICIAL.md` |
| Mutación manual (scripts de un solo uso fuera del repositorio) | Servicio de proyectos: 15/15. Corrector secuencial: 12/12. Contenidos: 17/17. Diferencias en el lienzo: 7/7. Comparación secuencial: 5/5. Corrector F9 `digital_circuit`: 13/15; las 2 restantes son equivalentes en el veredicto (los guardas de forma del circuito repiten lo que ya cubre el `except`, y solo cambia el texto del motivo). Validador del banco: 5/6; la restante es equivalente, porque `cargar` ya rechaza lo que no es un objeto |
| Búsqueda de empates de «mínima» en 4 variables: `python tests/herramientas/empates_minima_4v.py` | Sin indiferentes, 0 de 65 534 funciones. Con indiferentes, 1920 de los 3^16 pares. La mutación «mínima comparando solo literales» **no** es equivalente en 4 variables: la detecta `test_minima_exige_tambien_los_terminos_con_indiferentes` |

## 2. Matriz: alcance → implementación → pruebas → estado

| § | Elemento | Implementación | Pruebas / evidencia | Estado |
|---|---|---|---|---|
| 15.1 | Diseños guardados en proyectos | `infrastructure/digital_store.py`, migración 033, `application/digital_proyectos.py` | `test_dl12_proyectos.py` | hecho. Tablas propias, no `engineering_projects`, para no cambiar la Lab de Circuitos |
| 15.1 | Versionado ligero con nota | `guarda`, `anota`, `versiones`; sha256 comprobado al abrir | `test_guardar_versiona_solo_si_cambia`, `test_version_alterada_falla_cerrado`, `test_restaurar_no_reescribe_el_historial` | hecho |
| 15.1 | Autoguardado y recuperación tras un cierre inesperado | `autoguarda`; temporizador de 60 s en la pestaña; transacciones `BEGIN IMMEDIATE` | `test_autoguardado_intervalo_y_limite`, `test_recuperacion_tras_cierre_desde_otra_instancia`, `test_recuperacion_tras_matar_el_proceso_a_mitad` (SIGKILL real a un proceso escritor en 8 instantes al azar; después, `integrity_check`, el sha256 de cada versión y el diseño recuperado) | hecho. Los instantes son una muestra, no todos |
| 15.1 | Borrar y recuperar; duplicar, renombrar, mover | `borra`, `recupera`, `duplica`, `renombra`, `mueve`, `renombra_proyecto` | `test_borrar_y_recuperar`, `test_duplicar_renombrar_mover`, `test_renombrar_sobre_un_borrado_con_historial_no_mezcla`, `test_transaccion_atomica` | hecho |
| 15.1 | Comparar dos versiones | `compara_disenos`: diferencia estructural. Para la función: tabla completa en combinacional (buses por bits) o FSM desde el estado inicial en secuencial (`fsm_de_esquema` + `fsm.distinguir`, con la secuencia más corta como contraejemplo). Da `sin_verificar` si no se puede decidir | `test_comparacion_estructural`, `test_equivalencia_frente_al_oraculo`, `test_equivalencia_con_buses`, `test_comparar_disenos_secuenciales_frente_al_oraculo` (oráculo de ecuaciones características hasta 6 pasos; 10 equivalentes y 45 distintos por plantilla), `test_comparar_secuencial_sin_verificar_cuando_no_se_decide` | hecho. Si un diseño es secuencial y el otro no, el resultado es `sin_verificar` |
| 15.1 | Diferencia visual en el lienzo | «Diferencias en el lienzo»: abre el diseño en el editor y marca con `canvas.resaltar` lo añadido o cambiado y los destinos de los cables nuevos. Del lado de la versión marca lo quitado o cambiado | `test_diferencias_en_el_lienzo_del_panel` (con el panel real: elementos nuevos, movidos y recableados; los dos lados; sin cambios) | hecho. Lo quitado solo se ve abriendo la versión: el estado actual no lo tiene |
| 15.1 | El proyecto contiene expresiones, bancos de pruebas, FSM, informes y calculadoras | Migración 035 (`digital_project_items`). `guarda_contenido` valida cada tipo con el formato de su pestaña (parser booleano, `testbench.leer_csv`, `Diagrama.desde_json`, `digital_informe.FORMATOS`, `digital_calc`) y lo guarda con sha256, que se comprueba al abrir. `prueba` (banco sobre un diseño, F8-Q), `recalcula`, `guarda_informe`. En la pestaña: «Otros contenidos»; una FSM se abre en «Secuencial» | `test_dl12_contenidos.py` (27: cada tipo de ida y vuelta, 21 entradas inválidas, contenido alterado, banco contra una tabla escrita a mano, calculadora sobre el circuito, arrastre al renombrar y borrar), `test_otros_contenidos_desde_la_pestana` | hecho. **Límite**: los contenidos no tienen historial de versiones (solo lo tienen los diseños). Las calculadoras se guardan como entrada y se recalculan, sin guardar el resultado |
| 15.2 | Enlace con asignaturas y temas | `crea_proyecto`, `enlaza`; con el repositorio académico, la asignatura tiene que existir y el tema tiene que ser suyo | `test_proyecto_enlazado_y_validado`, `test_enlace_con_asignatura_y_tema_existentes` | hecho |
| 15.2 | Abrir ejercicios del banco en el laboratorio | En la pestaña: `abrir_ejercicio`, «Siguiente nuevo», «Siguiente según mis resultados». En el banco general: tipo `digital_circuit` (fila 15.3) | `test_ejercicio_del_banco`, `test_siguiente_nuevo_y_adaptado_guardan_intentos`, `test_dl12_banco.py` | hecho |
| 15.2 | Correlación con la maestría | evidencia F9 → `MasteryService.apply_evidence`; conceptos `c:00001`–`c:00007` (incluidos contador y detector) | `test_evidencia_llega_a_la_maestria`, `test_la_pestana_esta_en_el_panel_y_mueve_la_maestria`, `test_servicio_y_maestria` | hecho |
| 15.3 | Tipo de pregunta «circuito digital» en el motor de evaluación general | `digital_circuit` en `domain/question_bank.py`: el ejercicio va como texto JSON canónico, para no chocar con `MAX_DEPTH`. Corrector F9 `_correct_digital`: `digital_correct`/`digital_incorrect`/`digital_constraint`; lo ilegible da `needs_review`. Formulario de práctica (expresión o JSON del diseño) | `test_dl12_banco.py` (validación, veredictos, ilegibles, formulario, intento de práctica de extremo a extremo) | hecho para ejercicios **combinacionales**. Los secuenciales no entran en el banco: corregirlos exige simular, y el dominio no puede (capas). Se corrigen en el laboratorio |
| 15.3 | Equivalencia con la solución; restricciones; veredicto, contraejemplo y pistas | `domain/digital/ejercicios.py`; secuencial en `application/digital_ejercicios_seq.py` | `test_dl12_corrector.py`, `test_dl12_secuencial.py`; 32 + 4 casos oficiales | hecho (combinacional ≤ 10 variables; secuencial ≤ 10 bits entre biestables y entradas) |
| 15.4 | Generador sembrado y reproducible; dificultad 1–3; solución paso a paso | `domain/digital/generador.py` (5 plantillas combinacionales); `digital_ejercicios_seq.generar` (contador y detector). La solución pasa por el corrector antes de entregarse | `test_dl12_generador_maestria.py`, `test_solucion_generada_correcta_segun_el_oraculo`, `test_generador_no_entrega_si_el_corrector_rechaza` | hecho |
| 15.4 | Contador módulo M, FSM | plantillas `contador` y `detector` | `test_dl12_secuencial.py` (oráculo propio + mutantes), validación oficial secuencial | hecho |
| 15.4 | No repetir lo ya entregado | migración 034; `siguiente` busca, entre las semillas `base:k`, un ejercicio de contenido nuevo (`contenido_de`, sin id ni solución) y, si no queda ninguno, falla cerrado con «no quedan» | `test_no_repite_contenido_y_se_agota_sin_repetir`, `test_misma_funcion_con_otra_semilla_es_el_mismo_ejercicio` | hecho. El nivel 1 del detector tiene solo 2 ejercicios distintos y el del contador 3: se agotan enseguida, y está probado que se agotan sin repetir |
| 15.4 | Dificultad adaptativa | `domain/digital/adaptativo.recomienda` (regla determinista: repasa el último fallo, si no, la plantilla menos practicada; sube o baja de nivel tras dos aciertos o dos fallos). Con una pista ≥ 2, un acierto no cuenta como éxito | `test_regla_frente_al_oraculo_exhaustivo` (los 219 661 historiales de hasta 3 intentos con 2 plantillas), `test_intentos_y_siguiente_adaptado` | hecho. La regla es una decisión de diseño, no está validada con alumnos |
| — | UI | `ui/digital_ejercicios_view.py`; pestaña en `logic_analyzer.py` | `test_dl12_ui_ejercicios.py` (offscreen) | hecho. Los diálogos de fichero no se prueban |
| — | Capas | el oráculo externo pasa a `application/digital_externos.py`; la UI construye los servicios con las fábricas de aplicación | `tests/test_architecture.py` | hecho |

## 3. Defectos encontrados

- Corrector: `niveles` contaba puertas muertas. Corregido.
- Servicio de ejercicios: un JSON sin `mode` lanzaba `KeyError`. Ahora da «ilegible».
- Evidencia F9: faltaba `items`. Corregido, con prueba de extremo a extremo.
- Proyectos: renombrar sobre un nombre borrado mezclaba historiales. Hay regresión.
- Corrector secuencial: un bucle combinacional daba `DomainError` sin capturar. Ahora da «ilegible». La comparación secuencial lo trata igual y da `sin_verificar`.
- La afirmación previa «la mínima solo en literales es equivalente» era falsa en 4 variables con indiferentes. Hay regresión.
- Capas (`test_architecture.py`): la UI importaba la infraestructura (DL-12) y el dominio lanzaba procesos (`externos.py`, DL-10). Las dos cosas están corregidas.
- `test_single_primary.py` tenía una lista de pestañas vieja, que ya fallaba antes de DL-12. Corregida.
- `test_migration.py` fijaba 32 migraciones: 033 y 034 de DL-12 lo rompían sin que se viera, porque `digital.yml` no lo ejecuta. La cuenta está actualizada a 35.
- DL-8b (misma Lab): «Nueva» en «Secuencial» dejaba escapar un `ValidationError` cuando el diagrama estaba vacío. Ahora lo muestra en el diagnóstico (`test_nueva_sin_estados_no_lanza_y_lo_dice`).
- Suite completa (fuera del alcance directo de DL-12, en el mismo Lab o en el núcleo): el relleno del resaltado y la confirmación de la pestaña de intercambio incumplían las pruebas de contraste y de diálogos (corregido en `a36a76e`). El color `LUZ` de los visores de DL-9 era un literal fuera del tema (ahora usa `error_ink`). El catálogo DL-0 no contaba los casos secuenciales de DL-12 (ahora sí; el resumen pasa de 486 a 490).
- Matriz anterior: decía que los buses no se comparaban. Sí se comparaban, por bits; ahora hay una prueba que lo fija.

## 4. Lo que NO está demostrado

- La corrección general del corrector, del generador, de la comparación o de la regla adaptativa. Los 36 casos oficiales validan esos 36 ejercicios. Los oráculos están acotados: 6 pasos en secuencial, 3 intentos en la regla adaptativa, ≤ 16 entradas en la tabla.
- La recuperación tras matar el proceso en **cualquier** instante: solo se han probado 8 instantes al azar por ejecución.
- La equivalencia de un diseño secuencial con uno combinacional, de diseños con latches o con varios relojes, y de diseños de más de 10 bits: dan `sin_verificar`.
- Ejercicios secuenciales dentro del banco de preguntas general: no se admiten (motivo en §2, fila 15.3).
- El efecto pedagógico de la regla adaptativa: no se ha medido con alumnos.
- Windows y macOS: sin máquina ni CI.
- Suite completa en verde de una sola vez: no se ha conseguido. Quedan `test_minimapa_aparece_y_recentra` (inestable con 4 *workers*) y las 2 de LaTeX de Circuitos (falta `circuitikz.sty`).
- CI de GitHub: no se ha ejecutado (facturación). La CI local no se ha repetido después de `7d77bb8`.
