# Pendientes para que la app tenga todo lo de la maqueta

La maqueta HTML del rediseño define todo lo que tiene que tener la app; la app lo implementa en Qt Quick / QML con PySide6, con la máxima fidelidad a la maqueta y como app nativa de Windows. Este documento es la lista de trabajo para llegar ahí: se revisa y se va cerrando punto a punto. Tiene tres partes:

1. **Panorama por laboratorio**: qué falta según el motor actual, la especificación de cada laboratorio y lo previsto a futuro, con el documento donde está cada cosa.
2. **Pantallas** (ids UI-): la decisión de hacer la interfaz en QML, la base QML que hay que construir y cada pantalla de la maqueta frente a la app, con su estado.
3. **Puntos apuntados al rediseñar las pantallas** (ids SS-, DG-, MA-, FI-, CI-, AE-, NX-): lo que necesitan las pantallas nuevas de la maqueta HTML (`docs/ux/maqueta/proto.html`), comparadas con el código real. El estado de cada punto está en su tabla y en su ficha.

Escrito el 2026-12-07 · estados revisados el 2026-12-26 en la rama `ui/qml-base` · Maqueta: `docs/ux/maqueta/proto.html`.

Si vienes a continuar el trabajo, empieza por [`ESTADO_APP_QML.md`](../ux/ESTADO_APP_QML.md) (qué hay hecho) y [`COMO_SE_TRABAJA_QML.md`](../ux/COMO_SE_TRABAJA_QML.md) (cómo se hace). El resumen de lo hecho, lo que va a medias y lo que queda, por laboratorio, está en su § 5. La parte 1 (panorama por laboratorio) es la foto del 2026-12-07 y no se ha rehecho.

## Cómo trabajar esta lista

- Sigue `AGENTS.md`: un punto (o un grupo coherente) cada vez, con tests de regresión, de bordes y de casos no válidos.
- **Fallo del motor**: escribe primero el test que lo reproduce (falla), luego arregla. No cambies el resultado esperado para que pase.
- **Falta**: implementa en el dominio, no en la UI; la pantalla solo pinta lo que devuelve el servicio.
- **Existe · falta conectarlo**: el cálculo está; falta exponerlo por un servicio de aplicación o unificar duplicados.
- **Validar**: regla 11. El motor resuelve los ejercicios con solución oficial por sus entradas públicas; el test solo transcribe enunciado y respuesta oficial y compara. Cuenta por separado: resueltos y coinciden, no coinciden, no soportados, excluidos.
- Al cerrar un punto, cambia su estado aquí (*hecho*, con el commit y los tests) o déjalo *parcial* explicando qué falta. No borres puntos.

## Resumen de los puntos de la parte 3

La tabla cuenta los puntos por **tipo**, no por estado. Por estado, a 2026-12-26 (sin cambios desde el 24: lo hecho después no estaba en esta lista): 69 hechos o cerrados, 16 en parte (DG-2, DG-6, DG-10, DG-11, FI-4, CI-24, AE-6, AE-8, AE-14, NX-1, NX-2, NX-5, NX-6, NX-9, NX-11, NX-12) y 4 pendientes (DG-12, CI-1, CI-15, CI-13). «Hecho» es con sus pruebas propias, no certificado.

| Laboratorio | Puntos | Fallos | Falta | Conectar | Validar | Fuera |
|---|---|---|---|---|---|---|
| Señales y sistemas | 18 | 2 | 12 | 2 | 2 | 0 |
| Lógica digital (incluye CMOS) | 12 | 1 | 7 | 1 | 2 | 1 |
| Matemáticas | 5 | 4 | 0 | 1 | 0 | 0 |
| Física | 4 | 1 | 1 | 1 | 0 | 1 |
| Circuitos y electrónica | 24 | 13 | 9 | 1 | 1 | 0 |
| Aeroespacial (Telecomunicació Espacial) | 14 | 1 | 9 | 2 | 1 | 1 |
| Secciones de la app (no son laboratorios) | 12 | 1 | 8 | 2 | 1 | 0 |
| **Total** | **89** | 23 | 46 | 10 | 7 | 3 |

## Panorama por laboratorio: motor, especificación y futuro

Los puntos con id (SS-, DG-, MA-, FI-, CI-, AE-, NX-) de más abajo son solo lo que salió al rediseñar las pantallas. **No son todo lo que falta.** Cada laboratorio tiene además una especificación con fases, un catálogo de cobertura, documentos de huecos y propuestas a futuro. Esta sección dice dónde está cada cosa y en qué estado la dejan esos documentos.

Reglas para usar esta sección:

- **El documento propio del laboratorio prevalece** (`docs/labs/README.md`). Aquí solo hay un índice, con las fechas de lo que se cita.
- **Que algo esté escrito en una especificación no significa que exista** (`COVERAGE_CATALOG.md` §1). Lo especificado y no hecho sigue siendo trabajo pendiente aunque no tenga id en esta lista.
- **Los estados citados no se han vuelto a comprobar ahora** contra el código, salvo cuando se dice «medido 2026-12-07». Antes de trabajar en una familia, reconcilia su estado.
- **«Futuro»** agrupa tres cosas: lo propuesto («lo que no se había pedido pero se incluye o se propone»), lo marcado como opcional o tardío y las decisiones abiertas. No está comprometido; se hace solo si el usuario lo prioriza.
- **«Fuera de alcance decidido»** no es deuda. Solo se reabre si el usuario cambia la decisión.

### Matemáticas

| Qué | Dónde | Estado según el documento |
|---|---|---|
| Especificación | `docs/labs/MATH_LAB.md` (fases §10, riesgos y límites §12, decisiones §13, catálogo con exámenes §15, «qué va dónde» §16) | 23 fases, ML-0 a ML-22, todas con una sección «Capacidad implementada». La fila de ML-22 en la tabla de §10 no lo refleja, aunque su sección de 2026-10-07 sí (operación `fisica`) |
| Cobertura | `docs/labs/COVERAGE_CATALOG.md` M-00 a M-19 | Reconciliado 2026-11-19. **Certificadas en alcance acotado: 2** (M-06, M-08). **Implementado sin certificar: 15**. **Implementado parcial: 3** (M-05, M-07, M-17). Hay 131 operaciones registradas a 2026-11-19 |
| Huecos | `docs/labs/MATHLAB-HUECOS-TEORICOS.md` | De 6 huecos con nombre, 5 cerrados (alguno solo en alcance finito). Sigue parcial el **demostrador formal general** (verificador de 15 reglas). §4 separa lo imposible por matemáticas (Abel-Ruffini, EDO no lineales en general, primitivas no elementales, Γ exacta, δ·δ), que es límite permanente y no deuda |
| Validación oficial (regla 11) | `docs/labs/MATHLAB_VALIDACION_OFICIAL.md` | 19 de 19 casos coinciden (2026-11-19). Cobertura parcial de las colecciones; las capacidades ML-31 a ML-35 no tienen ejercicio oficial trazable |

- **Pendiente según la especificación:**
  - certificar como familia las 18 familias no certificadas (gate propio y validación oficial por familia);
  - poner al día la fila de ML-22 en la tabla de §10;
  - el demostrador formal;
  - validación oficial de las capacidades ML-31 a ML-35;
  - CI remota (no ha corrido).
- **Futuro:**
  - el visor 3D propio (D2, a medir);
  - GF(2ᵐ) en el motor lineal (D8, prioridad media);
  - termodinámica del gas ideal, Planck y Stefan como opcionales (D10);
  - una quinta escala de límites `(ln ln ln)^t` (decisión de alcance, `MATHLAB-HUECOS-TEORICOS.md` §4).
- **Fuera de alcance decidido** (D11 y `MATHLAB-HUECOS-TEORICOS.md` §6): variable compleja general, Laplace 3D, GCN, juegos de tablero, ejecución de MATLAB y lectura de figuras sin OCR.

### Física

| Qué | Dónde | Estado según el documento |
|---|---|---|
| Especificación | `docs/labs/PHYSICS_LAB.md` (bloques PH-1 a PH-5 en §3, estado en §7, interfaz en §8) | §7 dice «138 operaciones, certificación 100 %»; §8 habla de 196 operaciones en 28 bloques |
| Exámenes | `docs/labs/PHYSICS_EXAMS_UPC.md` (26 convocatorias, trampas, procedimientos, gráficas) | §5 dice «149 calculadoras certificadas» |
| Datos obligatorios | `docs/specs/FISICA-DATOS-OBLIGATORIOS.md` | — |
| Cobertura | `COVERAGE_CATALOG.md` § PHYSICS_LAB (añadida el 2026-12-22) | 21 bloques; no certificada |

- **Actualización 2026-12-22:** el registro tiene **332** operaciones (PHYSICS_LAB.md §9.409). Las cifras siguientes son del 2026-12-07.
- **Contradicción a reconciliar:**
  - **Recuentos:** los documentos dan 138, 149 y 196 operaciones. `audita_laboratorio_fisica()` devuelve **198** comprobadas y 0 fallos (medido 2026-12-07).
  - **«Certificación»:** esa auditoría comprueba una muestra por operación. Según `AGENTS.md` (reglas 1, 2 y 7) eso no es certificación: hay que reescribir la afirmación como «198 operaciones con muestra canónica comprobada».
- **Pendiente:**
  - la validación por regla 11 con trazabilidad (fuente, respuesta oficial, respuesta del motor y resultado por caso);
  - los puntos FI-1 a FI-4 de abajo (menú con operaciones desconocidas, pasos, gráficas, detección del enunciado).
- **Futuro:** los bloques PH-4 (ondas y óptica) y PH-5 (cuántica y estado sólido) están en la especificación, y §7 no dice si están completos. Hay que inventariarlos.

### Señales y sistemas

> **Auditoría 2026-12-11:** código, cobertura, fachada, UI y continuidad UPC documentados en [`docs/labs/SIGNALS_LAB_AUDIT_2026-12-11.md`](../labs/SIGNALS_LAB_AUDIT_2026-12-11.md). TRS es *Tractament del Senyal* (230918); 230914 es *Probabilitat i Processos Estocàstics*. Los estados no se consideran certificados sin ejecución y evidencia.

| Qué | Dónde | Estado según el documento |
|---|---|---|
| Especificación | `docs/labs/SIGNALS_LAB.md` (fases SG-0 a SG-17 en §30, riesgos §31, propuestas §33, casos de examen §22) | «Implementado; recuento y certificación pendientes de reconciliar» (91/91 histórico de 2026-10-16) |
| Manual técnico | `docs/labs/SIGNALS_LAB_README.md` (inventario módulo a módulo) | — |
| Cobertura | `COVERAGE_CATALOG.md` S-01 a S-12 (2026-10-25) | Ninguna implementada: 5 parciales, 6 pendientes, 1 solo especificada |
- **Cierre del laboratorio (2026-12-14):** SignalsLab queda cerrado en la rama `signals/lab-complete` — SS-1..SS-18 y SG-0..SG-25 en estado «hecho» (ver tablas y fichas abajo), suite de señales 520 tests en verde y gate global exit 0 en el momento del cierre, paquete en `domain/signals/` (S-3 hecho). La tabla anterior conserva el estado según los documentos en la auditoría 2026-12-11, como registro histórico.

- **Contradicción a reconciliar:**
  - **Catálogo frente a código:** el catálogo marca como pendientes STFT (S-10), multirate (S-11), Parks-McClellan (S-09), muestreo (S-05) y modulación (S-06). Pero el código tiene `stft.py`, `multirate.py`, `fir_design.py`, `iir_design.py`, `sampling.py` y `modulation.py`.
  - **Lagunas históricas:** §2.2 de la especificación aún lista como lagunas cosas que ya existen.
  - **Fases:** la tabla de §30 no lleva estado por fase.
  - Hay que medir y reconciliar todo esto antes de afirmar cobertura.
- **Pendiente:**
  - los puntos SS-1 a SS-18 de abajo;
  - validar los 13 exámenes restantes (SS-17);
  - poner estado por fase SG.
- **Futuro** (§33, 22 propuestas), entre ellas:
  - modo examen;
  - generación de código MATLAB y Python equivalente;
  - informes de práctica;
  - asistente de relajación de plantillas;
  - Yule-Walker;
  - submuestreo de paso banda;
  - escenas de TRS con Monte Carlo;
  - sonificación;
  - integración con el laboratorio virtual de circuitos.

### Lógica digital (incluye CMOS)

| Qué | Dónde | Estado según el documento |
|---|---|---|
| Especificación | `docs/labs/DIGITAL_DESIGN_LAB.md` (fases DL-0 a DL-13 en §19, riesgos y decisiones §20, propuestas §21, ampliación desde las guías §22, relación con otros labs §23) | «Especificación aprobada; implementación integral no acreditada» |
| Cobertura | `COVERAGE_CATALOG.md` D-01 a D-12 (2026-10-25) | 11 «especificado/pendiente» y D-12 «parcial/pendiente» |

- **Pendiente según la especificación:**
  - las 14 fases DL, sin estado por fase en el documento. El orden decidido (D8) empieza por DL-0, DL-1, DL-2 y DL-4;
  - lo secuencial: DL-8 y DG-2;
  - la biblioteca MSI: DL-9;
  - importar y exportar: DL-10;
  - de imagen a circuito: DL-11 y DG-6;
  - ejercicios: DL-12.
- **CMOS a nivel de transistor:** no aparece como fase DL. Está en los puntos DG-7 a DG-11; hay que decidir en qué fase entra.
- **Decisiones abiertas:**
  - D7 (umbral de exactitud del reconocimiento) y D10 (modelo de visión, a medir);
  - §22.12 (datos de familias lógicas, CPU educativa con ISA mínima);
  - §22.13 (placa DE2 virtual, sin HDL).
- **Futuro** (§21, entre otras):
  - modo estudio;
  - contraejemplos;
  - hazards;
  - camino crítico y setup/hold;
  - ATPG;
  - FSM completas;
  - valores X/Z/U;
  - subcircuitos;
  - BLIF, PLA y VCD;
  - informes;
  - importar Logisim (D6, después de DL-10).
- **Fuera de alcance decidido:** HDL, Icarus y Yosys (D3 y D11); cosimulación mixta analógico-digital (§20.2).

### Circuitos

| Qué | Dónde | Estado según el documento |
|---|---|---|
| Especificación | `docs/labs/CIRCUITS_LAB.md`. Las fases están en §21.2, con estado en §21.2.2, que es lo que prevalece | Cerradas: CI-0, CI-1, CI-2, CI-3, CI-5, y CI-R con salvedades. **No cerradas:** CI-4 y CI-6 a CI-16 |
| Matrices | `CIRCUITS_MATRIX.md`, `CIRCUITS_CI7_MATRIX.md`, `CIRCUITS_CI12_2_MATRIX.md`, `CIRCUITS_CI12_3_MATRIX.md`, `CIRCUITS_CI15_MATRIX.md`, `CIRCUITS_CI16_MATRIX.md` | Por fila: hecho, parcial, hueco o fuera |
| Límites y fuentes pendientes | `CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md` (Altet, Boix-Rull, AC II), `CIRCUITS_MOTOR_HALLAZGOS_OCW.md`, `CIRCUITS_ORACULOS_TRIAJE.md` | Límites del motor hallados con oráculos (§2) |
| Validación oficial | `CIRCUITS_VALIDACION_OFICIAL.md`, `CIRCUITS_REGLA11_AUDITORIA.md`, `CIRCUITS_UPC_CATALOGO.md` | — |
| Gates | `docs/gates/GATE-CIRCUITS-LAB-*.md` (≈ 280 ficheros) | Ninguna fase tiene CI de GitHub ejecutada (`docs/labs/README.md`) |
| Cobertura | `COVERAGE_CATALOG.md` C-01 a C-13 (2026-10-25) | Todo «especificado/parcial» o «especificado/pendiente» |

- **Contradicción a reconciliar:** el catálogo C-xx (2026-10-25) es anterior a buena parte de lo que §21.2.2 da por hecho (semiconductores, analógico, RF, energía, control). Hay que reconciliarlo.
- **Pendiente:**
  - cerrar las fases abiertas según §21.3, con CI ejecutada;
  - el conjunto dorado de exámenes reales de CI-13 (bloqueado);
  - CI-15 en Windows, macOS y OneDrive y con ficheros de otras marcas;
  - las filas parciales y sin hacer de CI-16;
  - los límites de `CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md` §2.
- **Interfaz (rediseño en el prototipo, 2026-12-07):** el laboratorio pasa a «Circuitos y electrónica»: Resolver, Transformar, Simular y medir, Dispositivos, Analógico y filtros, Control, Medida e incertidumbre, Alta frecuencia, Energía y tecnología y Calculadoras están rediseñadas en el prototipo; sesiones del Laboratorio virtual, importaciones y proyectos siguen sin rediseñar (CI-1 de abajo). Al rediseñar salieron 22 fallos y huecos del motor (CI-2 a CI-23) y una tarea de conexión (CI-24), comprobados con la API pública del motor.
- **Futuro:** §21.4 (16 propuestas: modo «encuentra el error», «qué pasaría si», comparación de métodos, línea de tiempo del dibujo, Monte Carlo de cualquier circuito, informe de práctica, núcleo de lienzo compartido con Lógica digital…); §21.2.1 (sub-olas de CI-9 a CI-12); `docs/roadmap/ROADMAP.md` §6 (familia F8, cerrada).
- **Fuera de alcance decidido:** piezas comerciales con nombre de §7.3 (licencia; se usan `.lib` de fabricante).

### Aeroespacial (Telecomunicació Espacial)

| Qué | Dónde | Estado según el documento |
|---|---|---|
| Especificación | `docs/labs/AEROSPACE_LAB.md` | **Incompleta en el repositorio:** el índice anuncia las partes 2 a 8 (§3–§24: órbitas, enlace, antenas, calculadoras, gráficas, ejercicios, interfaz, migración AE-R, fases AE-0 a AE-9, riesgos, decisiones D1–D18) y los anexos A–D, pero el fichero acaba en §2 (433 líneas). Pasa igual en las dos versiones del historial de git |
| Lagunas y deuda | Mismo documento, §2.8 (L1–L30) y §2.9 (H1–H10) | L27 resuelta; el resto abiertas a 2026-10 |
| Cobertura | `COVERAGE_CATALOG.md` A-01 a A-07 | 4 parciales (órbitas, traza en tierra, enlace, ruido) y 3 pendientes (antenas y propagación, capa física, diagramas de enlace) |
| Arquitectura | `docs/architecture/F16-AEROSPACE.md` | La fase F16 consta como certificada en `ROADMAP.md`; según la misma nota, eso no cierra el laboratorio |

- **Pendiente:**
  - **recuperar o reescribir las partes 2 a 8 de la especificación**: sin ellas no hay fases ni decisiones escritas;
  - los puntos AE-1 a AE-14 de abajo;
  - las lagunas L1–L30 que no cubren (lluvia y gases, multicamino, transpondedor no lineal, acceso múltiple, codificación, espacio profundo, diagramas de bloques, ejercicios y generador);
  - la migración de `domain/circuits/{orbital,satcom}` a un paquete propio (fase AE-R, U4).
  - **Duplicado de órbitas:** MathLab ML-22 (operación `fisica`: `kepler`, `orbita`, `visibilidad`, `MATH_LAB.md` §«Capacidad implementada — ML-22») también calcula órbitas y visibilidad. Hay que decidir el reparto con `domain/circuits/orbital`, como en AE-12 para el balance de enlace.
- **Futuro** (§1.4, fuera de esta asignatura pero mencionado):
  - SGP4 como comprobador opcional;
  - tres cuerpos y puntos de Lagrange (riesgo R-ALC);
  - GNSS por pseudodistancias (BL-AE-16, opcional);
  - tabla de servicios (DVB-S2, VSAT).
- **Fuera de alcance decidido** (§1.4): dinámica de vuelo y actitud, estructuras aeroespaciales, propulsión más allá de Tsiolkovsky, misiones interplanetarias, redes y protocolos, y teoría de códigos avanzada.

### Transversal (no es motor de laboratorio)

`docs/post-implantacion-labs-roadmap.md` recoge el trabajo previsto **después** de implantar los laboratorios: Document Core, búsqueda, Knowledge Core, banco de preguntas, corrección, evaluación, maestría, aprendizaje adaptativo, tutor, sincronización, rendimiento, seguridad y pruebas extremo a extremo. Lo mismo hacen las fases F9 a F13 de `docs/roadmap/ROADMAP.md` §7. Nada de eso es motor de laboratorio, pero condiciona la Biblioteca, «Practicar» y los ejercicios que usan las pantallas.


## Pantallas: la maqueta frente a la app

**La maqueta HTML es una maqueta, no la app.** Fija qué tiene que tener la app: todas sus pantallas, funciones y flujos, y también su aspecto. Lo que en la maqueta es una heurística o datos de ejemplo (se dice en cada punto) se hace de verdad en el dominio. Las pantallas «Lo que falta al motor» (`backlog/…`) de la maqueta no se construyen: su contenido es este documento.

### Decisión de diseño (2026-12-07): interfaz en Qt Quick / QML, máxima fidelidad a la maqueta

- **Toda la interfaz se hace en Qt Quick / QML con PySide6**, con la máxima fidelidad a la maqueta: mismos colores, tipografía, espacios, radios, sombras, estados (hover, foco, deshabilitado), animaciones, modo oscuro y adaptación al tamaño de la ventana. Todo lo que se pueda hacer en QML se hace en QML, incluidas las gráficas y el editor de esquemas.
- **App nativa de Windows**: sin navegador dentro (no QtWebEngine para la interfaz). El motor no cambia: Python puro; QML solo pinta y llama a servicios.
- **Arquitectura**: dominio → servicio de aplicación → objeto puente Python (`QObject` con propiedades, señales y modelos) → pantalla QML. Ningún cálculo en QML.
- **Migración pantalla a pantalla**: mientras conviva con la interfaz actual (Qt Widgets), cada pantalla nueva se monta con `QQuickWidget` dentro de la ventana actual; cuando estén todas, la ventana principal pasa a ser QML (`QQmlApplicationEngine`) y se retira la interfaz de widgets. Una pantalla de widgets no se puede meter dentro de QML: el orden de migración tiene que tenerlo en cuenta.
- **Fidelidad medible**: cada pantalla QML se compara con su ruta de la maqueta con capturas al mismo tamaño (1440×900 y una ventana estrecha, tema claro y oscuro); las diferencias se apuntan en su punto UI- y no se da la pantalla por terminada mientras queden diferencias sin justificar.

Tokens de la maqueta (de su CSS) que la base QML tiene que reproducir: fondo `#F6F7F9`, tarjeta `#FFFFFF`, texto `#14171A` / `#5B6168` / `#8A9098`, línea `#E7E9EC`, acento `#3F72A7` (hover `#335F8D`, suave `#E8EFF7`), ok `#1E7F4F`, aviso `#9A6100`, error `#B3261E` (con sus fondos suaves), radio 14 px, sombra `0 1px 3px rgba(16,24,40,.06)` + borde de 1 px; tema oscuro: fondo `#15181C`, tarjeta `#1E2227`, texto `#E7E9EC`, acento `#7FA9D6`. Fuentes: Inter (texto), Cascadia Mono / JetBrains Mono (código), Latin Modern Math / STIX Two Math / Cambria Math (fórmulas); hay que incluirlas en el instalador y revisar su licencia (Inter y JetBrains Mono son OFL).

| Id | Punto de la base QML | Qué hay que hacer | Estado |
|---|---|---|---|
| UI-20 | Base y componentes | Tokens anteriores en un singleton QML (claro/oscuro); componentes de la maqueta: tarjeta, pastilla, botón (normal, principal, pequeño, deshabilitado), selector segmentado, pestañas, campo, desplegable, casilla, tabla, barra de progreso, aviso (toast), visor a pantalla completa, menú, diálogo de confirmación | Hecho: tokens (8 variantes: claro/oscuro, alto contraste, daltonismo) y componentes en `ui/qml/` + `ui/qml_base.py`, Inter incluida (OFL); galería `ui/qml/Gallery.qml`; `tests/test_qml_base.py` (carga sin avisos, variantes, teclado, Esc, contraste AA, fuente). Comparado a ojo con los mismos componentes dibujados con el CSS de la maqueta (claro). Diferencias justificadas por AA: gris terciario, borde de campo, verde de «correcto» y texto de la pastilla de acento. La usan todas las pantallas QML |
| UI-21 | Estructura y navegación | Barra lateral, barra superior (buscador, curso), migas, historial atrás/adelante; reutilizar `ui/routes.py` (datos puros) como única tabla de rutas, ampliada con las rutas de UI-1 | Hecho el marco: `ui/qml/Shell.qml` + `ui/qml_nav.py` (barra lateral, secciones, migas, atrás/adelante, Alt+flechas, Ctrl+K con la paleta de `ui/search.py`, curso y asignatura desde los datos) sobre `routes.RAIL`; `tests/test_qml_shell.py`. Todas las rutas del menú tienen pantalla QML desde el 2026-12-24. Secciones de Laboratorios agrupadas y nombradas como la maqueta, con las rutas de Electrónica. La app que abre `python -m academic_core` todavía no usa el marco. La búsqueda es la de UI-18 |
| UI-22 | Puente Python ↔ QML | Un objeto puente por servicio, con propiedades y señales; listas como modelos (`QAbstractListModel`); tareas largas en hilos sin bloquear la pantalla; errores al estilo de `ui/errors.py` | Hecho: base en `ui/qml_bridge.py` (hilo, ocupado, cancelar, errores de `errors.to_ui_error`, `ListModel`) y primer puente `SubjectsBridge`; `tests/test_qml_bridge.py`. Pantallas «formulario → motor» sobre `ui/qml_screen.py` + `qml/ScreenForm.qml` (las de Aeroespacial, UI-13). A 2026-12-23 hay 72 puentes, uno o más por pantalla; la lista está en `docs/ux/ESTADO_APP_QML.md`, § 7. Los de Aeroespacial llaman al dominio sin servicio de aplicación (AE-11) |
| UI-23 | Gráficas en QML | Todas las de la maqueta (forma de onda con cursores, Bode, Nyquist, lugar de raíces, órbitas, cronogramas, espectros, 3D) con Qt Graphs o dibujadas con `Shape`/`Canvas`; mismas funciones que `ui/plot.py` (cursores, medidas, zoom) | Hecho, dibujado con `Canvas`: forma de onda con cursores, Bode, Nyquist, lugar de raíces y órbitas (`AcPlot`), cronogramas (`AcTiming`), espectros (tallos en `AcPlot` y `AcSpectrogram`) y 3D (`AcScene3D`); zoom, pan, lectura, exportar y tabla de datos (T) en `AcPlot`; `tests/test_qml_charts.py`, `tests/test_qml_plot.py`. La geometría sale de `layout_plot`, `layout_waveform` y `PlotView3D.geometria`, compartidas con la app de widgets. Esquemas y diagramas de puertas o estados no son gráficas (UI-24 y pantallas). Probadas en ventana real (Windows, Direct3D 11) y comparadas a ojo con la maqueta: rejilla, ejes, órbita y cronograma ajustados. Como en la maqueta: leyenda bajo la gráfica (con la muestra del trazo), coma decimal de la región y unidad en cada marca si el eje la declara, y entradas y salidas del cronograma en dos colores con su rótulo (la pantalla indica cuáles son las entradas, `inputs`). La comparación por capturas se hace con cada pantalla; las usa Aeroespacial (UI-13) |
| UI-24 | Editor de esquemas en QML | El editor de Circuitos (dibujar, mover, cables, nombres de nodo, pulsar un nodo o componente) en QML | Hecho dentro de «Resolver» (`BenchCanvas.qml`, `ui/qml_bench.py`; `tests/test_qml_bench.py`): dibujar, mover, girar, cables, nombres, deshacer y pulsar para medir. Los cables no se arrastran sueltos y no se ha medido con circuitos grandes |
| UI-25 | Informes a PDF | Decidir cómo se genera el PDF paginado del informe sin navegador (p. ej. `QPdfWriter`/`QPainter` con la maquetación hecha en el dominio) y que la vista previa QML y el PDF salgan iguales; comprobarlo con las pruebas de PDF de la maqueta (índice, números de página, cortes) | Hecho con `QPdfWriter`/`QPainter`: la vista previa y el PDF salen de las mismas páginas (`ui/report_pages.py`, UI-15; `tests/test_qml_reports.py`). No se han pasado las pruebas de PDF de la maqueta |
| UI-26 | Pruebas | Pruebas de cada pantalla (pytest-qt / Qt Quick Test) y comparación de capturas con la maqueta (ver «Fidelidad medible») | Parcial: `tools/ui_compara.py <ruta> <ruta de la maqueta>` deja juntas las dos capturas (1440×900 y 800×900, claro) para mirarlas; no decide si son iguales. Usada con UI-7, UI-4, UI-3 (la semana), UI-14 (la lista y Circuitos), UI-15 (el informe), UI-16, UI-5 (la portada y una asignatura), UI-2, UI-6, UI-17 y UI-18 (con `--buscar`) |
| UI-27 | Accesibilidad y teclado | Orden de foco, atajos (Ctrl+K, Esc, flechas), nombres accesibles, contraste en claro y oscuro, escalado de Windows (100 %–200 %) | Parcial: Ctrl+K, Esc, flechas, foco y nombres accesibles puestos en cada pantalla, y contraste comprobado en los colores base. `tests/test_qml_accessibility.py` recorre todas las pantallas y secciones: cada control con nombre y al alcance del tabulador. También los diálogos, abiertos sin datos. Falta probar con un lector de pantalla de verdad y el escalado de Windows |
| UI-28 | Instalador | Incluir los módulos de Qt Quick, los ficheros QML y las fuentes en el `.spec` de PyInstaller y el instalador NSIS; medir tamaño y tiempo de arranque antes y después | Parcial: el `.spec` incluye los módulos de Qt Quick, los QML y la letra. No se ha construido ni ejecutado el instalador, ni medido nada. Antes de construirlo hay que mirar `_sobra()`: quita lo de `PySide6/qml/`, que la app nueva parece necesitar (sin comprobar) |

Cómo se ha medido (2026-12-07): las 204 rutas de la maqueta, agrupadas en pantallas, frente a las 19 rutas de `src/academic_core/ui/routes.py` y los paneles que abre `ui/main_window.py`. Se ha comprobado que la pantalla existe y qué pestañas tiene; **el contenido no se ha comparado elemento a elemento**: «existe» no quiere decir «igual que la maqueta». Antes de trabajar una pantalla, compara su contenido con la maqueta y anota aquí las diferencias.

Estados: **Falta** (no hay pantalla), **Parcial** (hay pantalla pero falta parte de lo que enseña la maqueta), **Otra forma** (existe con otra organización; hay que rehacerla como la maqueta), **Por comparar** (existe; no se ha comparado el contenido).

