# SPDX-License-Identifier: MIT
"""Una figura de las pantallas (la de ``AcPlot``), dibujada en una imagen para un documento: siempre con el tema claro.

La geometría es la misma ``scene`` que pinta ``qml/AcPlot.qml``."""

from __future__ import annotations

import math

from PySide6.QtCore import QBuffer, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPolygonF

from . import theme
from .qml_plot import PlotModel

WIDTH, HEIGHT, SHARP = 640, 340, 3
_DASH = {"discontinua": [4, 2], "punteada": [1, 2]}


def _mark(p: QPainter, x: float, y: float, kind: str) -> None:
    if kind == "cross":
        p.drawLine(QPointF(x - 4, y - 4), QPointF(x + 4, y + 4))
        p.drawLine(QPointF(x - 4, y + 4), QPointF(x + 4, y - 4))
    else:
        r = 5 if kind == "circle" else 2.5
        p.drawEllipse(QPointF(x, y), r, r)


def png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def _scene(figure, options: dict | None, width: int, height: int) -> dict:
    """Lo que hay que pintar, o nada."""
    if not figure:
        return {}
    model = PlotModel()
    model.figure = figure
    if options:
        model.options = options
    model.resize(width, height)
    return {} if (s := model.scene)["empty"] else s


def _color(name: str) -> QColor:
    tokens = theme.tokens_de("light")
    return QColor(tokens.series[int(name[6:]) % len(tokens.series)] if name.startswith("series") else getattr(tokens, name, name))


def paint(p: QPainter, figure, options: dict | None = None, width: int = WIDTH, height: int = HEIGHT) -> None:
    """La figura, con el ``painter`` ya puesto en su esquina; si está vacía, nada."""
    if s := _scene(figure, options, width, height):
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(s["pad"], 0)
        _paint(p, s, _color, width)
        p.restore()


def png(figure, options: dict | None = None, width: int = WIDTH, height: int = HEIGHT) -> bytes:
    """Vacío si no hay nada que dibujar."""
    if not (s := _scene(figure, options, width, height)):
        return b""
    image = QImage(width * SHARP, height * SHARP, QImage.Format.Format_RGB32)
    image.fill(_color("card"))
    p = QPainter(image)
    try:
        p.scale(SHARP, SHARP)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(s["pad"], 0)
        _paint(p, s, _color, width)
    finally:
        p.end()
    return png_bytes(image)


def _paint(p: QPainter, s: dict, color, width: int) -> None:
    x0, y0, x1, y1 = s["rect"]
    font = QFont(p.font())
    font.setPixelSize(11)
    p.setFont(font)
    size = QFontMetricsF(font).horizontalAdvance

    def words(x: float, y: float, text: str, align: float = 0.0) -> None:       # align: 0 a la izquierda, 0,5 centrado, 1 a la derecha
        p.drawText(QPointF(x - align * size(text), y), text)

    def turned(text: str, x: float, angle: float) -> None:
        p.save()
        p.translate(x, (y0 + y1) / 2)
        p.rotate(angle)
        words(0, 0, text, 0.5)
        p.restore()

    p.setPen(QPen(color("hairline"), 1))
    for y, _t in s["ticksLeft"]:
        p.drawLine(QPointF(x0, y), QPointF(x1, y))
    p.setPen(QPen(color("tertiary"), 1))
    if s["zeroLineY"] >= 0:
        p.drawLine(QPointF(x0, s["zeroLineY"]), QPointF(x1, s["zeroLineY"]))
    if s["zeroLineX"] >= 0:
        p.drawLine(QPointF(s["zeroLineX"], y0), QPointF(s["zeroLineX"], y1))
    p.setPen(color("secondary"))
    edge = width - s["pad"] - 1
    for x, t in s["ticksX"]:
        words(min(x + size(t) / 2, edge), y1 + 16, t, 1)
    for y, t in s["ticksLeft"]:
        words(x0 - 6, y + 4, t, 1)
    for y, t in s["ticksRight"]:
        words(x1 + 6, y + 4, t)
    if s["labelX"]:
        words((x0 + x1) / 2, y1 + 32, s["labelX"], 0.5)
    if s["labelLeft"]:
        turned(s["labelLeft"], 12, -90)
    if s["labelRight"]:
        turned(s["labelRight"], width - s["pad"] - 8, 90)

    p.save()
    p.setClipRect(QRectF(x0, y0, x1 - x0, y1 - y0))
    for c in s["curves"]:
        ink = color(c["color"])
        pen = QPen(ink, 2)
        if c["style"] in _DASH:
            pen.setDashPattern(_DASH[c["style"]])
        p.setPen(pen)
        for points in c["lines"]:
            line = QPolygonF([QPointF(*q) for q in points])
            if c["fill"] and len(points) > 2:
                area = QPainterPath()
                area.addPolygon(line)
                soft = QColor(ink)
                soft.setAlphaF(0.2)
                p.fillPath(area, soft)
            if len(points) > 1:
                p.drawPolyline(line)
        for x, y in c["points"]:
            if c["mark"] == "stem":
                p.drawLine(QPointF(x, s["zero"]), QPointF(x, y))
                p.setBrush(QBrush(ink))
            _mark(p, x, y, c["mark"])
            p.setBrush(Qt.BrushStyle.NoBrush)
        for x, low, high in c["columns"]:
            p.fillRect(QRectF(x, math.floor(low), 1, math.floor(high) - math.floor(low) + 1), ink)
    for x, y, t in s["texts"]:
        wide = size(t) + 4
        p.fillRect(QRectF(x - wide / 2, y - 7, wide, 13), color("card"))
        p.setPen(color("secondary"))
        words(x, y + 4, t, 0.5)
    p.restore()

    for e in s["legend"]:
        pen = QPen(color(e["color"]), 2)
        if e["style"] in _DASH:
            pen.setDashPattern(_DASH[e["style"]])
        p.setPen(pen)
        if e["style"] == "puntos":
            _mark(p, e["x"] + 10, e["y"], e["mark"])
        else:
            p.drawLine(QPointF(e["x"], e["y"]), QPointF(e["x"] + 22, e["y"]))
        p.setPen(color("secondary"))
        words(e["x"] + 28, e["y"] + 4, e["text"])
    pen = QPen(color("warning_ink"), 1)
    pen.setDashPattern([8, 4])
    for x, text, *_ in s["cursors"]:
        p.setPen(pen)
        p.drawLine(QPointF(x, y0), QPointF(x, y1))
        if text:
            words(x + 4, y0 + 14, text)
    for x, y, angle, *_ in s["arrows"]:
        p.save()
        p.translate(x, y)
        p.rotate(math.degrees(angle))
        path = QPainterPath()
        path.addPolygon(QPolygonF([QPointF(7, 0), QPointF(-5, 4), QPointF(-5, -4)]))
        p.fillPath(path, color("ink"))
        p.restore()
    p.setPen(QPen(color("error_ink"), 2))
    for x, y, text, *_ in s["markers"]:
        p.drawLine(QPointF(x - 5, y), QPointF(x + 5, y))
        p.drawLine(QPointF(x, y - 5), QPointF(x, y + 5))
        if text:
            words(x + 8, y - 6, text)


__all__ = ["paint", "png", "png_bytes"]
