# SPDX-License-Identifier: MIT
"""«Asíncronos» dentro de «Lógica digital» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type, _wait  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _box, _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _open(screen, w=1440, h=2200, way="circuit", **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("async")
    nav.go(ROUTE)
    b = context.contextProperty("logicasync")
    _wait(b)
    b.way(way)
    _wait(b)
    QTest.qWait(80)
    return widget, b


def _facts(b) -> dict:
    return {f["name"]: f["value"] for f in b.view["facts"]}


def _shown(widget, name):
    return _all(widget, name)[0]


def test_walking_through_a_race(screen):  # noqa: F811
    widget, b = _open(screen)
    assert _facts(b)["Estados quietos"] == "5" and b.view["troubles"] == []
    _click(widget, _shown(widget, "asyncTry:3"))
    _wait(b)
    QTest.qWait(80)
    assert _facts(b)["Carreras críticas"] == "1" and not b.waves
    _click(widget, _shown(widget, "asyncFlip:0"))
    assert b.walk["choices"] == ["01", "10", "11"] and not b.walk["free"]
    QTest.qWait(80)
    _click(widget, _shown(widget, "asyncWin:1"))
    assert (b.walk["row"], b.walk["col"]) == (3, 1) and b.walk["text"] == "Acaba en y1 y2 = 10." and len(b.waves["rows"]) == 3
    QTest.qWait(80)
    _click(widget, _shown(widget, "asyncBack"))
    assert b.walk["row"] == 0 and not b.walk["undo"]
    _click(widget, _shown(widget, "asyncMap:2:1"))          # quieta: se empieza allí
    assert (b.walk["row"], b.walk["col"]) == (2, 1)
    _click(widget, _shown(widget, "asyncMap:1:0"))
    assert (b.walk["row"], b.walk["col"]) == (2, 1) and "no se queda quieto" in b.walk["text"]
    QTest.qWait(80)
    _click(widget, _shown(widget, "asyncTroubles:1"))
    assert "Carrera sin peligro" in b.walk["text"] and b.walk["row"] == 0


def test_writing_a_circuit(screen):  # noqa: F811
    widget, b = _open(screen)
    b.write("y = x·y'")
    _wait(b)
    assert _facts(b)["Oscilaciones"] == "1" and "x = 1" in b.view["empty"]
    b.flip(0)
    assert "Oscila" in b.walk["text"] and not b.walk["free"]
    b.write("y = x·")
    assert "Línea 1" in b.ask["wrong"] and not b.view["ready"] and not b.walk["on"]
    b.write("S1 = A\nR1 = B")
    _wait(b)
    assert "a la vez en y1 con y1 = 0 y AB = 11" in b.view["forbidden"] and b.view["clash"] and b.view["next"]


def test_from_a_table_to_the_circuit(screen):  # noqa: F811
    widget, b = _open(screen, way="table")
    assert _facts(b)["Filas"] == "6 → 2" and b.view["merged"] == ["a junta a, c, d", "b junta b, e, f"]
    _click(widget, _shown(widget, "asyncReduce"))
    _wait(b)
    assert _facts(b)["Variables de estado"] == "3" and b.view["works"]
    b.example(1)
    _wait(b)
    b.section("codes")
    QTest.qWait(80)
    _type(widget, "asyncCodes", "00 11 01 10")
    _wait(b)
    assert "alguna carrera" in b.view["refused"] and not b.view["built"] and not b.walk["on"]
    QTest.qWait(80)
    _click(widget, _shown(widget, "asyncBest"))
    _wait(b)
    b.section("build")
    QTest.qWait(80)
    assert b.view["works"] and b.view["late"]["tone"] == "bad" and len(b.view["hazards"]) == 4 and b.view["equations"][2] == "z = y2"
    b.choose("latch", True)
    _wait(b)
    assert b.view["equations"][:2] == ["S1 = x'·y2", "R1 = x'·y2'"] and b.view["works"] and b.view["late"]["text"] == ""
    b.analyse()
    _wait(b)
    assert b.ask["way"] == "circuit" and _facts(b)["Estados quietos"] == "4"
    b.way("table")
    b.example(4)
    _wait(b)
    assert b.view["late"]["tone"] == "" and b.ask["opt"]["latch"]
    b.choose("latch", False)
    _wait(b)
    assert "No se ha podido comprobar" in b.view["late"]["text"] and b.view["late"]["tone"] == "warn"


def test_editing_the_table(screen):  # noqa: F811
    widget, b = _open(screen, way="table")
    b.example(1)
    _wait(b)
    QTest.qWait(80)
    _type(widget, "asyncCell:0:0", "p")
    _wait(b)
    assert [r[:3] for r in b.ask["rows"]] == [["p", "p", "b"], ["b", "c", "b"], ["c", "c", "d"], ["d", "p", "d"]] and b.ask["example"] == -1
    _type(widget, "asyncCell:3:1", "k")
    _wait(b)
    assert "La fila d va a «k» con x = 0" in b.ask["wrong"] and not b.view["ready"]
    b.cell(3, 1, "p")
    b.names("inputs", "x y")
    _wait(b)
    assert b.ask["heads"] == ["Estado", "00", "01", "11", "10", "z"] and b.ask["rows"][0] == ["p", "p", "-", "-", "b", "0"]
    b.names("inputs", "x")
    _wait(b)
    assert b.ask["rows"][0] == ["p", "p", "b", "0"]
    b.apart(False)
    _wait(b)
    assert b.ask["rows"][1] == ["b", "c,-", "b,1"]
    b.apart(True)
    _wait(b)
    assert b.ask["rows"][1] == ["b", "c", "b", "1"]
    _click(widget, _shown(widget, "asyncMore"))
    _wait(b)
    assert b.ask["rows"][4] == ["a", "a", "-", "0"]
    b.less(4)
    b.less(2)
    _wait(b)
    assert b.ask["rows"][1] == ["b", "-", "b", "1"] and not b.ask["wrong"]
    b.asText(True)
    b.paste("entradas: x\nsalidas: z\nA | A B | 0\nB | A B | 1")
    _wait(b)
    assert b.ask["rows"] == [["A", "A", "B", "0"], ["B", "A", "B", "1"]] and b.view["equations"] == ["y1 = x", "z = y1"]
    b.paste("nada")
    assert "Línea 1" in b.ask["wrong"]


def test_to_the_drawing_and_back(screen):  # noqa: F811
    widget, b = _open(screen)
    draw = widget.rootContext().contextProperty("logicdraw")
    b.example(5)
    _wait(b)
    b.toDraw()
    _wait(draw)
    assert b.place.place == "draw" and sum(e["type"] == "NOR" for e in draw.board.design.elements.values()) == 4
    QTest.qWait(150)
    _click(widget, _shown(widget, "drawToAsync"))
    _wait(b)
    assert b.place.place == "async" and b.ask["example"] == -1 and _facts(b)["Estados quietos"] == "6" and b.ask["circuit"].startswith("entradas:")
    b.way("table")
    b.example(3)
    _wait(b)
    b.toDraw()
    _wait(draw)
    assert b.place.place == "draw" and {k for k, e in draw.board.design.elements.items() if e["type"] == "INPUT"} == {"r1", "r2"}


def test_practising(screen):  # noqa: F811
    widget, b = _open(screen)
    for kind in ("stable", "race", "merge", "build"):
        _click(widget, _shown(widget, "asyncTask:" + kind))
        QTest.qWait(80)
        b.answer("9")
        b.judge()
        assert b.hand["said"] and not b.hand["good"]
        b.reveal()
        b.answer(b.hand["solution"])
        QTest.qWait(80)
        _click(widget, _shown(widget, "asyncJudge"))
        assert b.hand["good"], b.hand["said"]
        b.study()
        _wait(b)
        assert b.view["ready"] and not b.ask["wrong"]
        was = b.hand["given"]
        b.another()
        assert b.hand["given"] != was and b.hand["said"] == "" and not b.hand["shown"]


def test_what_was_written_stays(screen):  # noqa: F811
    from academic_core.ui.qml_logic_async import LogicAsyncBridge

    _widget, b = _open(screen, way="table")
    b.example(2)
    b.choose("trim", True)
    b.section("build")
    _wait(b)
    again = LogicAsyncBridge(b.nav, b.place, b.draw)
    assert again.ask == b.ask and again.ask["opt"]["trim"] and again.ask["section"] == "build"


@pytest.mark.parametrize("w, look", [(1440, {}), (800, {"mode": "dark"}), (390, {})])
@pytest.mark.parametrize("way, example", [("circuit", 5), ("table", 0), ("table", 4)])
def test_it_fits(screen, w, look, way, example):  # noqa: F811
    widget, b = _open(screen, w, 3200, way, **look)
    b.example(example)
    _wait(b)
    b.flip(0)
    b.practise("build")
    b.reveal()
    for section in ("merge", "codes", "build"):
        b.section(section)
        QTest.qWait(80)
        slides = {i.property("text") for name in ("logicScreen", "asyncGrid", "asyncMap", "asyncStairs", "asyncSmall", "asyncCoded") for part in _all(widget, name) for i in _items(part)}    # con poco ancho se deslizan
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []


def test_the_chosen_tab_is_in_sight(screen):  # noqa: F811
    widget, b = _open(screen, 390, 900)
    for place in ("calcs", "table", "async"):
        b.place.go(place)
        QTest.qWait(120)
        bar = _shown(widget, "logicScreen")
        name = next(p["short"] for p in b.place.places if p["id"] == place)
        x, _y, w, _h = _box(next(i for i in _items(bar) if i.property("text") == name))
        left, _y, width, _h = _box(_page(widget))
        assert left - 1 <= x and x + w <= left + width + 1, place
