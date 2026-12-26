# SPDX-License-Identifier: MIT
"""UI-12: puentes y pantalla de «Dispositivos»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import circuit_tools as T  # noqa: E402
from academic_core.application import device_curves as D  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_bench import BenchBridge  # noqa: E402
from academic_core.ui.qml_devices import CurvesBridge, ToolsBridge  # noqa: E402

ROUTE = "engineering/devices"


@pytest.fixture
def curves(qapp, core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    c = CurvesBridge(nav, BenchBridge(nav))
    c.start()
    _wait(c)
    return c


@pytest.fixture
def kit(qapp, core):  # noqa: F811
    k = ToolsBridge(qml_nav.Nav(core=core))
    k.start("devices")
    _wait(k)
    return k


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, mode="diode", go=None, **theme):
        widget, nav = screen("home", w, h, **theme)
        b, c, k = (widget.rootContext().contextProperty(n) for n in ("bench", "curves", "kit"))
        c.setMode(mode)
        nav.go(go or ROUTE)
        QTest.qWait(50)
        _wait(c, k)
        QTest.qWait(80)
        return widget, nav, b, c, k
    return open_


# -- curvas ---------------------------------------------------------------------------------------------
def test_the_curve_moves_with_the_data_and_is_kept(curves):
    before = curves.view["kpi"][0]["value"]
    assert curves.view["mode"] == "bjt" and not curves.view["touched"] and curves.view["circuit"]
    curves.put("r2", " 12k ")
    _wait(curves)
    assert curves.view["kpi"][0]["value"] != before and curves.view["touched"]
    again = CurvesBridge(curves.nav, curves.bench)
    assert next(f["value"] for f in again.view["fields"] if f["name"] == "r2") == "12k"
    curves.reset()
    _wait(curves)
    assert curves.view["kpi"][0]["value"] == before and not curves.view["touched"]


def test_the_last_data_win_when_they_change_while_it_is_working(curves):
    for r in ("8k", "9k", "11k"):
        curves.put("r2", r)
    _wait(curves)
    assert curves.view["kpi"] == D.bench("bjt", {"r2": "11k"}).kpi


@pytest.mark.parametrize("mode", [m for m, _t in D.MODES])
def test_each_mode_has_its_figure(curves, mode):
    curves.setMode(mode)
    _wait(curves)
    axes, lines, _c, marks = curves.figure
    assert curves.view["ready"] and lines and axes.x_min < axes.x_max and axes.y_min < axes.y_max
    assert bool(marks) == (mode != "bands") == curves.view["circuit"]
    assert len([c for c in lines if c.nombre]) <= 6


def test_bad_data_leave_no_curve(curves):
    curves.put("rc", "hola")
    _wait(curves)
    assert "R_C" in curves.view["error"] and curves.figure is None and not curves.view["ready"] and not curves.view["circuit"]


def test_the_circuit_goes_to_the_bench(curves):
    curves.setMode("mos")
    _wait(curves)
    curves.toBench()
    assert curves.nav.current == "engineering/circuits" and "M1 d g 0 0 MN" in curves.bench.text


# -- calculadoras ---------------------------------------------------------------------------------------
def test_a_tool_keeps_its_data_and_goes_back_to_the_example(kit):
    kit.pick("umbral-mos")
    _wait(kit)
    first = kit.result["values"]
    kit.put("tox", "20")
    _wait(kit)
    assert kit.view["touched"] and kit.result["values"] != first and kit.result["checked"]
    kit.pick("mos-q")
    _wait(kit)
    assert kit.view["title"] == T.title_of("devices", "mos-q") and not kit.view["touched"]
    again = ToolsBridge(kit.nav)
    again.start("devices")
    _wait(again)
    assert again.tool == "mos-q"
    kit.pick("umbral-mos")
    _wait(kit)
    assert next(f["value"] for f in kit.view["fields"] if f["name"] == "tox") == "20"
    kit.example()
    _wait(kit)
    assert kit.result["values"] == first and not kit.view["touched"]


def test_what_was_kept_and_no_longer_exists_is_forgotten(qapp, core):  # noqa: F811
    from academic_core.ui import state_store
    store = state_store.shell_settings()
    for text in ('{"tools": {"devices": "ya-no"}, "texts": {"ya-no": {"a": "1"}}}', "{", "[]", '{"tools": 3}'):
        store.setValue(ToolsBridge.KEY, text)
        store.setValue(CurvesBridge.KEY, text)
        k, c = ToolsBridge(qml_nav.Nav(core=core)), CurvesBridge(qml_nav.Nav(core=core), None)
        assert k.tool in T.AREAS["devices"].examples and k._texts == {} and c.view["mode"] == "bjt"


def test_copying_needs_a_result(kit):
    kit.pick("umbral-mos")
    _wait(kit)
    kit.copy()
    text = QGuiApplication.clipboard().text()
    assert "t_ox" in text and "V_T" in text
    kit.put("tox", "x")
    _wait(kit)
    QGuiApplication.clipboard().setText("antes")
    kit.copy()
    assert QGuiApplication.clipboard().text() == "antes" and kit.result["error"]


def test_a_table_of_numbers_is_drawn(kit):
    kit.pick("difusion-minoritarios")
    _wait(kit)
    axes, lines, *_ = kit.figure
    assert axes.etiqueta_izq == "Δn (10¹⁴ cm⁻³)" and len(lines[0].puntos) == 4
    kit.pick("umbral-mos")
    _wait(kit)
    assert kit.figure is None


# -- pantalla -------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("w", "h", "theme"), [(1440, 900, {}), (1024, 700, {"mode": "dark"}), (800, 900, {}), (640, 800, {"contrast": "high"})])
def test_nothing_falls_outside(opened, w, h, theme):
    widget, _nav, _b, c, k = opened(w, h, **theme)
    seen = {m["text"] for m in c.modes}
    for mode in ("bjt", "bands", "mos"):
        c.setMode(mode)
        _wait(c, k)
        assert [o for o in _overflowing(_page(widget)) if o[1] not in seen and not o[0].startswith("AcSeg")] == []
    for tool in ("difusion-minoritarios", "inversor-mos", "red-termica", "recortador"):
        k.pick(tool)
        _wait(k)
        assert [o for o in _overflowing(_page(widget)) if o[1] not in seen and not o[0].startswith("AcSeg")] == []


def test_choosing_a_mode_and_typing_a_value(opened):
    widget, _nav, _b, c, _k = opened()
    before = c.view["kpi"][0]["value"]
    field = next(i for i in _named(widget, "in:vs"))
    _click(widget, field)
    field.selectAll()
    QTest.keyClicks(widget, "9")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(c)
    assert c.view["fields"][0]["value"] == "9" and c.view["kpi"][0]["value"] != before
    assert field.property("activeFocus")                                      # al recalcular no se pierde el foco
    _click(widget, _named(widget, "curveReset")[0])
    _wait(c)
    assert c.view["kpi"][0]["value"] == before


def test_searching_and_picking_with_the_keyboard(opened):
    widget, _nav, _b, _c, k = opened(1440, 1400)
    _click(widget, _named(widget, "toolSearch")[0])
    QTest.keyClicks(widget, "umbral")
    QTest.qWait(60)
    row = _named(widget, "tool:umbral-mos")[0]
    row.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(k)
    assert _named(widget, "toolTitle")[0].property("text") == T.title_of("devices", "umbral-mos")
    assert _named(widget, "toolSeal") and not _named(widget, "toolError")
    k.search("xyzzy")
    QTest.qWait(60)
    assert _named(widget, "noTools")


def test_an_error_replaces_the_result(opened):
    widget, _nav, _b, _c, k = opened()
    k.pick("umbral-mos")
    k.put("tox", "x")
    _wait(k)
    assert _named(widget, "toolError") and not _named(widget, "toolSeal")


def test_a_value_the_engine_does_not_look_at_is_told(opened):
    widget, _nav, _b, _c, k = opened()
    k.pick("difusion-minoritarios")
    k.put("ancho", "50")
    _wait(k)
    assert "W" in _named(widget, "toolUnused")[0].property("text")


def test_the_palette_opens_the_tool_here(opened):
    widget, nav, _b, _c, k = opened(go="calculator:CI-CALC-inversor-mos")
    assert nav.current == ROUTE and k.view["tool"] == "inversor-mos"
    row = _named(widget, "tool:inversor-mos")[0]
    view = next(p for p in iter(_parents(row)) if p.metaObject().className().startswith("QQuickFlickable"))
    assert 0 <= row.mapToItem(view, 0, 0).y() <= view.property("height") - row.property("height")
    nav.go("calculator:CI-CALC-divisor")
    assert nav.current == "engineering/calculators"


def _parents(item):
    while item := item.parentItem():
        yield item


def test_it_works_without_a_library(qapp):
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    widget.resize(1440, 900)
    widget.show()
    nav, c, k = (widget.rootContext().contextProperty(n) for n in ("nav", "curves", "kit"))
    nav.go(ROUTE)
    QTest.qWait(50)
    _wait(c, k)
    assert c.view["ready"] and k.result["checked"] and widget.rootObject().findChild(QObject, "devicesPage")
    widget.close()
