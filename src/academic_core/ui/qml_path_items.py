# SPDX-License-Identifier: MIT
"""``PathItem``, ``EdgeItem`` y ``ShiftItem`` en QML: el circuito desplegado de registro a registro, el cronograma de uno de sus caminos y un registro que se desplaza.

Solo pintan: lo que se ve lo preparan ``application.logic_timing`` y ``application.logic_registers``."""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

BOX_H, STEP_Y, STEP_X = 46, 64, 128


class _Drawn(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plot: dict = {}
        self._colors: dict = {}
        self._family = ""
        self.setAntialiasing(True)

    def _set(self, name: str, value) -> None:
        setattr(self, name, value.toVariant() if hasattr(value, "toVariant") else value)
        self._size()
        self.changed.emit()
        self.update()

    def _size(self) -> None:
        pass

    plot = Property("QVariant", lambda s: s._plot, lambda s, v: s._set("_plot", v), notify=changed)
    colors = Property("QVariant", lambda s: s._colors, lambda s, v: s._set("_colors", v), notify=changed)
    family = Property(str, lambda s: s._family, lambda s, v: s._set("_family", v), notify=changed)

    def _font(self, size: float, bold: bool = False) -> QFont:
        font = QFont(self._family) if self._family else QFont()
        font.setPixelSize(max(1, round(size)))
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        return font

    def _color(self, role: str) -> QColor:
        return QColor((self._colors or {}).get(role) or "gray")

    def _words(self, painter: QPainter, box: QRectF, text: str, size: int, bold: bool = False, where=Qt.AlignmentFlag.AlignCenter) -> None:
        font = self._font(size, bold)
        painter.setFont(font)
        painter.drawText(box, where | Qt.AlignmentFlag.AlignVCenter, QFontMetricsF(font).elidedText(text, Qt.TextElideMode.ElideRight, box.width()))


class PathItem(_Drawn):
    """{"nodes": [{"id", "name", "kind", "sub", "x", "y", "hot"}], "links": [{"points", "hot"}], "columns", "most"}; x e y, de 0 a 1."""

    def _size(self) -> None:
        p = self._plot or {}
        self.setImplicitWidth(STEP_X * p.get("columns", 0))
        self.setImplicitHeight(STEP_Y * p.get("most", 0))

    def _half(self) -> float:
        return min(52.0, self.width() / max(1, (self._plot or {}).get("columns", 1)) / 2 - 12)

    def _spot(self, x: float, y: float) -> QPointF:
        half = self._half()
        return QPointF(half + 2 + x * (self.width() - 2 * half - 4), y * self.height())

    @Slot(str, result="QVariant")
    def where(self, ident: str) -> list:
        n = next((n for n in (self._plot or {}).get("nodes") or [] if n["id"] == ident), None)
        p = self._spot(n["x"], n["y"]) if n else QPointF()
        return [p.x(), p.y()]

    def paint(self, painter: QPainter) -> None:
        p = self._plot or {}
        if not p.get("nodes"):
            return
        half = self._half()
        for hot in (False, True):                           # el camino elegido, por encima de los demás
            for link in p["links"]:
                if link["hot"] is hot:
                    self._link(painter, [self._spot(x, y) for x, y in link["points"]], half, hot)
        for n in p["nodes"]:
            self._node(painter, n, self._spot(n["x"], n["y"]), half)

    def _link(self, painter: QPainter, points: list[QPointF], half: float, hot: bool) -> None:
        color = self._color("hot" if hot else "line")
        painter.setPen(QPen(color, 2.4 if hot else 1.3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath(QPointF(points[0].x() + half, points[0].y()))
        for k, b in enumerate(points[1:], 1):
            a, end = path.currentPosition(), k == len(points) - 1
            tip = QPointF(b.x() - half - (6 if end else 0), b.y())
            bend = max(12.0, (tip.x() - a.x()) / 2)
            path.cubicTo(QPointF(a.x() + bend, a.y()), QPointF(tip.x() - bend, tip.y()), tip)
            if not end:
                path.lineTo(QPointF(b.x() + half, b.y()))
        painter.drawPath(path)
        tip = QPointF(points[-1].x() - half, points[-1].y())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(QPolygonF([tip, QPointF(tip.x() - 9, tip.y() - 4.5), QPointF(tip.x() - 9, tip.y() + 4.5)]))

    def _node(self, painter: QPainter, n: dict, at: QPointF, half: float) -> None:
        box = QRectF(at.x() - half, at.y() - BOX_H / 2, 2 * half, BOX_H)
        kind, hot = n["kind"], n["hot"]
        painter.setPen(QPen(self._color("hot" if hot else "ink"), 2.2 if hot else 1.3))
        painter.setBrush(self._color("soft" if hot else "card"))
        if kind == "reg":
            painter.drawRect(box)
            y = box.bottom() - 9
            painter.drawPolyline(QPolygonF([QPointF(box.left(), y - 6), QPointF(box.left() + 8, y), QPointF(box.left(), y + 6)]))
        elif kind == "comb":
            painter.drawRoundedRect(box, BOX_H / 2, BOX_H / 2)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._color("card"))
            box = QRectF(box.left(), at.y() - 14, box.width(), 28)
            painter.drawRect(box)
        painter.setPen(self._color("ink"))
        inner = box.adjusted(8, 4, -8, -4) if n["sub"] else box.adjusted(2, 0, -2, 0)
        if not n["sub"]:
            where = Qt.AlignmentFlag.AlignRight if kind == "in" else Qt.AlignmentFlag.AlignLeft if kind == "out" else Qt.AlignmentFlag.AlignCenter
            self._words(painter, inner, n["name"], 13, True, where)
            return
        self._words(painter, QRectF(inner.left(), inner.top(), inner.width(), 19), n["name"], 13, True)
        painter.setPen(self._color("dim"))
        self._words(painter, QRectF(inner.left(), inner.top() + 19, inner.width(), 18), n["sub"], 11)


CELL, GAP, SIDE = 34, 46, 58


class ShiftItem(_Drawn):
    """Un registro antes y después del flanco, con una flecha por bit: lo prepara ``application.logic_registers.moves``."""

    def _size(self) -> None:
        self.setImplicitHeight(2 * CELL + GAP + 26 + (30 if (self._plot or {}).get("top") else 0))

    def _cell(self) -> float:
        return min(56.0, max(18.0, (self.width() - 2 * SIDE) / max(1, len((self._plot or {}).get("names") or ()))))

    def paint(self, painter: QPainter) -> None:
        p = self._plot or {}
        names = p.get("names") or []
        if not names:
            return
        n, w = len(names), self._cell()
        x0 = (self.width() - n * w) / 2
        y1 = 20 + (30 if p["top"] else 0)
        y2 = y1 + CELL + GAP
        mid = Qt.AlignmentFlag.AlignCenter
        painter.setPen(self._color("dim"))
        for i, name in enumerate(names):
            self._words(painter, QRectF(x0 + i * w, 0, w, 18), name, 12)
        for y, bits, hot in ((y1, p["before"], False), (y2, p["after"], True)):
            for i, b in enumerate(bits):
                painter.setPen(QPen(self._color("hot" if hot else "ink"), 1.6 if hot else 1.2))
                painter.setBrush(self._color("soft" if hot else "card"))
                box = QRectF(x0 + i * w, y, w, CELL)
                painter.drawRect(box)
                painter.setPen(self._color("ink"))
                self._words(painter, box, b, 15, True)
        for i, b in enumerate(p["top"]):                    # la carga entra de golpe, por arriba
            painter.setPen(self._color("input"))
            self._words(painter, QRectF(x0 + i * w, 20, w, 18), b, 13, True)
        if p["set"]:
            painter.setPen(self._color("dim"))
            self._words(painter, QRectF(0, y1 + CELL, self.width(), GAP), p["set"], 12)
            return
        spot = lambda i: x0 + (i + 0.5) * w  # noqa: E731
        for i in range(n) if p["top"] else ():
            self._arrow(painter, QPointF(spot(i), y1 + CELL + 8), QPointF(spot(i), y2), "input")
        for a, b in p["links"]:
            self._arrow(painter, QPointF(spot(a), y1 + CELL), QPointF(spot(b), y2), "hot")
        for word, at, start, where in ((p["left"], 0, x0 - 22, Qt.AlignmentFlag.AlignRight), (p["right"], n - 1, x0 + n * w + 22, Qt.AlignmentFlag.AlignLeft)):
            if word:
                painter.setPen(self._color("input"))
                box = QRectF(start - 60 if at == 0 else start - 14, y1 + CELL + 4, 74, 18)
                self._words(painter, box.intersected(QRectF(0, 0, self.width(), self.height())), word, 12, True, mid if box.left() < 0 else where)
                self._arrow(painter, QPointF(start + (8 if at == 0 else -8), y1 + CELL + 24), QPointF(spot(at) - (6 if at == 0 else -6), y2), "input")
        if p["gone"] >= 0:                                  # el bit que se pierde
            edge = x0 + n * w if p["gone"] else x0
            away = 26 if p["gone"] else -26
            self._arrow(painter, QPointF(spot(p["gone"]), y1 + CELL), QPointF(edge + away, y1 + CELL + 16), "dim")

    def _arrow(self, painter: QPainter, a: QPointF, b: QPointF, role: str) -> None:
        color = self._color(role)
        painter.setPen(QPen(color, 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        size = max(1e-6, ((b.x() - a.x()) ** 2 + (b.y() - a.y()) ** 2) ** 0.5)
        ux, uy = (b.x() - a.x()) / size, (b.y() - a.y()) / size
        neck = QPointF(b.x() - 7 * ux, b.y() - 7 * uy)
        painter.drawLine(a, neck)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(QPolygonF([b, QPointF(neck.x() - 4 * uy, neck.y() + 4 * ux), QPointF(neck.x() + 4 * uy, neck.y() - 4 * ux)]))


ROW, WAVE, DIM = 38, 20, 24


class EdgeItem(_Drawn):
    """Los dos relojes, la salida del primer registro y la entrada del segundo, con su ventana; debajo, los tiempos que se suman."""

    def _size(self) -> None:
        p = self._plot or {}
        self.setImplicitHeight(ROW * len(p.get("rows") or []) + DIM * len(p.get("dims") or []) + 34)

    def _left(self) -> float:
        measure = QFontMetricsF(self._font(12))
        return min(self.width() * 0.3, max((measure.horizontalAdvance(r["name"]) for r in (self._plot or {}).get("rows") or []), default=0) + 12)

    @Slot(float, result=float)
    def at(self, t: float) -> float:
        """Dónde cae un instante."""
        p = self._plot or {}
        left = self._left()
        return left + (t - p["from"]) / (p["to"] - p["from"]) * (self.width() - left - 8)

    def paint(self, painter: QPainter) -> None:
        p = self._plot or {}
        if not p.get("rows"):
            return
        left, right = self._left(), self.width() - 8
        bottom = ROW * len(p["rows"]) + 4
        for i, r in enumerate(p["rows"]):
            top = ROW * i + 10
            painter.setPen(self._color("ink"))
            self._words(painter, QRectF(0, top, left - 8, WAVE), r["name"], 12, False, Qt.AlignmentFlag.AlignLeft)
            if r.get("clock"):
                self._clock(painter, r, top, left, right)
            else:
                self._data(painter, r, top, left, right)
        painter.setPen(QPen(self._color("mark"), 1.4, Qt.PenStyle.DashLine))
        x = self.at(p["mark"])
        painter.drawLine(QPointF(x, 4), QPointF(x, bottom + DIM * len(p["dims"])))
        for k, row in enumerate(p["dims"]):
            for d in row:
                self._dim(painter, d, bottom + DIM * k + 4)
        self._scale(painter, p, bottom + DIM * len(p["dims"]) + 6, left, right)

    def _clock(self, painter: QPainter, r: dict, top: float, left: float, right: float) -> None:
        p = self._plot
        start, period = r["clock"]
        if period <= 0:
            return
        if r.get("blur"):                                   # el flanco puede caer en cualquier punto de esta franja
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._color("blur"))
            k = int((p["mark"] - start) // period)
            for n in range(k - 1, k + 3):
                a, b = (max(left, min(right, self.at(start + n * period + s * r["blur"]))) for s in (-1, 1))
                painter.drawRect(QRectF(a, top - 3, b - a, WAVE + 6))
        n = int((p["from"] - start) // (period / 2)) if (p["to"] - p["from"]) / period < 60 else 0
        line = [QPointF(left, top if n % 2 == 0 else top + WAVE)]
        while (t := start + (n + 1) * period / 2) < p["to"] and len(line) < 400:
            n += 1
            x = self.at(t)
            line += [QPointF(x, line[-1].y()), QPointF(x, top if n % 2 == 0 else top + WAVE)]
        line.append(QPointF(right, line[-1].y()))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(self._color("clock"), 1.6))
        painter.drawPolyline(QPolygonF(line))

    def _data(self, painter: QPainter, r: dict, top: float, left: float, right: float) -> None:
        if r.get("window") and r["window"][1] > r["window"][0]:
            a, b = (max(left, min(right, self.at(t))) for t in r["window"])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._color("bad" if r["bad"] else "good"))
            painter.drawRect(QRectF(a, top - 6, b - a, WAVE + 12))
        a, b = (max(left, min(right, self.at(t))) for t in r["change"])
        b = max(b, a + 1)
        lean = min(4.0, (b - a) / 2)
        path = QPainterPath()
        for up in (0, WAVE):                                # quieto, cambiando, quieto
            path.moveTo(left, top + up)
            path.lineTo(a, top + up)
            path.lineTo(a + lean, top + WAVE / 2)
            path.moveTo(b - lean, top + WAVE / 2)
            path.lineTo(b, top + up)
            path.lineTo(right, top + up)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color("moving"))
        painter.drawPolygon(QPolygonF([QPointF(a, top), QPointF(b, top), QPointF(b - lean, top + WAVE / 2), QPointF(b, top + WAVE), QPointF(a, top + WAVE), QPointF(a + lean, top + WAVE / 2)]))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(self._color("data"), 1.6))
        painter.drawPath(path)
        painter.setPen(self._color("ink"))
        for x, y, text in ((left, a, "viejo"), (b, right, "nuevo")):
            if y - x > 44:
                self._words(painter, QRectF(x, top, y - x, WAVE), text, 11)

    def _dim(self, painter: QPainter, d: dict, top: float) -> None:
        a, b = self.at(min(d["a"], d["b"])), self.at(max(d["a"], d["b"]))
        color = self._color({"bad": "badInk", "good": "goodInk"}.get(d["tone"], "dim"))
        y = top + DIM - 7
        painter.setPen(QPen(color, 1.3))
        painter.drawLine(QPointF(a, y), QPointF(b, y))
        for x in (a, b):
            painter.drawLine(QPointF(x, y - 4), QPointF(x, y + 4))
        size = 11
        wide = QFontMetricsF(self._font(size)).horizontalAdvance(d["text"])
        while d["tone"] == "ink" and wide > b - a - 2 and size > 9:
            size -= 1
            wide = QFontMetricsF(self._font(size)).horizontalAdvance(d["text"])
        painter.setPen(color)
        if d["tone"] != "ink" and wide > b - a - 2:         # lo que sobra o falta se lee siempre, aunque sea poco
            x = b + 6 if b + 6 + wide < self.width() else a - wide - 6
            self._words(painter, QRectF(x, y - 8, wide + 2, 16), d["text"], size, False, Qt.AlignmentFlag.AlignLeft)
        elif wide <= b - a or b - a > 26:
            self._words(painter, QRectF(a, y - 17, b - a, 14), d["text"], size)

    def _scale(self, painter: QPainter, p: dict, top: float, left: float, right: float) -> None:
        span = p["to"] - p["from"]
        size = 10.0 ** len(str(int(span))) if span >= 1 else 1.0
        while size > span / 4:                              # 1, 2 o 5 por década
            size = next((size / k for k in (2, 5) if span / 8 <= size / k <= span / 4), size / 10 if size / 10 > span / 4 else size / 5)
        painter.setPen(QPen(self._color("grid"), 1))
        painter.drawLine(QPointF(left, top), QPointF(right, top))
        k = int(p["from"] // size) + 1
        while k * size <= p["to"]:
            x = self.at(k * size)
            painter.setPen(QPen(self._color("grid"), 1))
            painter.drawLine(QPointF(x, top), QPointF(x, top + 4))
            painter.setPen(self._color("dim"))
            text = f"{k * size:.6g}".replace(".", ",").replace("-", "−") + (f" {p['unit']}" if k == 0 else "")
            self._words(painter, QRectF(x - 30, top + 5, 60, 14), text, 11)
            k += 1


qmlRegisterType(PathItem, "AcademicCore", 1, 0, "PathItem")
qmlRegisterType(EdgeItem, "AcademicCore", 1, 0, "EdgeItem")
qmlRegisterType(ShiftItem, "AcademicCore", 1, 0, "ShiftItem")

__all__ = ["EdgeItem", "PathItem", "ShiftItem"]
