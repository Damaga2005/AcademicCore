# SPDX-License-Identifier: MIT
"""Sonification of a curve as a tone of variable pitch (SIGNALS_LAB.md §28.1, D23)."""

from __future__ import annotations

import math
from typing import Sequence

from .errors import SignalsError, SignalsStatus, engine_entry, require_finite
from .model import Axis, Signal, SignalKind

MAX_DURATION_S = 30.0  # hearing safety: same limit as playback (§23)
_RAMP_S = 0.010


@engine_entry
def sonify_curve(
    values: Sequence[float],
    duration_s: float = 3.0,
    fm_hz: float = 16000.0,
    f_low_hz: float = 220.0,
    f_high_hz: float = 1760.0,
    amplitude: float = 0.2,
) -> Signal:
    """The curve, read left to right over ``duration_s``; its value sets the pitch.

    The minimum maps to ``f_low_hz`` and the maximum to ``f_high_hz``, on a logarithmic
    frequency scale (equal value steps sound as equal intervals). The curve is linearly
    interpolated, the phase is continuous and both ends are faded over 10 ms.
    A constant curve plays the geometric mean pitch.
    """
    require_finite("sonify_curve", locals())
    y = [float(v) for v in values]
    if len(y) < 2 or not all(math.isfinite(v) for v in y):
        raise SignalsError(SignalsStatus.INVALID, "need at least two finite values")
    if not 2 * _RAMP_S <= duration_s <= MAX_DURATION_S:
        raise SignalsError(SignalsStatus.INVALID, f"duration must be in [{2 * _RAMP_S}, {MAX_DURATION_S}] s")
    if not (8000.0 <= fm_hz <= 192000.0 and 0 < f_low_hz < f_high_hz < fm_hz / 2):
        raise SignalsError(SignalsStatus.INVALID, "need 8000 <= fm <= 192000 and 0 < f_low < f_high < fm/2")
    if not 0 < amplitude <= 1:
        raise SignalsError(SignalsStatus.INVALID, "amplitude must be in (0, 1]")
    n_total = int(round(duration_s * fm_hz))
    lo, hi = min(y), max(y)
    ramp = int(round(_RAMP_S * fm_hz))
    out = []
    phase = 0.0
    for n in range(n_total):
        pos = n / (n_total - 1) * (len(y) - 1)
        i = min(int(pos), len(y) - 2)
        v = y[i] + (pos - i) * (y[i + 1] - y[i])
        u = 0.5 if hi == lo else (v - lo) / (hi - lo)
        env = min(1.0, n / ramp, (n_total - 1 - n) / ramp)
        out.append(amplitude * env * math.sin(phase))
        phase += 2.0 * math.pi * f_low_hz * (f_high_hz / f_low_hz) ** u / fm_hz
    return Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, n_total, unit="samples"),
                  values=tuple(out), fm=float(fm_hz), name="sonification")
