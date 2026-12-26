# SPDX-License-Identifier: MIT
"""UI-10: la pantalla «Señales y Fourier»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import fourier_study as S  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_fourier import FourierBridge  # noqa: E402


def _fou():
    bridge = FourierBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/fourier")
        QTest.qWait(50)
        fou = widget.rootContext().contextProperty("fou")
        _wait(fou)
        QTest.qWait(80)
        return widget, nav, fou
    return open_


def test_it_shows_what_the_study_says(qapp):
    fou = _fou()
    _id, _name, text, period, unit = S.EXAMPLES[0]
    s = S.study(text, period, unit)
    assert fou.view["kpi"] == s.kpi and fou.view["table"] == s.table and fou.view["periodic"] and fou.view["example"] == "pulses" and fou.view["passed"] == len(s.checks)
    for figure in (fou.signal, fou.spectrum, fou.correlation):
        assert figure[1]
    assert fou.output is None and fou.marks["spectrum"]["marks"] == {0: "stem"}


@pytest.mark.parametrize("name", [e[0] for e in S.EXAMPLES])
def test_every_view_of_every_example(qapp, name):
    fou = _fou()
    fou.example(name)
    _wait(fou)
    assert fou.view["example"] == name and fou.view["error"] == ""
    for view, _t in S.VIEWS:
        fou.showView(view)
        axes, curves, *_rest = fou.spectrum
        assert curves and axes.x_min == -axes.x_max and axes.y_min < axes.y_max
    fou.showView("nada")
    assert fou.view["view"] == "density"


def test_filter_terms_and_unit(qapp):
    fou = _fou()
    fou.setTerms("3")
    fou.setFilter("low")
    _wait(fou)
    assert fou.view["filterError"] and fou.view["ready"] and "3 armónicos" in fou.view["partial"][0]["title"]
    fou.put("low", "0,35")
    _wait(fou)
    assert not fou.view["filterError"] and fou.output and "±3" in fou.view["filtered"][1]["text"]
    fou.setFilter("band")
    assert fou.view["two"]
    fou.setUnit("s")
    for wrong in (lambda: fou.setUnit("h"), lambda: fou.setTerms("1000000"), lambda: fou.setFilter("x"), lambda: fou.put("unit", "h"), lambda: fou.example("x")):
        wrong()
    _wait(fou)
    assert (fou.view["unit"], fou.view["terms"], fou.view["filter"], fou.view["frequency"]) == ("s", "3", "band", "Hz")


def test_errors_and_the_code(qapp):
    fou = _fou()
    fou.copyCode()
    assert "np.fft" in QGuiApplication.clipboard().text()
    fou.put("signal", "e^(−t²)")
    _wait(fou)
    assert "no se admite" in fou.view["error"] and not fou.view["ready"] and fou.signal is None and fou.spectrum is None
    fou.put("signal", "δ(t)")
    _wait(fou)
    assert fou.view["ready"] and fou.view["code"] == "" and fou.signal[1]


def test_it_remembers(qapp):
    fou = _fou()
    fou.put("signal", "Λ(t)")
    fou.put("period", "")
    fou.setUnit("µs")
    _wait(fou)
    again = _fou()
    assert (again.view["signal"], again.view["period"], again.view["unit"], again.view["periodic"]) == ("Λ(t)", "", "µs", False)
    good = '{"signal": "Π(t)", "period": "2", "unit": "%s", "terms": "%s", "filter": "none", "low": "", "high": ""}'
    for spoilt in ("{", "[]", '{"signal": "Π(t)"}', "7", good % ("h", "10"), good % ("s", "10000000")):
        state_store.shell_settings().setValue(FourierBridge.KEY, spoilt)
        assert _fou().view["example"] == "pulses"


def test_the_screen(opened):
    widget, _nav, fou = opened()
    _click(widget, _named(widget, "fouExample:pulse")[0])
    _wait(fou)
    QTest.qWait(80)
    assert fou.view["example"] == "pulse" and not fou.view["periodic"]
    assert not any(i.isVisible() for i in _named(widget, "fouTable") + _named(widget, "fouFilter") + _named(widget, "fouTerms"))
    field = _named(widget, "fou:signal")[0]
    _click(widget, field)
    field.setProperty("text", "hola")
    QTest.keyClick(widget, "\r")
    _wait(fou)
    QTest.qWait(80)
    assert _named(widget, "fouError")[0].isVisible() and not any(i.isVisible() for i in _named(widget, "fouSpectrumPlot"))


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, fou = opened(width)
    for name in ("pulses", "rectified", "saw", "burst", "decay"):
        fou.example(name)
        if name == "saw":
            fou.put("low", "1,5")
            fou.setFilter("rclow")
        _wait(fou)
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == [], name
