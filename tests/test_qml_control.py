# SPDX-License-Identifier: MIT
"""UI-12: la pantalla «Control»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import control_loop as C  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_control import PLOTS, ControlBridge  # noqa: E402

ROUTE = "engineering/control"


@pytest.fixture
def loop(qapp, core):  # noqa: F811
    bridge = ControlBridge(qml_nav.Nav(core=core))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        bridge = widget.rootContext().contextProperty("loop")
        nav.go(ROUTE)
        QTest.qWait(50)
        _wait(bridge)
        QTest.qWait(80)
        return widget, nav, bridge
    return open_


def _value(bridge, name):
    return next(k["value"] for k in bridge.view["kpi"] if k["name"] == name)


def test_what_is_written_is_kept(loop):
    loop.put("k", " 40 ")
    _wait(loop)
    assert loop.view["example"] == "" and _value(loop, "Margen de fase") == next(k["value"] for k in C.study("zpk", {"k": "40"}).kpi if k["name"] == "Margen de fase")
    loop.setMode("tf")
    again = ControlBridge(loop.nav)
    assert again.view["mode"] == "tf"
    again.setMode("zpk")
    assert next(f["value"] for f in again.view["fields"] if f["name"] == "k") == "40"
    _wait(again)
    loop.put("nada", "3")
    loop.setMode("nada")
    assert "nada" not in loop._texts and loop.view["mode"] == "tf"
    _wait(loop)


@pytest.mark.parametrize("name", [e[0] for e in C.EXAMPLES])
def test_each_plot_fits_its_axes(loop, name):
    loop.put("ts", "3")                                                     # el ejemplo deja lo que no dice en su valor de partida
    loop.example(name)
    _wait(loop)
    assert loop.view["example"] == name and not loop.view["error"] and loop.view["digital"]["recursion"] == ""
    assert [p["id"] for p in loop.view["plots"]] == [k for k, _t in PLOTS]
    for plot, _title in PLOTS:
        loop.show(plot)
        assert (loop.second is not None) == (plot == "gain")
        for axes, lines, _c, marks in filter(None, (loop.figure, loop.second)):
            assert lines and all(c.puntos for c in lines)
            slack = (axes.x_max - axes.x_min) / 10**6, (axes.y_max - axes.y_min) / 10**6
            assert all(axes.x_min - slack[0] <= x <= axes.x_max + slack[0] and axes.y_min - slack[1] <= y <= axes.y_max + slack[1] for c in lines for x, y in c.puntos)
            assert all(axes.x_min <= m.x <= axes.x_max for m in marks)


def test_a_sampled_loop_that_blows_up_does_not_flatten_the_rest(loop):
    loop.example("motor")
    loop.put("ts", "0.3")
    _wait(loop)
    loop.show("step")
    axes, lines, *_ = loop.figure                                          # las muestras llegan a −413
    assert loop.view["digital"]["kpi"][0]["value"] == "inestable" and axes.y_max < 10 and any(c.nombre == "muestreado" for c in lines)


def test_the_tuned_values_can_be_kept(loop):
    loop.keep()
    assert loop.view["choice"]["kind"] == "none"                           # sin ajuste no hay nada que pasar
    loop.example("motor")
    _wait(loop)
    loop.keep()
    _wait(loop)
    assert loop.view["choice"]["tune"] == "hand" and not loop.view["tuned"] and _value(loop, "Margen de fase") in ("50 °", "50,01 °", "49,99 °")


def test_an_error_empties_the_screen(loop):
    loop.setMode("tf")
    loop.put("g", "1/(s+")
    _wait(loop)
    assert "G(s)" in loop.view["error"] and not loop.view["ready"] and loop.figure is None and loop.second is None and loop.view["checks"] == []


@pytest.mark.parametrize("saved", ["{", "[]", '{"mode": 3}', '{"mode": "nada", "texts": {}}', '{"mode": "tf", "texts": [1]}', '{"mode": "tf", "texts": {"zz": 1, "kind": "??", "tune": "x"}}'])
def test_a_spoilt_state_is_ignored(qapp, core, saved):  # noqa: F811
    state_store.shell_settings().setValue(ControlBridge.KEY, saved)
    bridge = ControlBridge(qml_nav.Nav(core=core))
    bridge.start()
    _wait(bridge)
    assert bridge.view["ready"] or bridge.view["error"]


def test_without_a_database(qapp):
    bridge = ControlBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    assert bridge.view["verdict"] == "stable"


def test_the_screen_shows_the_study(opened):
    widget, _nav, bridge = opened()
    bridge.example("motor")
    bridge.put("ts", "5m")
    _wait(bridge)
    QTest.qWait(100)
    for name in ("loopKpis", "loopPlot", "loopPhase", "loopTuned", "loopPoles", "loopRouth", "loopErrors", "loopRecursion", "loopChecks"):
        assert any(i.isVisible() for i in _named(widget, name)), name
    def press(name):
        button, page = _named(widget, name)[0], _page(widget)
        page.setProperty("contentY", 0)
        page.setProperty("contentY", max(0, button.mapToItem(page, 0, 0).y() - 300))
        QTest.qWait(40)
        _click(widget, button)
    press("loopCopy")
    assert QGuiApplication.clipboard().text() == bridge.view["digital"]["recursion"] != ""
    press("loopKeep")
    _wait(bridge)
    assert bridge.view["choice"]["tune"] == "hand"


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, bridge = opened(width)
    bridge.example("motor")
    bridge.put("ts", "5m")
    _wait(bridge)
    strips = {m["text"] for m in bridge.modes} | {title for _k, title in PLOTS}   # se deslizan
    for plot, _title in PLOTS:
        bridge.show(plot)
        QTest.qWait(40)
        assert [o for o in _overflowing(_page(widget)) if o[1] not in strips and not o[0].startswith("AcSeg")] == [], plot
