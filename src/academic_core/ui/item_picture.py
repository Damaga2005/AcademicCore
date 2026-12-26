# SPDX-License-Identifier: MIT
"""Lo que pinta un elemento de QML (diagrama de estados, cronograma, registros), en un PNG para una hoja en blanco."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QColor, QImage, QPainter

from . import theme
from .plot_picture import png_bytes


def colors() -> dict[str, str]:
    """Todos los papeles que usan ``StateItem``, ``WaveItem``, ``PathItem``, ``EdgeItem`` y ``ShiftItem``, siempre en claro."""
    t = theme.LIGHT
    return {"ink": t.ink, "dim": t.secondary, "line": t.secondary, "card": t.card, "soft": t.accent_soft, "hot": t.accent, "grid": t.border_control, "clock": t.secondary, "data": t.series[0], "moving": t.field,
            "good": t.accent_soft, "bad": t.error_bg, "badInk": t.error_ink, "goodInk": t.success_ink, "mark": t.accent, "blur": t.field, "input": t.series[0], "output": t.series[1], "made": t.series[1], "mine": t.series[2], "read": t.series[2], "bus": t.secondary, "wrong": t.error_bg,
            **{f"group{i}": t.series[i % len(t.series)] for i in range(6)}}


def made(kind: type, plot: dict, width: float, height: float = 0, **more):
    """El elemento, listo para pintarlo; sin ``height``, con la que él pide."""
    item = kind()
    item.setWidth(width)
    for name, value in {"family": "Inter", "colors": colors(), "plot": plot, **more}.items():
        setattr(item, name, value)
    item.setHeight(height or item.implicitHeight())
    return item


def drawn(kind: type, plot: dict | None, width: float, height: float = 0, scale: float = 2.5, **more) -> bytes:
    """``kind`` es la clase del elemento; sin ``height``, la que él pide. Vacío si no hay nada que pintar."""
    if not plot:
        return b""
    item = made(kind, plot, width, height, **more)
    if item.height() <= 0:
        return b""
    return painted(width, item.height(), item.paint, scale)


def painted(width: float, height: float, paint: Callable[[QPainter], None], scale: float = 2.5) -> bytes:
    """Lo que pinte ``paint`` en ``width`` × ``height``, sobre blanco."""
    image = QImage(round(width * scale), round(height * scale), QImage.Format.Format_RGB32)
    image.fill(QColor(theme.LIGHT.card))
    painter = QPainter(image)
    try:
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        painter.scale(scale, scale)
        paint(painter)
    finally:
        painter.end()
    return png_bytes(image)


__all__ = ["colors", "drawn", "made", "painted"]
