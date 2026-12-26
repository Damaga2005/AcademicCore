# SPDX-License-Identifier: MIT
"""Correctly rounded SignalsLab adapters (SIG-GAP-07, third round, 2026-12-21).

Claim under test: each adapter output is RN(f(x)), the double nearest (ties to
even) to the exact value of its formula with the float inputs read as exact
rationals and dB inputs entering as 10^(dB/10) exactly.  The adapters get it from
``circuits.certified``, which certify it per call
(Ziv: a rigorous enclosure whose two ends round to the same double) and fail
closed otherwise.  The proof is in docs/labs/SIGNALS_FLOAT_DECIMAL_BOUND.md §C.

What these tests add to that proof (they are evidence, not proof):

* kernel lemmas checked against independent oracles: ``round_rational`` against
  CPython's int/int (correctly rounded), and every enclosure against mpmath;
* bit-exact equality of every adapter with an independent oracle on seeded
  samples, exact cases and adversarial corners.  The oracle is mpmath at 120
  digits, rounded through ``Fraction`` (CPython's int/int), so it shares no code
  with the kernel.  It could disagree with RN(f) only if f lay within ~1e-120 of
  a rounding midpoint; no draw here does (the test would then fail, never pass
  wrongly);
* the fail-closed path (``CertificationError``);
* a differential check, engine (Decimal, measured) vs certified, ≤ 1 ulp.
"""
from __future__ import annotations

import math
import random
from decimal import Decimal
from fractions import Fraction

import mpmath as mp
import pytest

from academic_core.domain.circuits.certified import correct_rounding as CR
from academic_core.domain.circuits.certified import rigorous_interval as RI
from academic_core.domain.circuits.certified.rigorous_interval import Iv
from academic_core.domain.signals import transmission_lines as tl
from academic_core.domain.signals.gaussian_q import q_func
from academic_core.domain.signals.trs_digital import (
    ModulationKind,
    ber_square_qam,
    compute_ber,
    es_n0_db_from_eb_n0,
    raised_cosine_pulse,
    root_raised_cosine_pulse,
    shannon_spectral_efficiency,
)
from academic_core.domain.signals.trs_noise_link import (
    StageNoise,
    compute_free_space_path_loss,
    compute_friis_cascade,
)

DPS = 120
N = 120


def rn(x) -> float:
    """Independent RN oracle: the exact rational of an mpf, rounded by CPython's int/int."""
    x = mp.mpf(x)
    if mp.isinf(x):
        return math.inf if x > 0 else -math.inf
    sign, man, exp, _ = x._mpf_  # value = (−1)^sign · man · 2^exp, exactly
    q = Fraction(-man if sign else man) * (Fraction(2) ** exp)
    try:
        return q.numerator / q.denominator
    except OverflowError:
        return math.inf if q > 0 else -math.inf


def same(a: float, b: float) -> bool:
    return a == b or (math.isnan(a) and math.isnan(b))


@pytest.fixture(autouse=True)
def _dps():
    with mp.workdps(DPS):
        yield


def _m(q: Fraction):
    return mp.mpf(q.numerator) / q.denominator


# =========================================================================== kernel

def test_round_rational_matches_cpython_division():
    r = random.Random(1)
    for _ in range(20000):
        n = r.getrandbits(r.randint(1, 200)) * r.choice((1, -1))
        d = r.getrandbits(r.randint(1, 200)) or 1
        q = Fraction(n, d) * Fraction(2) ** r.randint(-1200, 1200)
        try:
            ref = q.numerator / q.denominator
        except OverflowError:
            ref = math.inf if q > 0 else -math.inf
        assert CR.round_rational(q) == ref, q


@pytest.mark.parametrize("x", [1.0, 3.0, 0.1, 2.5e-320, 1e-310, 5e-324, 1.7976931348623155e308])
def test_round_rational_ties_go_to_even(x):
    nx = math.nextafter(x, math.inf)
    mid = (Fraction(x) + Fraction(nx)) / 2
    assert CR.round_rational(mid) == mid.numerator / mid.denominator
    assert CR.round_rational(-mid) == -(mid.numerator / mid.denominator)


