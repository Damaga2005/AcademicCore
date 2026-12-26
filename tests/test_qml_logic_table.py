# SPDX-License-Identifier: MIT
"""«Tabla de verdad → circuito» en la pantalla de Lógica digital (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_gates import GateItem, gate_path  # noqa: E402
from academic_core.ui.qml_logic_table import LogicTableBridge  # noqa: E402

ROUTE = "engineering/digital-logic"


@pytest.fixture
def logic(qapp, own_state):  # noqa: F811
    b = LogicTableBridge(qml_nav.Nav(core=None))
    b.start()
    _wait(b)
    yield b
    b.leave()


def test_from_an_expression_to_its_circuit(logic):
    logic.write("Y = A·B + A·C + B·C")
    _wait(logic)
    assert logic.view["known"].startswith("la mayoría") and logic.view["short"][0]["text"] == "Y = AB + AC + BC"
    assert logic.circuit["items"] and logic.circuit["facts"][0]["value"] == "4" and logic.circuit["values"] == {}
    logic.look(6)
    assert logic.circuit["values"]["#out"] == 1 and logic.table["row"] == 6
    logic.look(6)
    assert logic.table["row"] == -1
    logic.style("nor")
    assert logic.view["form"] == "pos" and {i["type"] for i in logic.circuit["items"] if i["kind"] == "gate"} == {"NOR"}


def test_touching_the_table(logic):
    logic.flip(0, 0)
    _wait(logic)
    assert logic.table["own"] and logic.table["rows"][0]["values"] == ["1"] and "Σm(0" in logic.view["sigma"]
    logic.fill("1")
    _wait(logic)
    assert logic.view["constant"] == "1" and logic.circuit["items"] == []
    logic.size(5)
    _wait(logic)
    assert len(logic.table["rows"]) == 32 and len(logic.view["chart"]["maps"]) == 2


def test_a_bad_expression_keeps_what_there_was(logic):
    logic.write("A + (B")
    assert "paréntesis" in logic.table["error"] and logic.table["names"] == ["A", "B", "C"]
    logic.write("A + B")
    _wait(logic)
    assert not logic.table["error"]


def test_glitch_free_circuit_and_other_solutions(logic):
    assert logic.view["manyGlitches"] == 1 and logic.view["glitches"][0]["rows"] == [3, 7]
    before = len([i for i in logic.circuit["items"] if i["kind"] == "gate"])
    logic.steady(True)
    assert len([i for i in logic.circuit["items"] if i["kind"] == "gate"]) == before + 1
    logic.write("Σm(0,1,2,5,6,7)")
    _wait(logic)
    first = logic.view["short"][0]["text"]
    assert logic.view["answers"] == 2
    logic.answer(1)
    assert logic.view["short"][0]["text"] != first and logic.circuit["items"]


def test_an_and_nor_counts_as_one_complex_gate(logic):
    logic.style("aoi")
    tile = logic.circuit["facts"][-1]
    assert (tile["value"], tile["note"]) == ("14", "en una puerta compleja")       # 4 letras y 3 inversores


def test_it_is_kept_for_next_time(logic):
    logic.write("P = A ⊕ B; Q = A·B")
    _wait(logic)
    logic.choose(1)
    logic.symbols(True)
    _wait(logic)
    again = LogicTableBridge(logic.nav)
    again.start()
    _wait(again)
    assert again.table["outs"] == ["P", "Q"] and again.table["out"] == 1 and again.view["iec"] and again.view["known"].startswith("la AND")
    again.leave()


def test_doing_it_by_hand(logic):
    logic.mineToo()
    h = logic.hand
    assert h["task"] == "F = A'·B + A·C" and h["chart"]["values"] == [""] * 8
    for row, v in enumerate("00110101"):
        for _ in range(1 + int(v)):
            logic.put(row)
    for cells in ((2, 3), (5, 7)):
        for c in cells:
            logic.pick(c)
        logic.close()
    logic.mark("2,3,5,7", "A'B+AC")
    assert {m["level"] for m in logic.hand["marks"]} == {"ok"} and len(logic.hand["outlines"]) == 2
    logic.put(0)
    assert not logic.hand["marks"]                          # al cambiar algo, lo corregido ya no vale
    logic.another()
    assert logic.hand["groups"] == [] and logic.hand["task"] != h["task"]
    logic.mark("", "")
    assert logic.hand["marks"][0]["level"] == "warn"
    logic.level("4x")
    assert "X" in logic.hand["chart"]["values"] and any(r["free"] for r in logic.hand["rows"])


def test_copying(logic):
    assert logic.copy()
    assert QGuiApplication.clipboard().text().splitlines() == ["F(A, B, C) = Σm(2, 3, 5, 7)", "F = ΠM(0, 1, 4, 6)", "F = A'B + AC", "F = (A' + C)·(A + B)"]


@pytest.mark.parametrize("iec", [False, True])
def test_gates_have_the_shape_they_should(qapp, iec):
    body = {k: gate_path(k, 46, 34, iec)[0].boundingRect() for k in ("AND", "NAND", "OR", "NOT")}
    assert body["AND"].right() == pytest.approx(46) and body["NAND"].right() == pytest.approx(39) and body["OR"].left() == pytest.approx(0)
    item = GateItem()
    item.setWidth(200)
    item.setHeight(100)
    item.setProperty("colors", {"ink": "#000000", "wire": "#000000", "high": "#ff0000", "low": "#0000ff", "card": "#ffffff"})
    item.setProperty("iec", iec)
    item.setProperty("values", {"a": 1})
    item.setProperty("drawing", {"width": 100, "height": 50, "items": [{"kind": "wire", "net": "a", "points": [[5, 25], [30, 25]]}, {"kind": "gate", "net": "b", "type": "OR", "down": False, "x": 30, "y": 8, "w": 46, "h": 34}]})
    image = QImage(200, 100, QImage.Format.Format_RGB32)
    image.fill(0xFFFFFF)
    painter = QPainter(image)
    item.paint(painter)
    painter.end()
    assert image.pixelColor(30, 50).red() > 200 and image.pixelColor(30, 50).blue() < 80
    if not iec:                                             # el cable llega hasta la curva de la OR
        assert image.pixelColor(66, 50).red() > 200 and image.pixelColor(66, 50).blue() < 90


@pytest.mark.parametrize(("w", "h"), [(1440, 900), (800, 900)])
@pytest.mark.parametrize("place", ["study", "hand"])
def test_nothing_sticks_out(screen, w, h, place):  # noqa: F811
    widget, nav = screen("home", w, h)
    b = widget.rootContext().contextProperty("logictable")
    b.write("F(A,B,C,D,E,G) = A'B'C + A'BD + AB'E + ABG; H = A·B'·C·D")
    b.go(place)
    b.level("4x")
    nav.go(ROUTE)
    _wait(b)
    assert not _overflowing(_page(widget))


def test_the_screen_answers_to_the_mouse(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 2000)
    nav.go(ROUTE)
    b = widget.rootContext().contextProperty("logictable")
    _wait(b)
    QTest.qWait(100)
    _click(widget, _all(widget, "logicBit:0:0")[0])
    _wait(b)
    assert b.table["rows"][0]["values"] == ["1"]
    _click(widget, _all(widget, "logicLook:3")[0])
    assert b.table["row"] == 3
    _click(widget, _all(widget, "mapCell:4")[0])
    _wait(b)
    assert b.table["rows"][4]["values"] == ["1"]
    _click(widget, _all(widget, "logicByHand")[0])
    assert b.table["place"] == "hand" and _all(widget, "handBit:0")
    _click(widget, _all(widget, "handBit:0")[0])
    assert b.hand["rows"][0]["mine"] == "0"


def test_the_other_blocks_are_drawn(logic):
    logic.write("Y = A·B + A·C + B·C")
    _wait(logic)
    assert set(logic.blocks) == {"mux", "decodificador", "rom"} and logic.blocks["mux"]["values"] == {}
    logic.look(6)
    assert all(b["values"]["out"] == 1 for b in logic.blocks.values())
    logic.fill("1")
    _wait(logic)
    assert logic.blocks == {}
    logic.size(6)
    logic.fill("0")
    logic.flip(0, 0)
    _wait(logic)
    assert logic.view["blocks"] and logic.blocks == {}       # con 6 entradas, solo el texto


def test_a_block_opens_in_the_drawing(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 2600)
    b, d, where = (widget.rootContext().contextProperty(n) for n in ("logictable", "logicdraw", "logic"))
    b.write("Y = A'·B + A·C")
    nav.go(ROUTE)
    _wait(b)
    for kind, part in (("mux", "MUX"), ("decodificador", "DEC"), ("rom", "ROM")):
        where.go("table")
        d.block(kind)
        QTest.qWait(50)
        assert where.place == "draw" and part in {e.get("componente") for e in d.board.design.elements.values()}
        spots = [(e["x"], e["y"]) for e in d.board.design.elements.values()]
        assert len(set(spots)) == len(spots)                # colocado, no todo encima
    assert not _overflowing(_page(widget))
    b.size(6)
    b.fill("0")
    b.flip(0, 0)
    _wait(b)
    assert {x["id"]: x["opens"] for x in b.view["blocks"] if x["id"] in ("mux", "decodificador")} == {"mux": True, "decodificador": False}
    d.block("decodificador")
    assert "llega a 5" in d.ask["said"] and d.ask["bad"]
