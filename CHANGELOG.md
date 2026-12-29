# Changelog

Historial resumido de AcademicCore. El detalle completo de commits históricos anteriores se conserva en `git log`.

## 2026-12-29 — Resolución tipo examen en los 6 laboratorios, calculadoras ADC/REBT, IA local en QML y validación ETSETB

- **Resolución tipo examen (cálculos previos + apartados encadenados `a) -> b) -> c)`) en los 6 laboratorios**:
  - Motor deductivo general `application/deductive_chain.py` (encadenamiento hacia adelante con poda mínima del árbol de pasos: deduce automáticamente 3, 4, 5 y hasta 6 cálculos previos desde pocos datos iniciales y resuelve múltiples objetivos en un mismo apartado, *fail-closed* si falta algún dato).
  - Ampliación de leyes ETSETB: ondas planas/óptica/fotónica (EAFO: `v`, `λ`, `k`, `η`, `θ_B`, `θ_c`, `⟨S⟩`, `E_0`, `H_0`, `E_fotón`), Pouillet/RC-RL/MOSFET/op-amp (AC/CEM), CMOS Elmore/potencia/memorias (DD) y análisis espectral DFT (SST: `Δf`, `F_k`, `f_k`).
  - Respaldo opcional con Ollama local en `exam_solver.py` y `ExamSolverBridge` (`LocalReader.TRIED` ampliado con `qwen2.5:3b`/`qwen2.5:1.5b`/`qwen2.5:7b`; `engines/ai.py` optimizado con `num_ctx=2048` y `think=False` solo en modelos razonadores; corrección `SL.digital` en `logic_exam_solver.py`).
  - **Soporte nativo de catalán** (`normalize_catalan` en `application/exam_solver.py`) para los 6 laboratorios y **extractor limpio de problemas** (`application/exam_extract.py`) que salta cabeceras administrativas UPC/ETSETB/ATENEA y secciones de solución.
  - Correcciones en auditoría masiva de los 304 exámenes reales: `logic_exam_solver.py` (`entries[0].go` y `out.values`/`out.headline` en `logic_calcs.Result`, 0 excepciones en DD) y guarda en `physics_parts.py` para no lanzar puentes cuando no hay tema detectado.
  - Núcleo común `application/exam_solver.py` (`ExamStep`, `ExamQuantity`, `ExamPartResult`, `ExamSolution`, `solve_exam(text, domain="auto")`, soporte de hipótesis locales *override* y comportamiento *fail-closed* por apartado).
  - **Física** (`application/physics_parts.py`): `solve_exam_physics` con deducción multi-paso entre temas (puentes cinemática/energía/Ohm/ondas) y encadenado de apartados.
  - **Matemáticas** (`application/math_exam_solver.py`): `solve_exam_math` con pasos previos en recta tangente/normal (`f(x0) -> f'(x) -> m -> recta`), extremos y clasificación (`f' -> raíces -> f''`) e integrales encadenadas por contexto simbólico.
  - **Circuitos** (`application/circuit_exam_solver.py`): `solve_exam_circuits` con cadenas multi-paso (`Vin, R1, R2 -> Vth (divisor) + Rth (serie-paralelo) -> thevenin-carga / máxima potencia`; RF `Z0, ZL -> Γ_L -> ROE/VSWR y pérdidas de retorno`) y respaldo `statement_tools`.
  - **Lógica digital** (`application/logic_exam_solver.py`): `solve_exam_digital` con cadena booleana (`tabla -> canónica -> Quine-McCluskey/Petrick SOP/POS -> riesgos estáticos`) y cadena temporal (`t_cq + t_comb + t_setup -> T_min -> f_max + margen hold`).
  - **Señales y Sistemas** (`application/signals_exam_solver.py`): `solve_exam_signals` con encadenado en sistemas discretos (`H(z)/causalidad/BIBO -> h[n] -> |H(e^{jω})| -> salida y[n]`) y muestreo (`f_max -> f_Nyquist -> alias / bit rate`).
  - **Aeroespacial** (`application/aero_exam_solver.py`): `solve_exam_aero` con encadenado orbital (`h -> a, e, v, T`), transferencia de Hohmann (`v1, v2 -> a_t -> Δv1, Δv2, Δv_total, t_trans`) y enlace RF (`h, el -> slant range -> FSPL -> P_rx`).
  - **Pantalla QML unificada «Resolver examen completo (a, b, c…)»** (`labs/exam`, `ui/qml_exam_solver.py`, `ui/qml/ExamSolver.qml`, registrada en `routes.py`, `qml_bridges.py`, `Shell.qml` y accesible desde el banner superior de `Labs.qml`): selector de dominio, 6 ejemplos rápidos (uno por laboratorio), cálculo en segundo plano sin bloquear la UI, visualización diferenciada de cálculos previos, datos heredados entre apartados y aviso *fail-closed* por apartado (`tests/test_qml_exam_solver.py`).
  - Suite de pruebas en `tests/test_exam_solver_all_labs.py` (8/8 en los 6 laboratorios + cadenas matriciales y filtro RC + *fail-closed*).
