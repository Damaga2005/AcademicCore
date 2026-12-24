# SPDX-License-Identifier: MIT
"""«Estados» dentro de «Lógica digital» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


def _wait(b, limit=30_000):
    for _ in range(limit // 10):
        if not b.busy and not b._stale:
            QTest.qWait(20)
            return
        QTest.qWait(10)
    raise AssertionError("no acaba")


def _open(screen, w=1440, h=1800, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("states")
    nav.go(ROUTE)
    b = context.contextProperty("logicstates")
    _wait(b)
    return widget, b


def _type(widget, name, text):
    field = _all(widget, name)[0]
    field.forceActiveFocus()
    field.setProperty("text", text)
    QTest.keyClick(widget, Qt.Key.Key_Return)


def _eqs(b) -> set[str]:
    return {e["text"] for e in b.view["equations"]}


def test_the_four_ways_in(screen):  # noqa: F811
    widget, b = _open(screen)
    assert b.view["ready"] and b.view["checked"] and _eqs(b) >= {"Y = Q2"}
    _click(widget, _all(widget, "statesWay:counter")[0])
    _wait(b)
    _type(widget, "statesValues", "0..3")
    _wait(b)
    assert b.ask["opt"]["code"] == "own" and _eqs(b) == {"D1 = Q0'Q1 + Q0Q1'", "D0 = Q0'"}
    _click(widget, _all(widget, "statesUpDown")[0])
    _wait(b)
    assert b.ask["inputs"] == "M" and len(b.ask["rows"][0]) == 4
    _click(widget, _all(widget, "statesWay:detector")[0])
    _wait(b)
    _type(widget, "statesPattern", "110")
    _wait(b)
    assert [r[0] for r in b.ask["rows"]] == ["S0", "S1", "S2", "S3"] and b.ask["opt"]["code"] == "binario"
    _type(widget, "statesPattern", "12")
    assert b.ask["wrong"] and not b.busy
    _click(widget, _all(widget, "statesWay:circuit")[0])
    _wait(b)
    assert b.ask["next"] == ["Q1⁺ = Q0X + Q1X", "Q0⁺ = Q0'X"] and b.ask["opt"]["flip"] == "JK" and not b.ask["wrong"]
    b.write("J1 = X")
    assert "falta K1" in b.ask["wrong"]


def test_the_table_by_hand(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(0)
    _wait(b)
    _click(widget, _all(widget, "statesMore")[0])
    assert "Falta a dónde va S5" in b.ask["wrong"] and not b.view["ready"] and not b.plot
    _type(widget, "statesCell:5:1", "S0")
    _type(widget, "statesCell:5:2", "S5")
    _wait(b)
    assert not b.ask["wrong"] and "S5" in b.view["lonely"]
    _type(widget, "statesCell:0:0", "INI")
    _wait(b)
    assert b.ask["start"] == "INI" and b.ask["rows"][2][1] == "INI"
    b.less(5)
    b.names("inputs", "X W")
    _wait(b)
    assert len(b.ask["rows"][0]) == 6 and b.ask["order"] == "Con X W en ese orden."
    b.names("inputs", "X")
    b.names("outputs", "Y P")
    b.kind("mealy")
    _wait(b)
    assert b.ask["rows"][4] == ["S4", "S2", "S1", "10", "10"] and b._machine.tipo == "mealy"
    b.asText(True)
    b.paste("tipo: moore\nentradas: A\nsalidas: Z\ninicial: P\nP | P Q | 0\nQ | Q P | 1")
    _wait(b)
    assert _eqs(b) == {"D0 = A'Q0 + AQ0'", "Z = Q0"}
    b.paste("tipo: moore")
    assert b.ask["wrong"]


def test_the_circuit_and_where_it_goes(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(0)
    _wait(b)
    b.choose("flip", "JK")
    _wait(b)
    assert any(e.startswith("J2 = ") for e in _eqs(b)) and b.view["checked"] and b.view["rival"] >= 0
    QTest.qWait(50)
    _click(widget, _all(widget, "statesNeeds:1")[0])
    assert b.view["why"][-1] == "Q0 pasa de 0 a 1: J0 = 1 y K0 da igual."
    b.pick(*b.view["rivalIds"][0])
    _wait(b)
    assert b.view["rival"] == 0
    b.toTable("Y")
    assert b.place.place == "table" and b.table._table.outs[0][0] == "Y"
    b.place.go("states")
    QTest.qWait(50)
    b.toDraw()
    draw = widget.rootContext().contextProperty("logicdraw")
    assert b.place.place == "draw" and "CLK" in draw.board.design.elements
    before = b._machine
    draw.toStates()
    _wait(b)
    assert b.place.place == "states" and b._machine is not before and not b.ask["wrong"] and b._machine.salidas == ("Y",)
    from academic_core.domain.digital.seq.fsm import distinguir
    assert distinguir(before, b._machine) is None
    draw.new()
    b.fromDrawing()
    _wait(b)
    assert "no tiene biestables" in b.ask["wrong"]


def test_running_it(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(0)
    _wait(b)
    b.section("run")
    QTest.qWait(50)
    _type(widget, "statesSeq", "10110")
    assert b.ask["last"] == 4 and b.now["text"] == "Empieza en S0."
    for _ in range(2):
        _click(widget, _all(widget, "statesStep")[0])
    assert b.now == {"comb": 0, "at": "S1", "to": "S2", "text": "Ciclo 2: en S1 con X = 0 sale Y = 0 y pasa a S2."}
    wave = _all(widget, "statesWaves")[0]
    x = next(x for x in range(100, int(wave.width()), 5) if wave.under(x, 40)["slot"] == 4)
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, wave.mapToScene(QPoint(x, 40)).toPoint())
    assert b.now["at"] == "S4" and "Y = 1" in b.now["text"]
    b.feed("12")
    assert b.ask["seqWrong"] and b.ask["last"] == -1
    b.tour()
    assert not b.ask["seqWrong"] and b.ask["last"] > 5
    b.way("counter")
    _wait(b)
    assert b.ask["free"] and b.ask["last"] == 11


def test_moving_a_state(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(0)
    _wait(b)
    item = _all(widget, "statesDiagram")[0]
    spot = item._spot(b.plot["nodes"][1])
    assert item.under(spot.x(), spot.y()) == "S1" and item.under(2, 2) == ""
    at = lambda x, y: item.mapToScene(QPoint(round(x), round(y))).toPoint()  # noqa: E731
    QTest.mousePress(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(spot.x(), spot.y()))
    QTest.mouseMove(widget, at(spot.x() + 30, spot.y() + 40))
    QTest.mouseMove(widget, at(spot.x() + 60, spot.y() + 60))
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(spot.x() + 60, spot.y() + 60))
    new = item._spot(b.plot["nodes"][1])
    assert abs(new.x() - spot.x() - 60) < 4 and abs(new.y() - spot.y() - 60) < 4
    b.tidy()
    assert not b._moved
    item.forceActiveFocus()                                 # y sin ratón: espacio elige y las flechas mueven
    QTest.keyClick(widget, Qt.Key.Key_Right)
    assert not b._moved
    for _ in range(2):
        QTest.keyClick(widget, Qt.Key.Key_Space)
    before = item.where("S1")
    for key in (Qt.Key.Key_Down, Qt.Key.Key_Left):
        QTest.keyClick(widget, key)
    assert list(b._moved) == ["S1"] and item.where("S1") == pytest.approx([max(0, before[0] - 0.05), min(1, before[1] + 0.05)])
    b.tidy()
    b.section("reduce")
    b.example(7)
    _wait(b)
    assert [n["group"] for n in b.plot["nodes"]] == [0, 0, 0, 1, 2, 2, 1] and b.view["same"] == ["D y G hacen lo mismo: se queda D.", "E y F hacen lo mismo: se queda E."]


def test_practising(screen):  # noqa: F811
    widget, b = _open(screen, h=2600)
    _click(widget, _all(widget, "statesTask:reduce")[0])
    b.answer(b.hand["given"])
    b.judge()
    assert not b.hand["good"] and "sobran" in b.hand["said"]
    b.reveal()
    b.answer(b.hand["solution"])
    b.judge()
    assert b.hand["good"]
    text = b.hand["text"], b.hand["given"]
    b.another()
    assert (b.hand["text"], b.hand["given"]) != text and not b.hand["said"]
    b.answer("nada")
    b.judge()
    assert b.hand["said"] and not b.hand["good"]
    b.practise("analyse")
    b.study()
    _wait(b)
    assert not b.ask["wrong"] and b.view["checked"]


def test_it_is_remembered(screen):  # noqa: F811
    _widget, b = _open(screen)
    b.way("counter")
    _wait(b)
    b.count("values", "0 2 1")
    _wait(b)
    b.choose("flip", "T")
    _wait(b)
    from academic_core.ui.qml_logic_states import LogicStatesBridge
    again = LogicStatesBridge(b.nav, b.place, b.table, b.draw)
    again.start()
    _wait(again)
    assert again.ask["rows"] == b.ask["rows"] and _eqs(again) == _eqs(b) and again.ask["way"] == "counter" and again.ask["opt"]["flip"] == "T"


def test_from_a_photo(screen):  # noqa: F811
    from academic_core.application import logic_photo as P

    widget, b = _open(screen)
    photo = widget.rootContext().contextProperty("logicphoto")
    photo._have(P.Read("diagrama_estados", "tipo: moore\nentradas: X\nsalidas: Z\ninicial: S0\nS0 | S0 S1 | 0\nS1 | S0 S1 | 1"))
    b.place.go("photo")
    photo.toStates()
    _wait(b)
    assert b.place.place == "states" and [r[0] for r in b.ask["rows"]] == ["S0", "S1"]
    while photo._probe.busy:
        QTest.qWait(10)


@pytest.mark.parametrize(("w", "look"), [(1440, {}), (800, {"mode": "dark"})])
def test_nothing_sticks_out(screen, w, look):  # noqa: F811
    widget, b = _open(screen, w, 1400, **look)
    b.practise("counter")
    b.answer("D2 = Q1\nD1 = Q0\nD0 = 1")
    b.judge()
    for prepare in (lambda: b.example(5), lambda: b.example(2), lambda: b.way("detector"), lambda: b.way("counter"), lambda: b.way("circuit")):
        prepare()
        _wait(b)
        for section in ("reduce", "build", "run"):
            b.section(section)
            QTest.qWait(30)
            bad = [x for x in _overflowing(_page(widget)) if x[1] not in b.ask["heads"]]        # la tabla ancha se desliza
            assert not bad, (b.ask["way"], section)


def test_asm_charts(screen):  # noqa: F811
    widget, b = _open(screen, h=3400)
    b.example(3)                                            # el semáforo, y su carta
    _wait(b)
    b.way("asm")
    _wait(b)
    QTest.qWait(150)
    assert "→" in b.ask["chart"] and b.ask["face"] == "asm" and not b.ask["wrong"]
    assert len([i for i in _items(widget.rootObject()) if i.objectName().startswith("statesAsm:")]) == len(b.ask["states"]) == len(b.charts)
    b.writeChart("A\n X = 1 → B / Z\n X = 0 → A\nB\n → A")
    _wait(b)
    assert b.ask["states"] == ["A", "B"] and b.ask["kind"] == "mealy" and not b.ask["steady"] and b.view["checked"]
    b.section("run")
    b.feed("1")
    b.go(0)
    QTest.qWait(80)
    lit = {i.objectName(): i.property("comb") for i in _items(widget.rootObject()) if i.objectName().startswith("statesAsm:")}
    assert lit == {"statesAsm:A": 1, "statesAsm:B": -1}
    b.writeChart("A\n X = 1 → C")
    assert "C" in b.ask["wrong"]
    _all(widget, "statesFace")[0].picked.emit(0)
    QTest.qWait(80)
    assert b.ask["face"] == "diagram" and not b.charts


def test_asm_exercises(screen):  # noqa: F811
    _widget, b = _open(screen, h=3400)
    b.practise("asm")
    QTest.qWait(80)
    assert b.hand["charts"] and not b.hand["given"]
    b.reveal()
    b.answer(b.hand["solution"])
    b.judge()
    assert b.hand["good"]
    b.practise("chart")
    b.reveal()
    assert not b.hand["charts"] and "→" in b.hand["solution"]
    b.answer(b.hand["solution"])
    b.judge()
    assert b.hand["good"]


def test_the_run_can_be_taken_away(screen, tmp_path):  # noqa: F811
    from PySide6.QtGui import QImageReader
    widget, b = _open(screen)
    b.example(0)
    _wait(b)
    b.section("build")
    b.saveTo(str(tmp_path / "no.gif"), "gif")               # solo con la simulación a la vista
    assert not (tmp_path / "no.gif").exists()
    b.section("run")
    b.feed("10110")
    b.go(2)
    film = b.film()
    assert len(film.ms) == 6 and len({bytes(film.frame(k, 0.5).constBits()) for k in range(6)}) == 6
    said = []
    b.said.connect(said.append)
    b.saveTo(str(tmp_path / "e.gif"), "gif")
    assert said == ["Guardado «e.gif»"] and QImageReader(str(tmp_path / "e.gif")).imageCount() == 6 and b.ask["at"] == 2
    b.saveTo(str(tmp_path / "no" / "e.gif"), "gif")
    assert _all(widget, "statesUnsaved")[0].property("text") == "No se ha podido guardar ahí."
    before = [bytes(film.frame(k, 0.5).constBits()) for k in range(6)]
    b.face("asm")                                           # con la carta a la vista, la carta
    chart = b.film()
    frames = [bytes(chart.frame(k, 0.5).constBits()) for k in range(6)]
    assert len(chart.ms) == 6 and not set(frames) & set(before) and len(set(frames)) == 6
    b.face("diagram")
    b.way("counter")                                        # sin entradas también
    _wait(b)
    b.section("run")
    assert len(b.film().ms) == b.ask["last"] + 2
