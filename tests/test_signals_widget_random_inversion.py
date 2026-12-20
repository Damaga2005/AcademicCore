"""SIG-GAP-03 (2026-12-21): every drawn data vertex, on seeded random data.

The SIG-GAP-01 label-inversion tests (test_signals_widget_label_inversion.py)
invert the data marks of one hand-chosen dataset per widget, some of them
subsampled. Here each data widget is painted (``QSvgGenerator``, the
«Exportar SVG…» path) with ``SEEDS`` seeded random datasets and **every**
data vertex is inverted through the axis fitted from the widget's own tick
labels and compared with the input value. The pixel tolerance is one pixel
(the drawn coordinate is rounded by Qt's SVG writer to ~6 significant digits
and the fit uses printed, rounded labels: ``PX_FIT`` = 0.75 px), plus the
label rounding where a label prints fewer digits than the data.

What it shows: for these datasets, the value→pixel arithmetic of each
listed widget (the G expressions of test_signals_widget_arithmetic_audit.py
that carry data) places every vertex where its tick labels say the value is.
Layout and style geometry (frames, fonts, paddings) has no value to compare
with; ``test_drawing_stays_inside_the_widget`` checks its invariant (nothing
is drawn outside the widget) at three sizes. Random data is a sample: other
datasets are not covered by this file.
"""
from __future__ import annotations

import math
import random

import pytest

from test_signals_widget_label_inversion import PX_FIT, Doc, axis, close, doc_of  # noqa: F401  (fixtures below)
@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture()
def tk(monkeypatch, qapp):
    """Light theme with an isolated settings store (same as the label-inversion fixture)."""
    import uuid

    from PySide6.QtCore import QSettings
    from academic_core.ui import theme as T

    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    st = QSettings(T.ORG, T.APP)
    st.setValue(T.APPEARANCE_KEY, "light")
    yield T.current_tokens()
    st.clear()
    st.sync()

SEEDS = range(6)


def _rng(name, seed):
    return random.Random(f"{name}:{seed}")


@pytest.mark.parametrize("seed", SEEDS)
def test_stem_every_head(tk, seed):
    r = _rng("stem", seed)
    n0 = r.randint(-20, 5)
    xs = list(range(n0, n0 + r.randint(5, 25)))
    ys = [round(r.uniform(-4, 4), 3) for _ in xs]
    d, _ = doc_of("Stem", setter=lambda w: w.set_discrete_series("x", xs, ys))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    heads = sorted(c for f, c, _r in d.circles if f == tk.accent.lower())
    assert len(heads) == len(xs)
    for (px, py), x, y in zip(heads, xs, ys):
        close(xv(px), x, 1 / sx, "n")
        close(yv(py), y, 1 / sy, "x[n]")


@pytest.mark.parametrize("seed", SEEDS)
def test_convolution_output_every_vertex(tk, seed):
    r = _rng("conv", seed)
    n = r.randint(4, 30)
    ys = [round(r.uniform(-3, 9), 3) for _ in range(n)]
    regs = [{"name": "Entrada", "start_idx": 0, "end_idx": n // 3}, {"name": "Salida", "start_idx": n // 3 + 1,
                                                                       "end_idx": n - 1}]
    d, _ = doc_of("ConvolutionRegimes", setter=lambda w: w.set_convolution_data(list(range(n)), ys, regs))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (line,) = d.strokes(tk.accent)
    assert len(line) == n
    for (px, py), k, y in zip(line, range(n), ys):
        close(xv(px), k, 1 / sx, "n")
        close(yv(py), y, 1 / sy, "y[n]")


@pytest.mark.parametrize("seed", SEEDS)
def test_frequency_response_every_vertex(tk, seed):
    r = _rng("fr", seed)
    n = r.randint(10, 120)
    F = [0.5 * k / (n - 1) for k in range(n)]
    mag = [round(r.uniform(-70, 3), 2) for _ in F]
    d, _ = doc_of("FrequencyResponse", setter=lambda w: w.set_response(F, mag))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = d.strokes(tk.accent)
    assert len(curve) == n
    for (px, py), x, y in zip(curve, F, mag):
        close(xv(px), x, 1 / sx, "F")
        close(yv(py), y, 1 / sy, "|H| dB")


@pytest.mark.parametrize("seed", SEEDS)
def test_bode_every_vertex(tk, seed):
    r = _rng("bode", seed)
    lo = r.randint(-1, 2)
    n = r.randint(12, 60)
    f = [10 ** (lo + 3 * k / (n - 1)) for k in range(n)]
    mag = [round(r.uniform(-60, 10), 2) for _ in f]
    pha = [round(r.uniform(-170, 170), 1) for _ in f]
    d, _ = doc_of("Bode", setter=lambda w: w.set_bode(f, mag, pha))
    xv, _, sx = axis(d, "x")
    mv, _, smag = axis(d, "y", keep=lambda t: not t.endswith("°"))
    pv, _, spha = axis(d, "y", keep=lambda t: t.endswith("°"))
    (mc,) = d.strokes(tk.accent)
    (pc,) = d.strokes(tk.success_ink)
    assert len(mc) == len(pc) == n
    for (px, py), x, y in zip(mc, f, mag):
        close(xv(px), math.log10(x), 1 / sx, "log10 f")
        close(mv(py), y, 1 / smag, "|H| dB")
    for (px, py), y in zip(pc, pha):
        close(pv(py), y, 1 / spha, "fase °")


@pytest.mark.parametrize("seed", SEEDS)
def test_windowed_spectrum_every_vertex(tk, seed):
    r = _rng("win", seed)
    n = r.randint(10, 100)
    F = [0.5 * k / (n - 1) for k in range(n)]
    mag = [0.0] + [round(r.uniform(-75, -1), 2) for _ in F[1:]]
    d, _ = doc_of("WindowedSpectrum", setter=lambda w: w.set_window_spectrum(F, mag, "Prueba"))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = d.strokes(tk.accent)
    assert len(curve) == n
    floor = yv(max(p[1] for p in curve))  # visible floor (values below are clamped by design)
    for (px, py), x, y in zip(curve, F, mag):
        close(xv(px), x, 1 / sx, "F")
        close(yv(py), max(y, floor), 1 / sy, "dB")


@pytest.mark.parametrize("seed", SEEDS)
def test_radar_correlation_every_vertex(tk, seed):
    r = _rng("radar", seed)
    m = r.randint(5, 40)
    lags = list(range(-m, m + 1))
    vals = [round(r.uniform(-2, 8), 3) for _ in lags]
    d, _ = doc_of("CorrelationRadar", setter=lambda w: w.set_correlation(lags, vals, peak_delay=0, threshold=1.0))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = d.strokes(tk.success_ink)
    assert len(curve) == len(lags)
    for (px, py), k, v in zip(curve, lags, vals):
        close(xv(px), k, 1 / sx, "lag")
        close(yv(py), v, 1 / sy + 0.005, "r_xy (labels with 2 decimals)")


@pytest.mark.parametrize("seed", SEEDS)
def test_sparameters_every_vertex(tk, seed):
    r = _rng("sp", seed)
    n = r.randint(5, 60)
    f = [1e9 + k * 2e9 / (n - 1) for k in range(n)]
    s11 = [round(r.uniform(-40, -1), 2) for _ in f]
    s21 = [round(r.uniform(-3, 15), 2) for _ in f]
    d, _ = doc_of("SParameter", setter=lambda w: w.set_data(f, s11, s21))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (c11,) = d.strokes(tk.accent)
    (c21,) = d.strokes(tk.warning_ink)
    assert len(c11) == len(c21) == n
    for (px, py), x, y in zip(c11, f, s11):
        close(xv(px), x, 1 / sx, "f")
        close(yv(py), y, 1 / sy, "S11")
    for (px, py), y in zip(c21, s21):
        close(yv(py), y, 1 / sy, "S21")


@pytest.mark.parametrize("seed", SEEDS)
def test_constellation_every_point(tk, seed):
    r = _rng("iq", seed)
    qpsk = [("00", 0.707, 0.707), ("01", -0.707, 0.707), ("11", -0.707, -0.707), ("10", 0.707, -0.707)]
    rx = [(round(r.gauss(s[1], 0.15), 4), round(r.gauss(s[2], 0.15), 4)) for s in qpsk for _ in range(r.randint(5, 30))]
    d, _ = doc_of("Constellation", setter=lambda w: w.set_constellation_data("QPSK", qpsk, rx, 10.0))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    got = [c for f, c, _r in d.circles if f == tk.accent.lower()]
    assert len(got) == len(rx)
    for (px, py), (i, q) in zip(got, rx):
        close(xv(px), i, 1 / sx, "I")
        close(yv(py), q, 1 / sy, "Q")


@pytest.mark.parametrize("seed", SEEDS)
def test_gibbs_every_vertex(tk, seed):
    r = _rng("gibbs", seed)
    n = r.randint(20, 300)
    t = [k / (n - 1) for k in range(n)]
    y = [round(r.uniform(-1.3, 1.3), 4) for _ in t]
    d, _ = doc_of("GibbsOscilloscope", setter=lambda w: w.set_data(t, y))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = d.strokes(tk.accent_text)
    assert len(curve) == n
    for (px, py), tt, yy in zip(curve, t, y):
        close(xv(px), tt, 1 / sx, "t")
        close(yv(py), yy, 1 / sy, "y(t)")


@pytest.mark.parametrize("seed", SEEDS)
def test_harmonic_bars_every_height(tk, seed):
    r = _rng("harm", seed)
    ks = list(range(1, r.randint(3, 12)))
    amps = [round(r.uniform(0.05, 2.0), 3) for _ in ks]
    d, _ = doc_of("HarmonicBar", setter=lambda w: w.set_harmonics([(k, 100.0 * k, a) for k, a in zip(ks, amps)],
                                                                  a0=0.0, f0=100.0))
    # y tick labels sit left of the plot; the «{mag:.3g}» labels above the
    # bars are data annotations, not ticks (checked below against the input)
    annotations = [t for t in d.texts if t[1] > 60]
    d.texts = [t for t in d.texts if t[1] <= 60]
    yv, _, sy = axis(d, "y")
    from collections import Counter

    shown = Counter(float(t[0]) for t in annotations if t[0].replace(".", "", 1).isdigit())
    assert not Counter(float(f"{a:.3g}") for a in amps) - shown  # every bar annotated with its value
    # bars widen as harmonics get fewer; only the plot background (495 px) and
    # the widget background are wider than 480 px at the default size
    tops = [(x, y) for x, y, w, h in d.bars(480)]
    assert len(tops) == len(amps)
    for (_x, y), a in zip(tops, amps):
        close(yv(y), a, 1 / sy, "amplitud")