def test_round_rational_overflow_and_underflow():
    big = Fraction(2) ** 1024
    assert CR.round_rational(big) == math.inf and CR.round_rational(-big) == -math.inf
    # the largest double plus less than half an ulp still rounds to it
    top = Fraction(1.7976931348623157e308)
    assert CR.round_rational(top + Fraction(2) ** 969 / 3) == 1.7976931348623157e308
    assert CR.round_rational(Fraction(1, 2 ** 1076)) == 0.0
    assert math.copysign(1, CR.round_rational(-Fraction(1, 2 ** 1076))) == -1


def _inside(iv: Iv, ref) -> bool:
    return _m(iv.lo) <= ref <= _m(iv.hi)


def test_kernel_enclosures_contain_the_mpmath_value():
    r = random.Random(2)
    for _ in range(N):
        p = r.choice((30, 60))
        x = Fraction(r.uniform(-30, 30))
        assert _inside(RI.exp_iv(Iv(x), p), mp.exp(_m(x)))
        y = Fraction(r.uniform(1e-3, 1e3))
        assert _inside(RI.ln_iv(Iv(y), p), mp.log(_m(y)))
        assert _inside(RI.log10_iv(Iv(y), p), mp.log10(_m(y)))
        assert _inside(RI.sqrt_iv(Iv(y), p), mp.sqrt(_m(y)))
        z = Fraction(r.choice((r.uniform(-3, 3), r.uniform(-1e6, 1e6), r.uniform(-1e-8, 1e-8), r.uniform(-1e15, 1e15))))
        s, c = RI.sin_cos_iv(Iv(z), p)
        assert _inside(s, mp.sin(_m(z))) and _inside(c, mp.cos(_m(z)))
        e = Fraction(r.choice((r.uniform(-0.5, 0.5), r.uniform(-1e-200, 1e-200), r.uniform(-5, 5))))
        assert _inside(RI.expm1_iv(Iv(e), p), mp.expm1(_m(e)))
        a = Fraction(r.choice((r.uniform(-8, 8), r.uniform(5, 38), r.uniform(0, 1e-3), r.uniform(4.9, 5.1))))
        assert _inside(RI.gauss_tail_iv(Iv(a), p), mp.erfc(_m(a) / mp.sqrt(2)) / 2)
        w = Fraction(r.uniform(-2, 2))
        assert _inside(RI.sinc_series_iv(Iv(w), p), mp.sin(_m(w)) / _m(w) if w else mp.mpf(1))
    assert _inside(RI.pi_iv(400), mp.pi)


def test_kernel_point_cases_are_exact():
    assert RI.log10_iv(Iv(Fraction(1, 1000)), 30).is_point and RI.log10_iv(Iv(1000), 30).lo == 3
    assert RI.exp10_iv(Iv(-2), 30).lo == Fraction(1, 100)
    assert RI.sqrt_iv(Iv(Fraction(9, 16)), 30).lo == Fraction(3, 4)
    s, c = RI.sin_cos_iv(Iv(0), 30)
    assert s.is_point and s.lo == 0 and c.is_point and c.lo == 1
    assert RI.expm1_iv(Iv(0), 30).is_point
    assert RI.gauss_tail_iv(Iv(40), 30).hi < Fraction(1, 2 ** 1100)  # rounds to 0, rigorously


def test_kernel_fails_closed_out_of_range():
    with pytest.raises(RI.IntervalError):
        RI.exp10_iv(Iv(10 ** 6), 30)  # 10^(10^6): beyond the supported exponent range
    with pytest.raises(RI.IntervalError):
        RI.ln_iv(Iv(-1, 1), 30)
    with pytest.raises(RI.IntervalError):
        Iv(1) / Iv(-1, 1)


def test_certify_fails_closed_on_an_exact_midpoint():
    mid = (Fraction(1) + Fraction(math.nextafter(1.0, 2.0))) / 2
    with pytest.raises(CR.CertificationError):
        CR.certify(lambda p: Iv(mid - Fraction(1, 10 ** p), mid + Fraction(1, 10 ** p)))
    with pytest.raises(CR.CertificationError):  # every precision raises IntervalError
        CR.certify(lambda p: Iv(1) / Iv(-1, 1))
    assert CR.certify(lambda p: Iv(mid)) == 1.0  # an exact tie is a point: ties to even


