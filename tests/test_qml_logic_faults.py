# SPDX-License-Identifier: MIT
"""«Averías», dentro de «Tabla de verdad → circuito» (UI-11)."""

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
    context.contextProperty("logic").go("table")
    context.contextProperty("logictable").go("faults")
    nav.go(ROUTE)
    b = context.contextProperty("logicfaults")
    QTest.qWait(100)
    _wait(b)
    QTest.qWait(100)
    return widget, b


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_looking(screen):  # noqa: F811
    widget, b = _open(screen)
    assert [f["value"] for f in b.view["facts"]] == ["18", "18", "4 de 8"]
    _press(widget, "faultTry:2")
    _wait(b)
    assert b.view["hidden"].startswith("No se notan con ninguna entrada: N3 a 0")
    b.pick(3)
    assert b.view["why"] == "Con 100: B pasa de 0 a 1, N1 pasa de 0 a 1, F pasa de 0 a 1. Se ve en F."
    b.write("F = A·(")
    _wait(b)
    assert b.ask["wrong"] and not b.view["ready"]


def test_finding_one(screen):  # noqa: F811
    widget, b = _open(screen)
    assert "Escribe lo que mides" in b.hunt["said"]
    _type(widget, "faultRead:110", "0")
    assert b.hunt["said"].startswith("Quedan") and b.hunt["left"]
    _press(widget, "faultHide")
    assert b.hunt["secret"] and b.hunt["rows"] == [] and b.hunt["next"]
    for _ in range(8):
        if not b.hunt["next"]:
            break
        _press(widget, "faultNext")
    assert b.hunt["said"] == "Queda una." and str(b._secret) in b.hunt["left"][0]
    _press(widget, "faultTell")
    assert b.hunt["answer"] == f"Era {b._secret}."
    _press(widget, "faultClean")
    assert not b.hunt["secret"] and len(b.hunt["rows"]) == 4


def test_from_the_drawing(screen):  # noqa: F811
    widget, b = _open(screen)
    context = widget.rootContext()
    draw = context.contextProperty("logicdraw")
    context.contextProperty("logic").go("draw")
    QTest.qWait(200)
    _wait(draw)
    draw.write("P = A·B\nQ = P + C'")
    _wait(draw)
    QTest.qWait(150)
    _press(widget, "drawToFaults")
    _wait(b)
    assert _all(widget, "logicFaults") and b.view["ready"] and "Q = P + " in b.view["lines"][-1]
    draw.write("Q = T(A, CLK)")
    _wait(draw)
    b.fromDrawing()
    assert b.ask["wrong"].startswith("El del logigrama no vale aquí.") and b.view["ready"]


@pytest.mark.parametrize("kind", ["test", "find", "hidden"])
def test_practising(screen, kind):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, f"faultTask:{kind}")
    t = b._task
    b.answer(t.study.circuit.bits(next(m for m in range(16) if t.study.group(t.fault).seen >> m & 1)) if kind == "test" else str(t.fault))
    assert b.hand["good"]
    _press(widget, "faultReveal")
    assert b.hand["steps"]
    _press(widget, "faultStudy")
    _wait(b)
    assert b.view["ready"] and b.ask["example"] == -1


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 3600, mode=mode)
    for i, kind in ((1, "find"), (2, "hidden"), (3, "test")):
        b.example(i)
        _wait(b)
        b.hide()
        b.add("101")
        b.practise(kind)
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "logicPlace", "faultGroups", "faultTests") for box in _all(widget, n) for i in _items(box)] if w < 800 else []
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
