# CI-15 — matriz trazable de «Persistencia e informes» (2026-11-15)

Inventario de `CIRCUITS_LAB.md` §18 (y de §19.1 en lo que toca a ficheros). Una fila por punto del spec; **ningún punto sin clasificar**.
Estados: **hecho** (implementado y probado con oráculo independiente o contraejemplos, en el alcance de la columna «Límite»),
**parcial**, **no hecho**, **previo** (existía antes de esta fase y **no se ha reauditado**), **n/a**.
Fecha de las pruebas: 2026-11-15, local (Linux, Python 3.13, Qt sin pantalla); **la CI de GitHub no se ha ejecutado**. Gate: `docs/gates/GATE-CIRCUITS-LAB-CI15.md`.

Cuentas de la matriz (una fila por punto; los «previo» no se han reauditado): **61** · hecho 45 · parcial 5 · no hecho 0 · previo 9 · n/a 2. Ver el recuento al final.

## §18.1 Proyectos

| # | Punto del spec | Implementación | Pruebas | Estado | Límite / hueco |
|---|---|---|---|---|---|
| 1.1 | Diseños dentro de los proyectos de ingeniería existentes | `engineering_projects`, `circuits` | `test_eng_persist.py` | previo | — |
| 1.2 | …con la etiqueta de laboratorio `circuits` | `engineering_projects.lab` (migración 031; por defecto `circuits`), `etiqueta_de`, `projects_of_lab` | `…ci15_adjuntos.py` (2), `…migracion_backup.py` (base real previa: todas sus filas quedan con `circuits`) | hecho | solo existe esa etiqueta: ningún otro laboratorio escribe en la tabla y no hay interfaz para cambiarla |
| 1.3 | Proyectos guardados antes del renombrado siguen abriendo | `Circuit.from_storage` (etiqueta `engcircuit/6.0` vigente) | `test_circuits_ci_r_proyecto_previo.py`, `…ci15_migracion_backup.py` (base real previa + 5 cortes) | hecho | base de prueba, no de una persona |
| 1.4 | El proyecto contiene esquemas | tabla `circuits` | `…ci15_archivos.py::proyecto_ida_y_vuelta` | hecho | |
| 1.5 | …análisis y resultados | `circuit_results` (030) + `calculations` | `…ci15_persistencia.py` (OP, DC, AC), `…archivos.py` | hecho | se guardan los **puntos (CSV)** y el digest; no la traza completa |
| 1.6 | …ejercicios resueltos | adjunto `ejercicio` (copia del intento corregido, 028): `adjunta_intento_guardado`, adjuntar desde fichero | `…ci15_adjuntos.py` (validación, copia, ida y vuelta en el fichero de proyecto) | hecho | es una **copia** adjuntada a mano; los intentos del alumno no se adjuntan solos |
| 1.7 | …cuadernos | adjunto `cuaderno` (copia del cuaderno 029): `adjunta_cuaderno_guardado`, adjuntar desde fichero | `…ci15_adjuntos.py` | hecho | copia adjuntada a mano; editar el original no actualiza la copia |
| 1.8 | …calculadoras guardadas | `calculations` | `…archivos.py` | hecho | |
| 1.9 | …informes | adjunto `informe` (texto): adjuntar desde fichero | `…ci15_adjuntos.py`, `…informe_ui.py` | hecho | «Guardar informe» no lo adjunta solo; el adjunto es texto (md/html/latex), no el DOCX/PDF binario |
| 1.10 | …bancos de medida (laboratorio virtual) | adjunto `banco_medida`: se acepta solo una sesión `f8n-lab/1` que carga con el cargador del propio laboratorio | `…ci15_adjuntos.py` (sesión escrita por `dumps_session`) | hecho | adjuntar desde fichero; el laboratorio virtual no tiene un botón «adjuntar al proyecto» |
| 1.11 | Versionado ligero (historial con nota) | `snapshot_circuit`, `list_versions`, `restore_version` | `test_circuit_versions_ui.py` | previo | |
| 1.12 | Autoguardado | escritura inmediata de la interfaz (previa) + `autoguarda` (instantánea con etiqueta `autoguardado`, 60 s) | `…persistencia.py` (4), `…informe_ui.py` (2) | hecho | cada edición ya se escribía; lo nuevo es el historial |
| 1.13 | Recuperación tras cierre inesperado | SQLite (escritura atómica) + `recupera_borrado` | `…cierre_brusco.py` (2: `os._exit` a mitad de transacción y SIGKILL en pleno bucle de escritura), `…persistencia.py` | hecho | muerte del **proceso**; no un corte de energía ni un fallo de disco |
| 1.14 | Duplicar, renombrar, mover | `duplicate_circuit`, `rename_circuit`, `move_circuit`, `*_project` (transaccionales) | `…persistencia.py` (8) | hecho | duplicar proyecto no copia los cálculos (clave global por digest) |
| 1.15 | Comparar dos versiones | `compare_versions` | `test_circuit_versions_ui.py` | previo | |
| 1.16 | Biblioteca personal (modelos y subcircuitos) | `project_componentes`, `project_bloques` | `…archivos.py` (viaja en el proyecto) | hecho | |
| 1.17 | Resultados guardados con su digest | `guarda_resultado` | `…persistencia.py` | hecho | |
| 1.18 | Abrir un proyecto verifica el digest al reejecutar | `abre_proyecto` (reejecuta cada resultado y comprueba cada adjunto); la interfaz lo hace **al cambiar de proyecto** y lo muestra junto al estado | `…adjuntos.py` (5), `…informe_ui.py` (3), `…persistencia.py` (7) | hecho | solo `COINCIDE` prueba reproducibilidad (para ese circuito y análisis); reejecuta de forma síncrona (tiempo con muchos resultados: no medido) |
| 1.19 | Adjuntos íntegros: sha y lector estricto por clase | `proyecto_items.py`, `circuit_project_items` (031) | `…ci15_adjuntos.py` (47) | hecho | el sha prueba que el contenido no ha cambiado, no que sea el original |