@pytest.mark.parametrize("seed", SEEDS)
def test_audio_oscilloscope_every_sample(tk, seed):
    """With fewer samples than plot pixels every sample is one vertex."""
    r = _rng("osc", seed)
    n = r.randint(50, 300)
    fs = r.choice([8000, 16000, 44100])
    sig = [round(r.uniform(-1.0, 1.0), 4) for _ in range(n)]
    d, _ = doc_of("AudioOscilloscope", setter=lambda w: w.set_audio(sig, sample_rate=fs))
    yv, _, sy = axis(d, "y")
    xv, _, sx = axis(d, "x")
    pts = d.segments(tk.success_ink) or d.segments(tk.accent_text)
    verts = [pts[0]] + pts[1::2]  # consecutive 2-point segments share their end points
    assert len(verts) == n
    for k, (px, py) in enumerate(verts):
        close(xv(px), k / fs, 1 / sx, "t")
        close(yv(py), sig[k], 1 / sy, "amplitud")


@pytest.mark.parametrize("seed", SEEDS)
def test_quantizer_every_vertex_on_engine_characteristic(tk, seed):
    from academic_core.application.signals_service import SignalsService as S

    r = _rng("quant", seed)
    bits, vmax, mid = r.randint(2, 5), r.choice([0.5, 1.0, 2.0, 2.5]), r.random() < 0.5
    d, _ = doc_of("Quantization", setter=lambda w: w.set_quantizer(bits, vmax, mid))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (stairs,) = d.strokes(tk.accent)
    delta, steps = S.quantizer_staircase(bits, vmax, mid)

    def q(x):
        return next(lv for lo, hi, lv in steps if lo <= x < hi)
    for px, py in stairs:
        x, y = xv(px), yv(py)
        assert min(abs(y - q(x - 2 / sx)), abs(y - q(x + 2 / sx))) <= 1.5 / sy, (bits, vmax, mid, x, y)


# --- layout invariant ---------------------------------------------------------

_ALL = ("PoleZero", "Stem", "ConvolutionRegimes", "GibbsOscilloscope", "AudioOscilloscope", "FrequencyResponse",
        "SamplingSpectrum", "Bode", "WindowedSpectrum", "Quantization", "FDMSpectrum", "CorrelationRadar",
        "Spectrogram", "AudioSpectrum", "HarmonicBar", "Constellation", "EyeDiagram", "BERWaterfall", "SmithChart",
        "SParameter", "LinkBudget", "DTMFPower", "XYCurve")


@pytest.mark.parametrize("name", _ALL)
@pytest.mark.parametrize("size", [(320, 200), (560, 300), (1100, 640)])
def test_drawing_stays_inside_the_widget(tk, name, size, monkeypatch):
    """Layout geometry (frames, paddings, fonts) has no data value to compare
    with; its invariant is that nothing is painted outside the widget at
    small, default and large sizes.

    QSvgGenerator drops clipping, so a widget that clips (setClipRect /
    setClipPath / setClipRegion) can emit vertices that Qt never paints. For
    those the checked statement is that every clip region it sets lies inside
    the widget; for the rest, every vertex, circle and rectangle does."""
    import re

    from PySide6.QtGui import QPainter

    clips = []
    for meth in ("setClipRect", "setClipPath", "setClipRegion"):
        orig = getattr(QPainter, meth)

        def rec(self, *a, _o=orig, **k):
            r = a[0]
            br = r.boundingRect() if hasattr(r, "boundingRect") else r
            if not hasattr(br, "left"):  # setClipRect(x, y, w, h)
                br = type("R", (), {"left": lambda s: a[0], "top": lambda s: a[1],
                                    "right": lambda s: a[0] + a[2], "bottom": lambda s: a[1] + a[3]})()
            clips.append((float(br.left()), float(br.top()), float(br.right()), float(br.bottom())))
            return _o(self, *a, **k)
        monkeypatch.setattr(QPainter, meth, rec)

    d, _ = doc_of(name, size=size)
    # the size the widget really painted at (its minimum size can exceed the
    # request); widget_to_svg declares it in the viewBox
    W, H = map(float, re.search(r'viewBox="0 0 (\S+) (\S+)"', d.svg).groups())
    eps = 1.0
    if clips:
        bad = [c for c in clips if not (-eps <= c[0] and -eps <= c[1] and c[2] <= W + eps and c[3] <= H + eps)]
        assert bad == [], (name, size, bad[:5])
        return
    pts = [p for _s, ps in d.polys for p in ps] + [p for _s, _f, ps in d.polygons for p in ps]
    pts += [p for _s, _f, ps in d.paths for p in ps]
    pts += [(x + sgn * r, y) for _f, (x, y), r in d.circles for sgn in (-1, 1)]
    pts += [q for _f, x, y, w, h in d.rects for q in ((x, y), (x + w, y + h))]
    assert pts
    out = [p for p in pts if not (-eps <= p[0] <= W + eps and -eps <= p[1] <= H + eps)]
    assert out == [], (name, size, out[:5])


# --- the 11 widgets that had fixed cases only (2026-12-20, fifth pass) --------

@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("ylog", [False, True])
def test_xy_curve_every_vertex(tk, seed, ylog):
    from academic_core.ui.signals_curve_specs import CurvePlotSpec, curve_series

    r = _rng(f"xy{ylog}", seed)
    n = r.randint(5, 200)
    x0 = r.uniform(-50, 50)
    xs = [x0 + k * r.uniform(0.5, 3) / 2 for k in range(n)]
    ys = [10 ** r.uniform(-4, 2) if ylog else r.uniform(-30, 30) for _ in xs]
    d, _ = doc_of("XYCurve", setter=lambda w: w.set_spec(CurvePlotSpec("t", "x", "y", (curve_series("s", xs, ys),),
                                                                          y_log=ylog)))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (c,) = d.strokes(tk.series[0])
    assert len(c) == n
    for (px, py), x, y in zip(c, xs, ys):
        close(xv(px), x, 1 / sx, "x")
        close(yv(py), math.log10(y) if ylog else y, 1 / sy, "y")


