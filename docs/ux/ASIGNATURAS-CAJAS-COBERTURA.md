# Asignaturas por curso: alcance y evidencia

La página `learn/subjects` usa `AcademicQueries.tree()` y muestra tarjetas con
el tema de Academic Core. No conecta ni importa datos de GREELEC. La navegación
anterior `learn/...` y el árbol académico se conservan.

| Alcance | Implementación y supuestos | Evidencia local | Estado / límites |
|---|---|---|---|
| Agrupación y datos | `ui/subjects_view.py`: agrupa por `Subject.course`; 0 se muestra como no especificado. | `tests/test_subjects_view.py`, `tests/test_subjects_view_cards.py` | Casos concretos; no se infiere el curso del año académico. |
| Búsqueda, filtros y orden | `SubjectsView`; la búsqueda y filtros usan datos cargados en memoria. | `tests/test_subjects_view.py` | Casos de prueba concretos; no es una auditoría exhaustiva. |
| Selección y actualización | `ui/main_window.py`: abre el resumen con la asignatura seleccionada y actualiza tras cambios de árbol. | `tests/test_shell_navtree.py`, `tests/test_product_navigation.py` | Debe verificarse también con uso real y datos propios. |
| Curso al crear una asignatura | `ui/main_window.py`: el formulario guarda el curso en el campo existente; 0 significa sin especificar y no se aceptan valores negativos. | `tests/test_product_navigation.py` | No corrige automáticamente asignaturas ya creadas sin curso. |
| Curso en asignaturas existentes | Acción «Cambiar curso» en cada tarjeta; usa el servicio de actualización existente y conserva los demás campos. | `tests/test_subject_course_edit.py` | No asigna cursos automáticamente; cambios simultáneos entre la última lectura y la escritura no se han probado. |
| Apariencia y reflujo | `ui/theme.py`, `ui/subjects_view.py`; el número de columnas cambia con el ancho. | `tests/test_theme_no_hex.py`, `tests/test_theme_contrast.py`, `tests/test_subjects_view.py` | Pruebas Qt en las dimensiones ejercitadas; revisión visual y accesibilidad completas pendientes. |
| Progreso y próxima entrega | No se muestran en la página actual: no se ha establecido una fuente equivalente y fiable. | No aplica. | Pendiente; no se calculan valores aproximados como si fueran oficiales. |
| Integración con GREELEC | Sin importación ni enlace a su base de datos. | No aplica. | Fuera de alcance de este cambio. |

Las ejecuciones concretas y sus resultados deben consultarse en el informe de
la sesión; la presencia de tests no demuestra que hayan pasado en CI ni que
su cobertura sea exhaustiva.

En Windows, con `QT_QPA_PLATFORM=offscreen` y `PYTHONUTF8=1`:

- `python -m pytest -o addopts= tests/test_subjects_view.py tests/test_subjects_view_cards.py tests/test_subjects_routes.py tests/test_theme_no_hex.py tests/test_theme_contrast.py -q`: 114 pasadas (antes del último ajuste de guardado de curso, que solo afecta a `main_window.py`).
- La batería que incluía `tests/test_subject_course_edit.py` terminó con 126 pasadas y un fallo de anchura en tema oscuro a 500 px. Después se separaron el título y las insignias en filas y se reforzó esa prueba; `python -m pytest -o addopts= tests/test_subjects_view.py tests/test_subjects_view_cards.py tests/test_theme_no_hex.py tests/test_theme_contrast.py -q` dio 111 pasadas. La batería combinada completa no se ha repetido tras este ajuste.
- `python -m pytest -o addopts= tests/test_subject_course_edit.py::test_course_save_preserves_changes_made_while_dialog_is_open tests/test_subject_course_edit.py::test_course_save_keeps_moved_subject_visible_when_old_course_is_filtered -q`: 2 pasadas.
- Una batería anterior de navegación, Inicio y páginas registradas terminó con 34 pasadas; se ejecutó antes de añadir la edición de curso.
- Suite completa, CI y revisión visual manual: no ejecutadas.
