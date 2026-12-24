# SPDX-License-Identifier: MIT
"""«Latches y varios relojes» dentro de «Tiempos» (UI-11)."""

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


def _open(screen, w=1440, h=2400, on=True, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("times")
    b = context.contextProperty("logicphases")
    b.show(on)
    nav.go(ROUTE)
    _wait(b if on else context.contextProperty("logictimes"))
    QTest.qWait(80)
    return widget, b


def _facts(b) -> dict:
    return {f["name"]: f["value"] for f in b.view["facts"]}


def _press(widget, b, name):
    _click(widget, _all(widget, name)[0])
    _wait(b)
    QTest.qWait(60)


def test_switching_and_writing(screen):  # noqa: F811
    widget, b = _open(screen, on=False)
    kind = _all(widget, "paceKind")[0]
    assert not _all(widget, "logicPhases")
    kind.picked.emit(1)
    _wait(b)
    QTest.qWait(80)
    assert _all(widget, "logicPhases") and b.on
    assert _facts(b) == {"Periodo mínimo": "847,5 ps", "Periodo que se mira": "1000 ps", "Lo más justo de setup": "sobran 285 ps", "Lo más justo de hold": "sobran 105 ps"}
    assert b.view["loans"] == [["L1", "500", "650", "150", "475"], ["L2", "0", "−10", "nada", "475"]]
    _type(widget, "phase:logic:1:3", "500")
    _wait(b)
    assert b.view["loans"][1][3] == "190" and b.ask["example"] == -1
    for kind in ("Latch, pulso ↑", "Latch, pulso ↓", "Biestable ↑"):
        _press(widget, b, "phaseTurn:parts:1")
        assert b.ask["parts"][1][2] == kind
    assert [x[0] for x in b.view["loans"]] == ["L2"]
    _type(widget, "phase:clocks:0:0", "ck")
    _wait(b)
    assert [r[3] for r in b.ask["parts"]] == ["ck"] * 4 and b.ask["wrong"] == ""
    _type(widget, "phase:logic:0:1", "")
    _wait(b)
    assert "C1" in b.ask["wrong"] and not b.view["ready"]
    _type(widget, "phase:logic:0:1", "F")
    _wait(b)
    assert b.view["ready"] and b.ask["wrong"] == ""


def test_another_period_and_following(screen):  # noqa: F811
    widget, b = _open(screen)
    _type(widget, "phasePeriod", "800")
    _wait(b)
    assert not b.view["good"] and "No llega a tiempo" in b.view["said"] and b.view["margins"] == []
    _press(widget, b, "phaseTry:1")
    assert b.ask["period"] == "" and b.view["good"]
    _type(widget, "phasePeriod", "800")
    _wait(b)
    assert "tarda más" in b.view["said"] and b.view["trip"][-1][5].startswith("tarde por") and "no llega a" in b.view["end"]
    _press(widget, b, "phaseStart:L2")
    assert b.view["start"] == "L2" and b.waves["rows"]


def test_paths_and_margins(screen):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, b, "phaseTry:4")
    b.section("paths")
    _wait(b)
    assert b.view["rows"][0] == ["A → B", "C1", "85"] and b.view["windows"] == [] and "0 (flanco de A)" in b.view["steps"]
    b.pick(1)
    assert b.view["rows"][b.view["row"]][0] == "B → A" and [w[2] for w in b.view["windows"]] == ["605", "105"]
    hot = {n["name"] for n in b.picture["nodes"] if n["hot"]}
    assert hot == {"A", "B", "C2"}
    b.watch("hold")
    assert "hold" in b.view["steps"] and b.waves["rows"]
    b.section("speed")
    assert b.view["margins"] == [["C1", "85 ps"], ["C2", "105 ps"]]


def test_from_the_drawing(screen):  # noqa: F811
    widget, b = _open(screen)
    b.draw.board.design = from_text("Q0 = D(A·Q1', CLK)\nQ1 = D(Q0 + B, CLK)")
    _press(widget, b, "phaseFromDraw")
    _wait(b)
    assert b.ask["unit"] == "ns" and len(b.ask["parts"]) == 2 and b.view["good"] and b.view["risky"]


def test_text_adding_and_removing(screen):  # noqa: F811
    widget, b = _open(screen)
    b.asText(True)
    b.paste("reloj x periodo=10\nff A")
    assert b.ask["wrong"]
    b.paste("reloj c periodo=10 subida=0 bajada=5\nff A tcd=1 tpd=2 ts=1 th=0.5 reloj=c\nff B tcd=1 tpd=3 ts=1 th=0.5 reloj=c\nentradas: D\nD -> A\nA -> B")
    _wait(b)
    assert b.ask["own"][0]["name"] == "B" and b.view["good"]
    b.asText(False)
    b.alike("B")
    _wait(b)
    assert b.ask["own"] == []
    _press(widget, b, "phaseMore:ins")
    _press(widget, b, "phaseMore:outs")
    assert b.ask["ins"][0][:2] == ["E1", "c"] and "S1" in b.ask["wrong"]
    _type(widget, "phase:outs:0:1", "B")
    _wait(b)
    assert b.view["ready"] and any(r[0] == "B → S1" for r in b.view["rows"])
    _press(widget, b, "phaseLess:outs:0")
    _press(widget, b, "phaseLess:ins:0")
    assert b.view["ready"] and not b.ask["outs"]


def test_practising(screen):  # noqa: F811
    widget, b = _open(screen, h=3400)
    for kind in ("loan", "loop", "gap", "edges", "clocks"):
        b.practise(kind)
        assert b.hand["text"] and b.hand["given"]
    QTest.qWait(100)
    _type(widget, "phaseMine", "x")
    assert not b.hand["good"] and b.hand["said"]
    from academic_core.application.logic_phases import show
    _type(widget, "phaseMine", show(b._task.answer))
    assert b.hand["good"]
    QTest.qWait(100)
    _press(widget, b, "phaseReveal")
    assert b.hand["steps"]
    _press(widget, b, "phaseStudy")
    assert b.view["ready"] and b.ask["example"] == -1


def test_it_is_kept(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(2)
    b.section("paths")
    _wait(b)
    again = type(b)(b.nav, b.place, b.draw)
    assert again.on and again.ask["clocks"] == b.ask["clocks"] and again.ask["section"] == "paths"


@pytest.mark.parametrize("w", [390, 800, 1440])
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 1400, mode=mode)
    b.more("outs")
    b.cell("outs", 0, 1, "G")
    for section in ("loans", "paths", "speed"):
        b.section(section)
        b.practise("clocks")
        _wait(b)
        QTest.qWait(150)
        slides = [i.property("text") for n in ("logicScreen", "phaseRows", "phaseLoans", "phaseTrip", "phasePaths", "phaseWindows", "phaseMargins") for item in _all(widget, n) for i in _items(item)]     # las tablas se deslizan
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []


def test_pulse_latches(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(5)
    _wait(b)
    assert _facts(b)["Periodo mínimo"] == "480 ps"      # (480 + 400 + 2 · 40) / 2
    assert {r[0]: r[3] for r in b.view["loans"]} == {"A": "nada", "B": "30"}
    b.section("paths")
    b.watch("hold")
    assert "al menos 75 ps" in b.view["needs"]
    b.cell("logic", 0, 2, "50")
    _wait(b)
    assert not b.view["good"] and b.view["in_time"] and b.view["margins"]     # falla el hold, y lo que sobra de setup se sigue viendo
    b.period("60")
    _wait(b)
    assert "dura más" in b.ask["wrong"]
    b.period("")
    before = [r[2] for r in b.ask["parts"]]
    b.turn("parts", 0)
    _wait(b)
    assert before == ["Latch, pulso ↑"] * 2 and b.ask["parts"][0][2] == "Latch, pulso ↓"
