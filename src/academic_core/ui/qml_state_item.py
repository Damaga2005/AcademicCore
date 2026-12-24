# SPDX-License-Identifier: MIT
"""``StateItem`` en QML: pinta un diagrama de estados (círculos y flechas con su etiqueta) y dice qué estado hay bajo un punto."""

from __future__ import annotations

import math

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

LOOP = 46                                                   # lo que sobresale una flecha que vuelve a su estado


class StateItem(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plot: dict = {}
        self._colors: dict = {}
        self._now: dict = {}
        self._family = ""
        self.setAntialiasing(True)

    def _set(self, name: str, value) -> None:
        setattr(self, name, value.toVariant() if hasattr(value, "toVariant") else value)
        self.changed.emit()
        self.update()

    #: {"nodes": [{"name", "x", "y", "out", "start", "group"}], "arrows": [{"from", "to", "labels"}]}; x e y, de 0 a 1
    plot = Property("QVariant", lambda s: s._plot, lambda s, v: s._set("_plot", v), notify=changed)
    colors = Property("QVariant", lambda s: s._colors, lambda s, v: s._set("_colors", v), notify=changed)
    now = Property("QVariant", lambda s: s._now, lambda s, v: s._set("_now", v), notify=changed)      # {"at": estado, "to": siguiente}
    family = Property(str, lambda s: s._family, lambda s, v: s._set("_family", v), notify=changed)

    def _font(self, size: float, bold: bool = False) -> QFont:
        font = QFont(self._family) if self._family else QFont()
        font.setPixelSize(max(1, round(size)))
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        return font

    def _color(self, role: str) -> QColor:
        return QColor((self._colors or {}).get(role) or "gray")

    def _nodes(self) -> list[dict]:
        return (self._plot or {}).get("nodes") or []

    def _radius(self) -> float:
        measure = QFontMetricsF(self._font(13, bold=True))
        widest = max((measure.horizontalAdvance(str(t)) for n in self._nodes() for t in (n["name"], n["out"])), default=0)
        most = 40 if len(self._nodes()) <= 12 else 26
        return min(max(22.0, widest / 2 + 9), most)

    def _frame(self) -> QRectF:
        edge = self._radius() + LOOP
        return QRectF(edge, edge, max(1.0, self.width() - 2 * edge), max(1.0, self.height() - 2 * edge))

    def _spot(self, node: dict) -> QPointF:
        f = self._frame()
        return QPointF(f.left() + node["x"] * f.width(), f.top() + node["y"] * f.height())

    @Slot(float, float, result=str)
    def under(self, x: float, y: float) -> str:
        r = self._radius()
        for n in reversed(self._nodes()):
            c = self._spot(n)
            if math.hypot(c.x() - x, c.y() - y) <= r + 3:
                return n["name"]
        return ""

    @Slot(float, float, result="QVariant")
    def place(self, x: float, y: float) -> list:
        """Ese punto, de 0 a 1 dentro del dibujo."""
        f = self._frame()
        return [min(1.0, max(0.0, (x - f.left()) / f.width())), min(1.0, max(0.0, (y - f.top()) / f.height()))]

    @Slot(str, result=list)
    def where(self, name: str) -> list:
        """Dónde está ese estado, de 0 a 1 dentro del dibujo."""
        return next(([float(n["x"]), float(n["y"])] for n in self._nodes() if n["name"] == name), [0.5, 0.5])

    def paint(self, painter: QPainter) -> None:
        nodes = {n["name"]: n for n in self._nodes()}
        if not nodes or self.width() < 60:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        arrows = self._plot.get("arrows") or []
        pairs = {(a["from"], a["to"]) for a in arrows}
        now = self._now or {}
        spots = {k: self._spot(n) for k, n in nodes.items()}
        middle = QPointF(sum(p.x() for p in spots.values()) / len(spots), sum(p.y() for p in spots.values()) / len(spots))
        labels, taken = [], [QRectF(p.x() - self._radius(), p.y() - self._radius(), 2 * self._radius(), 2 * self._radius()) for p in spots.values()]
        for a in arrows:                                    # las etiquetas, después: ninguna flecha las tacha
            hot = a["from"] == now.get("at") and a["to"] == now.get("to")
            painter.setPen(QPen(self._color("hot" if hot else "line"), 2.6 if hot else 1.3))
            if a["from"] == a["to"]:
                at = self._loop(painter, spots[a["from"]], middle)
            else:
                at = self._arrow(painter, spots[a["from"]], spots[a["to"]], (a["to"], a["from"]) in pairs)
            labels.append((at, a["labels"], hot))
        for n in nodes.values():
            self._node(painter, n, spots[n["name"]], n["name"] == now.get("at"), middle)
        for places, texts, hot in labels:
            self._label(painter, places, texts, hot, taken)

    def _head(self, painter: QPainter, tip: QPointF, dx: float, dy: float) -> None:
        d = math.hypot(dx, dy) or 1
        dx, dy = dx / d, dy / d
        painter.save()
        painter.setBrush(painter.pen().color())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(QPolygonF([tip, QPointF(tip.x() - 9 * dx + 4.5 * dy, tip.y() - 9 * dy - 4.5 * dx), QPointF(tip.x() - 9 * dx - 4.5 * dy, tip.y() - 9 * dy + 4.5 * dx)]))
        painter.restore()

    def _arrow(self, painter: QPainter, a: QPointF, b: QPointF, both: bool) -> list[QPointF]:
        r = self._radius()
        dx, dy = b.x() - a.x(), b.y() - a.y()
        d = math.hypot(dx, dy) or 1
        nx, ny = dy / d, -dx / d                            # hacia la izquierda de quien va de a hacia b
        bend = min(34.0, 0.22 * d) if both else min(12.0, 0.06 * d)
        c = QPointF((a.x() + b.x()) / 2 + 2 * bend * nx, (a.y() + b.y()) / 2 + 2 * bend * ny)

        def edge(p: QPointF) -> QPointF:
            k = r / (math.hypot(c.x() - p.x(), c.y() - p.y()) or 1)
            return QPointF(p.x() + (c.x() - p.x()) * k, p.y() + (c.y() - p.y()) * k)

        start, tip = edge(a), edge(b)
        path = QPainterPath(start)
        path.quadTo(c, tip)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        self._head(painter, tip, tip.x() - c.x(), tip.y() - c.y())
        along = [path.pointAtPercent(t) for t in (0.5, 0.38, 0.62, 0.27, 0.73)]
        return [QPointF(p.x() + s * nx, p.y() + s * ny) for s in (11, -11) for p in along]

    def _loop(self, painter: QPainter, p: QPointF, middle: QPointF) -> list[QPointF]:
        r = self._radius()
        away = math.pi / 2 if p.y() > middle.y() + 2 else -math.pi / 2          # arriba o abajo: la etiqueta no se sale por los lados
        one, two = away - 0.45, away + 0.45
        start, tip = (QPointF(p.x() + r * math.cos(t), p.y() + r * math.sin(t)) for t in (one, two))
        far = r + LOOP - 8
        c1, c2 = (QPointF(p.x() + far * 1.12 * math.cos(t), p.y() + far * 1.12 * math.sin(t)) for t in (away - 0.42, away + 0.42))
        path = QPainterPath(start)
        path.cubicTo(c1, c2, tip)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        self._head(painter, tip, tip.x() - c2.x(), tip.y() - c2.y())
        return [QPointF(p.x() + dx, p.y() + (r + LOOP - 6) * math.sin(away)) for dx in (0, 24, -24)]

    def _node(self, painter: QPainter, n: dict, p: QPointF, here: bool, middle: QPointF) -> None:
        r = self._radius()
        painter.setPen(QPen(self._color("hot" if here else "ink"), 2.6 if here else 1.5))
        painter.setBrush(self._color("soft" if here else "card"))
        painter.drawEllipse(p, r, r)
        if n.get("group"):                                  # los que hacen lo mismo, con el mismo aro
            painter.setPen(QPen(self._color(f"group{(n['group'] - 1) % 6}"), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(p, r - 4, r - 4)
        if n["start"]:
            painter.setPen(QPen(self._color("ink"), 1.5))
            side = -0.75 * math.pi if p.x() <= middle.x() + 1 else -0.25 * math.pi
            tip = QPointF(p.x() + r * math.cos(side), p.y() + r * math.sin(side))
            painter.drawLine(QPointF(p.x() + (r + 24) * math.cos(side), p.y() + (r + 24) * math.sin(side)), tip)
            self._head(painter, tip, -math.cos(side), -math.sin(side))
        painter.setPen(self._color("ink"))
        out = str(n["out"]) if n["out"] != n["name"] else ""
        self._fitted(painter, n["name"], QRectF(p.x() - r, p.y() - (r * 0.75 if out else r), 2 * r, r * 0.75 if out else 2 * r), 13, True)
        if out:
            painter.setPen(QPen(self._color("line"), 1))
            painter.drawLine(QPointF(p.x() - r * 0.8, p.y()), QPointF(p.x() + r * 0.8, p.y()))
            painter.setPen(self._color("ink"))
            self._fitted(painter, out, QRectF(p.x() - r, p.y(), 2 * r, r * 0.75), 12, False)

    def _fitted(self, painter: QPainter, text: str, box: QRectF, size: int, bold: bool) -> None:
        wide = QFontMetricsF(self._font(size, bold)).horizontalAdvance(text)
        painter.setFont(self._font(size * min(1.0, (box.width() - 8) / max(1.0, wide)), bold))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def _label(self, painter: QPainter, places: list, texts: list, hot: bool, taken: list) -> None:
        """En el primer sitio que no tape a un estado ni a otra etiqueta."""
        if not texts:
            return
        font = self._font(12, bold=hot)
        measure = QFontMetricsF(font)
        lines = [", ".join(texts)] if len(texts) < 3 else [", ".join(texts[k:k + 2]) for k in range(0, len(texts), 2)]
        w, h = max(measure.horizontalAdvance(x) for x in lines) + 6, 15 * len(lines)
        boxes = [QRectF(min(max(at.x() - w / 2, 0), self.width() - w), min(max(at.y() - h / 2, 0), self.height() - h), w, h) for at in places]
        box = next((b for b in boxes if not any(b.intersects(t) for t in taken)), boxes[0])
        taken.append(box)
        x, y = box.x(), box.y()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color("card"))
        painter.drawRoundedRect(QRectF(x, y, w, h), 4, 4)
        painter.setFont(font)
        painter.setPen(self._color("hot" if hot else "ink"))
        for k, line in enumerate(lines):
            painter.drawText(QRectF(x, y + 15 * k, w, 15), Qt.AlignmentFlag.AlignCenter, line)


qmlRegisterType(StateItem, "AcademicCore", 1, 0, "StateItem")

__all__ = ["StateItem"]
