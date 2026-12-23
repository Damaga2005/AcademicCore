"""SIG-GAP-03 (2026-12-20, fifth pass): seeded randomized property tests for
the D values that leave the widget modules (the HANDOFF_REVIEW endpoints of
test_signals_widget_handoff_values.py).

Each endpoint there cites one test that covers the inputs it uses. Here each
pure helper behind an endpoint group runs on ``N`` seeded random inputs per
property (``random.Random`` with a fixed seed: reproducible; hypothesis is
not installed), against an independent statement of what it must do:

* zoom_range / pan_range (linear and decades): span ÷ factor, the centre keeps
  its relative position, pan keeps the span; zoom(f)∘zoom(1/f) and
  pan(a)∘pan(−a) return the original range;
* interp_at / cursor read-out: equals numpy.interp inside the sampled range
  (any input order), None outside it and on any interval touching a NaN;
  Δx and Δy are B − A;
* nice_ticks: 1, 2, 2.5 or 5·10^k step, at most twice (hi − lo)/target, so at
  least ⌊target/2⌋ ticks; increasing, equally spaced multiples of the step
  inside [lo, hi];
* snr_grid: lo + i·step, last point ≤ hi < last + step;
* magnifier zoom_about / clamp_origin: zoom bounded to [1, MAX_ZOOM], the
  visible region stays inside the widget, and when no clamping is needed the
  widget point under the pointer does not move;
* value tables: random data into the stem, XY, BER, eye and oscilloscope
  widgets come back unchanged in their value tables;
* sampled_spectrum_replicas: equals a brute-force enumeration of k·fs ± f_max;
* pole-zero drag: a real press/move/release to random targets stores the
  plane point under the pointer (QTest).

What this does not establish: random inputs are a sample (``N`` per
property), not an enumeration of the float domain; endpoints whose value is
style or a file path (icons, theme glyph cache, series colour slot) are not
numeric properties and keep their cited tests only.
"""
from __future__ import annotations

import math
import random

import numpy as np
import pytest

N = 300


def _r(name):
    return random.Random(f"handoff:{name}")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _range(r, log):
    if log:
        lo = 10 ** r.uniform(-12, 6)
        return lo, lo * 10 ** r.uniform(0.01, 8)
    lo = r.uniform(-1e6, 1e6) * 10 ** r.randint(-9, 0)
    return lo, lo + abs(lo) * r.uniform(1e-3, 10) + 10 ** r.uniform(-6, 3)


@pytest.mark.parametrize("log", [False, True])
def test_zoom_range_properties(log):
    from academic_core.ui.plot_interaction import zoom_range

    r = _r(f"zoom{log}")
    T = (lambda v: math.log10(v)) if log else (lambda v: v)
    for _ in range(N):
        a, b = _range(r, log)
        f = 10 ** r.uniform(-1, 1)
        c = (10 ** r.uniform(math.log10(a), math.log10(b))) if log else r.uniform(a, b)
        na, nb = zoom_range((a, b), f, c, log)
        A, B, C, NA, NB = map(T, (a, b, c, na, nb))
        assert math.isclose(NB - NA, (B - A) / f, rel_tol=1e-9, abs_tol=1e-12 * max(1, abs(A), abs(B)))
        assert math.isclose((C - NA) / (NB - NA), (C - A) / (B - A), rel_tol=1e-7, abs_tol=1e-9)
        ra, rb = zoom_range((na, nb), 1 / f, c, log)
        assert math.isclose(T(ra), A, rel_tol=1e-9, abs_tol=1e-9 * max(1, B - A))
        assert math.isclose(T(rb), B, rel_tol=1e-9, abs_tol=1e-9 * max(1, B - A))