@pytest.mark.parametrize("seed", SEEDS)
def test_ber_waterfall_every_vertex_and_monte_carlo_point(tk, seed):
    from PySide6.QtGui import QColor

    r = _rng("ber", seed)
    n = r.randint(3, 30)
    eb = sorted(round(r.uniform(-2, 16), 2) for _ in range(n))
    ber = [10 ** r.uniform(-8, 0) for _ in eb]
    mc = [(round(r.uniform(-2, 16), 2), 10 ** r.uniform(-7, -1)) for _ in range(r.randint(1, 6))]
    col = QColor("#1f77b4")

    def setter(w):
        w.set_curve("C", eb, ber, col)
        for e, b in mc:
            w.add_monte_carlo_point(e, b, b / 3, min(1.0, b * 3), "mc", QColor("#2ca02c"))
    d, _ = doc_of("BERWaterfall", setter=setter)
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = [v for s, _f, v in d.paths if s == col.name()]
    assert len(curve) == n
    for (px, py), e, b in zip(curve, eb, ber):
        close(xv(px), e, 1 / sx, "Eb/N0")
        close(yv(py), math.log10(b), 1 / sy, "log10 BER")
    diamonds = [p for _s, f, p in d.polygons if f == "#2ca02c" and len(p) >= 4]
    assert len(diamonds) == len(mc)
    for pts, (e, b) in zip(diamonds, mc):
        cx = sum(x for x, _ in pts[:4]) / 4
        cy = sum(y for _, y in pts[:4]) / 4
        close(xv(cx), e, 1 / sx, "Eb/N0 MC")
        close(yv(cy), math.log10(b), 1 / sy, "log10 BER MC")


def _distinct_roots(r, n, rmax):
    out = []
    while len(out) < n:
        z = complex(round(r.uniform(-rmax, rmax), 3), round(r.uniform(-rmax, rmax), 3))
        if abs(z) <= rmax and all(abs(z - q) > 0.05 for q in out):
            out.append(z)
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_pole_zero_every_root(tk, seed):
    """The axes are unlabelled: the |z| = 1 circle (accent) gives centre and
    scale; every zero ring and pole cross inverts to its root."""
    r = _rng("pz", seed)
    rmax = r.choice([0.9, 1.4, 2.5])
    roots = _distinct_roots(r, r.randint(2, 14), rmax)
    k = r.randint(1, len(roots) - 1)
    zeros, poles = roots[:k], roots[k:]
    # painted large so that 1 px is a small fraction of |z| (side = min(w, h) − 44)
    d, _ = doc_of("PoleZero", size=(800, 800),
                  setter=lambda w: w.set_data(poles, zeros, roc_radius=max(abs(p) for p in poles)))
    acc = [c for c, st in zip(d.circles, d.circle_strokes) if st == tk.accent.lower()]
    (cx, cy), R = max(acc, key=lambda c: c[2])[1:]
    tol = 1.0 / R + 1e-3
    rings = sorted((complex((x - cx) / R, -(y - cy) / R) for _f, (x, y), rr in d.circles
                    if abs(rr - 5.0) < 0.6 and _f in ("none", "")), key=lambda z: (z.real, z.imag))
    assert len(rings) == len(zeros)
    for got, z in zip(rings, sorted(zeros, key=lambda z: (z.real, z.imag))):
        assert abs(got - z) <= tol, (got, z)
    segs = [pts for s, pts in d.polys if s == tk.error_ink.lower() and len(pts) == 2]
    crosses = [complex(((a[0] + b[0]) / 2 - cx) / R, -((a[1] + b[1]) / 2 - cy) / R) for a, b in segs]
    assert len(crosses) == 2 * len(poles)  # two strokes per cross, drawn in sequence, same centre
    assert all(abs(crosses[i] - crosses[i + 1]) < 1e-3 for i in range(0, len(crosses), 2))
    centres = sorted(crosses[::2], key=lambda z: (z.real, z.imag))
    for got, p in zip(centres, sorted(poles, key=lambda z: (z.real, z.imag))):
        assert abs(got - p) <= tol, (got, p)


@pytest.mark.parametrize("seed", SEEDS)
def test_smith_every_point_and_trajectory_vertex(tk, seed):
    r = _rng("smith", seed)
    zl = complex(round(r.uniform(0.05, 6), 3), round(r.uniform(-5, 5), 3))
    sweep = [complex(*(lambda m, a: (m * math.cos(a), m * math.sin(a)))(r.uniform(0, 0.98), r.uniform(-3.1, 3.1)))
             for _ in range(r.randint(2, 40))]
    match = [complex(*(lambda m, a: (m * math.cos(a), m * math.sin(a)))(r.uniform(0, 0.98), r.uniform(-3.1, 3.1)))
             for _ in range(r.randint(2, 12))]

    def setter(w):
        w.set_load_impedance(zl.real, zl.imag)
        w.set_frequency_sweep(sweep)
        w.set_matching_trajectory(match)
    d, _ = doc_of("SmithChart", size=(800, 800), setter=setter)
    _f, fx, fy, fw, fh = [q for q in d.rects if q[0] == tk.field.lower()][0]
    cx0, cy0 = fx + fw / 2, fy + fh / 2
    rings = [c for c in d.circles if abs(c[1][0] - cx0) < 0.5 and abs(c[1][1] - cy0) < 0.5]
    (cx, cy), R = max(rings, key=lambda c: c[2])[1:]
    inv = lambda p: complex((p[0] - cx) / R, -(p[1] - cy) / R)  # noqa: E731
    tol = 1.0 / R + 1e-3
    g = (zl - 1) / (zl + 1)
    (pt,) = [c for f, c, rr in d.circles if f == tk.error_ink.lower() and abs(rr - 5.0) < 0.6]
    (yl,) = [c for f, c, rr in d.circles if f == tk.success_ink.lower() and abs(rr - 4.0) < 0.6]
    assert abs(inv(pt) - g) <= tol and abs(inv(yl) + g) <= tol
    assert any(abs(rr - abs(g) * R) <= 0.6 for _f, c, rr in rings), "círculo de ROE |Γ|"
    for colour, data in ((tk.warning_ink, sweep), (tk.accent, match)):
        segs = [pts for s, pts in d.polys if s == colour.lower() and len(pts) == 2]
        assert len(segs) == len(data) - 1
        for (a, b), g1, g2 in zip(segs, data, data[1:]):
            assert abs(inv(a) - g1) <= tol and abs(inv(b) - g2) <= tol


