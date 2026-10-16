# SPDX-License-Identifier: MIT
"""Symbol styles (IEC 60617 by default, ANSI/IEEE alternable) as data.

The style never changes *what* a component is, only how it is drawn, so it
is a property of the canvas and not of the circuit. Only the glyphs that
really differ between standards are listed; everything else is shared.
Decision D5 of the lab: IEC is the default.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SymbolStyle:
    id: str
    name: str
    resistor: str  # "rect" | "zigzag"
    source_glyph: str = "circle"

    def __str__(self) -> str:  # what the combo shows
        return self.name


IEC = SymbolStyle("iec", "IEC 60617", "rect")
ANSI = SymbolStyle("ansi", "ANSI/IEEE", "zigzag")
STYLES: dict[str, SymbolStyle] = {s.id: s for s in (IEC, ANSI)}
DEFAULT_STYLE = IEC


def get_style(style_id: str | None) -> SymbolStyle:
    """Style by id, falling back to the default rather than raising (a stored
    ``circuits/1`` from before styles existed has no style)."""
    return STYLES.get((style_id or "").strip().lower(), DEFAULT_STYLE)


def style_ids() -> tuple[str, ...]:
    return tuple(STYLES)


__all__ = ["SymbolStyle", "IEC", "ANSI", "STYLES", "DEFAULT_STYLE",
           "get_style", "style_ids"]
