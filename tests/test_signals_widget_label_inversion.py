"""Widget data fidelity through the widget's own painted labels (SIG-GAP-01).

Each widget is painted into Qt's ``QSvgGenerator`` (the same path as the UI
action «Exportar SVG…»), which records the real ``paintEvent`` drawing
commands as vector elements. The test then:

1. pairs every numeric tick label (``<text>``) with the tick/grid line it
   labels, and fits value → pixel; all labels of an axis must be colinear
   (≤ 0.75 px), i.e. the axis really is linear in what it prints (log axes
   print ``10^k`` and are fitted in decades);
2. takes the data marks (polylines, path vertices, circles, bars) drawn with
   the data's theme token and inverts them through that fit;
3. compares with the input (or an independent closed form).

This is independent of the widget's internal mapping code: only the painted
text and geometry are used. Widgets without numeric axes (pole-zero, Smith,
FDM, DTMF) are checked through geometric invariants instead (unit circle,
|Γ| ≤ 1, band edges, bar ratios).

Not covered: label overlap/legibility, font metrics, anti-aliasing.
"""
from __future__ import annotations

import math
import os
import re
import uuid
import xml.etree.ElementTree as ET

import pytest

from test_signals_widget_render_audit import _cases

NS = "{http://www.w3.org/2000/svg}"
PX_FIT = 2.0 if os.name == "nt" else 0.75  # px: Qt writes coordinates with ~6 significant digits; DirectWrite on Windows adds ~1 px subpixel glyph jitter


# ---------------------------------------------------------------------------
# Qt SVG reader
# ---------------------------------------------------------------------------

def _mat(t):
    m = re.search(r"matrix\(([^)]*)\)", t or "")
    return tuple(float(v) for v in m.group(1).split(",")) if m else (1, 0, 0, 1, 0, 0)


def _mul(A, B):
    a, b, c, d, e, f = A
    a2, b2, c2, d2, e2, f2 = B
    return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2, a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def _ap(M, x, y):
    a, b, c, d, e, f = M
    return (a * x + c * y + e, b * x + d * y + f)


def _path_vertices(d):
    """Vertices of M/L (and C end points) of a Qt-generated path."""
    out, cmd, nums = [], None, []
    for tok in re.findall(r"[MLCZmlcz]|-?\d*\.?\d+(?:e[+-]?\d+)?", d):
        if tok.isalpha():
            cmd, nums = tok, []
            continue
        nums.append(float(tok))
        if cmd in "ML" and len(nums) == 2:
            out.append(tuple(nums))
            nums = []
        elif cmd == "C" and len(nums) == 6:
            out.append(tuple(nums[4:]))
            nums = []
    return out


class Doc:
    def __init__(self, svg: str):
        self.svg = svg
        self.texts, self.lines, self.polys, self.circles, self.paths, self.rects = [], [], [], [], [], []
        self.circle_strokes = []
        self.polygons = []
        self._walk(ET.fromstring(svg.encode("utf-8")), (1, 0, 0, 1, 0, 0), None, None)

    def _walk(self, el, M, stroke, fill):
        M = _mul(M, _mat(el.get("transform")))
        stroke, fill = el.get("stroke", stroke), el.get("fill", fill)
        tag = el.tag.replace(NS, "")
        if tag == "text":
            x, y = _ap(M, float(el.get("x")), float(el.get("y")))
            self.texts.append(("".join(el.itertext()).strip(), x, y, abs(M[1]) > 1e-9 or abs(M[2]) > 1e-9))
        elif tag == "polyline":
            pts = [_ap(M, *map(float, p.split(","))) for p in el.get("points").split()]
            self.polys.append(((stroke or "").lower(), pts))
            if len(pts) == 2:
                self.lines.append(pts)
        elif tag == "polygon":
            pts = [_ap(M, *map(float, q.split(","))) for q in el.get("points").split()]
            self.polygons.append(((stroke or "").lower(), (fill or "").lower(), pts))
        elif tag == "circle":
            self.circles.append(((fill or "").lower(), _ap(M, float(el.get("cx")), float(el.get("cy"))), float(el.get("r", 0)) * abs(M[0])))
            self.circle_strokes.append((stroke or "").lower())
        elif tag == "path":
            self.paths.append(((stroke or "").lower(), (fill or "").lower(), [_ap(M, *p) for p in _path_vertices(el.get("d", ""))]))
        elif tag == "rect":
            x, y = _ap(M, float(el.get("x", 0)), float(el.get("y", 0)))
            self.rects.append(((fill or "").lower(), x, y, float(el.get("width", 0)) * M[0], float(el.get("height", 0)) * M[3]))
        for ch in el:
            self._walk(ch, M, stroke, fill)

    def segments(self, colour):
        """Vertices of a trace drawn as many 2-point segments of one colour."""
        c = colour.lower()
        return [p for s, pts in self.polys if s == c and len(pts) == 2 for p in pts]

    def bars(self, max_width):
        """Filled data rectangles (fill not none), narrower than ``max_width``."""
        return sorted((x, y, w, h) for f, x, y, w, h in self.rects if f not in ("none", "") and 0 < w < max_width and h > 0)

    def strokes(self, colour):
        c = colour.lower()
        return [pts for s, pts in self.polys if s == c and len(pts) > 2] + [v for s, _f, v in self.paths if s == c and len(v) > 2]


