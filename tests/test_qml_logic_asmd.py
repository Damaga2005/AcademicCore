# SPDX-License-Identifier: MIT
"""«Control y datos» dentro de «Estados» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type, _wait  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _open(screen, w=1440, h=2800, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("states")
    context.contextProperty("logicregisters").show("asmd")
    nav.go(ROUTE)
    QTest.qWait(150)
    return widget, context.contextProperty("logicasmd")


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_following_it(screen):  # noqa: F811
    widget, b = _open(screen)
    assert b.view["end"] == "Al final, en Reposo: C = 0, A = 8, Q = 15, M = 13, N = 0."
    _press(widget, "asmdNext")
    assert b.view["title"] == "Ciclo 2 de 9" and b.view["puts"] == ["{C, A} ← A + M:  A pasa de 0 a 13, C sigue en 0"]
    _type(widget, "asmdInput:b", "2")
    assert "A = 1, Q = 10" in b.view["end"]                                 # 13 × 2 = 26 = 1·16 + 10
    b.base("bin")
    assert "Q = 1010" in b.view["end"]
    _type(widget, "asmdInput:b", "99")
    assert "no cabe" in b.ask["wrong"] and not b.view["ready"]
    _press(widget, "asmdTry:3")
    assert b.ask["wrong"] == "" and "N = 0101" in b.view["end"]
    b.write("registros: A 4\nX / A ← A + 1\n → X")
    assert not b.view["rests"] and "se ha cortado" in b.view["end"]


def test_parts_and_control(screen):  # noqa: F811
    widget, b = _open(screen)
    b.section("parts")
    QTest.qWait(80)
    assert any(x["text"] == "multiplexor de 2: 4; N - 1" for x in b.view["parts"]) and "basta con uno" in b.view["units"][0]
    b.section("control")
    QTest.qWait(80)
    assert len(b.charts) == 3 and "c2: {C, A} ← A + M" in b.view["legend"]
    _press(widget, "asmdToStates")
    states = widget.rootContext().contextProperty("logicstates")
    _wait(states)
    assert _all(widget, "logicStates") and states.ask["states"] == ["Reposo", "Suma", "Mueve"] and states.ask["way"] == "asm"


def test_microprogram(screen):  # noqa: F811
    widget, b = _open(screen)
    b.feed("b", "2")
    b.section("micro")
    QTest.qWait(80)
    assert b.micro["same"] and len(b.micro["rows"]) == 5 and b.micro["size"].startswith("5 palabras de 12 bits")
    end = b.view["end"].split(":")[1]
    _press(widget, "asmdToMicro")
    assert b.view["end"].split(":")[1] == end and b.view["rows"][0][1] == "d0"
    b.write("registros: A 32\nX\n A = 5 → X\n A ≠ 5 → X")
    assert "No se ha podido comprobar" in b.micro["wrong"] and not b.micro["ready"]


@pytest.mark.parametrize("kind", ["edge", "trace", "cycles", "rom"])
def test_practising(screen, kind):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, f"asmdTask:{kind}")
    b.answer(str(b._task.traps[0][0]))
    assert b.hand["said"] == b._task.traps[0][1]
    b.answer(str(b._task.answer))
    assert b.hand["good"]
    _press(widget, "asmdReveal")
    assert b.hand["steps"]
    if kind == "rom":
        assert not b.hand["opens"]
        return
    _press(widget, "asmdStudy")
    assert b.view["ready"] and b.ask["example"] == -1


def test_it_is_kept(screen):  # noqa: F811
    _widget, b = _open(screen)
    b.example(2)
    b.feed("a", "21")
    b.section("parts")
    again = type(b)(b.nav, b.states, b.registers)
    assert again.ask["example"] == 2 and again.ask["section"] == "parts" and "X = 3" in again.view["end"]


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 3400, mode=mode)
    for i, section in ((0, "waves"), (1, "parts"), (5, "control"), (0, "micro")):
        b.example(i)
        b.section(section)
        b.practise("trace")
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "asmdCycles") for box in _all(widget, n) for i in _items(box)] if w < 800 else [i.property("text") for box in _all(widget, "asmdCycles") for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