# =========================================================================== RF

def _gamma(zl, z0):
    return (mp.mpc(zl) - z0) / (mp.mpc(zl) + z0)


def test_rf_adapters_are_correctly_rounded():
    r = random.Random(3)
    for _ in range(N):
        zl = complex(r.uniform(-50, 200), r.uniform(-300, 300))
        z0 = r.choice((50.0, 75.0, r.uniform(1, 500)))
        g = tl.load_reflection_coefficient(zl, z0)
        G = _gamma(zl, z0)
        assert g == complex(rn(G.real), rn(G.imag))
        m = abs(mp.mpc(g))
        assert tl.reflection_polar_deg(g)[0] == rn(m)
        assert same(tl.calculate_vswr(g), rn((1 + m) / (1 - m)) if m < 1 else (math.inf if m == 1 else math.nan))
        if m > 0:
            assert tl.calculate_return_loss_db(g) == rn(-20 * mp.log10(m))
            assert tl.calculate_insertion_loss_db(g) == rn(-20 * mp.log10(m))
        if m < 1:
            assert tl.calculate_mismatch_loss_db(g) == rn(-10 * mp.log10(1 - m * m))
        mL = abs(G)
        assert same(tl.calculate_vswr_from_load(zl, z0), rn((1 + mL) / (1 - mL)) if mL < 1 else math.nan)
        assert tl.calculate_return_loss_db_from_load(zl, z0) == rn(-20 * mp.log10(mL))
        al = r.choice((0.0, r.uniform(0, 0.5), r.uniform(0, 1e-6)))
        be, d = r.uniform(0.1, 50), r.uniform(0, 10)
        th = mp.tanh(mp.mpf(al) * d + 1j * mp.mpf(be) * d)
        Z = z0 * (mp.mpc(zl) + z0 * th) / (z0 + mp.mpc(zl) * th)
        assert tl.input_impedance_line(zl, z0, complex(al, be), d) == complex(rn(Z.real), rn(Z.imag))
        GD = mp.mpc(g) * mp.exp(-2 * (mp.mpf(al) * d + 1j * mp.mpf(be) * d))
        assert tl.reflection_at_distance(g, complex(al, be), d) == complex(rn(GD.real), rn(GD.imag))
        f, vp, adb = r.uniform(1e6, 1e10), r.uniform(1e8, 3e8), r.choice((0.0, r.uniform(0, 3)))
        pc = tl.calculate_propagation_constant(f, vp, adb)
        assert pc == complex(rn(mp.mpf(adb) * mp.log(10) / 20), rn(2 * mp.pi * mp.mpf(f) / vp))
        assert tl.calculate_wavelength(f, vp) == rn(mp.mpf(vp) / f)
        zn = tl.normalized_impedance(zl, z0)
        assert zn == complex(rn(mp.mpf(zl.real) / z0), rn(mp.mpf(zl.imag) / z0))
        z = complex(r.uniform(-2, 5), r.uniform(-5, 5))
        s = tl.load_reflection_summary(z)
        Gz = _gamma(z, 1)
        assert s.gamma == complex(rn(Gz.real), rn(Gz.imag)) and s.magnitude == rn(abs(Gz))
        mz = abs(Gz)
        assert same(s.vswr, rn((1 + mz) / (1 - mz)) if mz < 1 else math.nan)