_PFX = {"G": 1e9, "M": 1e6, "k": 1e3, "m": 1e-3, "": 1.0}


def num(t):
    """Value of a tick label (``10^k`` → k). Accepts a trailing unit."""
    t = t.replace("−", "-").strip()
    m = re.fullmatch(r"10\^(-?\d+)", t)
    if m:
        return float(m.group(1))
    m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)\s*(?:([GMkm]?)(?:Hz|s|V|W)|dB[a-zA-Z]*|°|%)?", t)
    if not m:
        return None
    return float(m.group(1)) * _PFX.get(m.group(2) or "", 1.0)


def _y_pairs(doc, keep):
    out = []
    for t, x, y, rot in doc.texts:
        v = num(t)
        if v is None or rot or not keep(t):
            continue
        best = None
        for (x1, y1), (x2, y2) in doc.lines:
            if abs(y1 - y2) > 1e-6:
                continue
            lo, hi = min(x1, x2), max(x1, x2)
            near = (x - 1 <= lo <= x + 6 * len(t) + 14) or (lo - 14 <= x <= hi + 2)
            dy = abs(y1 - (y - 3.3))
            if near and dy <= 6 and (best is None or dy < best[0]):
                best = (dy, y1, t)
        if best:
            out.append((v, best[1], (t, x, y)))
    return out


def _x_pairs(doc, keep, skip):
    out = []
    for t, x, y, rot in doc.texts:
        v = num(t)
        if v is None or rot or not keep(t) or (t, x, y) in skip:
            continue
        best = None
        for (x1, y1), (x2, y2) in doc.lines:
            if abs(x1 - x2) > 1e-6 or not (x - 2 <= x1 <= x + 6 * len(t) + 2):
                continue
            if not (y - 18 <= max(y1, y2) <= y):
                continue
            dx = abs(x1 - (x + 2.6 * len(t)))
            if best is None or dx < best[0]:
                best = (dx, x1)
        if best:
            out.append((v, best[1]))
    return out


def axis(doc, which, keep=lambda t: True, min_labels=2):
    """(to_val, to_px, scale) fitted from the painted labels of one axis."""
    ys = _y_pairs(doc, keep)
    if which == "y":
        pairs = [(v, p) for v, p, _ in ys]
    else:
        pairs = _x_pairs(doc, keep, {k for _, _, k in ys})
    uniq = {}
    for v, p in pairs:
        uniq.setdefault(v, p)
    pts = sorted(uniq.items())
    assert len(pts) >= min_labels, f"eje {which}: {len(pts)} etiquetas numéricas emparejadas"
    (v0, p0), (v1, p1) = pts[0], pts[-1]
    a = (p1 - p0) / (v1 - v0)
    b = p0 - a * v0
    worst = max(abs(a * v + b - p) for v, p in pts)
    assert worst <= PX_FIT, f"eje {which}: etiquetas no colineales ({worst:.2f} px)"
    return (lambda p: (p - b) / a), (lambda v: a * v + b), abs(a)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture()
def tk(monkeypatch, qapp):
    from PySide6.QtCore import QSettings
    from academic_core.ui import theme as T

    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    st = QSettings(T.ORG, T.APP)
    st.setValue(T.APPEARANCE_KEY, "light")
    yield T.current_tokens()
    st.clear()
    st.sync()


