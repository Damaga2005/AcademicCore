# Estado de la app nueva (QML)

Qué hay hecho, qué falta y en qué punto está la rama. Para saber **cómo** se trabaja, lee [`COMO_SE_TRABAJA_QML.md`](COMO_SE_TRABAJA_QML.md).

Foto del **2026-12-31**, integrada en `main` (`PR #346` → `cc15be9f`). Incluye la interfaz QML nativa `ShellView(QQuickView)` con loader minimalista estilo Apple (`ui/startup.py`), barra lateral sin recortes (`Shell.qml`), pantalla unificada **«Resolver examen completo»** (`ExamSolver.qml` + `ui/qml_exam_solver.py`, >320 leyes bidireccionales, visión/OCR CPU y exportación LaTeX/PDF/Word), orden PDF-primero en Biblioteca y Proyectos (`ProjectFiles.qml` agrupado por etiqueta), optimizaciones medidas en portadas/calendario/extractor, OCR local (Tesseract + `spa`/`cat`/`eng`), 25 reglas formales exactas en Matemáticas, todos los servicios de `application/` expuestos en «Más cálculos» (`1 355` módulos / `12 518` entradas en `engine_index.json`), y segunda lectura local con IA (Ollama) también en Lógica digital y Señales. Los recuentos salen del código, no de la memoria; si el código ha cambiado, manda el código.

## 1. Lo primero que hay que saber

