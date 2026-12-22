# SPDX-License-Identifier: MIT
"""Minimum-phase × all-pass decomposition of a rational H(z) (2026-12-19).

H(z) = z^(-d) · g · Π(1 - c_k z⁻¹) / Π(1 - p_k z⁻¹) with stable poles
(|p_k| < 1). Each zero c outside the unit circle is reflected to 1/c* in the
minimum-phase part and leaves the unity-gain all-pass section

    (1 - c z⁻¹) / (1 - z⁻¹/c*) · 1/|c| ,   |·| = 1 on |z| = 1,

whose pole 1/c* is inside the circle. The pure delay/advance z^(-d) (a pole
or zero at ∞ when d < 0 or d > 0) also has unit magnitude on the circle and
goes into the all-pass part, so the minimum-phase part is causal. A zero and
a pole that coincide (within ``tol``) in the same part cancel. Zeros on the
unit circle stay in the minimum-phase part (no reflection is defined).

Added for rule-11 validation of the §19.3 unit-circle sweep (MIT 6.341 PS2
2.3): the engine solves the decomposition; the sweep shows |H_ap| = 1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite


@dataclass(frozen=True)
class RationalFactor:
    """g · z^(-delay) · Π(1 - zeros_k z⁻¹) / Π(1 - poles_k z⁻¹).

    ``b`` and ``a`` are the z⁻¹ coefficients of g·Π(1 - c z⁻¹) and
    Π(1 - p z⁻¹) (a[0] = 1); the delay is kept apart (a[0] ≠ 0 always)."""

    zeros: Tuple[complex, ...]
    poles: Tuple[complex, ...]
    gain: complex
    delay: int
    b: Tuple[float, ...]
    a: Tuple[float, ...]


@dataclass(frozen=True)
class MinimumPhaseAllpass:
    min_phase: RationalFactor
    all_pass: RationalFactor


def _poly_mul(p: Sequence[complex], q: Sequence[complex]) -> List[complex]:
    out = [0j] * (len(p) + len(q) - 1)
    for i, x in enumerate(p):
        for j, y in enumerate(q):
            out[i + j] += x * y
    return out


def _strip_leading_zeros(c: List[complex]) -> Tuple[List[complex], int]:
    k = 0
    while k < len(c) and c[k] == 0:
        k += 1
    if k == len(c):
        raise SignalsError(SignalsStatus.INVALID, "polinomio nulo")
    return c[k:], k


def _roots(c: Sequence[complex]) -> List[complex]:
    """Roots in z of c[0] + c[1] z⁻¹ + … (i.e. of c[0] z^n + c[1] z^(n-1) + …)."""
    if len(c) == 1:
        return []
    import numpy as np

    return [complex(r) for r in np.roots(np.array(c, dtype=complex))]


def _cancel(zeros: List[complex], poles: List[complex], tol: float) -> Tuple[List[complex], List[complex]]:
    zs, ps = list(zeros), list(poles)
    for z in list(zs):
        for p in ps:
            if abs(z - p) <= tol * max(1.0, abs(z)):
                zs.remove(z)
                ps.remove(p)
                break
    return zs, ps


def _real_coeffs(roots: Sequence[complex], gain: complex) -> Tuple[float, ...]:
    c: List[complex] = [gain]
    for r in roots:
        c = _poly_mul(c, [1.0, -r])
    if any(abs(v.imag) > 1e-9 * max(1.0, abs(v)) for v in c):
        raise SignalsError(SignalsStatus.INVALID, "coeficientes complejos: raíces sin su conjugada")
    return tuple(float(v.real) for v in c)


def _factor(zeros, poles, gain, delay) -> RationalFactor:
    return RationalFactor(zeros=tuple(zeros), poles=tuple(poles), gain=complex(gain), delay=int(delay),
                          b=_real_coeffs(zeros, gain), a=_real_coeffs(poles, 1.0))


def minimum_phase_allpass(numerator_factors: Sequence[Sequence[float]],
                          denominator_factors: Sequence[Sequence[float]],
                          tol: float = 1e-9) -> MinimumPhaseAllpass:
    """Decompose H(z) = Π numerator_factors / Π denominator_factors, each a
    polynomial in z⁻¹ given by its coefficients (e.g. [1, -2] for 1 - 2z⁻¹,
    [0, 1] for z⁻¹), as H = H_min · H_ap with |H_ap(e^jω)| = 1.

    Raises if a pole is on or outside the unit circle (no stable
    minimum-phase factor exists) or if an input is empty/non-finite."""
    require_finite("minimum_phase_allpass", locals())
    if not numerator_factors or not denominator_factors:
        raise SignalsError(SignalsStatus.INVALID, "faltan factores del numerador o del denominador")
    for f in list(numerator_factors) + list(denominator_factors):
        if not f or any(not math.isfinite(float(v)) for v in f):
            raise SignalsError(SignalsStatus.INVALID, "cada factor debe ser una lista finita no vacía")
    num: List[complex] = [1.0 + 0j]
    for f in numerator_factors:
        num = _poly_mul(num, [complex(float(v)) for v in f])
    den: List[complex] = [1.0 + 0j]
    for f in denominator_factors:
        den = _poly_mul(den, [complex(float(v)) for v in f])
    num, kb = _strip_leading_zeros(num)
    den, ka = _strip_leading_zeros(den)
    delay = kb - ka
    gain = num[0] / den[0]
    zeros = _roots([v / num[0] for v in num])
    poles = _roots([v / den[0] for v in den])
    if any(abs(p) >= 1.0 - tol for p in poles):
        raise SignalsError(SignalsStatus.INVALID, "H(z) tiene polos sobre o fuera del círculo unidad")

    min_z: List[complex] = []
    ap_z: List[complex] = []
    ap_p: List[complex] = []
    g_min, g_ap = gain, 1.0 + 0j
    for c in zeros:
        if abs(c) > 1.0 + tol:
            ap_z.append(c)
            ap_p.append(1.0 / c.conjugate())
            min_z.append(1.0 / c.conjugate())
            g_ap /= abs(c)
            g_min *= abs(c)
        else:
            min_z.append(c)
    min_z, min_p = _cancel(min_z, list(poles), tol)
    ap_z, ap_p = _cancel(ap_z, ap_p, tol)
    return MinimumPhaseAllpass(min_phase=_factor(min_z, min_p, g_min, 0),
                               all_pass=_factor(ap_z, ap_p, g_ap, delay))
