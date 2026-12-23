"""Correlation, matched filtering and delay estimation (SS-8, SS-11).

Implements continuous and discrete cross-correlation, autocorrelation,
Wiener-Khinchin energy/power spectral density, matched filter decision,
and radar/propagation delay estimation via DFT.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Sequence

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Signal
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed, require_size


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

    def delay_from_peak_index(self, n: int) -> float:
        """t0 = n / fm: the lag (in samples) of the correlation peak, in seconds."""
        if int(n) != n or n < 0:
            raise SignalsError(SignalsStatus.INVALID, "peak index must be an integer >= 0")
        return int(n) / self.fm_hz


@engine_entry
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


@dataclass(frozen=True)
class DftFlipCorrelation:
    """Result of the statement's 4-step DFT correlation (see :func:`correlate_via_dft_flip`)."""

    N: int
    z: tuple
    peak_index: int
    circular_equals_linear: bool


def _flip_correlation_arrays(xv: list, yv: list, N: int):
    """Steps 1-4 of :func:`correlate_via_dft_flip` on arrays, same bits as the element by element route.

    The complex product is written by parts, as Python computes it (NumPy's complex multiply may round
    differently).  ``None`` when something is not finite: NaN ordering differs between the two routes.
    """
    import numpy as np

    with np.errstate(all="ignore"):
        X = np.fft.fft(xv, n=N)
        Y = np.fft.fft(yv, n=N)
        G = X[-np.arange(N)]  # X[0], X[N-1], ..., X[1]
        Z = np.empty(N, dtype=complex)
        Z.real = Y.real * G.real - Y.imag * G.imag
        Z.imag = Y.real * G.imag + Y.imag * G.real
        z = np.fft.ifft(Z, n=N)
        magnitude = np.hypot(z.real, z.imag)
    if not np.isfinite(magnitude).all():
        return None
    if (np.abs(z.imag) <= 1e-9 * max(1.0, float(magnitude.max()))).all():
        return z.real.tolist(), int(np.argmax(np.abs(z.real)))
    return z.tolist(), int(np.argmax(magnitude))


@fail_closed
def correlate_via_dft_flip(x, y, N: int) -> DftFlipCorrelation:
    """R_yx by the DFT procedure of the radar/echo statements.

    1. X[k], Y[k]: N-point DFTs of x and y (zero padded);
    2. G[0] = X[0], G[k] = X[N - k] (k = 1..N-1): the DFT of x[(-n) mod N],
       i.e. the circularly flipped x (for real x, G = conj X);
    3. Z[k] = Y[k] G[k], z[n] = IDFT{Z}: circular correlation of y and x;
    4. peak position of z.
    The circular result equals the linear R_yx[m] (m >= 0 on n = m) when
    N >= Lx + Ly - 1, which ``circular_equals_linear`` reports.
    """
    require_finite("correlate_via_dft_flip", locals())
    xv = [complex(v) for v in (x.values if isinstance(x, Signal) else x)]
    yv = [complex(v) for v in (y.values if isinstance(y, Signal) else y)]
    if int(N) != N or N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "N must be a positive integer")
    N = int(N)
    if len(xv) > N or len(yv) > N:
        raise SignalsError(SignalsStatus.INVALID, "N must be >= both record lengths")
    if not xv or not yv:
        raise SignalsError(SignalsStatus.INVALID, "empty record")

    found = _flip_correlation_arrays(xv, yv, N) if backend.has_numpy else None
    if found is None:  # no NumPy, or values that overflowed
        X = backend.fft(xv, n=N)
        Y = backend.fft(yv, n=N)
        G = [X[0]] + [X[N - k] for k in range(1, N)]
        Z = [a * b for a, b in zip(Y, G)]
        z = [complex(v) for v in backend.ifft(Z, n=N)]
        tolerance = 1e-9 * max(1.0, max(map(abs, z)))
        if all(abs(v.imag) <= tolerance for v in z):
            z = [v.real for v in z]
        peak = max(range(N), key=lambda n: abs(z[n]))
    else:
        z, peak = found
    return DftFlipCorrelation(N=N, z=tuple(z), peak_index=peak,
                              circular_equals_linear=N >= len(xv) + len(yv) - 1)