1. **La app nueva es ahora el arranque por defecto (`python -m academic_core`)** (`ui/qml_window.py`, en `ShellView(QQuickView)` nativa con Direct3D 11). La ventana antigua (Qt Widgets) sigue disponible como respaldo con `--widgets` (y `--qml` sigue aceptándose). El instalador NSIS (`AcademicCore-1.0.0-Setup.exe`) se compila y pasa smoke test en `offscreen` automáticamente en el job `release` de CI (verificado en verde el 2026-12-31 en el run `53019551916`, 5 m 40 s).
2. **El motor es el de siempre.** Las pantallas usan el motor y la base de datos reales. Los números de la maqueta (`docs/ux/maqueta/proto.html`) son de ejemplo y no se han copiado.
3. **CI de GitHub Actions verificada en verde (30/30 checks):** el run [`53019551916`](https://github.com/Damaga2005/AcademicCore/actions/runs/53019551916) (2026-12-31, commit `17aae41a`, fusionado a `main` en `cc15be9f`) pasó los **24 shards `test`** (incluidos los 90 ficheros `tests/test_qml_*.py` en Ubuntu y Windows × Python 3.12/3.13), los **4 shards `slow`**, **`package`** y **`release`**. Los tests `external` siguen excluidos del gate según `docs/testing/STRATEGY.md`.
4. **Ya está fusionada en `main`** (`cc15be9f`, 2026-12-31).
5. **Límites honestos:** «hecho y verde en CI» quiere decir probado por las suites automatizadas del repositorio (incluidos los 90 ficheros `test_qml_*.py`), no certifica cobertura universal sobre cualquier enunciado libre o píxel de maqueta.
6. **Necesita `numpy`**, declarado como dependencia desde el 2026-12-24 por decisión del usuario (cambia la del 2026-11-25). 28 módulos no se importan sin él, entre ellos `ui/qml_nav`; la ventana antigua sí arranca. La lista cerrada está en `test_circuits_ci16_dependencias.py`. Ya se empaqueta junto con `PySide6/qml/` y `QtQuick3D` en el instalador Windows.

## 2. Tamaño

| Qué | Cuánto |
|---|---|
| Ficheros QML (`src/academic_core/ui/qml/`) | 305 |
| Módulos `ui/qml_*.py` (puentes y dibujo) | 117 |
| Módulos de `application/` | 419 |
| Pruebas `tests/test_qml_*.py` | 90 ficheros |
| Migraciones SQL | 42 (`001`–`042`: incluye calendario, proyectos, informes, errores, biblioteca y práctica) |

## 3. Pantallas

Todas las rutas del menú tienen pantalla. La última, `learn/documents` (2026-12-24): lista de documentos propios, plantillas en español, texto en Markdown con las páginas A4 al lado, borrador automático, versiones que se recuperan y exportación a PDF, Word, LaTeX, Markdown y HTML. No tiene los estados «Revisión / Publicado» ni los vínculos a entregas o exámenes del panel de siempre: solo la asignatura. La tabla de rutas está en `ui/routes.py` (`RAIL`) y la que dice qué fichero abre cada una, en `ui/qml/Shell.qml` (propiedad `screen`).

El detalle de cada pantalla (qué hace, en qué difiere de la maqueta, límites) está en [`PENDIENTES_MOTOR_REDISENO_UI.md`](../roadmap/PENDIENTES_MOTOR_REDISENO_UI.md), en el apartado del punto UI- que se indica. Aquí va el resumen.

### Base

| Punto | Qué es | Dónde |
|---|---|---|
| UI-20 | Colores, letra y componentes `Ac*`: claro, oscuro, alto contraste y daltonismo | `ui/theme.py`, `ui/qml_base.py`, `Ac*.qml`; se ven juntos en `Gallery.qml` |
| UI-21, UI-1 | Marco: menú lateral, migas, atrás y adelante, atajos | `Shell.qml`, `ui/qml_nav.py`, `ui/routes.py` |
| UI-22 | Puente entre Python y QML: hilo aparte, cancelar, errores | `ui/qml_bridge.py`, `ui/qml_screen.py` |
| UI-23 | Gráficas con cursores y zoom, cronogramas, espectrogramas y 3D acelerado por GPU (`QtQuick3D` `View3D` + `QQuick3DGeometry`) | `AcPlot.qml`, `AcTiming.qml`, `AcSpectrogram.qml`, `AcScene3D.qml`, `ui/qml_scene3d.py` |
| UI-24 | Editor de esquemas de Circuitos | `BenchCanvas.qml`, `ui/qml_bench.py` |

### Organizarse y estudiar

| Punto | Ruta | Qué se puede hacer | Lo principal que falta |
|---|---|---|---|
| UI-2 | `home` | Continuar donde se dejó, mes, próximas entregas, errores de hoy | Leer el calendario de la escuela |
| UI-3 | `calendar` | Semana y mes, días A/B, festivos, clases, anular/mover una sola clase (`cancelSession`/`moveSession`), importar `.ics` y calendario escolar en PDF (`importSchoolPdf`) | — |
| UI-4 | `learn/subjects`, `learn/subject/…` | Lista y ficha: actividades, notas (con fórmulas `máx`/`mín` en `Decimal` exacto), registro de horas de estudio (`logStudyHours`), planificación, guía | — |
| UI-5 | `learn/library`, `library/…` | Una carpeta animada por asignatura (`AcFolderCard`) con color elegible a mano (`setFolderColor`), anotaciones por página sobre PDF (`addAnnotation`), envío de apartados directo al laboratorio (`sendPartToLab`), donde se sueltan archivos para guardarlos, exámenes y apuntes, apartados, simulacro, «Preparar examen» | Soltar archivos solo se ha probado simulado, no desde el Explorador de Windows |
| UI-6 | `practice/…`, `learn/mastery` | Ejercicios, exámenes con reloj, plan del día, dominio | Ejercicios de más materias |
| UI-14 | `projects`, `projects/…` | Resumen, tareas, checklist, archivos, circuitos, y «Guardar en el proyecto» desde los laboratorios (`save_from_lab` / `saveFromLab`) | — |
| UI-15 | `reports` | Informe de práctica con diseños, vista previa y PDF; paso a paso; netlist | Probar el lector de enunciados con enunciados reales |
| UI-16 | `errors` | Fallos de toda la app, rehacer y repasar | Tipos de error más finos |
| UI-17 | `settings` | Aspecto, datos, copias (hacer y recuperar), espacio en disco, ajustes | Recuperar una copia en Windows, sin probar |
| UI-18 | Ctrl+K | Buscar pantallas, documentos, calculadoras, fallos, secciones de los laboratorios y operaciones de Matemáticas y Física (`ui/lab_sections.py`) | — |

### Laboratorios

| Punto | Ruta | Qué se puede hacer | Lo principal que falta |
|---|---|---|---|
| UI-7 | `labs` | Portada con buscador y lo último abierto | Seguir en el sitio exacto en los que no son de circuitos |
| UI-8 | `learn/math` | Escribir una cuenta y verla paso a paso, 13 bloques, ejercicios (que suman a «Dominio» / F10 Mastery vía `qml_drill.py` + `mathlab_bridge.py`), demostrador formal con 25 reglas verificables (`pruebas_reglas_generales.py`: divisibilidad entera, desigualdades SOS/Sturm en ℝ e intervalo `[a, b]`/`(a, b)`, equivalencia racional, identidad trigonométrica por Weierstrass exacto en `ℚ(t)`, contrarrecíproco y reducción al absurdo), 20/20 familias `M-00..M-19` certificadas en alcance acotado local, sacar la función de una gráfica, y leer desde foto/portapapeles (`math_photo.py`) triángulos (SSS/SAS), rectángulos, trapecios, polígonos regulares, círculos, grafos ponderados, matrices, tablas `(x, y)`, sistemas, sólidos 3D (esfera/cilindro/cono/cubo), diagramas de Venn y áreas entre curvas con cotas/texto OCR | Demostración universal de teoremas en aritmética de primer orden es indecidible (Church/Gödel) y las formas fuera de las 25 reglas fallan cerrado; figuras 3D o Venn sin etiquetas OCR legibles fallan cerrado |
| UI-9 | `learn/physics` | Enunciado (con encadenado completo `a) → b) → c)` en `physics_parts.py`/`qml_physics.py` y resolución N×N por componentes conexos con Newton-Raphson + respaldo TRF acotado con escalado por Jacobiano y semillas log-espaciadas *fail-closed* en `despeje_de_formulas.py`), datos y resultado; escenas 3D interactivas con cámara libre (`AcScene3D` + `physics_space3d.py`) en las 12 operaciones 3D y dibujos de salida en 335/335 operaciones del catálogo (`physics_sketches_topics.py`, `physics_sketches_extended.py`, incl. trazado de rayos en 1 y 2 lentes); jugar con los datos; datos medidos (incl. importar tablas desde foto/portapapeles con `table_ocr.py`); lectura visual de diagramas físicos desde foto/portapapeles (`physics_photo.py`); ejercicios (que suman a «Dominio» / F10 Mastery vía `qml_drill.py`) | Sistemas sin raíz real en el dominio (fallan cerrado por diseño), diagramas ópticos/circuitos magnéticos 3D o mano alzada muy irregular en foto. Enunciados de examen: de 134 apartados oficiales copiados, 103 coinciden y 3 van a medias (`PHYSICS_EXAMS_UCM.md`, `PHYSICS_EXAMS_EVAU_MADRID.md`) |
| UI-10 | `engineering/signals`, `fourier`, `convolution`, `multiplex`, `dft`, `listen`, `filter-design`, `comms`, `samples` | Sistemas discretos, Fourier (con síntesis y «Cargar de arriba»), convolución, muestreo y FDM, leer una DFT, escuchar, filtros, comunicaciones (incl. 16-APSK, 32-APSK, EVM/MER y simulación Monte Carlo en `digital_link_study.py`), ejercicios conectados a «Dominio» (`qml_drill.py`), y leer desde foto/portapapeles (`signals_photo.py`) pulsos `rect`/`tri`/rampa, senoidales, tallos discretos `x[n]` y espectros de rayas `X(f)` | Gráficas con cuadrícula densa, Bode logarítmico o diagramas de bloques LTI en foto siguen fuera de alcance |
| UI-11 | `engineering/digital-logic` | Ver la tabla siguiente (incl. foto y pegar captura del portapapeles) | Ver § 5 |
| UI-12 | `engineering/circuits`, `analysis`, `transform`, `lab`, `devices`, `analog`, `control`, `measurement`, `rf`, `power`, `calculators` | Resolver, simular y medir, transformar, laboratorio virtual, foto del esquema + enunciado (`circuit_photo.py`, con polaridad `+/-` y vista previa anotada en `BenchCircuit.qml`), y un banco más sus calculadoras en cada tema | Esquemas a mano alzada muy irregulares, exámenes completos propios pendientes (CI-13), resto de CI-24 |
| UI-13 | `engineering/aerospace` | Órbitas, maniobras, cobertura, balance de enlace | Nubes, centelleo y R0,01 piden descargar los mapas de la UIT (unos 820 MB) |

**Segunda lectura con IA** (2026-12-26 / 2026-12-28): opcional, con Ollama en el propio equipo. En Física y en Matemáticas propone lo que no se entiende y comprueba lo que sí; en Circuitos propone la calculadora; y desde el 2026-12-28 también está disponible para Lógica digital y Señales (`application/statement_ai_labs.py` + `DigitalReader`/`SignalsReader` en `ui/qml_second_reading.py`, verificada con stub determinista). Piezas, medidas y límites en `docs/ux/LECTURA_CON_IA.md`.

**Frases de Lógica digital y de Señales en el buscador** (2026-12-26): `application/statement_logic.py` (bases, complemento a dos, códigos, memorias, contadores, detectores de secuencia…) y `application/statement_signals.py` con `statement_labs.py` (muestreo y alias, bits por segundo, banda de AM y FM, espectro de un pulso, energía y potencia, Butterworth por orden y corte, convolución circular, autocorrelación, estabilidad de una ecuación en diferencias). Si no está claro de qué es un número, no se ofrece.

**Enunciado → calculadora** (2026-12-26): `application/statement_tools.py` reconoce problemas corrientes de electrónica y abre la calculadora con las casillas puestas (`tell:tool|…` → `ToolsBridge.fill`). Una fila de `_RECIPES` por problema; toda cantidad del enunciado tiene que caer en una casilla. No leído todavía: ciclo de trabajo de un buck o un boost sin sus componentes, corriente de un MOSFET por su K, código de un ADC, coeficiente de reflexión, caída en un cable.

**«Más cálculos»** (2026-12-25 / 2026-12-28) está en las 24 pantallas de laboratorio: como apartado en Matemáticas, Física, Lógica digital y Aeroespacial, y plegado al pie en los demás. Enseña todo lo público de `academic_core.domain` que es de un laboratorio, y los 17 servicios de `application/` incluidos en `EXTRA` (`tools/engine_index.py`, incorporando `simulacion_cola`, `simulacion_contraste`, `simulacion_maestria`, `digital_externos` y `explain_service`): `1 355` módulos (`7 859` funciones, `1 972` objetos, `1 597` acciones y `1 089` datos), con buscador, formulario, resultado, «Copiar» y «Al documento…». Qué módulo va a qué pantalla lo dice `AREAS`, en `application/engine_run.py`.

Sus límites:

- «Conectado» quiere decir que se puede usar desde la app, no que tenga una pantalla cuidada. El resultado sale con el sello «Sin comprobar».
- Unas 3 960 piezas se llaman con lo que dicen de sí mismas; las demás, con su nombre de dentro del código, a veces en inglés.
- Solo 2 881 traen un ejemplo resuelto, sacado de las pruebas. Las demás no se han probado una a una. Sí se comprueba que los objetos que piden los da otra función a la que se llega desde la app; fallan 13 piezas internas.
- Fuera, a propósito: los avisos de error, las tres funciones que abren o guardan un WAV por su ruta (eso se hace en «Escuchar») y lo de asignaturas, notas, calendario y biblioteca, que no es de un laboratorio y tiene sus pantallas.
- Los 5 servicios restantes (`simulacion_cola`, `simulacion_contraste`, `simulacion_maestria`, `digital_externos` y `explain_service`) ya están indexados y expuestos en «Más cálculos» desde el 2026-12-28.

Lógica digital, por apartados:

| Apartado | Partes |
|---|---|
| Logigrama | Dibujar, probar, leer, cuánto tarda, usar ondas como estímulos, placa DE2 |
| Tabla de verdad → circuito | Simplificar, mapa a mano, montar con NAND, NOR u otros bloques (ya dibujados), averías (con cables que se tocan, scan y autoprueba) |
| Cronogramas | Simular con retardos, corregir las dibujadas a mano, abrir y guardar CSV y VCD, leer UART, SPI e I²C |
| Estados | Máquinas y cartas ASM, registros, memorias, control y datos, varias a la vez, procesador, segmentación, caché y páginas (con «Recorrer la tabla»), interrupciones |
| Tiempos | Periodo mínimo, setup y hold, latches y varios relojes, consumo, entre dos relojes |
| Asíncronos | Modo fundamental y contadores de rizado |
| Desde una foto, Calculadoras, Transistores CMOS | Hechos, con los límites que da `PENDIENTES_MOTOR_REDISENO_UI.md` |

Casi nada de Estados, Tiempos y Asíncronos estaba en la maqueta: se añadió pensando en quien estudia y en quien lo usa en el trabajo.

## 4. Qué está comprobado y qué no

**Comprobado**

- Cada pantalla tiene pruebas que la abren, pulsan y escriben, con cualquier aviso de QML contado como fallo.
- Los servicios de `application/` tienen pruebas propias, contra cuentas hechas de otra manera cuando se ha podido.
- Hay ejercicios publicados pasados por el motor (regla 11 de `AGENTS.md`). Los casos y su resultado están en las matrices: `docs/labs/DIGITAL_DL*_MATRIX.md`, `DIGITAL_VALIDACION_OFICIAL.md`, `CIRCUITS_VALIDACION_OFICIAL.md`, `MATHLAB_VALIDACION_OFICIAL.md` y `AEROSPACE_VALIDACION_OFICIAL.md`.
- Última pasada de **todas** las pruebas de pantalla: 2026-12-24, los 71 ficheros `tests/test_qml_*.py` que había entonces (hoy son 89; después solo se han pasado los afectados), tras traer `main`, en Linux sin pantalla. Fallaron tres casos: dos de `test_qml_calculators.py` (el motor ganó 20 calculadoras que la app no tenía; añadidas el 2026-12-24) y uno de `test_qml_filter_design.py`, que agotó la espera con la máquina cargada y pasa al repetirlo solo.

**Sin comprobar**

- La suite completa (unas 8 horas) y la CI.
- Windows: solo se han abierto las gráficas en una ventana real. El resto, en Linux sin pantalla.
- Lector de pantalla, escalado de Windows, instalador y tiempo de arranque.
- Biblioteca: arrastrar archivos con un ratón real, y las miniaturas con PDF de verdad del usuario. Se ha hecho con sucesos simulados y archivos de muestra.
- Rendimiento con datos o circuitos grandes.
- Sin ningún ejercicio oficial: varias máquinas a la vez, scan y autoprueba, entre dos relojes, cables que se tocan, y los formatos x86-64, Sv32 y Sv39 de las tablas de páginas.

**Pruebas que ya fallaban o tardan demasiado, ajenas a este trabajo**

Vistas durante la rama o al fusionar. Compruébalo antes de darlas por tuyas.

- `test_circuits_ci6_control::test_simulation_report`.
- Los que piden ngspice, que esta máquina no tiene: 4 de `mosfet_nivel2`. `test_circuits_sensibilidad_diodo_ngspice` (`cola_inversa_ikf_isr`) falla en el cálculo, también apuntado en `main`.
- `test_circuits_ci13_ocr_real`: Tesseract lee «Rl» por «R1». Tres de `test_dl11_vision` y `test_dl11_esquema_imagen` leen mal una letra o una red.
- `test_circuits_ci6_perf`: dos tiempos por encima del tope en un contenedor de 4 núcleos (5,9 s de 2 y 0,32 s de 0,3).
- Las puertas de Aeroespacial dicen «no certificado»: 51 y 14 filas de su inventario sin caso oficial.
- Cuatro de `test_dl13_mensajes` y `test_dl13_vocabulario_es`: textos y palabras sin clasificar. El de etiquetas de una palabra lo provoca `application/digital_link_study.py`, que es de Señales pero empieza por «digital». Las de `test_dl13_rendimiento` fallan con la máquina cargada.
- Ya pasan, tras traer `main`: `test_fisica_informe_snapshot`, `test_f8p5_satcom`, `test_aero_maniobras`, `test_e01*`, `test_e04*`, `test_circuits_ci16_distribucion` y los cuatro ficheros de Matemáticas que estaban en esta lista.
- `test_math_fidelity` no arranca: falta `tests/data/formulas.tex`, igual en `main`.
- `test_aero_ui_advanced` no libera sus ventanas y pasa de 10 GB: córrelo por trozos.
- `test_dl7_cierre::test_muestrame_por_que_en_las_pestanas` falló una vez dentro de una tanda larga y sola pasa: sin aclarar.

## 5. Hecho, a medias y pendiente

El usuario pidió parar el 2026-12-26 y dejar escrito el estado. Nada de lo que sigue es un encargo hasta que lo diga.

### 5.1 De un vistazo

| Parte | Hecho | A medias | Sin hacer |
|---|---|---|---|
| **Marco, buscador, ajustes** | Todas las rutas del menú; Ctrl+K resuelve cuentas y problemas de los laboratorios; claro, oscuro, contraste; recorrido con teclado; instalador Windows (`AcademicCore-1.0.0-Setup.exe`) construido con `QtQuick3D` y smoke test aislado superado | Accesibilidad: sin lector de pantalla (NVDA) ni escalado físico de Windows probados; instalador sin probar con permisos de administrador ni GPU Direct3D 11 física | Abrir la app nueva por defecto |
| **Organizarse y estudiar** | Calendario (incl. anular/mover una sola clase e importar calendario escolar en PDF), asignaturas con notas, «¿y si saco…?», horas de estudio y fórmula personalizada `máx`/`mín`, biblioteca con carpetas animadas, color de carpeta manual, anotaciones PDF y botón «Al laboratorio», práctica, proyectos (con «Guardar en proyecto…» desde laboratorios), informes, errores, documentos | Informes: el lector de enunciados no se ha probado con prácticas reales | Sincronizar entre equipos |
| **Matemáticas** | Calculadora por bloques con pasos, problemas contados, gráfica → función, ejercicios, segunda lectura con IA | Lectura de enunciados: por frases reconocidas, no cualquiera | Lista en 5.2 |
| **Física** | Enunciado con encadenado completo `a) → b) → c)` (`physics_parts.py`), pasos, resolución N×N por componentes conexos (*fail-closed* con TRF acotado), dibujos de salida en 335/335 operaciones del catálogo (incl. proyecciones isométricas 3D y subfamilias), datos medidos, corregir un desarrollo escrito, respuesta en la unidad pedida, ejercicios conectados a «Dominio», segunda lectura con IA | De 134 apartados oficiales copiados, 103 coinciden y 3 van a medias | Lista en 5.2 |
| **Circuitos** | Resolver (incluyendo foto de esquema + enunciado o captura única, vista previa anotada y polaridad +/-), simular (transitorio con carga en los dispositivos, PLU Decimal real en Newton no lineal, op-amp de verdad), transformar (incl. dibujo final en fasores y Laplace), motor exacto por tramos (diodos, BJT, `ModeloMOSFETTramos` y `ModeloOpAmpSaturacion`), laboratorio virtual, control (estados, linealizar, identificar), cables, calculadoras que se rellenan solas, circuitos contados con palabras | Esquemas a mano alzada muy irregulares; semiconductores no lineales complejos fuera del modelo por tramos van por OP numérico | Exámenes externos del usuario (CI-13), pantalla propia para esquemas eléctricos y osciladores de RF |
| **Señales** | Nueve pantallas, ejercicios conectados a «Dominio», Comunicaciones con 16/32-APSK, EVM/MER y Monte Carlo, frases del buscador | — | Síntesis de Fourier |
| **Lógica digital** | Logigrama, tablas, cronogramas, estados, tiempos, asíncronos, transistores (incl. DG-10 `analizar_lazo_paso`), límites de memorias dinámicas DRAM (`analizar_limites_dram`), placa DE2 con Prácticas 0–3 en QML, desde una foto, calculadoras, frases del buscador | DG-2, DG-6, DG-11 | Exámenes (DG-12); guía de usuario de la app nueva |
| **Aeroespacial** | Órbitas, maniobras, cobertura, enlace | AE-6, AE-8, AE-14 | Mapas de la UIT (unos 820 MB); exámenes de la asignatura |
| **Todo el motor** | «Más cálculos»: lo público del motor, en su laboratorio | Unas 3 000 piezas con ejemplo; las demás sin probar una a una | Pantalla cuidada para metrología, satélites, órbitas avanzadas y otras |

### 5.2 Lo que se sabe que no se lee o no se resuelve

- **Matemáticas**: bonoloto y quiniela;
  comisiones con condiciones; en «números consecutivos» solo se ve el primero. *(Ya resueltos: autovalores de grado 3 con casus irreducibilis en forma trigonométrica de Viète, series cerradas `cosh`/`sinh` como `Σ 1/(2n)! → cosh(1)`, simplificación de `(e^(2x) − 1)/(e^x − 1)` y `1/(x + a) + 1/(x − a)`, estimadores `sesgo_y_ecm`, y nombre del día de la semana en el lector.)*
- **Física**: cinco apartados de la UCM (A3a, A3b, B3a, B3b y B4b). *(Ya resueltos: B1a, B1b, B4a y B5b de la UCM, persona y bicicleta como dos masas, patinador que empuja a otro, «va y viene cada 3 s», latidos por minuto, volumen en litros, cable de sección cuadrada y carga en el centro de un cuadrado.)*
- **Circuitos contados con palabras**: dos parejas de grupos, la corriente de una rama para hallar la fuente, bombillas dadas por su potencia. *(Ya resuelto: «y todo en serie con…».)*
- **Simulación**: sin corriente de entrada, límite de corriente ni salida de saturación del op-amp en el transitorio; uniones `CJ·AD` de un MOS importado (se avisa); algún
  bipolar con β fija no arranca en el motor exacto.
- **Lógica digital, en el buscador**: *(ya resueltos en `statement_logic.py`: «diseña un sumador completo», «un reloj de 50 MHz se divide entre 5000» y De Morgan de una expresión; siguen abiertos ejercicios de exámenes DG-12).*
- **Señales, en el buscador**: *(ya resueltos en `statement_signals.py` y `lab_sections.py`: transformada inversa por dualidad, serie de Fourier de onda dicha con palabras, Chebyshev con orden/corte/rizado, FIR por número de coeficientes y capacidad de Shannon).*
- **IA**: no está en Lógica digital ni en Señales; en Circuitos no comprueba lo que ya se entiende; no encadena pasos; sin medir con exámenes oficiales, en Windows ni con tarjeta gráfica.

### 5.3 Lo que no está demostrado

- **La suite completa no se ha pasado y la CI no ha corrido en esta rama.** Cada entrega se probó con las pruebas de lo tocado.
- Los lectores de enunciados se han probado sobre todo con frases escritas para ello, no con exámenes oficiales. Lo que sí es oficial está en las matrices de `docs/labs/`.
- En esta rama se subieron varias veces respuestas equivocadas que se corrigieron después (están una a una en `CHANGELOG.md`). Es razonable suponer que quedan otras.
- Un error de prueba apareció una vez y no se ha podido repetir ni explicar.

### 5.4 Por orden sugerido

1. **Llevar la rama a `main`** (§ 6): solo si el usuario lo pide; ya se deshizo una vez.
2. **Que la app nueva sea la normal**: hoy se abre con `--qml`. Falta probarla en Windows.
3. *(AE-1, las pérdidas del receptor en G/T y C/N₀, quedó arreglado al traer `main`.)*
4. **Informes, NX-6**: «Al documento…» está en Aeroespacial, Señales y Sistemas, Circuitos y Electrónica, Lógica digital, calculadoras, Matemáticas y Física. El paso a paso se guarda como GIF, MP4, PDF o PNG en Circuitos, en las ondas sobre el logigrama, en Convolución y en todo «Estados» de Lógica digital menos el mapa y los tiempos de una memoria (`ui/step_film.py`, `ui/qml_films.py` y `ui/step_tables.py`); también en Asíncronos (contadores de rizado y recorrido de un circuito con lazos); los pasos de Matemáticas, también (`ui/step_pages.py`). En Señales, fuera de Convolución, y en Tiempos y Aeroespacial no hay pasos que reproducir. La tabla «teoría, simulación y medida» ya se rellena sola (`application/compare_table.py`).
5. **Accesibilidad (UI-27) e instalador (UI-28).** Las pantallas y los diálogos se recorren ya sin ratón y con nombre en cada control (`tests/test_qml_accessibility.py`); faltan los diálogos con datos dentro, un lector de pantalla real (NVDA) y el escalado físico de Windows 100–200 %. El instalador Windows (`dist/AcademicCore-1.0.0-Setup.exe`, 330,9 MB, SHA-256 `5352B2AF1F418317D24655531BD59AAFED619DDE3B6234D22B1512C6AD080FDC`) se ha reconstruido el 2026-12-27 con PyInstaller 6.21.0 + NSIS 3 incluyendo `PySide6.QtQuick3D` y `PySide6/qml/QtQuick3D`, y supera el smoke test aislado en `offscreen` (creando `AcademicCore\data\academic.db`). Siguen sin verificar: asistente NSIS con privilegios de administrador, desinstalador y renderizado GPU Direct3D 11 en pantalla física.
6. *(Aeroespacial: AE-10, AE-11 y AE-13, hechos el 2026-12-24. Queda validar con exámenes de la asignatura, AE-14.)*
7. **Circuitos**: foto (CI-15) y exámenes externos del usuario (CI-13) siguen abiertos. *(Ya hechos: dibujo final en fasores y Laplace en Transformar, optimización PLU Decimal real en transitorios rígidos no lineales, y ampliación por tramos exactos con `ModeloMOSFETTramos` y `ModeloOpAmpSaturacion`.)*
8. **Lógica digital**: exámenes (DG-12), segmentación más larga y fugas. *(Ya hechos: analizador DG-10 de lazos con transistores de paso `analizar_lazo_paso`, límites de memorias dinámicas DRAM `analizar_limites_dram` y modelos de Prácticas 0–3 de la placa DE2 en `LogicBoard.qml`.)*
9. **Señales**: en Laplace y Z el denominador sale en factores si sus raíces son racionales o, con letras, monomios (`z − a`, `z + 2·b`, `z − a·b`); una raíz que sea una suma, como `z − (a + b)²`, puede quedarse sin sacar.
10. **Matemáticas**: las ecuaciones de grado 3 a 12 cuentan ya el camino (`pasos_grado_alto.py`), y también las de fracciones, valores absolutos, raíces, exponenciales, logaritmos y trigonométricas (`pasos_ecuacion.py`, `pasos_trigonometrica.py`). Un seno por otra cosa, o entre otra cosa, va en `ecuacion_producto.py` (`sen(x)/x = 0` → `x = πk, k ≠ 0`). Los coeficientes con π, e o raíces van en `ecuacion_coeficientes.py`, exactos en grado 1 y 2 y lo que se reduce a ellos; un `x⁵ + πx + 1` o un `sen(1)` en los coeficientes sigue con decimales. Lo que solo sale con decimales se busca a fondo entre −50 y 50 y, más lejos, por cambios de signo hasta 10⁹ (`raices_lejanas.py`): se escapan las raíces dobles, las muy juntas y todo lo que lleve un seno. Las que mezclan la incógnita con una sola exponencial o un solo logaritmo suyos (`eˣ + x = 3`) van en `ecuacion_lambert.py`; las de una raíz con π o e, en `ecuacion_radical.py`. Sin camino: el resto de sumas que mezclan tipos (`eˣ + x² = 3`). Las que no tienen solución exacta se buscan entre −50 y 50, y puede escaparse alguna: la nota lo dice. `mathlab_bridge.py` no está conectado. La variable puede llamarse como sea (`letra_de_la_funcion.py`): quien añada una operación de una variable la apunta en su tabla. Los dominios con varios periodos van en `dominio_expresion.py`, que rechaza `1/sen(πx)`. Las diferenciales admiten constantes con letra en primer orden y en segundo sin término en y′. Las ecuaciones diferenciales admiten los valores iniciales en cualquier punto y escritos seguidos (`y(1) = 3, y'(1) = 0`), y sus pasos van en fórmulas. Los sistemas de ecuaciones se escriben con sus letras (`sistemas_ecuaciones.py`); los que llevan senos o cosenos se rechazan. Rectas, planos y cónicas van en la operación `geometria` (`geometria_analitica.py`, `conicas_elementos.py`); fracciones simples y completar el cuadrado, en `transformar`; la fórmula de la inversa, en `inversa` con `"calculo": "funcion"`. «Detectar» entiende frases (`application/math_phrases.py`) y `math_phrases_geometry.py`: cada forma de pedirlo es una regla de `_RULES` o `RULES`, y `readable` descarta lo que lleve palabras sin entender; una frase que no esté en las reglas no se resuelve. Desde el 2026-12-24 hay también valores exactos de raíces y ángulos (`valores_exactos.py`), soluciones complejas (`raices_complejas.py`) y derivada de orden n (`derivada_enesima.py`). «Detectar» reparte sus frases en `math_phrases*.py`; quedan sin entender los enunciados largos con historia. Funciones a trozos en `funcion_a_trozos.py`; propiedades, `Aⁿ`, Cholesky, QR y espectral en `propiedades_matriz.py`, `matriz_potencia_cholesky.py` y `matriz_ortogonal_exacta.py` (`Aⁿ` y espectral, solo con autovalores racionales). El nombre de cada campo sale de `application/math_labels.py`. Progresiones, recurrencias y ecuaciones con enteros van en `progresiones.py`, `recurrencia_general.py` y `diofantica.py`; curvatura, recorrido y singularidades esenciales, en `curvatura.py`, `recorrido.py` y `singularidad_esencial.py`; sus frases, en `math_phrases_discrete.py` y `math_phrases_curves.py`. Exponencial, normas y condición de una matriz van en `exponencial_matriz.py`; decimales, en `decimales_escritura.py`; las cuentas de cada día con palabras, en `math_phrases_everyday.py`. Lo que se escribe pegado (`xy²`, `2πr`, `xcosx`) lo separa `funciones_pegadas.py`, dentro del lector; los triángulos y las rectas con palabras, `math_phrases_triangles.py`. La programación lineal está en `programacion_lineal.py` (dos incógnitas) y se lee en `math_phrases_programming.py`, y los problemas contados («una fábrica produce dos tipos…»), en `math_phrases_production.py`; los enunciados «Sea f(x) = … a) … b) …», en `math_phrases_statement.py`; varios sucesos a la vez, en `sucesos_por_atomos.py`; dominio y asíntotas a trozos, en `dominio_y_asintotas_a_trozos.py`. Faltan las recurrencias con una raíz de grado tres o con n multiplicando (`aₙ = n·aₙ₋₁`), los polos de una función si el numerador lleva la variable y el seno de una matriz. Los problemas de curso contados se leen con frases enteras (`math_phrases_school.py`, `math_phrases_units.py`): lo que no encaja palabra por palabra no se propone, así que otras maneras de decir lo mismo pueden no entenderse; no hay ejercicio oficial de estos. Siguen sin leerse, entre otros: la quiniela, las matrículas si no se dice cuántas letras hay, «el 15 % de descuento de 80» (¿lo que se quita o lo que queda?) y los tiempos en otra unidad que la velocidad.
11. *(Datos: lo que dejaban los archivos borrados se libera desde Ajustes › Datos, `application/disk_space.py`, hecho el 2026-12-24.)*

