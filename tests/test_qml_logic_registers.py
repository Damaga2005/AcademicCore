# SPDX-License-Identifier: MIT
"""«Registros» dentro de «Estados» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type, _wait  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _open(screen, w=1440, h=2400, on=True, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("states")
    b = context.contextProperty("logicregisters")
    b.show("registers" if on else "states")
    nav.go(ROUTE)
    _wait(b if on else context.contextProperty("logicstates"))
    QTest.qWait(80)
    return widget, b


def _press(widget, b, name):
    _click(widget, _all(widget, name)[0])
    _wait(b)
    QTest.qWait(60)


def test_switching(screen):  # noqa: F811
    widget, b = _open(screen, on=False)
    assert _all(widget, "logicStates") and not _all(widget, "logicRegisters")
    _all(widget, "recallKind")[0].picked.emit(1)
    _wait(b)
    QTest.qWait(80)
    assert _all(widget, "logicRegisters") and not _all(widget, "logicStates")
    assert b.view["after"] == ["0110", "1100", "1100", "0110", "1011", "0101"]


def test_editing_the_cycles(screen):  # noqa: F811
    widget, b = _open(screen)
    _type(widget, "regWord:0", "0x9")
    _wait(b)
    assert b.ask["steps"][0]["word"] == "1001" and b.view["after"][:2] == ["1001", "0010"] and b.ask["example"] == -1
    _press(widget, b, "regTurn:1")                          # 10 izquierda → 11 carga
    assert b.ask["steps"][1]["comb"] == "11" and b.view["row"] == 1
    _press(widget, b, "regBit:3")
    assert b.ask["steps"][3]["right"] == "1"
    _press(widget, b, "regClear:4")
    assert b.view["after"][4] == "0000" and b.view["title"].endswith("borrado")
    _press(widget, b, "regLess:5")
    _press(widget, b, "regMore")
    assert len(b.view["after"]) == 6 and b.view["row"] == 5
    _press(widget, b, "regNext")
    assert b.view["row"] == 0
    _press(widget, b, "regWipe")
    assert b.ask["steps"] == [] and b.waves == {} and b.picture == {}


def test_sending_in_series(screen):  # noqa: F811
    widget, b = _open(screen)
    b.wipe()
    _wait(b)
    QTest.qWait(80)
    _type(widget, "regData", "1101")
    _press(widget, b, "regSend:right")
    assert b.view["after"][-1] == "1101" and len(b.ask["steps"]) == 4
    _press(widget, b, "regSend:left")
    assert b.view["after"][-1] == "1101" and len(b.ask["steps"]) == 8
    b.serial("11")
    b.send("right")
    QTest.qWait(40)
    assert "4 bits" in _all(widget, "logicRegisters")[0].property("note")


def test_changing_the_register(screen):  # noqa: F811
    widget, b = _open(screen)
    b.bits(8)
    _wait(b)
    assert b.ask["steps"][0]["word"] == "00000110" and len(b.view["after"][0]) == 8 and b.ask["wrong"] == ""
    b.bits(4)
    b.controls(1)
    _wait(b)
    assert [o["op"] for o in b.ask["ops"]] == ["conservar", "derecha"] and b.ask["wrong"] == ""
    b.operation(0, "")
    _wait(b)
    assert "Ciclo" in b.ask["wrong"] and not b.view["ready"]
    b.operation(0, "complementar")
    _wait(b)
    assert b.view["ready"]
    b.section("equations")
    QTest.qWait(80)
    assert len(_all(widget, "regEquation")) == 4 and [r[0] for r in b.view["rivals"]] == ["D", "T", "JK", "SR"]
    _press(widget, b, "regRivals:1")
    assert b.ask["flip"] == "T" and b.view["equations"][0].startswith("T3 = ")


def test_when_it_repeats(screen):  # noqa: F811
    widget, b = _open(screen)
    b.section("loops")
    assert b.view["loops"] == []
    _press(widget, b, "regTry:6")
    assert "cada 15 ciclos" in b.view["loops"][0]["title"] and "0000, se queda parado" in b.view["loops"][0]["others"]
    _type(widget, "regRight", "Q0'")
    _wait(b)
    assert "cada" in b.view["loops"][0]["title"]
    _type(widget, "regRight", "Q9")
    _wait(b)
    assert "Q9" in b.ask["wrong"]


def test_to_the_drawing(screen):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, b, "regTry:5")
    _press(widget, b, "regToDraw")
    assert b.place.place == "draw" and sum(e["type"] == "DFF" for e in b.draw.board.design.elements.values()) == 4


def test_practising(screen):  # noqa: F811
    widget, b = _open(screen, h=3200)
    for kind in ("order", "cycle", "number", "after", "equation"):
        b.practise(kind)
        assert b.hand["text"] and b.hand["hint"]
    QTest.qWait(100)
    _type(widget, "regMine", "Z")
    assert not b.hand["good"] and b.hand["said"]
    _type(widget, "regMine", b._task.answer)
    assert b.hand["good"]
    QTest.qWait(100)
    _press(widget, b, "regReveal")
    assert b.hand["steps"]
    b.practise("after")
    b.study()
    _wait(b)
    assert b.view["after"][-1] == b._task.answer


def test_it_is_kept(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(5)
    _wait(b)
    b.section("loops")
    again = type(b)(b.nav, b.place, b.draw)
    assert again.part == "registers" and again.ask["right"] == "Q0'" and again.ask["steps"] == b.ask["steps"] and again.ask["section"] == "loops"


@pytest.mark.parametrize("w", [390, 800, 1440])
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 1400, mode=mode)
    b.bits(8)
    for section in ("waves", "equations", "loops"):
        b.section(section)
        b.source("right", "Q0'")
        b.practise("equation")
        _wait(b)
        QTest.qWait(150)
        slides = [i.property("text") for n in ("logicScreen", "regRows", "regRivals") for item in _all(widget, n) for i in _items(item)]     # las tablas se deslizan
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
