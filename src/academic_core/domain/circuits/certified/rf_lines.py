"""Correctly rounded binary64 values of the RF line and margin formulas.

Added 2026-12-21 (SignalsLab SIG-GAP-07, third round of residual limits).  Each
function takes binary64 inputs, reads them as the exact rationals they are,
and returns the double nearest to the exact mathematical value of the formula
(ties to even): ``correct_rounding.certify`` checks per call that both ends of a
rigorous enclosure (``rigorous_interval``) round to the same double, raising the
precision until they do, and fails closed with ``CertificationError`` otherwise.

The formulas are the ones the canonical Decimal engine (``rf.lines``,
``rf.smith``, ``rf.margins``, ``rf.primitives``) implements; the Signals float
adapters still call that engine for the domain and status decisions and return
these values.  Rational quantities (Γ and its components, |Γ|², normalisation,
wavelength) are exact, so they are rounded once with no enclosure at all.

Classification is exact: with q = |Γ|² computed as an exact rational, q = 1 is
total reflection (VSWR and mismatch loss +inf) and q > 1 is an active load
(undefined, NaN).  The eight-epsilon band ``UNIT_GAMMA_TOL`` of the float adapter
is no longer needed.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Tuple

from academic_core.domain.circuits.certified.correct_rounding import certify, certify_all, round_rational
from academic_core.domain.circuits.certified.rigorous_interval import (
    Iv,
    atan2_turns_iv,
    bits_for,
    cdiv,
    cmul,
    expm1_iv,
    ln_iv,
    log10_iv,
    pi_times,
    sin_cos_iv,
    sqrt_iv,
)

__all__ = [
    "angle_deg", "exact_reflection", "input_impedance", "insertion_loss_db", "magnitude", "mismatch_loss_db",
    "normalize", "denormalize", "percent", "propagation_constant", "reflection", "reflection_at_distance",
    "reflection_magnitude_from_load", "return_loss_db", "return_loss_db_from_load", "vswr", "vswr_from_load", "wavelength", "z_to_gamma",
]

ExactComplex = Tuple[Fraction, Fraction]


def _q(x) -> Fraction:
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("input must be finite")
    return Fraction(x)


def _qc(z) -> ExactComplex:
    z = complex(z)
    return _q(z.real), _q(z.imag)


def _round_c(re: Fraction, im: Fraction) -> complex:
    return complex(round_rational(re), round_rational(im))


# ----------------------------------------------------------------- rational quantities (exact)

def wavelength(vp, f) -> float:
    """λ = vp / f, rounded once."""
    return round_rational(_q(vp) / _q(f))


def normalize(z, z0) -> complex:
    """z / z0 (z0 real > 0), each component rounded once."""
    re, im = _qc(z)
    r0 = _q(z0)
    return _round_c(re / r0, im / r0)


def denormalize(z, z0) -> complex:
    re, im = _qc(z)
    r0 = _q(z0)
    return _round_c(re * r0, im * r0)


def percent(part, whole) -> float:
    """100·part/whole, rounded once."""
    return round_rational(100 * _q(part) / _q(whole))


def exact_reflection(zl: ExactComplex, z0: Fraction) -> ExactComplex:
    """Γ = (ZL − Z0)/(ZL + Z0) as exact rationals (z0 real); ZeroDivisionError for ZL = −Z0."""
    a, b = zl
    den = (a + z0) ** 2 + b * b
    if den == 0:
        raise ZeroDivisionError("Gamma undefined for Z_L = -Z_0")
    return ((a - z0) * (a + z0) + b * b) / den, 2 * b * z0 / den


def reflection(zl, z0) -> complex:
    """Γ_L of a load ZL on a real reference Z0, each component rounded once."""
    return _round_c(*exact_reflection(_qc(zl), _q(z0)))


def z_to_gamma(z) -> complex:
    """Γ = (z − 1)/(z + 1) of a normalised load."""
    return _round_c(*exact_reflection(_qc(z), Fraction(1)))


# ----------------------------------------------------------------- |Γ| and the margins

def _q2(g: ExactComplex) -> Fraction:
    return g[0] * g[0] + g[1] * g[1]


def _sqrt_q(q: Fraction) -> float:
    return certify(lambda p: sqrt_iv(Iv(q), p))


def magnitude(g) -> float:
    """|Γ| = √(re² + im²), correctly rounded (exact for a rational modulus)."""
    return _sqrt_q(_q2(_qc(g)))


def angle_deg(g) -> float:
    """arg Γ in degrees, in (−180, 180]; 0 for Γ = 0.  The sign of a zero is not a value, so a negative
    real Γ is +180 also when its imaginary part is written −0.0."""
    re, im = _qc(g)
    return 0.0 if re == im == 0 else certify(lambda p: 360 * atan2_turns_iv(im, re, p))


def reflection_magnitude_from_load(z) -> float:
    """|Γ| of a normalised load z from the exact Γ (not from a rounded Γ)."""
    return _sqrt_q(_q2(exact_reflection(_qc(z), Fraction(1))))


def _vswr_q(q: Fraction) -> float:
    if q == 1:
        return math.inf
    if q > 1:
        return math.nan
    # (1 + |Γ|)/(1 − |Γ|) = (1 + √q)²/(1 − q): no cancellation near |Γ| = 1
    return certify(lambda p: (1 + sqrt_iv(Iv(q), p)).sqr() / (1 - q))


def vswr(g) -> float:
    """VSWR of a reflection coefficient: +inf for |Γ| = 1 exactly, NaN for |Γ| > 1."""
    return _vswr_q(_q2(_qc(g)))


def vswr_from_load(zl, z0=1.0) -> float:
    """VSWR of a load ZL on a real Z0 (default: a normalised load) from its exact Γ
    (Re ZL = 0 → +inf, Re ZL < 0 → NaN)."""
    return _vswr_q(_q2(exact_reflection(_qc(zl), _q(z0))))


def return_loss_db_from_load(zl, z0=1.0) -> float:
    """RL = −10·log10|Γ|² from the exact Γ of ZL on Z0 (a reactive load gives exactly 0 dB)."""
    q = _q2(exact_reflection(_qc(zl), _q(z0)))
    return math.inf if q == 0 else _neg_db10(q)


def _neg_db10(q: Fraction) -> float:
    """−10·log10(q) for an exact q > 0 (exact for q = 10^k)."""
    return certify(lambda p: -10 * log10_iv(Iv(q), p))


def return_loss_db(g) -> float:
    """RL = −20·log10|Γ| = −10·log10|Γ|²; Γ = 0 → +inf (|Γ| > 1 gives a negative RL)."""
    q = _q2(_qc(g))
    return math.inf if q == 0 else _neg_db10(q)


def insertion_loss_db(s21) -> float:
    """IL = −20·log10|S21|; S21 = 0 → +inf."""
    return return_loss_db(s21)


def mismatch_loss_db(g) -> float:
    """ML = −10·log10(1 − |Γ|²): +inf for |Γ| = 1 exactly, NaN for |Γ| > 1, 0 for Γ = 0."""
    q = _q2(_qc(g))
    if q == 1:
        return math.inf
    if q > 1:
        return math.nan
    return _neg_db10(1 - q)


# ----------------------------------------------------------------- propagation along the line

def propagation_constant(f, vp, alpha_db_m) -> complex:
    """γ = α + jβ with α = α_dB·ln(10)/20 (Np/m) and β = 2πf/vp (rad/m), each correctly rounded."""
    a_db, ff, v = _q(alpha_db_m), _q(f), _q(vp)
    alpha = 0.0 if a_db == 0 else certify(lambda p: ln_iv(Iv(10), p) * (a_db / 20))
    beta = certify(lambda p: pi_times(2 * ff / v, p))
    return complex(alpha, beta)


def _decay(a: Fraction, p: int) -> Iv:
    """w = e^(−2a) − 1 for a >= 0 (the point 0 at a = 0).  For a >= K, e^(−2a) <= 2^(−K) (2·log2 e > 2),
    and K is far beyond any binary64 magnitude, so u = 1 + w is enclosed by [0, 2^(−K)] without
    building e^(−2a) itself."""
    if a == 0:
        return Iv(0)
    k = bits_for(p) + 2200
    if a >= k:
        return Iv(-1, -1 + Fraction(1, 1 << k))
    return expm1_iv(Iv(-2 * a), p)


def reflection_at_distance(gamma_load, gamma_prop, distance_m) -> complex:
    """Γ(d) = Γ_L·e^(−2γd) = Γ_L·e^(−2αd)·(cos 2βd − j sin 2βd), each component correctly rounded."""
    gr, gi = _qc(gamma_load)
    al, be = _qc(gamma_prop)
    d = _q(distance_m)
    a, b = al * d, be * d
    if a == 0 and b == 0:
        return _round_c(gr, gi)

    def enclose(p):
        u = 1 + _decay(a, p)
        s, c = sin_cos_iv(Iv(2 * b), p)
        g = (Iv(gr), Iv(gi))
        rot = (u * c, -(u * s))
        return list(cmul(g, rot))

    re, im = certify_all(enclose, 2)
    return complex(re, im)


def input_impedance(zl, z0, gamma_prop, distance_m) -> complex:
    """Z_in = Z0·(ZL + Z0·t)/(Z0 + ZL·t), t = tanh(γd), each component correctly rounded.

    With a = αd, b = βd, w = e^(−2a) − 1 and u = 1 + w,
    t = (−w(2 + w) + j·4u·sin b·cos b)/(w² + 4u·cos² b): every term is formed without cancellation
    (1 − u² = −w(2 + w), |1 + u e^(2jb)|² = w² + 4u cos² b).  For a lossless line (a = 0) Re t is an
    exact zero, so a reactive load gives an exactly reactive Z_in.  d = 0 → Z_in = ZL; ZL = Z0 → Z0."""
    zr, zi = _qc(zl)
    r0 = _q(z0)
    al, be = _qc(gamma_prop)
    d = _q(distance_m)
    a, b = al * d, be * d
    if (a == 0 and b == 0) or (zr == r0 and zi == 0):
        return _round_c(zr, zi)

    def enclose(p):
        w = _decay(a, p)
        u = 1 + w
        s, c = sin_cos_iv(Iv(b), p)
        den = w.sqr() + 4 * u * c.sqr()
        t = ((-w * (2 + w)) / den, (4 * u * s * c) / den)
        z = (Iv(zr), Iv(zi))
        num = (z[0] + r0 * t[0], z[1] + r0 * t[1])
        zt = cmul(z, t)
        dd = (r0 + zt[0], zt[1])
        q = cdiv(num, dd)
        return [q[0] * r0, q[1] * r0]

    re, im = certify_all(enclose, 2)
    return complex(re, im)
