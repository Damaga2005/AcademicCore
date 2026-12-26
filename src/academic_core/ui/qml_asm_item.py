# SPDX-License-Identifier: MIT
"""``AsmItem`` en QML: un estado de una carta ASM, con sus rombos y sus salidas condicionales.

Solo pinta: lo prepara ``application.logic_asm.picture``."""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPen, QPolygonF
from PySide6.QtQml import qmlRegisterType

from .qml_path_items import _Drawn

COL, ROW, BOX = 106, 60, 30


class AsmItem(_Drawn):
    """{"name", "start", "wide", "tall", "shapes": [{"kind", "x", "y", "text", "combs"}], "lines": [{"from", "to", "text", "combs"}]}; ``comb``, la entrada por la que se pasa."""

    moved = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._comb = -1

    def _go(self, comb: int) -> None:
        if comb != self._comb:
            self._comb = comb
            self.moved.emit()
            self.update()

    comb = Property(int, lambda s: s._comb, _go, notify=moved)

    def _size(self) -> None:
        p = self._plot or {}
        self.setImplicitWidth(COL * max(1, p.get("wide", 1)) + 8)
        self.setImplicitHeight(ROW * p.get("tall", 0) + 14)

    @staticmethod
    def _spot(x: float, y: float) -> QPointF:
        return QPointF(4 + COL * x, 22 + BOX / 2 + ROW * y)

    def paint(self, painter: QPainter) -> None:
        p = self._plot or {}
        shapes = p.get("shapes") or []
        if not shapes:
            return
        kinds = {(s["x"], s["y"]): s["kind"] for s in shapes}
        for hot in (False, True):                           # el camino por el que se pasa, por encima
            for line in p["lines"]:
                if (self._comb in line["combs"]) == hot:
                    self._line(painter, line, kinds, hot)
        for s in shapes:
            self._shape(painter, s, self._comb in s["combs"])
        box = self._spot(shapes[0]["x"], 0)
        painter.setPen(self._color("ink"))
        self._words(painter, QRectF(box.x() - COL / 2 + 6, 0, COL - 12, 18), ("▸ " if p.get("start") else "") + p["name"], 13, True)

    def _line(self, painter: QPainter, line: dict, kinds: dict, hot: bool) -> None:
        a, b = self._spot(*line["from"]), self._spot(*line["to"])
        painter.setPen(QPen(self._color("hot" if hot else "line"), 2.2 if hot else 1.2))
        end = QPointF(b.x(), b.y() - (18 if kinds.get(tuple(line["to"])) == "ask" else BOX / 2))
        if abs(a.x() - b.x()) < 0.5:
            painter.drawLine(QPointF(a.x(), a.y() + BOX / 2), end)
        else:                                               # de la punta del rombo, a un lado y abajo
            tip = a.x() + (30 if b.x() > a.x() else -30)
            painter.drawPolyline(QPolygonF([QPointF(tip, a.y()), QPointF(b.x(), a.y()), end]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color("hot" if hot else "line"))
        painter.drawPolygon(QPolygonF([end, end + QPointF(-4, -7), end + QPointF(4, -7)]))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if line["text"]:
            painter.setPen(self._color("hot" if hot else "ink"))
            self._words(painter, QRectF((b.x() + (a.x() + (30 if b.x() > a.x() else -30))) / 2 - 8, a.y() - 17, 16, 15), line["text"], 12, hot)

    def _shape(self, painter: QPainter, s: dict, hot: bool) -> None:
        c, kind = self._spot(s["x"], s["y"]), s["kind"]
        half = COL / 2 - 7
        box = QRectF(c.x() - half, c.y() - BOX / 2, 2 * half, BOX)
        painter.setPen(QPen(self._color("hot" if hot else "line"), 2 if hot else 1.2))
        painter.setBrush(self._color("soft" if hot else "card"))
        if kind == "state":
            painter.drawRect(box)
        elif kind == "ask":
            painter.drawPolygon(QPolygonF([c + QPointF(0, -18), c + QPointF(30, 0), c + QPointF(0, 18), c + QPointF(-30, 0)]))
            box = QRectF(c.x() - 24, c.y() - 10, 48, 20)
        elif kind == "out":
            painter.drawRoundedRect(box, 13, 13)
        else:                                               # a qué estado se va: sin caja, para no confundirlo con uno
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(self._color("hot"))
            self._words(painter, box, "a " + s["text"], 13, True)
            return
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(self._color("ink"))
        self._words(painter, box.adjusted(4, 0, -4, 0), s["text"], 13)


qmlRegisterType(AsmItem, "AcademicCore", 1, 0, "AsmItem")

__all__ = ["AsmItem"]