La lista completa, con su estado, es la de `PENDIENTES_MOTOR_REDISENO_UI.md`.

## 6. La fusión con `main`

**Si algún día se vuelve a llevar la rama a `main`**: `main` contiene la fusión (`504bbc3`) y su reversión (`71ef316`), así que git cree que los commits hasta `647f86a` ya están y una fusión normal traería solo lo posterior. Hay que revertir antes `71ef316`. Por lo mismo, **no traigas `main` a esta rama sin más**: la reversión borraría aquí la app nueva.

`main` (`731d46a`) está fusionado **dentro** de `ui/qml-base` desde el 2026-12-23. Chocaban 68 ficheros, 43 de ellos en Física. Se resolvió fichero a fichero, no quedándose con un lado entero:

- **Física**: comparaciones más estrictas y segundas cuentas de la rama, junto con el sistema de comprobaciones de `main` (`comprobaciones.py`, `segundo_camino.py`). Un método deja de ser «solo numérico» únicamente si su comprobación recorre otro camino.
- **Modos sin segundo camino**: `segundos_otros_modos.py`, `segundos_calor_giro.py` y `segundos_pulsos_condensadores.py`; los 23 ejemplos que quedan, con su porqué, en `tests/test_fisica_otros_modos.py`. Todavía salen «solo numérico» los modos que solo tienen la misma fórmula reescrita; es lo correcto hasta que alguien les escriba una.
- **Señales, circuitos y RF**: de cada función, la versión más general o más exacta, con las pruebas de los dos lados.
- **Documentos generados** (`CIRCUITS_MATRIX`, inventarios): vueltos a generar.

