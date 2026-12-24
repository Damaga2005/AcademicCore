# SPDX-License-Identifier: MIT
"""Todas las pantallas y secciones, sin ratón: a cada control se llega con el tabulador y tiene un nombre que leer,
y nada se pulsa solo con el ratón. No prueba un lector de pantalla de verdad ni que los nombres sean buenos."""

from __future__ import annotations

import re

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QMetaObject, QObject, QPointF, Qt, QThreadPool  # noqa: E402
from PySide6.QtGui import QAccessible  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_subjects import _class, _items, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import routes  # noqa: E402
from academic_core.ui.lab_sections import sections  # noqa: E402

#: Dibujos que se pulsan y no se alcanzan con el tabulador, con lo que hace lo mismo desde el teclado.
ELSEWHERE = {"sheetMouse": "el esquema que tiene debajo («sheet»): flechas e Intro", "screenArea": "los campos de los dos cursores", "labSheet": "las listas de cada punta",
             "cmosDrawing": "los botones de cada entrada y «Elegir el siguiente»", "asmdWaves": "«Anterior» y «Siguiente»", "groupWaves": "«Anterior» y «Siguiente»",
             "asyncMap": "sus casillas quietas, que sí se alcanzan"}
PLACES = [r.id for r in (*routes.ROUTES, *routes.NEW_ROUTES)]
PLACES += [f"part:{k}" for k, s in sections().items() if s.kind == "sección"]
PARTS = 6


def _reached(item) -> bool:
    while item is not None:
        if item.activeFocusOnTab():
            return True
        item = item.parentItem()
    return False


def _faults(widget) -> list[tuple]:
    out = []
    for i in _items(widget.rootObject()):
        if not i.isVisible() or not i.isEnabled() or i.width() <= 0:
            continue
        name = i.objectName().split(":")[0]
        if i.activeFocusOnTab():
            told = QAccessible.queryAccessibleInterface(i)
            if told is None or not told.text(QAccessible.Text.Name).strip() or told.role() in (QAccessible.Role.NoRole, QAccessible.Role.Client):
                out.append(("sin nombre", _class(i), name, told.text(QAccessible.Text.Name) if told else ""))
            elif i.metaObject().indexOfProperty("cursorPosition") >= 0 and not re.search(r"[^\W\d_]", told.text(QAccessible.Text.Name)):
                out.append(("el nombre es un ejemplo", _class(i), name, told.text(QAccessible.Text.Name)))   # «18/12/2026»
        clicks = [h for h in i.children() if h.metaObject().className() == "QQuickTapHandler" and h.property("enabled")]
        if (clicks or (_class(i) == "QQuickMouseArea" and i.acceptedMouseButtons().value)) and name not in ELSEWHERE and not _reached(i):
            out.append(("solo con ratón", _class(i), name))
    return out


@pytest.mark.parametrize("part", range(PARTS))
def test_everything_without_a_mouse(screen, part):  # noqa: F811
    QAccessible.setActive(True)                             # los botones toman su texto como nombre solo si alguien lo va a leer
    try:
        widget, nav = screen("home", 1440, 2400)
        wrong = {}
        for place in PLACES[part::PARTS]:
            nav.go(place)
            QTest.qWait(80)
            QThreadPool.globalInstance().waitForDone(20000)
            QTest.qWait(80)
            found = _faults(widget)
            if found:
                wrong[place] = found
        assert not wrong
    finally:
        QAccessible.setActive(False)


def test_the_check_sees_a_fault(screen):  # noqa: F811
    """La revisión no pasa por no mirar: un botón sin texto y un campo sin nombre los caza."""
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent
    QAccessible.setActive(True)
    try:
        widget, _nav = screen("home", 1440, 900)
        assert not _faults(widget)
        c = QQmlComponent(widget.engine())
        c.setData(b"import QtQuick\nimport QtQuick.Controls.Basic\nColumn { TextField { width: 50 } Item { width: 9; height: 9; MouseArea { anchors.fill: parent } } }", QUrl())
        extra = c.create()
        extra.setParentItem(widget.rootObject())
        assert [f[0] for f in _faults(widget)] == ["sin nombre", "solo con ratón"]
        extra.setParentItem(None)
        extra.deleteLater()
    finally:
        QAccessible.setActive(False)


def _popups(widget) -> list:
    out = []
    for o in widget.rootObject().findChildren(QObject):
        meta = o.metaObject()
        while meta is not None and meta.className() != "QQuickPopup":
            meta = meta.superClass()
        if meta is not None and not o.metaObject().className().startswith(("ToolTip", "AcToast")):
            out.append(o)
    return out


def _within(item, box) -> bool:
    while item is not None and item is not box:
        item = item.parentItem()
    return item is not None


