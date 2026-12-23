# SPDX-License-Identifier: MIT
"""Dual-Tone Multi-Frequency (DTMF) Signaling and Detection (SIGNALS_LAB §8.6, P5, ES-32).

Implements:
- ITU-T Q.23 standard dual-tone generation for keypad symbols (0-9, A-D, *, #).
- Spectral peak / Goertzel tone detector with twist (relative low/high band power) validation.
- Resolution and windowing analysis for short-duration tone bursts.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.windows import WindowKind, get_window_samples
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed, require_size

# ITU-T Q.23 Standard Frequencies (Hz)
DTMF_LOW_FREQS: Tuple[float, ...] = (697.0, 770.0, 852.0, 941.0)
DTMF_HIGH_FREQS: Tuple[float, ...] = (1209.0, 1336.0, 1477.0, 1633.0)

# Keypad Matrix Mapping: symbol -> (f_low, f_high)
DTMF_KEYPAD: Dict[str, Tuple[float, float]] = {
    "1": (697.0, 1209.0),
    "2": (697.0, 1336.0),
    "3": (697.0, 1477.0),
    "A": (697.0, 1633.0),
    "4": (770.0, 1209.0),
    "5": (770.0, 1336.0),
    "6": (770.0, 1477.0),
    "B": (770.0, 1633.0),
    "7": (852.0, 1209.0),
    "8": (852.0, 1336.0),
    "9": (852.0, 1477.0),
    "C": (852.0, 1633.0),
    "*": (941.0, 1209.0),
    "0": (941.0, 1336.0),
    "#": (941.0, 1477.0),
    "D": (941.0, 1633.0),
}


@dataclass(frozen=True)
class KeyTonePair:
    """Key whose two tones (row, column) are closest in frequency."""

    keys: Tuple[str, ...]  # every key attaining the minimum separation
    f_low_hz: float
    f_high_hz: float
    separation_hz: float


def closest_key_tone_pair(keypad: Optional[Dict[str, Tuple[float, float]]] = None) -> KeyTonePair:
    """Smallest |f_high - f_low| over the keys of ``keypad`` (ITU-T Q.23 by
    default): the hardest pair for a short window to resolve (P5, ES-32).
    Added 2026-12-20 (SIG-GAP-04)."""
    pad = DTMF_KEYPAD if keypad is None else keypad
    if not pad:
        raise SignalsError(SignalsStatus.INVALID, "empty keypad")
    seps = {k: abs(hi - lo) for k, (lo, hi) in pad.items()}
    best = min(seps.values())
    keys = tuple(sorted(k for k, v in seps.items() if v == best))
    lo, hi = sorted(pad[keys[0]])
    return KeyTonePair(keys, lo, hi, best)


@dataclass(frozen=True)
class DTMFDetectionResult:
    """Outcome of DTMF tone detection."""

    detected_key: Optional[str]
    is_valid: bool
    detected_low_freq: float
    detected_high_freq: float
    twist_db: float  # 20 * log10(A_high / A_low)
    low_group_powers: Dict[float, float]
    high_group_powers: Dict[float, float]


@fail_closed
def generate_dtmf_tone(
    key: str,
    duration_s: float = 0.05,
    fm: float = 8000.0,
    amplitude: float = 1.0,
) -> Signal:
    """Generate normalized DTMF dual-tone signal for a given telephone key.

    x(t) = 0.5 * A * cos(2*pi*f_low*t) + 0.5 * A * cos(2*pi*f_high*t).
    """
    require_finite("generate_dtmf_tone", locals())
    key_upper = key.upper()
    if key_upper not in DTMF_KEYPAD:
        raise SignalsError(SignalsStatus.INVALID, f"Unknown DTMF key: '{key}'. Valid keys: {list(DTMF_KEYPAD.keys())}")
    if duration_s <= 0 or fm <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Duration and fm must be positive")

    f_low, f_high = DTMF_KEYPAD[key_upper]
    require_size("dtmf", duration_s * fm)
    n_samples = max(2, int(round(duration_s * fm)))
    dt = 1.0 / fm
    two_pi = 2.0 * math.pi

    vals: List[float] = []
    half_a = 0.5 * amplitude
    for n in range(n_samples):
        t = n * dt
        val = half_a * math.cos(two_pi * f_low * t) + half_a * math.cos(two_pi * f_high * t)
        vals.append(val)

    return Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=dt, count=n_samples, unit="s"),
        values=tuple(vals),
        fm=fm,
        name=f"dtmf_{key_upper}",
    )


def _goertzel_magnitude(x: List[float], target_freq: float, fm: float) -> float:
    """Compute exact discrete Fourier magnitude at arbitrary frequency via Goertzel algorithm."""
    N = len(x)
    if N == 0 or fm <= 0:
        return 0.0
    k = target_freq / fm * N
    omega = 2.0 * math.pi * k / N
    coeff = 2.0 * math.cos(omega)

    s_prev = 0.0
    s_prev2 = 0.0
    for sample in x:
        s = sample + coeff * s_prev - s_prev2
        s_prev2 = s_prev
        s_prev = s

    power = s_prev * s_prev + s_prev2 * s_prev2 - coeff * s_prev * s_prev2
    return math.sqrt(max(0.0, power)) / N


def detect_dtmf_key(
    signal: Signal,
    window_kind: WindowKind = WindowKind.HAMMING,
    frequency_tolerance_hz: float = 25.0,
    max_twist_db: float = 6.0,
) -> DTMFDetectionResult:
    """Detect DTMF symbol from audio signal using Goertzel spectral power estimation.

    Validates:
    - Peak detection in low group (697, 770, 852, 941 Hz).
    - Peak detection in high group (1209, 1336, 1477, 1633 Hz).
    - Twist constraint: |20*log10(A_high / A_low)| <= max_twist_db (ITU-T limit).
    """
    require_finite("detect_dtmf_key", locals())
    fm = signal.fm if signal.fm is not None else (1.0 / signal.axis.step if signal.axis.step > 0 else 8000.0)
    vals = list(signal.values)
    N = len(vals)
    if N < 16:
        raise SignalsError(SignalsStatus.INVALID, "Signal too short for reliable DTMF detection (needs >= 16 samples)")

    # Windowing to suppress spectral leakage
    w = get_window_samples(kind=window_kind, L=N, symmetric=True)
    windowed = [vals[i] * w[i] for i in range(N)]

    # Measure powers at all 8 ITU-T frequencies
    low_powers: Dict[float, float] = {}
    for fl in DTMF_LOW_FREQS:
        low_powers[fl] = _goertzel_magnitude(windowed, fl, fm)

    high_powers: Dict[float, float] = {}
    for fh in DTMF_HIGH_FREQS:
        high_powers[fh] = _goertzel_magnitude(windowed, fh, fm)

    # Pick peak in low group
    best_low_f, best_low_mag = max(low_powers.items(), key=lambda item: item[1])
    # Pick peak in high group
    best_high_f, best_high_mag = max(high_powers.items(), key=lambda item: item[1])

    # Calculate twist in dB
    if best_low_mag > 1e-12 and best_high_mag > 1e-12:
        twist_db = 20.0 * math.log10(best_high_mag / best_low_mag)
    else:
        twist_db = 0.0

    # Match key in lookup table
    detected_key: Optional[str] = None
    for key, (f_l, f_h) in DTMF_KEYPAD.items():
        if abs(best_low_f - f_l) < frequency_tolerance_hz and abs(best_high_f - f_h) < frequency_tolerance_hz:
            detected_key = key
            break

    # Check validity (twist within bound and sufficient energy)
    is_valid = (
        detected_key is not None
        and abs(twist_db) <= max_twist_db
        and best_low_mag > 0.01
        and best_high_mag > 0.01
    )

    return DTMFDetectionResult(
        detected_key=detected_key if is_valid else None,
        is_valid=is_valid,
        detected_low_freq=best_low_f,
        detected_high_freq=best_high_f,
        twist_db=twist_db,
        low_group_powers=low_powers,
        high_group_powers=high_powers,
    )
