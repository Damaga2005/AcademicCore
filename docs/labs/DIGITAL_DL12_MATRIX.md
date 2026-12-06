# Diseño Digital, fase DL-12 (ejercicios y persistencia): matriz de trazabilidad

Fecha: 2026-12-06. Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Proyectos, versionado, autoguardado, tipo de
pregunta "circuito digital", corrector por equivalencia, generador sembrado, enlace con
maestría». El detalle está en §15.1–§15.4.

**Estado: hecha en parte.** El corrector, el generador, la evidencia de maestría y los
proyectos con versiones están implementados y probados en local, y la CI local (trabajo de Linux de `digital.yml`
en Docker) termina con código 0. La CI de GitHub no arranca por la facturación de la cuenta
(como en DL-10). Lo que no
está hecho o está a medias se lista en §2 y §4, sin rebajar su estado.

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Orden | Resultado |
|---|---|
| `PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -q -o addopts="" -p no:cacheprovider tests/test_dl12_*.py` | **157 passed** (12 s) |
| La misma orden con `test_dl0_validacion_oficial_mit6004.py`, `test_dl_pipeline_lista.py`, `test_persistence.py`, `test_circuits_ci15_persistencia.py` y `test_circuits_ci15_migracion_backup.py` (migración 033) | **532 passed, 2 xfailed** (53 s) |
| Suites de UI: `test_dl12_ui_ejercicios.py`, `test_dl10_ui_intercambio.py`, `test_ux_engineering.py`, `test_product_navigation.py`, `test_ui.py`, `test_ux_shell.py`, `test_single_primary.py` | 117 passed, **1 failed**: `test_digital_logic_circuit_selector_lives_in_configuration`, que **ya fallaba antes** de DL-12 (comprobado en `ac68b6f`) porque esperaba solo las pestañas de DL-6. Corregida la lista en `7d77bb8`; pasa |
| CI local (`python tools/ci_local.py --ca /root/.ccr/ca-bundle.crt --commit 7d77bb8`): el trabajo de Linux de `digital.yml` en `ubuntu:24.04` limpio (mismas diferencias declaradas que en `DIGITAL_DL10_MATRIX.md`) | **código 0; 3694 passed, 0 skipped, 10 xfailed** en 3085 s |
| Validación oficial (regla 11): `tests/test_dl12_validacion_oficial.py` | 32 casos de MIT 6.004 (2009 y 2017): 32 coinciden, 0 discrepan, 0 sin soporte (catálogo en `DIGITAL_VALIDACION_OFICIAL.md` §3) |
| Mutaciones del corrector (a mano, 8) | 7 detectadas; la 8.ª («mínima» comparando solo literales) es **equivalente** en 3 variables: la búsqueda exhaustiva de las 256 funciones (con sus indiferentes) no encuentra ninguna con dos mínimos en literales y distinto número de términos. En 4 variables no se ha demostrado (§4) |
| Mutaciones del servicio de proyectos (`digital_proyectos.py`, 15, con un script de un solo uso fuera del repositorio) | 15 detectadas. La única que sobrevivió en la primera pasada (renombrar sobre un nombre borrado que aún tiene historial) destapó un hueco de prueba, ya cubierto con `test_renombrar_sobre_un_borrado_con_historial_no_mezcla` |

## 2. Matriz: alcance → implementación → pruebas → estado

