# SPDX-License-Identifier: MIT
"""Lucide icons (spec visual-shell §5), painted in a theme token.

The SVGs are vendored unchanged in ``resources/icons/lucide`` (version and integrity in
its README). Painting swaps ``currentColor`` for the token and sets the stroke so it is
1.5 px at the final size, at device-pixel-ratio 2.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_DIR = Path(__file__).resolve().parents[1] / "resources" / "icons" / "lucide"
BRAND_SVG = ICON_DIR.parent / "brand.svg"  # the app's own isotype (spec §6.2), not Lucide
STROKE_PX = 1.5
SCALE = 2

# Every icon the spec §5 table names; tests/test_icons_present.py checks each one exists.
ICON_NAMES = (
    "house", "graduation-cap", "clipboard-check", "circuit-board",
    "settings", "palette", "database", "info",
    "chevron-right", "chevron-down", "chevron-left", "panel-left-close", "panel-left-open",
    "search", "plus", "download", "folder-open", "save", "upload",
    "play", "rotate-ccw", "square", "volume-2",
    "undo-2", "redo-2", "copy", "scissors", "clipboard-paste", "trash-2",
    "ellipsis", "maximize-2", "minimize-2",
)


@lru_cache(maxsize=None)
def icon_pixmap(name: str, color: str, px: int = 16) -> QPixmap:
    """``name`` painted in ``color`` at ``px`` logical pixels. Cached per (name, color, px)."""
    path = BRAND_SVG if name == "brand" else ICON_DIR / f"{name}.svg"
    svg = path.read_text(encoding="utf-8")
    svg = svg.replace("currentColor", color).replace(
        'stroke-width="2"', f'stroke-width="{STROKE_PX * 24 / px:g}"')
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid():
        raise ValueError(f"invalid SVG icon: {name}")
    pm = QPixmap(px * SCALE, px * SCALE)
    pm.setDevicePixelRatio(SCALE)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, px, px))
    painter.end()
    return pm


def make_icon(name: str, normal: str, active: str | None = None, px: int = 16) -> QIcon:
    """Icon ``name`` in ``normal``; ``active`` colours the checked state."""
    icon = QIcon()
    for color, state in ((normal, QIcon.State.Off), (active or normal, QIcon.State.On)):
        icon.addPixmap(icon_pixmap(name, color, px), QIcon.Mode.Normal, state)
    return icon
