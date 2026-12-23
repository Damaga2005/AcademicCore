"""Exact consequences of Fourier-series theorems that hold for *every* signal.

Two exam tasks ask for statements that are not about one instance:

* ``harmonics_from_shift_symmetry``: from a symmetry ``x(t - s*T0) = sign * x(t)``
  the shift theorem gives ``a_k * e^{-j 2 pi k s} = sign * a_k`` for every k, so
  ``a_k = 0`` whenever ``e^{-j 2 pi k s} != sign``.  With ``s = p/q`` rational the
  condition depends only on ``k mod q`` and is decided exactly with Fractions
  (no sampling, no chosen instance): the result holds for every x with that
  symmetry.
* ``parseval_series_sum``: Parseval's theorem ``P_x = sum_k |a_k|^2`` turns a
  signal whose coefficients satisfy ``|a_k|^2 = C * g(k)`` into the value of
  ``sum_k g(k)`` = ``P_x / C``.  P_x is integrated in time (composite Simpson);
  C is measured from computed coefficients and the proportionality is checked
  on several harmonics; if it does not hold, the function fails closed.

GATE EC 2026 Q37 (half-wave antisymmetry) and TU Delft Q3 (sum 1/(1+k^2)) are
the exam cases that motivated this module (Rule 11 audit, 2026-12-19).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed


@dataclass(frozen=True)
class ShiftSymmetryHarmonics:
    modulus: int
    nonzero_residues: Tuple[int, ...]
    zero_residues: Tuple[int, ...]

    def forced_zero(self, k: int) -> bool:
        return (k % self.modulus) in self.zero_residues


@fail_closed
def harmonics_from_shift_symmetry(shift_fraction, sign: int) -> ShiftSymmetryHarmonics:
    """Harmonics forced to zero by ``x(t - shift_fraction*T0) = sign * x(t)``."""
    require_finite("harmonics_from_shift_symmetry", locals())
    if sign not in (1, -1):
        raise SignalsError(SignalsStatus.INVALID, "sign must be +1 or -1")
    s = Fraction(shift_fraction)
    q = s.denominator
    target = Fraction(0) if sign == 1 else Fraction(1, 2)
    nonzero, zero = [], []
    for r in range(q):
        # e^{-j 2 pi r s} == sign  <=>  r*s mod 1 == target
        (nonzero if (r * s) % 1 == target else zero).append(r)
    return ShiftSymmetryHarmonics(q, tuple(nonzero), tuple(zero))


@dataclass(frozen=True)
class ParsevalSeriesSum:
    value: float
    power: float
    scale: float


def _simpson(f: Callable[[float], complex], a: float, b: float, n: int) -> complex:
    if n % 2:
        n += 1
    h = (b - a) / n
    acc = f(a) + f(b)
    for i in range(1, n):
        acc += (4 if i % 2 else 2) * f(a + i * h)
    return acc * h / 3.0


def parseval_series_sum(
    x: Callable[[float], float],
    period: float,
    term: Callable[[int], float],
    t_start: float = 0.0,
    check_harmonics: int = 6,
    intervals: int = 20000,
    rel_tol: float = 1e-6,
) -> ParsevalSeriesSum:
    """Value of ``sum_k term(k)`` for a signal with ``|a_k|^2 proportional to term(k)``.

    ``x`` is evaluated only inside ``[t_start, t_start + period]`` (one period
    of the statement), so a jump at the period boundary does not degrade the
    integration.
    """
    if period <= 0:
        raise SignalsError(SignalsStatus.INVALID, "period must be positive")
    a, b = t_start, t_start + period
    power = _simpson(lambda t: x(t) ** 2, a, b, intervals).real / period
    ratios = []
    for k in range(check_harmonics + 1):
        ak = _simpson(lambda t: x(t) * cmath.exp(-2j * math.pi * k * t / period), a, b, intervals) / period
        g = term(k)
        if g == 0:
            raise SignalsError(SignalsStatus.INVALID, "term(k) must be non-zero on the checked harmonics")
        ratios.append(abs(ak) ** 2 / g)
    scale = ratios[0]
    if scale <= 0 or any(abs(r - scale) > rel_tol * scale for r in ratios):
        raise SignalsError(
            SignalsStatus.NOT_FOUND, "|a_k|^2 is not proportional to term(k): Parseval does not give this sum"
        )
    return ParsevalSeriesSum(power / scale, power, scale)
