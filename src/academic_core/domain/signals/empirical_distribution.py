# SPDX-License-Identifier: MIT
"""Empirical distribution of samples: density histogram (SIG-GAP-01, §19.2).

The histogram is normalised as a density (area 1 over the counted samples),
so it can be overlaid on a theoretical pdf. Samples outside [lo, hi) and
non-finite samples are counted separately, never silently dropped.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence

from academic_core.domain.signals.errors import SignalsError, SignalsStatus


@dataclass(frozen=True)
class DensityHistogram:
    edges: List[float]       # n_bins + 1
    counts: List[int]
    density: List[float]     # counts / (n_in · width)
    n_in: int
    n_out_of_range: int
    n_nonfinite: int


def histogram_density(values: Sequence[float], n_bins: int, lo: float, hi: float) -> DensityHistogram:
    """Equal-width density histogram on [lo, hi] (last bin closed)."""
    if n_bins < 1 or not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
        raise SignalsError(SignalsStatus.INVALID, "n_bins >= 1 y lo < hi finitos")
    width = (hi - lo) / n_bins
    counts = [0] * n_bins
    n_out = n_nf = 0
    for v in values:
        v = float(v)
        if not math.isfinite(v):
            n_nf += 1
            continue
        if v < lo or v > hi:
            n_out += 1
            continue
        k = min(n_bins - 1, int((v - lo) / width))
        counts[k] += 1
    n_in = sum(counts)
    dens = [c / (n_in * width) if n_in else 0.0 for c in counts]
    return DensityHistogram(edges=[lo + k * width for k in range(n_bins + 1)], counts=counts, density=dens,
                            n_in=n_in, n_out_of_range=n_out, n_nonfinite=n_nf)


def gaussian_pdf(x: float, mean: float, variance: float) -> float:
    if variance <= 0:
        raise SignalsError(SignalsStatus.INVALID, "varianza > 0")
    return math.exp(-((x - mean) ** 2) / (2.0 * variance)) / math.sqrt(2.0 * math.pi * variance)