def doc_of(name, variant="normal", size=(560, 300), setter=None):
    from PySide6.QtCore import QSize
    from academic_core.ui.plot_svg_export import widget_to_svg

    factory, variants = _cases()[name]
    w = factory()
    w.resize(*size)
    (setter or variants[variant])(w)
    return Doc(widget_to_svg(w, QSize(*size))), w


def close(got, exp, tol, what):
    assert abs(got - exp) <= tol, f"{what}: {got} vs {exp} (tol {tol})"


# ---------------------------------------------------------------------------
# Line / point plots: marks inverted through both axes
# ---------------------------------------------------------------------------

def test_stem_heads_invert_to_samples(tk):
    xs = list(range(-5, 6))
    ys = [0.5, -1, 2, 0, 3.5, -0.75, 1, 0.2, -0.4, 0.9, 0.0]
    d, _ = doc_of("Stem")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    heads = sorted(c for f, c, _r in d.circles if f == tk.accent.lower())
    assert len(heads) == len(xs)
    for (px, py), x, y in zip(heads, xs, ys):
        close(xv(px), x, 1 / sx, "stem n")
        close(yv(py), y, 1 / sy, "stem x[n]")


def test_convolution_output_inverts(tk):
    d, _ = doc_of("ConvolutionRegimes")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (line,) = d.strokes(tk.accent)
    assert len(line) == 7
    for (px, py), n, y in zip(line, range(7), [1, 3, 6, 9, 12, 9, 5]):
        close(xv(px), n, 1 / sx, "n")
        close(yv(py), y, 1 / sy, "y[n]")


def test_gibbs_waveform_inverts_to_engine_synthesis(tk):
    from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer as F, WaveformPreset, SmoothingWindow

    d, _ = doc_of("GibbsOscilloscope")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    a0, harm = F.get_preset_harmonics(WaveformPreset.SQUARE, f0=1.0, max_harmonics_K=15, amplitude=1.0)
    t = [k / 400 for k in range(801)]
    y = F.evaluate_waveform(a0, harm, 1.0, t, smoothing=SmoothingWindow.NONE)
    (curve,) = d.strokes(tk.accent_text)
    assert len(curve) == 801
    for k in range(0, 801, 40):
        close(xv(curve[k][0]), t[k], 1 / sx, "t")
        close(yv(curve[k][1]), y[k], 1 / sy, "y(t)")


def test_frequency_response_inverts(tk):
    F = [k / 100 for k in range(51)]
    mag = [0.0 if x < 0.2 else -60.0 for x in F]
    d, _ = doc_of("FrequencyResponse")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = d.strokes(tk.accent)
    assert len(curve) == 51
    for (px, py), x, y in zip(curve, F, mag):
        close(xv(px), x, 1 / sx, "F")
        close(yv(py), y, 1 / sy, "|H| dB")


def test_bode_log_frequency_and_both_y_axes_invert(tk):
    f = [10 ** (k / 10) for k in range(31)]
    mag = [-20 * math.log10(math.sqrt(1 + (x / 100.0) ** 2)) for x in f]
    pha = [-math.degrees(math.atan(x / 100.0)) for x in f]
    d, _ = doc_of("Bode")
    xv, _, sx = axis(d, "x")
    mv, _, smag = axis(d, "y", keep=lambda t: not t.endswith("°"))
    pv, _, spha = axis(d, "y", keep=lambda t: t.endswith("°"))
    (mc,) = d.strokes(tk.accent)
    (pc,) = d.strokes(tk.success_ink)
    for (px, py), x, y in zip(mc, f, mag):
        close(xv(px), math.log10(x), 1 / sx, "log10 f")
        close(mv(py), y, 1 / smag, "|H| dB")
    for (px, py), y in zip(pc, pha):
        close(pv(py), y, 1 / spha, "fase °")


def test_windowed_spectrum_inverts(tk):
    F = [k / 100 for k in range(51)]
    mag = [max(-90.0, 20 * math.log10(abs(math.sin(math.pi * 8 * x) / (8 * math.sin(math.pi * x))) + 1e-9)) if x else 0.0 for x in F]
    d, _ = doc_of("WindowedSpectrum")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = d.strokes(tk.accent)
    shown = [(x, y) for x, y in zip(F, mag)]
    assert len(curve) == len(shown)
    lo = yv(max(p[1] for p in curve))  # floor of the visible range (clamped)
    for (px, py), (x, y) in zip(curve, shown):
        close(xv(px), x, 1 / sx, "F")
        close(yv(py), max(y, lo), 1 / sy, "dB")


