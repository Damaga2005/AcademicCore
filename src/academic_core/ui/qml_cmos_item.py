# SPDX-License-Identifier: MIT
"""``CmosItem`` en QML: pinta las etapas de un circuito CMOS (la red PMOS arriba y la NMOS abajo) y dice qué transistor hay bajo un punto."""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

CELL, STUB, GAP, NODE, PAD = 52, 30, 14, 34, 14             # alto de un transistor, cable de puerta, entre ramas, alto de la salida, margen


class _Net:
    """Una red ya colocada: ancho, alto, por dónde pasa el cable y sus partes."""

    def __init__(self, tree, measure) -> None:
        self.kind = tree[0]
        if self.kind == "g":
            self.name = tree[1]
            left = STUB + measure(self.name) + 6
            self.w, self.h, self.tx, self.parts = left + 12, CELL, left, []
            return
        self.parts = [_Net(x, measure) for x in tree[1]]
        if self.kind == "s":
            left = max(p.tx for p in self.parts)
            self.w, self.h, self.tx = left + max(p.w - p.tx for p in self.parts), sum(p.h for p in self.parts), left
        else:
            self.at, x = [], 0.0
            for p in self.parts:
                self.at.append(x)
                x += p.w + GAP
            self.w, self.h = x - GAP, max(p.h for p in self.parts) + 16
            self.tx = (self.at[0] + self.parts[0].tx + self.at[-1] + self.parts[-1].tx) / 2


