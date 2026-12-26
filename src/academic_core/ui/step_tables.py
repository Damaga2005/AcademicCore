# SPDX-License-Identifier: MIT
"""Los trozos con los que se pinta un paso a paso de tablas, casillas y etapas (``step_film.stacked``), siempre en claro.

Cada función devuelve un ``Block``: ancho, alto, escala y quién pinta el paso ``k``."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter

from . import theme
from .step_film import Block, words

WIDE = 920.0
_ROW = 26.0
T = theme.LIGHT


def _cell(painter: QPainter, room: QRectF, text: str, tone: str, size: int = 13, bold: bool = False, where=Qt.AlignmentFlag.AlignCenter) -> None:
    font = QFont("Inter")
    font.setPixelSize(size)
    font.setBold(bold)
    painter.setFont(font)
    painter.setPen(QColor(tone))
    painter.drawText(room, where | Qt.AlignmentFlag.AlignVCenter, painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, round(room.width())))


def _box(painter: QPainter, room: QRectF, fill: str, edge: str) -> None:
    painter.setPen(QColor(edge))
    painter.setBrush(QColor(fill))
    painter.drawRoundedRect(room, 5, 5)


def window(at: int, many: int, fit: int) -> int:
    """La primera que se ve para que ``at`` quepa, sin dejar huecos al final."""
    return max(0, min(at - fit + 1, many - fit)) if many > fit else 0


def grid(heads: Sequence[str], rows: Sequence[Sequence[str]], shares: Sequence[float] = (), most: int = 12) -> Block:
    """Una tabla que se va llenando: hasta la fila ``k``, que va marcada. Si no cabe entera, se ven las últimas."""
    shares = shares or [max([len(h) + 1, *(len(r[i]) for r in rows)]) + 2 for i, h in enumerate(heads)]
    wide = [WIDE * s / sum(shares) for s in shares]
    fit = min(most, len(rows))

    def draw(painter: QPainter, k: int) -> None:
        def line(y: float, texts: Sequence[str], tone: str, bold: bool = False) -> None:
            x = 0.0
            for w, t in zip(wide, texts, strict=True):
                _cell(painter, QRectF(x + 8, y, w - 10, _ROW), t, tone, bold=bold, where=Qt.AlignmentFlag.AlignLeft)
                x += w
        line(0, heads, T.secondary, True)
        first = window(k, len(rows), fit)
        for n, i in enumerate(range(first, min(first + fit, k + 1)), 1):
            if i == k:
                painter.fillRect(QRectF(0, n * _ROW, WIDE, _ROW), QColor(T.accent_soft))
            painter.setPen(QColor(T.hairline))
            painter.drawLine(0, round(n * _ROW), round(WIDE), round(n * _ROW))
            line(n * _ROW, rows[i], T.ink, i == k)
    return WIDE, (fit + 1) * _ROW + 4, 1.0, draw


def boxes(of: Callable[[int], list[dict]], steps: int, wide: float = 106) -> Block:
    """Casillas con nombre y valor; las que cambian (``new``) van marcadas."""
    line = int(WIDE // (wide + 8))
    high = max((-(-len(of(k)) // line) for k in range(steps)), default=0) * 48.0

    def draw(painter: QPainter, k: int) -> None:
        for i, b in enumerate(of(k)):
            room = QRectF(i % line * (wide + 8) + 0.5, i // line * 48 + 0.5, wide, 42)
            _box(painter, room, T.accent_soft if b.get("new") else T.field, T.accent if b.get("new") else T.hairline)
            _cell(painter, room.adjusted(4, 2, -4, -22), b["name"], T.secondary, 11)
            _cell(painter, room.adjusted(4, 16, -4, -2), b["value"], T.ink, 13, bool(b.get("new")))
    return WIDE, high, 1.0, draw


def lines(of: Callable[[int], Sequence[str]], steps: int) -> Block:
    """Renglones que cambian en cada paso; se deja sitio para el que más tiene."""
    most = max((len(of(k)) for k in range(steps)), default=0)

    def draw(painter: QPainter, k: int) -> None:
        for i, t in enumerate(of(k)):
            words(painter, QRectF(0, i * 22, WIDE, 22), t, 13, T.ink)
    return WIDE, most * 22.0, 1.0, draw


def stages(rows: Sequence[dict], cycles: int, most: int = 14) -> Block:
    """Las etapas de cada instrucción, ciclo a ciclo: ``rows`` son las de ``qml_logic_pipeline``. El paso ``k`` es el ciclo ``k + 1``."""
    name, side = 250.0, 32.0
    fit, tall = min(int((WIDE - name) // side), cycles), min(most, len(rows))

    def draw(painter: QPainter, k: int) -> None:
        left = window(k, cycles, fit)
        started = sum(r["from"] <= k + 1 for r in rows)
        top = window(max(0, started - 1), len(rows), tall)
        for c in range(left, left + fit):
            _cell(painter, QRectF(name + (c - left) * side, 0, side, _ROW), str(c + 1), T.accent_text if c == k else T.secondary, 12, c == k)
        for n, r in enumerate(rows[top:min(top + tall, started)], 1):
            y = n * _ROW
            _cell(painter, QRectF(0, y, name - 10, _ROW), r["text"], T.ink, where=Qt.AlignmentFlag.AlignLeft)
            for j, s in enumerate(r["cells"]):
                c = r["from"] - 1 + j
                if left <= c <= k:
                    room = QRectF(name + (c - left) * side + 1.5, y + 2.5, side - 3, _ROW - 5)
                    _box(painter, room, T.error_bg if s == "×" else T.warning_bg if s in "·…" else T.accent_soft if c == k else T.field, T.accent if c == k else T.hairline)
                    _cell(painter, room, s, T.ink, 10, c == k)
    return WIDE, (tall + 1) * _ROW + 4, 1.0, draw


def shelves(columns: Sequence[dict]) -> Block:
    """Qué hay en cada marco tras cada petición: ``columns`` son las de ``qml_logic_cache``."""
    side, name = 38.0, 76.0
    fit, deep = min(int((WIDE - name) // side), len(columns)), len(columns[0]["frames"])

    def draw(painter: QPainter, k: int) -> None:
        left = window(k, len(columns), fit)
        for i, t in enumerate(["Página", *(f"Marco {j + 1}" for j in range(deep)), "Fallo"]):
            _cell(painter, QRectF(0, i * side, name, side), t, T.secondary, 12, where=Qt.AlignmentFlag.AlignLeft)
        for i in range(left, min(left + fit, k + 1)):
            x, c = name + (i - left) * side, columns[i]
            _cell(painter, QRectF(x, 0, side, side), c["page"], T.accent_text if i == k else T.ink, 14, True)
            for j, f in enumerate(c["frames"], 1):
                room = QRectF(x + 2.5, j * side + 2.5, side - 5, side - 5)
                _box(painter, room, T.error_bg if f["new"] else T.accent_soft if i == k else T.field, T.accent if f["hand"] else T.hairline)
                _cell(painter, room, f["text"], T.ink, 13, f["used"])
            _cell(painter, QRectF(x, (deep + 1) * side, side, side), "F" if c["fault"] else "", T.error_ink, 13, True)
    return WIDE, (deep + 2) * side, 1.0, draw


__all__ = ["WIDE", "boxes", "grid", "lines", "shelves", "stages", "window"]