def _quant(x):
    """Mid-tread 3-bit quantizer on [-1, 1] through the engine (one sample)."""
    from academic_core.domain.signals.model import Axis, Signal, SignalKind
    from academic_core.domain.signals.quantize import uniform_quantize

    sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=1, unit="s"), values=(float(x),), fm=1.0)
    return float(uniform_quantize(sig, 3, -1.0, 1.0, True).quantized_signal.values[0])


def test_quantizer_staircase_inverts_to_engine_levels(tk):
    d, _ = doc_of("Quantization")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (stairs,) = d.strokes(tk.accent)
    for px, py in stairs:
        x = xv(px)
        # every vertex lies on the engine's characteristic (at a riser both levels are valid)
        q_l, q_r = _quant(x - 2 / sx), _quant(x + 2 / sx)
        y = yv(py)
        assert min(abs(y - q_l), abs(y - q_r)) <= 1.5 / sy, (x, y, q_l, q_r)


def test_radar_correlation_inverts(tk):
    lags = list(range(-10, 11))
    r = [math.exp(-((k - 3) ** 2) / 4) for k in lags]
    d, _ = doc_of("CorrelationRadar")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (curve,) = d.strokes(tk.success_ink)
    label_step = 0.005  # labels printed with 2 decimals ("0.38"): value error ≤ half a digit
    for (px, py), k, v in zip(curve, lags, r):
        close(xv(px), k, 1 / sx, "lag")
        close(yv(py), v, 1 / sy + label_step, "r_xy")


def test_sparameters_invert(tk):
    f = [1e9 + k * 1e8 for k in range(21)]
    s11 = [-5 - 25 * math.exp(-((k - 10) ** 2) / 8) for k in range(21)]
    s21 = [12 + 3 * math.exp(-((k - 10) ** 2) / 30) for k in range(21)]
    d, _ = doc_of("SParameter")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (c11,) = d.strokes(tk.accent)
    (c21,) = d.strokes(tk.warning_ink)
    for (px, py), x, y in zip(c11, f, s11):
        close(xv(px), x, 1 / sx, "f")
        close(yv(py), y, 1 / sy, "S11")
    for (px, py), y in zip(c21, s21):
        close(yv(py), y, 1 / sy, "S21")


def test_ber_waterfall_inverts_in_decades(tk):
    eb = [0, 2, 4, 6, 8, 10]
    ber = [7.9e-2, 3.8e-2, 1.25e-2, 2.4e-3, 1.9e-4, 3.9e-6]
    from PySide6.QtGui import QColor

    d, _ = doc_of("BERWaterfall")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    curves = d.strokes(QColor("#1f77b4").name())
    assert curves, "curva BPSK no encontrada"
    pts = [p for c in curves for p in c]
    for x, b in zip(eb, ber):
        hit = [p for p in pts if abs(xv(p[0]) - x) <= 1 / sx]
        assert hit, f"sin vértice en Eb/N0={x}"
        close(yv(hit[0][1]), math.log10(b), 1 / sy, "log10 BER")


def test_constellation_points_invert(tk):
    rx = [(0.7 + 0.05 * math.cos(k), 0.7 + 0.05 * math.sin(3 * k)) for k in range(60)]
    d, _ = doc_of("Constellation")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    got = [c for f, c, _r in d.circles if f == tk.accent.lower()]
    assert len(got) == len(rx)
    for (px, py), (i, q) in zip(got, rx):
        close(xv(px), i, 1 / sx, "I")
        close(yv(py), q, 1 / sy, "Q")
    assert sx == pytest.approx(sy, rel=0.02), "I y Q deben tener la misma escala"


def test_xy_curve_widget_inverts(tk):
    d, _ = doc_of("XYCurve")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    (c,) = d.strokes(tk.series[0])
    for (px, py), k in zip(c, range(50)):
        close(xv(px), k, 1 / sx, "n")
        close(yv(py), math.log10(0.01 + math.exp(-k / 8)), 1 / sy, "log10 MSE")


# ---------------------------------------------------------------------------
# Single-axis checks (the other axis is categorical, symbolic or time span)
# ---------------------------------------------------------------------------

