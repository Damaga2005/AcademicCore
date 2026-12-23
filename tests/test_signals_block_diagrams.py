"""Property tests for block_diagrams, inverse_dtft and the new TF constructors.

Independent oracles: scipy.signal (ss2tf, freqz, freqs), numpy root-finding of the
closed-loop characteristic polynomial on a dense K grid (sampled, so it is evidence
for the candidate set, not a proof), and numpy.fft for the inverse DTFT.
"""

import math

import numpy as np
import pytest
from scipy import signal as sps

from academic_core.domain.signals.block_diagrams import (
    open_loop_from_closed_loop,
    z_delay,
    z_feedback_loop,
    z_gain,
    z_parallel,
    z_series,
    z_stable_gain_intervals,
)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.inverse_dtft import inverse_dtft, inverse_dtft_polar
from academic_core.domain.signals.transfer_function import TransferFunctionS, TransferFunctionZ


def _freq_z(tf, w):
    _, h = sps.freqz(np.real(tf.b), np.real(tf.a), worN=w)
    return h


W = np.linspace(0.05, 3.0, 17)


def test_series_parallel_feedback_match_frequency_algebra():
    h1 = TransferFunctionZ(b=[1.0, 0.5], a=[1.0, -0.3])
    h2 = TransferFunctionZ(b=[0.2, -0.1, 0.4], a=[1.0, 0.1, 0.2])
    f1, f2 = _freq_z(h1, W), _freq_z(h2, W)
    assert _freq_z(z_series(h1, h2), W) == pytest.approx(f1 * f2)
    assert _freq_z(z_parallel(h1, h2), W) == pytest.approx(f1 + f2)
    assert _freq_z(z_feedback_loop(h1, h2), W) == pytest.approx(f1 / (1 + f1 * f2))
    assert _freq_z(z_feedback_loop(h1, h2, positive=True), W) == pytest.approx(f1 / (1 - f1 * f2))
    assert _freq_z(z_feedback_loop(h1), W) == pytest.approx(f1 / (1 + f1))
    assert _freq_z(z_delay(3), W) == pytest.approx(np.exp(-3j * W))
    assert _freq_z(z_gain(2.5), W) == pytest.approx(2.5 + 0 * W)


def test_feedback_rejects_algebraic_unit_loop_and_bad_blocks():
    with pytest.raises(SignalsError):
        z_feedback_loop(z_gain(1.0), z_gain(1.0), positive=True)
    with pytest.raises(SignalsError):
        z_delay(-1)
    with pytest.raises(SignalsError):
        z_gain(math.inf)


def _stable_grid(L, k):
    A = np.real(np.array(L.a))
    B = np.real(np.array(L.b))
    n = max(len(A), len(B))
    A = np.pad(A, (0, n - len(A)))
    B = np.pad(B, (0, n - len(B)))
    ch = A + k * B
    if abs(ch[0]) < 1e-12:
        return False
    return bool(np.all(np.abs(np.roots(ch)) < 1.0)) if n > 1 else True


@pytest.mark.parametrize("b,a", [
    ([1.0, 1.0], [1.0, -10.0]),            # MIT F11 Q2 loop
    ([0.0, 1.0], [1.0, -1.5, 0.7]),        # second order, delay in numerator
    ([1.0, 0.5, 0.25], [1.0, -0.2, -0.5]),
    ([0.0, 0.0, 1.0], [1.0, -1.2, 0.5]),
])
def test_z_stable_gain_intervals_agree_with_dense_root_grid(b, a):
    L = TransferFunctionZ(b=b, a=a)
    iv = z_stable_gain_intervals(L, k_min=-50.0, k_max=50.0)
    ks = np.linspace(-49.97, 49.97, 4001)
    for k in ks:
        inside = any(lo < k < hi for lo, hi in iv)
        near_edge = any(min(abs(k - lo), abs(k - hi)) < 0.05 for lo, hi in iv)
        if not near_edge:
            assert inside == _stable_grid(L, k), k


def test_z_stable_gain_unbounded_and_invalid():
    L = TransferFunctionZ(b=[1.0, 1.0], a=[1.0, -10.0])
    iv = z_stable_gain_intervals(L)
    assert iv[0][0] == pytest.approx(4.5) and iv[0][1] == math.inf and len(iv) == 1
    assert _stable_grid(L, 1e6) and not _stable_grid(L, 4.4)
    with pytest.raises(SignalsError):
        z_stable_gain_intervals(L, 1.0, 1.0)
    with pytest.raises(SignalsError):
        z_stable_gain_intervals(TransferFunctionZ(b=[0.0], a=[1.0]))


def test_open_loop_from_closed_loop_inverts_feedback():
    G = TransferFunctionS(num=[2.0, 3.0], den=[1.0, 4.0, 9.0, 1.0])
    H = G.feedback(1.0)
    G2 = open_loop_from_closed_loop(H)
    for s in (0.3j, 2j, complex(1.0, 1.0)):
        assert G2.evaluate_s(s) == pytest.approx(G.evaluate_s(s))
    with pytest.raises(SignalsError):
        open_loop_from_closed_loop(TransferFunctionS(num=[1.0, 2.0], den=[1.0, 2.0]))


