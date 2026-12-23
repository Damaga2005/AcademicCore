# SPDX-License-Identifier: MIT
"""UI-12: la pantalla «Energía y tecnología»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import circuit_tools as T  # noqa: E402
from academic_core.application import converter_bench as B  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_control import ControlBridge  # noqa: E402
from academic_core.ui.qml_converter import ConverterBridge  # noqa: E402

ROUTE = "engineering/power"


def _bridge(core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    return ConverterBridge(nav, ControlBridge(nav))


@pytest.fixture
def supply(qapp, core):  # noqa: F811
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
        for name in ("converter", "kit"):
            _wait(widget.rootContext().contextProperty(name))
        QTest.qWait(80)
        return widget, nav, widget.rootContext().contextProperty("converter")
    return open_


def test_it_opens_with_the_study_of_the_engine(supply):
    want, v = B.study(B.EXAMPLES[0][2]), supply.view
    assert v["example"] == "real" and v["kpi"] == want.kpi and v["stress"] == want.stress and v["plot"] == "current" and v["lossy"]
    for plot in dict(B.PLOTS):
        supply.show(plot)
        axes, lines, _cursors, _marks = supply.figure
        assert lines and supply.view["plot"] == plot and supply.view["about"]
        assert all(axes.x_min <= x <= axes.x_max and axes.y_min <= y <= axes.y_max for line in lines for x, y in line.puntos)
    supply.show("nada")
    assert supply.view["plot"] == "phase"


def test_the_fields_follow_what_is_chosen(supply):
    def names(where):
        return [f["name"] for f in supply.view[where]]
    assert "vo" in names("main") and "d" not in names("main") and "vf" in names("loss")
    supply.put("rect", "sync")
    supply.put("aim", "d")
    assert "d" in names("main") and "vo" not in names("main") and "vf" not in names("loss")
    supply.put("top", "sepic")
    _wait(supply)
    assert {"l2", "c1"} <= set(names("main")) and names("loss") == names("switching") == [] and not supply.view["lossy"]
    supply.put("aim", "vo")
    _wait(supply)
    assert supply.view["error"] == "" and supply.view["why"] and supply.view["model"] == []


def test_another_topology_brings_a_voltage_it_can_give(supply):
    for top in ("boost", "buckboost", "cuk", "sepic", "buck"):
        supply.put("top", top)
        _wait(supply)
        assert supply.view["error"] == "", top


def test_what_is_written_is_kept(supply):
    supply.put("vg", " 24 ")
    supply.put("nada", "1")
    again = _bridge(supply.nav.core)
    assert again._texts == supply._texts and again._texts["vg"] == "24" and "nada" not in again._texts


def test_an_error_leaves_nothing_old(supply):
    supply.put("vo", "50")
    _wait(supply)
    v = supply.view
    assert v["error"] and not v["ready"] and not v["stress"] and not v["design"] and supply.figure is None
    supply.toControl()
    assert supply.nav.current != "engineering/control"
    supply.example("cell")
    _wait(supply)
    assert supply.view["error"] == "" and supply.view["example"] == "cell"


def test_a_proposed_value_goes_to_its_field(supply):
    row = next(k for k, x in enumerate(supply.view["design"]) if x["field"] == "l")
    write = supply.view["design"][row]["write"]
    supply.use(row)
    _wait(supply)
    assert supply._texts["l"] == write
    before = dict(supply._texts)
    supply.use(99)
    supply.use(next(k for k, x in enumerate(supply.view["design"]) if not x["field"]))
    assert supply._texts == before


def test_the_plant_goes_to_control(supply):
    supply.example("cell")
    _wait(supply)
    supply.toControl()
    assert supply.nav.current == "engineering/control" and supply.loop.view["mode"] == "tf"
    supply.loop.start()
    _wait(supply.loop)
    assert supply.loop.view["error"] == "" and supply.loop.view["ready"]


@pytest.mark.parametrize("saved", ["{", "[]", '{"texts": 3}', '{"texts": [1]}'])
def test_a_spoilt_state_is_ignored(qapp, core, saved):  # noqa: F811
    state_store.shell_settings().setValue(ConverterBridge.KEY, saved)
    assert _bridge(core).view["example"] == "real"


def test_without_a_database(qapp):
    bridge = _bridge(None)
    bridge.start()
    _wait(bridge)
    assert bridge.view["ready"]


def test_the_screen(opened):
    widget, _nav, bridge = opened()
    page = _page(widget)
    assert len(_named(widget, "converterLossRow")) == len(bridge.view["losses"]) > 3
    use = next(b for b in _named(widget, "converterUse") if b.isVisible())
    page.setProperty("contentY", max(0, use.mapToItem(page, 0, 0).y() - 300))
    QTest.qWait(40)
    said = use.property("text")
    _click(widget, use)
    _wait(bridge)
    assert said.startswith("Usar 18") and bridge._texts["l"] == "18u"
    page.setProperty("contentY", 0)
    QTest.qWait(40)
    _click(widget, _named(widget, "converterExample:sepic")[0])
    _wait(bridge)
    QTest.qWait(60)
    assert _named(widget, "converterLossRow") == [] and "pequeña señal" in _named(widget, "converterWhy")[0].property("text")
    assert _named(widget, "toolCount")[0].property("text") == f"Calculadoras · {len(T.AREAS['power'].examples)}"
    _named(widget, "in:vg")[0].setProperty("text", "9")
    _named(widget, "in:vg")[0].editingFinished.emit()
    assert bridge._texts["vg"] == "9"


def test_a_calculator_opens_from_the_search(opened):
    widget, nav, _bridge_ = opened()
    nav.go("calculator:CI-CALC-inductor")
    _wait(widget.rootContext().contextProperty("kit"))
    assert nav.current == ROUTE and widget.rootContext().contextProperty("kit").view["tool"] == "inductor"


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, bridge = opened(width)
    for name in ("cell", "sepic"):
        bridge.example(name)
        _wait(bridge)
        QTest.qWait(80)
        strips = {p["text"] for p in bridge.view["plots"]}                 # la tira de gráficas se desplaza de lado
        heads = {"I eficaz", "I media", "I de pico"} | {c for r in bridge.view["stress"] for c in r}      # y la tabla, si no cabe
        assert [o for o in _overflowing(_page(widget)) if o[1] not in strips | heads and not o[0].startswith("AcSeg")] == []
