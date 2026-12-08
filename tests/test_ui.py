"""UI gate: application boots on Windows and offscreen with real domain."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.application import AcademicApp  # noqa: E402
from academic_core.config import Settings  # noqa: E402
from academic_core.ui.main_window import AcademicMainWindow  # noqa: E402


def test_main_window_boots_with_real_domain(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    assert "Academic Core" in win.windowTitle()
    assert win.tabs.count() == 21  # 21 pages, one per route (spec visual-shell §8.0): the 13 F15 pages + Aerospace + Sessions/Plan/Mastery + Math + Physics + Signals labs + Asignaturas
    assert win.tabs.tabText(win.tabs.indexOf(win.subjects_panel)) == "Asignaturas"
    assert win.tabs.tabText(win.tabs.indexOf(win.logic_analyzer_panel)) == "Analizador lógico"
    assert win.tabs.tabText(win.tabs.indexOf(win.math_panel)) == "Matemáticas"
    assert win.tabs.tabText(win.tabs.indexOf(win.physics_panel)) == "Física"
    assert win.tabs.tabText(win.tabs.indexOf(win.signals_panel)) == "Señales"
    assert win.tree.topLevelItemCount() >= 1  # demo hierarchy present
    assert "Elige una asignatura" in win.tab_overview.toPlainText()


def test_create_subject_action_in_empty_state(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    assert hasattr(win, "btn_create_subject")
    assert win.btn_create_subject.text() == "Crear asignatura…"
    win.navigate_to("overview")  # the context panel lives in the Learn area
    win.show()
    assert win.btn_create_subject.isVisible()
    win.tree.clearSelection()  # force the no-subject state deterministically
    message = win.tab_overview.toPlainText()
    assert "Elige una asignatura" in message
    assert "Crear asignatura" in message


def test_create_subject_action_opens_subject_form(qtbot, tmp_path, monkeypatch):
    """The empty-state button selects a term and opens the existing subject form."""
    import academic_core.ui.main_window as mw

    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    calls = []

    def fake_prompt(parent, title, fields, **kwargs):
        calls.append((title, win._selection()[0]))
        return None  # cancel: we only verify the wiring, not persistence

    monkeypatch.setattr(mw, "prompt_form", fake_prompt)
    win.tree.clearSelection()
    win.btn_create_subject.click()
    assert calls == [("Subject", "term")]


def test_navigation_persists_shell_route(qtbot, tmp_path, monkeypatch):
    """Navigation writes the current route to shell_settings() (UX AUDIT S-06)."""
    from academic_core.ui.state_store import shell_settings
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    win.navigate_to("settings")
    st = shell_settings()
    st.sync()  # flush/refresh from the isolated ini before reading
    assert st.value("shell/route") == "settings"
