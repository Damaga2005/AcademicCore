# SPDX-License-Identifier: MIT
"""F around the unit circle of H(z): frames for the §19.3 animation.

For each normalised frequency F, the point z = e^{j2πF} on the unit circle,
H(z) evaluated by the engine (``TransferFunctionZ.evaluate_z``), its magnitude
in dB and phase, and the distances from z to every zero and pole (the
geometric reading |H| = |g|·Π|z−z_i| / Π|z−p_k|, drawn as vectors).
"""
from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.transfer_function import TransferFunctionZ
from .errors import engine_entry


@dataclass(frozen=True)
class UnitCircleFrame:
    F: float
    z: complex
    H: complex
    mag_db: float
    phase_rad: float
    zero_distances: Tuple[float, ...]
    pole_distances: Tuple[float, ...]


@dataclass(frozen=True)
class UnitCircleSweep:
    zeros: Tuple[complex, ...]
    poles: Tuple[complex, ...]
    frames: Tuple[UnitCircleFrame, ...]


@engine_entry
def unit_circle_sweep(b: Sequence[float], a: Sequence[float], n_frames: int = 61,
                      whole: bool = False) -> UnitCircleSweep:
    """Frames for F in [0, 0.5] (or [0, 1) with ``whole``)."""
    if n_frames < 2:
        raise SignalsError(SignalsStatus.INVALID, "Se necesitan al menos 2 fotogramas")
    if any(not math.isfinite(float(v)) for v in list(b) + list(a)):
        raise SignalsError(SignalsStatus.INVALID, "Coeficientes no finitos")
    tf = TransferFunctionZ(b=list(b), a=list(a))
    zeros, poles = tuple(tf.zeros()), tuple(tf.poles())
    span = 1.0 if whole else 0.5
    frames = []
    for k in range(n_frames):
        F = span * k / (n_frames if whole else n_frames - 1)
        z = cmath.exp(2j * math.pi * F)
        H = tf.evaluate_z(z)
        mag = abs(H)
        frames.append(UnitCircleFrame(
            F=F, z=z, H=H,
            mag_db=20.0 * math.log10(mag) if mag > 0 and math.isfinite(mag) else float("-inf") if mag == 0 else float("inf"),
            phase_rad=cmath.phase(H) if math.isfinite(mag) else float("nan"),
            zero_distances=tuple(abs(z - q) for q in zeros),
            pole_distances=tuple(abs(z - p) for p in poles)))
    return UnitCircleSweep(zeros=zeros, poles=poles, frames=tuple(frames))
