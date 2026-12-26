# SPDX-License-Identifier: MIT
"""La pizarra de los dibujos de Física: trazos, flechas a escala y rótulos.

Un dibujo es una lista de trazos en las unidades del problema, con «y» hacia arriba; cómo se pinta lo decide la pantalla. Los valores son los que ha
dado el motor: aquí solo se colocan. Las flechas de un mismo tipo (fuerzas entre sí, velocidades entre sí) están a escala.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from academic_core.application.math_solver import number

Point = tuple[float, float]
#: Los papeles de un trazo; la pantalla les pone color.
ROLES = ("body", "ground", "soft", "weight", "normal", "friction", "force", "speed", "ray", "plus", "minus")


@dataclass(frozen=True)
class Item:
    kind: str                                               # line, arrow, circle, ring, dot, text
    points: tuple[Point, ...]
    role: str = "body"
    text: str = ""
    r: float = 0.0                                          # radio de un círculo, en unidades del problema
    hole: float = 0.0                                       # el del hueco, si es una corona
    dash: bool = False
    fill: bool = False
    middle: bool = False                                    # el rótulo, a media flecha y no en la punta


@dataclass(frozen=True)
class Sketch:
    items: tuple[Item, ...]
    about: str                                              # para quien no lo ve
    notes: tuple[str, ...] = ()                             # lo que hay que saber para no leerlo mal
    free: bool = False                                      # los dos ejes con distinta escala


@dataclass
class Board:
    items: list[Item] = field(default_factory=list)
    said: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    free: bool = False

    def line(self, *points: Point, role: str = "body", dash: bool = False, fill: bool = False) -> None:
        self.items.append(Item("line", points, role, dash=dash, fill=fill))

    def arrow(self, a: Point, b: Point, role: str, text: str = "", dash: bool = False, middle: bool = False) -> None:
        self.items.append(Item("arrow", (a, b), role, text, dash=dash, middle=middle))

    def circle(self, c: Point, r: float, role: str = "body", fill: bool = True, dash: bool = False) -> None:
        self.items.append(Item("circle", (c,), role, r=r, fill=fill, dash=dash))

    def dot(self, c: Point, role: str = "body", text: str = "") -> None:
        self.items.append(Item("dot", (c,), role, text))

    def text(self, at: Point, text: str, role: str = "soft") -> None:
        self.items.append(Item("text", (at,), role, text))

    def label(self, at: Point, side: Point, text: str) -> None:
        """Un rótulo junto a ``at``, hacia el lado ``side``: el sitio justo lo busca la pantalla."""
        self.items.append(Item("text", (at, (at[0] + side[0], at[1] + side[1])), "body", text))

    def angle(self, c: Point, r: float, a: float, b: float, text: str) -> None:
        """El arco de un ángulo, de ``a`` a ``b`` grados, con su valor."""
        if abs(b - a) < 0.5:
            return
        self.line(*(polar(c, r, a + (b - a) * i / 24) for i in range(25)), role="soft")
        self.text(polar(c, r * 1.45, (a + b) / 2), text)

    def vectors(self, unit: str, size: float, *vectors: tuple) -> None:
        """Flechas a escala: (origen, dirección en grados, módulo con signo, papel, nombre). La mayor mide ``size``."""
        top = max((abs(v[2]) for v in vectors), default=0.0)
        for origin, angle, value, role, name in vectors:
            if top and abs(value) > 1e-9 * top:
                text = f"{name} = {num(abs(value))} {unit}"
                self.arrow(origin, polar(origin, size * value / top, angle), role, text)
                self.said.append(text)
            else:
                self.notes.append(f"{name} vale cero y no se dibuja")

    def done(self, about: str) -> Sketch:
        return Sketch(tuple(self.items), ". ".join([about, *self.said]) + ".", tuple(dict.fromkeys(self.notes)), self.free)


def num(v: float) -> str:
    """Con tres cifras; de mil a un millón, escrito entero: «35 800», no «3,58·10⁴»."""
    near = float(f"{v:.3g}")
    if 1e3 <= abs(near) < 1e6:
        return f"{int(near):,}".replace("-", "−").replace(",", "\u202f" if abs(near) >= 1e4 else "")
    return "0" if v == 0 else number(float(v), 3)


def metres(m: float) -> str:
    """Una longitud en la unidad que se lee mejor."""
    if not m:
        return "0 m"
    for size, unit in ((1e3, "km"), (1.0, "m"), (1e-2, "cm"), (1e-3, "mm"), (1e-6, "µm")):
        if abs(m) >= size:
            return f"{num(m / size)} {unit}"
    return f"{num(m / 1e-9)} nm"


def sub(i: int) -> str:
    return str(i).translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def polar(c: Point, r: float, degrees: float) -> Point:
    a = math.radians(degrees)
    return c[0] + r * math.cos(a), c[1] + r * math.sin(a)


DRAW: dict = {}


def draws(*ops: str):
    def keep(fn):
        DRAW.update(dict.fromkeys(ops, fn))
        return fn
    return keep


def into(b: Board, c: Point, r: float, role: str = "body") -> None:
    """⊗: algo que entra en el papel."""
    b.circle(c, r, role)
    d = r * math.sqrt(0.5)
    b.line((c[0] - d, c[1] - d), (c[0] + d, c[1] + d), role=role)
    b.line((c[0] - d, c[1] + d), (c[0] + d, c[1] - d), role=role)


def out_of(b: Board, c: Point, r: float, role: str = "body") -> None:
    """⊙: algo que sale del papel."""
    b.circle(c, r, role)
    b.dot(c, role)


def ring(b: Board, inner: float, outer: float, role: str = "body") -> None:
    """Una corona alrededor del origen, hueca por dentro."""
    b.items.append(Item("ring", ((0.0, 0.0),), role, r=outer, hole=inner, fill=True))


def span(b: Board, a: Point, c: Point, text: str) -> None:
    """Una cota: flecha en las dos puntas y la medida en medio."""
    mid = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
    b.items.append(Item("arrow", (mid, a), "soft"))
    b.items.append(Item("arrow", (a, c), "soft", text, middle=True))


__all__ = ["DRAW", "ROLES", "Board", "Item", "Point", "Sketch", "draws", "into", "metres", "num", "out_of", "polar", "ring", "span", "sub"]