@pytest.mark.parametrize("log", [False, True])
def test_pan_range_properties(log):
    from academic_core.ui.plot_interaction import pan_range

    r = _r(f"pan{log}")
    T = (lambda v: math.log10(v)) if log else (lambda v: v)
    for _ in range(N):
        a, b = _range(r, log)
        fr = r.uniform(-2, 2)
        na, nb = pan_range((a, b), fr, log)
        A, B, NA, NB = map(T, (a, b, na, nb))
        tol = 1e-9 * max(1.0, abs(A), abs(B))
        assert math.isclose(NB - NA, B - A, rel_tol=1e-9, abs_tol=tol)
        assert math.isclose(NA - A, fr * (B - A), rel_tol=1e-9, abs_tol=tol)
        ra, rb = pan_range((na, nb), -fr, log)
        assert math.isclose(T(ra), A, abs_tol=tol) and math.isclose(T(rb), B, abs_tol=tol)


def test_interpolation_matches_numpy_and_fails_closed():
    from academic_core.ui.plot_interaction import cursor_readout, interp_at

    r = _r("interp")
    for _ in range(N):
        n = r.randint(1, 40)
        xs = sorted(r.sample(range(-1000, 1000), n))
        xs = [x / 10 for x in xs]
        ys = [r.uniform(-50, 50) for _ in xs]
        order = list(range(n))
        r.shuffle(order)
        sx, sy = [xs[i] for i in order], [ys[i] for i in order]  # any input order
        for _k in range(10):
            x = r.uniform(xs[0] - 5, xs[-1] + 5)
            got = interp_at(sx, sy, x)
            if xs[0] <= x <= xs[-1] and n > 1:
                assert got == pytest.approx(float(np.interp(x, xs, ys)), rel=1e-12, abs=1e-12)
            elif n == 1 and x == xs[0]:
                assert got == ys[0]
            else:
                assert got is None
        for xk, yk in zip(xs, ys):  # at every sample, including both ends: the sample itself
            assert interp_at(sx, sy, xk) == pytest.approx(yk, abs=1e-12)
        if n >= 3:  # a NaN sample: the two intervals touching it read None, the rest are unchanged
            k = r.randrange(1, n - 1)
            yn = list(ys)
            yn[k] = float("nan")
            for x in (r.uniform(xs[k - 1], xs[k]), r.uniform(xs[k], xs[k + 1])):
                assert interp_at(xs, yn, x) is None
            if k + 2 < n:
                x = r.uniform(xs[k + 1], xs[k + 2])
                assert interp_at(xs, yn, x) == pytest.approx(float(np.interp(x, xs, ys)), abs=1e-12)
        if n > 1:
            xa, xb = r.uniform(xs[0], xs[-1]), r.uniform(xs[0], xs[-1])
            ro = cursor_readout([("s", sx, sy)], xa, xb)
            assert ro.dx == xb - xa
            row = ro.rows[0]
            assert row.dy == pytest.approx(float(np.interp(xb, xs, ys) - np.interp(xa, xs, ys)), abs=1e-9)


