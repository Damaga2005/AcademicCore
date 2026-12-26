# SPDX-License-Identifier: MIT
"""«Tiempos» dentro de «Lógica digital» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _wait(b, limit=30_000):
    for _ in range(limit // 10):
        if not b.busy and not b._stale:
            QTest.qWait(20)
            return
        QTest.qWait(10)
    raise AssertionError("no acaba")


def _open(screen, w=1440, h=2000, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("times")
    nav.go(ROUTE)
    b = context.contextProperty("logictimes")
    _wait(b)
    return widget, b


def _type(widget, name, text):
    field = _all(widget, name)[0]
    field.forceActiveFocus()
    field.setProperty("text", text)
    QTest.keyClick(widget, Qt.Key.Key_Return)


def _facts(b) -> dict:
    return {f["name"]: f["value"] for f in b.view["facts"]}


def test_writing_a_circuit(screen):  # noqa: F811
    widget, b = _open(screen)
    assert _facts(b) == {"Periodo mínimo": "240 ps", "Frecuencia máxima": "4,16667 GHz", "Hold": "Se cumple", "Desfase que aguanta": "65 ps"}
    _type(widget, "timing:logic:1:3", "110")
    _wait(b)
    assert _facts(b)["Periodo mínimo"] == "260 ps" and b.ask["example"] == -1
    _type(widget, "timing:regs:0:4", "50")                  # con los mismos tiempos, cambia en los dos
    _wait(b)
    assert [r[4] for r in b.ask["regs"]] == ["50", "50"] and _facts(b)["Periodo mínimo"] == "270 ps"
    _click(widget, _all(widget, "timingAlike")[0])
    _type(widget, "timing:regs:1:4", "60")
    _wait(b)
    assert [r[4] for r in b.ask["regs"]] == ["50", "60"] and _facts(b)["Periodo mínimo"] == "280 ps"
    _type(widget, "timing:logic:0:0", "ALU")
    _wait(b)
    assert b.ask["logic"][1][1] == "ALU" and "ALU" in b.view["steps"]
    _click(widget, _all(widget, "timingMore:logic")[0])
    _wait(b)
    assert "C1" in b.ask["wrong"] and not b.view["ready"] and not b.picture and not b.edges
    b.less("logic", 2)
    _wait(b)
    assert not b.ask["wrong"] and b.view["ready"]
    b.asText(True)
    b.paste("salidas: Y\nreg A tcd=1 tpd=2 ts=1 th=0\ncomb N tcd=1 tpd=3\nA -> N, Y\nN -> A")
    _wait(b)
    assert _facts(b)["Periodo mínimo"] == "6 ps"
    b.paste("hola")
    assert b.ask["wrong"]


def test_setup_and_hold(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(1)
    _wait(b)
    assert [r[0] for r in b.view["rows"]][:2] == ["R0 → R2", "R1 → R2"] and len(b.view["heads"]) == 3
    _type(widget, "timingPeriod", "2,5")
    assert "hacen falta 2,7 ns" in b.view["late"] and b.view["rows"][0][3] == "−0,2" and not b.view["good"] and b.edges["dims"][-1][0]["text"] == "faltan 0,2"
    QTest.qWait(50)
    _click(widget, _all(widget, "timingPaths:3")[0])
    assert b.view["row"] == 3 and b.view["good"]
    b.watch("hold")
    assert b.view["row"] == 0 and b.view["rows"][0][:3] == ["R0 → R0", "INV", "0,3"] and b.view["steps"].endswith("= 0,3 ns")
    hot = [n["id"] for n in b.picture["nodes"] if n["hot"]]
    assert set(hot) == {"<R0", "INV", ">R0"}
    _type(widget, "timingSkew", "0,2")
    _wait(b)
    assert {r[0]: r[2] for r in b.view["rows"]} == {"R0 → R0": "0,3", "R0 → R1": "0,3", "R1 → R1": "0,5", "R2 → R2": "0,5", "R0 → R2": "0,5", "R1 → R2": "0,5"}      # a los que se realimentan no les afecta
    b.period("0")
    assert "mayor que 0" in b.ask["periodWrong"]
    b.section("speed")
    assert b.view["blocks"][0][1] == "nada: es crítico"
    b.section("ports")
    assert b.view["outs"] == [["Q2", "0,4 ns", "0,9 ns"]] and b.view["ins"] == []


def test_adding_the_missing_delay(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(4)
    _wait(b)
    QTest.qWait(50)
    assert b.view["broken"] and _facts(b)["Hold"] == "No se cumple"
    _click(widget, _all(widget, "timingRepair")[0])
    _wait(b)
    assert not b.view["broken"] and b.view["fixed"] == "Se ha puesto B1, de 35 ps, entre R1 y OR. El periodo no sube." and b.ask["logic"][-1] == ["B1", "R1", "35", "35"]
    b.skew("1")
    _wait(b)
    assert b.view["fixed"] == "" and b.view["broken"]


def test_the_clock_edge_is_where_it_should(screen):  # noqa: F811
    widget, b = _open(screen)
    item = _all(widget, "timingEdges")[0]
    p = b.edges
    assert item.at(p["from"]) < item.at(0.0) < item.at(p["mark"]) < item.at(p["to"]) <= item.width()
    net = _all(widget, "timingNet")[0]
    assert net.where("<R1")[0] < net.where("C1")[0] < net.where("C2")[0] < net.where(">R2")[0] < net.width() and net.where("nada") == [0, 0]


def test_from_the_drawing(screen):  # noqa: F811
    widget, b = _open(screen)
    states = widget.rootContext().contextProperty("logicstates")
    states.start()
    _wait(states)
    states.toDraw()
    draw = widget.rootContext().contextProperty("logicdraw")
    draw.toTimes()
    _wait(b)
    assert b.place.place == "times" and {r[0] for r in b.ask["regs"]} == {"Q2", "Q1", "Q0"} and b.ask["unit"] == "ns" and _facts(b)["Periodo mínimo"] == "4,5 ns"
    b.given("gate", "2")
    b.fromDrawing()
    _wait(b)
    assert _facts(b)["Periodo mínimo"] == "8,5 ns"
    draw.new()
    b.fromDrawing()
    _wait(b)
    assert "biestable" in b.ask["wrong"]


def test_the_synchroniser(screen):  # noqa: F811
    widget, b = _open(screen)
    assert b.meta["now"] == 1 and b.meta["rows"][1][2].endswith("años")
    _type(widget, "timingSync:clock", "2000")
    assert "no queda tiempo" in b.meta["wrong"] and not b.meta["rows"]
    _type(widget, "timingSync:clock", "50")
    assert b.meta["now"] == 0 and not b.meta["wrong"]


def test_practising(screen):  # noqa: F811
    widget, b = _open(screen, h=2600)
    _click(widget, _all(widget, "timingTask:period")[0])
    t = b._task
    wrong, hint = next((v, h) for v, h in t.traps if v != t.answer)
    _type(widget, "timingMine", str(wrong))
    assert not b.hand["good"] and b.hand["said"] == hint
    b.answer(str(t.answer))
    assert b.hand["good"]
    b.reveal()
    assert b.hand["steps"]
    b.study()
    _wait(b)
    assert _facts(b)["Periodo mínimo"] == f"{t.answer} ps"
    b.another()
    assert b.hand["said"] == "" and b._task != t
    b.answer("")
    assert "falta el número" in b.hand["said"]


def test_it_is_remembered(screen):  # noqa: F811
    _widget, b = _open(screen)
    b.example(3)
    _wait(b)
    b.cell("logic", 0, 3, "3")
    _wait(b)
    b.watch("hold")
    from academic_core.ui.qml_logic_timing import LogicTimingBridge
    again = LogicTimingBridge(b.nav, b.place, b.draw)
    again.start()
    _wait(again)
    assert again.ask == b.ask and again.view == b.view


@pytest.mark.parametrize(("w", "look"), [(1440, {}), (800, {"mode": "dark"})])
def test_nothing_sticks_out(screen, w, look):  # noqa: F811
    widget, b = _open(screen, w, 1400, **look)
    b.practise("hold")
    b.answer("1")
    b.reveal()
    for i in range(5):
        b.example(i)
        _wait(b)
        for section in ("paths", "speed", "ports"):
            b.section(section)
            QTest.qWait(30)
            assert not _overflowing(_page(widget)), (i, section)
