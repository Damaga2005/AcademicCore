# SPDX-License-Identifier: MIT
"""UI-21: rutas de la barra lateral, historial y marco QML sin avisos."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QObject, Qt, qInstallMessageHandler
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtTest import QTest

from academic_core.ui import qml_nav, routes


def test_rail_covers_every_route_once():
    ids = [i for _k, _l, group in routes.RAIL for i in group]
    assert len(ids) == len(set(ids))
    assert set(ids) == {r.id for r in routes.ROUTES} | {r.id for r in routes.NEW_ROUTES}
    assert [label for _k, label, _g in routes.RAIL] == [
        "Inicio", "Calendario", "Asignaturas", "Biblioteca", "Practicar", "Laboratorios",
        "Proyectos", "Ajustes"]
    assert set(qml_nav.ICONS) == {key for key, _l, _g in routes.RAIL}


def test_history_and_crumbs(qapp):
    nav = qml_nav.Nav()
    nav.go("labs")
    nav.go("learn/physics")
    assert [c["text"] for c in nav.crumbs] == ["Laboratorios", "Física"]
    nav.back()
    assert nav.current == "labs" and nav.canForward
    nav.forward()
    assert nav.current == "learn/physics" and not nav.canForward
    nav.go("no-existe")
    assert nav.current == "learn/physics"
    nav.go("learn/subject/grades")
    nav.setSubject("Circuitos I")
    assert [c["text"] for c in nav.crumbs] == ["Asignaturas", "Circuitos I", "Notas"]


@pytest.fixture
def shell(qapp):
    messages: list[str] = []
    previous = qInstallMessageHandler(lambda _t, _c, m: messages.append(m))
    nav = qml_nav.Nav(course="GREELEC · ETSETB")
    widget = qml_nav.create_shell(nav)
    widget.resize(1440, 900)
    widget.show()
    QTest.qWait(100)
    yield widget, nav, messages
    widget.close()
    widget.deleteLater()
    qInstallMessageHandler(previous)


def _items(item):
    for child in item.childItems():
        yield child
        yield from _items(child)


def _control(widget, text):
    return next(i for i in _items(widget.rootObject())
                if i.property("text") == text and i.metaObject().indexOfSignal("clicked()") >= 0)


@pytest.mark.parametrize("width", [1440, 800])
def test_every_route_renders_without_warnings(shell, width):
    widget, nav, messages = shell
    widget.resize(width, 700)
    assert widget.status() == QQuickWidget.Status.Ready, widget.errors()
    for _key, _label, ids in routes.RAIL:
        for route_id in ids:
            nav.go(route_id)
            QTest.qWait(10)
    problems = [m for m in messages if ".qml" in m or "svg" in m.lower()]
    assert not problems, problems[:5]


def test_keyboard_navigates_and_opens_search(shell):
    widget, nav, _ = shell
    opened = []
    nav.searchRequested.connect(lambda: opened.append(True))
    widget.activateWindow()
    widget.setFocus()
    control = _control(widget, "Laboratorios")
    control.forceActiveFocus(Qt.TabFocusReason)
    QTest.keyClick(widget, Qt.Key_Return)
    assert nav.current == "labs"
    QTest.keyClick(widget, Qt.Key_K, Qt.ControlModifier)
    QTest.keyClick(widget, Qt.Key_Left, Qt.AltModifier)
    assert opened and nav.current == "home"


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.ensure_demo()
    term = app.queries.tree()[0]["degrees"][0]["years"][0]["terms"][0]["term"].stable_id
    app.svc.create_subject("Circuitos I", term, code="CIR1", acronym="C1", credits=6.0)
    return app


def test_subject_and_course_come_from_the_app(qapp, core):
    nav = qml_nav.Nav(core=core)
    uni = core.queries.tree()[0]
    assert uni["university"].name in nav.course
    assert nav.openSubject("subject:c1")
    assert nav.current == "learn/subject/summary"
    assert (nav.subjectName, nav.subjectDetail) == ("Circuitos I", "CIR1 · 6 ECTS")
    assert [c["text"] for c in nav.crumbs] == ["Asignaturas", "Circuitos I", "Resumen"]


def test_unknown_subject_and_result_without_destination_only_warn(qapp, core):
    nav = qml_nav.Nav(core=core)
    said = []
    nav.message.connect(said.append)
    assert not nav.openSubject("subject:no-existe")
    nav.follow(("hit", type("Hit", (), {"ref": "", "kind": "note"})()))
    nav.follow(None)
    assert nav.current == "home" and len(said) == 2 and "nota" in said[1]


def test_palette_selection_navigates(qapp, core):
    nav = qml_nav.Nav(core=core)
    dialog = qml_nav.SearchDialog(core, goto=routes.rail_goto())
    dialog.search_box.setText("Laboratorios: Física")
    dialog.refresh()
    nav.follow(dialog.selection())
    assert nav.current == "learn/physics"
    dialog.search_box.setText("Circuitos I")
    dialog.refresh()
    hit = next(row for row, (kind, _v) in enumerate(dialog._rows) if kind == "hit")
    dialog.result_list.setCurrentRow(hit)
    nav.follow(dialog.selection())
    assert nav.current == "learn/subject/summary" and nav.subjectName == "Circuitos I"


def test_ctrl_k_opens_the_palette_and_block_shows(qapp, core, monkeypatch):
    opened = []
    monkeypatch.setattr(qml_nav, "open_search", lambda nav, parent=None: opened.append(nav))
    nav = qml_nav.Nav(core=core)
    widget = qml_nav.create_shell(nav)
    widget.resize(1440, 900)
    widget.show()
    nav.searchRequested.emit()
    assert opened == [nav]
    block = widget.rootObject().findChild(QObject, "subjectBlock")
    nav.openSubject("subject:c1")
    QTest.qWait(50)
    assert block.property("visible")
    nav.go("home")
    QTest.qWait(50)
    assert not block.property("visible")
    widget.close()