@dataclass(frozen=True)
class CorrelationDelayReading:
    """Delay read from where a cross-correlation r_yx starts (see function below)."""

    delay_s: float
    correlation_start_s: float
    effective_end_s: float


def delay_from_correlation_onset(onset_s: float, transmitted: Signal, channel_h: Signal,
                                 decay_fraction: float = 0.01) -> CorrelationDelayReading:
    """Channel y = (x * h)(t - T): r_yx = r_x * h(t - T) starts at T + start(r_x) + start(h).

    Given the instant where the plotted r_yx starts (``onset_s``), the transmitted
    pulse x and the channel response h (both as sampled records), returns
    T = onset - start(r_x) - start(h), and the effective end of r_yx,
    T + end(r_x) + t_eff(h), with t_eff the first instant where |h| falls to
    ``decay_fraction`` of its peak (effective duration). The supports are read
    on the records, so the result is quantized to their axis steps.
    """
    o = float(onset_s)
    if not math.isfinite(o):
        raise SignalsError(SignalsStatus.INVALID, "onset_s must be finite")
    rx = transmitted.correlate(transmitted)
    rx_start, rx_end = rx.support(tol=1e-9 * max(abs(v) for v in rx.values))
    h_start, _ = channel_h.support()
    t_eff = channel_h.first_time_below(decay_fraction)
    T = o - rx_start - h_start
    return CorrelationDelayReading(delay_s=T, correlation_start_s=o, effective_end_s=T + rx_end + t_eff)


def cross_correlation_at_lags(x: Signal, y: Signal, lags_samples) -> list:
    """r_xy[l] = sum_n x[n+l] y*[n] read at the requested integer lags.

    Lags outside the support of the correlation read 0. Added 2026-12-19
    (SIG-GAP-03: the radar tab summed the correlation by hand).
    """
    require_finite("cross_correlation_at_lags", locals())
    r = cross_correlation(x, y)
    step = r.axis.step
    if not step:
        raise SignalsError(SignalsStatus.INVALID, "the correlation axis needs a non-zero step")
    out = []
    for lag in lags_samples:
        if int(lag) != lag:
            raise SignalsError(SignalsStatus.INVALID, "lags must be integers")
        k = int(round((int(lag) * step - r.axis.origin) / step))
        out.append(r.values[k] if 0 <= k < len(r.values) else 0.0)
    return out


@dataclass(frozen=True)
class EchoReading:
    delay_s: float
    a_abs: float


@engine_entry
def echo_from_autocorrelation(peak_at_zero: float, pulse_energy: float, side_lag_s: float) -> EchoReading:
    """x(t) = s(t) + a s(t - tau), tau longer than s (no overlap): r_x(0) = E_s (1 + a^2)
    and the side peaks sit at +-tau. The sign of a is not determined by r_x(0)."""
    require_finite("echo_from_autocorrelation", locals())
    if pulse_energy <= 0 or side_lag_s == 0:
        raise SignalsError(SignalsStatus.INVALID, "need a positive pulse energy and a non-zero side lag")
    excess = peak_at_zero / pulse_energy - 1.0  # = a^2
    if excess < -1e-12:
        raise SignalsError(SignalsStatus.INVALID, "r(0) below the pulse energy: not an echo of it")
    return EchoReading(abs(float(side_lag_s)), math.sqrt(max(excess, 0.0)))


@engine_entry
def periodic_autocorrelation(one_period: Sequence[float]) -> List[float]:
    """r[m] = (1/N) sum_n x[n] x[(n - m) mod N] of one period of a real signal."""
    x = [float(v) for v in one_period]
    if not x or not all(math.isfinite(v) for v in x):
        raise SignalsError(SignalsStatus.INVALID, "need one finite, non-empty period")
    N = len(x)
    require_size("periodic_autocorrelation", N * N)
    return [sum(x[n] * x[(n - m) % N] for n in range(N)) / N for m in range(N)]
