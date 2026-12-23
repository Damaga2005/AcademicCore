"""Line (Dirac) spectra of continuous-time sums of sinusoids.

A periodic or almost-periodic signal x(t) = sum_k c_k e^{j 2 pi f_k t} has
X(f) = sum_k c_k delta(f - f_k). This module keeps the two-sided lines
{f_k: c_k} exactly (frequencies and coefficients as Fractions / complex
built from the statement's decimal values) and supports the operations exam
problems chain: product of signals (convolution of lines), ideal low-pass
filtering, the DC value, the average power (Parseval, sum |c_k|^2) and the
largest ideal low-pass bandwidth that keeps only the DC line.

Added in the 2026-12-19 rule-11 pass (ES-20, DTMF detector).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, Iterable, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

_TOL = 1e-12


def _frac(v) -> Fraction:
    if isinstance(v, Fraction):
        return v
    if isinstance(v, (int, float, str)):
        if isinstance(v, float) and not math.isfinite(v):
            raise SignalsError(SignalsStatus.INVALID, "frequency must be finite")
        return Fraction(str(v))
    raise SignalsError(SignalsStatus.INVALID, f"unsupported frequency type {type(v).__name__}")


@dataclass(frozen=True)
class LineSpectrum:
    """Two-sided lines: frequency (Hz, Fraction) -> complex coefficient."""

    lines: Tuple[Tuple[Fraction, complex], ...]

    @staticmethod
    def _build(d: Dict[Fraction, complex]) -> "LineSpectrum":
        return LineSpectrum(tuple(sorted((f, c) for f, c in d.items() if abs(c) > _TOL)))

    @classmethod
    @engine_entry
    def from_tones(cls, tones: Iterable[Tuple[float, float, str]]) -> "LineSpectrum":
        """``(A, f, 'cos' | 'sin')`` terms as written; a constant c is ``(c, 0, 'cos')``.

        A cos(2 pi f t) -> A/2 at +-f; A sin(2 pi f t) -> A/(2j) at +f, -A/(2j) at -f.
        """
        d: Dict[Fraction, complex] = {}
        for A, f, kind in tones:
            if kind not in ("cos", "sin"):
                raise SignalsError(SignalsStatus.INVALID, f"tone kind must be 'cos' or 'sin', got {kind!r}")
            fq = _frac(f)
            A = complex(A)
            if fq == 0:
                if kind == "cos":
                    d[fq] = d.get(fq, 0j) + A
                continue
            if kind == "cos":
                pos, neg = A / 2, A / 2
            else:
                pos, neg = A / 2j, -A / 2j
            d[fq] = d.get(fq, 0j) + pos
            d[-fq] = d.get(-fq, 0j) + neg
        return cls._build(d)

    def times(self, other: "LineSpectrum") -> "LineSpectrum":
        """Spectrum of the product x(t) y(t): convolution of the line sets."""
        d: Dict[Fraction, complex] = {}
        for f1, c1 in self.lines:
            for f2, c2 in other.lines:
                d[f1 + f2] = d.get(f1 + f2, 0j) + c1 * c2
        return self._build(d)

    def lowpass(self, bandwidth_hz) -> "LineSpectrum":
        """Ideal low-pass H(f) = Pi(f / 2B): keeps |f| < B. A line exactly at
        |f| = B is on the discontinuity: INVALID (response undefined)."""
        B = _frac(bandwidth_hz)
        if B <= 0:
            raise SignalsError(SignalsStatus.INVALID, "bandwidth must be positive")
        if any(abs(f) == B for f, _ in self.lines):
            raise SignalsError(SignalsStatus.INVALID, "a line lies on the filter edge |f| = B")
        # '<' vs '<=' is equivalent here: a line at |f| = B was rejected above.
        return self._build({f: c for f, c in self.lines if abs(f) < B})

    def coefficient_at(self, f) -> complex:
        fq = _frac(f)
        for g, c in self.lines:
            if g == fq:
                return c
        return 0j

    @property
    def dc(self) -> complex:
        return self.coefficient_at(0)

    @property
    def average_power(self) -> float:
        """Parseval for line spectra: P = sum |c_k|^2."""
        return float(sum(abs(c) ** 2 for _, c in self.lines))

    def max_dc_only_lowpass_bandwidth(self) -> Fraction:
        """Supremum of the ideal low-pass bandwidths B for which only the DC
        line survives: the smallest positive line frequency (open bound,
        B < returned value). EMPTY if there is no DC line to keep."""
        if self.dc == 0:
            raise SignalsError(SignalsStatus.EMPTY, "no DC line: the output cannot be a nonzero constant")
        pos = [f for f, _ in self.lines if f > 0]
        if not pos:
            raise SignalsError(SignalsStatus.INVALID, "only a DC line: any bandwidth keeps it alone")
        return min(pos)

    def dc_only(self) -> "LineSpectrum":
        """Output of any ideal low-pass with 0 < B < ``max_dc_only_lowpass_bandwidth()``:
        only the DC line remains."""
        self.max_dc_only_lowpass_bandwidth()  # validates: DC present, other lines exist
        return self._build({Fraction(0): self.dc})

    @fail_closed
    def value_at(self, t: float) -> complex:
        require_finite("value_at", locals())
        return sum(c * cmath.exp(2j * math.pi * float(f) * t) for f, c in self.lines)
