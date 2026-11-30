# Asignaturas: cajas tipo GREELEC Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sustituir la vista de asignaturas por curso en Academic Core por una rejilla de tarjetas Qt con el sistema visual propio, y renombrar el área "Aprender" a "Asignaturas".

**Architecture:** Se añade una ruta `learn/subjects` y un módulo `ui/subjects_view.py` con `SubjectInfo` (datos), `SubjectCard` (caja) y `SubjectsView` (rejilla + filtros). La ventana principal registra la nueva página; el árbol académico sigue intacto. Solo se lee a través de `app.queries`.

**Tech Stack:** Python 3.11+, PySide6 6.x, pytest + pytest-qt, QSS de `ui/theme.py`.

## Global Constraints

- Solo Academic Core: **no modificar** GestionAcademicaGREELEC ni su base de datos.
- Los IDs de ruta `learn/...` existentes **no se renombran**; solo se añade `learn/subjects`.
- Sin cambios en `domain/`, migraciones SQL ni escritura en base de datos: la vista es de solo lectura.
- Ningún color literal fuera de `ui/theme.py` (tests `test_theme_no_hex.py`).
- Las tarjetas usan tokens de tema en tiempo de pintado; claro/oscuro/alto contraste deben seguir funcionando.
- Los tests fijan actualmente **20** rutas/páginas; pasarán a **21**.
- Cada tarea termina con una prueba ejecutada y un commit.

---

### Task 1: Ruta nueva y renombrado del área

**Files:**
- Modify: `src/academic_core/ui/routes.py`
- Modify: `src/academic_core/ui/main_window.py` (menú *Ir*)
- Modify: `src/academic_core/ui/shell.py` (tooltip)
- Modify: `src/academic_core/ui/dashboard.py` (texto del botón)
- Modify: `tests/test_product_dashboard.py:91`, `tests/test_product_navigation.py:31`, `tests/test_ux_routes.py:48`, `tests/test_ux_shell.py:126`
- Test: `tests/test_subjects_routes.py` (nuevo)

**Interfaces:**
- Consumes: `routes.AREAS`, `routes.ROUTES`, `routes.LEGACY`, `routes.area_default`.
- Produces: `routes.resolve("learn/subjects")` → `Route(id="learn/subjects", area="learn", label="Asignaturas", target="subjects")`; `area_default("learn")` → esa ruta.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_subjects_routes.py
# SPDX-License-Identifier: MIT
"""La página de asignaturas y el renombrado del área learn."""


def test_learn_area_is_renamed():
    from academic_core.ui import routes
    assert ("learn", "Asignaturas") in routes.AREAS
    assert ("learn", "Aprender") not in routes.AREAS
    assert routes.area_label("learn") == "Asignaturas"


def test_subjects_route_is_the_landing_page_of_the_area():
    from academic_core.ui import routes
    route = routes.resolve("learn/subjects")
    assert route is not None
    assert (route.area, route.label, route.target) == ("learn", "Asignaturas", "subjects")
    assert routes.area_default("learn").id == "learn/subjects"
    assert routes.resolve("subjects").id == "learn/subjects"
    assert "learn/subjects" in [r.id for r in routes.sections("learn")]


def test_existing_learn_routes_are_unchanged():
    from academic_core.ui import routes
    ids = {r.id for r in routes.ROUTES}
    for rid in ("learn/subject/summary", "learn/subject/activities", "learn/subject/grades",
                "learn/subject/planning", "learn/mastery", "learn/library", "learn/documents",
                "learn/math", "learn/physics"):
        assert rid in ids
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_subjects_routes.py -q`
Expected: FAIL — `AssertionError` en `test_learn_area_is_renamed` (sigue "Aprender").

- [ ] **Step 3: Write minimal implementation**

En `src/academic_core/ui/routes.py`:
```python
AREAS: tuple[tuple[str, str], ...] = (
    ("home", "Inicio"),
    ("learn", "Asignaturas"),
    ("practice", "Practicar"),
    ("engineering", "Circuitos electrónicos"),
    ("settings", "Ajustes"),
)
```
```python
ROUTES: tuple[Route, ...] = (
    Route("home", "home", "Inicio", "dashboard", section=False),
    Route("learn/subjects", "learn", "Asignaturas", "subjects"),
    Route("learn/subject/summary", "learn", "Resumen", "overview", needs_subject=True),
    # ... el resto sin cambios ...
)
```
```python
LEGACY: dict[str, str] = {
    "home": "home",
    "subjects": "learn/subjects",
    "overview": "learn/subject/summary",
    # ... el resto sin cambios ...
}
```
En `src/academic_core/ui/main_window.py`, dentro de `_build_go_menu`:
```python
    ("Asignaturas", (("Asignaturas", "learn/subjects"), ("Resumen", "overview"))),
