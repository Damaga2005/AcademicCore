# SPDX-License-Identifier: MIT
"""AcFolderCard en su pantalla de prueba (0, 1 y 4 archivos): el abanico, sin animaciones, los colores que llevan texto, y las miniaturas."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMimeData, QPoint, QPointF, Qt, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QColor, QDragEnterEvent, QDragLeaveEvent, QDropEvent, QImage, QPainter, QPdfWriter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_theme_contrast import ratio  # noqa: E402

from academic_core.ui import qml_base, theme  # noqa: E402
from academic_core.ui.qml_covers import SIZE, cover  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import qml_folder_preview as P  # noqa: E402

OPEN = [-8, -2.67, 2.67, 8]


@pytest.fixture
def preview(qapp):
    messages, made = [], []
    previous = qInstallMessageHandler(lambda _t, _c, m: messages.append(m))

    def build(mode="light", contrast="normal"):
        widget = P.build(mode, [], contrast)
        widget.show()
        QTest.qWait(60)
        made.append(widget)
        return widget, P.cards(widget)
    yield build
    problems = [m for m in messages if ".qml" in m]
    for widget in made:
        widget.close()
    qInstallMessageHandler(previous)
    assert not problems, problems[:5]


def _walk(item):
    for child in item.childItems():
        yield child
        yield from _walk(child)


def _sheets(card):
    return [i for i in _walk(card) if i.objectName() == "folderSheet"]


def _turns(card):
    return [round(i.rotation(), 2) for i in _sheets(card)]


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("contrast", ["normal", "high"])
def test_none_one_and_four(preview, mode, contrast):
    _widget, cards = preview(mode, contrast)
    assert [len(_sheets(c)) for c in cards] == [0, 1, 4]
    assert {(c.width(), c.height() - c.property("head")) for c in cards} == {(220, 160)}
    assert next(i for i in _walk(cards[0]) if i.objectName() == "folderEmpty").isVisible()


def test_the_mouse_opens_the_fan_and_leaving_closes_it(preview):
    widget, cards = preview()
    P.point(widget, QPoint(4, 4))
    QTest.qWait(300)
    card = cards[2]
    assert _turns(card) == [0, 0, 0, 0] and all(i.y() > 0 for i in _sheets(card))
    P.point(widget, card.mapToScene(QPointF(110, 150)).toPoint())
    QTest.qWait(400)
    assert _turns(card) == OPEN and all(i.y() < 0 for i in _sheets(card)) and _turns(cards[1]) == [0]
    P.point(widget, QPoint(4, 4))
    QTest.qWait(400)
    assert _turns(card) == [0, 0, 0, 0]


@pytest.mark.parametrize("opened", [False, True])
def test_no_sheet_comes_out_below(preview, opened):
    _widget, cards = preview()
    if opened:
        cards[2].forceActiveFocus(Qt.TabFocusReason)
        QTest.qWait(400)
    for i in _sheets(cards[2]):
        assert max(i.mapToItem(cards[2], QPointF(x, i.height())).y() for x in (0, i.width())) < cards[2].height()


def test_with_the_keyboard_and_without_motion(preview):
    widget, cards = preview()
    qml_base.apply_theme("light", animated=False)
    heard = []
    cards[2].clicked.connect(lambda: heard.append(1))
    cards[2].forceActiveFocus(Qt.TabFocusReason)
    assert _turns(cards[2]) == OPEN                                   # al momento
    widget.activateWindow()
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.keyClick(widget, Qt.Key_Space)
    assert heard == [1, 1]
    qml_base.apply_theme("light")


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("contrast", ["normal", "high"])
def test_every_text_can_be_read(mode, contrast):
    t = theme.tokens_qml(mode, contrast)
    pairs = [(t.ink, t.card), (t.secondary, t.card)] + [(getattr(t, f"{s}_bg"), getattr(t, f"{s}_ink")) for s in ("success", "info", "idle")]
    assert min(ratio(a, b) for a, b in pairs) >= 4.5


def _page(draw) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pdf = QPdfWriter(buffer)
    p = QPainter(pdf)
    draw(p)
    p.end()
    buffer.close()
    return bytes(data)


def test_a_real_page_a_blank_one_and_a_damaged_one(qapp):
    good = cover(P.sample_pdf("Tema", ["uno"], "#2B4C9B"), "a.PDF")
    assert good.image.size() == SIZE and len(good.colors) == 3
    assert good.image.pixelColor(0, 0).alpha() == 0 and good.image.pixelColor(SIZE.width() // 2, 20).blue() > 100      # esquina redonda; la banda azul
    for raw, name in ((_page(lambda p: None), "blanco.pdf"), (b"%PDF-1.4 roto", "roto.pdf"), (b"", "vacio.png"), (b"hola", "a.txt")):
        assert cover(raw, name).image.isNull(), name                    # y entonces se pinta una portada con su nombre


def test_the_paper_does_not_wash_the_colour_out(qapp):
    blue = QColor(cover(P.sample_pdf("Tema", ["uno"], "#2B4C9B"), "a.pdf").colors[1])
    assert blue.blue() - blue.red() > 70 and blue.lightness() < 140


def test_a_page_of_plain_text_gives_no_colour(qapp):
    def text(p):
        for n in range(12):
            p.drawText(200, 600 + 500 * n, "Toda señal periódica se puede escribir como una suma de senos y cosenos")
    made = cover(_page(text), "a.pdf")
    assert not made.image.isNull() and made.colors == []


def test_a_tall_or_tiny_picture_fills_the_sheet(qapp):
    for w, h in ((40, 900), (900, 40), (3, 3)):
        image = QImage(w, h, QImage.Format.Format_RGB32)
        for x in range(w):
            for y in range(h):
                image.setPixel(x, y, 0xFF2040 if (x + y) % 2 else 0x20FF40)
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        made = cover(bytes(data), "a.png")
        assert made.image.isNull() or made.image.size() == SIZE


def test_a_long_name_takes_two_lines_and_the_colour_ends_above_it(preview):
    widget, cards = preview()
    before = cards[2].property("calm")
    cards[2].setProperty("text", "Fundamentos de Ingeniería Electrónica y Comunicaciones por Satélite")
    QTest.qWait(50)
    words = next(i for i in _walk(cards[2]) if i.property("text") == cards[2].property("text") and i.property("lineCount"))
    assert words.property("lineCount") == 2 and words.property("truncated")
    top = words.mapToItem(cards[2], QPointF(0, 0)).y() - cards[2].property("head") - 46        # desde el borde del frente
    assert cards[2].property("calm") * 114 <= top and cards[2].property("calm") < before


def _drag(widget, kind, at, urls):
    """Lo que manda el sistema al arrastrar desde el explorador de archivos."""
    mime = QMimeData()
    if urls is None:
        mime.setText("solo texto")
    else:
        mime.setUrls([QUrl(u) for u in urls])
    where = at if kind is not QDropEvent else QPointF(at)
    event = kind(where, Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, event)
    return event


def _label(card, text):
    return any(i.property("text") == text and i.isVisible() for i in _walk(card))


@pytest.mark.parametrize("animated", [True, False])
def test_files_dropped_on_a_folder(preview, animated):
    widget, cards = preview()
    qml_base.apply_theme("light", animated=animated)
    card, heard = cards[2], []
    card.filesDropped.connect(lambda urls: heard.append([QUrl(u).fileName() for u in (urls.toVariant() if hasattr(urls, "toVariant") else urls)]))
    at = card.mapToScene(QPointF(110, 120)).toPoint()
    _drag(widget, QDragEnterEvent, at, ["file:///x/Tema%204.pdf"])
    assert not card.property("dragging")                            # sin `takesFiles` no se deja
    card.setProperty("takesFiles", True)
    for nothing in (None, []):                                       # un texto, o una lista vacía
        _drag(widget, QDragEnterEvent, at, nothing)
        assert not card.property("dragging")
        QApplication.sendEvent(widget, QDragLeaveEvent())
    _drag(widget, QDragEnterEvent, at, ["file:///x/Tema%204.pdf"])
    QTest.qWait(300)
    assert card.property("dragging") and _turns(card) == OPEN and _label(card, "Suelta para guardar aquí")
    QApplication.sendEvent(widget, QDragLeaveEvent())
    QTest.qWait(300)
    assert not card.property("open") and heard == []
    _drag(widget, QDragEnterEvent, at, ["file:///x/Tema%204.pdf"])
    dropped = _drag(widget, QDropEvent, at, ["file:///x/Tema%204.pdf"])
    assert heard == [["Tema 4.pdf"]] and dropped.dropAction() == Qt.DropAction.CopyAction
    falling, done = (next(i for i in _walk(card) if i.objectName() == n) for n in ("folderFalling", "folderDone"))
    assert falling.isVisible() is animated and (not animated or _label(card, "Tema 4.pdf"))
    QTest.qWait(700)
    assert not card.property("open") and not falling.isVisible() and not done.isVisible()
    card.metaObject().invokeMethod(card, "confirm")
    QTest.qWait(300)
    assert done.isVisible() and card.property("hop") == 0
    QTest.qWait(1700)
    assert not done.isVisible()
    qml_base.apply_theme("light")
