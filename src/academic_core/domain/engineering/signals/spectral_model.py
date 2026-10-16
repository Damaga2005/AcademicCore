"""Analytical spectral models for windowed sinusoids (SS-12).

Provides the exact closed-form DTFT with Dirichlet kernel and leakage,
and DFT bin evaluation without numerical FFT.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union

from academic_core.domain.engineering.signals.backend import backend
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus


def dirichlet_kernel(F: float, L: int, causal: bool = True) -> complex:
    """Dirichlet kernel P_L(F) = sin(pi*L*F) / sin(pi*F) * e^{-j*pi*(L-1)*F if causal else 1}."""
    if L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Length L must be positive")
    sin_denom = math.sin(math.pi * F)
    sin_num = math.sin(math.pi * L * F)

    if abs(sin_denom) < 1e-12:
        # L'Hopital limit as F -> integer: L * cos(pi*L*k) / cos(pi*k) = L * (-1)^{(L-1)*k}
        k = round(F)
        val_mag = float(L) if ((L - 1) * k) % 2 == 0 else -float(L)
    else:
        val_mag = sin_num / sin_denom

    if causal and L > 1:
        phase = -math.pi * (L - 1) * F
        return val_mag * cmath.exp(complex(0.0, phase))
    return complex(val_mag, 0.0)


@dataclass(frozen=True)
class SinusoidComponent:
    """Parameters of a single sinusoidal tone."""

    amplitude: float
    F: float  # normalized frequency in [0, 0.5]
    phase: float = 0.0


def evaluate_windowed_sinusoids_dtft(
    components: List[SinusoidComponent],
    L: int,
    F_grid: List[float],
    causal: bool = True,
) -> List[complex]:
    """Calculate exact continuous DTFT of sum of sinusoids windowed with rectangular p_L[n]."""
    out = []
    for F in F_grid:
        total = 0.0 + 0.0j
        for comp in components:
            A = comp.amplitude
            F0 = comp.F
            phi = comp.phase
            # X(F) = A/2 * [ e^{j*phi}*P_L(F - F0) + e^{-j*phi}*P_L(F + F0) ]
            pos = dirichlet_kernel(F - F0, L, causal=causal) * cmath.exp(complex(0.0, phi))
            neg = dirichlet_kernel(F + F0, L, causal=causal) * cmath.exp(complex(0.0, -phi))
            total += (A / 2.0) * (pos + neg)
        out.append(total)
    return out


def evaluate_windowed_sinusoids_dft(
    components: List[SinusoidComponent],
    L: int,
    N: int,
    causal: bool = True,
) -> List[complex]:
    """Evaluate exact DFT bins X[k] = X(F)|_{F = k/N}."""
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "N must be positive")
    F_bins = [k / float(N) for k in range(N)]
    return evaluate_windowed_sinusoids_dtft(components, L, F_bins, causal=causal)