## §18.2 Formatos de intercambio

| # | Formato | Implementación | Pruebas | Estado | Límite / hueco |
|---|---|---|---|---|---|
| 2.1 | `circuits/1` ambos | `exportar_circuits1`, `importar_circuits1` | `…archivos.py` | hecho | |
| 2.2 | SPICE `.cir/.sp/.net` importar y exportar | `spice.py` | `test_circuits_spice*.py`, **`…ci15_previos.py`** (400 variantes sembradas + hostiles que no ejecutan) | parcial | **robustez** auditada (hallado y corregido: `Q1 c b e` y `M1 d g s s` sin modelo daban `IndexError`); la **corrección** de lo importado no se ha reauditado aquí |
| 2.3 | SPICE `.out` importar | `ngspice_parser.py` | `test_*ngspice*` | previo | |
| 2.4 | SPICE `.raw` importar | `importa_raw.py` | `…ci15_raw.py` (28) | hecho | solo ngspice 42; LTspice se rechaza |
| 2.5 | Touchstone `.s1p/.s2p/.sNp` ambos | `touchstone.py`, `touchstone_de_circuito` | `…ci15_touchstone.py` (248, de ellas 19+57 con los **19 ficheros medidos** que trae scikit-rf) | hecho | sin ficheros de otras marcas; Y/Z/H/G sin convertir; hallado y corregido: la salida RI no era exacta con más de 28 cifras |
| 2.6 | CSV (barridos, formas de onda, tablas, medida) | `sim_csv.py`, `salidas.bom_csv`, `medidas_reales.py` | `test_circuits_ci6_csv*`, `…ci4_*` | previo | no reauditado |
| 2.7 | PNG/SVG de esquemas | `canvas.exporta_imagen`; «por paso»: `ui/exporta_pasos.py` (SVG por paso, PDF con una página por paso, GIF, MP4) | `test_circuits_ci4_*`, `test_circuits_ci7_ola51_exporta_pasos.py`, `…ola53_exporta_mp4.py` | previo | existe y tiene pruebas de sus olas; no reauditado aquí |
| 2.8 | PNG/SVG/PDF de gráficas | `PlotWidget.a_png/a_svg/a_pdf` | `test_circuits_ci7_ola30_exportar.py` (incluye `test_pdf_con_pypdf`) | previo | **corregido el inventario**: la primera versión de esta matriz decía «PDF de gráficas: no hecho» y existe; no reauditado aquí |
| 2.9 | Informe PDF | `ui/informe_pdf.py` | `…ci4_informe_docx_pdf.py`, `…ci15_informe_ui.py` (texto de las secciones nuevas e imagen del esquema) | hecho | tipografía de Qt; fórmulas como texto |
| 2.10 | LTspice `.asc`, KiCad, Falstad (opcional) | `importa_ltspice/kicad/falstad.py` | `…opcionales*`, **`…ci15_previos.py`** (400 variantes por importador + borrar cada forma/línea/palabra) | parcial | **robustez** auditada (hallado y corregido: KiCad con `(at …)`/hijos que faltan daba `TypeError`); sus parciales ya declarados siguen; la corrección no se ha reauditado aquí |
| 2.11 | JSON de ejercicio (B.2) ambos | `importa.py` + `exporta.py` | `test_circuits_ci13_importa.py` (+2) | hecho | |
| 2.12 | Informe: enunciado | `salidas.informe_practica` | `…informe_ui.py` | hecho | |
| 2.13 | …esquema | imagen en HTML/PDF/DOCX; netlist en md/latex | `…informe_ui.py` (5) | parcial | en Markdown/LaTeX solo la netlist |
| 2.14 | …método, pasos, resultados | «Método» sale de la traza real de la resolución DC (`metodo_de_resolucion`; vacío si no se puede resolver); pasos y resultados: parámetros del servicio | `…informe_ui.py` (3) | parcial | la interfaz rellena «Método»; **pasos y resultados** siguen sin rellenarse desde la interfaz |
| 2.15 | …convenciones | declaradas o las supuestas del Anexo C | `…informe_ui.py` | hecho | no recalcula al cambiarlas |
| 2.16 | …sellos | huellas del circuito y estado de cada resultado | `…informe_ui.py` | hecho | |
| 2.17 | Importar nunca ejecuta nada | todos los importadores nuevos | `…ci15_robustez.py` (14) | hecho | 400 mutaciones sembradas por formato, no una búsqueda exhaustiva |

