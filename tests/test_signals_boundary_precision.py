# SPDX-License-Identifier: MIT
"""Float ↔ Decimal precision bound of the SignalsLab boundary adapters (SIG-GAP-07, 2026-12-20).

Claim under test, per scalar output y of an adapter:

    |y − f(x)| <= 1 ulp(f(x))

f(x) is the exact mathematical value for the given float inputs x.  The
reasoning behind the claim:
1. the adapter converts each float exactly (``Decimal(float)``, no error);
2. the canonical engine computes at 50 significant digits;
3. ``float()`` rounds to nearest, so it adds at most 0.5 ulp.

The claim holds whenever the engine's relative error, amplified by the
condition number κ of f, stays below 0.5 ulp ≈ 1e-16, that is for κ ≲ 1e30.

Oracle: mpmath at 80 digits, evaluating the closed forms written here.  It
is independent of the Decimal engines.  The inputs are seeded random draws
over the stated domains.  It is evidence for those draws, not a proof for
every input.  Ill-conditioned inputs (|Γ| → 1 for VSWR, poles of tan) are
outside the sampled domains, and are named in SIGNALS_LAB_BOUNDARIES.md.

For Friis (F, Te, total gain) and the load-based VSWR the bound is also proven
for every valid input (docs/labs/SIGNALS_FLOAT_DECIMAL_BOUND.md); the
adversarial cases below probe the corners of those proofs.

2026-12-21 (third round): every adapter tested here now returns the correctly
rounded value (≤ ½ ulp, certified per call, ``circuits.*.certified_rounding``),
so the thresholds are 0.5 ulp, and the oracles use the exact definitions:
dB data enter as 10^(dB/10) exactly (not through a float x), and |Γ| = 1 is
decided on the exact |Γ|² (no tolerance band).  Bit-exact equality with the
oracle is in tests/test_signals_certified_rounding.py.
"""
import math
import random

import mpmath as mp
import pytest

from academic_core.domain.signals import transmission_lines as tl
from academic_core.domain.signals.gaussian_q import q_func
from academic_core.domain.signals.trs_noise_link import (
    StageNoise,
    compute_free_space_path_loss,
    compute_friis_cascade,
)

mp.mp.dps = 80
N = 400


def ulps(y: float, exact) -> float:
    """Distance from y to the exact value, in units of the float spacing at the exact value."""
    e = float(exact)
    if e == 0:
        return 0.0 if y == 0 else math.inf
    return float(abs(mp.mpf(y) - exact) / mp.mpf(math.ulp(e)))


def _rng(seed):
    return random.Random(seed)


def test_reflection_coefficient_within_one_ulp():
    rng, worst = _rng(1), 0.0
    for _ in range(N):
        zl = complex(rng.uniform(0.1, 500), rng.uniform(-500, 500))
        z0 = rng.uniform(10, 150)
        g = tl.load_reflection_coefficient(zl, z0)
        ex = (mp.mpc(zl) - z0) / (mp.mpc(zl) + z0)
        worst = max(worst, ulps(g.real, ex.real), ulps(g.imag, ex.imag))
    assert worst <= 0.5, worst


def test_vswr_return_and_mismatch_loss_within_one_ulp():
    rng, worst = _rng(2), 0.0
    for _ in range(N):
        g = complex(rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6))  # |Γ| <= 0.85: κ(VSWR) < 15
        m = abs(mp.mpc(g))
        worst = max(worst, ulps(tl.calculate_vswr(g), (1 + m) / (1 - m)),
                    ulps(tl.calculate_return_loss_db(g), -20 * mp.log10(m)),
                    ulps(tl.calculate_mismatch_loss_db(g), -10 * mp.log10(1 - m * m)))
    assert worst <= 0.5, worst


