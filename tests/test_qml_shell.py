# SPDX-License-Identifier: MIT
"""UI-21: rutas de la barra lateral, historial y marco QML sin avisos."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, Qt, qInstallMessageHandler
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
    QTest.qWait(200)
    QTest.keyClick(widget, Qt.Key_Left, Qt.AltModifier)
    assert nav.current == "labs"  # con la búsqueda abierta no se navega por detrás
    QTest.keyClick(widget, Qt.Key_Escape)
    QTest.qWait(200)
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
    assert (nav.subjectName, nav.subjectId) == ("Circuitos I", "subject:c1")
    assert [c["text"] for c in nav.crumbs] == ["Asignaturas", "Circuitos I", "Resumen"]


def test_unknown_subject_or_project_only_warn(qapp, core):
    nav = qml_nav.Nav(core=core)
    said = []
    nav.message.connect(said.append)
    assert not nav.openSubject("subject:no-existe")
    nav.go("project:no-existe|files|3")
    assert nav.current == "home" and len(said) == 2


def test_subject_has_its_own_tabs(qapp, core):
    nav = qml_nav.Nav(core=core)
    widget = qml_nav.create_shell(nav)
    widget.resize(1440, 900)
    widget.show()
    nav.openSubject("subject:c1")
    QTest.qWait(50)
    assert nav.sections == []  # la ficha lleva sus pestañas dentro, como la maqueta
    widget.close()


def test_crumbs_never_go_under_the_search_box(shell):
    widget, nav, _messages = shell
    seen = set()
    for route in ("labs", "engineering/multiplex", "engineering/convolution"):
        nav.go(route)
        for width in (390, 700, 800, 1000, 1440):
            widget.resize(width, 700)
            QTest.qWait(30)
            crumbs, box = (next(i for i in _items(widget.rootObject()) if i.objectName() == name) for name in ("crumbs", "search"))
            fits = crumbs.mapToScene(QPointF(0, 0)).x() + crumbs.width() + 12 <= box.mapToScene(QPointF(0, 0)).x()
            assert fits == (crumbs.opacity() == 1) == crumbs.isEnabled(), (route, width)
            seen.add(fits)
    assert seen == {True, False}


def test_labs_sidebar_groups_signals_circuits_electronics(qapp):
    nav = qml_nav.Nav()
    nav.go("labs")
    assert [s["label"] for s in nav.sections] == [
        "Todos", "Matemáticas", "Física", "Lógica digital", "Aeroespacial",
        "Señales y sistemas", "Circuitos", "Electrónica",
    ]
    assert nav.labTabs == []

    nav.go("engineering/fourier")
    assert [s["label"] for s in nav.sections if s["active"]] == ["Señales y sistemas"]
    assert len(nav.labTabs) == 10
    assert nav.labTabs[1] == {"id": "engineering/fourier", "text": "Señales y Fourier"}
    assert [c["text"] for c in nav.crumbs] == ["Laboratorios", "Señales y sistemas", "Señales y Fourier"]

    nav.go("engineering/analysis")
    assert [s["label"] for s in nav.sections if s["active"]] == ["Circuitos"]
    assert [t["text"] for t in nav.labTabs] == ["Resolver", "Transformar", "Simular y medir", "Laboratorio virtual"]

    nav.go("engineering/control")
    assert [s["label"] for s in nav.sections if s["active"]] == ["Electrónica"]
    assert len(nav.labTabs) == 7
    assert any(t["id"] == "engineering/control" for t in nav.labTabs)

    nav.go("engineering/digital-logic")
    assert [s["label"] for s in nav.sections if s["active"]] == ["Lógica digital"]
    assert nav.labTabs == []


def test_screen_cache_and_responsive_sections_toggle(shell):
    widget, nav, messages = shell
    root = widget.rootObject()
    screen_host = next(i for i in _items(root) if i.objectName() == "screen")
    toggle = next(i for i in _items(root) if i.objectName() == "toggleSections")

    nav.go("labs")
    QTest.qWait(30)
    labs_item = screen_host.property("item")
    assert labs_item is not None
    assert toggle.isVisible()

    # Al volver a una pantalla ya visitada se reutiliza la instancia cacheada
    nav.go("home")
    QTest.qWait(20)
    nav.go("labs")
    QTest.qWait(20)
    assert screen_host.property("item") is labs_item

    # En ventana ancha el botón pliega y despliega la columna de secciones
    assert root.property("sectionsOpen") is True
    toggle.clicked.emit()
    QTest.qWait(20)
    assert root.property("sectionsOpen") is False
    toggle.clicked.emit()
    QTest.qWait(20)
    assert root.property("sectionsOpen") is True

    # En ventana estrecha el botón abre el cajón superpuesto y navegar lo cierra
    widget.resize(650, 700)
    QTest.qWait(30)
    assert root.property("drawerOpen") is False
    toggle.clicked.emit()
    QTest.qWait(20)
    assert root.property("drawerOpen") is True
    nav.go("learn/math")
    QTest.qWait(20)
    problems = [m for m in messages if ".qml" in m or "svg" in m.lower()]
    assert not problems, problems[:5]
