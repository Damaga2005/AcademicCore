"""Signal library and synthesis for Signals and Systems (SS-0).

Provides canonical analog and digital signals supporting arbitrary origins,
periodic pulse trains, and discrete sequences like p_L[n] with n0 != 0.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional

from academic_core.domain.signals.conv import sinc
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


# ---------------------------------------------------------------------------
# Continuous / Analog Signals
# ---------------------------------------------------------------------------

@engine_entry
def delta_t(
    t0: float = 0.0, dt: float = 0.001, t_start: float = -1.0, t_end: float = 1.0
) -> Signal:
    """Dirac delta model on discrete grid (unit area pulse of width dt)."""
    if t_end <= t_start or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Invalid time bounds or step")
    count = int(round((t_end - t_start) / dt)) + 1
    axis = Axis(origin=t_start, step=dt, count=count, unit="s")
    vals = [0.0] * count
    idx = axis.index_of(t0, tol=0.51)
    if idx is None:  # hasta 2026-12-22 devolvía una señal nula sin avisar
        raise SignalsError(SignalsStatus.INVALID, f"el impulso en t0={t0!r} queda fuera de [{t_start}, {t_end}]")
    vals[idx] = 1.0 / dt
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"delta(t - {t0})",
    )


@engine_entry
def unit_step_t(
    t0: float = 0.0, dt: float = 0.001, t_start: float = -2.0, t_end: float = 5.0
) -> Signal:
    """Continuous unit step u(t - t0)."""
    if t_end <= t_start or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Invalid time bounds or step")
    count = int(round((t_end - t_start) / dt)) + 1
    axis = Axis(origin=t_start, step=dt, count=count, unit="s")
    vals = []
    for t in axis.points():
        if t < t0 - 1e-12:
            vals.append(0.0)
        elif abs(t - t0) <= 1e-12:
            vals.append(0.5)
        else:
            vals.append(1.0)
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"u(t - {t0})",
    )


@fail_closed
def rect_pulse_t(
    A: float = 1.0,
    t0: float = 0.0,
    T: float = 1.0,
    dt: float = 0.001,
    t_start: Optional[float] = None,
    t_end: Optional[float] = None,
) -> Signal:
    """Continuous rectangular pulse A * Pi((t - t0)/T).

    Support is [t0 - T/2, t0 + T/2].
    """
    require_finite("rect_pulse_t", locals())
    if T <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Pulse width T and step dt must be > 0")
    start = t0 - T if t_start is None else t_start
    end = t0 + T if t_end is None else t_end
    count = int(round((end - start) / dt)) + 1
    axis = Axis(origin=start, step=dt, count=count, unit="s")
    vals = []
    half_T = T / 2.0
    for t in axis.points():
        dist = abs(t - t0)
        if dist < half_T - 1e-12:
            vals.append(float(A))
        elif abs(dist - half_T) <= 1e-12:
            vals.append(float(A) * 0.5)
        else:
            vals.append(0.0)
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"{A}*Pi((t - {t0})/{T})",
    )


@engine_entry
def tri_pulse_t(
    A: float = 1.0,
    t0: float = 0.0,
    T: float = 1.0,
    dt: float = 0.001,
    t_start: Optional[float] = None,
    t_end: Optional[float] = None,
) -> Signal:
    """Continuous triangular pulse A * Lambda((t - t0)/T).

    Base is 2*T, support is [t0 - T, t0 + T], peak value A at t0.
    """
    if T <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Triangle parameter T and step dt must be > 0")
    start = t0 - 1.5 * T if t_start is None else t_start
    end = t0 + 1.5 * T if t_end is None else t_end
    count = int(round((end - start) / dt)) + 1
    axis = Axis(origin=start, step=dt, count=count, unit="s")
    vals = []
    for t in axis.points():
        dist = abs(t - t0)
        if dist <= T:
            vals.append(float(A) * (1.0 - dist / T))
        else:
            vals.append(0.0)
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"{A}*Lambda((t - {t0})/{T})",
    )


@fail_closed
def sinc_t(
    A: float = 1.0,
    t0: float = 0.0,
    T: float = 1.0,
    dt: float = 0.001,
    t_start: float = -5.0,
    t_end: float = 5.0,
) -> Signal:
    """Continuous normalized sinc pulse: A * sinc((t - t0)/T) = A * sin(pi*x)/(pi*x)."""
    require_finite("sinc_t", locals())
    if T <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "T and dt must be > 0")
    count = int(round((t_end - t_start) / dt)) + 1
    axis = Axis(origin=t_start, step=dt, count=count, unit="s")
    vals = [float(A) * sinc((t - t0) / T) for t in axis.points()]
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"{A}*sinc((t - {t0})/{T})",
    )


@fail_closed
def exponential_t(
    A: float = 1.0,
    tau: float = 1.0,
    t0: float = 0.0,
    causal: bool = True,
    bilateral: bool = False,
    dt: float = 0.001,
    t_start: float = -2.0,
    t_end: float = 5.0,
) -> Signal:
    """Continuous exponential: A*e^{-(t-t0)/tau}u(t-t0) or bilateral A*e^{-|t-t0|/tau}."""
    require_finite("exponential_t", locals())
    if tau <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "tau and dt must be > 0")
    count = int(round((t_end - t_start) / dt)) + 1
    axis = Axis(origin=t_start, step=dt, count=count, unit="s")
    vals = []
    for t in axis.points():
        dt_val = t - t0
        if bilateral:
            vals.append(float(A) * math.exp(-abs(dt_val) / tau))
        elif causal:
            if dt_val < -1e-12:
                vals.append(0.0)
            elif abs(dt_val) <= 1e-12:
                vals.append(float(A) * 0.5)
            else:
                vals.append(float(A) * math.exp(-dt_val / tau))
        else:
            vals.append(float(A) * math.exp(-dt_val / tau))
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"{A}*exp(-(t - {t0})/{tau})",
    )


@fail_closed
def cosine_t(
    A: float = 1.0,
    f: float = 100.0,
    phase: float = 0.0,
    dt: float = 0.0001,
    duration: float = 0.05,
    t_start: float = 0.0,
) -> Signal:
    """Continuous cosine: A * cos(2*pi*f*t + phase)."""
    require_finite("cosine_t", locals())
    if dt <= 0 or duration <= 0:
        raise SignalsError(SignalsStatus.INVALID, "dt and duration must be > 0")
    count = int(round(duration / dt))
    axis = Axis(origin=t_start, step=dt, count=count, unit="s")
    two_pi_f = 2.0 * math.pi * f
    vals = [float(A) * math.cos(two_pi_f * t + phase) for t in axis.points()]
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"{A}*cos(2*pi*{f}*t + {phase})",
    )


@fail_closed
def square_wave_t(
    A: float = 1.0,
    T0: float = 1.0,
    dt: float = 0.001,
    duration: Optional[float] = None,
    t_start: float = 0.0,
    duty: float = 0.5,
    bipolar: bool = True,
) -> Signal:
    """Periodic square wave of period T0: +A for 0 <= (t mod T0) < duty*T0, else -A (or 0 if not bipolar).

    Samples falling exactly on a transition take the midpoint value (as the
    Fourier series converges there). ``duration`` defaults to one period.
    """
    require_finite("square_wave_t", locals())
    if T0 <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "T0 and dt must be > 0")
    if not (0.0 < duty < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "duty must lie in (0, 1)")
    dur = T0 if duration is None else duration
    if dur <= 0:
        raise SignalsError(SignalsStatus.INVALID, "duration must be > 0")
    count = int(round(dur / dt))
    axis = Axis(origin=t_start, step=dt, count=count, unit="s")
    high = float(A)
    low = -float(A) if bipolar else 0.0
    edge_tol = 1e-9 * T0
    vals = []
    for t in axis.points():
        ph = math.fmod(t, T0)
        if ph < 0:
            ph += T0
        if min(abs(ph), abs(ph - T0), abs(ph - duty * T0)) <= edge_tol:
            vals.append(0.5 * (high + low))
        elif ph < duty * T0:
            vals.append(high)
        else:
            vals.append(low)
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"square({A}, T0={T0}, duty={duty})",
    )


@fail_closed
def triangle_wave_t(
    A: float = 1.0,
    T0: float = 1.0,
    dt: float = 0.001,
    duration: Optional[float] = None,
    t_start: float = 0.0,
) -> Signal:
    """Periodic symmetric triangle wave of period T0 between +A and -A.

    Maximum +A at t = 0 (mod T0), minimum -A at t = T0/2, straight lines between
    (i.e. A*[Lambda(t/(T0/4)) - Lambda((t-T0/2)/(T0/4))] repeated, shifted to fill
    the period).  ``duration`` defaults to one period.
    """
    require_finite("triangle_wave_t", locals())
    if T0 <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "T0 and dt must be > 0")
    dur = T0 if duration is None else duration
    if dur <= 0:
        raise SignalsError(SignalsStatus.INVALID, "duration must be > 0")
    count = int(round(dur / dt))
    axis = Axis(origin=t_start, step=dt, count=count, unit="s")
    vals = []
    for t in axis.points():
        ph = math.fmod(t, T0)
        if ph < 0:
            ph += T0
        d = min(ph, T0 - ph)  # distance to the nearest maximum, in [0, T0/2]
        vals.append(float(A) * (1.0 - 4.0 * d / T0))
    return Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=axis,
        values=tuple(vals),
        fm=1.0 / dt,
        name=f"triangle({A}, T0={T0})",
    )


@fail_closed
def modulated_rect_t(
    T: float,
    f: float,
    dt: float = 1e-5,
    A: float = 1.0,
) -> Signal:
    """h(t) = A * Pi(t/T) * cos(2 pi f t) on [-T, T] (pulse plus margin), one axis."""
    require_finite("modulated_rect_t", locals())
    if T <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "T and dt must be > 0")
    rect = rect_pulse_t(A=A, t0=0.0, T=T, dt=dt)
    pts = list(rect.axis.points())
    carrier = Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=rect.axis,
        values=tuple(math.cos(2.0 * math.pi * f * t) for t in pts),
        fm=1.0 / dt,
    )
    out = rect * carrier
    return Signal(kind=SignalKind.ANALOG_MODEL, axis=out.axis, values=out.values, fm=1.0 / dt,
                  name=f"{A}*Pi(t/{T})*cos(2*pi*{f}*t)")


@engine_entry
def sine_t(
    A: float = 1.0,
    f: float = 100.0,
    phase: float = 0.0,
    dt: float = 0.0001,
    duration: float = 0.05,
    t_start: float = 0.0,
) -> Signal:
    """Continuous sine: A * sin(2*pi*f*t + phase)."""
    return cosine_t(A=A, f=f, phase=phase - math.pi / 2.0, dt=dt, duration=duration, t_start=t_start)


# ---------------------------------------------------------------------------
# Discrete / Digital Signals
# ---------------------------------------------------------------------------

@engine_entry
def delta_n(n0: int = 0, start: int = -5, count: int = 11) -> Signal:
    """Discrete unit impulse delta[n - n0]."""
    if count <= 0:
        raise SignalsError(SignalsStatus.INVALID, "count must be > 0")
    axis = Axis(origin=float(start), step=1.0, count=count, unit="samples")
    vals = [1.0 if (start + i) == n0 else 0.0 for i in range(count)]
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        name=f"delta[n - {n0}]",
    )


@engine_entry
def unit_step_n(n0: int = 0, start: int = -5, count: int = 16) -> Signal:
    """Discrete unit step u[n - n0]."""
    if count <= 0:
        raise SignalsError(SignalsStatus.INVALID, "count must be > 0")
    axis = Axis(origin=float(start), step=1.0, count=count, unit="samples")
    vals = [1.0 if (start + i) >= n0 else 0.0 for i in range(count)]
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        name=f"u[n - {n0}]",
    )


@engine_entry
def pulse_pL(L: int, n0: int = 0, padding_left: int = 0, padding_right: int = 0) -> Signal:
    """Discrete causal rectangular pulse p_L[n - n0].

    Takes value 1 for n in [n0, n0 + L - 1], 0 elsewhere.
    Allows negative n0 (e.g. p_11[n+5] -> n0 = -5).
    """
    if L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Pulse length L must be > 0")
    start = n0 - padding_left
    total_count = padding_left + L + padding_right
    axis = Axis(origin=float(start), step=1.0, count=total_count, unit="samples")
    vals = []
    for i in range(total_count):
        n = start + i
        if n0 <= n <= n0 + L - 1:
            vals.append(1.0)
        else:
            vals.append(0.0)
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        name=f"p_{L}[n - {n0}]" if n0 != 0 else f"p_{L}[n]",
    )


@engine_entry
def tooth_n(L: int, n0: int = 0, padding_left: int = 0, padding_right: int = 0) -> Signal:
    """Discrete tooth pulse (1 - (n - n0)/L) * p_L[n - n0]."""
    if L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Tooth length L must be > 0")
    start = n0 - padding_left
    total_count = padding_left + L + padding_right
    axis = Axis(origin=float(start), step=1.0, count=total_count, unit="samples")
    vals = []
    for i in range(total_count):
        n = start + i
        if n0 <= n <= n0 + L - 1:
            vals.append(1.0 - float(n - n0) / float(L))
        else:
            vals.append(0.0)
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        name=f"tooth_{L}[n - {n0}]",
    )


@fail_closed
def exponential_n(
    a: float = 0.9,
    n0: int = 0,
    start: int = 0,
    count: int = 30,
    bilateral: bool = False,
) -> Signal:
    """Discrete exponential: a^{n - n0} * u[n - n0] or bilateral a^{|n - n0|}."""
    require_finite("exponential_n", locals())
    if count <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Count must be > 0")
    axis = Axis(origin=float(start), step=1.0, count=count, unit="samples")
    vals = []
    for i in range(count):
        n = start + i
        k = n - n0
        if bilateral:
            vals.append(float(a ** abs(k)))
        elif k >= 0:
            vals.append(float(a ** k))
        else:
            vals.append(0.0)
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        name=f"({a})^n*u[n - {n0}]",
    )


@fail_closed
def cosine_n(
    A: float = 1.0,
    F: float = 0.1,
    phase: float = 0.0,
    n0: int = 0,
    count: int = 40,
    fm: Optional[float] = None,
) -> Signal:
    """Discrete cosine: A * cos(2*pi*F*(n - n0) + phase)."""
    require_finite("cosine_n", locals())
    if count <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Count must be > 0")
    axis = Axis(origin=float(n0), step=1.0, count=count, unit="samples")
    two_pi_F = 2.0 * math.pi * F
    vals = [float(A) * math.cos(two_pi_F * i + phase) for i in range(count)]
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        fm=fm,
        name=f"{A}*cos(2*pi*{F}*n + {phase})",
    )


@engine_entry
def sine_n(
    A: float = 1.0,
    F: float = 0.1,
    phase: float = 0.0,
    n0: int = 0,
    count: int = 40,
    fm: Optional[float] = None,
) -> Signal:
    """Discrete sine: A * sin(2*pi*F*(n - n0) + phase)."""
    return cosine_n(A=A, F=F, phase=phase - math.pi / 2.0, n0=n0, count=count, fm=fm)


# ---------------------------------------------------------------------------
# Sampling & Signal Transformations
# ---------------------------------------------------------------------------

@engine_entry
def sample_signal(
    signal: Signal, fm: float, t_start: Optional[float] = None, t_end: Optional[float] = None
) -> Signal:
    """Sample continuous/analog model signal at sampling rate fm (Hz)."""
    if fm <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Sampling rate fm must be > 0")
    Tm = 1.0 / fm
    start = signal.axis.origin if t_start is None else t_start
    end = signal.axis.end if t_end is None else t_end
    if end < start:
        raise SignalsError(SignalsStatus.INVALID, "End time cannot precede start time")
    n_start = int(math.ceil(start / Tm))
    n_end = int(math.floor(end / Tm))
    count = max(0, n_end - n_start + 1)
    axis = Axis(origin=float(n_start), step=1.0, count=count, unit="samples")
    vals = [signal.value_at(float((n_start + i) * Tm)) for i in range(count)]
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        fm=fm,
        unit=signal.unit,
        name=f"sampled_{signal.name}",
    )


# ---------------------------------------------------------------------------
# Sampled sums of tones given in Hz (statement units) — 2026-12-19
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tone:
    """One analog tone A*cos(2*pi*f*t + phase) (or sin), as a statement gives it.

    ``n_start``/``n_end`` (sample indices, end exclusive) gate the tone, e.g. a
    user that is only present in the second half of the window.
    """

    amplitude: float
    freq_hz: float
    phase: float = 0.0
    waveform: str = "cos"
    n_start: Optional[int] = None
    n_end: Optional[int] = None


@engine_entry
def sample_tones(tones, fm_hz: float, count: int, n0: int = 0) -> Signal:
    """x[n] = sum_i A_i cos(2*pi*f_i*n/fm + phi_i), n = n0 .. n0+count-1.

    The engine does the normalization F = f/fm (aliasing included: a tone above
    fm/2 is sampled as it is, so it folds exactly as in the statement). The
    returned signal carries ``fm`` so spectra read in Hz.
    """
    try:
        fm = float(fm_hz)
    except (TypeError, ValueError) as exc:
        raise SignalsError(SignalsStatus.INVALID, "fm_hz must be a real number") from exc
    if not math.isfinite(fm) or fm <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "fm_hz must be finite and > 0")
    if int(count) != count or count <= 0:
        raise SignalsError(SignalsStatus.INVALID, "count must be a positive integer")
    tones = list(tones)
    if not tones:
        raise SignalsError(SignalsStatus.INVALID, "at least one tone is required")
    for t in tones:
        if not isinstance(t, Tone):
            raise SignalsError(SignalsStatus.INVALID, "tones must be Tone instances")
        if t.waveform not in ("cos", "sin"):
            raise SignalsError(SignalsStatus.INVALID, "waveform must be 'cos' or 'sin'")
        if not all(math.isfinite(float(v)) for v in (t.amplitude, t.freq_hz, t.phase)):
            raise SignalsError(SignalsStatus.INVALID, "tone parameters must be finite")
    vals = []
    for i in range(int(count)):
        n = n0 + i
        acc = 0.0
        for t in tones:
            if (t.n_start is not None and n < t.n_start) or (t.n_end is not None and n >= t.n_end):
                continue
            ph = t.phase - (math.pi / 2.0 if t.waveform == "sin" else 0.0)
            acc += float(t.amplitude) * math.cos(2.0 * math.pi * float(t.freq_hz) * n / fm + ph)
        vals.append(acc)
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=float(n0), step=1.0, count=int(count), unit="samples"),
        values=tuple(vals),
        fm=fm,
        name="sum of sampled tones",
    )


@engine_entry
def evaluate_tones(tones, fm_hz: float, n_values) -> List[float]:
    """sum_i A_i cos(2 pi f_i n / fm + phi_i) at real-valued n (the continuous
    envelope drawn behind ``sample_tones``). Same validation and conventions
    as ``sample_tones``; gating by n_start/n_end applies. Added 2026-12-19
    (SIG-GAP-03: the sampling tab built it by hand)."""
    tones = list(tones)
    ns = [float(v) for v in n_values]
    if not ns or not all(math.isfinite(v) for v in ns):
        raise SignalsError(SignalsStatus.INVALID, "n_values must be finite and non-empty")
    sample_tones(tones, fm_hz, 1)  # validates tones and fm
    fm = float(fm_hz)
    out = []
    for n in ns:
        acc = 0.0
        for t in tones:
            if (t.n_start is not None and n < t.n_start) or (t.n_end is not None and n >= t.n_end):
                continue
            ph = t.phase - (math.pi / 2.0 if t.waveform == "sin" else 0.0)
            acc += float(t.amplitude) * math.cos(2.0 * math.pi * float(t.freq_hz) * n / fm + ph)
        out.append(acc)
    return out
