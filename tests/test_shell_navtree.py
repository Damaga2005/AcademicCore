# SPDX-License-Identifier: MIT
"""Shell of the visual-shell spec (§6.1-6.3, §6.6), phase 4.

Offscreen render at 1440×900 under the app QSS; no real window manager.
"""

from __future__ import annotations

import os

import pytest


@pytest.fixture()
def win(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    qtbot.addWidget(w)
    w.resize(1440, 900)
    w.show()
    qtbot.waitExposed(w)
    return w


def test_all_21_routes_are_reachable_from_the_rail(win, qtbot):
    from academic_core.ui import routes
    assert set(win.rail.items) == {r.id for r in routes.ROUTES}
    for r in routes.ROUTES:
        win.navigate_to("home" if r.id != "home" else "settings")
        win.rail.items[r.id].click()
        assert win._route.id == r.id, r.id
        assert win.tabs.currentWidget() is win._pages[r.target]


def _add_subject(win, name="Circuitos I"):
    term = next(sid for kind, sid in win._index.values() if kind == "term")
    return win.app.svc.create_subject(name, term, acronym="C1", credits=6.0)


def test_subjects_page_refreshes_on_route_change(win, qtbot):
    subject = _add_subject(win)
    win.navigate_to("learn/subjects")
    assert [c.info.stable_id for c in win.subjects_panel.cards()] == [subject.stable_id]


def test_subjects_page_is_reachable_and_opens_the_selected_subject(win, qtbot):
    subject = _add_subject(win)
    win._refresh_tree()  # the service writes do not refresh the tree by themselves
    win.navigate_to("learn/subjects")
    assert win._route.id == "learn/subjects"
    assert win.tabs.currentWidget() is win._pages["subjects"]
    [card] = win.subjects_panel.cards()
    assert card.info.stable_id == subject.stable_id
    # Real Qt click on the card itself, at its top-left corner (inside the frame margin,
    # away from any child label). This exercises the card -> view relay end to end.
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    win.subjects_panel.show()
    qtbot.wait(10)  # let the scroll area lay out the card before clicking
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
    assert win._route.id == "learn/subject/summary"
    assert win._subject_id() == subject.stable_id
    assert win.tabs.currentWidget() is win._pages["overview"]


def test_active_rows_are_208_wide_when_expanded(win, qtbot):
    from academic_core.ui import routes
    for r in routes.ROUTES:
        win.navigate_to(r.id)
        qtbot.wait(25)
        item = win.rail.items[r.id]
        assert item.isChecked() and item.width() == 208, (r.id, item.width())


def test_folded_rail_is_64_and_hides_the_subitems(win, qtbot):
    win.rail.set_collapsed(True, animate=False)
    qtbot.wait(5)
    assert win.rail.width() == 64
    assert not any(b.isVisible() for subs in win.rail.subitems.values() for b in subs)
    assert all(b.isVisible() for b in win.rail.buttons.values())
    assert not win.topbar.brand.isVisible() and win.topbar.brand_slot.width() == 64


def test_ctrl_numbers_still_navigate(win):
    from PySide6.QtGui import QShortcut
    shortcuts = {sc.key().toString(): sc for sc in win.findChildren(QShortcut)}
    for key, area in (("Ctrl+1", "home"), ("Ctrl+2", "learn"), ("Ctrl+3", "practice"),
                      ("Ctrl+4", "engineering"), ("Ctrl+5", "settings")):
        shortcuts[key].activated.emit()
        assert win._route.area == area, key


def test_menu_and_status_bar_are_hidden_but_f11_still_works(win, qtbot):
    from PySide6.QtCore import Qt
    assert not win.menuBar().isVisible() and not win.statusBar().isVisible()
    assert win.fullscreen_action in win.actions()  # on the window, so it fires with the menu hidden
    assert win.go_menu.actions()  # the menus are kept (spec §6.6)
    win.activateWindow()
    qtbot.keyClick(win, Qt.Key.Key_F11)
    assert win.fullscreen_action.isChecked()
    win.fullscreen_action.setChecked(False)


def test_status_messages_still_reach_the_user(win):
    win.statusBar().showMessage("Esa asignatura ya no existe", 4000)
    assert win.topbar.notice.isVisible() and win.topbar.notice.text() == "Esa asignatura ya no existe"
    win.statusBar().clearMessage()
    assert not win.topbar.notice.isVisible()


def test_long_notice_is_elided_and_never_covers_the_search_field(win, qtbot):
    long = "Base de datos: C:\\Users\\alguien\\AppData\\Local\\Temp\\una\\ruta\\muy\\larga\\academic.db"
    for width in (1440, 989):
        win.resize(width, 700)
        win.statusBar().showMessage(long)
        qtbot.wait(5)
        n, s = win.topbar.notice, win.topbar.search_button
        assert n.geometry().left() >= s.geometry().right(), width
        assert n.toolTip() == long or n.text() == long
    win.statusBar().clearMessage()


def test_top_bar_is_48_with_the_search_field_centred_on_the_window(win):
    assert win.topbar.height() == 48 and win.topbar.width() == win.width()
    s = win.topbar.search_button
    assert (s.width(), s.height()) == (320, 32)
    centre = s.mapTo(win, s.rect().center()).x()
    assert abs(centre - win.width() // 2) <= 1


def test_group_folds_when_it_is_the_current_area_and_remembers_it(win, qtbot):
    win.navigate_to("engineering/lab")
    group = win.rail.buttons["engineering"]
    group.click()  # expanded and current: it folds, no navigation
    assert not win.rail.is_expanded("engineering") and win._route.id == "engineering/lab"
    assert not any(b.isVisible() for b in win.rail.subitems["engineering"])
    from academic_core.ui.state_store import shell_settings
    assert str(shell_settings().value("shell/nav_expanded/engineering")) == "0"
    group.click()  # folded: it opens and lands on the last section
    assert win.rail.is_expanded("engineering") and win._route.id == "engineering/lab"


def test_navigating_into_a_folded_group_opens_it(win):
    win.navigate_to("practice/plan")
    win.rail.set_expanded("practice", False)
    win.navigate_to("practice/sessions")
    assert win.rail.is_expanded("practice") and win.rail.items["practice/sessions"].isVisible()


def test_arrow_keys_fold_and_unfold_the_focused_group(win, qtbot):
    from PySide6.QtCore import Qt
    group = win.rail.buttons["learn"]
    qtbot.keyClick(group, Qt.Key.Key_Left)
    assert not win.rail.is_expanded("learn") and group.accessibleDescription() == "contraído"
    qtbot.keyClick(group, Qt.Key.Key_Right)
    assert win.rail.is_expanded("learn") and group.accessibleDescription() == "expandido"


def test_settings_shortcuts_open_their_section(win):
    win.navigate_to("home")
    win.rail.shortcuts["appearance"].click()
    assert win._route.id == "settings" and win.focusWidget() is win.appearance_box
    win.rail.shortcuts["data"].click()
    assert win.focusWidget() is win.btn_open_data
    win.rail.shortcuts["about"].click()
    assert win._route.id == "settings"


def test_home_badge_counts_only_what_home_lists(win):
    win.rail.set_badge("home", 3)
    assert win.rail.buttons["home"].badge == 3
    win.rail.set_badge("home", 0)
    assert win.rail.buttons["home"].badge == 0 and not win.rail.buttons["home"].accessibleDescription()
    assert win.rail.buttons["practice"].badge == 0  # Sessions/Practice: no badge source (spec §6.3)


def test_palette_lists_the_menu_commands(win, qtbot):
    from academic_core.ui.search import SearchDialog
    dlg = SearchDialog(win.app, win, goto=[], commands=win._palette_commands())
    qtbot.addWidget(dlg)
    labels = [dlg.result_list.item(i).text() for i in range(dlg.result_list.count())]
    assert {"Pantalla completa", "Información de la sesión", "Módulos de circuitos…"} <= set(labels)
    dlg.search_box.setText("pantalla")
    assert dlg.selection()[0] == "command"
    dlg.selection()[1]()
    assert win.fullscreen_action.isChecked()
    win.fullscreen_action.setChecked(False)


def _first_ink_column(widget):
    # Grab the row's region from its window, not the row alone: a bare
    # ``widget.grab()`` leaves the unpainted background transparent on some
    # platforms (Qt offscreen on Linux), and the lightness check below ignores
    # alpha, so the ink would never be found. The window grab composites the
    # real parent background under the row, as it appears on screen.
    from PySide6.QtCore import QPoint, QRect
    top = widget.window()
    img = top.grab(QRect(widget.mapTo(top, QPoint(0, 0)), widget.size())).toImage()
    bg = img.pixelColor(img.width() // 2, 1)
    for x in range(img.width()):
        for y in range(img.height()):
            c = img.pixelColor(x, y)
            if abs(c.lightness() - bg.lightness()) > 60:
                return x
    return None


def test_rail_rows_read_left_aligned(win, qtbot):
    # Regression: QToolButton centred the text of the Expanding rows (spec §6.3).
    win.navigate_to("home")
    qtbot.wait(5)
    item = win.rail.items["learn/subject/summary"]
    x = _first_ink_column(item)
    assert x is not None and 36 <= x <= 44, x  # text at 40 px, under the group text
    group = win.rail.buttons["learn"]
    assert 6 <= _first_ink_column(group) <= 10  # the 18 px icon at 8 px