| Id | Pantalla de la maqueta (rutas de la maqueta) | En la app | Estado | Qué falta | Puntos relacionados |
|---|---|---|---|---|---|
| UI-1 | Navegación lateral: Inicio, Calendario, Asignaturas, Biblioteca, Practicar, Laboratorios, Proyectos, Ajustes; barra superior con buscador y «GREELEC · ETSETB · curso» | `ui/shell.py`, `ui/routes.py`: áreas Inicio, Aprender, Practicar, «Circuitos electrónicos», Ajustes | Parcial | En QML (`Shell.qml`, `routes.RAIL`) las áreas son las de la maqueta. La ventana que abre el programa sigue siendo la de widgets | — |
| UI-2 | Inicio (`home`, `home/import`) | App de widgets: `ui/dashboard.py`. QML: `ui/qml/Home.qml`, `ui/qml_home.py`, `application/home.py`; `tests/test_home.py`, `tests/test_qml_home.py` | Parcial | Leer el calendario académico de la escuela (`home/import`) y seguir en un circuito concreto (ver «UI-2: comparación con la maqueta») | NX-10 |
| UI-3 | Calendario: semana con clases, días A/B, festivos, no lectivos, clases anuladas, entregas y tareas; mes; importar (`calendar`, `calendar/jan`, `calendar/import`) | QML: `Calendar*.qml`, `ClassForm.qml`, `EventForm.qml` + `ui/qml_calendar.py` sobre `application/calendar_view.py`, `application/school_calendar.py`, `application/calendar.py` y `domain/school_calendar.py`; `tests/test_qml_calendar.py`, `tests/test_school_calendar.py`. App de widgets: solo «Planificación» por asignatura | Parcial | Ver «UI-3: comparación con la maqueta» | NX-12 |
| UI-4 | Asignaturas: lista con filtros y ficha (resumen, actividades, notas, planificación, guía docente) (`subjects`, `subjects/a·b·c`, `subjects/sst/…`) | App de widgets: `ui/subject_views.py` (Resumen, Actividades, Notas, Planificación). QML: `Subjects.qml` y `Subject*.qml` + `ui/qml_subjects.py` sobre `application/subject_overview.py`; `tests/test_qml_subjects.py`, `tests/test_subject_overview.py`, `tests/test_activity_ids.py` | Parcial | Ver «UI-4: comparación con la maqueta» | — |
| UI-5 | Biblioteca: por asignatura del plan GREELEC (≈55), por curso, favoritos; exámenes con cada apartado enlazado al laboratorio (`library`, `library/<código>`, `library/c1…c4`, `library/saved`); documentos (`documents`) | `ui/qml/Library*.qml`, `ui/qml_library.py`, `application/library.py`; «Documentos»: `ui/qml/Document*.qml`, `ui/qml_documents.py`, `ui/document_pages.py`, `application/document_desk.py` | Parcial | «Anotar» sobre el PDF, abrir el laboratorio con los datos del apartado, los exámenes ya resueltos con el motor (ver «UI-5: comparación con la maqueta») | SS-, DG- (exámenes en Biblioteca), CI-13 |
| UI-6 | Practicar: ejercicios y hacer un ejercicio, exámenes (sesiones), plan para hoy, dominio (`exercises`, `exercises/do`, `sessions`, `plan`, `mastery`) | App de widgets: `ui/exercises.py`, `ui/practice.py`. QML: `Exercises.qml`, `ExerciseSolve.qml`, `Mock*.qml`, `DailyPlan.qml`, `Mastery.qml` + `ui/qml_exercises.py`, `ui/qml_mocks.py`, `ui/qml_mastery.py` sobre `application/exercise_catalogue.py`, `mock_exams.py`, `topic_mastery.py`, `daily_plan.py` y `domain/practice.py` (migración 042); `tests/test_practice_rules.py`, `tests/test_exercise_catalogue.py`, `tests/test_qml_practice.py` | Parcial | Generar ejercicios de más materias, los de Aeroespacial y los que se contestan dibujando (ver «UI-6: comparación con la maqueta») | — |
| UI-7 | Laboratorios: portada con todos los laboratorios (`eng`) | App de widgets: no hay portada; el área abre Circuitos. QML: `ui/qml/Labs.qml` + `ui/qml_labs.py` sobre `application/labs_catalog.py` (búsqueda, seguir donde lo dejaste, tus asignaturas, los 15 laboratorios y herramientas); `tests/test_qml_labs.py` | Parcial | Ver «UI-7: comparación con la maqueta» | NX-1 |
| UI-8 | Matemáticas: 13 bloques por tema, todas las operaciones, ejercicios generados, desde una gráfica (`math`, `math/b0…b12`, `math/all`, `math/ex`, `math/graf`) | App de widgets: `ui/math_lab.py`. QML: `Maths.qml`, `Math*.qml` y `Graph*.qml` + `ui/qml_math.py`, `ui/qml_drill.py`, `ui/qml_math_graph.py` y `ui/formula.py` sobre `application/math_catalog.py`, `math_entry.py`, `math_detect.py`, `math_solver.py`, `math_drill.py`, `math_graph.py`, `plot_reading.py` y `point_table.py`; `tests/test_math_*.py`, `tests/test_qml_math*.py` | Parcial | Los ejercicios de `math/ex` no cuentan en «Dominio» (sí los de Practicar) (ver «UI-8: comparación con la maqueta») | |
| UI-9 | Física: 22 dominios y datos medidos (`physics`, `physics/d0…d21`, `physics/datos`) | App de widgets: `ui/physics_lab.py`. QML: `Physics.qml` y `Phys*.qml` + `ui/qml_physics.py`, `ui/qml_physics_play.py`, `ui/qml_drill.py` y `ui/qml_physics_data.py` sobre `application/physics_{catalog,titles,terms,detect,desk,data,drill}.py`; `tests/test_physics_{desk,data,drill}.py`, `tests/test_fisica_ajuste_nist.py`, `tests/test_qml_physics*.py` | Parcial | Faltan más dibujos y más pasos (ver «Laboratorio de Física») | FI-2 |
| UI-10 | Señales y sistemas: sistemas discretos, señales y Fourier, convolución, muestreo/modulación/FDM, leer una DFT, escuchar, más del motor (`signals`, `signals/…`) | App de widgets: `ui/signals_lab.py`, 12 pestañas numeradas. QML: `Signals.qml`, `System*.qml` y `StepList.qml` + `ui/qml_discrete.py` sobre `application/discrete_system.py`; `Fourier.qml` y `Wave*.qml` + `ui/qml_fourier.py` sobre `application/fourier_study.py`; `Convolution.qml` y `Overlap*.qml` + `ui/qml_convolution.py` sobre `application/convolution_study.py`; `Multiplex.qml` y `Channel*.qml` + `ui/qml_multiplex.py` sobre `application/multiplex_study.py` y `application/sampling_study.py`; `Dft*.qml` + `ui/qml_dft.py` sobre `application/dft_study.py`; `Listen*.qml` y `SoundPicture.qml` + `ui/qml_audio.py` sobre `application/audio_study.py`; `FilterDesign.qml`, `FilterSpec.qml`, `FilterCompare.qml` y `FilterResult.qml` + `ui/qml_filter_design.py` sobre `application/filter_study.py`; `Comms.qml` y `Samples.qml`, las dos con `Study{Page,Form,Result}.qml` y `PickTable.qml` + `ui/qml_study.py`, `ui/qml_comms.py` y `ui/qml_samples.py`, sobre `application/{digital_link,analog_modulation,line_code,noise_cascade}_study.py` y `application/{quantization,rate_change,window,noise_spectrum,pulse_detection}_study.py`; `tests/test_discrete_system.py`, `tests/test_fourier_study.py`, `tests/test_convolution_study.py`, `tests/test_qml_discrete.py`, `tests/test_qml_fourier.py`, `tests/test_qml_convolution.py`, `tests/test_multiplex_study.py`, `tests/test_qml_multiplex.py`, `tests/test_dft_study.py`, `tests/test_qml_dft.py`, `tests/test_audio_study.py`, `tests/test_qml_audio.py`, `tests/test_filter_spec.py`, `tests/test_qml_filter_design.py` | Parcial | «Sistemas discretos», «Señales y Fourier», «Convolución y correlación», «Muestreo, modulación y FDM», «Leer una DFT» y «Escuchar» hechas; de «Más del motor», «Diseñar un filtro». Ver «UI-10: comparación con la maqueta» | SS- |
| UI-11 | Lógica digital: logigrama, cronogramas, tabla de verdad → circuito, desde una foto, calculadoras, transistores CMOS (`digital`, `digital/…`) | `ui/digital_editor.py`, `ui/logic_analyzer.py` (Captura, Editor); en QML, `ui/qml/Logic.qml` | En curso | En QML, todos los apartados. Quedan pendientes sueltos: ver «Lógica digital en QML» | DG- |
| UI-12 | Circuitos: circuito, simular y medir, calculadoras, transformar, dispositivos, analógico y filtros, control, medida e incertidumbre, alta frecuencia, energía; análisis; laboratorio virtual (`circuits`, `circuits/…`, `analysis`, `lab`) | `ui/circuits.py` y diálogos (`resolver.py`, `metrology.py`, `bode.py`…), `ui/simulation.py`, `ui/virtual_lab.py` | Parcial | «Resolver», «Simular y medir», «Transformar», «Laboratorio virtual», «Dispositivos», «Analógico y filtros», «Control», «Medida e incertidumbre», «Alta frecuencia», «Energía y tecnología» y «Calculadoras» están en QML (`ui/qml/Calculators.qml`, `application/circuit_tools.py`, `application/circuit_tool_basics.py`, `ui/qml/Power.qml`, `ui/qml/ConverterBench.qml`, `ui/qml_converter.py`, `application/converter_bench.py`, `ui/qml/Rf.qml`, `ui/qml/SmithBench.qml`, `ui/qml_smith.py`, `application/smith_bench.py`, `ui/qml/Measurement.qml`, `ui/qml/BudgetBench.qml`, `ui/qml_budget.py`, `application/uncertainty_budget.py`, `ui/qml/Control.qml`, `ui/qml/Loop*.qml`, `ui/qml_control.py`, `application/control_loop.py`, `ui/qml/Analog.qml`, `ui/qml/FilterBench.qml`, `ui/qml_filters.py`, `application/filter_design.py`, `ui/qml/Bench*.qml`, `ui/qml/Sim*.qml`, `ui/qml/Turn*.qml`, `ui/qml/Lab*.qml`, `ui/qml/Device*.qml`, `ui/qml/Tool*.qml`, `ui/qml_devices.py`, `ui/qml_bench.py`, `ui/qml_sim.py`, `ui/qml_transform.py`, `ui/qml_lab.py`, `application/circuit_*.py`; ver «UI-12: comparación con la maqueta»). Faltan las demás pantallas: las pestañas de la maqueta; lo que falta del motor está en CI- | CI- |
| UI-13 | Aeroespacial: órbitas, maniobras y lanzamiento, cobertura y visibilidad, balance de enlace (`aerospace`, `aerospace/…`) | `ui/aerospace.py` (app de widgets): solo órbitas. QML: las cuatro subpantallas (`Aero.qml` y `qml_orbit/maneuver/coverage/link.py` sobre el motor, con Ω y ω, bielíptica, antenas de plato, cascada de Friis, enlace ascendente, descendente y transparente; `tests/test_qml_orbit.py`) | Parcial | Nubes y centelleo (AE-13); no comparado píxel a píxel con la maqueta | AE- |
| UI-14 | Proyectos: lista por estado; ficha con resumen, circuitos, adjuntos, tareas (lista y kanban), checklist, banco de archivos con vista previa y etiquetas, editar (`projects`, `projects/<id>/…`) | QML: `Project*.qml` + `ui/qml_projects.py` sobre `application/projects.py`, `domain/projects.py` e `infrastructure/project_store.py` (migración 038); `tests/test_qml_projects.py`, `tests/test_projects.py`. App de widgets: sin pantalla de proyectos | Parcial | Ver «UI-14: comparación con la maqueta» | NX-2, NX-8, NX-9, NX-11, NX-12 |
| UI-15 | Informes y exportación: informe de práctica con diseños (4 + en blanco + propios), personalizar diseño, secciones, vista previa paginada, «Lo que piden», «Preparar la sesión»; paso a paso; netlist y materiales (`reports`) | QML: `Report*.qml` + `ui/qml_reports.py` y `ui/report_pages.py` (páginas A4) sobre `application/reports.py`, `application/report_html.py`, `domain/reports.py`, `domain/report_document.py` y `domain/statement.py` (migración 039); `tests/test_reports.py`, `tests/test_qml_reports.py`. App de widgets: `ui/informe_pdf.py`, `ui/outputs.py`, `ui/exporta_pasos.py` | Parcial | Ver «UI-15: comparación con la maqueta» | NX-7, NX-11, NX-12 |
| UI-16 | Cuaderno de errores (`errors`) | `ui/qml/Error*.qml`, `ui/qml_errors.py`, `application/error_notebook.py` | Parcial | Tipos de error más finos (ver «UI-16: comparación con la maqueta») | NX-5, NX-10 |
| UI-17 | Ajustes (`settings`) | App de widgets: pestaña de ajustes en `ui/main_window.py`. QML: `ui/qml/Settings*.qml`, `ui/qml_settings.py`, `application/app_settings.py`, `application/disk_space.py` (liberar lo que no se usa); `tests/test_app_settings.py`, `tests/test_qml_settings.py`; `application/restore.py`, `tests/test_restore.py` | Hecho | Probar la recuperación en Windows (ver «UI-17: comparación con la maqueta») | NX-10 |
| UI-18 | Buscar (Ctrl+K) | App de widgets: `ui/search.py`. QML: `ui/qml/Finder.qml`, `ui/qml_palette.py`, `application/palette.py`; `ui/lab_sections.py`; `tests/test_palette.py`, `tests/test_qml_palette.py`, `tests/test_qml_lab_sections.py` | Hecho | Nada conocido (ver «UI-18: comparación con la maqueta») | NX-1 |
| UI-19 | Rutas antiguas de asignatura (`subject/summary…`) y `documents` sin título | — | No se construyen | Son restos de la maqueta; las sustituye UI-4 | — |

Resumen de UI-1 a UI-19 (2026-12-23): 18 pantallas o grupos tienen pantalla QML, todas con algo pendiente, y 1 no se construye. Ninguna se da por terminada: falta la comparación completa con la maqueta y la prueba en Windows.

#### UI-7: comparación con la maqueta (2026-12-22)

Comparada a ojo con `python tools/ui_compara.py labs eng` a 1440×900 y 800×900 en tema claro (la maqueta no tiene tema oscuro) y, a 1440×900, con las medidas de la maqueta para el buscador, una tarjeta reciente y tres tamaños de tarjeta (±3 px, en `tests/test_qml_labs.py`). El tema oscuro y el alto contraste se han mirado sin referencia. Todo en Linux sin pantalla (`offscreen`), no en Windows.

Diferencias a propósito:

- **Cifras:** salen del motor al abrir la pantalla. Hoy son 128 operaciones de Matemáticas en 12 temas (hay 131 registradas; `ejercicio`, `convencion` y `pulido` no son de ningún tema), 332 de Física en 21 dominios y 243 calculadoras. La maqueta dice 131, 198 en 22 y 210. No se repite «cada una con un ejemplo real», que no está comprobado para todas las operaciones.
- **Búsqueda:** además del nombre y la descripción mira los nombres de las operaciones y calculadoras, y dice cuáles coinciden. En la maqueta «integral», que es su propio ejemplo, no encuentra nada. Los nombres de operación son los identificadores del motor (sin acentos).
- **«asignar»:** en la maqueta no hace nada; aquí abre un diálogo y guarda la elección en este equipo (`state_store.subject_tools`), con «cambiar» después.
- **Rejilla:** columnas iguales, y 3, 2 o 1 según el ancho (la maqueta se sale de la ventana a 800 px). Si no caben el nombre de la herramienta y su laboratorio, se ve el nombre.
- **Marco:** la barra superior y el título no se desplazan; hay botones atrás y adelante; «Laboratorio virtual» está en la columna de secciones.
- **Colores de asignatura:** la serie del tema más parecida, para que sigan el modo oscuro y la paleta para daltonismo.

Lo que falta:

- «Seguir donde lo dejaste» dice el circuito y lo que se pedía en las pantallas de Circuitos; en los demás laboratorios, solo cuál era.
- «Para tus asignaturas» solo enseña las que están en estado «cursando», que se cambia en la ficha de la asignatura (UI-4). El reparto automático es por código GREELEC.
- Las herramientas de Señales abren el laboratorio, no su subpantalla (UI-10). Los 15 destinos tienen ya pantalla QML.
- La app actual no enseña la portada: se verá cuando se use el marco QML.
- En Linux los pesos 500 y 600 de la fuente Inter variable se pintan como 400; hay que mirarlo en Windows.

#### UI-4: comparación con la maqueta (2026-12-22)

Comparadas a ojo con `tools/ui_compara.py` la portada (`learn/subjects` con `subjects`) y las cinco pestañas de la ficha (`learn/subject/…` con `subjects/sst…`) a 1440×900 en claro; a 1440×900 se comprueban además la barra de avance y una tarjeta (±3 a 6 px). A 800 y 480 px se comprueba que nada se sale por los lados, en claro y en oscuro con alto contraste; no se ha comparado a ojo cada pestaña en esos tamaños. Todo en Linux sin pantalla, no en Windows. Con el plan de la maqueta (54 asignaturas) la portada se abre en unos 0,2 s en este equipo.

Diferencias a propósito:

- **Ficha:** la maqueta tiene dos versiones (una hoja sin pestañas y las subpáginas con ellas); aquí hay una cabecera común con las cinco pestañas. El estado se cambia pulsándolo.
- **«Nueva asignatura»** ocupa el sitio de «Importar expediente…», que es de UI-2.
- **Notas:** se escriben en la propia tabla, prueba a prueba, y las partes y pesos se definen ahí. Una prueba sin nota de un bloque a medias cuenta como pendiente (como en la maqueta: 2,32 de 3,5 y hace falta un 4,2); `required_score`, que usa la app de widgets, da el bloque por evaluado.
- **Temario:** «n de m temas» que llevas en vez de «% temario», que no se puede saber con los datos que hay.
- **Columna de secciones:** no sale en Asignaturas, como en la maqueta; las pestañas van dentro.
- **Borrar:** no se borra nada que arrastre trabajo: ni una asignatura con datos, ni una parte con notas, ni un examen cuyo espacio de estudio tenga material.

Lo que falta:

- Sin datos en el modelo: «2.ª matrícula» y «adelantada», objetivos, bibliografía, idioma, departamento y horas de la guía docente, tutorías y grupos del alumno.
- El peso de una actividad añadida aquí: sale «—» (solo lo tienen exámenes, entregas y proyectos creados por otra vía). Las actividades no están unidas a las partes de la evaluación.
- Planificación: enseña la semana y la lista; el mes, las clases y los festivos se llevan en Calendario (UI-3), con enlace. Horas de estudio, no. Notas: fórmulas con máximo o mínimo.
- Las herramientas abren su área, no lo de esa asignatura (UI-10 y siguientes). «Biblioteca» abre ya la de la asignatura. La guía en PDF se nombra, pero no se abre.
- Las notas apuntadas en la app de widgets se guardan aparte: en la ficha se ven, pero no entran en las cuentas.
- La app actual no enseña estas pantallas: se verán cuando se use el marco QML.

#### UI-3: comparación con la maqueta (2026-12-22)

Comparada a ojo con `tools/ui_compara.py calendar calendar` la semana, a 1440×900 y 800×900 en claro; se comprueban la tarjeta principal (±3 a 4 px) y los 40 px por hora. El mes, enero (`calendar/jan`) y los diálogos (`calendar/import`) se han mirado en la app y contra el código de la maqueta, no con las dos capturas juntas. A 1440, 800 y 480 px se comprueba que nada se sale por los lados en las cuatro vistas, en claro y en oscuro con alto contraste (por debajo de 800 px la semana se desplaza de lado dentro de su tarjeta), y los diálogos de «Configurar» a 1440 y 480. Todo en Linux sin pantalla, no en Windows.

Cómo se decide si hay clase (`domain/school_calendar.py`, una sola lectura para calendario, ficha, agenda, solapes y .ics):

- Un festivo, un periodo no lectivo o uno de exámenes anula las clases del día: salen tachadas y no cuentan en la agenda ni en los solapes.
- Una clase «solo días A» sale atenuada en los días B, y al revés. **Con el día sin marcar se da por buena**, para no esconder una clase.
- Un cambio de horario («este miércoles se sigue el del lunes») mueve las clases de ese día.
- **Los festivos nacionales y de Cataluña se calculan** (fecha fija o Pascua), no se leen del BOE ni del DOGC: los traslados de los que caen en domingo y los locales se añaden a mano. Vienen activados, también para la agenda de la app de widgets, donde antes no se tenían en cuenta; se desactivan en «Configurar › Festivos».

Diferencias a propósito:

- «Importar…» y «Gestionar» abren el mismo diálogo, con todo lo que se puede configurar.
- Dos cosas a la misma hora van una al lado de la otra, no una encima de la otra.
- «+ Nueva actividad» en vez de «+ Nueva tarea»: también crea exámenes y entregas.
- Al importar, lo dudoso («Revisar») viene sin marcar y lo que ya está no se puede marcar.

Lo que falta:

- Leer el PDF de la ETSETB (días A/B por colores) y el horario de clases de un fichero: se ponen a mano.
- Atenea se importa de un .ics descargado; no hay sincronización.
- Anular o mover una sola clase suelta: se cambia o borra la serie entera, también las clases pasadas.
- «Recordármelo» y las horas de estudio.
- La fecha de entrega que diga el enunciado de una práctica no se anota sola en el calendario: pasa al checklist. Las tareas de proyecto con fecha, también las de preparar la sesión (UI-15), sí salen.
- Los exámenes, entregas y proyectos creados por otra vía se ven, pero desde aquí solo se abre su asignatura.

#### UI-14: comparación con la maqueta (2026-12-22)

Comparadas a ojo con `tools/ui_compara.py` la lista (`projects`) y la pestaña Circuitos (`projects/p1/circ`), a 1440×900 y 800×900 en claro. Las otras seis pestañas y los diálogos se han mirado en la app y contra el código de la maqueta, no con las dos capturas juntas. A 1440, 800 y 480 px se comprueba que nada se sale por los lados en la lista y en las siete pestañas, con textos largos, en claro, oscuro y alto contraste. Todo en Linux sin pantalla, no en Windows.

Qué une la pantalla:

- El proyecto de la asignatura (título, estado, hitos, peso, nota) y los proyectos de Circuitos y de Lógica digital que se elijan. No se copia nada: circuitos, versiones y adjuntos siguen en su laboratorio, y cada proyecto de laboratorio es de un solo proyecto.
- Tareas, checklist, miembros, icono, color, portada, pestañas visibles y archivos son nuevos (migración 038, solo añade tablas).
- Las tareas con fecha salen en el calendario y en las actividades de la asignatura, salvo si el proyecto está cancelado o archivado.
- «Hacer actual» guarda antes lo que no estuviera guardado y crea una versión nueva; no borra ninguna.
- «Exportar proyecto» crea un .zip. La exportación académica lleva también tareas, checklist y la lista de archivos, pero no su contenido: al importar en otro equipo avisa de los que faltan.

Diferencias a propósito:

- Colores: los 6 de las series del tema, para que se vean también en oscuro y en alto contraste, no los de la maqueta.
- La plantilla de entrega se edita desde Checklist y desde Ajustes (UI-17); es la misma.
- Tarjeta «De los laboratorios» en Circuitos, para elegir de dónde salen.
- «Adjuntar fichero…» en Adjuntos: en la maqueta solo se explica cómo se guardan.
- «Hacer actual» y borrar piden confirmación. El checklist se reordena también con las flechas.
- En la lista de actividades de la asignatura, un proyecto se abre («›») en vez de borrarse, porque borrarlo se llevaría sus tareas y archivos.

Lo que falta:

- «Exportar» no está en la ficha del circuito: se hace en «Informes y exportación» (UI-15).
- «Guardar en el proyecto» desde los laboratorios (NX-2). Los de Circuitos y Lógica digital se enlazan; los demás no guardan proyectos.
- Los circuitos se dibujan con el esquema automático del motor, que coloca peor que la maqueta (CI-14).
- La línea de cada versión dice qué cambió en los circuitos analógicos, no en los de Lógica digital; ahí se ve en «Qué cambia».
- Colores en la vista previa del código.
- Borrar un archivo lo quita del proyecto, pero su contenido sigue ocupando sitio en la carpeta de datos.

#### UI-15: comparación con la maqueta (2026-12-22)

Comparado a ojo con `tools/ui_compara.py reports reports` el informe, a 1440×900 en claro. Paso a paso, Netlist y materiales, los editores y «Preparar la sesión» se han mirado en la app (claro y oscuro, 1440, 800 y 480 px) y contra el código de la maqueta, no con las dos capturas juntas. A esos tres anchos se comprueba que nada se sale por los lados, con textos largos. Todo en Linux sin pantalla, no en Windows.

De dónde sale cada cosa:

- Secciones propias, diseño y textos de portada: se guardan con el proyecto (`project_reports`, migración 039) y van en la exportación académica. Los diseños propios se guardan en el equipo y se pasan a otro con el .json.
- El informe del motor se calcula al entrar, con el circuito guardado: componentes, netlist, método, pasos y resultados de la resolución en continua. Si el circuito no se resuelve en continua, salen solo esquema, componentes y netlist.
- Cuestiones abiertas, de las tareas y el checklist; Evidencias, de los archivos; la vista previa es el mismo dibujo que el PDF.
- Paso a paso y netlist: los del motor. Un modo que no se puede aplicar lo dice, con el motivo del motor.

Diferencias a propósito:

- «Guardar PDF» en vez de «Imprimir / PDF»: el PDF lo hace la app, no el navegador.
- Al cambiar de diseño con cambios sin guardar, avisa. Quitar una sección escrita pide confirmación.
- Modos de paso a paso: se añaden Conmutación y Laplace con s real, y los datos de cada modo (frecuencia, condiciones iniciales, terminales, estados) se escriben en la pantalla.
- El netlist no dice que su cabecera avise de que no está contrastado con el simulador: la cabecera del motor no lo lleva.
- Se pueden quitar filas y columnas de las tablas, y añadir una tabla a mano.
- Los huecos de foto y vídeo están en el informe, no en el banco de archivos.

Lo que falta:

- **El lector de enunciados no está validado.** Es una heurística traducida de la de la maqueta y solo se ha probado con enunciados inventados (dos PDF y dos textos). Los 3 enunciados reales con los que se ajustó la maqueta no están en el repositorio, así que sus números (52/52 preguntas, etc.) no valen para la app: hay que volver a medirlos aquí, y mejor con enunciados nuevos.
- El texto del motor sale en castellano aunque el informe esté en catalán; solo se traducen los títulos.
- El HTML no lleva cabecera, pie ni números de página: el índice enlaza a los apartados.
- El informe del motor solo cubre la resolución en continua, no fasores ni transitorio.
- Las fórmulas del texto van como texto normal; no hay ecuaciones maquetadas.
- «Buscar» un datasheet abre el navegador con una búsqueda; la app no descarga nada.
- MP4 necesita `ffmpeg` instalado; sin él, el botón se desactiva y lo dice.
- Los circuitos de Lógica digital van en el informe, pero no en paso a paso ni netlist.
- Las fuentes del PDF son las del equipo: en Linux, Times y Arial se sustituyen por equivalentes. Hay que mirarlo en Windows.

#### UI-16: comparación con la maqueta (2026-12-22)

Comparado a ojo con `tools/ui_compara.py errors errors` (1440×900 y 800×900, claro) y mirado en la app en oscuro, en alto contraste y a 480 px. A 1440, 1100, 800 y 480 px se comprueba que nada se sale por los lados, con textos largos. Todo en Linux sin pantalla, no en Windows.

De dónde sale cada cosa:

- Practicar: las respuestas corregidas de los exámenes de prueba, que ya se guardaban, también las anteriores a esta pantalla. La correcta es la clave del banco.
- Circuitos (un fallo por apartado) y Lógica digital: antes solo se guardaba el veredicto; desde la migración 040 se guarda también lo contestado, incluidos los ejercicios abiertos de un fichero. La correcta es la del motor, o la clave del ejercicio si es importado.
- Aeroespacial: los intentos que ya se guardaban. La correcta es la del motor.
- «Dónde te separaste»: en Circuitos, las notas y los errores típicos del corrector y las cuentas hasta ese apartado; en Lógica digital, la combinación o la restricción que falla. En Practicar y Aeroespacial solo si el número encaja con un fallo comprobable; si no, dice que no lo sabe.
- Tipo de error: se deshace el cambio (signo, prefijo, factor 2, ±1) y se pregunta al mismo corrector. Si encajan varios o ninguno, «Sin clasificar».
- Repaso: superado con 2 aciertos seguidos en días distintos; tras el primero vuelve a los 2 días (ambos se cambian en Ajustes), y si se falla, al día siguiente. Un acierto donde se falló cuenta igual. Uno de Lógica digital con pistas no cuenta.

Diferencias a propósito:

- Los aciertos tienen que ser en días distintos; en la maqueta valen dos seguidos.
- El que se acaba de acertar se queda a la vista hasta elegir otro; en la maqueta desaparece y no se lee el resultado.
- «Tapar la solución», para rehacer sin verla. «Volver a repasarlo» deshace «Ya lo entiendo».
- Una respuesta sin unidad, o que no se puede leer, no cuenta como intento.
- El botón de abrir lleva al laboratorio o a Sesiones, no al ejercicio concreto; en los de la Biblioteca sí abre el examen.

Lo que falta:

- De los exámenes de la Biblioteca (UI-5) solo llegan los apartados cuya solución oficial es un único número, escrita antes por el alumno. Los demás se puntúan a mano y no crean fallos.
- «Falta un término», «Modelo simplificado» y «Criterio mal aplicado»: ningún corrector los puede comprobar. Quedan «Sin clasificar».
- Los fallos de Circuitos y Lógica digital anteriores a la migración 040 no se enseñan, porque no consta la respuesta; se dice cuántos ejercicios son.
- Los circuitos digitales se rehacen en Lógica digital, guardando y abriendo el ejercicio. Las preguntas del banco que se contestan con un circuito, en Sesiones.
- Rehacer no cambia el Dominio ni el plan.
- Inicio avisa de los errores que tocan hoy (UI-2). La búsqueda (UI-18) encuentra cada fallo por su enunciado, tipo y concepto.
- La exportación académica no incluye el cuaderno; la copia de seguridad sí.

#### UI-5: carpetas de la Biblioteca (2026-12-26)

Pedido por el usuario; se aparta de la maqueta en la portada de la Biblioteca.

- **Hecho:** cada asignatura que se cursa es una carpeta (`AcFolderCard.qml`) con hasta cuatro miniaturas en abanico (`ui/qml_covers.py`): favoritos, luego apuntes, luego el resto. Se le sueltan archivos o carpetas: lo que se reconoce por el nombre se guarda al momento, lo dudoso abre la revisión y lo repetido no suma. Mantiene el color que tomó con sus primeros archivos (`state_store.folder_dyes`).
- **Límites:** la portada ya no da el recuento por tipo, solo el total; el color no se elige a mano; de archivos de más de 20 MB, o con la primera página casi en blanco, sale una portada con el nombre; «Toda la carrera» sigue con tarjetas.
- **Pruebas:** `tests/test_qml_folder_card.py` y `tests/test_qml_library.py`. **Sin probar:** arrastrar desde el Explorador de Windows y con PDF reales del usuario.

#### UI-5: comparación con la maqueta (2026-12-22)

Comparado a ojo con la maqueta a 1440×900 (portada, una asignatura, «Preparar examen» e importar) y mirado en la app a 800 y 480 px y en oscuro. A 1440, 1100, 800 y 480 px, en claro, oscuro y alto contraste, se comprueba que nada se sale por los lados, con textos largos. El visor no se ha comparado captura con captura. Todo en Linux sin pantalla, no en Windows.

De dónde sale cada cosa:

- Los archivos los importa el alumno: el repositorio no trae exámenes. Son los mismos recursos de la asignatura que ya había; los que se añadieron antes también salen.
- Asignatura, tipo, curso, cuatrimestre, tema y práctica se proponen a partir del nombre del archivo y del principio del texto, y se revisan antes de guardar. «Seguridad» dice si la asignatura y el tipo constan en el nombre. Es heurístico: solo se ha probado con nombres y textos inventados, no con una carpeta real de Atenea.
- «Emparejado»: una solución se enlaza a su examen si coinciden tipo, curso y cuatrimestre.
- Apartados: a mano o buscados en el PDF (el lector de enunciados de UI-15), y se enseñan antes de añadirlos. Probado con PDF inventados.
- «Corregir» usa el corrector F9 contra la solución oficial que escribe el alumno, con un margen del 1 % que se puede cambiar por apartado. Solo si esa solución es un único número. No interviene ningún motor de laboratorio ni se comprueba que la solución oficial sea correcta.
- «Mi nota», intentos y simulacro: los puntos los pone el alumno; se guardan los minutos y si miró la solución.
- «Preparar examen»: el próximo examen con fecha de Actividades, los exámenes de ese tipo, y en cuántos finales cae cada tema según los apartados puestos. Los de formato antiguo no cuentan.
- Buscar: nombres, apartados y texto de cada página. En los PDF escaneados no hay texto y no se encuentra nada.

Diferencias a propósito:

- «Mover» reúne categoría, asignatura, tema, curso, fuente y formato antiguo en un formulario.
- Sin «+ Nuevo»: no crea archivos vacíos; para escribir está Documentos.
- La barra lateral añade «Documentos», que en la maqueta va aparte.
- Un archivo quitado de la asignatura deja su contenido en la carpeta de datos, como ya pasaba con los recursos.
- Un examen con solución enlazada no se puede cambiar de asignatura hasta desenlazarla.

Lo que falta:

- «Anotar»: no se puede dibujar ni subrayar sobre el PDF; hay notas y erratas de texto.
- El botón de laboratorio de un apartado abre el laboratorio sin sus datos, y cada tipo de herramienta lleva a la portada del laboratorio, no a la suya.
- Los exámenes de la maqueta resueltos con el motor (SS-, DG-, CI-13): esta pantalla no los trae ni los valida. La regla 11 de `AGENTS.md` sigue igual que antes.
- «Repasar de otras asignaturas» enseña las asignaturas que son requisito, no los temas concretos.
- Leer los PDF escaneados (OCR).
- La exportación académica no incluye los datos de la Biblioteca (apartados, intentos, notas); la copia de seguridad sí.

#### UI-2: comparación con la maqueta

Comparado a ojo con la maqueta a 1440×900 y 800×900, y mirado en la app a 480 px, en oscuro, en alto contraste y sin ningún dato. A 1440, 1100, 800 y 480 px, en claro, oscuro y alto contraste, se comprueba que nada se sale por los lados, con textos largos. No se ha mirado en Windows.

De dónde sale cada cosa:

- «Continuar»: las dos últimas cosas abiertas entre asignaturas, archivos de la Biblioteca (con su página), proyectos, laboratorios y documentos propios. «Reciente»: las cuatro siguientes, y los resultados de Practicar con su puntuación.
- El mes es el mismo de Calendario, solo para mirar: pulsar un día lo abre allí. La leyenda enseña las asignaturas con algo ese mes.
- «Próximas»: hasta 2 cosas vencidas y lo pendiente que viene, hasta 7 filas, con los días sin clase de las dos semanas siguientes. Un examen que ya pasó no cuenta como pendiente.
- Las cifras de Herramientas se cuentan en el motor o en la base de datos; las de Análisis, Señales y Aeroespacial son textos fijos.

Diferencias a propósito:

- Aviso «N errores para repasar hoy», que en la maqueta no está. Sale solo si hay alguno.
- El resumen dice «actividades» y no «tareas», porque cuenta también los exámenes; y añade las vencidas.
- El nombre del saludo se pone aquí. Sin nombre, el saludo va sin él.
- «Actualizar» abre «Configurar el calendario» por los días A/B. No comprueba si la escuela ha cambiado algo.
- En ventana estrecha las tarjetas se apilan; en la maqueta el calendario se corta.
- El mes marca también «horario del jueves» en los días que siguen el de otro día; sale igual en Calendario.

Lo que falta:

- `home/import`: leer el calendario académico desde un enlace, un PDF o un .ics de la escuela y proponer los días. Se pone a mano (igual que en UI-3).
- «Continuar» dice y abre el circuito que se tenía; en los demás laboratorios lleva a la portada. El detalle no enseña valores (fc, fs…).
- Documentos aún no tiene pantalla QML: se llega a su ruta, que lo dice.
- «Último día lectivo» y «sin horario hasta el Q2» no salen en el mes.
- Lo abierto antes de este cambio: los proyectos solo cuentan desde ahora.

#### UI-6: comparación con la maqueta

Comparado a ojo con la maqueta a 1440×900, y mirado en la app a 800 y 480 px, en oscuro, en alto contraste y sin ningún dato. A 1440, 1100, 800 y 480 px, en claro y en oscuro con alto contraste, se comprueba que nada se sale por los lados, con textos largos. No se ha mirado en Windows.

De dónde sale cada cosa:

- Ejercicios: los apartados de los exámenes de la Biblioteca, las preguntas de los bancos que llevan un tema o un concepto de la asignatura, y los que genera el motor (16 plantillas de circuitos y 2 de lógica digital).
- Corrige el mismo corrector que ya había para cada uno, y los fallos van al Cuaderno de errores. Los apartados sin un número como solución oficial y las preguntas de desarrollo los corriges tú.
- Estado: cuenta el último intento. Acertar el mismo día en que se miró la solución no cuenta. «¿Cómo te ha ido?» hace que vuelva a salir en 1, 4 o 14 días (se cambian en Ajustes).
- Conceptos de un tema: los de la guía docente (su descripción, partida por «·», punto y coma o líneas) y los que ya lleven los ejercicios.
- Exámenes: los simulacros de la Biblioteca y los generados. Los generados cogen uno de cada tema por vuelta, primero los no acertados, y reparten 10 puntos a partes iguales. Lo que no se corrige solo lo puntúas tú.
- Dominio: media de Beta(1 + aciertos, 1 + fallos); un ejercicio cuenta 1 y cada tema de un simulacro, 2. El intervalo es una aproximación normal del 90 %, no los cuantiles exactos. «Tú dices» es la valoración de la ficha.
- Plan: entregas y exámenes de los próximos días, fallos que tocan, temas flojos (al menos 4 pruebas y media menor del 50 %) y repasos. Una tarea cuya causa desaparece se da por hecha.

Estas reglas y sus números son de esta app, no de un modelo publicado ni validado con alumnos.

Diferencias a propósito:

- «Solo lo que entra en el examen final» se llama «Solo temas que han caído en…»: se deduce de los exámenes anteriores de ese tipo, no de la guía.
- Los minutos de cada ejercicio son los del banco, y si no los trae, una estimación fija por tipo. Los de entregas y estudio también son fijos.
- El círculo de un concepto distingue «sin hacer» de «sin ejercicios».
- Los simulacros generados también se pueden revisar y quitar.
- «+ Añadir» de Dominio lleva a Ejercicios con ese concepto elegido, donde se genera uno.
- En ventana estrecha las tablas se apilan.

Lo que falta:

- Generar ejercicios de otras materias (señales, cálculo, física…): el motor solo sabe de circuitos y lógica digital. En digital, los que se entregan como circuito no salen.
- Las preguntas de banco que se contestan dibujando un circuito y los ejercicios de Aeroespacial no están en la lista.
- Las preguntas de banco sin tema ni concepto de ninguna asignatura no salen en ninguna.
- «Abrir» el laboratorio lo abre sin los datos del ejercicio: los generadores de circuitos no adjuntan el circuito.
- Un simulacro generado a medias se recupera al volver a abrir la app, con el reloj corriendo, si sus ejercicios siguen estando. Los hechos con un examen de la Biblioteca, no.
- Las sesiones antiguas de varias preguntas y el modelo de dominio F10 de la app de widgets siguen aparte: no salen en el historial ni en Dominio. Los ejercicios de circuitos y digital hechos aquí no actualizan F10.
- Al abandonar un simulacro ya corregido no se guarda la nota, pero sus respuestas siguen contando en cada ejercicio.
- La exportación académica no incluye estos datos; la copia de seguridad sí.

