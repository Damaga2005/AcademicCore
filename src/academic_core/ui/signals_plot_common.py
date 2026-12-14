"""Utilidades comunes de dibujo para los widgets de SignalsLab (tokens, color)."""
from __future__ import annotations
from PySide6.QtGui import (
    QColor,
)
from academic_core.ui.theme import live as _C

# ---------------------------------------------------------------------------
# Helper Utilities
# ---------------------------------------------------------------------------

def _tok(name: str, alpha: float | int | None = None) -> QColor:
    """A colour from the live theme tokens (spec §7.11, D11), optionally translucent.

    Read at draw time, so the plots follow the light/dark switch. ``name`` is a ``Tokens``
    field or ``seriesN``; ``alpha`` is 0-255 and is clamped.
    """
    c = QColor(getattr(_C, name))
    if alpha is not None:
        c.setAlpha(max(0, min(255, int(alpha))))
    return c


def _rgba(name: str, alpha: float) -> str:
    """CSS/SVG ``rgba(...)`` of a theme token with opacity ``alpha`` (0-1)."""
    c = QColor(getattr(_C, name))
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha:g})"


def _colormap_inferno(val: float) -> QColor:
    """Perceptual thermal colormap (val in [0.0, 1.0])."""
    v = max(0.0, min(1.0, val))
    if v < 0.25:
        t = v / 0.25
        return QColor(int(15 + 40 * t), int(10 + 20 * t), int(50 + 120 * t))
    elif v < 0.5:
        t = (v - 0.25) / 0.25
        return QColor(int(55 + 130 * t), int(30 + 30 * t), int(170 - 70 * t))
    elif v < 0.75:
        t = (v - 0.5) / 0.25
        return QColor(int(185 + 50 * t), int(60 + 80 * t), int(100 - 80 * t))
    else:
        t = (v - 0.75) / 0.25
        return QColor(int(235 + 20 * t), int(140 + 100 * t), int(20 + 180 * t))


