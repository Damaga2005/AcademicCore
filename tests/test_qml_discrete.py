# SPDX-License-Identifier: MIT
"""UI-10: la pantalla «Sistemas discretos»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import discrete_system as D  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_discrete import DiscreteBridge  # noqa: E402


def _dsys():
    bridge = DiscreteBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/signals")
        QTest.qWait(50)
        dsys = widget.rootContext().contextProperty("dsys")
        _wait(dsys)
        QTest.qWait(80)
        return widget, nav, dsys
    return open_


def test_it_shows_what_the_study_says(qapp):
    dsys = _dsys()
    s = D.study(D.EXAMPLES[0][2], D.EXAMPLES[0][3])
    assert dsys.view["kpi"] == s.kpi and dsys.view["roots"] == s.roots and dsys.view["passed"] == len(s.checks) and dsys.view["example"] == "reverb"
    for figure in (dsys.roots, dsys.times, dsys.response, dsys.output):
        assert figure and figure[1]
    assert dsys.marks["roots"]["marks"] == {1: "circle", 2: "cross"} and [t[2] for t in dsys.marks["roots"]["texts"]] == ["×50"]


@pytest.mark.parametrize("name", [e[0] for e in D.EXAMPLES])
def test_every_view_of_every_example(qapp, name):
    dsys = _dsys()
    dsys.example(name)
    _wait(dsys)
    assert dsys.view["example"] == name and dsys.view["error"] == dsys.view["outputError"] == ""
    for view, _t in D.VIEWS:
        dsys.showView(view)
        axes, curves, *_rest = dsys.response
        assert axes.x_min == 0 and axes.x_max * 2 == 1 and axes.y_min < axes.y_max and curves
    for time in ("h", "step"):
        dsys.showTime(time)
        axes = dsys.times[0]
        assert axes.x_min == int(axes.x_min) and (axes.x_max - axes.x_min) % 4 == 0
    dsys.showView("nada")
    assert dsys.view["view"] == "delay"


def test_errors_and_the_code(qapp):
    dsys = _dsys()
    dsys.copyCode()
    assert "lfilter" in QGuiApplication.clipboard().text()
    dsys.put("system", "y[n] = x[n]^2")
    _wait(dsys)
    assert "no es lineal" in dsys.view["error"] and not dsys.view["ready"] and dsys.roots is None and dsys.output is None
    dsys.put("system", "y[n] = x[n]")
    dsys.put("entry", "")
    dsys.put("nada", "1")
    _wait(dsys)
    assert dsys.view["ready"] and dsys.output is None and dsys.view["error"] == ""


def test_it_remembers(qapp):
    dsys = _dsys()
    dsys.put("system", "h[n] = p3[n]")
    dsys.put("rate", "48k")
    _wait(dsys)
    again = _dsys()
    assert (again.view["system"], again.view["rate"]) == ("h[n] = p3[n]", "48k") and again.response[0].x_max == 24000
    for spoilt in ("{", "[]", '{"system": "y[n] = x[n]"}', "7"):
        state_store.shell_settings().setValue(DiscreteBridge.KEY, spoilt)
        assert _dsys().view["example"] == "reverb"


def test_the_screen(opened):
    widget, _nav, dsys = opened()
    _click(widget, _named(widget, "sysExample:average")[0])
    _wait(dsys)
    QTest.qWait(80)
    assert dsys.view["example"] == "average" and "0,2" in _named(widget, "sysFormula")[1].property("text")
    field = _named(widget, "sys:system")[0]
    _click(widget, field)
    field.setProperty("text", "y[n] = x[n]·x[n−1]")
    QTest.keyClick(widget, "\r")
    _wait(dsys)
    QTest.qWait(80)
    assert _named(widget, "sysError")[0].isVisible() and not any(i.isVisible() for i in _named(widget, "sysRoots"))


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, dsys = opened(width)
    for name in ("reverb", "echo", "resonator", "average"):
        dsys.example(name)
        _wait(dsys)
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == []
