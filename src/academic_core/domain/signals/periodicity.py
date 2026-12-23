# SPDX-License-Identifier: MIT
"""Periodicity of discrete sequences and common fundamental of spectral lines.

Added 2026-12-19 for the Rule 11 audit, so that exam tests that ask for a
fundamental period or frequency get it from the engine instead of checking
candidate periods by hand.

* ``fundamental_period_samples(values, max_period)``: smallest N in
  [1, max_period] such that x[n+N] = x[n] over the whole record (within ``tol``),
  or ``None`` if no such N exists. This is a finite check on a finite record: a
  sequence periodic with a period longer than the record, or periodic only
  beyond it, cannot be told apart. ``None`` means "no period up to max_period
  on this record", not a proof of aperiodicity.
* ``common_fundamental_hz(freqs_hz)``: the greatest common divisor of the line
  frequencies (exact rational arithmetic on the decimal values given), i.e. the
  fundamental of a periodic signal with those lines. ``None`` if a frequency is
  not representable as a fraction with denominator <= ``max_denominator`` (an
  incommensurable set has no common fundamental).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional, Sequence

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite


def fundamental_period_samples(values: Sequence[complex], max_period: int, tol: float = 1e-9) -> Optional[int]:
    require_finite("fundamental_period_samples", locals())
    vals = [complex(v) for v in values]
    if int(max_period) != max_period or max_period < 1:
        raise SignalsError(SignalsStatus.INVALID, "max_period must be a positive integer")
    if not vals or not all(math.isfinite(v.real) and math.isfinite(v.imag) for v in vals):
        raise SignalsError(SignalsStatus.INVALID, "values must be a non-empty finite sequence")
    if not tol >= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "tol must be >= 0")
    if 2 * max_period > len(vals):
        raise SignalsError(SignalsStatus.INVALID,
                           "the record must hold at least two periods of the largest candidate (len >= 2*max_period)")
    for N in range(1, int(max_period) + 1):
        if all(abs(vals[n + N] - vals[n]) <= tol for n in range(len(vals) - N)):
            return N
    return None


@dataclass(frozen=True)
class CommonFundamental:
    f0_hz: float
    period_s: float
    harmonic_numbers: tuple


def common_fundamental_hz(freqs_hz: Sequence[float], max_denominator: int = 10**6) -> Optional[CommonFundamental]:
    fs = list(freqs_hz)
    if not fs:
        raise SignalsError(SignalsStatus.INVALID, "at least one frequency is required")
    fr = []
    for f in fs:
        v = float(f)
        if not math.isfinite(v) or v <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "frequencies must be finite and > 0")
        q = Fraction(repr(v)) if "e" not in repr(v) else Fraction(v)
        if q.limit_denominator(max_denominator) != q:
            return None
        fr.append(q)
    num = 0
    den = 1
    for q in fr:
        den = den * q.denominator // math.gcd(den, q.denominator)
    for q in fr:
        num = math.gcd(num, int(q * den))
    f0 = Fraction(num, den)
    return CommonFundamental(f0_hz=float(f0), period_s=float(1 / f0),
                             harmonic_numbers=tuple(int(q / f0) for q in fr))


def time_unit_from_fundamental(f0_hz: float, period_in_units: float) -> float:
    """Value of the statement's time unit T when the period is ``period_in_units`` * T
    and the measured fundamental is f0: T = 1 / (f0 * period_in_units)."""
    f0 = float(f0_hz)
    p = float(period_in_units)
    if not (math.isfinite(f0) and f0 > 0.0 and math.isfinite(p) and p > 0.0):
        raise SignalsError(SignalsStatus.INVALID, "f0 and period_in_units must be finite and > 0")
    return 1.0 / (f0 * p)
