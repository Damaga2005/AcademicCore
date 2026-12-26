# SPDX-License-Identifier: MIT
"""UI-12: puente y pantalla de «Transformar»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QFileDialog  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_bench import BenchBridge  # noqa: E402
from academic_core.ui.qml_transform import TransformBridge  # noqa: E402

ROUTE = "engineering/transform"


@pytest.fixture
def turn(qapp, core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    bench = BenchBridge(nav)
    bench.example("bjt")
    t = TransformBridge(nav, bench)
    t.start()
    _wait(bench, t)
    return t


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=1000, example="bjt", mode="media_banda", **theme):
        widget, nav = screen("home", w, h, **theme)
        b, t = (widget.rootContext().contextProperty(n) for n in ("bench", "turn"))
        b.example(example)
        _wait(b)
        nav.go(ROUTE)
        QTest.qWait(50)
        _wait(b, t)
        t.setMode(mode)
        _wait(b, t)
        return widget, nav, b, t
    return open_


# -- puente ---------------------------------------------------------------------------------------------
def test_asks_before_showing_and_keeps_the_score(turn):
    assert turn.view["mode"] == "media_banda" and turn.step["title"] == "El circuito de partida"
    turn.go(1)
    s = turn.step
    assert s["hidden"] and s["becomes"] == s["why"] == "" and s["right"] == -1 and len(s["options"]) == 3
    assert turn.steps[2]["title"] == "Q1: ¿qué le pasa?"     # la lista tampoco lo adelanta
    before = turn.drawing
    turn.reply(s["options"].index("Se convierte en un cable"))
    assert not turn.step["hidden"] and turn.step["answer"] == turn.step["right"] and turn.drawing != before
    turn.go(1)
    turn.reply(0)                                            # Q1 no se queda abierto… ni se queda igual
    turn.go(1)
    turn.reply(-1)
    assert (turn.view["answered"], turn.view["good"]) in ((2, 1), (2, 2))
    turn.restart()
    assert turn.view["at"] == turn.view["answered"] == 0


def test_result_and_what_is_left_only_at_the_end(turn):
    assert turn.after is None and turn.result["kpi"] == []
    turn.jump(99)
    assert turn.after["drawn"] and turn.result["kpi"][0]["value"].startswith("103,2")
    turn.jump(0)
    for _ in range(turn.view["last"]):
        turn.play()
        assert not turn.step["hidden"]
    assert turn.view["at"] == turn.view["last"] and turn.view["answered"] == 0


def test_choices_survive_a_restart_but_not_another_circuit(turn):
    turn.set("early", "80")
    turn.toggleOpen("CE")
    turn.setQuiz(False)
    _wait(turn)
    again = TransformBridge(turn.nav, turn.bench)
    again.start()
    _wait(again)
    assert again.view["asked"]["early"] == "80" and again.view["asked"]["open"] == ["CE"] and not again.view["quiz"]
    turn.bench.example("puente")                             # aquí no hay media banda
    _wait(turn.bench, turn)
    assert turn.view["mode"] == "fasores" and not turn.view["touched"] and not turn.view["error"]


def test_a_bad_value_is_explained_and_can_be_undone(turn):
    turn.set("early", "hola")
    _wait(turn)
    assert "no es un número" in turn.view["error"] and turn.view["touched"]
    turn.usual()
    _wait(turn)
    assert not turn.view["error"] and turn.view["last"] == 6


def test_values_per_part(turn):
    turn.bench.example("rc")
    _wait(turn.bench, turn)
    turn.setMode("transitorio")
    turn.set("initial:C1", "3")
    _wait(turn)
    assert turn.view["asked"]["initial"] == {"C1": "3"}
    turn.set("initial:C1", "")
    _wait(turn)
    assert turn.view["asked"]["initial"] == {"C1": "0"} and not turn.view["touched"]


def test_a_broken_netlist_and_back(turn):
    turn.bench.setText("R1 a")
    _wait(turn)
    assert turn.view["error"] and turn.view["modes"] == []
    turn.bench.undo()
    _wait(turn.bench, turn)
    assert not turn.view["error"] and turn.view["modes"]


def test_opens_what_is_left_in_the_bench(turn):
    turn.open()
    _wait(turn.bench)
    assert turn.nav.current == "engineering/circuits" and "Rpi_Q1" in turn.bench.text and turn.bench.circuit["problem"] == ""
    turn.bench.undo()
    assert "Q1 c b e QN" in turn.bench.text


def test_saves_the_drawings(turn, tmp_path, monkeypatch):
    for kind, many in (("step", 1), ("all", 9)):
        path = tmp_path / f"{kind}.svg"
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a, p=path: (str(p), ""))
        turn.export(kind)
        assert path.read_text(encoding="utf-8").count("<svg ") == many and turn.view["message"] == "Guardado"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a: (str(tmp_path / "no" / "a.svg"), ""))
    turn.export("step")
    assert "No se ha podido guardar" in turn.view["message"]


def test_works_without_a_database(qapp):
    nav = qml_nav.Nav(core=None)
    t = TransformBridge(nav, BenchBridge(nav))
    t.start()
    _wait(t)
    assert t.view["modes"] and t.steps


# -- pantalla -------------------------------------------------------------------------------------------
def test_answer_by_clicking(opened):
    widget, _nav, _b, turn = opened()
    turn.jump(0)
    QTest.qWait(50)
    _click(widget, _named(widget, "next")[0])
    QTest.qWait(50)
    assert _named(widget, "quiz")
    right = turn.step["options"].index("Se convierte en un cable")
    _click(widget, _named(widget, f"option:{right}")[0])
    QTest.qWait(50)
    assert not _named(widget, "quiz") and _named(widget, "verdict")[0].property("text") == "✓ Acertaste"
    _click(widget, _named(widget, "tell")[0]) if _named(widget, "tell") else None
    assert not _named(widget, "left")


@pytest.mark.parametrize("example, mode, key", [("rc", "transitorio", "sim:initial:C1"), ("rc", "laplace_simbolico", "sim:initial:C1"), ("rc", "fasores", "sim:f"),
                                                ("puente", "thevenin", "sim:load"), ("bjt", "dos_puertos", "sim:family"), ("bjt", "media_banda", "open:CE"),
                                                ("diodo", "diodo_tramos", "sim:states:D1"), ("bjt", "pequena_senal", "sim:model"), ("bjt", "bjt_clase", "sim:states:Q1")])
def test_each_mode_shows_its_data(opened, example, mode, key):
    widget, _nav, _b, turn = opened(example=example, mode=mode)
    turn.jump(99)
    QTest.qWait(80)
    assert turn.view["mode"] == mode and _named(widget, key) and _named(widget, "result")


@pytest.mark.parametrize("w", [390, 480, 800, 1440])
@pytest.mark.parametrize("example, mode", [("bjt", "bjt_clase"), ("bjt", "media_banda"), ("rc", "fasores"), ("puente", "thevenin"), ("bjt", "dos_puertos")])
def test_nothing_sticks_out(opened, w, example, mode):
    widget, _nav, _b, turn = opened(w=w, example=example, mode=mode, contrast="high")
    for at in (1, 99):
        turn.jump(at)
        QTest.qWait(60)
        rolling = {i.property("text") for r in _items(_page(widget)) if r.objectName() == "turnModes" for i in (r, *_items(r))}
        assert [o for o in _overflowing(_page(widget)) if o[1] not in rolling and not o[0].startswith("AcSeg")] == []


def test_playing_reaches_the_end(opened):
    widget, _nav, _b, turn = opened(example="rl", mode="continua")
    _click(widget, _named(widget, "play")[0])
    for _ in range(80):
        QTest.qWait(50)
        if turn.view["at"] == turn.view["last"]:
            break
    QTest.qWait(50)
    assert turn.view["at"] == turn.view["last"] == 2 and _named(widget, "play")[0].property("text") == "Reproducir"
