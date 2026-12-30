# SPDX-License-Identifier: MIT
"""Los transistores CMOS dentro de «Lógica digital» (UI-11)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF, Qt, QThreadPool  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_cmos import SECTIONS, CmosBridge, _resize  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE, LogicPlaceBridge  # noqa: E402
from academic_core.ui.qml_logic_table import LogicTableBridge  # noqa: E402


def _bridge(nav) -> CmosBridge:
    place, table = LogicPlaceBridge(nav), LogicTableBridge(nav)
    return CmosBridge(nav, place, table)


@pytest.fixture
def gate(qapp, own_state):  # noqa: F811
    nav = qml_nav.Nav(core=None)
    b = _bridge(nav)
    b.start()
    _wait(b)
    yield b
    _wait(b)
    b.leave()
    QThreadPool.globalInstance().waitForDone(5000)
    QTest.qWait(20)


def _facts(b) -> dict[str, str]:
    return {f["name"]: f["value"] for f in b.view["facts"]}


def test_from_a_function_to_its_transistors(gate):
    assert gate.ask["ways"][0] == ["NAND y NAND", "8", "2"]
    gate.build(0)
    _wait(gate)
    assert _facts(gate) == {"F": "C' + A·B", "Transistores": "8"} and gate.ask["way"] == 0 and gate.ask["example"] == -1
    gate.want("A·B +")
    assert gate.ask["refused"] and "Línea" not in gate.ask["refused"] and not gate.ask["ways"]
    gate.want("DATO")
    assert not gate.ask["refused"]
    gate.want("Y = A'")
    assert gate.ask["ways"][0][1] == "2"


def test_what_conducts(gate):
    gate.example(1)
    _wait(gate)
    stage = gate.plot["stages"][0]
    assert stage["value"] == "1" and stage["hotP"] == ["0", "1"] and not stage["hotN"]
    gate.flip("A")
    assert gate.plot["stages"][0]["hotP"] == ["1"] and gate.view["now"] == 2
    gate.tap("F", "n", "1", "B")                            # sobre un transistor
    stage = gate.plot["stages"][0]
    assert stage["value"] == "0" and stage["hotN"] == ["0", "1"] and gate.view["now"] == 3
    gate.row(0)
    assert gate.view["inputs"] == [{"id": "A", "value": 0}, {"id": "B", "value": 0}]


def test_a_latch_remembers(gate):
    gate.example(7)
    _wait(gate)
    assert _facts(gate)["Q"] == "D si CLK = 1; si no, guarda lo que tenía"
    for name in ("D", "CLK", "CLK", "D"):
        gate.flip(name)
    assert gate.plot["values"]["Q"] == 1 and any("guarda la carga" in s for s in gate.view["states"])
    gate.section("waves")
    rows = {r["name"]: r["runs"] for r in gate.waves["rows"]}
    assert rows["a"][0][2] == "Z" and rows["Q"][0][2] == "X" and len(rows["Q"]) > 2
    gate.draw(1, 0)                                         # CLK a 1 en el primer tramo
    assert {r["name"]: r["runs"] for r in gate.waves["rows"]}["Q"][0][2] == "0"
    gate.example(6)
    _wait(gate)
    assert _facts(gate)["F"] == "A si E = 1; si no, nadie la mueve (Z)"


def test_an_official_exam_on_the_screen(gate):
    """QT24 P1 b: oficial, 12,4 ns. Los demás, en ``test_cmos_examenes_oficiales``."""
    gate.write("entradas: D, N, E1, E0\nX = D'\nY = (X·(N + E1·E0))'\nA = Y' [C=5p]")
    for k, v in dict(vdd="3,3", rsn="4k", rsp="12k", cox="100f", ln="1", lp="1", wn="2", wp="6").items():
        gate.put(k, v)
    _wait(gate)
    gate.section("delay")
    for side, bits in enumerate(("0011", "0000")):
        for x, bit in zip(gate.view["pair"][side], bits):
            if x["value"] != int(bit):
                gate.side(side, x["id"])
    tile = gate.view["tiles"][0]
    assert tile["value"] == "12,4 ns" and tile["note"] == "(3/2)·R_P·C_Y + R_N·C_A" and [s[0] for s in gate.view["steps"]] == ["Y", "A"]
    gate.section("power")
    gate.put("f", "100k")
    _wait(gate)
    gate.worstPower()
    assert gate.view["burnt"] == "El peor caso, 7,187 µW" and gate.view["tiles"][0]["value"] == "7,187 µW"


def test_the_worst_delay(gate):
    gate.example(3)
    _wait(gate)
    gate.section("delay")
    worst = gate.view["worst"]
    assert [w["up"] for w in worst] == [0, 1]
    for w in worst:
        gate.worst(w["node"], w["up"])
        assert gate.view["tiles"][0]["value"] in w["text"] and gate.view["steps"][0][1] == ("sube" if w["up"] else "baja")
    gate.swap()
    assert gate.view["steps"][0][1] == "baja"


def test_sizes_go_to_the_text(gate):
    gate.example(1)
    _wait(gate)
    gate.section("size")
    assert gate.view["sizes"] == [["F", "2", "2", "2", "1", "2", "4 / 4"]] and not gate.view["can"]
    gate.example(2)
    _wait(gate)
    assert gate.view["sizes"][0][-2:] == ["8", "2 / 8"] and gate.view["can"] == ["F"]
    gate.equal("F")
    _wait(gate)
    assert gate.ask["text"] == "F = (A + B)' [C=50f WP=8]" and not gate.view["can"]
    assert _resize("X = A'\nF = X' [WP=2, C=1p]\nG = F'", "F", 2.5) == "X = A'\nF = X' [WP=2.5, C=1p]\nG = F'"
    assert _resize("F = A'", "F", 3) == "F = A' [WP=3]"


def test_completing_a_network(gate):
    gate.example(3)
    _wait(gate)
    gate.section("hand")
    h = gate.view["hand"]
    assert (h["node"], h["net"], h["drawn"]) == ("F", "p", False) and gate.plot["stages"][0]["hide"] == "p"
    gate.net("C + A·B")
    gate.judge()
    assert not gate.view["hand"]["good"] and "cortocircuito" in gate.view["hand"]["said"]
    gate.judged()
    stage = gate.plot["stages"][0]
    assert stage["value"] == "X" and stage["hotN"] and stage["hotP"]
    gate.net("")
    for how, name in (("g", "A"), ("p", "B"), ("s", "C")):
        gate.add(how, name)
    assert gate.view["hand"]["text"] == "(A + B)·C"
    gate.judge()
    assert gate.view["hand"]["good"]
    seen = []                                               # sin ratón: de uno en uno, y tras el último ninguno
    for _ in range(4):
        gate.following()
        seen.append(gate._spot.get("path"))
    assert seen == ["0.0", "0.1", "1", None]
    gate.tap("F", "p", "0.1", "B")
    assert gate.view["hand"]["picked"]
    gate.add("x", "")
    assert gate.view["hand"]["text"] == "A·C" and not gate.view["hand"]["good"]
    gate.tap("F", "p", "0", "A")
    gate.add("p", "B")
    assert gate.view["hand"]["text"] == "(A + B)·C"
    gate.net("A·Z")
    assert "Z" in gate.view["hand"]["said"]
    gate.solve()
    gate.judge()
    assert gate.view["hand"]["good"]
    gate.hide("F", "n")
    assert gate.plot["stages"][0]["hide"] == "n"


def test_a_mistake_is_explained_and_nothing_breaks(gate):
    gate.write("F = (A·")
    while gate.busy or gate._stale:
        QTest.qWait(10)
    assert gate.ask["error"].startswith("Línea 1") and gate.view["ready"]
    gate.write("F = (A·B)'")
    _wait(gate)
    assert not gate.ask["error"]
    gate.put("wn", "0")
    while gate.busy or gate._stale:
        QTest.qWait(10)
    assert "W_N" in gate.ask["error"]
    gate.put("wn", "2")
    _wait(gate)
    for text in ("A = (E·C)'\nB = A'\nC = B'", "Q = (S·P)'\nP = (R·Q)'", "a = TG(D, EN)", "F = (A+B+C+D+E+G)'"):
        gate.write(text)
        _wait(gate)
        for s, _t in SECTIONS:
            gate.section(s)
            assert gate.view["ready"] and isinstance(gate.plot["stages"], list) and gate.waves is not None


def test_it_is_kept_and_goes_to_the_table(gate):
    gate.example(4)
    gate.section("power")
    _wait(gate)
    again = _bridge(gate.nav)
    assert again.ask["example"] == 4 and again.ask["now"] == "power" and again.ask["text"] == gate.ask["text"]
    gate.toTable("F")
    assert gate.place.place == "table"
    _wait(gate.table)
    assert "F = " in gate.table._text


# -- la pantalla

def _open(screen, w=1440, h=1500, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("cmos")
    nav.go(ROUTE)
    b = context.contextProperty("cmos")
    _wait(b)
    QTest.qWait(60)
    return widget, b


def test_a_transistor_with_the_mouse(screen):  # noqa: F811
    widget, b = _open(screen)
    b.example(1)
    _wait(b)
    item = _all(widget, "cmosDrawing")[0]
    item._place()
    rect = next(r for r, node, net, path, name in item._spots if (net, name) == ("n", "B"))
    at = item.mapToScene(QPointF(14 + rect.center().x() * item._scale, 14 + rect.center().y() * item._scale)).toPoint()
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    assert b.view["inputs"][1] == {"id": "B", "value": 1}
    assert item.under(0, 0)["hit"] is False


def test_the_buttons(screen):  # noqa: F811
    widget, b = _open(screen, 1440, 2000)
    _click(widget, _all(widget, "cmosTry:0")[0])
    _wait(b)
    _click(widget, _all(widget, "cmosBit:A")[0])
    assert b.view["inputs"][0]["value"] == 1
    b.section("waves")
    QTest.qWait(50)
    wave = _all(widget, "cmosWaves")[0]
    before = b.waves["rows"][0]["runs"]
    wave.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_Right)
    QTest.keyClick(widget, Qt.Key.Key_Space)
    assert b.waves["rows"][0]["runs"] != before
    b.section("see")
    QTest.qWait(80)
    _click(widget, _all(widget, "cmosInverter")[0])
    assert b.nav.current == "engineering/devices"


@pytest.mark.parametrize(("w", "look"), [(1440, {}), (800, {"mode": "dark"})])
def test_nothing_sticks_out(screen, w, look):  # noqa: F811
    widget, b = _open(screen, w, 1000, **look)
    for i in range(len(b.ask["examples"])):
        b.example(i)
        _wait(b)
        for s, _t in SECTIONS:
            b.section(s)
            QTest.qWait(20)
            assert not _overflowing(_page(widget)), (b.ask["examples"][i], s)


def test_a_ring_oscillates(gate):
    gate.example(8)
    _wait(gate)
    assert _facts(gate)["V3"] == "oscila si EN = 1; si no, 1"
    gate.flip("EN")
    assert any("oscila" in s for s in gate.view["states"])
    assert gate.plot["stages"][0]["value"] == "" and gate.plot["values"] == {"EN": 1}
    gate.section("delay")
    assert [t["name"] for t in gate.view["tiles"]] == ["Periodo", "Frecuencia", "Potencia dinámica"] and len(gate.view["steps"]) == 6
    runs = gate.waves["rows"][0]["runs"]
    assert runs[0][0] == 0 and runs[-1][1] == 2 and all(a[1] == b[0] and a[2] != b[2] for a, b in zip(runs, runs[1:]))
    gate.section("power")
    assert "oscila" in gate.view["warn"][0] and "tiles" not in gate.view and "burnt" not in gate.view
    gate.section("delay")
    gate.swap()
    assert "punto de partida" in gate.view["warn"][0]
    gate.swap()
    gate.side(1, "EN")
    assert not gate.waves["rows"]
    gate.write("V1 = V3'\nV2 = V1'\nV3 = V2'")              # sin entradas
    _wait(gate)
    assert _facts(gate)["V3"] == "oscila"
    for s, _t in SECTIONS:
        gate.section(s)
        assert gate.view["ready"] and gate.plot["stages"]
    gate.section("waves")
    assert len(gate.waves["rows"]) == 3
