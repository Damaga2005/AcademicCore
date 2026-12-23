"""Inverse DTFT of a spectrum given as magnitude and angle over one period.

x[n] = (1/2pi) * integral over one period of X(e^{jW}) e^{jWn} dW, evaluated with the
rectangle rule on ``samples`` equispaced points of [W0, W0 + 2pi).  For a spectrum
that is a trigonometric polynomial of degree < samples - |n| (any finite-length x[n])
the rule is exact apart from rounding: sum_k e^{j2pi k m / S} = 0 for 0 < |m| < S.
For other spectra it is an approximation (aliasing of x[n +- S]); the report keeps
the sample count so the caller can see what was used.

Statements usually draw |X| and the angle separately: ``inverse_dtft_polar`` takes
both as callables (the angle may be drawn wrapped; e^{j angle} does not care).

(SignalsLab, cierre regla 11, 2026-12-19: MIT 6.003 S10 Q5.)
"""

from __future__ import annotations

import cmath
import math
from typing import Callable, Dict, Iterable

from academic_core.domain.signals.errors import SignalsError, SignalsStatus


def inverse_dtft(spectrum: Callable[[float], complex], n_values: Iterable[int],
                 samples: int = 4096, omega_start: float = 0.0) -> Dict[int, complex]:
    if int(samples) != samples or samples < 2:
        raise SignalsError(SignalsStatus.INVALID, "samples must be an integer >= 2")
    w0 = float(omega_start)
    if not math.isfinite(w0):
        raise SignalsError(SignalsStatus.INVALID, "omega_start must be finite")
    S = int(samples)
    step = 2.0 * math.pi / S
    grid = [w0 + k * step for k in range(S)]
    vals = []
    for w in grid:
        v = complex(spectrum(w))
        if not (math.isfinite(v.real) and math.isfinite(v.imag)):
            raise SignalsError(SignalsStatus.INVALID, f"spectrum not finite at W={w}")
        vals.append(v)
    out: Dict[int, complex] = {}
    for n in n_values:
        if int(n) != n:
            raise SignalsError(SignalsStatus.INVALID, "n must be integer")
        n = int(n)
        if abs(n) >= S // 2:
            raise SignalsError(SignalsStatus.INVALID, "|n| must be < samples/2 (aliasing)")
        acc = sum(v * cmath.exp(1j * w * n) for v, w in zip(vals, grid))
        out[n] = acc / S
    return out


def inverse_dtft_polar(magnitude: Callable[[float], float], angle: Callable[[float], float],
                       n_values: Iterable[int], samples: int = 4096,
                       omega_start: float = 0.0) -> Dict[int, complex]:
    """Inverse DTFT of X = |X| e^{j angle}, both read off the statement's plots."""
    return inverse_dtft(lambda w: magnitude(w) * cmath.exp(1j * angle(w)), n_values,
                        samples=samples, omega_start=omega_start)
