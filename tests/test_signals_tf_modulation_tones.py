"""Independent checks of TransferFunctionZ.modulated_by_cosine,
passband_character and response_to_tones (added for ES-10).

Oracles: numpy (impulse response times cosine, long simulated filtering with
scipy.signal.lfilter after the transient), and fail-closed cases.
"""

import math

import numpy as np
import pytest
from scipy.signal import lfilter

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.transfer_function import TransferFunctionZ

SYSTEMS = [
    ([1.0], [1.0, -0.5]),
    ([1.0, 0.3], [1.0, -0.9, 0.2]),
    ([0.2, 0.4, 0.2], [1.0, 0.1, 0.3]),
]


@pytest.mark.parametrize("b,a", SYSTEMS)
@pytest.mark.parametrize("F0", [0.0, 0.5, 1.0, 0.1, 0.25, 0.37])
def test_modulated_impulse_response_vs_numpy(b, a, F0):
    H = TransferFunctionZ(b=b, a=a)
    n = np.arange(40)
    imp = np.zeros(40)
    imp[0] = 1.0
    ref = lfilter(b, a, imp) * np.cos(2 * np.pi * F0 * n)
    got = H.modulated_by_cosine(F0).impulse_response(40)
    assert np.allclose(np.real(got), ref, atol=1e-10)


def test_half_integer_modulation_keeps_order_and_real_coefficients():
    H = TransferFunctionZ(b=[1.0, 0.3], a=[1.0, -0.9, 0.2])
    for F0 in (0.5, 1.5, 1.0):
        G = H.modulated_by_cosine(F0)
        assert len(G.a) == len(H.a) and len(G.b) == len(H.b)
    G = H.modulated_by_cosine(0.1)
    assert all(abs(c.imag) == 0.0 for c in G.b + G.a)  # imaginary parts stripped when ~0


def test_passband_character():
    assert TransferFunctionZ(b=[1.0], a=[1.0, -0.5]).passband_character() == "lowpass"
    assert TransferFunctionZ(b=[1.0], a=[1.0, 0.5]).passband_character() == "highpass"
    assert TransferFunctionZ(b=[1.0, 0.0, -1.0]).passband_character() == "other"  # band-pass
    assert TransferFunctionZ(b=[2.0]).passband_character() == "other"  # flat
    assert TransferFunctionZ(b=[1.0, 1.0, 1.0]).passband_character() == "other"  # max F=0, null F=1/3
    assert TransferFunctionZ(b=[1.0, -1.0, 1.0]).passband_character() == "other"  # max F=0.5, null F=1/6
    for c in (0.5, -0.3, 0.8):  # all-pass: |H| = 1 up to rounding
        assert TransferFunctionZ(b=[c, 1.0], a=[1.0, c]).passband_character() == "other"


@pytest.mark.parametrize("b,a", SYSTEMS)
def test_response_to_tones_vs_simulation(b, a):
    tones = [(3.0, 0.0, "cos"), (2.0, 0.1, "sin"), (-1.5, 0.3, "cos"), (0.7, 0.5, "cos")]
    n = np.arange(400)
    x = sum(A * (np.cos if k == "cos" else np.sin)(2 * np.pi * F * n) for A, F, k in tones)
    y = lfilter(b, a, x)
    r = TransferFunctionZ(b=b, a=a).response_to_tones(tones)
    for m in range(350, 400):
        assert r.value_at(m) == pytest.approx(y[m], abs=1e-9)


def test_response_to_tones_fail_closed():
    with pytest.raises(SignalsError):  # unstable: no steady state
        TransferFunctionZ(b=[1.0], a=[1.0, -1.5]).response_to_tones([(1.0, 0.1, "cos")])
    with pytest.raises(SignalsError):  # complex coefficients
        TransferFunctionZ(b=[1.0], a=[1.0, 0.5j]).response_to_tones([(1.0, 0.1, "cos")])
    with pytest.raises(SignalsError):
        TransferFunctionZ(b=[1.0], a=[1.0, -0.5]).response_to_tones([(1.0, 0.1, "tan")])
    with pytest.raises(SignalsError):
        TransferFunctionZ(b=[1.0]).modulated_by_cosine(math.inf)
