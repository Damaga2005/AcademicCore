# SPDX-License-Identifier: MIT
"""Uniform Quantization and A/D Conversion Noise Analysis (SIGNALS_LAB §16, SS-18).

Implements:
- Mid-tread and mid-rise uniform quantizers with B bits and full-scale range [-Vmax, +Vmax].
- Quantization step size Delta = 2*Vmax / 2^B.
- Theoretical noise power sigma_e^2 = Delta^2 / 12.
- Signal-to-Quantization-Noise Ratio (SQNR) theoretical: 6.02*B + 1.76 dB.
- Measured SQNR and Effective Number of Bits (ENOB).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Signal
from .errors import engine_entry


@dataclass(frozen=True)
class QuantizationResult:
    """Detailed metrics from uniform A/D quantization."""

    quantized_signal: Signal
    error_signal: Signal
    num_bits: int
    num_levels: int
    step_size_delta: float
    v_min: float
    v_max: float
    signal_power_watts: float
    noise_power_watts: float
    theoretical_noise_power: float
    measured_sqnr_db: float
    theoretical_sqnr_db: float
    enob: float
    is_clipped: bool
    clipped_samples_count: int


@dataclass(frozen=True)
class UniformQuantizerParameters:
    """Design figures of a uniform B-bit quantizer over [v_min, v_max]."""

    num_bits: int
    num_levels: int
    step_size_delta: float
    theoretical_noise_power: float  # Delta^2 / 12
    theoretical_sqnr_db: float  # 6.02 B + 1.76 (full-scale sine)


def uniform_quantizer_parameters(num_bits: int, v_min: float = -1.0, v_max: float = 1.0) -> UniformQuantizerParameters:
    """Delta = (v_max - v_min)/2^B, sigma_e^2 = Delta^2/12, SQNR = 6.02 B + 1.76 dB.

    Added 2026-12-19 (SIG-GAP-03: the quantization tab computed these by
    hand); ``uniform_quantize`` uses the same figures.
    """
    if int(num_bits) != num_bits or num_bits < 1 or num_bits > 32:
        raise SignalsError(SignalsStatus.INVALID, "num_bits must be between 1 and 32")
    if not (math.isfinite(v_min) and math.isfinite(v_max)) or v_max <= v_min:
        raise SignalsError(SignalsStatus.INVALID, "v_max must be strictly greater than v_min")
    levels = 1 << int(num_bits)
    delta = (v_max - v_min) / float(levels)
    return UniformQuantizerParameters(int(num_bits), levels, delta, delta * delta / 12.0, 6.02 * float(num_bits) + 1.76)


def uniform_quantize(
    signal: Signal,
    num_bits: int,
    v_min: float = -1.0,
    v_max: float = 1.0,
    mid_tread: bool = True,
) -> QuantizationResult:
    """Apply uniform B-bit quantization to signal within [v_min, v_max]."""
    if num_bits < 1 or num_bits > 32:
        raise SignalsError(SignalsStatus.INVALID, "num_bits must be between 1 and 32")
    if v_max <= v_min:
        raise SignalsError(SignalsStatus.INVALID, "v_max must be strictly greater than v_min")

    params = uniform_quantizer_parameters(num_bits, v_min, v_max)
    num_levels = params.num_levels  # 2^B
    delta = params.step_size_delta

    if not signal.is_real:
        raise SignalsError(SignalsStatus.NOT_REAL, "Uniform quantization requires real-valued signals")

    vals = signal.values
    n_pts = len(vals)
    if n_pts == 0:
        raise SignalsError(SignalsStatus.EMPTY, "Signal cannot be empty")

    quantized_vals: List[float] = []
    error_vals: List[float] = []
    clipped_count = 0

    for x in vals:
        is_clipped = False
        if x < v_min:
            x_clamped = v_min
            is_clipped = True
        elif x > v_max:
            x_clamped = v_max
            is_clipped = True
        else:
            x_clamped = x

        if is_clipped:
            clipped_count += 1

        # Quantize to level index k in [0, num_levels - 1]
        if mid_tread:
            # Symmetrical around 0: zero is an exact representation level
            k = int(round((x_clamped - v_min) / delta))
            k = max(0, min(num_levels - 1, k))
            xq = v_min + k * delta
        else:
            # Mid-rise: zero falls on decision boundary
            k = int(math.floor((x_clamped - v_min) / delta))
            k = max(0, min(num_levels - 1, k))
            xq = v_min + (k + 0.5) * delta

        err = xq - x
        quantized_vals.append(xq)
        error_vals.append(err)

    # Statistical power metrics
    p_signal = sum(v * v for v in vals) / float(n_pts)
    p_noise = sum(e * e for e in error_vals) / float(n_pts)
    theo_noise = params.theoretical_noise_power

    # Measured SQNR in dB
    if p_noise > 1e-15:
        sqnr_meas = 10.0 * math.log10(max(p_signal, 1e-15) / p_noise)
    else:
        sqnr_meas = 120.0  # lossless / exact

    # Theoretical full-scale sinusoidal SQNR: 6.02 * B + 1.76 dB
    sqnr_theo = params.theoretical_sqnr_db
    enob = (sqnr_meas - 1.76) / 6.02

    q_sig = Signal(
        kind=signal.kind,
        axis=signal.axis,
        values=tuple(quantized_vals),
        fm=signal.fm,
        unit=signal.unit,
        name=f"{signal.name}_q{num_bits}b",
    )
    e_sig = Signal(
        kind=signal.kind,
        axis=signal.axis,
        values=tuple(error_vals),
        fm=signal.fm,
        unit=signal.unit,
        name=f"{signal.name}_q_err",
    )

    return QuantizationResult(
        quantized_signal=q_sig,
        error_signal=e_sig,
        num_bits=num_bits,
        num_levels=num_levels,
        step_size_delta=delta,
        v_min=v_min,
        v_max=v_max,
        signal_power_watts=p_signal,
        noise_power_watts=p_noise,
        theoretical_noise_power=theo_noise,
        measured_sqnr_db=sqnr_meas,
        theoretical_sqnr_db=sqnr_theo,
        enob=enob,
        is_clipped=clipped_count > 0,
        clipped_samples_count=clipped_count,
    )


# moved from ui/quantization_plots.py on 2026-12-19 (SIG-GAP-03)
@engine_entry
def uniform_quantizer_staircase(num_bits: int, v_max: float = 1.0, mid_tread: bool = True):
    """Exact staircase of the engine's uniform quantizer on [−v_max, v_max].

    Returns ``(delta, steps)`` with ``steps = [(x_lo, x_hi, level), ...]``:
    the decision interval and output level of every code, obtained by
    asking :func:`uniform_quantize` for the level
    at the centre of each interval (the renderer contains no quantizer
    logic). Decision thresholds are the midpoints between consecutive
    engine levels; the first/last interval extend to ∓∞ (overload), here
    returned as ∓inf.
    """
    if not 1 <= num_bits <= 16:
        raise SignalsError(SignalsStatus.INVALID, f"staircase: num_bits must be in 1..16, got {num_bits!r}")
    from academic_core.domain.signals.model import Axis, SignalKind

    n_levels = 1 << int(num_bits)
    delta = 2.0 * v_max / n_levels
    offset = 0.0 if mid_tread else 0.5
    probes = [-v_max + (k + offset) * delta for k in range(n_levels)]
    sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=n_levels),
                 values=tuple(probes), name="probe")
    res = uniform_quantize(sig, num_bits, v_min=-v_max, v_max=v_max, mid_tread=mid_tread)
    levels = sorted(set(res.quantized_signal.values))
    steps = []
    for j, lv in enumerate(levels):
        lo = float("-inf") if j == 0 else 0.5 * (levels[j - 1] + lv)
        hi = float("inf") if j == len(levels) - 1 else 0.5 * (lv + levels[j + 1])
        steps.append((lo, hi, lv))
    return delta, steps