#### UI-17: comparación con la maqueta

Comparado a ojo con `tools/ui_compara.py settings settings` (1440×900 y 800×900, claro) y mirado en la app a 480 px, en oscuro, en alto contraste y en compacto. A 1440 se comprueban cinco medidas de la maqueta (±3 px). A 1440, 1100, 800 y 480 px, en claro, en oscuro y en alto contraste, se comprueba que nada se sale por los lados, con textos largos. Todo en Linux sin pantalla, no en Windows.

Qué cambia cada ajuste:

- Tema, alto contraste, colores de las series, densidad y animaciones: al momento, en las pantallas QML. Se guardan en este equipo. Compacta reduce el margen de las tarjetas y de las filas de Inicio, Asignaturas, Biblioteca, Practicar, Cuaderno de errores y Proyectos; Calendario, Informes y Aeroespacial solo cambian en las tarjetas comunes. Los colores de las series solo se ven en las gráficas que los usan.
- Perfil: autor, grupo, curso, grado y escuela del informe que aún no se ha guardado; tú y tus compañeros, como integrantes de un proyecto nuevo. Lo que ya existe no cambia.
- Informes: con qué diseño, idioma, portada, índice y fecha empieza uno nuevo. Elegir un diseño pone su idioma.
- Proyectos: la plantilla de entrega (la misma que se edita en Checklist), tablero o lista, y el tamaño y los tipos que acepta el banco de archivos. Los archivos que ya estaban se quedan.
- Repaso: la regla del cuaderno de errores y los días de Practicar. Como las fechas salen siempre del historial, cambiar la regla mueve también lo que estaba a medias. Los números de fábrica no están validados con alumnos.
- Búsqueda: si recuerda lo último abierto desde ella y si encuentra proyectos, circuitos y archivos de proyecto (UI-18).
- Copia de seguridad: la que ya sabía hacer el motor, base de datos y archivos en un .zip que se comprueba al terminar. «Recuperar…» la comprueba, dice qué trae y hace el cambio al volver a abrir la app; lo que había queda en `antes-de-recuperar-<fecha>`, dentro de la carpeta de datos, y se puede volver (`application/restore.py`). Una copia de una versión más nueva se rechaza. No está en la maqueta.
- Espacio en disco: busca y borra los contenidos que ya no usa nada (`application/disk_space.py`). No está en la maqueta.
- Componentes: se buscan al entrar, una vez por sesión.

Diferencias a propósito:

- «Restablecer» no toca el perfil; en la maqueta lo borra.
- «Días hasta repetir un ejercicio» y el idioma de «Lógica digital» no están en la maqueta.
- `pdflatex` no sale en Componentes porque la app no lo usa; salen Tesseract y Stirling PDF, que sí.
- Los atajos son los que hay, con Atrás y Adelante.
- Los colores de las series son los de la app.
- Los tipos desconocidos (un .zip) se aceptan siempre, como en la maqueta, y se dice.

Lo que falta:

- Recuperar una copia desde la pantalla: el motor sabe hacerlo en una carpeta vacía (`BackupService.restore_zip`), pero luego hay que decirle a la app que use esa carpeta. La copia no lleva la apariencia; «Exportar ajustes», sí.
- Al importar asignaturas valen las reglas de `application/academic_io.py`: una asignatura cuyo cuatrimestre no exista aquí no entra, y se dice.
- Hay pocas animaciones que quitar: el color de los botones, los interruptores y la aparición de los diálogos de la app de widgets.
- La app todavía arranca con las pantallas de widgets, que conservan su propia pestaña de Ajustes.

#### UI-18: comparación con la maqueta

Comparado a ojo con `tools/ui_compara.py home home --buscar filtro` (1440×900 y 800×900, claro) y mirado en la app en oscuro y a 480 px en alto contraste. A 1440 se comprueban la caja de la maqueta (±3 px) y el alto que su regla da a las filas; a 1440, 800 y 480 px, en claro, oscuro y alto contraste, que nada se sale. Todo en Linux sin pantalla, no en Windows.

Qué encuentra, leído al abrirla: secciones (las de una asignatura o un proyecto, solo si hay uno abierto), asignaturas, exámenes y archivos de la Biblioteca, proyectos con sus tareas, circuitos y archivos, fallos del cuaderno, actividades e hitos, profesores y enlaces, y las calculadoras registradas en el motor. Con dos letras o más, también dentro de los documentos, con la página. Tienen que estar todas las palabras; no cuentan acentos ni mayúsculas. Van primero las que empiezan por lo escrito, con 6 por grupo (8 calculadoras).

Diferencias a propósito:

- Las filas son más altas y sin mayúscula en cada palabra. En la maqueta, `.nxpr` se define dos veces y las etiquetas de prioridad de Proyectos pisan estas filas; aquí se sigue la regla de la búsqueda.
- Se añaden los grupos «Calendario» y «Profesores y enlaces», que la búsqueda de la app ya encontraba.
- Una asignatura abre siempre su ficha; en la maqueta, casi todas llevan a la Biblioteca.
- Las tareas y archivos de un proyecto y las secciones tienen que coincidir por sí mismas: el nombre del proyecto solo no las saca.
- «Importar el calendario académico» abre la configuración del Calendario. Se añade importar de Atenea.
- Lo que se borra desaparece de los recientes. Se guardan 6 y se enseñan 5.

Lo que falta:

- Las secciones de Medida, Alta frecuencia y Energía, que son una sola página. Las de los demás laboratorios sí se encuentran.
- Un circuito abre la pestaña Circuitos de su proyecto. Los circuitos sin proyecto no salen.
- Dentro de los documentos se busca la frase tal cual para dar la página; los PDF escaneados no llevan texto. Los documentos que no son de ninguna asignatura y las notas personales no salen: no tienen pantalla en QML.
- Con otro diálogo abierto, Ctrl+K no hace nada.
- No se ha medido con una biblioteca grande. Con los datos de ejemplo tarda unos 0,1 s en abrir y 0,05 s por letra.
- La app de widgets conserva su paleta de antes.

#### UI-12: comparación con la maqueta

Pantallas «Resolver» (aquí), «Simular y medir», «Transformar» y «Laboratorio virtual» (más abajo). Las de Electrónica y «Calculadoras» están también en QML, más abajo.

Comparado a ojo con `tools/ui_compara.py engineering/circuits circuits` (1440×900 y 800×900, claro) y mirado en la app en oscuro y a 1100 y 480 px (este en alto contraste). A 1440, 1100, 800 y 480 px se comprueba que nada se sale con tres circuitos y las tres pestañas. Todo en Linux sin pantalla, no en Windows.

El motor lo calcula todo: respuestas, pasos, comprobaciones, valores de cada punto y curvas. Los once circuitos típicos son plantillas (netlist y posiciones de la maqueta), sin ningún resultado guardado; sus pedidos por defecto se resuelven todos en `tests/test_circuit_desk.py`.

| Qué | Dónde | Pruebas |
|---|---|---|
| Dibujo editable y netlist que sale de él | `application/circuit_sketch.py`, `circuit_values.py` | `tests/test_circuit_sketch.py` |
| Dibujo automático de una netlist (CI-14) | `application/circuit_autolayout.py` | Que las conexiones dibujadas son las de la netlist, en 18 circuitos con nombre. Si no caben cables, usa nombres de nodo. Que quede bonito solo se ha mirado |
| Trazos (pantalla y SVG), IEC o ANSI | `application/circuit_scene.py` | `tests/test_circuit_sketch.py` |
| Respuestas, comparar métodos, tolerancias, comprobar al estudiante | `application/circuit_desk.py` | `tests/test_circuit_desk.py`, con valores hechos a mano |
| Guardar, abrir, traer y exportar | `application/circuit_files.py`; adjunto «dibujo» del proyecto, sin migración | `tests/test_circuit_desk.py`, `tests/test_circuits_ci15_adjuntos.py` |
| CI-2 a CI-11 | `domain/circuits/circuits/` | `tests/test_circuits_consultas_resolver.py` |

Más allá de la maqueta:

- **Para estudiar:** «Primero lo intento yo» tapa las respuestas; el resultado propio se comprueba al 1 % y, si falla, da la pista (signo, prefijo, valor eficaz, ½) sin decir el valor y queda apuntado en el Cuaderno de errores, desde donde se rehace o se vuelve a abrir el circuito; pasos de uno en uno; el mismo pedido por todos los métodos aplicables, y por qué no los otros.
- **Para trabajar:** tabla de valores con balance de potencias; tolerancias con sensibilidad y peor caso; Bode con la frecuencia de corte y x(t) con τ; PNP, MOSFET, fuentes controladas e interruptores que cambian en t = 0; parámetros del modelo; deshacer, mover, girar, invertir y duplicar; zoom; exportar SPICE, CircuiTikZ, SVG, materiales y tabla.
- Lo que se tenía a medias sigue ahí al volver a abrir la app. En Proyectos, cada circuito tiene «Abrir en Resolver» y «Transformar».
- `V(nodo)@1kHz`, `I(…)@1kHz`, H, Bode y corte también con diodos y transistores, en pequeña señal alrededor del punto de trabajo. `Zin` y `Zout` entre dos nodos cualesquiera.

Diferencias a propósito:

- «Ver tensiones» va debajo del dibujo. La rejilla se ve solo al dibujar.
- «Con letras» vale para V, I y H; no para potencias, Thévenin ni respuestas a una frecuencia.
- El operacional es ideal (`O1`); con ganancia escrita pasa a ser una fuente `E` de SPICE. La maqueta usa siempre 10⁶.

Lo que falta:

- Subir una foto (CI-15).
- Al traer un fichero de LTspice, KiCad o Falstad se conservan las conexiones, no las posiciones. El paso a esta pantalla está probado con un fichero de SPICE, uno de LTspice, uno de Falstad y uno de KiCad.
- Los circuitos con transistores y diodos no llevan ecuaciones paso a paso: se dan el método, el modelo en el punto Q y el resultado.
- El peor caso de tolerancias mira todas las combinaciones de extremos con hasta seis piezas, y dos con más; avisa si con una pieza sola la respuesta da la vuelta. No es una demostración: entre medias, moviendo varias a la vez, no se mira.
- El circuito guardado cambia nombres como `RB1` por otros (`R9200`), porque el formato pide letra y número. En Resolver se recuperan siempre los originales; en «Qué cambia» y en otras pantallas se ven los cambiados.
- Los cables no se pueden arrastrar sueltos: se borran y se ponen otra vez.
- No se ha medido con circuitos grandes.

##### Circuitos contados con palabras

`application/circuit_told.py` (`tests/test_circuit_told.py`) lee en «Desde el enunciado» redes serie-paralelo con una fuente, sin escribir conexiones. No lee: figuras, dos
fuentes, «y todo en serie con una de 4 Ω», dos parejas de grupos, la corriente de una rama para hallar la fuente, bombillas dadas por su potencia, transistores, ni condensadores en serie en continua. Sin exámenes oficiales.

##### Simular y medir

Mide el circuito que esté abierto en «Resolver»; no guarda otro. Comparado a ojo con `tools/ui_compara.py engineering/analysis circuits/sim` (solo se abre en Punto de trabajo; los otros cinco análisis se han mirado en la app a 1440, y algunos a 1100 en oscuro, 800 y 480 en alto contraste). Que nada se sale de la página se comprueba a 1440, 1100, 800 y 480 px con los seis análisis de un circuito (`tests/test_qml_sim.py`). Todo en Linux sin pantalla, no en Windows.

| Qué | Dónde | Pruebas |
|---|---|---|
| Preparar el circuito: sondas, señales, amperímetros | `application/circuit_rig.py` | `tests/test_circuit_simulate.py` |
| Los seis análisis, medidas, «¿qué valor necesito?» y CSV | `application/circuit_simulate.py` | `tests/test_circuit_simulate.py`, contra valores hechos a mano (RC, divisor, interruptor con condición inicial, distorsión de onda cuadrada y triangular, reparto de tolerancias) |
| Puente y pantalla | `ui/qml_sim.py`, `ui/qml/Sim*.qml`, `ui/qml/Schematic.qml` (el dibujo, compartido con Resolver) | `tests/test_qml_sim.py` |

Más allá de la maqueta:

- **Sondas de corriente** en cualquier pieza, y generador de señales por fuente (continua, senoidal, cuadrada, triangular o la escrita en la netlist) sin cambiar el circuito de Resolver.
- **Osciloscopio:** empezar en reposo, en el punto de trabajo o en régimen permanente; cursores A y B; pico a pico, eficaz, frecuencia, subida, sobreimpulso; armónicos y THD; X-Y.
- **Op-amps de verdad en el transitorio** (`application/circuit_opamp_swing.py`, `tests/test_circuit_opamp_swing.py`): topes, velocidad máxima, ancho de banda y offset. Entra solo si con el ideal no hay solución (Schmitt, astable, Wien, comparador). Contrastado con el mismo macromodelo en ngspice 42 y con cuentas a mano; no con un integrado medido.
- **Bode** de tensiones y corrientes (estas, partidas por la tensión de entrada) con fase, cortes a −3 dB, ancho de banda y Q; se elige el nodo de entrada.
- **Monte Carlo** de una tensión o de una frecuencia de corte: tolerancia por tipo de pieza, reparto uniforme o normal, cuántos cumplen unos límites, peor caso y qué pieza manda.
- **Paramétrico** de una pieza o de la temperatura, y «¿qué valor necesito?», que propone el valor E24 y E96 más cercano con su resultado y lo pone en el circuito.
- Medidas del laboratorio (CSV) encima de la curva simulada, y exportar cada análisis a CSV.

Del motor (`domain/circuits/circuits/`), arreglado al conectarlo; **vale también para la app de widgets**:

- El barrido en continua y el Monte Carlo rehusaban un circuito con condensadores o bobinas.
- La alterna exacta con varias fuentes las dejaba todas encendidas en vez de solo la pedida.
- `SIN(…)`, `PULSE(…)` y las demás formas de SPICE no llegaban al transitorio (`ondas_spice.py`).
- Una fuente de corriente con el «+» a masa paraba la comprobación del Bode rápido.
- El transitorio puede dar varias sondas a la vez y comprobarlas respecto al pico de la curva (`tolerancia="pico"`); la de siempre exige lo mismo en los pasos por cero y rehusaba senoidales buenas.
- Los modos naturales del circuito (`modos_naturales.py`) fijan cuánto dura el transitorio.

Qué comprueba cada análisis se dice debajo: el punto lineal y sus extremos por otro método; el Bode, en una frecuencia; el transitorio, repitiéndolo con la mitad de paso (10⁻³ del pico). No prueban lo que no miran.

Lo que falta:

- El ruido no se enseña (el motor no lo hace con transistores).
- El op-amp de verdad del transitorio no tiene corriente de entrada, límite de corriente de salida ni salida lenta de saturación. En régimen permanente solo se ha probado en tres circuitos.
- El peor caso de Monte Carlo prueba esquinas de la tolerancia. Si alguna muestra lo pasa, se avisa; si ninguna lo pasa, no demuestra que sea el peor.
- La temperatura cambia las resistencias solo en el paramétrico, con unos ppm/°C comunes o `TC=` en la netlist; en los demás análisis y en Resolver, `TC=` no hace nada.
- Un RLC con polos muy separados tarda unos 7 s en el transitorio. No se ha medido con circuitos grandes.
- Encadenar análisis en cola, reanudarlos y su informe siguen solo en la app de widgets (`ui/simulation.py`).

##### Transformar

Redibuja paso a paso el circuito que esté abierto en «Resolver»; no guarda otro. Se ha mirado en la app a 1440 px con nueve combinaciones de circuito y modo, y una a 480 en alto contraste. Que nada se sale de la página se comprueba a 1440, 800 y 480 px en cuatro modos (`tests/test_qml_transform.py`). Todo en Linux sin pantalla, no en Windows.

| Qué | Dónde | Pruebas |
|---|---|---|
| Los nueve modos: pasos, textos con los nombres del dibujo, preguntas y resultado | `application/circuit_transform.py`, sobre `domain/circuits/circuits/dibujo.py` | `tests/test_circuit_transform.py`: todos los modos que se ofrecen en los circuitos típicos, y valores hechos a mano (RC, divisor con carga, interruptor, bobina, dos diodos) |
| Las transformaciones nuevas del motor (CI-16 a CI-20) | `dibujo.py`, `ac/twoport.py` | `tests/test_circuits_transformaciones_nuevas.py` |
| Puente y pantalla | `ui/qml_transform.py`, `ui/qml/Turn*.qml` | `tests/test_qml_transform.py` |

Solo se ofrecen los modos que tienen sentido para el circuito: sin transistores no sale «Pequeña señal».

Más allá de la maqueta:

- **Cualquier circuito**, no solo los de ejemplo, y al final el circuito que queda, redibujado, que se abre en Resolver.
- **Media banda:** ganancia, impedancia de entrada y de salida; modelo híbrido-π o en T; tensión de Early; condensadores pequeños que quedan abiertos; juntar resistencias. La ganancia se compara con la del circuito completo con condensadores y bobinas enormes.
- **t = 0⁺:** parte del circuito anterior al interruptor o de los valores que se escriban, con derivadas, constante de tiempo y valor final.
- **Fasores:** impedancia de cada pieza y diagrama fasorial. **Laplace:** con condiciones iniciales y H(s) con letras y con números.
- **Thévenin y Norton:** en continua y a una frecuencia, máxima potencia y comprobación con una carga.
- **Dos puertos:** las familias de parámetros que da el motor, con qué significa que una no exista.
- **Diodos por tramos:** se elige lo que se supone de cada diodo y se ve si se cumple; o lo busca. Al lado, el modelo exponencial.
- «Preguntarme antes de cada cambio» no enseña nada hasta contestar y lleva la cuenta. Reproducir, y guardar un paso o todos en SVG.

Del motor, arreglado al conectarlo; **vale también para la app de widgets**:

