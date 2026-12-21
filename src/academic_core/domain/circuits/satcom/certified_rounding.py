"""Correctly rounded binary64 values of free-space loss and the Friis cascade from dB data.

Added 2026-12-21 (SignalsLab SIG-GAP-07, third round of residual limits).  Inputs are
binary64 numbers read as the exact rationals they are, and dB data enter through their
exact definition 10^(dB/10): the dB → linear conversion is inside the guarantee.  Each
output is the double nearest to the exact value (ties to even), certified per call by
``correct_rounding.certify_all`` (Ziv's strategy), or the call fails closed with
``CertificationError``.  Formulas are those of ``satcom.link.fspl_db`` and
``satcom.noise.friis_excess_terms``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import List, Sequence, Tuple

from academic_core.domain.circuits.math.correct_rounding import certify, certify_all, round_rational
from academic_core.domain.circuits.math.rigorous_interval import (
    Iv,
    exp10_iv,
    exp10m1_iv,
    log10_iv,
    pi_times,
)

__all__ = ["FriisRounded", "db_to_linear", "fspl_db", "friis_from_db", "is_passive_attenuator",
           "stage_equivalent_temp", "stage_noise_factor"]

_C0 = Fraction(299792458)
#: |NF − L| below this marks a passive attenuator (float literal 1e-3, read exactly)
_ATTENUATOR_TOL = Fraction(1e-3)


def _q(x) -> Fraction:
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("input must be finite")
    return Fraction(x)


def fspl_db(distance_km, frequency_mhz) -> float:
    """20·log10(4π·d/λ) with d = d_km·10^3 m and λ = c/(f_MHz·10^6), correctly rounded."""
    ratio = 4 * _q(distance_km) * _q(frequency_mhz) * 10 ** 9 / _C0
    return certify(lambda p: 20 * log10_iv(pi_times(ratio, p), p))


def is_passive_attenuator(gain_db, noise_figure_db) -> bool:
    """g < 0 and |NF − |g|| < 1e-3, decided on the exact values (no float subtraction)."""
    g, nf = _q(gain_db), _q(noise_figure_db)
    return g < 0 and abs(nf - (-g)) < _ATTENUATOR_TOL


def db_to_linear(db) -> float:
    """10^(dB/10), correctly rounded (exact for a multiple of 10 dB)."""
    d = _q(db)
    return certify(lambda p: exp10_iv(Iv(d / 10), p))


def _stage_excess(g: Fraction, nf: Fraction, tp: Fraction, t0: Fraction, p: int) -> Iv:
    if g < 0 and abs(nf + g) < _ATTENUATOR_TOL:
        return exp10m1_iv(Iv(-g / 10), p) * (tp / t0)  # (L − 1)·Tp/t0
    return exp10m1_iv(Iv(nf / 10), p)  # 10^(NF/10) − 1


def stage_noise_factor(gain_db, noise_figure_db, physical_temp_k, t0) -> float:
    """F of one stage at t0: 1 + (L − 1)·Tp/t0 for a passive attenuator, else 10^(NF/10)."""
    g, nf, tp, t = _q(gain_db), _q(noise_figure_db), _q(physical_temp_k), _q(t0)
    return certify(lambda p: 1 + _stage_excess(g, nf, tp, t, p))


def stage_equivalent_temp(gain_db, noise_figure_db, physical_temp_k, t0) -> float:
    """Te = t0·(F − 1) of one stage, formed as t0·E without the cancellation of F − 1."""
    g, nf, tp, t = _q(gain_db), _q(noise_figure_db), _q(physical_temp_k), _q(t0)
    return certify(lambda p: _stage_excess(g, nf, tp, t, p) * t)


@dataclass(frozen=True)
class FriisRounded:
    total_gain_db: float
    total_gain_linear: float
    noise_factor: float
    noise_figure_db: float
    equivalent_temp_k: float
    contributions_db: List[float]


def friis_from_db(stages: Sequence[Tuple[float, float, float]], t0) -> FriisRounded:
    """Friis cascade of stages (gain_dB, NF_dB, physical temperature K) at reference t0.

    Excess factor of stage i: E_i = 10^(NF/10) − 1, or for a passive attenuator
    (10^(L/10) − 1)·Tp/t0 with L = −g; term T_i = E_i·10^(−S_i/10), S_i = g_1 + … + g_{i−1} (exact sum).
    F = 1 + ΣT, Te = t0·ΣT, NF = 10·log10 F, G = 10^(Σg/10); contribution of stage 1 is
    10·log10(1 + T_1), of stage i > 1 10·log10 T_i (−inf when T_i is exactly 0)."""
    t0q = _q(t0)
    parsed = []
    for g_db, nf_db, tp in stages:
        g, nf, tpq = _q(g_db), _q(nf_db), _q(tp)
        att = g < 0 and abs(nf + g) < _ATTENUATOR_TOL
        parsed.append((g, nf, tpq, att))
    sums = []
    acc = Fraction(0)
    for g, *_ in parsed:
        sums.append(acc)
        acc += g
    total_db = acc
    n = len(parsed)

    def excess(i, p):
        g, nf, tpq, _ = parsed[i]
        return _stage_excess(g, nf, tpq, t0q, p)

    def terms(p):
        return [excess(i, p) * exp10_iv(Iv(-sums[i] / 10), p) for i in range(n)]

    # an exactly noiseless stage (NF = 0 dB, or an attenuator at 0 K) has the exact term 0
    zero = [excess(i, 30).is_point and excess(i, 30).lo == 0 for i in range(n)]

    def enclose(p):
        ts = terms(p)
        tot = ts[0]
        for t in ts[1:]:
            tot = tot + t
        f = 1 + tot
        out = [exp10_iv(Iv(total_db / 10), p), f, 10 * log10_iv(f, p), tot * t0q, 10 * log10_iv(1 + ts[0], p)]
        out += [Iv(0) if zero[i] else 10 * log10_iv(ts[i], p) for i in range(1, n)]
        return out

    vals = certify_all(enclose, 4 + n)
    contribs = [vals[4]] + [(-math.inf if zero[i] else vals[4 + i]) for i in range(1, n)]
    return FriisRounded(round_rational(total_db), vals[0], vals[1], vals[2], vals[3], contribs)
