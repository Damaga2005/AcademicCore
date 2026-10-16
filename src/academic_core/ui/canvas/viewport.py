# SPDX-License-Identifier: MIT
"""Viewport: grid <-> pixels with zoom and pan (neutral, no Qt).

One grid unit is ``grid`` pixels at ``zoom == 1``; ``unit()`` is the pixel
size of a grid step at the current zoom. ``fit`` frames a set of grid points
inside a widget of a given size; ``visible_grid_box`` is what culling uses to
skip what is off-screen.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from academic_core.ui.canvas.geometry import Bounds, Point

MIN_ZOOM = 0.3
MAX_ZOOM = 3.0


@dataclass
class Viewport:
    grid: float = 20.0
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0
    min_zoom: float = MIN_ZOOM
    max_zoom: float = MAX_ZOOM

    def unit(self) -> float:
        """Pixels per grid step at the current zoom."""
        return self.grid * self.zoom

    # -- conversions -------------------------------------------------------------------
    def to_px(self, gx: float, gy: float) -> Point:
        u = self.unit()
        return (gx * u + self.pan_x, gy * u + self.pan_y)

    def to_grid(self, px: float, py: float) -> tuple[int, int]:
        u = self.unit()
        return round((px - self.pan_x) / u), round((py - self.pan_y) / u)

    # -- pan / zoom --------------------------------------------------------------------
    def pan_by(self, dx: float, dy: float) -> None:
        self.pan_x += dx
        self.pan_y += dy

    def _clamp(self, zoom: float) -> float:
        return max(self.min_zoom, min(self.max_zoom, zoom))

    def zoom_at(self, factor: float, px: float, py: float) -> None:
        """Zoom keeping the grid point under ``(px, py)`` fixed on screen."""
        before = self.to_grid(px, py)
        self.zoom = self._clamp(self.zoom * factor)
        after = self.to_px(*before)
        self.pan_x += px - after[0]
        self.pan_y += py - after[1]

    def fit(self, points: Iterable[Point], width: float, height: float,
            margin: float = 3.0) -> None:
        """Frame every grid point inside ``width`` x ``height`` pixels."""
        pts = list(points)
        if not pts:
            self.zoom = 1.0
            self.pan_x, self.pan_y = width / 2.0, height / 2.0
            return
        box = Bounds.of(pts, pad=margin)
        self.zoom = self._clamp(min(width / (box.width * self.grid),
                                    height / (box.height * self.grid)))
        cx, cy = box.center
        self.pan_x = width / 2.0 - cx * self.unit()
        self.pan_y = height / 2.0 - cy * self.unit()

    # -- culling -----------------------------------------------------------------------
    def visible_grid_box(self, width: float, height: float) -> Bounds:
        """Grid-space box currently on screen, for culling and marquee limits."""
        x0, y0 = self.to_grid(0.0, 0.0)
        x1, y1 = self.to_grid(width, height)
        return Bounds(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


__all__ = ["Viewport", "MIN_ZOOM", "MAX_ZOOM"]
