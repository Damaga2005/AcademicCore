# SPDX-License-Identifier: MIT
"""``Formula`` en QML: pinta el LaTeX del motor con ``ui/formula.py``. ``valid`` dice si lo ha entendido; si no, no ocupa sitio."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

from academic_core.application.formula_text import write

from .formula import layout

SMALLEST = 11.0


class Formula(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._source, self._px, self._room, self._color, self._lay = "", 20.0, 0.0, QColor(), None

    def _again(self) -> None:
        try:
            self._lay = layout(self._source, self._px, self._room) if self._source.strip() else None
            if self._lay and 0 < self._room < self._lay.width and self._px > SMALLEST:      # lo que no se parte en renglones, una tabla, se encoge
                self._lay = layout(self._source, max(SMALLEST, self._px * self._room / self._lay.width), self._room)
        except ValueError:
            self._lay = None
        self.setImplicitSize(self._lay.width if self._lay else 0, self._lay.height if self._lay else 0)
        self.changed.emit()
        self.update()

    def _spoken(self) -> str:
        try:
            return write(self._source) if self._source.strip() else ""
        except ValueError:
            return ""

    def _set(self, name: str, value) -> None:
        if getattr(self, name) != value:
            setattr(self, name, value)
            self._again()

    source = Property(str, lambda s: s._source, lambda s, v: s._set("_source", v), notify=changed)
    pixelSize = Property(float, lambda s: s._px, lambda s, v: s._set("_px", max(9.0, v)), notify=changed)
    room = Property(float, lambda s: s._room, lambda s, v: s._set("_room", max(0.0, v)), notify=changed)
    color = Property(QColor, lambda s: s._color, lambda s, v: s._set("_color", v), notify=changed)
    valid = Property(bool, lambda s: s._lay is not None, notify=changed)

    spoken = Property(str, _spoken, notify=changed)          # en una línea de texto, para el lector de pantalla

    def paint(self, painter: QPainter) -> None:
        if self._lay:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            self._lay.paint(painter, self._color)


qmlRegisterType(Formula, "AcademicCore", 1, 0, "Formula")

__all__ = ["Formula"]
