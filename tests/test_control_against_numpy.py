# SPDX-License-Identifier: MIT
"""Lazos enteros al azar: lo que mide el motor de control, contra numpy y scipy, que lo sacan por otro camino.

Son sistemas de orden 1 a 4 con polos y ceros enteros (también repetidos, en el origen, inestables y cancelados). Coincidir aquí no prueba los demás."""
import random

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

from academic_core.domain.circuits.control.discrete import matched_pole_zero, tustin  # noqa: E402
from academic_core.domain.circuits.control.locus import breakaway_points, jw_crossings  # noqa: E402
from academic_core.domain.circuits.control.margins import margins  # noqa: E402
from academic_core.domain.circuits.control.poly import make_polynomial, roots_with_multiplicity  # noqa: E402
from academic_core.domain.circuits.control.response import step_specifications  # noqa: E402
from academic_core.domain.circuits.control.stability import routh_of_tf  # noqa: E402
from academic_core.domain.circuits.control.tf import make_tf  # noqa: E402

SEEDS = range(60)
W = np.logspace(-3, 3, 60001)


def _loop(seed):
    rng = random.Random(seed)
    n, p = rng.randint(1, 4), [1]
    while len(p) - 1 < n:
        if n - len(p) >= 1 and rng.random() < 0.4:
            a, b = rng.randint(1, 5) * (1 if rng.random() < 0.85 else -1), rng.randint(1, 6)
            p = list(np.polymul(p, [1, 2 * a, a * a + b * b]))
        else:
            p = list(np.polymul(p, [1, rng.choice([0, 1, 2, 3, 5, 7, -1])]))
    q = [rng.randint(1, 20)]
    for _ in range(rng.randint(0, min(n - 1, 2))):
        q = list(np.polymul(q, [1, rng.choice([1, 2, 4, 6, -2])]))
    q, p = [int(x) for x in q], [int(x) for x in p]
    return q, p, make_tf(q, p)


def _at(tf, z):
    return np.polyval([float(c) for c in tf.num.coeffs], z) / np.polyval([float(c) for c in tf.den.coeffs], z)


@pytest.mark.parametrize("seed", SEEDS)
def test_margins_and_stability(seed):
    q, p, h = _loop(seed)
    assert int(routh_of_tf(h).rhp_count) == int(np.sum(np.roots(p).real > 1e-7))
    r, value = margins(h), np.polyval(q, 1j * W) / np.polyval(p, 1j * W)
    size = np.abs(value)
    cross = np.where((size[:-1] - 1) * (size[1:] - 1) < 0)[0]
    assert bool(len(cross)) == bool(r.omega_gc)
    if len(cross):
        room = np.degrees(np.angle(-value[cross]))
        assert abs(float(r.phase_margin_deg)) == pytest.approx(np.min(np.abs(room)), abs=0.2)
        if float(r.phase_margin_deg) > 0:
            assert float(r.delay_margin_s) == pytest.approx(np.min(np.radians(room % 360) / W[cross]), rel=0.01)
    turn = [k for k in np.where(value.imag[:-1] * value.imag[1:] < 0)[0] if value.real[k] < 0]
    assert bool(turn) == bool(r.omega_pc)
    if turn:
        assert float(r.gain_margin) == pytest.approx(min(1 / size[k] for k in turn), rel=0.01)
        assert [float(x.gain) for x in jw_crossings(h)] == pytest.approx([1 / size[k] for k in turn], rel=0.01)


@pytest.mark.parametrize("seed", SEEDS)
def test_breakaway_points(seed):
    q, p, h = _loop(seed)
    zeros, poles = list(np.roots(q)), list(np.roots(p))
    for z in list(zeros):                                # un polo cancelado no se mueve con K
        near = [x for x in poles if abs(x - z) < 1e-3]
        if near:
            zeros.remove(z)
            poles.remove(near[0])
    n, d = np.atleast_1d(q[0] * np.poly(zeros)), np.atleast_1d(np.poly(poles))
    want = []
    for s in np.roots(np.polysub(np.polymul(np.polyder(d), n), np.polymul(d, np.polyder(n)))):
        if abs(s.imag) < 1e-5 and abs(np.polyval(n, s.real)) > 1e-9 and -np.polyval(d, s.real) / np.polyval(n, s.real) > 1e-6:
            want.append(s.real)
    assert [float(s) for s, _ in sorted(breakaway_points(h).points, key=lambda x: float(x[0]))] == pytest.approx(sorted(want), abs=1e-3)


@pytest.mark.parametrize("seed", SEEDS)
def test_step_and_discrete(seed):
    q, p, h = _loop(seed)
    b, a = signal.bilinear(q, p, 10)
    z = np.exp(0.7j)
    assert _at(tustin(h, "0.1").tf, z) == pytest.approx(np.polyval(b, z) / np.polyval(a, z))
    if p[-1] and q[-1]:
        assert _at(matched_pole_zero(h, "0.1").tf, 1) == pytest.approx(q[-1] / p[-1], rel=1e-6)
    closed = np.polyadd(p, q)
    slow = -np.max(np.roots(closed).real)
    if slow > 0.05 and q[-1]:
        t, y = signal.step(signal.TransferFunction(q, closed), T=np.linspace(0, 25 / slow, 40001))
        y = y / (q[-1] / closed[-1])
        r, out = step_specifications(h), np.where(np.abs(y - 1) > 0.02)[0]
        assert float(r.overshoot_pct) == pytest.approx(max(0, (np.max(y) - 1) * 100), abs=0.5)
        assert float(r.settling_2pct) == pytest.approx(t[out[-1]] if len(out) else 0, rel=0.02, abs=0.02 / slow)


def test_repeated_roots_come_out_identical():
    found = roots_with_multiplicity(make_polynomial(np.poly([-1, -1, -1, -2]).astype(int).tolist())).roots
    assert sorted(float(z.re) for z in found) == [-2, -1, -1, -1] and len(set(map(str, found))) == 2 and all(abs(z.im) < 1e-20 for z in found)
    pair = roots_with_multiplicity(make_polynomial([1, 4, 14, 20, 25])).roots                    # (s² + 2s + 5)²
    assert sorted((round(float(z.re), 12), round(float(z.im), 12)) for z in pair) == [(-1, -2), (-1, -2), (-1, 2), (-1, 2)]


def test_the_cases_that_were_wrong():
    assert jw_crossings(make_tf([5], [1, 0, 0])) == () and margins(make_tf([5], [1, 0, 0])).gain_margin == ""      # la fase no cruza −180°: no se mueve de ahí
    assert [float(s) for s, _ in breakaway_points(make_tf([12, 12], [1, 4, 3, 0])).points] == [-1.5]            # el polo en −1 está cancelado
    down = step_specifications(make_tf([1, -2], [1, 11, 75, 225]))                                              # se asienta en negativo
    assert float(down.steady_state_value) < 0 and float(down.overshoot_pct) == pytest.approx(14.87, abs=0.05) and down.rise_time_10_90
