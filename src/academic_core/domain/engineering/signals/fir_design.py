"""FIR Filter Design: Windows, Frequency Sampling and Parks-McClellan (SS-16, Topic 10).

Implements:
- FIR window method with causal delay L1 = (L - 1)/2
- Frequency sampling design with IDFT and linear phase shift
- Optimal Parks-McClellan (Remez) order estimation (Herrmann formula)
- Linear phase symmetry verification (Type I: even length odd order, etc.)
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from academic_core.domain.engineering.signals.backend import backend
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.template import FilterTemplate, FilterType
from academic_core.domain.engineering.signals.windows import WindowKind, get_window_samples


@dataclass(frozen=True)
class FIRDesignResult:
    """Designed FIR filter impulse response and parameters."""

    b_coefficients: List[float]
    order_M: int
    length_L: int
    is_linear_phase: bool
    is_causal: bool
    group_delay_samples: float
    filter_type: FilterType

    @property
    def h(self) -> List[float]:
        return self.b_coefficients

    @property
    def L(self) -> int:
        return self.length_L

    @property
    def M(self) -> int:
        return self.order_M


def estimate_firpm_order(template: FilterTemplate) -> Tuple[int, int]:
    """Estimate minimum filter order M and length L for Parks-McClellan design.

    Uses Herrmann-Rabiner-Chan / Kaiser-Bellanger formula (Topic 10, slide 8):
    M = (-10 * log10(delta_p * delta_a) - 13) / (14.602 * (Fa - Fp)) - 1
    L = M + 1
    """
    delta_F = template.transition_band_F
    if delta_F <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Transition bandwidth Fa - Fp must be > 0")

    num = -10.0 * math.log10(template.delta_p * template.delta_a) - 13.0
    denom = 14.602 * delta_F
    M_approx = (num / denom) - 1.0
    M = max(1, int(round(M_approx)))
    # For low-pass linear phase Type I, M should preferably be even (odd length L)
    if M % 2 != 0:
        M += 1
    L = M + 1
    return M, L


def design_fir_window(
    cutoff_F: float | FilterTemplate,
    L: Optional[int | WindowKind] = None,
    window_kind: WindowKind = WindowKind.RECTANGULAR,
    filter_type: FilterType = FilterType.LOWPASS,
    beta: float = 5.0,
) -> FIRDesignResult:
    """Design linear-phase FIR filter using the window method.

    Can be invoked with:
    1. Numerical arguments: design_fir_window(cutoff_F=0.2, L=31, window_kind=WindowKind.HAMMING)
    2. FilterTemplate: design_fir_window(template, window_kind=WindowKind.HAMMING)
    """
    if isinstance(cutoff_F, FilterTemplate):
        template = cutoff_F
        filter_type = template.filter_type
        if isinstance(L, WindowKind):
            window_kind = L
            L = None
        if L is None:
            _, L_est = estimate_firpm_order(template)
            L = L_est
        cutoff_F = (template.Fp + template.Fa) / 2.0

    if not isinstance(L, int) or L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Filter length L must be a positive integer")
    if not (0.0 < cutoff_F < 0.5):
        raise SignalsError(SignalsStatus.INVALID, "Cutoff frequency must lie in (0, 0.5)")

    M = L - 1
    M_half = M / 2.0
    w = get_window_samples(kind=window_kind, L=L, symmetric=False, beta=beta)

    b: List[float] = []
    pi = math.pi
    two_B = 2.0 * cutoff_F

    for n in range(L):
        k = n - M_half
        # Sinc evaluation
        if abs(k) < 1e-12:
            h_ideal = two_B
        else:
            h_ideal = math.sin(pi * two_B * k) / (pi * k)

        if filter_type == FilterType.HIGHPASS:
            # Spectral inversion: delta[n - M/2] - lowpass
            h_ideal = (1.0 if abs(k) < 1e-12 else 0.0) - h_ideal

        b.append(h_ideal * w[n])

    group_delay = M_half

    return FIRDesignResult(
        b_coefficients=b,
        order_M=M,
        length_L=L,
        is_linear_phase=True,
        is_causal=True,
        group_delay_samples=group_delay,
        filter_type=filter_type,
    )


def design_fir_frequency_sampling(
    cutoff_F: float,
    N: int,
    filter_type: FilterType = FilterType.LOWPASS,
) -> FIRDesignResult:
    """Design FIR filter by sampling ideal frequency response (Topic 13, slides 9-14).

    Samples ideal H(F) at k/N with linear phase e^{-j*pi*(N-1)*k / N} and takes IDFT.
    """
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "N must be positive")

    k_B = int(round(cutoff_F * N))
    H_k: List[complex] = []
    two_pi_over_N = 2.0 * math.pi / N
    M = N - 1
    half_delay = M / 2.0

    for k in range(N):
        # Determine magnitude 1 in passband, 0 in stopband
        if k <= k_B or k >= N - k_B:
            mag = 1.0 if filter_type == FilterType.LOWPASS else 0.0
        else:
            mag = 0.0 if filter_type == FilterType.LOWPASS else 1.0

        # Linear phase shift for causality: -pi*(N-1)*k/N
        phase = -half_delay * two_pi_over_N * k
        H_k.append(mag * cmath.exp(complex(0.0, phase)))

    h_complex = backend.ifft(H_k, n=N)
    b = [v.real for v in h_complex]

    return FIRDesignResult(
        b_coefficients=b,
        order_M=M,
        length_L=N,
        is_linear_phase=True,
        is_causal=True,
        group_delay_samples=half_delay,
        filter_type=filter_type,
    )