- Una **fuente de corriente con valor de alterna** (`I1 0 a AC 2m`) salía a 180° en Resolver y en pequeña señal.
- Con diodos o transistores, `Zin` de un nodo que no fuera la entrada daba la impedancia que ve la fuente (en el emisor, 1,7 kΩ en vez de unos pocos ohmios), y se ignoraba el segundo nodo. Ahora se mide en el par pedido (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`).
- La continua de dos partes que solo comparten la masa fallaba («rama colgada de los terminales»): ahora la resuelve por MNA.
- Una netlist cuya primera línea era un componente con nombre como `Gm_Q1` perdía esa línea: se tomaba por el título.
- Un MOSFET con resistencia de puerta fallaba en pequeña señal: la puerta se ponía a masa.
- Las familias y, g y ABCD de redes que no admiten una fuente de corriente en un puerto se calculan alimentando con tensión.

Lo que falta:

- Diodos por tramos: usa el valor de continua de las fuentes; no recorre una senoidal tramo a tramo.
- En fasores y Laplace no se redibuja el circuito final: las impedancias salen sobre el dibujo de partida.
- Las resistencias juntadas solo se ven en el circuito final, no pieza a pieza.
- El modelo en T no se compara con ninguna solución oficial. Ninguno de los modos se ha pasado aquí por exámenes nuevos.
- No se ha medido con circuitos grandes.

##### Laboratorio virtual

El circuito abierto en «Resolver», montado con piezas y aparatos reales: se mide y al lado se ve lo que sale en el papel. No cambia el circuito de Resolver. Se ha mirado en la app a 1440, 1000 y 480 px con cuatro circuitos; que nada se sale de la página se comprueba a 1440, 800 y 480 px (`tests/test_qml_lab.py`). Todo en Linux sin pantalla, no en Windows.

| Qué | Dónde | Pruebas |
|---|---|---|
| Montaje: piezas dentro de su tolerancia, 50 Ω del generador, averías, lo que da cada fuente y resistencias que se queman | `application/circuit_breadboard.py` | `tests/test_circuit_breadboard.py`: cada avería de una resistencia en un divisor, contra la fórmula |
| Multímetro y osciloscopio | `application/circuit_instruments.py`, sobre `domain/circuits/lab/realismo.py` y `multimetro_pasivo.py` | `tests/test_circuit_instruments.py`: contra la cuenta a mano (carga de 10 MΩ, shunt, eficaz de seno y cuadrada, RC en su frecuencia de corte, carga de un RC, carga de la sonda) |
| Registro, sesión y tabla | `application/circuit_notebook.py` | `tests/test_circuit_notebook.py` |
| Puente y pantalla | `ui/qml_lab.py`, `ui/qml/Lab*.qml` | `tests/test_qml_lab.py` |

Más allá de la maqueta:

- **Multímetro** con tensión y corriente en continua y alterna, resistencia, continuidad, diodo y capacidad; en el circuito o con la pieza suelta. Marca cuatro cifras y su precisión. Las puntas se llevan pulsando en el esquema.
- **«¿De dónde sale la diferencia?»** añade una causa cada vez (generador, aparato, piezas, avería) y vuelve a resolver con el motor.
- **Osciloscopio** con tiempo y voltios por división, posición, acoplo, disparo, sonda ×1 y ×10, CH1 ± CH2, desfase, cursores que se arrastran y medidas. En continua con condensadores o bobinas enseña el arranque.
- **Averías:** una escondida que se nota midiendo, para encontrarla, o una puesta a propósito. Si otra avería daría las mismas tensiones, lo dice.
- **Registro** con lo que salió en el laboratorio de verdad, comparado con el papel. Se guarda solo, en un fichero de sesión o como tabla. Al abrir una sesión se repiten las medidas y se dice cuál no sale igual.

Del motor, arreglado al conectarlo; **vale también para la app de widgets**:

- El punto de trabajo con diodos o transistores admite fuentes controladas E, G y H (`tests/test_circuit_op_controladas.py`). Antes solo F.
- Una netlist de una sola línea (`R1 a 0 1k`) se lee; antes se tomaba por el título.
- El régimen permanente de un amplificador arranca desde el punto de trabajo: el emisor común de ejemplo pasó de unos 3,4 s a unos 1,2 s en esta máquina.

Lo que falta:

- La precisión es la típica de un polímetro de mano, no la de un modelo concreto. La ganancia, el ancho de banda y los 8 bits de un osciloscopio real no se simulan, ni el ruido.
- La tolerancia solo se aplica a R, C y L; diodos y transistores salen con su modelo exacto. Las averías solo tocan R, C, L y diodos.
- Dos señales sin periodo común no se pueden ver.
- La comparación con ngspice y la explicación del laboratorio anterior siguen solo en la app de widgets. De una sesión de ese laboratorio se trae el circuito, no sus ejecuciones.
- La sesión se guarda en un fichero, no en un proyecto.
- No se ha medido con circuitos grandes.

##### Dispositivos

Arriba, un banco de curvas con su punto de trabajo; abajo, las 90 calculadoras de semiconductores, diodos y transistores del motor. Se ha mirado en la app a 1440 y 800 px, en claro y en oscuro; que nada se sale de la página se comprueba a 1440, 1024, 800 y 640 px con tres curvas y cuatro calculadoras (`tests/test_qml_devices.py`). Todo en Linux sin pantalla, no en Windows.

| Qué | Dónde | Pruebas |
|---|---|---|
| Curvas, recta de carga y punto Q de BJT, diodo, MOSFET y JFET; bandas de la unión PN | `application/device_curves.py` | `tests/test_device_curves.py`: contra cuentas aparte (Thévenin, bisección, segundo grado) y contra el simulador del motor con el mismo circuito, en siete casos |
| Calculadoras de una pantalla: datos con unidad, ejecución y resultados rotulados | `application/circuit_tools.py`, `circuit_tool_devices.py`, `circuit_tool_words.py` | `tests/test_circuit_tools.py`: el ejemplo de cada una sale y el motor lo da por comprobado; un dato mal escrito da error o se dice que no se usa |
| Puentes y pantalla | `ui/qml_devices.py`, `ui/qml/Device*.qml`, `ui/qml/Tool*.qml` | `tests/test_qml_devices.py` |

Más allá de la maqueta:

- **JFET** con autopolarización, **resistencia de fuente** en el MOSFET, **recta de señal** con la carga acoplada, **hipérbola de potencia máxima** y la excursión de salida sin recortar.
- **«Abrir en Resolver»** lleva el mismo circuito a la mesa, donde se resuelve con pasos y se simula.
- Cada calculadora dice su fórmula, los pasos, las hipótesis, hasta dónde vale y cómo se ha comprobado; las tablas de números se dibujan y todo se copia como texto. Se encuentran también desde la búsqueda (Ctrl+K).
- Si un dato escrito no se usa con los demás, lo dice.

Del motor, arreglado al conectarlo; **vale también para la app de widgets**:

- Unidades: cada dato admite solo las de su magnitud. Antes una concentración en `cm^2/s` se calculaba sin avisar.
- El zener regulaba mal con R_z y daba mal la regulación de carga; el exceso de portadores podía no terminar.
- **MOSFET con R_S y JFET en tríodo** se resolvían como si estuvieran en saturación. La comprobación del JFET tenía un margen que lo aceptaba todo.
- Bandas con tensión aplicada: los pseudoniveles de Fermi salían con el signo cambiado.
- n_i sigue a la temperatura en la unión PN, la I_S del diodo, el umbral del MOS y la ruptura; antes se quedaba en la de 300 K.
- g_m del MOSFET a partir de K en la linealización.

Lo que falta:

- El BJT del banco supone V_BE = 0,7 V y no tiene efecto Early; al abrirlo en Resolver el punto cambia algo (hasta un 5 % en V_CE en los dos casos probados). El MOSFET, sin modulación del canal ni efecto cuerpo.
- Solo NPN y canal n. No se puede llevar aquí un transistor de un circuito de Resolver.
- La unión del diagrama de bandas es abrupta y de silicio.
- Los ejemplos prueban un caso por calculadora, no todas sus modalidades. No se han validado contra exámenes resueltos en esta entrega.

##### Analógico y filtros

Arriba, un diseñador de filtros; abajo, las 48 calculadoras analógicas del motor (op-amp, etapas, filtros, osciladores y PLL, A/D y D/A, referencias, reguladores y ruido). Se ha mirado en la app a 1440 y 800 px, en claro y en oscuro; que nada se sale se comprueba a 1440, 1024, 800 y 640 px con el filtro del ejemplo y cuatro calculadoras. En Linux sin pantalla, no en Windows.

| Qué | Dónde | Pruebas |
|---|---|---|
| Respuesta del filtro montado, bandas, cortes, escalón y tirada de unidades | `domain/circuits/circuits/filtros_respuesta.py` | `tests/test_filter_design.py`: orden contra SciPy en cuatro aproximaciones y cuatro respuestas, y curva contra SciPy en Chebyshev I; op-amp real contra la resolución punto a punto; tirada contra el Monte Carlo del motor con la misma semilla |
| Diseñador: lo pedido, piezas, si cumple, comparación y netlist | `application/filter_design.py` | la misma: la netlist, leída de nuevo y resuelta, da la respuesta del diseño en ocho casos |
| Las 48 calculadoras | `application/circuit_tool_analog.py`, `circuit_tool_adapters.py` | `tests/test_circuit_tools.py`: el ejemplo de cada una y otro por cada opción de cada selector, también en Dispositivos |
| Puente y pantalla | `ui/qml_filters.py`, `ui/qml/Analog.qml`, `ui/qml/FilterBench.qml` | `tests/test_qml_filters.py` |

Más allá de la maqueta, que solo tiene paso bajo Butterworth y Chebyshev con el orden puesto a mano:

- **Se pide la plantilla** (hasta dónde pasa, desde dónde rechaza y cuántos dB) y sale el menor orden que cumple; también se puede fijar. Paso bajo, alto, banda, rechazo y paso todo; Butterworth, Chebyshev I y II, elíptico y Bessel.
- **¿Cumple?** Se mide el diseño, con valores comerciales (E6 a E192), con un op-amp de GBW finito y con las dos cosas a la vez.
- **Reserva**: se diseña algo más exigente que lo pedido para que las piezas no lo saquen de ahí. Sin ella, el ejemplo fallaba por 0,02 dB con el op-amp real.
- **200 unidades con tolerancias**: cuántas cumplen y entre qué curvas caen. **Comparar** las cinco aproximaciones con lo mismo pedido.
- Módulo, banda de paso ampliada, fase, retardo de grupo, escalón y polos; sensibilidades por pieza, GBW que hace falta, y «Abrir en Resolver» con el circuito entero.
- Al elegir otra opción en una calculadora, el ejemplo cambia con ella.

Del motor, arreglado al conectarlo; **vale también para la app de widgets**: el slew rate se lee como en las hojas de datos (`0.5 V/us`), el ruido también (`4 nV/√Hz`), y el PLL dice el detector elegido en sus hipótesis.

Lo que falta:

- Las bandas se miden en 40 puntos por banda y en sus bordes: un pico más estrecho que eso no se vería. No hay cota formal.
- El op-amp real solo tiene GBW y ganancia de 10⁵; ni slew rate, ni ruido, ni resistencia de salida.
- Al llevar el filtro a Resolver, los op-amp son ideales.
- Bessel, hasta orden 10. No se elige la topología de cada etapa: la pone el motor.
- Los ejemplos de las calculadoras prueban un caso por opción. No se han validado contra exámenes resueltos en esta entrega.

##### Control

| Qué | Dónde | Pruebas |
|---|---|---|
| El lazo: estabilidad, márgenes, respuestas, errores y ajuste | `domain/circuits/control/loop_study.py` (sobre el paquete `control`), `ratio.py` | `tests/test_control_loop.py`: Bode de 9 plantas y escalón de las tres salidas, con y sin sensor, contra SciPy; intervalo de ganancia contra las raíces de NumPy; márgenes contra `solve_estabilidad` en 4 lazos; segundo orden contra las fórmulas de libro; lo ajustado tiene el margen pedido |
| Lugar de las raíces para dibujar | `domain/circuits/control/locus_track.py` | la misma: 6 lazos, incluidos polos dobles y triples, contra `sample_locus` |
| El lazo muestreado | `domain/circuits/control/digital_loop.py` | la misma: Tustin, polos y respuesta contra SciPy con tres periodos, con y sin sensor |
| Función escrita y lo que se enseña | `application/ratio_input.py`, `application/control_loop.py` | la misma: expresiones contra Python y 19 que se rechazan |
| Puente y pantalla | `ui/qml_control.py`, `ui/qml/Control.qml`, `LoopBench.qml`, `LoopTables.qml` | `tests/test_qml_control.py` |

Más allá de la maqueta, que analiza un lazo dado por K, polos y ceros:

- **La planta también se escribe** (`10(s+2)/(s(s²+3s+9))`), con polos complejos, sensor H(s) y signo.
- **Controlador**: P, PI, PID con filtro, adelanto, atraso o uno propio. A mano, por margen de fase o por Ziegler-Nichols, con los pasos. «Pasar a mano y retocar».
- Bode, Nyquist, Nichols, lugar de las raíces, escalón, **perturbación** y **mando** (lo que se le pide al actuador).
- Margen de retardo, pico de sensibilidad, ancho de banda, errores ante escalón, rampa y parábola, tabla de Routh e intervalo de ganancias estables, también cuando bajar la ganancia desestabiliza.
- **En un micro**: con T_s, la ecuación en diferencias para programar y si el lazo muestreado aguanta.
- Avisos: polo tapado por un cero, varios cruces, lazo que casi no se amortigua, muestreo lento. Routh, Nyquist, Bode y el valor final se comprueban entre sí.

Del motor, arreglado al conectarlo; **vale también para la app de widgets**: Routh daba por **estable** un polinomio con una raíz en el origen (`s² + s`); ahora dice que está en el límite.

Lo que falta:

- **Variables de estado** (2026-12-25): apartado propio (`StateBench.qml`), con una entrada, una salida y hasta 6 estados: controlabilidad, observabilidad, polos que no se mueven o no se ven, colocación de polos (también complejos), acción integral, LQR con Q diagonal, observador y respuesta. No hace sistemas discretos ni con varias entradas o salidas, ni filtro de Kalman. Comprobado con sistemas generados y numpy; **no hay exámenes oficiales resueltos** (regla 11 pendiente).
- **Kalman, identificación, no lineales y diseño digital directo**: están en la página de Control de los widgets, no aquí.
- El lazo no admite un retardo puro; solo se da cuánto aguanta.
- No se trae H(s) desde Resolver, ni se dibujan asíntotas y puntos de ruptura del lugar.
- El mando no se satura y no cuenta el tiempo de cálculo del micro.
- Estudiar un lazo tarda entre 0,1 y 3 s en Linux.
- No se ha validado contra exámenes resueltos en esta entrega (regla 11).

##### Medida e incertidumbre

| Qué | Dónde | Pruebas |
|---|---|---|
| Presupuesto (GUM) y sorteo de comprobación | `application/uncertainty_budget.py`, sobre `gum.py` y `metrology/o7_montecarlo.py` | `tests/test_uncertainty_budget.py`: los ejemplos publicados GUM H.2 y EA-4/02 S9; V/I contra la cuenta a mano; el sorteo de 4 ejemplos contra 400 000 sorteos de NumPy; sensibilidades contra derivadas a mano; 14 entradas que se rechazan |
| Las 24 calculadoras de medida y unidades | `application/circuit_tool_measurement.py`, `circuit_tool_adapters.py` | `tests/test_circuit_tools.py`: cada una con su ejemplo y cada opción, comprobada por el motor; datos absurdos rechazados. Es la comprobación propia de cada calculadora, no un oráculo aparte |
| Puente y pantalla | `ui/qml_budget.py`, `ui/qml/Measurement.qml`, `BudgetBench.qml`, `InputFlow.qml` | `tests/test_qml_budget.py` |

Más allá de la maqueta, que tiene una u por magnitud:

- **La hoja del instrumento se escribe tal cual**: `0.5% + 2d`, `0.1%FS`; con resolución, certificado (U y k) y varias lecturas. Cada causa es una fila del presupuesto, y se ve cuál manda y cuánto bajaría u_c sin ella.
- **Lecturas a la vez**: la correlación sale de los datos; o se escribe.
- **¿Cumple?** Con un mínimo y un máximo: cumple, no cumple o no se puede asegurar, con su probabilidad.
- Si el sorteo no confirma y ± U, se dice, y por qué. El primer ejemplo ya lo enseña: manda un reparto rectangular.
- El presupuesto se copia para una hoja de cálculo. Seis ejemplos.

Del motor, arreglado al conectarlo; **vale también para la app de widgets y cambia resultados**:

- **La incertidumbre no tenía en cuenta los prefijos**: con V en voltios e I en miliamperios, u_c salía mil veces menor.
- La sensibilidad estaba mal en `X·X` y en fórmulas parecidas a un divisor de tensión sin serlo, y con valores muy pequeños.
- Con correlación, los grados de libertad y k podían ser absurdos (k = 3·10⁹) y el sorteo fallaba con más de dos magnitudes o tardaba más de 10 s.
- El reparto en U se sorteaba con otra forma.
- «Coherencia dimensional» daba por buena `V = I·R` con V en amperios: solo miraba un lado. Ahora también dice si el número coincide.
- «Cifras significativas» no daba por comprobado un redondeo acabado en cero (12,00).
- Series E: también E6, E48, E96 y E192, con el valor por debajo y por encima. Los colores se pueden separar con espacios.

Lo que falta:

- El cálculo tarda de 1 a 5 s en Linux: casi todo es el sorteo de 10 000 valores.
- No hay términos de segundo orden: si el modelo es muy curvo, solo lo delata el sorteo.
- La correlación escrita solo vale entre magnitudes con una única causa.
- Las lecturas se escriben o se pegan: no se traen del laboratorio virtual ni de un CSV.
- La NTC con tres puntos da A, B y C de Steinhart–Hart, pero no la temperatura de una resistencia medida. La RTD no baja de 0 °C.
- Se han reproducido dos ejemplos publicados del presupuesto; las calculadoras no se han validado contra exámenes resueltos en esta entrega (regla 11).

##### Alta frecuencia

| Qué | Dónde | Pruebas |
|---|---|---|
| Redes de adaptación, línea y banda | `domain/circuits/rf/matching_network.py`, sobre `rf/matching.py` | `tests/test_smith_bench.py`: cada red de 21 cargas y 4 familias, a cuatro frecuencias, contra una cuenta aparte con complejos de Python; los bordes de la banda; tres diseños del libro de Pozar citados de memoria (contraste, no validación oficial) |
| La carta y el estudio | `application/smith_bench.py` | Lo mismo: la línea con pérdidas contra la cuenta aparte, la rejilla de la carta, las cuatro formas de dar la carga, 18 entradas que se rechazan, y el circuito que va a Resolver, resuelto nodo a nodo |
| Las 19 calculadoras de RF | `application/circuit_tool_rf.py`, `circuit_tool_adapters_rf.py` | `tests/test_circuit_tools.py`: cada una con su ejemplo y cada opción, comprobada por el motor; datos absurdos rechazados. Es la comprobación propia de cada calculadora, no un oráculo aparte |
| Puente y pantalla | `ui/qml_smith.py`, `ui/qml/Rf.qml`, `SmithBench.qml` | `tests/test_qml_smith.py` |

Más allá de la maqueta:

- La carga se da como Z, z, Y o Γ, en binómica o polar, o «abierto» y «corto». La línea, en λ, grados o milímetros, y con pérdidas. Una longitud negativa deshace la línea: sirve para lo medido al otro lado de un cable.
- **Todas las redes posibles**, con su banda para la ROE que se pida, si dejan pasar la continua y su recorrido en la carta: L-C, stub en paralelo, stub en serie y λ/4.
- Con valores comerciales de una serie E se ve la ROE que queda. La red L-C se abre en Resolver con su generador y su carga.
- ROE, pérdidas de retorno y onda estacionaria en gráficas. Seis ejemplos.

Del motor, arreglado al conectarlo; **vale también para la app de widgets y cambia resultados**:

- **Las redes de «Amplificador de RF» no adaptaban**: salían para la impedancia conjugada. Ahora cada una se comprueba vista desde el transistor.
- «Rebotes» con un condensador o una bobina al final daba el valor final y la tabla de una resistencia. Las cargas rápidas y las lentas ya se comprueban.
- `lc_match` da también las dos redes que faltaban cuando R < Z₀ con bastante reactancia. Los stubs admiten la toma a λ/4 justo.
- Una onda que avanza por z salía TE o TM: es TEM. El doble stub da también metros.

Lo que falta:

- Los círculos de estabilidad, de ganancia y de ruido salen en números; no se dibujan en la carta.
- No se lee un fichero Touchstone (`.s2p`): los parámetros S se escriben a mano, a una frecuencia.
- Las bobinas, condensadores y stubs de la red no tienen pérdidas ni resonancia propia. No hay redes en π ni en T.
- El diagrama de rebotes sale en tabla, no dibujado.
- La red va junto a la carga; para adaptar al principio de la línea hay que escribir como carga la Z a la entrada.
- No se han pasado exámenes resueltos en esta entrega (regla 11).

##### Energía y tecnología

| Qué | Dónde | Pruebas |
|---|---|---|
| Ondas, esfuerzos, pérdidas y pequeña señal del convertidor | `domain/circuits/circuits/convertidor_regimen.py`, sobre `convertidores.py` | `tests/test_converter_bench.py`: un ciclo de buck, boost y buck-boost, en continua y discontinua, contra una simulación aparte (Runge-Kutta en coma flotante con las mallas escritas a mano); la planta del buck contra su divisor de impedancias; el cero del semiplano derecho y la ganancia máxima del boost contra las fórmulas de los libros; el balance de energía en cada estudio |
| El estudio | `application/converter_bench.py` | Lo mismo: los valores propuestos cumplen el rizado pedido, las tres formas de dar la carga, 19 entradas que se rechazan, y la planta que recibe «Control» |
| Las 35 calculadoras de energía | `application/circuit_tool_power.py`, `circuit_tool_adapters_power.py` | `tests/test_circuit_tools.py`: cada una con su ejemplo, comprobada por el motor; datos absurdos rechazados. Es la comprobación propia de cada calculadora, no un oráculo aparte |
| Puente y pantalla | `ui/qml_converter.py`, `ui/qml/Power.qml`, `ConverterBench.qml` | `tests/test_qml_converter.py` |

Más allá de la maqueta, que calcula tres topologías ideales:

- También Ćuk y SEPIC, y el buck, el boost y el buck-boost **con pérdidas**: interruptor, diodo o MOSFET síncrono, bobina, ESR, conmutación y puerta, con la temperatura de la unión.
- Se fija el ciclo o la tensión de salida: con la tensión, se halla el ciclo que la da de verdad, pérdidas incluidas, o se dice cuál es la máxima. La carga va en Ω, A o W.
- **Lo que aguanta cada pieza** (tensión, corriente de pico, media y eficaz), también los condensadores de entrada y salida.
- L y C para el rizado que se pida, con su valor comercial listo para usar; L crítica, corriente límite y ESR máxima.
- Rendimiento según la carga, V_o según D y el lazo (ganancia, fase y ceros), que pasa a «Control» para diseñar el compensador. Siete ejemplos.

Del motor, arreglado al conectarlo; **vale también para la app de widgets y cambia resultados**:

- **«Convertidor DC-DC» en conducción discontinua** daba los rizados y la corriente de la bobina con las fórmulas de la continua (6,38 A donde hay 0,71 A) y lo marcaba como comprobado. Además, al pedir una V_o que cae en discontinua, daba otra.
- Un Ćuk o un SEPIC que se vacía en cada ciclo salía como comprobado en continua: ahora sale sin comprobar.
- El «valor eficaz» de «Inversor SPWM» era su cuadrado (40000 en vez de 200 V).
- «Pequeña señal» decía que difería con bobinas pequeñas: se comparaba con un convertidor que caía en discontinua.

Lo que falta:

- Ćuk y SEPIC, solo sin pérdidas y en continua. Los aislados (flyback, forward…) están como calculadora, no en el banco.
- La pequeña señal en discontinua y la del control por corriente.
- R_DS(on) no sube con la temperatura en el banco (en «Pérdidas de MOSFET y diodo», sí). No se cuentan las pérdidas del núcleo, C_oss ni la recuperación del diodo.
- El circuito conmutado no se abre en «Simular y medir» ni en el laboratorio.
- No se han pasado exámenes resueltos por el banco (regla 11). Las calculadoras sí tienen los de MIT 6.622 (`tests/test_circuits_mit_ocw_6622*`).

##### Calculadoras

| Qué | Dónde | Pruebas |
|---|---|---|
| Las 27 que no están en otra pantalla: continua, alterna, transitorios y señales | `application/circuit_tool_basics.py`, `circuit_tool_adapters_basics.py` | `tests/test_basic_tools.py`: contra cuentas hechas aparte (complejos de Python, búsqueda completa de parejas de la serie E, simulación paso a paso, exponenciales). `tests/test_circuit_tools.py`: cada una con su ejemplo y cada opción, y datos absurdos rechazados |
| La pantalla con las 243 | `ui/qml/Calculators.qml`, `ui/qml_devices.py` (`ToolsBridge`), `application/circuit_tools.py` (`everywhere`, `shelves`) | `tests/test_qml_calculators.py`; una prueba compara la lista con el registro del motor: no falta ninguna |
| Integrar un circuito lineal para comprobar | `domain/circuits/circuits/integracion_lineal.py` | Contra soluciones conocidas, también con constantes de tiempo muy separadas |

Más allá de la maqueta, que enseña el resultado guardado de un ejemplo de cada una:

- Se calculan con lo que se escriba. Lo escrito es lo mismo en «Calculadoras» y en la pantalla de cada tema, y de una se pasa a la otra.
- Filtro de recientes. Se busca por nombre, tema, pantalla y símbolo de lo que dan.
- «Elegir un divisor» busca la década que da la resistencia total pedida: antes proponía 47 Ω y 33 Ω.
- «RC y RL» parte de un valor inicial y dice cuándo se llega a un valor. «C, L y M» admite ε_r, μ_r, cm² y mm.

Del motor, arreglado al conectarlo; **vale también para la app de widgets y cambia resultados**:

- **«Carga y máxima potencia» daba siempre un rendimiento del 50 %**, que solo es el de R_L = R_th.
- **El RLC en paralelo de `calc_rlc_2orden` fallaba siempre.**
- Se daban por comprobados sin comparar nada: serie y paralelo, divisor, puentes, Millman, τ y las geometrías. Ahora se compara, y una prueba cambia el resultado para ver que lo nota.
- «RLC con estado inicial» decía que difería a tiempos largos: el integrador explotaba.
- El error de «Elegir un divisor» era el de la proporción; ahora es el de V_out sobre lo pedido.
- El 2026-12-24, al añadir las 20 que trajo `main` (`circuit_tool_adapters_design.py`): ancho de banda del PLL de atraso-adelanto, factor de forma y esquinas del SOA estaban mal; y había datos que tiraban la calculadora o la dejaban sin acabar (`tests/test_circuits_calculadoras_revisadas.py`).
- El valor final por Laplace no salía nunca si había un polo en el origen. Era un fallo de esta rama, de cuando se corrigió el criterio de Routh en «Control».

Lo que falta:

- Las tablas largas y las curvas no se exportan: «Copiar» lleva los datos y el resultado como texto.
- La impedancia va a una frecuencia, y serie o paralelo; una red mixta va en «Resolver» o «Simular y medir».
- No se pueden marcar favoritas ni encadenar el resultado de una con el dato de otra.
- No se han pasado exámenes resueltos en esta entrega (regla 11).

**Dónde está la maqueta:** `docs/ux/maqueta/proto.html` (un solo fichero; se abre con doble clic en Chrome o Edge). Es una foto del 2026-12-07: si la maqueta cambia, hay que volver a subirla. Aun así, cada punto de este documento tiene que entenderse sin abrirla; si un punto solo se entiende mirando la maqueta, hay que completarlo aquí.

#### UI-10: comparación con la maqueta

Están «Sistemas discretos», «Señales y Fourier», «Convolución y correlación», «Muestreo, modulación y FDM», «Leer una DFT» y «Escuchar». «Más del motor» en la maqueta es solo una lista de lo que no tiene pantalla; se va haciendo por temas. Están «Diseñar un filtro», «Comunicaciones» y «Procesar muestras»; el resto sigue en la app de widgets.

##### Sistemas discretos

| Parte | Dónde | Pruebas |
|---|---|---|
| Leer la ecuación, h[n], H(z) y la entrada, con fracciones exactas | `domain/signals/system_text.py`, `rational_z.py` | `tests/test_discrete_system.py`: 14 escrituras, 26 textos sin sentido que se rechazan con una frase |
| Polos y ceros con multiplicidad, h[n] en forma cerrada, Σ\|h[n]\|, extremos de \|H(F)\|, retardo de grupo, inverso | `domain/signals/system_analysis.py` | 40 sistemas al azar hechos a partir de sus raíces (hasta triples, con cancelaciones y adelantos): raíces, recursión escrita aparte, suma directa, rejilla de 3001 frecuencias y derivada de la fase |
| La pantalla | `application/discrete_system.py`, `ui/qml_discrete.py`, `ui/qml/Signals.qml` | `tests/test_qml_discrete.py`: los ocho ejemplos, errores, estado estropeado y anchos de 640 a 1440 |

Problemas con solución oficial (regla 11): se escribe el enunciado en la pantalla y se compara lo que contesta.

- 15 de 15 coinciden en lo que se compara: UPC (final 9-1-2025, final 31-5-2023, final 16-1-2024, 2.º parcial 18-12-2024, 2.º parcial 23-12-2025, control 25-5-2021, dos del control 24-3-2023, parcial 30-10-2024), TU Delft Q4d y Q6, MIT 2011 Q6 y 2010 Q1 (con α = 0,5), GATE 2026 Q16 y NTNU 2008 P2. No se comparan todos los apartados de cada problema.
- 1 no coincide: final 9-1-2025, ej. 1.7. La solución usa amplitud 3 donde el enunciado dice 2. Queda como errata suya.
- 5 sistemas no lineales o variantes (ETH, UT Austin, Berkeley) se rechazan diciendo cuál de las dos cosas falla. No se estudian.
- La fuente de cada uno está en `docs/labs/SIGNALS_EXAMENES_*.md`; los enunciados se han tomado de las pruebas que ya había, sin volver a abrir los PDF.

De más respecto a la maqueta:

- Cualquier sistema escrito, no solo los ejemplos. Ecuación, h[n] o H(z), también no causal.
- Frecuencia de muestreo: los resultados salen además en Hz.
- Región de convergencia, retardo de grupo, fase lineal y su tipo, cruce a −3 dB, respuesta al escalón, valor final.
- Salida a sinusoides de siempre (régimen permanente) o a una señal que empieza (forma cerrada).
- Código de Python del filtro y comprobaciones hechas por otro camino. Si una falla, se avisa.

Lo que falta:

- Diagrama de bloques, dibujado o desde una foto.
- Condiciones iniciales: se parte del reposo.
- Coeficientes con letras (a, α) y entradas complejas.
- Solo la h[n] causal, salvo un adelanto finito: no se elige otra región de convergencia.
- Sistemas no lineales o variantes: se dice por qué no, sin estudiarlos.
- Grado máximo 30 después de juntar retardos comunes, y retardos hasta 20 000. Con raíces múltiples muy juntas las cifras de los polos pierden precisión; las multiplicidades se cuentan exactas.
- Enviar el sistema a las demás pantallas de Señales.

##### Señales y Fourier

| Parte | Dónde | Pruebas |
|---|---|---|
| Leer x(t) y pasarla a trozos exactos | `domain/signals/continuous_text.py`, `piecewise_exponential.py` | `tests/test_fourier_study.py`: 28 textos sin sentido y 14 que no convergen o no se repiten, rechazados con una frase |
| X(f), a_k, energía, potencia y autocorrelación | `domain/signals/exact_fourier.py` | 30 señales al azar contra una integración numérica escrita en la prueba, solas y repetidas; sinc y productos de sinc contra su espectro conocido |
| La pantalla | `application/fourier_study.py`, `ui/qml_fourier.py`, `ui/qml/Fourier.qml`, `ui/qml/Wave*.qml` | `tests/test_qml_fourier.py`: los nueve ejemplos, filtro, unidades, estado estropeado y anchos de 640 a 1440 |

Problemas con solución oficial (regla 11): 13 series, 8 transformadas o energías, una exponencial recortada y una cuadrada filtrada. Los 23 casos coinciden en lo que se compara (a_k a las cifras impresas, potencia, energía, banda a −3 dB). Son de UPC, TU Delft, Berkeley y Meiji; la fuente está en cada caso y en `docs/labs/SIGNALS_EXAMENES_*.md`. Los enunciados se han tomado de las pruebas que ya había, sin volver a abrir los PDF. En algunos se escribe T = 1 o T = 4 donde el enunciado deja una letra.

De más respecto a la maqueta, que calcula los coeficientes con una suma de 4096 muestras salvo un pulso suelto:

- Integrales exactas a trozos, también con exponenciales, rampas y sinusoides recortadas. La fórmula que se enseña se comprueba contra ellas.
- Señales que no se repiten: X(f), energía, banda a −3 dB y banda del 99 %. Escalones y sinusoides eternas, con sus δ.
- En la maqueta el ejemplo «Coseno» sale nueve veces mayor, porque suma copias de algo que ya dura siempre. Aquí se toma una vez.
- Suma parcial de armónicos sobre la señal, con su error; simetrías, armónicos nulos, distorsión, factor de cresta y armónicos para el 90, 99 y 99,9 % de la potencia.
- La salida de un filtro ideal o RC, con su potencia.

Lo que falta:

- Dibujar la señal a mano o leerla de una foto.
- Resultados con letras (T, A, τ): hay que dar números.
- Señales complejas, gaussianas, |cos| directo (se escribe un arco y su periodo) y una sinc recortada por un pulso.
- El filtro solo se aplica a señales periódicas.
- La energía de una mezcla de sinc y pulso, y la autocorrelación con impulsos.
- Transformada inversa: escribir X(f) y obtener x(t).

##### Convolución y correlación

| Parte | Dónde | Pruebas |
|---|---|---|
| Leer x[n]: δ, u, p_L, a^n, n, cos, listas con flecha, también hacia atrás | `domain/signals/piecewise_sequence.py` | `tests/test_convolution_study.py`: 17 formas de escribir comparadas con sus valores y 30 textos sin sentido en cada campo |
| Tramos en forma cerrada, en n y en t | `domain/signals/closed_convolution.py` | 40 parejas discretas (convolución y correlación) y 30 continuas al azar contra la suma y la integral escritas en la prueba |
| La pantalla | `application/convolution_study.py`, `ui/qml_convolution.py`, `ui/qml/Convolution.qml`, `ui/qml/Overlap*.qml` | `tests/test_qml_convolution.py`: los nueve ejemplos, moverse por n y t, estado estropeado y anchos de 640 a 1440 |

Problemas con solución oficial (regla 11): 14, de UT Austin, UPC y GATE; coinciden en los instantes comparados. Entre ellos, la salida por tramos del final de la UPC de 7-1-2022 (ej. 1.5), que estaba como parcial por hacerse con muestras. Los enunciados son los de las pruebas y catálogos que ya había, sin volver a abrir los PDF. El de Tsinghua 2019 no trae solución: se comprueba aparte y no cuenta.

De más respecto a la maqueta, que trunca las señales infinitas a una ventana y solo trabaja en n:

- Tiempo continuo, que la maqueta daba por pendiente, con δ incluidos.
- La expresión de cada tramo y entre qué límites se solapan (SS-10, forma cerrada).
- Señales que duran siempre, hacia cualquier lado. Si la suma no converge, lo dice.
- La tabla de copias desplazadas, la convolución circular con N a elegir y qué muestras se pisan.
- En la correlación: energía, ortogonalidad, parecido máximo y desplazamiento.

Lo que falta:

- Dibujar las señales a mano o leerlas de una foto.
- Convolución con sinc (se remite al espectro en «Señales y Fourier»).
- Resultados con letras (a, T, A).
- Correlación de señales periódicas o de potencia: no converge y se rechaza. La de una periódica está en «Señales y Fourier».
- Exponenciales continuas muy rápidas frente a la duración de la otra señal (e^(−10⁶t) con un pulso de 1) se salen de rango; hay que cambiar de unidad.

##### Muestreo, modulación y FDM

| Parte | Dónde | Pruebas |
|---|---|---|
| Reparto de bandas: f_m mínima, solapes, márgenes y recuperación | `domain/signals/band_plan.py` | `tests/test_multiplex_study.py`: 60 repartos al azar contra una búsqueda por pasos de 1/4, 60 contra contar bandas punto a punto y 40 señales moduladas, filtradas y recuperadas con la FFT |
| Plegado, f_m que valen para una banda y caída del D/A | `domain/signals/sampling_rules.py` | 40 sumas de tonos contra sus muestras, 60 bandas contra contar qué frecuencias caen en cada una, y la caída contra la integral del pulso |
| Varias señales | `application/multiplex_study.py` | Los seis ejemplos y 13 entradas que se rechazan |
| Tonos, una banda y TDM | `application/sampling_study.py` | Los nueve ejemplos y entradas que se rechazan |
| Sonido | `application/listen.py`, `ui/sound.py` | El pico del WAV está en la frecuencia de la tabla. **Sin probar con una tarjeta de sonido**: esta máquina no tiene |
| La pantalla | `ui/qml_multiplex.py`, `ui/qml/Multiplex.qml`, `ui/qml/Channel*.qml` | `tests/test_qml_multiplex.py`: todos los ejemplos, añadir y quitar señales, estado estropeado y anchos de 640 a 1440 |

Problemas con solución oficial (regla 11): 8 enunciados de la UPC (2018 a 2025), que coinciden en lo que se compara. Los enunciados son los de las pruebas y catálogos que ya había, sin volver a abrir los PDF. Ninguno se cuenta como resuelto entero: por ejemplo, el factor 2/B del ej. 1.7 de 18-12-2024 no se da así, sino como ganancia 2.

Al pasarlos salió un fallo del motor: con la portadora justo en f_m/2 las dos copias coinciden y no se pisan, así que en el final de 9-1-2025 (ej. 3.4) f_m = 120 kHz vale, como dice la solución. `check_fdm_spectral_overlap` lo daba por malo y ES-43 lo apuntaba como criterio oficial incompleto; corregidos los dos.

De más respecto a la maqueta:

- AM con portadora y BLU, que la maqueta daba por pendientes, filtro previo, guarda, y canal continuo (sin f_m).
- Tonos de prueba y su DFT con N y L.
- Muestreo de tonos escritos, con lo que se junta y la vuelta a t con convertidor ideal, retenedor o lineal.
- Muestreo de una banda, también paso banda, con todos los intervalos de f_m que valen.
- TDM con bits y ranuras de sincronía.

Lo que falta:

- Un filtro previo distinto para cada señal, y filtros que no sean ideales.
- FM y modulaciones digitales: están en el motor y en la app de widgets, no aquí.
- Escuchar las señales multiplexadas, y no solo los tonos.
- Pulsos con letras (T, B sin número).

##### Leer una DFT

| Parte | Dónde | Pruebas |
|---|---|---|
| L por los ceros, con su intervalo, y un multiplexor delante | `domain/signals/dft_model.py` | `tests/test_dft_study.py`: 200 longitudes con ventana rectangular y triangular, el primer cero de las cinco ventanas contra la FFT, y 80 multiplexores al azar generados aparte y vueltos a leer |
| Generar, leer y eco | `application/dft_study.py` | Todos los ejemplos, 60 ecos (simples y realimentados) generados aparte, y 20 entradas que se rechazan |
| La pantalla | `ui/qml_dft.py`, `ui/qml/Dft*.qml` | `tests/test_qml_dft.py`: todos los ejemplos, estado estropeado y anchos de 640 a 1440 |

Problemas con solución oficial (regla 11): 15 casos de 13 enunciados de la UPC (2018 a 2025), y ninguno discrepa. De ellos, 4 son **parciales**, porque la prueba da algo que había que deducir: L en 29-5-2019 y 23-12-2025, y el número de cero en 18-12-2024 y 25-5-2021. En los otros 11, el dato que falta por contrastar con el PDF es si L (o el tono, en 9-1-2025) venía en el enunciado: en el catálogo figura así. No es todo el examen, solo la DFT. Los datos son los de las pruebas y catálogos que ya había, sin volver a abrir los PDF.

Al pasarlos salió un fallo del motor: en k = N/2 los dos picos del coseno caen juntos y |X| = A·L, pero `solve_inverse_spectrum` daba el doble de amplitud (y mal la potencia). Corregido; ya coincide con el ej. 1.6 de 21-12-2021.

De más respecto a la maqueta:

- Un multiplexor o modulador delante, que la maqueta daba por pendiente. Si los picos admiten más de una lectura, se dicen todas (hasta cinco).
- Un eco: retardo, tamaño, signo y cómo se quita.
- Cinco ventanas, el número de cero, L entre dos valores y lo que eso cambia en las amplitudes.
- De la señal: qué tonos no se ven y por qué, X[k] uno a uno si N ≤ 32, las muestras y el código.

Distinto: la maqueta marcaba picos y ceros con el ratón. Aquí se buscan solos, y «Leerla como en un examen» los lleva a la lectura.

Lo que falta:

- Marcar puntos en la gráfica.
- Tonos distintos en cada entrada del multiplexor, y AM con portadora o BLU delante.
- Leer amplitudes corrigiendo que el tono caiga entre dos k: solo se avisa al generar.

##### Escuchar

| Parte | Dónde | Pruebas |
|---|---|---|
| Espectrograma, cambio de f_m y teclas en una grabación | `domain/signals/sound_map.py` | `tests/test_audio_study.py`: igual que `compute_spectrogram` con tres ventanas; 120 marcaciones al azar con ruido, a cuatro f_m y hechas aparte; ruido y tonos sueltos no dan teclas |
| Barrido, tono, teclas y WAV | `application/audio_study.py` | Los ejemplos, 25 barridos al azar, WAV estéreo, de 24 bits, vacíos y estropeados, y 12 entradas que se rechazan |
| La pantalla | `ui/qml_audio.py`, `ui/qml/Listen*.qml`, `ui/qml/SoundPicture.qml` | `tests/test_qml_audio.py`: imagen, teclado, archivo, estado estropeado y anchos de 640 a 1440 |

Problemas con solución oficial (regla 11): 4 frecuencias plegadas de 2 enunciados de la UPC coinciden. Una sale entera del enunciado (20-12-2023); las otras tres son **parciales**, porque el enunciado va en F y la prueba elige f_m.

**Sin probar con una tarjeta de sonido**: esta máquina no tiene. Lo comprobado es el WAV que se manda a sonar.

De más respecto a la maqueta: barrido con cualquier principio, final y f_m (se ve rebotar), original y muestreado con el mismo volumen, varias teclas con pausa y ruido, que además se reconocen, WAV propios con f_m rebajada, ventana y margen a elegir, y el espectro del instante que se pincha.

Lo que falta:

- Grabar con el micrófono.
- Archivos que no sean WAV sin comprimir (MP3, FLAC), y WAV en coma flotante.
- Filtrar el sonido y oír el resultado.

##### Diseñar un filtro

La maqueta no la dibuja: junta cuatro filas de «Más del motor» (plantilla, FIR, IIR, y secciones, bits y código).

| Parte | Dónde | Pruebas |
|---|---|---|
| Tamaño mínimo, paso banda y banda eliminada, medida, secciones y redondeo | `domain/signals/filter_spec.py` | `tests/test_filter_spec.py`: en 60 plantillas al azar, los cuatro IIR salen con el orden de SciPy (hasta 25), cumplen, y con uno menos no; ventanas iguales que `firwin` y retardo como `group_delay` |
| Motor IIR y Parks-McClellan | `domain/signals/iir_prototypes.py`, `fir_parks_mcclellan.py` | 280 diseños IIR y 10 de Remez contra SciPy |
| Los pasos, la comparación y el código | `application/filter_study.py` | El C generado se compila y filtra 400 muestras igual que el Python generado, en cuatro diseños |
| La pantalla | `ui/qml_filter_design.py`, `ui/qml/Filter{Design,Spec,Compare,Result}.qml` | `tests/test_qml_filter_design.py`: ejemplos, gráficas, estado estropeado y anchos de 640 a 1440 |

Fallos del motor arreglados: una banda eliminada ancha de orden impar se caía con un `IndexError`, y el C generado redondeaba a cero los coeficientes muy pequeños.

Órdenes oficiales (regla 11): 6 en 3 enunciados (dos de clase y un parcial de la UPC), todos iguales. La prueba solo copia el enunciado.

Sin comprobar: el código de MATLAB y el de CMSIS-DSP no se han ejecutado, porque aquí no hay ninguno de los dos. El tamaño mínimo en FIR se busca hacia abajo hasta fallar cuatro veces seguidas, así que es el menor encontrado, no una demostración.

Lo que falta:

- Plantillas con más de dos transiciones, o con rizados distintos en cada banda.
- Diferenciadores y transformadores de Hilbert.
- Redondeo en las cuentas (ciclos límite), no solo en los coeficientes.
- Llevar el filtro a «Sistemas discretos» o a «Escuchar».

##### Comunicaciones

La maqueta tampoco la dibuja: junta «TRS analógica», «TRS digital» y «Enlace y ruido» de «Más del motor».

| Parte | Dónde | Pruebas |
|---|---|---|
| Digital: banda, α que llena un canal, BER, Eb/N0 necesaria, Shannon, constelación y ojo, con siete modulaciones comparadas | `application/digital_link_study.py`, `domain/signals/gray_ber.py`, `eye_pattern.py` | `tests/test_comms_studies.py`: BER contra una simulación aparte (8 y 16-PSK, 16 y 64-QAM), `erfc` y la fórmula de tres términos de 16-QAM. 256-QAM solo por la fórmula general |
| AM, DBL, BLU, FM y PM de un tono | `application/analog_modulation_study.py` | Rayas contra la FFT de la señal real muestreada; Bessel contra SciPy hasta x = 200 |
| Diez códigos de línea | `application/line_code_study.py`, `domain/signals/line_codes.py` | Espectro contra un periodograma; HDB3 se deshace en 300 secuencias |
| Ruido por etapas y sensibilidad | `application/noise_cascade_study.py` | Suma etapa a etapa y fórmula escrita aparte |
| La pantalla | `ui/qml_comms.py` y `ui/qml_study.py`, `ui/qml/Comms.qml`, `Study*.qml`, `PickTable.qml` | `tests/test_qml_studies.py`: ejemplos, gráficas, estado estropeado y anchos de 640 a 1440 |

Fallos del motor arreglados (cambian también en la app de widgets):

- La BER de 8-PSK, 16-QAM y 64-QAM usaba SER/log₂M, que con poca señal se queda corta: un 20 % en 64-QAM a 4 dB. Ahora es exacta.
- La anchura del ojo no se medía: era una fórmula que además iba al revés (menos ojo con más α).
- El espectro de RZ unipolar no tenía las rayas en Rb, 3Rb…, que son de donde sale el reloj.
- `bessel_j` daba disparates desde x = 20.

Problemas oficiales (regla 11): 3 resueltos por el estudio, todos iguales (Cornell ECE 4880, tarea 6, problema 1, con 0,1 dB; UC3M, ejercicio 1.6; GATE EC 2026, pregunta 44). Uno parcial: Tennessee ECE 342, FM con β = 2, donde coinciden las Bessel y la potencia pero no se compara la banda, porque su regla es 2·(β + 2)·fm. AM, BLU y códigos de línea no tienen ninguno todavía.

Lo que falta:

- FSK, MSK, DPSK, OQPSK, APSK y códigos correctores.
- Mensajes que no sean un tono (banda W, potencia media) y el ruido de la DBL o la AM por debajo del umbral.
- Desvanecimientos, desfase de portadora y errores de reloj.
- Etapas con intermodulación (IP3) o a otra temperatura que 290 K.
- El balance de enlace con distancia y antenas está en «Alta frecuencia»: no se pasan los datos de una a otra.
- El filtro adaptado visto como receptor digital (BER con el pulso equivocado).

##### Procesar muestras

La maqueta no la dibuja: junta «Ventanas», «Multitasa», «Cuantización», «PSD de Welch» y «Filtro adaptado» de «Más del motor».

| Parte | Dónde | Pruebas (`tests/test_samples_studies.py`) |
|---|---|---|
| Cuantificar, uniforme o con las leyes µ y A | `application/quantization_study.py`, `domain/signals/pcm.py` | Códigos a mano, 6,02·B + 1,76 y la fórmula cerrada de la ley µ |
| Cambiar fm por L/M, con el filtro que hace falta | `application/rate_change_study.py`, `domain/signals/rate_change.py` | Igual que filtrar entero y que `upfirdn` en seis cambios |
| Ocho ventanas medidas y dos tonos | `application/window_study.py`, `domain/signals/window_measure.py` | SciPy, y la tabla de Harris (1978) en seis ventanas |
| Densidad espectral de un tono con ruido | `application/noise_spectrum_study.py` | `scipy.signal.welch`, y la dispersión contra 400 repeticiones |
| Distancia por el eco de un pulso | `application/pulse_detection_study.py`, `domain/signals/pulse_compression.py` | Códigos y correlación contra SciPy; aciertos sin ruido y al azar |
| La pantalla | `ui/qml_samples.py` | `tests/test_qml_studies.py` |

Fallo del motor arreglado (cambia también en la app de widgets): la potencia que daba `estimate_psd_welch` al integrar perdía un tercio de una continua con la ventana de Hann.

No hay ningún problema oficial (regla 11) resuelto con esta pantalla todavía.

Lo que falta:

- Señales propias: un WAV o unas muestras pegadas. Ahora son tonos, ruido y pulsos hechos dentro.
- La ley de tramos rectos de G.711, dither y conversores sigma-delta.
- Cambios de fm en varias etapas y filtros de media banda.
- Eco con Doppler, varios ecos o interpolación del pico.
- Las estimaciones de la app de widgets (`multirate.py`, `quantize.py`) siguen por su lado: su filtro es corto (4·M + 1) y no mira la atenuación.

#### UI-8: comparación con la maqueta

##### Calculadora de Matemáticas

Ruta `learn/math`. Todo sale del motor; los 523 ejemplos son entradas que se calculan al abrirlas, no resultados guardados.

| Qué | Dónde | Estado |
|---|---|---|
| 13 bloques y 128 operaciones con nombre en español y buscador | `math_catalog.py`, `MathAll.qml` | hecho |
| Variantes de cada operación y ejemplos | `resources/math_examples.json` | hecho (523) |
| Un campo por dato, o la entrada como texto | `math_entry.py`, `MathForm.qml` | hecho; las regiones y otras entradas anidadas se escriben como JSON |
| Escribir o pegar el problema (texto, LaTeX, MATLAB) y detectar la operación | `math_detect.py`, `MathAsk.qml` | hecho para las frases de la tabla de `test_math_solver.py`; otras pueden no reconocerse, y se dice |
| Fórmulas dibujadas | `ui/formula.py` | hecho para las órdenes de LaTeX que emite el motor en los ejemplos; lo demás se enseña como texto |
| Resultado con su comprobación, hipótesis y avisos | `math_solver.py`, `MathResult.qml` | hecho |
| Pasos uno a uno, seguidos o descubriéndolos; tres niveles; copiar | `MathSteps.qml` | hecho |
| Gráfica con el área, y 3D | `MathPlot.qml` | hecho cuando el motor devuelve curva o superficie |
| Pasar el resultado a otra operación; lo último | `MathResult.qml`, `MathRecent.qml` | hecho |

##### Desde una gráfica

Pestaña de `learn/math`. En la maqueta el ajuste, los rasgos y la lectura de la foto eran del prototipo (la lectura automática, simulada); aquí los hace la aplicación.

| Qué | Dónde | Estado |
|---|---|---|
| Tabla pegada o CSV, con nombres, unidades y elección de columnas | `application/point_table.py` | hecho |
| Foto o captura: calibrar (admite giro y ejes logarítmicos), seguir la curva por su color, marcar a mano, lupa, pegar del portapapeles | `application/plot_reading.py`, `GraphPhoto.qml` | hecho |
| Dibujar a mano alzada, deshacer | `GraphBoard.qml` | hecho |
| 14 familias ordenadas por BIC, con los coeficientes redondeados a lo que dan los datos | `mathlab/ajuste_familias.py` | hecho |
| Rasgos con unidades (constante de tiempo, periodo, amortiguamiento, vértice…) y preguntas «cuánto vale» y «dónde vale» | `application/math_graph.py` | hecho |
| Estudio, derivada, primitiva, integral, límite, ceros y recta de regresión en la calculadora | `MathGraph.qml` | hecho |

Límites: la foto no se corrige si está en perspectiva o el papel está curvado, y no se leen los números de los ejes (se escriben). Una curva del mismo color que la rejilla o los ejes puede desviarse: el resultado se dibuja encima para comprobarlo. No se prueban funciones a trozos ni sumas de varias senoides. La primera familia es la que mejor explica los puntos, no una demostración de la ley. Comprobado con imágenes generadas (rectas, giradas, JPG), no con fotos de cámara.

##### Laboratorio de Física

Ruta `learn/physics`. Todo sale del motor (`domain/circuits/physics`); los datos con los que se abre cada operación son entradas de ejemplo que se calculan al abrirla.

| Qué | Dónde | Estado |
|---|---|---|
| 332 operaciones en 21 temas, con nombre en español y buscador | `physics_catalog.py`, `physics_titles.py`, `PhysAll.qml` | hecho |
| Casos de cada operación (tiro parabólico, caída libre…), elegibles | `physics/variantes.py`, `PhysForm.qml` | hecho (498 entre todas) |
| Un campo por dato con su unidad; admite otra («72 km/h») | `physics_desk.py`, `physics_terms.py` | hecho |
| Leer el enunciado: operación, datos sacados, los que no dice y los que sobran | `physics_detect.py`, `PhysAsk.qml` | hecho para los ejemplos y las frases probadas; otras pueden no reconocerse, y se dice. No saca el largo de un péndulo de su periodo ni las tensiones de una cuerda |
| Resultado, sello, hipótesis, avisos, magnitudes e informe para copiar | `PhysResult.qml` | hecho |
| Mover un dato y ver la curva; hallar el dato que da un resultado; propagar los errores de medida | `physics_desk.py`, `PhysPlay.qml` | hecho para datos que son un número. La búsqueda dice el tramo mirado: fuera de él puede haber más soluciones. Los errores se suman en cuadratura, sin correlación |
| Gráfica con sus puntos marcados | motor y `physics_charts.py` | 38 operaciones (65 casos): 24 la traen del motor y 14 se dibujan con sus resultados (movimiento, oscilaciones, ciclos, RC y RL, rendijas, histéresis). Las superficies no se enseñan |
| Enunciado al revés: se pregunta un dato y se da un resultado | `physics_inverse.py` + `physics_desk.seek` | Hecho para un solo dato desconocido que la operación tenga como entrada; dice de qué datos supuestos depende. Probado con 14 enunciados. Dos incógnitas a la vez: falta |
| Desarrollo con fórmulas: la ley, con los números y el resultado | motor y `physics/desarrollo*.py` | 311 de 332 operaciones: 101 las traen del motor y 210 salen de tablas de fórmulas. Cada línea se evalúa y, si no da lo que el motor, no se enseña. Las otras 21 solo cuentan el método, porque no hay una fórmula cerrada que escribir: trazado de rayos y tolerancias, Navier-Stokes, integradores, histéresis de Preisach, sistemas cuánticos de n niveles y tablas del agua y del uranio. Con muchos datos (más de 3 superficies, 6 puntos…) queda solo la ley (FI-2) |
| Dibujo de la situación (fuerzas, rayos, líneas de campo, diagramas de viga, Mohr) | `physics_sketches.py` y sus módulos por tema (`_atoms`, `_bands`, `_circuits`, `_conductors`, `_echoes`, `_electrostatics`, `_fluids`, `_gravity`, `_heat`, `_kinematics`, `_light`, `_magnetism`, `_particles`, `_polarisation`, `_rotation`, `_waves`), `physics_board.py`, `physics_fields.py`, `ui/qml_sketch.py`, `PhysSketch.qml` | 128 operaciones, 211 casos; sentidos y escalas en `test_physics_figures.py` y `test_physics_figures_pieces.py`. Las otras 204 no tienen dibujo; entre las que lo agradecerían: turbinas y ciclos de vapor, trazado de rayos por varias superficies, pozos de potencial cuánticos y colisiones relativistas. Lo que no cabe en un plano no se dibuja |
| «Datos medidos»: tabla o CSV, errores por columna, valor o tanto por ciento, transformar cada eje, 16 leyes, parámetros con su error, χ², residuos, comparar con el aceptado, informe | `physics/ajuste_leyes.py`, `physics_data.py`, `ui/qml_physics_data.py`, `PhysData.qml` | hecho. El significado sale de las unidades (78 combinaciones de ley y magnitudes): con otras se da solo el ajuste. No hay ajuste de una fórmula escrita por el usuario ni correlación entre errores |
| 12 prácticas con datos simulados, que lo dicen | `physics_data.py` | hecho; no son medidas reales |
| Ejercicios: 136 enunciados en 17 temas y tres dificultades, con datos que cambian; se contesta en cualquier unidad, dice qué ha podido fallar, pistas, solución con fórmulas y «Abrir en la calculadora» | `physics_drill.py`, `physics_drill_forms.py`, `ui/qml_drill.py`, `DrillSheet.qml` (la misma hoja que Matemáticas) | hecho. Son enunciados propios, no de examen. Solo se pide un número por ejercicio |
| Cuaderno de errores y «Practicar» | `error_notebook.py`, `exercise_catalogue.py` | hecho: los fallos entran en el cuaderno y los 17 temas son generadores de «Practicar» |

Sello: «Comprobado» solo sale de una segunda cuenta que cuadra, con un margen proporcional al resultado (`physics/contraste.py`; un sello sin condición hace fallar `tests/test_fisica_contraste.py`). Con los datos de ejemplo salen «solo numérico» `mareas_potencial_efectivo`, `aberracion_esferica_lente`, `distribucion_maxwell_boltzmann_energias` y el muro con pérdidas; el resto, «Comprobado». Es lo que dice el propio motor, no una validación externa, y hay sellos antiguos cuya segunda cuenta es casi la misma escrita de otra forma: falta revisarlos uno a uno. Los valores de `tests/test_physics_desk.py` se contrastan con la fórmula cerrada en unos pocos casos con nombre, no con problemas oficiales.

La solución de los 136 ejercicios la da el motor y se contrasta con la fórmula escrita aparte (`tests/fisica_soluciones_a_mano.py`, con sus propias constantes y unidades) en seis juegos de datos cada uno: coinciden con una diferencia relativa menor que 10⁻⁶. Eso valida esos enunciados, no el motor en general, y no son problemas oficiales.

Las unidades de los datos y los resultados se cruzan con las de las fórmulas donde hay fórmula (`test_units_agree_with_the_formulas`); en las 21 operaciones sin ella solo se han repasado leyéndolas.

Las fórmulas de `desarrollo*.py` coinciden con el motor en los casos de ejemplo y con los datos cambiados al azar, y SymPy lee cada línea y le sale el resultado escrito (`tests/test_fisica_desarrollo.py`). Eso contrasta fórmula y motor entre sí; no son problemas oficiales. Al escribirlas aparecieron cinco fallos del motor, ya corregidos (ver CHANGELOG): los ejemplos no los delataban y un test repetía la misma fórmula equivocada.

El ajuste sí se contrasta con una fuente externa: los valores, desviaciones típicas y desviación residual certificados de seis conjuntos de NIST StRD (Norris, NoInt1, Pontius, DanWood, Misra1a y BoxBOD; archivos originales en `tests/nist_strd`). Cubren recta, proporcional, parábola, potencia y «se acerca a un tope» sin errores dados; las otras once leyes solo se han probado con datos simulados.

##### Ejercicios de Matemáticas

Pestaña «Ejercicios» de `learn/math`. La solución la da la calculadora de cada operación y solo vale si sale verificada; el generador comprueba que su propio corrector la acepta.

| Qué | Dónde | Estado |
|---|---|---|
| 13 temas (los 7 de antes y complejos, ecuaciones diferenciales, varias variables, series, probabilidad y aritmética modular), tres dificultades | `ejercicios.py`, `ejercicios_formas.py` | hecho |
| Corregir formas equivalentes; primitivas, bases y complejos por propiedad | `ejercicios.corrige` | hecho |
| Leer lo que se escribe (coma decimal, π, «x = 1, x = 2», matrices por filas) y decir qué falla | `math_drill.py` | hecho |
| Pistas, solución con pasos, abrir en la calculadora | `DrillSheet.qml` | hecho |
| Marcador por tema y repetir los fallados | `qml_drill.py` | hecho, guardado en este equipo |

Contraste independiente: `test_ejercicios_generados_tienen_la_solucion_correcta` (SymPy y NumPy, 13 temas × 3 dificultades × 12 semillas). Las formas nuevas van marcadas «propuesto por la aplicación», no «sale en exámenes».

Con el resto de la app: los fallos entran en el cuaderno de errores (enunciado, cuentas, rehacer con el mismo corrector y «Abrir en la calculadora»), y los 13 temas son generadores de «Practicar» en las asignaturas que usan la herramienta Matemáticas; ahí se les pone tema y cuentan en «Dominio». El ejercicio se guarda entero, no por semilla. Acertar con pistas o tras ver la solución no cuenta. Ida y vuelta comprobada en 468 ejercicios (13 temas, 3 dificultades, 12 semillas).

Falta: lo que se hace en `learn/math` no cuenta en «Dominio», porque ahí no se sabe la asignatura ni el tema; el dominio por conceptos de F10 (`mathlab_bridge.py`) sigue sin conectar. Los enunciados son inventados: no son problemas oficiales.

Arreglado en el motor: los pasos de las primitivas dicen el método (`pasos_primitiva.py`), una primitiva con parámetros salía como «discrepa», `ln|x|` no se podía leer, algunas derivadas llevaban «+ 0», MA-1, MA-3, la entropía conjunta (una tabla no simétrica salía como «discrepa») y los pasos de las ecuaciones de primer y segundo grado (`pasos_polinomio.py`).

Falta o no está comprobado:

- Los ejemplos no recorren todas las cuentas que admite cada operación; el motor tiene más palabras clave de `calculo` que ejemplos.
- Las ecuaciones de grado tres o más y otras operaciones siguen con pasos cortos.
- Hecho (2026-12-24): Laplace y Z escriben el resultado ordenado, `3/(s² + 9)` o `2/(s + 1)³` (`cociente_ordenado.py`), y Z admite parámetros. Los denominadores salen en factores si las raíces son racionales o, con letras, monomios como `a`, `−2·b`, `a·b` o `e^(−a)`: `z² − (a + b)·z + a·b` es `(z − a)·(z − b)`.
- Que un ejemplo salga «Verificado» es la comprobación interna del motor, no un problema oficial resuelto; esos están en los `test_mathlab_*`.

## Puntos apuntados al rediseñar las pantallas

### Señales y sistemas

Pantallas del rediseño:
- Sistemas (ecuación, H(z), h[n])
- Señales y Fourier
- Convolución y correlación
- Muestreo, modulación y FDM
- Leer una DFT
- Escuchar: aliasing y espectrograma
- Biblioteca: Final 2024-25 T y Parcial 2025-26 T de SiS con cada apartado enlazado al laboratorio

| Id | Tipo | Punto | Estado |
|---|---|---|---|
| SS-1 | Falta | Expresiones de señal | hecho: parser/evaluador de expresiones de señal (signal_expressions.py) sobre la biblioteca library.py |
| SS-2 | Falta | Sistema desde texto o diagrama | hecho (texto): parser de ecuación en diferencias → TFZ; diagrama desde foto no (fuera de alcance sin visión) |
| SS-3 | Fallo del motor | Propiedades razonadas, no por muestreo | hecho: propiedades razonadas desde la TF (analyze_system_properties_from_tf); el verificador por muestreo queda como contraste empírico advertido |
| SS-4 | Falta | Ceros y polos con multiplicidad | hecho: pole_zero_multiplicity + ReverberatorIIR.zeros(). 2026-12-23: los polos complejos triples se contaban mal; arreglado |
| SS-5 | Falta | Σ|h[n]| exacto | hecho: sum_abs_impulse_response_certified con cota de cola (caso examen: 5 exacto) |
| SS-6 | Falta | h[n] en forma cerrada y sistema inverso general | hecho: residuez + inverse_system_report con causalidad/estabilidad razonadas. 2026-12-23: `residuez` fallaba con polos repetidos; arreglado |
| SS-7 | Falta | Extremos de |H(F)| | hecho: frequency_response_extrema exacto via derivada en cos(w) |
| SS-8 | Falta | Salida a sinusoides y a pulsos, con pasos | hecho: régimen permanente por componentes (frequency_response) y salida a pulsos por convolución (filter/impulse_response) |
| SS-9 | Falta | Señales periódicas en forma cerrada | hecho: fourier_coeffs_closed_form (rect_pulse/triangular/sawtooth/exponential) verificado contra integración numérica. 2026-12-23: exact_fourier, sin muestrear, para cualquier base a trozos |
| SS-10 | Falta | Convolución y correlación: forma cerrada y N mínima | hecho: convolución continua exacta de pulsos rectangulares + autocorrelación periódica cerrada; soporte y N mínima DFT ya existían (linear_conv_bounds). 2026-12-23: forma cerrada por tramos para cualquier pareja a trozos, en n y en t (closed_convolution) |
| SS-11 | Falta | FDM y modulación general | hecho: FDM con fm mínima/márgenes (FDMReport) y recuperación por demodulación coherente; TDM añadido. 2026-12-23: reparto exacto con AM y BLU (band_plan), y corregida la portadora en f_m/2 |
| SS-12 | Falta | Filtro ideal ↔ respuesta impulsional | hecho: par ideal Π↔sinc en library/sampling/frequency-sampling con dibujo |
| SS-13 | Falta | Leer una DFT con el modelo del sistema | hecho: infer_echo_parameters/infer_echo_from_dft_magnitudes (a y L del eco con intervalo) sobre spectral_read. 2026-12-23: también con un multiplexor delante (dft_model: portadora, tono y amplitudes, y las demás lecturas posibles) |
| SS-14 | Fallo del motor | L de la DFT sin margen de error | hecho: InverseReadingResult con L_interval y delta_k |
| SS-15 | Existe · falta conectarlo | Audio en vivo | hecho: audio en vivo conectado (pestaña 11: síntesis, filtros, DTMF, reproducción) |
| SS-16 | Existe · falta conectarlo | Pantallas para el resto del motor | hecho: pantallas para todo el motor (17 pestañas, 13–17 nuevas) |
| SS-17 | Validar | Validar con los exámenes restantes | **cerrado 2026-12-14**: ES-41..ES-171 certificados contra el motor (520 tests señales, gate 0); inaccesibles documentados (UIUC 401, Imperial intranet, Stanford SSO, China oficial); catálogos en docs/labs/SIGNALS_EXAMENES_TANDA{1,2,3}.md y SIGNALS_EXAMENES_GLOBAL.md |
| SS-18 | Validar | Catálogo ES de los tests | hecho: catálogo ES en tests (ES-01..ES-40) y §22 de SIGNALS_LAB.md |

#### SS-1 · Expresiones de señal

- **Tipo:** Falta
- **Qué hay que hacer:** Leer y evaluar δ, u, p_L, Π, Λ, sinc, exp, cos con desplazamientos, escalados y productos, en continuo y discreto. Base de todo lo demás.
- **Evidencia / dónde:** Hoy las señales se construyen con funciones sueltas de library.py.
- **Estado:** hecho: parser/evaluador de expresiones de señal (signal_expressions.py) sobre la biblioteca library.py

#### SS-2 · Sistema desde texto o diagrama

- **Tipo:** Falta
- **Qué hay que hacer:** Ecuación en diferencias, h[n] o H(z) escritos → coeficientes b, a. Después: diagrama de bloques dibujado o desde foto.
- **Evidencia / dónde:** EchoFIR/ReverberatorIIR/TransferFunctionZ exigen los coeficientes ya separados.
- **Estado:** hecho (texto): parser de ecuación en diferencias → TFZ; diagrama desde foto no (fuera de alcance sin visión)

#### SS-3 · Propiedades razonadas, no por muestreo

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** verify_discrete_system_properties prueba con 40 muestras aleatorias: con retardos > 40 no ejercita la realimentación y da «lineal, invariante» del sistema identidad. Debe razonar desde la ecuación (y avisar si no puede).
- **Evidencia / dónde:** Final 9-1-2025 ej. 1.1 (y[n] = x[n] + 0,8y[n−50]).
- **Estado:** hecho: propiedades razonadas desde la TF (analyze_system_properties_from_tf); el verificador por muestreo queda como contraste empírico advertido

#### SS-4 · Ceros y polos con multiplicidad

- **Tipo:** Falta
- **Qué hay que hacer:** ReverberatorIIR no tiene zeros(); en general dar raíces agrupadas con multiplicidad y en forma r·e^{jθ}.
- **Evidencia / dónde:** Final 2025 ej. 1.3 (ceros z = 0 ×50).
- **Estado:** hecho: pole_zero_multiplicity + ReverberatorIIR.zeros()

#### SS-5 · Σ|h[n]| exacto

- **Tipo:** Falta
- **Qué hay que hacer:** Suma exacta (geométrica o por residuos) para justificar la estabilidad, no una suma truncada.
- **Evidencia / dónde:** Final 2025 ej. 1.5 (Σ|h| = 5).
- **Estado:** hecho: sum_abs_impulse_response_certified con cota de cola (caso examen: 5 exacto)

#### SS-6 · h[n] en forma cerrada y sistema inverso general

- **Tipo:** Falta
- **Qué hay que hacer:** residuez existe: falta componer la expresión final con pasos y el inverso 1/H(z) con su causalidad/estabilidad.
- **Evidencia / dónde:** Final 2025 ej. 1.4 y 1.10.
- **Estado:** hecho: residuez + inverse_system_report con causalidad/estabilidad razonadas

#### SS-7 · Extremos de |H(F)|

- **Tipo:** Falta
- **Qué hay que hacer:** Máximo y mínimo exactos y en qué F (derivando la forma cerrada), no una búsqueda.
- **Evidencia / dónde:** 2º parcial 23-12-2025 ej. 3.3 (mín 1/4 en F = 0, máx 9/4 en F = 0,05).
- **Estado:** hecho: frequency_response_extrema exacto vía derivada en cos(w)

#### SS-8 · Salida a sinusoides y a pulsos, con pasos

- **Tipo:** Falta
- **Qué hay que hacer:** Régimen permanente componente a componente con H(F_i); salida a p_L[n+k] por convolución.
- **Evidencia / dónde:** Final 2025 ej. 1.7; 2º parcial 2025 ej. 3.4.
- **Estado:** hecho: régimen permanente por componentes (frequency_response) y salida a pulsos por convolución (filter/impulse_response)

#### SS-9 · Señales periódicas en forma cerrada

- **Tipo:** Falta
- **Qué hay que hacer:** Desde la señal base: X_b(f) por tablas y propiedades, a_k = X_b(k/T)/T exactos, densidad espectral, r_x(τ) como suma de triángulos, potencia exacta, periodo de una señal. FourierSeriesAnalyzer solo integra numéricamente.
- **Evidencia / dónde:** 2º parcial 2025 ej. 2; final 2025 ej. 2.
- **Estado:** hecho: fourier_coeffs_closed_form (rect_pulse/triangular/sawtooth/exponential) verificado contra integración numérica

#### SS-10 · Convolución y correlación: forma cerrada y N mínima

- **Tipo:** Falta
- **Qué hay que hacer:** Soporte, expresión por tramos, convolución continua, y la N mínima de la DFT para obtener r_y sin aliasing.
- **Evidencia / dónde:** 2º parcial 2025 ej. 3.5–3.6 (N ≥ 29).
- **Estado:** hecho: convolución continua exacta de pulsos rectangulares + autocorrelación periódica cerrada; soporte y N mínima DFT ya existían (linear_conv_bounds). 2026-12-23: forma cerrada por tramos para cualquier pareja a trozos, en n y en t (closed_convolution)

#### SS-11 · FDM y modulación general

- **Tipo:** Falta
- **Qué hay que hacer:** Dado el esquema (banda base, portadora libre, cos(πn)…): f_m mínima, márgenes de cada portadora, Y(F) y cadena de recuperación. check_fdm_spectral_overlap solo comprueba portadoras ya elegidas.
- **Evidencia / dónde:** Final 2025 ej. 3.4 (f_m ≥ 120 kHz); 2º parcial 2025 ej. 1.3 (f_m ≥ 80 kHz).
- **Estado:** hecho: FDM con fm mínima/márgenes (FDMReport) y recuperación por demodulación coherente; TDM añadido

#### SS-12 · Filtro ideal ↔ respuesta impulsional

- **Tipo:** Falta
- **Qué hay que hacer:** H(f) = Π(f/2B) ⇒ h(t) = 2B·sinc(2Bt) y su versión discreta, con dibujo.
- **Evidencia / dónde:** 2º parcial 2025 ej. 1.4.
- **Estado:** hecho: par ideal Π↔sinc en library/sampling/frequency-sampling con dibujo

#### SS-13 · Leer una DFT con el modelo del sistema

- **Tipo:** Falta
- **Qué hay que hacer:** De picos y ceros leídos a las constantes del sistema (F₁, A, B, C…), no solo tonos sueltos; leer L del soporte de y_L[n] si no hay ceros.
- **Evidencia / dónde:** Final 2025 ej. 3.8–3.10; 2º parcial 2025 ej. 1.6.
- **Estado:** hecho: infer_echo_parameters/infer_echo_from_dft_magnitudes (a y L del eco con intervalo) sobre spectral_read

#### SS-14 · L de la DFT sin margen de error

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** solve_inverse_spectrum redondea L = N/Δk y no da el intervalo que permite la rejilla. En el final 2025 da 56 (la solución oficial 55; la figura se generó con L = 50).
- **Evidencia / dónde:** Final 2025 ej. 3.9.
- **Estado:** hecho: InverseReadingResult con L_interval y delta_k

#### SS-15 · Audio en vivo

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** compute_spectrogram, generate_dtmf_tone/detect_dtmf_key y AcousticAliasingEngine existen; la pantalla los calcula aún en el navegador.
- **Estado:** hecho: audio en vivo conectado (pestaña 11: síntesis, filtros, DTMF, reproducción)

#### SS-16 · Pantallas para el resto del motor

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** Filtros FIR/IIR, biquads, ventanas, multitasa, cuantización, Welch, filtro adaptado, TRS, enlace y RF existen sin pantalla.
- **Estado:** hecho: pantallas para todo el motor (17 pestañas, 13–17 nuevas)

#### SS-17 · Validar con los 13 exámenes restantes

- **Tipo:** Validar
- **Qué hay que hacer:** Validados 2 de 16 PDF (uno de los 16 es copia del final 2025; quedan 13). 30 apartados: 16 cuadran, 2 no, 5 parciales, 7 no soportados). Repetir tras cada ampliación.
- **Estado:** cerrado el 2026-12-14 por decisión del usuario: corpus certificado ES-41..ES-171 (520 tests de señales en verde en el momento del cierre, gate exit 0); fuentes restantes inaccesibles documentadas como fuera del alcance certificado (UIUC HTTP 401 sin cuenta del usuario, Imperial intranet inalcanzable, Stanford EE102A SUNet SSO, China sin examen+solución en dominio oficial, Japón solo derivado/OCR ES-151/ES-152 más Meiji oficial ES-164/ES-165). Catálogos en `docs/labs/SIGNALS_EXAMENES_TANDA1.md`, `SIGNALS_EXAMENES_TANDA2.md`, `SIGNALS_EXAMENES_TANDA3.md` y `SIGNALS_EXAMENES_GLOBAL.md`. Reabrir solo si se aportan nuevas fuentes oficiales (p. ej. ficheros UIUC).

#### SS-18 · Catálogo ES de los tests

- **Tipo:** Validar
- **Qué hay que hacer:** La numeración ES del documento y la de los tests no coinciden; es07 elige sus propias portadoras (el test hace la solución); es24 no aparece en los PDF entregados.
- **Evidencia / dónde:** docs/labs/SIGNALS_LAB.md, tests/test_signals_exam_acceptance.py
- **Estado:** hecho: catálogo ES en tests (ES-01..ES-40) y §22 de SIGNALS_LAB.md

### Lógica digital (incluye CMOS)

Pantallas del rediseño:
- Logigrama, Cronogramas, Tabla de verdad → circuito, Desde una foto, Calculadoras
- Transistores (CMOS): Desde una expresión, A mano / completar, Esquema y conmutación, Tabla de verdad, Retardos, Consumo, Cronograma, Inversor (eléctrico)
- Biblioteca: 7 exámenes de Disseny Digital (QT23, QT24, QP24, QP25, QT25, QP26, Reav. QP26) con los apartados de transistores enlazados al laboratorio

| Id | Tipo | Punto | Estado |
|---|---|---|---|
| DG-1 | Fallo del motor | explain_transition explica otra transición | hecho |
| DG-2 | Falta | Lógica secuencial | en parte (UI-11, «Estados», «Tiempos» y «Asíncronos») |
| DG-3 | Falta | Minimización | hecho |
| DG-4 | Falta | Bases, Ca2, BCD/Gray y aritmética | hecho |
| DG-5 | Existe · falta conectarlo | Calculadoras en vivo | hecho |
| DG-6 | Fuera del alcance de esta fase | Logigrama desde una foto | en parte (UI-11): dibujos impresos sí; a mano alzada, poco fiable |
| DG-7 | Falta | CMOS: redes de transistores como interruptores | hecho |
| DG-8 | Falta | CMOS: retardos RC, consumo y dimensionado | hecho |
| DG-9 | Falta | CMOS: síntesis desde expresión y corrección de redes | hecho |
| DG-10 | Falta | CMOS: realimentación y oscilador en anillo | en parte |
| DG-11 | Validar | Validar CMOS contra el motor | en parte |
| DG-12 | Validar | Transcribir el resto de los exámenes de Disseny Digital | pendiente |

#### DG-1 · explain_transition explica otra transición

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** En modo delta a veces devuelve la explicación de una transición posterior de la cadena (10 de 64 en el sumador completo, 3 de 36 en su cronograma).
- **Evidencia / dónde:** Reproducido con un circuito de dos puertas (bug_g.py).
- **Estado:** hecho (2026-12-23). Se cogía el primer paso que citaba la transición, y los de las que venían detrás también la citan como causa. Ahora se coge el que la explica a ella. Comprobado en los circuitos de ejemplo y en el sumador completo, cada transición contra la puerta que mueve su red (`tests/test_explain_transition.py`)

#### DG-2 · Lógica secuencial

- **Tipo:** Falta
- **Qué hay que hacer:** Retardos o modelo con reloj, lazos que se estabilizan (hoy INVALID_CYCLE), biestables D/JK/T/SR, contadores y máquinas de estados.
- **Estado:** en parte: biestables, contadores, máquinas de estados, registros y memorias en «Estados»; simulación con retardos en Cronogramas; lazos en el logigrama. Periodo mínimo, setup, hold, desfase y sincronizadores en «Tiempos». Circuitos asíncronos en modo fundamental y contadores de rizado, con retardos y borrado asíncrono, en «Asíncronos». Latches, préstamo de tiempo y varios relojes, en «Tiempos», «Latches y varios relojes», también con latches de pulso

#### DG-3 · Minimización

- **Tipo:** Falta
- **Qué hay que hacer:** Quine-McCluskey, Karnaugh, SOP/POS, montajes NAND-NAND/NOR-NOR y corrección de tablas a mano.
- **Evidencia / dónde:** Hoy lo hace el prototipo.
- **Estado:** hecho (UI-11, «Tabla de verdad → circuito»): formas mínimas de unos y de ceros, mapa, montajes con NAND y con NOR, y corrección a mano (`tests/test_logic_table.py`, `tests/test_qml_logic_table.py`)

#### DG-4 · Bases, Ca2, BCD/Gray y aritmética

- **Tipo:** Falta
- **Qué hay que hacer:** Conversiones y operaciones en Ca2 con desbordamiento.
- **Estado:** hecho (UI-11, «Calculadoras»): bases, complemento a 2 con desbordamiento, BCD y Gray, con las cuentas columna a columna (`tests/test_logic_calcs.py`)

#### DG-5 · Calculadoras en vivo

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** Paridad, CRC, Hamming, cotas, checksum, GF(2ᵐ), familias lógicas y ADC existen; la pantalla muestra un solo resultado guardado.
- **Estado:** hecho (UI-11): las 50 calculadoras se calculan con lo que se escribe, y las dos que trabajan sobre un circuito, costes y retardo, están en el logigrama

#### DG-6 · Logigrama desde una foto

- **Tipo:** Fuera del alcance de esta fase
- **Qué hay que hacer:** Visión artificial: módulo aparte (modelo o servicio), medir fiabilidad con fotos reales. El motor ya valida y simula lo reconocido.
- **Estado:** en parte (DL-11 y UI-11): lee circuitos impresos y se corrige lo leído antes de usarlo. A mano alzada falla a menudo; para eso está calcar la foto en el logigrama. No hay medida con fotos reales de móvil

#### DG-7 · CMOS: redes de transistores como interruptores

- **Tipo:** Falta
- **Qué hay que hacer:** Redes serie-paralelo NMOS/PMOS, tabla de verdad, salida flotante (retiene carga) o en cortocircuito, transistor de paso con «1 degradado».
- **Evidencia / dónde:** Exámenes DD QT24, QT23, QP26, Reav. QP26, QP24.
- **Estado:** hecho. `domain/digital/redes_cmos.py` (`evaluar`, `tabla`).

#### DG-8 · CMOS: retardos RC, consumo y dimensionado

- **Tipo:** Falta
- **Qué hay que hacer:** R = R_s·L/W y red equivalente, C de puertas + carga, retardo por camino y peor caso; consumo C·V²·f y peor caso; W_P para igualar t_PHL y t_PLH.
- **Evidencia / dónde:** QT24 b–c, QT23 c–d, QP26 c–d, QP24 Q3, QT25 a.
- **Estado:** hecho. `redes_cmos.py` (`retardo`, `peor_retardo`, `consumo`, `peor_consumo`, `dimensionar`).

#### DG-9 · CMOS: síntesis desde expresión y corrección de redes

- **Tipo:** Falta
- **Qué hay que hacer:** Red NMOS y PMOS dual desde F, con o sin inversor, NAND-NAND/NOR-NOR, nº de transistores; corregir redes dibujadas a mano.
- **Evidencia / dónde:** QP24 Q4 (8 transistores).
- **Estado:** hecho. `application/cmos_circuit.py` (`synthesize`, `judge`).

#### DG-10 · CMOS: realimentación y oscilador en anillo

- **Tipo:** Falta
- **Qué hay que hacer:** Circuitos con lazo (oscilador en anillo, transistor de paso realimentado): periodo, conflicto de niveles.
- **Evidencia / dónde:** QT25 b–d, QP25 (no soportados).
- **Estado:** en parte. Periodo, frecuencia y consumo de un lazo que oscila, en `redes_cmos.oscila` (contra N·(t_PHL + t_PLH) y una simulación de paso fijo). Faltan los lazos con transistores de paso y el conflicto de niveles; QT25 b-d no se ha pasado porque la maqueta no trae su solución.

#### DG-11 · Validar CMOS contra el motor

- **Tipo:** Validar
- **Qué hay que hacer:** Los 18 apartados de examen CMOS se comprobaron con el modelo del prototipo (12 cuadran, 3 no cuadran por datos inconsistentes de QP26, 1 parcial, 2 no soportados). Hay que repetirlo cuando esté en el motor.
- **Estado:** en parte. Repetido con el motor en `tests/test_cmos_examenes_oficiales.py`: 16 apartados, 12 cuadran, 3 no (QP26 c1, c2 y d1: la solución usa datos distintos de los del enunciado) y 1 es parcial (QT25 a). Fuera: QT25 b-d y QP25 P1. Se copiaron de la maqueta, sin cotejar con los PDF.

#### DG-12 · Transcribir el resto de los exámenes de Disseny Digital

- **Tipo:** Validar
- **Qué hay que hacer:** En la Biblioteca solo están por apartados los problemas de transistores (CMOS). Los demás problemas de los 7 exámenes (combinacional con bloques, MOD3/BCD, secuencial, máquinas de estados…) están como PDF y no se han pasado por el motor ni comparado con la solución.
- **Estado:** pendiente

### Matemáticas

Pantallas del rediseño:
- Laboratorio de Matemáticas (calculadoras por tema), Desde una gráfica, Ejercicios generados

| Id | Tipo | Punto | Estado |
|---|---|---|---|
| MA-1 | Fallo del motor | Gráfica del área de una integral | hecho |
| MA-2 | Fallo del motor | La dificultad de los ejercicios no hace nada | hecho |
| MA-3 | Fallo del motor | El nivel de detalle no quita pasos | hecho |
| MA-4 | Fallo del motor | «pi» como respuesta da error | hecho |
| MA-5 | Existe · falta conectarlo | Calcular entradas nuevas en la pantalla | hecho |

#### MA-1 · Gráfica del área de una integral

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Para ∫₀¹ x² dx dibuja 4 puntos entre x = 0,59 y 0,78: reutiliza los puntos aleatorios de la verificación en vez de recorrer el intervalo. El valor numérico es correcto.
- **Evidencia / dónde:** src/academic_core/domain/circuits/mathlab/calculators.py:6135-6139 (_grafica_area usa V.sampled_points en vez de recorrer [low, high]).
- **Estado:** hecho. `muestreo_curva.py` recorre el intervalo entero y corta la curva donde la función no existe (`test_the_area_covers_the_interval`).

#### MA-2 · La dificultad de los ejercicios no hace nada

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Con 30 semillas en cada uno de los 7 temas, fácil, media y difícil dan el mismo enunciado.
- **Estado:** hecho. Cada tema tiene formas distintas para fácil, media y difícil (`ejercicios_formas.py`); `test_the_difficulty_changes_the_exercise` mira 6 semillas por tema.

#### MA-3 · El nivel de detalle no quita pasos

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Los 761 pasos de las 131 operaciones están en el nivel «paso»: «Resumen» solo esconde el porqué.
- **Estado:** hecho. Cada tipo de paso tiene su nivel (`trace.POR_TIPO`): «Resumen» deja el método y el resultado, «Paso a paso» añade las reglas y «Detallado» las comprobaciones (`test_the_summary_keeps_the_method`).

#### MA-4 · «pi» como respuesta da error

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Escribir pi en un ejercicio lanza un error en vez de corregirse.
- **Estado:** hecho. Se leen π, e, raíces y logaritmos como número (`test_reading_what_people_write`).

#### MA-5 · Calcular entradas nuevas en la pantalla

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** El prototipo muestra la salida real de un ejemplo por operación; en la app, cada entrada nueva debe ir al motor.
- **Estado:** hecho en la app QML: lo que se escribe va siempre al motor.

### Física

Pantallas del rediseño:
- Laboratorio de Física por dominio, Datos medidos

| Id | Tipo | Punto | Estado |
|---|---|---|---|
| FI-1 | Fallo del motor | Menús que apuntan a operaciones inexistentes | hecho |
| FI-2 | Falta | Paso a paso de verdad | hecho en los 332 ejemplos (2026-12-22) |
| FI-3 | Existe · falta conectarlo | Mostrar las gráficas | hecho en QML (sin superficies) |
| FI-4 | Fuera del alcance de esta fase | Detectar la operación desde el enunciado | parcial (QML) |

#### FI-1 · Menús que apuntan a operaciones inexistentes

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** 43 de 112 entradas dan UNKNOWN_OPERATION y 129 operaciones (p. ej. ciclo de Carnot, conducción de Fourier) no están en ningún menú.
- **Estado:** hecho: el catálogo tiene las 332 operaciones del motor, una vez cada una (`test_the_catalog_has_every_operation_once`)

#### FI-2 · Paso a paso de verdad

- **Tipo:** Falta
- **Qué hay que hacer:** Cada operación da como mucho 1 paso (194 con 1, 4 con ninguno). Matemáticas tiene una mediana de 5.
- **Estado (2026-12-22):** hecho en los 332 ejemplos: datos, fórmulas, pasos, sustituciones tomadas del cálculo, resultados y comprobación; de los bucles solo la primera vuelta. En la app QML se ven igual, con las fórmulas del paso a paso.

#### FI-3 · Mostrar las gráficas

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** 10 operaciones calculan una gráfica que el laboratorio real nunca enseña.
- **Estado:** hecho en QML para las curvas (24 operaciones); las superficies no
- **Estado (2026-12-22):** hecho: las 23 operaciones que emiten gráfica la muestran en el panel.

#### FI-4 · Detectar la operación desde el enunciado

- **Tipo:** Fuera del alcance de esta fase
- **Qué hay que hacer:** Reconocer magnitudes y unidades en texto libre y proponer operación: hoy son reglas del prototipo.
- **Estado:** parcial: `application/physics_detect.py`, con reglas propias; ver «Laboratorio de Física»

### Circuitos y electrónica

Pantallas del rediseño:
- Circuito: dibujarlo en el editor (R, C, L, fuentes, diodo, BJT, op-amp, cables, masa, nombres de nodo), subir un archivo SPICE (se dibuja solo), escribir la netlist o el enunciado; 11 circuitos típicos
- En este punto: pulsar un nodo, un par de nodos o un componente da su tensión, corriente y potencia y ofrece calcular con pasos V, I, P, Thévenin, Norton, superposición, x(t), fasores…
- Resolver: ¿qué quieres saber? (analisis_posibles) → respuestas con método, pasos, comprobaciones y teoría
- Simular y medir: punto de trabajo, barrido DC, Bode, transitorio con sondas
- Transformar: el circuito redibujado por modo (continua, media banda, pequeña señal, transitorio, Thévenin, fasores, Laplace, dos puertos, diodo por tramos), paso a paso con la regla de cada cambio y la pregunta «antes de verlo»
- Simular y medir: punto de trabajo, barrido DC, Bode, transitorio con sondas, Monte Carlo y paramétrico
- Dispositivos: punto Q de BJT y MOSFET sobre sus curvas, diodo con recta de carga, bandas de la unión PN; 74 calculadoras de dispositivos
- Analógico y filtros: diseñador de filtros Butterworth/Chebyshev en etapas Sallen-Key; 43 calculadoras
- Control: lazo T(s) libre → Routh, márgenes, lugar de las raíces, escalón; pasos de solve_estabilidad
- Medida e incertidumbre: presupuesto GUM con cualquier modelo; 22 calculadoras de medida y unidades
- Alta frecuencia: carta de Smith con trayectoria; 17 calculadoras de RF
- Energía y tecnología: convertidor DC-DC con formas de onda; 30 calculadoras de potencia, magnéticos, EMC y baterías
- Calculadoras: las 210 del motor, cada una con la salida real de un ejemplo de sus pruebas
- Sin rediseñar: importaciones; el Laboratorio virtual ya está en QML (ver «UI-12: comparación con la maqueta», «Laboratorio virtual») (los proyectos están en «Secciones de la app»)

| Id | Tipo | Punto | Estado |
|---|---|---|---|
| CI-1 | Validar | Pantallas de la app aún sin rediseñar | pendiente |
| CI-2 | Fallo del motor | resolver() con un Circuit revienta | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-3 | Falta | Op-amp ideal en la netlist | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-4 | Fallo del motor | «V1 in 0 AC 1» da 1 V de continua | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-5 | Fallo del motor | Continua con un condensador en serie: el circuito «flota» | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-6 | Fallo del motor | P(R) en circuitos no lineales devuelve la corriente | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-7 | Fallo del motor | analisis_posibles propone pedidos que luego fallan | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-8 | Fallo del motor | Amplificador BJT: propone el raíl como salida | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-9 | Fallo del motor | Zin en el nodo de la propia fuente da 0 Ω | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-10 | Fallo del motor | Respuesta con letras en F/H: el símbolo cambia de signo | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-11 | Falta | Diodo sin modelo: se pierde sin decirlo | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-12 | Falta | Resonancia: f1 y f2 aproximadas sin aviso | hecho: f1 y f2 exactas a −3 dB con cualquier Q, comprobadas en |Z| (serie y paralelo) (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`) |
| CI-14 | Falta | Dibujo automático al importar una netlist | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta») |
| CI-15 | Falta | Subir una foto o captura del circuito | pendiente |
| CI-16 | Fallo del motor | Transformar · Thévenin: el equivalente queda dibujado en paralelo | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar») |
| CI-17 | Fallo del motor | Transformar · dos puertos: se queda con la fuente independiente | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar») |
| CI-18 | Falta | Transformar · media banda con transistores | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar») |
| CI-19 | Falta | Transformar · fasores sin impedancias ni fasores | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar») |
| CI-20 | Fallo del motor | Transformar · los textos usan los nombres internos del importador | hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar») |
| CI-21 | Fallo del motor | Calculadoras de RF: «» en resultados y pasos | hecho: los complejos se escriben «a + jb»; probado en las cinco calculadoras (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`) |
| CI-22 | Fallo del motor | «1M» significa mega en las calculadoras y mili en una netlist, sin aviso | hecho: aviso en Resolver, «Simular y medir» y Laboratorio virtual cuando una R lleva «M»; el valor no se cambia (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`) |
| CI-23 | Falta | Calculadoras: dos sin ejemplo ejecutable | hecho: `fiabilidad` acepta listas y `polos-inferiores` tiene ejemplo. Al probarlo salió un fallo: con la entrada escrita `AC 1` daba un corte falso (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`) |
| CI-24 | Existe · falta conectarlo | Pestañas nuevas de electrónica: entrada libre por el motor | parcial 2026-12-23 |
| CI-13 | Falta | Exámenes de circuitos para la Biblioteca | pendiente |

#### CI-1 · Pantallas de la app aún sin rediseñar

- **Tipo:** Validar
- **Qué hay que hacer:** El prototipo ya tiene Resolver (esquema, netlist o enunciado → qué quieres saber → pasos del motor), Simular y medir (punto de trabajo, barrido DC, Bode, transitorio con sondas) y Calculadoras (las 210). Falta rediseñar y auditar contra el motor: Transformar (los 10–11 modos de dibujo dinámico), Control (bloques, lugar de raíces, Nyquist), Monte Carlo y peor caso, importar KiCad/LTspice/Falstad, proyectos.
- **Evidencia / dónde:** docs/labs/CIRCUITS_GUIA_USUARIO.md; src/academic_core/ui/circuits.py, schematic.py, simulation.py, lab_view.py
- **Estado:** pendiente

#### CI-2 · resolver() con un Circuit revienta

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** El docstring dice que acepta una netlist o un Circuit, pero con un Circuit lanza ValueError («not enough values to unpack (expected 3, got 2)»): _circuito devuelve (c, []) y el llamador espera (c, avisos, renombrados). Es la vía que necesita el editor de esquemas (y los op-amp ideales, que solo se pueden meter por código). Repro: resolver(parse_spice(net)[0], "V(b)").
- **Evidencia / dónde:** src/academic_core/domain/circuits/circuits/resolutor.py:222-224 (return c, []) frente a :296 (c, avisos, ren = _circuito(circuito))
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-3 · Op-amp ideal en la netlist

- **Tipo:** Falta
- **Qué hay que hacer:** No hay forma de escribir un op-amp ideal en texto: una línea «O1 + − o» acaba en LTRA o en «el macromodelo de op-amp no es ideal», y el resolutor no lo ve. Los exámenes de Teoria de Circuits con op-amp (R24-P4 Sallen-Key, F1314-P4, F1920-P5…) solo se resuelven porque el test añade Component("O") a mano. La entrada libre (netlist, enunciado, esquema) lo necesita: sintaxis propia documentada (p. ej. «O1 p n out» con 3 nodos) o subcircuito X con modelo ideal, aceptada también por analisis_posibles.
- **Evidencia / dónde:** spice.py:811-813 y :867-868; tests/test_circuits_examenes_tc_resueltos.py:135-140 (red(..., opamps)); la maqueta usa E con ganancia 10⁶ como sustituto
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-4 · «V1 in 0 AC 1» da 1 V de continua

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** En SPICE una fuente con solo AC vale 0 V en continua. El lector pone value = 1 V, así que el punto de trabajo y V, I, P en continua salen mal: «V1 in 0 AC 1 / R1 in out 1k / R2 out 0 1k» da V(in) = 1 V, V(out) = 0,5 V (deberían ser 0); en el amplificador BJT y en el RLC, Q dice V(in) = 1 V. Con «DC 0 AC 1» sale bien.
- **Evidencia / dónde:** parse_spice: Component.value = 1 con parameters.ac_mag = 1 para «V1 in 0 AC 1»; resolutor.resolver(...,"V(in), V(out)")
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-5 · Continua con un condensador en serie: el circuito «flota»

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** «V1 in 0 10 / R1 in out 1k / C1 out 0 1u» y V(out), V(in), I(R1), I(V1), P(R1), P(V1) lanzan FloatingCircuitError «fuente y R sin malla común». Al abrir el C, R1 queda colgando: debería llevar 0 A y dar V(out) = 10 V. Lo mismo en «V1 in 0 5 / C1 in a 1u / R1 a 0 1k». Son 6 de las 15 opciones que analisis_posibles propone para el RC.
- **Evidencia / dónde:** resolutor.py:1044-1065 (_equivalente_continua) → metodo_reduccion.py:304 (_directa)
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-6 · P(R) en circuitos no lineales devuelve la corriente

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Con diodos o transistores, P(R1) responde con la corriente en amperios: diodo + R da P(R1) = «0.00430711 A» (la potencia es 18,55 mW); en el emisor común P(RB1), P(RB2), P(RC), P(RE) también salen en A. La rama del punto de trabajo trata P igual que I.
- **Evidencia / dónde:** resolutor.py:400-406 (corr = q["corrientes"] … f"{…:.6g} A")
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-7 · analisis_posibles propone pedidos que luego fallan

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Ofrece Norton(n,0) en nodos fijados por una fuente de tensión ideal (Rth = 0: «Norton equivalent is not representable…») en 9 de los 11 circuitos del anexo; en el RLC serie propone x(C1) (decimal.Overflow) y x(L1) (InvarianteRota); en el RC y en el RC paso alto, los 6 de CI-5 en cada uno. Debe proponer solo lo que el motor resuelve o responder con el motivo («no existe: Rth = 0»).
- **Evidencia / dónde:** resolutor.py:1314 (analisis_posibles); resolver(net, pedido) con cada pedido propuesto en los 11 circuitos del anexo: 189 opciones, 26 fallan
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-8 · Amplificador BJT: propone el raíl como salida

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** En el emisor común (VCC, divisor de base, RC, RE con CE, C de acoplo) dice «salida probable vcc» y propone Av(in,vcc) y Zout(vcc,0), que valen 0. La salida es el colector (c) o el nodo tras el condensador de salida.
- **Evidencia / dónde:** resolutor.py:1314 (salida probable); analisis_posibles(net_bjt)["salida"] = "vcc"
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-9 · Zin en el nodo de la propia fuente da 0 Ω

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Zin(in,0)@1kHz en el RLC serie responde 0 ∠ 0° Ω: la fuente ideal queda en paralelo. Para la impedancia de entrada hay que retirar la fuente de señal (en el BJT, Zin(b,0) sí sale bien, 1698 ∠ −3,43° Ω, porque b no es el nodo de la fuente). Valor esperado en el RLC: 1,012 kΩ ∠ −8,69° (cálculo de la maqueta).
- **Evidencia / dónde:** resolutor.py:1156-1210 (_medidas_ps)
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-10 · Respuesta con letras en F/H: el símbolo cambia de signo

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Al leer SPICE, F y H se guardan con la ganancia negada (convenio canónico). Con simbolos={"F1": "K"}, el resultado usa K como −β: F1213-P3 da (1−K)·RCs/(…(3−K)…) y la oficial es (1+K)·RCs/(R²C²s² + (3+K)RCs + 1). Con K = 2 numérico coincide. Avisar o conservar el signo del símbolo.
- **Evidencia / dónde:** tests/test_circuits_examenes_tc_resueltos.py:276-286 (comentario del test); resolver(net, "H(in,x)", {"F1": "K"})
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-11 · Diodo sin modelo: se pierde sin decirlo

- **Tipo:** Falta
- **Qué hay que hacer:** «D1 b 0» (sin nombre de modelo) se ignora como línea incompleta; analisis_posibles lo clasifica como red resistiva y resolver falla con «fuente y R sin malla común». Usar un modelo por defecto (Is = 1e-14) o rechazar diciendo que falta el modelo.
- **Evidencia / dónde:** parse_spice: ignoradas = [("D1 b 0", "línea incompleta")]
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-12 · Resonancia: f1 y f2 aproximadas sin aviso

- **Tipo:** Falta
- **Qué hay que hacer:** CI-CALC-resonancia da f1, f2 = f0 ∓ BW/2 (banda estrecha) aunque Q sea bajo. Con R = 10 Ω, L = 1 mH, C = 1 µF (Q = 3,16) da 4237,1 y 5828,7 Hz; las exactas son 4299,7 y 5891,3 Hz (1,5 % de error). La validez lo declara, pero conviene dar las exactas o avisar si Q < 10.
- **Evidencia / dónde:** calc_ac.py:427 (f1, f2 = f0 - bw / 2, f0 + bw / 2)
- **Estado:** hecho: f1 y f2 exactas a −3 dB con cualquier Q, comprobadas en |Z| (serie y paralelo) (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`)

