# SPDX-License-Identifier: MIT
"""UI-8: la pantalla «Desde una gráfica»."""

from __future__ import annotations

import json
import math

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen, QPolygonF  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_math import _named  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_math import MathBridge  # noqa: E402
from academic_core.ui.qml_math_graph import EXAMPLE, MathGraphBridge  # noqa: E402


def _bridge():
    nav = qml_nav.Nav(core=None)
    b = MathGraphBridge(nav, MathBridge(nav))
    b.start()
    _wait(b)
    return b


def _do(b, name, *args):
    getattr(b, name)(*args)
    _wait(b)
    return b.view


def _at(x, y):
    return (100 + (x + 3) * 75) / 800, (560 - (y + 6) * 37) / 600


@pytest.fixture
def sheet(tmp_path):
    """Una captura con x² − 2x − 3 en azul y ejes en gris."""
    im = QImage(800, 600, QImage.Format.Format_ARGB32)
    im.fill(Qt.GlobalColor.transparent)
    with QPainter(im) as p:
        def spot(x, y):
            u, v = _at(x, y)
            return QPointF(u * 800, v * 600)
        p.setPen(QPen(QColor(90, 90, 90), 2))
        p.drawLine(spot(-3, 0), spot(5, 0))
        p.drawLine(spot(0, -6), spot(0, 8))
        p.setPen(QPen(QColor(30, 60, 160), 3))
        p.drawPolyline(QPolygonF([spot(x / 20, (x / 20) ** 2 - x / 10 - 3) for x in range(-40, 81)]))
    path = tmp_path / "captura.png"
    im.save(str(path))
    return path


def _calibrate(b, sheet):
    _do(b, "show", "photo")
    _do(b, "openPhoto", str(sheet))
    for p in ((-2, 0), (4, 0), (0, -4), (0, 6)):
        _do(b, "tap", *_at(*p))
    for i, text in enumerate(("-2", "4", "-4", "6")):
        _do(b, "value", i, text)


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("learn/math")
        QTest.qWait(50)
        maths, graph = (widget.rootContext().contextProperty(n) for n in ("maths", "mathgraph"))
        _wait(maths)
        maths.show("graph")
        QTest.qWait(50)
        _wait(graph)
        QTest.qWait(80)
        return widget, maths, graph
    return open_


def test_a_table_gives_a_function(qapp):
    b = _bridge()
    assert not b.view["ready"] and b.plot is None
    v = _do(b, "example")
    assert v["fits"][0]["family"] == "Exponencial" and v["read"] == "6 puntos" and {"name": "Constante de tiempo", "text": "1 ms"} in v["features"]
    b.ask("x", "1")
    b.ask("y", "hola")
    assert b.view["atX"] == "V ≈ 1,839 V" and b.view["atY"] == "Escribe un número."
    v = _do(b, "choose", "Lineal")
    assert v["fits"][v["chosen"]]["family"] == "Lineal" and "no describe bien" in v["warn"]
    assert b.copy() and QGuiApplication.clipboard().text().endswith("*x+4")
    v = _do(b, "write", "a;b;c\n1;1;9\n2;4;8\n3;9;7\n4;16;6\nx")
    assert v["columns"] == ["a", "b", "c"] and v["fits"][0]["tex"] == "x^{2}" and "la línea 6" in v["read"] and v["fits"][v["chosen"]]["first"]
    assert _do(b, "columns", 0, 2)["fits"][0]["tex"] == "-x + 10"
    assert _do(b, "columns", 1, 1)["y"] == 0                 # no puede ser la misma en los dos ejes


def test_a_file(qapp, tmp_path):
    b = _bridge()
    f = tmp_path / "datos.csv"
    f.write_bytes("tensión (V);I (mA)\n0,5;1\n1;2\n1,5;3\n".encode("latin-1"))
    v = _do(b, "openTable", str(f))
    assert v["columns"] == ["tensión (V)", "I (mA)"] and v["fits"][0]["tex"] == "2 x"
    b.openTable(str(tmp_path / "no.csv"))
    assert "No se ha podido abrir" in b.view["error"]
    f.write_bytes(b"1,2\n" * 600_000)
    b.openTable(str(f))
    assert "demasiado grande" in b.view["error"] and b.view["ready"]


