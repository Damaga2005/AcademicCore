# SPDX-License-Identifier: MIT
"""Grid spatial index: culling and hit testing without scanning everything.

Bounding boxes are bucketed into square cells; a query only visits the cells
its box touches. Deterministic order (insertion order) so a hit test on the
last drawn element behaves the same every run.
"""

from __future__ import annotations

from academic_core.ui.canvas.geometry import Bounds


class SpatialIndex:
    """``id -> Bounds`` with a cell hash for range and point queries."""

    def __init__(self, cell: float = 8.0):
        if cell <= 0:
            raise ValueError("el lado de celda debe ser positivo")
        self.cell = float(cell)
        self._bounds: dict[object, Bounds] = {}
        self._order: dict[object, int] = {}
        self._cells: dict[tuple[int, int], set] = {}
        self._seq = 0

    def _cells_of(self, box: Bounds) -> list[tuple[int, int]]:
        c = self.cell
        ix0, iy0 = int(box.x0 // c), int(box.y0 // c)
        ix1, iy1 = int(box.x1 // c), int(box.y1 // c)
        return [(ix, iy) for ix in range(ix0, ix1 + 1)
                for iy in range(iy0, iy1 + 1)]

    def insert(self, key: object, box: Bounds) -> None:
        self.remove(key)
        self._bounds[key] = box
        self._order[key] = self._seq
        self._seq += 1
        for cell in self._cells_of(box):
            self._cells.setdefault(cell, set()).add(key)

    def remove(self, key: object) -> None:
        box = self._bounds.pop(key, None)
        if box is None:
            return
        self._order.pop(key, None)
        for cell in self._cells_of(box):
            bucket = self._cells.get(cell)
            if bucket:
                bucket.discard(key)
                if not bucket:
                    del self._cells[cell]

    def clear(self) -> None:
        self._bounds.clear()
        self._order.clear()
        self._cells.clear()
        self._seq = 0

    def query(self, box: Bounds) -> list:
        """Keys whose box intersects ``box``, in insertion order."""
        seen: set = set()
        for cell in self._cells_of(box):
            seen.update(self._cells.get(cell, ()))
        hits = [k for k in seen if self._bounds[k].intersects(box)]
        return sorted(hits, key=lambda k: self._order.get(k, 0))

    def at(self, x: float, y: float) -> list:
        """Keys whose box contains the point, in insertion order."""
        return [k for k in self.query(Bounds(x, y, x, y))
                if self._bounds[k].contains(x, y)]

    def box(self, key: object) -> Bounds | None:
        return self._bounds.get(key)

    def __contains__(self, key: object) -> bool:
        return key in self._bounds

    def __len__(self) -> int:
        return len(self._bounds)

    def move(self, key: object, box: Bounds) -> None:
        self.insert(key, box)


__all__ = ["SpatialIndex"]
