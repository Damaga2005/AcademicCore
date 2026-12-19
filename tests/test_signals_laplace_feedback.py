"""Inverse Laplace, partial fractions, feedback and stable gain ranges (2026-12-19).

Independent evidence: scipy.signal.residue / impulse as oracles, closed forms,
and Routh-Hurwitz conditions for second order loops. Not a proof of general
correctness: only the named rational functions are exercised.
"""
import math
import random

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.transfer_function import TransferFunctionS


def test_inverse_laplace_matches_scipy_impulse_on_random_stable_systems():
    sig = pytest.importorskip("scipy.signal")
    np = pytest.importorskip("numpy")
    rng = random.Random(7)
    for _ in range(12):
        poles = [-rng.uniform(0.3, 4.0) for _ in range(rng.randint(1, 4))]
        den = list(np.poly(poles))
        num = [rng.uniform(-2.0, 2.0) for _ in range(len(den) - 1)]
        tf = TransferFunctionS(num=num, den=den)
        ts = np.linspace(0.0, 4.0, 9)
        _, h = sig.impulse((num, den), T=ts)
        for t, ref in zip(ts, h):
            assert tf.inverse_laplace_at(float(t)) == pytest.approx(float(ref), rel=1e-6, abs=1e-9)


def test_partial_fractions_with_repeated_and_complex_poles_match_scipy_residue():
    sig = pytest.importorskip("scipy.signal")
    tf = TransferFunctionS(num=[1.0, 0.0, 2.0], den=[1.0, 5.0, 11.0, 13.0, 6.0])  # (s+1)(s+2)(s^2+2s+3)
    r, p, _ = sig.residue([1.0, 0.0, 2.0], [1.0, 5.0, 11.0, 13.0, 6.0])
    got = [(pp, c) for pp, j, c in tf.partial_fractions() if j == 1]
    assert len(got) == len(p) == 4
    for pr, cr in zip(p, r):
        pg, cg = min(got, key=lambda item: abs(item[0] - complex(pr)))
        assert pg == pytest.approx(complex(pr), abs=1e-6)
        assert cg == pytest.approx(complex(cr), abs=1e-6)


def test_triple_pole_closed_form_and_causality():
    tf = TransferFunctionS(num=[5.0], den=[1.0, 6.0, 12.0, 8.0])
    for t in (0.1, 1.0, 3.0):
        assert tf.inverse_laplace_at(t) == pytest.approx(2.5 * t * t * math.exp(-2.0 * t), rel=1e-6)
    assert tf.inverse_laplace_at(-0.5) == 0.0


def test_improper_transfer_function_fails_closed():
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[1.0, 1.0], den=[1.0, 2.0]).inverse_laplace_at(1.0)


def test_feedback_matches_black_formula():
    g = TransferFunctionS(num=[2.0, 2.0], den=[1.0, 10.0, 25.0])
    h = g.feedback(3.0)
    for s in (0j, 1j, complex(2.0, -1.0)):
        gv = g.evaluate_s(s)
        assert h.evaluate_s(s) == pytest.approx(3.0 * gv / (1.0 + 3.0 * gv), rel=1e-12)


def test_stable_gain_intervals_second_order_routh_oracle():
    # G = 1 / (s^2 + s - 2) -> D + K N = s^2 + s + (K - 2): Hurwitz iff K > 2
    g = TransferFunctionS(num=[1.0], den=[1.0, 1.0, -2.0])
    (lo, hi), = g.stable_gain_intervals(-50.0, 50.0)
    assert (lo, hi) == pytest.approx((2.0, 50.0))
    # G = 1 / (s (s+1) (s+2)): s^3 + 3 s^2 + 2 s + K, Routh -> 0 < K < 6
    g3 = TransferFunctionS(num=[1.0], den=[1.0, 3.0, 2.0, 0.0])
    (lo3, hi3), = g3.stable_gain_intervals(-20.0, 20.0)
    assert lo3 == pytest.approx(0.0, abs=1e-9)
    assert hi3 == pytest.approx(6.0, abs=1e-9)


