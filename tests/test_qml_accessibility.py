# SPDX-License-Identifier: MIT
"""Todas las pantallas y secciones, sin ratón: a cada control se llega con el tabulador y tiene un nombre que leer,
y nada se pulsa solo con el ratón. No prueba un lector de pantalla de verdad ni que los nombres sean buenos."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QThreadPool  # noqa: E402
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
                out.append(("sin nombre", _class(i), name))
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
