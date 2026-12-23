# SPDX-License-Identifier: MIT
"""``WaveItem`` en QML: pinta un cronograma (filas de 0 y 1, buses y valores sin definir) y dice qué hay bajo un punto."""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

TOP, ROW, PAD = 24, 34, 8
_MONO = "monospace"


class WaveItem(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plot: dict = {}
        self._colors: dict = {}
        self._picked: dict = {}
        self._names, self._family = 96.0, ""
        self.setAntialiasing(True)

    def _set(self, name: str, value) -> None:
        setattr(self, name, value.toVariant() if hasattr(value, "toVariant") else value)
        self.changed.emit()
        self.setImplicitHeight(TOP + ROW * len((self._plot or {}).get("rows", ())) + 6)
        self.update()

    #: {"rows": [{"name", "tone", "bus", "ask", "runs": [[desde, hasta, valor]], "bad": [tramo]}], "start", "end", "step", "ticks", "marks", "lines"}
    plot = Property("QVariant", lambda s: s._plot, lambda s, v: s._set("_plot", v), notify=changed)
    colors = Property("QVariant", lambda s: s._colors, lambda s, v: s._set("_colors", v), notify=changed)
    picked = Property("QVariant", lambda s: s._picked, lambda s, v: s._set("_picked", v), notify=changed)  # {r0, r1, c0, c1, row, slot}
    names = Property(float, lambda s: s._names, lambda s, v: s._set("_names", v), notify=changed)
    family = Property(str, lambda s: s._family, lambda s, v: s._set("_family", v), notify=changed)

    def _scale(self) -> tuple[float, float]:
        p = self._plot
        room = max(10.0, self.width() - self._names - PAD)
        return p["start"], room / max(1e-12, p["end"] - p["start"])

    def _x(self, t: float) -> float:
        start, k = self._scale()
        return self._names + (t - start) * k

    @Slot(float, float, result="QVariant")
    def under(self, x: float, y: float) -> dict:
        """La fila (−1 en el eje), el instante y, si hay tramos, el tramo."""
        p = self._plot or {}
        if not p.get("rows"):
            return {"row": -1, "time": 0, "slot": -1, "inside": False}
        start, k = self._scale()
        t = min(max(start + (x - self._names) / k, start), p["end"])
        row = int((y - TOP) // ROW) if y >= TOP else -1
        step = p.get("step") or 0
        last = round(p["total"] / step) - 1 if step else -1
        return {"row": min(row, len(p["rows"]) - 1), "time": t, "slot": min(int(t / step), last) if step else -1, "inside": x >= self._names}

    def _color(self, role: str) -> QColor:
        return QColor((self._colors or {}).get(role) or "gray")

    def paint(self, painter: QPainter) -> None:
        p = self._plot
        if not p or not p.get("rows") or self.width() < self._names + 40:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._back(painter, p)
        for i, row in enumerate(p["rows"]):
            self._row(painter, p, row, TOP + i * ROW)
        self._front(painter, p)

    def _font(self, size: int, mono: bool = False, bold: bool = False) -> QFont:
        font = QFont(_MONO if mono else self._family) if mono or self._family else QFont()
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        return font

    def _back(self, painter: QPainter, p: dict) -> None:
        bottom = TOP + ROW * len(p["rows"])
        s = self._picked or {}
        if s.get("c0", -1) >= 0 and p.get("step"):
            a, b = max(self._names, self._x(s["c0"] * p["step"])), self._x((s["c1"] + 1) * p["step"])
            painter.fillRect(QRectF(a, TOP + s["r0"] * ROW, b - a, (s["r1"] - s["r0"] + 1) * ROW), self._color("soft"))
        painter.setFont(self._font(11))
        thin = QPen(self._color("grid"), 1)
        for t in p.get("lines", ()):
            painter.setPen(thin)
            x = round(self._x(t)) + 0.5
            painter.drawLine(QPointF(x, TOP), QPointF(x, bottom))
        free = -1e9
        for t, text in p.get("ticks", ()):
            x = self._x(t)
            w = QFontMetricsF(painter.font()).horizontalAdvance(text)
            left = min(max(self._names, x - w / 2), self.width() - w)
            if left > free:
                painter.setPen(self._color("dim"))
                painter.drawText(QRectF(left, 0, w + 2, TOP - 6), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft, text)
                free = left + w + 10

    def _row(self, painter: QPainter, p: dict, row: dict, y: float) -> None:
        tone = self._color(row["tone"])
        high, low = y + 7, y + ROW - 7
        metrics = QFontMetricsF(self._font(12, bold=True))
        painter.setFont(self._font(12, bold=not row.get("ask")))
        painter.setPen(self._color("ink" if row["tone"] != "dim" else "dim"))
        painter.drawText(QRectF(0, y, self._names - 10, ROW), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, metrics.elidedText(row["name"], Qt.TextElideMode.ElideMiddle, self._names - 12))
        painter.save()
        painter.setClipRect(QRectF(self._names - 1, y, self.width() - self._names + 1, ROW))
        for slot in row.get("bad", ()):
            a, b = self._x(slot * p["step"]), self._x((slot + 1) * p["step"])
            painter.fillRect(QRectF(a, y + 2, b - a, ROW - 4), self._color("wrong"))
        runs = [r for r in row["runs"] if r[1] > p["start"] and r[0] < p["end"]]
        if row.get("bus"):
            self._bus(painter, runs, tone, high, low)
        else:
            self._line(painter, runs, tone, high, low, bool(row.get("ask")))
        painter.restore()

    def _line(self, painter: QPainter, runs: list, tone: QColor, high: float, low: float, ask: bool) -> None:
        path, last = QPainterPath(), None
        for a, b, v in runs:
            xa, xb = self._x(a), self._x(b)
            if v == "Z":                                     # nadie lo mueve: a media altura
                last = None
                painter.setPen(QPen(tone, 1.4, Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(xa, (high + low) / 2), QPointF(xb, (high + low) / 2))
                continue
            if v not in "01":
                last = None
                if v == "X":
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(self._color("wrong"))
                    painter.drawRect(QRectF(xa, high, xb - xa, low - high))
                    if xb - xa > 12:
                        painter.setFont(self._font(11, bold=True))
                        painter.setPen(self._color("bad"))
                        painter.drawText(QRectF(xa, high, xb - xa, low - high), Qt.AlignmentFlag.AlignCenter, "X")
                elif ask:
                    pen = QPen(self._color("dim"), 1, Qt.PenStyle.DotLine)
                    painter.setPen(pen)
                    painter.drawLine(QPointF(xa + 3, (high + low) / 2), QPointF(xb - 3, (high + low) / 2))
                continue
            y = high if v == "1" else low
            if last is None:
                path.moveTo(xa, y)
            else:
                path.lineTo(xa, last)
                path.lineTo(xa, y)
            path.lineTo(xb, y)
            last = y
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(tone, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin))
        painter.drawPath(path)

    def _bus(self, painter: QPainter, runs: list, tone: QColor, high: float, low: float) -> None:
        mid = (high + low) / 2
        font = self._font(12, mono=True)
        metrics = QFontMetricsF(font)
        painter.setFont(font)
        for a, b, v in runs:
            xa, xb = self._x(a), self._x(b)
            slope = min(3.0, (xb - xa) / 2)
            shape = QPainterPath(QPointF(xa, mid))
            for x, y in ((xa + slope, high), (xb - slope, high), (xb, mid), (xb - slope, low), (xa + slope, low)):
                shape.lineTo(x, y)
            shape.closeSubpath()
            painter.setPen(QPen(tone, 1.4))
            painter.setBrush(self._color("wrong") if v == "X" else Qt.BrushStyle.NoBrush)
            painter.drawPath(shape)
            left, right = max(xa, self._names), min(xb, self.width())
            if metrics.horizontalAdvance(v) + 6 <= right - left:
                painter.setPen(self._color("bad" if v == "X" else "ink"))
                painter.drawText(QRectF(left, high, right - left, low - high), Qt.AlignmentFlag.AlignCenter, v)

    def _front(self, painter: QPainter, p: dict) -> None:
        bottom = TOP + ROW * len(p["rows"])
        for t in p.get("lates", ()):                        # un dato que llega demasiado cerca de su flanco
            if p["start"] <= t <= p["end"]:
                x = self._x(t)
                painter.setPen(QPen(self._color("bad"), 1, Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(x, TOP), QPointF(x, bottom))
        for name, t in p.get("marks", ()):
            if not p["start"] <= t <= p["end"]:
                continue
            x = self._x(t)
            painter.setPen(QPen(self._color("mark"), 1.4))
            painter.drawLine(QPointF(x, TOP - 4), QPointF(x, bottom))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._color("mark"))
            painter.drawRoundedRect(QRectF(x - 8, 1, 16, 16), 4, 4)
            painter.setPen(self._color("card"))
            painter.setFont(self._font(11, bold=True))
            painter.drawText(QRectF(x - 8, 1, 16, 16), Qt.AlignmentFlag.AlignCenter, name)
        s = self._picked or {}
        if s.get("row", -1) >= 0 and p.get("step"):         # la casilla del teclado
            a, b = self._x(s["slot"] * p["step"]), self._x((s["slot"] + 1) * p["step"])
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(self._color("mark"), 2))
            painter.drawRoundedRect(QRectF(a, TOP + s["row"] * ROW + 2, b - a, ROW - 4), 4, 4)


qmlRegisterType(WaveItem, "AcademicCore", 1, 0, "WaveItem")

__all__ = ["ROW", "TOP", "WaveItem"]
