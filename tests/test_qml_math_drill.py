# SPDX-License-Identifier: MIT
"""UI-8: la pantalla de ejercicios de Matemáticas."""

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

from academic_core.application import math_drill as X  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_math import MathBridge  # noqa: E402
from academic_core.ui.qml_math_drill import MathDrillBridge  # noqa: E402


def _bridge(topic="limites", level="media"):
    nav = qml_nav.Nav(core=None)
    b = MathDrillBridge(nav, MathBridge(nav))
    b.start()
    _wait(b)
    b.pickTopic(topic)
    _wait(b)
    b.pickLevel(level)
    _wait(b)
    return b


def _answer(b):
    rows = X.answer(b._found)
    return rows[0]["text"] if b._found.made.tipo in ("matriz", "vector") else "; ".join(r["text"] for r in rows)


def _say(b, text):
    b.typed(text)
    b.check()
    _wait(b)
    return b.view


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("learn/math")
        QTest.qWait(50)
        maths, drill = (widget.rootContext().contextProperty(n) for n in ("maths", "mathex"))
        _wait(maths)
        maths.show("drill")
        QTest.qWait(50)
        _wait(drill)
        QTest.qWait(80)
        return widget, maths, drill
    return open_


def test_wrong_then_right_counts_once(qapp):
    b = _bridge()
    v = _say(b, "999")
    assert v["mark"]["title"] == "No es correcto" and not v["right"] and v["score"] == "0 de 1 resueltos en este tema"
    v = _say(b, _answer(b))
    assert v["right"] and v["score"].startswith("1 de 1") and b._missed == []
    _say(b, _answer(b))
    assert b.view["score"].startswith("1 de 1")
    b.typed("1")
    assert b.view["mark"] is None                            # al cambiar la respuesta, la nota de antes se va


def test_seeing_the_solution_does_not_count_as_solved(qapp):
    b = _bridge("integrales", "dificil")
    b.reveal()
    _wait(b)
    v = b.view
    assert v["shown"] and v["answer"][0]["tex"] and v["steps"] and v["score"].startswith("0 de 1")
    assert _say(b, _answer(b))["right"] and b.view["score"].startswith("0 de 1") and len(b._missed) == 1


def test_the_missed_ones_come_back(qapp):
    b = _bridge()
    _say(b, "999")
    first = b.view["seed"], b.view["tex"]
    b.next()
    _wait(b)
    assert b.view["seed"] == first[0] + 1 and b.view["missed"] == 1 and b.view["mark"] is None and b.preview["text"] == ""
    b.retry()
    _wait(b)
    assert (b.view["seed"], b.view["tex"]) == first and b.view["again"] and b.view["missed"] == 0
    assert _say(b, _answer(b))["right"] and b._missed == []
    b.next()
    _wait(b)
    assert b.view["seed"] == first[0] + 1 and not b.view["again"]
    b.retry()
    assert b.view["seed"] == first[0] + 1


def test_hints_one_by_one(qapp):
    b = _bridge()
    total = b.view["left"]
    for k in range(1, total + 1):
        b.hint()
        assert len(b.view["hints"]) == k and b.view["left"] == total - k
    b.hint()
    assert b.view["left"] == 0


def test_what_cannot_be_read_is_said_and_does_not_count(qapp):
    b = _bridge()
    b.typed("x+")
    b.check()
    while b.busy:
        QTest.qWait(10)
    assert b.view["error"] and b.view["mark"] is None and b.view["score"] == ""
    b.typed("4")
    assert b.view["error"] == "" and b.preview["tex"] == "4"


def test_it_is_kept(qapp):
    b = _bridge("series", "facil")
    _say(b, "999")
    b.next()
    _wait(b)
    nav = qml_nav.Nav(core=None)
    again = MathDrillBridge(nav, MathBridge(nav))
    again.start()
    _wait(again)
    assert (again.view["topic"], again.view["level"], again.view["seed"], again.view["missed"]) == ("series", "facil", 2, 1) and again.view["score"].startswith("0 de 1")
    for broken in ("{", json.dumps({"topic": "nada", "level": "media", "seeds": {}, "tally": {}, "missed": []}), json.dumps({"topic": "series", "level": "media", "seeds": {"a": "x"}, "tally": {}, "missed": []})):
        state_store.shell_settings().setValue(MathDrillBridge.KEY, broken)
        assert MathDrillBridge(nav, MathBridge(nav)).view["topic"] == "limites"


def test_from_the_keyboard(opened):
    widget, _maths, b = opened()
    field = _named(widget, "drillInput")
    field.forceActiveFocus()
    QTest.keyClicks(widget, "999")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(b)
    QTest.qWait(50)
    assert _named(widget, "drillMark").isVisible() and not b.view["right"]
    QTest.keyClick(widget, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClicks(widget, _answer(b))
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(b)
    assert b.view["right"]
    seed = b.view["seed"]
    QTest.keyClick(widget, Qt.Key.Key_Return)                # Intro otra vez: el siguiente
    _wait(b)
    QTest.qWait(50)
    assert b.view["seed"] == seed + 1 and field.property("text") == ""


def test_it_opens_in_the_calculator(opened):
    widget, maths, b = opened()
    b.reveal()
    _wait(b)
    QTest.qWait(80)
    page = _page(widget)
    page.setProperty("contentY", max(0, page.property("contentHeight") - page.height()))
    QTest.qWait(50)
    _click(widget, _named(widget, "drillOpen"))
    _wait(maths)
    assert maths.view["place"] == "desk" and maths.ask["op"] == "limite" and maths.view["ready"]
    maths.show("drill")
    QTest.qWait(80)
    assert b.view["shown"]                                   # se vuelve a donde se estaba


@pytest.mark.parametrize("w", [640, 820, 1024, 1440])
@pytest.mark.parametrize("topic, level", [("integrales", "dificil"), ("espacios vectoriales", "dificil"), ("probabilidad", "dificil")])
def test_nothing_overflows(opened, w, topic, level):
    widget, _maths, b = opened(w, 900)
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
    _widget, _maths, b = opened(**theme)
    assert b.view["ready"]


def test_a_mistake_opens_in_the_calculator(core, screen):  # noqa: F811
    d = X.make("derivadas", "facil", 4)
    core.error_notebook.note_math(d, "x^99", False, "No es equivalente a la solución.")
    widget, nav = screen("errors")
    book, maths = (widget.rootContext().contextProperty(n) for n in ("notebook", "maths"))
    detail = book.detail
    assert detail["subject"] == "Matemáticas" and detail["opens"] == "Abrir en la calculadora" and detail["method"]
    assert _overflowing(_page(widget)) == []
    nav.go(detail["route"])
    _wait(maths)
    QTest.qWait(80)
    assert nav.current == "learn/math" and maths._op == d.op and json.dumps(maths._entry) == json.dumps(d.entry) and maths.view["ready"]


def test_help_does_not_count_as_known(core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    b = MathDrillBridge(nav, MathBridge(nav))
    b.start()
    _wait(b)
    b.hint()
    assert _say(b, _answer(b))["right"] and core.error_answers.answers("math") == []       # con pista
    b.next()
    _wait(b)
    assert "cuaderno de errores" in _say(b, "12345")["mark"]["text"]
    (m,) = core.error_notebook.all()
    assert m.origin == "math" and m.given == "12345"
