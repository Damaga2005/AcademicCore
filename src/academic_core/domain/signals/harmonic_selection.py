"""Selecting one spectral line of a periodic signal with h(t) = Pi(t/Tr) cos(2 pi fh t).

H(f) = (Tr/2) [sinc(Tr (f - fh)) + sinc(Tr (f + fh))].  The lobe centred on +fh has
nulls at fh + l/Tr (l != 0) and the one on -fh at -fh + l/Tr.  To keep the line at
``keep_hz`` and null every other line present (both signs), take fh = keep_hz and
1/Tr = gcd of |f - keep_hz| and f + keep_hz over the other lines f (H is even,
so a null at f needs both lobes null there): every other line then sits on a null of the +fh lobe
and, symmetrically, of the -fh lobe.  That is the shortest Tr (widest main lobe)
that does it; any 1/Tr that divides the gcd also works (the report lists it as the
admissible family).  The gain at the kept line is H(keep) = Tr/2 [1 + sinc(2 Tr keep)] = Tr/2 (the gcd
divides 2 keep, so the second sinc vanishes).

(SignalsLab, cierre regla 11, 2026-12-19: UPC final 10-1-2020 Ej1.4.)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from academic_core.domain.signals.errors import SignalsError, SignalsStatus


@dataclass(frozen=True)
class HarmonicSelectorDesign:
    fh_hz: float
    Tr_s: float
    gain_at_kept: float
    note: str


def _gcd_frac(values) -> Fraction:
    g = Fraction(0)
    for v in values:
        a, b = g, v
        while b:
            a, b = b, a - b * math.floor(a / b)
        g = a
    return g


def modulated_rect_harmonic_selector(present_freqs_hz: Sequence[float], keep_hz: float,
                                     max_denominator: int = 10**6) -> HarmonicSelectorDesign:
    keep = float(keep_hz)
    if not math.isfinite(keep) or keep <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "keep_hz must be finite and > 0")
    freqs = []
    for f in present_freqs_hz:
        f = float(f)
        if not math.isfinite(f) or f <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "present frequencies must be finite and > 0")
        freqs.append(f)
    if not any(abs(f - keep) <= 1e-9 * keep for f in freqs):
        raise SignalsError(SignalsStatus.INVALID, "keep_hz must be one of the present lines")
    dists = []
    for f in freqs:
        if abs(f - keep) <= 1e-9 * keep:
            continue  # the kept line (and its mirror -keep) must not be nulled
        # H is even: a null at f needs both lobes null there, Tr(f-fh) and Tr(f+fh) integers
        dists.append(Fraction(abs(f - keep)).limit_denominator(max_denominator))
        dists.append(Fraction(f + keep).limit_denominator(max_denominator))
    if not dists:
        raise SignalsError(SignalsStatus.NOT_FOUND, "no other line to remove")
    g = _gcd_frac(dists)
    if g <= 0:
        raise SignalsError(SignalsStatus.NOT_FOUND, "lines are not commensurate")
    Tr = 1.0 / float(g)
    # g divides both f - keep and f + keep, hence 2 keep: sinc(2 Tr keep) = 0 and
    # H(keep) = Tr/2 [sinc(0) + sinc(2 Tr keep)] = Tr/2 exactly.
    gain = 0.5 * Tr
    return HarmonicSelectorDesign(
        fh_hz=keep, Tr_s=Tr, gain_at_kept=gain,
        note=f"fh = {keep} Hz, 1/Tr = {float(g)} Hz; any 1/Tr dividing {float(g)} Hz also nulls the other lines",
    )
