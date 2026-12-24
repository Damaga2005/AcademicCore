"""Modulation, demodulation and frequency multiplexing (SS-15, Topic 6).

Implements:
- Continuous and discrete amplitude modulation (DSB, AM with carrier cos(2*pi*f0*t))
- Coherent demodulation and low-pass recovery
- Frequency Division Multiplexing (FDM) with modulo-1 spectral overlap checker
"""

from __future__ import annotations

from collections.abc import Sequence

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from academic_core.domain.signals.conv import f_to_F
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.library import sinc_t
from academic_core.domain.signals.model import Signal, SignalKind
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


def modulate_am(signal: Signal, f0_hz: float) -> Signal:
    """Modulate signal with cosine carrier cos(2*pi*f0*t) or cos(2*pi*F0*n)."""
    require_finite("modulate_am", locals())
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
    require_finite("demodulate_am", locals())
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


def fdm_occupied_band(carrier_hz: float, bandwidth_hz: float) -> Tuple[float, float]:
    """Occupied band of one FDM channel (single source of truth).

    ``bandwidth_hz`` is the one-sided message bandwidth B: a DSB channel on
    carrier ``f_c`` occupies ``[f_c − B, f_c + B]``; a baseband channel
    (``f_c = 0``) occupies ``[0, B]``. Used by
    :func:`check_fdm_spectral_overlap` and by the FDM renderers.
    """
    require_finite("fdm_occupied_band", locals())
    if carrier_hz == 0.0:
        return 0.0, bandwidth_hz
    return carrier_hz - bandwidth_hz, carrier_hz + bandwidth_hz


def fdm_total_bandwidth_hz(channels: List[FDMChannel]) -> float:
    """Bandwidth of the multiplex z = sum of channels (one-sided, Hz).

    Baseband channels occupy [0, B]; a DSB channel on f_c occupies [f_c - B, f_c + B]
    (:func:`fdm_occupied_band`). The multiplex is band-limited to the highest edge.
    """
    if not channels:
        raise SignalsError(SignalsStatus.INVALID, "need at least one channel")
    top = 0.0
    for c in channels:
        b = float(c.bandwidth_hz)
        fc = float(c.carrier_hz)
        if not (math.isfinite(b) and b > 0.0 and math.isfinite(fc) and fc >= 0.0):
            raise SignalsError(SignalsStatus.INVALID, "bandwidth must be > 0 and carrier >= 0")
        top = max(top, fdm_occupied_band(fc, b)[1])
    return top


def fdm_guard_bands_hz(channels: List[FDMChannel]) -> List[float]:
    """Gaps between consecutive occupied bands (sorted by carrier), in Hz.

    A negative value is an overlap.  Used to check a proposed carrier plan
    against a minimum guard band.
    """
    if len(channels) < 2:
        raise SignalsError(SignalsStatus.INVALID, "need at least two channels")
    bands = sorted(fdm_occupied_band(float(c.carrier_hz), float(c.bandwidth_hz)) for c in channels)
    return [bands[i + 1][0] - bands[i][1] for i in range(len(bands) - 1)]


def sampled_spectrum_period_hz(fm_hz: float) -> float:
    """Ideal sampling z_m(t) = sum z(nT) delta(t - nT) gives Z_m(f) = fm sum_n Z(f - n fm):
    periodic in f with period fm (whatever z is)."""
    fm = float(fm_hz)
    if not (math.isfinite(fm) and fm > 0.0):
        raise SignalsError(SignalsStatus.INVALID, "fm must be finite and > 0")
    return fm


def fdm_min_carrier_spacing_hz(bandwidth_hz: float, guard_hz: float = 0.0) -> float:
    """Minimum separation between adjacent DSB carriers: 2B + guard band.

    Each DSB channel occupies [f_c - B, f_c + B]; two neighbours do not overlap
    and keep ``guard_hz`` between them when f_c2 - f_c1 >= 2B + guard.
    """
    try:
        b = float(bandwidth_hz)
        g = float(guard_hz)
    except (TypeError, ValueError) as exc:
        raise SignalsError(SignalsStatus.INVALID, "bandwidth and guard must be real numbers") from exc
    if not (math.isfinite(b) and b > 0.0):
        raise SignalsError(SignalsStatus.INVALID, "bandwidth_hz must be finite and > 0")
    if not (math.isfinite(g) and g >= 0.0):
        raise SignalsError(SignalsStatus.INVALID, "guard_hz must be finite and >= 0")
    return 2.0 * b + g


