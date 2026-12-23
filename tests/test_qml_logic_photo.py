# SPDX-License-Identifier: MIT
"""«Desde una foto» dentro de «Lógica digital» (UI-11). Lo que lee de verdad usa OpenCV y Tesseract; lo demás, no."""

from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import logic_photo as P  # noqa: E402
from academic_core.application.logic_drawing import from_text  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402

NEEDED = "tesseract" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture
def vision():
    missing = P.missing()
    if missing and not NEEDED:
        pytest.skip("; ".join(missing))
    assert not missing


def _wait(b, limit=60_000):
    for _ in range(limit // 10):
        if not b.busy:
            return
        QTest.qWait(10)
    raise AssertionError("no acaba")


def _open(screen, w=1440, h=1500, **look):  # noqa: F811
    widget, nav = screen("home", w, h, **look)
    context = widget.rootContext()
    context.contextProperty("logic").go("photo")
    nav.go(ROUTE)
    b = context.contextProperty("logicphoto")
    while b._probe.busy:
        QTest.qWait(10)
    QTest.qWait(40)
    return widget, b


def _blank(tmp_path, name="blank.png", w=400, h=200) -> str:
    image = QImage(w, h, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    with QPainter(image) as p:
        p.fillRect(100, 50, 60, 40, QColor("black"))
    path = str(tmp_path / name)
    image.save(path)
    return path


def _circuit(tmp_path, text: str, exact: bool) -> str:
    from academic_core.application.digital_marca_imagen import incrustar_png
    from academic_core.ui.digital_imagen import esquema_png
    from academic_core.ui.digital_orden import ordenar

    d = from_text(text)
    ordenar(d)
    raw = esquema_png(d, 2, "ansi")
    path = tmp_path / "circuit.png"
    if exact:
        path.write_bytes(incrustar_png(raw, d))
    else:
        QImage.fromData(raw).save(str(path))
    return str(path)


def _have(b, kind, text="", grid=()):
    """Una lectura puesta a mano: para probar lo que viene después sin OCR."""
    b._kind = kind
    b._have(P.Read(kind, text, grid, notes=(("warn", "Una duda."),)))


def test_the_picture_is_fixed_and_undone(screen, tmp_path, vision):  # noqa: F811
    widget, b = _open(screen)
    b.open(_blank(tmp_path))
    assert b.view["size"] == "400 × 200"
    b.tool("crop")
    b.crop(0.2, 0.2, 0.5, 0.6)
    _wait(b)
    assert b.view["size"] == "120 × 80" and b.view["undo"] and not b.view["tool"]
    b.turn()
    assert b.view["size"] == "80 × 120"
    b.undo()
    b.undo()
    assert b.view["size"] == "400 × 200" and not b.view["undo"]
    b.tool("crop")
    b.crop(0.2, 0.2, 0.201, 0.6)
    assert "pequeño" in b.view["said"]
    b.tool("paper")
    for u, v in ((0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)):
        b.tap(u, v)
    _wait(b)
    assert abs(int(b.view["size"].split(" × ")[0]) - 320) <= 2
    b.findPaper()
    _wait(b)
    assert b.view["said"]
    b.drop()
    assert not b.view["image"]


def test_cropping_with_the_mouse_and_the_keyboard(screen, tmp_path, vision):  # noqa: F811
    widget, b = _open(screen)
    b.open(_blank(tmp_path))
    QTest.qWait(60)
    _click(widget, _all(widget, "logicPhotoCrop")[0])
    sheet = _all(widget, "logicPhotoSheet")[0]
    at = lambda u, v: sheet.mapToScene(QPoint(round(u * sheet.width()), round(v * sheet.height()))).toPoint()  # noqa: E731
    QTest.mousePress(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(0.25, 0.25))
    QTest.mouseMove(widget, at(0.5, 0.5))
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at(0.75, 0.75))
    _wait(b)
    w, h = map(int, b.view["size"].split(" × "))
    assert abs(w - 200) <= 3 and abs(h - 100) <= 3
    b.tool("crop")
    QTest.qWait(30)
    sheet.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QTest.keyClick(widget, Qt.Key.Key_Right)
    assert len(b.view["marks"]) == 1


def test_what_is_not_a_picture(screen, tmp_path):  # noqa: F811
    _widget, b = _open(screen)
    (tmp_path / "x.png").write_text("hola")
    b.open(str(tmp_path / "x.png"))
    assert "no es una imagen" in b.view["said"] and not b.view["image"]
    b.open(str(tmp_path / "nada.png"))
    assert "No se ha podido" in b.view["said"]
    b.read()
    b.trace()
    assert not b.busy


def test_a_drawing_of_ours_comes_back_exact(screen, tmp_path):  # noqa: F811
    widget, b = _open(screen)
    b.open(_circuit(tmp_path, "Y = (A·B)' + C", True))
    b.read()
    _wait(b)
    assert b.view["exact"] and b.view["draws"]
    b.toDraw()
    draw = widget.rootContext().contextProperty("logicdraw")
    assert b.place.place == "draw" and draw.board.design.evaluar({"A": 1, "B": 1, "C": 0})["Y"] == 0
    path = str(tmp_path / "again.png")
    draw.saveTo(path, "png")                                # y lo que se guarda desde el logigrama, también
    assert P.look(b"", open(path, "rb").read(), "tabla").design.to_json() == draw.board.design.to_json()
    draw.saveTo(str(tmp_path / "again.svg"), "svg")
    assert P.look(b"", (tmp_path / "again.svg").read_bytes(), "tabla").design is not None


def test_a_circuit_is_really_read(screen, tmp_path, vision):  # noqa: F811
    widget, b = _open(screen)
    b.open(_circuit(tmp_path, "Y = (A·B)' + C\nZ = B ⊕ C", False))
    _click(widget, _all(widget, "logicPhotoRead")[0])
    assert b.view["reading"]
    _wait(b)
    v = b.view
    assert not v["exact"] and not v["wrong"] and v["boxes"] and [o["id"] for o in v["outs"]] == ["Y", "Z"]
    b.compare("(A·B)' + C")
    assert b.view["good"]
    b.out("Z")
    b.compare("B + C")
    assert not b.view["good"] and "distinto" in b.view["verdict"]
    b.toTable()
    assert b.place.place == "table" and "Y = " in b.table._text and "Z = " in b.table._text


def test_reading_can_be_stopped(screen, tmp_path, vision):  # noqa: F811
    _widget, b = _open(screen)
    b.open(_circuit(tmp_path, "Y = (A·B)' + C\nZ = B ⊕ C", False))
    b.read()
    b.halt()
    _wait(b)
    assert b.view["said"] == "Lectura parada." and not b.view["read"]


def test_correcting_what_was_read(screen, tmp_path):  # noqa: F811
    widget, b = _open(screen)
    b.open(_blank(tmp_path))
    _have(b, "tabla", grid=(("A", "B", "F"), ("0", "0", "0"), ("0", "1", "7"), ("1", "0", "1"), ("1", "1", "1")))
    QTest.qWait(50)
    assert b.view["wrong"] and not b.view["draws"]
    cell = _all(widget, "logicPhotoCell:2:2")[0]
    cell.forceActiveFocus()
    cell.setProperty("text", "X")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    assert not b.view["wrong"] and b.view["outs"][0]["text"] == "Σm(2,3) + d(1)"
    b.toDraw()
    assert b.place.place == "draw"
    b.place.go("photo")
    _have(b, "expresion", "F = A + ¥")
    assert b.view["wrong"]
    b.write("F = A + B'")
    assert b.view["outs"][0]["text"] == "A + B'" and len(b.view["rows"]) == 4
    _have(b, "cronograma", "CLK,D\n0,0\n1,0\n0,1\n1,1\n")
    b.toWaves()
    waves = widget.rootContext().contextProperty("logicwaves")
    assert b.place.place == "waves" and waves._file_name == "Leído de una foto"
    while waves.busy or waves._stale:
        QTest.qWait(10)
    assert list(waves._found.tracks) == ["CLK", "D"]


def test_tracing_a_photo(screen, tmp_path):  # noqa: F811
    widget, b = _open(screen)
    b.open(_blank(tmp_path))
    b.trace()
    QTest.qWait(80)
    draw = widget.rootContext().contextProperty("logicdraw")
    board = draw.board
    assert b.place.place == "draw" and draw.view["photo"] and not board.design.elements
    assert board._px(board.photo_wide, 0).x() <= board.width() and board._px(0, 0).x() >= 0      # se ve entera
    wide = board.photo_wide
    _click(widget, _all(widget, "drawPhoto:bigger")[0])
    assert board.photo_wide > wide
    draw.add("AND")
    assert draw.view["photo"]
    _click(widget, _all(widget, "drawPhoto:off")[0])
    assert not draw.view["photo"] and board.design.elements


@pytest.mark.parametrize(("w", "look"), [(1440, {}), (800, {"mode": "dark"})])
def test_nothing_sticks_out(screen, tmp_path, w, look):  # noqa: F811
    widget, b = _open(screen, w, 1000, **look)
    b.open(_blank(tmp_path))
    for kind, text, grid in (("", "", ()), ("esquema", "G1 = NAND(A, B)\nY = G1", ()), ("esquema", "Q = DFF(D, CLK)\nY = Q", ()), ("tabla", "", (("A", "B", "F"), ("0", "0", "0"), ("0", "1", "1"), ("1", "0", "1"), ("1", "1", "1"))),
                             ("karnaugh", "", (("AB C", "00", "01", "11", "10"), ("0", "0", "1", "1", "0"), ("1", "0", "0", "X", "1"))), ("diagrama_estados", "tipo: moore\nentradas: X\nsalidas: Z\ninicial: S0\nS0 | S0 S1 | 0\nS1 | S0 S1 | 1", ())):
        if kind:
            _have(b, kind, text, grid)
            assert not b.view["wrong"], b.view["wrong"]
        QTest.qWait(40)
        assert not _overflowing(_page(widget)), kind