def test_audio_oscilloscope_amplitude_and_time_axes(tk):
    """Regression: the trace used 0.45·ph per unit while «±1.0» sat at the frame
    edges (0.8 read as 0.74); the time axis had no ticks."""
    sig = [0.8 * math.sin(2 * math.pi * 440.0 * k / 8000.0) for k in range(400)]
    d, _ = doc_of("AudioOscilloscope")
    yv, _, sy = axis(d, "y")
    xv, _, sx = axis(d, "x")
    left, right = d.segments(tk.series[0]), d.segments(tk.success_ink)
    assert len(left) > 500 and len(right) > 500
    for pts, scale in ((left, 1.0), (right, 0.5)):  # original and 0.5·original
        for k in range(0, 398, 7):  # vertex k is sample k (step 1 for 400 samples)
            (px, py) = pts[2 * k]
            close(xv(px), k / 8000.0, 1 / sx, "t [s] (labels in ms, SI prefix applied)")
            close(yv(py), scale * sig[k], 1 / sy, "amplitud")


def test_eye_amplitude_axis(tk):
    d, _ = doc_of("EyeDiagram")
    yv, _, sy = axis(d, "y")
    verts = [p for s, _f, v in d.paths if len(v) > 10 for p in v]
    assert verts
    ys = [yv(p[1]) for p in verts]
    close(max(ys), 1.0, 2 / sy, "traza +1")
    close(min(ys), -1.0, 2 / sy, "traza −1")


def test_link_budget_levels_axis(tk):
    d, _ = doc_of("LinkBudget")
    yv, to_px, sy = axis(d, "y", keep=lambda t: t.endswith("dBm"))
    bars = [v for s, f, v in d.paths if f == tk.series[0].lower() and len(v) >= 8]
    assert len(bars) == 5
    zero = to_px(0.0)
    for v, lvl in zip(sorted(bars, key=lambda v: min(p[0] for p in v)), (30.0, 45.0, -105.0, -90.0, -98.0)):
        far = max((p[1] for p in v), key=lambda y: abs(y - zero))  # bar end away from the 0 dBm anchor
        close(yv(far), lvl, 1.5 / sy, "nivel dBm")


def test_harmonic_bars_heights_invert(tk):
    amps = [4 / (math.pi * k) for k in range(1, 12, 2)]
    d, _ = doc_of("HarmonicBar")
    yv, to_px, sy = axis(d, "y")
    tops = [(x, y) for x, y, w, h in d.bars(100)]
    assert len(tops) == len(amps), tops
    for (_x, y), a in zip(tops, amps):
        close(yv(y), a, 1 / sy, "amplitud")


def test_spectrogram_axes_are_linear(tk):
    d, _ = doc_of("Spectrogram")
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y", keep=lambda t: "s" not in t and float(num(t) or 0) >= 0)
    assert sx > 0 and sy > 0


def test_sampling_spectrum_frequency_axis(tk):
    d, _ = doc_of("SamplingSpectrum")
    xv, _, sx = axis(d, "x")
    # f_max = 100, fs = 150: the aliasing overlap bands are [fs - f_max, f_max] = [50, 100] and its mirror
    bands = sorted((xv(x), xv(x + w)) for f, x, y, w, h in d.rects if f == tk.error_ink.lower() and h > 0)
    assert len(bands) == 2
    for (a, b), (ea, eb) in zip(bands, [(-100.0, -50.0), (50.0, 100.0)]):
        close(a, ea, 1 / sx, "inicio del solape")
        close(b, eb, 1 / sx, "fin del solape")


@pytest.mark.parametrize("f0", [500.0, 437.5, 1000.0])
def test_audio_spectrum_reads_sine_amplitude_in_dbfs(qapp, tk, f0):
    """Regression: the in-widget Goertzel read a 0.8 sine at 500 Hz as -77.7 dB.
    Oracle: an on-bin sine of amplitude A reads 20·log10(A) dBFS at f0 after
    Hann coherent-gain correction (scalloping ≤ 1.42 dB off-bin)."""
    from academic_core.ui.audio_spectrum_plots import AudioSpectrumPlotWidget

    x = [0.8 * math.sin(2 * math.pi * f0 * k / 8000) for k in range(1024)]
    on_bin = abs(f0 * 1024 / 8000 - round(f0 * 1024 / 8000)) < 1e-9
    d, w = doc_of("AudioSpectrum", setter=lambda w: w.set_audio(x, sample_rate=8000))
    yv, _, sy = axis(d, "y")
    xv, _, sx = axis(d, "x")
    pts = d.segments(tk.accent_text)
    assert len(pts) > 500
    px, py = min(pts, key=lambda p: p[1])
    close(xv(px), f0, 8000 / 1024 + 1 / sx, "frecuencia del pico [Hz]")
    expected = 20 * math.log10(0.8)
    close(yv(py), expected, (0.05 if on_bin else 1.45) + 1 / sy, "pico [dBFS]")
    assert w.peak_freq == pytest.approx(f0, abs=8000 / 1024)


