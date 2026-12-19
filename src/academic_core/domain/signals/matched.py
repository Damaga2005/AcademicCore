"""Correlation, matched filtering and delay estimation (SS-8, SS-11).

Implements continuous and discrete cross-correlation, autocorrelation,
Wiener-Khinchin energy/power spectral density, matched filter decision,
and radar/propagation delay estimation via DFT.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Signal


@dataclass(frozen=True)
class DelayEstimationResult:
    """Estimated channel delay from cross-correlation."""

    delay_samples: int
    delay_seconds: Optional[float]
    peak_correlation: float
    attenuation_factor: float
    min_dft_N: int
    is_circular_aliased: bool


def cross_correlation(x: Signal, y: Signal) -> Signal:
    """Compute cross-correlation r_xy = x * y^*(-coord).

    Works for discrete (digital) and analog model signals.
    """
    return x.correlate(y)


def auto_correlation(x: Signal) -> Signal:
    """Compute autocorrelation r_x = x * x^*(-coord).

    Peak at origin equals signal energy: r_x(0) = Ex.
    """
    return x.correlate(x)


def estimate_channel_delay(
    transmitted: Signal,
    received: Signal,
    fm: Optional[float] = None,
    dft_N: Optional[int] = None,
) -> DelayEstimationResult:
    """Estimate propagation delay t0 between transmitted x and received y.

    Uses cross-correlation peak: r_yx[m] = y[m] * x[-m].
    Matches the exact methodology taught in exam 2019-05-29 and 2020-12-22:
    - In frequency: G[k] = X^*[k] = X[N - k] (conjugated / circular flipped)
    - Z[k] = Y[k] * G[k]
    - z[n] = IDFT{Z[k]}
    - Peak location n_max / fm = delay in seconds.
    - Minimum DFT size without circular aliasing is N >= Lx + Ly - 1.
    """
    Lx = transmitted.axis.count
    Ly = received.axis.count
    min_N = Lx + Ly - 1
    if dft_N is not None:
        N = dft_N
    else:
        # Standard FFT practice: zero-pad to next power of 2 for O(N log N) speed
        N = 1 << (min_N - 1).bit_length() if min_N > 1 else 1
    is_aliased = N < min_N

    # FFT-based correlation as required by syllabus
    x_pad = list(transmitted.values) + [0.0] * (N - Lx) if N > Lx else list(transmitted.values[:N])
    y_pad = list(received.values) + [0.0] * (N - Ly) if N > Ly else list(received.values[:N])

    X_fft = backend.fft(x_pad, n=N)
    Y_fft = backend.fft(y_pad, n=N)

    # G[k] = X^*[k] (or cyclic reversal of X[k])
    Z_fft = [Y_fft[k] * X_fft[k].conjugate() for k in range(N)]
    z = backend.ifft(Z_fft, n=N)

    # Find peak index
    mags = [abs(v) for v in z]
    peak_val = max(mags) if mags else 0.0
    peak_idx = mags.index(peak_val) if mags else 0

    # Attenuation factor a = r_yx[max] / r_x[0]
    Ex = transmitted.energy()
    attenuation = peak_val / Ex if Ex > 0 else 1.0

    sample_rate = fm or transmitted.fm or received.fm
    delay_sec = (peak_idx / float(sample_rate)) if (sample_rate is not None and sample_rate > 0) else None

    return DelayEstimationResult(
        delay_samples=peak_idx,
        delay_seconds=delay_sec,
        peak_correlation=peak_val,
        attenuation_factor=attenuation,
        min_dft_N=min_N,
        is_circular_aliased=is_aliased,
    )


@dataclass(frozen=True)
class MatchedFilterDecision:
    """Decision output from matched filter receiver."""

    filter_output: Signal
    decision_index: int
    decision_value: float | complex
    energy_symbol: float
    detected_bit: int  # 0 or 1


def matched_filter_detect(
    received: Signal,
    symbol_0: Signal,
    symbol_1: Optional[Signal] = None,
    decision_sample: Optional[int] = None,
) -> MatchedFilterDecision:
    """Matched filter binary detection (SS-8, exam 2023-01-19 and 2023-05-23).

    Impulse response of matched filter for symbol s0:
    h0[n] = s0[L - 1 - n] (causal time-reversed).
    Convolution y0[n] = received[n] * h0[n].
    At decision sample (L - 1), y0[L - 1] = r_s0(0) = E_s0.
    """
    if symbol_0.axis.origin == 0.0:
        # Causal symbol on [0, end]: causal matched filter h[n] = s0*[L - 1 - n]
        h0_sig = symbol_0.reflect().shift(symbol_0.axis.end)
        default_decision = int(symbol_0.axis.end)
    else:
        # Centered or arbitrary origin: h(t) = s0*(-t)
        h0_sig = symbol_0.reflect()
        default_decision = 0

    # Ensure complex conjugation for matched filtering h[n] = s*[L - 1 - n]
    if not symbol_0.is_real:
        conj_values = tuple(v.conjugate() if isinstance(v, complex) else v for v in h0_sig.values)
        h0_sig = Signal(
            kind=h0_sig.kind,
            axis=h0_sig.axis,
            values=conj_values,
            fm=h0_sig.fm,
            unit=h0_sig.unit,
            name=f"{h0_sig.name}_conj",
        )

    y_out = received.convolve(h0_sig)
    dec_coord = float(decision_sample) if decision_sample is not None else float(default_decision)
    val_dec = y_out.value_at(dec_coord)
    E0 = symbol_0.energy()

    # If symbol_1 is antipodal (symbol_1 = -symbol_0): threshold is 0
    # Positive -> bit 0, negative -> bit 1
    real_val = val_dec.real if isinstance(val_dec, complex) else val_dec
    detected = 0 if real_val >= 0 else 1

    return MatchedFilterDecision(
        filter_output=y_out,
        decision_index=int(dec_coord),
        decision_value=val_dec,
        energy_symbol=E0,
        detected_bit=detected,
    )


@dataclass(frozen=True)
class DelayEstimationPlan:
    """Record lengths for a correlation delay estimate (radar/echo statements)."""

    fm_hz: float
    transmitted_samples: int
    received_samples: int
    min_dft_N: int


def delay_estimation_plan(transmitted_duration_s: float, max_delay_s: float, bandwidth_hz: float,
                          fm_hz: Optional[float] = None) -> DelayEstimationPlan:
    """Lengths for estimating a delay by correlation through the DFT.

    fm defaults to the Nyquist rate 2B. The transmitted record holds
    fm * duration samples; the received one must also cover the largest delay,
    fm * (duration + max_delay). The DFT size that makes the circular
    correlation equal to the linear one is Lx + Ly - 1.
    """
    from academic_core.domain.signals.sampling import nyquist_min_rate_hz
    for name, v in (("transmitted_duration_s", transmitted_duration_s), ("max_delay_s", max_delay_s)):
        if not (math.isfinite(float(v)) and float(v) >= 0.0):
            raise SignalsError(SignalsStatus.INVALID, f"{name} must be finite and >= 0")
    fm = nyquist_min_rate_hz([bandwidth_hz]) if fm_hz is None else float(fm_hz)
    if not (math.isfinite(fm) and fm > 0.0):
        raise SignalsError(SignalsStatus.INVALID, "fm must be finite and > 0")
    lx = int(round(fm * float(transmitted_duration_s)))
    ly = int(round(fm * (float(transmitted_duration_s) + float(max_delay_s))))
    if lx <= 0:
        raise SignalsError(SignalsStatus.INVALID, "the transmitted record has no samples")
    return DelayEstimationPlan(fm_hz=fm, transmitted_samples=lx, received_samples=ly, min_dft_N=lx + ly - 1)
