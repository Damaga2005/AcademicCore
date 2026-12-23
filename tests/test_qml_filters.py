# SPDX-License-Identifier: MIT
"""UI-12: el diseñador de filtros y la pantalla «Analógico y filtros»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import filter_design as F  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_bench import BenchBridge  # noqa: E402
from academic_core.ui.qml_filters import PLOTS, FiltersBridge  # noqa: E402

ROUTE = "engineering/analog"


@pytest.fixture
def filters(qapp, core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    f = FiltersBridge(nav, BenchBridge(nav))
    f.start()
    _wait(f)
    return f


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, go=ROUTE, **theme):
        widget, nav = screen("home", w, h, **theme)
        f, k = (widget.rootContext().contextProperty(n) for n in ("filters", "kit"))
        nav.go(go)
        QTest.qWait(50)
        _wait(f, k)
        QTest.qWait(80)
        return widget, nav, f, k
    return open_


def test_what_is_asked_is_kept_by_response(filters):
    filters.put("fs", " 2k ")
    _wait(filters)
    assert filters.view["touched"] and filters.view["kpi"][0]["value"] == F.design("paso_bajo", {"fs": "2k"}).kpi[0]["value"]
    filters.setMode("paso_alto")
    _wait(filters)
    assert not filters.view["touched"]
    again = FiltersBridge(filters.nav, filters.bench)
    assert again.view["mode"] == "paso_alto"
    again.setMode("paso_bajo")
    assert next(x["value"] for x in again.view["fields"] if x["name"] == "fs") == "2k"
    _wait(again)
    filters.put("nada", "3")
    assert "nada" not in filters._texts.get("paso_alto", {})


@pytest.mark.parametrize("mode", ["paso_bajo", "rechazo_banda", "paso_todo"])
def test_each_plot_fits_its_axes(filters, mode):
    filters.setMode(mode)
    _wait(filters)
    shown = [p["id"] for p in filters.view["plots"]]
    assert ("band" in shown) == (mode != "paso_todo") and set(shown) <= {k for k, _t in PLOTS}
    for plot in shown:
        filters.show(plot)
        axes, lines, _c, marks = filters.figure
        assert any(c.puntos for c in lines)
        assert all(axes.x_min <= x <= axes.x_max and axes.y_min <= y <= axes.y_max for c in lines for x, y in c.puntos)
        assert all(axes.x_min <= m.x <= axes.x_max for m in marks)


def test_what_is_asked_apart_is_forgotten_with_other_data(filters):
    filters.ask("compare")
    _wait(filters)
    assert len(filters.view["compared"]) == 5 and filters.view["working"] == "" and filters.view["ready"]
    filters.ask("batch")
    _wait(filters)
    assert filters.view["batch"]["kpi"] and "Entre qué curvas caen" in [c.nombre for c in filters.figure[1]]
    filters.put("ap", "2")
    _wait(filters)
    assert not filters.view["compared"] and not filters.view["batch"]["kpi"] and filters.view["kpi"]


def test_an_error_leaves_no_filter(filters):
    filters.put("fs", "10")
    _wait(filters)
    assert "f_p < f_s" in filters.view["error"] and filters.figure is None and not filters.view["circuit"]
    filters.ask("compare")
    assert not filters.busy
    filters.toBench()
    assert filters.nav.current != "engineering/circuits"


def test_the_circuit_goes_to_the_bench(filters):
    filters.toBench()
    assert filters.nav.current == "engineering/circuits" and "Etapa 1: Sallen-Key" in filters.bench.text


def test_a_spoilt_state_is_ignored(qapp, core):  # noqa: F811
    for text in ("{", "[]", '{"mode": "x", "texts": {}}', '{"mode": "paso_alto", "texts": 3}'):
        state_store.shell_settings().setValue(FiltersBridge.KEY, text)
        assert FiltersBridge(qml_nav.Nav(core=core), None).view["mode"] == "paso_bajo"


def test_it_works_without_a_library(qapp):
    f = FiltersBridge(qml_nav.Nav(core=None), None)
    f.start()
    _wait(f)
    assert f.view["ready"]


@pytest.mark.parametrize(("w", "h", "theme"), [(1440, 900, {}), (1024, 700, {"mode": "dark"}), (800, 900, {}), (640, 800, {"contrast": "high"})])
def test_nothing_falls_outside(opened, w, h, theme):
    widget, _nav, f, k = opened(w, h, **theme)
    f.put("serie_r", "E96")
    _wait(f)
    for what in ("compare", "batch"):
        f.ask(what)
        _wait(f)
    strips = {m["text"] for m in f.modes} | {p["text"] for p in f.view["plots"]}

    def outside():
        return [o for o in _overflowing(_page(widget)) if o[1] not in strips and not o[0].startswith("AcSeg")]
    assert outside() == []
    for tool in ("polos-inferiores", "sallen-key-relacion", "inl-dnl", "bandgap-curvatura"):
        k.pick(tool)
        _wait(k)
        assert outside() == []


def test_typing_choosing_and_opening_the_checks(opened):
    widget, _nav, f, _k = opened(1440, 1400)
    field = _named(widget, "in:fs")[0]
    _click(widget, field)
    field.selectAll()
    QTest.keyClicks(widget, "2k")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(f)
    assert f.view["kpi"][0]["value"] == F.design("paso_bajo", {"fs": "2k"}).kpi[0]["value"] and field.property("activeFocus")
    _click(widget, _named(widget, "filterReset")[0])
    _wait(f)
    assert not f.view["touched"] and len(_named(widget, "filterStage")) == 3


def test_a_choice_brings_its_own_data(opened):
    _widget, _nav, _f, k = opened()
    k.pick("oscilador")
    k.put("tipo", "wien")
    _wait(k)
    assert k.result["checked"] and not k.result["unused"] and k.view["touched"]
    assert {x["name"]: x["value"] for x in k.view["fields"]}["r"] == "16k"


def test_a_circuit_is_written_in_several_lines(opened):
    widget, _nav, _f, k = opened()
    k.pick("polos-inferiores")
    _wait(k)
    QTest.qWait(60)
    area = _named(widget, "in:circuito")[0]
    assert "Gm c 0 b 0 40m" in area.property("text")


def test_the_palette_opens_an_analog_tool(opened):
    _widget, nav, _f, k = opened(go="calculator:pll")
    assert nav.current == ROUTE and k.tool == "pll"
