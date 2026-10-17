# SPDX-License-Identifier: MIT
"""Multirate Digital Signal Processing (SIGNALS_LAB §15, Anexo D).

Implements:
- Decimation / Downsampling (M): temporal subsampling with anti-aliasing lowpass filter (Fc = 0.5/M).
- Expansion / Upsampling (L): zero-insertion with anti-imaging interpolation filter (Fc = 0.5/L, gain L).
- Rational Sample Rate Conversion (L/M): cascade interpolation and decimation with unified filter.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Sequence

from academic_core.domain.engineering.signals.conv import linear_conv_bounds
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.windows import WindowKind, get_window_samples


@dataclass(frozen=True)
class MultirateReport:
    """Parameters and properties of sample rate conversion."""

    original_rate_hz: Optional[float]
    new_rate_hz: Optional[float]
    rate_factor: float  # L / M
    up_factor_L: int
    down_factor_M: int
    anti_alias_applied: bool
    filter_cutoff_F: float
    filter_order_M: int
    input_length: int
    output_length: int


def _sinc(x: float) -> float:
    """Normalized scalar sinc: sinc(x) = sin(pi*x)/(pi*x), sinc(0) = 1.0."""
    if abs(x) < 1e-12:
        return 1.0
    px = math.pi * x
    return math.sin(px) / px


def _design_multirate_filter(cutoff_F: float, gain: float, length_L: int) -> List[float]:
    """Design linear-phase lowpass FIR filter with sinc kernel and Hamming window."""
    if length_L % 2 == 0:
        length_L += 1  # enforce odd length for integer group delay
    M_half = (length_L - 1) // 2
    w_ham = get_window_samples(kind=WindowKind.HAMMING, L=length_L, symmetric=True)

    h = [0.0] * length_L
    for n in range(length_L):
        delay_n = n - M_half
        # h_ideal[n] = 2 * Fc * sinc(2 * Fc * (n - M_half))
        sinc_val = _sinc(2.0 * cutoff_F * delay_n)
        h[n] = gain * (2.0 * cutoff_F) * sinc_val * w_ham[n]

    # Normalize DC gain to exact `gain`
    sum_h = sum(h)
    if abs(sum_h) > 1e-12:
        scale = gain / sum_h
        h = [v * scale for v in h]
    return h


def downsample(
    signal: Signal,
    factor_M: int,
    anti_alias: bool = True,
) -> Signal:
    """Downsample discrete signal by integer factor M (y[m] = x[m * M]).

    If anti_alias is True, filters signal with lowpass FIR (cutoff 0.5/M) prior to subsampling.
    """
    if factor_M <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Downsampling factor M must be >= 1")
    if factor_M == 1:
        return signal

    vals = list(signal.values)
    n_in = len(vals)

    if anti_alias:
        # Cutoff F_c = 0.5 / M
        cutoff_F = 0.5 / factor_M
        filt_len = max(9, 4 * factor_M + 1)
        h_aa = _design_multirate_filter(cutoff_F=cutoff_F, gain=1.0, length_L=filt_len)
        delay = (len(h_aa) - 1) // 2

        # Convolve
        from academic_core.domain.engineering.signals.backend import backend
        y_conv = backend.convolve(vals, h_aa)
        # Crop delay compensation
        vals_filtered = y_conv[delay : delay + n_in]
    else:
        vals_filtered = vals

    # Subsample every M-th sample aligning with temporal origin n = 0
    step_orig = signal.axis.step if signal.axis.step > 0 else 1.0
    n_start = int(round(signal.axis.origin / step_orig)) if signal.axis.unit == "s" else int(round(signal.axis.origin))
    first_idx = (-n_start) % factor_M
    subsampled = [vals_filtered[i] for i in range(first_idx, len(vals_filtered), factor_M)]

    new_fm = (signal.fm / factor_M) if signal.fm is not None else None
    new_step = signal.axis.step * factor_M
    m_0 = (n_start + first_idx) // factor_M
    new_origin = float(m_0) if signal.axis.unit != "s" else float(m_0 * new_step)

    return Signal(
        kind=signal.kind,
        axis=Axis(origin=new_origin, step=new_step, count=len(subsampled), unit=signal.axis.unit),
        values=tuple(subsampled),
        fm=new_fm,
        unit=signal.unit,
        name=f"{signal.name}_down_{factor_M}",
    )


def upsample(
    signal: Signal,
    factor_L: int,
    anti_image: bool = True,
) -> Signal:
    """Upsample discrete signal by integer factor L (zero insertion + interpolation).

    If anti_image is True, filters zero-inserted signal with lowpass FIR (cutoff 0.5/L, gain L).
    """
    if factor_L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Upsampling factor L must be >= 1")
    if factor_L == 1:
        return signal

    vals = list(signal.values)
    # 1. Zero insertion: insert L-1 zeros between samples
    zero_inserted: List[float] = []
    for v in vals:
        zero_inserted.append(v)
        zero_inserted.extend([0.0] * (factor_L - 1))

    if anti_image:
        cutoff_F = 0.5 / factor_L
        filt_len = max(9, 4 * factor_L + 1)
        h_ai = _design_multirate_filter(cutoff_F=cutoff_F, gain=float(factor_L), length_L=filt_len)
        delay = (len(h_ai) - 1) // 2

        from academic_core.domain.engineering.signals.backend import backend
        y_conv = backend.convolve(zero_inserted, h_ai)
        interpolated = y_conv[delay : delay + len(zero_inserted)]
    else:
        interpolated = zero_inserted

    new_fm = (signal.fm * factor_L) if signal.fm is not None else None
    new_step = signal.axis.step / factor_L
    new_origin = signal.axis.origin * factor_L if signal.axis.unit != "s" else signal.axis.origin

    return Signal(
        kind=signal.kind,
        axis=Axis(origin=new_origin, step=new_step, count=len(interpolated), unit=signal.axis.unit),
        values=tuple(interpolated),
        fm=new_fm,
        unit=signal.unit,
        name=f"{signal.name}_up_{factor_L}",
    )


def resample_rational(
    signal: Signal,
    up_factor_L: int,
    down_factor_M: int,
) -> Signal:
    """Change sampling rate by rational fraction L / M using unified interpolation and decimation."""
    if up_factor_L <= 0 or down_factor_M <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Rate conversion factors L and M must be >= 1")
    if up_factor_L == down_factor_M:
        return signal

    # Simplify common divisor
    gcd = math.gcd(up_factor_L, down_factor_M)
    L = up_factor_L // gcd
    M = down_factor_M // gcd

    # 1. Upsample with zero insertion
    vals = list(signal.values)
    zero_inserted: List[float] = []
    for v in vals:
        zero_inserted.append(v)
        zero_inserted.extend([0.0] * (L - 1))

    # 2. Unified filter: cutoff is min(pi/L, pi/M) -> min(0.5/L, 0.5/M), gain is L
    cutoff_F = min(0.5 / L, 0.5 / M)
    filt_len = max(11, 4 * max(L, M) + 1)
    h_unified = _design_multirate_filter(cutoff_F=cutoff_F, gain=float(L), length_L=filt_len)
    delay = (len(h_unified) - 1) // 2

    from academic_core.domain.engineering.signals.backend import backend
    filtered = backend.convolve(zero_inserted, h_unified)
    filtered_aligned = filtered[delay : delay + len(zero_inserted)]

    # 3. Downsample by M with origin alignment
    step_orig = signal.axis.step if signal.axis.step > 0 else 1.0
    n_start = int(round(signal.axis.origin / step_orig)) if signal.axis.unit == "s" else int(round(signal.axis.origin))
    m_0 = n_start * L
    first_idx = (-m_0) % M
    resampled = [filtered_aligned[i] for i in range(first_idx, len(filtered_aligned), M)]

    new_fm = (signal.fm * L / M) if signal.fm is not None else None
    new_step = signal.axis.step * M / L
    m_start = (m_0 + first_idx) // M
    new_origin = float(m_start) if signal.axis.unit != "s" else float(m_start * new_step)

    return Signal(
        kind=signal.kind,
        axis=Axis(origin=new_origin, step=new_step, count=len(resampled), unit=signal.axis.unit),
        values=tuple(resampled),
        fm=new_fm,
        unit=signal.unit,
        name=f"{signal.name}_resample_{L}_{M}",
    )
