"""Two-way (radar) Doppler shift.

A target moving with radial velocity v towards a radar that transmits at f0
returns an echo shifted by f_d = 2 v f0 / c. The inverse reading gives v from a
measured f_d. ``c`` is the propagation speed of the statement (3e8 m/s by the
usual exam convention; pass the exact value when the statement gives another).

Added 2026-12-19 (rule 11: the engine, not the test, evaluates the relation).
"""

from __future__ import annotations

import math

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

EXAM_SPEED_OF_LIGHT = 3.0e8


def _pos(name: str, v: float) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError) as exc:
        raise SignalsError(SignalsStatus.INVALID, f"{name} must be a real number") from exc
    if not (math.isfinite(x) and x > 0.0):
        raise SignalsError(SignalsStatus.INVALID, f"{name} must be finite and > 0")
    return x


def _finite(name: str, v: float) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError) as exc:
        raise SignalsError(SignalsStatus.INVALID, f"{name} must be a real number") from exc
    if not math.isfinite(x):
        raise SignalsError(SignalsStatus.INVALID, f"{name} must be finite")
    return x


def doppler_shift_hz(radial_velocity_mps: float, carrier_hz: float,
                     c_mps: float = EXAM_SPEED_OF_LIGHT) -> float:
    """f_d = 2 v f0 / c (positive for an approaching target)."""
    v = _finite("radial_velocity_mps", radial_velocity_mps)
    f0 = _pos("carrier_hz", carrier_hz)
    c = _pos("c_mps", c_mps)
    if abs(v) >= c:
        raise SignalsError(SignalsStatus.INVALID, "|v| must be below c")
    return 2.0 * v * f0 / c


def radial_velocity_from_doppler(doppler_hz: float, carrier_hz: float,
                                 c_mps: float = EXAM_SPEED_OF_LIGHT) -> float:
    """v = f_d c / (2 f0)."""
    fd = _finite("doppler_hz", doppler_hz)
    f0 = _pos("carrier_hz", carrier_hz)
    c = _pos("c_mps", c_mps)
    v = fd * c / (2.0 * f0)
    if abs(v) >= c:
        raise SignalsError(SignalsStatus.INVALID, "the Doppler shift implies |v| >= c")
    return v
