# SPDX-License-Identifier: MIT
"""Mini-map: maps a drawing's bounds and the current view into a device rect.

Neutral and Qt-free, like the rest of the core: the client hands it grid-space
boxes and the corner rectangle it reserved and gets back device rectangles to
draw plus a grid point for a click. Keeping the maths here means the editor
only paints and forwards the mouse.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.ui.canvas.geometry import Bounds

INF = float("inf")


@dataclass(frozen=True)
class MiniMap:
    """``content`` and ``view`` are grid-space boxes; ``rect`` is device pixels."""

    content: Bounds
    view: Bounds
    rect: tuple[float, float, float, float]   # x, y, width, height

    @property
    def scale(self) -> float:
        """Device pixels per grid unit: fits ``content`` inside the rect, no stretch."""
        c = self.content
        w, h = self.rect[2], self.rect[3]
        sx = w / c.width if c.width > 0 else INF
        sy = h / c.height if c.height > 0 else INF
        s = min(sx, sy)
        return 1.0 if s in (0.0, INF) else s

    def _origin(self) -> tuple[float, float]:
        """Top-left of the content inside the rect (letterboxed, centred)."""
        c = self.content
        s = self.scale
        return (self.rect[0] + (self.rect[2] - c.width * s) / 2.0,
                self.rect[1] + (self.rect[3] - c.height * s) / 2.0)

    def device_box(self, box: Bounds) -> tuple[float, float, float, float]:
        """``box`` (grid) as ``(x, y, w, h)`` in device pixels inside the rect."""
        s = self.scale
        ox, oy = self._origin()
        return (ox + (box.x0 - self.content.x0) * s,
                oy + (box.y0 - self.content.y0) * s,
                box.width * s, box.height * s)

    def content_rect(self) -> tuple[float, float, float, float]:
        return self.device_box(self.content)

    def view_rect(self) -> tuple[float, float, float, float]:
        return self.device_box(self.view)

    def grid_at(self, px: float, py: float) -> tuple[float, float]:
        """Grid point under a device click inside the map (the new view centre)."""
        s = self.scale
        ox, oy = self._origin()
        return (self.content.x0 + (px - ox) / s,
                self.content.y0 + (py - oy) / s)


__all__ = ["MiniMap"]