- **Enunciado → calculadora (`statement_tools.py`)**: añadidas las 5 recetas pendientes — ciclo de trabajo buck/boost sin componentes, `mos-q` por `K`, coeficiente de reflexión `Gamma_L` (`rebotes`), código digital de ADC (`calc_adc` con `vin` opcional) y nueva calculadora de caída de tensión en cable REBT (`caida-cable` en `circuit_tool_adapters_power.py` / `circuit_tool_power.py`; `tests/test_statement_tools.py`: 64/64).
- **IA local conectada en pantallas QML de Digital y Señales**: `DigitalReader` expuesto en `LogicTableBridge` + `SecondNote` en `LogicTable.qml`, y `SignalsReader` expuesto en `DiscreteBridge` + `SecondNote` en `Signals.qml` (`LabReader` con `other` y `show()`; `tests/test_statement_ai_labs.py`: 9/9).
- **Validación Regla 11 con exámenes oficiales resueltos**:
  - Lógica digital avanzada (`tests/test_digital_validacion_oficial_avanzado.py`: 8/8 — scan, BIST LFSR con corrección de bucle infinito en `logic_selftest.period()`, CDC Gray, bridging wired-AND/OR, tablas de páginas x86-64/Sv32/Sv39 y FSMs concurrentes).
  - Exámenes reales ETSETB-UPC (`tests/test_etsetb_validacion_oficial.py`: 6/6 — DD Parcial QT26 P1a CLZ4 y P2a Mealy, DD Control QT24 P1b-c BLOC con inespecificaciones, SST Parcial 1 2022 Eje 1e, SST Control 2 2020-21 Q6 y CEM Parcial 2024 P1b).
- **Estabilidad QML y Física**:
  - `despeje_de_formulas.py`: comprobación de rango completo del Jacobiano (`_jacobiano_pleno`) y descarte rápido de sistemas algebraicamente dependientes/subdeterminados en `_resolver_sistema_nxn` (evita soluciones espurias en sistemas singulares como `caida` sin `g` y acelera 26× la segunda lectura local).
  - `AcScene3D.qml`: sustituidos tokens inexistentes `Theme.bad`/`Theme.ok` por `Theme.error_ink`/`Theme.success_ink`.
  - `tests/test_qml_films.py`: helper `_raw(img)` para mantener vivo `QImage` durante `constBits().tobytes()` en PySide6 6.11 / Python 3.14.

## 2026-12-28 — Puesta a punto QML, rendimiento, demostrador formal (25 reglas), 5 servicios en «Más cálculos» e IA local en Digital y Señales

- **Arranque y marco QML**: nuevo loader minimalista estilo Apple HiDPI (2×, esquinas translúcidas, sin barra de progreso ni número de versión) en `ui/startup.py` (`tests/test_product_startup.py`: 3/3); barra lateral ampliada (`74 / 88 px`) con `elide` en `Shell.qml` para evitar recortes en `Asignaturas` y `Laboratorios`.
- **Orden y agrupación de archivos**: orden de prioridad **PDFs primero** (PDF → docs → imágenes → texto → código/datos → resto, con orden natural y respeto al orden manual dentro del mismo tipo) en Biblioteca (`ui/qml_library.py`, 52/52) y Proyectos (`ui/qml_projects.py`, `ProjectFiles.qml`, 51/51, con agrupación visual por etiqueta `fileGroups`).
- **Rendimiento en base grande (2 628 archivos / 37 asignaturas en Windows real)**:
  - `application/library.py`: importación perezosa de `error_notebook` y `circuits.exercises.respuesta` (primer clic en Biblioteca: **`1 147,5 ms` → `129,0 ms`**).
  - `application/subject_overview.py`: `activities()` consulta solo actividades sin traer `refs_of` ni `topics_of` (`so.activities('subject:sm')`: **`191,8 ms` → `53,6 ms`**; `H.pending()`: **`189,1 ms` → `63,4 ms`**).
  - `ui/qml_home.py`: `H.latest()` con estrategia *stale-while-revalidate* en hilo propio (`_latestReady`); `ui/qml_library.py`: miniaturas con `singleShot(16 ms)` sin bloquear eventos ni `propose`/`take`.
- **Matemáticas (demostrador formal)**: 3 nuevas reglas 100 % exactas en `pruebas_reglas_generales.py` / `pruebas_base.py` / `pruebas_verifica.py` — `desigualdad_intervalo` (Sturm exacto en `ℚ[x]` sobre `[a, b]`/`(a, b)`), `identidad_trigonometrica` (sustitución racional exacta de Weierstrass en `ℚ(t)`) y `reduccion_al_absurdo` (insatisfacibilidad exacta de `premisas ∧ ¬conclusión`), subiendo el verificador a **25 reglas exactas** (`tests/test_math_pruebas_reglas_generales_ext.py`: 30/30).
- **Servicios de `application/` en «Más cálculos»**: añadidos `digital_externos` (7 piezas), `explain_service` (39), `simulacion_cola` (11), `simulacion_contraste` (4) y `simulacion_maestria` (9) a `tools/engine_index.py` y `application/engine_run.py`, y regenerado `resources/engine_index.json` (`1 355` módulos).
- **Segunda lectura local con IA (Ollama) en Lógica digital y Señales**: nuevo módulo `application/statement_ai_labs.py` (menú cerrado, doble lectura con orden invertido, rechazo de números inventados y validación determinista contra `statement_labs`) y puentes `LabReader` / `DigitalReader` / `SignalsReader` en `ui/qml_second_reading.py` (`tests/test_statement_ai_labs.py`: 8/8 con stub determinista).
- **Higiene del repositorio**: consolidación de `CHANGELOG.md`, eliminación de documentos históricos no referenciados (`docs/gates/`, `docs/migration/`, `docs/phase-reports/`, `docs/superpowers/`) y restos en raíz (`bloque_balance.py`, `guias_upc/`, `.claude/`, `.opencode/`, `.impeccable/`).

