# SPDX-License-Identifier: MIT
"""Selection set and marquee picking (neutral, immutable).

A selection is a set of opaque ids. The canvas never asks what an id *is*:
it adds, removes and toggles them, and lets a rule or the client decide what
an operation means. Immutable so undo can keep the previous selection
without copying.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.ui.canvas.geometry import Bounds
from academic_core.ui.canvas.spatial import SpatialIndex


@dataclass(frozen=True)
class Selection:
    ids: frozenset = frozenset()

    def has(self, item) -> bool:
        return item in self.ids

    def add(self, *items) -> "Selection":
        return Selection(self.ids | frozenset(items))

    def remove(self, *items) -> "Selection":
        return Selection(self.ids - frozenset(items))

    def toggle(self, item) -> "Selection":
        return self.remove(item) if item in self.ids else self.add(item)

    def clear(self) -> "Selection":
        return Selection()

    def marquee(self, index: SpatialIndex, box: Bounds,
                mode: str = "touch") -> "Selection":
        """Ids whose box is inside ``box`` (``touch``) or fully inside it."""
        hits = [k for k in index.query(box)
                if mode == "touch" or _inside(index.box(k), box)]
        return Selection(frozenset(hits))

    def __len__(self) -> int:
        return len(self.ids)

    def __iter__(self):
        return iter(sorted(self.ids, key=str))

    def __bool__(self) -> bool:
        return bool(self.ids)


def _inside(inner: Bounds | None, outer: Bounds) -> bool:
    if inner is None:
        return False
    return (outer.x0 <= inner.x0 and outer.y0 <= inner.y0
            and inner.x1 <= outer.x1 and inner.y1 <= outer.y1)


__all__ = ["Selection"]