def test_input_impedance_within_one_ulp():
    rng, worst = _rng(3), 0.0
    for _ in range(N):
        zl = complex(rng.uniform(1, 300), rng.uniform(-300, 300))
        gam = complex(rng.uniform(0, 0.3), rng.uniform(1, 40))
        d = rng.uniform(0.001, 0.5)
        zin = tl.input_impedance_line(zl, 50.0, gam, d)
        th = mp.tanh(mp.mpc(gam) * mp.mpf(d))
        ex = 50 * (mp.mpc(zl) + 50 * th) / (50 + mp.mpc(zl) * th)
        if abs(ex) > 1e6:  # near a pole: κ unbounded, outside the claim
            continue
        worst = max(worst, ulps(zin.real, ex.real) if abs(ex.real) > 1e-3 * abs(ex) else 0.0,
                    ulps(zin.imag, ex.imag) if abs(ex.imag) > 1e-3 * abs(ex) else 0.0)
    assert worst <= 0.5, worst


def test_fspl_and_friis_within_one_ulp():
    rng, worst = _rng(4), 0.0
    c = mp.mpf(299792458)
    for _ in range(N):
        d_km, f_mhz = rng.uniform(0.01, 40000), rng.uniform(1, 40000)
        ex = 20 * mp.log10(4 * mp.pi * mp.mpf(d_km) * 1000 * mp.mpf(f_mhz) * 10**6 / c)
        worst = max(worst, ulps(compute_free_space_path_loss(d_km, f_mhz), ex))
        stages = [(rng.uniform(-6, 30), rng.uniform(0.3, 12)) for _ in range(rng.randint(1, 6))]
        rep = compute_friis_cascade([StageNoise(str(i), g, nf) for i, (g, nf) in enumerate(stages)])
        f, _ = _friis_exact(stages)  # exact definition from the dB data
        worst = max(worst, ulps(rep.cascade_noise_factor, f))
    assert worst <= 0.5, worst


def test_q_function_within_one_ulp():
    rng, worst = _rng(5), 0.0
    for _ in range(N):
        x = rng.uniform(0, 30)
        worst = max(worst, ulps(q_func(x), mp.erfc(mp.mpf(x) / mp.sqrt(2)) / 2))
    assert worst <= 0.5, worst


@pytest.mark.parametrize("g", [1 - 1e-9, 1 - 1e-13, 1 - 2 ** -53])
def test_ill_conditioned_vswr_still_rounds_its_exact_input(g):
    """Near |Γ| = 1, κ(VSWR) = 2|Γ|/(1 − |Γ|²) explodes.  Because the input
    conversion is exact, the adapter still returns the correctly rounded value
    of its float input.  With repr conversion the 1 − 1e-9 case was off by 2.8e-8
    relative, and the old 1e-12 tolerance turned 1 − 1e-13 into inf."""
    m = mp.mpf(g)
    assert ulps(tl.calculate_vswr(g), (1 + m) / (1 - m)) <= 0.5


def test_total_reflection_is_decided_on_the_exact_gamma():
    """2026-12-21: the 8-epsilon band (UNIT_GAMMA_TOL) is gone.  A float Γ is classified on its exact
    |Γ|²; total reflection given as a load (Re ZL = 0) is exact whatever the rounding of Γ."""
    assert not hasattr(tl, "UNIT_GAMMA_TOL")
    zl = complex(0.0, 37.0)  # pure reactance: |Γ| = 1 exactly
    assert tl.calculate_vswr_from_load(zl, 50.0) == math.inf
    assert tl.calculate_return_loss_db_from_load(zl, 50.0) == 0.0
    g = tl.load_reflection_coefficient(zl, 50.0)  # each component rounded once
    q = mp.mpf(g.real) ** 2 + mp.mpf(g.imag) ** 2  # exact (mpf products of doubles at 80 digits)
    v = tl.calculate_vswr(g)
    if q == 1:
        assert v == math.inf
    elif q > 1:
        assert math.isnan(v) and math.isnan(tl.calculate_mismatch_loss_db(g))
    else:
        m = mp.sqrt(q)
        assert ulps(v, (1 + m) / (1 - m)) <= 0.5
    # 0.6 + 0.8j as doubles: |Γ|² = 1 + 4.4e-17 exactly, an active load (it was inf inside the band)
    assert mp.mpf(0.6) ** 2 + mp.mpf(0.8) ** 2 > 1
    assert math.isnan(tl.calculate_vswr(complex(0.6, 0.8)))
    assert tl.calculate_vswr(complex(1.0, 0.0)) == math.inf  # Γ = 1 exactly
    assert tl.calculate_vswr(1 - 1e-14) == pytest.approx(2e14, rel=1e-2)  # finite, not inf


