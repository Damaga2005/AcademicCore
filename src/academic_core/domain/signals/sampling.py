"""Sampling, aliasing, and D/A reconstruction models (SS-9, Topic 8).

Implements:
- Nyquist criterion evaluation (clean vs aliased)
- Folding of spectral components into [-fm/2, fm/2]
- Ideal Whittaker-Shannon sinc reconstruction
- Real D/A models: Zero-Order Hold (ZOH) and Linear (triangular) with compensator filters
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from typing import List, Optional, Tuple, Sequence

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.conv import apparent_frequency, sinc
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.errors import require_member
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry


class ReconstructorKind(str, Enum):
    """Supported D/A reconstruction methods."""

    IDEAL_SINC = "IDEAL_SINC"
    ZERO_ORDER_HOLD = "ZERO_ORDER_HOLD"
    LINEAR_TRIANGULAR = "LINEAR_TRIANGULAR"


@dataclass(frozen=True)
class SamplingVerdict:
    """Verdict on sampling a signal with maximum bandwidth Bx at rate fm."""

    is_clean: bool
    nyquist_rate_hz: float  # 2 * Bx
    actual_rate_hz: float   # fm
    apparent_bandwidth_hz: float
    has_aliasing: bool
    aliased_tones: List[Tuple[float, float]]  # (original_hz, apparent_hz)
    #: Tones exactly at f_m/2 (relative tolerance 1e-12). The verdict keeps the course
    #: convention f_m >= 2 f_max (no aliasing, ``is_clean`` True), but this is critical
    #: sampling: x[n] = A cos(pi n + phi) = A cos(phi) (-1)^n, so a sine (phi = -pi/2)
    #: vanishes and the amplitude cannot be recovered without knowing the phase.
    #: Added 2026-12-20 (SIG-GAP-04 residual: the boundary was documented, not flagged).
    critical_tones: Tuple[float, ...] = ()

    @property
    def is_critical(self) -> bool:
        """True when some tone sits exactly at f_m/2 (see ``critical_tones``)."""
        return len(self.critical_tones) > 0

    @property
    def critical_warning(self) -> Optional[str]:
        if not self.critical_tones:
            return None
        return ("muestreo crítico: tono en f_m/2 exacto; x[n] = A·cos(φ)·(−1)^n, un seno se anula "
                "y la amplitud depende de la fase (use f_m > 2·f)")

    @property
    def nyquist_frequency_hz(self) -> float:
        """fm/2: cut-off of the ideal sinc interpolator (2026-12-19, SIG-GAP-03:
        the sampling tab computed it)."""
        return self.actual_rate_hz / 2.0

    @property
    def zoh_delay_s(self) -> float:
        """Ts/2 = 1/(2 fm): group delay of the zero-order hold (2026-12-19,
        SIG-GAP-03: the sampling tab computed it)."""
        return 0.5 / self.actual_rate_hz


def nyquist_max_period_s(frequencies: Sequence[float], unit: str = "Hz") -> float:
    """Largest sampling period without aliasing, Ts < 1 / (2 f_max) (strict bound).

    ``frequencies`` are the tone frequencies of the statement, in Hz or, with
    ``unit="rad/s"``, as the angular frequencies written in the cosines.
    """
    if unit not in ("Hz", "rad/s"):
        raise SignalsError(SignalsStatus.INVALID, "unit must be 'Hz' or 'rad/s'")
    fs = [abs(float(f)) for f in frequencies]
    if not fs or not all(math.isfinite(f) for f in fs):
        raise SignalsError(SignalsStatus.INVALID, "need finite frequencies")
    f_max = max(fs) / (2.0 * math.pi) if unit == "rad/s" else max(fs)
    if f_max <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "a constant signal has no Nyquist bound")
    return 1.0 / (2.0 * f_max)


@engine_entry
def nyquist_min_rate_hz(frequencies: Sequence[float], unit: str = "Hz") -> float:
    """Minimum sampling rate 2 f_max (the bound the statements take as "fm >= 2 f_max")."""
    return 1.0 / nyquist_max_period_s(frequencies, unit)


def evaluate_sampling_nyquist(
    signal_frequencies: List[float], fm_hz: float
) -> SamplingVerdict:
    """Evaluate Nyquist criterion for a collection of tone frequencies."""
    require_finite("evaluate_sampling_nyquist", locals())
    if fm_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Sampling frequency fm must be > 0")

    nyquist_freq = fm_hz / 2.0
    aliased: List[Tuple[float, float]] = []
    critical: List[float] = []

    for f in signal_frequencies:
        f_abs = abs(f)
        if f_abs > 0 and abs(f_abs - nyquist_freq) <= 1e-12 * nyquist_freq:
            critical.append(f_abs)
            continue
        if f_abs > nyquist_freq:
            f_app = apparent_frequency(f_abs, fm_hz)
            aliased.append((f_abs, f_app))

    max_orig = max([abs(f) for f in signal_frequencies]) if signal_frequencies else 0.0
    nyquist_rate = 2.0 * max_orig
    has_aliasing = len(aliased) > 0
    apparent_bw = max([apparent_frequency(abs(f), fm_hz) for f in signal_frequencies]) if signal_frequencies else 0.0

    return SamplingVerdict(
        is_clean=not has_aliasing,
        nyquist_rate_hz=nyquist_rate,
        actual_rate_hz=fm_hz,
        apparent_bandwidth_hz=apparent_bw,
        has_aliasing=has_aliasing,
        aliased_tones=aliased,
        critical_tones=tuple(critical),
    )


@dataclass(frozen=True)
class SpectralReplicas:
    """Replicas of a band [-f_max, f_max] sampled at fs, seen in [-span, span].

    ``bands`` holds (k, k·fs, k·fs - f_max, k·fs + f_max) for every k whose
    band overlaps the open interval (-span, span) by a positive length.
    ``alias_overlap`` is the band [fs - f_max, f_max] where the baseband and
    the first replica overlap (None without aliasing).
    """

    fs_hz: float
    f_max_hz: float
    nyquist_rate_hz: float
    has_aliasing: bool
    alias_overlap: Optional[Tuple[float, float]]
    bands: Tuple[Tuple[int, float, float, float], ...]


@engine_entry
def sampled_spectrum_replicas(fs_hz: float, f_max_hz: float, span_hz: float) -> SpectralReplicas:
    """X_s(f) = (1/Ts) sum_k X(f - k fs): which replicas fall in view, and the
    Nyquist verdict fs < 2 f_max (aliasing). Added 2026-12-20 (SIG-GAP-03:
    the sampling-spectrum widget, its SVG export and its data table each
    computed the replicas, with two different edge rules)."""
    vals = (fs_hz, f_max_hz, span_hz)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in vals):
        raise SignalsError(SignalsStatus.INVALID, "fs, f_max and span must be finite and > 0")
    fs, fm, span = float(fs_hz), float(f_max_hz), float(span_hz)
    k_lo = math.floor((-span - fm) / fs)
    k_hi = math.ceil((span + fm) / fs)
    bands = tuple((k, k * fs, k * fs - fm, k * fs + fm) for k in range(k_lo, k_hi + 1)
                  if k * fs - fm < span and k * fs + fm > -span)
    aliasing = fs < 2.0 * fm
    overlap = (fs - fm, fm) if aliasing else None
    return SpectralReplicas(fs, fm, 2.0 * fm, aliasing, overlap, bands)


@engine_entry
def reconstruct_continuous(
    discrete_signal: Signal,
    reconstructor: ReconstructorKind = ReconstructorKind.IDEAL_SINC,
    dt_fine: float = 0.0001,
    t_start: Optional[float] = None,
    t_end: Optional[float] = None,
) -> Signal:
    """Reconstruct a continuous analog model from discrete samples.

    Supports:
    - IDEAL_SINC: Whittaker-Shannon cardinal series sum_n x[n]*sinc(fm*(t - n*Tm))
    - ZERO_ORDER_HOLD: Staircase reconstruction sum_n x[n]*Pi((t - Tm/2 - n*Tm)/Tm)
    - LINEAR_TRIANGULAR: Linear piecewise interpolation sum_n x[n]*Lambda((t - n*Tm)/Tm)
    """
    require_member(reconstructor, ReconstructorKind, "reconstructor")
    if discrete_signal.fm is None or discrete_signal.fm <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Discrete signal must have fm specified for reconstruction")

    if discrete_signal.axis.count == 0 or len(discrete_signal.values) == 0:
        raise SignalsError(SignalsStatus.EMPTY, "Discrete signal cannot be empty for reconstruction")
    if not discrete_signal.is_real:
        raise SignalsError(SignalsStatus.NOT_REAL, "reconstruct_continuous requires real-valued signals")

    fm = float(discrete_signal.fm)
    Tm = 1.0 / fm
    start_n = discrete_signal.axis.origin
    count_n = discrete_signal.axis.count

    t_min = start_n * Tm if t_start is None else t_start
    t_max = (start_n + count_n - 1) * Tm if t_end is None else t_end
    if t_max < t_min or dt_fine <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Invalid reconstruction time interval")

    count_t = int(round((t_max - t_min) / dt_fine)) + 1
    axis_fine = Axis(origin=t_min, step=dt_fine, count=count_t, unit="s")
    fine_times = axis_fine.points()

    out_vals = [0.0] * count_t

    if reconstructor == ReconstructorKind.IDEAL_SINC and backend.has_numpy:
        import numpy as np  # type: ignore

        t_arr = np.array(fine_times)
        y_arr = np.zeros(count_t, dtype=float)
        for n_idx, x_val in enumerate(discrete_signal.values):
            if abs(x_val) < 1e-15:
                continue
            n = start_n + n_idx
            t_center = n * Tm
            y_arr += float(x_val) * np.sinc(fm * (t_arr - t_center))
        out_vals = y_arr.tolist()
    else:
        for n_idx, x_val in enumerate(discrete_signal.values):
            if abs(x_val) < 1e-15:
                continue
            n = start_n + n_idx
            t_center = n * Tm
            xv = float(x_val)

            if reconstructor == ReconstructorKind.IDEAL_SINC:
                for i, t in enumerate(fine_times):
                    out_vals[i] += xv * sinc(fm * (t - t_center))

            elif reconstructor == ReconstructorKind.ZERO_ORDER_HOLD:
                # Box of width Tm centered at t_center + Tm/2 -> [t_center, t_center + Tm)
                idx_start = max(0, int(math.ceil((t_center - t_min - 1e-12) / dt_fine)))
                idx_end = min(count_t, int(math.ceil((t_center + Tm - t_min - 1e-12) / dt_fine)))
                for i in range(idx_start, idx_end):
                    t = fine_times[i]
                    if 0.0 <= (t - t_center) < Tm:
                        out_vals[i] += xv

            elif reconstructor == ReconstructorKind.LINEAR_TRIANGULAR:
                # Triangle of base 2*Tm centered at t_center -> [t_center - Tm, t_center + Tm]
                idx_start = max(0, int(math.floor((t_center - Tm - t_min) / dt_fine)))
                idx_end = min(count_t, int(math.ceil((t_center + Tm - t_min) / dt_fine)) + 1)
                for i in range(idx_start, idx_end):
                    t = fine_times[i]
                    dist = abs(t - t_center)
                    if dist <= Tm:
                        out_vals[i] += xv * (1.0 - dist / Tm)

    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis_fine,
        values=tuple(out_vals),
        fm=1.0 / dt_fine,
        unit=discrete_signal.unit,
        name=f"reconstructed_{reconstructor.value}_{discrete_signal.name}",
    )


@dataclass(frozen=True)
class FmSweepFrame:
    """One frame of the f_m sweep animation (§19.3)."""

    fm_hz: float
    is_clean: bool
    nyquist_rate_hz: float
    apparent: List[Tuple[float, float]]  # (original_hz, apparent_hz) for every tone

    @property
    def rate_ratio(self) -> float:
        """fm / (2 f_max) (2026-12-19, SIG-GAP-03: the sampling tab computed it)."""
        return self.fm_hz / self.nyquist_rate_hz


@engine_entry
def fm_sweep_frames(
    signal_frequencies: List[float], n_frames: int = 41, lo_ratio: float = 0.6, hi_ratio: float = 3.0,
    resolution_hz: Optional[float] = None, fm_values: Optional[Sequence[float]] = None,
) -> List[FmSweepFrame]:
    """Sweep the sampling rate f_m geometrically from ``lo_ratio`` to
    ``hi_ratio`` × the Nyquist rate 2·f_max, the Nyquist rate itself always
    being one of the frames; each frame carries the verdict and the apparent
    frequency of every tone (``apparent_frequency``). ``resolution_hz`` rounds
    every f_m to that step (e.g. what a spin box can hold), so a UI that shows
    the frame and re-runs the analysis with the same f_m sees the same values.
    ``fm_values`` replaces the geometric grid by explicit rates (same frame
    builder), e.g. the rate stated in an exercise (rule 11, 2026-12-19)."""
    freqs = [abs(float(f)) for f in signal_frequencies if f is not None]
    if not freqs or max(freqs) <= 0 or any(not math.isfinite(f) for f in freqs):
        raise SignalsError(SignalsStatus.INVALID, "Se necesita al menos un tono finito > 0")
    if n_frames < 2 or not (0 < lo_ratio < 1.0 < hi_ratio) or not math.isfinite(hi_ratio):
        raise SignalsError(SignalsStatus.INVALID, "Barrido inválido: n ≥ 2 y 0 < lo < 1 < hi")
    nyq = 2.0 * max(freqs)
    if fm_values is not None:
        if not fm_values or any(not (math.isfinite(float(v)) and float(v) > 0) for v in fm_values):
            raise SignalsError(SignalsStatus.INVALID, "fm_values: lista no vacía de frecuencias finitas > 0")
        ratios = [float(v) / nyq for v in fm_values]
    else:
        ratios = [lo_ratio * (hi_ratio / lo_ratio) ** (k / (n_frames - 1)) for k in range(n_frames)]
        k1 = min(range(n_frames), key=lambda k: abs(math.log(ratios[k])))
        ratios[k1] = 1.0  # the boundary case is shown exactly
    frames = []
    if resolution_hz is not None and not (resolution_hz > 0 and math.isfinite(resolution_hz)):
        raise SignalsError(SignalsStatus.INVALID, "resolution_hz debe ser > 0")
    for r in ratios:
        fm = nyq * r
        if resolution_hz:
            fm = max(resolution_hz, round(fm / resolution_hz) * resolution_hz)
        v = evaluate_sampling_nyquist(freqs, fm)
        frames.append(FmSweepFrame(fm_hz=fm, is_clean=v.is_clean, nyquist_rate_hz=nyq,
                                   apparent=[(f, apparent_frequency(f, fm)) for f in freqs]))
    return frames


def max_input_bandwidth_after_product_hz(fm_hz: float, modulator_max_hz: float) -> float:
    """Largest input bandwidth B so that y = m(t) x(t) is sampled without aliasing.

    The product widens the spectrum by the modulator's highest frequency:
    B_y = B + f_mod, and Nyquist needs B_y <= fm/2, so B <= fm/2 - f_mod.
    """
    fm = float(fm_hz)
    fmod = float(modulator_max_hz)
    if not (math.isfinite(fm) and math.isfinite(fmod)) or fm <= 0.0 or fmod < 0.0:
        raise SignalsError(SignalsStatus.INVALID, "fm must be > 0 and modulator_max_hz >= 0")
    b = fm / 2.0 - fmod
    if b <= 0.0:
        raise SignalsError(SignalsStatus.NOT_FOUND, "the modulator alone already exceeds fm/2")
    return b


@dataclass(frozen=True)
class SampledRectTrain:
    """Samples of a periodic train of rectangular pulses: x[n] = 1 for n mod
    ``period_samples`` in ``ones``, 0 otherwise (one period, n = 0..N-1)."""

    period_samples: int
    ones: Tuple[int, ...]

    def as_pulse(self) -> Tuple[int, int]:
        """(n0, L) if the ones of a period form one block n0..n0+L-1 (a p_L
        shifted by n0); raises otherwise."""
        if not self.ones:
            raise SignalsError(SignalsStatus.EMPTY, "no non-zero sample in a period")
        n0, L = self.ones[0], len(self.ones)
        if self.ones != tuple(range(n0, n0 + L)):
            raise SignalsError(SignalsStatus.NOT_FOUND, "the samples of a period are not one block")
        return n0, L


@engine_entry
def sample_rect_train(start, width, period, step, closed: bool = True) -> SampledRectTrain:
    """Sample the T0-periodic train of ``Pi((t - start - width/2)/width)`` at t = n*step.

    All arguments are exact rationals in the statement's time unit (they may be
    given in units of T, e.g. width=1, period=4, step=1/4).  ``closed=True``
    follows the definition Pi(t/T) = 1 for |t| <= T/2, so a sample that falls
    exactly on an edge counts as 1 (``closed=False``: open edges, value 0).
    ``period/step`` must be an integer number of samples.
    """
    s, w, P, h = (Fraction(str(v)) if not isinstance(v, Fraction) else v for v in (start, width, period, step))
    if w <= 0 or P <= 0 or h <= 0 or w > P:
        raise SignalsError(SignalsStatus.INVALID, "need 0 < width <= period and step > 0")
    N = P / h
    if N.denominator != 1:
        raise SignalsError(SignalsStatus.INVALID, "period is not an integer number of samples")
    ones = []
    for n in range(int(N)):
        d = (n * h - s) % P  # position inside the period relative to the pulse start
        inside = (0 <= d <= w) if closed else (0 < d < w)
        if inside:
            ones.append(n)
    return SampledRectTrain(int(N), tuple(ones))


@dataclass(frozen=True)
class FrequencyCodeCapacity:
    """Capacity of a code that assigns f_i = i * step (i = first_index, ...)."""

    max_index: int
    levels: int  # indices first_index..max_index
    codes: int  # levels * codes_per_index


def frequency_code_capacity(fm_hz, step_hz, codes_per_index: int = 1, first_index: int = 0) -> FrequencyCodeCapacity:
    """How many codes f_i = i * step_hz survive sampling at fm without aliasing.

    Same Nyquist convention as ``evaluate_sampling_nyquist``: a tone is clean
    while f <= fm/2 (fm >= 2 f). Each frequency index carries
    ``codes_per_index`` codes (e.g. 2 doors per floor distinguished by
    amplitude). Exact rational arithmetic on the given decimal values.
    Added 2026-12-19 (ES-70 Ej1.1).
    """
    fm = fm_hz if isinstance(fm_hz, Fraction) else Fraction(str(fm_hz))
    step = step_hz if isinstance(step_hz, Fraction) else Fraction(str(step_hz))
    if fm <= 0 or step <= 0:
        raise SignalsError(SignalsStatus.INVALID, "fm and step must be positive")
    if int(codes_per_index) != codes_per_index or codes_per_index < 1:
        raise SignalsError(SignalsStatus.INVALID, "codes_per_index must be an integer >= 1")
    if int(first_index) != first_index or first_index < 0:
        raise SignalsError(SignalsStatus.INVALID, "first_index must be an integer >= 0")
    max_index = (fm / 2) // step  # floor: largest i with i*step <= fm/2
    if max_index < first_index:
        raise SignalsError(SignalsStatus.EMPTY, "no code frequency lies below fm/2")
    levels = int(max_index) - int(first_index) + 1
    return FrequencyCodeCapacity(int(max_index), levels, levels * int(codes_per_index))


@dataclass(frozen=True)
class PeriodicSamplerDesign:
    """Sampling x(t) (bandwidth B) by a pulse train of period ``period_in_units * T``."""

    max_unit_time_s: float  # largest T with f_o >= 2B
    f_o_hz: Optional[float]  # pulse repetition rate, when T is given
    passband_edge_hz: float  # reconstruction filter: f_p = B
    stopband_edge_hz: Optional[float]  # f_a = f_o - B, when T is given


@engine_entry
def periodic_sampler_design(
    bandwidth_hz: float, period_in_units: float, unit_time_s: Optional[float] = None
) -> PeriodicSamplerDesign:
    """Sampling condition and reconstruction-filter edges for a periodic pulse sampler."""
    require_finite("periodic_sampler_design", locals())
    if bandwidth_hz <= 0 or period_in_units <= 0 or (unit_time_s is not None and unit_time_s <= 0):
        raise SignalsError(SignalsStatus.INVALID, "bandwidth, period and unit time must be positive")
    t_max = 1.0 / (2.0 * bandwidth_hz * period_in_units)
    f_o = None if unit_time_s is None else 1.0 / (period_in_units * unit_time_s)
    if f_o is not None and f_o < 2.0 * bandwidth_hz:
        raise SignalsError(SignalsStatus.INVALID, "f_o < 2B: aliasing, no reconstruction filter exists")
    f_a = None if f_o is None else f_o - bandwidth_hz
    return PeriodicSamplerDesign(t_max, f_o, float(bandwidth_hz), f_a)