# ---------------------------------------------------------------------------
# Geometric invariants (no numeric axes)
# ---------------------------------------------------------------------------

def test_pole_zero_marks_on_unit_circle_scale(tk):
    d, _ = doc_of("PoleZero")
    acc = [c for c, st in zip(d.circles, d.circle_strokes) if st == tk.accent.lower()]
    (cx, cy), R = max(acc, key=lambda c: c[2])[1:]  # |z| = 1, drawn in the accent token
    zeros = sorted(((x - cx) / R, -(y - cy) / R) for _f, (x, y), r in acc if r < R / 4)
    assert len(zeros) == 2
    assert zeros[0] == (pytest.approx(-1.0, abs=0.02), pytest.approx(0.0, abs=0.02))
    assert zeros[1] == (pytest.approx(1.0, abs=0.02), pytest.approx(0.0, abs=0.02))
    segs = [pts for s, pts in d.polys if s == tk.error_ink.lower() and len(pts) == 2]
    centres = {(round(((a[0] + b[0]) / 2 - cx) / R, 2), round(-((a[1] + b[1]) / 2 - cy) / R, 2)) for a, b in segs}
    assert centres == {(0.5, 0.5), (0.5, -0.5), (-0.8, 0.0)}, centres
    # ROC |z| = 0.8: the ROC boundary path reaches 0.8·R from the centre
    roc = [v for s, f, v in d.paths if f not in ("none", "") and len(v) >= 4 and s == "none"]
    assert roc and max(math.hypot(x - cx, y - cy) for x, y in roc[0][:4]) == pytest.approx(0.8 * R, abs=0.5)


def test_smith_gamma_point_matches_closed_form(tk):
    d, w = doc_of("SmithChart")
    _f, fx, fy, fw, fh = [r for r in d.rects if r[0] == tk.field.lower()][0]
    cx, cy = fx + fw / 2, fy + fh / 2
    rings = [c for c in d.circles if abs(c[1][0] - cx) < 0.5 and abs(c[1][1] - cy) < 0.5 and c[0] in ("none", "")]
    R = max(c[2] for c in rings)  # |Γ| = 1: the largest circle centred in the chart area
    g = (complex(1.5, 0.8) - 1) / (complex(1.5, 0.8) + 1)
    pts = [((x - cx) / R, -(y - cy) / R) for f, (x, y), r in d.circles if f not in ("none", "") and r < R / 4]
    assert any(abs(complex(*p) - g) <= 0.02 for p in pts), (pts, g)


def test_fdm_bands_and_overlap_follow_engine(tk):
    """No numeric axis: the carrier lines, paired with their printed «fc=…»,
    give the Hz→px map (must be affine over 3 carriers); band edges and the
    overlap band then invert to the engine's ``fdm_occupied_band`` and
    ``check_fdm_spectral_overlap``."""
    from academic_core.domain.signals.modulation import fdm_occupied_band

    chans = [(10.0, 10.0), (25.0, 10.0), (60.0, 5.0)]
    d, _ = doc_of("FDMSpectrum")
    skip = {tk.error_ink.lower(), tk.secondary.lower(), tk.hairline.lower(), tk.ink.lower()}
    carriers = sorted(pts[0][0] for st, pts in d.polys
                      if len(pts) == 2 and st not in skip and abs(pts[0][0] - pts[1][0]) < 1e-6)
    fcs = sorted(float(t[3:]) for t, *_ in d.texts if t.startswith("fc="))
    assert fcs == [10.0, 25.0, 60.0] and len(carriers) == 3
    a = (carriers[-1] - carriers[0]) / (fcs[-1] - fcs[0])
    b = carriers[0] - a * fcs[0]
    close(a * fcs[1] + b, carriers[1], PX_FIT, "portadora central (mapa afín)")
    hz = lambda px: (px - b) / a
    bands = sorted(pts for _s, f, pts in d.polygons if len(pts) >= 3)
    assert len(bands) == 3
    for pts, (fc, bw) in zip(sorted(bands, key=lambda q: min(x for x, _ in q)), chans):
        lo, hi = fdm_occupied_band(fc, bw)
        close(hz(min(x for x, _ in pts)), lo, 1 / a, "borde inferior de banda")
        close(hz(max(x for x, _ in pts)), hi, 1 / a, "borde superior de banda")
    ov = sorted(pts[0][0] for st, pts in d.polys if st == tk.error_ink.lower())
    assert [round(hz(x), 1) for x in ov] == [15.0, 20.0]  # [0,20] ∩ [15,35]


