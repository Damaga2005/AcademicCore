# SPDX-License-Identifier: MIT
"""``waveform_to_signal`` (SIGNALS_LAB.md §23.3): a circuit simulation waveform as a sampled signal.

Structural adapter in the application layer (the signals domain never imports the circuit lab):
it reads ``times`` and ``values`` (Decimal, strictly increasing, joined by straight segments) and
evaluates that piecewise-linear function exactly at ``t0 + n / fm``. There is no extrapolation and
no antialiasing filter: content above ``fm / 2`` folds.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.signals.errors import SignalsError, SignalsStatus, engine_entry, require_size
from academic_core.domain.signals.model import Axis, Signal, SignalKind


@engine_entry
def waveform_to_signal(wave, fm_hz: float) -> Signal:
    """Samples ``wave`` from its first instant up to the last sample instant inside the record.

    ``axis`` counts samples (``n = 0`` at ``wave.times[0]``) and ``fm`` carries the rate.
    """
    if isinstance(fm_hz, bool) or not 0 < fm_hz < float("inf"):
        raise SignalsError(SignalsStatus.INVALID, "fm must be a finite positive number")
    times = [Fraction(t) for t in wave.times]
    values = [Fraction(v) for v in wave.values]
    if not times or len(times) != len(values) or any(b <= a for a, b in zip(times, times[1:])):
        raise SignalsError(SignalsStatus.INVALID, "waveform needs matching, strictly increasing times")
    fm = Fraction(repr(float(fm_hz)))
    count = int((times[-1] - times[0]) * fm) + 1
    require_size("waveform_to_signal", count)
    out = []
    i = 0
    for n in range(count):
        t = times[0] + Fraction(n) / fm
        while i < len(times) - 2 and t > times[i + 1]:
            i += 1
        if len(times) == 1:
            out.append(float(values[0]))
        else:
            a = (t - times[i]) / (times[i + 1] - times[i])
            out.append(float(values[i] + a * (values[i + 1] - values[i])))
    return Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, count, unit="samples"),
                  values=tuple(out), fm=float(fm_hz), unit=getattr(wave, "unit_label", "") or "V",
                  name=getattr(wave, "source", "") or "waveform")
