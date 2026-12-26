# SPDX-License-Identifier: MIT
"""Piezas comunes para llevar a un documento lo que enseña una pantalla (``qml_notes.py`` y ``qml_notes_signals.py``)."""

from __future__ import annotations

from academic_core.application.lab_note import Picture, Table

from .plot_picture import png

LEVEL = {"ok": True, "warn": None, "bad": False}
ORBIT = {"equal": True, "axes": False, "fill": [0]}


def pictures_of(*rows) -> tuple[Picture, ...]:
    """(título, figura, opciones) de cada una; las que no hay se saltan."""
    return tuple(Picture(title, data) for title, figure, options in rows if figure and (data := png(figure, options)))


def tiles(rows) -> tuple[tuple[str, str], ...]:
    return tuple((r.get("name", r.get("label", "")), f"{r['value']} {r.get('unit', '')}".strip() + (f" ({r['note']})" if r.get("note") else "")) for r in rows)


def table(title: str, heads, rows) -> Table:
    return Table(title, tuple(heads), tuple(tuple(map(str, r)) for r in rows))


def some(title: str, heads, rows) -> tuple[Table, ...]:
    """La tabla, o nada si no tiene filas."""
    return (table(title, heads, rows),) if rows else ()


__all__ = ["LEVEL", "ORBIT", "pictures_of", "some", "table", "tiles"]