def test_from_straight_line_magnitude_matches_asymptotes():
    H = TransferFunctionS.from_straight_line_magnitude(0.5, [2.0], [10.0, 40.0])
    _, h = sps.freqs(np.real(H.num), np.real(H.den), worN=[1e-5, 1e7])
    assert abs(h[0]) == pytest.approx(0.5, rel=1e-6)
    # high-frequency asymptote 0.5 * (w/2) * (10/w) * (40/w) = 100 / w
    assert abs(h[1]) * 1e7 == pytest.approx(100.0, rel=1e-5)
    assert all(z.real < 0 for z in H.zeros()) and all(p.real < 0 for p in H.poles())
    with pytest.raises(SignalsError):
        TransferFunctionS.from_straight_line_magnitude(0.0, [], [1.0])
    with pytest.raises(SignalsError):
        TransferFunctionS.from_straight_line_magnitude(1.0, [-1.0], [])


@pytest.mark.parametrize("A,B,C,D", [
    ([[1.0, -11.0 / 3.0], [3.0, -4.0]], [1.0, 0.0], [0.0, 1.0], 0.0),
    ([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [-6.0, -11.0, -6.0]], [0.0, 0.0, 1.0], [1.0, 2.0, 0.5], 0.3),
    ([[-2.0]], [3.0], [4.0], 1.0),
])
def test_from_state_space_matches_scipy_ss2tf(A, B, C, D):
    tf = TransferFunctionS.from_state_space(A, B, C, D)
    num, den = sps.ss2tf(np.array(A), np.array(B).reshape(-1, 1), np.array(C).reshape(1, -1), np.array([[D]]))
    for s in (0.5j, 3j, complex(-0.2, 1.7)):
        ref = np.polyval(num[0], s) / np.polyval(den, s)
        assert tf.evaluate_s(s) == pytest.approx(ref, rel=1e-9)
    assert list(tf.den) == pytest.approx(list(den))


def test_from_state_space_rejects_bad_shapes():
    with pytest.raises(SignalsError):
        TransferFunctionS.from_state_space([[1.0, 2.0]], [1.0], [1.0])
    with pytest.raises(SignalsError):
        TransferFunctionS.from_state_space([[1.0]], [1.0, 2.0], [1.0])


def test_second_order_bandpass_iir_and_frequency_placement():
    tf = TransferFunctionZ.second_order_bandpass_iir(48.0, 6.0, [(0.0, 1.0), (20.0, 24.0)], pole_radius=0.8)
    h = _freq_z(tf, [0.0, math.pi, 2 * math.pi * 6.0 / 48.0])
    assert abs(h[0]) < 1e-12 and abs(h[1]) < 1e-12 and abs(h[2]) > 1.0
    assert all(abs(abs(p) - 0.8) < 1e-12 for p in tf.poles())
    # interior stopband -> conjugate pair at its centre
    tf2 = TransferFunctionZ.second_order_bandpass_iir(48.0, 6.0, [(14.0, 18.0)], pole_radius=0.9)
    assert abs(_freq_z(tf2, [2 * math.pi * 16.0 / 48.0])[0]) < 1e-12
    with pytest.raises(SignalsError):
        TransferFunctionZ.second_order_bandpass_iir(48.0, 6.0, [(14.0, 18.0), (0.0, 1.0)], pole_radius=0.9)
    with pytest.raises(SignalsError):
        TransferFunctionZ.from_frequency_placement(48.0, [6.0], [], pole_radius=1.0)
    with pytest.raises(SignalsError):
        TransferFunctionZ.from_frequency_placement(48.0, [30.0], [])


def test_inverse_dtft_matches_fft_of_finite_sequence():
    x = np.array([0.3, -1.2, 2.0, 0.5, 0.0, -0.7])
    def X(w):
        return sum(v * np.exp(-1j * w * n) for n, v in enumerate(x))
    out = inverse_dtft(X, range(-3, 9), samples=64)
    for n, v in out.items():
        expected = x[n] if 0 <= n < len(x) else 0.0
        assert v == pytest.approx(expected, abs=1e-12)
    # polar form with a wrapped angle gives the same result
    out2 = inverse_dtft_polar(lambda w: abs(X(w)), lambda w: math.remainder(np.angle(X(w)) + 6 * math.pi, 2 * math.pi),
                              range(0, 6), samples=64)
    for n in range(6):
        assert out2[n] == pytest.approx(x[n], abs=1e-12)
    with pytest.raises(SignalsError):
        inverse_dtft(X, [40], samples=64)
    with pytest.raises(SignalsError):
        inverse_dtft(lambda w: math.inf, [0], samples=8)


def test_z_stable_gain_pole_just_outside_unit_circle_is_unstable():
    # closed-loop pole 1.05 - K: stable only for 0.05 < K < 2.05
    L = TransferFunctionZ(b=[0.0, 1.0], a=[1.0, -1.05])
    assert z_stable_gain_intervals(L, -0.04, 0.04) == []
    iv = z_stable_gain_intervals(L, -10.0, 10.0)
    assert len(iv) == 1
    assert iv[0][0] == pytest.approx(0.05) and iv[0][1] == pytest.approx(2.05)


# Mutantes equivalentes documentados (mut8, 2026-12-19): (1) Q(z)=A(z)B(1/z) frente a
# B(z)A(1/z) solo cambia el signo de Q(z)-Q(1/z) (mismas raices); (2) el candidato
# a0+K b0=0 y (3) la guarda ch[0]=0 en la clasificacion: una raiz que pasa por
# infinito es inestable a ambos lados, y las sondas nunca caen en un candidato.