@pytest.mark.parametrize("seed", SEEDS)
def test_dtmf_every_bar_and_threshold_share_one_scale(tk, seed):
    """No numeric axis: every bar height, and the threshold line, are one
    common constant times the power; zero powers draw no bar; the printed
    value sits on its bar."""
    import re

    r = _rng("dtmf", seed)
    lows, highs = [697.0, 770.0, 852.0, 941.0], [1209.0, 1336.0, 1477.0, 1633.0]
    pw_ = [0.0 if r.random() < 0.2 else round(r.uniform(0.006, 1.5), 3) for _ in range(8)]
    thr = round(r.uniform(0.01, 0.5), 3)
    d, _ = doc_of("DTMFPower", setter=lambda w: w.set_powers(dict(zip(lows, pw_[:4])), dict(zip(highs, pw_[4:])),
                                                             None, 0.0, False, thr))
    bars = d.bars(100)
    nz = [v for v in pw_ if v > 0]
    assert len(bars) == len(nz)
    base = {round(y + h, 1) for _x, y, _w, h in bars}
    assert len(base) == 1
    (y0,) = base
    c = bars[0][3] / nz[0]
    for (_x, _y, _w, h), v in zip(bars, nz):
        close(h, c * v, 0.05, "altura ∝ potencia")
    th = [pts[0][1] for s, pts in d.polys if s == tk.warning_ink.lower() and len(pts) == 2]
    if y0 - c * thr >= 30:  # drawn only inside the plot
        assert any(abs(y - (y0 - c * thr)) <= 0.05 for y in th), "línea de umbral"
    vals = [float(t) for t, *_ in d.texts if re.fullmatch(r"\d\.\d{3}", t)]
    assert vals == [v for v in pw_ if v > 0.005]


@pytest.mark.parametrize("seed", SEEDS)
def test_link_budget_every_level_vertex_and_guideline(tk, seed):
    r = _rng("lb", seed)
    n = r.randint(2, 9)
    lv = [round(r.uniform(-130, 50), 1) for _ in range(n)]
    lv[0], lv[-1] = 40.0, -100.0 + round(r.uniform(-20, 20), 1)  # ≥ 40 dB span: two or more dBm labels
    nf, sens = round(r.uniform(-130, -90), 1), round(r.uniform(-120, -70), 1)
    levels = [(f"e{i}", v) for i, v in enumerate(lv)]
    d, _ = doc_of("LinkBudget", setter=lambda w: w.set_budget_data(levels, nf, sens, lv[-1] - sens))
    yv, to_px, sy = axis(d, "y", keep=lambda t: t.endswith("dBm"))
    segs = [pts for s, pts in d.polys if s == tk.accent.lower() and len(pts) == 2]
    assert len(segs) == n - 1
    verts = [segs[0][0]] + [b for _a, b in segs]
    xs = [p[0] for p in verts]
    assert all(b > a for a, b in zip(xs, xs[1:]))
    for (_px, py), v in zip(verts, lv):
        close(yv(py), v, 1 / sy, "nivel dBm")
    hl = [pts[0][1] for s, pts in d.polys if len(pts) == 2 and abs(pts[0][1] - pts[1][1]) < 1e-6]
    for v, what in ((nf, "N_floor"), (sens, "sensibilidad")):
        assert any(abs(yv(y) - v) <= 1 / sy for y in hl), what


