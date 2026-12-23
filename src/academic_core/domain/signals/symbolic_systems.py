"""Symbolic systems and theorem applications (SymPy, lazy).

* ``sensitivity_functions`` / ``magnitude_squared_jw`` /
  ``proves_magnitude_below_one``: closed-loop S = 1/(1+FG), T = FG/(1+FG)
  with symbolic gains, |H(jw)|^2, and a *proof* (SymPy sign decision under the
  symbols' assumptions) that |H(jw)| < 1 for every real w.  Undecided -> False.
* ``inner_product`` / ``sinusoid_frequency`` / ``orthogonality_report``:
  exact inner products of signals with symbolic parameters (e.g. n a positive
  integer) and the frequency of a single sinusoid.
* ``tdm_timing``: Nyquist bound per channel and TDM slot/rate with symbolic
  bandwidth B and channel count N.
* ``bandlimited_sampled_energy_factor``: Parseval for a signal band-limited to
  |f| < B sampled with period T <= 1/(2B): int |g|^2 = T sum |g(nT)|^2; the
  condition is proved, otherwise it fails closed.

Exam cases: Linkoping TSRT12 2025 P5 (ES-168), GATE EC 2026 Q58 (ES-135),
UPC 2on control 23-05-2018 Ej1 (ES-86), Stanford EE261 2006 Q2 (ES-125).
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.symbolic_core import is_zero, sympy_module


# ------------------------------------------------------------- feedback loops
@dataclass(frozen=True)
class SensitivityPair:
    S: object
    T: object


def sensitivity_functions(plant, controller, s) -> SensitivityPair:
    """S = 1/(1 + F G), T = F G/(1 + F G) for unity negative feedback."""
    sp = sympy_module()
    L = sp.sympify(controller) * sp.sympify(plant)
    return SensitivityPair(sp.simplify(sp.cancel(1 / (1 + L))), sp.simplify(sp.cancel(L / (1 + L))))


def magnitude_squared_jw(H, s, w):
    """|H(jw)|^2 for real w (rational H with real coefficients)."""
    sp = sympy_module()
    Hj = sp.sympify(H).subs(s, sp.I * w)
    return sp.simplify(sp.expand(Hj * sp.conjugate(Hj)))


def proves_magnitude_below_one(H, s, w) -> bool:
    """True only if SymPy proves |H(jw)|^2 < 1 for every real w (under the
    assumptions of the symbols in H, e.g. K positive)."""
    sp = sympy_module()
    m2 = sp.together(magnitude_squared_jw(H, s, w))
    num, den = sp.fraction(m2)
    num, den = sp.expand(num), sp.expand(den)
    if sp.simplify(den).is_positive is not True:  # SymPy keeps |H|^2 = num/den with den > 0
        return False
    gap = sp.expand(den - num)
    return bool(gap.is_positive is True)


# ------------------------------------------------------------- inner products
def inner_product(x, y, t, a, b):
    """int_a^b x(t) y(t) dt (real signals), simplified."""
    sp = sympy_module()
    return sp.simplify(sp.integrate(sp.sympify(x) * sp.sympify(y), (t, a, b)))


def sinusoid_frequency(x, t):
    """f of a single A cos(2 pi f t + phi) or A sin(...) (frequency >= 0)."""
    sp = sympy_module()
    trig = [e for e in sp.sympify(x).atoms(sp.sin, sp.cos) if e.has(t)]
    if len(trig) != 1:
        raise SignalsError(SignalsStatus.INVALID, "expected exactly one sinusoid in t")
    arg = sp.expand(trig[0].args[0])
    w = arg.coeff(t)
    if w.has(t) or sp.simplify(arg - w * t).has(t):
        raise SignalsError(SignalsStatus.INVALID, "argument is not linear in t")
    return sp.simplify(sp.Abs(w) / (2 * sp.pi))


@dataclass(frozen=True)
class OrthogonalityReport:
    inner: object
    orthogonal: bool  # proved == 0
    not_orthogonal: bool  # proved != 0
    orthonormal: bool  # orthogonal and both norms proved == 1


def orthogonality_report(x, y, t, a, b) -> OrthogonalityReport:
    sp = sympy_module()
    ip = inner_product(x, y, t, a, b)
    orth = is_zero(ip)
    nz = bool(sp.simplify(ip).is_zero is False)
    nx = inner_product(x, x, t, a, b)
    ny = inner_product(y, y, t, a, b)
    return OrthogonalityReport(ip, orth, nz, bool(orth and is_zero(nx - 1) and is_zero(ny - 1)))


def is_harmonic_of(x, y, t) -> bool:
    """y's frequency is an integer multiple (>= 2) of x's (proved)."""
    sp = sympy_module()
    r = sp.simplify(sinusoid_frequency(y, t) / sinusoid_frequency(x, t))
    return bool(r.is_integer is True and (r - 2).is_nonnegative is True)


# ------------------------------------------------------------------ TDM
@dataclass(frozen=True)
class TdmTiming:
    max_sampling_period: object  # per channel, Nyquist: 1/(2B)
    max_slot: object  # (1/(2B)) / N
    slot: object  # Tm / N for the chosen Tm
    multiplex_rate: object  # N / Tm (samples per second of the multiplex)


def tdm_timing(bandwidth, channels, sampling_period=None) -> TdmTiming:
    """N channels of bandwidth B interleaved, each sampled with period Tm
    (default: the Nyquist bound 1/(2B)); slot Tm/N, multiplex rate N/Tm."""
    sp = sympy_module()
    B, N = sp.sympify(bandwidth), sp.sympify(channels)
    Tmax = 1 / (2 * B)
    Tm = Tmax if sampling_period is None else sp.sympify(sampling_period)
    return TdmTiming(sp.simplify(Tmax), sp.simplify(Tmax / N), sp.simplify(Tm / N), sp.simplify(N / Tm))


def bandlimited_sampled_energy_factor(band_limit, period):
    """c in ``int |g|^2 dt = c * sum_n |g(nT)|^2`` for g band-limited to |f| < B
    sampled with period T: c = T, valid when T <= 1/(2B) (proved, else fail)."""
    sp = sympy_module()
    B, T = sp.sympify(band_limit), sp.sympify(period)
    cond = sp.simplify(1 / (2 * B) - T)
    if cond.is_nonnegative is not True:
        raise SignalsError(SignalsStatus.NOT_FOUND, "cannot prove T <= 1/(2B): sampling identity not established")
    return T
