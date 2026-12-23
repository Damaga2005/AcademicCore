# SPDX-License-Identifier: MIT
"""«Consumo» en pantalla: los bloques, la tarea con plazo, el reloj parado, guardar y practicar."""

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
from academic_core.ui.qml_logic_power import LogicPowerBridge  # noqa: E402


@pytest.fixture
def power(screen):  # noqa: F811
    def make(w=1440, h=2400, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("times")
        context.contextProperty("logicpower").show(True)
        nav.go(ROUTE)
        QTest.qWait(150)
        return widget, context.contextProperty("logicpower")
    return make


@pytest.fixture
def alone(tmp_path, monkeypatch):
    from academic_core.ui import state_store
    store = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(state_store, "shell_settings", lambda: store)
    return lambda: LogicPowerBridge(None)


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_where_it_goes(power):
    widget, b = power()
    assert b.view["kpis"][0]["value"] == "91,75 mW" and "49,6 %" in b.view["kpis"][1]["note"]
    assert _all(widget, "powerStep")[0].property("text") == "núcleo: α·C·V²·f = 0,1 · 400 pF · (1 V)² · 800 MHz · 60 % = 19,2 mW"
    b.write(0, "idle", "run")
    b.write(1, "idle", "run")
    QTest.qWait(80)
    assert len(b.view["kpis"]) == 1 and b.view["kpis"][0]["value"] == "181,9 mW"
    _type(widget, "power:volts", "0,5")
    assert b.view["rows"][0][1] == "8 mW"
    _press(widget, "powerMore")
    assert len(b.ask["rows"]) == 4
    _press(widget, "powerLess:3")
    _type(widget, "power:size:0", "algo")
    assert "Capacidad de núcleo" in _all(widget, "powerWrong")[0].property("text") and not b.view["ready"]
    _press(widget, "powerTry:1")
    assert b.view["kpis"][0]["value"] == "6,12 W" and b.ask["sized"]


def test_the_task(power):
    widget, b = power()
    assert b.job["rows"][b.job["row"]] == ["Despacio, con menos tensión", "500 MHz", "792,7 mV", "148,9 µJ"]
    _press(widget, "powerTry:2")
    assert b.job["row"] == 5 and b.figure[3][0].etiqueta == "la que menos gasta"
    assert float(b.figure[0].x_min) == 250e6 and len(b.figure[1][0].puntos) == 121
    _type(widget, "power:limit", "1 us")
    assert "no da tiempo" in _all(widget, "powerJobWrong")[0].property("text") and b.figure is None and b.view["ready"]
    _type(widget, "power:limit", "1 ms")                    # con el plazo justo no hay nada que elegir
    assert b.job["ready"] and b.figure is None


def test_stopping_the_clock(power):
    widget, b = power()
    assert _all(widget, "powerClockSaid")[0].property("text") == "Hay 3 flancos fuera de sitio, en 5, 47, 66. Puede salir un pulso cortado, o uno de más."
    _press(widget, "powerGate:latch")
    assert b.clock["good"] and len(b.clock["plot"]["rows"]) == 4
    _press(widget, "powerGate:or")
    assert b.clock["plot"]["lates"] == [93.0]
    _type(widget, "power:changes", "9; 3")
    assert "en orden" in _all(widget, "powerClockWrong")[0].property("text")


def test_wrong_things_and_memory(alone):
    b = alone()
    for what, text in (("name", ""), ("name", "memoria"), ("size", ""), ("act", "3"), ("clock", "x"), ("leak", "x"), ("busy", "200")):
        b.example(0)
        b.write(0, what, text)
        assert b.ask["wrong"] and not b.view["ready"] and not b.job["ready"] and b.figure is None, (what, text)
    b.example(0)
    for what in ("cycles", "limit", "vt"):
        b.put(what, "x")
        assert b.view["ready"] and b.job["wrong"] and b.figure is None
        b.example(0)
    for k in ("size", "clock", "leak"):
        for i in range(3):
            b.write(i, k, "0")
    assert b.view["ready"] and b.figure is None             # no gasta nada: ni divide entre 0 ni dibuja
    b.example(2)
    b.write(0, "idle", "clock")
    b.enable("period", "30")
    b.show(True)
    c = alone()
    assert c.on and c.ask == b.ask and c.clock == b.clock
    from academic_core.ui import state_store
    for bad in ("{", "[]", '{"chip": {"blocks": []}}', '{"chip": {"blocks": [1]}}'):
        state_store.shell_settings().setValue("digital/power", bad)
        assert alone().view["ready"]


def test_practice(power):
    widget, b = power(h=2800)
    for kind in ("switch", "gate", "scale", "energy"):
        _press(widget, f"powerTask:{kind}")
        _type(widget, "powerMine", b._task.slips[0][0])
        assert _all(widget, "powerVerdict")[0].property("text") == b._task.slips[0][1]
        _type(widget, "powerMine", b._task.answer)
        assert b.hand["good"]
    _press(widget, "powerReveal")
    assert len(_all(widget, "powerSolution")) == len(b._task.steps)
    _press(widget, "powerOpen")
    assert b.ask["rows"][0]["name"] == "circuito" and b.job["ready"]


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(power, w, mode):
    widget, b = power(w, 5200, mode=mode)
    for example, kind in ((0, "switch"), (1, "gate"), (2, "energy")):
        b.example(example)
        b.practise(kind)
        b.reveal()
        QTest.qWait(150)
        slides = [i.property("text") for n in ("logicScreen", "powerTable", "powerWays") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == [], example
