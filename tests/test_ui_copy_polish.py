# SPDX-License-Identifier: MIT
"""UI copy consistency pass: visible captions are Spanish and honest.

Text/copy only. These tests check the widgets a user actually reads (panel
titles, field captions, palette rows, status messages, tooltips), not the
engine. Fixture patterns follow tests/test_ui_search.py and tests/test_ux_polish.py.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ACORE_REDUCE_MOTION", "1")

import ast  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtWidgets import QDateEdit, QDialog, QLabel  # noqa: E402


# --------------------------------------------------------------------------- #
# fixtures / helpers
# --------------------------------------------------------------------------- #
class _FakeHit:
    def __init__(self, title, kind):
        self.title = title
        self.kind = kind
        self.ref = ""


class _FakeSearch:
    def __init__(self, hits):
        self._hits = list(hits)

    def search(self, query, limit=30):
        q = (query or "").strip().lower()
        if len(q) < 2:
            return []
        return [h for h in self._hits if q in h.title.lower()][:limit]


class _FakeCore:
    def __init__(self, hits=()):
        self.unified_search = _FakeSearch(hits)


class _FakeExercises:
    def library_keys(self):
        return []

    def describe(self, key):
        return {"key": key, "equation": ""}


class _FakeApp:
    exercises = _FakeExercises()


@pytest.fixture
def make_dialog(qtbot):
    def _make(hits=()):
        from academic_core.ui.search import SearchDialog
        dlg = SearchDialog(_FakeCore(hits), goto=[("Ir a Inicio", "home")])
        qtbot.addWidget(dlg)
        dlg.show()
        return dlg
    return _make


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    window = AcademicMainWindow(core)
    qtbot.addWidget(window)
    return window


OWNED_MODULES = (
    "subject_views.py", "dialogs.py", "exercises.py", "bode.py",
    "simulacion_cola.py", "main_window.py", "search.py",
)


def _string_literals(module_name):
    """All plain string literals (not f-string fragments) in an owned module."""
    import academic_core.ui as ui_pkg
    path = Path(ui_pkg.__file__).parent / module_name
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


# --------------------------------------------------------------------------- #
# 1-2. Activities panel headers use the existing LABEL map
# --------------------------------------------------------------------------- #
def test_activities_panel_headers_use_label_map(qtbot):
    from academic_core.ui.subject_views import ActivitiesView
    from academic_core.ui.workspace import Panel
    view = ActivitiesView()
    qtbot.addWidget(view)
    view.show_activities({"assignments": [("P1", "done")], "exams": [("Parcial", "done")]})
    titles = {p.title_label.text() for p in view.findChildren(Panel)}
    assert {"Entregas", "Exámenes"} <= titles
    assert not ({"Assignments", "Exams", "Labs", "Topics"} & titles)


def test_activities_plain_text_uses_label_map(qtbot):
    from academic_core.ui.subject_views import ActivitiesView
    view = ActivitiesView()
    qtbot.addWidget(view)
    view.show_activities({"exams": [("Parcial", "sin_evaluar")]})
    text = view.toPlainText()
    assert "Exámenes: 1" in text and "Exámenes:" in text
    assert "Exams" not in text and "exams:" not in text


# --------------------------------------------------------------------------- #
# 3. Date field special text is Spanish
# --------------------------------------------------------------------------- #
def test_date_special_value_text_is_spanish(monkeypatch):
    import academic_core.ui.dialogs as dialogs
    seen = {}

    def fake_exec(self):
        # Captured here: the dialog (and its QDateEdit) is gone once prompt_form returns.
        seen["special"] = self.findChild(QDateEdit).specialValueText()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(dialogs.DialogFrame, "exec", fake_exec)
    out = dialogs.prompt_form(None, "Fecha de prueba",
                              [("f", "Fecha", None, "date")])
    assert out is not None
    assert seen["special"] == "Sin fecha"
    assert "(none)" not in seen["special"]


# --------------------------------------------------------------------------- #
# 4. Math row captions are Spanish; accessible names and widgets unchanged
# --------------------------------------------------------------------------- #
def test_math_captions_are_spanish_and_accessible_names_kept(qtbot):
    from academic_core.ui.exercises import ExercisePanel
    panel = ExercisePanel(_FakeApp())
    qtbot.addWidget(panel)
    captions = {w.text() for w in panel.findChildren(QLabel)
                if w.property("role") == "key"}
    assert {"Variable", "Desde", "Hasta"} <= captions
    assert not ({"var", "from", "to"} & captions)
    assert panel.math_var.accessibleName() == "Variable"
    assert panel.math_lower.accessibleName() == "Límite inferior"
    assert panel.math_upper.accessibleName() == "Límite superior"


# --------------------------------------------------------------------------- #
# 5-7. Search palette rows and the kind-label map
# --------------------------------------------------------------------------- #
def test_palette_rows_use_spanish_kind_labels(make_dialog):
    hits = [_FakeHit("Nota demo", "note"),
            _FakeHit("Asignatura demo", "subject"),
            _FakeHit("Hito demo", "milestone"),
            _FakeHit("Tarea demo", "task"),
            _FakeHit("Documento demo", "document"),
            _FakeHit("Enlace demo", "link")]
    dlg = make_dialog(hits)
    dlg.search_box.setText("demo")  # 2+ chars (the real service enforces a minimum)
    rows = [dlg.result_list.item(i).text() for i in range(dlg.result_list.count())]
    assert any(row.startswith("nota:") for row in rows)
    assert any(row.startswith("asignatura:") for row in rows)
    for row in rows:
        assert not row.startswith(("note:", "subject:", "milestone:", "task:",
                                   "document:", "link:", "professor:", "resource:"))


def test_palette_unknown_kind_uses_neutral_word(make_dialog):
    dlg = make_dialog([_FakeHit("Misterio", "tipo_interno_nuevo")])
    dlg.search_box.setText("misterio")
    rows = [dlg.result_list.item(i).text() for i in range(dlg.result_list.count())]
    assert any(row.startswith("elemento:") for row in rows)
    assert all("tipo_interno_nuevo" not in row for row in rows)


def test_kind_label_map_covers_known_kinds_and_falls_back():
    from academic_core.ui.search import KIND_LABEL, kind_label
    expected = {"note": "nota", "subject": "asignatura", "milestone": "hito",
                "task": "tarea", "document": "documento", "link": "recurso",
                "professor": "profesor"}
    for kind, label in expected.items():
        assert KIND_LABEL[kind] == label
        assert kind_label(kind) == label
    assert kind_label("no_existe") == "elemento"


# --------------------------------------------------------------------------- #
# 8-9. "No destination" status message never prints a raw internal kind
# --------------------------------------------------------------------------- #
def _fake_search_dialog(monkeypatch, kind):
    import academic_core.ui.search as search

    class _Hit:
        ref = ""
        title = "X"

    _Hit.kind = kind

    class _Dialog:
        def __init__(self, *args, **kwargs):
            pass

        def exec(self):
            return 1

        def selection(self):
            return ("hit", _Hit())

    monkeypatch.setattr(search, "SearchDialog", _Dialog)


def test_no_destination_message_uses_spanish_kind(win, monkeypatch):
    _fake_search_dialog(monkeypatch, "milestone")
    win._open_search()
    message = win.statusBar().currentMessage()
    assert "hito" in message
    assert "milestone" not in message


def test_no_destination_message_unknown_kind_uses_neutral_word(win, monkeypatch):
    _fake_search_dialog(monkeypatch, "weird_internal_kind")
    win._open_search()
    message = win.statusBar().currentMessage()
    assert "elemento" in message
    assert "weird_internal_kind" not in message


# --------------------------------------------------------------------------- #
# 10. Bode CSV requirement is visible, not tooltip-only
# --------------------------------------------------------------------------- #
def test_bode_csv_helper_label_is_visible(qtbot):
    from academic_core.ui.bode import BodePlot
    bode = BodePlot()
    qtbot.addWidget(bode)
    bode.show()
    helper = bode.findChild(QLabel, "AyudaImportarCSV")
    assert helper is not None
    assert helper.isVisible()
    assert "f[Hz],H[dB]" in helper.text()
    assert "(o x,curva,y)" in helper.text()
    assert "dos columnas" in helper.text()


# --------------------------------------------------------------------------- #
# 11. Session dock has an honest title (static info, not a log)
# --------------------------------------------------------------------------- #
def test_session_dock_title_is_honest(win):
    title = win.session_dock.windowTitle()
    assert title == "Información de la sesión"
    assert "Registro de sesión" not in title


# --------------------------------------------------------------------------- #
# 12. Queue simulation tooltip is plain Spanish
# --------------------------------------------------------------------------- #
def test_cola_params_tooltip_has_no_internal_function_name(qtbot):
    from academic_core.ui.simulacion_cola import PanelCola
    panel = PanelCola(lambda _tipo: None)
    qtbot.addWidget(panel)
    tip = panel.params.toolTip()
    assert tip == "Parámetros del análisis de colas, como objeto JSON"
    assert "análisis de corre" not in tip


# --------------------------------------------------------------------------- #
# 13. No stale copy token survives in any owned module's string literals
# --------------------------------------------------------------------------- #
def test_no_stale_visible_tokens_in_owned_modules():
    stale_exact = {
        "(none)", "var", "from", "to",
        "Registro de sesión",
        "Parámetros del análisis de corre, como objeto JSON",
    }
    stale_phrases = ("análisis de corre",)
    found = []
    raw_kind_prefixes = ("note:", "subject:", "milestone:", "task:",
                         "document:", "link:", "professor:", "resource:")
    for module in OWNED_MODULES:
        for value in _string_literals(module):
            if value in stale_exact or value.startswith(raw_kind_prefixes):
                found.append((module, value))
            for phrase in stale_phrases:
                if phrase in value:
                    found.append((module, value))
    assert found == []
