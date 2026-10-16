# SPDX-License-Identifier: MIT
"""The minimal document protocol the canvas core draws.

A client document (``SchematicDoc`` here, the digital equivalent in DL-3)
only has to answer four geometric questions and validate itself. Everything
else the core needs — boxes, pins, wires, rules — is expressed in terms of
these, so the core stays free of any knowledge of components or gates. The
protocol is structural: no base class to inherit, just these names.
"""

from __future__ import annotations

from typing import Iterable, Protocol, runtime_checkable

from academic_core.ui.canvas.geometry import Bounds, Point


@runtime_checkable
class CanvasDoc(Protocol):
    def elements(self) -> Iterable[tuple[object, Bounds]]:
        """Every drawable element with its bounding box in grid units."""

    def pins(self) -> Iterable[tuple[object, str, Point]]:
        """Every connection anchor: ``(element_id, pin_name, grid point)``."""

    def wires(self) -> Iterable[tuple[Point, ...]]:
        """Every wire as a polyline of grid points."""

    def validate(self) -> list[str]:
        """Reasons the document cannot be drawn/edited; empty means fine."""


__all__ = ["CanvasDoc"]