def test_rf_exact_cases():
    # lossless line, reactive load: Z_in is exactly reactive (Re = 0.0 exactly)
    for zl in (complex(0, 30), 0j, complex(0, -7.5)):
        zin = tl.input_impedance_line(zl, 50.0, complex(0, 2 * math.pi), 0.1)
        assert zin.real == 0.0
    # matched load and d = 0
    assert tl.input_impedance_line(50 + 0j, 50.0, complex(0.1, 3), 2.0) == 50 + 0j
    assert tl.input_impedance_line(10 + 5j, 50.0, complex(0.1, 3), 0.0) == 10 + 5j
    # very lossy line: Z_in → Z0 and the e^(−2αd) term is enclosed without being built
    assert tl.input_impedance_line(10 + 5j, 50.0, complex(1e5, 3), 2.0) == 50 + 0j
    # RL of |Γ| = 0.1 is 20 dB exactly; Γ = 0 → inf; Γ = 1 → VSWR inf, ML inf
    assert tl.calculate_return_loss_db(0.1) == 20.0
    assert tl.calculate_return_loss_db(0j) == math.inf
    assert tl.calculate_vswr(1 + 0j) == math.inf and tl.calculate_mismatch_loss_db(-1 + 0j) == math.inf
    assert tl.calculate_vswr(0j) == 1.0 and tl.calculate_mismatch_loss_db(0j) == 0.0
    # reflection of a reactive load: total reflection decided on the exact Γ
    assert tl.calculate_vswr_from_load(complex(0, 37), 50.0) == math.inf
    assert tl.calculate_return_loss_db_from_load(complex(0, 37), 50.0) == 0.0
    assert tl.load_reflection_summary(complex(0, 2)).magnitude == 1.0
    # an active load just outside the unit circle, however close, is NaN (no band)
    assert math.isnan(tl.calculate_vswr(complex(0.6, 0.8)))  # |Γ|² = 1 + 4.4e-17 exactly
    with pytest.raises(ZeroDivisionError):
        tl.load_reflection_coefficient(-50 + 0j, 50.0)


@pytest.mark.parametrize("g", [1 - 2 ** -53, 1 - 2 ** -52, 0.9999999999999999, 1 - 1e-12])
def test_vswr_adversarial_near_total_reflection(g):
    m = mp.mpf(g)
    assert tl.calculate_vswr(g) == rn((1 + m) / (1 - m))
    assert tl.calculate_mismatch_loss_db(g) == rn(-10 * mp.log10(1 - m * m))


# =========================================================================== satcom

def _friis_exact(stages, t0):
    acc, ex, terms = mp.mpf(1), mp.mpf(0), []
    for g, nf, tp in stages:
        g, nf, tp = mp.mpf(g), mp.mpf(nf), mp.mpf(tp)
        if g < 0 and abs(nf + g) < mp.mpf(1e-3):
            e = mp.expm1(-g / 10 * mp.log(10)) * tp / t0
        else:
            e = mp.expm1(nf / 10 * mp.log(10))  # no cancellation in the oracle either
        terms.append(e / acc)
        ex += e / acc
        acc *= mp.power(10, g / 10)
    return terms, ex


def test_friis_and_fspl_are_correctly_rounded():
    r = random.Random(9)
    c0 = mp.mpf(299792458)
    for _ in range(N):
        d_km, f_mhz = r.uniform(0.001, 40000), r.uniform(1, 1e5)
        assert compute_free_space_path_loss(d_km, f_mhz) == rn(20 * mp.log10(4 * mp.pi * mp.mpf(d_km) * 1000
                                                                              * mp.mpf(f_mhz) * 10 ** 6 / c0))
        st = []
        for _k in range(r.randint(1, 5)):
            if r.random() < 0.3:
                L = r.uniform(0.1, 10)
                st.append((-L, L + r.uniform(-5e-4, 5e-4), r.choice((290.0, r.uniform(0, 400)))))
            else:
                st.append((r.uniform(-10, 40), r.choice((0.0, r.uniform(0, 10), r.uniform(0, 1e-9))), 290.0))
        t0 = r.choice((290.0, 300.0))
        rep = compute_friis_cascade([StageNoise(str(i), g, nf, tp) for i, (g, nf, tp) in enumerate(st)], t0)
        terms, ex = _friis_exact(st, t0)
        F = 1 + ex
        S = mp.fsum(mp.mpf(g) for g, _, _ in st)
        assert rep.cascade_noise_factor == rn(F)
        assert rep.cascade_noise_figure_db == rn(10 * mp.log10(F))
        assert rep.cascade_equivalent_temp_k == rn(t0 * ex)
        assert rep.total_gain_linear == rn(mp.power(10, S / 10))
        assert rep.total_gain_db == rn(S)
        ref = [rn(10 * mp.log10(1 + terms[0]))] + [(-math.inf if t == 0 else rn(10 * mp.log10(t)))
                                                   for t in terms[1:]]
        assert rep.stage_contributions_db == ref
        g, nf, tp = st[0]
        s0 = StageNoise("x", g, nf, tp)
        e0 = (terms[0])  # first term has no gain divisor
        assert s0.noise_factor_at(t0) == rn(1 + e0)
        assert s0.equivalent_temp_at(t0) == rn(t0 * e0) if e0 != 0 else s0.equivalent_temp_at(t0) == 0.0
        assert s0.gain_linear == rn(mp.power(10, mp.mpf(g) / 10))


