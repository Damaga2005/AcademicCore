# SPDX-License-Identifier: MIT
"""La placa DE2 en pantalla: interruptores, pulsadores, luces y cifras del circuito dibujado, y sus pines."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


@pytest.fixture
def board(screen):  # noqa: F811
    def make(w=1440, h=2200, on=True, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("draw")
        draw, b = context.contextProperty("logicdraw"), context.contextProperty("logicboard")
        nav.go(ROUTE)
        draw.live(True)
        b.show(on)
        QTest.qWait(300)
        return widget, draw, b
    return make


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def _lit(b, group):
    return {c["who"]: c["level"] for c in b.view["groups"][group] if c["used"]}


def _open(draw, text):
    from academic_core.application.logic_drawing import from_text
    draw.take(from_text(text))
    QTest.qWait(300)


def test_switches_and_a_digit(board):
    widget, draw, b = board(on=False)
    assert not b.view["ready"]
    _press(widget, "boardShow")
    _press(widget, "boardSeven")
    QTest.qWait(300)
    for i in (0, 2):                                        # 0101
        _press(widget, f"boardSwitch:{i}")
    QTest.qWait(300)
    assert draw.board.live_inputs["N"] == 5 and b.view["digits"][-1]["reads"] == "5"
    _press(widget, "boardSwitch:17")                        # sin nada enchufado: no hace nada
    assert draw.board.live_inputs["N"] == 5
    draw.give("N", "C")                                     # y al revés: lo que se toca en el dibujo se ve en la placa
    QTest.qWait(300)
    assert b.view["digits"][-1]["reads"] == "C" and [c["level"] for c in b.view["groups"]["SW"][-4:]] == [1, 1, 0, 0]


def test_a_button_counts_when_released(board):
    widget, draw, b = board()
    _open(draw, "Q0 = T(1, CLK)\nQ1 = T(Q0, CLK)\nQ2 = T(Q0·Q1, CLK)")
    assert _lit(b, "KEY") == {"CLK": 1} and _lit(b, "LEDR") == {"Q0": 0, "Q1": 0, "Q2": 0}
    key = _all(widget, "boardKey:0")[0]
    at = key.mapToScene(key.boundingRect().center()).toPoint()
    for n in range(1, 10):
        QTest.mousePress(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(at))
        assert _lit(b, "KEY") == {"CLK": 0} and sum(v << int(k[1]) for k, v in _lit(b, "LEDR").items()) == (n - 1) % 8
        QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(at))
        assert sum(v << int(k[1]) for k, v in _lit(b, "LEDR").items()) == n % 8
    QTest.qWait(200)


def test_moving_the_signals(board):
    widget, draw, b = board()
    _open(draw, "S = A⊕B\nC = A·B")
    assert [c["who"] for c in b.view["groups"]["SW"] if c["used"]] == ["A", "B"]
    _type(widget, "boardPlace:A", "SW0")
    assert "ocupado" in b.view["ports"][1]["wrong"] + b.view["ports"][0]["wrong"] and not _all(widget, "boardCopy")[0].property("enabled")
    _type(widget, "boardPlace:A", "SW17")
    _type(widget, "boardPlace:S", "LEDG0")
    _press(widget, "boardSwitch:17")
    assert _lit(b, "LEDG") == {"S": 1} and b.view["wrong"] == 0
    _press(widget, "boardCopy")
    assert 'PIN_V2 -to "A"' in QGuiApplication.clipboard().text()
    _type(widget, "boardPlace:A", "CLOCK_50")
    assert "50 millones" in b.view["clocked"]
    _press(widget, "boardAgain")
    assert [p["place"] for p in b.view["ports"] if p["name"] == "A"] == ["SW1"]


def test_saving_the_pins(board, tmp_path):
    _widget, draw, b = board()
    said = []
    draw.said.connect(said.append)
    b.saveTo(str(tmp_path / "p.qsf"))
    assert "set_location_assignment" in (tmp_path / "p.qsf").read_text(encoding="utf-8")
    b.saveTo(str(tmp_path / "no" / "p.qsf"))
    b.place(b.view["ports"][0]["name"], "nada")
    b.saveTo(str(tmp_path / "q.qsf"))
    assert said[0] == "Pines guardados" and said[1].startswith("No se ha podido") and "no está en la placa" in said[2] and not (tmp_path / "q.qsf").exists()


def test_it_is_remembered_and_leaves(board):
    from academic_core.ui.qml_logic_board import LogicBoardBridge
    _widget, draw, b = board()
    name = b.view["ports"][0]["name"]
    b.place(name, "SW9")
    c = LogicBoardBridge(draw)
    assert c.view["ports"] == b.view["ports"] and c.view["on"]
    draw.live(False)
    QTest.qWait(200)
    assert not b.view["ready"]
    b.push(0, True)
    b.slide(9)                                              # sin placa a la vista no hacen nada
    draw.new()
    draw.live(True)
    QTest.qWait(200)
    assert b.view["ports"] == []


def test_many_gates_at_once_is_not_an_error(board):
    """Cambiar a la vez los cuatro bits de un decodificador mueve más de 12 puertas: no se miran las carreras, y se dice."""
    widget, draw, b = board()
    b.seven()
    _wait(draw)
    draw.give("N", "5")
    _wait(draw)
    assert draw.view["error"] == "" and draw.view["steps"] and "no se han mirado" in draw.view["risks"][0]["text"] and not draw.view["risks"][0]["good"]


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(board, w, mode):
    widget, draw, b = board(w, 4200, mode=mode)
    for example in (6, 10):
        draw.example(example)
        QTest.qWait(400)
        b.place(b.view["ports"][0]["name"], "zz")
        QTest.qWait(150)
        slides = [i.property("text") for n in ("logicScreen", "drawTruth", "drawStates", "drawSteps", "boardMode") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == [], example
        b.again()


def test_practice_2_calc_and_practice_3_game(board):
    widget, _draw, b = board()
    # Práctica 2: CalculadoraDE2 (7 * 6 = 42)
    b.setMode("calc")
    QTest.qWait(80)
    assert b.view["mode"] == "calc" and b.view["ready"]
    for key in ("*", "7", "6", "#"):
        b.pressKey(key)
    QTest.qWait(80)
    assert b.view["calc"]["result"] == 42 and b.view["calc"]["showing"]
    assert b.view["digits"][-2]["reads"] == "4" and b.view["digits"][-1]["reads"] == "2"
    assert [c["level"] for c in b.view["groups"]["LEDR"][-4:]] == [1, 1, 1, 1]
    assert [c["level"] for c in b.view["groups"]["LEDG"][-4:]] == [0, 0, 0, 0]

    # Práctica 3: JuegoDE2 (inválido, menor/mayor, acierto y reinicio)
    b.setMode("game")
    QTest.qWait(80)
    b.tryGuess("abc")
    assert b.view["game"]["error"] != ""
    b.tryGuess("150")
    assert b.view["game"]["error"] != ""
    secret = b._game.secreto
    b.tryGuess(str(secret))
    assert b.view["game"]["error"] == "" and b.view["game"]["hint"] == "ACERTADO"
    assert [c["level"] for c in b.view["groups"]["LEDG"][-8:]] == [0, 0, 1, 1, 1, 1, 0, 0]
    b.resetGame()
    assert b.view["game"]["hint"] == "INICIO"
