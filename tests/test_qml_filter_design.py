# SPDX-License-Identifier: MIT
"""UI-10: la pantalla «Diseñar un filtro»."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import filter_study as F  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_filter_design import FilterDesignBridge  # noqa: E402


def _bridge():
    b = FilterDesignBridge(qml_nav.Nav(core=None))
    b.start()
    _wait(b)
    return b


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/filter-design")
        QTest.qWait(50)
        spec = widget.rootContext().contextProperty("spec")
        _wait(spec)
        QTest.qWait(80)
        return widget, nav, spec
    return open_


@pytest.mark.parametrize("name", [e[0] for e in F.EXAMPLES])
def test_every_example_and_every_plot(qapp, name):
    b = _bridge()
    b.example(name)
    _wait(b)
    v = b.view
    assert v["example"] == name and v["error"] == "" and v["ready"] and v["passed"] == len(v["checks"])
    for view, _title in F.VIEWS:
        b.showView(view)
        axes, curves, _marks = b.shown
        assert axes.x_min < axes.x_max and axes.y_min < axes.y_max and curves
        if view in ("db", "size", "impulse"):
            assert all(float(axes.y_min) - 1e-9 <= y <= float(axes.y_max) + 0.11 for c in curves for _x, y in c.puntos), view
        assert all(b.marks["shown"]["marks"][i] == "stem" for i in b.marks["shown"]["marks"])


def test_changing_the_technique_forgets_the_size(qapp):
    b = _bridge()
    b.put("size", "6")
    _wait(b)
    assert b.view["kpi"][0]["value"] == "6"
    b.put("method", "minimax")
    _wait(b)
    assert b.view["texts"]["size"] == "" and b.view["kpi"][0]["name"] == "Longitud L"
    b.put("method", "nada")
    b.put("nada", "3")
    b.example("nada")
    assert b.view["texts"]["method"] == "minimax"


def test_an_impossible_technique_still_compares(qapp):
    b = _bridge()
    b.put("method", "rect")
    _wait(b)
    v = b.view
    assert "21 dB" in v["error"] and not v["ready"] and len(v["compare"]) == len(F.METHODS) and b.shown is None and b.roots is None


def test_the_code(qapp):
    b = _bridge()
    for name, text in (("python", "sosfilt"), ("matlab", "SOS"), ("c", "filtro_step"), ("cmsis", "arm_biquad")):
        b.showCode(name)
        b.copyCode()
        assert text in b.view["code"] and QGuiApplication.clipboard().text() == b.view["code"]


def test_what_was_written_is_kept(qapp):
    b = _bridge()
    b.put("rs", "50")
    _wait(b)
    assert _bridge().view["texts"]["rs"] == "50"
    for broken in ("{", json.dumps({"kind": "lowpass"}), json.dumps({**dict.fromkeys(F.FIELDS, "1")})):
        state_store.shell_settings().setValue(FilterDesignBridge.KEY, broken)
        assert _bridge().view["example"] == "iir"


def test_the_screen(opened):
    widget, _nav, spec = opened()
    page = _page(widget)
    assert _named(widget, "specPlot")[0] and _named(widget, "specError") == []
    row = _named(widget, "specMethod:butter")[0]
    page.setProperty("contentY", 420)
    QTest.qWait(60)
    _click(widget, row)
    _wait(spec)
    QTest.qWait(60)
    assert spec.view["texts"]["method"] == "butter" and spec.view["kpi"][0]["value"] == "9"


@pytest.mark.parametrize("w", [640, 800, 1000, 1440])
@pytest.mark.parametrize("name", ["voice", "fir"])
def test_it_fits(opened, w, name):
    widget, _nav, spec = opened(w, 900, mode="dark")
    spec.example(name)
    _wait(spec)
    for fold in ("specCoefficients", "specChecks"):
        _named(widget, fold)[0].setProperty("open", True)
    QTest.qWait(80)
    assert _overflowing(_page(widget)) == []