def test_friis_exact_cases():
    # a single stage: NF of the cascade is the NF given, exactly (10·log10(10^(NF/10)) = NF)
    for nf in (1e-12, 0.5, 3.0, 7.3):
        rep = compute_friis_cascade([StageNoise("a", 20.0, nf)])
        assert rep.cascade_noise_figure_db == nf
    rep = compute_friis_cascade([StageNoise("a", 10.0, 0.0), StageNoise("b", -3.0, 0.0)])
    assert rep.cascade_noise_factor == 1.0 and rep.cascade_equivalent_temp_k == 0.0
    assert rep.stage_contributions_db == [0.0, -math.inf] and rep.total_gain_db == 7.0
    assert rep.total_gain_linear == rn(mp.power(10, mp.mpf(7) / 10))
    assert compute_friis_cascade([StageNoise("a", 30.0, 3.0), StageNoise("b", -30.0, 0.5)]).total_gain_linear == 1.0
    # tiny NF: Te = t0·(10^(NF/10) − 1) formed without cancellation
    s = StageNoise("lna", 20.0, 1e-12)
    assert s.equivalent_temp_at(290.0) == rn(290 * (mp.power(10, mp.mpf(1e-12) / 10) - 1))


def test_passive_attenuator_decision_is_exact():
    assert StageNoise("att", -3.0, 3.0009).is_passive_attenuator
    assert not StageNoise("att", -3.0, 3.0011).is_passive_attenuator
    nf = 3.0 + 1e-3  # |NF − L| computed in float could round onto the 1e-3 boundary; the exact one decides
    exact = abs(Fraction(nf) - Fraction(3.0)) < Fraction(1e-3)
    assert StageNoise("att", -3.0, nf).is_passive_attenuator == exact
    assert not StageNoise("amp", 3.0, 3.0).is_passive_attenuator
    # the threshold is the float literal 1e-3 read exactly (0.001000000000000000020816…), not 1/1000:
    # |NF − L| = 1e-3 − 1e-20 lies between the two, and the float subtraction rounds it back to 1e-3
    st = StageNoise("att", -1e-20, 1e-3)
    assert Fraction(1, 1000) < Fraction(1e-3) - Fraction(1e-20) < Fraction(1e-3)
    assert st.is_passive_attenuator
    assert not (abs(1e-3 - abs(-1e-20)) < 1e-3)  # the former float rule said "not an attenuator"


# =========================================================================== comms

def _sinc(u):
    return mp.mpf(1) if u == 0 else mp.sinpi(u) / (mp.pi * u)


def _rc(t, ts, a):
    u, a = mp.mpf(t) / ts, mp.mpf(a)
    if a == 0:
        return _sinc(u)
    if u == 0:
        return mp.mpf(1)
    s = 2 * a * abs(u)
    if s == 1:
        return mp.pi / 4 * _sinc(1 / (2 * a))
    return _sinc(u) * mp.cospi(a * u) / (1 - s * s)


def _rrc(t, ts, a):
    x, a = mp.mpf(t) / ts, mp.mpf(a)
    if a == 0:
        return _sinc(x)
    if x == 0:
        return 1 + a * (4 / mp.pi - 1)
    if 4 * a * abs(x) == 1:
        return a / mp.sqrt(2) * ((1 + 2 / mp.pi) * mp.sin(mp.pi / (4 * a)) + (1 - 2 / mp.pi) * mp.cos(mp.pi / (4 * a)))
    return (mp.sinpi(x * (1 - a)) + 4 * a * x * mp.cospi(x * (1 + a))) / (mp.pi * x * (1 - (4 * a * x) ** 2))


def _Q(x):
    return mp.erfc(mp.mpf(x) / mp.sqrt(2)) / 2