# --------------------------------------------------------------------------- adversarial corners (2026-12-20)

def _friis_exact(stages, t0=290.0, tp=290.0):
    """Exact cascade from the dB data: E_i = 10^(NF/10) − 1 (attenuator: (10^(L/10) − 1)·Tp/t0),
    G_i = 10^(G/10), attenuator decided on the exact values (|NF − L| < 1e-3)."""
    acc, ex = mp.mpf(1), mp.mpf(0)
    for g, nf in stages:
        g, nf = mp.mpf(g), mp.mpf(nf)
        if g < 0 and abs(nf + g) < mp.mpf(1e-3):
            e = mp.expm1(-g / 10 * mp.log(10)) * mp.mpf(tp) / mp.mpf(t0)
        else:
            e = mp.expm1(nf / 10 * mp.log(10))  # no cancellation in the oracle either
        ex += e / acc
        acc *= mp.power(10, g / 10)
    return 1 + ex, ex * mp.mpf(t0)


@pytest.mark.parametrize("stages", [
    [(30.0, 1e-12)],                                  # F − 1 ≈ 2.3e-13: Te = t0(F − 1) used to cancel
    [(60.0, 1e-300), (20.0, 3.0)],                    # first stage almost noiseless
    [(-40.0, 40.0)] + [(40.0, 0.5)] * 63,             # 64 stages, huge attenuator first
    [(80.0, 0.01), (80.0, 0.01), (80.0, 0.01)],       # tiny excess everywhere
    [(0.0, 0.0), (0.0, 0.0), (10.0, 1e-200)],          # noiseless stages then an almost noiseless one
])
def test_friis_proven_bound_adversarial(stages):
    rep = compute_friis_cascade([StageNoise(str(i), g, nf) for i, (g, nf) in enumerate(stages)])
    f, te = _friis_exact(stages)
    assert ulps(rep.cascade_noise_factor, f) <= 0.5
    assert ulps(rep.cascade_equivalent_temp_k, te) <= 0.5 if te != 0 else rep.cascade_equivalent_temp_k == 0.0
    gprod = mp.power(10, mp.fsum(mp.mpf(g) for g, _ in stages) / 10)
    assert ulps(rep.total_gain_linear, gprod) <= 0.5


def _vswr_exact(z):
    zz = mp.mpc(z)
    g = abs((zz - 1) / (zz + 1))
    return (1 + g) / (1 - g)


@pytest.mark.parametrize("x", [1e-30, 1e-100, 1e-300, 5e-324, 1e-8, 1e300])
@pytest.mark.parametrize("y", [0.0, 0.3, -7.0, 1e10])
def test_load_based_vswr_near_total_reflection(x, y):
    z = complex(x, y)
    with mp.workdps(700):  # 1 − |Γ| ≈ 2x/|z+1|²: needs digits beyond 1/x
        ex = _vswr_exact(z)
    v = tl.load_reflection_summary(z).vswr
    if ex > mp.mpf(1.7976931348623157e308):
        assert v == math.inf  # correctly rounded overflow
    else:
        assert ulps(v, ex) <= 0.5, (z, v, ex)


