"""Correctly rounded two-port quantities: S/ABCD/Z/Y conversions, cascades, elements, pads, Rollett K.

Added 2026-12-21 (SignalsLab SIG-GAP-07, fourth round of residual limits).  Same contract as
``certified.rf_lines``: binary64 inputs are read as exact rationals, each output component is the
double nearest to the exact value of the whole formula (ties to even), or the call fails closed.

Exact representation.  An ABCD matrix is kept as ``Abcd(m, rho)`` = m/√rho with m exact complex rationals
and rho an exact positive rational.  An S matrix with Kurokawa references Z1, Z2 (Frickey's formulas)
only brings in √(Re Z1·Re Z2), and products of such matrices multiply the rho's, so every chain
S → ABCD → {S, Z, Y} is one exact rational times rho^(±1/2): singularities and zeros are decided
exactly and there is a single final rounding.

Elements with a phase use sin/cos of an exact rational multiple of π (βl = 2π·f·l/vp), so nodes and
poles that fall exactly on λ/4 multiples are exact, and stubs are kept homogeneous (numerator and
denominator separately), so a stub that is a short or an open needs no singular branch.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Tuple

from academic_core.domain.circuits.certified.correct_rounding import certify, certify_all, round_rational
from academic_core.domain.circuits.certified.rigorous_interval import (
    Iv,
    attenuation_iv,
    cdiv,
    cmul,
    exp10m1_iv,
    sin_cos_pi_iv,
    sqrt_iv,
)

__all__ = [
    "Abcd", "abcd_from_floats", "abcd_from_s", "abcd_from_y", "abcd_from_z", "attenuator_k", "cascade",
    "determinant", "is_lossless", "line_s", "pad", "rollett_k", "s_values", "stub_line_s", "stub_s",
    "to_abcd", "to_s", "to_y", "to_z", "within",
]

C = Tuple[Fraction, Fraction]
_ONE: C = (Fraction(1), Fraction(0))


def _q(x) -> Fraction:
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("input must be finite")
    return Fraction(x)


def _qc(z) -> C:
    z = complex(z)
    return _q(z.real), _q(z.imag)


# ----------------------------------------------------------------- exact complex rationals

def _add(*zs: C) -> C:
    return sum(z[0] for z in zs), sum(z[1] for z in zs)


def _neg(a: C) -> C:
    return -a[0], -a[1]


def _sub(a: C, b: C) -> C:
    return a[0] - b[0], a[1] - b[1]


def _mul(a: C, b: C) -> C:
    return a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]


def _scale(a: C, k: Fraction) -> C:
    return a[0] * k, a[1] * k


def _conj(a: C) -> C:
    return a[0], -a[1]


def _abs2(a: C) -> Fraction:
    return a[0] * a[0] + a[1] * a[1]


def _div(a: C, b: C, message: str) -> C:
    d = _abs2(b)
    if d == 0:
        raise ZeroDivisionError(message)
    return _scale(_mul(a, _conj(b)), 1 / d)


def _round(a: C) -> complex:
    return complex(round_rational(a[0]), round_rational(a[1]))


def _round_root(a: C, rho: Fraction) -> complex:
    """a·√rho, each component correctly rounded (exact when rho is a rational square)."""
    if rho == 1:
        return _round(a)

    def one(x):
        return 0.0 if x == 0 else certify(lambda p: sqrt_iv(Iv(rho), p) * x)

    return complex(one(a[0]), one(a[1]))


# ----------------------------------------------------------------- exact ABCD

@dataclass(frozen=True)
class Abcd:
    """The matrix (a, b; c, d)/√rho."""

    a: C
    b: C
    c: C
    d: C
    rho: Fraction = Fraction(1)

    def det(self) -> C:
        """Determinant of the unscaled entries (the true determinant is det/rho)."""
        return _sub(_mul(self.a, self.d), _mul(self.b, self.c))


def abcd_from_floats(a, b, c, d) -> Abcd:
    return Abcd(_qc(a), _qc(b), _qc(c), _qc(d))


def abcd_from_s(s11, s12, s21, s22, z1, z2) -> Abcd:
    """ABCD of S with Kurokawa references Z1 (port 1) and Z2 (port 2), Re > 0."""
    x11, x12, x21, x22, r1, r2 = map(_qc, (s11, s12, s21, s22, z1, z2))
    if r1[0] <= 0 or r2[0] <= 0:
        raise ValueError("references need a positive real part")
    if x21 == (0, 0):
        raise ZeroDivisionError("S21 == 0: conversion S->ABCD singular")
    loop = _mul(x12, x21)
    left = _add(_conj(r1), _mul(x11, r1))
    right = _add(_conj(r2), _mul(x22, r2))
    m11, m22 = _sub(_ONE, x11), _sub(_ONE, x22)
    den = _scale(x21, Fraction(2))
    nums = (_add(_mul(left, m22), _mul(loop, r1)),
            _sub(_mul(left, right), _mul(loop, _mul(r1, r2))),
            _sub(_mul(m11, m22), loop),
            _add(_mul(m11, right), _mul(loop, r2)))
    return Abcd(*(_div(n, den, "S21 == 0") for n in nums), rho=r1[0] * r2[0])


def abcd_from_z(z11, z12, z21, z22) -> Abcd:
    a, b, c, d = map(_qc, (z11, z12, z21, z22))
    msg = "Z -> ABCD singular (Z21 == 0)"
    det = _sub(_mul(a, d), _mul(b, c))
    return Abcd(_div(a, c, msg), _div(det, c, msg), _div(_ONE, c, msg), _div(d, c, msg))


def abcd_from_y(y11, y12, y21, y22) -> Abcd:
    a, b, c, d = map(_qc, (y11, y12, y21, y22))
    msg = "Y -> ABCD singular (Y21 == 0)"
    det, m = _sub(_mul(a, d), _mul(b, c)), _neg(c)
    return Abcd(_div(d, m, msg), _div(_ONE, m, msg), _div(det, m, msg), _div(a, m, msg))


def cascade(x: Abcd, y: Abcd) -> Abcd:
    return Abcd(_add(_mul(x.a, y.a), _mul(x.b, y.c)), _add(_mul(x.a, y.b), _mul(x.b, y.d)),
                _add(_mul(x.c, y.a), _mul(x.d, y.c)), _add(_mul(x.c, y.b), _mul(x.d, y.d)), x.rho * y.rho)


def to_abcd(m: Abcd) -> Tuple[complex, complex, complex, complex]:
    return tuple(_round_root(x, 1 / m.rho) for x in (m.a, m.b, m.c, m.d))


def to_z(m: Abcd) -> Tuple[complex, complex, complex, complex]:
    """(Z11, Z12, Z21, Z22) = (A, det, 1, D)/C."""
    msg = "ABCD -> Z singular (C == 0)"
    return (_round(_div(m.a, m.c, msg)), _round_root(_div(m.det(), m.c, msg), 1 / m.rho),
            _round_root(_div(_ONE, m.c, msg), m.rho), _round(_div(m.d, m.c, msg)))


def to_y(m: Abcd) -> Tuple[complex, complex, complex, complex]:
    """(Y11, Y12, Y21, Y22) = (D, −det, −1, A)/B."""
    msg = "ABCD -> Y singular (B == 0)"
    return (_round(_div(m.d, m.b, msg)), _round_root(_neg(_div(m.det(), m.b, msg)), 1 / m.rho),
            _round_root(_neg(_div(_ONE, m.b, msg)), m.rho), _round(_div(m.a, m.b, msg)))


def _s_exact(m: Abcd, z0):
    """(S11, S12·√rho, S21/√rho, S22) exact, at a real reference z0 > 0 on both ports."""
    z = _q(z0)
    if z <= 0:
        raise ValueError("reference must be > 0")
    b, c = _scale(m.b, 1 / z), _scale(m.c, z)
    den = _add(m.a, b, c, m.d)
    msg = "ABCD -> S singular (zero denominator)"
    two = (Fraction(2), Fraction(0))
    return (_div(_sub(_add(m.a, b), _add(c, m.d)), den, msg), _div(_scale(m.det(), Fraction(2)), den, msg),
            _div(two, den, msg), _div(_sub(_add(b, m.d), _add(m.a, c)), den, msg))


def to_s(m: Abcd, z0) -> Tuple[complex, complex, complex, complex]:
    """(S11, S12, S21, S22) at a real reference z0 on both ports."""
    s11, s12, s21, s22 = _s_exact(m, z0)
    return _round(s11), _round_root(s12, 1 / m.rho), _round_root(s21, m.rho), _round(s22)


# ----------------------------------------------------------------- scalar quantities of an S matrix

def determinant(s11, s12, s21, s22) -> complex:
    a, b, c, d = map(_qc, (s11, s12, s21, s22))
    return _round(_sub(_mul(a, d), _mul(b, c)))


def s_values(s11, s12, s21, s22):
    """Exact S entries (float inputs, single reference), for ``rollett_k``."""
    return tuple(map(_qc, (s11, s12, s21, s22)))


def rollett_k(s) -> float:
    """K = (1 − |S11|² − |S22|² + |Δ|²)/(2|S12·S21|); NaN when S12·S21 = 0.

    ``s`` is ``s_values(...)`` or ``(Abcd, z0)``: in the second form the √rho of S12 and S21 cancels."""
    if len(s) == 2:
        s = _s_exact(*s)
    a, b, c, d = s
    loop = _mul(b, c)
    if loop == (0, 0):
        return math.nan
    num = 1 - _abs2(a) - _abs2(d) + _abs2(_sub(_mul(a, d), loop))
    if num == 0:
        return 0.0
    return certify(lambda p: num / (2 * sqrt_iv(Iv(_abs2(loop)), p)))


def within(a, b, tol: float) -> bool:
    """|a − b| < tol decided on the exact values (tol: the literal's exact binary value)."""
    return _abs2(_sub(_qc(a), _qc(b))) < _q(tol) ** 2


def is_lossless(s11, s12, s21, s22, tol: float) -> bool:
    """Every entry of S^H·S − I is below tol in modulus, decided on the exact values."""
    a, b, c, d = map(_qc, (s11, s12, s21, s22))
    t = _q(tol)
    cross = _add(_mul(a, _conj(b)), _mul(c, _conj(d)))
    return (abs(_abs2(a) + _abs2(c) - 1) < t and abs(_abs2(d) + _abs2(b) - 1) < t and _abs2(cross) < t * t)


# ----------------------------------------------------------------- elements with a phase or a dB value

def _turn(f, length, vp) -> Fraction:
    """βl/π = 2·f·l/vp, exact."""
    return 2 * _q(f) * _q(length) / _q(vp)


def line_s(f, length, zc, vp, alpha_db_m, z0) -> Tuple[complex, complex]:
    """(S11 = S22, S21 = S12) of a line section at a real reference z0:
    with E = e^(−2γl), D = (Zc + Z0)² − (Zc − Z0)²·E: S11 = (Zc² − Z0²)(1 − E)/D, S21 = 4·Zc·Z0·√E/D."""
    b, loss = _turn(f, length, vp), _q(alpha_db_m) * _q(length)
    if loss < 0:
        raise ValueError("attenuation must be >= 0")
    c, r = _q(zc), _q(z0)

    def enclose(p):
        s2, c2 = sin_cos_pi_iv(2 * b, p)
        s1, c1 = sin_cos_pi_iv(b, p)
        u, v = attenuation_iv(loss / 10, p), attenuation_iv(loss / 20, p)
        e = (u * c2, -(u * s2))
        k = (c - r) ** 2
        den = ((c + r) ** 2 - e[0] * k, -(e[1] * k))
        g = c * c - r * r
        s11 = cdiv(((1 - e[0]) * g, -(e[1] * g)), den)
        s21 = cdiv((v * c1 * (4 * c * r), -(v * s1 * (4 * c * r))), den)
        return [*s11, *s21]

    v = certify_all(enclose, 4)
    return complex(v[0], v[1]), complex(v[2], v[3])


def _stub_ratio(turn: Fraction, topology: str, stub_type: str, zc: Fraction, p: int):
    """(n, σ) with the stub's shunt Y = j·n/σ or series Z = j·n/σ (never both zero)."""
    s, c = sin_cos_pi_iv(turn, p)
    if topology == "shunt":
        return (-c, s * zc) if stub_type == "short" else (s, c * zc)
    return (s * zc, c) if stub_type == "short" else (-(c * zc), s)


def stub_s(f, length, topology: str, stub_type: str, zc, vp, z0) -> Tuple[complex, complex]:
    """(S11 = S22, S21 = S12) of a lossless stub in shunt or in series at a real z0."""
    turn, zq, r = _turn(f, length, vp), _q(zc), _q(z0)

    def enclose(p):
        n, sg = _stub_ratio(turn, topology, stub_type, zq, p)
        if topology == "shunt":
            x, y = 2 * sg, n * r       # S21 = x/(x + jy), S11 = −jy/(x + jy)
        else:
            x, y = 2 * sg * r, n       # S21 = x/(x + jy), S11 = +jy/(x + jy)
        d = x.sqr() + y.sqr()
        refl = (y.sqr() / d, x * y / d)
        if topology == "shunt":
            refl = (-refl[0], -refl[1])
        return [*refl, x.sqr() / d, -(x * y) / d]

    v = certify_all(enclose, 4)
    return complex(v[0], v[1]), complex(v[2], v[3])


def stub_line_s(f, stub_length, distance, topology: str, stub_type: str, zl, z0, vp):
    """(S11, S12, S21, S22) of stub + line section (both of impedance Z0), references Z0 and Z_L (Kurokawa).

    A stub that is exactly a short in shunt (an open in series) isolates the ports: S21 = 0, S11 = ∓1."""
    ts, tl = _turn(f, stub_length, vp), _turn(f, distance, vp)
    r, load = _q(z0), _qc(zl)
    if load[0] <= 0 or r <= 0:
        raise ValueError("references need a positive real part")
    zero = Iv(0)
    cut = _stub_ratio(ts, topology, stub_type, r, 30)[1].sign() == 0
    z2, z2c = (Iv(load[0]), Iv(load[1])), (Iv(load[0]), Iv(-load[1]))

    def enclose(p):
        n, sg = _stub_ratio(ts, topology, stub_type, r, p)
        s, c = sin_cos_pi_iv(tl, p)
        # line = (c, j·Z0·s; j·s/Z0, c); element·line in homogeneous form (true matrix = m/σ)
        if topology == "shunt":
            a, b = (sg * c, zero), (zero, sg * s * r)
            cc, d = (zero, n * c + sg * s / r), (-(n * s * r) + sg * c, zero)
        else:
            a, b = (sg * c - n * s / r, zero), (zero, sg * s * r + n * c)
            cc, d = (zero, sg * s / r), (sg * c, zero)

        def comb(sa, zz, sc, sd):
            """sa·A·zz + B + sc·C·Z0·zz + sd·D·Z0"""
            t1, t3 = cmul(a, zz), cmul(cc, zz)
            return tuple(sa * t1[i] + b[i] + sc * r * t3[i] + sd * r * d[i] for i in (0, 1))

        den = comb(1, z2, 1, 1)
        s22 = cdiv(comb(-1, z2c, -1, 1), den)
        if cut:
            return [*s22]
        s11 = cdiv(comb(1, z2, -1, -1), den)
        root = sqrt_iv(Iv(r * load[0]), p)
        return [*s22, *s11, *cdiv((2 * sg * root, zero), den)]

    if cut:
        v = certify_all(enclose, 2)
        return (complex(-1 if topology == "shunt" else 1, 0), 0j, 0j, complex(*v))
    v = certify_all(enclose, 6)
    s21 = complex(v[4], v[5])
    return complex(v[2], v[3]), s21, s21, complex(v[0], v[1])


def attenuator_k(attenuation_db) -> float:
    """k = 10^(−A/20), A >= 0."""
    a = _q(attenuation_db)
    if a < 0:
        raise ValueError("attenuation must be >= 0")
    return certify(lambda p: attenuation_iv(a / 20, p))


def pad(topology: str, attenuation_db, z0) -> Tuple[float, float]:
    """(R1, R3) of the matched T or π pad of ``rf.attenuators.resistive_pad``; +inf is an open element.

    With k = 10^(−A/20) and e = 1 − k = −expm1: T: R1 = Z0·e/(1 + k), R3 = 2·Z0·k/(e(1 + k));
    π: R1 = Z0(1 + k)/e, R3 = Z0·e(1 + k)/(2k)."""
    a, r = _q(attenuation_db), _q(z0)
    if a < 0 or r <= 0:
        raise ValueError("attenuation must be >= 0 and Z0 > 0")
    if a == 0:
        return (0.0, math.inf) if topology == "T" else (math.inf, 0.0)

    def enclose(p):
        k, e = attenuation_iv(a / 20, p), -exp10m1_iv(Iv(-a / 20), p)
        if topology == "T":
            return [r * e / (1 + k), 2 * r * k / (e * (1 + k))]
        return [r * (1 + k) / e, r * e * (1 + k) / (2 * k)]

    return tuple(certify_all(enclose, 2))
