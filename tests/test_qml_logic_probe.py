# SPDX-License-Identifier: MIT
"""Cadena de scan y autoprueba, en «Averías» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type, _wait  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _open(screen, w=1440, h=3400, example=3, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("table")
    context.contextProperty("logictable").go("faults")
    nav.go(ROUTE)
    faults, probe = context.contextProperty("logicfaults"), context.contextProperty("logicprobe")
    QTest.qWait(100)
    _wait(faults)
    faults.example(example)
    _settle(faults, probe)
    return widget, faults, probe


def _settle(faults, probe):
    for _ in range(3):
        QTest.qWait(60)
        _wait(faults)
        _wait(probe)


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def test_the_chain(screen):  # noqa: F811
    widget, faults, probe = _open(screen)
    c = probe.chain
    assert c["path"] == "SI → Q0 → Q1 → SO" and c["facts"][1] == {"name": "Ciclos", "value": "17", "note": "5·(2 + 1) + 2"} and len(c["rows"]) == 17
    assert faults.view["flips"] == ["Q0", "Q1"] and "Q0 = D(SI·SE + " in c["text"]
    _press(widget, "probeShow")
    context = widget.rootContext()
    draw, play = context.contextProperty("logicdraw"), context.contextProperty("logicplay")
    QTest.qWait(200)
    _wait(draw)
    assert play.view["on"] and play.view["title"] == "El ensayo por la cadena" and play.view["last"] == 33
    so = next(r for r in play.view["plot"]["rows"] if r["name"] == "SO")
    assert [r[2] for r in so["runs"]][::2] == [r[5] for r in c["rows"]]      # lo que dice la tabla es lo que hace el dibujo
    context.contextProperty("logic").go("table")
    faults.example(0)
    _settle(faults, probe)
    assert not probe.chain["on"]


def test_it_tests_itself(screen):  # noqa: F811
    widget, faults, probe = _open(screen, example=0)
    v = probe.view
    assert v["poly"] == "x³ + x + 1" and v["cycles"] == "7" and v["facts"][2]["note"] == "el máximo" and len(v["rows"]) == 7
    assert v["facts"][0]["value"] == f"{sum(int(r[5]) for r in v['rows'] if r[5] != '–')} de 18"
    _type(widget, "probePoly", "x^3 + x^2 + x + 1")
    _settle(faults, probe)
    assert probe.view["facts"][2]["note"] == "el máximo sería 7"
    _type(widget, "probePoly", "x^2 + x + 1")
    _settle(faults, probe)
    assert "al menos 3 bits" in probe.view["wrong"] and not probe.view["ready"]
    probe.put("poly", "")                                   # vacío: el de siempre
    probe.put("cycles", "1")
    probe.sign(4)
    _settle(faults, probe)
    assert probe.view["ready"] and probe.view["missed"].startswith("No llega a descubrir") and len(probe.view["facts"][1]["value"]) == 1
    faults.example(1)                                       # otras entradas: se empieza de nuevo si cambian; aquí son las mismas
    _settle(faults, probe)
    assert probe.view["cycles"] == "1"
    faults.example(3)
    _settle(faults, probe)
    assert probe.view["cycles"] == "7"


@pytest.mark.parametrize("kind", ["chain", "time", "lfsr", "sign"])
def test_practising(screen, kind):  # noqa: F811
    widget, faults, probe = _open(screen)
    _press(widget, f"faultTask:{kind}")
    assert not faults.hand["canStudy"] and faults.hand["text"]
    faults.answer(faults._task.slips[0][0])
    assert not faults.hand["good"] and faults.hand["said"] == faults._task.slips[0][1]
    faults.answer(faults._task.answer)
    _press(widget, "faultReveal")
    assert faults.hand["good"] and faults.hand["steps"]
    _settle(faults, probe)


@pytest.mark.parametrize("w, mode", [(390, "light"), (800, "dark"), (1440, "light")])
def test_fits(screen, w, mode):  # noqa: F811
    widget, faults, probe = _open(screen, w, 5200, mode=mode)
    for kind in ("chain", "time", "lfsr", "sign"):
        faults.practise(kind)
        faults.reveal()
        QTest.qWait(100)
        slides = [i.property("text") for n in ("logicScreen", "logicPlace", "faultGroups", "faultTests") for box in _all(widget, n) for i in _items(box)] if w < 800 else []
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == []
    _settle(faults, probe)
