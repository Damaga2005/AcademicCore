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
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


@dataclass(frozen=True)
class DensityHistogram:
    edges: List[float]       # n_bins + 1
    counts: List[int]
    density: List[float]     # counts / (n_in · width)
    n_in: int
    n_out_of_range: int
    n_nonfinite: int


@fail_closed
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


@fail_closed
def gaussian_pdf(x: float, mean: float, variance: float) -> float:
    require_finite("gaussian_pdf", locals())
    if variance <= 0:
        raise SignalsError(SignalsStatus.INVALID, "varianza > 0")
    return math.exp(-((x - mean) ** 2) / (2.0 * variance)) / math.sqrt(2.0 * math.pi * variance)


@dataclass(frozen=True)
class LevelEqualization:
    """Histogram equalization of integer levels 0..L-1 (2026-12-19).

    ``counts``/``p`` are the level histogram n_r and p_r = n_r / N (from
    ``histogram_density`` with unit-width bins centred on the levels);
    ``mapping[k]`` = s_k = round((L-1) · Σ_{j≤k} p_j) (halves round up);
    ``equalized`` is the input with every level replaced by s_k."""

    counts: List[int]
    p: List[float]
    mapping: List[int]
    equalized: List[int]


@engine_entry
def histogram_equalization(values: Sequence[int], n_levels: int) -> LevelEqualization:
    """Discrete histogram equalization (cumulative-distribution transform)."""
    if n_levels < 2:
        raise SignalsError(SignalsStatus.INVALID, "n_levels >= 2")
    vals = [float(v) for v in values]
    if not vals or any(not math.isfinite(v) or v != int(v) or not 0 <= v < n_levels for v in vals):
        raise SignalsError(SignalsStatus.INVALID, "valores enteros en [0, n_levels) requeridos")
    hist = histogram_density(vals, n_levels, -0.5, n_levels - 0.5)
    p = [d * 1.0 for d in hist.density]          # unit-width bins: density = probability
    mapping, acc = [], 0.0
    for pk in p:
        acc += pk
        mapping.append(int(math.floor((n_levels - 1) * acc + 0.5 + 1e-12)))
    return LevelEqualization(counts=list(hist.counts), p=p, mapping=mapping,
                             equalized=[mapping[int(v)] for v in vals])
