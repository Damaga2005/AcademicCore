# SPDX-License-Identifier: MIT
"""Contadores de rizado dentro de «Asíncronos» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type, _wait  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application.logic_drawing import from_text  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _open(screen, w=1440, h=2000, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("async")
    nav.go(ROUTE)
    _wait(context.contextProperty("logicasync"))
    b = context.contextProperty("logicripple")
    b.show(True)
    _wait(b)
    QTest.qWait(80)
    return widget, b


def _facts(b) -> dict:
    return {f["name"]: f["value"] for f in b.view["facts"]}


def _press(widget, b, name):
    _click(widget, _all(widget, name)[0])
    _wait(b)
    QTest.qWait(60)


def test_asking_for_a_counter(screen):  # noqa: F811
    widget, b = _open(screen)
    assert _facts(b) == {"Cuenta": "8 valores", "En quedarse quieto": "30 ns", "Frecuencia máxima": "33,3333 MHz", "Reloj": "10 MHz"}
    _press(widget, b, "rippleMore")
    _type(widget, "rippleCount", "10")
    _wait(b)
    assert b.ask["bits"] == 4 and _facts(b)["Cuenta"] == "10 valores" and "clr=" in b.ask["text"] and _facts(b)["Borrado más corto"] == "10 ns"
    assert [r[1] for r in b.view["splits"]] == ["÷ 2", "÷ 10", "÷ 10", "÷ 10"]
    _type(widget, "rippleCount", "40")
    assert "entre 2 y 16" in b.ask["wrong"] and b.ask["count"] == "10"
    _type(widget, "rippleTime:period", "25")
    _wait(b)
    assert b.view["slow"] and "no da tiempo" in b.view["late"] and b.ask["wrong"] == ""
    _type(widget, "rippleTime:narrow", "20")
    _wait(b)
    assert b.view["risky"] and "Después de 9 (1001)" in b.view["risk"]


def test_looking_closely(screen):  # noqa: F811
    widget, b = _open(screen)
    whole = b.waves["end"]
    _press(widget, b, "rippleSteps:3")
    assert b.view["step"] == 3 and b.view["near"].startswith("De 3 (011) a 4 (100): 2 (010) durante 10 ns, 0 (000)") and b.waves["end"] < whole
    _press(widget, b, "rippleNext")
    assert b.view["step"] == 4 and "directo" in b.view["near"]
    _press(widget, b, "rippleAll")
    assert b.view["step"] == -1 and b.waves["end"] == whole
    _type(widget, "rippleDecode", "4")
    assert [g[0] for g in b.view["glitches"]] == ["5 → 6", "7 → 0"]
    _type(widget, "rippleDecode", "7")
    assert b.view["glitches"] == [] and "no aparece nunca" in b.view["clean"]
    _type(widget, "rippleDecode", "9")
    assert "entre 0 y 7" in b.view["decodeWrong"]
    _type(widget, "ripplePulses", "100")
    assert b.view["after"] == "4 (100)"


def test_written_by_hand_and_kept(screen):  # noqa: F811
    _widget, b = _open(screen)
    b.write("A = JK(C', C', ↓CLK)\nB = JK(1, 1, ↓A)\nC = JK(A·B, B', ↓CLK)")
    _wait(b)
    assert not b.ask["plan"] and _facts(b)["Cuenta"] == "5 valores" and b.view["lost"] and "6 (110), 7 (111)" in b.view["start"]
    b.write("A = JK(1, 1")
    _wait(b)
    assert b.ask["wrong"] and b.view == {"ready": False} and b.waves == {}
    b.write("A = T(1, ↓CLK)")
    b.time("rise", "4")
    _wait(b)
    again = type(b)(b.nav, b.place, b.draw)
    assert again.on and again.ask["text"] == "A = T(1, ↓CLK)" and again.ask["fields"][1]["value"] == "4"


def test_from_the_drawing_and_back(screen):  # noqa: F811
    widget, b = _open(screen)
    context = widget.rootContext()
    draw, place = context.contextProperty("logicdraw"), context.contextProperty("logic")
    b.show(False)
    draw.take(from_text("X = T(1, ↓CLK)\nY = T(1, ↓X)"))
    place.go("draw")
    QTest.qWait(100)
    _wait(draw)
    QTest.qWait(100)
    _press(widget, b, "drawToRipple")
    assert place.place == "async" and b.on and _facts(b)["Cuenta"] == "4 valores"
    _press(widget, b, "rippleToDraw")
    assert place.place == "draw"


@pytest.mark.parametrize("kind", ["way", "path", "speed", "clear", "split"])
def test_practising(screen, kind):  # noqa: F811
    widget, b = _open(screen, h=2400)
    _press(widget, b, f"rippleTask:{kind}")
    b.answer("??")
    assert b.hand["said"] and not b.hand["good"]
    _press(widget, b, "rippleReveal")
    b.answer(b._task.answer)
    assert b.hand["good"] and b.hand["solution"]
    _press(widget, b, "rippleStudy")
    assert b.view["ready"] and b.ask["text"] == b.hand["given"]


@pytest.mark.parametrize("w", [390, 800, 1440])
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 1400, mode=mode)
    b.want("bits", 4)
    _wait(b)
    b.want("count", "10")
    _wait(b)
    b.time("narrow", "20")
    b.practise("speed")
    b.decode("4")
    _wait(b)
    QTest.qWait(150)
    slides = [i.property("text") for n in ("logicScreen", "rippleSteps", "rippleSplits", "rippleGlitches") for item in _all(widget, n) for i in _items(item)]     # las tablas se deslizan
    assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []


def test_the_two_kinds(screen):  # noqa: F811
    widget, b = _open(screen, 800, 1200)
    assert _all(widget, "logicRipple") and not _all(widget, "logicAsync")
    b.show(False)
    QTest.qWait(80)
    assert _all(widget, "logicAsync") and not _all(widget, "logicRipple")
