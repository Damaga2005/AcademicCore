# SPDX-License-Identifier: MIT
"""Orthogonal wire routing (neutral, in grid units).

Two pins are joined by a staircase of straight segments, never a diagonal,
because that is how a schematic is drawn by hand. The default split is the
midpoint of the free axis; aligned points collapse to one straight segment.
"""

from __future__ import annotations

from academic_core.ui.canvas.geometry import Point

Split = float


def orthogonal(a: Point, b: Point, split: Split = 0.5,
               mode: str = "auto") -> tuple[Point, ...]:
    """Polyline from ``a`` to ``b`` with horizontal/vertical segments.

    ``mode``: ``auto`` (straight if aligned, else elbow), ``h`` (horizontal
    first), ``v`` (vertical first). ``split`` places the elbow between the
    two endpoints on the free axis (0.5 = middle).
    """
    ax, ay = a
    bx, by = b
    if mode not in ("auto", "h", "v"):
        raise ValueError(f"modo de enrutado desconocido: {mode}")
    if ay == by or ax == bx:
        return (a, b)
    if mode == "v":
        my = ay + (by - ay) * split
        return (a, (ax, my), (bx, my), b)
    mx = ax + (bx - ax) * split
    return (a, (mx, ay), (mx, by), b)


def length(polyline: tuple[Point, ...]) -> float:
    total = 0.0
    for (x0, y0), (x1, y1) in zip(polyline, polyline[1:]):
        total += abs(x1 - x0) + abs(y1 - y0)
    return total


__all__ = ["orthogonal", "length"]
