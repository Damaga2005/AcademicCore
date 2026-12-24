# SPDX-License-Identifier: MIT
"""UI-9: la pantalla de ejercicios de Física (la misma hoja que la de Matemáticas)."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_math import _named  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import physics_drill as X  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_drill import PhysicsDrillBridge  # noqa: E402
from academic_core.ui.qml_physics import PhysicsBridge  # noqa: E402


def _good(b):
    return X.said(b._found).split(" = ")[1]


def _say(b, text):
    b.typed(text)
    b.check()
    _wait(b)
    return b.view


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("learn/physics")
        QTest.qWait(50)
        physics, drill = (widget.rootContext().contextProperty(n) for n in ("physics", "physex"))
        _wait(physics)
        physics.go("drill")
        QTest.qWait(50)
        _wait(drill)
        QTest.qWait(80)
        return widget, physics, drill
    return open_


def test_wrong_then_right(qapp):
    nav = qml_nav.Nav(core=None)
    b = PhysicsDrillBridge(nav, PhysicsBridge(nav))
    b.start()
    _wait(b)
    assert b.view["topic"] == "cinematica" and b.view["level"] == "facil"
    b.typed("36 km")
    assert b.preview["read"] == "= 36000 m" and b.preview["tex"] == ""
    b.typed("rápido")
    assert b.preview["read"] == ""
    v = _say(b, "1")
    assert not v["right"] and v["mark"]["text"] and v["score"].startswith("0 de 1") and len(b._missed) == 1
    assert _say(b, _good(b))["right"] and b.view["score"].startswith("1 de 1")


def test_from_the_keyboard_and_into_the_calculator(opened):
    widget, physics, b = opened()
    _named(widget, "drillInput").forceActiveFocus()
    QTest.keyClicks(widget, "7 m")
    QTest.qWait(50)
    assert _named(widget, "drillRead").isVisible()
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(b)
    b.reveal()
    _wait(b)
    QTest.qWait(80)
    assert b.view["steps"] and all(s["lines"] for s in b.view["steps"])
    page = _page(widget)
    page.setProperty("contentY", max(0, page.property("contentHeight") - page.height()))
    QTest.qWait(50)
    drill = b._found
    _click(widget, _named(widget, "drillOpen"))
    _wait(physics)
    assert physics.view["place"] == "desk" and physics.view["ready"] and physics._op == drill.op and physics._entry == drill.entry


@pytest.mark.parametrize("w", [640, 1024, 1440])
@pytest.mark.parametrize("topic, level", [("calor", "dificil"), ("magnetismo", "dificil"), ("condensadores", "dificil")])
def test_nothing_overflows(opened, w, topic, level):
    widget, _physics, b = opened(w, 900)
    b.pickTopic(topic)
    _wait(b)
    b.pickLevel(level)
    _wait(b)
    b.hint()
    _say(b, "1")
    b.reveal()
    _wait(b)
    QTest.qWait(80)
    assert _overflowing(_page(widget)) == []


@pytest.mark.parametrize("theme", [{"mode": "dark"}, {"contrast": "high"}])
def test_other_themes(opened, theme):
    assert opened(**theme)[2].view["ready"]


def test_a_mistake_opens_in_the_calculator(core, screen):  # noqa: F811
    d = X.make("corriente", "media", 2)
    core.error_notebook.note_physics(d, "3 Ω", False, "Ese no es el valor.")
    widget, nav = screen("errors")
    book, physics = (widget.rootContext().contextProperty(n) for n in ("notebook", "physics"))
    detail = book.detail
    assert detail["subject"] == "Física" and detail["opens"] == "Abrir en la calculadora" and detail["method"]
    nav.go(detail["route"])
    _wait(physics)
    QTest.qWait(80)
    assert nav.current == "learn/physics" and physics._op == d.op and json.dumps(physics._entry) == json.dumps(d.entry) and physics.view["ready"]


def test_help_does_not_count_as_known(core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    b = PhysicsDrillBridge(nav, PhysicsBridge(nav))
    b.start()
    _wait(b)
    b.hint()
    assert _say(b, _good(b))["right"] and core.error_answers.answers("physics") == []
    b.next()
    _wait(b)
    assert "cuaderno de errores" in _say(b, "12345")["mark"]["text"]
    (m,) = core.error_notebook.all()
    assert m.origin == "physics" and m.given == "12345"
