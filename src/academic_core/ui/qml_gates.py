# SPDX-License-Identifier: MIT
"""``GateItem`` en QML: pinta un circuito de puertas ya colocado (cables, puertas, puntos y rótulos), en ANSI o IEC y con sus valores si los hay."""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

from .plot_picture import png_bytes

SIGN = {"NOT": "1", "AND": "&", "NAND": "&", "OR": "≥1", "NOR": "≥1", "XOR": "=1", "XNOR": "=1"}
NEGATED = ("NOT", "NAND", "NOR", "XNOR")
_BUBBLE = 3.5


def gate_path(kind: str, w: float, h: float, iec: bool) -> tuple[QPainterPath, QPainterPath | None, float]:
    """El cuerpo, el trazo suelto de la XOR y hasta dónde llega el cuerpo (detrás va el círculo si niega)."""
    end = w - (2 * _BUBBLE if kind in NEGATED else 0)
    path, extra = QPainterPath(), None
    if iec:
        path.addRect(QRectF(0, 0, end, h))
    elif kind == "NOT":
        path.moveTo(0, 0)
        path.lineTo(end, h / 2)
        path.lineTo(0, h)
        path.closeSubpath()
    elif kind in ("AND", "NAND"):
        flat = max(0.35 * end, end - h / 2)
        path.moveTo(0, 0)
        path.lineTo(flat, 0)
        path.arcTo(QRectF(2 * flat - end, 0, 2 * (end - flat), h), 90, -180)
        path.lineTo(0, h)
        path.closeSubpath()
    else:
        path.moveTo(0, 0)
        path.quadTo(0.6 * end, 0, end, h / 2)
        path.quadTo(0.6 * end, h, 0, h)
        path.quadTo(0.3 * end, h / 2, 0, 0)
        if kind in ("XOR", "XNOR"):
            extra = QPainterPath(QPointF(-4, 0))
            extra.quadTo(0.3 * end - 4, h / 2, -4, h)
    return path, extra, end


def _dent(kind: str, end: float, at: float, iec: bool) -> float:
    """Cuánto se mete el fondo cóncavo de una OR a esa altura (0 a 1): hasta ahí tiene que llegar el cable."""
    return 0.0 if iec or kind not in ("OR", "NOR", "XOR", "XNOR") else 0.6 * end * at * (1 - at)


def picture(drawing: dict, colors: dict, iec: bool = False, scale: float = 3.0) -> bytes:
    """El mismo dibujo en un PNG, sin valores."""
    item = GateItem()
    item.setWidth(drawing["width"])
    item.setHeight(drawing["height"])
    item.drawing, item.colors, item.iec, item.family = drawing, colors, iec, "Inter"
    image = QImage(round(drawing["width"] * scale), round(drawing["height"] * scale), QImage.Format.Format_RGB32)
    image.fill(QColor(colors["card"]))
    painter = QPainter(image)
    try:
        painter.scale(scale, scale)
        item.paint(painter)
    finally:
        painter.end()
    return png_bytes(image)