```
En `src/academic_core/ui/shell.py` (línea del tooltip):
```python
self.context_chip.setToolTip("Asignatura activa: clic para elegirla en Asignaturas")
```
En `src/academic_core/ui/dashboard.py`:
```python
self.continue_button.setText("Abrir Asignaturas")
```
(su acción `("route", "learn/subject/summary")` se deja como está: ese botón abre el resumen de la asignatura contextual.)

Actualizar también los tests que fijan las etiquetas antiguas (mismo commit):
```python
# tests/test_product_dashboard.py:91
    assert dash.continue_button.text() == "Abrir Asignaturas"
# tests/test_product_navigation.py:31
    for expected in ("Inicio", "Asignaturas", "Practicar", "Circuitos electrónicos", "Ajustes"):
# tests/test_ux_routes.py:48
    assert [t for t, _ in subject] == ["Asignaturas", "Circuitos I", "Notas"]
# tests/test_ux_shell.py:126
    assert win.subject_header.crumb_texts == ["Asignaturas", item.text(0), "Notas"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_subjects_routes.py -q`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add tests/test_subjects_routes.py src/academic_core/ui/routes.py src/academic_core/ui/main_window.py src/academic_core/ui/shell.py src/academic_core/ui/dashboard.py
git commit -m "feat(ux): ruta learn/subjects y area learn renombrada a Asignaturas [skip ci]"
```

---

### Task 2: Datos de las cajas y widget `SubjectCard`

**Files:**
- Create: `src/academic_core/ui/subjects_view.py` (primera mitad)
- Test: `tests/test_subjects_view_cards.py` (nuevo)

**Interfaces:**
- Consumes: `app.queries.tree()`, `app.queries.activities_by_subject(sid)`, `app.queries.upcoming_deadlines(today, limit)`.
- Produces: `SubjectInfo` (dataclass con `stable_id, name, acronym, credits, course, term_label, kind, state, final_grade, progress, next_deadline`), `collect_subjects(queries, today=None) -> list[SubjectInfo]`, `SubjectCard(info, parent=None)` con señal `open_subject = Signal(str)`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_subjects_view_cards.py
# SPDX-License-Identifier: MIT
from types import SimpleNamespace
from PySide6.QtCore import Qt

from academic_core.ui.subjects_view import SubjectInfo, SubjectCard, collect_subjects


class FakeQueries:
    def tree(self):
        return [{
            "university": SimpleNamespace(name="U"),
            "degrees": [{
                "degree": SimpleNamespace(name="Grado"),
                "years": [{
                    "year": SimpleNamespace(label="2025-26"),
                    "terms": [{
                        "term": SimpleNamespace(label="Cuatrimestre 1"),
                        "subjects": [SimpleNamespace(
                            stable_id="subject:circuitos", name="Circuitos", acronym="CIR",
                            credits=6.0, course=1, kind="obligatoria", state="cursando",
                            final_grade=None, term_id="term:c1")],
                    }],
                }],
            }],
        }]

    def activities_by_subject(self, sid):
        return {"assignments": [SimpleNamespace(status="graded")],
                "tasks": [SimpleNamespace(state="pendiente")],
                "exams": [], "projects": [], "labs": []}

    def upcoming_deadlines(self, today, limit=20):
        return [SimpleNamespace(subject_id="subject:circuitos", title="Examen",
                                due="2026-12-10T09:00:00")]


def test_collect_subjects_reads_the_hierarchy_and_the_deadline():
    infos = collect_subjects(FakeQueries(), today=None)
    assert len(infos) == 1
    i = infos[0]
    assert (i.stable_id, i.acronym, i.course, i.term_label) == (
        "subject:circuitos", "CIR", 1, "Cuatrimestre 1")
    assert i.progress == 0.5
    assert i.next_deadline == "Examen — 2026-12-10"


def test_collect_subjects_uses_year_position_when_course_is_zero():
    q = FakeQueries()
    q.tree()[0]["degrees"][0]["years"][0]["terms"][0]["subjects"][0].course = 0
    assert collect_subjects(q)[0].course == 1


def test_card_shows_the_greelec_fields_and_emits_on_enter(qtbot):
    info = SubjectInfo("subject:circuitos", "Circuitos", "CIR", 6.0, 1,
                       "Cuatrimestre 1", "obligatoria", "cursando", "7,5", 0.5,
                       "Examen — 2026-12-10")
    card = SubjectCard(info)
    qtbot.addWidget(card)
    assert "CIR" in card.accessibleName() and "Circuitos" in card.accessibleName()
    assert "6 créditos" in card.meta.text()
    assert "1º curso" in card.meta.text()
    assert "7,5" in card.grade_label.text()
    with qtbot.waitSignal(card.open_subject, timeout=1000) as sig:
        qtbot.keyClick(card, Qt.Key.Key_Return)
    assert sig.args == ["subject:circuitos"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_subjects_view_cards.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'academic_core.ui.subjects_view'`.

- [ ] **Step 3: Write minimal implementation**

```python
# src/academic_core/ui/subjects_view.py
# SPDX-License-Identifier: MIT
"""Asignaturas por curso: tarjetas Qt con el sistema visual de Academic Core."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from academic_core.ui import theme
from academic_core.ui.workspace import EmptyState

DONE_STATUS = {"submitted", "graded", "archived", "hecha", "cancelada", "done", "cancelled"}
STATE_BADGE = {"cursando": "RUNNING", "superada": "SUCCESS", "no_superada": "ERROR",
               "pendiente": "IDLE", "no_elegida": "IDLE"}


@dataclass(frozen=True)
class SubjectInfo:
    stable_id: str
    name: str
    acronym: str
    credits: float
    course: int
    term_label: str
    kind: str
    state: str
    final_grade: str | None
    progress: float | None  # 0..1, None cuando no hay actividades
    next_deadline: str | None


def _done(item) -> bool:
    value = getattr(item, "status", None) or getattr(item, "state", "") or ""
    return str(value).lower() in DONE_STATUS


def collect_subjects(queries, today: date | None = None) -> list[SubjectInfo]:
    today = today or date.today()
    next_by_id: dict[str, str] = {}
    for d in queries.upcoming_deadlines(today, limit=1000):
        next_by_id.setdefault(d.subject_id, f"{d.title} — {d.due[:10]}")
    out: list[SubjectInfo] = []
    for uni in queries.tree():
        for deg in uni["degrees"]:
            for year_pos, yr in enumerate(deg["years"], start=1):
                for tm in yr["terms"]:
                    term_label = tm["term"].label or tm["term"].kind
                    for s in tm["subjects"]:
                        acts = queries.activities_by_subject(s.stable_id)
                        groups = [acts.get(k, []) for k in
                                  ("assignments", "tasks", "exams", "projects", "labs")]
                        total = sum(len(g) for g in groups)
                        done = sum(1 for g in groups for a in g if _done(a))
                        grade = s.final_grade.replace(".", ",") if s.final_grade else None
                        out.append(SubjectInfo(
                            stable_id=s.stable_id, name=s.name, acronym=s.acronym,
                            credits=s.credits, course=s.course or year_pos,
                            term_label=term_label, kind=s.kind, state=s.state,
                            final_grade=grade,
                            progress=done / total if total else None,
                            next_deadline=next_by_id.get(s.stable_id)))
    return out


class SubjectCard(QFrame):
    """Caja de asignatura: cabecera, insignias, meta, nota, progreso y entrega."""

    open_subject = Signal(str)

    def __init__(self, info: SubjectInfo, parent=None):
        super().__init__(parent)
        self.info = info
        self.setObjectName("SubjectCard")
        title = f"{info.acronym} — {info.name}".strip(" —")
        self.setAccessibleName(title)
        self.setToolTip(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)
        head = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setProperty("role", "card-title")
        title_label.setWordWrap(True)
        head.addWidget(title_label, 1)
        head.addWidget(self._badge(info.state, STATE_BADGE.get(info.state, "IDLE")))
        head.addWidget(self._badge("Optativa" if info.kind == "optativa" else "Obligatoria", "IDLE"))
        lay.addLayout(head)
        self.meta = QLabel(f"{info.credits:g} créditos · {info.course}º curso · {info.term_label}")
        self.meta.setProperty("role", "card-meta")
        lay.addWidget(self.meta)
        self.grade_label = QLabel()
        self.grade_label.setProperty("role", "card-meta")
        if info.final_grade:
            self.grade_label.setText(f"Nota: {info.final_grade}")
        else:
            self.grade_label.hide()
        lay.addWidget(self.grade_label)
        if info.progress is not None:
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(round(info.progress * 100))
            bar.setAccessibleName("Progreso de la asignatura")
            lay.addWidget(bar)
        if info.next_deadline:
            due = QLabel(f"Próxima entrega: {info.next_deadline}")
            due.setProperty("role", "card-meta")
            lay.addWidget(due)

    @staticmethod
    def _badge(text: str, state: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("role", "subject-badge")
        t = theme.current_tokens()
        bg, fg = theme.status_colors(state, t)
        label.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:{t.radius_sm}px; "
                            f"padding:2px 6px;")
        return label

    def mousePressEvent(self, event):  # noqa: N802 - Qt override
        self.open_subject.emit(self.info.stable_id)
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):  # noqa: N802 - Qt override
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.open_subject.emit(self.info.stable_id)
            event.accept()
            return
        super().keyPressEvent(event)
```

Añadir a `theme.stylesheet()` (bloque QSS, justo después de las reglas de `Panel`):
```python
QFrame[objectName="SubjectCard"] {{
    background: {t.card}; border: 1px solid {t.hairline}; border-radius: {t.radius_lg}px;
}}
QFrame[objectName="SubjectCard"]:hover {{ border-color: {t.accent}; }}
QFrame[objectName="SubjectCard"]:focus {{ border: 2px solid {t.accent}; }}
QLabel[role="card-title"] {{ color: {t.ink}; font-size: {t.font_body}px; font-weight: 600; }}
QLabel[role="card-meta"] {{ color: {t.secondary}; font-size: {t.font_caption}px; }}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_subjects_view_cards.py -q`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/academic_core/ui/subjects_view.py src/academic_core/ui/theme.py tests/test_subjects_view_cards.py
git commit -m "feat(ux): tarjetas de asignatura con datos de Academic Core [skip ci]"
```

---

### Task 3: Rejilla, filtros y estado vacío

**Files:**
- Modify: `src/academic_core/ui/subjects_view.py` (añadir `SubjectsView`)
- Test: `tests/test_subjects_view.py` (nuevo)

**Interfaces:**
- Consumes: `SubjectInfo`, `SubjectCard`, `collect_subjects` de la Task 2.
- Produces: `SubjectsView(queries, parent=None)` con señal `open_subject = Signal(str)` y método `refresh()`; atributos `self.search`, `self.course_box`, `self.state_chips`, `self.type_chips`, `self.grid`, `self.empty`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_subjects_view.py
# SPDX-License-Identifier: MIT
from types import SimpleNamespace

from academic_core.ui.subjects_view import SubjectsView


class Queries:
    def tree(self):
        return [{
            "university": SimpleNamespace(name="U"),
            "degrees": [{
                "degree": SimpleNamespace(name="Grado"),
                "years": [
                    {"year": SimpleNamespace(label="1"),
                     "terms": [{"term": SimpleNamespace(label="C1"), "subjects": [
                         SimpleNamespace(stable_id="subject:a", name="Alpha", acronym="AL",
                                         credits=6.0, course=1, kind="obligatoria",
                                         state="cursando", final_grade=None)]}]},
                    {"year": SimpleNamespace(label="2"),
                     "terms": [{"term": SimpleNamespace(label="C2"), "subjects": [
                         SimpleNamespace(stable_id="subject:b", name="Beta", acronym="BE",
                                         credits=4.0, course=2, kind="optativa",
                                         state="pendiente", final_grade=None)]}]},
                ],
            }],
        }]

    def activities_by_subject(self, sid):
        return {"assignments": [], "tasks": [], "exams": [], "projects": [], "labs": []}

    def upcoming_deadlines(self, today, limit=20):
        return []


def test_view_renders_one_card_per_subject(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    assert len(view.cards()) == 2


def test_filter_by_course_and_type(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    view.course_box.setCurrentIndex(2)  # "2º curso"
    assert [c.info.stable_id for c in view.cards()] == ["subject:b"]
    view.course_box.setCurrentIndex(0)
    view.type_chips["optativa"].click()
    assert [c.info.stable_id for c in view.cards()] == ["subject:b"]


def test_search_and_empty_state(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    view.search.setText("zzz")
    assert view.cards() == []
    assert view.empty.isVisible()


def test_click_emits_subject_id(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    with qtbot.waitSignal(view.open_subject, timeout=1000) as sig:
        view.cards()[0].mousePressEvent(None)
    assert sig.args == ["subject:a"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_subjects_view.py -q`
Expected: FAIL — `ImportError: cannot import name 'SubjectsView'`.

- [ ] **Step 3: Write minimal implementation**

Añadir al final de `src/academic_core/ui/subjects_view.py`:
```python
class SubjectsView(QScrollArea):
    """Página «Asignaturas»: rejilla de cajas agrupadas por curso."""

    open_subject = Signal(str)

    def __init__(self, queries, parent=None):
        super().__init__(parent)
        self.setObjectName("SubjectsView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.queries = queries
        self._infos: list[SubjectInfo] = []
        root = QWidget()
        self.setWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(12)

        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar asignaturas…")
        self.search.setAccessibleName("Buscar asignaturas")
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search, 1)
        self.course_box = QComboBox()
        self.course_box.setAccessibleName("Filtrar por curso")
        self.course_box.addItem("Todos los cursos", 0)
        bar.addWidget(self.course_box)
        outer.addLayout(bar)

        chips = QHBoxLayout()
        self.state_chips = {
            "todas": QPushButton("Todas", checkable=True),
            "cursando": QPushButton("Cursando", checkable=True),
            "superada": QPushButton("Superadas", checkable=True),
            "pendiente": QPushButton("Pendientes", checkable=True),
        }
        self.type_chips = {
            "todos": QPushButton("Todas", checkable=True),
            "obligatoria": QPushButton("Obligatorias", checkable=True),
            "optativa": QPushButton("Optativas", checkable=True),
        }
        for group in (self.state_chips, self.type_chips):
            for chip in group.values():
                chip.setProperty("role", "section")
                chips.addWidget(chip)
        self.state_chips["todas"].setChecked(True)
        self.type_chips["todos"].setChecked(True)
        outer.addLayout(chips)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        outer.addLayout(self.grid, 1)
        self.empty = EmptyState("Sin asignaturas",
                                "Crea una asignatura o cambia los filtros.", icon="search")
        outer.addWidget(self.empty, 1)
        self.empty.hide()

        self.search.textChanged.connect(lambda _t: self.refresh())
        self.course_box.currentIndexChanged.connect(lambda _i: self.refresh())
        for group in (self.state_chips, self.type_chips):
            for chip in group.values():
                chip.clicked.connect(lambda _c=False, g=group, b=chip: self._pick(g, b))
        self.refresh()

    def _pick(self, group, button):
        for chip in group.values():
            chip.setChecked(chip is button)
        self.refresh()

    def refresh(self) -> None:
        self._infos = collect_subjects(self.queries)
        courses = sorted({i.course for i in self._infos})
        current = self.course_box.currentData()
        self.course_box.blockSignals(True)
        self.course_box.clear()
        self.course_box.addItem("Todos los cursos", 0)
        for c in courses:
            self.course_box.addItem(f"{c}º curso", c)
        idx = self.course_box.findData(current if current in courses else 0)
        self.course_box.setCurrentIndex(max(idx, 0))
        self.course_box.blockSignals(False)

        state = "todas" if self.state_chips["todas"].isChecked() else next(
            k for k, b in self.state_chips.items() if b.isChecked())
        kind = "todos" if self.type_chips["todos"].isChecked() else next(
            k for k, b in self.type_chips.items() if b.isChecked())
        course = self.course_box.currentData()
        term = self.search.text().strip().casefold()
        shown = [i for i in self._infos
                 if (not course or i.course == course)
                 and (state == "todas" or i.state == state)
                 and (kind == "todos" or i.kind == kind)
                 and (not term or term in i.name.casefold() or term in i.acronym.casefold())]

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        width = max(self.viewport().width(), 640)
        columns = max(1, min(4, width // 320))
        for n, info in enumerate(shown):
            card = SubjectCard(info)
            self.grid.addWidget(card, n // columns, n % columns)
            card.open_subject.connect(self.open_subject.emit)
        self.empty.setVisible(not shown)

    def cards(self) -> list[SubjectCard]:
        return [self.grid.itemAt(i).widget() for i in range(self.grid.count())]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_subjects_view.py -q`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/academic_core/ui/subjects_view.py tests/test_subjects_view.py
git commit -m "feat(ux): rejilla de Asignaturas con filtros por curso y estado vacio [skip ci]"
```

---

### Task 4: Conectar la página y actualizar los tests de recuento

**Files:**
- Modify: `src/academic_core/ui/main_window.py`
- Modify: `tests/test_one_page_per_route.py`
- Modify: `tests/test_shell_navtree.py`
- Modify: `tests/test_no_horizontal_overflow.py:46`, `tests/test_product_navigation.py:40`, `tests/test_ui.py:18`, `tests/test_ui_authoring.py:23`, `tests/test_ui_engineering.py:17`, `tests/test_ux_engineering.py:337`, `tests/test_ux_shell.py:44`

**Interfaces:**
- Consumes: `SubjectsView(queries)`, `routes.resolve`, `AcademicMainWindow._select_subject`, `navigate_to`.
- Produces: `win.subjects_panel`, `win._pages["subjects"]`, clic en tarjeta → `learn/subject/summary` con la asignatura seleccionada.

- [ ] **Step 1: Write the failing test**

Añadir a `tests/test_one_page_per_route.py`:
```python
def test_twentyone_routes_resolve_to_twentyone_distinct_pages(qtbot, tmp_path):
    from academic_core.ui import routes
    win = _win(qtbot, tmp_path)
    assert len(routes.ROUTES) == 21
    pages = [win._pages[r.target] for r in routes.ROUTES]
    assert len({id(p) for p in pages}) == 21
```
Cambiar el test existente `test_twenty_routes_resolve_to_twenty_distinct_pages` para que compruebe 21 (o eliminarlo y dejar solo el nuevo). Actualizar también:
```python
# tests/test_no_horizontal_overflow.py:45-46
def test_the_inventory_is_the_21_routes():
    assert len(routes.ROUTES) == 21
```python
# tests/test_product_navigation.py:40
    assert win.tabs.count() == before == 21  # one page per route (§8.0)
# tests/test_ui.py:18, tests/test_ui_authoring.py:23, tests/test_ui_engineering.py:17,
# tests/test_ux_engineering.py:337, tests/test_ux_shell.py:44
#   cambiar 20 -> 21 en el comentario y en el assert de tabs.count()
```
Además, tests/test_ui.py:19-22 usa índices relativos a count() para comprobar las
pestañas Analizador lógico / Matemáticas / Física / Señales; al añadir una pestaña esos
índices se desplazan. Sustituir esas cuatro aserciones por búsquedas por widget, p. ej.:
```python
    assert win.tabs.tabText(win.tabs.indexOf(win.logic_analyzer_panel)) == 'Analizador lógico'
    assert win.tabs.tabText(win.tabs.indexOf(win.math_panel)) == 'Matemáticas'
    assert win.tabs.tabText(win.tabs.indexOf(win.physics_panel)) == 'Física'
    assert win.tabs.tabText(win.tabs.indexOf(win.signals_panel)) == 'Señales'
```

Añadir a `tests/test_shell_navtree.py`:
```python
def test_subjects_page_is_reachable_and_opens_the_selected_subject(win, qtbot):
    win.navigate_to("learn/subjects")
    assert win._route.id == "learn/subjects"
    assert win.tabs.currentWidget() is win._pages["subjects"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_one_page_per_route.py tests/test_shell_navtree.py -q`
Expected: FAIL — `KeyError: 'subjects'` o `AssertionError: 20 != 21`.

- [ ] **Step 3: Write minimal implementation**

En `main_window.py`, después de crear `self.tab_overview` (bloque «center tabs»):
```python
        from academic_core.ui.subjects_view import SubjectsView
        self.subjects_panel = SubjectsView(app.queries)
        self.subjects_panel.open_subject.connect(self._open_subject)
        self.tabs.addTab(self.subjects_panel, "Asignaturas")
```
En `_init_shell`, dentro de `_pages`:
```python
            "subjects": self.subjects_panel,
            "dashboard": self.dashboard_panel, "overview": self.tab_overview,
```
Añadir `"subjects"` al conjunto `standard` de densidad (la rejilla necesita el margen estándar).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_one_page_per_route.py tests/test_shell_navtree.py tests/test_subjects_routes.py tests/test_subjects_view.py tests/test_subjects_view_cards.py -q`
Expected: todos pasan.

- [ ] **Step 5: Run the broader targeted checks**

Run:
```bash
pytest -q tests/test_theme_no_hex.py tests/test_theme_contrast.py tests/test_ux_certification.py tests/test_layout_defects.py tests/test_ui_components.py tests/test_no_horizontal_overflow.py tests/test_product_navigation.py tests/test_product_dashboard.py tests/test_ux_routes.py tests/test_ux_shell.py
```
Expected: todos pasan. Si `test_ux_certification` falla por la página nueva, ajustar solo lo que comprueba la cuenta de páginas; no relajar aserciones de comportamiento.

- [ ] **Step 6: Commit**

```bash
git add src/academic_core/ui/main_window.py tests/test_one_page_per_route.py tests/test_shell_navtree.py
git commit -m "feat(ux): pagina Asignaturas conectada al shell [skip ci]"
```

---

## Self-review

- **Cobertura de la spec:** rename (Task 1), ruta y página (Tasks 1 y 4), caja con campos GREELEC (Task 2), filtros/curso/estado vacío (Task 3), solo lectura (Tasks 2-3), tema sin hex (Task 2), tests (Tasks 1-4), fuera de alcance documentado en la spec. Sin huecos.
- **Placeholders:** ninguno; todos los pasos de código llevan el contenido real.
- **Consistencia de tipos:** `SubjectInfo` → `SubjectCard(info)` → `SubjectsView.cards() -> list[SubjectCard]` → `open_subject(str)` → `_open_subject(str)`; estable en las cuatro tareas.

## Evidencia

Los comandos y resultados se ejecutarán durante la implementación; este plan no afirma que las pruebas ya pasaron. Al terminar se reportará la salida real de cada comando, los archivos modificados y lo que quede sin verificar.