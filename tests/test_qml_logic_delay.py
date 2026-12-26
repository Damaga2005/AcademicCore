# SPDX-License-Identifier: MIT
"""«Cuánto tarda» en el logigrama: los tiempos de cada puerta, el camino falso, marcarlo y guardarlo."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_logic_delay import FALSE_PATH  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application.logic_drawing import from_text  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402
from academic_core.ui.qml_logic_delay import LogicDelayBridge  # noqa: E402


@pytest.fixture
def delay(screen):  # noqa: F811
    def make(text, w=1440, h=2600, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("draw")
        draw = context.contextProperty("logicdraw")
        nav.go(ROUTE)
        draw.live(False)
        draw.take(from_text(text))
        _wait(draw)
        QTest.qWait(150)
        return widget, draw, context.contextProperty("logicdelay")
    return make


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_from_the_drawing(delay):
    widget, draw, b = delay(FALSE_PATH)
    assert not b.view["rows"]
    _press(widget, "delayShow")
    assert b.view["rows"] == [["Y", "9", "7", "—"]] and "no se recorre nunca" in b.view["notes"][0]
    _type(widget, "delayMost:AND", "2")
    assert b.view["rows"][0][1] == "14"
    _type(widget, "delayLeast:AND", "1")
    assert "Faltan mínimos" in b.view["wrong"] and b.view["rows"] == []
    _type(widget, "delayLeast:OR", "1")
    _type(widget, "delayLeast:NOT", "1")
    assert b.view["rows"][0][3] == "2"
    b.mark(0)
    b.mark(7)
    draw.take(from_text("Y = A⊕B"))
    _wait(draw)
    assert [k["id"] for k in b.view["kinds"]] == ["XOR"] and b.view["rows"][0][:3] == ["Y", "1", "1"]


def test_it_is_kept(delay):
    from academic_core.ui import state_store
    _widget, draw, b = delay("Y = A·B")
    b.show(True)
    b.put("AND", False, "4")
    b.put("NADA", False, "4")
    assert LogicDelayBridge(draw).view == b.view and b.view["rows"][0][1] == "4"
    for bad in ("", "[]", '{"on": true}', '{"on": 1, "most": 3, "least": {}}'):
        state_store.shell_settings().setValue("digital/delay", bad)
        assert not LogicDelayBridge(draw).view["on"]


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(delay, w, mode):
    widget, _draw, b = delay(FALSE_PATH, w, 4200, mode=mode)
    b.show(True)
    b.put("AND", True, "1")
    QTest.qWait(200)
    b.put("AND", True, "")
    QTest.qWait(200)
    slides = [i.property("text") for n in ("logicScreen", "drawTruth") for box in _all(widget, n) for i in _items(box)]
    assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
