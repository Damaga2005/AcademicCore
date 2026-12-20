# SPDX-License-Identifier: MIT
"""Float ↔ Decimal precision bound of the SignalsLab boundary adapters (SIG-GAP-07, 2026-12-20).

Claim under test, per scalar output y of an adapter:

    |y − f(x)| <= 1 ulp(f(x))

f(x) is the exact mathematical value for the given float inputs x.  The
reasoning behind the claim:
1. the adapter converts each float exactly (``Decimal(repr(x))``, no error);
2. the canonical engine computes at 50 significant digits;
3. ``float()`` rounds to nearest, so it adds at most 0.5 ulp.

The claim holds whenever the engine's relative error, amplified by the
condition number κ of f, stays below 0.5 ulp ≈ 1e-16, that is for κ ≲ 1e30.

Oracle: mpmath at 80 digits, evaluating the closed forms written here.  It
is independent of the Decimal engines.  The inputs are seeded random draws
over the stated domains.  It is evidence for those draws, not a proof for
every input.  Ill-conditioned inputs (|Γ| → 1 for VSWR, poles of tan) are
outside the sampled domains, and are named in SIGNALS_LAB_BOUNDARIES.md.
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
    assert worst <= 1.0, worst


def test_vswr_return_and_mismatch_loss_within_one_ulp():
    rng, worst = _rng(2), 0.0
    for _ in range(N):
        g = complex(rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6))  # |Γ| <= 0.85: κ(VSWR) < 15
        m = abs(mp.mpc(g))
        worst = max(worst, ulps(tl.calculate_vswr(g), (1 + m) / (1 - m)),
                    ulps(tl.calculate_return_loss_db(g), -20 * mp.log10(m)),
                    ulps(tl.calculate_mismatch_loss_db(g), -10 * mp.log10(1 - m * m)))
    assert worst <= 1.0, worst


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
    assert worst <= 1.0, worst


def test_fspl_and_friis_within_one_ulp():
    rng, worst = _rng(4), 0.0
    c = mp.mpf(299792458)
    for _ in range(N):
        d_km, f_mhz = rng.uniform(0.01, 40000), rng.uniform(1, 40000)
        ex = 20 * mp.log10(4 * mp.pi * mp.mpf(d_km) * 1000 * mp.mpf(f_mhz) * 10**6 / c)
        worst = max(worst, ulps(compute_free_space_path_loss(d_km, f_mhz), ex))
        stages = [(rng.uniform(-6, 30), rng.uniform(0.3, 12)) for _ in range(rng.randint(1, 6))]
        rep = compute_friis_cascade([StageNoise(str(i), g, nf) for i, (g, nf) in enumerate(stages)])
        # the adapter's own conversion: F_i = 10^(NF/10), G_i = 10^(G/10) in float
        # (StageNoise's float properties)
        fs = [mp.mpf(1) + mp.mpf(StageNoise("x", g, nf).equivalent_temp_at(290.0)) / 290 for g, nf in stages]
        gs = [mp.mpf(StageNoise("x", g, nf).gain_linear) for g, nf in stages]
        acc, f = mp.mpf(1), mp.mpf(0)
        for k, (fi, gi) in enumerate(zip(fs, gs)):
            f += fi if k == 0 else (fi - 1) / acc
            acc *= gi
        worst = max(worst, ulps(rep.cascade_noise_factor, f))
    assert worst <= 1.0, worst


def test_q_function_within_one_ulp():
    rng, worst = _rng(5), 0.0
    for _ in range(N):
        x = rng.uniform(0, 30)
        worst = max(worst, ulps(q_func(x), mp.erfc(mp.mpf(x) / mp.sqrt(2)) / 2))
    assert worst <= 1.0, worst


@pytest.mark.parametrize("g", [1 - 1e-9, 1 - 1e-13])
def test_ill_conditioned_vswr_still_rounds_its_exact_input(g):
    """Near |Γ| = 1, κ(VSWR) = 2|Γ|/(1 − |Γ|²) explodes.  Because the input
    conversion is exact, the adapter still returns the correctly rounded value
    of its float input.  With repr conversion the 1 − 1e-9 case was off by 2.8e-8
    relative, and the old 1e-12 tolerance turned 1 − 1e-13 into inf."""
    m = mp.mpf(g)
    assert ulps(tl.calculate_vswr(g), (1 + m) / (1 - m)) <= 1.0


def test_total_reflection_band_is_a_few_ulp():
    from academic_core.domain.signals.transmission_lines import UNIT_GAMMA_TOL

    assert UNIT_GAMMA_TOL < 2e-15
    zl = complex(0.0, 37.0)  # pure reactance: |Γ| = 1 up to float rounding
    g = tl.load_reflection_coefficient(zl, 50.0)
    assert abs(abs(g) - 1) <= UNIT_GAMMA_TOL and tl.calculate_vswr(g) == math.inf
    assert tl.calculate_vswr(1 - 1e-14) == pytest.approx(2e14, rel=1e-2)  # finite, not inf