## §18.3 Versionado de formato y migración

| # | Punto | Implementación | Pruebas | Estado | Límite / hueco |
|---|---|---|---|---|---|
| 3.1 | `format` y `schema` entero | `formato.migra`, `schematic.from_json` | `…archivos.py` (9 formas de `schema` inválido) | hecho | |
| 3.2 | Versión mayor desconocida: rechazo con mensaje seguro | `migra` | ídem | hecho | |
| 3.3 | Versión menor: migrar con copia de seguridad previa | `migra` devuelve el documento nuevo sin tocar el original | registros sintéticos | parcial | no existe aún ningún `schema` 2; la interfaz no guarda la copia |
| 3.4 | Etiquetas anteriores se leen siempre | `engcircuit/6.0` (netlist), `engcalc/6.0` (columna `engine` de `calculations`, texto conservado), `f8n-lab/1` (cargador del laboratorio virtual) | `…migracion_backup.py`, `…adjuntos.py` (cálculo `engcalc/6.0`), `test_f8n_lab_serde.py` | hecho | `engcalc/6.0` no es un fichero sino una etiqueta de motor guardada en cada cálculo (el vigente es `engcalc/6.2`): se lee y viaja intacta; no hay ficheros antiguos reales de otro tipo |
| 3.5 | Serialización canónica y digest | `formato.json_canonico/digest_de`, `SchematicDoc.to_json` | `…archivos.py` | hecho | |
| 3.6 | Números en texto exacto, sin coma regional | netlist, RI exacto | `…touchstone.py`, `…archivos.py` | hecho | MA/DB a 20 cifras; `es_ES` no instalada, no probada |
| 3.7 | Fin de línea `\n` | `escribe_fichero`; `newline="\n"` en el informe, la salida de texto, las gráficas en texto (`.csv/.tex/.mat`), el cuaderno del tutor y la sesión del laboratorio virtual (`f8n-lab/1`) | `…informe_ui.py`, `…ci15_previos.py` (3: se comprueba con un espía que la llamada fija `newline`) | hecho | solo se han mirado las rutas de escritura de texto de Circuitos (búsqueda por `write_text`/`open(…, "w")`); no se ha probado en Windows (aquí solo se puede ver la llamada, no el `\r\n`) |

## §18.4 Tablas y migraciones

| # | Punto | Implementación | Pruebas | Estado | Límite / hueco |
|---|---|---|---|---|---|
| 4.1 | `circuit_version` | `circuit_versions` (023) | `test_circuit_versions_ui.py` | previo | nombre distinto del spec |
| 4.2 | `circuit_result` | `circuit_results` (030) | `…persistencia.py` | hecho | nombre distinto del spec |
| 4.3 | `exercise_attempt_circuit` | `circuit_exercise_attempts` (028) | `test_circuits_ci13_*` | previo | nombre distinto del spec |
| 4.4 | `engineering_projects` no se renombra; migraciones aditivas, ninguna borra | 022–030 | `…migracion_backup.py::ninguna_migracion…` | hecho | |
| 4.5 | Prueba de migración sobre una copia de una base real | `fixtures/ci_r_previo` + bases cortadas | `…migracion_backup.py` | hecho | base de prueba del código antiguo |

