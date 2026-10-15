# SPDX-License-Identifier: MIT
"""2-D geometry for the shared canvas core (no Qt, no circuit knowledge).

The core is *neutral*: it knows points and boxes, never resistors or gates.
Clients (the schematic editor here, the digital editor in DL-3) hand it
bounding boxes and pin anchors and get back pixels, grid points, hit tests
and marquee picks. Keeping it Qt-free means the same logic answers a mouse
and a unit test.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

Point = tuple[float, float]


@dataclass(frozen=True)
class Bounds:
    """Axis-aligned box, already normalised (``x0 <= x1``, ``y0 <= y1``)."""

    x0: float
    y0: float
    x1: float
    y1: float

    @staticmethod
    def of(points: Iterable[Point], pad: float = 0.0) -> "Bounds":
        """Tight box around ``points``; an empty iterable gives a point box at 0."""
        xs: list[float] = []
        ys: list[float] = []
        for x, y in points:
            xs.append(x)
            ys.append(y)
        if not xs:
            return Bounds(0.0, 0.0, 0.0, 0.0)
        return Bounds(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def center(self) -> Point:
        return ((self.x0 + self.x1) / 2.0, (self.y0 + self.y1) / 2.0)

    def padded(self, d: float) -> "Bounds":
        return Bounds(self.x0 - d, self.y0 - d, self.x1 + d, self.y1 + d)

    def contains(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

    def intersects(self, other: "Bounds") -> bool:
        return not (other.x1 < self.x0 or other.x0 > self.x1
                    or other.y1 < self.y0 or other.y0 > self.y1)

    def union(self, other: "Bounds") -> "Bounds":
        return Bounds(min(self.x0, other.x0), min(self.y0, other.y0),
                      max(self.x1, other.x1), max(self.y1, other.y1))


@dataclass(frozen=True)
class Transform:
    """A point under an affine pan+scale: used by viewport and by tests."""

    scale: float = 1.0
    dx: float = 0.0
    dy: float = 0.0

    def apply(self, p: Point) -> Point:
        return (p[0] * self.scale + self.dx, p[1] * self.scale + self.dy)

    def invert(self, p: Point) -> Point:
        return ((p[0] - self.dx) / self.scale, (p[1] - self.dy) / self.scale)


def distance(a: Point, b: Point) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


__all__ = ["Point", "Bounds", "Transform", "distance"]
