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
from enum import Enum
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.conv import sinc
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.template import FilterTemplate, FilterType, require_single_band
from academic_core.domain.signals.windows import WindowKind, get_window_samples
from academic_core.domain.signals.errors import require_finite
from academic_core.domain.signals.errors import require_member
from .errors import fail_closed


class FIRLinearPhaseType(str, Enum):
    """Linear phase FIR filter classification (Types I, II, III, IV)."""

    TYPE_I = "TYPE_I"  # Symmetric, Odd Length L (Even Order M)
    TYPE_II = "TYPE_II"  # Symmetric, Even Length L (Odd Order M)
    TYPE_III = "TYPE_III"  # Antisymmetric, Odd Length L (Even Order M)
    TYPE_IV = "TYPE_IV"  # Antisymmetric, Even Length L (Odd Order M)
    NON_LINEAR = "NON_LINEAR"


@dataclass(frozen=True)
class FIRLinearPhaseReport:
    """Detailed symmetry, delay, and filter suitability for linear-phase FIR."""

    phase_type: FIRLinearPhaseType
    is_linear_phase: bool
    is_symmetric: bool
    is_antisymmetric: bool
    length_L: int
    order_M: int
    group_delay_samples: float
    has_mandatory_zero_at_pi: bool  # z = -1 (omega = pi)
    has_mandatory_zero_at_zero: bool  # z = 1 (omega = 0)
    can_be_lowpass: bool
    can_be_highpass: bool
    can_be_bandpass: bool
    can_be_bandstop: bool
    can_be_differentiator_hilbert: bool
    description: str


def classify_fir_linear_phase(h: Sequence[float], tol: float = 1e-5) -> FIRLinearPhaseReport:
    """Classify FIR filter linear phase type (I, II, III, IV) and determine filter suitabilities.

    - Type I: Symmetric, Odd L. No forced zeros. Suitable for Lowpass, Highpass, Bandpass, Bandstop.
    - Type II: Symmetric, Even L. Forced zero at z = -1 (pi). Never Highpass or Bandstop.
    - Type III: Antisymmetric, Odd L. Forced zeros at z = 1 (0) and z = -1 (pi). Only Bandpass / Differentiator.
    - Type IV: Antisymmetric, Even L. Forced zero at z = 1 (0). Never Lowpass or Bandstop.
    """
    require_finite("classify_fir_linear_phase", locals())
    L = len(h)
    if L == 0:
        raise SignalsError(SignalsStatus.EMPTY, "FIR impulse response cannot be empty")
    M = L - 1
    tau = M / 2.0

    # Symmetry checks
    even_diff = max(abs(h[n] - h[L - 1 - n]) for n in range(L))
    odd_diff = max(abs(h[n] + h[L - 1 - n]) for n in range(L))

    is_even = even_diff < tol
    is_odd = odd_diff < tol
    is_L_odd = (L % 2 != 0)

    if is_even:
        if is_L_odd:
            p_type = FIRLinearPhaseType.TYPE_I
            zero_pi = False
            zero_zero = False
            can_lp = True
            can_hp = True
            can_bp = True
            can_bs = True
            can_diff = False
            desc = "Tipo I: Simétrico con longitud impar L. Sin ceros obligados. Apto para paso bajo, paso alto, paso banda y banda eliminada."
        else:
            p_type = FIRLinearPhaseType.TYPE_II
            zero_pi = True
            zero_zero = False
            can_lp = True
            can_hp = False
            can_bp = True
            can_bs = False
            can_diff = False
            desc = "Tipo II: Simétrico con longitud par L. Cero obligatorio en z = -1 (omega = pi). Incompatible con paso alto y banda eliminada."
        is_lp = True
    elif is_odd:
        if is_L_odd:
            p_type = FIRLinearPhaseType.TYPE_III
            zero_pi = True
            zero_zero = True
            can_lp = False
            can_hp = False
            can_bp = True
            can_bs = False
            can_diff = True
            desc = "Tipo III: Antisimétrico con longitud impar L. Ceros obligatorios en z = 1 (0) y z = -1 (pi). Apto para paso banda y diferenciadores."
        else:
            p_type = FIRLinearPhaseType.TYPE_IV
            zero_pi = False
            zero_zero = True
            can_lp = False
            can_hp = True
            can_bp = True
            can_bs = False
            can_diff = True
            desc = "Tipo IV: Antisimétrico con longitud par L. Cero obligatorio en z = 1 (omega = 0). Incompatible con paso bajo y banda eliminada."
        is_lp = True
    else:
        p_type = FIRLinearPhaseType.NON_LINEAR
        zero_pi = False
        zero_zero = False
        can_lp = False
        can_hp = False
        can_bp = False
        can_bs = False
        can_diff = False
        desc = "No es de fase lineal: la respuesta no presenta simetría par ni impar."
        is_lp = False

    return FIRLinearPhaseReport(
        phase_type=p_type,
        is_linear_phase=is_lp,
        is_symmetric=is_even,
        is_antisymmetric=is_odd,
        length_L=L,
        order_M=M,
        group_delay_samples=tau,
        has_mandatory_zero_at_pi=zero_pi,
        has_mandatory_zero_at_zero=zero_zero,
        can_be_lowpass=can_lp,
        can_be_highpass=can_hp,
        can_be_bandpass=can_bp,
        can_be_bandstop=can_bs,
        can_be_differentiator_hilbert=can_diff,
        description=desc,
    )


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
    require_single_band(template)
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


