"""Same-frequency sinusoids as phasors.

a cos(w t) + b sin(w t) = C cos(w t + theta), with C = sqrt(a^2 + b^2) and
theta = atan2(-b, a) in (-pi, pi]. Several terms of the same frequency add as
phasors a - j b. Added 2026-12-19 so the engine, not the test, rewrites the
statement's sum in the asked form C cos(w t + theta) (rule 11).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Iterable, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from .errors import engine_entry


@dataclass(frozen=True)
class CosineForm:
    """C cos(w t + theta)."""

    amplitude: float
    phase_rad: float


@engine_entry
def cosine_form(terms: Iterable[Tuple[str, float, float]]) -> CosineForm:
    """Reduce sum(A_i * wave_i(w t + phi_i)) to C cos(w t + theta).

    ``terms``: (wave, A, phi) with wave "cos" or "sin". sin(x) = cos(x - pi/2).
    Raises when the sum is identically zero (theta undefined).
    """
    total = 0j
    n = 0
    for wave, amp, phi in terms:
        if wave not in ("cos", "sin"):
            raise SignalsError(SignalsStatus.INVALID, "wave must be 'cos' or 'sin'")
        a = float(amp)
        ph = float(phi)
        if not (math.isfinite(a) and math.isfinite(ph)):
            raise SignalsError(SignalsStatus.INVALID, "amplitudes and phases must be finite")
        if wave == "sin":
            ph -= math.pi / 2.0
        total += a * cmath.exp(1j * ph)
        n += 1
    if n == 0:
        raise SignalsError(SignalsStatus.INVALID, "at least one term is required")
    scale = max(1.0, max(abs(total.real), abs(total.imag)))
    if abs(total) <= 1e-12 * scale:
        raise SignalsError(SignalsStatus.DIVERGENT, "the sum is identically zero: phase undefined")
    return CosineForm(amplitude=abs(total), phase_rad=cmath.phase(total))