#### CI-14 · Dibujo automático al importar una netlist

- **Tipo:** Falta
- **Qué hay que hacer:** Una netlist SPICE no trae posiciones. Hoy application.schematic.layout coloca cada componente en una rejilla de 5 columnas, sin cables, así que un circuito subido no se lee como esquema. Hace falta una colocación legible (nodos en fila, masa abajo, ramas a masa colgando, el resto en arcos, con cables) que el editor pueda seguir editando; al cambiar solo valores, conservar el dibujo. La maqueta lo hace con esa heurística para redes de 2 terminales; transistores, op-amp y dependientes quedan en vista de nodos.
- **Evidencia / dónde:** src/academic_core/application/schematic.py:105-123 (layout: rejilla de 5 columnas)
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta»)

#### CI-15 · Subir una foto o captura del circuito

- **Tipo:** Falta
- **Qué hay que hacer:** Para trabajar un ejercicio en papel o en PDF, el alumno querrá subir la imagen del esquema y obtener la netlist, para revisarla antes de resolver. No existe en el motor de circuitos (sí se importan SPICE, KiCad, LTspice y Falstad). Debe fallar cerrado: proponer la lectura y pedir confirmación, nunca resolver una lectura sin revisar.
- **Evidencia / dónde:** application/circuits.py:1156-1183 (importar_spice/kicad/ltspice/falstad); ningún importador de imagen en domain/circuits/circuits
- **Estado:** pendiente

