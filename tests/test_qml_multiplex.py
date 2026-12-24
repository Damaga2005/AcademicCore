# SPDX-License-Identifier: MIT
"""UI-10: la pantalla «Muestreo, modulación y FDM»."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import multiplex_study as M  # noqa: E402
from academic_core.application import sampling_study as S  # noqa: E402
from academic_core.ui import qml_multiplex, qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_multiplex import MODES, MultiplexBridge  # noqa: E402

EXAMPLES = [(m, e[0]) for m, rows in (("many", M.EXAMPLES), ("tones", S.TONES), ("band", S.BANDS)) for e in rows]


def _mux():
    bridge = MultiplexBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/multiplex")
        QTest.qWait(50)
        mux = widget.rootContext().contextProperty("mux")
        _wait(mux)
        QTest.qWait(80)
        return widget, nav, mux
    return open_


def test_it_shows_what_the_study_says(qapp):
    mux = _mux()
    s = M.study(*M.EXAMPLES[0][2:], pick=1)
    v = mux.view
    assert (v["kpi"], v["table"], v["steps"], v["back"]) == (s.kpi, s.table, s.steps, s.recover) and v["example"] == "three" and v["passed"] == len(s.checks) and len(mux.bands[1]) == 3


@pytest.mark.parametrize("mode,name", EXAMPLES)
def test_every_example(qapp, mode, name):
    mux = _mux()
    mux.setMode(mode)
    mux.example(name)
    _wait(mux)
    assert mux.view["example"] == name and mux.view["error"] == "" and mux.view["ready"]
    for figure in (mux.bands, mux.time, mux.lines, mux.dft):
        if figure:
            axes, curves, _marks = figure
            assert axes.x_min < axes.x_max and axes.y_min < axes.y_max and curves
            assert all(axes.y_min <= y <= axes.y_max for c in curves for _x, y in c.puntos)
    assert bool(mux.time) == (mode == "tones") == mux.view["sounds"] and bool(mux.bands) != (mode == "tones")


def test_the_table_of_signals(qapp):
    mux = _mux()
    for _ in range(9):
        mux.add()
    _wait(mux)
    assert len(mux.view["rows"]) == M.B.MOST and mux.view["full"] and len(mux.bands[1]) >= M.B.MOST
    mux.recover(5)
    for _ in range(9):
        mux.drop(0)
    _wait(mux)
    assert len(mux.view["rows"]) == 1 and mux.view["pick"] == 0
    mux.cell(0, 1, "am")
    mux.cell(0, 2, "20")
    mux.cell(0, 0, "4")
    _wait(mux)
    assert mux.view["table"][0][1:4] == ["20 kHz", "1/6", "16 a 24 kHz"]
    for wrong in (lambda: mux.cell(0, 1, "zz"), lambda: mux.cell(4, 0, "1"), lambda: mux.cell(0, 9, "1"), lambda: mux.drop(7), lambda: mux.recover(3), lambda: mux.setMode("x"), lambda: mux.example("x"), lambda: mux.put("unit", "GHz")):
        wrong()
    assert mux.view["rows"][0]["kind"] == "am" and mux.view["texts"]["unit"] == "kHz"
    mux.cell(0, 0, "hola")
    _wait(mux)
    assert "ancho" in mux.view["error"] and mux.bands is None


def test_turns_and_units(qapp):
    mux = _mux()
    mux.setMode("turns")
    _wait(mux)
    assert mux.view["kpi"][-1]["value"] == "2048 kbit/s" and mux.view["examples"] == [] and float(mux.bands[0].x_max) == pytest.approx(0.375)
    mux.put("fm", "")
    mux.put("unit", "Hz")
    _wait(mux)
    assert mux.view["ready"] and mux.view["time"] == "s"


def test_sound(qapp, monkeypatch, tmp_path):
    mux = _mux()
    mux.setMode("tones")
    _wait(mux)
    heard = []
    monkeypatch.setattr(mux._player, "play", lambda wav: heard.append(wav) or True)
    mux.play("before")
    mux.play("after")
    assert len(heard) == 2 and heard[0] != heard[1] and mux.view["heard"] == ""
    monkeypatch.setattr(mux._player, "play", lambda wav: False)
    mux.play("after")
    assert "WAV" in mux.view["heard"]
    path = tmp_path / "a.wav"
    monkeypatch.setattr(qml_multiplex.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    mux.save("after")
    assert path.read_bytes() == heard[1]
    monkeypatch.setattr(qml_multiplex.QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "no" / "a.wav"), ""))
    mux.save("after")
    assert "No se ha podido guardar" in mux.view["heard"]
    mux.example("wheel")
    _wait(mux)
    assert mux.view["heard"] == ""
    mux.play("after")
    assert "fuera de lo que se oye" in mux.view["heard"]


def test_the_player_without_a_sound_card(qapp):
    from academic_core.ui.sound import Player
    p = Player()
    assert p.play(b"") is False
    p.stop()


def test_code_runs(qapp):
    mux = _mux()
    mux.copyCode()
    mux.example("cut")
    _wait(mux)
    mux.copyCode()
    assert "np.fft.fft(y, 10000)" in QGuiApplication.clipboard().text()
    for e in M.EXAMPLES:
        if e[6]:
            exec(M.study(*e[2:]).code, {})
    for e in S.TONES:
        exec(S.tones(*e[2:]).code, {})


def test_it_remembers(qapp):
    mux = _mux()
    mux.example("radio")
    mux.setMode("tones")
    mux.put("text", "cos(2π·3t)")
    _wait(mux)
    again = _mux()
    assert again.view["mode"] == "tones" and again.view["texts"]["text"] == "cos(2π·3t)"
    again.setMode("many")
    _wait(again)
    assert again.view["example"] == "radio"
    good = json.loads(state_store.shell_settings().value(MultiplexBridge.KEY))
    for spoilt in ("{", "[]", "7", '{"mode": "many"}', json.dumps(good | {"mode": "x"}), json.dumps(good | {"rows": []}), json.dumps(good | {"rows": [["1", "zz", "", ""]]}), json.dumps(good | {"pick": "x"})):
        state_store.shell_settings().setValue(MultiplexBridge.KEY, spoilt)
        assert _mux().view["mode"] in dict(MODES) and _mux().view["ready"], spoilt


def test_the_screen(opened):
    widget, _nav, mux = opened()
    _click(widget, _named(widget, "muxExample:cut")[0])
    _wait(mux)
    QTest.qWait(80)
    assert mux.view["example"] == "cut" and _named(widget, "muxPeaks")[0].isVisible()
    field = _named(widget, "muxWidth:1")[0]
    _click(widget, field)
    field.setProperty("text", "6")
    QTest.keyClick(widget, "\t")
    _wait(mux)
    QTest.qWait(80)
    assert mux.view["rows"][1]["width"] == "6" and _named(widget, "muxWidth:1")[0] is field           # la fila no se rehace al cambiar un dato
    _click(widget, _named(widget, "muxAdd")[0])
    _wait(mux)
    QTest.qWait(80)
    assert len(mux.view["rows"]) == 4 and _named(widget, "muxDropWide:3")[0].isVisible()
    _click(widget, _named(widget, "muxDropWide:3")[0])
    _wait(mux)
    QTest.qWait(80)
    assert len(mux.view["rows"]) == 3
    kind = _named(widget, "muxKind:0")[0]
    assert kind.property("currentIndex") == 0
    mux.cell(0, 1, "am")
    _wait(mux)
    QTest.qWait(60)
    assert kind.property("currentIndex") == [k for k, _n in M.KINDS].index("am")
    mux.put("fm", "nada")
    _wait(mux)
    QTest.qWait(80)
    assert _named(widget, "muxError")[0].isVisible() and not any(i.isVisible() for i in _named(widget, "muxBands"))


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, mux = opened(width)
    for mode, name in (("many", "cut"), ("many", "clash"), ("many", "phone"), ("tones", "above"), ("tones", "edge"), ("band", "radio"), ("band", "short"), ("turns", "")):
        mux.setMode(mode)
        mux.example(name)
        _wait(mux)
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == [], (mode, name)
