# Asignaturas: cajas tipo GREELEC dentro del shell de Academic Core

- Fecha: 2026-11-30
- Estado: diseño aprobado; implementación y evidencia detalladas en `docs/ux/ASIGNATURAS-CAJAS-COBERTURA.md`.
- Alcance: **solo Academic Core**. GestionAcademicaGREELEC no se modifica.

## 1. Problema y objetivo

En Academic Core las materias se consultan en un `QTreeWidget` jerárquico
(universidad → grado → curso → cuatrimestre → asignatura) dentro del panel de
contexto. El usuario lo considera "nefasto" para ver las materias por curso.

En GestionAcademicaGREELEC la página *Asignaturas* muestra una rejilla de
tarjetas (`.asignatura-card`) generadas en
`static/js/asignaturas-lista.js`, con: siglas + nombre, insignias de estado y
tipo, "ECTS · Año · Cuatrimestre", nota, barra de progreso y próxima
entrega/evaluación.

Objetivo: **la UX/UI de Academic Core (shell, tema, componentes Qt) con el
formato de caja de GREELEC**. Además, el área del rail llamada "Aprender" se
renombra a "Asignaturas", porque el usuario no sabe por qué se llama así.

## 2. Decisiones del usuario (registro de la sesión)

1. Aplicar el cambio en Academic Core.
2. Renombrar "Aprender" → "Asignaturas" (etiquetas visibles; IDs internos sin cambio).
3. Añadir una página nueva "Asignaturas" con rejilla de cajas; conservar el árbol.
4. Cada caja muestra lo que GREELEC muestra **con los datos que ya existen en
   Academic Core**; se omite cualquier campo que no exista.
5. Enfoque elegido: widget Qt nativo (opción A), no delegate del árbol ni vista web.

Nota sobre el nombre: "Aprender" no era un nombre de producto sino la etiqueta
del área `learn` en `ui/routes.py` (AREAS), que agrupaba Resumen,
Actividades, Notas, Planificación, Dominio, Biblioteca, Documentos, Matemáticas
y Física. Tras el cambio, el área se llama "Asignaturas" y su sección de
aterrizaje es la rejilla de materias.

## 3. Arquitectura y cambios previstos

**Ajustes durante la implementación:** «Abrir Asignaturas» abre la rejilla;
el formulario existente de creación permite guardar el curso en el campo ya
disponible. No se muestran progreso ni próxima entrega hasta verificar una
fuente equivalente y fiable. La vista de tarjetas es de lectura; el formulario
de creación sí persiste la asignatura mediante el servicio existente.

### 3.1 Rutas y navegación (`src/academic_core/ui/routes.py`)

- `AREAS`: `("learn", "Aprender")` → `("learn", "Asignaturas")`.
- `ROUTES`: nueva `Route("learn/subjects", "learn", "Asignaturas", "subjects")`
  como **primera** ruta del área `learn`, de modo que `area_default("learn")`
  aterrice en la rejilla. El resto de rutas `learn/...` se conservan.
- `LEGACY`: entrada `"subjects": "learn/subjects"` para navegación heredada.
- No se renombran los IDs `learn/...`: erosionarían enlaces, búsquedas y tests.

### 3.2 Etiquetas visibles

- `main_window.py`: menú *Ir* → grupo "Asignaturas" con "Asignaturas" y
  "Resumen" (en vez de "Aprender"); registro de la página `"subjects"` en
  `_pages`.
- `shell.py`: tooltip "clic para elegirla en Aprender" → "...en Asignaturas".
- `dashboard.py`: botón "Abrir Aprender" → "Abrir Asignaturas"; su acción
  `("route", "learn/subject/summary")` se mantiene salvo decisión contraria:
  el botón sigue abriendo el resumen de la asignatura contextual, no la rejilla.

### 3.3 Vista nueva (`src/academic_core/ui/subjects_view.py`)

