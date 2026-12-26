# SPDX-License-Identifier: MIT
"""«Memorias → Tiempos» en pantalla: los datos, las esperas, el cronograma, guardar y practicar."""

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
from academic_core.ui.qml_logic_memory_timing import LogicMemoryTimeBridge  # noqa: E402


@pytest.fixture
def times(screen):  # noqa: F811
    def make(w=1440, h=2600, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("states")
        context.contextProperty("logicregisters").show("memory")
        context.contextProperty("logicmemory").go("time")
        nav.go(ROUTE)
        QTest.qWait(200)
        return widget, context.contextProperty("logicmemtime")
    return make


@pytest.fixture
def alone(tmp_path, monkeypatch):
    from academic_core.ui import state_store
    store = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(state_store, "shell_settings", lambda: store)
    return lambda: LogicMemoryTimeBridge(None)


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_from_the_data_sheets(times):
    widget, b = times()
    assert b.view["kpis"][0]["value"] == "1" and b.view["good"] and b.view["rows"][0]["has"] == "660"
    b.waits(0)
    QTest.qWait(60)
    assert _all(widget, "memtimeSaid")[0].property("text") == "No cumple: en «Del CS al dato» faltan 2 ns."
    _type(widget, "memtime:dec", "")
    assert b.view["good"] and b.view["kpis"][0]["value"] == "0"
    _type(widget, "memtimeDelay:addr", "10-180")
    assert "faltan 60 ns" in b.view["said"]
    _type(widget, "memtimeCycle:rd", "4")
    assert _all(widget, "memtimeWrong")[0].property("visible") and not b.view["ready"]
    _press(widget, "memtimeTry:1")
    b.writing(True)
    b.put("memory", "dh", "200", 0)
    assert "Esperar no lo arregla" in b.view["said"] and b.view["kpis"][2]["value"] == "—"


def test_the_picture_agrees_with_the_margins(times):
    """El margen que se dice es el hueco que se ve entre el dato y la línea."""
    _widget, b = times()
    for i, waits in ((0, 0), (0, 1), (1, 0), (2, 2)):
        b.example(i)
        b.waits(waits)
        w = b.waves
        data = next(r for r in w["rows"] if r["name"] == "Dato")
        ready = next((r[0] for r in data["runs"] if r[2] == "dato"), None)
        worst = min(float(r["margin"].replace(",", ".").replace("−", "-")) for r in b.view["rows"] if r["name"].endswith("al dato"))
        assert ready is not None and w["lates"][0] - ready == pytest.approx(worst, abs=0.01)
        assert [t for _x, t in w["ticks"]].count("Tw") == waits
    b.example(2)
    b.waits(1)                                              # RD sube antes de que la memoria conteste: no hay dato
    assert {r[2] for r in b.waves["rows"][-1]["runs"]} == {"?"}
    for i in range(3):
        for writing in (False, True):
            b.example(i)
            b.writing(writing)
            for r in (b.waves or {"rows": []})["rows"]:
                assert all(x[1] > x[0] for x in r["runs"]) and all(p[1] == pytest.approx(q[0]) for p, q in zip(r["runs"], r["runs"][1:], strict=False))


def test_only_its_part_is_shown(times):
    widget, _b = times()
    memory = widget.rootContext().contextProperty("logicmemory")
    assert _all(widget, "logicMemoryTime") and not [x for x in _all(widget, "memRows") if x.isVisible()]
    memory.more()
    memory.less(0)
    memory.example(0)                                       # nada que ver con esta parte
    memory.go("bus")
    QTest.qWait(100)
    assert not _all(widget, "logicMemoryTime") and len(memory.ask["bus"]["blocks"]) >= 1


@pytest.mark.parametrize("kind", ["room", "waits", "strobe", "clock"])
def test_practising(times, kind):
    widget, b = times()
    _press(widget, f"memtimeTask:{kind}")
    slip, why = b._task.slips[0]
    _type(widget, "memtimeMine", slip)
    assert b.hand["said"] == why and not b.hand["good"]
    b.answer(b._task.answer)
    assert b.hand["good"]
    _press(widget, "memtimeReveal")
    assert _all(widget, "memtimeSolution")
    _press(widget, "memtimeOpen")
    assert b.view["ready"] and b.view["rows"]
    given = b.hand["given"]
    b.another()
    b.another()
    assert b.hand["given"] != given and not b.hand["shown"]


def test_it_is_kept(alone):
    from academic_core.ui import state_store
    b = alone()
    b.example(1)
    b.writing(True)
    b.put("signals", "wr", "2,5", 0)
    b.put("nada", "wr", "2,5", 0)
    assert alone().ask == b.ask and b.ask["signals"][1]["cycle"] == "2,5"
    for bad in ("", "[]", "{", '{"link": 3, "write": true}', '{"link": {"clock": "5", "cycles": "4", "signals": {"rd": 1}, "cpu": {}, "memory": {}, "glue": {}}, "write": false}'):
        state_store.shell_settings().setValue("digital/memory-time", bad)
        assert alone().ask["example"] == 0


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
def test_fits(times, w, mode):
    widget, b = times(w, 4600, mode=mode)
    b.practise("room")
    b.reveal()
    for i, writing in ((1, True), (2, False)):
        b.example(i)
        b.writing(writing)
        b.waits(0)
        QTest.qWait(150)
        slides = [i.property("text") for n in ("logicScreen", "memtimeRows", "memtimePlan") for box in _all(widget, n) for i in _items(box)] if w < 800 else []
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
