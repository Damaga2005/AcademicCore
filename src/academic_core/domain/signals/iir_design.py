"""IIR Filter Design: Bilinear Transform, Classical Prototypes, SOS and Direct Form II (SS-17, Topic 11).

Implements:
- Frequency prewarping: Omega = tan(pi * F)
- Minimum order estimation for Butterworth, Chebyshev I/II and Cauer/Elliptic
- Bilinear transformation s -> z mapping left half-plane to unit disc (|p| < 1)
- Second-Order Sections (SOS) decomposition
- Direct Form II filtering algorithm (Sisco Vallverdú's sv_iir_d2)
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.template import FilterTemplate, require_single_band
from academic_core.domain.signals.errors import require_finite


class IIRFamily(str, Enum):
    """Classical IIR filter prototype families."""

    BUTTERWORTH = "BUTTERWORTH"
    CHEBYSHEV_I = "CHEBYSHEV_I"
    CHEBYSHEV_II = "CHEBYSHEV_II"
    CAUER_ELLIPTIC = "CAUER_ELLIPTIC"


@dataclass(frozen=True)
class SOSSection:
    """Second-Order Section b0 + b1*z^{-1} + b2*z^{-2} / (1 + a1*z^{-1} + a2*z^{-2})."""

    b: Tuple[float, float, float]
    a: Tuple[float, float, float]  # a0=1.0, a1, a2


@dataclass(frozen=True)
class IIRDesignResult:
    """Designed IIR filter transfer function in SOS and direct polynomial forms."""

    family: IIRFamily
    order_M: int
    b_poly: List[float]
    a_poly: List[float]
    sos: List[SOSSection]
    poles: List[complex]
    zeros: List[complex]
    is_stable: bool

    @property
    def order(self) -> int:
        return self.order_M

    @property
    def max_pole_modulus(self) -> float:
        """max |p| over the designed poles (the SOS poles); < 1 means stable."""
        if not self.poles:
            raise SignalsError(SignalsStatus.INVALID, "no poles")
        return max(abs(p) for p in self.poles)

    @property
    def direct_form_precision(self):
        """Precision analysis of realising this design in direct form (b, a): see
        :mod:`academic_core.domain.signals.direct_form_precision`."""
        from academic_core.domain.signals.direct_form_precision import analyze_direct_form_precision

        return analyze_direct_form_precision(self.poles)


def estimate_butterworth_order(template: FilterTemplate) -> int:
    """Estimate minimum order M for Butterworth lowpass filter."""
    require_single_band(template)
    omega_p = math.tan(math.pi * template.Fp)
    omega_a = math.tan(math.pi * template.Fa)
    if omega_p <= 0 or omega_a <= omega_p:
        raise SignalsError(SignalsStatus.INVALID, "Invalid prewarped frequencies")

    eps_p = 10.0 ** (template.alpha_p_db / 10.0) - 1.0
    eps_a = 10.0 ** (template.alpha_a_db / 10.0) - 1.0
    if eps_p <= 0 or eps_a <= eps_p:
        raise SignalsError(SignalsStatus.INVALID, "Stopband attenuation must be greater than passband ripple")

    M = math.ceil(math.log10(eps_a / eps_p) / (2.0 * math.log10(omega_a / omega_p)))
    return max(1, int(M))


def estimate_chebyshev1_order(template: FilterTemplate) -> int:
    """Estimate minimum order M for Chebyshev Type I lowpass filter."""
    require_single_band(template)
    omega_p = math.tan(math.pi * template.Fp)
    omega_a = math.tan(math.pi * template.Fa)
    if omega_p <= 0 or omega_a <= omega_p:
        raise SignalsError(SignalsStatus.INVALID, "Invalid prewarped frequencies")

    eps_p = 10.0 ** (template.alpha_p_db / 10.0) - 1.0
    eps_a = 10.0 ** (template.alpha_a_db / 10.0) - 1.0
    if eps_p <= 0 or eps_a <= eps_p:
        raise SignalsError(SignalsStatus.INVALID, "Stopband attenuation must be greater than passband ripple")

    ratio_eps = math.sqrt(eps_a / eps_p)
    ratio_w = omega_a / omega_p

    # acosh(x) = ln(x + sqrt(x^2 - 1))
    num = math.acosh(ratio_eps)
    denom = math.acosh(ratio_w)
    return max(1, int(math.ceil(num / denom)))


def _elliptic_k(k: float) -> float:
    """Complete elliptic integral of the first kind K(k) via Arithmetic-Geometric Mean (AGM)."""
    if k >= 1.0:
        return 1e12
    if k <= 0.0:
        return math.pi / 2.0
    a = 1.0
    b = math.sqrt(max(1e-15, 1.0 - k * k))
    for _ in range(12):
        a_next = 0.5 * (a + b)
        b_next = math.sqrt(a * b)
        a, b = a_next, b_next
        if abs(a - b) < 1e-14:
            break
    return (math.pi / 2.0) / a


def estimate_cauer_order(template: FilterTemplate) -> int:
    """Estimate minimum order M for Cauer / Elliptic lowpass filter using exact degree equation."""
    require_single_band(template)
    omega_p = math.tan(math.pi * template.Fp)
    omega_a = math.tan(math.pi * template.Fa)
    if omega_a <= omega_p:
        raise SignalsError(SignalsStatus.INVALID, "Fa must be > Fp for lowpass filter")
    k = omega_p / omega_a

    eps_p = 10.0 ** (template.alpha_p_db / 10.0) - 1.0
    eps_a = 10.0 ** (template.alpha_a_db / 10.0) - 1.0
    if eps_p <= 0 or eps_a <= eps_p:
        raise SignalsError(SignalsStatus.INVALID, "Stopband attenuation must be greater than passband ripple")
    k1 = math.sqrt(eps_p / eps_a)

    k_prime = math.sqrt(max(1e-15, 1.0 - k * k))
    k1_prime = math.sqrt(max(1e-15, 1.0 - k1 * k1))

    # Degree equation: N = ceil( (K(k) * K(k1')) / (K(k') * K(k1)) )
    num = _elliptic_k(k) * _elliptic_k(k1_prime)
    denom = _elliptic_k(k_prime) * _elliptic_k(k1)
    N_approx = num / denom
    return max(1, int(math.ceil(N_approx)))


def design_butterworth_iir(template: FilterTemplate) -> IIRDesignResult:
    """Design digital Butterworth lowpass filter via bilinear transform."""
    require_single_band(template)
    M = estimate_butterworth_order(template)
    omega_p = math.tan(math.pi * template.Fp)
    eps_p = 10.0 ** (template.alpha_p_db / 10.0) - 1.0
    omega_c = omega_p / (eps_p ** (1.0 / (2.0 * M)))

    # Continuous s-plane poles
    s_poles: List[complex] = []
    pi = math.pi
    for k in range(1, M + 1):
        angle = pi * (2 * k + M - 1) / (2.0 * M)
        s_poles.append(cmath.rect(omega_c, angle))

    # Bilinear mapping to z-plane: z = (1 + s) / (1 - s)
    z_poles: List[complex] = []
    for sp in s_poles:
        zk = (1.0 + sp) / (1.0 - sp)
        z_poles.append(zk)

    # All M continuous zeros at s = infinity map to z = -1
    z_zeros = [complex(-1.0, 0.0)] * M

    # Decompose into Second-Order Sections (SOS)
    sos_list: List[SOSSection] = []
    # Sort poles into conjugate pairs
    # A real pole may come out of the bilinear map with a tiny imaginary part of either
    # sign; classify it as real first so it is never dropped (odd orders).
    pos_im_poles = [p for p in z_poles if abs(p.imag) < 1e-9 or p.imag > 0]
    for p in pos_im_poles:
        if abs(p.imag) < 1e-9:
            # Real pole -> 1st order in 2nd order shell: (1 - p*z^-1)
            sos_list.append(SOSSection(b=(1.0, 1.0, 0.0), a=(1.0, -p.real, 0.0)))
        else:
            # Complex conjugate pair
            # (1 - p*z^-1)(1 - p^* * z^-1) = 1 - 2*Re(p)*z^-1 + |p|^2 * z^-2
            a1 = -2.0 * p.real
            a2 = abs(p) ** 2
            # Zeros at -1: (1 + z^-1)^2 = 1 + 2*z^-1 + z^-2
            sos_list.append(SOSSection(b=(1.0, 2.0, 1.0), a=(1.0, a1, a2)))

    # Direct Form polynomial coefficients (convolve SOS)
    b_poly = [1.0]
    a_poly = [1.0]
    for sec in sos_list:
        b_sec = [sec.b[0], sec.b[1], sec.b[2]] if sec.b[2] != 0 else [sec.b[0], sec.b[1]]
        a_sec = [sec.a[0], sec.a[1], sec.a[2]] if sec.a[2] != 0 else [sec.a[0], sec.a[1]]
        b_poly = _poly_mul(b_poly, b_sec)
        a_poly = _poly_mul(a_poly, a_sec)

    # Normalize DC gain to 1.0 at F = 0 (z = 1).  B(1) and A(1) are evaluated from the
    # factored sections, not from the expanded polynomials: at high order the expanded
    # sums cancel catastrophically (A(1) = prod(1 - p_i) is tiny) and the gain is lost.
    sum_b = 1.0
    sum_a = 1.0
    for sec in sos_list:
        sum_b *= sec.b[0] + sec.b[1] + sec.b[2]
        sum_a *= sec.a[0] + sec.a[1] + sec.a[2]
    if abs(sum_b) > 1e-12:
        k_dc = sum_a / sum_b
        b_poly = [v * k_dc for v in b_poly]
        if sos_list:
            s0 = sos_list[0]
            sos_list[0] = SOSSection(
                b=(s0.b[0] * k_dc, s0.b[1] * k_dc, s0.b[2] * k_dc),
                a=s0.a,
            )

    is_stable = all(abs(p) < 1.0 for p in z_poles)

    return IIRDesignResult(
        family=IIRFamily.BUTTERWORTH,
        order_M=M,
        b_poly=b_poly,
        a_poly=a_poly,
        sos=sos_list,
        poles=z_poles,
        zeros=z_zeros,
        is_stable=is_stable,
    )


def _poly_mul(p1: List[float], p2: List[float]) -> List[float]:
    out = [0.0] * (len(p1) + len(p2) - 1)
    for i, a in enumerate(p1):
        for j, b in enumerate(p2):
            out[i + j] += a * b
    return out


def sv_iir_d2(
    x: List[float],
    b: List[float],
    a: List[float],
    initial_state: Optional[List[float]] = None,
) -> Tuple[List[float], List[float]]:
    """Direct Form II (canonic) IIR filter execution (Sisco Vallverdú's sv_iir_d2).

    Given input x, numerator b and denominator a (with a[0] normalized to 1),
    iterates internal delay state v and computes filtered output y.
    """
    require_finite("sv_iir_d2", locals())
    if len(b) == 0 or len(a) == 0:
        raise SignalsError(SignalsStatus.INVALID, "b and a must be non-empty")
    a0 = a[0]
    if abs(a0) < 1e-12:
        raise SignalsError(SignalsStatus.INVALID, "a[0] cannot be zero")

    b_norm = [v / a0 for v in b]
    a_norm = [v / a0 for v in a]

    M = len(b_norm) - 1
    P = len(a_norm) - 1
    Q = max(M, P)

    v = list(initial_state) if initial_state is not None else [0.0] * Q
    if len(v) < Q:
        v.extend([0.0] * (Q - len(v)))

    y: List[float] = [0.0] * len(x)
    for n, x_val in enumerate(x):
        # z = x[n] - sum_{k=1}^P a_norm[k] * v[k-1]
        sum_fb = sum(a_norm[k] * v[k - 1] for k in range(1, P + 1))
        z = x_val - sum_fb

        # y[n] = b_norm[0] * z + sum_{k=1}^M b_norm[k] * v[k-1]
        sum_ff = sum(b_norm[k] * v[k - 1] for k in range(1, M + 1))
        y[n] = b_norm[0] * z + sum_ff

        # Update state: v = [z, v[:-1]] if Q > 0 else []
        v = ([z] + v[: Q - 1]) if Q > 0 else []

    return y, v


# Alias con nombre descriptivo (sv_iir_d2 es el nombre del curso de S. Vallverdu).
iir_filter_direct_form_ii = sv_iir_d2
