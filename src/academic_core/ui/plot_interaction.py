# SPDX-License-Identifier: MIT
"""Zoom, pan, cursors and axis synchronisation for SignalsLab plots.

SIG-GAP-01, §19.3 (2026-12-18). Pure functions (no Qt) compute the new view
ranges and the cursor read-out, so they are testable on their own; the
widgets only translate keys/mouse into calls:

* keyboard: ``+``/``=`` zoom in ×2, ``-`` zoom out ×2, ``0`` reset,
  arrows pan 10 % of the visible span; mouse wheel zooms around the pointer;
* two cursors A and B (left click = A, Shift+click = B; keys ``A``/``B``
  place them at the centre, ``,``/``.`` move the last one by 1 % of the
  span) with a read-out of ``Δx`` and, per series, ``y(A)``, ``y(B)`` and
  ``Δy`` by linear interpolation between the plotted samples (no
  extrapolation: outside a series' x range the value is ``None``);
* :class:`AxisLink` keeps one axis of several views equal (e.g. the Welch
  PSD frequency axis and the spectrogram frequency axis of tab 5).

Log axes zoom and pan in ``log10`` space so a decade keeps its width.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

Range = Tuple[float, float]

ZOOM_FACTOR = 2.0
PAN_FRACTION = 0.10
CURSOR_STEP = 0.01


def _to(v: float, log: bool) -> float:
    return math.log10(v) if log else v


def _from(v: float, log: bool) -> float:
    return 10.0 ** v if log else v


def _valid(r: Range, log: bool) -> bool:
    lo, hi = r
    return (math.isfinite(lo) and math.isfinite(hi) and hi > lo and (not log or lo > 0))


def zoom_range(r: Range, factor: float, centre: Optional[float] = None, log: bool = False) -> Range:
    """Range scaled by ``1/factor`` around ``centre`` (default: middle).

    ``factor > 1`` zooms in. The centre keeps its position on screen."""
    if not _valid(r, log) or not (math.isfinite(factor) and factor > 0):
        raise ValueError(f"rango o factor no válido: {r}, {factor}")
    a, b = _to(r[0], log), _to(r[1], log)
    c = (a + b) / 2.0 if centre is None else _to(centre, log)
    na, nb = c - (c - a) / factor, c + (b - c) / factor
    return (_from(na, log), _from(nb, log))


def pan_range(r: Range, fraction: float, log: bool = False) -> Range:
    """Range shifted by ``fraction`` of its span (positive = towards higher values)."""
    if not _valid(r, log):
        raise ValueError(f"rango no válido: {r}")
    a, b = _to(r[0], log), _to(r[1], log)
    d = (b - a) * fraction
    return (_from(a + d, log), _from(b + d, log))


def interp_at(xs: Sequence[float], ys: Sequence[float], x: float) -> Optional[float]:
    """Linear interpolation of the finite samples at ``x``; None outside the
    sampled x range, across a non-finite gap, or for empty data. ``xs`` may be
    in any order (sorted internally)."""
    pts = sorted((float(a), float(b)) for a, b in zip(xs, ys))
    if not pts or not math.isfinite(x):
        return None
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            if not all(math.isfinite(v) for v in (x0, y0, x1, y1)):
                return None
            if x1 == x0:
                return y0
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    if len(pts) == 1 and pts[0][0] == x and math.isfinite(pts[0][1]):
        return pts[0][1]
    return None


@dataclass(frozen=True)
class CursorRow:
    series: str
    y_a: Optional[float]
    y_b: Optional[float]

    @property
    def dy(self) -> Optional[float]:
        return None if self.y_a is None or self.y_b is None else self.y_b - self.y_a


@dataclass(frozen=True)
class CursorReadout:
    x_a: Optional[float]
    x_b: Optional[float]
    rows: Tuple[CursorRow, ...]

    @property
    def dx(self) -> Optional[float]:
        return None if self.x_a is None or self.x_b is None else self.x_b - self.x_a

    def text(self, fmt: Callable[[float], str] = lambda v: f"{v:.6g}") -> str:
        def f(v):
            return "—" if v is None else fmt(v)

        parts = [f"A: x={f(self.x_a)}", f"B: x={f(self.x_b)}", f"Δx={f(self.dx)}"]
        for r in self.rows:
            parts.append(f"{r.series}: y(A)={f(r.y_a)} y(B)={f(r.y_b)} Δy={f(r.dy)}")
        return " · ".join(parts)


def cursor_readout(series: Sequence[Tuple[str, Sequence[float], Sequence[float]]],
                   x_a: Optional[float], x_b: Optional[float]) -> CursorReadout:
    rows = tuple(CursorRow(name,
                           None if x_a is None else interp_at(xs, ys, x_a),
                           None if x_b is None else interp_at(xs, ys, x_b))
                 for name, xs, ys in series)
    return CursorReadout(x_a, x_b, rows)


class AxisLink:
    """Keep one axis range equal across views.

    Each member is ``(get_range, set_range)``; a view calls
    :meth:`changed` with its new range after a user zoom/pan and every other
    member receives it. Re-entrant calls are ignored (no feedback loop)."""

    def __init__(self) -> None:
        self._members: List[Tuple[object, Callable[[Optional[Range]], None]]] = []
        self._busy = False

    def add(self, owner: object, set_range: Callable[[Optional[Range]], None]) -> None:
        self._members.append((owner, set_range))

    def changed(self, source: object, r: Optional[Range]) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            for owner, setter in self._members:
                if owner is not source:
                    setter(r)
        finally:
            self._busy = False
