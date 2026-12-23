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

from academic_core.domain.circuits.certified.correct_rounding import certify, certify_all, round_rational
from academic_core.domain.circuits.certified.rigorous_interval import (
    Iv,
    exp10_iv,
    exp10m1_iv,
    log10_iv,
    pi_times,
)
from academic_core.domain.circuits.satcom.constants import BOLTZMANN_J_K

__all__ = ["FriisRounded", "LinkBudgetRounded", "link_budget", "db_to_linear", "fspl_db", "friis_from_db", "is_passive_attenuator",
           "stage_equivalent_temp", "stage_noise_factor"]

_C0 = Fraction(299792458)
_K = Fraction(BOLTZMANN_J_K)  # the exact SI decimal, not its double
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


@dataclass(frozen=True)
class LinkBudgetRounded:
    eirp_dbm: float
    free_space_loss_db: float
    wavelength_m: float
    prx_dbm: float
    noise_floor_dbm: float
    system_temp_k: float
    g_over_t_dbk: float
    sensitivity_dbm: float
    fade_margin_db: float
    after_tx_loss_dbm: float
    after_path_dbm: float
    after_rx_antenna_dbm: float


def link_budget(*, ptx_dbm, gtx_dbi, ltx_db, distance_km, frequency_mhz, grx_dbi, lrx_db, misc_db,
                bandwidth_hz, nf_db, snr_db, ta_k, t0) -> LinkBudgetRounded:
    """The whole budget from its dB data (added 2026-12-21, fourth round), each output rounded once:

    EIRP = Ptx − Ltx + Gtx; Prx = EIRP − FSPL − Lmisc + Grx − Lrx; Tsys = Ta + t0·(10^(NF/10) − 1);
    G/T = Grx − Lrx − 10·log10 Tsys; N = 10·log10(k·Tsys·B) + 30 dBm; sensitivity = N + SNR; margin = Prx − sensitivity.
    Levels are not re-added from rounded levels, so a displayed sum may differ in its last bit."""
    ptx, gtx, ltx, grx, lrx, misc = map(_q, (ptx_dbm, gtx_dbi, ltx_db, grx_dbi, lrx_db, misc_db))
    bw, nf, snr, ta, t0q = map(_q, (bandwidth_hz, nf_db, snr_db, ta_k, t0))
    if ta == 0 and nf == 0:
        raise ValueError("Tsys = 0 K")
    ratio = 4 * _q(distance_km) * _q(frequency_mhz) * 10 ** 9 / _C0
    eirp = ptx - ltx + gtx

    def enclose(p):
        fspl = 20 * log10_iv(pi_times(ratio, p), p)
        tsys = ta + exp10m1_iv(Iv(nf / 10), p) * t0q
        noise = 10 * log10_iv(tsys * (_K * bw), p) + 30
        prx = (eirp + grx - lrx - misc) - fspl
        return [fspl, prx, noise, tsys, (grx - lrx) - 10 * log10_iv(tsys, p), noise + snr,
                prx - noise - snr, (eirp) - fspl, (eirp + grx) - fspl]

    v = certify_all(enclose, 9)
    return LinkBudgetRounded(
        eirp_dbm=round_rational(eirp), free_space_loss_db=v[0],
        wavelength_m=round_rational(_C0 / (_q(frequency_mhz) * 10 ** 6)), prx_dbm=v[1], noise_floor_dbm=v[2],
        system_temp_k=v[3], g_over_t_dbk=v[4], sensitivity_dbm=v[5], fade_margin_db=v[6],
        after_tx_loss_dbm=round_rational(ptx - ltx), after_path_dbm=v[7], after_rx_antenna_dbm=v[8])