@pytest.mark.parametrize("part", range(3))
def test_every_dialog_without_a_mouse(screen, part):  # noqa: F811
    """Al abrirse, el foco entra; el tabulador no se escapa por detrás; todo tiene nombre, y Esc lo cierra.

    Se abren sin rellenar, como están en cada pantalla: lo que solo sale con datos no se ve aquí."""
    QAccessible.setActive(True)
    try:
        widget, nav = screen("home", 1440, 1400)
        window, seen, wrong = widget.quickWindow(), set(), {}
        for place in [r.id for r in (*routes.ROUTES, *routes.NEW_ROUTES)][part::3]:
            nav.go(place)
            QTest.qWait(80)
            QThreadPool.globalInstance().waitForDone(20000)
            QTest.qWait(50)
            for p in _popups(widget):
                kind = p.metaObject().className().split("_QML")[0]
                key = (kind, p.objectName(), p.property("title"))
                if key in seen or not (p.property("modal") or p.property("parent").isVisible()):
                    continue
                QMetaObject.invokeMethod(p, "open")
                QTest.qWait(220)
                if not p.property("opened"):               # un menú sin nada dentro
                    continue
                seen.add(key)
                box = p.property("contentItem").parentItem()
                bad = _faults(widget)
                if p.property("focus") and not _within(window.activeFocusItem(), box):
                    bad.append("el foco no entra")
                for _ in range(15 if p.property("modal") else 0):
                    QTest.keyClick(widget, Qt.Key.Key_Tab)
                    if not _within(window.activeFocusItem(), box):
                        bad.append("el tabulador se escapa")
                        break
                QTest.keyClick(widget, Qt.Key.Key_Escape)
                QTest.qWait(220)
                if p.property("opened"):
                    bad.append("Esc no lo cierra")
                    QMetaObject.invokeMethod(p, "close")
                    QTest.qWait(220)
                if bad:
                    wrong[place, *key] = bad
        assert not wrong and len(seen) >= 8
    finally:
        QAccessible.setActive(False)


def test_a_date_is_chosen_with_the_keys(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 1400)
    nav.go("calendar")
    QTest.qWait(80)
    form = next(p for p in _popups(widget) if p.objectName() == "activityDialog")
    QMetaObject.invokeMethod(form, "open")
    QTest.qWait(250)
    field = next(i for i in _items(form.property("contentItem")) if i.objectName() == "activityDay")
    button = field.findChild(QObject, "datePick")
    month = field.findChild(QObject, "datePopup")

    def keys(text: str, *pressed) -> str:
        field.setProperty("text", text)
        QMetaObject.invokeMethod(button, "clicked")
        QTest.qWait(250)
        for k in pressed:
            QTest.keyClick(widget, k)
            QTest.qWait(30)
        QTest.keyClick(widget, Qt.Key.Key_Return)
        QTest.qWait(200)
        assert not month.property("opened") and form.property("opened")
        return field.property("text")
    K = Qt.Key
    assert keys("18/12/2026") == "18/12/2026"               # se abre en el mes escrito, no en el de hoy
    assert keys("31/1/2027", K.Key_PageDown) == "28/2/2027"
    assert keys("30/12/2026", K.Key_Right, K.Key_Down) == "7/1/2027"
    assert keys("5/3/2024", K.Key_Up) == "27/2/2024"


def test_with_things_inside(screen, core, tmp_path):  # noqa: F811
    """Una asignatura y un proyecto con de todo: tareas, archivos, notas, circuitos y enlaces."""
    from test_qml_projects import _full as project
    from test_qml_subjects import SID
    from test_qml_subjects import _full as subject
    subject(core)
    pid = core.projects.create("Práctica 2", SID, "active").stable_id
    project(core, pid, tmp_path)
    QAccessible.setActive(True)
    try:
        widget, nav = screen("home", 1440, 3000)
        wrong = {}
        for place in ("home", "calendar", "learn/subjects", *(f"learn/subject/{t}" for t in ("summary", "activities", "grades", "planning")), "projects", *(f"projects/{t}" for t in ("summary", "tasks", "check", "files", "circuits", "items", "edit"))):
            (nav.openSubject(SID) if place.startswith("learn/subject/") else nav.openProject(pid) if place.startswith("projects/") else None)
            nav.go(place)
            QTest.qWait(150)
            found = _faults(widget)
            if found:
                wrong[place] = found
        assert not wrong
    finally:
        QAccessible.setActive(False)


def test_the_dialogs_fit_in_a_narrow_window(screen):  # noqa: F811
    widget, nav = screen("home", 390, 900)
    seen, wrong = set(), {}
    for place in [r.id for r in (*routes.ROUTES, *routes.NEW_ROUTES)]:
        nav.go(place)
        QTest.qWait(80)
        QThreadPool.globalInstance().waitForDone(20000)
        QTest.qWait(50)
        for p in _popups(widget):
            key = (p.metaObject().className().split("_QML")[0], p.objectName(), p.property("title"))
            if key in seen or not p.property("modal"):
                continue
            QMetaObject.invokeMethod(p, "open")
            QTest.qWait(220)
            seen.add(key)
            inside = p.property("contentItem")
            box = inside.parentItem()
            left, wide = box.mapToScene(QPointF(0, 0)).x(), box.width()
            bad = ["el diálogo se sale"] if left < 0 or left + wide > 390 else []
            slides = {j for i in _items(inside) if _class(i).startswith(("PickStrip", "SlideBar")) or i.metaObject().className() == "QQuickFlickable" and i.property("clip") for j in _items(i)}   # se desliza de lado
            left, wide = inside.mapToScene(QPointF(0, 0)).x(), inside.width()
            for i in _items(inside):
                x = i.mapToScene(QPointF(0, 0)).x()
                if i not in slides and i.isVisible() and i.width() and _class(i).startswith(("Ac", "OptionBox", "ToggleChip", "SlideBar", "PickStrip")) and (x < left - 1 or x + i.width() > left + wide + 1):
                    bad.append((_class(i), i.property("text") or i.objectName()))
            if bad:
                wrong[place, *key] = bad
            QMetaObject.invokeMethod(p, "close")
            QTest.qWait(200)
    assert not wrong and len(seen) >= 25