#### CI-16 · Transformar · Thévenin: el equivalente queda dibujado en paralelo

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** El último estado de dibujo.pasos(c,"thevenin",polo_a,polo_b) pone la fuente y la resistencia entre los mismos dos nodos (V1 b–0 = Vth y R1 b–0 = Rth): una fuente ideal en paralelo con Rth, que no es el equivalente (Rth no hace nada). Debe ser Vth en serie con Rth hasta el puerto (un nodo interno). Los valores Vth y Rth sí son correctos (divisor 4 V y 3,333 kΩ; red con dos fuentes 7,5 V y 1 kΩ, comprobados a mano y con la maqueta). Las potencias que da ese paso (R1 0,0048 W, V1 −0,0048 W) son las del circuito en paralelo, no las del equivalente cargado.
- **Evidencia / dónde:** dibujo.py a_thevenin (:1051) · repro: pasos(_circuito("V1 a 0 12\nR1 a b 10k\nR2 b 0 5k")[0],"thevenin",polo_a="b",polo_b="0")[-1].circuito
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar»)

#### CI-17 · Transformar · dos puertos: se queda con la fuente independiente

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Con el RC paso alto (V1 in 0 AC 1, C1 in out 100n, R1 out 0 10k) y puertos in/0 → out/0 a 1 kHz, la matriz z sale con z11 = z12 = z21 = 0 y z22 = 247,0 − j1552 Ω (R ∥ Z_C): la fuente V1 sigue conectada y cortocircuita la puerta 1. Para un cuadripolo hay que anular las fuentes independientes (o rechazar el caso diciendo por qué). Lo correcto aquí: z11 = R + 1/(jωC), z12 = z21 = z22 = R.
- **Evidencia / dónde:** dibujo.py a_dos_puertos (:1319) · datos["valores"] del último paso
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar»)

#### CI-18 · Transformar · media banda con transistores

- **Tipo:** Falta
- **Qué hay que hacer:** a_media_banda rechaza cualquier circuito con un BJT («Q1 (Q) pide su incremental: usa el modo pequena_senal»), justo el caso de uso (amplificador en emisor común). Y pequena_senal deja los condensadores de acoplo y desacoplo como están (C1, CE a 1 kHz) en vez de cortocircuitarlos en media banda. Hace falta el circuito de media banda completo: C de acoplo/desacoplo en corto, fuentes DC a tierra AC y el transistor por su incremental, en una sola secuencia de pasos.
- **Evidencia / dónde:** dibujo.py a_media_banda (:382), a_pequena_senal (:701); circuito «bjt» del anexo
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar»)

#### CI-19 · Transformar · fasores sin impedancias ni fasores

- **Tipo:** Falta
- **Qué hay que hacer:** El modo fasores no hace ninguna sustitución ni anota nada: el resultado solo trae f y el convenio. Para enseñar el circuito fasorial hace falta Z de cada elemento (R, −j/(ωC), +jωL) y el fasor de cada fuente; la maqueta ya los pinta con sus propias reglas, sin el motor.
- **Evidencia / dónde:** dibujo.py a_fasores (:1112); pasos de rc, rcpa y rlc
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar»)

#### CI-20 · Transformar · los textos usan los nombres internos del importador

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Títulos, motivos y preguntas de dibujo.pasos dicen «V9200: fuente DC → tierra AC» o «Q1: BJT → R9101 + G9102» aunque el alumno escribió VCC, RB1…; los elementos nuevos (rπ, gm·vπ, rd, la fuente de la condición inicial) tampoco tienen nombre legible. El importador ya devuelve los renombrados: hay que usarlos en el texto y dar nombre a lo que crea cada sustitución.
- **Evidencia / dónde:** resolutor._circuito devuelve renombrados; dibujo.pasos no los usa
- **Estado:** hecho 2026-12-22 (ver «UI-12: comparación con la maqueta», «Transformar»)

#### CI-21 · Calculadoras de RF: «» en resultados y pasos

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** La clase de complejos interna no tiene representación de texto. linea-inversa, doble-stub, onda-plana, amplificador-rf y oscilador-rf devuelven en valor objetos Z (sin str legible) y escriben en sus pasos cosas como «Z_g = ». Hace falta __str__/__format__ (a + jb con unidades) y devolver números en el resultado.
- **Evidencia / dónde:** src/academic_core/domain/circuits/circuits/_complejos.py:11 (class Z sin __repr__)
- **Estado:** hecho: los complejos se escriben «a + jb»; probado en las cinco calculadoras (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`)

#### CI-22 · «1M» significa mega en las calculadoras y mili en una netlist, sin aviso

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** En calcular("mos-q", r1="1M", …) 1M son 10⁶ Ω; en resolver("V1 a 0 10\nR1 a b 1M\nR2 b 0 1M", "I(R1)") son 10⁻³ Ω (regla SPICE) y responde 5000 A sin avisar. Un alumno que escribe 1M en los dos sitios obtiene dos circuitos distintos. Al menos un aviso cuando un valor en M da un resultado absurdo o cuando la misma entrada se lee distinto según la vía; mejor una sola convención con MEG explícito.
- **Evidencia / dónde:** resolutor.resolver (lector SPICE) frente a calc_dispositivos.calc_mos_q (lector de magnitudes)
- **Estado:** hecho: aviso en Resolver, «Simular y medir» y Laboratorio virtual cuando una R lleva «M»; el valor no se cambia (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`)

#### CI-23 · Calculadoras: dos sin ejemplo ejecutable

- **Tipo:** Falta
- **Qué hay que hacer:** polos-inferiores no se llama en ninguna prueba (no hay un caso con el que enseñar su salida). fiabilidad solo acepta su estructura como tuplas: con listas (lo que llega de una interfaz o de JSON) falla con TypeError «unhashable type: list». Añadir un caso a las pruebas de la primera y aceptar listas en la segunda.
- **Evidencia / dónde:** resolutor.calcular("fiabilidad", estructura=["serie",["a","b"]], lambdas={"a":100,"b":50}, t="8760")
- **Estado:** hecho: `fiabilidad` acepta listas y `polos-inferiores` tiene ejemplo. Al probarlo salió un fallo: con la entrada escrita `AC 1` daba un corte falso (`tests/test_circuits_pendientes_ci12_ci21_ci22_ci23.py`)

#### CI-24 · Pestañas nuevas de electrónica: entrada libre por el motor

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** El prototipo trae Transformar, Dispositivos, Analógico y filtros, Control, Medida e incertidumbre, Alta frecuencia y Energía. Con datos nuevos calcula la maqueta; la app debe llamar al motor: dibujo.pasos (Transformar, cualquier circuito); curvas y punto Q de diodo/BJT/MOS sobre la netlist (calc_bjt_polarizacion, calc_mos_q, solve del diodo) y diagrama_bandas con cualquier dopado y tensión; diseño de filtros por etapas (filtros_aprox, filtros_opamp, diseno_banda) con su Bode; solve_estabilidad con LGR dibujable (hoy da asíntotas, rupturas y cruces, no las ramas); evaluate_gum con cualquier modelo; trayectoria_smith y la adaptación; el convertidor DC-DC con sus formas de onda; sim_mc y sim_parametrico en Simular y medir. Las 210 calculadoras ya se pueden llamar con calcular(); lo que falta es devolver salidas uniformes (números, no objetos) para pintarlas.
- **Evidencia / dónde:** Contraste de la maqueta con el motor en los ejemplos: bjt-q, bjt-polarizacion, zener, mos-q, orden-filtro, sallen-key, dcdc (todas las salidas coinciden); solve_estabilidad en 4 lazos (diagnóstico, MF y K crítica coinciden); evaluate_gum (u_c, k, U coinciden); trayectoria_smith (Γ en βl = 45° coincide); Transformar: mismas sustituciones que dibujo.pasos en 26 de 31 combinaciones circuito × modo (las 5 restantes: fasores, por CI-19, y Laplace con «AC 1», por CI-4; en media banda con BJT ninguno sustituye nada porque el motor no lo admite, CI-18); rd, rπ, gm, Vth y Rth coinciden donde se comparan. Nada de esto prueba las pestañas con otros datos.
- **Estado:** parcial 2026-12-23: Transformar, Simular y medir, Dispositivos, Analógico y filtros, Control, Medida e incertidumbre, Alta frecuencia, Energía y Calculadoras ya llaman al motor (ver «UI-12: comparación con la maqueta»)

#### CI-13 · Exámenes de circuitos para la Biblioteca

- **Tipo:** Falta
- **Qué hay que hacer:** Hay 101 grupos de exámenes UPC transcritos y comparados (51 coinciden, 30 discrepancias declaradas, 20 parciales), pero los PDF son material local y no están en el repositorio. Sin ellos no se puede montar «examen con herramientas» como en Señales o Disseny Digital. Además, los que usan op-amp necesitan CI-3 para abrirse desde la netlist.
- **Evidencia / dónde:** docs/labs/CIRCUITS_UPC_CATALOGO.md; tests/test_circuits_examenes_tc_resueltos.py (cabecera: datos local-only, SHA-256)
- **Estado:** pendiente

### Aeroespacial (Telecomunicació Espacial)

Pantallas del rediseño:
- Órbitas: cuerpo y radio, órbita por altitudes, (a, e) o periodo, tiempo, J2, paso a paso
- Maniobras y lanzamiento: Hohmann, cambio de plano, ecuación del cohete
- Cobertura y visibilidad: cobertura según elevación, apuntamiento a un GEO, traza en tierra
- Balance de enlace: subida, bajada y transpondedor transparente, diagrama de niveles, Friis, margen, Rb máx., Ptx mín.

| Id | Tipo | Punto | Estado |
|---|---|---|---|
| AE-1 | Fallo del motor | C/N₀ y G/T no restan L_rx | resuelto (2026-12-20) |
| AE-2 | Falta | Propagar la órbita en el tiempo | hecho |
| AE-3 | Falta | Órbita desde a y e o desde el periodo | hecho |
| AE-4 | Falta | Maniobras: Hohmann, cambio de plano y cohete | hecho |
| AE-5 | Falta | Perturbación J2 y órbitas especiales | hecho para la Tierra |
| AE-6 | Falta | Cobertura, visibilidad y traza en tierra | en parte |
| AE-7 | Falta | Otros cuerpos centrales | hecho |
| AE-8 | Falta | Convenciones seleccionables | en parte |
| AE-9 | Falta | Balance con plato, NF y cascada | hecho |
| AE-10 | Falta | Pasos del balance de enlace (traza E0) | hecho |
| AE-11 | Existe · falta conectarlo | Servicio de aplicación aeroespacial | hecho |
| AE-12 | Existe · falta conectarlo | Unificar los tres balances de enlace | resuelto (2026-12-20) |
| AE-13 | Fuera del alcance de esta fase | Lluvia, gases y ruido de cielo según la UIT | hecho |
| AE-14 | Validar | Validar con problemas resueltos oficiales | en parte |

#### AE-1 · C/N₀ y G/T no restan L_rx

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** satcom.link.g_over_t_dbk llama a la G/T de noise.py sin restar lrx_db, aunque el docstring del módulo y de la función dicen G/T = Grx − Lrx − 10log Tsys. received_power_dbw sí resta Lrx, así que C/N₀ ≠ C − N₀ cuando Lrx > 0. Los tests de satcom solo usan lrx_db = 0, por eso no lo detectan. Arreglar y añadir un test con Lrx ≠ 0 (C/N₀ debe bajar dB a dB con Lrx).
- **Evidencia / dónde:** src/academic_core/domain/circuits/satcom/link.py:217-221. Ejemplo: Ptx 100 W, Gtx 34 dBi, Ltx 1 dB, 12 GHz, 38 000 km, Grx 40 dBi, Tsys 150 K: con Lrx = 0, 3 y 10 dB el motor da C/N₀ = 94,21 dBHz las tres veces, mientras que C − N₀ = 94,21 / 91,21 / 84,21. Pantalla Balance de enlace: con el ejemplo por defecto (Lrx 0,5 dB) G/T, C/N₀ y Eb/N₀ difieren 0,5 dB del motor, y el C/N₀ total del transpondedor 0,29 dB.
- **Estado:** resuelto el 2026-12-20 (rama `claude/modest-heisenberg-2ash32`, verificación local, sin CI). Se corrige el código, no el docstring, porque la especificación del módulo y la de la función dicen G/T = Grx − Lrx − 10·log10 Tsys: `g_over_t_dbk` resta ahora `leg.lrx_db`. `tests/test_satcom_friis_gt_contract.py` pasa el ejemplo de arriba por el motor y obtiene C/N₀ = 94,21 / 91,21 / 84,21 dBHz con Lrx = 0 / 3 / 10 dB, igual a la forma cerrada y a C − N₀. Pantalla Balance de enlace (2026-12-21): `tests/test_satcom_maqueta_link_budget.py` ejecuta la maqueta `docs/ux/maqueta/proto.html` con Playwright y pasa sus enlaces de bajada y subida por el motor; G/T, C/N₀, Eb/N₀, Prx y el C/N₀ total del transpondedor coinciden dentro de 1e-5 dB, y al revertir AE-1 la prueba falla. Se contrasta la maqueta HTML, no la aplicación Qt real.

#### AE-2 · Propagar la órbita en el tiempo

- **Tipo:** Falta
- **Qué hay que hacer:** Posición y velocidad en el instante t: M = n·t → E (Kepler, ya existe) → ν → r, v, ángulo de trayectoria; y elementos clásicos ↔ vector de estado (r, v). Pantalla Órbitas: deslizador de tiempo, tabla del instante y curvas de altitud y velocidad en una vuelta.
- **Evidencia / dónde:** AEROSPACE_LAB.md L1, L2, L12. kepler.py solo tiene las conversiones E↔M↔ν sueltas.
- **Estado:** hecho: `domain/circuits/orbital/state_vector.py` y `orbit_state.py`; en «Órbitas», deslizador de tiempo y curvas (`tests/test_qml_orbit.py`).

#### AE-3 · Órbita desde a y e o desde el periodo

- **Tipo:** Falta
- **Qué hay que hacer:** Construir la órbita completa (rp, ra, a, e, b, T, vp, va, ε, h, v_esc) desde cualquiera de las tres entradas: altitudes, (a, e) o T. Rechazar perigeo bajo la superficie y e ∉ [0, 1). Hoy hay funciones sueltas y la composición vive en ui/aerospace.py (OrbitPanel.solve/solve_ellipse).
- **Evidencia / dónde:** AEROSPACE_LAB.md H3, L28.
- **Estado:** hecho: `domain/circuits/orbital/orbit_design.py`; en «Órbitas» se entra por altitudes, (a, e) o periodo (`tests/test_qml_orbit.py`).

#### AE-4 · Maniobras: Hohmann, cambio de plano y cohete

- **Tipo:** Falta
- **Qué hay que hacer:** Δv₁, Δv₂, Δv total y duración de Hohmann entre dos circulares; cambio de plano combinado en el apogeo (ley del coseno) y comparación con girar en la órbita baja; ecuación de Tsiolkovsky en los dos sentidos (Δv ↔ masa de propulsante). Pantalla Maniobras y lanzamiento.
- **Evidencia / dónde:** AEROSPACE_LAB.md L3, L10.
- **Estado:** hecho: `domain/circuits/orbital/maneuvers.py` y `rocket.py`; pantalla «Maniobras y lanzamiento», también con bielíptica (`tests/test_qml_orbit.py`).

#### AE-5 · Perturbación J2 y órbitas especiales

- **Tipo:** Falta
- **Qué hay que hacer:** dΩ/dt y dω/dt seculares por J2, comprobación de sol-síncrona (y la inclinación necesaria, o que es imposible con ese semieje) e inclinación crítica 63,4°. Pantalla Órbitas, tarjeta «Perturbación J2».
- **Evidencia / dónde:** AEROSPACE_LAB.md L4, L9.
- **Estado:** hecho para la Tierra: `domain/circuits/orbital/orbit_state.py` (`j2_rates`) y `orbit_design.py` (`sun_synchronous_inclination`); en «Órbitas». La Luna y Marte no llevan J2 en la pantalla.

#### AE-6 · Cobertura, visibilidad y traza en tierra

- **Tipo:** Falta
- **Qué hay que hacer:** Ángulo nadir, ángulo central, radio y superficie de cobertura y distancia oblicua según la elevación mínima; apuntamiento a un GEO desde una estación (elevación, acimut, distancia, retardo); traza en tierra con la rotación terrestre y los tramos visibles desde la estación. Después: ventanas de paso y Doppler. Pantalla Cobertura y visibilidad.
- **Evidencia / dónde:** AEROSPACE_LAB.md L5, L6, L7, L26.
- **Estado:** en parte: cobertura, apuntamiento a un GEO y traza en tierra, en el motor (`domain/circuits/orbital/ground.py`) y en «Cobertura y visibilidad». Ventanas de paso y Doppler no están en la pantalla.

#### AE-7 · Otros cuerpos centrales

- **Tipo:** Falta
- **Qué hay que hacer:** Presets de Luna y Marte (R, μ, día, J2) con su procedencia, como el de la Tierra. La pantalla Órbitas ya los ofrece.
- **Evidencia / dónde:** AEROSPACE_LAB.md L11; bodies.py solo tiene EARTH.
- **Estado:** hecho: `domain/circuits/orbital/bodies.py`; la Luna y Marte se eligen en «Órbitas».

#### AE-8 · Convenciones seleccionables

- **Tipo:** Falta
- **Qué hay que hacer:** Radio terrestre medio (6 371 km, el del motor) o ecuatorial (6 378,137 km) y día sidéreo, declarados en el resultado. Con el radio medio la altitud GEO sale 35 793 km y no 35 786 km.
- **Evidencia / dónde:** AEROSPACE_LAB.md H1, H2.
- **Estado:** en parte: radio medio o ecuatorial en «Órbitas». «Cobertura» usa siempre el medio, y el día sidéreo solo está como ejemplo.

#### AE-9 · Balance con plato, NF y cascada

- **Tipo:** Falta
- **Qué hay que hacer:** El balance debe aceptar antena por ganancia o por (D, η) en tx y rx (ya existe en Antenna), la cascada de Friis con T o con NF por etapa (hoy solo T; NF→T = 290·(F−1)), la Rb máxima, la Ptx mínima para un margen y el C/N₀ de extremo a extremo de un transpondedor transparente. Casi todo existe en satcom; falta exponerlo junto y aceptar NF.
- **Evidencia / dónde:** satcom/noise.py friis_temperature (solo T); synthesis.py (max_rb_bps, min_ptx_w, bent_pipe_cn0_dbhz).
- **Estado:** hecho: `satcom/link_problems.py` y `noise.py`; en «Balance de enlace», plato, NF o T por etapa, Rb máxima, Ptx mínima y transpondedor transparente (`tests/test_qml_orbit.py`).

#### AE-10 · Pasos del balance de enlace (traza E0)

- **Tipo:** Falta
- **Qué hay que hacer:** explain_satcom con los pasos que muestra la pantalla: PIRE, pérdida en espacio libre con λ, G/T, C/N₀, Eb/N₀ y margen, cada uno con la fórmula y los números, y una comprobación independiente (p. ej. C − N₀ = C/N₀).
- **Evidencia / dónde:** AEROSPACE_LAB.md L13; solo existe la traza de órbitas (domain/execution/orbital.py).
- **Estado:** hecho el 2026-12-24: la pantalla saca sus pasos de la traza (`application/aero_link_steps.py`), con fórmula, números y la comprobación por G/T; también en extremo a extremo. La traza está en `domain/execution/linkbudget.py` (`tests/test_aero_e0_enlace.py`).

#### AE-11 · Servicio de aplicación aeroespacial

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** La UI no debe calcular: crear un servicio (como los de los otros laboratorios) que reciba la entrada de cada pantalla y devuelva el resultado del motor con sus pasos. Hoy AcademicApp no expone nada de orbital ni de satcom y satcom no tiene ningún consumidor fuera de sus tests.
- **Evidencia / dónde:** AEROSPACE_LAB.md §2.5, L28.
- **Estado:** hecho el 2026-12-24: `application/aero_orbits.py`, `aero_maneuvers.py`, `aero_coverage.py`, `aero_link.py` y `aero_propagation.py`. Una prueba de `tests/test_qml_orbit.py` falla si un puente vuelve a llamar al dominio. La app de widgets (`ui/aerospace.py`) sigue como estaba.