def test_a_photo(qapp, sheet):
    b = _bridge()
    _calibrate(b, sheet)
    p = b.photo
    assert p["calibrated"] and p["ratio"] == 0.75 and [c["text"] for c in p["corners"]] == ["x₁", "x₂", "y₁", "y₂"]
    b.trace(True)
    v = _do(b, "tap", *_at(1, -4))
    assert v["fits"][0]["tex"] == "x^{2} - 2 x - 3" and v["count"] > 100 and b.photo["curve"] and not b.photo["tracing"]
    u, w = b.photo["curve"][0][40]
    x, y = 8 * (u * 800 - 100) / 600 - 3, (560 - w * 600) / 37 - 6
    assert y == pytest.approx(x * x - 2 * x - 3, abs=0.01)   # la curva se dibuja donde toca
    v = _do(b, "toTable")
    assert v["source"] == "table" and v["fits"][0]["family"] == "Cuadrática" and v["count"] > 100


def test_photo_points_by_hand(qapp, sheet):
    b = _bridge()
    _calibrate(b, sheet)
    for x in (-1, 0, 1, 2, 3):
        _do(b, "tap", *_at(x, x * x - 2 * x - 3))
    assert b.view["fits"][0]["tex"] == "x^{2} - 2 x - 3"
    assert _do(b, "tap", *_at(0, -3))["count"] == 4          # un toque encima lo quita
    assert _do(b, "undo")["count"] == 5
    assert _do(b, "clear", False)["count"] == 0 and b.photo["calibrated"]
    _do(b, "value", 1, "-2")
    assert "distintos" in b.photo["error"] and not b.photo["calibrated"]
    _do(b, "value", 1, "4")
    _do(b, "logarithmic", 0, True)
    assert "mayores que cero" in b.photo["error"]
    _do(b, "logarithmic", 0, False)
    b.trace(True)
    b.tap(0.02, 0.02)
    assert "no se distingue" in b.photo["error"]
    _do(b, "clear", True)
    assert b.photo["corners"] == [] and "x₁" in b.photo["step"]
    _do(b, "dropPhoto")
    assert b.photo["image"] == ""


def test_pasting(qapp, sheet, tmp_path):
    b = _bridge()
    b.show("photo")
    QGuiApplication.clipboard().setText("no es una imagen")
    b.paste()
    assert "no es una imagen" in b.photo["error"]
    QGuiApplication.clipboard().setImage(QImage(str(sheet)))
    _do(b, "paste")
    assert b.photo["image"] and not b.photo["error"]
    (tmp_path / "rota.png").write_bytes(b"PNG")
    b.openPhoto(str(tmp_path / "rota.png"))
    assert b.photo["error"] and b.photo["image"]             # la de antes sigue


def test_drawing(qapp):
    b = _bridge()
    _do(b, "show", "draw")
    v = _do(b, "draw", [[-2 + i / 5, 0.5 * (-2 + i / 5) ** 2 - 2] for i in range(21)])
    assert v["fits"][0]["tex"] == "0,5 x^{2} - 2" and b.board["curve"]
    assert _do(b, "draw", [[0, -2]])["count"] == 20
    assert _do(b, "undo")["count"] == 21
    assert _do(b, "draw", [[3, 2.5]])["count"] == 22 and _do(b, "draw", [[9, 0]])["count"] == 22
    b.axis(0, "7")
    assert "menor" in b.board["error"]
    _do(b, "axis", 0, "-10")
    assert b.board["words"][0] == "−10" and not b.board["error"]
    assert _do(b, "clear", False)["count"] == 0


def test_it_is_kept(qapp):
    b = _bridge()
    _do(b, "write", EXAMPLE)
    _do(b, "choose", "Cúbica")
    again = _bridge()
    assert again.view["text"] == EXAMPLE and again.view["fits"][again.view["chosen"]]["family"] == "Cúbica"
    good = json.loads(state_store.shell_settings().value(MathGraphBridge.KEY))
    for bad in ({"axes": [1, 0, 0, 1]}, {"drawn": [[1]]}, {"drawn": [[float("nan"), 1]]}, {"text": "1,2\n" * 30_000}, {"x": "a"}):
        state_store.shell_settings().setValue(MathGraphBridge.KEY, json.dumps(good | bad))
        assert _bridge().board["words"] == ["−5", "5", "−5", "5"]


