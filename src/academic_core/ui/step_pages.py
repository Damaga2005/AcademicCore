# SPDX-License-Identifier: MIT
"""Un paso a paso de texto y fórmulas, como páginas del mismo tamaño, para ``step_film``: cada página es una lista de trozos."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter

from . import step_film, theme
from .formula import Layout, layout

WIDE, SIDE, GAP = 960, 28, 12
ROOM = WIDE - 2 * SIDE
SMALLEST = 9.0                                              # la fórmula más pequeña que aún se lee
_FLAGS = int(Qt.TextFlag.TextWrapAnywhere | Qt.TextFlag.TextWordWrap)


@dataclass(frozen=True)
class Words:
    text: str
    size: int = 14
    tone: str = theme.LIGHT.ink
    bold: bool = False


@dataclass(frozen=True)
class Math:
    tex: str
    show: str = ""                          # lo que se escribe si no se sabe dibujar
    size: float = 24.0


Piece = Words | Math


def _font(w: Words) -> QFont:
    font = QFont("Inter")
    font.setPixelSize(w.size)
    font.setWeight(QFont.Weight.DemiBold if w.bold else QFont.Weight.Normal)
    return font


def _drawn(m: Math) -> Layout | None:
    """La fórmula, partida en renglones o encogida hasta que quepa; ``None`` si no se entiende o no cabe ni así."""
    if not m.tex.strip():
        return None
    try:
        lay = layout(m.tex, m.size, ROOM)
        if lay.width > ROOM:
            lay = layout(m.tex, max(SMALLEST, m.size * ROOM / lay.width), ROOM)
    except ValueError:
        return None
    return lay if lay.width <= ROOM + 1 else None


def pages(steps: Sequence[Sequence[Piece]], title: str, ms: int) -> step_film.Film:
    """Una página por paso, todas con el alto de la que más tiene."""
    ready = []
    for pieces in steps:
        y, out = 20.0, []
        for p in pieces:
            lay = _drawn(p) if isinstance(p, Math) else None
            if lay is None:
                p = p if isinstance(p, Words) else Words(p.show or p.tex)
                if not p.text:
                    continue
                high = QFontMetricsF(_font(p)).boundingRect(QRectF(0, 0, ROOM, 1e6), _FLAGS, p.text).height()
            else:
                high = lay.height
            out.append((y, high, p, lay))
            y += high + GAP
        ready.append((y + 8, out))

    def draw(painter: QPainter, k: int) -> None:
        for y, high, p, lay in ready[k][1]:
            painter.save()
            if lay is not None:
                painter.translate(SIDE, y)
                lay.paint(painter, QColor(theme.LIGHT.ink))
            else:
                painter.setFont(_font(p))
                painter.setPen(QColor(p.tone))
                painter.drawText(QRectF(SIDE, y, ROOM, high + 2), _FLAGS, p.text)
            painter.restore()
    return step_film.Film(WIDE, round(max((y for y, _o in ready), default=60)), (ms,) * len(ready), draw, title)


__all__ = ["Math", "Piece", "Words", "pages"]
