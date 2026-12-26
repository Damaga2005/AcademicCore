# SPDX-License-Identifier: MIT
"""UI-10: las pantallas hechas de estudios: «Comunicaciones» y «Procesar muestras»."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_comms import CommsBridge  # noqa: E402
from academic_core.ui.qml_samples import SamplesBridge  # noqa: E402

PANELS = {"comms": CommsBridge, "samples": SamplesBridge}
EVERY = [(p, t.id, e[0]) for p, b in PANELS.items() for t in b.TOOLS for e in t.study.EXAMPLES]


def _bridge(panel="comms"):
    b = PANELS[panel](qml_nav.Nav(core=None))
    b.start()
    _wait(b)
    return b


def _values(b):
    return {f["key"]: f["value"] for f in b.view["fields"]}


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, panel="comms", **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/" + panel)
        QTest.qWait(50)
        comms = widget.rootContext().contextProperty(panel)
        _wait(comms)
        QTest.qWait(80)
        return widget, nav, comms
    return open_


@pytest.mark.parametrize("panel, mode, name", EVERY)
def test_every_example_and_every_plot(qapp, panel, mode, name):
    b = _bridge(panel)
    b.choose(mode)
    b.example(name)
    _wait(b)
    v = b.view
    assert v["mode"] == mode and v["example"] == name and v["error"] == "" and v["ready"] and v["passed"] == len(v["checks"]) > 0
    for one in v["views"]:
        b.show(one["id"])
        axes, curves, _marks = b.plot
        assert axes.x_min < axes.x_max and axes.y_min < axes.y_max and curves
        if one["text"] != "Constelación":                                    # ahí algún punto con mucho ruido puede quedar fuera
            assert all(axes.y_min <= y <= axes.y_max for c in curves for _x, y in c.puntos), one["text"]


def test_a_row_chooses(qapp):
    b = _bridge()
    b.pickRow(5)
    _wait(b)
    assert _values(b)["mod"] == "qam64" and b.view["now"] == 5
    b.pickRow(99)
    b.pickRow(-1)
    b.choose("noise")
    _wait(b)
    b.pickRow(0)
    assert b.view["mode"] == "noise" and not b.view["choosable"]


def test_the_depth_means_something_else_in_fm(qapp):
    b = _bridge()
    b.choose("analog")
    b.put("kind", "fm")
    _wait(b)
    fields = {f["key"]: f for f in b.view["fields"]}
    assert fields["depth"]["label"] == "Desviación Δf (Hz)" and fields["depth"]["value"] == "5000" and b.view["error"] == ""
    b.put("kind", "pm")
    assert _values(b)["depth"] == "1"
    b.put("kind", "usb")
    _wait(b)
    assert _values(b)["depth"] == "0,5" and b.view["error"] == ""


def test_wrong_things_change_nothing(qapp):
    b = _bridge()
    before = b.view["fields"]
    b.choose("nada")
    b.put("nada", "3")
    b.put("mod", "nada")
    b.example("nada")
    b.show("9")
    b.show("x")
    assert b.view["fields"] == before and b.view["mode"] == "digital" and b.view["shown"] == "0"
    b.put("rb", "hola")
    _wait(b)
    assert "Rb" in b.view["error"] and not b.view["ready"] and b.plot is None and b.marks == {}


def test_what_was_written_is_kept(qapp):
    b = _bridge()
    b.choose("codes")
    b.put("bits", "1100")
    _wait(b)
    again = _bridge()
    assert again.view["mode"] == "codes" and _values(again)["bits"] == "1100"
    for broken in ("{", json.dumps({"mode": "codes"}), json.dumps({"mode": "x", "texts": {}})):
        state_store.shell_settings().setValue(CommsBridge.KEY, broken)
        assert _bridge().view["mode"] == "digital"


def test_the_screen(opened):
    widget, _nav, comms = opened()
    assert _named(widget, "commsPlot")[0] and _named(widget, "commsError") == []
    _page(widget).setProperty("contentY", 700)
    QTest.qWait(60)
    _click(widget, _named(widget, "commsTable:4")[0])
    _wait(comms)
    assert _values(comms)["mod"] == "qam16"


def test_a_combo_in_the_form_chooses(opened):
    widget, _nav, samples = opened(panel="samples")
    law, source = _named(widget, "samplesPick:law")[0], _named(widget, "samplesPick:source")[0]
    assert law.property("currentText") == "Uniforme, con nivel cero" and source.property("currentText") == "Tono"
    samples.put("source", "gauss")
    _wait(samples)
    QTest.qWait(50)
    assert _named(widget, "samplesPick:source")[0].property("currentText") == "Ruido gaussiano"
    assert any(f["label"] == "Desviación típica (V)" for f in samples.view["fields"])


@pytest.mark.parametrize("w", [640, 800, 1000, 1440])
@pytest.mark.parametrize("panel, mode", [(p, t.id) for p, b in PANELS.items() for t in b.TOOLS])
def test_it_fits(opened, w, panel, mode):
    widget, _nav, bridge = opened(w, 900, panel=panel, mode="dark")
    bridge.choose(mode)
    _wait(bridge)
    _named(widget, panel + "Checks")[0].setProperty("open", True)
    QTest.qWait(80)
    assert _overflowing(_page(widget)) == []


def test_apsk16_and_evm_mer_in_comms():
    from academic_core.application import digital_link_study as D
    res = D.study("apsk16", "45000000", "0,2", "10", "0,0001", "")
    assert res.error == ""
    assert any(t["name"] == "EVM / MER" and "MER" in t["note"] for t in res.kpi)
    assert any("EVM medido coincide" in c["text"] and c["ok"] for c in res.checks)
    assert any("16-APSK" in s["text"] for s in res.steps)
    assert any(r[0] == "16-APSK" for r in res.table)
    bad_res = D.study("no_existe", "45000000", "0,2", "10", "0,0001", "")
    assert "modulación" in bad_res.error.lower()
