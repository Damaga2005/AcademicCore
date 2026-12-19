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
from enum import Enum
from typing import List, Optional, Tuple, Sequence

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.conv import apparent_frequency, sinc
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind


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


def nyquist_min_rate_hz(frequencies: Sequence[float], unit: str = "Hz") -> float:
    """Minimum sampling rate 2 f_max (the bound the statements take as "fm >= 2 f_max")."""
    return 1.0 / nyquist_max_period_s(frequencies, unit)


def evaluate_sampling_nyquist(
    signal_frequencies: List[float], fm_hz: float
) -> SamplingVerdict:
    """Evaluate Nyquist criterion for a collection of tone frequencies."""
    if fm_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Sampling frequency fm must be > 0")

    nyquist_freq = fm_hz / 2.0
    aliased: List[Tuple[float, float]] = []

    for f in signal_frequencies:
        f_abs = abs(f)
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
    )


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
