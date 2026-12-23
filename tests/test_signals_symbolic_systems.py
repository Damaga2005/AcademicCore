"""Property tests of symbolic_systems with numeric oracles (NumPy/SciPy on
instances) and fail-closed cases."""

from __future__ import annotations

import numpy as np
import pytest
import sympy as sp
from scipy import integrate

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.symbolic_systems import (
    bandlimited_sampled_energy_factor,
    inner_product,
    is_harmonic_of,
    magnitude_squared_jw,
    orthogonality_report,
    proves_magnitude_below_one,
    sensitivity_functions,
    sinusoid_frequency,
    tdm_timing,
)

s = sp.Symbol("s")
w = sp.Symbol("omega", real=True)
t = sp.Symbol("t", real=True)


def test_sensitivity_and_magnitude_vs_numeric():
    K = sp.Symbol("K", positive=True)
    st = sensitivity_functions(2 / (s ** 2 + 3 * s + 1), K, s)
    for Kv in (0.5, 3.0):
        for wv in (0.0, 0.7, 5.0):
            G = 2 / ((1j * wv) ** 2 + 3j * wv + 1)
            S_num = 1 / (1 + Kv * G)
            assert complex(st.S.subs({K: Kv, s: 1j * wv})) == pytest.approx(S_num)
            assert complex(st.S.subs({K: Kv, s: 1j * wv}) + st.T.subs({K: Kv, s: 1j * wv})) == pytest.approx(1)
            assert float(magnitude_squared_jw(st.S, s, w).subs({K: Kv, w: wv})) == pytest.approx(abs(S_num) ** 2)


def test_below_one_proof_is_not_granted_when_false_or_undecided():
    K = sp.Symbol("K", positive=True)
    k_any = sp.Symbol("k", real=True)
    assert proves_magnitude_below_one(1 / (s + 1 + K), s, w) is True
    # |1/(s+1)| at w = 0 equals 1: not strictly below one -> False
    assert proves_magnitude_below_one(1 / (s + 1), s, w) is False
    # resonant: peak above 1 for small damping -> False
    assert proves_magnitude_below_one(1 / (s ** 2 + sp.Rational(1, 10) * s + 1), s, w) is False
    # sign of k unknown -> undecided -> False (fail closed)
    assert proves_magnitude_below_one((s + 1) / (s + 1 + k_any), s, w) is False


def test_inner_products_and_orthogonality_vs_quadrature():
    n = sp.Symbol("n", positive=True, integer=True)
    x, y = sp.cos(2 * sp.pi * n * t), 2 * sp.sin(4 * sp.pi * n * t)
    ip = inner_product(x, y, t, 0, 1 / (2 * n))
    for nv in (1, 2, 5):
        ref, _ = integrate.quad(lambda tt: np.cos(2 * np.pi * nv * tt) * 2 * np.sin(4 * np.pi * nv * tt), 0, 1 / (2 * nv))
        assert float(ip.subs(n, nv)) == pytest.approx(ref, abs=1e-10)
    rep = orthogonality_report(sp.sqrt(2) * sp.cos(2 * sp.pi * t), sp.sqrt(2) * sp.sin(2 * sp.pi * t), t, 0, 1)
    assert rep.orthogonal and rep.orthonormal and not rep.not_orthogonal


def test_sinusoid_frequency_and_harmonics():
    n = sp.Symbol("n", positive=True, integer=True)
    assert sinusoid_frequency(3 * sp.cos(6 * sp.pi * t + 1), t) == 3
    assert sinusoid_frequency(sp.sin(-4 * sp.pi * n * t), t) == 2 * n
    assert is_harmonic_of(sp.cos(2 * sp.pi * t), sp.cos(6 * sp.pi * t), t)
    assert not is_harmonic_of(sp.cos(2 * sp.pi * t), sp.cos(3 * sp.pi * t), t)  # ratio 3/2
    assert not is_harmonic_of(sp.cos(2 * sp.pi * t), sp.cos(2 * sp.pi * t), t)  # same frequency
    with pytest.raises(SignalsError):
        sinusoid_frequency(sp.cos(t) + sp.sin(2 * t), t)
    with pytest.raises(SignalsError):
        sinusoid_frequency(sp.cos(t ** 2), t)


def test_tdm_and_sampled_energy():
    tt = tdm_timing(4000, 4)
    assert tt.max_sampling_period == sp.Rational(1, 8000)
    assert tt.max_slot == sp.Rational(1, 32000)
    assert tt.multiplex_rate == 32000
    assert bandlimited_sampled_energy_factor(sp.Rational(1, 4), 2) == 2
    with pytest.raises(SignalsError):  # undersampled
        bandlimited_sampled_energy_factor(1, 1)
    T = sp.Symbol("T", positive=True)
    with pytest.raises(SignalsError):  # cannot prove T <= 1/(2B)
        bandlimited_sampled_energy_factor(1, T)
    # numeric oracle: g = sinc(t) (band 1/2), T = 1/2: int g^2 = 1 = T * sum g(nT)^2
    nn = np.arange(-20000, 20001)
    assert 0.5 * np.sum(np.sinc(nn * 0.5) ** 2) == pytest.approx(1.0, abs=1e-4)


def test_orthogonality_undecided_and_second_norm():
    a = sp.Symbol("a", real=True)
    undecided = orthogonality_report(a * sp.cos(2 * sp.pi * t), sp.cos(2 * sp.pi * t), t, 0, 1)
    assert not undecided.orthogonal and not undecided.not_orthogonal  # a may be 0
    rep = orthogonality_report(sp.sqrt(2) * sp.cos(2 * sp.pi * t), 2 * sp.sin(2 * sp.pi * t), t, 0, 1)
    assert rep.orthogonal and not rep.orthonormal  # ||y||^2 = 2


def test_sinusoid_frequency_negative_symbolic_coefficient():
    b = sp.Symbol("b", negative=True)
    assert sp.simplify(sinusoid_frequency(sp.cos(b * t), t) + b / (2 * sp.pi)) == 0