@engine_entry
def allocate_fdm_carriers(first_carrier_hz: float, count: int, bandwidth_hz: float,
                          guard_hz: float = 0.0) -> List[float]:
    """Carriers f_c1, f_c1 + d, ..., with d = :func:`fdm_min_carrier_spacing_hz`."""
    if int(count) != count or count <= 0:
        raise SignalsError(SignalsStatus.INVALID, "count must be a positive integer")
    d = fdm_min_carrier_spacing_hz(bandwidth_hz, guard_hz)
    f1 = float(first_carrier_hz)
    if not (math.isfinite(f1) and f1 >= float(bandwidth_hz)):
        raise SignalsError(SignalsStatus.INVALID, "first carrier must be finite and >= B (no negative frequencies)")
    return [f1 + i * d for i in range(int(count))]


def fdm_dsb_sampling_check(channels: List[FDMChannel], fm_hz: float, tol_hz: float = 1e-6) -> FDMReport:
    """Like :func:`check_fdm_spectral_overlap`, but a DSB channel whose carrier sits
    exactly at fm/2 may cross Nyquist: its upper sideband folds onto its own lower
    one (x[n] = m[n] cos(pi n) = m[n] (-1)^n), so the message is still recoverable.

    Assumes a cosine carrier in phase with the sampling instants (a sine carrier
    at fm/2 would be sampled at its zeros). This is the criterion of the UPC
    statements (fm >= 2 * highest carrier). The plain checker accepts the same case
    only when the carrier is exactly fm/2; this one adds the tolerance and the lowest such fm.
    """
    require_finite("fdm_dsb_sampling_check", locals())
    base = check_fdm_spectral_overlap(channels, fm_hz)
    nyq = fm_hz / 2.0
    selffold = {c.name for c in channels if c.carrier_hz > 0.0 and abs(c.carrier_hz - nyq) <= tol_hz}
    kept = [o for o in base.overlaps if not (o[1] == "nyquist" and o[0] in selffold)]
    try:
        min_fm = fdm_min_sampling_hz(channels) if channels else 0.0
    except SignalsError:
        min_fm = float("inf")  # neighbours overlap at every rate: no fm is enough
    return FDMReport(is_valid=not kept, fm_hz=fm_hz, channels_count=len(channels),
                     min_required_fm=min_fm, overlaps=kept)


def fdm_min_sampling_hz(channels: List[FDMChannel]) -> float:
    """Smallest fm accepted by :func:`fdm_dsb_sampling_check` among the candidates
    2 * (highest carrier) [self-folding top DSB channel] and 2 * (highest band edge)."""
    if not channels:
        raise SignalsError(SignalsStatus.INVALID, "need at least one channel")
    top = max(channels, key=lambda c: c.carrier_hz + c.bandwidth_hz)
    cands = sorted({2.0 * (top.carrier_hz + top.bandwidth_hz)} | ({2.0 * top.carrier_hz} if top.carrier_hz > 0 else set()))
    for fm in cands:
        base = check_fdm_spectral_overlap(channels, fm)
        nyq = fm / 2.0
        rest = [o for o in base.overlaps
                if not (o[1] == "nyquist" and any(c.name == o[0] and c.carrier_hz > 0 and abs(c.carrier_hz - nyq) <= 1e-6
                                                  for c in channels))]
        if not rest:
            return fm
    raise SignalsError(SignalsStatus.NOT_FOUND, "channels overlap at every candidate fm")


def pack_fdm_channels(bandwidths_hz: Sequence[float], names: Optional[Sequence[str]] = None) -> List[FDMChannel]:
    """Contiguous allocation: the first channel in baseband [0, B1], each next DSB
    channel right above the previous one (carrier = previous top edge + B)."""
    bws = [float(b) for b in bandwidths_hz]
    if not bws or not all(math.isfinite(b) and b > 0.0 for b in bws):
        raise SignalsError(SignalsStatus.INVALID, "bandwidths must be finite and > 0")
    names = list(names) if names is not None else [f"x{i + 1}" for i in range(len(bws))]
    out = [FDMChannel(names[0], bandwidth_hz=bws[0], carrier_hz=0.0)]
    edge = bws[0]
    for nm, b in zip(names[1:], bws[1:]):
        out.append(FDMChannel(nm, bandwidth_hz=b, carrier_hz=edge + b))
        edge += 2.0 * b
    return out


def check_fdm_spectral_overlap(
    channels: List[FDMChannel], fm_hz: float
) -> FDMReport:
    """Check FDM channels for spectral overlap in baseband [0, fm/2] modulo 1.

    Corresponds to exams 2024-12-18 and 2025-12-23:
    Each channel occupies [f_c - B, f_c + B].
    Requires 4*(B1 + B2) <= fm, 2*(B2 + B3) <= fm, etc.
    With f_c = fm/2 exactly, cos(2*pi*f_c*n/fm) = cos(pi*n): both copies coincide and the
    channel takes only [fm/2 - B, fm/2]. ``min_required_fm`` is the rate from which every fm works.
    """
    require_finite("check_fdm_spectral_overlap", locals())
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
        b_low, b_high = fdm_occupied_band(ch.carrier_hz, ch.bandwidth_hz)
        if ch.carrier_hz == nyquist_freq:    # las dos copias de la portadora coinciden
            b_high = ch.carrier_hz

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


