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

from test_signals_widget_label_inversion import Doc, axis, close, doc_of  # noqa: F401  (fixtures below)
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