Al traer más cambios de `main`, repite el método: mira qué corrige cada lado en cada fichero, pasa las pruebas de los dos y compara los números si no coinciden. Las migraciones 037 a 042 son de esta rama; `main` acababa en la 036. Vuelve a mirarlo cada vez.

## 7. Cada puente, con sus módulos y sus pruebas

«Nombre» es como se llama desde QML. Todos se registran en `create_shell`, en `ui/qml_nav.py`. Los módulos son de `application/` y las pruebas, de `tests/`; solo salen las que se llaman como el módulo, y puede haber más.

| Nombre | Puente (`ui/`) | Servicios (`application/`) | Pruebas |
|---|---|---|---|
| `labs` | `qml_labs.py` | `labs_catalog` | `test_qml_labs.py` |
| `agenda` | `qml_calendar.py` | `calendar_view`, `forms`, `school_calendar`, `subject_overview` | `test_qml_calendar.py`, `test_school_calendar.py`, `test_subject_overview.py` |
| `home` | `qml_home.py` | `home`, `labs_catalog`, `subject_overview` | `test_qml_home.py`, `test_home.py`, `test_subject_overview.py` |
| `plan` | `qml_subjects.py` | `forms`, `labs_catalog`, `subject_overview`, `topic_mastery` | `test_qml_subjects.py`, `test_subject_overview.py` |
| `sheet` | `qml_subjects.py` | `forms`, `labs_catalog`, `subject_overview`, `topic_mastery` | `test_qml_subjects.py`, `test_subject_overview.py` |
| `board` | `qml_projects.py` | `projects`, `search`, `subject_overview` | `test_qml_projects.py`, `test_projects.py`, `test_subject_overview.py` |
| `notebook` | `qml_errors.py` | `error_notebook`, `subject_overview` | `test_qml_errors.py`, `test_error_notebook.py`, `test_subject_overview.py` |
| `report` | `qml_reports.py` | `forms`, `report_html`, `reports`, `subject_overview` | `test_qml_reports.py`, `test_reports.py`, `test_subject_overview.py` |
| `shelf` | `qml_library.py`, `qml_covers.py` (miniaturas) | `forms`, `labs_catalog`, `library`, `subject_overview` | `test_qml_library.py`, `test_qml_folder_card.py`, `test_library.py`, `test_subject_overview.py` |
| `bench` | `qml_bench.py` | `circuit_autolayout`, `circuit_desk`, `circuit_examples`, `circuit_files`, `circuit_scene`, `circuit_sketch`, `circuit_values`, `forms` | `test_qml_bench.py`, `test_circuit_desk.py`, `test_circuit_sketch.py` |
| `sim` | `qml_sim.py` | `circuit_examples`, `circuit_rig`, `circuit_scene`, `circuit_simulate`, `circuit_class_model` (motor: `circuits/estados_barrido.py`), `circuit_gate`, `circuit_real_opamp` (motor: `sintesis_opamp.py`, `opamp_lab.OPAMPS`), `circuit_sketch` (Monte Carlo: `circuits/dispersion_mc.py` y `wilson` de `histograma_mc.py`) | `test_qml_sim.py`, `test_circuit_simulate.py`, `test_circuit_real_opamp.py`, `test_circuit_sketch.py` |
| `turn` | `qml_transform.py` | `circuit_autolayout`, `circuit_examples`, `circuit_rig`, `circuit_scene`, `circuit_sketch`, `circuit_transform`, `circuit_class_model` | `test_qml_transform.py`, `test_circuit_sketch.py`, `test_circuit_transform.py`, `test_circuit_class_model.py` |
| `lab` | `qml_lab.py` | `circuit_breadboard`, `circuit_examples`, `circuit_instruments`, `circuit_notebook`, `circuit_rig`, `circuit_scene`, `circuit_sketch` | `test_qml_lab.py`, `test_circuit_breadboard.py`, `test_circuit_instruments.py`, `test_circuit_notebook.py`, `test_circuit_sketch.py` |
| `curves` | `qml_devices.py` | `circuit_tools`, `device_curves` | `test_qml_devices.py`, `test_circuit_tools.py`, `test_device_curves.py` |
| `filters` | `qml_filters.py` | `filter_design` | `test_qml_filters.py`, `test_filter_design.py` |
| `cable` (Energía › Elegir un cable) | `qml_cable.py` | `cable_sizing` | `test_qml_cable.py`, `test_cable_sizing.py` |
| `signalex` (Ejercicios de señales) | `qml_drill.py` | `signals_drill`, `signals_drill_forms` | `test_qml_signals_drill.py`, `test_signals_drill.py` |
| `statelab` (Control, «Variables de estado») | `qml_states.py` | `control_states` (motor: `control/state_study.py`, `canonical.py`, `kalman.py`, `discrete.py`) | `test_qml_states.py`, `test_control_states.py` |
| `loop` | `qml_control.py` | `control_loop` | `test_qml_control.py`, `test_control_loop.py` |
| `linearize` (Control, «Linealizar») | `qml_linearize.py` | `control_linearize` (motor: `control_models/operating_point.py`) | `test_qml_linearize.py`, `test_control_linearize.py` |
| `identify` (Control, «De una medida») | `qml_identify.py` | `control_identify` (motor: `control_models/step_fit.py`, `control/identification.py`) | `test_qml_identify.py`, `test_control_identify.py` |
| `converter` | `qml_converter.py` | `converter_bench` | `test_qml_converter.py`, `test_converter_bench.py` |
| `gum` | `qml_budget.py` | `uncertainty_budget` | `test_qml_budget.py`, `test_uncertainty_budget.py` |
| `smith` | `qml_smith.py` | `smith_bench` | `test_qml_smith.py`, `test_smith_bench.py` |
| `kit` | `qml_devices.py` | `circuit_tools`, `device_curves` | `test_qml_devices.py`, `test_circuit_tools.py`, `test_device_curves.py` |
| `dsys` | `qml_discrete.py` | `discrete_system` | `test_qml_discrete.py`, `test_discrete_system.py` |
| `conv` | `qml_convolution.py` | `convolution_study` | `test_qml_convolution.py`, `test_convolution_study.py` |
| `fou` | `qml_fourier.py` | `fourier_study` | `test_qml_fourier.py`, `test_fourier_study.py` |
| `mux` | `qml_multiplex.py` | `listen`, `multiplex_study`, `sampling_study` | `test_qml_multiplex.py`, `test_multiplex_study.py` |
| `dft` | `qml_dft.py` | `dft_study` | `test_qml_dft.py`, `test_dft_study.py` |
| `ear` | `qml_audio.py` | `audio_study` | `test_qml_audio.py`, `test_audio_study.py` |
| `spec` | `qml_filter_design.py` | `filter_study` | `test_qml_filter_design.py` |
| `comms` | `qml_comms.py` | `analog_modulation_study`, `digital_link_study`, `line_code_study`, `noise_cascade_study` | `test_qml_studies.py` |
| `maths` | `qml_math.py` | `math_catalog`, `math_detect`, `math_entry`, `math_labels`, `math_solver`, `math_text` | `test_qml_math.py`, `test_math_solver.py`, `test_math_phrases.py`, `test_mathlab_matrices_y_trozos.py`, `test_mathlab_sucesiones_y_curvas.py`, `test_mathlab_cuentas_y_exponencial.py`, `test_mathlab_escritura_pegada.py`, `test_math_phrases_triangles.py`, `test_mathlab_tangente_implicita.py`, `test_mathlab_factorizacion_y_letras.py`, `test_mathlab_limite_con_letras.py`, `test_mathlab_integrales_con_letras.py`, `test_mathlab_fracciones_con_letras.py`, `test_mathlab_taylor_y_laplace_con_letras.py`, `test_mathlab_matrices_y_sumas_con_letras.py`, `test_mathlab_geometria_encadenada.py`, `test_mathlab_letras_varias.py`, `test_mathlab_geometria_y_criticos_con_letras.py`, `test_mathlab_ceros_a_trozos_y_tangentes.py`, `test_mathlab_figuras_letras_y_planos.py`, `test_mathlab_puntos_razones_y_crecimiento.py`, `test_mathlab_muestras_y_cosas_contadas.py`, `test_mathlab_desigualdades_con_letras.py`, `test_mathlab_integrales_y_transformadas_con_letras.py`, `test_mathlab_ecuaciones_y_estudio_con_letras.py`, `test_mathlab_areas_y_volumenes_con_letras.py`, `test_mathlab_oscilador_y_racionales_con_letras.py`, `test_mathlab_estudio_completo_con_letras.py`, `test_mathlab_discusion_de_sistemas.py`, `test_mathlab_matrices_con_nombre.py`, `test_mathlab_probabilidad_con_palabras.py`, `test_mathlab_funcion_con_condiciones.py`, `test_mathlab_rectas_y_planos_pedidos.py`, `test_mathlab_optimizacion_y_recuentos.py`, `test_mathlab_ecuaciones_con_palabras.py`, `test_mathlab_validacion_oficial_pau_madrid.py` |
| `mathex` | `qml_drill.py` | `math_drill`, `math_entry`, `math_text`, `physics_drill` | `test_qml_math_drill.py`, `test_math_drill.py` |
| `mathgraph` | `qml_math_graph.py` | `math_graph`, `plot_reading`, `point_table` | `test_qml_math_graph.py`, `test_math_graph.py` |
| `physics` | `qml_physics.py` | `physics_catalog`, `physics_charts`, `physics_desk`, `physics_detect`, `physics_phrases`, `physics_terms` | `test_qml_physics.py`, `test_physics_desk.py`, `test_physics_phrases.py`, `test_physics_validacion_oficial_ucm_mayores25.py`, `test_qml_physics_formulas.py` |
| `physex` | `qml_drill.py` | `math_drill`, `math_entry`, `math_text`, `physics_drill` | `test_qml_physics_drill.py`, `test_physics_drill.py` |
| `logictable` | `qml_logic_table.py` | `logic_blocks`, `logic_hand`, `logic_rails`, `logic_table` | `test_qml_logic_table.py`, `test_logic_blocks.py`, `test_logic_table.py` |
| `logic` | `qml_logic_calcs.py` | `logic_calcs` | `test_qml_logic_calcs.py`, `test_logic_calcs.py` |
| `logicwaves` | `qml_logic_waves.py` | `logic_netlist`, `logic_waves` | `test_qml_logic_waves.py`, `test_logic_waves.py`, `test_wave_vcd.py` |
| `logicserial` | `qml_logic_serial.py` | `serial_bus` (motor: `domain/digital/lineas_serie.py`) | `test_qml_logic_serial.py`, `test_lineas_serie.py` |
| `logicdraw` | `qml_logic_draw.py` | `digital_design`, `digital_galeria`, `digital_intercambio`, `digital_marca_imagen`, `logic_drawing`, `logic_parts`, `logic_waves` | `test_qml_logic_draw.py`, `test_logic_drawing.py`, `test_logic_waves.py` |
| `logicplay` | `qml_logic_playback.py` | `logic_playback` | `test_qml_logic_playback.py`, `test_logic_playback.py` |
| `logicfaults` | `qml_logic_faults.py` | `logic_bridges`, `logic_faults`, `logic_states`, `logic_test_drill` | `test_qml_logic_faults.py`, `test_logic_bridges.py`, `test_logic_faults.py`, `test_logic_states.py` |
| `logicbridges` | `qml_logic_bridges.py` | `logic_bridges`, `logic_faults`, `logic_states` | `test_qml_logic_bridges.py`, `test_logic_bridges.py`, `test_logic_faults.py`, `test_logic_states.py` |
| `logicprobe` | `qml_logic_probe.py` | `logic_scan`, `logic_selftest`, `logic_states` | `test_qml_logic_probe.py`, `test_logic_scan.py`, `test_logic_states.py` |
| `logicdelay` | `qml_logic_delay.py` | `logic_delay`, `logic_states` | `test_qml_logic_delay.py`, `test_logic_delay.py`, `test_logic_states.py` |
| `logicboard` | `qml_logic_board.py` | `digital_design`, `logic_board`, `logic_states` | `test_qml_logic_board.py`, `test_logic_board.py`, `test_logic_states.py` |
| `logicstates` | `qml_logic_states.py` | `logic_asm`, `logic_states`, `logic_table` | `test_qml_logic_states.py`, `test_logic_asm.py`, `test_logic_states.py`, `test_logic_table.py` |
| `logicregisters` | `qml_logic_registers.py` | `logic_registers` | `test_qml_logic_registers.py`, `test_logic_registers.py` |
| `logicasmd` | `qml_logic_asmd.py` | `logic_asm`, `logic_asmd`, `logic_asmd_drill`, `logic_micro`, `logic_states` | `test_qml_logic_asmd.py`, `test_logic_asm.py`, `test_logic_asmd.py`, `test_logic_micro.py`, `test_logic_states.py` |
| `logicgroup` | `qml_logic_concurrent.py` | `logic_asm`, `logic_concurrent`, `logic_concurrent_drill`, `logic_states` | `test_qml_logic_concurrent.py`, `test_logic_asm.py`, `test_logic_concurrent.py`, `test_logic_states.py` |
| `logiccpu` | `qml_logic_cpu.py` | `logic_cpu`, `logic_cpu_drill`, `logic_states` | `test_qml_logic_cpu.py`, `test_logic_cpu.py`, `test_logic_states.py` |
| `logiccache` | `qml_logic_cache.py` | `logic_cache`, `logic_cache_drill`, `logic_memory`, `logic_paging`, `logic_states` | `test_qml_logic_cache.py`, `test_logic_cache.py`, `test_logic_memory.py`, `test_logic_states.py` |
| `logicwalk` | `qml_logic_walk.py` | `logic_states`, `logic_walk`, `logic_walk_drill` | `test_qml_logic_walk.py`, `test_logic_states.py`, `test_logic_walk.py` |
| `logicpipe` | `qml_logic_pipeline.py` | `logic_pipeline`, `logic_pipeline_drill`, `logic_states` | `test_qml_logic_pipeline.py`, `test_logic_pipeline.py`, `test_logic_states.py` |
| `logiccross` | `qml_logic_crossing.py` | `logic_crossing`, `logic_crossing_drill`, `logic_interrupts`, `logic_states` | `test_qml_logic_crossing.py`, `test_logic_crossing.py`, `test_logic_interrupts.py`, `test_logic_states.py` |
| `logicpower` | `qml_logic_power.py` | `circuit_tools`, `logic_gated_clock`, `logic_interrupts`, `logic_power`, `logic_power_drill`, `logic_states` | `test_qml_logic_power.py`, `test_circuit_tools.py`, `test_logic_interrupts.py`, `test_logic_power.py`, `test_logic_states.py` |
| `logicirq` | `qml_logic_interrupts.py` | `logic_interrupts`, `logic_interrupts_drill`, `logic_states` | `test_qml_logic_interrupts.py`, `test_logic_interrupts.py`, `test_logic_states.py` |
| `logicmemtime` | `qml_logic_memory_timing.py` | `logic_memory_timing`, `logic_memory_timing_drill`, `logic_states` | `test_qml_logic_memory_timing.py`, `test_logic_memory_timing.py`, `test_logic_states.py` |
| `logicmemory` | `qml_logic_memory.py` | `logic_memory` | `test_qml_logic_memory.py`, `test_logic_memory.py` |
| `logicphases` | `qml_logic_phases.py` | `logic_phases` | `test_qml_logic_phases.py`, `test_logic_phases.py` |
| `logictimes` | `qml_logic_timing.py` | `logic_timing` | `test_qml_logic_timing.py`, `test_logic_timing.py` |
| `logicasync` | `qml_logic_async.py` | `logic_async`, `logic_drawing` | `test_qml_logic_async.py`, `test_logic_async.py`, `test_logic_drawing.py` |
| `logicripple` | `qml_logic_ripple.py` | `logic_drawing`, `logic_ripple` | `test_qml_logic_ripple.py`, `test_logic_drawing.py`, `test_logic_ripple.py` |
| `logicphoto` | `qml_logic_photo.py` | `digital_lectura_imagen`, `logic_photo` | `test_qml_logic_photo.py`, `test_logic_photo.py` |
| `cmos` | `qml_cmos.py` | `cmos_circuit`, `logic_waves` | `test_qml_cmos.py`, `test_cmos_circuit.py`, `test_logic_waves.py` |
| `logickit` | `qml_logic_calcs.py` | `logic_calcs` | `test_qml_logic_calcs.py`, `test_logic_calcs.py` |
| `physdata` | `qml_physics_data.py` | `physics_data`, `physics_desk`, `point_table` | `test_qml_physics_data.py`, `test_physics_data.py`, `test_physics_desk.py` |
| `physplay` | `qml_physics_play.py` | `physics_desk` | `test_qml_physics.py`, `test_physics_desk.py` |
| `physfix` («Corrige tu desarrollo») | `qml_physics_correct.py` | `physics_correct` (corrigen `correccion_escrita` y `correccion_guiada`) | `test_physics_correct.py`, `test_qml_physics.py`, `test_fisica_correccion_*.py` |
| `engine` | `qml_engine.py` | `engine_run`, `engine_values` | `test_qml_engine.py`, `test_engine_run.py` |
| `samples` | `qml_samples.py` | `noise_spectrum_study`, `pulse_detection_study`, `quantization_study`, `rate_change_study`, `window_study` | `test_qml_studies.py` |
| `settings` | `qml_settings.py` | `app_settings`, `circuits_archivos`, `components`, `disk_space`, `forms`, `restore` | `test_qml_settings.py`, `test_app_settings.py`, `test_disk_space.py`, `test_restore.py` |
| `finder` | `qml_palette.py` | `app_settings`, `circuit_examples`, `palette`, `statement_where`, `statement_labs`, `statement_logic`, `statement_signals`, `statement_tools` | `test_qml_palette.py`, `test_palette.py`, `test_statement_logic.py`, `test_statement_signals.py`, `test_statement_tools.py` |
| `physics.second`, `maths.second` y el del banco | `qml_second_reading.py` | `statement_ai`, `statement_ai_equations`, `statement_ai_tools` | `test_qml_second_reading.py`, `test_statement_ai.py`, `test_statement_ai_equations.py`, `test_statement_ai_tools.py` |
| `orbit` | `qml_orbit.py` | ninguno: llama al motor | `test_qml_orbit.py` |
| `maneuver` | `qml_maneuver.py` | ninguno: llama al motor | `test_qml_orbit.py` |
| `coverage` | `qml_coverage.py` | ninguno: llama al motor | `test_qml_orbit.py` |
| `link` | `qml_link.py` | ninguno: llama al motor | `test_qml_orbit.py` |

## 8. En qué orden se hizo

`git log origin/main..HEAD --reverse --oneline` da los commits. A grandes rasgos: base y marco (UI-20 a UI-23) → Aeroespacial y portada → Asignaturas, Calendario, Proyectos, Informes, Errores, Biblioteca, Inicio, Practicar, Ajustes y Buscar → Circuitos → Señales → Matemáticas → Física → Lógica digital → todo el motor en «Más cálculos» (2026-12-25) → lectura de enunciados en todos los laboratorios e IA local (2026-12-26). Cada uno tiene su entrada en `CHANGELOG.md`.
