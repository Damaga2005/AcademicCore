# SPDX-License-Identifier: MIT
"""Control, «Linealizar»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import control_linearize as C  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_control import ControlBridge  # noqa: E402
from academic_core.ui.qml_linearize import LinearizeBridge  # noqa: E402
from academic_core.ui.qml_states import StatesBridge  # noqa: E402


@pytest.fixture
def lab(qapp, core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    bridge = LinearizeBridge(nav, ControlBridge(nav), StatesBridge(nav))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, example="tank", **theme):
        widget, nav = screen("home", w, h, **theme)
        loop, lab = (widget.rootContext().contextProperty(n) for n in ("loop", "linearize"))
        loop.go("around")
        lab.example(example)
        nav.go("engineering/control")
        QTest.qWait(50)
        _wait(lab)
        QTest.qWait(80)
        return widget, loop, lab
    return open_


def test_what_is_written_is_kept(lab):
    assert lab.view["example"] == "tank" and lab.view["rests"][0]["text"] == "h = 4; q = 4"
    lab.put("text", "x' = 1 − x² + u")
    lab.put("point", "u = 0")
    _wait(lab)
    assert [r["text"] for r in lab.view["rests"]] == ["x = 1; u = 0", "x = −1; u = 0"] and lab.view["kpi"][0]["value"] == "estable"
    lab.put("pick", "1")
    lab.put("jump", "0,01")
    _wait(lab)
    assert lab.view["kpi"][0]["value"] == "inestable" and lab.view["usual"] == "0,01"
    again = LinearizeBridge(lab.nav, lab._loop, lab._states)
    assert again.view["text"] == "x' = 1 − x² + u" and again._texts["pick"] == "1"
    lab.put("point", "u = 3")                                               # otro punto: el elegido ya no vale
    _wait(lab)
    assert lab.view["pick"] == "0" and lab.view["rests"][0]["text"] == "x = 2; u = 3"
    lab.put("nada", "1")
    lab.show("states")
    assert lab.figure[0].etiqueta_izq == "Estados"
    lab.show("nada")
    assert lab.view["plot"] == "states"
    lab.blank()
    assert not lab.view["ready"] and lab.view["error"] == "" and lab.figure is None


def test_the_model_goes_to_the_other_two(opened):
    widget, loop, lab = opened(example="pendulum")
    states = widget.rootContext().contextProperty("statelab")
    lab.toStates()
    QTest.qWait(50)
    _wait(states)
    assert loop.place == "states" and states.view["error"] == "" and lab.view["kpi"][0]["note"].endswith(states.view["kpi"][0]["note"])
    lab.toLoop()
    _wait(loop)
    assert loop.place == "loop" and loop.view["error"] == "" and loop.view["ready"]


@pytest.mark.parametrize("width", [1440, 390])
@pytest.mark.parametrize("example", [e[0] for e in C.EXAMPLES])
def test_the_page(opened, width, example):
    widget, _loop, lab = opened(width, 900, example, mode="light" if width > 800 else "dark")
    assert lab.view["error"] == "" and _named(widget, "aroundModel") and _named(widget, "aroundCheck")
    assert not _overflowing(_page(widget))
    if width > 800:
        chips = _named(widget, "aroundRest:1")
        if chips:
            _click(widget, chips[0])
            _wait(lab)
            assert lab.view["pick"] == "1"


def test_an_error_is_told_and_the_system_stays(opened):
    widget, _loop, lab = opened()
    lab.put("point", "h = −1")
    _wait(lab)
    QTest.qWait(50)
    assert "ningún equilibrio" in _named(widget, "aroundError")[0].property("text") and _named(widget, "aroundSystem") and not _named(widget, "aroundKpis")
