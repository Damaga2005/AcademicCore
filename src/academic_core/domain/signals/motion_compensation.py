# SPDX-License-Identifier: MIT
"""Block motion estimation and compensation (SIG-GAP-06, 2026-12-20).

Full search with integer-pel vectors, the textbook block-matching scheme of the
MPEG-1/H.261 family (not a standard bitstream):

* the current frame is split into B×B blocks on the grid of the padded frame
  (ceil(rows/B)·B × ceil(cols/B)·B, raster order);
* for each block every displacement (dy, dx) with |dy|, |dx| ≤ R is tried on the
  reference frame; pixels outside the reference are taken from its nearest edge
  (edge replication, as the codec pads its frames);
* the cost is the sum of absolute differences (SAD) over the block pixels that
  lie inside the current frame; ties go to the smallest |dy| + |dx|, then the
  smallest (dy, dx) in lexicographic order, so the search is deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from .errors import engine_entry

Frame = Sequence[Sequence[float]]


@dataclass(frozen=True)
class MotionField:
    block: int
    search_range: int
    vectors: List[Tuple[int, int]]  # (dy, dx) per block, raster order
    sad: List[float]                 # best SAD per block
    blocks_per_row: int


def _check(frame: Frame, name: str) -> Tuple[int, int]:
    rows = len(frame)
    cols = len(frame[0]) if rows else 0
    if rows == 0 or cols == 0 or any(len(r) != cols for r in frame):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, f"{name} must be a non-empty rectangle")
    return rows, cols


def _ref(reference: Frame, r: int, c: int, rows: int, cols: int) -> float:
    return float(reference[min(max(r, 0), rows - 1)][min(max(c, 0), cols - 1)])


@engine_entry
def estimate_motion(current: Frame, reference: Frame, block: int = 8, search_range: int = 4) -> MotionField:
    """Full-search block matching of ``current`` against ``reference`` (module docstring)."""
    rows, cols = _check(current, "current")
    if _check(reference, "reference") != (rows, cols):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "frames must have the same size")
    if isinstance(block, bool) or not isinstance(block, int) or block < 1:
        raise SignalsError(SignalsStatus.INVALID, "block must be an integer >= 1")
    if isinstance(search_range, bool) or not isinstance(search_range, int) or not 0 <= search_range <= 64:
        raise SignalsError(SignalsStatus.INVALID, "search_range must be an integer in [0, 64]")
    bw = (cols + block - 1) // block
    bh = (rows + block - 1) // block
    cands = sorted(((dy, dx) for dy in range(-search_range, search_range + 1)
                    for dx in range(-search_range, search_range + 1)),
                   key=lambda v: (abs(v[0]) + abs(v[1]), v))
    vectors: List[Tuple[int, int]] = []
    sads: List[float] = []
    for by in range(bh):
        for bx in range(bw):
            pix = [(r, c) for r in range(by * block, min(rows, (by + 1) * block))
                   for c in range(bx * block, min(cols, (bx + 1) * block))]
            best, best_v = None, (0, 0)
            for dy, dx in cands:
                s = 0.0
                for r, c in pix:
                    s += abs(float(current[r][c]) - _ref(reference, r + dy, c + dx, rows, cols))
                    if best is not None and s >= best:
                        break
                if best is None or s < best:
                    best, best_v = s, (dy, dx)
            vectors.append(best_v)
            sads.append(best)
    return MotionField(block, search_range, vectors, sads, bw)


@engine_entry
def compensate(reference: Frame, field: MotionField, rows: int, cols: int) -> List[List[float]]:
    """Prediction of a rows×cols frame: each block copied from ``reference`` displaced
    by its vector (edge replication outside the reference)."""
    r_rows, r_cols = _check(reference, "reference")
    if (r_rows, r_cols) != (rows, cols):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "reference must have the frame size")
    b = field.block
    bh = (rows + b - 1) // b
    if len(field.vectors) != bh * field.blocks_per_row:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "motion field does not match the frame size")
    out = [[0.0] * cols for _ in range(rows)]
    for k, (dy, dx) in enumerate(field.vectors):
        by, bx = divmod(k, field.blocks_per_row)
        for r in range(by * b, min(rows, (by + 1) * b)):
            for c in range(bx * b, min(cols, (bx + 1) * b)):
                out[r][c] = _ref(reference, r + dy, c + dx, rows, cols)
    return out
