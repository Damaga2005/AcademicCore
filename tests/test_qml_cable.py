# SPDX-License-Identifier: MIT
"""«Elegir un cable», en la pantalla de Energía y tecnología."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import cable_sizing as C  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_cable import CableBridge  # noqa: E402


@pytest.fixture
def cable(qapp, core):  # noqa: F811
    b = CableBridge(qml_nav.Nav(core=core))
    b.start()
    _wait(b)
    return b


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=1000, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/power")
        QTest.qWait(40)
        b = widget.rootContext().contextProperty("cable")
        b.go("cable")
        QTest.qWait(40)
        _wait(b)
        return widget, nav, b
    return open_


def test_it_says_what_the_engine_says(cable):
    for key, _title, given in C.EXAMPLES:
        cable.example(key)
        _wait(cable)
        want, v = C.study(given), cable.view
        assert v["example"] == key and not v["error"] and v["kpi"] == want.kpi and v["rows"] == want.rows and v["section"] == want.section
        for plot in dict(C.PLOTS):
            cable.show(plot)
            axes, lines, _c, marks = cable.figure
            assert all(axes.x_min <= x <= axes.x_max and axes.y_min <= y <= axes.y_max for line in lines for x, y in line.puntos)
            assert marks and lines[-1].nombre == "Lo que se admite"


def test_what_is_asked_depends_on_where_it_goes(cable):
    assert [f["name"] for f in cable.view["own"]] == ["table"] and not cable.view["fixes"]
    cable.put("place", "enterrada")
    _wait(cable)
    assert not cable.view["own"] and [f["name"] for f in cable.view["fixes"]] == ["ground", "earth", "deep", "count"]
    cable.put("count", "3")
    _wait(cable)
    assert [f["name"] for f in cable.view["fixes"]][-1] == "gap" and "agrupación" in cable.view["steps"][-1]["text"]
    cable.put("limit", "other")
    cable.put("nada", "1")
    _wait(cable)
    assert "drop" in [f["name"] for f in cable.view["main"]]
    cable.put("load", "mucho")
    _wait(cable)
    assert "no es un número" in cable.view["error"] and cable.figure is None


def test_it_is_remembered(cable, core):  # noqa: F811
    cable.put("long", "77")
    _wait(cable)
    again = CableBridge(qml_nav.Nav(core=core))
    again.start()
    _wait(again)
    assert next(f["value"] for f in again.view["main"] if f["name"] == "long") == "77"


@pytest.mark.parametrize(("width", "theme"), [(390, {"mode": "dark"}), (1440, {})])
def test_it_fits(opened, width, theme):
    widget, _nav, b = opened(width, 1600, **theme)
    for key, _t, _g in C.EXAMPLES:
        b.example(key)
        _wait(b)
        QTest.qWait(60)
        assert _overflowing(_page(widget)) == [], key
        assert _named(widget, "cableSection")[0].property("text") == b.view["section"]
    b.go("converter")
    QTest.qWait(60)
    assert _named(widget, "converterError") is not None and widget.rootContext().contextProperty("cable").place == "converter"
