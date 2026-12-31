# Suite global de tests (D5)

> **Pruebas de la app QML (integrada en `main`).** Son 90 ficheros `tests/test_qml_*.py`: abren cada pantalla sin ventana, pulsan y escriben, y fallan con cualquier aviso de QML. Cómo se pasan y se escriben: [`COMO_SE_TRABAJA_QML.md`](../ux/COMO_SE_TRABAJA_QML.md), § 8.

> **Última CI completa verificada en verde (2026-12-31):** run [`53019551916`](https://github.com/Damaga2005/AcademicCore/actions/runs/53019551916) sobre `17aae41a` (PR #346 fusionada a `main` en `cc15be9f`): **2 068 ficheros `tests/test_*.py`**, **30/30 checks en verde** (`24` shards `test` en `ubuntu-24.04` y `windows-2025` × Python `3.12`/`3.13` + `perf` en serie en Linux 3.13 + `signals_cert_gate.py`, `4` shards `slow`, `package` y `release`). Excluidos los `external` (`STRATEGY.md`); 2 objetivos `perf` no lineales preexistentes en `test_circuits_ci6_perf.py` quedan en `xfail(strict=False)` sin relajar umbrales.

> Documento canónico de la suite. Infraestructura CI: `docs/testing/CI.md`
> (D4). Estrategia histórica resumida en `docs/testing/STRATEGY.md`.

## 1. Suite estándar

```powershell
$env:PYTHONPATH='src'; $env:QT_QPA_PLATFORM='offscreen'
python -m pytest -m "not external" -q
```

Es exactamente lo que ejecuta el job `test` de CI en las 4 celdas
(windows/ubuntu × py 3.12/3.13). Incluye TODO salvo `external`: unit,
integration con probe, persistencia, migraciones, arquitectura, perf,
`slow`, UI offscreen y goldens.

## 2. Comandos por necesidad

| Necesidad | Comando |
|---|---|
| Suite estándar (= CI) | `pytest -m "not external" -q` |
| Bucle rápido (sin migración/pesados) | `pytest -m "not external and not migration and not perf and not slow" -q` |
| Solo contratos de arquitectura | `pytest -m arch -q` |
| Solo reproducibilidad | `pytest -m repro -q` |
| Solo migraciones | `pytest -m migration -q` |
| Runtimes vivos (ngspice/Stirling/Java) | `pytest -m external -q` (requiere runtimes; nunca bloquea) |
| Presupuesto temporal | `pytest -m perf -q` (umbrales NUNCA relajados para verdear) |
| Un área | `pytest tests/test_f8b_mna_solver.py -q` |
| Medición de arranque | `$env:ACORE_STARTUP_PROFILE='1'; python -m academic_core` (desglose por `stderr`; sin umbrales) |
| Pasos LaTeX (Fase 2) | `pytest tests/test_pasos_latex_modelo.py tests/test_latex_view.py tests/test_mathlab_latex_expr.py tests/test_mathlab_latex_pasos_derivada.py tests/test_mathlab_latex_pasos_integral.py tests/test_mathlab_latex_pasos_limite.py tests/test_mathlab_latex_panel.py tests/test_fisica_latex_pasos_mecanica.py tests/test_fisica_latex_pasos_electricidad.py tests/test_fisica_latex_pasos_magnetismo.py tests/test_fisica_latex_pasos_em_general.py tests/test_fisica_latex_visor.py` (los oráculos necesitan `requirements-test-oracles.txt`, que incluye `antlr4-python3-runtime`; las pruebas con KaTeX en node se saltan si no hay `node`); como root (contenedor) el propio test pone `QTWEBENGINE_DISABLE_SANDBOX=1`; `ACORE_NO_WEBENGINE=1` fuerza el respaldo a texto |
| Física sin valores por defecto (D1) | `pytest tests/test_fisica_sin_defaults.py` (contrato `req`/`num`, puerta AST contra `return error` y contra `.get(clave, valor)` en mecánica, ablación de claves del corpus de mecánica, regresiones de los defectos corregidos) |
| Física sin valores por defecto (D2, electromagnetismo) | `pytest tests/test_fisica_sin_defaults_em.py` (puerta AST contra `.get(clave, valor)` en 10 ficheros, contra variables que tapan los ayudantes de `contrato` y contra claves repetidas en literales; muestras completas de 72 operaciones; ablación de 787 supresiones; selectores cerrados; ramas sin dato; regresiones con fórmulas cerradas) | 34 tests |
| Física sin valores por defecto (D3, ondas electromagnéticas) | `pytest tests/test_fisica_sin_defaults_ondas.py` (puerta AST contra `.get(clave, valor)` en 5 ficheros; muestras completas de 31 operaciones; ablación de 188 supresiones, también de sub-claves; 16 selectores cerrados; ramas sin dato; regresiones con fórmulas cerradas) | 45 tests |
| Física sin valores por defecto (D4, ondas mecánicas, acústica y óptica) | `pytest tests/test_fisica_sin_defaults_ondas_optica.py` (puerta AST en 4 ficheros; muestras de 11 operaciones y 16 variantes por rama; ablación, también de claves de elementos de lista; 9 selectores cerrados; ramas sin dato; regresiones con fórmulas cerradas) | 32 tests |
| Física sin valores por defecto (D5, termodinámica, calor y estadística) | `pytest tests/test_fisica_sin_defaults_termo.py` (puerta AST en 3 ficheros; muestras de 18 operaciones y 18 variantes; ablación, también de elementos de lista; selectores cerrados; booleanos obligatorios; ramas sin dato; regresiones con fórmulas cerradas) | 29 tests |
| Física sin valores por defecto (D6, sólido rígido, partículas, colisiones, gravitación y fluidos) | `pytest tests/test_fisica_sin_defaults_mecanica2.py` (puerta AST en 5 ficheros; muestras de 24 operaciones y 16 variantes; ablación, también de elementos de lista; selectores cerrados; ramas sin dato; regresiones con fórmulas cerradas) | 26 tests |
| Física sin valores por defecto (D7, física moderna y errores; puerta global) | `pytest tests/test_fisica_sin_defaults_moderna.py` (puerta AST en 3 ficheros y en todo `physics/` salvo el sobre de `calculadoras.py`; muestras de 8 operaciones y 15 variantes; ablación; conservación real en el modo de partículas; barrera con E ≥ V0; errores con a = 0) | 27 tests |
| Física: defectos corregidos tras el barrido (triangulación multicamino, simetría plana) | `pytest tests/test_fisica_defectos_triangulacion_placa.py` (examen EAFO 19-01-2026 P2 por el motor; fórmulas cerradas de la placa) | 9 tests |

`ACORE_STARTUP_PROFILE` sólo instrumenta (`perf_counter`): con el flag
desactivado `mark()` no hace nada y no se imprime nada. Es medición, no
optimización ni gate; los tiempos son sensibles al equipo y no se usan para
verdear ningún test.

Mediciones observadas el 2026-11-17 en este equipo (dos ejecuciones con
otras apps abiertas, flag activo):

| Checkpoint | 1.ª ejecución | 2.ª ejecución |
|:---|---:|---:|
| entrada a `main()` (importes previos) | 5,57 s | 5,84 s |
| `splash` (delta) | +4,25 s | +3,26 s |
| `config:stirling` (delta) | +2,26 s | +2,21 s |
| `window:tema` (delta) | +13,37 s | +7,30 s |
| `ventana_visible` | 41,98 s | 31,16 s |

La señal repetible es la sonda de Stirling (~2,2 s) y el coste de importes
previos a `main()` (~5,6 s). El tema varía mucho entre ejecuciones (7–13 s),
al igual que las reconexiones a la BD; no se ha aislado la causa. Son
mediciones puntuales: no establecen un presupuesto, no atribuyen causalidad
y la instrumentación no se ha usado para optimizar.

Mediciones del 2026-11-18 (Fase 2, tanda 1) en el **contenedor Linux de la
sesión, offscreen**: no son comparables con las de Windows de arriba. Se usó
un HOME aislado con la bienvenida ya vista.

| Medida | Sin `prepara_aplicacion` en `app.py` | Con él |
|:---|---:|---:|
| `ventana_visible` (6 ejecuciones, 3 alternadas) | 5,66–6,28 s | 6,05–6,40 s |
| `window:tema` (delta) | 2,07–2,24 s | 2,23–2,64 s |
| RSS a `ventana_visible` | ~200,6 MB | ~200,8 MB |

Los rangos se solapan y no se concluye que haya coste ni que no lo haya.
QtWebEngine no se carga en el arranque. Coste diferido de la primera vista
LaTeX (`tools/medir_vista_latex.py`, 3 ejecuciones, 50 fórmulas): crear la vista
75–108 ms, primer render 219–261 ms y segundo render 149–175 ms. RSS del
proceso de 70 a 257 MB, más 3 procesos de Chromium con ~240 MB de RSS sumado
(la suma cuenta doble las páginas compartidas).

Suite amplia del 2026-11-18 tras la tanda 1, en el mismo contenedor y en local
(no es CI). Comando: `pytest -n 8 -m "not slow and not external" --timeout=900`.
La ejecución completa se cortó al 97 % por el límite total de 7100 s. Los 17
ficheros sin ejecutar se completaron en otra ejecución con el mismo comando.
Además se excluyó `test_circuits_ci_an36_ciclo_limite_real.py`, que ya había
tenido timeouts, y **3 de sus tests quedaron sin resultado**: 2 no empezaron y
1 se cortó a medias. Resultado sumado por test, sin contar dos veces y con el
último resultado: de 23 671 recogidos, 23 298 pasados, 352 omitidos o xfail,
18 fallos y 3 sin resultado:

- 12 timeouts del `--timeout=900` impuesto, en `ci2_diodos_sin_limites`,
  `ci_an36_*` y `laplace_tramos_ondas`. No se han atribuido. Esos ficheros no
  importan `mathlab.trace`, `pasos_comunes` ni `latex_view` al cargarse.
- 4 de rendimiento bajo carga con 8 workers (`ci6_perf` ×3, `ci7_ola31` ×1).
  Pasan en serie tanto en la rama como en la base `70cc56f`.
- `test_math_trig_family::test_ningun_modulo_define_el_mismo_nombre_dos_veces`
  ya fallaba en la base `70cc56f`.
- `test_circuits_matriz_trazable::test_el_documento_generado_esta_al_dia`
  falló por la tanda 1, porque `docs/labs/CIRCUITS_MATRIX.md` no estaba
  regenerado. Se arregló regenerándolo y sus 10 tests pasan.

`pytest` a secas ejecuta también `external` (falla/skip sin runtimes);
por eso la forma canónica siempre lleva `-m "not external"`.

## 3. Markers

Registrados en `pyproject.toml` (`test_d5_contracts.py` fija que todo
marker usado existe y que `perf`/`arch`/`repro` se usan de verdad):

| Marker | Significado | En gate |
|---|---|---|
| `arch` | fronteras de arquitectura (`test_architecture.py`) | sí |
| `migration` | gates de migración/cobertura | sí |
| `repro` | reproducibilidad netlist/CAS | sí |
| `external` | necesita runtime VIVO (ngspice, Stirling, Java); nunca bloquea | NO |
| `integration` | necesita runtime INSTALADO; con sonda `skipif`/skip si falta | sí (skips visibles) |
| `slow` | minutos por prueba (aritmética exacta, ngspice/Floquet/disparo; `tests/lentos_medidos.txt`) | NO en el job `test`: job `slow` propio desde el 2026-12-01 (`docs/testing/CI.md`) |
| `perf` | presupuesto temporal (sensible al runner; umbrales intactos) | sí |

`integration` sin `external` (f8b/f8c) = validación cruzada con ngspice
cuando está instalado, skip explícito cuando no. No es bypass: la sonda
es la clasificación (§9 D5).

## 4. Fixtures y patrones

- `tmp_path` siempre para DBs/ficheros; jamás contaminar el árbol
  (`test_no_unwanted_artifacts_in_worktree` lo fija).
- `ACORE_DATA_DIR` + `AcademicApp(Settings.load())` para repositorios
  reales (patrón F4.2, reutilizado en F13-ext servicio).
- Tiempos inyectados (`now_ms`, `created=`, `dtstamp=`); `time.time()` solo
  como default con override en tests.
- Aleatoriedad con `random.Random(seed)` explícita y parametrizada.
- UI Qt solo offscreen (`QT_QPA_PLATFORM=offscreen`, fijado en CI).

## 5. Determinismo

- Seeds fijos; nada de `random` global, hora, locale, red, rutas
  absolutas ni orden de filesystem en aserciones.
- Hash-seed: cada proceso CI arranca con seed aleatorio; 4 celdas verdes
  = evidencia de independencia. Verificación local multiseed del subset
  rápido en el gate D5.
- Digests SHA-256 sobre serialización canónica (`sort_keys`); goldens
  byte a byte con checkout LF (`.gitattributes eol=lf`).

## 6. Limitaciones ambientales (únicas, explícitas)

Tabla en `tests/conftest.py` (fijada por `test_d4_pipeline.py`):

1. `test_html_corpus` en linux → `xfail(strict=True)`: el golden
   `html_cp1252` depende del wheel lxml (manylinux ≠ Windows).
2. `test_document_symlink_escape_refused` → `skip` solo si el SO niega
   symlinks (sonda real de capacidad).

Más `integration`/`external` con sonda (ngspice, Stirling, Java).
Nada más se salta, silencia o excluye.

## 7. Matriz de cobertura (baseline pre-D5: 138 ficheros, 4598 tests)

Área → ficheros → tests → tipo → suite → CI (`not external` salvo ind.):

| Área | Ficheros | Tests | Tipo | CI |
|---|---|---:|:---:|:---:|
| Dominio F1 (identidad, cantidades, resultados, config, app) | 9 | 49 | unit | sí |
| Grading/equivalencia Gestion | 2 | 820 | golden paramétrico | sí |
| Persistencia/migraciones | 6 | 49 | integration | sí |
| Recursos F2 (CAS, FTS, ingesta, storage, provenance) | 11 | 63 | integration | sí |
| Conversor F3/F3-ext (AST, HTML, math, tablas, PDF/DOCX/IPYNB, goldens) | 9 | 84 | unit+golden | sí |
| Académico F4/F4.1/F4.2 (dominio, knowledge, gestión, calendario/ICS, seguridad) | 16 | 170 | unit+integration | sí |
| Authoring F5 | 5 | 27 | unit+integration | sí |
| Engineering F6/F7 (unidades, MNA, transitorio, control, GUM) | 14 | 333 | unit+ngspice-probe | sí |
| Electrónica F8 (solver, AC, no-lineal, RF, digital, lab, metrología) | 41 | 2444 | unit+golden+probe | sí |
| Assessment F9 | 3 | 71 | unit+integration | sí |
| Explicable E0–E0.4 (trazas, replay, certificación) | 7 | 364 | unit+golden | sí |
| App F15/UI (facade, dashboard, Qt offscreen) | 7 | 77 | integration/UI | sí |
| Sync F13-ext (motor 12 + servicio D5) | 2 | 24 | unit+integration | sí |
| Suite D4/D5 (arquitectura, pipeline, contratos) | 3 | 30 | contrato | sí |
| Perf (presupuesto temporal) | 3 | 5 | perf | sí |
| External/misc (Stirling, reproducibilidad) | 2 | 7 | external+repro | parcial |

**Actualización 2026-11-13, tras las olas 36–39 de CI-7 (local, no CI):** suite completa sin `slow`, `perf` ni `external` sobre el commit `c310d98` (olas 36–39), en 4 grupos en paralelo con `pytest -o addopts="" -q -p no:cacheprovider -m "not slow and not perf and not external"`: **19 440 pasan y 2 fallan**, 148 saltadas, 1 xfail (4455 + 4549 + 4818 + 5618; de 36 a 53 min por grupo). Los 2 fallos eran `test_circuits_ci12_ui_robustez::test_las_seis_pestanas_estan` y `test_circuits_ci12_disc_pid_ui::test_seis_pestanas`: fijaban exactamente las seis pestañas de la página de control y la ola 39 añade una séptima («Polos y ceros (arrastrar)»); se actualizaron a siete y esos ficheros (más `test_circuits_ci12_control_ui`) pasan: 61. **No se repitió la suite entera después** de ese cambio, de tres limpiezas de imports, de 8 pruebas nuevas que cerraron mutantes supervivientes ni de la edición de los documentos; esos ficheros y los de CI-7 se ejecutaron aparte: una batería final de 1282 pruebas (`-k "ci7 or matriz or f8n_lab or sin_referencias or ci12_ui or ci12_disc or ci12_control"`, con el documento ya editado) da **1282 pasan, 0 fallos**. No se ejecutaron `slow`, `perf`, `external` ni la CI de GitHub (los trabajos acaban sin runner).

**Actualización 2026-11-13, tras las olas 29–35 de CI-7 (local, no CI):** suite completa sin `slow`, `perf` ni `external` sobre el commit `617a346` (olas 29–33), en 4 grupos en paralelo con el mismo comando: grupo 0, 5622 pasan y **1 falla** (`test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia`: `CIRCUITS_MATRIX.md` no estaba regenerado tras añadir pruebas; regenerado y pasa); grupo 1, 4076 pasan; grupo 2, 4322 pasan; grupo 3, **se cayó con un fallo de segmento** en el fichero 146 de 167 (`test_mathlab_ui.py::test_exportar_grafica_a_png`, recolección de basura en un hilo de cálculo de MathLab; sin código de CI-7 en la pila) tras 4858 pasadas y 0 fallos; ese fichero solo pasa (25/25) y los 22 que quedaban se ejecutaron aparte: 244 pasan y **1 falla** (`test_ux_dialogs`: la exportación de la ola 30 usaba `QMessageBox`; corregido con `dialogs.warning`). Con las olas 34–35 dentro, una batería de 172 ficheros (todas las de CI-7, interfaz del esquema y del laboratorio, `f8n` y las que leen la documentación): 6760 pasan y **1 falla** (`test_f8n_lab_valid::test_n109_float_free`: `float(` en `lab/multimetro_pasivo.py`; corregido). Tras las tres correcciones, los ficheros afectados pasan (78 + 15). **No** se repitió la suite completa entera después de las correcciones ni de las olas 34–35; el fallo de segmento de MathLab es intermitente y no está investigado. No se ejecutaron `slow`, `external` ni la CI de GitHub (los trabajos acaban sin runner); las `perf` de CI-7 (2) pasan.

**Actualización 2026-11-13, tras las olas 24–28 de CI-7 (local, no CI):** 663 ficheros `tests/test_*.py`. Suite completa sin `slow`, `perf` ni `external`, en 4 grupos en paralelo y con el mismo comando: **18 959 pasan, 0 fallos**, 148 saltadas, 1 xfail (4536 + 5390 + 4941 + 4092; de 33 a 64 min por grupo).
- Las dos pruebas añadidas después a la ola 27 se corrieron aparte: 27 de 27 pasan.
- Dos intentos anteriores se perdieron por reinicios del contenedor.
- Antes, una batería parcial (CI-7, laboratorio y arquitectura) dio fallos de orden en las olas 21 y 24 (precisión global de `mpmath`, ya corregida). Otra murió con una violación de segmento en `tests/test_mathlab_ui.py::test_exportar_grafica_a_png`, de otro laboratorio y no tocado: en esta suite completa pasa, así que parece intermitente.

No se ejecutaron las `slow`, las `perf`, las `external` (sin ngspice) ni la CI de GitHub, cuyas ejecuciones acaban sin arrancar (ver `GATE-CIRCUITS-LAB-CI7-24.md`).

**Actualización 2026-11-13, tras las olas 22–23 de CI-7 (local, no CI):** 658 ficheros `tests/test_*.py`. Suite completa sin `slow`, `perf` ni `external`, en 4 grupos en paralelo y con el mismo comando: **18 852 pasan, 0 fallos**, 148 saltadas, 1 xfail (4373 + 4719 + 5413 + 4347; de 41 a 66 min por grupo). La documentación se editó después; los ficheros que la leen se repitieron aparte. No se ejecutaron las `slow`, las `perf`, las `external` (sin ngspice) ni la CI de GitHub.

**Actualización 2026-11-13, tras las olas 19–21 de CI-7 (local, no CI):** 656 ficheros `tests/test_*.py`. Suite completa sin `slow`, `perf` ni `external`, en 4 grupos en paralelo y con el mismo comando: **18 810 pasan, 0 fallos**, 148 saltadas, 1 xfail (5549 + 4018 + 4224 + 5019; de 40 a 59 min por grupo). La documentación se editó mientras corría, así que después se repitieron los 13 ficheros que leen `CIRCUITS_LAB*`, `CHANGELOG`, los gates y este documento: 875 pasan. No se ejecutaron las `slow`, las `perf`, las `external` (sin ngspice) ni la CI de GitHub.

**Actualización 2026-11-13 (local, no CI):** 653 ficheros `tests/test_*.py`. Suite completa sin `slow`, `perf` ni `external`, en 4 grupos en paralelo (`pytest -o addopts="" -q -p no:cacheprovider -m "not slow and not perf and not external"`), después de las olas 16–18 de CI-7 y de corregir la prueba de la página de la ola 15: **18 759 pasan, 0 fallos**, 148 saltadas, 1 xfail (4816 + 5418 + 3984 + 4541; de 38 a 53 min por grupo). No se ejecutaron las `slow`, las `perf`, las `external` (sin ngspice) ni la CI de GitHub.

**Actualización 2026-11-12 (local, no CI):** el árbol tiene 650 ficheros `tests/test_*.py`. La última ejecución completa sin `slow`, `perf` ni `external` se hizo en 4 grupos en paralelo, con `pytest -o addopts="" -q -p no:cacheprovider -m "not slow and not perf and not external"`. Resultado: **18 672 pasan**, 148 saltadas, 1 xfail y **6 fallos**, todos de la ola 15 de CI-7 (rama `claude/modest-faraday-mpfdtw`, `GATE-CIRCUITS-LAB-CI7-15.md`). Se corrigieron y sus ficheros pasan, pero la suite entera no se ha repetido después. La ejecución completa anterior, de CI-6, dio 18 611 pasan y 0 fallos (`GATE-CIRCUITS-LAB-CI6-6.md`). No se ejecutaron las `slow`, las `external` (sin ngspice) ni la CI de GitHub. La tabla de arriba es la línea base anterior a D5 y no se ha recontado por área.

**Actualización UX 2026 (snapshot histórico 2026-09-29):** el árbol tenía entonces 168 ficheros de test y 4962 tests (más 8 del recorrido de
certificación, `test_ux_certification.py`). El rediseño añadió 136 tests en 10 ficheros (`test_practice_service`,
`test_ux_routes`, `test_ux_shell`, `test_ux_engineering`, `test_ux_practice`, `test_ux_dialogs`, `test_ux_motion`,
`test_ux_windows`, `test_ux_polish`, `test_ux_certification`) y actualizó los que fijaban 13 páginas o el volcado de texto
plano. Resultado y clasificación de fallos en `docs/gates/GATE-UX-2026-CERTIFICATION.md` §5.

**Actualización 2026-11-17 (local, no CI):** se añadieron `tests/test_startup_profile.py` (3 tests) y `tests/test_f15_error_dialog_ui.py` (1 test) y se amplió `tests/test_f15_app.py` a 36 funciones de test. Resultados targeted observados: 5 tests de instrumentación/mensaje; 31 tests de UI/UX/contratos con `pytest -n 4`; 202 tests de errores/aplicación/F9/seguridad con 1 salto; 1 test UI end-to-end del diálogo de borrado. No se ha recontado el árbol ni repetido la suite completa: la tabla histórica sigue siendo la línea base pre-D5.

**Actualización 2026-11-19 (local, no CI, tras el merge del PR #57):**
- Regresión UX/UI amplia: 13 ficheros `test_ux*.py` + `test_ui*.py`, **todos pasan** (en grupos: `test_ux_certification` 8, `test_ux_routes` 9, los otros 11 ficheros en verde con `-n`). En serie `test_ux_certification` tarda ~17 s por test y `test_ux_shell` es lento de forma preexistente: la pasada conjunta superó 15 min y se dividió; no es un fallo.
- Fase 2 (LaTeX, traída por el remoto): 12 ficheros `test_*latex*.py` con `QT_QPA_PLATFORM=offscreen` y `-n 4` → **121 passed, 10 skipped**. Los skips son de la vista QWebEngine bajo `offscreen`; no se afirma la renderización en pantalla real ni el `.exe` con WebEngine (pendiente de verificación en Windows). No se ejecutó la suite completa ni el CI remoto.
- Fase 4 (regla 11, validación motor ↔ soluciones oficiales): comando canónico de `CIRCUITS_VALIDACION_OFICIAL.md` (3 ficheros) → **39 passed, 2 xfailed estrictos** (uno es la discrepancia P2b documentada: oficial −0,15 V, motor −0,173 V). Los **37 ficheros `test_circuits_*_motor.py`** → **363 passed, 22 xfailed estrictos** (discrepancias documentadas en el catálogo), `exit 0`, 0 failed. Comandos: `PYTHONPATH=src python -m pytest <ficheros> -q -p no:cacheprovider -n 4`. Esto valida **sólo los apartados con solución oficial ejecutados por el motor**: el catálogo sigue registrando 19 no soportados, 4 discrepancias en el cuadro de exámenes, 1 fallo preexistente y CI remoto no ejecutado. No implica corrección general de los solvers ni que la suite completa pase.
- Auditoría de MathLab / regla 11 (2026-11-19): nuevo catálogo `docs/labs/MATHLAB_VALIDACION_OFICIAL.md` con 11 ficheros fuente y **286 tests** medidos (`--collect-only -q`) y reejecutados (**286 passed, exit 0**) — la cifra histórica «240 en 8 ficheros» del gate no era reproducible. El catálogo registra 14 casos con respuesta oficial trazable (14 coinciden, 0 discrepancias, 0 no soportados) tras reparar los 7 tests que comprobaban álgebra escrita a mano (los 4 últimos el 2026-11-19, entrada 41 del CHANGELOG). Se repararon 7 tests tautológicos para que ejerciten el motor y se amplió `tests/test_mathlab_validacion_oficial.py` (15 tests: 7 guardas AST, 1 coherencia del catálogo y 7 cifras oficiales por el motor). Verificación local: 15/15 nuevos, 286/286 en las 11 suites oficiales. No se ejecutó la suite completa ni CI remoto.
- ML-24 (supremo/ínfimo y cotas racionales, 2026-11-19): `tests/test_mathlab_cotas_racionales.py` (6), `tests/test_mathlab_cotas_op.py` (4) y `tests/test_mathlab_sup_inf.py` (6) en verde; gates `test_mathlab_ml11.py`, `test_mathlab_contrato_ml12.py`, `test_mathlab_ui.py`, `test_mathlab_arch.py`, `test_mathlab_docs_contra_motor.py` y `test_mathlab_oraculo_calculadoras.py` en verde; `pulido.certifica()` → 127 operaciones comprobadas, 0 fallos, 0 sin muestra. Registro de muestras, bloque UI y docs sincronizados. No se ejecutó suite completa ni CI remoto.
- ML-25 (sustituciones de Euler y ley de los grandes números, 2026-11-19): `tests/test_mathlab_euler.py` (10) y `tests/test_mathlab_grandes_numeros.py` (9) en verde (19/19); gates `test_mathlab_ml11.py`, `test_mathlab_contrato_ml12.py`, `test_mathlab_ui.py`, `test_mathlab_arch.py` y `test_mathlab_oraculo_calculadoras.py` en verde (197 tests); `pulido.certifica()` → 129 operaciones comprobadas, 0 fallos, 0 sin muestra. Comando: `$env:PYTHONPATH='src'; python -m pytest tests/test_mathlab_euler.py tests/test_mathlab_grandes_numeros.py -q -p no:cacheprovider`. `pytest-xdist` (`-n`) no está instalado en este entorno, así que los gates se corrieron en serie. No se ejecutó suite completa ni CI remoto.
- ML-26 (ampliación de ML-25, 2026-11-19): Euler con √a irracional sobre ℚ(√a) (`euler_torres.py`) y ley débil ampliada a binomial/uniforme discreta, recurrencia hasta `n=2000` y presupuesto explícito. `tests/test_mathlab_euler.py` (14) y `tests/test_mathlab_grandes_numeros.py` (17); mismos gates → **236 passed**; `pulido.certifica()` sigue en 129/0/0. Sin ids nuevos, sin suite completa ni CI remoto.
- ML-27 (todos los métodos, 2026-11-19): tres formas de Euler con √ irracional y `forma` seleccionable desde la calculadora; cinco leyes iid con cola exacta y cinco cotas (Markov, Chebyshev, Cantelli, Hoeffding, Chernoff) en grandes números; Poisson parcial con sello `solo_numerico` y aviso. `tests/test_mathlab_euler.py` (25) y `tests/test_mathlab_grandes_numeros.py` (32); mismos gates → **262 passed**; `pulido.certifica()` 129/0/0. Sin suite completa ni CI.
- ML-28/29 (grupos y verificación de demostraciones, 2026-11-19): `grupos.py` (ℤₙ, ℤₙ*, Sₙ n≤7, Dₙ, Aₙ, productos, subgenerado, clases, normalidad, cociente) y `pruebas.py` (verificador de certificados de 5 reglas, con rechazo de casos falsos). `tests/test_mathlab_grupos.py` (21) y `tests/test_mathlab_pruebas.py` (22); todos los tests dirigidos (incluidos Euler y grandes números) → **307 passed**; `pulido.certifica()` → 131/0/0. Las trazas de manual siguen clasificadas como no verificadas. Sin suite completa ni CI.
- ML-30 (secciones §3 y §4 del inventario, 2026-11-19): el verificador de demostraciones pasa a 7 reglas con cuantificación finita y el sello falso del camino heredado `teorema`+`demostracion` se degrada a `solo_numerico`; se corrigen la derivada direccional en puntos no diferenciables (definición por límite), el cambio directo entre sistemas curvilíneos y el `ln` de términos superexponenciales. §4 se reclasifica con evidencia: resuelto, imposible/decisión de alcance o factible acotado. `tests/test_mathlab_pruebas.py` (34), `tests/test_mathlab_teoremas_calculo.py` (39) y `tests/test_mathlab_s4_rechazos.py` (15); todos los dirigidos → **373 passed**; `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- Reconciliación documental (2026-11-19): los estados de familia de `COVERAGE_CATALOG.md` pasan a `IMPLEMENTADO_SIN_CERTIFICAR`/`IMPLEMENTADO_PARCIAL` salvo M-06/M-08 en alcance acotado; D11 y §17 de `MATH_LAB.md` dejan de afirmar certificación general; cifra vigente 131 con fechas históricas preservadas. Verificación: 70 tests de documentación/validación y 365 de operaciones y gates en verde; `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- S-01 implementado por decisión del usuario (2026-11-20): pills `COMPUTING`/`NEEDS REVIEW`/`ERROR` con detalle en tooltip, enum `UiState` intacto. Bloque de estados → **106 passed**; analizador lógico → **37 passed**. Sin suite completa ni CI.
- Copia UI en español (2026-11-20): se eliminan los 14 marcadores `(s)` y se corrigen placeholders, plurales, fechas, cabeceras de Actividades, etiquetas de búsqueda, tooltips y el título del dock. Regresiones dirigidas: `test_ui_copy_polish`+`test_ui_search` → **25 passed**; `test_circuits_ci7_ola37_vista` → **15 passed**; `test_ux_practice` → **29 passed**; bloque Práctica/Dashboard/CI-13 → **66 passed**. Sin suite completa ni CI.
- Verificador de demostraciones a 15 reglas (2026-11-20): nueva regla `division_polinomica` con rederivación exacta de `A ≡ B·Q + R` y `grado(R) < grado(B)`. `test_mathlab_pruebas.py` + `test_mathlab_teoremas_calculo.py` → **178 passed**. No es validación de regla 11. Sin suite completa ni CI.
- Punto 5, extras y regla 11 (2026-11-20): instalado `.[reports]`; `test_circuits_ci15_informe_ui.py` → **50 passed, 5 skipped**. Se añaden tres casos oficiales al catálogo de MathLab (2 de `EV.discusion_parametro`, 1 de `VC.convolucion`) con el aviso de que no validan las operaciones huecas; recuento 19/19. Regresión de regla 11 → **71 passed**. Sin suite completa ni CI.
- Diagnóstico de escalado simulado (2026-11-20): la ventana real se construyó con `QT_SCALE_FACTOR` 1.0/1.25/1.5/2.0 (`QT_QPA_PLATFORM=offscreen`, `QT_QPA_FONTDIR=C:\Windows\Fonts`). En los cuatro casos sigue habiendo 17 pestañas y la ventana conserva 1000×700 lógicos; el mínimo baja con el factor (800×600 → 400×400). Capturas en `%TEMP%\opencode\acore-qa\acore-qa-scale-*.png`. **No es verificación de DPI físico**: solo escalado simulado por Qt; el contenido largo sigue requiriendo scroll.
- Layout redimensionable en Aeroespacial, Circuitos, Práctica y Laboratorio virtual (2026-11-20): `QSplitter` horizontal en seis cuerpos de panel, con mínimos reducidos y sin persistencia. `test_ui_resizable_panels.py` (12, seis diagnósticos offscreen a 900×600) y su bloque de regresión → **108 passed**. DPI real no verificado. Sin suite completa ni CI.
- Layout redimensionable en Ejercicios (2026-11-20): `QSplitter` en lugar del ancho fijo 400, mínimo 300 en entradas y resultado extensible; `test_ui_exercises_layout.py` (5) con diagnóstico offscreen a 900×600. Bloque layout + resultados + E01 → **129 passed**. DPI real a 125/150/200 % **no verificado**.
- Extras opcionales de informes (2026-11-20): `pyproject.toml` declara
  `pip install -e ".[reports]"` (`python-docx` + `pillow`). En este entorno no
  están instalados, por lo que cuatro tests de `test_circuits_ci15_informe_ui.py`
  fallan con `ModuleNotFoundError` al generar DOCX o extraer imágenes de PDF;
  son fallos de entorno, no del código, y no se han marcado como `xfail`.
- Resultados estructurados en Ejercicios (2026-11-20): `Metric` + `KeyValueList` sobre el texto heredado, que se conserva byte-idéntico. `test_ui_exercises_structured_result.py` (11) y la regresión conjunta de 5 ficheros → **265 passed**. Sin suite completa ni CI.
- UX 2026-11-20, segunda tanda (2026-11-20): confirmación de borrado sin id crudo, cuatro mensajes sin nombre de excepción, análisis incompatibles no seleccionables en VirtualLab, sintaxis visible en Ejercicios y sin fallback al primer hit en la paleta. Regresiones: `test_ui_error_messages`+`test_latex_view`+`test_ui_search`+`test_circuits_ci15_previos` → **67 passed**; `test_f15_error_dialog_ui`+`test_f15_virtual_lab_ui`+`test_ui` → **14 passed**; `test_f8e_netlist_parameters`+`test_circuits_ci15_informe_ui` → **76 passed, 6 skipped**, con 4 fallos por falta de extras opcionales `python-docx`/`pillow` (entorno, no código). Se corrigió además la detección de versión en `from_netlist()` para nombres con corchetes. Sin suite completa ni CI.
- UX 2026-11-20: vista previa de desigualdades en MathLab, jerga de fase retirada de Ajustes/tooltips, botón «Crear asignatura…» en el estado vacío y paleta Ctrl+K con pista en español y mensaje de sin resultados. Regresiones: `test_mathlab_ui.py` + `test_ui_search.py` → **44 passed**; cuatro ficheros de UI (`test_ui`, `test_ui_academic`, `test_ui_authoring`, `test_ui_engineering`) → **9 passed**; la persistencia de `shell/route` y el cableado del nuevo botón quedan fijados; además los dos tests que fijan el texto de GREELEC (`test_f15_002_dashboard_lists_real_capabilities`, `test_settings_is_grouped_and_has_no_internal_jargon`) pasan por separado (2 passed). La ejecución conjunta de `test_f15_app.py`+`test_ux_polish.py` se interrumpió y **no** se cuenta como evidencia. Sin suite completa ni CI.
- Cinco puntos concretos F0–F9 (2026-11-19, decisión explícita): retirada de los stubs F0 con auditoría en `GATE-F0.md`, verificación F9 `netlist_ref` opt-in (`test_f9_circuit_simulation.py`, 40 casos; caso oficial MIT 6.003 HW4 P6), modo netlist `engcircuit/8.0` (`test_f8e_netlist_parameters.py`, 30 casos), política de precisión/benchmarks y GUM, y `GATE-F0.md`. Regresión conjunta de 28 ficheros: **799 passed, 2 skipped, 2 deseleccionados** (`-m 'not perf'`); los 2 perf no se ejecutaron en esa run. Sin suite completa ni CI.
- F0–F9, deuda documental y laguna F8-E (2026-11-19): seis tests nuevos en `test_f8e_dependent_sources.py` para `verify_with_load` con fuentes E/G (103/103 en local, `addopts` vacío para ver el recuento), sin cambio de motor; `D6-QUESTION-BANK.md` reconciliado con el gate y su CI histórica. Sin suite completa ni CI nueva.
- Últimos casos acotados (2026-11-19): `ln` de sumas por término dominante negligenciable y `sqrt(S²)=|S|` en `raiz_exacta` con semántica declarada de `abs`. Tests nuevos `test_mathlab_s4_ln_suma.py` (34) y 14 de pruebas; bloques y regresión dirigida en verde (2 skips), `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- Segunda pasada ML-24…37 (2026-12-07): ampliaciones del motor (escala en `sustitucion_euler`, parámetros y gaussianas en convolución de densidades, uniforme continua y cálculos sin ley en `grandes_numeros`, SVD completa, convolución causal no integrable y entrada de texto en `senales`, raíces irracionales/complejas en `rango_parametrico`, regla `induccion_suma`, refinado automático en `cotas`) y regresión de un `TypeError` con trozos desde −∞ en `senales`. Tests nuevos `test_mathlab_ampliaciones_ml24_37.py` (43, oráculos propios, no regla 11); regla 11 en `test_mathlab_validacion_oficial_internacional.py` (36 ejecuciones; §5 del catálogo: 37 en alcance, 33 resueltos, 4 no soportados, 2 excluidos). Solo local; sin suite completa ni CI.
- Tercera pasada ML-24…37 (2026-12-07): los 4 no soportados de la §5 pasan a resolverse en el motor (`grandes_numeros/extremos_intervalo`, regla 17 `induccion_producto`, `campos/corte` simbólico, criba simbólica f∗δ(t−τ) en `distribucion`). `cotas` acota `exp`, potencias y decimales, y corrige `sqrt_bounds` con radicando no entero (antes «sqrt(1/4) > 1» salía demostrada). `limite` avisa del lado impuesto por el dominio. Tests: `test_mathlab_ampliaciones_ml24_37.py` (88 ejecuciones; oráculos de fuerza bruta en `Fraction`, mpmath a 50 dígitos y dispersión de la guía); regla 11 en `test_mathlab_validacion_oficial_internacional.py` (45 ejecuciones; §5: 45 en alcance, 45 resueltos, 0 no soportados, 2 excluidos). Suite MathLab local (`-k "mathlab or math_lab"`, `-n 4`): 6700 passed, 15 skipped. `pulido.certifica()`: 131 comprobadas, 0 fallos. Sin CI remoto.
- Cuarta pasada ML-24…37 (2026-12-07): se quitan las tres limitaciones de la tercera. `extremos_intervalo` general (intervalo no simétrico, cerrado, μ fuera) con testigo exacto y certificado dual. `induccion_producto` admite bⁿ, (n + c)! y exponentes enteros lineales en la cota. La criba simbólica admite δ(αt − β), g(t)·δ y δ⁽ᵏ⁾ con k ≤ 3. Tests en `test_mathlab_ampliaciones_ml24_37.py` (124 ejecuciones), con oráculos: LP en malla con scipy, fórmulas de Cantelli/Selberg, productos exactos con `math.factorial` y fallos cerrados. Suite MathLab local (`-k "mathlab or math_lab"`, `-n 4`): 6736 passed, 15 skipped. `pulido.certifica()`: 131 comprobadas, 0 fallos. Sin CI remoto.
- Fuentes para los casos ampliados (2026-12-07): regla 11 en `test_mathlab_validacion_oficial_internacional.py` (56 ejecuciones; §5: 56 en alcance, 53 resueltos, 1 parcial, 2 no soportados, 2 excluidos) con 6.042 S02/S05, UQ MATH1061, Stanford EE102 y Ulaby & Yagle. `extremos_intervalo` acepta semirrectas. Regresión corregida: «u(t)» como f se tomaba por función abstracta y la criba fallaba con NO_RULE. Tests propios: 136 en `test_mathlab_ampliaciones_ml24_37.py`. Suite MathLab local (`-k "mathlab or math_lab"`, `-n 4`): 6759 passed, 15 skipped. `pulido.certifica()`: 131 comprobadas, 0 fallos. Sin CI remoto.
- Quinta pasada (2026-12-07): entrada abstracta ∗ núcleo a trozos (`DS.convolucion_abstracta`) y sumas de convoluciones con «∗» (`DS.convolucion_combinada`); §5: 56 en alcance, 56 resueltos, 0 parciales, 0 no soportados, 2 excluidos. Tests propios: 149 en `test_mathlab_ampliaciones_ml24_37.py`, con oráculo scipy.integrate.quad sobre la definición de convolución e identidades conocidas (pulso ∗ pulso = triángulo). Suite MathLab local (`-k "mathlab or math_lab"`, `-n 4`): 6772 passed, 15 skipped. `pulido.certifica()`: 131 comprobadas, 0 fallos. Sin CI remoto.
- Sexta pasada (2026-12-07, «límites que quedan»): `leer` desarrolla un factor por una suma con u/δ; `convolucion_abstracta` admite letras en el núcleo (integrales orientadas, contraste con instancias concretas) y posiciones solo numéricas (sello `solo_numerico`). §5 sin cambios (56/56, 2 excluidos); el núcleo no constante con x genérica sigue sin ejercicio oficial. Tests propios: 167 en `test_mathlab_ampliaciones_ml24_37.py` (oráculos scipy quad y brentq, expresión sin desarrollar evaluada en Python). Suite MathLab local (`-k "mathlab or math_lab"`, `-n 4`): 6790 passed, 15 skipped. `pulido.certifica()`: 131 comprobadas, 0 fallos. Sin CI remoto.
- ML-36 (últimos rechazos accionables, 2026-11-19): `RealRoot` en los llamadores de Abel-Ruffini (Laplace/EDO), familia Lagrange/d'Alembert, Puiseux de orden fraccionario, superexponencial con signo decidible y verificador a 14 reglas. Tests nuevos `test_mathlab_s4_abel_edo.py` (26), `test_mathlab_s4_escala.py` (36) y 27 de pruebas; bloques y regresión dirigida en verde (skips por dependencias ausentes); `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- Regla 11 (2026-11-19): dos casos oficiales de SVD (UPC Álgebra 12-01-2021 P4c y 09-01-2023 P4c) entran en la §2 del catálogo con salida del motor por entrada pública; el catálogo pasa de 14 a 16 casos trazables y `test_mathlab_validacion_oficial.py` a 16 tests. U/V quedan fuera por falta de respuesta oficial impresa; el resto de capacidades nuevas se declaran como gap con hallazgos explícitos (rango paramétrico no soporta los ejercicios oficiales; guía de ondas solo en PhysicsLab).
- Cierre de redacción (2026-11-19): `diagonalizar` muestra radicales con `texto_autovalor` en vez del `repr` del nodo, y se aclaran las fronteras IEEE 754 / MATLAB entre `MATH_LAB` y `DIGITAL_DESIGN_LAB`. 146 tests dirigidos en verde (1 skip), `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- ML-34 (verificador, 2026-11-19): `induccion_polinomica` y `absurdo` con re-derivación exacta y límites declarados; `test_mathlab_pruebas.py` pasa de 61 a 86 casos (125/125 con `teoremas`), 8 ficheros dirigidos en verde, `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- ML-33 (verificador de demostraciones, 2026-11-19): tres reglas nuevas con kernel exacto — `desigualdad_cadena`, `congruencia` y `por_casos` — con límites declarados y rechazo de certificados manipulados. `test_mathlab_pruebas.py` pasa de 34 a 61 casos; 8 ficheros dirigidos (incluidos teoremas, contrato, UI, arquitectura y docs) en verde; `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- ML-32 (cuatro rechazos finales de §4, 2026-11-19): SVD exacta U,V de espectro cuadrático, rango paramétrico por menores cableado en `espacios`, convolución de distribuciones con soporte compacto y colas exponenciales exactas en señales. Tests nuevos `test_mathlab_svd_exacta.py`, `test_mathlab_rango_parametrico.py`, `test_mathlab_convolucion_distribuciones.py` y `test_mathlab_colas_exponenciales.py`, con ajuste del test de auditoría que esperaba el rechazo SVD; bloques verdes (1 skip por NumPy ausente), regresión dirigida en verde y `pulido.certifica()` 131/0/0. Sin suite completa ni CI.
- ML-31 (cuatro rechazos de §4, 2026-11-19): autovectores irracionales de espectro cuadrático sobre ℚ(√d), modo evanescente en guía bajo corte, resultado `escape` con v∞ verificada y Puiseux en puntos finitos/laterales. Tests nuevos `test_mathlab_autovectores_irracionales.py`, `test_mathlab_campos_corte.py`, `test_mathlab_fisica_escape.py` y `test_mathlab_puiseux_finito.py`, más los ajustes de `ml3_huecos` y `ml16`; bloques verdes (2 skips por `sympy`/`mpmath` ausentes) y regresión dirigida en verde; `pulido.certifica()` 131/0/0. Sin suite completa ni CI.

Conversor §4 D5: headings/párrafos/listas (`TestHTML`, `test_headings_paragraphs_lists`),
enlaces/imágenes (`test_links_exact_and_dangerous`, `test_images_become_cas_references`,
`test_data_uri_and_remote`), tablas (`test_table_grid_equivalence`, `TestTabular`,
`test_rowspan_colspan_semantic`, `test_empty_cells_and_corrupt_table`),
fórmulas (`TestMath`, `test_mathml_*`, `test_omml_*`), código (`code_block` mermaid,
`test_code_table_detected`), Unicode/entidades (`test_encoding_vectors`,
`test_mathml_simple_complex_unicode`, escapes), malformado
(`test_malformed_html_never_drops_text`, `test_malformed_and_security`),
límites (`test_huge_*`, `test_csv_large_truncated`, `test_zip_bomb_guards`,
`test_cells_no_execution`), determinismo (`test_digest_*`, goldens,
`test_batch_deterministic_errors`), seguridad (`TestAssetsSecurity`,
`test_no_scripts_or_handlers_survive`, `javascript:*`).

## 8. Decisiones D5 (auditoría)

- **Sin eliminaciones**: cada fichero cubre capa/contrato distinto
  (p.ej. `test_schedule` = dominio Series vs `test_f4_schedule` =
  servicio calendario+ICS; `test_results` = escalas vs `test_grading` =
  equivalencia Gestion). Eliminar perdería cobertura.
- **Sin tests redundantes nuevos**: solo huecos reales → +12 servicio
  F13-ext (§5 D5: identidad, adaptadores, persistencia, aplicación
  remota, límites `AC-SYN-001`) y +8 contratos D5 (AST F13-ext/D4,
  pureza dominio sync, markers, perf).
- **Markers añadidos** (`arch`, `repro`, `perf` + registro `perf`):
  metadato aditivo, cero cambio de comportamiento, CI intacto
  (sigue ejecutando lo mismo).
- **Perf**: clasificado, NO excluido del gate, umbrales intactos.
  El flake `test_perf_academic_scale` (D4 run #4, runner lento) queda
  documentado, no enmascarado.
- **Código certificado tocado**: nada. Solo tests + `pyproject`
  (registro de marker) + docs.

## Física en local

`python tools/physics_tests.py` (admite argumentos de pytest). No pases decenas de ficheros sueltos a
pytest: recorre `tests/` una vez por cada uno.

Fallo conocido (2026-12-22): `tests/test_d5_contracts.py::test_all_used_marks_are_registered` falla porque
se usa la marca `qt_no_exception_capture` sin registrar.