def test_load_based_vswr_random_within_one_ulp():
    rng, worst = _rng(6), 0.0
    for _ in range(N):
        z = complex(10 ** rng.uniform(-20, 3), rng.uniform(-50, 50))
        with mp.workdps(120):
            ex = _vswr_exact(z)
        worst = max(worst, ulps(tl.load_reflection_summary(z).vswr, ex))
    assert worst <= 0.5, worst


def test_load_based_classification_is_exact():
    assert tl.load_reflection_summary(complex(0.0, 2.0)).vswr == math.inf      # |Γ| = 1 exactly
    assert tl.load_reflection_summary(complex(0.0, 2.0)).magnitude == 1.0
    assert math.isnan(tl.load_reflection_summary(complex(-1e-300, 1.0)).vswr)  # active, however small
    assert tl.load_reflection_summary(complex(1e-300, 1.0)).vswr == pytest.approx(2e300, rel=1e-15)  # (2√2)²/(4·1e-300)
    assert tl.load_reflection_summary(complex(-1.0, 0.0)).gamma is None        # only exact z = −1
    assert tl.load_reflection_summary(complex(-1.0, 1e-300)).gamma is not None


def _rc_exact(t, ts, a):
    t, ts, a = mp.mpf(t), mp.mpf(ts), mp.mpf(a)
    x = t / ts
    sinc = lambda u: mp.mpf(1) if u == 0 else mp.sin(mp.pi * u) / (mp.pi * u)  # noqa: E731
    if a == 0:
        return sinc(x)
    if 2 * a * abs(x) == 1:
        return mp.pi / 4 * sinc(1 / (2 * a))
    return sinc(x) * mp.cos(mp.pi * a * x) / (1 - (2 * a * x) ** 2)


def _rrc_exact(t, ts, a):
    t, ts, a = mp.mpf(t), mp.mpf(ts), mp.mpf(a)
    x = t / ts
    if x == 0:
        return 1 + a * (4 / mp.pi - 1)
    if a > 0 and abs(4 * a * x) == 1:
        return a / mp.sqrt(2) * ((1 + 2 / mp.pi) * mp.sin(mp.pi / (4 * a)) + (1 - 2 / mp.pi) * mp.cos(mp.pi / (4 * a)))
    return (mp.sin(mp.pi * x * (1 - a)) + 4 * a * x * mp.cos(mp.pi * x * (1 + a))) / (mp.pi * x * (1 - (4 * a * x) ** 2))


def test_raised_cosine_pulses_within_one_ulp():
    from academic_core.domain.signals.trs_digital import raised_cosine_pulse, root_raised_cosine_pulse

    rng, worst = _rng(7), 0.0
    cases = [(rng.uniform(-6, 6), rng.uniform(0.2, 3), rng.uniform(0, 1)) for _ in range(N)]
    for a in (0.25, 0.3, 0.35, 0.5, 1.0):  # at and next to the removable singularities
        for ts in (1.0, 1.7):
            for t in (ts / (2 * a), ts / (4 * a)):
                cases += [(t, ts, a), (math.nextafter(t, 0), ts, a), (math.nextafter(t, 9), ts, a)]
    with mp.workdps(120):
        for t, ts, a in cases:
            for fn, ex in ((raised_cosine_pulse, _rc_exact), (root_raised_cosine_pulse, _rrc_exact)):
                e = ex(t, ts, a)
                if abs(e) < 1e-12:  # zero crossings: relative ulps meaningless there
                    continue
                worst = max(worst, ulps(fn(t, ts, a), e))
    assert worst <= 0.5, worst


@pytest.mark.parametrize("bad", [(-0.1,), (1.0000001,), (math.nan,)])
def test_raised_cosine_rejects_out_of_range_rolloff(bad):
    from academic_core.domain.signals.trs_digital import raised_cosine_pulse, root_raised_cosine_pulse

    for fn in (raised_cosine_pulse, root_raised_cosine_pulse):
        with pytest.raises(ValueError):
            fn(0.3, 1.0, bad[0])  # it was clamped to [0, 1] in silence


