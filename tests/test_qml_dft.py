# SPDX-License-Identifier: MIT
"""UI-10: la pantalla «Leer una DFT»."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import dft_study as D  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_dft import MODES, DftBridge  # noqa: E402

EXAMPLES = [(m, e[0]) for m, rows in (("make", D.SIGNALS), ("read", D.READINGS)) for e in rows]


def _dft():
    bridge = DftBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/dft")
        QTest.qWait(50)
        dft = widget.rootContext().contextProperty("dft")
        _wait(dft)
        QTest.qWait(80)
        return widget, nav, dft
    return open_


def test_it_shows_what_the_study_says(qapp):
    dft = _dft()
    s, v = D.make(*D.SIGNALS[0][2:]), dft.view
    assert (v["kpi"], v["table"], v["steps"], v["code"]) == (s.kpi, s.table, s.steps, s.code) and v["example"] == "two" and v["passed"] == len(s.checks) == 2 and len(dft.spectrum[1]) == 2


@pytest.mark.parametrize("mode,name", [*EXAMPLES, ("echo", "")])
def test_every_example(qapp, mode, name):
    dft = _dft()
    dft.setMode(mode)
    dft.example(name)
    _wait(dft)
    assert dft.view["example"] == name and dft.view["error"] == "" and dft.view["ready"]
    assert bool(dft.signal) == (mode == "make") and dft.spectrum
    for figure in (dft.spectrum, dft.signal):
        if figure:
            axes, curves, _marks = figure
            assert axes.x_min < axes.x_max and axes.y_min < axes.y_max and curves
            assert all(axes.y_min <= y <= axes.y_max and axes.x_min <= x <= axes.x_max for c in curves for x, y in c.puntos)
    assert dft.view["readable"] == (mode == "make" and name != "pulse")


def test_from_the_signal_to_the_reading(qapp):
    dft = _dft()
    dft.readIt()
    _wait(dft)
    assert dft.view["mode"] == "read" and dft.view["texts"]["peaks"] == "6 30; 10 50" and dft.view["table"][1][2] == "2,5 kHz"
    dft.readIt()                                                             # en la lectura no hace nada
    assert dft.view["mode"] == "read"


def test_only_what_it_offers(qapp):
    dft = _dft()
    for wrong in (lambda: dft.setMode("x"), lambda: dft.example("x"), lambda: dft.put("unit", "GHz"), lambda: dft.put("window", "x"), lambda: dft.put("nada", "1")):
        wrong()
    assert dft.view["texts"] == dict(zip(("text", "window", "L", "N", "fm", "unit"), D.SIGNALS[0][2:], strict=True))
    dft.put("N", "")
    _wait(dft)
    assert dft.view["ready"] and float(dft.spectrum[0].x_max) == 20
    dft.put("L", "x")
    _wait(dft)
    assert "L" in dft.view["error"] and dft.spectrum is None and not dft.view["ready"]


def test_code(qapp):
    dft = _dft()
    dft.copyCode()
    assert "np.fft.fft(y, 40)" in QGuiApplication.clipboard().text()
    dft.setMode("echo")
    _wait(dft)
    QGuiApplication.clipboard().setText("lo de antes")
    dft.copyCode()
    assert QGuiApplication.clipboard().text() == "lo de antes"


def test_it_remembers(qapp):
    dft = _dft()
    dft.setMode("read")
    dft.example("three")
    dft.setMode("echo")
    dft.put("start", "min")
    _wait(dft)
    again = _dft()
    assert again.view["mode"] == "echo" and again.view["kpi"][0]["value"] == "−0,5"
    again.setMode("read")
    _wait(again)
    assert again.view["example"] == "three"
    good = json.loads(state_store.shell_settings().value(DftBridge.KEY))
    bad_unit = {**good["texts"], "echo": good["texts"]["echo"] | {"unit": "zz"}}
    for spoilt in ("{", "[]", "7", '{"mode": "read"}', json.dumps(good | {"mode": "x"}), json.dumps(good | {"texts": bad_unit}), json.dumps(good | {"texts": {}})):
        state_store.shell_settings().setValue(DftBridge.KEY, spoilt)
        assert _dft().view["mode"] in dict(MODES) and _dft().view["ready"], spoilt


def test_the_screen(opened):
    widget, _nav, dft = opened()
    field = _named(widget, "dft:L")[0]
    _click(widget, field)
    field.setProperty("text", "40")
    QTest.keyClick(widget, "\t")
    _wait(dft)
    QTest.qWait(80)
    assert dft.view["texts"]["L"] == "40" and _named(widget, "dft:L")[0] is field
    dft.example("two")
    _wait(dft)
    QTest.qWait(80)
    _page(widget).setProperty("contentY", 400)
    QTest.qWait(60)
    _click(widget, _named(widget, "dftRead")[0])
    _wait(dft)
    QTest.qWait(100)
    assert dft.view["mode"] == "read" and _named(widget, "dft:peaks")[0].isVisible() and not any(i.isVisible() for i in _named(widget, "dft:tone"))
    dft.example("three")
    _wait(dft)
    QTest.qWait(80)
    model = _named(widget, "dftPick:model")[0]
    assert model.property("currentIndex") == 1 and _named(widget, "dft:tone")[0].isVisible()
    dft.put("peaks", "nada")
    _wait(dft)
    QTest.qWait(80)
    assert _named(widget, "dftError")[0].isVisible() and not any(i.isVisible() for i in _named(widget, "dftPlot"))


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, dft = opened(width)
    for mode, name in (*EXAMPLES, ("echo", "")):
        dft.setMode(mode)
        dft.example(name)
        _wait(dft)
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == [], (mode, name)