def test_from_the_screen(opened):
    widget, maths, b = opened()
    _click(widget, _named(widget, "graphExample"))
    _wait(b)
    QTest.qWait(80)
    _click(widget, _named(widget, "graphFit:1"))
    _wait(b)
    assert b.view["chosen"] == 1
    _click(widget, _named(widget, "graphFit:0"))
    _wait(b)
    QTest.qWait(80)
    b.work(1)
    _wait(maths)
    assert maths.view["place"] == "desk" and maths.ask["op"] == "derivar" and maths.view["ready"]


def test_the_column_boxes_say_what_is_chosen(opened):
    widget, _maths, b = opened()
    b.write("a;b;c\n1;1;9\n2;4;8\n3;9;7")
    _wait(b)
    QTest.qWait(80)
    assert [_named(widget, f"graphColumn:{i}").property("currentIndex") for i in (0, 1)] == [0, 1]
    b.columns(0, 2)
    _wait(b)
    QTest.qWait(80)
    assert [_named(widget, f"graphColumn:{i}").property("currentIndex") for i in (0, 1)] == [0, 2]


def test_drawing_with_the_mouse_and_the_keyboard(opened):
    widget, _maths, b = opened()
    b.show("draw")
    _wait(b)
    QTest.qWait(80)
    paper = _named(widget, "graphPaper")
    o, w, h = paper.mapToScene(QPointF(0, 0)), paper.width(), paper.height()

    def spot(x, y):
        return QPoint(round(o.x() + (x + 5) / 10 * w), round(o.y() + (5 - y) / 10 * h))
    QTest.mousePress(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot(-3, -3))
    for i in range(1, 25):
        QTest.mouseMove(widget, spot(-3 + i / 4, -3 + i / 4))
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot(3, 3))
    _wait(b)
    assert b.view["fits"][0]["family"] == "Lineal" and b._found.fit.p[0] == pytest.approx(1, abs=0.03)
    b.clear(False)
    _wait(b)
    paper.forceActiveFocus()
    for _ in range(3):
        QTest.keyClick(widget, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClick(widget, Qt.Key.Key_Return)
        _wait(b)
    assert b.view["count"] == 3


def test_the_photo_with_the_keyboard(opened, sheet):
    widget, _maths, b = opened()
    b.show("photo")
    b.openPhoto(str(sheet))
    _wait(b)
    QTest.qWait(80)
    item = _named(widget, "photoSheet")
    item.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    QTest.qWait(30)
    assert _named(widget, "photoLens").isVisible()
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(b)
    assert b.photo["corners"][0]["u"] == pytest.approx(0.52)
    o = item.mapToScene(QPointF(item.width() / 4, item.height() / 2)).toPoint()
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, o)
    _wait(b)
    assert b.photo["corners"][1]["u"] == pytest.approx(0.25, abs=0.005)


@pytest.mark.parametrize("w", [640, 820, 1024, 1440])
@pytest.mark.parametrize("source", ["table", "photo", "draw"])
def test_nothing_overflows(opened, sheet, w, source):
    widget, _maths, b = opened(w, 900)
    if source == "photo":
        _calibrate(b, sheet)
        b.trace(True)
        _do(b, "tap", *_at(1, -4))
    elif source == "draw":
        _do(b, "show", "draw")
        _do(b, "draw", [[x / 5, 3 * math.exp(-x / 5) - 1] for x in range(20)])
    else:
        _do(b, "write", "tiempo (ms);Canal 1 (V);Canal 2 (V)\n" + "\n".join(f"{i / 10};{math.sin(i / 3)};{i}" for i in range(40)))
    b.ask("x", "12")
    QTest.qWait(100)
    assert b.view["ready"] and _overflowing(_page(widget)) == []


@pytest.mark.parametrize("theme", [{"mode": "dark"}, {"contrast": "high"}])
def test_other_themes(opened, sheet, theme):
    _widget, _maths, b = opened(**theme)
    _calibrate(b, sheet)
    for source in ("draw", "table"):
        _do(b, "show", source)
        QTest.qWait(50)
