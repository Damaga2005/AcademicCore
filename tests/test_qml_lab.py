# SPDX-License-Identifier: MIT
"""UI-12: puente y pantalla del «Laboratorio virtual»."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QFileDialog  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _box, _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import circuit_breadboard as B  # noqa: E402
from academic_core.application import circuit_examples as X  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_bench import BenchBridge  # noqa: E402
from academic_core.ui.qml_lab import LabBridge  # noqa: E402

ROUTE = "engineering/lab"


def _bridge(core, example="divisor"):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    bench = BenchBridge(nav)
    bench.example(example)
    lab = LabBridge(nav, bench)
    lab.start()
    _wait(bench, lab)
    return lab


@pytest.fixture
def lab(qapp, core):  # noqa: F811
    return _bridge(core)


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=1000, example="rc", **theme):
        widget, nav = screen("home", w, h, **theme)
        b, s = (widget.rootContext().contextProperty(n) for n in ("bench", "lab"))
        b.example(example)
        _wait(b)
        nav.go(ROUTE)
        QTest.qWait(50)
        _wait(b, s)
        return widget, nav, b, s
    return open_


def _set(lab, call, *args):
    getattr(lab, call)(*args)
    _wait(lab)


# -- puente ---------------------------------------------------------------------------------------------
def test_measures_the_real_board_and_shows_the_paper(lab):
    m = lab.meter
    assert m["red"] == "b" and m["expected"] == "4 V" and m["shown"] != "4,000 V" and m["off"]
    _set(lab, "setSetup", "exact", "1")
    _set(lab, "setSetup", "load", "")
    assert lab.meter["shown"] == "4 V" and lab.meter["off"] == "0 %" and lab.meter["bound"] == ""
    assert lab.board["supplies"][0]["text"] == "800 µA" and lab.scope["traces"]


def test_the_current_meter_goes_to_a_part_and_not_to_the_source(lab):
    _set(lab, "setMeter", "mode", "adc")
    assert lab.meter["part"] == "R1" and lab.meter["shown"].endswith("µA") and lab.drawing["items"]
    _set(lab, "setMeter", "mode", "ohm")
    assert lab.meter["part"] == "" and lab.meter["passive"] and lab.meter["parts"] == ["R1", "R2"]
    _set(lab, "setMeter", "loose", "R2")
    assert "suelta" in lab.meter["title"]
    _set(lab, "setMeter", "mode", "nada")
    assert lab.meter["mode"] == "ohm"


def test_swapping_the_tips_changes_the_sign(lab):
    before = lab.meter["value"]
    _set(lab, "swapTips")
    assert lab.meter["value"] == -before


def test_a_wrong_setting_is_explained_and_can_be_put_right(lab):
    _set(lab, "setSetup", "R", "200")
    assert "tolerancia" in lab.view["error"] and lab.view["nodes"]
    _set(lab, "setSetup", "R", "")
    assert lab.view["error"] == "" and lab.meter["shown"]
    _set(lab, "setSignal", "V1", "shape", "sine")
    _set(lab, "setSignal", "V1", "freq", "-3")
    assert lab.view["error"] and lab.view["signals"]


def test_the_register(lab):
    lab.record()
    _set(lab, "recordScope")
    assert [r["n"] for r in lab.notebook["rows"]] == [3, 2, 1]
    lab.setMine(1, "4,2")
    lab.setNote(1, "con el Fluke")
    assert lab.notebook["rows"][-1]["mineOff"] == "+5,00 %"
    lab.setMine(1, "mucho")
    assert lab.view["message"] and lab.notebook["rows"][-1]["mine"] == "4,2 V"
    _set(lab, "explain", 1)
    assert lab.notebook["why"]["rows"][0]["value"] == "4 V"
    _set(lab, "explain", 2)
    assert "multímetro" in lab.view["message"]
    _set(lab, "another")
    _set(lab, "repeat")
    top = lab.notebook["rows"][0]
    assert top["n"] == 4 and "CH2" in top["title"] and top["shown"] != lab.notebook["rows"][1]["shown"]
    lab.drop(2)
    lab.undrop()
    assert lab.notebook["count"] == 4
    lab.clear()
    assert lab.notebook["count"] == 0 and lab.notebook["undo"] == "el registro"
    lab.undrop()
    assert lab.notebook["count"] == 4


def test_the_fault_game_never_tells_before_time(lab):
    _set(lab, "hide")
    fault = lab._setup.fault
    assert fault and lab.view["game"]["hidden"] and lab.view["game"]["fault"] == "" and fault["ref"] not in lab.view["game"]["text"]
    other = next((s["ref"], k["id"]) for s in lab.view["suspects"] for k in s["kinds"] if (s["ref"], k["id"]) != (fault["ref"], fault["kind"]))
    _set(lab, "guess", *other)
    assert lab.view["game"]["tries"] == 1 and not lab.view["game"]["right"] and lab.view["game"]["hidden"]
    _set(lab, "guess", fault["ref"], fault["kind"])
    g = lab.view["game"]
    assert g["right"] and "2.º intento" in g["text"] and g["fault"]
    _set(lab, "repair")
    assert not lab.view["hasFault"]
    _set(lab, "hide")
    lab.tell()
    assert lab.view["game"]["text"].startswith("Era ") and not lab.view["game"]["right"]


def test_it_is_all_there_the_next_day(lab, core):  # noqa: F811
    _set(lab, "setMeter", "mode", "adc")
    _set(lab, "setKnob", "vdiv1", "50m")
    lab.record()
    again = _bridge(core)
    assert again.meter["mode"] == "adc" and again.scope["used"]["vdiv1"] == "50m" and again.notebook["count"] == 1
    other = _bridge(core, "rc")                               # otro circuito: ni las puntas ni los mandos, pero sí el registro
    assert other.scope["used"]["vdiv1"] != "50m" and other.notebook["count"] == 1 and not other.view["error"]


def test_a_fault_does_not_follow_to_another_circuit(lab, core):  # noqa: F811
    _set(lab, "breakPart", "R2", "open")
    assert _bridge(core, "rc").view["hasFault"] is False


@pytest.mark.parametrize("raw", ["", "{", "[]", '{"entries": [1]}', '{"entries": [], "meter": {"mode": "zz"}, "scope": {}, "knobs": {}, "game": {}}',
                                 '{"entries": [], "meter": {"mode": "vdc"}, "scope": {}, "knobs": {}, "game": {"zz": 1}}'])
def test_a_broken_saved_state_is_ignored(qapp, core, raw):  # noqa: F811
    from academic_core.ui import state_store
    state_store.shell_settings().setValue("circuits/lab", raw)
    assert _bridge(core).meter["shown"]


def test_the_knobs(lab):
    _set(lab, "example", "rcpa")
    _wait(lab.bench, lab)
    now = lab.scope["used"]
    _set(lab, "turnKnob", "tdiv", 1)
    assert float(B.number(lab.scope["used"]["tdiv"])) > float(B.number(now["tdiv"])) and "/div" in lab.scope["time"]
    _set(lab, "shift", "pos1", 1)
    assert lab.scope["used"]["pos1"] == "0.5"
    _set(lab, "dragCursor", "a", 0.25)
    assert lab.scope["cursors"]["xa"] == pytest.approx(0.25, rel=1e-3)
    _set(lab, "setKnob", "tdiv", "hola")
    assert lab.scope["error"]
    _set(lab, "autoset")
    assert lab.scope["error"] == "" and lab.scope["used"] == now


def test_touching_the_drawing_moves_the_tip(lab):
    from academic_core.application.circuit_scene import G as STEP
    _set(lab, "touch", 3.0 * STEP, 3.0 * STEP, "red")
    assert lab.meter["red"] == "a"
    _set(lab, "touch", 13.0 * STEP, 3.0 * STEP, "one")
    assert lab.scope["one"] == "b"
    lab.touch(8.0 * STEP, 10.0 * STEP, "one")
    assert "masa" in lab.view["message"]
    _set(lab, "touch", 40.0 * STEP, 40.0 * STEP, "red")
    assert lab.meter["red"] == "a"
    _set(lab, "setMeter", "mode", "adc")
    _set(lab, "touch", 13.0 * STEP, 6.0 * STEP, "red")
    assert lab.meter["part"] == "R2"


def test_a_session_is_saved_and_opened(lab, core, tmp_path, monkeypatch):  # noqa: F811
    lab.record()
    _set(lab, "setSetup", "R", "1")
    path = tmp_path / "s.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a: (str(path), ""))
    lab.save()
    other = _bridge(core, "bjt")
    other.openFile(str(path))
    _wait(other, other.bench, other)
    assert other.bench.text == X.example("divisor")[0] and other.view["tolerance"]["R"] == "1" and other.notebook["count"] == 1 and other.meter["shown"]
    d = json.loads(path.read_text(encoding="utf-8"))
    d["entries"][0]["value"] = 1.0
    path.write_text(json.dumps(d), encoding="utf-8")
    other.openFile(str(path))
    _wait(other, other.bench, other)
    assert "Al repetir" in other.view["message"]
    path.write_text("nada", encoding="utf-8")
    _set(other, "openFile", str(path))
    assert "No se ha podido abrir" in other.view["message"] and other.notebook["count"] == 1
    lab.table()
    assert path.read_text(encoding="utf-8").startswith("\ufeffn;")


def test_an_empty_or_broken_circuit_says_so(lab):
    for text in ("", "R1 a"):
        lab.bench.setText(text)
        _wait(lab.bench, lab)
        assert lab.view["error"] and lab.scope["traces"] == [] and lab.meter["shown"] == ""
        lab.record()
        assert lab.notebook["count"] == 0


def test_without_a_database(qapp):
    assert _bridge(None).meter["shown"]


# -- pantalla ----------------------------------------------------------------------------------------------
def test_from_measuring_to_the_register_by_clicking(opened):
    widget, nav, _b, s = opened(h=1900)
    assert _named(widget, "reading")[0].property("text") == s.meter["shown"]
    _click(widget, _named(widget, "record")[0])
    assert s.notebook["count"] == 1 and len(_named(widget, "entry")) == 1
    _click(widget, _named(widget, "mode:cap")[0])
    _wait(s)
    assert _named(widget, "reading")[0].property("text").endswith("nF")
    _click(widget, _named(widget, "explainLast")[0])
    _wait(s)
    assert len(_named(widget, "reason")) == len(s.notebook["why"]["rows"])
    before = s.scope["used"]["vdiv1"]
    _click(widget, _named(widget, "more:vdiv1")[0])
    _wait(s)
    assert s.scope["used"]["vdiv1"] != before
    _click(widget, _named(widget, "mode:vdc")[0])
    _wait(s)
    _click(widget, _named(widget, "solve")[0])
    assert nav.current == "engineering/circuits"


def test_the_hidden_fault_is_not_on_the_screen(opened):
    widget, _nav, _b, s = opened(h=2400, example="divisor")
    _click(widget, _named(widget, "hide")[0])
    _wait(s)
    fault = dict(B.FAULTS)[s._setup.fault["kind"]].lower()
    assert _named(widget, "guess") and not any(fault in str(i.property("text") or "").lower() and s._setup.fault["ref"] in str(i.property("text"))
                                              for i in _items(widget.rootObject()) if i.isVisible())
    _click(widget, _named(widget, "tell")[0])
    assert "Era " in _named(widget, "verdict")[0].property("text")


def test_a_cursor_is_dragged(opened):
    widget, _nav, _b, s = opened(h=1400, example="rcpa")
    x, y, w, h = _box(_named(widget, "screenArea")[0])
    QTest.mousePress(widget, Qt.LeftButton, Qt.NoModifier, QPoint(int(x + w / 3), int(y + h / 2)))
    QTest.mouseMove(widget, QPoint(int(x + w / 4), int(y + h / 2)))
    QTest.mouseRelease(widget, Qt.LeftButton, Qt.NoModifier, QPoint(int(x + w / 4), int(y + h / 2)))
    _wait(s)
    assert s.scope["cursors"]["xa"] == pytest.approx(0.25, abs=0.01)


def test_tapping_the_drawing_puts_the_tip_there(opened):
    widget, _nav, _b, s = opened(h=1900, example="divisor")
    sheet = _named(widget, "labSheet")[0]
    x, y, _w, _h = _box(sheet)
    paper, d = sheet.property("paper"), s.drawing
    k, ox, oy = (paper.property(p) for p in ("k", "ox", "oy"))
    QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, QPoint(int(x + 6 + ox + 3 * d["step"] * k), int(y + 6 + oy + 3 * d["step"] * k)))
    _wait(s)
    assert s.meter["red"] == "a"


def test_typing_keeps_the_focus(opened):
    widget, _nav, _b, s = opened(h=2400, example="rcpa")
    field = _named(widget, "sim:amplitude:V1")[0]
    field.forceActiveFocus()
    field.setProperty("text", "")
    QTest.keyClicks(widget, "2")
    QTest.keyClick(widget, Qt.Key_Return)
    _wait(s)
    assert s.view["signals"][0]["amplitude"] == "2" and _named(widget, "sim:amplitude:V1")[0].hasActiveFocus()


@pytest.mark.parametrize(("w", "theme"), [(390, {}), (480, {}), (800, {"mode": "dark"}), (1440, {"contrast": "high"})])
@pytest.mark.parametrize("example", ["bjt", "rc"])
def test_nothing_overflows(opened, w, theme, example):
    widget, _nav, _b, s = opened(w, 1000, example, **theme)
    s.record()
    s.setKnob("math", "-")
    _wait(s)
    s.explain(1)
    s.breakPart(s.view["suspects"][0]["ref"], "short")
    _wait(s)
    QTest.qWait(60)
    assert _overflowing(_page(widget)) == []
