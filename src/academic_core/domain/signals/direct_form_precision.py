"""Numerical stability of an IIR filter realised in direct form (b, a).

Context (SS-17, P11, ES-30): a high-order IIR designed from its poles is stable
(|p| < 1), but expanding the denominator into a single polynomial
A(z) = 1 + a1 z^-1 + ... + aM z^-M and storing the a_k in double precision can
move the poles of the *realised* polynomial outside the unit circle.  The course
guide warns that the direct form "pot derivar en inestabilitat per problemes de
precisió numèrica" and recommends second-order sections.

This module gives a criterion that does not depend on any particular exercise:

1. Backward error of the expansion.  A(z) is the product of n real first/second
   order factors, multiplied one after another.  Each factor coefficient carries
   at most ~2 rounding errors and each convolution step at most one product and
   two sums per output coefficient, so the standard bound for floating-point
   polynomial products (Higham, *Accuracy and Stability of Numerical Algorithms*,
   §3.1 / §5) gives, coefficient by coefficient,

       |fl(a_k) - a_k| <= gamma_{5n} * |A|_k,   gamma_m = m u / (1 - m u),

   where |A| is the product of the factors with every coefficient replaced by its
   absolute value and u = 2^-53.

2. First-order pole sensitivity.  For a simple root p_i of A(w) (w = z, written as
   a polynomial in descending powers) a coefficient perturbation da moves it by

       |dp_i| <~ sum_k |da_k| |p_i|^(M-k) / |A'(p_i)|,
       A'(p_i) = prod_{j != i} (p_i - p_j)

   (the derivative is evaluated from the factored form, with no cancellation).

The direct form is flagged ``may_be_unstable`` when, for some pole,
|p_i| + |dp_i| >= 1.  This is a *worst-case first-order estimate*: a flag means the
rounding allowed by the bound could cross the unit circle, not that it does.  When
NumPy is available the module also reports the roots of the polynomial actually
stored in double precision (``realised_max_root``) as observed evidence; that value
depends on the expansion order and on the root finder, and is reported, never used
for the flag.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

_U = 2.0 ** -53
_REAL_TOL = 1e-9

DIRECT_FORM_WARNING = (
    "la forma directa (b, a) puede ser inestable por precisión numérica: "
    "el redondeo de los coeficientes puede llevar polos fuera del círculo unidad; "
    "use secciones de segundo orden (SOS)"
)


@dataclass(frozen=True)
class DirectFormPrecision:
    """Outcome of :func:`analyze_direct_form_precision`."""

    order: int
    designed_max_pole: float
    coefficients: Tuple[float, ...]
    coefficient_error_bounds: Tuple[float, ...]
    pole_shift_bounds: Tuple[float, ...]
    worst_case_pole_modulus: float
    may_be_unstable: bool
    warning: Optional[str]
    realised_max_root: Optional[float]

    @property
    def stability_margin(self) -> float:
        """1 - max|p| of the designed poles."""
        return 1.0 - self.designed_max_pole


def _gamma(m: int) -> float:
    mu = m * _U
    if mu >= 1.0:
        return float("inf")
    return mu / (1.0 - mu)


def _real_factors(poles: Sequence[complex]) -> List[List[float]]:
    """Group the poles into real first/second order factors (descending powers)."""
    remaining = [complex(p) for p in poles]
    factors: List[List[float]] = []
    while remaining:
        p = remaining.pop(0)
        if abs(p.imag) <= _REAL_TOL * max(1.0, abs(p)):
            factors.append([1.0, -p.real])
            continue
        idx = min(range(len(remaining)), key=lambda j: abs(remaining[j] - p.conjugate()), default=None)
        if idx is None or abs(remaining[idx] - p.conjugate()) > 1e-7 * max(1.0, abs(p)):
            raise SignalsError(SignalsStatus.INVALID, "complex pole without its conjugate: real coefficients required")
        remaining.pop(idx)
        factors.append([1.0, -2.0 * p.real, abs(p) ** 2])
    return factors


def _poly_mul(p1: Sequence[float], p2: Sequence[float]) -> List[float]:
    out = [0.0] * (len(p1) + len(p2) - 1)
    for i, x in enumerate(p1):
        for j, y in enumerate(p2):
            out[i + j] += x * y
    return out


def analyze_direct_form_precision(poles: Sequence[complex]) -> DirectFormPrecision:
    """Assess whether storing A(z) = prod (1 - p_i z^-1) as (1, a1, ..., aM) in double
    precision can make the realised filter unstable (see the module docstring)."""
    if len(poles) == 0:
        raise SignalsError(SignalsStatus.INVALID, "no poles")
    ps = [complex(p) for p in poles]
    for i, p in enumerate(ps):
        if any(abs(p - q) == 0.0 for q in ps[i + 1:]):
            raise SignalsError(SignalsStatus.INVALID, "repeated pole: first-order sensitivity is undefined")
    designed_max = max(abs(p) for p in ps)
    if designed_max >= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "designed poles are not inside the unit circle")

    factors = _real_factors(ps)
    a: List[float] = [1.0]
    a_abs: List[float] = [1.0]
    for f in factors:
        a = _poly_mul(a, f)
        a_abs = _poly_mul(a_abs, [abs(c) for c in f])
    M = len(a) - 1
    g = _gamma(5 * len(factors))
    da = [g * c for c in a_abs]

    bounds: List[float] = []
    for i, p in enumerate(ps):
        deriv = 1.0 + 0j
        for j, q in enumerate(ps):
            if j != i:
                deriv *= p - q
        r = abs(p)
        num = sum(da[k] * r ** (M - k) for k in range(M + 1))
        bounds.append(num / abs(deriv))
    worst = max(abs(p) + b for p, b in zip(ps, bounds))
    flagged = worst >= 1.0

    realised: Optional[float] = None
    try:
        import numpy as np  # optional: observed evidence only

        realised = float(max(abs(np.roots(np.array(a, dtype=float)))))
    except ImportError:  # pragma: no cover - numpy is optional
        realised = None

    return DirectFormPrecision(
        order=M,
        designed_max_pole=designed_max,
        coefficients=tuple(a),
        coefficient_error_bounds=tuple(da),
        pole_shift_bounds=tuple(bounds),
        worst_case_pole_modulus=worst,
        may_be_unstable=flagged,
        warning=DIRECT_FORM_WARNING if flagged else None,
        realised_max_root=realised,
    )
