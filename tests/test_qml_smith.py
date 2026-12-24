# SPDX-License-Identifier: MIT
"""UI-12: la pantalla «Alta frecuencia»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import circuit_tools as T  # noqa: E402
from academic_core.application import smith_bench as B  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_bench import BenchBridge  # noqa: E402
from academic_core.ui.qml_plot import PlotModel  # noqa: E402
from academic_core.ui.qml_smith import SmithBridge  # noqa: E402

ROUTE = "engineering/rf"


def _bridge(core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    return SmithBridge(nav, BenchBridge(nav))


@pytest.fixture
def chart(qapp, core):  # noqa: F811
    bridge = _bridge(core)
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go(ROUTE)
        QTest.qWait(50)
        for name in ("smith", "kit"):
            _wait(widget.rootContext().contextProperty(name))
        QTest.qWait(80)
        return widget, nav, widget.rootContext().contextProperty("smith")
    return open_


def test_it_opens_with_the_study_of_the_engine(chart):
    want, v = B.study({}), chart.view
    assert v["example"] == "load" and v["kpi"] == want.kpi and v["solutions"] == want.solutions and v["plot"] == "smith" and v["reactive"]
    for plot in dict(B.PLOTS):
        chart.show(plot)
        axes, lines, _cursors, _marks = chart.figure
        assert lines and chart.view["plot"] == plot and chart.view["about"]
        if plot != "smith":
            assert all(axes.x_min <= x <= axes.x_max and axes.y_min <= y <= axes.y_max for line in lines for x, y in line.puntos)
    chart.show("nada")
    assert chart.view["plot"] == "wave"


def test_what_is_written_is_kept_and_the_choice_is_dropped(chart):
    chart.put("pick", "1")
    _wait(chart)
    assert [s["on"] for s in chart.view["solutions"]] == [False, True] and chart.view["example"] == "load"
    chart.put("load", " 12-85j ")
    _wait(chart)
    assert chart.view["solutions"][0]["on"] and len(chart.view["solutions"]) == 4 and chart.view["example"] == ""
    chart.put("reactive", "False")
    chart.put("nada", "1")
    again = _bridge(chart.nav.core)
    assert again._texts == chart._texts == {"load": "12-85j", "reactive": "0"} and not again.view["reactive"]


def test_an_error_leaves_nothing_old(chart):
    chart.put("load", "zzz")
    _wait(chart)
    v = chart.view
    assert v["error"] and not v["ready"] and not v["solutions"] and chart.figure is None and not v["circuit"]
    chart.example("tv")
    _wait(chart)
    assert chart.view["error"] == "" and chart.view["example"] == "tv" and not chart.view["circuit"]      # líneas: no va a Resolver
    chart.example("nada")
    assert chart.view["example"] == "tv"


def test_the_network_goes_to_the_solver(chart):
    chart.example("antenna")
    _wait(chart)
    chart.toBench()
    assert chart.nav.current == "engineering/circuits" and chart.bench.text == chart._found.netlist


@pytest.mark.parametrize("saved", ["{", "[]", '{"texts": 3}', '{"texts": [1]}', '{"texts": {"nada": "1"}}'])
def test_a_spoilt_state_is_ignored(qapp, core, saved):  # noqa: F811
    state_store.shell_settings().setValue(SmithBridge.KEY, saved)
    assert _bridge(core).view["example"] == "load"


def test_without_a_database(qapp):
    bridge = _bridge(None)
    bridge.start()
    _wait(bridge)
    assert bridge.view["ready"]


def test_the_plot_forgets_the_equal_scale(chart):
    """Al pasar de la carta a otra gráfica, la escala vuelve a ser la de la figura."""
    plot = PlotModel()
    plot.resize(600, 400)
    plot.figure, plot.options = chart.figure, chart.options
    assert len(plot.scene["texts"]) == len(B.chart_labels())
    chart.show("swr")
    plot.figure = chart.figure
    plot.options = chart.options
    axes = chart.figure[0]
    assert (plot.plot.ejes.y_min, plot.plot.ejes.y_max) == (axes.y_min, axes.y_max) and plot.scene["texts"] == []


def test_the_screen_shows_the_networks(opened):
    widget, _nav, bridge = opened()
    nets = _named(widget, "smithNet")
    assert len(nets) == len(bridge.view["solutions"]) == 2
    page = _page(widget)
    page.setProperty("contentY", max(0, nets[1].mapToItem(page, 0, 0).y() - 300))
    QTest.qWait(40)
    _click(widget, nets[1])
    _wait(bridge)
    QTest.qWait(60)
    assert bridge.view["solutions"][1]["on"]
    page.setProperty("contentY", 0)
    QTest.qWait(40)
    _click(widget, _named(widget, "smithExample:stub")[0])
    _wait(bridge)
    QTest.qWait(60)
    assert _named(widget, "smithNet") == [] and "sin parte resistiva" in _named(widget, "smithWhy")[0].property("text")
    assert _named(widget, "toolCount")[0].property("text") == f"Calculadoras · {len(T.AREAS['rf'].examples)}"
    _named(widget, "in:load")[0].setProperty("text", "75")
    _named(widget, "in:load")[0].editingFinished.emit()
    assert bridge._texts["load"] == "75"


def test_a_calculator_opens_from_the_search(opened):
    widget, nav, _smith = opened()
    nav.go("calculator:CI-CALC-guia-onda")
    _wait(widget.rootContext().contextProperty("kit"))
    assert nav.current == ROUTE and widget.rootContext().contextProperty("kit").view["tool"] == "guia-onda"


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, bridge = opened(width)
    for name in ("cable", "tv"):
        bridge.example(name)
        _wait(bridge)
        QTest.qWait(80)
        strips = {p["text"] for p in bridge.view["plots"]}                 # la tira de gráficas se desplaza de lado
        assert [o for o in _overflowing(_page(widget)) if o[1] not in strips and not o[0].startswith("AcSeg")] == []
