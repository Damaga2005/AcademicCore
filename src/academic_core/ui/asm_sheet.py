# SPDX-License-Identifier: MIT
"""Una carta ASM fuera de la pantalla: sus dibujos repartidos en hojas para un documento, y el estado de cada ciclo para el paso a paso."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QPainter

from .item_picture import made, painted
from .qml_asm_item import AsmItem

GAP = 14
#: alto de una hoja: con más, en A4 habría que encogerla y las letras no se leerían
TALL = 760


def _item(plot: dict) -> AsmItem:
    item = made(AsmItem, plot, 1)
    item.setWidth(item.implicitWidth())
    return item


def sheets(plots: list[dict], wide: float, tall: float = TALL) -> list[tuple[float, float, list[tuple[float, float, AsmItem]]]]:
    """(ancho, alto, [(x, y, dibujo)]) de cada hoja, en el orden de la carta. Un estado no se parte, aunque se salga de la medida."""
    items = [_item(p) for p in plots]
    wide = max([wide, *(i.width() for i in items)])
    rows: list[list[tuple[float, AsmItem]]] = []
    x = 0.0
    for item in items:
        if not rows or x + item.width() > wide:
            rows.append([])
            x = 0.0
        rows[-1].append((x, item))
        x += item.width() + GAP
    out: list[tuple[float, float, list[tuple[float, float, AsmItem]]]] = []
    for row in rows:
        high = max(i.height() for _x, i in row)
        y = out[-1][1] + GAP if out else 0.0
        if not out or y + high > tall:
            out.append((wide, 0.0, []))
            y = 0.0
        out[-1] = (wide, y + high, [*out[-1][2], *((x, y, i) for x, i in row)])
    return out


def pictures(plots: list[dict], wide: float = 640) -> tuple[bytes, ...]:
    """Una imagen por hoja."""
    def draw(page) -> Callable[[QPainter], None]:
        def paint(painter: QPainter) -> None:
            for x, y, item in page:
                painter.save()
                painter.translate(x, y)
                item.paint(painter)
                painter.restore()
        return paint
    return tuple(painted(w, h, draw(page)) for w, h, page in sheets(plots, wide))


def step(plots: list[dict], now: Callable[[int], dict], room: float = 920) -> tuple[float, float, float, Callable[[QPainter, int], None]]:
    """El bloque de ``step_film.stacked``: en cada paso, la carta del estado en que se está, con el camino que sigue."""
    items = {p["name"]: _item(p) for p in plots}
    wide, tall = max(i.width() for i in items.values()), max(i.height() for i in items.values())

    def paint(painter: QPainter, k: int) -> None:
        seen = now(k)
        item = items[seen["at"]]
        item.comb = seen["comb"]
        painter.translate((wide - item.width()) / 2, 0)
        item.paint(painter)
    return wide, tall, min(1.0, room / wide), paint


__all__ = ["GAP", "TALL", "pictures", "sheets", "step"]
