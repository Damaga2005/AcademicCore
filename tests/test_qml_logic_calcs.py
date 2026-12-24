# SPDX-License-Identifier: MIT
"""Las calculadoras dentro de «Lógica digital» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import logic_calcs as L  # noqa: E402
from academic_core.application import palette  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE, LogicCalcsBridge, LogicPlaceBridge  # noqa: E402
from academic_core.ui.qml_logic_table import LogicTableBridge  # noqa: E402


@pytest.fixture
def kit(qapp, own_state):  # noqa: F811
    nav = qml_nav.Nav(core=None)
    b = LogicCalcsBridge(nav, LogicPlaceBridge(nav), LogicTableBridge(nav))
    b.start()
    _wait(b)
    yield b
    b.leave()


def test_what_is_written_is_kept(kit):
    kit.pick("suma_c2")
    kit.put("a", "100")
    kit.put("b", "100")
    _wait(kit)
    assert kit.view["touched"] and kit.result["headline"].endswith("= −56") and kit.result["warnings"]
    again = LogicCalcsBridge(kit.nav, kit.place, kit.table)
    assert again.view["tool"] == "suma_c2" and again.view["fields"][0]["value"] == "100" and not again.view["ready"]
    kit.example()
    _wait(kit)
    assert not kit.view["touched"] and kit.result["headline"].endswith("= −6")


def test_a_mistake_is_said_and_offers_nothing(kit):
    kit.pick("codificar")
    kit.put("valor", "200")
    _wait(kit)
    assert "no cabe" in kit.result["error"] and kit.view["actions"] == [] and kit.figure is None


def test_from_one_to_the_next(kit):
    kit.pick("hamming")
    _wait(kit)
    assert kit.view["actions"] == ["Comprobar la palabra"]
    kit.act(0)
    _wait(kit)
    assert kit.view["fields"][1]["value"] == "decodificar" and "sin error" in kit.result["headline"].lower()
    kit.act(5)
    kit.pick("convertir")
    _wait(kit)
    kit.act(0)
    _wait(kit.table)
    assert kit.place.place == "table" and kit.table.table["names"] == ["A", "B", "C"] and kit.table.table["error"] == ""


def test_signals_are_drawn(kit):
    for tool in ("linea", "uart", "adc"):
        kit.pick(tool)
        _wait(kit)
        axes, curves = kit.figure
        assert axes.y_min < min(y for _x, y in curves[0].puntos) and len(curves) == (2 if tool == "adc" else 1)
    kit.pick("bases")
    _wait(kit)
    assert kit.figure is None


def test_copying(kit):
    kit.pick("crc")
    _wait(kit)
    kit.copy()
    text = QGuiApplication.clipboard().text()
    assert text.startswith("CRC\n") and "0xCBF43926" in text and "Comprobado:" in text


def test_the_palette_opens_them(kit):
    found = palette.digital_calculators()
    assert len(found) == len(L.CALCS) and palette.find(found, "manchester uart") == []
    said = []
    kit.nav.asked.connect(lambda route, what: said.append((route, what)))
    kit.nav.go(next(e.go for e in found if e.title == "Trama UART"))
    assert kit.nav.current == ROUTE and said == [(ROUTE, "uart")]


@pytest.mark.parametrize(("w", "look"), [(1440, {}), (800, {"mode": "dark"})])
def test_nothing_sticks_out(screen, w, look):  # noqa: F811
    widget, nav = screen("home", w, 900, **look)
    nav.go("digital:suma_c2")
    context = widget.rootContext()
    kit = context.contextProperty("logickit")
    _wait(kit)
    page = _page(widget)
    assert context.contextProperty("logic").place == "calcs" and kit.view["tool"] == "suma_c2" and len(_all(widget, "sheetRow")) == 4
    for tool in L.CALCS:
        kit.pick(tool)
        _wait(kit)
        assert _all(widget, "toolTitle")[0].property("text") == str(L.CALCS[tool].titulo)
        assert not _overflowing(page), tool


def test_going_on_from_the_screen(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 1600)
    nav.go("digital:convertir")
    context = widget.rootContext()
    _wait(context.contextProperty("logickit"))
    QTest.qWait(100)
    _click(widget, _all(widget, "toolNext")[0])
    assert context.contextProperty("logic").place == "table" and _all(widget, "logicTable")
    nav.go("home")
    nav.go(ROUTE)
    assert _all(widget, "logicTable")
