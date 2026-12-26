# SPDX-License-Identifier: MIT
"""El logigrama dentro de «Lógica digital» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import logic_parts as P  # noqa: E402
from academic_core.application.digital_design import DigitalDesign  # noqa: E402
from academic_core.ui import digital_geometria as G  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE, LogicPlaceBridge  # noqa: E402
from academic_core.ui.qml_logic_draw import LogicDrawBridge  # noqa: E402
from academic_core.ui.qml_logic_table import LogicTableBridge  # noqa: E402
from academic_core.ui.qml_logic_waves import LogicWavesBridge  # noqa: E402


def _bridge(nav) -> LogicDrawBridge:
    place, table = LogicPlaceBridge(nav), LogicTableBridge(nav)
    return LogicDrawBridge(nav, place, table, LogicWavesBridge(nav, place, table))


@pytest.fixture
def draw(qapp, own_state):  # noqa: F811
    b = _bridge(qml_nav.Nav(core=None))
    b.start()
    _wait(b)
    yield b
    b.live(False)
    _wait(b)                                                # que no quede una cuenta en marcha al soltar el puente
    b.leave()


def _design(b) -> DigitalDesign:
    return b.board.design


def test_the_first_time(draw):
    assert draw.ask["now"] == 0 and draw.view["ready"] and [r[-2:] for r in draw.view["table"]["rows"]] == [["0", "0"], ["0", "1"], ["0", "1"], ["1", "0"]]


def test_drawn_piece_by_piece(draw):
    draw.new()
    _wait(draw)
    assert draw.ask["empty"] and not draw.view["ready"]
    for kind in ("INPUT", "INPUT", "NAND", "OUTPUT"):
        draw.add(kind)
    _wait(draw)
    assert list(_design(draw).elements) == ["in1", "in2", "nand1", "out1"]
    boxes = [G.caja(e) for e in _design(draw).elements.values()]
    assert not any(a.intersects(c) for i, a in enumerate(boxes) for c in boxes[:i])
    assert "falta algo por conectar" in draw.view["problem"] and draw.view["findings"]
    for s, d, p in (("in1", "nand1", 0), ("in2", "nand1", 1), ("nand1", "out1", 0)):
        draw.board.wire(s, d, p)
    draw.show("out1")
    draw.put("name", "Y")
    _wait(draw)
    assert draw.picked["id"] == "Y" and not draw.view["problem"] and [r[-1] for r in draw.view["table"]["rows"]] == ["1", "1", "1", "0"]
    draw.put("name", "in1")
    assert draw.ask["bad"] and "Y" in _design(draw).elements and draw.picked["id"] == "Y"
    draw.act("undo")
    _wait(draw)
    assert "out1" in _design(draw).elements and draw.ask["redo"]
    draw.act("redo")
    draw.act("all")
    draw.act("twice")
    assert len(_design(draw).elements) == 8 and draw.picked["many"] == 4
    draw.act("delete")
    assert len(_design(draw).elements) == 4


def test_the_details_of_each_piece(draw):
    draw.new()
    draw.add("AND")
    draw.put("n", "4")
    assert _design(draw).elements["and1"]["n"] == 4
    draw.put("n", "9")
    assert "de 2 a 8" in draw.ask["said"] and _design(draw).elements["and1"]["n"] == 4
    draw.add("DFF")
    draw.put("flanco", "desc")
    draw.put("inicial", "X")
    draw.put("asincronas", "1")
    e = _design(draw).elements["dff1"]
    assert (e["flanco"], e["inicial"], e["asincronas"]) == ("desc", "X", True) and [f["value"] for f in draw.picked["fields"]] == ["dff1", "desc", "X", True]
    draw.add("OUTPUT")
    draw.put("vista", "7seg")
    assert _design(draw).elements["out1"]["width"] == 7 and draw.picked["fields"][2]["value"] == "7seg"
    draw.put("vista", "matriz")
    draw.put("filas", "7")
    assert _design(draw).elements["out1"]["filas"] == 7
    draw.put("vista", "sonda")
    draw.put("base", "bin")
    assert _design(draw).elements["out1"]["base"] == "bin"
    draw.add("=MUX")
    draw.put("p:k", "3")
    e = next(e for e in _design(draw).elements.values() if e["type"] == "MSI")
    assert e["params"]["k"] == 3 and draw.picked["title"] == "Multiplexor" and draw.picked["note"]
    draw.put("p:k", "99")
    assert draw.ask["bad"] and e["params"]["k"] == 3
    draw.add("NOTE")
    draw.put("text", "Sumador")
    assert _design(draw).elements["nota1"]["text"] == "Sumador"


@pytest.mark.parametrize("group", range(len(P.GROUPS)))
def test_every_piece_can_be_added(draw, group):
    draw.new()
    for k, _name in P.GROUPS[group][1]:
        n = len(_design(draw).elements)
        draw.add(k)
        assert len(_design(draw).elements) == n + 1 and draw.picked["title"], (k, draw.ask["said"])


def test_trying_it(draw):
    draw.example(2)
    draw.live(True)
    _wait(draw)
    draw.row(7)
    _wait(draw)
    assert draw.view["table"]["now"] == 7 and draw.board.live_value("or1") == 1
    draw.give("S", "")
    _wait(draw)
    assert [s["text"].split(":")[0] for s in draw.view["steps"]] == ["S", "and2", "not1", "or1 (Y)", "and1", "or1 (Y)"] and not draw.view["risks"][0]["good"]
    draw.step(3)
    assert draw.board.live_value("or1") == 0 and {"S", "and2", "or1", "Y"} == set(draw.board.resaltados)
    draw.step(-1)
    assert draw.board.live_value("or1") == 1 and not draw.board.resaltados
    draw.add("NOT")                                         # añadir una pieza vuelve a dibujar
    assert not draw.ask["live"]


def test_a_counter_counts(draw):
    draw.example(10)
    draw.live(True)
    _wait(draw)
    seen = []
    for _ in range(9):
        seen.append(draw.view["states"]["now"])
        for _edge in range(2):
            draw.give("CLK", "")
            _wait(draw)
    assert seen == [f"{k % 8:03b}" for k in range(9)]
    draw.restart()
    _wait(draw)
    assert draw.view["states"]["now"] == "000"


def test_a_bus_and_a_loop(draw):
    draw.example(6)
    draw.live(True)
    _wait(draw)
    draw.give("A", "9")
    draw.give("B", "a")
    draw.give("B", "1f")
    assert "de 0 a F" in draw.ask["said"]
    _wait(draw)
    assert draw.board.live_value("join1") == 3 and draw.board.live_value("or4") == 1
    draw.example(14)
    _wait(draw)
    said = []
    for s, r in ((1, 0), (0, 0), (0, 1), (0, 0)):
        draw.board.give({"S": s, "R": r})
        _wait(draw)
        said.append(draw.board.live_value(next(k for k, d, _p in _design(draw).wires if d == "Q") if _design(draw).elements["Q"]["type"] == "OUTPUT" else "Q"))
    assert [str(x) for x in said] == ["1", "1", "0", "0"] and not any(f["grave"] == "error" for f in draw.view["findings"])


def test_against_a_function(draw):
    draw.example(2)
    draw.check("Y = D0 S' + D1 S")
    assert draw.view["verdict"]["good"]
    draw.check("Y = D0 S + D1 S'")
    assert not draw.view["verdict"]["good"] and draw.view["verdict"]["show"]
    draw.showCase()
    _wait(draw)
    got = draw.board.live_inputs
    assert draw.ask["live"] and got["D0"] != got["D1"] and draw.view["verdict"]["show"]
    draw.check("Y = ")
    assert "Línea 1" in draw.view["verdict"]["text"] and not draw.view["verdict"]["show"]


def test_to_the_other_parts_and_back(draw):
    draw.example(1)
    _wait(draw)
    draw.toTable()
    assert draw.place.place == "table"
    _wait(draw.table)
    assert len(draw.table.table["outs"]) == 2
    draw.toWaves()
    assert draw.place.place == "waves" and "Co = A·B + xor1·C" in draw.waves.ask["text"]
    draw.write("Q = T(1, CLK)")
    _wait(draw)
    assert draw.view["kind"] == "memory" and draw.view["states"]["count"] == 2
    draw.write("Q = T(1)")
    assert draw.ask["bad"] and draw.view["kind"] == "memory"
    draw.copyText()
    assert QGuiApplication.clipboard().text() == "entradas: CLK\nQ = T(1, CLK)"


def test_files(draw, tmp_path):
    draw.example(5)
    want = _design(draw).to_json()
    for kind in ("json", "svg", "png", "blif"):
        draw.saveTo(str(tmp_path / f"a.{kind}"), kind)
        assert not draw.ask["bad"], (kind, draw.ask["said"])
    assert "<svg" in (tmp_path / "a.svg").read_text(encoding="utf-8")
    image = QImage(str(tmp_path / "a.png"))
    assert image.width() > 1000 and len({image.pixel(x, y) for x in range(0, image.width(), 7) for y in range(0, image.height(), 7)}) > 1
    draw.new()
    draw.open(str(tmp_path / "a.json"))
    assert _design(draw).to_json() == want
    rows = draw.view
    draw.open(str(tmp_path / "a.blif"))
    _wait(draw)
    assert draw.view["table"]["rows"] and not draw.view["problem"], rows
    (tmp_path / "b.json").write_bytes(b"{\xff")
    for name in ("b.json", "nada.json"):
        before = _design(draw).to_json()
        draw.open(str(tmp_path / name))
        assert draw.ask["bad"] and _design(draw).to_json() == before


def test_it_is_kept(draw):
    draw.example(3)
    draw.symbols(True)
    draw.live(True)
    again = _bridge(draw.nav)
    assert _design(again).to_json() == _design(draw).to_json() and again.ask["iec"] and again.ask["live"] and again.ask["now"] == 3


def test_a_drawing_replaced_by_another_comes_back(draw):
    draw.example(1)
    draw.example(2)
    assert not draw.ask["previous"]                         # sin tocar nada no hay qué recuperar
    draw.add("NOT")
    mine = _design(draw).to_json()
    draw.write("Y = A")
    draw.example(4)
    assert draw.ask["previous"]
    draw.previous()
    assert _design(draw).to_json() == mine and draw.ask["now"] == 2 and not draw.ask["previous"]


def test_a_suggested_fix(draw):
    draw.write("Y = A·B")
    g = draw.board.place("NOT", 1, 30)
    draw.board.wire("A", g, 0)
    _wait(draw)
    assert not any(f["can"] for f in draw.view["findings"])  # borrarla la decide quien dibuja
    draw.act("undo")
    g = next(k for k, e in _design(draw).elements.items() if e["type"] == "AND")
    draw.board.select([g])
    draw.put("n", "3")
    draw.board.wire("A", g, 2)
    _wait(draw)
    f = next(f for f in draw.view["findings"] if f["can"])
    draw.show(f["where"])
    assert draw.picked["id"] == g
    draw.fix(f["at"])
    _wait(draw)
    assert _design(draw).elements[g]["n"] == 2 and not any(f["where"] == g for f in draw.view["findings"])


# -- la pantalla

def _open(screen, w=1440, h=1500, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("draw")
    nav.go(ROUTE)
    b = context.contextProperty("logicdraw")
    _wait(b)
    QTest.qWait(60)
    return widget, b, _all(widget, "drawCanvas")[0]


def _spot(widget, canvas, b, x: float, y: float) -> QPoint:
    return canvas.mapToScene(QPointF(*b.board.vp.to_px(x, y))).toPoint()


def test_wires_with_the_mouse(screen):  # noqa: F811
    widget, b, canvas = _open(screen)
    b.write("Y = A·B")
    b.act("fit")
    _wait(b)
    d = _design(b)
    gate = next(k for k, e in d.elements.items() if e["type"] == "AND")
    b.board._do("quitar", d.disconnect, gate, 0)
    left, no = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    out = lambda k: _spot(widget, canvas, b, G.salida(d.elements[k])[0] + 0.3, G.salida(d.elements[k])[1])  # noqa: E731
    pin = lambda k, p: _spot(widget, canvas, b, G.pin(d.elements[k], p)[0] - 0.3, G.pin(d.elements[k], p)[1])  # noqa: E731
    def drag(a, z):
        QTest.mousePress(widget, left, no, a)
        QTest.mouseMove(widget, (a + z) / 2)
        QTest.mouseMove(widget, z)
        QTest.mouseRelease(widget, left, no, z)
    drag(out("A"), pin(gate, 0))
    assert d.source_of(gate, 0) == "A"
    b.act("undo")
    drag(pin(gate, 0), out("A"))                            # al revés
    assert d.source_of(gate, 0) == "A"
    b.act("undo")
    e = d.elements[gate]
    drag(out("A"), _spot(widget, canvas, b, e["x"] + 2, e["y"] + 1.5))   # encima de la puerta: el pin libre
    assert d.source_of(gate, 0) == "A"
    b.act("undo")
    QTest.mouseClick(widget, left, no, out("A"))            # o con dos clics
    QTest.mouseClick(widget, left, no, pin(gate, 0))
    assert d.source_of(gate, 0) == "A"
    x = d.elements["A"]["x"]
    drag(_spot(widget, canvas, b, x + 1.5, d.elements["A"]["y"] + 1), _spot(widget, canvas, b, x + 1.5, d.elements["A"]["y"] - 2))
    assert d.elements["A"]["x"] == x and b.picked["id"] == "A" and b.ask["undo"]
    b.live(True)
    QTest.mouseClick(widget, left, no, _spot(widget, canvas, b, x + 1.5, d.elements["A"]["y"] + 1))
    assert b.board.live_inputs["A"] == 1
    QTest.mouseClick(widget, left, no, _spot(widget, canvas, b, x + 1.5, d.elements["A"]["y"] + 1))
    assert b.board.live_inputs["A"] == 0


def test_with_the_keyboard(screen):  # noqa: F811
    widget, b, canvas = _open(screen)
    b.new()
    canvas.forceActiveFocus()
    for key in (Qt.Key.Key_A, Qt.Key.Key_Return, Qt.Key.Key_Escape, Qt.Key.Key_Escape):
        QTest.keyClick(widget, key)
    assert list(_design(b).elements) == ["and1"]
    b.board.select(["and1"])
    x = _design(b).elements["and1"]["x"]
    QTest.keyClick(widget, Qt.Key.Key_Right)
    assert _design(b).elements["and1"]["x"] == x + 1
    QTest.keyClick(widget, Qt.Key.Key_Delete)
    assert not _design(b).elements
    b.example(0)
    b.live(True)
    b.board.select(["A"])
    QTest.keyClick(widget, Qt.Key.Key_Space)
    assert b.board.live_inputs["A"] == 1
    QTest.keyClick(widget, Qt.Key.Key_Delete)
    assert "A" in _design(b).elements
    QTest.keyClick(widget, Qt.Key.Key_Tab)                  # se puede salir
    assert not canvas.hasActiveFocus()


@pytest.mark.parametrize(("w", "look"), [(1440, {}), (800, {"mode": "dark"})])
def test_nothing_sticks_out(screen, w, look):  # noqa: F811
    widget, b, _canvas = _open(screen, w, 1000, **look)
    for i in range(len(b.parts["examples"])):
        b.example(i)
        for on in (False, True):
            b.live(on)
            if on:
                first = b.view["inputs"][0]
                b.give(first["id"], "1" if first["wide"] else "")
            else:
                b.act("all")
            _wait(b)
            assert not _overflowing(_page(widget)), (b.parts["examples"][i], on)
    b.live(False)
    b.add("=ALU")
    _wait(b)
    assert not _overflowing(_page(widget))


def test_the_list_of_pieces(screen):  # noqa: F811
    widget, b, _canvas = _open(screen)
    b.new()
    _click(widget, _all(widget, "drawMore")[0])
    QTest.qWait(250)
    _click(widget, _all(widget, "drawPart:=MUX")[0])
    assert [e.get("componente") for e in _design(b).elements.values()] == ["MUX"]