| § | Elemento del alcance | Implementación | Pruebas / evidencia | Estado |
|---|---|---|---|---|
| 15.1 | Diseños guardados en proyectos | `infrastructure/digital_store.py`, migración `033_digital_projects.sql`, `application/digital_proyectos.py` | `test_dl12_proyectos.py` | hecho. **Desviación**: tablas propias (`digital_projects`…), no `engineering_projects`, para no cambiar lo que lista y borra Circuitos (otra Lab) |
| 15.1 | Versionado ligero con nota | `guarda`, `anota`, `versiones`; sha256 por versión, comprobado al abrir | `test_guardar_versiona_solo_si_cambia`, `test_version_alterada_falla_cerrado`, `test_restaurar_no_reescribe_el_historial` | hecho |
| 15.1 | Autoguardado y recuperación tras cierre | `autoguarda` (estado actual siempre; versión con intervalo y poda); temporizador de 60 s en la pestaña | `test_autoguardado_intervalo_y_limite`, `test_marca_de_tiempo_rota_o_futura_no_bloquea`, `test_recuperacion_tras_cierre_desde_otra_instancia` | hecho para el almacén. No se ha probado matando el proceso de verdad; la prueba abre el fichero con otra instancia |
| 15.1 | Borrar y recuperar | `borra` («antes de borrar»), `recupera` (nunca pisa) | `test_borrar_y_recuperar` | hecho |
| 15.1 | Duplicar, renombrar, mover | `duplica`, `renombra`, `mueve`, `renombra_proyecto` | `test_duplicar_renombrar_mover`, `test_renombrar_sobre_un_borrado_con_historial_no_mezcla`, `test_renombrar_y_borrar_proyecto`, `test_transaccion_atomica` | hecho |
| 15.1 | Comparar dos versiones | `compara`/`compara_disenos`: diferencia estructural y equivalencia por tabla completa (≤ 16 entradas) con la primera fila distinta; `sin_verificar` si no se decide | `test_comparacion_estructural`, `test_equivalencia_frente_al_oraculo` (oráculo puerta a puerta escrito en la prueba; dos caminos de construcción; mutantes), `test_equivalencia_sin_verificar` | **parcial**: la diferencia es textual, no visual en el lienzo; los secuenciales y los buses no se comparan funcionalmente |
| 15.1 | El proyecto contiene expresiones, bancos de pruebas, FSM, informes y calculadoras | — | — | **no hecho**: solo diseños y su ejercicio asociado |
| 15.2 | Enlace con asignaturas y temas | `crea_proyecto(subject_id, topic_id)`, `enlaza` | `test_proyecto_enlazado_y_validado` | **parcial**: se valida la forma del id (`domain.identity`), no que la asignatura o el tema existan |
| 15.2 | Abrir ejercicios del banco en el laboratorio | pestaña «Ejercicios y proyectos»: `abrir_ejercicio` (JSON `digital-exercise/1` pegado o desde un fichero); `asocia_ejercicio` | `test_ejercicio_del_banco`, `test_ejercicio_asociado_se_reabre` | **parcial**: no está conectado al banco de preguntas general (qbank); el ejercicio llega como fichero |
| 15.2 | Correlación con la maestría | `DigitalExercisesService.evidencia` → `MasteryService.apply_evidence`; conceptos en `domain/digital/conceptos.py`; política de pistas de Circuitos | `test_evidencia_llega_a_la_maestria`, `test_veredicto_de_la_evidencia`, `test_la_pestana_esta_en_el_panel_y_mueve_la_maestria` | hecho (alumno local `"alumno"`, como Circuitos) |
| 15.3 | Tipo de pregunta «circuito digital» | esquema `digital-exercise/1` (`domain/digital/ejercicios.py`) | `test_dl12_corrector.py` | **parcial**: no está dado de alta como tipo del motor de evaluación general |
| 15.3 | Equivalencia con la solución | `corregir_circuito`, `corregir_expresion` | oráculo de circuitos aleatorios en `test_dl12_corrector.py`; 32 casos oficiales | hecho (combinacional, ≤ 10 variables) |
| 15.3 | Restricciones: máximo de puertas, solo NAND, fan-in, sin bucles | `Restricciones` (`tipos`, `max_puertas`, `max_fan_in`, `max_niveles`, `forma`) | pruebas de cada restricción en `test_dl12_corrector.py`; los bucles dan «ilegible» por el DRC | hecho |
| 15.3 | Veredicto + contraejemplo + pistas | `Correccion` (contraejemplo = fila mínima distinta; 3 niveles de pista) | `test_dl12_corrector.py`, `test_generar_y_corregir_expresion_con_pistas` | hecho |
| 15.4 | Generador sembrado y reproducible | `domain/digital/generador.py` | `test_reproducible_y_sensible_a_la_semilla`, valor congelado `test_semilla_fija_da_el_mismo_ejercicio_en_cualquier_maquina` | hecho para 5 plantillas combinacionales |
| 15.4 | Dificultad ajustable | niveles 1–3 | `test_generado_es_valido_y_su_solucion_es_la_funcion` | hecho (fija, no adaptativa) |
| 15.4 | Solución paso a paso | pasos de Quine-McCluskey o de la síntesis | la solución pasa por el corrector al generar (falla cerrado); mínimo de 3 variables frente a búsqueda exhaustiva | hecho |
| 15.4 | Contador módulo M, FSM | — | — | **no hecho** (el corrector es combinacional) |
| — | UI | `ui/digital_ejercicios_view.py`, pestaña «Ejercicios y proyectos» en `logic_analyzer.py` | `test_dl12_ui_ejercicios.py` (offscreen, sin diálogos de fichero) | hecho; los diálogos no se prueban |

## 3. Defectos encontrados

- Corrector: `niveles` contaba puertas muertas. Ahora solo cuentan los caminos que llegan a una salida.
- Servicio de ejercicios: un JSON del editor sin el campo `mode` lanzaba `KeyError`. Ahora da «ilegible».
- Evidencia F9: faltaba `items`, así que la maestría no recibía nada. Corregido; hay una prueba de extremo a extremo.
- Proyectos: renombrar sobre un nombre borrado que aún tenía historial mezclaba los dos historiales. La comprobación existía, pero ninguna prueba la ejercitaba; ahora tiene su regresión.

## 4. Lo que NO está demostrado

- Corrección general del corrector o del generador: los 32 casos oficiales y los oráculos validan solo lo que ejercitan (reglas 1–2).
- Que la mutación «mínima solo en literales» sea inocua en 4 variables. Solo está comprobado que es equivalente en 3.
- Que la recuperación funcione tras matar el proceso a mitad de una escritura. SQLite con WAL y transacciones lo hace verosímil, pero no se ha provocado.
- Equivalencia de diseños secuenciales o con buses en `compara`: da «sin verificar», nunca «equivalentes».
- «No repetir lo ya entregado» y la dificultad adaptativa: no hay almacén de entregas digitales.
- Windows y macOS: sin máquina ni CI.
- CI de GitHub: no se ha ejecutado (facturación). Solo hay CI local de Linux.

## 5. CI

La CI de GitHub no arranca (facturación de la cuenta). La «CI local» de §1 reproduce el
trabajo de Linux, no la plataforma de GitHub, y no cubre Windows ni macOS.