def test_bpsk_ber_within_one_ulp():
    from academic_core.domain.signals.trs_digital import ModulationKind, compute_ber

    rng, worst = _rng(8), 0.0
    for _ in range(N):
        db = rng.uniform(-10, 14)
        lin = mp.power(10, mp.mpf(db) / 10)  # exact definition (2026-12-21; was the float 10.0 ** (db/10))
        worst = max(worst, ulps(compute_ber(ModulationKind.BPSK, db), mp.erfc(mp.sqrt(lin)) / 2))
    assert worst <= 0.5, worst


# ---- 2026-12-21: two cancellations found while counting the arithmetic of DELEGA names

def test_abcd_to_s_does_not_reject_a_non_singular_network_by_float_cancellation():
    """A + B/Z0 + C·Z0 + D = 1e16 + 1 + 0 − 1e16 = 1 exactly, but 0 in float. The former float pre-check
    raised ZeroDivisionError; the canonical engine decides singularity on the exact denominator."""
    from academic_core.domain.signals import s_parameters as sp

    s = sp.abcd_to_s(1e16, 1.0, 0.0, -1e16, 1.0)
    # exact S by hand from the textbook formulas with denominator 1
    assert s.s21 == 2 + 0j
    assert s.s12 == -2e32 + 0j  # 2·(AD − BC) = 2·(−1e32)
    assert s.s11 == 2e16 + 0j  # 2e16 + 1 rounds to 2e16
    assert s.s22 == -2e16 + 0j
    with pytest.raises(ZeroDivisionError):  # an exactly singular network is still rejected
        sp.abcd_to_s(1.0, 0.0, 0.0, -1.0, 50.0)


@pytest.mark.parametrize("nf_db", [1e-12, 1e-9, 1e-6, 0.01, 3.0])
def test_link_budget_receiver_temperature_has_no_cancellation(nf_db):
    """Te = T0·(10^(NF/10) − 1) lost digits for small NF; T0·expm1(NF·ln10/10) does not."""
    from academic_core.domain.signals.trs_noise_link import T0_STANDARD, LinkBudgetParameters, compute_link_budget

    rep = compute_link_budget(LinkBudgetParameters(30.0, 12.0, 1.0, 20.0, 2400.0, 10.0, 1.5, 1e6, nf_db, 10.0,
                                                   antenna_temp_k=0.0))
    with mp.workdps(60):
        exact = mp.mpf(T0_STANDARD) * (mp.power(10, mp.mpf(nf_db) / 10) - 1)
    assert abs(mp.mpf(rep.system_temp_k) - exact) / exact < 1e-14


def _shannon_exact(db: float):
    """Independent oracle: non-trivial root of 2^η = 1 + η·x in closed form,
    η = −1/x − W₋₁(−(ln2/x)·2^(−1/x))/ln2 (Lambert W, lower branch; mpmath)."""
    x = mp.power(10, mp.mpf(db) / 10)  # exact definition (2026-12-21; was the float the engine receives)
    if x <= mp.log(2):
        return mp.mpf(0)
    w = mp.lambertw(-(mp.log(2) / x) * mp.power(2, -1 / x), -1)
    return mp.re(-1 / x - w / mp.log(2))


