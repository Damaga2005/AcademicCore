# SPDX-License-Identifier: MIT
"""El procesador educativo dentro de «Estados» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _open(screen, w=1440, h=2800, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("states")
    context.contextProperty("logicregisters").show("cpu")
    nav.go(ROUTE)
    QTest.qWait(150)
    return widget, context.contextProperty("logiccpu")


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_stepping(screen):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, "cpuNext")
    assert b.view["title"] == "Paso 2 de 35" and b.view["code"] == "LDI R1, 16" and b.view["regs"][1] == {"name": "R1", "value": "16", "new": True}
    b.visit(4)
    assert b.view["at"] == 4
    b.visit(4)
    assert b.view["at"] == 10 and b.view["said"] == "R0 = 12 + 7 = 19."
    _press(widget, "cpuLast")
    QTest.qWait(80)
    past = _all(widget, "cpuPast")[0]                       # la lista sigue al paso
    assert past.property("contentY") > past.property("contentHeight") - past.property("height") - 2
    assert b.view["end"] == "Se para en el paso 35, con R0 = 55, R1 = 21, R2 = 0, R3 = 1."
    assert [c["value"] for c in b.view["cells"] if c["name"] == "M[32]"] == ["55"]
    b.base("hex")
    assert "R0 = 0037" in b.view["end"]
    b.write("x: JMP x")
    assert "No se para" in b.view["end"] and not b.view["good"] and len(b.view["steps"]) == 200
    b.write("MUL R0, R1")
    assert "no existe" in b.ask["wrong"] and not b.view["ready"]


@pytest.mark.parametrize("kind", ["follow", "encode", "decode"])
def test_practising(screen, kind):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, f"cpuTask:{kind}")
    b.answer(b._task.answer)
    assert b.hand["good"]
    _press(widget, "cpuReveal")
    assert b.hand["steps"] and b.hand["opens"] == (kind == "follow")


def test_writing_one(screen):  # noqa: F811
    widget, b = _open(screen)
    _press(widget, "cpuTask:write")
    b.answer("LD R0, 16\nHALT")
    assert b.hand["said"] == "Con M[16] = 5, M[17] = 8 deja R0 = 5 y tenía que ser 13."
    QTest.qWait(80)
    area = _all(widget, "cpuWhole")[0]
    area.setProperty("value", "LD R0, 16\nLD R1, 17\nADD R0, R1\nHALT")
    QTest.qWait(80)
    _press(widget, "cpuJudge")
    assert b.hand["good"] and "32 casos" in b.hand["said"]
    _press(widget, "cpuStudy")
    assert "R0 = 13" in b.view["end"]


def test_it_is_kept(screen):  # noqa: F811
    _widget, b = _open(screen)
    b.example(3)
    b.base("bin")
    again = type(b)(b.nav)
    assert again.ask["example"] == 3 and again.ask["base"] == "bin"


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
def test_fits(screen, w, mode):  # noqa: F811
    widget, b = _open(screen, w, 3800, mode=mode)
    for i, base, kind in ((0, "bin", "encode"), (4, "dec", "decode"), (3, "hex", "write")):
        b.example(i)
        b.base(base)
        b.practise(kind)
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "cpuProgram", "cpuSteps", "cpuIsa") for box in _all(widget, n) for i in _items(box)] if w < 800 else [i.property("text") for n in ("cpuProgram", "cpuSteps", "cpuIsa") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
