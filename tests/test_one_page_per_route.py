# SPDX-License-Identifier: MIT
"""One page per route (spec visual-shell §8.0.3).

Each of the 21 routes resolves to its own page widget; no page hosts another
route's page, so a page never inherits another one's minimum width.
"""

from __future__ import annotations

import os

from PySide6.QtWidgets import QWidget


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


def test_all_routes_resolve_to_distinct_pages(qtbot, tmp_path):
    from academic_core.ui import routes
    win = _win(qtbot, tmp_path)
    assert len(routes.ROUTES) == 21
    pages = [win._pages[r.target] for r in routes.ROUTES]
    assert len({id(p) for p in pages}) == 21
    for r in routes.ROUTES:
        win.navigate_to(r.id)
        assert win.tabs.currentWidget() is win._pages[r.target], r.id


def test_twentyone_routes_resolve_to_twentyone_distinct_pages(qtbot, tmp_path):
    from academic_core.ui import routes
    win = _win(qtbot, tmp_path)
    assert len(routes.ROUTES) == 21
    pages = [win._pages[r.target] for r in routes.ROUTES]
    assert len({id(p) for p in pages}) == 21


def test_no_page_contains_another_routes_page(qtbot, tmp_path):
    win = _win(qtbot, tmp_path)
    pages = list(win._pages.values())
    for a in pages:
        for b in pages:
            if a is not b:
                assert not a.isAncestorOf(b), (type(a).__name__, type(b).__name__)


def test_aerospace_no_longer_inherits_the_circuits_minimum_width(qtbot, tmp_path):
    win = _win(qtbot, tmp_path)
    aero = win.aerospace_panel.minimumSizeHint().width()
    assert aero < win.engineering_panel.minimumSizeHint().width()
    # The 700 px bound is measured with the real fonts (spec §11.1, QT_QPA_FONTDIR); the
    # offscreen fallback font is wider (978 px measured), so the bound only holds there.
    if os.environ.get("QT_QPA_FONTDIR"):
        assert aero <= 700
    else:
        assert aero <= 1000


def test_sessions_plan_and_mastery_share_no_widget(qtbot, tmp_path):
    win = _win(qtbot, tmp_path)
    trees = [set(map(id, p.findChildren(QWidget))) | {id(p)}
             for p in (win.sessions_panel, win.plan_panel, win.mastery_panel)]
    assert not (trees[0] & trees[1]) and not (trees[0] & trees[2]) and not (trees[1] & trees[2])