@fail_closed
def design_fir_window(
    cutoff_F: float | Tuple[float, float] | FilterTemplate,
    L: Optional[int | WindowKind] = None,
    window_kind: WindowKind = WindowKind.RECTANGULAR,
    filter_type: FilterType = FilterType.LOWPASS,
    beta: float = 5.0,
) -> FIRDesignResult:
    """Design linear-phase FIR filter using the window method.

    Can be invoked with:
    1. Numerical arguments: design_fir_window(cutoff_F=0.2, L=31, window_kind=WindowKind.HAMMING)
    2. FilterTemplate: design_fir_window(template, window_kind=WindowKind.HAMMING)
    3. Band filters: design_fir_window((0.2, 0.3), 31, window_kind, FilterType.BANDPASS / BANDSTOP)

    BANDPASS and BANDSTOP need the two cut-offs (F1, F2) and are not designed from a template: until
    2026-12-22 they returned the low-pass taps labelled with the requested type.
    """
    require_finite("design_fir_window", locals())
    require_member(filter_type, FilterType, "filter_type")
    band = (FilterType.BANDPASS, FilterType.BANDSTOP)
    if isinstance(cutoff_F, FilterTemplate):
        template = cutoff_F
        filter_type = template.filter_type
        if filter_type in band:
            raise SignalsError(SignalsStatus.INVALID,
                               "Band filters need two cut-offs: design_fir_window((F1, F2), L, window, type)")
        if isinstance(L, WindowKind):
            window_kind = L
            L = None
        if L is None:
            _, L_est = estimate_firpm_order(template)
            L = L_est
        cutoff_F = (template.Fp + template.Fa) / 2.0

    if not isinstance(L, int) or L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Filter length L must be a positive integer")
    if filter_type == FilterType.HIGHPASS and L % 2 == 0:
        raise SignalsError(
            SignalsStatus.INVALID,
            "Highpass FIR filter requires odd length L (even order M) to avoid mandatory zero at omega=pi (Type II symmetry)",
        )
    if filter_type in band:
        if not (isinstance(cutoff_F, (tuple, list)) and len(cutoff_F) == 2 and 0.0 < cutoff_F[0] < cutoff_F[1] < 0.5):
            raise SignalsError(SignalsStatus.INVALID, "Band filters need cut-offs (F1, F2) with 0 < F1 < F2 < 0.5")
        if filter_type == FilterType.BANDSTOP and L % 2 == 0:
            raise SignalsError(SignalsStatus.INVALID,
                               "Bandstop FIR filter requires odd length L (Type II has a zero at omega=pi)")
    elif isinstance(cutoff_F, (tuple, list)) or not (0.0 < cutoff_F < 0.5):
        raise SignalsError(SignalsStatus.INVALID, "Cutoff frequency must lie in (0, 0.5)")

    M = L - 1
    M_half = M / 2.0
    w = get_window_samples(kind=window_kind, L=L, symmetric=False, beta=beta)

    b: List[float] = []
    edges = [2.0 * f for f in cutoff_F] if filter_type in band else [2.0 * cutoff_F]

    for n in range(L):
        k = n - M_half
        h_ideal = edges[-1] * sinc(edges[-1] * k)
        if filter_type in band:  # low-pass at F2 minus low-pass at F1
            h_ideal -= edges[0] * sinc(edges[0] * k)

        if filter_type in (FilterType.HIGHPASS, FilterType.BANDSTOP):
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


@fail_closed
def design_fir_frequency_sampling(
    cutoff_F: float,
    N: int,
    filter_type: FilterType = FilterType.LOWPASS,
) -> FIRDesignResult:
    """Design FIR filter by sampling ideal frequency response (Topic 13, slides 9-14).

    Samples ideal H(F) at k/N with linear phase e^{-j*pi*(N-1)*k / N} and takes IDFT.
    """
    require_finite("design_fir_frequency_sampling", locals())
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "N must be positive")
    if filter_type not in (FilterType.LOWPASS, FilterType.HIGHPASS):
        raise SignalsError(SignalsStatus.INVALID, "Frequency sampling is implemented for low-pass and high-pass only")
    if filter_type == FilterType.HIGHPASS and N % 2 == 0:
        raise SignalsError(
            SignalsStatus.INVALID,
            "Highpass FIR filter via frequency sampling requires odd length N (even order M) to avoid forced zero at omega=pi (Type II symmetry)",
        )

    k_B = int(round(cutoff_F * N))
    H_k: List[complex] = []
    two_pi_over_N = 2.0 * math.pi / N
    M = N - 1
    half_delay = M / 2.0

    for k in range(N):
        # Determine magnitude 1 in passband, 0 in stopband
        if k <= k_B:  # la mitad superior se rellena despues por simetria conjugada
            mag = 1.0 if filter_type == FilterType.LOWPASS else 0.0
        else:
            mag = 0.0 if filter_type == FilterType.LOWPASS else 1.0

        # Linear phase shift for causality: -pi*(N-1)*k/N
        phase = -half_delay * two_pi_over_N * k
        H_k.append(mag * cmath.exp(complex(0.0, phase)))

    # h real exige H[N-k] = conj(H[k]).  La formula de fase solo lo cumple con N impar; con N par la mitad
    # superior salia con el signo cambiado y la banda de paso quedaba anulada (corregido el 2026-12-22).
    # Con N par, H[N/2] = 0 (simetria de tipo II).
    for k in range(N // 2 + 1, N):
        H_k[k] = H_k[N - k].conjugate()
    if N % 2 == 0:
        H_k[N // 2] = 0j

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