def test_stable_gain_intervals_checked_against_pole_sweep():
    g = TransferFunctionS(num=[1.0, -1.0], den=[1.0, 1.0])
    intervals = g.stable_gain_intervals(-5.0, 5.0)
    for i in range(-49, 50):
        k = i / 10.0 + 0.003
        inside = any(a < k < b for a, b in intervals)
        assert inside == g.feedback(k).is_stable, k


def test_stable_gain_intervals_rejects_bad_range():
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[1.0], den=[1.0, 1.0]).stable_gain_intervals(1.0, 1.0)


def test_first_order_constructors_and_final_value():
    g = TransferFunctionS.first_order_from_step(step_amplitude=4.0, final_value=2.0, t63=0.25)
    assert g.evaluate_s(0j) == pytest.approx(0.5)
    assert g.poles()[0] == pytest.approx(-4.0)
    assert g.step_final_value(4.0) == pytest.approx(2.0)
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[1.0], den=[1.0, -1.0]).step_final_value()
    with pytest.raises(SignalsError):
        TransferFunctionS.first_order_from_step(0.0, 1.0, 1.0)
    with pytest.raises(SignalsError):
        TransferFunctionS.first_order_from_gain_tau(1.0, 0.0)


def test_rl_lowpass_half_power_at_r_over_l():
    tf = TransferFunctionS.rl_lowpass(R=2.0, L=0.5)
    assert tf.half_power_hz() == pytest.approx(4.0 / (2.0 * math.pi), rel=1e-9)
    with pytest.raises(SignalsError):
        TransferFunctionS.rl_lowpass(R=-1.0, L=1.0)


def test_rl_lowpass_unit_dc_gain():
    assert TransferFunctionS.rl_lowpass(R=2.0, L=0.5).evaluate_s(0j) == pytest.approx(1.0)


# --- bandpass_from_asymptotes: el sistema sintetizado reproduce los datos ----------
# Oraculo independiente: scipy.signal.freqs evalua |H(jw)| y las raices del
# denominador (numpy) dan la estabilidad; los datos se reconstruyen desde H.

@pytest.mark.parametrize("c0,ci,w0,m", [(4.0, 100.0, 5.0, 50.0), (0.5, 3.0, 2.0, 1.0),
                                        (10.0, 1.0, 0.1, 0.5), (2.0, 8.0, 7.0, 1.1)])
def test_bandpass_from_asymptotes_reproduces_statement_data(c0, ci, w0, m):
    import numpy as np
    from scipy.signal import freqs
    from academic_core.domain.signals.transfer_function import TransferFunctionS

    tf = TransferFunctionS.bandpass_from_asymptotes(c0, ci, w0, m)
    num, den = list(tf.num), list(tf.den)
    assert all(r.real < 0 for r in np.roots(den))
    _, h = freqs(num, den, worN=[w0, 1e-6, 1e9])
    assert abs(h[0]) == pytest.approx(m, rel=1e-9)
    assert abs(h[1]) / 1e-6 == pytest.approx(c0, rel=1e-5)
    assert abs(h[2]) * 1e9 == pytest.approx(ci, rel=1e-5)


def test_bandpass_from_asymptotes_rejects_infeasible():
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.transfer_function import TransferFunctionS

    # peak value K/a must exceed |H| anywhere; at w0=sqrt(b) |H|=K/a: asking more than
    # the asymptotic bound at an off-resonance point with a->0 is impossible
    with pytest.raises(SignalsError):
        TransferFunctionS.bandpass_from_asymptotes(4.0, 100.0, 1.0, 1000.0)
    for bad in ((0.0, 1.0, 1.0, 1.0), (1.0, -1.0, 1.0, 1.0), (1.0, 1.0, 0.0, 1.0), (1.0, 1.0, 1.0, 0.0)):
        with pytest.raises(SignalsError):
            TransferFunctionS.bandpass_from_asymptotes(*bad)