class CmosItem(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plot: dict = {}
        self._colors: dict = {}
        self._family = ""
        self._spots: list[tuple[QRectF, str, str, str, str]] = []
        self._boxes: list[tuple] = []
        self._scale = 1.0
        self.setAntialiasing(True)
        self.widthChanged.connect(self._place)

    def _set(self, name: str, value) -> None:
        setattr(self, name, value.toVariant() if hasattr(value, "toVariant") else value)
        self.changed.emit()
        self._place()

    #: {"stages": [{"name", "value", "note", "tone", "n", "p", "hotN", "hotP", "hide", "pass"}], "values": {señal: 0/1/X/Z}, "picked": {"node", "net", "path"}}
    plot = Property("QVariant", lambda s: s._plot, lambda s, v: s._set("_plot", v), notify=changed)
    colors = Property("QVariant", lambda s: s._colors, lambda s, v: s._set("_colors", v), notify=changed)
    family = Property(str, lambda s: s._family, lambda s, v: s._set("_family", v), notify=changed)

    # -- colocar
    def _font(self, size: float, bold: bool = False) -> QFont:
        font = QFont(self._family) if self._family else QFont()
        font.setPixelSize(max(1, round(size)))
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        return font

    def _place(self) -> None:
        metrics = QFontMetricsF(self._font(12, bold=True))
        measure = lambda name: metrics.horizontalAdvance(f"{name} = 0")  # noqa: E731
        self._boxes, self._spots = [], []
        room = max(60.0, self.width())
        made = []
        for s in (self._plot or {}).get("stages", ()):
            out = metrics.horizontalAdvance(f"{s['name']} = 0") + 26
            if s.get("pass"):
                made.append((s, None, None, 150.0 + measure(s["pass"][0]), 150.0, 0.0, out))
                continue
            up, down = _Net(s["p"], measure), _Net(s["n"], measure)
            tx = max(up.tx, down.tx)
            made.append((s, up, down, tx + max(up.w - up.tx, down.w - down.tx, out), 24 + up.h + NODE + down.h + 24, tx, out))
        widest = max((m[3] for m in made), default=0)
        k = self._scale = min(1.0, (room - 2 * PAD) / widest) if widest else 1.0
        x = y = tall = 0.0
        rows, row = [], []
        for m in made:
            if row and (x + m[3]) * k > room - 2 * PAD:
                rows.append((row, y, tall))
                y += tall + 18
                row, x, tall = [], 0.0, 0.0
            row.append((m, x))
            x += m[3] + 30
            tall = max(tall, m[4])
        if row:
            rows.append((row, y, tall))
            y += tall
        for row, top, tall in rows:
            for m, left in row:
                self._boxes.append((*m, left, top + (tall - m[4]) / 2 if m[1] is None else top, tall))
        self.setImplicitHeight(y * k + 2 * PAD)
        for b in self._boxes:
            self._walk(b)
        self.update()

    def _walk(self, box: tuple) -> None:
        s, up, down, _w, h, tx, _out, x, y, tall = box
        if up is None:
            self._spots.append((QRectF(x + 40, y, 90, 80), s["name"], "pass", "", s["pass"][1]))
            return
        for net, which, top in ((up, "p", y + 24), (down, "n", y + max(h, tall) - 24 - down.h)):
            self._leaves(net, x + tx - net.tx, top, s["name"], which, "")

    def _leaves(self, net: _Net, x: float, y: float, node: str, which: str, path: str) -> None:
        if net.kind == "g":
            self._spots.append((QRectF(x, y, net.w, net.h), node, which, path, net.name))
        for i, (p, px, py) in enumerate(self._inner(net, x, y)):
            self._leaves(p, px, py, node, which, f"{path}.{i}" if path else str(i))

    @staticmethod
    def _inner(net: _Net, x: float, y: float) -> list[tuple[_Net, float, float]]:
        if net.kind == "s":
            out, at = [], y
            for p in net.parts:
                out.append((p, x + net.tx - p.tx, at))
                at += p.h
            return out
        return [(p, x + left, y + 8) for p, left in zip(net.parts, net.at)] if net.kind == "p" else []

    @Slot(float, float, result="QVariant")
    def under(self, x: float, y: float) -> dict:
        at = QPointF((x - PAD) / self._scale, (y - PAD) / self._scale)
        for rect, node, net, path, gate in self._spots:
            if rect.contains(at):
                return {"node": node, "net": net, "path": path, "gate": gate, "hit": True}
        return {"node": "", "net": "", "path": "", "gate": "", "hit": False}

    # -- pintar
    def _color(self, role: str) -> QColor:
        return QColor((self._colors or {}).get(role) or "gray")

    def paint(self, p: QPainter) -> None:
        if not self._boxes:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(PAD, PAD)
        p.scale(self._scale, self._scale)
        for b in self._boxes:
            self._pass(p, b) if b[1] is None else self._stage(p, b)

    def _value(self, name: str):
        return ((self._plot or {}).get("values") or {}).get(name)

    def _pen(self, p: QPainter, role: str, wide: float) -> None:
        p.setPen(QPen(self._color(role), wide, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _text(self, p: QPainter, rect: QRectF, text: str, role: str = "ink", bold: bool = False, size: float = 12, align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter) -> None:
        p.setFont(self._font(size, bold))
        p.setPen(self._color(role))
        p.drawText(rect, align, text)

    def _stage(self, p: QPainter, box: tuple) -> None:
        s, up, down, w, h, tx, _out, x, y, tall = box
        h = max(h, tall)
        cx, top, low = x + tx, y + 24, y + h - 24
        hot_p, hot_n = set(s.get("hotP") or ()), set(s.get("hotN") or ())
        self._pen(p, "hot" if hot_p else "ink", 2.4 if hot_p else 1.5)
        p.drawLine(QPointF(cx, y + 16), QPointF(cx, top))
        self._pen(p, "ink", 1.8)
        p.drawLine(QPointF(cx - 16, y + 16), QPointF(cx + 16, y + 16))
        self._text(p, QRectF(cx - 40, y - 2, 80, 16), "V_DD", "dim", size=11, align=Qt.AlignmentFlag.AlignCenter)
        self._half(p, s, up, "p", cx, top, hot_p)
        node = low - down.h - NODE / 2
        self._pen(p, "hot" if hot_p else "ink", 2.4 if hot_p else 1.5)
        p.drawLine(QPointF(cx, top + up.h), QPointF(cx, node))
        self._pen(p, "hot" if hot_n else "ink", 2.4 if hot_n else 1.5)
        p.drawLine(QPointF(cx, node), QPointF(cx, low - down.h))
        self._half(p, s, down, "n", cx, low - down.h, hot_n)
        p.drawLine(QPointF(cx, low), QPointF(cx, low + 6))
        self._pen(p, "ink", 1.8)
        for k, half in enumerate((14, 9, 4)):
            p.drawLine(QPointF(cx - half, low + 6 + 4 * k), QPointF(cx + half, low + 6 + 4 * k))
        self._exit(p, s, cx, node)

    def _exit(self, p: QPainter, s: dict, x: float, y: float) -> None:
        self._pen(p, "ink", 1.6)
        p.drawLine(QPointF(x, y), QPointF(x + 18, y))
        p.setBrush(self._color("ink"))
        p.drawEllipse(QPointF(x, y), 2.6, 2.6)
        v = s.get("value")
        self._text(p, QRectF(x + 22, y - 10, 120, 20), s["name"] if v in (None, "") else f"{s['name']} = {v}", s.get("tone") or "ink", True, align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

    def _half(self, p: QPainter, s: dict, net: _Net, which: str, cx: float, y: float, hot: set) -> None:
        if s.get("hide") == which:
            rect = QRectF(cx - 46, y + 2, 92, net.h - 4)
            p.setPen(QPen(self._color("mark"), 1.4, Qt.PenStyle.DashLine))
            p.setBrush(self._color("soft"))
            p.drawRoundedRect(rect, 8, 8)
            self._text(p, rect, "¿?", "mark", True, 16, Qt.AlignmentFlag.AlignCenter)
            return
        self._draw(p, s, net, which, cx - net.tx, y, "", hot)

    def _draw(self, p: QPainter, s: dict, net: _Net, which: str, x: float, y: float, path: str, hot: set) -> None:
        inner = self._inner(net, x, y)
        for i, (part, px, py) in enumerate(inner):
            self._draw(p, s, part, which, px, py, f"{path}.{i}" if path else str(i), hot)
        if net.kind == "g":
            self._transistor(p, s, net, which, x, y, path, path in hot)
        elif net.kind == "p":                               # los cables que juntan las ramas
            under = [h == path or h.startswith(path + ".") if path else True for h in hot]
            self._pen(p, "ink", 1.5)
            xs = [px + part.tx for part, px, _py in inner]
            p.drawLine(QPointF(xs[0], y + 8), QPointF(xs[-1], y + 8))
            p.drawLine(QPointF(xs[0], y + net.h - 8), QPointF(xs[-1], y + net.h - 8))
            for part, px, py in inner:
                p.drawLine(QPointF(px + part.tx, py + part.h), QPointF(px + part.tx, y + net.h - 8))
            self._pen(p, "hot" if any(under) else "ink", 2.4 if any(under) else 1.5)
            p.drawLine(QPointF(x + net.tx, y), QPointF(x + net.tx, y + 8))
            p.drawLine(QPointF(x + net.tx, y + net.h - 8), QPointF(x + net.tx, y + net.h))

    def _transistor(self, p: QPainter, s: dict, net: _Net, which: str, x: float, y: float, path: str, hot: bool) -> None:
        v = self._value(net.name)
        on = None if v is None else v == (1 if which == "n" else 0)
        picked = (self._plot or {}).get("picked") or {}
        if picked.get("node") == s["name"] and picked.get("net") == which and picked.get("path") == path:
            p.setPen(QPen(self._color("mark"), 1.4))
            p.setBrush(self._color("soft"))
            p.drawRoundedRect(QRectF(x + 1, y + 3, net.w - 2, net.h - 6), 6, 6)
        role, wide = ("hot", 2.6) if hot else ("off", 1.4) if on is False else ("ink", 1.6)
        cx = x + net.tx
        self._pen(p, role, wide)
        p.drawPolyline([QPointF(cx, y), QPointF(cx, y + 13), QPointF(cx - 8, y + 13)])
        p.drawPolyline([QPointF(cx - 8, y + 39), QPointF(cx, y + 39), QPointF(cx, y + CELL)])
        self._pen(p, role, wide + 0.8)
        p.drawLine(QPointF(cx - 8, y + 9), QPointF(cx - 8, y + 43))
        self._pen(p, role, wide)
        p.drawLine(QPointF(cx - 13, y + 13), QPointF(cx - 13, y + 39))
        start = cx - 13
        if which == "p":
            p.setBrush(self._color("card"))
            p.drawEllipse(QPointF(cx - 16.5, y + 26), 3.4, 3.4)
            start = cx - 20
        p.drawLine(QPointF(start, y + 26), QPointF(cx - STUB, y + 26))
        self._text(p, QRectF(x, y + 16, net.w - 12 - STUB - 4, 20), net.name if v is None else f"{net.name} = {v}", "dim" if on is False else "ink", on is not False)

    def _pass(self, p: QPainter, box: tuple) -> None:
        s, _u, _d, w, _h, _tx, _out, x, y, _tall = box
        source, gate, kind, on = s["pass"]
        role, wide = ("hot", 2.6) if on is True else ("off", 1.4) if on is False else ("ink", 1.6)
        cx, line = x + 46 + (w - 150), y + 80
        v = self._value(source)
        self._text(p, QRectF(x - 4, line - 10, cx - x - 26, 20), source if v is None else f"{source} = {v}", bold=True)
        self._pen(p, role, wide)
        p.drawLine(QPointF(cx - 24, line), QPointF(cx - 10, line))
        p.drawLine(QPointF(cx + 10, line), QPointF(cx + 26, line))
        for side, bubble in ((-1, kind == "p"), (1, True)) if kind == "t" else ((-1, kind == "p"),):
            base = line + side * 8
            p.drawPolyline([QPointF(cx - 10, line), QPointF(cx - 10, base)])
            p.drawPolyline([QPointF(cx + 10, line), QPointF(cx + 10, base)])
            self._pen(p, role, wide + 0.8)
            p.drawLine(QPointF(cx - 14, base), QPointF(cx + 14, base))
            self._pen(p, role, wide)
            p.drawLine(QPointF(cx - 10, base + side * 5), QPointF(cx + 10, base + side * 5))
            start = base + side * 5
            if bubble:
                p.setBrush(self._color("card"))
                p.drawEllipse(QPointF(cx, start + side * 3.6), 3.4, 3.4)
                start += side * 7
            p.drawLine(QPointF(cx, start), QPointF(cx, base + side * 22))
        g = self._value(gate)
        self._text(p, QRectF(cx - 60, line - 50, 120, 18), gate if g is None else f"{gate} = {g}", bold=True, align=Qt.AlignmentFlag.AlignCenter)
        if kind == "t":
            self._text(p, QRectF(cx - 60, line + 32, 120, 18), s.get("other") or "", bold=True, align=Qt.AlignmentFlag.AlignCenter)
        self._pen(p, "ink", 1.6)
        self._exit(p, s, cx + 26, line)


qmlRegisterType(CmosItem, "AcademicCore", 1, 0, "CmosItem")

__all__ = ["CmosItem"]