@pytest.mark.parametrize("seed", SEEDS)
def test_fdm_every_band_vertex_and_overlap_edge(tk, seed):
    """No numeric axis: the printed «fc=…» labels with their carrier lines
    give the Hz→px map (affine over all carriers); every triangle vertex and
    every overlap edge then inverts to [fc − B, fc + B] (fc = 0 → [0, B]) and
    to the pairwise intersections, computed here independently."""
    r = _rng("fdm", seed)
    n = r.randint(2, 6)
    fcs = sorted(r.sample(range(5, 400), n))
    chans = [(f"C{i}", float(fc), float(r.randint(2, 40)), None) for i, fc in enumerate(fcs)]
    d, _ = doc_of("FDMSpectrum", setter=lambda w: w.set_channels(chans))
    labels = sorted((t[3:], x) for t, x, _y, _rot in d.texts if t.startswith("fc="))
    printed = sorted(float(t) for t, _x in labels)
    assert printed == [float(fc) for fc in fcs]
    skip = {tk.error_ink.lower(), tk.secondary.lower(), tk.hairline.lower(), tk.ink.lower()}
    xs = sorted({round(pts[0][0], 4) for st, pts in d.polys if len(pts) == 2 and not st.startswith(tuple(skip))
                 and abs(pts[0][0] - pts[1][0]) < 1e-6})  # the dotted carrier lines
    assert len(xs) == n
    a = (xs[-1] - xs[0]) / (fcs[-1] - fcs[0])
    b = xs[0] - a * fcs[0]
    for x, fc in zip(xs, fcs):  # affine over every carrier
        close(a * fc + b, x, PX_FIT, "portadora (mapa afín)")
    tol_hz = 1.0 / abs(a)
    hz = lambda px: (px - b) / a  # noqa: E731
    tris = sorted((pts for _s, _f, pts in d.polygons if len(pts) == 3), key=lambda q: q[1][0])  # by apex
    assert len(tris) == n
    for pts, (_nm, fc, bw, _c) in zip(tris, chans):
        lo, hi = (0.0, bw) if fc == 0 else (fc - bw, fc + bw)
        close(hz(pts[0][0]), lo, tol_hz, "borde inferior")
        close(hz(pts[1][0]), fc if lo < fc < hi else lo, tol_hz, "vértice superior")
        close(hz(pts[2][0]), hi, tol_hz, "borde superior")
    want = sorted(edge for i in range(n) for j in range(i + 1, n)
                  for (lo, hi) in [(max(chans[i][1] - chans[i][2], chans[j][1] - chans[j][2]),
                                    min(chans[i][1] + chans[i][2], chans[j][1] + chans[j][2]))]
                  if lo < hi for edge in (lo, hi))
    edges = sorted(e for f, x, _y, w, _h in d.rects if f == tk.error_ink.lower() for e in (hz(x), hz(x + w)))
    assert len(edges) == len(want), (edges, want)
    for got, exp in zip(edges, want):
        close(got, exp, tol_hz, "borde de solape")


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("recon", ["ideal_sinc", "zoh"])
def test_sampling_spectrum_every_replica_vertex_clip_aware(tk, seed, recon):
    """Every replica triangle vertex inverts to the engine's band
    (f_lo, 0)-(fc, 1)-(f_hi, 0); the widget clips to the plot, so a vertex
    drawn outside the plot must belong to a datum outside the axis range
    (QSvgGenerator keeps the unclipped coordinates)."""
    from academic_core.application.signals_service import SignalsService as S

    r = _rng(f"samp{recon}", seed)
    fmax = float(r.randint(10, 900))
    fs = float(r.randint(int(fmax * 0.6), int(fmax * 4)))
    d, _ = doc_of("SamplingSpectrum", setter=lambda w: w.set_parameters(fmax, fs, recon))
    xv, to_px, sx = axis(d, "x")
    f_range = max(fs * 1.8, fmax * 2.5)
    rep = S.sampled_spectrum_replicas(fs, fmax, f_range)
    (_f, plx, ply, plw, plh), = [q for q in d.rects if q[0] == tk.field.lower()]
    tris = sorted((pts for _s, f, pts in d.polygons if len(pts) == 3), key=lambda q: q[1][0])
    assert len(tris) == len(rep.bands)
    base = {round(p[1], 3) for t in tris for p in (t[0], t[2])}
    apex = {round(t[1][1], 3) for t in tris}
    assert len(base) == 1 and len(apex) == 1 and min(apex) < min(base)
    for pts, (_k, fc, lo, hi) in zip(tris, sorted(rep.bands, key=lambda b: b[1])):
        for (px, _py), f in zip(pts, (lo, fc, hi)):
            close(xv(px), f, 1 / sx, "frecuencia del vértice")
            if not (plx - 1 <= px <= plx + plw + 1):
                assert not (-f_range <= f <= f_range), ("vértice fuera del recorte con dato dentro del eje", f)
    if recon == "ideal_sinc":
        verts = [pts for s, pts in d.polys if s == tk.success_ink.lower() and len(pts) == 2]
        xs = sorted({round(xv(p[0]), 6) for v in verts for p in v})
        close(xs[0], -fs / 2, 1 / sx, "−fs/2")
        close(xs[-1], fs / 2, 1 / sx, "fs/2")
    else:  # ZOH |sinc(f/fs)|·1.05: y read on the base (0) → apex (1) scale of the triangles
        (y0,), (y1,) = base, apex
        (zoh,) = d.strokes(tk.success_ink)
        assert len(zoh) == 120
        for px, py in zoh:
            f = xv(px)
            arg = math.pi * f / fs
            want = 1.05 * (abs(math.sin(arg) / arg) if abs(arg) > 1e-6 else 1.0)
            # x is read back with ±1 px; the sinc slope turns that into a y error
            slope = 1.05 * math.pi / fs * 1.0 / sx * 2
            close((y0 - py) / (y0 - y1), want, 1.0 / (y0 - y1) + slope + 1e-3, "|H_ZOH|")
    if rep.alias_overlap is not None and rep.alias_overlap[0] < rep.alias_overlap[1]:
        a0, a1 = rep.alias_overlap
        bands = sorted((xv(x), xv(x + w)) for f, x, _y, w, h in d.rects if f == tk.error_ink.lower() and h > 0)
        for (g0, g1), (e0, e1) in zip(bands, [(-a1, -a0), (a0, a1)]):
            close(g0, e0, 1 / sx, "solape")
            close(g1, e1, 1 / sx, "solape")