#### AE-12 · Unificar los tres balances de enlace

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** Hay tres implementaciones de balance o cascada de ruido: satcom (Decimal), signals/trs_noise_link.py (float: compute_friis_cascade, compute_link_budget, compute_free_space_path_loss) y circuits/rf_sistemas.calc_ruido_rf (etapas con NF). Decidir cuál es la canónica y que las otras la reutilicen, comprobando que dan lo mismo.
- **Evidencia / dónde:** src/academic_core/domain/signals/trs_noise_link.py:73-172; src/academic_core/domain/circuits/circuits/rf_sistemas.py:274.
- **Estado:** resuelto el 2026-12-20 (verificación local, sin CI). La canónica es satcom, que es Decimal.
  - Hay un único motor de cascada en forma de factor de ruido: `satcom.noise.friis_noise_factor`, para 1..64 etapas, con F ≥ 1 y G > 0. Lo usan `rf_sistemas.calc_ruido_rf`, que antes tenía su Friis en float, y `trs_noise_link.compute_friis_cascade`.
  - La FSPL única es `satcom.link.free_space_path_loss_db`. La usan `fspl_db`, `link_problems` y `link_diagram`.
  - `trs_noise_link` delega además EIRP, Prx, G/T y kTB desde SIG-GAP-07.
  - Pruebas:
    - `tests/test_satcom_friis_gt_contract.py`: `friis_noise_factor` frente a `friis_temperature` y frente a la forma cerrada, a 60 dígitos; comprobación AST de que `rf_sistemas` usa el motor; sello VERIFICADO.
    - `tests/test_signals_lab_boundaries.py`: contraste de Signals, satcom y `rf_sistemas`.
  - Revisados y **no** duplicados:
    - `execution/linkbudget.py` es una traza E0 de `link_problems.statement_link_budget`, con un segundo camino de comprobación deliberado;
    - `orbital/system_model.py` solo consume el margen del enlace.

#### AE-13 · Lluvia, gases y ruido de cielo según la UIT

- **Tipo:** Fuera del alcance de esta fase
- **Qué hay que hacer:** Hoy la lluvia y los gases se escriben a mano en dB. Calcularlos (P.838/P.618/P.676) y la temperatura de cielo con lluvia es de la siguiente fase; la pantalla no los necesita para funcionar.
- **Evidencia / dónde:** AEROSPACE_LAB.md L14-L17.
- **Estado:** hecho el 2026-12-24. Con el clima escrito, lluvia y gases (`application/aero_propagation.py`). Con los mapas de la UIT, además nubes, centelleo y el R0,01 del sitio, todo junto por P.618 § 2.5 (`application/aero_maps.py`); los mapas (unos 820 MB, 195 en disco) se descargan de itu.int al pedirlo y se comprueba su huella. Límites con mapas: 4-55 GHz, elevación de 5° o más, disponibilidad del 95 al 99,999 %, año medio y no mes a mes; la altura de la estación se escribe. El ruido que añade la lluvia se suma a Tsys si se dice que la dada es con cielo despejado.

#### AE-14 · Validar con problemas resueltos oficiales

- **Tipo:** Validar
- **Qué hay que hacer:** No hay exámenes de Telecomunicació Espacial en el repositorio ni en OneDrive (AEROSPACE_LAB.md §0.2). Para cumplir la regla 11 hacen falta problemas con solución oficial (exámenes de la asignatura o ejemplos resueltos de Maral-Bousquet / Pratt): pedirlos y pasarlos por el motor.
- **Evidencia / dónde:** AGENTS.md regla 11.
- **Estado:** en parte: hay problemas oficiales pasados por el motor en `docs/labs/AEROSPACE_VALIDACION_OFICIAL.md`; el laboratorio sigue sin certificar. No hay exámenes de la asignatura.

### Secciones de la app (no son laboratorios)

Pantallas del rediseño:
- Buscar (Ctrl+K): paleta para buscar o ir a cualquier parte, con recientes, acciones y teclado
- Proyectos: lista por estado, ficha con hitos, notas y enlaces, circuitos con historial y comparación de versiones, adjuntos por clase con sha256, proyecto nuevo
- Informes y exportación: informe de práctica (PDF, HTML, Markdown, LaTeX) con la salida real del motor y secciones opcionales; paso a paso por modo (SVG, PDF, GIF, MP4) con la duración de cada paso; netlist de ngspice y lista de materiales
- Proyectos (personalizar): pestañas Tareas (tablero por hacer, en curso, hecho), Checklist de entrega, Archivos (banco con subida, miniaturas, vista previa, etiquetas, portada, usar en el informe) y Personalizar (datos, miembros, icono, color, portada, pestañas visibles)
- Informes: «Lo que piden» (subir el PDF del enunciado, lista de apartados con su estado, montar el informe desde el enunciado, numerar como el enunciado, páginas máximas y nombre del fichero) y «Personalizar diseño» (fuente, colores, márgenes, cabecera, pie, portada, índice, tablas, leyendas, código; guardar, exportar e importar diseños; diseño en blanco)
- Informes con diseño: elegir entre 4 diseños sacados de informes reales del alumno (Lliurament, Memòria, Estudi previ, Pràctica CEM), idioma, portada, índice paginado, secciones propias con figuras y código, vista previa A4 paginada, imprimir a PDF y descargar HTML
- Ajustes: apariencia, perfil, informes, proyectos, repaso, búsqueda, atajos, datos, componentes y acerca de
- Practicar › Cuaderno de errores: fallos con tu respuesta, la correcta y su fuente, el paso donde te separaste, el motivo del corrector y la opción de rehacer con comprobación de unidades y tolerancia

| Id | Tipo | Punto | Estado |
|---|---|---|---|
| NX-1 | Existe · falta conectarlo | Buscar (Ctrl+K): indexar todo lo que la maqueta encuentra | hecho en QML |
| NX-2 | Falta | Proyectos: una vista que junte el proyecto de asignatura y el de Circuitos | parcial: vista única hecha; «Guardar en el proyecto» no |
| NX-3 | Fallo del motor | Informe de práctica: textos ilegibles en Netlist y Pasos de transformación | hecho 2026-12-24 |
| NX-4 | Validar | Informe en LaTeX: ¿compila con ∠, ₀ y ⁻? | hecho 2026-12-24 |
| NX-5 | Falta | Cuaderno de errores: juntar los fallos corregidos de toda la app | parcial |
| NX-6 | Existe · falta conectarlo | Informes y exportación fuera de Circuitos; medidas y simulación en el informe | en parte 2026-12-24 |
| NX-7 | Falta | Informes con diseño (plantillas): portada, índice paginado, cabecera, pie, numeración y leyendas | hecho en QML |
| NX-8 | Falta | Proyecto personalizable: tareas, checklist de entrega, miembros, portada, color y pestañas | hecho en QML |
| NX-9 | Falta | Banco de archivos del proyecto con vista previa y etiquetas | parcial: banco hecho; sin colores de código ni «usar en el informe» |
| NX-10 | Falta | Ajustes nuevos: perfil, informes, proyectos, repaso, búsqueda; densidad y animaciones | hecho en QML |
| NX-11 | Falta | Leer el enunciado de la práctica y comprobar el informe contra lo que piden | parcial |
| NX-12 | Falta | Sacar del enunciado lo que hace falta para preparar la sesión y el informe | parcial |

#### NX-1 · Buscar (Ctrl+K): indexar todo lo que la maqueta encuentra

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** La paleta de la maqueta encuentra secciones de todos los laboratorios, asignaturas, exámenes de la Biblioteca, proyectos y sus circuitos, el cuaderno de errores, los 11 circuitos típicos, las 210 calculadoras y acciones. UnifiedSearchService.search solo busca asignaturas, profesores, tareas, hitos, notas, enlaces y documentos (texto completo). La etiqueta «proyecto» existe en KIND_LABEL, pero ningún proyecto entra en los resultados; «entrega» tampoco. El «Ir a» sale de la tabla de rutas (20 rutas): no llega a las subpestañas de los laboratorios. Hace falta un indexador por fuente en la capa de aplicación (proyectos, circuitos, calculadoras por id y título, apartados de examen, errores), rutas de las subpestañas y la lista de comandos (§6.6). Debe seguir siendo un solo buscador, sin acentos ni mayúsculas, y con un mínimo de 2 caracteres.
- **Evidencia / dónde:** application/search.py:91 (UnifiedSearchService.search) · ui/search.py KIND_LABEL · ui/routes.py:34-53
- **Estado:** hecho en QML (UI-18): `application/palette.py`, `ui/qml_palette.py`. Los circuitos típicos también salen, y las secciones de dentro de los laboratorios y las operaciones de Matemáticas y Física (`ui/lab_sections.py`, `tests/test_qml_lab_sections.py`).

#### NX-2 · Proyectos: una vista que junte el proyecto de asignatura y el de Circuitos

- **Tipo:** Falta
- **Qué hay que hacer:** Hay dos «proyectos». (1) Project de la asignatura (entities.py:343): título, hitos, enlaces, estado (planned, active, submitted, graded, cancelled, archived), peso y nota. (2) El proyecto de Circuitos: circuitos con historial de versiones (comparar, comparar_dos, hacer actual) y adjuntos inmutables con sha256 (cuaderno, ejercicio, informe, banco_medida). No hay pantalla que liste los proyectos ni nada que una los dos. Hace falta un servicio que devuelva, por proyecto: asignatura, estado, hitos y progreso, circuitos con la última versión y el número de versiones, adjuntos por clase y actividad reciente. «Guardar en el proyecto» debe existir en todos los laboratorios, no solo en Circuitos, y la comparación de versiones tiene que estar en el servicio, no solo en el diálogo.
- **Evidencia / dónde:** domain/entities.py:343 (Project) · domain/circuits/circuits/proyecto_items.py (CLASES, valida) · ui/versions.py · ui/circuits_archivos.py (Exportar/Importar proyecto, Adjuntos)
- **Estado:** parcial. Hecho: `application/projects.py` y la pantalla (UI-14) unen los dos, con versiones, comparación, adjuntos y actividad reciente. Falta «Guardar en el proyecto» en todos los laboratorios.

#### NX-3 · Informe de práctica: textos ilegibles en Netlist y Pasos de transformación

- **Tipo:** Fallo del motor
- **Qué hay que hacer:** Salida real de salidas.informe_practica + render_informe con los circuitos de la maqueta. (a) La sección Netlist es el formato interno, con una línea «*@ V1 {"m":{},"p":{"ac_mag":{"$q":[…]}}}» que un lector no entiende; mejor el netlist de genera_spice_informe o quitar las líneas *@. (b) El último paso dice solo «datos del modo» (Laplace, pequeña señal) o «estado final verificado por el motor» (Thévenin), sin contenido. (c) En diodo por tramos sale la representación de Python: «sin estado supuesto: ['D1'] (ON, OFF o Vγ)». (d) En pequeña señal gm sale con unos 50 dígitos: «gm = 0.046928343518104693903161497367249801521447272244308 S». (e) Componentes, Netlist y Pasos usan los nombres internos R9200, V9200, G9102… (misma causa que CI-20). (f) En Laplace, la fuente «AC 1» se describe como «fuente DC → V1/s» (relacionado con CI-4).
- **Evidencia / dónde:** repro: c = resolutor._circuito(net)[0] · doc = salidas.informe_practica(c, pasos=[p.descripcion for p in dibujo.pasos(c, modo)[1:]]) · salidas.render_informe(doc, "md"), con las netlists rcpa (laplace_simbolico), bjt (pequena_senal), diodo (diodo_tramos) y wheat (thevenin, polo_a=b, polo_b=c) del anexo
- **Estado:** hecho 2026-12-24 (`tests/test_circuits_informe_legible.py`): (a) `salidas.netlist_de_informe`, SPICE con sus avisos dentro; (b), (c), (d) y (f) en `dibujo.py`; (e) ya lo cubría CI-20 para las pantallas, y el informe sigue usando los nombres del circuito guardado.

#### NX-4 · Informe en LaTeX: ¿compila con ∠, ₀ y ⁻?

- **Tipo:** Validar
- **Qué hay que hacer:** El motor escribe «∠» en los resultados de fasores y «V₀/s» o «v(0⁻)» en los pasos de Laplace. El preámbulo del .tex declara ✔, ≈, Ω, µ… pero no U+2220 (∠), U+2080 (₀) ni U+207B (⁻). Con inputenc, pdflatex aborta con los caracteres que no conoce. No está comprobado: pdflatex no estaba instalado en el entorno donde se vio. El test actual solo compila los símbolos de _UNICODE_LATEX. Añadir un test que compile el informe de un circuito con resultado fasorial y pasos de Laplace y, si falla, declarar los símbolos que falten.
- **Evidencia / dónde:** tests/test_circuits_ci15_informe_ui.py:763 (solo símbolos declarados) · salidas._UNICODE_LATEX · informe del circuito rcpa con V(out)@1kHz y modo laplace_simbolico
- **Estado:** hecho 2026-12-24: no compilaba. `salidas._declara_unicode` declara ahora todo lo que traiga el texto; probado con pdflatex (TeX Live) con fasores, Laplace, pequeña señal y caracteres raros.

#### NX-5 · Cuaderno de errores: juntar los fallos corregidos de toda la app

- **Tipo:** Falta
- **Qué hay que hacer:** Ya existe: el corrector (F9) da por apartado un motivo (value_mismatch, unit_mismatch, selected_mismatch, symbolic_mismatch, simulation_mismatch…), y los ejercicios de Circuitos guardan errores y pasos_fallados. Falta: (1) un servicio que junte los fallos de Practicar (intentos F9), de los ejercicios de Circuitos y de los exámenes con herramientas de la Biblioteca (hoy esos intentos no se registran), con el enunciado, tu respuesta, la respuesta correcta y de dónde sale (solución oficial, clave del banco o motor); (2) un tipo de error más fino que el motivo (signo, unidades, contar ±1, falta un término, modelo simplificado), solo si se puede deducir de forma comprobable y, si no, sin clasificar; (3) el paso donde el alumno se separó: hoy solo lo tiene Circuitos; (4) la programación del repaso (en la maqueta: superado con 2 aciertos seguidos, que deberían ser en días distintos); (5) al rehacer, comprobar con el mismo corrector (tolerancia y unidades de F9), no con un lector aparte.
- **Evidencia / dónde:** application/correction.py:73 (AttemptEvidence) · domain/correction.py (motivos) · infrastructure/circuit_exercises.py:55 (errores, pasos_fallados) · application/practice.py:58 (Attempt)
- **Hecho (2026-12-22):** `domain/error_notebook.py` (regla de repaso y tipo de error), `application/error_notebook.py` (junta Practicar, Circuitos, Lógica digital y Aeroespacial, y rehace con el corrector de cada uno), migración 040. Pruebas: `tests/test_error_notebook.py`. Con UI-5 (migración 041) entran también los apartados de examen de la Biblioteca cuya solución oficial es un número. (3) a medias: el paso solo lo dan Circuitos y Lógica digital. (2) hecho para signo, prefijo, factor 2, contar ±1, unidades y los errores típicos de Circuitos. (4) y (5) hechos.
- **Estado:** parcial

#### NX-6 · Informes y exportación fuera de Circuitos; medidas y simulación en el informe

- **Tipo:** Existe · falta conectarlo
- **Qué hay que hacer:** El informe de práctica (informe_practica), el paso a paso exportado (SVG, PDF, GIF, MP4) y el netlist con la lista de materiales solo existen para Circuitos. Señales, Lógica digital y Aeroespacial no tienen informe ni exportación de pasos. Además, en «Comparación teoría–simulación–medida» las columnas se pasan a mano: la de simulación debería salir de la última ejecución de Simular y medir, y la de medida de las sesiones del banco f8n-lab/1 adjuntas al proyecto.
- **Evidencia / dónde:** domain/circuits/circuits/salidas.py:166 (informe_practica: medidas = cuádruplas) · ui/exporta_pasos.py · ui/informe_pdf.py
- **Estado:** en parte (2026-12-24). «Al documento…» lleva datos, resultado, pasos, comprobaciones y gráficas a uno de los documentos del usuario, nuevo o ya empezado, y de ahí a PDF, Word, LaTeX, Markdown o HTML. Está en Aeroespacial (las cuatro partes), Señales y Sistemas (todas las pantallas menos «Escuchar»), Resolver, Simular y medir, «Transformar», el Laboratorio virtual, los seis bancos de Electrónica, las calculadoras de Circuitos, Lógica digital (salvo la carta ASM), Matemáticas y Física (calculadora y datos medidos). `application/lab_note.py`, `ui/qml_notes.py`, `ui/qml_notes_signals.py`, `ui/qml_notes_circuits.py`, `ui/qml_notes_benches.py`, `ui/qml_notes_lab.py`, `ui/qml_notes_machines.py`, `ui/qml_notes_processors.py`, `ui/qml_notes_recall.py`, `ui/qml_notes_clocks.py`, `ui/qml_notes_gates.py`, `ui/qml_notes_faults.py`, `ui/item_picture.py`, `ui/qml_notes_logic.py`, `ui/plot_picture.py`, `NoteButton.qml`; `tests/test_qml_notes.py`. Las ondas sobre el logigrama, la convolución y todo lo que va por pasos en «Estados» (`ui/qml_films.py`) se guardan paso a paso como GIF, MP4 (con `ffmpeg`), PDF o PNG (`ui/step_film.py`, `ui/qml_logic_playback.py`; `tests/test_step_film.py`). Falta: lo mismo en las demás pantallas con pasos. La comparación teoría–simulación–medida ya se rellena sola desde el Laboratorio virtual, una sesión suya del proyecto o «Simular y medir» (`application/compare_table.py`, `ReportCompare.qml`; `tests/test_compare_table.py`); no rellena las tablas leídas del enunciado.

#### NX-7 · Informes con diseño (plantillas): portada, índice paginado, cabecera, pie, numeración y leyendas

- **Tipo:** Falta
- **Qué hay que hacer:** render_informe solo da un formato fijo (md, html, latex) y el PDF sale de QPdfWriter con un único estilo. Falta un modelo de plantilla de informe con: portada (título, subtítulo, autores, grupo, fecha, versión, recuadro de estado), índice con número de página real, cabecera y pie con número de página, numeración de apartados y subapartados, leyendas «Figura n» / «Taula n» / «Fig. n.» / «Tabla n.» arriba o abajo, estilo de tablas (tres rayas o con bordes), código con colores (VHDL, Python) y títulos en catalán o castellano. Cuatro diseños de referencia sacados de informes reales del alumno: Lliurament (Sistemes de Mesura, serif), Memòria y Estudi previ (Disseny Digital, sans), Pràctica (CEM). El informe del motor entra como una sección más, con secciones propias del alumno (texto, figuras y código del banco de archivos), Evidencias, Cuestiones abiertas (de las tareas) y Bibliografía. El texto del motor sale siempre en castellano aunque la plantilla esté en catalán.
- **Evidencia / dónde:** domain/circuits/circuits/salidas.py (informe_practica, render_informe) · ui/informe_pdf.py (QPdfWriter A4). Maqueta: nx_tpl.js. Propuesta de esquema, exportable desde la maqueta como JSON {formato:"academiccore/diseno-informe",version:1,nombre,idioma,valores}: font, size, lh, just, hcol, h2col, h1, h2, num (1. / 1 / none), hrule, mt/ms/mb (márgenes en px a 96 ppp), hdr, hdrAlign, hdrRule, foot ({n}, {pag}, {tot}, {title}), footAlign, coverCounts, cover (lliurament, centrado, subtitulo, cem, izquierda), tocRule, tocDots, table (booktabs, grid, gridgray, soft), tabPos, tabLbl, tabSt, figPos, figLbl, figSt, code, codeCol. Al importar, cada valor de tipo distinto vuelve al valor por defecto. Comprobado en la maqueta (Chromium, impresión a PDF): 6 combinaciones de diseño, 198 comprobaciones con pdfinfo y pdftotext (número de páginas igual a la vista previa, A4 de 595×842 pt, cada entrada del índice en la página que dice, el pie de cada página), 0 fallos; con el índice desplazado una página a propósito, la prueba da 150 fallos. Solo cubre ese informe de ejemplo y Chromium: no cubre QPdfWriter, otras fuentes ni tablas o figuras que no quepan en una página (hoy se cortan)
- **Estado:** hecho en QML (UI-15): `domain/reports.py`, `domain/report_document.py`, `ui/report_pages.py`. Las tablas y el código largos se parten entre páginas. Con los 5 diseños se comprueba, sobre un informe de ejemplo, que el PDF tiene todo el texto y es A4; con uno, que el índice da la página buena. El texto del motor sigue en castellano.

#### NX-8 · Proyecto personalizable: tareas, checklist de entrega, miembros, portada, color y pestañas

- **Tipo:** Falta
- **Qué hay que hacer:** El Project del dominio solo tiene título, descripción, hitos (lista de textos), enlaces, estado, peso, nota y notas. Falta: tareas con estado (por hacer, en curso, hecho), prioridad, fecha y responsable; checklist de entrega con plantilla editable en Ajustes; miembros del grupo (autores del informe); icono, color e imagen de portada; qué pestañas se ven; archivar o borrar desde la ficha. Hay que ampliar la entidad, su almacenamiento y su exportación, sin romper los proyectos guardados.
- **Evidencia / dónde:** domain/entities.py:343 (Project: milestones, links, status, weight, score, notes)
- **Estado:** hecho en QML: `domain/projects.py`, migración 038, `tests/test_projects.py`. La plantilla se edita en Checklist y en Ajustes; los miembros son los autores al crear el informe (UI-15).

#### NX-9 · Banco de archivos del proyecto con vista previa y etiquetas

- **Tipo:** Falta
- **Qué hay que hacer:** Los adjuntos de proyecto (proyecto_items) solo admiten cuatro clases validadas (cuaderno, ejercicio, informe, banco_medida). Falta un banco de archivos libre: imágenes y capturas del osciloscopio, PDF, código (VHDL, Python, MATLAB), CSV; con miniatura, vista previa de imagen y de texto con colores, descripción que sirve de leyenda, etiquetas, filtro y búsqueda, límite de tamaño y tipos admitidos (Ajustes), y «usar en el informe» como figura o listado. Debe guardar el contenido con su sha256 como los demás adjuntos, no ejecutar nada, y decidir qué pasa con las figuras del informe al borrar un archivo.
- **Evidencia / dónde:** proyecto_items (CLASES cuaderno, ejercicio, informe, banco_medida, con sha256)
- **Estado:** parcial. Hecho en QML: subir, miniatura y vista previa (imagen, PDF, texto), descripción, etiquetas, filtro, búsqueda, límite de tamaño, sha256 y «usar en el informe» (UI-15). El límite y los tipos se cambian en Ajustes (UI-17). Falta: colores en el código de la vista previa.

#### NX-10 · Ajustes nuevos: perfil, informes, proyectos, repaso, búsqueda; densidad y animaciones

- **Tipo:** Falta
- **Qué hay que hacer:** La app tiene Apariencia (tema del sistema, claro u oscuro; alto contraste; colores de series estándar o aptos para daltonismo), Datos, Acerca de y Diagnóstico. Faltan: perfil del alumno (nombre, escuela, grado, curso, grupo, compañeros) para portadas y autores; diseño e idioma por defecto del informe, portada, índice y fecha; checklist de entrega por defecto, tamaño máximo y tipos del banco de archivos, tablero o lista de tareas; regla de repaso del cuaderno de errores (aciertos para superar, días entre repasos); recientes de la búsqueda; densidad compacta y desactivar animaciones; exportar los ajustes. Guardarlos con QSettings como el tema.
- **Evidencia / dónde:** ui/main_window.py:225-310 (paneles de Ajustes) y :421 (QSettings, APPEARANCE_KEY)
- **Estado:** hecho en QML (UI-17): `application/app_settings.py`, `ui/qml_settings.py`. El aspecto va en QSettings, como el tema; lo demás, en la base de datos, para que entre en la copia de seguridad. La app de widgets no tiene la pantalla nueva, pero sus servicios leen los mismos valores

#### NX-11 · Leer el enunciado de la práctica y comprobar el informe contra lo que piden

- **Tipo:** Falta
- **Qué hay que hacer:** Leer el PDF del enunciado ya se puede: PDFEngine.extract_pages saca el texto con pypdf. Falta sacar de ese texto lo que piden: los apartados numerados (1, 1.1, a), Apartat/Apartado X) con el tipo de cada uno (figura, tabla, código, simulación, medida, cálculo, pregunta) y las condiciones de entrega (formato, nombre del fichero, páginas máximas, fecha límite, dónde se entrega y qué hay que adjuntar). Después, montar el informe con una sección por apartado (sin borrar lo que ya hay), numerar como el enunciado, pasar las condiciones a la checklist y marcar cada punto como cubierto, a medias o vacío. También avisar si el informe pasa de las páginas máximas y proponer el nombre del fichero. En la maqueta es una heurística con expresiones regulares (nx_req.js). Pruebas de la maqueta: (1) 2 enunciados inventados (catalán con 1/1.1/a); castellano con «Apartado A» y a)/b)), 14 y 6 puntos, correctos. (2) 3 enunciados reales de CEM (Práctica 1 LDR y zumbador, Práctica 2 PTC1000 y modelos térmicos, Práctica 3 condensadores; 13, 15 y 13 páginas). Con la primera versión de la heurística se encontraron 0 de sus 52 preguntas: usan etiquetas C1), P2.1), A1) agrupadas por «Estudio previo», «Parte I (45 min)», «Montaje práctico…:» o «(sesión 1: 2 horas)», y la teoría numerada 1.1/1.2 se tomaba por apartados. Se añadió un modo etiquetas (se activa con 3 o más etiquetas así). Comparado con una lista hecha a mano (real/gt.json, en el scratchpad, no en el repo porque los PDF son del usuario): 52/52 preguntas, 14/14 bloques con sus preguntas exactas, 18/18 etiquetas de bloque (antes de la sesión, minutos, sesión N, opcional), tabla 9/9, figura 11/11, foto o vídeo 2/2, simulación 17/17, «se puede hacer en casa» 1/1, referencias entre preguntas 4/4; 3 falsos positivos conocidos y contados aparte (P3-P2 simulación: dice «compare con las simulaciones»; P2-P2.6 tabla: el párrafo que sigue es la introducción de P2.7; P2-P1.1 figura: «representación gráfica» es un ajuste del simulador); igual con el texto de pdftotext y con el de pdf.js. Límites: la heurística se ajustó mirando estos mismos 3 enunciados, así que son números de ajuste, no de validación; la lista a mano la hizo el agente y tuvo 2 errores suyos corregidos al releer el PDF (A2 sí pide «grafique»; P1.4 pide tabla y curva más abajo de su primer párrafo); solo hay enunciados de una asignatura y un profesor. Para validarla de verdad hacen falta enunciados nuevos que no se hayan mirado al ajustar, de varias asignaturas y en catalán. En estos 3 enunciados no hay condiciones de entrega (páginas, nombre, fecha) y el lector no inventa ninguna, pero eso no está probado con enunciados que sí las tengan. Debe fallar con aviso, no en silencio, cuando no encuentra apartados.
- **Evidencia / dónde:** pdf/engine.py (extract_pages, pypdf) · maqueta: nx_req.js (nxReqParse, nxReqLab, nxReqKinds2, nxReqState, nxReqBuild) · pruebas: rq_eval.js, tp_real.js, tp_real_flow.js
- **Estado:** parcial (UI-15): `domain/statement.py`, `application/reports.py`. Hecho todo lo descrito; falta medirlo con enunciados reales: en la app solo se ha probado con enunciados inventados.

#### NX-12 · Sacar del enunciado lo que hace falta para preparar la sesión y el informe

- **Tipo:** Falta
- **Qué hay que hacer:** Hecho solo en la maqueta (modo etiquetas, enunciados de CEM); en la app no existe nada de esto. Qué hace la maqueta y cómo se ha comprobado (lista a mano real/gt.json, texto sacado con el pdf.js de la maqueta): (a) Tablas a rellenar: lee columnas y primera columna de la tabla del enunciado y crea en el informe una tabla editable con su leyenda; descarga de todas las tablas en un CSV (hoja de medidas). 9 tablas en los 3 enunciados: 6 exactas; 3 no (P1-C7: la columna λ sale sin nombre porque el símbolo no se extrae del PDF; P3-P3 y P3-P5: cabecera en dos líneas con nombres partidos, columnas 0/10, filas 5/9, se marcan «a medias, revísalas»). Columnas 37 bien, 3 de más, 21 no vistas; filas 43 bien, 8 no vistas. (b) Gráficas: hueco de figura con la leyenda sacada del enunciado (magnitud, en función de qué, ejes logarítmicos, ajuste exponencial); en el PDF sale un recuadro rojo «Falta gráfica» hasta que se elige la imagen. Ejes, escala y ajuste 21 bien y 2 no (λ y Δ no se extraen del PDF). (c) Fotos y vídeos (P1-C12, C14): hueco en el banco de archivos, hueco en el informe y tarea el día de la sesión; la pregunta no cuenta como hecha hasta que hay imagen. (d) Estudio previo con fecha: al poner la fecha de cada sesión se crea la tarea el día antes (el bloque sin número de sesión toma la del siguiente bloque) y sale en el Calendario de la maqueta; el Calendario de la maqueta solo enseña la semana 7-13 dic 2026. (e) Plan de la sesión: tabla de bloques con preguntas, minutos y parte opcional, con el total de minutos en el laboratorio. (f) Material: lista fija de equipos y programas más «datasheet del …» y el modelo del disipador, con casillas y enlace de búsqueda del datasheet: 21/21 sin falsos positivos, pero la lista fija solo conoce lo que sale en estos enunciados. (g) Avisos y notas: frases con MUY IMPORTANTE, nota importante, riesgo de, quemar, no desconecte, devolver: 9/9 sin falsos positivos. (h) Referencias entre preguntas: «usa el resultado de C8» en el editor lleva a esa sección; no se copia el valor. (i) Ecuaciones: ec. (N) citadas por pregunta 3/3; página donde se define cada ecuación (se abre el PDF en esa página): coincide con pdftotext y pdf.js, pero no se ha contrastado a mano página por página. Enlaces del enunciado: 6/6. Límites comunes: heurística ajustada mirando estos mismos 3 enunciados, de una sola asignatura y en castellano; son números de ajuste, no de validación. Para la app: el texto sale de PDFEngine.extract_pages (pypdf), que puede ordenar las líneas de otra forma que pdf.js, así que todo esto hay que volver a medir allí.
- **Evidencia / dónde:** maqueta: nx_req.js (nxReqTable, nxReqPlot, nxReqMaterial, nxReqWarn, nxReqUrls, nxReqEqs, nxReqParts, nxReqTasks, nxReqCSV), nx_tpl.js (nxReqPrep, nxTblEd) · pruebas: rq_eval.js (SRC=.pdfjs.txt), tp_real2.js
- **Estado:** parcial (UI-15): hecho (a) a (i) en `domain/statement.py` y «Preparar la sesión»; el hueco de las fotos está en el informe, no en el banco de archivos. Falta volver a medir con enunciados reales el texto que saca pypdf (modo por posición).

## Anexo · Circuitos usados en CI-2 a CI-20

Netlists con las que se han reproducido los puntos de Circuitos, llamando a la API pública `academic_core.domain.circuits.circuits.resolutor` (`analisis_posibles`, `resolver`, `resolver_enunciado`, `calcular`) con `PYTHONPATH=src`. Cada pedido se resolvió por separado.

**divisor** (red resistiva lineal; 12 pedidos propuestos, 1 fallan)

```
V1 a 0 12
R1 a b 10k
R2 b 0 5k
```

**puente** (red resistiva lineal; 24 pedidos propuestos, 1 fallan)

```
V1 a 0 12
R1 a b 2k
R2 b 0 4k
R3 b c 1k
I1 0 c 2m
R4 c 0 3k
```

**wheat** (red resistiva lineal; 21 pedidos propuestos, 1 fallan)

```
V1 a 0 10
R1 a b 1k
R2 b 0 2k
R3 a c 1.5k
R4 c 0 2.5k
R5 b c 500
```

**rc** (circuito con condensadores o bobinas (transitorio o régimen permanente); 15 pedidos propuestos, 7 fallan)

```
V1 in 0 10
R1 in out 1k
C1 out 0 1u
```

**rl** (circuito con condensadores o bobinas (transitorio o régimen permanente); 15 pedidos propuestos, 2 fallan)

```
V1 in 0 10
R1 in out 100
L1 out 0 10m
```

**rcpa** (circuito en alterna / filtro; 20 pedidos propuestos, 7 fallan)

```
V1 in 0 AC 1
C1 in out 100n
R1 out 0 10k
```

**rlc** (circuito en alterna / filtro; 25 pedidos propuestos, 3 fallan)

```
V1 in 0 AC 1
C1 in a 1u
L1 a out 1m
R1 out 0 1k
```

**diodo** (circuito con diodos; 6 pedidos propuestos, 0 fallan)

```
V1 a 0 5
R1 a b 1k
D1 b 0 DMOD
.model DMOD D(Is=1e-14)
```

**bjt** (amplificador (BJT); 21 pedidos propuestos, 0 fallan)

```
VCC vcc 0 12
RB1 vcc b 47k
RB2 b 0 10k
RC vcc c 2.2k
RE e 0 1k
Q1 c b e QN
.model QN NPN(Bf=100)
Vin in 0 AC 1
C1 in b 10u
CE e 0 100u
```

**opamp** (red resistiva lineal; 15 pedidos propuestos, 2 fallan)

```
V1 in 0 1
R1 in n 1k
R2 n out 10k
E1 out 0 0 n 1e6
```

**noinv** (red resistiva lineal; 15 pedidos propuestos, 2 fallan)

```
V1 in 0 1
R1 n 0 1k
R2 n out 9k
E1 out 0 in n 1e6
```

## Anexo · Reproducción de DG-1

Script usado para reproducir DG-1 (ejecutar con `PYTHONPATH=src`):

```python
from academic_core.application.digital_service import DigitalAnalysisService, AnalyzerRequest
from academic_core.application.digital_design import DigitalDesign
from academic_core.application import explain_service as ES
S=DigitalAnalysisService();E=ES.ExplainService(None,S)
D=DigitalDesign('fa')
for n,k in [('A','INPUT'),('B','INPUT'),('Cin','INPUT'),('P','XOR'),('G','AND'),('S','XOR'),('T','AND'),('Cout','OR')]:
    e=D.add_input() if k=='INPUT' else D.add_gate(k);D.rename(e,n)
for s,d,p in [('A','P',0),('B','P',1),('P','S',0),('Cin','S',1),('A','G',0),('B','G',1),('P','T',0),('Cin','T',1),('G','Cout',0),('T','Cout',1)]:D.connect(s,d,p)
k=S.register_design(D);r=AnalyzerRequest(k,tuple(c.channel_id for c in S.channels(k)),'0','5')
for ch in ['G','Cout']:
    t=E.explain_transition(r,ch,0);print(ch,t.time,t.previous,'->',t.new,'| driver',t.driver,'| cause',t.cause,'| events',t.event_ids);print('   ',t.why)
# minimal: two gates fed by same input
D2=DigitalDesign('m');a=D2.add_input();g1=D2.add_gate('AND');g2=D2.add_gate('OR');b=D2.add_input()
D2.connect(a,g1,0);D2.connect(b,g1,1);D2.connect(g1,g2,0);D2.connect(a,g2,1)
k2=S.register_design(D2);r2=AnalyzerRequest(k2,tuple(c.channel_id for c in S.channels(k2)),'0','5')
v=S.capture(r2)
for c in v.channels:
  for i,tr in enumerate(c.transitions[:2]):
    t=E.explain_transition(r2,c.channel_id,i);print('MIN',c.channel_id,i,tr.time,t.driver,'|',t.cause)
```

### Lógica digital en QML (UI-11)

Hecho — **Tabla de verdad → circuito** (`application/logic_table.py`, `logic_rails.py`, `logic_hand.py`; `ui/qml_logic_table.py`, `ui/qml_gates.py`; `Logic*.qml`):

