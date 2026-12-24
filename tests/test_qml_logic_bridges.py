# SPDX-License-Identifier: MIT
"""«Dos cables que se tocan», en «Averías» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _wait  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _settle(*bridges):
    for _ in range(3):
        QTest.qWait(60)
        for b in bridges:
            _wait(b)


def _open(screen, w=1440, h=3400, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("table")
    context.contextProperty("logictable").go("faults")
    nav.go(ROUTE)
    faults, b = context.contextProperty("logicfaults"), context.contextProperty("logicbridges")
    _settle(faults)
    faults.example(3)
    _settle(faults, b)
    return widget, faults, b


def test_looking(screen):  # noqa: F811
    widget, faults, b = _open(screen)
    assert _all(widget, "logicBridges") and b.view["facts"][0]["value"] == "28"
    b.model("or")
    _settle(b)
    b.show("missed")
    assert [r[0] for r in b.view["rows"]] == ["X con N4", "Q1 con N4"] and "añadir 101" in b.view["said"]
    b.only("X")
    assert [r[0] for r in b.view["rows"]] == ["X con N4"] and "N4 pasa a 1" in b.view["why"]
    for part in ("seen", "hidden"):
        b.show(part)
        for net in ("", "Q0"):
            b.only(net)
            for i in range(len(b.view["rows"])):
                b.pick(i)
                assert b.view["why"] and b.view["row"] == i
    faults.write("F = A·")
    _settle(faults, b)
    assert not b.view["ready"]
    faults.example(0)
    _settle(faults, b)
    assert b.view["ready"] and b.view["only"] == "" and b.view["model"] == "or"


def test_what_was_measured(screen):  # noqa: F811
    _widget, faults, b = _open(screen)
    faults.example(0)
    _settle(faults, b)
    assert not b.fits["on"]
    faults.add("110")
    faults.read(0b110, "0")                                 # tenía que dar 1
    assert b.fits["on"] and "encajan: A con C" in b.fits["text"]
    faults.clean()
    assert not b.fits["on"]


def test_practising(screen):  # noqa: F811
    _widget, faults, b = _open(screen)
    faults.practise("short")
    t = faults._task
    faults.answer(t.study.circuit.bits(t.effect.seen.bit_length() - 1))
    assert faults.hand["good"] and faults.hand["canStudy"]
    faults.study()
    _settle(faults, b)
    assert b.view["ready"] and faults.view["lines"] == list(t.given)


@pytest.mark.parametrize("w", [390, 800, 1440])
def test_fits(screen, w):  # noqa: F811
    widget, _faults, b = _open(screen, w, 1400, mode="dark" if w == 800 else "light")
    for model in ("or", "strong"):
        b.model(model)
        _settle(b)
        for part in ("missed", "seen", "hidden"):
            b.show(part)
            QTest.qWait(80)
            slides = [i.property("text") for n in ("logicScreen", "logicPlace", "bridgeRows", "faultGroups", "faultTests", "probeCycles", "probeLines") for item in _all(widget, n) for i in _items(item)]
            assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