- `SubjectCard(QFrame)`: cabecera (siglas + nombre), `QLabel` con insignias de
  estado (`cursando`, `superada`, `no_superada`, `pendiente`,
  `no_elegida`) y tipo (`obligatoria`/`optativa`), meta
  "N créditos · curso N · cuatrimestre M", nota final si existe, barra de
  progreso si hay actividades y próxima entrega si hay tareas.
  Señal `open_subject(str)` con el `stable_id`; activable con clic, Enter y
  Espacio; `setAccessibleName` y tooltip.
- `SubjectsView(QScrollArea)`: barra de búsqueda por nombre/siglas, filtro por
  curso y por estado/tipo, orden, cabeceras por curso, rejilla adaptable al
  ancho y `EmptyState` cuando no hay resultados. Emite `navigate`/`open_subject`
  hacia `learn/subject/summary`.
- Estilo: exclusivamente tokens y clases QSS ya existentes en
  `ui/theme.py` / `ui/workspace.py` (`Panel`, `Metric`, `EmptyState`); sin
  hexadecimales escritos a mano (los tests `test_theme_no_hex.py` lo exigen).
  Claro/oscuro y high-contrast deben seguir funcionando.

### 3.4 Datos

- Fuente: `app.queries.tree()` (universidad → grado → año → cuatrimestre →
  asignatura) y, para nota/progreso/entregas, los servicios existentes de
  consulta. Entidad `Subject` (`domain/entities.py`): `name`, `acronym`,
  `credits`, `kind`, `course`, `term_id`, `state`, `final_grade`.
- Es una vista de **solo lectura**: sin campos nuevos, sin migraciones, sin
  escritura en base de datos.
- Cuando un dato opcional no exista (nota, progreso, entrega), el campo se
  omite en la caja en lugar de mostrarse vacío o inventarse.

### 3.5 Registro en la ventana principal

- `main_window.py`: construir el `SubjectsView`, añadirlo a `self.tabs` y al
  dict `_pages` con clave `"subjects"`, conectar su señal a
  `_select_subject` + `navigate_to("learn/subject/summary")`.

## 4. Pruebas

- `tests/test_ui_subjects_view.py` (nuevo): cajas generadas desde datos de
  prueba, filtros por curso/estado/tipo y búsqueda, estado vacío, emisión de
  navegación al activar una caja, y etiquetas "Asignaturas" en
  `routes.AREAS` / menú *Ir*.
- Reejecutar los tests de shell/route afectados por el rename:
  `tests/test_shell_navtree.py`, `tests/test_one_page_per_route.py`,
  `tests/test_theme_no_hex.py`, `tests/test_theme_contrast.py` y los de UX
  que comprueban las páginas fijas (actualmente 13; pasarán a 14).
- Ejecutar con `pytest -q` los archivos anteriores y reportar el resultado
  exacto (comandos + salida). No se reclamará suite completa ni CI si no se
  ejecutan.

## 5. Fuera de alcance

- No se modifica GestionAcademicaGREELEC ni su base de datos.
- No se cambia el árbol universidad/grado/curso/cuatrimestre.
- No se añaden campos al modelo de dominio ni migraciones SQL.
- No se cambian rutas existentes `learn/...` ni la página de resumen por asignatura.
- No se instaló el navegador integrado de OpenCode: devolvió
  `browser.unsupported` por incompatibilidad de revisiones; no se ha verificado
  que instalar una actualización lo resuelva. El análisis se hizo leyendo el
  código de ambas apps.

## 6. Evidencia y límites (AGENTS.md)

- Este documento describe un cambio de UI planeado, **no** una funcionalidad
  implementada ni verificada. Ninguna prueba ha sido ejecutada todavía.
- La validación con soluciones oficiales (regla 11) no aplica: el cambio no
  afecta motores de cálculo.
- Al terminar la implementación se reportará: archivos tocados, comandos
  ejecutados y su resultado real, y lo que queda sin verificar (por ejemplo,
  apariencia en tema oscuro o en resoluciones concretas si no se comprueban).