## 2026-12-27 — Bloque 2 QML, QtQuick3D, Circuitos, Lógica digital, Señales, Matemáticas, Física e instalador Windows

- **Escenas 3D con `QtQuick3D`** (`AcScene3D.qml`, `qml_scene3d.py`): malla y curvas 3D aceleradas por GPU con respaldo automático en `Canvas` software bajo `offscreen`/`minimal`; escenas 3D interactivas en 12 operaciones de Física (`physics_space3d.py`) y 335/335 dibujos del catálogo de Física.
- **Organización y estudio (Bloque 2 — backend + controles visuales QML)**:
  - Biblioteca: selector manual de color de carpeta (`Library.qml`), panel de anotaciones por página sobre PDF y botón «Al laboratorio ›» (`LibrarySide.qml`).
  - Calendario: «Anular solo hoy», «Mover esta clase…», «Restaurar esta clase» (`Calendar.qml`) e «Importar calendario escolar (PDF)…» (`CalendarSetup.qml`).
  - Asignaturas: registro de horas de estudio (`SubjectSummary.qml`) y fórmula de nota personalizada con `máx`/`mín` en `Decimal` exacto (`SubjectGrades.qml`).
  - Proyectos / Laboratorios: botón reutilizable `SaveProjectButton.qml` («Guardar en proyecto…») en Física, Matemáticas y Circuitos.
- **Circuitos**: dibujo final en fasores y Laplace en Transformar (`qml_transform.py`, `Turn.qml`); vía rápida PLU `Decimal` real en Newton no lineal para transitorios rígidos (`mna/transient.py`, `mna/nonlinear.py`); ampliación del motor exacto por tramos con `ModeloMOSFETTramos` y `ModeloOpAmpSaturacion` (`tramos_bjt.py`) y lectura de `Vγ`/`Rs`/`Vz` en transitorios de diodos (`resolutor.py`).
- **Lógica digital**: analizador DG-10 de lazos con transistores de paso y puertas de transmisión (`analizar_lazo_paso` en `redes_cmos.py`), límites físicos y de refresco de memorias dinámicas DRAM (`analizar_limites_dram` en `memorias_pld.py`), y las 4 prácticas de la placa DE2 (Prácticas 0, 1 `Nucli_P1`, 2 `calc` y 3 `jocDE2`) integradas en `LogicBoard.qml` / `qml_logic_board.py`.
- **Señales y Sistemas**: `SignalsDrillBridge` conectado a «Dominio» (F10 Mastery) y 16/32-APSK + EVM/MER + Monte Carlo en Comunicaciones (`digital_link_study.py`).
- **Matemáticas y Física**: 4 reglas generales iniciales en `pruebas_reglas_generales.py` (20/20 familias en `math_family_gate.py --local-ok`), `mathlab_bridge.py` conectado a `MathDrillBridge`, lector visual OpenCV de diagramas de Venn y sólidos 3D en `math_foto_figura.py`; solver N×N por componentes conexos con respaldo TRF en `despeje_de_formulas.py` y encadenado completo `a) → b) → c)` en `physics_parts.py`.
- **Instalador Windows**: `dist/AcademicCore-1.0.0-Setup.exe` (330,9 MB, PyInstaller 6.21.0 + NSIS 3) con `PySide6.QtQuick3D` y `PySide6/qml/QtQuick3D` empaquetados; smoke test aislado en `offscreen` superado.

## 2026-12-26 — Interfaz QML por defecto en `main`, carpetas animadas, OCR local e IA asistiva

- Fusión completa de `ui/qml-base` en `main` con arranque QML nativo por defecto (`--widgets` como respaldo).
- Carpetas animadas `AcFolderCard.qml` con miniaturas PDF/imagen en `ui/qml_covers.py` y drag-and-drop.
- OCR local con Tesseract + `spa.traineddata` y lectores visuales de esquemas/figuras en Circuitos, Matemáticas, Física, Lógica digital y Señales.
- Segunda lectura opcional con IA local (Ollama `qwen3:4b`) en Física, Matemáticas y Circuitos (`docs/ux/LECTURA_CON_IA.md`).
- «Más cálculos» con índice completo del motor en las 24 pantallas de laboratorio (`tools/engine_index.py`).
