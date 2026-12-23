# SPDX-License-Identifier: MIT
"""«Memorias» dentro de «Estados» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _open(screen, part="ram", w=1440, h=2600, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("states")
    context.contextProperty("logicregisters").show("memory")
    b = context.contextProperty("logicmemory")
    b.go(part)
    nav.go(ROUTE)
    QTest.qWait(120)
    return widget, b


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_reading_and_writing(screen):  # noqa: F811
    widget, b = _open(screen)
    assert _all(widget, "logicMemory") and b.ram["outs"] == ["?", "5A", "?", "5A", "11", "?"]
    b.kind("write")
    assert b.ram["outs"] == ["5A", "5A", "C3", "11", "11", "?"] and b.ask["example"] == -1
    QTest.qWait(80)
    _type(widget, "memData:0", "0d255")
    assert b.ram["outs"][:2] == ["FF", "FF"] and b.ram["cells"][2]["value"] == "FF"
    _press(widget, "memWrite:1")
    assert b.ask["ram"]["steps"][1]["write"] and b.ram["outs"][1] == "00"
    _type(widget, "memWhere:5", "9")
    assert "como mucho, 7" in b.ask["wrong"] and b.ram["row"] == -1 and not b.waves
    _type(widget, "memWhere:5", "2")
    assert b.ram["outs"][5] == "11"
    _press(widget, "memLess:0")
    _press(widget, "memMore")
    assert len(b.ram["outs"]) == 6 and b.ram["row"] == 5
    for _ in range(6):
        b.less(0)
    assert b.ram["row"] == -1
    QTest.qWait(80)
    b.more()
    assert b.ram["outs"] == ["00"]


def test_the_queue(screen):  # noqa: F811
    widget, b = _open(screen, "queue")
    _press(widget, "memTry:1")
    assert b.queue["flags"] == ["", "", "", "llena", "se pierde", "llena", ""] and b.queue["lost"] == 1
    _press(widget, "memStep:4")
    assert b.queue["said"] == "55 no cabe y se pierde. Está llena." and b.queue["bad"]
    _press(widget, "memPop:4")
    assert b.queue["outs"][4] == "11" and b.queue["lost"] == 0
    b.size("depth", 8)
    assert len(b.queue["cells"]) == 8
    _type(widget, "memBurst", "80")
    assert b.queue["depth"]["words"] == 31 and _all(widget, "memDepthSaid")[0].property("text").startswith("Hacen falta 31 sitios. Se suele hacer de 32")
    _type(widget, "memTake", "nada")
    assert b.ask["burstWrong"] and not b.ask["wrong"]


def test_the_bus(screen):  # noqa: F811
    widget, b = _open(screen, "bus")
    assert [x["name"] for x in b.bus["map"]] == ["RAM", "libre", "Periféricos", "libre", "ROM"]
    _press(widget, "memMore")
    assert b.ask["bus"]["blocks"][-1][0] == "M1" and b.ask["wrong"] == "" and any(n["bad"] for n in b.bus["notes"])
    _press(widget, "memDrop:3")
    _type(widget, "memBlock:0:3", "A14")
    assert b.bus["map"][2]["name"] == "RAM y Periféricos" and "2 sitios" in " ".join(n["text"] for n in b.bus["notes"])
    _type(widget, "memBlock:0:3", "")
    _type(widget, "memBlock:1:1", "2000")
    assert b.bus["rows"][1][1] == "2000 – 20FF" and not any(n["bad"] for n in b.bus["notes"])
    _type(widget, "memWho", "2001")
    assert b.bus["who"] == "En 2001 contesta Periféricos (su posición 01)."
    _type(widget, "memWho", "zz")
    assert b.ask["bus"]["whereWrong"] and b.bus["who"] == ""
    _type(widget, "memBlock:0:2", "3K")
    assert "potencia de dos" in b.ask["wrong"] and b.bus["rows"] == []


@pytest.mark.parametrize("kind", ["read", "queue", "lines", "range", "select", "depth"])
def test_practising(screen, kind):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, f"memTask:{kind}")
    b.answer(b._task.traps[0][0])
    assert b.hand["said"] == b._task.traps[0][1] and not b.hand["good"]
    b.answer(b._task.answer)
    assert b.hand["good"]
    _press(widget, "memReveal")
    assert _all(widget, "memSolution") and b.hand["steps"]
    if b.hand["opens"]:
        _press(widget, "memStudy")
        assert b.ask["part"] == {"read": "ram", "queue": "queue", "range": "bus", "select": "bus", "depth": "queue"}[kind] and b.ask["wrong"] == ""
    before = b.hand["text"], b.hand["given"]
    b.another()
    b.another()
    assert (b.hand["text"], b.hand["given"]) != before and not b.hand["shown"]


def test_it_is_kept(screen):  # noqa: F811
    _widget, b = _open(screen, "bus")
    b.example(2)
    b.block(1, 0, "Flash")
    _again, again = _open(screen, "bus")
    assert again.ask["bus"]["blocks"][1][0] == "Flash" and again.ask["bus"]["blocks"][0][3] == "A13"


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
@pytest.mark.parametrize("part", ["ram", "queue", "bus"])
def test_fits(screen, w, mode, part):  # noqa: F811
    widget, b = _open(screen, part, w, 3200, mode=mode)
    b.practise("queue" if part != "bus" else "select")
    b.reveal()
    QTest.qWait(120)
    page = _page(widget)
    slides = [i.property("text") for n in ("memRows", "memSelect", "logicScreen") for box in _all(widget, n) for i in _items(box) if i.property("text")] if w < 800 else [i.property("text") for n in ("memRows", "memSelect") for box in _all(widget, n) for i in _items(box) if i.property("text")]
    assert [x for x in _overflowing(page) if x[1] is not None and x[1] not in slides] == []
