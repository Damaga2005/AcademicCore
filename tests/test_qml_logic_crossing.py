# SPDX-License-Identifier: MIT
"""«Entre dos relojes» en pantalla: escribir los relojes, las tres maneras, las ondas, varios bits, guardar y practicar."""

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
from academic_core.ui.qml_logic_crossing import LogicCrossingBridge  # noqa: E402


@pytest.fixture
def cross(screen):  # noqa: F811
    def make(w=1440, h=2000, on=True, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("times")
        context.contextProperty("logiccross").show(on)
        nav.go(ROUTE)
        QTest.qWait(150)
        return widget, context.contextProperty("logiccross")
    return make


@pytest.fixture
def alone(tmp_path, monkeypatch):
    from academic_core.ui import state_store
    store = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(state_store, "shell_settings", lambda: store)
    return lambda: LogicCrossingBridge(None)


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_three_kinds_of_clocks(cross):
    widget, b = cross(on=False)
    kind = _all(widget, "paceKind")[0]
    for i, name in ((2, "logicCrossing"), (1, "logicPhases"), (2, "logicCrossing"), (0, "logicTiming")):
        kind.picked.emit(i)
        QTest.qWait(120)
        shown = [n for n in ("logicTiming", "logicPhases", "logicCrossing") if _all(widget, n)]
        assert shown == [name], i
        assert kind.property("currentIndex") == i


def test_the_three_ways(cross):
    widget, b = cross()
    assert _all(widget, "crossSaid")[0].property("text") == "Se dan 3 avisos; 1 llega." and not b.view["good"]
    assert b.view["rows"] == [["Pulso", "3", "1", "–"], ["Cambio de nivel", "3", "3", "44"], ["Con respuesta", "1", "1", "44"]]
    _press(widget, "crossWay:toggle")
    assert b.view["good"] and b.view["said"] == "Se dan 3 avisos; 3 llegan."
    _press(widget, "crossWays:2")
    assert b.ask["way"] == "hand" and "2 no salen" in b.view["said"] and len(b.waves["rows"]) == 8
    _press(widget, "crossTry:0")
    for cycles, good in (("1, 2, 3, 7, 8, 9", "2"), ("1, 2, 6, 7", "2")):
        _type(widget, "cross:at", cycles)
        assert b.view["rows"][0][2].startswith(good), b.view["rows"]


def test_the_doubt(cross):
    widget, b = cross()
    _type(widget, "cross:at", "3")
    _type(widget, "cross:off", "5")
    assert b.view["said"] == "Se da 1 aviso; llegan de 0 a 1."
    rows = {r["name"]: r["runs"] for r in b.waves["rows"]}
    assert all(v == "0" for _a, _b, v in rows["B: aviso"]) and b.waves["lates"] == [30.0]
    _all(widget, "crossDoubt")[0].picked.emit(1)
    QTest.qWait(60)
    assert [r["runs"] for r in b.waves["rows"] if r["name"] == "B: aviso"][0][1] == [55.0, 80.0, "1"]


def test_sliding(cross):
    widget, b = cross()
    _press(widget, "crossTry:2")
    seen = set()
    for _ in range(b.view["pages"] + 1):
        w = b.waves
        assert w["start"] < w["end"] <= w["total"] and all(r["runs"] and r["runs"][0][0] <= w["start"] for r in w["rows"])
        seen.add(w["end"])
        _press(widget, "crossAfter")
    assert max(seen) == b.waves["total"] and not _all(widget, "crossAfter")[0].property("enabled")


def test_many_bits(cross):
    widget, b = cross()
    assert b.bits["rows"] == [["Binario", "0111", "1000", "4", "0, 1, 2, 3… (16)"], ["Gray", "0100", "1100", "1", "7, 8"]]
    _type(widget, "cross:to", "12")
    assert "varios bits" in b.bits["said"]
    _type(widget, "cross:to", "999")
    assert _all(widget, "crossBitsWrong")[0].property("text") == "Escribe dos números de 0 a 255."


def test_wrong_things_and_memory(alone):
    b = alone()
    for what, text in (("ta", "0"), ("tb", "x"), ("off", "99"), ("setup", "50"), ("hold", "-1"), ("at", ""), ("at", "999")):
        b.example(0)
        if (what, text) == ("at", "999"):
            b.put("ta", "2")
        b.put(what, text)
        assert b.ask["wrong"] and not b.view["ready"] and b.waves == {}, (what, text)
        b.slide(1)
    b.example(1)
    b.stages(3)
    b.show(True)
    b.number("to", "9")
    c = alone()
    assert c.on and c.ask == b.ask and c.bits == b.bits
    from academic_core.ui import state_store
    for bad in ("{", "[]", '{"link": 1}'):
        state_store.shell_settings().setValue("digital/crossing", bad)
        assert alone().view["ready"]


def test_practice(cross):
    widget, b = cross(h=2400)
    for kind in ("count", "when", "hold", "gray"):
        _press(widget, f"crossTask:{kind}")
        _type(widget, "crossMine", b._task.slips[0][0])
        assert _all(widget, "crossVerdict")[0].property("text") == b._task.slips[0][1]
        _type(widget, "crossMine", b._task.answer)
        assert b.hand["good"]
    assert not b.hand["opens"]
    _press(widget, "crossTask:when")
    _press(widget, "crossReveal")
    assert len(_all(widget, "crossSolution")) == 3
    _press(widget, "crossOpen")
    out = next(r["runs"] for r in b.waves["rows"] if r["name"] == f"B: biest. {b.ask['stages']}")
    assert out[1][0] == float(b._task.answer)                # lo que se dibuja es lo que se responde


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(cross, w, mode):
    widget, b = cross(w, 4200, mode=mode)
    for example, kind in ((0, "count"), (1, "when"), (2, "hold"), (3, "gray")):
        b.example(example)
        b.practise(kind)
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "crossWays", "crossBits") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == [], example
