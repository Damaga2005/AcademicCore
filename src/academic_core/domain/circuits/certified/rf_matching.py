"""Correctly rounded single- and double-stub matching (lossless lines, real Z0).

Added 2026-12-21 (SignalsLab SIG-GAP-07, fourth round of residual limits).  Same contract as
``certified.rf_lines``.  Electrical lengths come out in turns (d/λ), from exact rational data; metres are
the exact product with λ = vp/f.  The solution set is that of ``rf.matching`` (single stub) and
``circuits.rf_lineas.calc_doble_stub`` (double stub), in closed forms that avoid cancellation:

* Single stub, z = r + jx.  The line brings the load to 1 + jβ (admittance in shunt, impedance in series),
  β = ±√(((r − 1)² + x²)/r), and the stub cancels β.  With Γ(d) = Γ_L·e^(−4πj·d/λ),
  d/λ = (arg Γ_L − arg Γ_d)/(4π) mod 1/2.  The exact case where the reduction would sit on its
  boundary (the load already on the unit circle: d = 0) is decided on the rationals.
* Double stub at spacing d, y_L = g + jb, θ = 2πd: g_max = 1/sin²θ; for g <= g_max, w = ±√(g/sin²θ − g²),
  b_s1 = cot θ − w − b, b_s2 = cot θ − w/g.  sin²θ and cot θ come from the angle 2θ, so they are exact points at
  every multiple of λ/8; elsewhere sin²θ of a binary fraction of λ is irrational (Niven), so
  g = g_max cannot be an undetected tie.  A zero susceptance outside those points needs cot θ to satisfy a
  rational quadratic, which leaves only g = 1 (θ = π/8 multiples give g = 1 too), handled exactly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import List, Tuple

from academic_core.domain.circuits.certified.correct_rounding import (
    PRECISIONS,
    CertificationError,
    certify,
    certify_all,
    round_rational,
)
from academic_core.domain.circuits.certified.rigorous_interval import (
    IntervalError,
    Iv,
    atan2_turns_iv,
    atan_iv,
    bits_for,
    pi_iv,
    sin_cos_pi_iv,
    sqrt_iv,
)
from academic_core.domain.circuits.certified.rf_lines import exact_reflection

__all__ = ["SingleStub", "double_stub", "forbidden_conductance", "single_stub"]

_HALF, _QUARTER = Fraction(1, 2), Fraction(1, 4)


def _q(x) -> Fraction:
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("input must be finite")
    return Fraction(x)


def _atan_turns(x: Iv, p: int) -> Iv:
    """atan(x)/(2π), in (−1/4, 1/4)."""
    return atan_iv(x, p) / (2 * pi_iv(bits_for(p) + 8))


def _mod_half(x: Iv) -> Iv:
    """x modulo 1/2 in [0, 1/2); IntervalError (refine) while x straddles a multiple of 1/2."""
    k = math.floor(x.lo / _HALF)
    if math.floor(x.hi / _HALF) != k:
        raise IntervalError("the length straddles a multiple of λ/2")
    return x - k * _HALF


def _stub_turns(b: Iv, tangent: bool, p: int) -> Iv:
    """l/λ of a stub: tan(2πl/λ) = b (``tangent``) or −cot(2πl/λ) = b, in [0, 1/2)."""
    return _mod_half(_atan_turns(b, p)) if tangent else _QUARTER + _atan_turns(b, p)


@dataclass(frozen=True)
class SingleStub:
    distance_lambda: float
    distance_m: float
    stub_length_lambda: float
    stub_length_m: float
    stub_value: float          # normalised susceptance (shunt) or reactance (series) added by the stub
    transformed_admittance: complex


def single_stub(zl, z0, f, vp, topology: str, stub_type: str) -> List[SingleStub]:
    """Both solutions; shunt: β > 0 (admittance at the tap) first; series: β < 0 (impedance) first."""
    zl = complex(zl)
    rl, xl, z = _q(zl.real), _q(zl.imag), _q(z0)
    if rl <= 0:
        raise ValueError("Re(ZL) must be > 0")
    lam = _q(vp) / _q(f)
    r, x = rl / z, xl / z
    if r == 1 and x == 0:
        raise ValueError("matched load: no stub to solve")
    shunt = topology == "shunt"
    gr, gi = exact_reflection((r, x), Fraction(1))
    b2 = ((r - 1) ** 2 + x * x) / r
    mod2 = r * r + x * x
    # immittance whose real part must become 1; if it already is 1, one tap is exactly at the load (d = 0)
    direct = (r / mod2, -x / mod2) if shunt else (r, x)
    tangent = (stub_type == "open") == shunt
    out = []
    for sg in ((1, -1) if shunt else (-1, 1)):
        at_load = direct[0] == 1 and direct[1] * sg > 0

        def enclose(p, sg=sg, at_load=at_load):
            beta = sqrt_iv(Iv(b2), p) * sg
            if at_load:
                d = Iv(0)
            else:
                # Γ_d = ∓jβ/(2 + jβ); arg(jβ/(2 + jβ)) = sg·π/2 − atan(β/2)
                arg = sg * _QUARTER - _atan_turns(beta / 2, p) + (_HALF if shunt else 0)
                d = _mod_half((atan2_turns_iv(gi, gr, p) - arg) / 2)
            ln = _stub_turns(-beta, tangent, p)
            im = beta if shunt else -beta / (1 + b2)
            return [d, d * lam, ln, ln * lam, -beta, im]

        v = certify_all(enclose, 6)
        re = 1.0 if shunt else round_rational(1 / (1 + b2))
        out.append(SingleStub(v[0], v[1], v[2], v[3], v[4], complex(re, v[5])))
    return out


def _sin2_cot(d: Fraction, p: int) -> Tuple[Iv, Iv]:
    """(sin²θ, cot θ) for θ = 2πd, from 2θ = π·(4d)."""
    s2, c2 = sin_cos_pi_iv(4 * d, p)
    sin2 = (1 - c2) / 2
    return sin2, s2 / (2 * sin2)


def _spacing(spacing_lambda) -> Fraction:
    d = _q(spacing_lambda) % _HALF
    if d == 0:
        raise ValueError("double-stub spacing must not be a multiple of lambda/2")
    return d


def forbidden_conductance(spacing_lambda) -> float:
    """1/sin²(2πd/λ)."""
    d = _spacing(spacing_lambda)
    return certify(lambda p: 1 / _sin2_cot(d, p)[0])


def double_stub(zl, z0, spacing_lambda, stub_type: str) -> Tuple[bool, List[Tuple[float, float]]]:
    """(matchable, [(l1/λ, l2/λ), …]) ordered by the first stub's susceptance (ascending)."""
    zl = complex(zl)
    rl, xl, z, d = _q(zl.real), _q(zl.imag), _q(z0), _spacing(spacing_lambda)
    if rl <= 0:
        raise ValueError("Re(ZL) must be > 0")
    m2 = rl * rl + xl * xl
    g, b = rl * z / m2, -xl * z / m2
    for p in PRECISIONS:
        try:
            gap = 1 / _sin2_cot(d, p)[0] - g
        except IntervalError:
            continue
        if gap.sign() is not None:
            break
    else:
        raise CertificationError("the forbidden region could not be decided")
    if gap.sign() < 0:
        return False, []
    tangent = stub_type == "open"

    def enclose(p):
        sin2, cot = _sin2_cot(d, p)
        if g == 1:  # w = ±cot θ exactly: one branch needs no second stub (b_s2 = 0)
            pairs = [(Iv(-b), Iv(0)), (2 * cot - b, 2 * cot)]
            if cot.hi <= 0:
                pairs.reverse()
        else:
            w = sqrt_iv(g * (1 / sin2 - g), p)
            pairs = [(cot - ws - b, cot - ws / g) for ws in (w, -w)]
        return [_stub_turns(bs, tangent, p) for pair in pairs for bs in pair]

    v = certify_all(enclose, 4)
    return True, [(v[0], v[1]), (v[2], v[3])]
