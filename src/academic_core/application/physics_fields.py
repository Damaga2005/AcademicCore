# SPDX-License-Identifier: MIT
"""Líneas de campo de cargas puntuales en un plano."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Point


def _field(charges: list, x: float, y: float) -> Point:
    ex = ey = 0.0
    sqrt = math.sqrt
    for q, cx, cy in charges:
        dx = x - cx
        dy = y - cy
        d2 = dx * dx + dy * dy
        if d2:
            inv = q / (d2 * sqrt(d2))
            ex += inv * dx
            ey += inv * dy
    return ex, ey


def field_line(charges: list, x: float, y: float, way: int, size: float) -> list[Point]:
    """Una línea de campo desde un punto, siguiéndola con Runge-Kutta 4 hasta una carga o hasta salir de la vista."""
    out = [(x, y)]
    h = way * size / 90

    def unit(px: float, py: float) -> Point:
        ex, ey = _field(charges, px, py)
        n = math.hypot(ex, ey)
        return (ex / n, ey / n) if n else (0.0, 0.0)
    cx, cy = (sum(c[k] for c in charges) / len(charges) for k in (1, 2))
    for _ in range(700):
        a = unit(x, y)
        b = unit(x + h * a[0] / 2, y + h * a[1] / 2)
        c = unit(x + h * b[0] / 2, y + h * b[1] / 2)
        d = unit(x + h * c[0], y + h * c[1])
        dx, dy = (h * (a[k] + 2 * b[k] + 2 * c[k] + d[k]) / 6 for k in (0, 1))
        if math.hypot(dx, dy) < 0.2 * abs(h):               # un punto de campo nulo
            break
        x, y = x + dx, y + dy
        out.append((x, y))
        if abs(x - cx) > 1.5 * size or abs(y - cy) > 1.1 * size or any(q * way < 0 and math.hypot(x - px, y - py) < size / 45 for q, px, py in charges):
            break
    return out


__all__ = ["field_line"]
