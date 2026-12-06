# SPDX-License-Identifier: MIT
"""Product navigation contracts: grouped Go-menu over existing tabs.

The 13-tab structure is pinned by UI tests; this shell only ADDS a
grouped navigation layer (Home/Learn/Practice/Engineering/Settings)
that maps onto the existing _navigate() keys. No tab is touched.
"""

from __future__ import annotations

import os


def _win(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    return win


def test_go_menu_exists_with_groups(qtbot, tmp_path):
    win = _win(qtbot, tmp_path)
    names = [a.text() for a in win.menuBar().actions()]
    assert "Ir" in names
    actions = [a.text() for a in win.go_menu.actions() if not a.isSeparator()]
    for expected in ("Inicio", "Asignaturas", "Practicar", "Circuitos electrónicos", "Ajustes"):
        assert any(expected in t for t in actions), actions


def test_go_menu_keeps_library_shortcut(qtbot, tmp_path):
    win = _win(qtbot, tmp_path)
    action = next(a for a in win.go_menu.actions() if a.text() == "Asignaturas: Biblioteca")
    action.trigger()
    assert win._route.id == "learn/library"


def test_tree_refresh_updates_visible_subject_cards(qtbot, tmp_path):
    win = _win(qtbot, tmp_path)
    win.app.ensure_demo()
    win._refresh_tree()
    term = next(sid for kind, sid in win._index.values() if kind == "term")
    win.navigate_to("learn/subjects")
    subject = win.app.svc.create_subject("Circuitos", term, acronym="CI", credits=6.0)
    win._refresh_tree()
    assert subject.stable_id in [card.info.stable_id for card in win.subjects_panel.cards()]
    win.app.svc.delete_subject(subject.stable_id)
    win._refresh_tree()
    assert subject.stable_id not in [card.info.stable_id for card in win.subjects_panel.cards()]


def test_create_subject_form_saves_chosen_course(qtbot, tmp_path, monkeypatch):
    import academic_core.ui.main_window as mw
    win = _win(qtbot, tmp_path)
    win.app.ensure_demo()
    win._refresh_tree()
    win.tree.setCurrentItem(win._first_term())
    fields_seen = []
    def prompt(parent, title, fields, **kwargs):
        fields_seen.extend(fields)
        return {"name": "Circuitos", "code": "", "acronym": "CI", "credits": "6", "course": 2}
    monkeypatch.setattr(mw, "prompt_form", prompt)
    win._add_level()
    assert any(field[0] == "course" for field in fields_seen)
    assert win.app.academic.all_subjects()[0].course == 2


def test_go_menu_navigates_without_touching_tabs(qtbot, tmp_path):
    win = _win(qtbot, tmp_path)
    before = win.tabs.count()
    win.navigate_to("simulation")
    assert win.tabs.currentWidget() is win.simulation_panel
    assert win.tabs.count() == before == 21  # one page per route (§8.0)
    win.navigate_to("lab")
    assert win.tabs.currentWidget() is win.virtual_lab_panel
