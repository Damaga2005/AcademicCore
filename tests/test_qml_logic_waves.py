# SPDX-License-Identifier: MIT
"""Los cronogramas dentro de «Lógica digital» (UI-11)."""

from __future__ import annotations

from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import logic_waves as W  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE, LogicPlaceBridge  # noqa: E402
from academic_core.ui.qml_logic_table import LogicTableBridge  # noqa: E402
from academic_core.ui.qml_logic_waves import LogicWavesBridge  # noqa: E402
from academic_core.ui.qml_wave_item import ROW, TOP, WaveItem  # noqa: E402


@pytest.fixture
def waves(qapp, own_state):  # noqa: F811
    nav = qml_nav.Nav(core=None)
    b = LogicWavesBridge(nav, LogicPlaceBridge(nav), LogicTableBridge(nav))
    b.start()
    _wait(b)
    yield b
    b.leave()


def _names(b) -> list[str]:
    return [r["name"] for r in b.plot["rows"]]


def test_an_input_changes_and_so_do_the_outputs(waves):
    waves.write("Y = A·B")
    _wait(waves)
    assert _names(waves) == ["A", "B", "Y"]
    waves.fill("0")
    _wait(waves)
    assert waves.plot["rows"][2]["runs"] == [[0.0, 160.0, "0"]]
    waves.select(0, 0, 1, 15)
    waves.fill("count")
    _wait(waves)
    assert [r[2] for r in waves.plot["rows"][2]["runs"]] == list("01010101")
    waves.unselect()
    waves.tap(2, 3)                                         # una salida que se calcula no se toca
    assert waves.view["said"][0]["value"] == "4 de 4"


def test_what_is_wrong_is_said_and_nothing_is_lost(waves):
    before = waves.ask["text"]
    waves.write("Q = D(A)")
    assert "falta el reloj" in waves.ask["error"] and waves.ask["text"] == before
    waves.put("step", "0")
    assert "Cada tramo" in waves.ask["error"] and waves.ask["times"][0]["value"] == "10"
    waves.write("Y = (Y·EN)'")
    waves.tap(0, 1)                                         # aún se ve el circuito de antes: no se toca nada
    waves.fill("1")
    _wait(waves)
    waves.put("gate", "0")
    _wait(waves)
    waves.select(0, 3, 0, 9)
    waves.fill("1")
    _wait(waves)
    assert "lazo" in waves.view["error"] and waves.plot == {"rows": []}
    waves.example(5)
    waves.put("gate", "1")
    _wait(waves)
    assert waves.view["ready"] and not waves.view["error"]


def test_drawing_the_output(waves):
    waves.example(2)
    waves.mode("draw")
    _wait(waves)
    assert _names(waves) == ["CLK", "D", "Q"]
    waves.grade()
    assert "Dibuja antes" in waves.ask["error"]
    waves.tap(2, 8)
    waves.grade()
    assert waves.view["grades"][0]["why"][0].startswith("Tramo 9: No hay flanco") and _names(waves)[2:] == ["Q (tuya)", "Q"] and waves.plot["rows"][2]["bad"] == [8]
    assert all(x["name"] != "Estados de Q" for x in waves.view["said"])
    waves.solve("Q")
    assert waves.view["grades"][0]["good"]


def test_marks_go_to_the_nearest_edge(waves):
    waves.example(7)
    _wait(waves)
    waves.mark(43.8)
    waves.mark(85.5)
    assert waves.view["marks"]["heads"][1:] == ["A · 44 ns", "B · 86 ns"] and "42 ns" in waves.view["marks"]["gap"]
    assert dict((r[0], r[1:]) for r in waves.view["marks"]["rows"])["Q[2:0]"] == ["2", "4"]
    waves.mark(5)                                           # con dos, se mueve la más cercana
    assert [m[1] for m in waves.plot["marks"]] == [5.0, 86.0]
    waves.zoom(4)
    a, b = waves.plot["start"], waves.plot["end"]
    assert b - a == pytest.approx(40) and waves.view["zoomed"]
    waves.pan(1)
    assert waves.plot["end"] == 160
    waves.zoom(0.1)
    assert not waves.view["zoomed"]


def test_with_the_keyboard(waves):
    waves.example(0)
    _wait(waves)
    waves.step(0, 0)
    waves.step(1, 0)
    waves.step(0, 1)
    assert waves.view["cell"] == "B, tramo 2: 0"
    waves.press()
    _wait(waves)
    assert waves.view["cell"] == "B, tramo 2: 1"
    waves.step(9, 0)
    assert waves.view["cell"].startswith("C, ")