## §18.5 / §18.6 Copia de seguridad, sincronización y exámenes

| # | Punto | Implementación | Pruebas | Estado | Límite / hueco |
|---|---|---|---|---|---|
| 5.1 | Los proyectos entran en la copia de seguridad | `BackupService` (instantánea SQLite) | `…migracion_backup.py` (3) | hecho | |
| 5.2 | …y en la sincronización | `SyncService` + `domain.sync.sync_projects`: recurso `circuit_project` (hash del nombre), payload zlib+base64 del `circuits-project/1` | `…ci15_sync.py` (74: tabla de verdad enumerada, dos bases reales, nube en memoria, simulación con modelo) | hecho | probado con **dos equipos simulados** y `MemoryCloudTransport`; no con OneDrive; los **borrados no se propagan**; tope de 256 KiB por recurso (comprimido); un equipo con la versión anterior del programa rechaza el snapshot por tipo de recurso desconocido |
| 5.3 | Conflictos por digest y marca; nunca sobrescribe en silencio | conflicto explícito: base común guardada por recurso; si cambian los dos lados (o no hay base) se **conservan las dos versiones** (copia de conflicto, marcada `conflict`) | `…ci15_sync.py` (tabla de verdad 36 casos, simulación sembrada con modelo independiente, `…nube…`) | hecho | sin base conocida un conflicto puede ser **falso** (conservador: nunca pierde); no depende de relojes, y el resto de recursos conserva el último-gana de F13 |
| 5.4 | Exámenes reales como fixtures de prueba | — | — | n/a | bloqueado (CI-13) |
| 5.5 | Ejercicios del alumno como datos de usuario | `circuit_exercise_attempts` | previo | n/a | |
| 5.6 | Resolver un conflicto a mano | `resuelve_conflicto_proyecto` («local» o «remoto» = la copia de la versión remota más reciente), menú «Conflictos de sincronización…» | `…ci15_sync.py`, `…informe_ui.py` | hecho | las copias de conflicto no se borran solas ni viajan; no hay interfaz general de sincronización en la aplicación, solo esta |
| 5.7 | Un proyecto no exportable no se sincroniza en silencio | `sync_proyectos` devuelve los omitidos y `export_local` los marca `error` con el motivo | `…ci15_sync.py` (2) | hecho | el límite lo fija el motor F13 (256 KiB), no este laboratorio |

## §19.1 En lo que toca a ficheros

| # | Punto | Implementación | Pruebas | Estado | Límite / hueco |
|---|---|---|---|---|---|
| 6.1 | Tope de tamaño `MAX_CIRCUIT_FILE_BYTES` **antes de leer** | `formato.py` (16 MiB), `lee_fichero_acotado` (importadores previos de la interfaz: `.lib`, KiCad, LTspice, Falstad, ejercicios B.2) | Touchstone, `.raw`, `circuits/1`, proyecto, UI, `…ci15_previos.py` (4) | hecho | hallado y corregido: esos cinco leían el fichero entero sin tope; el SPICE de texto pegado no es un fichero |
| 6.2 | Rechazo de esquemas desconocidos sin trazas ni rutas | `EntradaInvalida` | `…archivos.py`, `…robustez.py` | hecho | |
| 6.3 | Exportación: nombres saneados | `nombre_fichero_seguro` (menú «Archivo», «Exportar esquema…», «Exportar salida») | `…archivos.py` (11 hostiles), `…informe_ui.py` (4 nombres de circuito hostiles) | hecho | solo el nombre **sugerido**: el usuario puede escribir otro en el diálogo del sistema |
| 6.4 | No se sobrescribe sin confirmar | `escribe_fichero` + confirmación | `…informe_ui.py` | hecho | |
| 6.5 | Los informes no incluyen rutas ni usuario | informes | `…informe_ui.py` | hecho | md, html, LaTeX y DOCX |
| 6.6 | Sin `eval`/`exec` en lo importado | analizadores propios | `…robustez.py` | hecho | |

## Recuento

Filas: **61** · hecho 45 · parcial 5 · no hecho 0 · previo 9 · n/a 2.

**«hecho» no es «verificado en general»:** cada fila dice en su columna «Límite» lo que no cubre. Las filas «previo» cuentan como **no reauditadas**, no como correctas.
