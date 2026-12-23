# SPDX-License-Identifier: MIT
"""UI-12: la pantalla «Medida e incertidumbre»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import circuit_tools as T  # noqa: E402
from academic_core.application import uncertainty_budget as U  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_budget import BudgetBridge  # noqa: E402

ROUTE = "engineering/measurement"


@pytest.fixture
def budget(qapp, core):  # noqa: F811
    bridge = BudgetBridge(qml_nav.Nav(core=core))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go(ROUTE)
        QTest.qWait(50)
        for name in ("gum", "kit"):
            _wait(widget.rootContext().contextProperty(name))
        QTest.qWait(80)
        return widget, nav, widget.rootContext().contextProperty("gum")
    return open_


def test_it_opens_with_the_study_of_the_engine(budget):
    want = U.study(U.EXAMPLES[0][2], list(U.EXAMPLES[0][3]))
    v = budget.view
    assert v["example"] == "ohm" and v["said"] == want.said and v["kpi"] == want.kpi and len(v["table"]) == len(want.rows)
    axes, lines, *_ = budget.figure
    assert all(axes.x_min <= x <= axes.x_max and 0 <= y <= axes.y_max for line in lines for x, y in line.puntos)


def test_what_is_written_is_kept(budget):
    budget.put(1, "spec", " 0.1% + 1d ")
    budget.putTop("p", "99")
    _wait(budget)
    assert budget.view["example"] == "" and budget.view["said"] != U.study(U.EXAMPLES[0][2], list(U.EXAMPLES[0][3])).said
    again = BudgetBridge(budget.nav)
    assert again._rows[1]["spec"] == "0.1% + 1d" and again._top["p"] == "99"
    budget.put(7, "spec", "1%")
    budget.put(0, "nada", "1%")
    budget.putTop("nada", "1")
    assert again._rows == budget._rows and "nada" not in budget._top


def test_quantities_come_and_go(budget):
    budget.add()
    assert [r["title"] for r in budget.view["rows"]] == ["V", "I", "X1"]
    _wait(budget)
    assert budget.view["error"] and not budget.view["ready"] and budget.figure is None       # X1 no está en el modelo
    budget.remove(2)
    _wait(budget)
    assert budget.view["ready"] and budget.view["error"] == ""
    for _ in range(U.MAX_ROWS + 3):
        budget.add()
    assert len(budget.view["rows"]) == U.MAX_ROWS and budget.view["full"]
    for _ in range(U.MAX_ROWS + 3):
        budget.remove(0)
    assert len(budget.view["rows"]) == 1


def test_an_example_replaces_everything(budget):
    budget.putTop("lo", "3")
    budget.example("impedance")
    _wait(budget)
    assert budget.view["example"] == "impedance" and budget.view["said"].startswith("R = (127,73 ±")
    assert next(f["value"] for f in budget.view["more"] if f["name"] == "together") == "True"
    budget.putTop("together", "False")
    _wait(budget)
    assert budget.view["example"] == "" and not budget.view["said"].startswith("R = (127,73 ± 0,20)")
    budget.example("nada")
    assert budget.view["example"] == ""


@pytest.mark.parametrize("saved", ["{", "[]", '{"top": 3, "rows": []}', '{"top": {}, "rows": []}', '{"top": {}, "rows": [3]}'])
def test_a_spoilt_state_is_ignored(qapp, core, saved):  # noqa: F811
    state_store.shell_settings().setValue(BudgetBridge.KEY, saved)
    assert BudgetBridge(qml_nav.Nav(core=core)).view["example"] == "ohm"


def test_without_a_database(qapp):
    bridge = BudgetBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    assert bridge.view["ready"]


def test_the_screen_shows_the_budget(opened):
    widget, nav, bridge = opened()
    assert _named(widget, "gumSaid")[0].property("text") == bridge.view["said"]
    assert len(_named(widget, "gumBar")) == len(bridge.view["table"]) and len(_named(widget, "gumRow")) == 2
    assert _named(widget, "toolCount")[0].property("text") == f"Calculadoras · {len(T.AREAS['measurement'].examples)}"
    said = []
    bridge.said.connect(said.append)
    bridge.copy()
    assert said and QGuiApplication.clipboard().text() == bridge._found.csv
    _click(widget, _named(widget, "gumExample:rc")[0])
    _wait(bridge)
    QTest.qWait(60)
    assert bridge.view["example"] == "rc" and _named(widget, "gumSaid")[0].property("text").startswith("f_c = ")
    _named(widget, "in:obs")[0].setProperty("text", "20")
    _named(widget, "in:obs")[0].editingFinished.emit()
    assert bridge._rows[0]["obs"] == "20"


def test_a_calculator_opens_from_the_search(opened):
    widget, nav, _bridge = opened()
    nav.go("calculator:CI-CALC-rtd")
    _wait(widget.rootContext().contextProperty("kit"))
    assert nav.current == ROUTE and widget.rootContext().contextProperty("kit").view["tool"] == "rtd"


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, bridge = opened(width)
    for name in ("impedance", "meter"):
        bridge.example(name)
        _wait(bridge)
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == []
