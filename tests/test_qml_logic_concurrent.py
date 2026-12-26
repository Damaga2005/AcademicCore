# SPDX-License-Identifier: MIT
"""«Varias a la vez» dentro de «Estados» (UI-11)."""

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
    context.contextProperty("logicregisters").show("group")
    nav.go(ROUTE)
    QTest.qWait(150)
    return widget, context.contextProperty("logicgroup")


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_following_and_reaching(screen):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, "groupNext")
    assert b.view["title"] == "Ciclo 2 de 13" and b.view["said"] == "Emisor sigue en Pide; Receptor pasa de Libre a Toma."
    assert [x["good"] for x in b.report["facts"]] == [True]
    _press(widget, "groupTry:2")
    assert b.report["facts"][0]["text"] == "Se pueden quedar todas paradas para siempre: Uno en TieneA, Dos en TieneB."
    _press(widget, "groupWay:1")
    assert [i["value"] for i in b.ask["inputs"]] == ["1 0", "0 1"] and b.view["rows"][b.view["row"]][1:3] == ["TieneA", "PideB"]
    _type(widget, "groupInput:e1", "0")
    assert b.view["end"].endswith("se repite cada 4 ciclos.")
    _type(widget, "groupInput:e1", "2")
    assert "un 0 o un 1" in b.ask["wrong"] and not b.view["ready"] and b.report["ready"]
    b.write("máquina Uno\nA\n x = 1 → A")
    assert "falta a dónde va" in b.ask["wrong"] and not b.report["ready"]


def test_as_one_machine(screen):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, "groupToStates")
    states = widget.rootContext().contextProperty("logicstates")
    _wait(states)
    assert _all(widget, "logicStates") and states.ask["states"][0] == "Espera.Libre" and len(states.ask["states"]) == 6


@pytest.mark.parametrize("kind", ["follow", "count", "stop"])
def test_practising(screen, kind):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, f"groupTask:{kind}")
    b.answer(b._task.traps[0][0])
    assert b.hand["said"] == b._task.traps[0][1]
    b.answer(b._task.answer)
    assert b.hand["good"]
    _press(widget, "groupReveal")
    assert b.hand["steps"]
    _press(widget, "groupStudy")
    assert b.view["ready"] and b.ask["example"] == -1


def test_it_is_kept(screen):  # noqa: F811
    _widget, b = _open(screen)
    b.example(2)
    b.feed("e1", "0 1")
    again = type(b)(b.nav, b.states, b.registers)
    assert again.ask["example"] == 2 and again.ask["inputs"][0]["value"] == "0 1"


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 3400, mode=mode)
    for i in range(4):
        b.example(i)
        b.practise("follow")
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "groupCycles") for box in _all(widget, n) for i in _items(box)] if w < 800 else [i.property("text") for box in _all(widget, "groupCycles") for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
