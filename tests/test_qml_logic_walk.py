# SPDX-License-Identifier: MIT
"""«Recorrer la tabla», en «Caché y páginas» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import logic_walk as W  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402
from academic_core.ui.qml_logic_walk import KEY, LogicWalkBridge  # noqa: E402


def _open(screen, w=1440, h=2400, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("states")
    context.contextProperty("logicregisters").show("cache")
    context.contextProperty("logiccache").go("walk")
    nav.go(ROUTE)
    QTest.qWait(150)
    return widget, context.contextProperty("logicwalk")


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_walking(screen):  # noqa: F811
    widget, b = _open(screen)
    assert _all(widget, "walkResult")[0].property("text") == "0x47" and len(_all(widget, "walkLevel:1")) == 1
    _press(widget, "walkRows:3")
    assert b.view["row"] == 3 and not b.view["good"] and "nivel 2 tiene W = 0" in b.view["steps"][-1]
    _type(widget, "walkRoot", "0x1004")
    assert "múltiplo" in b.ask["wrong"] and not b.view["ready"]
    _press(widget, "walkTry:1")
    assert b.ask["wrong"] == "" and b.view["facts"][0]["note"] == "9 + 9 + 9 + 12"
    b.put("system", "1")
    assert b.view["rows"][0][2] == "Error: es del usuario"
    b.put("fmt", "nada")
    b.put("order", "nada")
    assert b.ask["fmt"] == "sv39" and b.ask["order"] == "little"
    context = widget.rootContext()
    context.contextProperty("logiccache").example(0)        # aquí no hace nada
    context.contextProperty("logiccache").look(1)
    context.contextProperty("logiccache").go("space")
    QTest.qWait(80)
    assert context.contextProperty("logiccache").space["ready"]


def test_practising(screen):  # noqa: F811
    widget, b = _open(screen, h=2800)
    _press(widget, "walkTask:real")
    b.answer(b._task.answer)
    assert b.hand["good"]
    _press(widget, "walkReveal")
    assert len(_all(widget, "walkSolution")) == len(b._task.steps)
    _press(widget, "walkOpen")
    assert b.view["good"] and b.view["rows"][0][1] == f"0x{b._task.walk.real:X}"
    b.practise("can")
    QTest.qWait(80)
    _press(widget, f"walkChoice:{b._task.answer}")
    assert b.hand["good"]


def test_it_is_kept(own_state):  # noqa: F811
    from academic_core.ui import state_store
    b = LogicWalkBridge(None)
    b.example(2)
    assert LogicWalkBridge(None).ask["example"] == 2
    for bad in ("", "[]", '{"machine": {}}', '{"machine": {"fmt": "z"}, "asked": ""}', '{"machine": {"root": 3}, "asked": "0x0"}'):
        state_store.shell_settings().setValue(KEY, bad)
        assert LogicWalkBridge(None).ask["example"] == 0


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 4600, mode=mode)
    for i in range(len(W.EXAMPLES)):
        b.example(i)
        b.practise("can" if i else "real")
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "walkGiven") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
