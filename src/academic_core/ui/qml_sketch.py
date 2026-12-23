# SPDX-License-Identifier: MIT
"""``SketchItem`` en QML: pinta un ``application.physics_sketches.Sketch`` ajustado al sitio que haya, con los rótulos donde no estorben."""

from __future__ import annotations

import math

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

_HEAD = 9.0                                                 # la punta de una flecha
_PX = 13


class SketchItem(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._sketch, self._colors, self._family = None, {}, ""
        self.labels: list[tuple[str, QRectF]] = []          # lo rotulado y dónde, para comprobarlo
        self.widthChanged.connect(self.update)
        self.heightChanged.connect(self.update)

    def _set(self, name: str, value) -> None:
        setattr(self, name, value.toVariant() if hasattr(value, "toVariant") else value)
        self.changed.emit()
        self.update()

    sketch = Property("QVariant", lambda s: s._sketch, lambda s, v: s._set("_sketch", v), notify=changed)
    colors = Property("QVariant", lambda s: s._colors, lambda s, v: s._set("_colors", v), notify=changed)
    family = Property(str, lambda s: s._family, lambda s, v: s._set("_family", v), notify=changed)
    summary = Property(str, lambda s: s._sketch.about if s._sketch else "", notify=changed)

    def _color(self, role: str) -> QColor:
        return QColor(self._colors.get(role) or self._colors.get("ink") or "gray")

    def _place(self, width: float, height: float, metrics: QFontMetricsF):
        """De las unidades del problema a píxeles. Se deja sitio para los rótulos que se saldrían."""
        items = self._sketch.items
        xs = [p[0] + k * i.r for i in items for p in i.points for k in (-1, 1)]
        ys = [p[1] + k * i.r for i in items for p in i.points for k in (-1, 1)]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        dx, dy = (x1 - x0) or 1.0, (y1 - y0) or 1.0
        mx, my = 12.0, metrics.height() + 6
        if any(i.text for i in items):
            wide = max(metrics.horizontalAdvance(i.text) for i in items if i.text and i.kind != "text") if any(i.text and i.kind != "text" for i in items) else 0.0
            mx = min(12.0 + 0.55 * wide, 0.2 * width)
        sx, sy = max(1.0, width - 2 * mx) / dx, max(1.0, height - 2 * my) / dy
        if not self._sketch.free:
            sx = sy = min(sx, sy)
        ox, oy = (width - sx * dx) / 2 - sx * x0, (height + sy * dy) / 2 + sy * y0
        return (lambda p: QPointF(ox + sx * p[0], oy - sy * p[1])), sx

    def paint(self, painter: QPainter) -> None:
        self.labels = []
        if self._sketch is None or self.width() < 40 or self.height() < 40:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(self._family) if self._family else QFont()
        font.setPixelSize(_PX)
        painter.setFont(font)
        metrics = QFontMetricsF(font)
        at, scale = self._place(self.width(), self.height(), metrics)
        busy: list[tuple[QPointF, QPointF]] = []            # los trazos, para no escribir encima
        words = []
        for i in self._sketch.items:
            pts = [at(p) for p in i.points]
            color = self._color(i.role)
            pen = QPen(color, 2.2 if i.kind == "arrow" and i.role != "soft" else 1.8 if i.role in ("body", "ray", "friction", "speed") else 1.1, Qt.PenStyle.DashLine if i.dash else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(self._color("fill") if i.fill else Qt.BrushStyle.NoBrush)
            if i.kind == "line":
                (painter.drawPolygon if i.fill else painter.drawPolyline)(QPolygonF(pts))
                if i.role != "soft":
                    busy += zip(pts, pts[1:], strict=False)
            elif i.kind == "circle":
                painter.drawEllipse(pts[0], max(3.0, scale * i.r), max(3.0, scale * i.r))
            elif i.kind == "ring":
                hollow = QPainterPath()                      # las dos vueltas en un mismo trazo: lo de dentro queda sin pintar
                hollow.addEllipse(pts[0], scale * i.r, scale * i.r)
                hollow.addEllipse(pts[0], scale * i.hole, scale * i.hole)
                painter.drawPath(hollow)
            elif i.kind == "dot":
                painter.setBrush(color)
                painter.drawEllipse(pts[0], 3.5, 3.5)
                if i.text:
                    words.append((pts[0], QPointF(0, 0), i))
            elif i.kind == "arrow":
                self._arrow(painter, *pts, color, i)
                if i.text or i.role != "soft":
                    busy.append((pts[0], pts[1]))
                if i.text:
                    d = pts[1] - pts[0]
                    n = math.hypot(d.x(), d.y()) or 1.0
                    words.append(((pts[0] + pts[1]) / 2, QPointF(-d.y() / n, d.x() / n), i) if i.middle else (pts[1], QPointF(d.x() / n, d.y() / n), i))
            elif len(pts) == 2:                             # junto a un punto, hacia ese lado
                d = pts[1] - pts[0]
                n = math.hypot(d.x(), d.y()) or 1.0
                words.append((pts[0], QPointF(d.x() / n, d.y() / n), i))
            else:
                words.append((pts[0], None, i))
        for tip, way, item in sorted(words, key=lambda w: w[1] is not None):       # primero los que tienen su sitio fijo
            self._word(painter, metrics, tip, way, item, busy)

    def _arrow(self, painter: QPainter, a: QPointF, b: QPointF, color: QColor, item) -> None:
        d = b - a
        n = math.hypot(d.x(), d.y())
        if n < 0.5 and item.role != "soft":
            return
        ux, uy = (d.x() / n, d.y() / n) if n else (1.0, 0.0)
        head = 6.0 if item.role == "soft" else min(_HEAD, max(5.0, 0.6 * n))
        base = QPointF(b.x() - head * ux, b.y() - head * uy)
        if n > head:
            painter.drawLine(a, base)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(QPolygonF([b, QPointF(base.x() - 0.42 * head * uy, base.y() + 0.42 * head * ux), QPointF(base.x() + 0.42 * head * uy, base.y() - 0.42 * head * ux)]))

    def _word(self, painter: QPainter, metrics: QFontMetricsF, tip: QPointF, way: QPointF | None, item, busy: list) -> None:
        w, h = metrics.horizontalAdvance(item.text) + 2, metrics.height()
        if way is None:
            spots = [(0.0, 0.0)]
        else:
            r = 8.0
            spots = [(way.x() * (r + w / 2), way.y() * (r + h / 2))] if way.x() or way.y() else []
            spots += [(sx * (r + w / 2), sy * (r + h / 2 - 4)) for sx, sy in ((1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (-1, -1), (1, 1), (-1, 1))]
            spots += [(sx * (r + w / 2), sy * (r + 1.6 * h)) for sx, sy in ((1, -1), (-1, -1), (1, 1), (-1, 1), (0, -1), (0, 1))]
        best, cost = None, math.inf
        for k, (dx, dy) in enumerate(spots):
            x = min(max(tip.x() + dx - w / 2, 2.0), max(2.0, self.width() - w - 2))
            y = min(max(tip.y() + dy - h / 2, 1.0), max(1.0, self.height() - h - 1))
            box = QRectF(x, y, w, h)
            c = 0.1 * k + 100 * sum(box.intersects(o) for _t, o in self.labels) + 3 * sum(_crosses(box, a, b) for a, b in busy)
            if c < cost:
                best, cost = box, c
        self.labels.append((item.text, best))
        if way is not None:                                 # un velo detrás, para leerlo sobre una línea
            veil = self._color("card")
            veil.setAlpha(205)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(veil)
            painter.drawRoundedRect(best, 3, 3)
        painter.setPen(self._color("soft" if item.role == "soft" else "ink"))
        painter.drawText(best, Qt.AlignmentFlag.AlignCenter, item.text)


def _crosses(box: QRectF, a: QPointF, b: QPointF) -> bool:
    """¿Pasa el segmento por la caja? Liang-Barsky."""
    t0, t1 = 0.0, 1.0
    dx, dy = b.x() - a.x(), b.y() - a.y()
    for p, q in ((-dx, a.x() - box.left()), (dx, box.right() - a.x()), (-dy, a.y() - box.top()), (dy, box.bottom() - a.y())):
        if p == 0:
            if q < 0:
                return False
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return False
    return True


qmlRegisterType(SketchItem, "AcademicCore", 1, 0, "SketchItem")

__all__ = ["SketchItem"]
