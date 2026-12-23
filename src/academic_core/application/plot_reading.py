# SPDX-License-Identifier: MIT
"""Leer una gráfica de una imagen: calibrar los ejes con dos valores de cada uno y seguir el color de la curva.

Las posiciones en la imagen van de 0 a 1. La calibración admite fotos giradas o inclinadas (es afín) y ejes logarítmicos; no corrige
la perspectiva ni la curvatura del papel.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, log10

from academic_core.errors import ValidationError

Spot = tuple[float, float]


@dataclass(frozen=True)
class Axes:
    """Un punto con valor conocido por extremo: dos sobre el eje x y dos sobre el eje y."""

    x: tuple[Spot, Spot]
    y: tuple[Spot, Spot]
    x_values: tuple[float, float]
    y_values: tuple[float, float]
    x_log: bool = False
    y_log: bool = False

    def __post_init__(self) -> None:
        for name, values, is_log in (("x", self.x_values, self.x_log), ("y", self.y_values, self.y_log)):
            if not all(map(isfinite, values)) or values[0] == values[1]:
                raise ValidationError(f"Los dos valores del eje {name} tienen que ser distintos.")
            if is_log and min(values) <= 0:
                raise ValidationError(f"En un eje logarítmico los valores son mayores que cero. Revisa el eje {name}.")
        a, b, c, d = self._basis()
        if abs(a * d - b * c) < 1e-3 * (a * a + c * c) ** 0.5 * (b * b + d * d) ** 0.5 or not (a or c) or not (b or d):
            raise ValidationError("Los puntos de los dos ejes están casi en la misma línea. Márcalos otra vez.")

    def _basis(self) -> tuple[float, float, float, float]:
        (x1, x2), (y1, y2) = self.x, self.y
        return x2[0] - x1[0], y2[0] - y1[0], x2[1] - x1[1], y2[1] - y1[1]

    @staticmethod
    def _along(t: float, values: tuple[float, float], is_log: bool) -> float:
        if is_log:
            a, b = map(log10, values)
            return 10 ** (a + t * (b - a))
        return values[0] + t * (values[1] - values[0])

    @staticmethod
    def _back(v: float, values: tuple[float, float], is_log: bool) -> float:
        if is_log:
            if v <= 0:
                raise ValueError
            a, b = map(log10, values)
            return (log10(v) - a) / (b - a)
        return (v - values[0]) / (values[1] - values[0])

    def read(self, u: float, v: float) -> tuple[float, float]:
        a, b, c, d = self._basis()
        det = a * d - b * c
        s = ((u - self.x[0][0]) * d - (v - self.x[0][1]) * b) / det
        t = ((v - self.y[0][1]) * a - (u - self.y[0][0]) * c) / det
        return self._along(s, self.x_values, self.x_log), self._along(t, self.y_values, self.y_log)

    def place(self, x: float, y: float) -> Spot | None:
        """Dónde cae en la imagen, o nada si no cabe en un eje logarítmico."""
        a, b, c, d = self._basis()
        det = a * d - b * c
        try:
            s, t = self._back(x, self.x_values, self.x_log), self._back(y, self.y_values, self.y_log)
        except ValueError:
            return None
        # s y t son coordenadas oblicuas desde orígenes distintos: s·X + t'·Y desde x₁, con t' = t − t(x₁)
        t0 = ((self.x[0][1] - self.y[0][1]) * a - (self.x[0][0] - self.y[0][0]) * c) / det
        return self.x[0][0] + s * a + (t - t0) * b, self.x[0][1] + s * c + (t - t0) * d

    def tick(self, spot: Spot, du: float, dv: float) -> float:
        """Cuánto cambia y al moverse un píxel: lo que puede fallar la lectura."""
        y = self.read(*spot)[1]
        return max(abs(self.read(spot[0], spot[1] + dv)[1] - y), abs(self.read(spot[0] + du, spot[1])[1] - y) if not dv else 0.0)


def _far(a, b) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


def follow(rgb: bytes, w: int, h: int, spot: Spot, tolerance: int = 60, most: int = 160) -> list[Spot]:
    """La curva del color que hay en ``spot``, columna a columna hacia los dos lados.

    En cada columna elige la mancha de ese color que mejor sigue la dirección que llevaba. Salta huecos cortos (cruces, guiones).
    Con una rejilla o unos ejes del mismo color que la curva puede desviarse: por eso el resultado se enseña encima de la imagen.
    """
    if len(rgb) != 3 * w * h or w < 2 or h < 2:
        raise ValidationError("La imagen no se puede leer.")

    def px(i, j):
        k = 3 * (j * w + i)
        return rgb[k], rgb[k + 1], rgb[k + 2]
    cx, cy = min(w - 1, max(0, round(spot[0] * w))), min(h - 1, max(0, round(spot[1] * h)))
    around = [px(i, j) for i in range(max(0, cx - 25), min(w, cx + 26), 2) for j in range(max(0, cy - 25), min(h, cy + 26), 2)]
    paper = tuple(sorted(p[c] for p in around)[len(around) // 2] for c in range(3))
    near = [(i, j) for i in range(max(0, cx - 4), min(w, cx + 5)) for j in range(max(0, cy - 4), min(h, cy + 5))]
    ci, cj = max(near, key=lambda q: _far(px(*q), paper) - 4 * (abs(q[0] - cx) + abs(q[1] - cy)))
    ink = px(ci, cj)
    contrast = _far(ink, paper)
    if contrast < 40:
        raise ValidationError("Ahí no se distingue ninguna línea. Pulsa justo encima de la curva.")
    tolerance = min(tolerance, contrast // 2)

    def runs(i):
        out, start = [], None
        for j in range(h):
            on = _far(px(i, j), ink) <= tolerance
            if on and start is None:
                start = j
            elif not on and start is not None:
                out.append((start, j - 1))
                start = None
        if start is not None:
            out.append((start, h - 1))
        return out
    first = min(runs(ci), key=lambda r: 0 if r[0] <= cj <= r[1] else min(abs(cj - r[0]), abs(cj - r[1])))
    found = {ci: (first[0] + first[1]) / 2}
    gap = max(6, w // 60)
    for way in (1, -1):
        trail, last, i, high = [found[ci]], ci, ci + way, first[1] - first[0] + 1
        while 0 <= i < w and abs(i - last) <= gap:
            back = min(8, len(trail) - 1)
            slope = (trail[-1] - trail[-1 - back]) / back if back else 0.0
            guess = trail[-1] + slope * abs(i - last)
            reach = 2 + 0.4 * high + 0.4 * abs(slope) + 0.6 * abs(i - last)
            ahead = [(max(r[0] - guess, guess - r[1], 0.0), r) for r in runs(i)]
            close = [q for q in ahead if q[0] <= reach]
            if close:
                r = min(close, key=lambda q: (q[0], abs((q[1][0] + q[1][1]) / 2 - guess)))[1]
                tall = r[1] - r[0] + 1
                if tall > 3 * high + 6 and tall > 6 * abs(slope) + 12:
                    middle = min(max(guess, r[0]), r[1])    # cruza una línea vertical del mismo color: se sigue de largo
                else:
                    middle, high = (r[0] + r[1]) / 2, 0.8 * high + 0.2 * tall
                trail.append(middle)
                found[i], last = middle, i
            i += way
    if len(found) < 5:
        raise ValidationError("La línea se corta enseguida. Prueba en otro punto o marca los puntos a mano.")
    xs = sorted(found)
    keep = xs if len(xs) <= most else [xs[round(k * (len(xs) - 1) / (most - 1))] for k in range(most)]
    return [((i + 0.5) / w, (found[i] + 0.5) / h) for i in keep]


__all__ = ["Axes", "Spot", "follow"]