def test_shannon_spectral_efficiency_within_one_ulp():
    """2026-12-21: the former damped fixed point stopped at |Δη| < 1e-5 or 15 steps (0.1 % off at 10 dB,
    451 % at −1.5 dB). Now Newton on the convex g(η) = η − log2(1 + ηx) with the comms log2."""
    from academic_core.domain.signals.trs_digital import shannon_spectral_efficiency

    r = _rng(41)
    pts = [-1.5917, -1.5915, -1.59, -1.5, -1.0, 0.0, 10.0, 200.0] + [r.uniform(-1.59, 60.0) for _ in range(N)]
    for db in pts:
        assert ulps(shannon_spectral_efficiency(db), _shannon_exact(db)) <= 0.5, db
    assert shannon_spectral_efficiency(-1.6) == 0.0  # below ln 2: only η = 0
    assert shannon_spectral_efficiency(-300.0) == 0.0


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_shannon_spectral_efficiency_rejects_non_finite(bad):
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.trs_digital import shannon_spectral_efficiency

    with pytest.raises(SignalsError):
        shannon_spectral_efficiency(bad)


def test_vswr_from_load_canonical_branches():
    """Direct check of the canonical branches (the adapter intercepts Re z = 0 before calling it)."""
    from decimal import Decimal

    from academic_core.domain.circuits.math import DecimalComplex
    from academic_core.domain.circuits.rf.margins import vswr_from_load

    assert vswr_from_load(DecimalComplex(Decimal(0), Decimal("0.5"))).status == "UNSUPPORTED"  # |Γ| = 1
    assert vswr_from_load(DecimalComplex(Decimal(-1), Decimal(0))).status == "UNSUPPORTED"  # Γ undefined
    assert vswr_from_load(DecimalComplex(Decimal("-0.5"), Decimal(1))).status == "UNSUPPORTED"  # active load
    m = vswr_from_load(DecimalComplex(Decimal(1), Decimal(0)))  # matched load
    assert m.status == "FINITE" and m.value == 1
    m = vswr_from_load(DecimalComplex(Decimal(2), Decimal(0)))  # (3 + 1)²/8 = 2
    assert m.status == "FINITE" and m.value == 2


def test_friis_excess_terms_rejects_invalid_stages():
    from decimal import Decimal

    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.satcom.noise import friis_excess_terms

    assert friis_excess_terms([(Decimal("0.5"), Decimal(10)), (Decimal(2), Decimal(4))]) == (
        Decimal("0.5"), Decimal("0.2"))
    for bad in ([(Decimal("-0.5"), Decimal(10))], [(Decimal("-1E-60"), Decimal(10))],
                [(Decimal(1), Decimal(0))], [(Decimal(1), Decimal(-2))], [(1.0, Decimal(2))],
                [(Decimal("NaN"), Decimal(2))], [], [(Decimal(0), Decimal(1))] * 65):
        with pytest.raises(ControlError):
            friis_excess_terms(bad)


@pytest.mark.parametrize("z_load", [30 - 20j, 120 + 45j])
def test_stub_sweep_cut_port_uses_kurokawa_reflection(z_load):
    """A shunt short stub of length 0 shorts the line at the stub: port 1 sees Γ = −1, nothing passes, and
    port 2 sees the shorted line of length d from the Kurokawa reference Z_L:
    Γ = (Zin − Z_L*)/(Zin + Z_L), Zin = j·Z0·tan(βd). The expected value is written by hand in float."""
    from academic_core.domain.signals.touchstone_io import simulate_stub_matched_network
    from academic_core.domain.signals.transmission_lines import StubSolution

    z0, vp, f, d = 50.0, 3e8, 1e9, 0.041
    sol = StubSolution(1, d * f / vp, d, 0.0, 0.0, 0.0, 1 + 0j, z0 + 0j)
    sweep = simulate_stub_matched_network(f, 1.1e9, 2, z_load, z0, vp, sol, "shunt", "short")
    s = sweep.s_matrices[0]
    zin = 1j * z0 * math.tan(2 * math.pi * f / vp * d)
    expected = (zin - z_load.conjugate()) / (zin + z_load)
    assert s.s11 == -1 + 0j and s.s21 == 0j and s.s12 == 0j
    assert abs(s.s22 - expected) < 1e-12
    assert abs(abs(s.s22) - 1.0) < 1e-12  # a lossless short reflects all power at port 2