@dataclass(frozen=True)
class TdmReport:
    """Informe de una trama TDM (multiplexacion por division de tiempo)."""

    n_channels: int
    samples_per_channel: int
    frame_count: int
    channel_rate_hz: float
    slot_rate_hz: float
    aggregate_rate_hz: float


def tdm_multiplex(channels: List[Sequence[float]], channel_rate_hz: float) -> Tuple[List[float], TdmReport]:
    """Multiplexa canales en tiempo: round-robin muestra a muestra por frame.

    Todos los canales deben tener igual numero de muestras. La tasa de
    ranura (slot) es n_canales * tasa_por_canal.
    """
    require_finite("tdm_multiplex", locals())
    if not channels or any(len(ch) == 0 for ch in channels):
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un canal con muestras")
    lengths = {len(ch) for ch in channels}
    if len(lengths) != 1:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Todos los canales deben tener igual longitud")
    if channel_rate_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "channel_rate_hz debe ser > 0")
    n_per = lengths.pop()
    mux: List[float] = []
    for idx in range(n_per):
        for ch in channels:
            mux.append(float(ch[idx]))
    report = TdmReport(
        n_channels=len(channels),
        samples_per_channel=n_per,
        frame_count=n_per,
        channel_rate_hz=channel_rate_hz,
        slot_rate_hz=channel_rate_hz * len(channels),
        aggregate_rate_hz=channel_rate_hz * len(channels),
    )
    return mux, report


def tdm_demultiplex(mux: Sequence[float], n_channels: int, samples_per_channel: int) -> List[List[float]]:
    """Inversa de ``tdm_multiplex`` (round-robin por ranura)."""
    require_finite("tdm_demultiplex", locals())
    if n_channels < 1 or samples_per_channel < 1:
        raise SignalsError(SignalsStatus.INVALID, "n_channels y samples_per_channel >= 1 requeridos")
    if len(mux) != n_channels * samples_per_channel:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La senal multiplexada tiene longitud incorrecta")
    channels: List[List[float]] = [[] for _ in range(n_channels)]
    for frame in range(samples_per_channel):
        for ch in range(n_channels):
            channels[ch].append(float(mux[frame * n_channels + ch]))
    return channels


# moved from ui/fdm_spectrum_plots.py on 2026-12-19 (SIG-GAP-03)
@fail_closed
def fdm_band_layout(channels):
    """Occupied bands and pairwise overlaps for the FDM renderers.

    ``channels`` are ``(name, f_c, B, ...)`` with B the one-sided message
    bandwidth; bands come from
    :func:`fdm_occupied_band` so the plot always
    agrees with :func:`check_fdm_spectral_overlap`. Returns
    ``(bands, overlaps)`` with ``bands = [(name, lo, hi, f_c)]`` and
    ``overlaps = [(lo, hi)]`` for every intersecting pair (all pairs, not
    only adjacent ones). Non-finite or non-positive B entries are skipped.
    """
    bands = []
    for ch in channels:
        name, fc, bw = ch[0], ch[1], ch[2]
        if not (_finite(fc) and _finite(bw)) or bw <= 0:
            continue
        lo, hi = fdm_occupied_band(float(fc), float(bw))
        bands.append((str(name), lo, hi, float(fc)))
    overlaps = []
    for a in range(len(bands)):
        for b in range(a + 1, len(bands)):
            lo = max(bands[a][1], bands[b][1])
            hi = min(bands[a][2], bands[b][2])
            if hi > lo:
                overlaps.append((lo, hi))
    return bands, overlaps


def _finite(value) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def fdm_evaluation_rate_hz(channels, oversampling: float = 1.25) -> float:
    """Sampling rate at which an FDM plan is checked so that only the band
    overlaps decide the verdict: ``oversampling`` × 2·max(f_c + B) (above the
    Nyquist rate of the highest occupied frequency). 2026-12-20, SIG-GAP-03:
    the FDM tab computed 2.5·max(f_c + B) itself."""
    tops = [float(c.carrier_hz) + float(c.bandwidth_hz) for c in channels]
    if not tops or not all(math.isfinite(t) for t in tops) or max(tops) <= 0.0:
        raise ValueError("need channels with finite f_c + B > 0")
    if not (math.isfinite(oversampling) and oversampling > 1.0):
        raise ValueError("oversampling must be > 1")
    return oversampling * 2.0 * max(tops)
