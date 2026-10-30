"""Modulation, demodulation and frequency multiplexing (SS-15, Topic 6).

Implements:
- Continuous and discrete amplitude modulation (DSB, AM with carrier cos(2*pi*f0*t))
- Coherent demodulation and low-pass recovery
- Frequency Division Multiplexing (FDM) with modulo-1 spectral overlap checker
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Tuple

from academic_core.domain.engineering.signals.conv import f_to_F
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.engineering.signals.library import sinc_t
from academic_core.domain.engineering.signals.model import Signal, SignalKind


def modulate_am(signal: Signal, f0_hz: float) -> Signal:
    """Modulate signal with cosine carrier cos(2*pi*f0*t) or cos(2*pi*F0*n)."""
    if signal.kind == SignalKind.DIGITAL:
        fm = signal.fm
        if fm is None:
            raise SignalsError(SignalsStatus.INVALID, "Digital signal requires fm to modulate with f0_hz")
        F0 = f_to_F(f0_hz, fm)
        two_pi_F0 = 2.0 * math.pi * F0
        vals = [
            v * math.cos(two_pi_F0 * n)
            for n, v in zip(signal.axis.points(), signal.values)
        ]
        return Signal(
            kind=SignalKind.DIGITAL,
            axis=signal.axis,
            values=tuple(vals),
            fm=fm,
            unit=signal.unit,
            name=f"{signal.name}_am_mod",
        )
    else:
        # Analog model
        two_pi_f0 = 2.0 * math.pi * f0_hz
        vals = [
            v * math.cos(two_pi_f0 * t)
            for t, v in zip(signal.axis.points(), signal.values)
        ]
        return Signal(
            kind=SignalKind.ANALOG_MODEL,
            axis=signal.axis,
            values=tuple(vals),
            fm=signal.fm,
            unit=signal.unit,
            name=f"{signal.name}_am_mod",
        )


def demodulate_am(
    modulated: Signal,
    f0_hz: float,
    bandwidth_hz: float,
) -> Signal:
    """Coherent demodulation: multiply by 2*cos(2*pi*f0*t) and ideal low-pass filter."""
    if bandwidth_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "bandwidth_hz must be > 0 for demodulation")

    # Step 1: Multiply by carrier
    mult_sig = modulate_am(modulated, f0_hz).scale_amplitude(2.0)

    # Step 2: Ideal Low-Pass Filter h(t) = 2*B*sinc(2*B*t)
    dt = mult_sig.axis.step
    filter_span = 4.0 / bandwidth_hz  # capture main lobes
    filt = sinc_t(A=2.0 * bandwidth_hz, t0=0.0, T=1.0 / (2.0 * bandwidth_hz), dt=dt, t_start=-filter_span, t_end=filter_span)
    recovered = mult_sig.convolve(filt)

    return Signal(
        kind=recovered.kind,
        axis=recovered.axis,
        values=recovered.values,
        fm=recovered.fm,
        unit=recovered.unit,
        name=f"demod_{modulated.name}",
    )


@dataclass(frozen=True)
class FDMChannel:
    """Channel specification for Frequency Division Multiplexing."""

    name: str
    bandwidth_hz: float
    carrier_hz: float
    amplitude: float = 1.0


@dataclass(frozen=True)
class FDMReport:
    """Spectral overlap and validity report for FDM system."""

    is_valid: bool
    fm_hz: float
    channels_count: int
    min_required_fm: float
    overlaps: List[Tuple[str, str, str]]  # (ch1, ch2, reason)


def check_fdm_spectral_overlap(
    channels: List[FDMChannel], fm_hz: float
) -> FDMReport:
    """Check FDM channels for spectral overlap in baseband [0, fm/2] modulo 1.

    Corresponds to exams 2024-12-18 and 2025-12-23:
    Each channel occupies [f_c - B, f_c + B].
    Requires 4*(B1 + B2) <= fm, 2*(B2 + B3) <= fm, etc.
    """
    if fm_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "fm must be > 0")

    nyquist_freq = fm_hz / 2.0
    overlaps: List[Tuple[str, str, str]] = []

    # Sort channels by carrier frequency
    sorted_ch = sorted(channels, key=lambda c: c.carrier_hz)
    bands: List[Tuple[float, float, str]] = []

    for ch in sorted_ch:
        if ch.bandwidth_hz <= 0:
            raise SignalsError(SignalsStatus.INVALID, f"Channel '{ch.name}' bandwidth_hz must be > 0")
        if ch.carrier_hz == 0.0:
            b_low = 0.0
            b_high = ch.bandwidth_hz
        else:
            b_low = ch.carrier_hz - ch.bandwidth_hz
            b_high = ch.carrier_hz + ch.bandwidth_hz

        if b_low < 0:
            overlaps.append((ch.name, "origin", f"Channel spills into negative frequencies: {b_low:.1f} Hz < 0"))
        if b_high > nyquist_freq:
            overlaps.append((ch.name, "nyquist", f"Channel spills above Nyquist (fm/2): {b_high:.1f} Hz > {nyquist_freq:.1f} Hz"))
        bands.append((b_low, b_high, ch.name))

    # Pairwise overlap checks
    for i in range(len(bands) - 1):
        low1, high1, name1 = bands[i]
        low2, high2, name2 = bands[i + 1]
        if high1 > low2:
            overlaps.append((name1, name2, f"Overlap between {high1:.1f} Hz and {low2:.1f} Hz"))

    min_fm = 2.0 * (max(ch.carrier_hz + ch.bandwidth_hz for ch in channels) if channels else 0.0)

    return FDMReport(
        is_valid=len(overlaps) == 0,
        fm_hz=fm_hz,
        channels_count=len(channels),
        min_required_fm=min_fm,
        overlaps=overlaps,
    )