class GateItem(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._drawing, self._colors, self._values, self._family, self._iec = None, {}, {}, "", False
        for s in (self.widthChanged, self.heightChanged):
            s.connect(self.update)

    def _set(self, name: str, value) -> None:
        setattr(self, name, value.toVariant() if hasattr(value, "toVariant") else value)
        self.changed.emit()
        self.update()

    #: {"items", "width", "height"}: lo de `application.logic_rails`
    drawing = Property("QVariant", lambda s: s._drawing, lambda s, v: s._set("_drawing", v), notify=changed)
    colors = Property("QVariant", lambda s: s._colors, lambda s, v: s._set("_colors", v), notify=changed)
    values = Property("QVariant", lambda s: s._values, lambda s, v: s._set("_values", v), notify=changed)  # señal → 0 o 1
    family = Property(str, lambda s: s._family, lambda s, v: s._set("_family", v), notify=changed)
    iec = Property(bool, lambda s: s._iec, lambda s, v: s._set("_iec", v), notify=changed)

    def _color(self, role: str) -> QColor:
        return QColor((self._colors or {}).get(role) or "gray")

    def _signal(self, net: str) -> QColor:
        v = (self._values or {}).get(net)
        return self._color("wire" if v is None else "high" if v else "low")

    def paint(self, painter: QPainter) -> None:
        d = self._drawing
        if not d or not d["items"] or self.width() < 20:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        k = min(self.width() / d["width"], self.height() / d["height"])
        painter.translate((self.width() - k * d["width"]) / 2, (self.height() - k * d["height"]) / 2)
        painter.scale(k, k)
        gates = [i for i in d["items"] if i["kind"] == "gate"]
        for i in d["items"]:
            if i["kind"] == "wire":
                on = (self._values or {}).get(i["net"])
                pts = [QPointF(*p) for p in i["points"]]
                for g in gates:                             # la entrada de una OR llega hasta la curva
                    p = pts[-1]
                    if not g["down"] and abs(p.x() - g["x"]) < 0.01 and g["y"] < p.y() < g["y"] + g["h"]:
                        end = g["w"] - (2 * _BUBBLE if g["type"] in NEGATED else 0)
                        pts[-1] = QPointF(p.x() + _dent(g["type"], end, (p.y() - g["y"]) / g["h"], self._iec), p.y())
                painter.setPen(QPen(self._signal(i["net"]), 2.0 if on else 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.drawPolyline(pts)
        for g in gates:
            self._gate(painter, g)
        for i in d["items"]:
            if i["kind"] == "box":                          # un bloque: lo de dentro son textos aparte
                painter.setPen(QPen(self._color("ink"), 1.4))
                painter.setBrush(self._color("card"))
                painter.drawRect(QRectF(i["x"], i["y"], i["w"], i["h"]))
        font = QFont(self._family) if self._family else QFont()
        for i in d["items"]:
            x, y = i["points"][0] if "points" in i else (0, 0)
            if i["kind"] == "dot":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(self._signal(i["net"]))
                painter.drawEllipse(QPointF(x, y), 2.8, 2.8)
            elif i["kind"] == "text":
                font.setPixelSize(11 if i.get("small") else 13)
                font.setWeight(QFont.Weight.DemiBold)
                painter.setFont(font)
                v = (self._values or {}).get(i["net"])
                painter.setPen(self._color("ink") if v is None else self._signal(i["net"]))
                text = i["text"] if v is None or i.get("plain") else f"{i['text']} = {v}" if i["side"] == "right" else i["text"]
                box = QRectF(x, y - 9, 400, 18) if i["side"] == "right" else QRectF(x - 400, y - 9, 400, 18) if i["side"] == "left" else QRectF(x - 200, y - 9, 400, 18)
                painter.drawText(box, Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignLeft if i["side"] == "right" else Qt.AlignmentFlag.AlignRight if i["side"] == "left" else Qt.AlignmentFlag.AlignHCenter), text)

    def _gate(self, painter: QPainter, g: dict) -> None:
        painter.save()
        w, h = g["w"], g["h"]
        painter.translate(g["x"], g["y"])
        if g["down"]:                                       # la entrada arriba y la salida abajo
            painter.translate(w, 0)
            painter.rotate(90)
            w, h = h, w
        painter.setPen(QPen(self._color("ink"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(self._color("card"))
        path, extra, end = gate_path(g["type"], w, h, self._iec)
        painter.drawPath(path)
        if extra is not None:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(extra)
            painter.setBrush(self._color("card"))
        if g["type"] in NEGATED:
            painter.drawEllipse(QPointF(end + _BUBBLE, h / 2), _BUBBLE, _BUBBLE)
        if self._iec and not g["down"]:
            font = QFont(self._family) if self._family else QFont()
            font.setPixelSize(12)
            painter.setFont(font)
            painter.drawText(QRectF(0, 0, end, h), Qt.AlignmentFlag.AlignCenter, SIGN[g["type"]])
        painter.restore()


qmlRegisterType(GateItem, "AcademicCore", 1, 0, "GateItem")

__all__ = ["NEGATED", "SIGN", "GateItem", "gate_path"]
