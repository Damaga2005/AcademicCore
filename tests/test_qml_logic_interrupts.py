# SPDX-License-Identifier: MIT
"""«Interrupciones» en pantalla: escribirlas, recorrer lo que pasa, el peor caso, guardar y practicar."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402
from academic_core.ui.qml_logic_interrupts import LogicInterruptsBridge  # noqa: E402


@pytest.fixture
def irq(screen):  # noqa: F811
    def make(w=1440, h=2400, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("states")
        context.contextProperty("logicregisters").show("irq")
        nav.go(ROUTE)
        QTest.qWait(150)
        return widget, context.contextProperty("logicirq")
    return make


@pytest.fixture
def alone(tmp_path, monkeypatch):
    from academic_core.ui import state_store
    store = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(state_store, "shell_settings", lambda: store)
    return lambda: LogicInterruptsBridge(None)


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_what_happens(irq):
    widget, b = irq()
    seen = []
    for _ in range(b.view["count"]):
        seen.append(_all(widget, "irqSaid")[0].property("text"))
        _press(widget, "irqNext")
    assert seen == ["En 10. Pide impresora.", "En 10. Entra impresora.", "En 15. Pide comunicación.", "En 15. Entra comunicación, que manda más, y corta a impresora.", "En 20. Pide disco. Espera: comunicación manda más.",
                    "En 25. Acaba comunicación. Sigue impresora.", "En 25. Entra disco, que manda más, y corta a impresora.", "En 35. Acaba disco. Sigue impresora.", "En 40. Acaba impresora."]
    assert b.view["rows"] == [["impresora", "1", "0", "30", "0"], ["comunicación", "1", "0", "10", "0"], ["disco", "1", "5", "15", "0"]]
    _press(widget, "irqNested")
    assert not b.ask["nested"] and b.view["rows"][1] == ["comunicación", "1", "5", "15", "0"]
    b.look(2)
    assert b.view["said"] == "En 15. Pide comunicación. Espera: la que se atiende no se corta."
    _press(widget, "irq:on:0")
    assert b.view["rows"][0][1] == "0" and not b.ask["rows"][0]["on"]


def test_the_worst_case(irq):
    widget, b = irq()
    assert "periodos" in _all(widget, "irqWorstWrong")[0].property("text")
    _press(widget, "irqTry:1")
    _press(widget, "irqWorst:2")
    assert [r[:4] for r in b.worst["rows"]] == [["muestreo", "3", "7", "sí"], ["control", "6", "12", "sí"], ["pantalla", "20", "20", "sí"]]
    assert _all(widget, "irqStep")[-1].property("text") == "R = 5 + ⌈20/7⌉·3 + ⌈20/12⌉·3 = 20" and b.worst["rows"][0][4] == "> 7"
    _type(widget, "irq:lasts:2", "6")
    QTest.qWait(80)
    assert b.worst["rows"][2][1] == "> 20" and b.worst["rows"][2][3] == "no"
    _type(widget, "irq:limit:2", "3")
    _press(widget, "irqByLimit")
    assert [r["prio"] for r in b.ask["rows"]] == ["1", "2", "0"]


def test_editing(irq):
    widget, b = irq()
    _press(widget, "irqMore")
    assert len(b.ask["rows"]) == 4 and b.ask["rows"][3]["name"] == "nueva"
    _type(widget, "irq:prio:3", "x")
    QTest.qWait(80)
    assert "número entero" in _all(widget, "irqWrong")[0].property("text") and b.ask["rows"][3]["prio"] == "x"
    _type(widget, "irq:prio:3", "0")
    _type(widget, "irq:comes:3", "1; 2; 3")
    QTest.qWait(80)
    assert b.ask["wrong"] == "" and b.view["facts"][1]["value"] == "1"
    _press(widget, "irqLess:3")
    assert len(b.ask["rows"]) == 3


def test_wrong_things_never_break(alone):
    b = alone()
    for what, text in (("name", ""), ("name", "disco"), ("lasts", "0"), ("lasts", "x"), ("comes", ""), ("comes", "cada"), ("comes", "cada 0,001"), ("prio", "-1"), ("prio", "500")):
        b.example(0)
        b.write(0, what, text)
        _ = b.view, b.worst, b.hand
        assert b.ask["wrong"] and not b.view["ready"], (what, text)
        b.look(1)
        b.pick(1)
    b.example(1)
    for what in ("enter", "leave", "until"):
        b.put(what, "x")
        assert b.ask["wrong"]
        b.example(1)
    b.write(0, "limit", "x")
    assert "Plazo" in b.worst["wrong"] and b.view["ready"]
    for i in range(3):
        b.allow(i, False)
    assert b.view["said"] == "No llega ninguna." and b.worst["rows"] == []


def test_it_is_remembered(alone):
    b = alone()
    b.example(2)
    b.write(0, "limit", "8")
    b.put("enter", "2")
    c = alone()
    assert c.ask == b.ask and c.view == b.view
    from academic_core.ui import state_store
    for bad in ("{", "[]", '{"sources": []}', '{"sources": [1]}'):
        state_store.shell_settings().setValue("digital/interrupts", bad)
        assert alone().view["ready"]


def test_practice(irq):
    widget, b = irq(h=2800)
    for kind in ("end", "wait", "worst", "load"):
        _press(widget, f"irqTask:{kind}")
        _type(widget, "irqMine", b._task.slips[0][0])
        assert _all(widget, "irqVerdict")[0].property("text") == b._task.slips[0][1]
        _type(widget, "irqMine", b._task.answer)
        assert b.hand["good"]
    _press(widget, "irqReveal")
    assert len(_all(widget, "irqSolution")) == len(b._task.steps)
    _press(widget, "irqOpen")
    assert [r["name"] for r in b.ask["rows"]] == ["A", "B", "C"]


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(irq, w, mode):
    widget, b = irq(w, 4200, mode=mode)
    for example, kind in ((0, "end"), (1, "worst"), (2, "load")):
        b.example(example)
        b.practise(kind)
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "irqTable", "irqWorst") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == [], example
