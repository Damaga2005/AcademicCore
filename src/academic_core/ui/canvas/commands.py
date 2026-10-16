# SPDX-License-Identifier: MIT
"""A small labelled command stack (undo/redo) for the canvas core.

Reference implementation for clients that have no domain history of their
own. The schematic editor does *not* use it: its states are ``Circuit``
objects and its reversible edits are guaranteed by ``circuits.editor``
(``Historial``), which the panel drives. Clients like DL-3, whose document
is geometric, can adopt this one: it stores snapshots, labels each step for
the UI and never re-executes the operation on redo (redo is a pointer move,
so nothing can diverge).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

LIMIT = 100


@dataclass(frozen=True)
class Entry:
    label: str
    state: object


class SnapshotStack:
    """Undo/redo over immutable snapshots. Empty ends return ``False``."""

    def __init__(self, state: object, limit: int = LIMIT):
        if limit < 1:
            raise ValueError("el límite del historial debe ser al menos 1")
        self._past: list[Entry] = []
        self._future: list[Entry] = []
        self._state = state
        self._limit = limit

    @property
    def state(self) -> object:
        return self._state

    def apply(self, label: str, fn: Callable, *args, **kwargs) -> object:
        """Compute ``fn(state, *args)`` and record it under ``label``."""
        return self.push(label, fn(self._state, *args, **kwargs))

    def push(self, label: str, state: object) -> object:
        """Record an already-computed state."""
        self._past.append(Entry(label, self._state))
        if len(self._past) > self._limit:
            self._past.pop(0)
        self._future.clear()
        self._state = state
        return state

    def undo(self) -> bool:
        if not self._past:
            return False
        entry = self._past.pop()
        self._future.append(Entry(entry.label, self._state))
        self._state = entry.state
        return True

    def redo(self) -> bool:
        if not self._future:
            return False
        entry = self._future.pop()
        self._past.append(Entry(entry.label, self._state))
        self._state = entry.state
        return True

    @property
    def can_undo(self) -> bool:
        return bool(self._past)

    @property
    def can_redo(self) -> bool:
        return bool(self._future)

    @property
    def undo_label(self) -> str:
        return self._past[-1].label if self._past else ""

    @property
    def redo_label(self) -> str:
        return self._future[-1].label if self._future else ""

    def reset(self, state: object) -> None:
        self._past.clear()
        self._future.clear()
        self._state = state


__all__ = ["SnapshotStack", "Entry", "LIMIT"]