def _tb_value(t):
    """Inverse of eye_diagram_plots.tb_label, written independently."""
    import re

    t = t.replace("−", "-")
    if t == "0":
        return 0.0
    m = re.fullmatch(r"([+-])(\d*)Tb(?:/(\d+))?", t)
    if m:
        n = float(m.group(2) or 1) / float(m.group(3) or 1)
        return n if m.group(1) == "+" else -n
    m = re.fullmatch(r"([+-]?\d*\.?\d+(?:e[+-]?\d+)?)Tb", t)
    return float(m.group(1)) if m else None


@pytest.mark.parametrize("seed", SEEDS)
def test_eye_every_trace_vertex(tk, seed):
    r = _rng("eye", seed)
    half = r.choice([0.5, 1.0, 1.5, 2.0])
    n = r.randint(8, 80)
    t = [-half + 2 * half * k / (n - 1) for k in range(n)]
    traces = [[round(r.uniform(-1.25, 1.25), 4) for _ in t] for _ in range(r.randint(1, 12))]
    d, _ = doc_of("EyeDiagram", setter=lambda w: w.set_eye_data(t, traces, 0.35, 1.0, 0.5, 0.1))
    yv, _, sy = axis(d, "y")
    labels = sorted((x, _tb_value(s)) for s, x, _y, _rot in d.texts if _tb_value(s) is not None)
    assert [v for _x, v in labels] == pytest.approx([-half + k * half / 2 for k in range(5)], abs=1e-3)
    grid = sorted({round(pts[0][0], 4) for s, pts in d.polys if s == tk.hairline.lower() and len(pts) == 2
                   and abs(pts[0][0] - pts[1][0]) < 1e-6})
    grid = [g for g in grid if g > 40]  # drop the frame's left edge if present
    assert len(grid) >= 5
    grid = grid[-5:] if len(grid) > 5 else grid
    a = (grid[-1] - grid[0]) / (2 * half)
    for g, k in zip(grid, range(5)):
        close(grid[0] + a * k * half / 2, g, PX_FIT, "rejilla de tiempo equiespaciada")
    tv = lambda px: -half + (px - grid[0]) / a  # noqa: E731
    paths = [v for s, _f, v in d.paths if s == tk.accent.lower() and len(v) == n]
    assert len(paths) == len(traces)
    for v, tr in zip(paths, traces):
        for (px, py), tt, yy in zip(v, t, tr):
            close(tv(px), tt, 1 / a, "t")
            close(yv(py), yy, 1 / sy, "amplitud")


@pytest.mark.parametrize("seed", SEEDS)
def test_spectrogram_every_cell_colour_and_placement(tk, seed):
    """The heat map is a raster (one pixel per STFT cell, embedded in the SVG
    as PNG). Every cell's colour is compared with matplotlib's own viridis at
    (dB − (max − 80)) / 80, clamped (independent colour table; NaN → the
    secondary grey), with the lowest frequency at the bottom row; the image
    rectangle inverts through the tick labels to the cell edges
    [t₀ − Δt/2, t_N + Δt/2] × [f₀ − Δf/2, f_M + Δf/2]."""
    import base64
    import re

    from matplotlib import colormaps
    from PySide6.QtGui import QColor, QImage

    r = _rng("spec", seed)
    nt, nf = r.randint(2, 60), r.randint(2, 40)
    dt, df = r.choice([0.01, 0.02, 0.5]), r.choice([10.0, 62.5, 100.0])
    times = [k * dt for k in range(nt)]
    freqs = [k * df for k in range(nf)]
    top = r.uniform(-20, 20)
    m = [[float("nan") if r.random() < 0.03 else round(r.uniform(top - 120, top), 2) for _ in times] for _ in freqs]
    m[r.randrange(nf)][r.randrange(nt)] = top

    def setter(w):
        w.set_colormap("viridis")
        w.set_spectrogram(times, freqs, m, layout="freq_time")
    d, _ = doc_of("Spectrogram", setter=setter)
    imgs = re.findall(r'<image x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"[^>]*base64,([^"]+)"', d.svg)
    ix, iy, iw, ih, b64 = max(imgs, key=lambda g: float(g[2]))
    img = QImage.fromData(base64.b64decode(b64))
    assert (img.width(), img.height()) == (nt, nf)
    finite = [v for row in m for v in row if v == v]
    lo = max(finite) - 80.0
    ref = colormaps["viridis"]
    grey = QColor(tk.secondary)
    for fi in range(nf):
        for ti in range(nt):
            got = img.pixelColor(ti, nf - 1 - fi)
            v = m[fi][ti]
            if v != v:
                want = (grey.red(), grey.green(), grey.blue())
            else:
                want = tuple(int(round(c * 255)) for c in ref(min(1.0, max(0.0, (v - lo) / 80.0)))[:3])
            assert (got.red(), got.green(), got.blue()) == want, (fi, ti, v)
    d.texts = [t for t in d.texts if t[1] < float(ix) + float(iw) + 4]  # drop the colour-bar dB labels
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    x0, x1 = float(ix), float(ix) + float(iw)
    y0, y1 = float(iy) + float(ih), float(iy)
    close(xv(x0), times[0] - dt / 2, 1 / sx, "borde t inferior")
    close(xv(x1), times[-1] + dt / 2, 1 / sx, "borde t superior")
    close(yv(y0), freqs[0] - df / 2, 1 / sy, "borde f inferior")
    close(yv(y1), freqs[-1] + df / 2, 1 / sy, "borde f superior")