def test_q_is_correctly_rounded_for_any_sign():
    r = random.Random(5)
    for _ in range(N):
        x = r.choice((r.uniform(-8, 8), r.uniform(0, 38), r.uniform(-1e-5, 1e-5), r.uniform(38, 45), -r.uniform(30, 1e3)))
        assert q_func(x) == rn(_Q(x)), x
    assert q_func(0.0) == 0.5 and q_func(40.0) == 0.0 and q_func(-40.0) == 1.0 and q_func(1e300) == 0.0


def test_pulses_are_correctly_rounded():
    r = random.Random(7)
    cases = [(r.uniform(-6, 6), r.choice((1.0, 1.7, 1e-6)), r.uniform(0, 1)) for _ in range(N)]
    for a in (0.25, 0.3, 0.35, 0.5, 1.0):  # at and next to the removable singularities and the nodes
        for ts in (1.0, 1.7):
            for t in (ts / (2 * a), ts / (4 * a), ts, 2 * ts, 0.75 * ts):
                cases += [(t, ts, a), (math.nextafter(t, 0), ts, a), (math.nextafter(t, 9), ts, a)]
    for t, ts, a in cases:
        assert raised_cosine_pulse(t, ts, a) == rn(_rc(t, ts, a)), (t, ts, a)
        assert root_raised_cosine_pulse(t, ts, a) == rn(_rrc(t, ts, a)), (t, ts, a)


def test_pulse_exact_cases():
    for a in (0.0, 0.35, 1.0):
        assert raised_cosine_pulse(0.0, 1.0, a) == 1.0
        for k in (1, 2, -3):
            assert raised_cosine_pulse(float(k), 1.0, a) == 0.0  # Nyquist nodes: exact zeros
    assert raised_cosine_pulse(0.75, 1.0, 1.0 / 3.0 * 2) == rn(_rc(0.75, 1.0, 1.0 / 3.0 * 2))
    assert raised_cosine_pulse(1.5, 1.0, 1.0) == 0.0  # cos(π·a·u) = 0 with 1 − (2au)² ≠ 0
    assert root_raised_cosine_pulse(0.75, 1.0, 1.0) == 0.0  # both RRC terms vanish exactly
    assert root_raised_cosine_pulse(0.0, 1.0, 0.0) == 1.0