def test_a_capture(waves, tmp_path):
    waves.example(0)
    _wait(waves)
    waves.saveTo(str(tmp_path / "a.csv"), "csv")
    waves.saveTo(str(tmp_path / "a.vcd"), "vcd")
    assert "$enddefinitions" in (tmp_path / "a.vcd").read_text(encoding="utf-8")
    waves.open(str(tmp_path / "a.csv"))
    _wait(waves)
    assert waves.ask["file"] == "a.csv" and waves.ask["unit"] == "ns" and waves.view["said"][1]["value"] == "160 ns"
    waves.unit("ms")
    _wait(waves)
    assert waves.view["said"][1]["value"] == "160 ms"
    waves.tap(0, 0)
    waves.step(0, 1)
    waves.toTable("Y")
    assert waves.place.place == "table"
    again = LogicWavesBridge(waves.nav, waves.place, waves.table)
    assert again.ask["file"] == "a.csv" and again.ask["unit"] == "ms"
    waves.closeFile()
    _wait(waves)
    assert waves.ask["file"] == "" and waves.plot["step"] == 10
    (tmp_path / "b.csv").write_bytes(b"\xff\xfe\x00")
    for name in ("b.csv", "c.csv"):
        waves.open(str(tmp_path / name))
        assert waves.ask["error"] and waves.ask["file"] == ""


def test_to_the_table_and_back(waves):
    waves.write("Y = A·B")
    _wait(waves)
    waves.toTable("Y")
    _wait(waves.table)
    assert waves.table.view["short"][0]["text"] == "F = AB"
    waves.table.leave()
    waves.bring("F = A'B + AC")
    _wait(waves)
    assert waves.view["said"][0]["value"] == "8 de 8" and waves.view["tables"] == ["F"]


def test_it_is_kept(waves):
    waves.example(3)
    waves.size(24)
    waves.radix("bin")
    _wait(waves)
    waves.tap(1, 0)
    _wait(waves)
    again = LogicWavesBridge(waves.nav, waves.place, waves.table)
    again.start()
    _wait(again)
    assert again.plot == waves.plot and again.ask == waves.ask and again.ask["now"] == 3
    again.leave()
    waves.copy()
    assert QGuiApplication.clipboard().text().startswith("t_ns,CLK,D,Q\n0,0,1,0\n")


def test_what_is_painted_is_where_it_should(qapp):
    item = WaveItem()
    item.setWidth(208)
    item.setProperty("names", 100)
    item.setProperty("plot", {"rows": [{"name": "", "tone": "input", "runs": [[0, 5, "0"], [5, 10, "1"]]}, {"name": "", "tone": "bus", "bus": True, "runs": [[0, 10, "X"]]}], "start": 0, "end": 10, "total": 10, "step": 1, "ticks": [], "lines": []})
    item.setProperty("colors", {"input": "#ff0000", "bus": "#000000", "wrong": "#00ff00", "bad": "#000000"})
    item.setHeight(item.implicitHeight())
    assert item.implicitHeight() == TOP + 2 * ROW + 6
    image = QImage(208, int(item.height()), QImage.Format.Format_RGB32)
    image.fill(0xFFFFFF)
    painter = QPainter(image)
    item.paint(painter)
    painter.end()
    red = lambda x, y: image.pixelColor(x, y).green() < 120 and image.pixelColor(x, y).red() > 200  # noqa: E731
    assert red(125, TOP + ROW - 7) and red(175, TOP + 7) and not red(125, TOP + 7) and not red(175, TOP + ROW - 7)
    assert image.pixelColor(120, TOP + ROW + 17).green() > 200 > image.pixelColor(120, TOP + ROW + 17).red()
    assert item.under(156, TOP + 1) == {"row": 0, "time": pytest.approx(5.6), "slot": 5, "inside": True} and item.under(120, 3)["row"] == -1 and item.under(999, 999)["slot"] == 9


@pytest.mark.parametrize(("w", "look"), [(1440, {}), (800, {"mode": "dark"})])
def test_nothing_sticks_out(screen, w, look):  # noqa: F811
    widget, nav = screen("home", w, 900, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("waves")
    nav.go(ROUTE)
    b = context.contextProperty("logicwaves")
    for i in range(len(W.EXAMPLES)):
        b.example(i)
        _wait(b)
        b.mark(20)
        b.mark(60)
        for mode in ("draw", "see"):
            b.mode(mode)
            b.solve(b.view["outs"][0])
            assert not _overflowing(_page(widget)), W.EXAMPLES[i][0]


def test_with_the_mouse(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 1400)
    context = widget.rootContext()
    context.contextProperty("logic").go("waves")
    nav.go(ROUTE)
    b = context.contextProperty("logicwaves")
    _wait(b)
    QTest.qWait(100)
    item = _all(widget, "waveView")[0]
    at = lambda slot, row: item.mapToScene(QPoint(int(item.property("names") + (item.width() - item.property("names") - 8) * (slot + 0.5) / 16), TOP + ROW * row + 17)).toPoint()  # noqa: E731
    before = b.plot["rows"][0]["runs"]
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(0, 0))
    _wait(b)
    assert b.plot["rows"][0]["runs"] != before and b.plot["rows"][0]["runs"][0] == [0.0, 10.0, "1"]
    QTest.mousePress(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(2, 0))
    QTest.mouseMove(widget, at(4, 1))
    QTest.mouseMove(widget, at(5, 1))
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(5, 1))
    assert b.view["picked"] == "A, B: 4 tramos"
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(7, 3))
    assert len(b.plot["marks"]) == 1 and abs(Decimal(b.plot["marks"][0][1]) - 75) < 6
    _click(widget, _all(widget, "waveTry:5")[0])
    _wait(b)
    assert _all(widget, "waveLate") == [] and b.ask["now"] == 5