@pytest.mark.parametrize("seed", SEEDS)
def test_audio_spectrum_every_vertex_against_numpy(tk, seed):
    """Every vertex of the dBFS curve inverts to an independent numpy
    spectrum: symmetric Hann (np.hanning), A_k = 2|X_k|/Σw (k = 0 and N/2
    without the 2), floor 1e-6, first 1024 samples, f_k = k·fs/N. The curve
    is clipped to the frame, so a vertex outside it must have a value
    outside [−100, 0] dBFS."""
    import numpy as np

    r = _rng("aspec", seed)
    fs = r.choice([8000, 16000, 22050, 44100])
    n = r.randint(16, 1500)
    x = [r.uniform(-1, 1) * r.choice([1.0, 0.05, 1e-4]) for _ in range(n)]
    d, _ = doc_of("AudioSpectrum", setter=lambda w: w.set_audio(x, sample_rate=fs))
    m = min(n, 1024)
    w = np.hanning(m)
    X = np.abs(np.fft.rfft(np.asarray(x[:m]) * w))
    amp = 2 * X / w.sum()
    amp[0] /= 2
    if m % 2 == 0:
        amp[-1] /= 2
    want = 20 * np.log10(np.maximum(1e-6, amp))
    f = np.arange(len(amp)) * fs / m
    yv, _, sy = axis(d, "y")
    xv, _, sx = axis(d, "x")
    segs = [pts for s, pts in d.polys if s == tk.accent_text.lower() and len(pts) == 2]
    assert len(segs) == len(amp) - 1
    verts = [segs[0][0]] + [b for _a, b in segs]
    # the plot frame: the smallest ground-coloured rectangle (the card background can share the token)
    _f, _x, py0, _w, ph = min((q for q in d.rects if q[0] == tk.ground.lower() and q[3] > 100 and q[4] > 100),
                              key=lambda q: q[3] * q[4])
    assert ph < 280, "marco del gráfico no encontrado"
    for (px, py), fk, db in zip(verts, f, want):
        close(xv(px), fk, 1 / sx, "f")
        close(yv(py), db, 1 / sy + 1e-6, "dBFS")
        if not (py0 - 1 <= py <= py0 + ph + 1):
            assert not (-100.0 <= db <= 0.0), ("vértice fuera del marco con valor dentro de la escala", db)


# --- clipping, checked on the raster (Qt honours the clip when painting a QImage)

def _offrange_cases():
    from PySide6.QtGui import QColor

    from academic_core.ui.signals_curve_specs import CurvePlotSpec, curve_series

    big = [4.0 * math.sin(2 * math.pi * 1000 * k / 8000) for k in range(1024)]  # +12 dBFS peak
    return {
        # BER down to 1e-20 (BPSK at 16 dB is ~1e-20): below the 10^-8 floor
        "BERWaterfall": (lambda w: w.set_curve("C", [0, 4, 8, 12, 16], [1e-1, 1e-3, 1e-8, 1e-14, 1e-20],
                                               QColor("#1f77b4")), "#1f77b4", "field"),
        "AudioSpectrum": (lambda w: w.set_audio(big, sample_rate=8000), "accent_text", "ground"),
        "XYCurve": (lambda w: (w.set_spec(CurvePlotSpec("t", "x", "y", (curve_series("s", range(100),
                                                                                    [((k % 17) - 8) * 5.0 for k in
                                                                                     range(100)]),))),
                               w.set_x_view((30.0, 60.0)), w.set_y_view((-10.0, 10.0))), "series0", "field"),
        "SamplingSpectrum": (lambda w: w.set_parameters(100.0, 130.0, "ideal_sinc"), "series5", "field"),
    }


@pytest.mark.parametrize("name", sorted(_offrange_cases()))
def test_off_range_data_is_not_painted_outside_the_plot(tk, name, monkeypatch):
    """Data beyond the axis range must be cut at the plot frame. The widget is
    painted into a QImage (raster: clipping applies) and no pixel of the data
    colour may lie outside the frame (±2 px of antialiasing)."""
    from PySide6.QtCore import QPoint, QSize
    from PySide6.QtGui import QColor, QImage, QPainter

    from test_signals_widget_render_audit import _cases

    setter, colour, frame_tok = _offrange_cases()[name]
    col = QColor(colour if colour.startswith("#") else getattr(tk, colour, None) or tk.series[int(colour[-1])])
    d, _ = doc_of(name, setter=setter)
    frames = [q for q in d.rects if q[0] == getattr(tk, frame_tok).lower() and q[3] > 100 and q[4] > 100]
    _f, fx, fy, fw, fh = min(frames, key=lambda q: q[3] * q[4])
    factory, _v = _cases()[name]
    w = factory()
    w.resize(560, 300)
    setter(w)
    # text is not a data mark (titles and callouts may share the data colour):
    # it is not painted at all, so no pixel needs to be excused
    monkeypatch.setattr(QPainter, "drawText", lambda self, *a, **k: None)
    img = QImage(QSize(560, 300), QImage.Format.Format_ARGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    w.render(p, QPoint(0, 0))
    p.end()
    target = (col.red(), col.green(), col.blue())
    inside_hits = outside = 0
    where = []
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if abs(c.red() - target[0]) + abs(c.green() - target[1]) + abs(c.blue() - target[2]) > 24:
                continue
            if fx - 2 <= x <= fx + fw + 2 and fy - 2 <= y <= fy + fh + 2:
                inside_hits += 1
            else:
                outside += 1
                where.append((x, y))
    assert inside_hits > 20, "la traza no se ha encontrado dentro del marco"
    assert outside == 0, (name, outside, (fx, fy, fw, fh), where[:3], where[-3:])