def _cho_yoon(M, x):
    """Exact Gray square-QAM BER, Cho and Yoon, IEEE Trans. Commun. 50(7), 2002: written apart from the engine."""
    side, bits = math.isqrt(M), int(math.log2(M)) // 2
    total = mp.mpf(0)
    for k in range(1, bits + 1):
        for i in range(side - side // 2 ** k):
            total += (-1) ** (i * 2 ** (k - 1) // side) * (2 ** (k - 1) - (2 * i * 2 ** (k - 1) + side) // (2 * side)) \
                * mp.erfc((2 * i + 1) * mp.sqrt(3 * bits * x / (M - 1)))
    return total / side / bits


def _psk8(x):
    """Exact Gray 8-PSK BER: the phase density integrated with mpmath, sector by sector."""
    g = 3 * x
    density = lambda a: (mp.exp(-g) / (2 * mp.pi) + mp.sqrt(g / mp.pi) * mp.cos(a) / 2  # noqa: E731
                         * mp.exp(-g * mp.sin(a) ** 2) * (1 + mp.erf(mp.sqrt(g) * mp.cos(a))))
    gray = (0b000, 0b001, 0b011, 0b010, 0b110, 0b111, 0b101, 0b100)
    h, total = mp.pi / 4, mp.mpf(0)
    for j in range(1, 8):
        bits = mp.mpf(sum((gray[i] ^ gray[(i + j) % 8]).bit_count() for i in range(8))) / 8
        total += bits * mp.quad(density, [(2 * j - 1) * mp.pi / 8 + h * f for f in (0, .005, .025, .125, .5, .875, .975, .995, 1)])
    return total / 3


@pytest.mark.parametrize("db", [-10.0, 0.0, 6.0, 14.0, 20.0])
def test_psk8_ber_against_the_phase_density(db):
    """Not correctly rounded (float quadrature): 1e-11 relative is what 200 Gauss nodes give up to 20 dB."""
    ref = float(_psk8(mp.power(10, mp.mpf(db) / 10)))
    assert compute_ber(ModulationKind.PSK8, db) == pytest.approx(ref, rel=1e-11)


def test_ber_is_correctly_rounded_from_the_exact_db_definition():
    r = random.Random(11)
    pts = [r.uniform(-10, 30) for _ in range(N // 2)] + [0.0, 10.0, 20.0, -10.0]
    for db in pts:
        x = mp.power(10, mp.mpf(db) / 10)
        assert compute_ber(ModulationKind.BPSK, db) == rn(_Q(mp.sqrt(2 * x)))
        assert compute_ber(ModulationKind.QPSK, db) == rn(_Q(mp.sqrt(2 * x)))
        assert compute_ber(ModulationKind.BFSK, db) == rn(_Q(mp.sqrt(x)))
        for kind, M in ((ModulationKind.QAM16, 16), (ModulationKind.QAM64, 64), (None, 256)):
            ref = rn(_cho_yoon(M, x))  # 2026-12-24: the exact BER; before, SER/k
            assert ber_square_qam(M, db) == ref
            if kind is not None:
                assert compute_ber(kind, db) == ref
        for k in (1, 2, 3, 4, 6):
            assert es_n0_db_from_eb_n0(db, k) == rn(mp.mpf(db) + 10 * mp.log10(k))
    assert es_n0_db_from_eb_n0(3.0, 1) == 3.0 and es_n0_db_from_eb_n0(5.0, 10) == 15.0


def _shannon(db):
    x = mp.power(10, mp.mpf(db) / 10)
    if x <= mp.log(2):
        return mp.mpf(0)
    w = mp.lambertw(-(mp.log(2) / x) * mp.power(2, -1 / x), -1)
    return mp.re(-1 / x - w / mp.log(2))


def test_shannon_is_correctly_rounded():
    r = random.Random(13)
    pts = [-1.5917, -1.59176, -1.5915, -1.59, -1.0, 0.0, 10.0, 200.0] + [r.uniform(-1.59, 60) for _ in range(30)]
    for db in pts:
        assert shannon_spectral_efficiency(db) == rn(_shannon(db)), db
    # just below / above the exact threshold 10·log10(ln 2) = −1.5917600346881...
    thr = float(10 * mp.log10(mp.log(2)))
    for db in (math.nextafter(thr, -9), thr, math.nextafter(thr, 9), math.nextafter(math.nextafter(thr, 9), 9)):
        assert shannon_spectral_efficiency(db) == rn(_shannon(db)), db


# =========================================================================== differential: engine vs certified

def test_engine_and_certified_values_agree_within_one_ulp():
    """The canonical Decimal engines (measured) and the certified values (proven) are two independent
    implementations of the same formulas: they agree to ≤ 1 ulp on these draws."""
    from academic_core.domain.circuits.comms import metrics, pulse
    from academic_core.domain.circuits.certified import rf_lines as crf
    from academic_core.domain.circuits.rf import margins

    def ulp_gap(a, b):
        return abs(a - b) / math.ulp(b) if b else abs(a)

    r = random.Random(17)
    for _ in range(N // 2):
        g = complex(r.uniform(-0.7, 0.7), r.uniform(-0.7, 0.7))
        eng = float(margins.vswr(tl._dc(g)).value)
        assert ulp_gap(eng, crf.vswr(g)) <= 1.0
        x = r.uniform(0, 30)
        assert ulp_gap(float(metrics.q_function(Decimal(x))), q_func(x)) <= 1.0
        t, a = r.uniform(-4, 4), r.uniform(0.05, 1)
        assert ulp_gap(float(pulse.raised_cosine(Decimal(t), Decimal(1), Decimal(a))), raised_cosine_pulse(t, 1.0, a)) <= 1.0


# =========================================================================== rigour at low precision
# At the working precisions the true value sits far inside each enclosure, so dropping an error term
# rarely changes a rounded result (mutation testing showed it).  At the lowest precision (p = 1, i.e.
# ~27 bits) and on wide interval arguments the error terms are as large as the radii, so these dense
# containment checks catch a missing or misdirected term.

def _pts(lo: Fraction, hi: Fraction, k: int):
    return [lo, hi] + [lo + (hi - lo) * Fraction(i, k) for i in range(1, k)]


def test_interval_arguments_enclose_every_point_at_low_precision():
    r = random.Random(23)
    for _ in range(60):
        c = Fraction(r.uniform(-12, 12))
        w = Fraction(r.choice((r.uniform(0, 0.5), r.uniform(0, 1e-6))))
        X = Iv(c, c + w)
        s, co = RI.sin_cos_iv(X, 1)
        for x in _pts(X.lo, X.hi, 16):
            assert _inside(s, mp.sin(_m(x))) and _inside(co, mp.cos(_m(x))), (float(c), float(w))
        Wc = Fraction(r.uniform(-1.9, 1.4))
        W = Iv(Wc, Wc + min(w, Fraction(1, 2)))
        sw = RI.sinc_series_iv(W, 1)
        for x in _pts(W.lo, W.hi, 16):
            assert _inside(sw, mp.sin(_m(x)) / _m(x) if x else mp.mpf(1))
        E = Iv(c / 24, c / 24 + w / 4)
        ew = RI.expm1_iv(E, 1)
        for x in _pts(E.lo, E.hi, 16):
            assert _inside(ew, mp.expm1(_m(x)))
        A = Iv(abs(c) / 2, abs(c) / 2 + w)
        qa = RI.gauss_tail_iv(A, 1)
        for x in _pts(A.lo, A.hi, 16):
            assert _inside(qa, mp.erfc(_m(x) / mp.sqrt(2)) / 2)


def test_series_helpers_enclose_at_low_bits():
    r = random.Random(29)
    for bits in (6, 8, 12, 16):
        for _ in range(40):
            y = Fraction(r.randint(-2 << bits, 2 << bits), 1 << bits)  # dyadic |y| <= 2
            s, c = RI._sin_cos_dyadic(y, bits)
            assert _inside(s, mp.sin(_m(y))) and _inside(c, mp.cos(_m(y))), (bits, y)
            wa = abs(y)
            assert _inside(RI._sinc_point(wa, bits), mp.sin(_m(wa)) / _m(wa) if wa else mp.mpf(1))
            h = Fraction(r.randint(-(1 << bits) // 2, (1 << bits) // 2), 1 << bits) or Fraction(1, 1 << bits)
            assert _inside(RI._expm1_ratio_point(h, bits), mp.expm1(_m(h)) / _m(h)), (bits, h)
            a = Fraction(r.randint(1, 5 << bits), 1 << bits)  # dyadic 0 < a <= 5
            for out_bits in (bits, bits + 4):
                S = RI._gauss_series(a, bits, out_bits)
                am = _m(a)
                ref = (mp.mpf(1) / 2 - mp.erfc(am / mp.sqrt(2)) / 2) / (mp.exp(-am * am / 2) / mp.sqrt(2 * mp.pi))
                assert _inside(S, ref), (bits, out_bits, a)
        P, E = RI._pi_fixed(bits)
        assert _m(Fraction(P - E, 1 << bits)) <= mp.pi <= _m(Fraction(P + E, 1 << bits))
        for _ in range(40):
            q = Fraction(r.randint(1, 10 ** 6), r.randint(1, 10 ** 6))
            assert _m(RI._sqrt_down(q, bits)) <= mp.sqrt(_m(q)) <= _m(RI._sqrt_up(q, bits))


def test_pi_times_keeps_absolute_accuracy_for_huge_arguments():
    for q in (Fraction(10) ** 300, Fraction(3, 7) * Fraction(2) ** 900, Fraction(1, 3)):
        iv = RI.pi_times(q, 30)
        assert iv.width() <= Fraction(1, 2 ** (RI.bits_for(30) - 8))
        assert _inside(iv, mp.pi * _m(q))


def test_negative_results_below_the_smallest_subnormal_round_to_minus_zero():
    v = CR.round_interval(Iv(-Fraction(1, 2 ** 1100), -Fraction(1, 2 ** 1101)))
    assert v == 0.0 and math.copysign(1.0, v) == -1.0
    assert math.copysign(1.0, CR.round_interval(Iv(Fraction(1, 2 ** 1101), Fraction(1, 2 ** 1100)))) == 1.0
