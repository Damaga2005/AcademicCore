# SPDX-License-Identifier: MIT
"""Welch's Power Spectral Density (PSD) Estimator (SIGNALS_LAB §14.4, TRS-2).

Implements:
- Segmented and windowed periodogram averaging (Welch method).
- Reduction of estimation variance proportional to 1 / K segments.
- Single-sided PSD S_xx(f) in V^2 / Hz and dB/Hz.
- Verification of Parseval's theorem: integral of S_xx(f) df == time-domain power.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Signal
from academic_core.domain.signals.windows import WindowKind, get_window_samples


@dataclass(frozen=True)
class WelchPSDResult:
    """Estimated Power Spectral Density via Welch's method."""

    freqs_hz: List[float]
    psd_v2_per_hz: List[float]
    psd_db_per_hz: List[float]
    segment_length: int
    num_segments: int
    integrated_power: float
    time_domain_power: float
    power_discrepancy_percent: float
    fm_hz: float


def estimate_psd_welch(
    signal: Signal,
    segment_length: int = 128,
    overlap_fraction: float = 0.5,
    window_kind: WindowKind = WindowKind.HANN,
    n_fft: Optional[int] = None,
) -> WelchPSDResult:
    """Compute Welch averaged periodogram PSD for stationary / noisy signals."""
    vals = list(signal.values)
    N_total = len(vals)
    if N_total < segment_length:
        raise SignalsError(
            SignalsStatus.INVALID,
            f"Signal length ({N_total}) must be >= segment_length ({segment_length})",
        )
    if not (0.0 <= overlap_fraction < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "overlap_fraction must be in [0.0, 1.0)")

    fm = signal.fm if signal.fm is not None else (1.0 / signal.axis.step if signal.axis.step > 0 else 1.0)
    hop = max(1, int(round(segment_length * (1.0 - overlap_fraction))))

    if n_fft is None or n_fft < segment_length:
        n_fft = 1 << (segment_length - 1).bit_length()
        n_fft = max(n_fft, 32)

    # Window generation and normalization factor
    w = get_window_samples(kind=window_kind, L=segment_length, symmetric=True)
    sum_w2 = sum(val * val for val in w)
    if sum_w2 <= 0.0:
        sum_w2 = 1.0

    num_bins = n_fft // 2 + 1
    freqs = [k * fm / float(n_fft) for k in range(num_bins)]

    if backend.has_numpy and not any(isinstance(v, complex) for v in vals):
        import numpy as np  # type: ignore

        k_segments = (N_total - segment_length) // hop + 1
        if k_segments <= 0:
            raise SignalsError(SignalsStatus.INVALID, "No segments could be extracted")
        arr = np.asarray(vals, dtype=float)
        w_arr = np.asarray(w, dtype=float)
        idx = np.arange(k_segments)[:, None] * hop + np.arange(segment_length)[None, :]
        segs = arr[idx] * w_arr
        fft_mat = np.fft.rfft(segs, n=n_fft, axis=1)
        norm_factor = 1.0 / (fm * sum_w2)
        mag2 = (fft_mat.real ** 2 + fft_mat.imag ** 2) * norm_factor
        scale = np.ones(num_bins, dtype=float)
        if n_fft % 2 == 0:
            scale[1:-1] = 2.0
        else:
            scale[1:] = 2.0
        psd_arr = (mag2.mean(axis=0)) * scale
        psd_v2 = psd_arr.tolist()
    else:
        psd_accum = [0.0] * num_bins
        start = 0
        k_segments = 0
        norm_factor = 1.0 / (fm * sum_w2)
        while start + segment_length <= N_total:
            segment = [vals[start + i] * w[i] for i in range(segment_length)]
            padded = segment + [0.0] * (n_fft - segment_length)
            fft_vals = backend.fft(padded, n=n_fft)

            for k in range(num_bins):
                mag2 = (fft_vals[k].real ** 2 + fft_vals[k].imag ** 2) * norm_factor
                if 0 < k < (n_fft / 2.0):
                    mag2 *= 2.0
                psd_accum[k] += mag2

            k_segments += 1
            start += hop

        if k_segments == 0:
            raise SignalsError(SignalsStatus.INVALID, "No segments could be extracted")
        psd_v2 = [v / float(k_segments) for v in psd_accum]

    # Convert to dB/Hz (relative to 1 V^2/Hz)
    psd_db = [10.0 * math.log10(max(1e-18, p)) for p in psd_v2]

    # Numerical integration using trapezoidal rule to verify Parseval's power
    df = fm / float(n_fft)
    integrated_power = 0.5 * (psd_v2[0] + psd_v2[-1]) * df
    for i in range(1, len(psd_v2) - 1):
        integrated_power += psd_v2[i] * df

    # Empirical time domain power
    time_power = sum(abs(v) ** 2 for v in vals) / float(N_total)
    power_disc = (
        abs(integrated_power - time_power) / max(1e-12, time_power) * 100.0
        if time_power > 1e-12
        else 0.0
    )

    return WelchPSDResult(
        freqs_hz=freqs,
        psd_v2_per_hz=psd_v2,
        psd_db_per_hz=psd_db,
        segment_length=segment_length,
        num_segments=k_segments,
        integrated_power=integrated_power,
        time_domain_power=time_power,
        power_discrepancy_percent=power_disc,
        fm_hz=fm,
    )