def test_dtmf_bar_heights_are_proportional_to_power(tk):
    low = {697.0: 0.9, 770.0: 0.02, 852.0: 0.01, 941.0: 0.01}
    high = {1209.0: 0.8, 1336.0: 0.02, 1477.0: 0.01, 1633.0: 0.0}
    d, _ = doc_of("DTMFPower")
    bars = d.bars(100)
    powers = list(low.values()) + list(high.values())
    drawn = [h for _x, _y, _w, h in bars]
    # regression: a 2 px floor drew P = 0 (1633 Hz) as a bar the size of P = 0.01
    assert len(drawn) == sum(1 for v in powers if v > 0), "potencia 0 no debe dibujar barra"
    base = {round(y + h, 1) for _x, y, _w, h in bars}
    assert len(base) == 1, "todas las barras parten de la misma línea base"
    c = drawn[0] / powers[0]
    for h, pw_ in zip(drawn, [v for v in powers if v > 0]):
        close(h, c * pw_, 1.5, "altura ∝ potencia")
    # printed values sit on their bars
    vals = [num(t) for t, *_ in d.texts if re.fullmatch(r"\d\.\d{3}", t)]
    assert vals == [v for v in powers if v > 0]


def test_smith_unit_circle_fits_the_chart_area(tk):
    d, _ = doc_of("SmithChart")
    _f, fx, fy, fw, fh = [r for r in d.rects if r[0] == tk.field.lower()][0]
    cx, cy = fx + fw / 2, fy + fh / 2
    R = max(c[2] for c in d.circles if abs(c[1][0] - cx) < 0.5 and abs(c[1][1] - cy) < 0.5)
    assert R <= min(fw, fh) / 2 and R >= 0.9 * min(fw, fh) / 2
    # constant-r circles: centre r/(1+r), radius 1/(1+r) (closed form) for r = 0.2, 0.5, 1, 2, 5
    for r in (0.2, 0.5, 1.0, 2.0, 5.0):
        assert any(abs(c[1][0] - (cx + R * r / (1 + r))) < 0.6 and abs(c[2] - R / (1 + r)) < 0.6 for c in d.circles), r


def test_oscilloscope_envelope_keeps_single_sample_spike():
    """§19.2: min/max envelope when samples outnumber pixels. Regression: the
    former 1-in-step decimation dropped a one-sample spike."""
    from academic_core.ui.audio_oscilloscope_plots import oscilloscope_trace

    x = [0.0] * 20000
    x[12345] = 0.9
    x[777] = -0.7
    tr = oscilloscope_trace(x, len(x), 495.0)
    vals = [v for _, v in tr]
    assert max(vals) == 0.9 and min(vals) == -0.7
    spike_x = [xo for xo, v in tr if v == 0.9][0]
    assert spike_x == pytest.approx(12345 / 20000 * 495.0, abs=495.0 / 495 + 1e-9)  # within its pixel column
    assert len(tr) <= 2 * 495
    # fewer samples than pixels: every sample is a vertex, unchanged
    small = [0.1, -0.2, 0.3]
    assert oscilloscope_trace(small, 3, 300.0) == [(0.0, 0.1), (100.0, -0.2), (200.0, 0.3)]


def test_oscilloscope_widget_draws_envelope_extremes(tk):
    x = [0.05 * math.sin(k / 50) for k in range(40000)]
    x[30001] = 1.0
    d, _ = doc_of("AudioOscilloscope", setter=lambda w: w.set_audio(x, sample_rate=8000))
    yv, _, sy = axis(d, "y")
    pts = d.segments(tk.accent_text)
    close(max(yv(p[1]) for p in pts), 1.0, 1 / sy, "pico de una muestra visible")