- Entra una expresión, `F(A,B,C) = …`, `Σm(…) + d(…)`, `ΠM(…)`, una columna de ceros y unos o varias salidas; o se toca la tabla o el mapa (0 → 1 → X). De 1 a 8 entradas y hasta 8 salidas; mapa de Karnaugh de 2 a 6.
- Sale: qué función es, qué entradas sobran, formas canónicas y mínimas, todas las soluciones empatadas (se enseñan 12), grupos de unos o de ceros, Quine-McCluskey, las leyes del álgebra paso a paso, multiplexor, decodificador, memoria y varios niveles, y las salidas con términos compartidos (de 2 a 4 salidas).
- El circuito de dos niveles en seis formas, en símbolos americanos o europeos, con los valores de una fila en color, puertas, transistores CMOS, pulsos falsos y cómo quitarlos. Se comprueba contra la tabla antes de dibujarlo.
- A mano: tabla, mintérminos, grupos en el mapa y expresión, con corrección de cada parte.

Límites: los pulsos falsos son los de una sola entrada que cambia; el mapa a mano solo agrupa unos; los ejercicios son inventados. «Abrir en el logigrama» lleva la forma mínima o el bloque elegido (2026-12-24): multiplexor hasta 6 entradas, decodificador y memoria hasta 5, comprobado contra la tabla antes de abrirse. El multiplexor, el decodificador y la memoria se dibujan de 2 a 5 entradas (`application/logic_blocks.py`), con los valores de la fila elegida y una sola salida; con más entradas, y «Más niveles», solo texto. Esos bloques no se abren en el logigrama: se abre la forma mínima.

Hecho — **Calculadoras** (`application/logic_calcs.py`, `logic_calcs_hardware.py`, `logic_sheets.py`; `ui/qml_logic_calcs.py`; `LogicCalcs.qml`, `LogicSheet.qml` y las piezas `Tool*.qml` de circuitos):

- 50 calculadoras: 36 de `digital_calc` y 14 que el motor tenía sueltas (conectar dos familias lógicas y resistencia de pull-up, en `logic_calcs_electrical.py`, código lineal, síndrome, cotas, GF(2ᵐ), conversión A/D, niveles, setup/hold con sesgo, segmentación, ampliar memoria, caché, ampliar módulos y UART).
- 18 enseñan la cuenta como en papel: columnas con acarreos, división con XOR, campos IEEE 754, pesos de cada bit, qué mira cada paridad de Hamming, direcciones de caché, etapas por ciclo… La hoja se rehace desde los datos; si no acaba en lo que dice el motor, no se enseña.
- Desde un resultado se pasa a la calculadora que lo deshace o lo comprueba, o a la tabla de verdad. Ctrl+K las encuentra.
- Diferencia con la maqueta: no hay «prototipo» y «motor» por separado; todo es del motor.

Límites: la división del CRC en papel solo sale con el mensaje en bits y sin valor inicial ni bits reflejados. «Qué nivel lee cada familia» sale «Sin comprobar». La comprobación de «Ampliar decodificadores» es del reparto de códigos, no de una simulación por niveles. La caché es de lecturas, con LRU. Faltan «Costes» y «Camino crítico» (piden un circuito del logigrama). No hay todavía ejercicios oficiales resueltos pasados por estas 14 calculadoras (regla 11).

Hecho — **Logigrama** (`application/logic_drawing.py`, `logic_parts.py`; `ui/qml_logic_draw.py`, `ui/qml_digital_canvas.py`, `ui/digital_orden.py`; `LogicDraw.qml`; el lienzo es el del editor de ventanas, en `ui/digital_lienzo.py` y `ui/digital_pintura.py`):

- Dibujar: todas las piezas y los bloques del catálogo, con sus datos; cables con arrastre, dos clics o encima de la puerta; deshacer; teclado; símbolos americanos o europeos; ordenar solo.
- Probar: valores en los cables, los cambios en orden con su causa y su camino, y si cada salida puede parpadear.
- Leer: tabla de verdad (hasta 6 bits de entrada), tabla de estados, camino más largo, transistores, avisos con su arreglo, y comparación con una función (hasta 12 bits, todas las filas).
- Va a la tabla y al cronograma y viene de ellos. JSON, SVG, PNG y BLIF.

Límites: en «Cómo llega el cambio» todas las puertas tardan 1; con tres estados no hay pasos ni texto; el parpadeo se estudia al cambiar una sola entrada; los transistores son los de puertas CMOS estáticas y no cuentan los biestables ni los bloques; la tabla de estados pide biestables con el mismo reloj, sin borrado asíncrono, y un inicio definido. No se han pasado logigramas de examen con solución oficial por esta pantalla (regla 11).

Hecho — **Estados** (`application/logic_states.py`; `ui/qml_logic_states.py`, `ui/qml_state_item.py`; `LogicStates.qml`). No está en la maqueta:

- Se parte de una tabla de estados (en casillas o como texto), de una secuencia que detectar, de los valores de un contador, de las ecuaciones de un circuito o de lo que hay en el logigrama.
- Diagrama de Moore o Mealy, con los estados que se pueden mover. Al simular se ve por dónde va.
- Quitar estados: cada vuelta de la partición y por qué se separa cada uno.
- Circuito con biestables D, T, JK o SR y código binario, Gray o uno por estado: qué necesita cada biestable y por qué, ecuaciones mínimas, qué combinación sale más corta y qué pasa si arranca en un código sin estado. Cada ecuación se abre en su mapa de Karnaugh y el circuito, en el logigrama.
- Simular: una secuencia escrita o una que pasa por todas las flechas, con su cronograma.
- Practicar: detectores, contadores, quitar estados y analizar un circuito. Vale cualquier respuesta que haga lo mismo; si no, se ve la secuencia más corta en que falla.
- Ejercicios con solución publicada por esta entrada: 8 (4 de ecuaciones, 3 de reducción y 1 de análisis; MIT 6.004 y Harris & Harris). Coinciden los 8. Ya estaban en `DIGITAL_VALIDACION_OFICIAL.md`: no son casos nuevos.

Límites: hasta 4 entradas, 32 estados y 64 ciclos; un solo reloj y sin borrado asíncrono; sin retardos. «Qué sale más corto» suma las letras de cada ecuación y solo prueba esos códigos, no todos los repartos posibles.

Hecho — **Tiempos** (`application/logic_timing.py`; `ui/qml_logic_timing.py`, `ui/qml_path_items.py`; `LogicTiming.qml`). No está en la maqueta:

- Se escribe un circuito con registros y bloques de lógica, en casillas o como texto, o se toma del logigrama con los retardos de sus puertas.
- Periodo mínimo, frecuencia máxima, hold y desfase que aguanta. El circuito se ve desplegado de registro a registro, con el camino elegido resaltado, la suma escrita pieza a pieza y su cronograma con la ventana de setup o de hold.
- Desfase propio de cada registro, o uno de peor caso entre todos.
- Si falla el hold, pone los retardos que faltan donde menos sube el periodo, uno a uno: no asegura que sea el mejor reparto posible.
- Qué bloque merece la pena acelerar, y lo que se pide a las entradas y se da en las salidas.
- Una entrada que no va con el reloj: cuánto falla con 2 a 5 biestables seguidos y cuántos hacen falta.
- Practicar: cinco tipos de ejercicio. Los errores habituales (olvidar el setup, sumar el hold al periodo, mirar otro camino) se explican.
- Respuestas publicadas por esta entrada: 20 coinciden (18 de caminos y 2 de sincronizadores; MIT 6.004, Harris & Harris, WUSTL y Texas Instruments) y 1 no, la `WUSTL-T-EX2C`, que ya estaba en `DIGITAL_VALIDACION_OFICIAL.md` como discrepancia de la solución. No son casos nuevos.

Límites: un solo reloj y un solo flanco, sin latches; hasta 40 piezas; cada bloque tiene un retardo mínimo y uno máximo, sin distinguir entradas ni caminos que nunca se dan. Del logigrama se toma el mismo setup y hold para todos los biestables.

Hecho — **Asíncronos** (`application/logic_async.py`; `ui/qml_logic_async.py`; `LogicAsync.qml`, `FlowGrid.qml`; las cuentas, de `seq/fundamental.py`). No está en la maqueta:

- Analizar un circuito que se realimenta: ecuaciones, latches con S y R, o los lazos del logigrama. Salen su tabla de transición, los estados quietos, las carreras críticas y las que no lo son, y las oscilaciones.
- Recorrerlo cambiando una entrada cada vez, con cronograma. En una carrera crítica se elige qué variable llega antes.
- Diseñar desde una tabla de flujo: filas que se juntan (tabla en escalera), códigos sin carreras o los que se pongan, y el circuito con puertas o con latches SR. Se comprueba contra la tabla en todos los órdenes de cambio.
- Riesgos esenciales, y si el circuito aguanta cualquier retardo en sus puertas. Cuando no se puede comprobar, lo dice.
- Practicar: estados quietos, dónde acaba un cambio, juntar filas y escribir el circuito. Vale cualquier circuito que haga lo que dice la tabla.
- Ejercicios publicados por esta entrada: 15 (Waterloo, NCU, KTH, UCSD y Verona). Coinciden todos salvo una casilla, `UCSD-38-transicion`, que ya constaba como error de la fuente. No son casos nuevos.
- En el motor, la búsqueda de códigos recorre cada columna por separado. Con una tabla de cinco filas pasó de 141 s a 0,06 s, con la misma respuesta en los casos ya probados.

Límites: hasta 3 entradas, 4 variables y 12 estados; las entradas cambian de una en una y con el circuito quieto. Con más de cinco filas que necesiten cuatro variables no se prueban todos los códigos, y se dice. Al tomar un logigrama se corta por las menos señales posibles: las demás puertas se dan por inmediatas.

Hecho — **Cartas ASM**, dentro de «Máquinas de estados» (`application/logic_asm.py`; `ui/qml_asm_item.py`; la conversión, de `seq/asm.py`). No está en la maqueta:

- Escribir una carta como texto, o ver la de cualquier máquina que ya esté (tabla, detector, contador, circuito o logigrama).
- Cada estado se dibuja aparte, con sus rombos y sus salidas condicionales, y dice a qué estado va. Al simular se marca el camino.
- Practicar: leer una carta y escribirla.

Límites: 4 entradas y 32 estados. No se dibujan flechas de un estado a otro. 

Hecho — **Recorrer la tabla**, en «Caché y páginas» (`application/logic_walk.py`, `logic_walk_drill.py`; `ui/qml_logic_walk.py`, `LogicWalk.qml`). No está en la maqueta: se pega la memoria del enunciado y se sigue cada acceso nivel a nivel, con permisos, páginas grandes y fallos. Formatos x86 de 32 y 64 bits, RISC-V Sv32 y Sv39, y uno de clase. Con dos ejercicios. Berkeley CS 162, segundo parcial de 2019, problema 5: coinciden 5a, las 3 traducciones de 5d y las 8 instrucciones de 5e; 5b y 5c no son de recorrer la tabla. Contrastado también con tablas hechas aparte en la prueba.

Límites: no guarda en la TLB ni cambia la memoria al escribir; sin PAE, PCID, claves de protección, SMEP ni SMAP; en RISC-V, sin SUM ni MXR. Los demás formatos no se han comprobado con respuestas oficiales.

Hecho — **Dos cables que se tocan**, en «Averías» (`application/logic_bridges.py`; `ui/qml_logic_bridges.py`, `LogicBridges.qml`). No está en la maqueta: todas las parejas, ganando el 0, el 1 o uno de los dos; cuáles descubren las pruebas que ya había, cuáles hay que añadir, qué se ve midiendo la corriente en reposo, las que encajan con lo medido y un ejercicio. Si el cortocircuito cierra un lazo se dice si oscila o si depende de lo de antes. Contrastado probando a mano todos los valores posibles de los cables, y con la regla de las transparencias de J. Patel (Stanford EE386).

Límites: 50 cables; no se sabe cuáles van juntos en la placa; contactos perfectos, sin resistencia. No se ha encontrado un ejercicio publicado con solución oficial.

Hecho — **Cuánto tarda**, en el logigrama (`application/logic_delay.py`; `ui/qml_logic_delay.py`, `LogicDelay.qml`). No está en la maqueta: tiempo máximo y mínimo por tipo de puerta, camino largo y corto de cada salida, y si el largo se recorre de verdad. MIT 6.004, tutorial 4 (P1.C y P6.B): coinciden t_pd y t_cd. Lo de «de verdad» se ha contrastado con el simulador de eventos en cuatro circuitos.

Límites: un tiempo por tipo, no por puerta, ni distinto al subir y al bajar; lo de «de verdad» vale para esos tiempos exactos, no para puertas algo más rápidas, y solo se mira en circuitos pequeños.

Hecho — **Tiempos de memoria**, en «Estados → Memorias» (`application/logic_memory_timing.py`, `logic_memory_timing_drill.py`; `ui/qml_logic_memory_timing.py`, `LogicMemoryTime.qml`). No está en la maqueta. Problemas publicados, con márgenes exactos:

- UBC ELEC 464, 1996, tarea 4 (8088 y 16550): de 23 filas de la pregunta 3, coinciden 14 y 9 no se pueden plantear (las cinco de ADS\*, el CS después de RD y de WR, y las dos de recuperación). La pregunta 2 (68HC11, 8 filas) tampoco: da los tiempos respecto a E.
- UMBC CMPE 310 (8088 y EPROM, una espera) y Universidad Mustansiriyah (460 y 660 ns): coinciden.
- Renesas R01AN0941 (dos esperas): parcial, porque la nota no dice que sean las mínimas.

Límites: sin choque en el bus al pasar de leer a escribir, sin READY ni bus asíncrono, sin DRAM ni ráfagas; los retardos que se escriben en ns no cambian con el reloj.

Hecho — **Placa DE2**, en «Probar» del logigrama (`application/logic_board.py`; `ui/qml_logic_board.py`, `LogicBoard.qml`). No está en la maqueta:

- Los pines salen de *DE2 User Manual*, tablas 4.1 a 4.4, <https://www.cs.columbia.edu/%7Esedwards/classes/2012/4840/DE2_UserManual.pdf> (SHA-256 `733460b221f078f606d6216b2606d79379fa2a6f4b955a03ee2bacdd1f12b65f`). No se han contrastado con otra fuente ni en una placa, y el `.qsf` no se ha abierto en Quartus.

Límites: el reloj de 50 MHz se puede asignar, pero no corre; sin LCD, teclado, memorias ni conectores; el teclado de la práctica 2 y los modelos de las prácticas 0 a 3 siguen solo en la ventana antigua.

Hecho — **Consumo**, dentro de «Tiempos» (`application/logic_power.py`, `logic_gated_clock.py`, `logic_power_drill.py`; `ui/qml_logic_power.py`, `LogicPower.qml`). No está en la maqueta:

- Contrastado contando cargas ciclo a ciclo, con `estimar_ahorro_clock_gating` y, el reloj parado, con muestras muy juntas.

Límites: 8 bloques; las capacidades y las fugas se escriben, no salen del dibujo; un bloque que sigue en marcha sin trabajar gasta lo mismo; fugas iguales a cualquier tensión; apagar y encender no gasta; sin corriente de cortocircuito.

Hecho — **Entre dos relojes**, dentro de «Tiempos» (`application/logic_crossing.py`, `logic_crossing_drill.py`; `ui/qml_logic_crossing.py`, `LogicCrossing.qml`). No está en la maqueta:

- Se siguen todas las maneras de que acabe cada duda, no una al azar. Contrastado con las ondas escritas aparte, con `simular_cruce_dominios` (un pulso) y, con respuesta, con que en 200 parejas de relojes al azar llegue todo lo que sale, una vez y en orden.

Límites: 24 avisos; el primer biestable se decide antes del siguiente flanco (si no, es el MTBF de «Un solo reloj»); relojes sin deriva; el dato que acompaña al aviso y la cola entre dos relojes no se dibujan. No se ha encontrado un problema publicado con solución oficial.

Hecho — **Interrupciones**, dentro de «Estados» (`application/logic_interrupts.py`, `logic_interrupts_drill.py`; `ui/qml_logic_interrupts.py`, `LogicInterrupts.qml`). No está en la maqueta:

- El reparto de la CPU, contrastado con una máquina tic a tic y, sin anidar, con el motor. El peor caso se alcanza en la simulación en todos los casos probados en que ninguna pierde peticiones.
- Sin anidar se miran también las peticiones siguientes, porque la primera no es siempre la peor.

Límites: 8 interrupciones y 300 llegadas; guardar y recuperar el estado se puede cortar como el resto de la rutina; sin ratos con todas prohibidas dentro del programa; el peor caso pide periodos, prioridades distintas y plazos que no pasen del periodo. No se enlaza con el programa de «Procesador».

Hecho — **Segmentación**, dentro de «Estados» (`application/logic_pipeline.py`, `logic_pipeline_drill.py`; `ui/qml_logic_pipeline.py`, `LogicPipeline.qml`). No está en la maqueta:

- El programa se ejecuta de verdad y cada instrucción se coloca en su ciclo. El motor (`analizar_pipeline`) solo reparte retardos entre etapas y no miraba dependencias.
- La espera se dibuja antes de ID, como en los apuntes de KFUPM; otros la dibujan repitiendo ID. Los ciclos de EX en adelante son los mismos.
- Casos publicados en `docs/labs/DIGITAL_DL14_DL23_MATRIX.md`.

Límites: cinco etapas y una instrucción por ciclo; sin operaciones de varios ciclos, coma flotante, predicción dinámica ni excepciones; memoria siempre en un ciclo y con datos de cualquier tamaño en cada dirección; 64 instrucciones escritas y 2000 ejecutadas. Es otro juego de instrucciones que el de «Procesador».

Hecho — **Caché y páginas**, séptima parte de «Estados» (`application/logic_cache.py`, `logic_paging.py`, `logic_cache_drill.py`; `ui/qml_logic_cache.py`, `LogicCache.qml`). No está en la maqueta:

- Caché acceso a acceso, con la causa de cada fallo; traducción con TLB; y qué página se quita con cuatro normas.
- El motor (`jerarquia_memoria.py`) solo tiene LRU en la caché y FIFO en la TLB, y no quita páginas. En las pruebas se usa para contrastar esas dos.
- Casos publicados en `docs/labs/DIGITAL_DL14_DL23_MATRIX.md`.

Límites: un solo nivel de caché, 1024 líneas y 256 accesos; sin caché de víctimas ni prelectura. Al recorrer la traducción, los marcos son los de la tabla: un fallo de página se señala y no se resuelve. Permisos y tablas de varios niveles, en «Recorrer la tabla».

Hecho — **Cadena de scan y autoprueba**, en «Averías» (`application/logic_scan.py`, `logic_selftest.py`, `logic_test_drill.py`; `ui/qml_logic_probe.py`, `LogicProbe.qml`). No está en la maqueta:

- Circuitos con biestables D del mismo reloj: el plan de ciclos se comprueba en las pruebas contra el circuito dibujado con su cadena.
- Generador y firma con el paso de registro del motor; cada avería se sigue hasta la firma.

Límites: una sola cadena; sin T, JK, SR, latches ni borrados; no se prueban los multiplexores que añade la cadena; generador hasta grado 12 y 2000 ciclos; el polinomio de la firma no se elige. Sin ejercicios oficiales pasados todavía (regla 11).

Hecho — **Usar como estímulos** (`application/logic_playback.py`; `ui/qml_logic_playback.py`, `LogicPlayback.qml`), de la maqueta:

- Las ondas de un cronograma, paso a paso sobre el logigrama, con la explicación de cada cambio. Si el dibujo ya es ese circuito, se respeta.
- Las de una captura real, contra el dibujo que haya: las columnas con nombre de salida se comparan al final de cada paso.

Límites: los pasos no tienen retardos (los tiene el cronograma); 256 pasos y 24 señales; los biestables empiezan en su valor inicial, así que una captura empezada a medias puede no coincidir al principio; sin tres estados.

Hecho — **Averías**, tercera parte de «Tabla de verdad → circuito» (`application/logic_faults.py`; `ui/qml_logic_faults.py`, `LogicFaults.qml`). No está en la maqueta:

- Averías de un cable o de una entrada de puerta, con todas las filas: dónde se notan, cuáles no se distinguen, cuáles no se notan y el juego de pruebas más corto.
- Buscar una avería con lo medido, con la medida que más separa. El motor (`testability.atpg`) solo mira cables enteros; se usa en las pruebas para contrastar.

Límites: una avería cada vez, 10 entradas, 60 puertas. Con biestables, ver «Cadena de scan»; cortocircuitos, en «Dos cables que se tocan».

Hecho — **Procesador**, sexta parte de «Estados» (`application/logic_cpu.py`, `logic_cpu_drill.py`; `ui/qml_logic_cpu.py`, `LogicCpu.qml`; el motor, `cpu_educativa.py`, con `JNZ`, `JC`, `LDX`, `STX` y `MOV`). No está en la maqueta:

- Programa con etiquetas y datos, paso a paso, memoria de programa en binario y tabla de instrucciones. Si los dos intérpretes del motor no coinciden, no se enseña el resultado.
- Los programas que se escriben como ejercicio se corrigen con datos fijos y al azar: acertar no demuestra que valgan para cualquiera, y se dice cuántos casos son.

Límites: 256 instrucciones y 2000 pasos; cada instrucción es un paso, sin fases ni segmentación; sin interrupciones ni entrada y salida. No se dibuja el camino de datos.

Hecho — **Varias a la vez**, quinta parte de «Estados» (`application/logic_concurrent.py`, `logic_concurrent_drill.py`; `ui/qml_logic_concurrent.py`, `LogicGroup.qml`). No está en la maqueta:

- Máquinas que se comunican en el mismo ciclo, sin biestable en medio. No usa `simular_concurrentes`, que solo admite dos máquinas con una señal cada una y un ciclo de retraso.
- Recorre todas las situaciones alcanzables: paradas para siempre, estados y señales que no deben coincidir, y el camino hasta cada caso.

Límites: 4 máquinas, 4 señales de fuera y 5000 situaciones; si hay más, no dice nada de esperas ni de choques. «Se puede mover» quiere decir que hay algún valor de fuera con el que se mueve, no que acabe moviéndose siempre: no se comprueba la espera injusta. Mismo reloj para todas. Sin ejercicios oficiales.

Hecho — **Control y datos** (ASMD), cuarta parte de «Estados» (`application/logic_asmd.py`, `logic_asmd_drill.py`; `ui/qml_logic_asmd.py`, `LogicAsmd.qml`). No está en la maqueta:

- Algoritmo escrito con registros, entradas ciclo a ciclo, cables y lo que se hace aparte del control. Tabla, cronograma y lo que cambia en cada flanco.
- Inventario del circuito y control por separado, que se abre en «Máquinas de estados».
- Microprograma del mismo control (`application/logic_micro.py`): dos direcciones y una condición por palabra. Se ejecuta con los mismos valores y dice si deja lo mismo; si una entrada cambia mientras tanto puede no hacerlo, y lo avisa.
- Comprueba, con todos los valores, que cada estado tenga un camino y solo uno. Si son más de 2^14 casos lo dice y no separa el control.

Límites: 12 registros de hasta 32 bits, 8 entradas, 24 estados y 256 ciclos; sin números con signo. El inventario no está optimizado ni se dibuja el circuito de datos.

Ejercicios publicados: 4 en alcance (Oakland, ECE-378, 2015, tarea 4, problemas 2 y 3); 3 coinciden y 1 es parcial (el código VHDL lo pasa a carta la prueba).

Hecho — **Memorias**, dentro de «Estados» (`application/logic_memory.py`; `ui/qml_logic_memory.py`; `LogicMemory.qml`; las cuentas, de `seq/memorias.py` y `memorias_pld.py`). No está en la maqueta:

- Leer y escribir una RAM: sin reloj, o con reloj y saliendo lo viejo o lo nuevo. Lo que nunca se ha escrito sale como «?».
- Cola FIFO: las marcas de entrada y salida, qué se pierde al llenarse, y cuántos sitios pide una ráfaga. Se enseña también la cuenta rápida de muchos apuntes, que a veces da uno menos.
- Varias memorias en un bus: mapa, función de cada una, choques, huecos, y qué pasa si no se miran todas las líneas.
- Practicar: qué sale de la RAM y de la cola, líneas de dirección y chips, dónde acaba una memoria, cuándo se activa y cuánta cola hace falta.

Límites: RAM de 4 líneas y 16 bits, cola de 16 sitios, 32 ciclos y 12 memorias. La cola tiene un solo reloj; la de dos relojes solo se dimensiona. Sin tiempos de acceso. Falta abrirlas en el logigrama.

Ejercicios publicados: 8 en alcance; 5 coinciden (King Saud University, CEN433: ejemplos 3, 5 y 8) y 3 parciales (Texas A&M, lección 16, ejemplos 1 y 2: el tamaño en bytes lo pone la prueba). Fuera, uno de la UBC (ELEC 464, tarea 5, EPROM): el enunciado da F8000 y la solución activa la EPROM desde F0000.

Hecho — **Registros**, dentro de «Estados» (`application/logic_registers.py`; `ui/qml_logic_registers.py`; `LogicRegisters.qml`, `LogicRecall.qml`; las cuentas, de `seq/registros_diseno.py`). No está en la maqueta:

- De 2 a 8 bits y hasta 3 entradas de control. Nueve operaciones. R y L vienen de fuera o de una función de los propios biestables.
- Cada ciclo se ve con flechas de bit a bit y con números: desplazar es multiplicar o dividir, con y sin signo.
- Cronograma, ecuaciones con los cuatro biestables, y cada cuánto se repite si se realimenta, con los valores en los que se queda parado.
- Practicar: qué queda guardado, en qué orden entran los bits, la ecuación de un bit, cuándo se repite y desplazar como cuenta.

Límites: un solo reloj; el borrado asíncrono pone todo a 0; hasta 32 ciclos. Ejercicios publicados por esta entrada: uno (Oakland, 2024), ya contado en DL-14.

Hecho — **Latches y varios relojes**, dentro de «Tiempos» (`application/logic_phases.py`; `ui/qml_logic_phases.py`; `LogicPhases.qml`, `LogicPace.qml`; las cuentas, de `seq/sta.py`). No está en la maqueta:

- Biestables de subida o de bajada, latches que se abren con 1 o con 0, y los relojes que hagan falta, cada uno con su periodo y sus flancos. Entradas y salidas atadas a un reloj, y desfase. Se escribe en casillas o como texto, o se toma del logigrama.
- Qué latch toma tiempo prestado, cuánto y cuánto podría tomar. Se sigue un dato ventana a ventana hasta que no llega.
- Setup y hold de cada camino con su cuenta y su cronograma. Con relojes de distinto periodo, todas las veces hasta que se repite.
- Periodo mínimo exacto, probar con otro periodo, y cuánto puede tardar de más cada bloque.
- Avisa de los latches abiertos a la vez que forman un lazo, y de las entradas que no van con ningún reloj.
- Practicar: tiempo prestado, periodo de un lazo de latches, hold entre dos fases, subida y bajada, y dos relojes distintos.
- Respuestas publicadas: 16 coinciden y 3 quedan parciales (`DIGITAL_DL8_MATRIX.md`, § 2 bis).

Límites: hasta 40 piezas. Los latches de pulso (hecho el 2026-12-23) se abren en un flanco y duran lo mismo a cualquier periodo; todos con el pulso perfecto, sin contar que se estreche por el camino. Al tomar un logigrama, todos los relojes van al mismo periodo, suben en 0 y bajan a la mitad.

Hecho — **Contadores de rizado**, dentro de «Asíncronos» (`application/logic_ripple.py`; `ui/qml_logic_ripple.py`; `LogicRipple.qml`, `LogicNoClock.qml`; las cuentas, de `seq/asincrono.py` y `seq/rizado.py`). No está en la maqueta:

- Se pide (biestables T, JK o D, flanco, sentido y hasta cuánto cuenta), se escribe o se toma del logigrama, que ahora trae aquí los circuitos en los que un biestable mueve a otro.
- Por qué códigos pasa en cada cuenta y cuánto tarda, con el cronograma entero o de cerca. Retardo distinto al subir y al bajar, como en las hojas de datos.
- Frecuencia máxima; si el reloj puesto es demasiado rápido, dice en qué cuenta se lee mal y qué se lee.
- Si el borrado dura menos de lo que admite el biestable, qué puede salir. Si arranca solo desde cualquier código. Qué hay después de N pulsos.
- Como divisor de frecuencia, y los picos de una puerta que detecte un valor.
- Practicar: cinco tipos de ejercicio que explican los errores habituales.
- Respuestas publicadas: 8 coinciden, 1 no (`MAI-P7`) y 1 pide más biestables de los que caben (`DIGITAL_DL14_MATRIX.md`, § 2.5).
- En el motor, un flanco que llegaba justo al activarse el borrado podía dejar la salida a 1 con el borrado puesto. Corregido.

Límites: hasta 8 biestables, todos con el mismo retardo; los cables y las puertas no tardan; sin setup ni hold; solo entra el reloj, sin otras entradas.

Hecho — **Desde una foto** (`application/logic_photo.py`, `ui/qml_logic_photo.py`, `LogicPhoto.qml`; la lectura es la de DL-11):

- Se abre, se pega o se arrastra una imagen. Se recorta, se gira, se endereza o se marcan las cuatro esquinas de la hoja, con ratón o con teclado.
- Lee circuitos con puertas, expresiones, tablas de verdad, mapas de Karnaugh, cronogramas y diagramas de estados. Se ve recuadrado lo leído y, aparte, lo dudoso. Se puede parar.
- Lo leído es un borrador: se corrige escribiendo o casilla a casilla, y todo lo demás sale de lo corregido (función, tabla, ecuaciones de los biestables, estados que sobran).
- Se compara con la función del enunciado; si no es la misma, dice en qué caso.
- De ahí se va a la tabla de verdad, al logigrama o a Cronogramas. Si no se lee bien, la foto se pone de fondo en el logigrama para calcarla.
- Los PNG y SVG guardados desde el logigrama llevan el circuito dentro y se recuperan exactos.

Límites: con OpenCV y Tesseract instalados; sin ellos solo se abren los dibujos guardados con el programa y se puede calcar. Es para dibujos impresos: a mano alzada falla a menudo. Comprobado aquí con imágenes dibujadas por las pruebas, no con fotos de móvil. Los nombres que no caben en una fórmula (CLK, in1) salen con una letra, y se dice cuál. Al guardar no se conserva la foto de fondo.

Hecho — **Transistores CMOS** (`domain/digital/redes_cmos.py`, `application/cmos_circuit.py`; `ui/qml_cmos.py`, `ui/qml_cmos_item.py`; `LogicCmos.qml`):

- Desde una función: hasta seis entradas y varias formas de montarla, con sus transistores y etapas. O se escribe el circuito: puertas, las dos redes por separado, transistores de paso y puertas de transmisión, con medidas y cargas.
- Conmutar: qué transistores unen la salida a V_DD o a masa, tabla de verdad, cortocircuito, salida al aire que guarda su carga, y 1 o 0 débiles.
- Retardos de un valor a otro, con cada nodo, su R, su C, la fórmula y el peor caso; consumo dinámico y su peor caso; W_P que iguala subida y bajada; cronograma con memoria.
- Completar una red: se da media puerta y se escribe o se construye la otra; si falla, se dice en qué caso y se ve.
- Diferencia con la maqueta: el circuito se escribe, y la curva eléctrica del inversor es la calculadora de Dispositivos.

Límites: retardo RC de primer orden, sin nodos internos, capacidad de difusión ni el factor 0,69; los transistores de paso no aportan retardo ni capacidad de canal; sin fugas ni corriente de cortocircuito; los peores casos se buscan hasta 5 entradas. El periodo de un lazo que oscila se halla con un solo cambio dando vueltas, y no si hay transistores de paso (DG-10). Las formas de montar una función son las mejores entre las que se prueban, no el mínimo demostrado.

Hecho — **Cronogramas** (`application/logic_netlist.py`, `logic_waves.py`; `ui/qml_logic_waves.py`, `ui/qml_wave_item.py`; `LogicWaves.qml`):

- El circuito se escribe, una señal por línea: puertas y biestables D, T, JK, SR y latch, con flanco de subida o de bajada, borrado y puesta a 1. Las entradas se dibujan por tramos (de 8 a 64) con el ratón o el teclado y las salidas las calcula el motor con retardos (`digital2`).
- Buses que se forman solos (Q0, Q1… → Q[1:0]) en cuatro bases, dos marcas con lo que vale todo en ellas, acercar, medidas de cada señal, pulsos falsos, setup y hold, estados por los que pasa y valores de paso.
- «Dibujarlas yo»: se corrige el valor asentado de cada tramo y se dice por qué los cuatro primeros fallos de cada señal.
- Se abre un CSV de un analizador lógico (hasta 32 señales y 400 kB) o un VCD (hasta 32 señales y 2 MB) y se guarda en CSV y VCD. De lo visto se pasa a la tabla de verdad; lo que no se ha visto queda libre. Desde la tabla de verdad se ve el cronograma.
- «Leer un bus serie» (`domain/digital/lineas_serie.py`, `application/serial_bus.py`, `wave_vcd.py`; `ui/qml_logic_serial.py`, `LogicSerial.qml`): UART (de 5 a 9 bits, paridad, 1 o 2 paradas, invertida, velocidad puesta o estimada), SPI (4 modos, de 4 a 32 bits, con o sin selección) e I²C (7 y 10 bits, inicio repetido, ACK y NACK). Lo leído sale en una fila más del cronograma y en una tabla; dice los fallos de paridad y de parada, los cortes, las palabras a medias y si el modo parece otro. Cuatro tipos de ejercicio y «Al documento». No está en la maqueta.
- Diferencia con la maqueta: allí el circuito es el del logigrama; aquí se escribe.

Límites: un solo retardo para todas las puertas y otro para todos los biestables; el setup y el hold se vigilan, pero no cambian lo simulado (solo sale X si el dato y su flanco coinciden); no se vigila la recuperación de las asíncronas; de un VCD no se abren los valores reales ni más de 32 señales; en los buses serie no hay SPI de 2 o 4 hilos de datos, ni CAN, 1-Wire o LIN, ni se vigilan los tiempos que pide la norma de I²C; la velocidad de una UART se estima con el pulso más corto y falla si nunca hay un bit suelto. Probado con ondas hechas aquí, no con capturas de un analizador de verdad. No se han pasado cronogramas de examen con solución oficial (regla 11).

Hecho — **Sensibilidad de continua con cualquier transistor** (2026-12-26; `domain/circuits/mna/sensitivity.py`, `tests/test_circuits_sensibilidad_transistores.py`): Gummel-Poon, EKV, MOS de nivel 2, JFET con uniones de puerta o de Sydney, y drenador y fuente cambiados. Comprobado volviendo a resolver el circuito, que usa el mismo modelo del transistor. Siguen fuera la resistencia de base que cambia con la corriente (`RBM`, `IRB`) y las resistencias serie `RB`, `RC`, `RE`, `RD`, `RS` como parámetro del transistor.

Pendiente — En alterna, el MOS de nivel 2 usa la gm, gds y gmb aproximadas de ngspice: comparadas con la derivada de su propia corriente se separan hasta un 37 % en gds en algún punto medido. Se mantiene para dar lo mismo que ngspice.

Hecho — **Transitorio con carga en las uniones** (2026-12-26; `domain/circuits/mna/rapido_uniones.py`, `tests/test_circuits_uniones_ngspice.py`): TR-BDF2 con paso interno por error estimado, cargas conservadas en los quiebros, segunda corrida con la quinta parte de la tolerancia. Contrastado con ngspice 42 (método Gear) en las formas de circuito que dice el CHANGELOG, no en general.

Pendiente — De esto mismo: el exceso de fase (`PTF`) sigue por el integrador de antes; el motor exacto (Decimal) aún rechaza la mayoría de estos circuitos con diodos, bipolares o MOS; el instante de un cruce se saca por interpolación recta dentro del paso; y en régimen permanente la carga de las uniones no forma parte del estado que se busca, se recoloca al empezar el periodo.