def test_nice_ticks_properties():
    from academic_core.ui.signals_plot_common import nice_ticks

    r = _r("ticks")
    for _ in range(N * 3):
        lo = r.uniform(-1, 1) * 10 ** r.randint(-6, 9)
        hi = lo + 10 ** r.uniform(-6, 9)
        target = r.randint(2, 10)
        t = [float(v) for v in nice_ticks(lo, hi, target)]
        span = hi - lo
        assert len(t) >= max(1, target // 2), (lo, hi, target, t)
        assert all(lo - 1e-9 * span <= v <= hi + 1e-9 * span for v in t), (lo, hi, t)
        if len(t) == 1:
            continue
        # float resolution at the tick magnitude (ranges of 1e-6 around 1e9 are allowed)
        ulp = 8 * 2.2e-16 * max(abs(v) for v in t)
        step = (t[-1] - t[0]) / (len(t) - 1)
        assert step > 0 and all(abs((b - a) - step) <= ulp + 1e-9 * step for a, b in zip(t, t[1:]))
        e = math.floor(math.log10(step))
        nominal = min((m * 10.0 ** k for m in (1.0, 2.0, 2.5, 5.0) for k in (e - 1, e, e + 1)),
                      key=lambda c: abs(c - step))
        assert abs(nominal - step) <= ulp + 1e-9 * step, (step, nominal)
        assert span / target <= nominal * (1 + 1e-9) and nominal < 2 * span / target * (1 + 1e-9)
        assert all(abs(v - round(v / nominal) * nominal) <= ulp + 1e-9 * nominal for v in t), (t, nominal)


def test_snr_grid_properties():
    from academic_core.ui.signals_curve_specs import snr_grid

    r = _r("snr")
    for _ in range(N):
        lo = round(r.uniform(-10, 10), 2)
        step = r.choice([0.1, 0.25, 0.5, 1.0, 2.0, r.uniform(0.05, 3)])
        hi = lo + r.uniform(0, 40)
        g = snr_grid(lo, hi, step)
        assert g[0] == lo
        assert all(math.isclose(v, lo + i * step, rel_tol=1e-12, abs_tol=1e-12) for i, v in enumerate(g))
        assert g[-1] <= hi + 1e-9 * max(1.0, abs(hi)) and g[-1] + step > hi - 1e-9 * max(1.0, abs(hi))


def test_magnifier_zoom_about_and_clamp_properties():
    from academic_core.ui.plot_magnifier import MAX_ZOOM, MagnifierState, clamp_origin, display_to_widget, zoom_about

    r = _r("magnifier")
    for _ in range(N * 3):
        w, h = r.uniform(100, 2000), r.uniform(80, 1500)
        z0 = r.uniform(1, MAX_ZOOM)
        o0 = clamp_origin((r.uniform(-500, 2500), r.uniform(-500, 2500)), z0, w, h)
        q = (r.uniform(0, w), r.uniform(0, h))
        nz = r.uniform(0.1, 40)
        z1, o1 = zoom_about(z0, o0, q, nz, w, h)
        assert z1 == min(max(nz, 1.0), MAX_ZOOM)
        assert -1e-9 <= o1[0] <= w - w / z1 + 1e-9 and -1e-9 <= o1[1] <= h - h / z1 + 1e-9
        before = display_to_widget(MagnifierState(zoom=z0, origin=o0), q)
        free = (before[0] - q[0] / z1, before[1] - q[1] / z1)
        if 0 <= free[0] <= w - w / z1 and 0 <= free[1] <= h - h / z1:  # no clamping needed
            after = display_to_widget(MagnifierState(zoom=z1, origin=o1), q)
            assert after == pytest.approx(before, abs=1e-9)


def test_replicas_equal_brute_force_on_random_parameters():
    from academic_core.application.signals_service import SignalsService as S

    r = _r("replicas")
    for _ in range(N):
        fm = round(r.uniform(0.1, 5000), 2)
        fs = round(r.uniform(0.2, 4) * fm, 2)
        span = max(fs * 1.8, fm * 2.5)
        rep = S.sampled_spectrum_replicas(fs, fm, span)
        kmax = int((span + fm) / fs) + 3
        brute = [(k, k * fs, k * fs - fm, k * fs + fm) for k in range(-kmax, kmax + 1)
                 if k * fs - fm < span and k * fs + fm > -span]
        assert list(rep.bands) == brute
        assert rep.has_aliasing is (fs < 2 * fm)


SEEDS = range(8)


@pytest.mark.parametrize("seed", SEEDS)
def test_value_tables_return_random_inputs_unchanged(qapp, seed):
    from PySide6.QtGui import QColor

    from academic_core.ui.plot_data_tables import widget_data_table
    from academic_core.ui.signals_curve_specs import CurvePlotSpec, curve_series
    from test_signals_widget_render_audit import _cases

    r = random.Random(f"tables:{seed}")
    C = _cases()
    # stem
    n0 = r.randint(-30, 30)
    xs = list(range(n0, n0 + r.randint(1, 40)))
    ys = [r.uniform(-1e3, 1e3) for _ in xs]
    w = C["Stem"][0]()
    w.set_discrete_series("x", xs, ys)
    assert [tuple(row[-2:]) for row in widget_data_table(w).rows] == list(zip(xs, ys))
    # XY, two series
    sx = [r.uniform(-10, 10) for _ in range(r.randint(1, 30))]
    sy = [r.uniform(-10, 10) for _ in sx]
    tx = [r.uniform(0, 1) for _ in range(r.randint(1, 30))]
    ty = [r.uniform(1e-3, 1) for _ in tx]
    w = C["XYCurve"][0]()
    w.set_spec(CurvePlotSpec("t", "x", "y", (curve_series("a", sx, sy), curve_series("b", tx, ty))))
    want = [("a", x, y) for x, y in zip(sx, sy)] + [("b", x, y) for x, y in zip(tx, ty)]
    assert [tuple(row) for row in widget_data_table(w).rows] == want
    # BER
    eb = [round(r.uniform(-2, 16), 2) for _ in range(r.randint(1, 20))]
    ber = [10 ** r.uniform(-12, 0) for _ in eb]
    w = C["BERWaterfall"][0]()
    w.set_curve("M", eb, ber, QColor("#123456"))
    assert [tuple(row) for row in widget_data_table(w).rows] == [("M", e, b) for e, b in zip(eb, ber)]
    # eye: trace index, t, v
    t = [k / 10 for k in range(r.randint(2, 30))]
    traces = [[r.uniform(-1.3, 1.3) for _ in t] for _ in range(r.randint(1, 6))]
    w = C["EyeDiagram"][0]()
    w.set_eye_data(t, traces, 0.35, 1.0, 0.5, 0.1)
    rows = [tuple(row) for row in widget_data_table(w).rows]
    assert [row[-2:] for row in rows] == [(tt, v) for tr in traces for tt, v in zip(t, tr)]
    # oscilloscope: k / fs, sample
    fs = r.choice([8000, 16000, 44100])
    sig = [r.uniform(-1, 1) for _ in range(r.randint(1, 400))]
    w = C["AudioOscilloscope"][0]()
    w.set_audio(sig, sample_rate=fs)
    rows = [tuple(row) for row in widget_data_table(w).rows]
    assert len(rows) == len(sig)
    for k, row in enumerate(rows):  # (n, t, original, procesada)
        assert row[0] == k and row[1] == pytest.approx(k / fs, rel=1e-12, abs=1e-15) and row[2] == sig[k]


def _targets():
    r = random.Random("handoff:pzdrag")
    out = []
    while len(out) < 16:
        z = complex(round(r.uniform(-1.2, 1.2), 3), round(r.uniform(0.06, 1.2), 3))
        if abs(z - complex(0.5, 0.5)) > 0.1:
            out.append(z)
    return out


@pytest.mark.parametrize("target", _targets())
def test_pole_zero_drag_to_random_targets(qapp, target):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from test_signals_widget_handoff_values import _painted_pz, _to_px

    w = _painted_pz(qapp, [complex(0.5, 0.5), complex(0.5, -0.5)], [complex(-1.0, 0.0)])
    x0, y0 = _to_px(w, w.poles[0])
    x1, y1 = _to_px(w, target)
    QTest.mousePress(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x0), round(y0)))
    QTest.mouseMove(w, QPoint(round(x1), round(y1)))
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x1), round(y1)))
    tol = 0.75 / w._last_scale + 1e-4
    p0 = w.poles[0]
    assert abs(p0.real - target.real) <= tol and abs(p0.imag - target.imag) <= tol, (p0, target)
    assert w.poles[1] == p0.conjugate()
    assert w.roc_radius == max(abs(p) for p in w.poles)
