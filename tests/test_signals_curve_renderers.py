"""§19 curve renderers, UI SVG export, contrast and size sweep (SIG-GAP-01).

Scope (what these tests exercise, nothing more):

* Engine regressions found while wiring the group-delay plot
  (``biquad_sos.from_poles_zeros`` dropped zeros without a pole partner;
  ``BiquadCascade.group_delay`` differentiated the phase numerically and
  spiked at unit-circle zeros). Oracles are closed forms derived by hand,
  independent of the engine: linear-phase FIR (L-1)/2, first-order all-pass
  (1-a²)/(1-2a cos ω+a²), and 1+z⁻¹ → ½.
* Data fidelity of :func:`export_xy_curves_svg`: every polyline vertex is
  inverted through the printed tick labels (linear and decade axes) and must
  return the engine value plotted.
* The §19 curves fed by the engine (ROC, Welch PSD, NLMS/RLS learning curve,
  ML estimator variance vs CRB, I/Q) are compared with independent oracles:
  Q-function ROC, sine frequency, NLMS misadjustment, σ²/‖s‖² and the samples.
* UI SVG export: every plot widget of ``SignalsLabPanel`` carries the action
  and its SVG parses, is accepted by QSvgRenderer and draws ink.
* WCAG contrast of the tokens plots paint with, in the 8 A10 variants, and a
  static scan for hard-coded colours in the plot modules.
* Size sweep: the 23 widgets and 18 exporters at 3 sizes.

Not covered: perceptual quality, font metrics/overlap of long labels, colour
vision simulation beyond the token contrast ratios.
"""
from __future__ import annotations

import math
import pathlib
import re
import uuid
import xml.etree.ElementTree as ET

import pytest

from academic_core.domain.signals.biquad_sos import BiquadCascade, group_delay
from academic_core.ui.xy_curve_plots import (
    CurvePlotSpec, RefLine, XYCurvePlotWidget, curve_series, export_xy_curves_svg, xy_curve_layout,
)
from academic_core.ui import signals_curve_specs as cs

from test_signals_svg_renderer_contract import (
    CONSUMER_CASES, assert_contract, assert_visible, axis_map, find, points,
)

PI = math.pi


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------------------
# 1. Engine regressions: biquad_sos zeros and exact group delay
# ---------------------------------------------------------------------------

def _poly_h(b, a, w):
    z = complex(math.cos(w), -math.sin(w))  # z^-1
    num = sum(c * z ** k for k, c in enumerate(b))
    den = sum(c * z ** k for k, c in enumerate(a))
    return num / den


@pytest.mark.parametrize("b,a", [
    ([0.1, 0.2, 0.4, 0.2, 0.1], [1.0]),                    # FIR, b longer than a
    ([1.0, -0.5, 0.25, 0.3], [1.0]),                       # odd number of zeros, no poles
    ([0.2, 0.3, 0.2, 0.1, 0.05], [1.0, -0.9]),             # more zeros than poles
    ([1.0, 2.0, 1.0], [1.0, -0.6, 0.25]),                  # biquad
])
def test_from_tf_keeps_every_zero(b, a):
    """Regression: zeros without a pole pair used to be dropped (H = gain)."""
    c = BiquadCascade.from_tf(b, a)
    for k in range(9):
        w = PI * k / 8 * 0.999
        ref = _poly_h(b, a, w)
        got = c.evaluate_z(complex(math.cos(w), math.sin(w)))
        assert abs(got - ref) <= 1e-9 * max(1.0, abs(ref)), (b, a, w, got, ref)


@pytest.mark.parametrize("h", [[0.1, 0.2, 0.4, 0.2, 0.1], [1, 3, 3, 1], [0.5, -0.2, 0.7, 0.7, -0.2, 0.5]])
def test_linear_phase_fir_group_delay_is_half_length(h):
    f, gd, _ = group_delay(h, [1.0], num_points=64)
    L = len(h)
    for F, g in zip(f, gd):
        if math.isfinite(g):
            # 1e-6: [1,3,3,1] has a triple zero at z=-1, recovered by root finding
            # only to ~eps^(1/3); near F=0.5 that limits τ to ~1e-9..1e-6.
            assert g == pytest.approx((L - 1) / 2, abs=1e-6), (F, g)
    assert sum(math.isfinite(g) for g in gd) >= 60


@pytest.mark.parametrize("a", [0.5, -0.7, 0.9])
def test_first_order_allpass_group_delay_closed_form(a):
    """H = (z⁻¹ - a)/(1 - a z⁻¹): τ(ω) = (1-a²)/(1-2a cos ω+a²), derived by hand."""
    f, gd, _ = group_delay([-a, 1.0], [1.0, -a], num_points=101)
    for F, g in zip(f, gd):
        w = 2 * PI * F
        assert g == pytest.approx((1 - a * a) / (1 - 2 * a * math.cos(w) + a * a), rel=1e-9, abs=1e-9)


def test_unit_circle_zero_has_half_sample_delay_and_nan_at_the_zero():
    """1 + z⁻¹: τ = ½ everywhere except ω = π, where C = 0 → NaN (no spike)."""
    f, gd, _ = group_delay([1.0, 1.0], [1.0], num_points=51)
    assert all(g == pytest.approx(0.5, abs=1e-9) for g in gd[:-1])
    assert math.isnan(gd[-1])


def test_multiple_unit_circle_zero_gives_nan_not_spike():
    """Regression: (1+z⁻¹)³ factored numerically gave τ ≈ -4.6e5 at F=0.5."""
    f, gd, _ = group_delay([1, 3, 3, 1], [1.0], num_points=64)
    assert math.isnan(gd[-1])
    assert all(abs(g - 1.5) < 1e-6 for g in gd[:-1])


def test_service_group_delay_delegates():
    from academic_core.application.signals_service import SignalsService as S

    assert S.group_delay([1, 3, 3, 1], [1.0], num_points=16)[1][3] == pytest.approx(1.5)


# ---------------------------------------------------------------------------
# 2. export_xy_curves_svg: marks invert to the data through printed labels
# ---------------------------------------------------------------------------

def _curves(root, slot):
    return [el for el in find(root, "data-curve") if el.get("data-slot") == str(slot)]


def test_linear_axes_invert_every_vertex():
    xs = [0.0, 0.5, 1.25, 2.0, 3.7]
    ys = [-1.0, 0.3, 2.5, -0.4, 1.1]
    svg = export_xy_curves_svg(CurvePlotSpec("t", "x [s]", "y [V]", (curve_series("s", xs, ys),)))
    assert_contract(svg)
    root = ET.fromstring(svg)
    _, xv, _ = axis_map(root, "tick-x", "x")
    _, yv, _ = axis_map(root, "tick-y", "y")
    (poly,) = _curves(root, 0)
    pts = points(poly)
    assert len(pts) == len(xs)
    for (px, py), x, y in zip(pts, xs, ys):
        assert xv(px) == pytest.approx(x, abs=0.01 * 3.7)
        assert yv(py) == pytest.approx(y, abs=0.01 * 3.5)
    assert_visible(root, "xy-clip", xs=[p[0] for p in pts], ys=[p[1] for p in pts], what="curve")


def test_log_axis_inverts_in_decades():
    xs = list(range(1, 8))
    ys = [10.0 ** (-k / 2) for k in xs]
    svg = export_xy_curves_svg(CurvePlotSpec("t", "n", "MSE", (curve_series("s", xs, ys),), y_log=True))
    root = ET.fromstring(svg)
    labels = [el.text for el in find(root, "tick-y")]
    assert all(re.fullmatch(r"10\^-?\d+", t) for t in labels), labels
    _, yv, _ = axis_map(root, "tick-y", "y")  # value in decades
    for (px, py), y in zip(points(_curves(root, 0)[0]), ys):
        assert yv(py) == pytest.approx(math.log10(y), abs=0.02)


def test_ref_line_position_and_value():
    svg = export_xy_curves_svg(CurvePlotSpec("t", "x", "y", (curve_series("s", [0, 1, 2], [1.0, 2.0, 3.0]),),
                                             ref_lines=(RefLine("y", 2.5, "ref"), RefLine("x", 1.5, "v"))))
    root = ET.fromstring(svg)
    _, yv, _ = axis_map(root, "tick-y", "y")
    _, xv, _ = axis_map(root, "tick-x", "x")
    refs = {el.get("data-axis"): el for el in find(root, "ref-line")}
    assert yv(float(refs["y"].get("y1"))) == pytest.approx(2.5, abs=0.02)
    assert xv(float(refs["x"].get("x1"))) == pytest.approx(1.5, abs=0.02)


def test_non_finite_and_nonpositive_log_samples_split_and_are_announced():
    spec = CurvePlotSpec("t", "x", "y", (curve_series("s", [0, 1, 2, 3, 4, 5], [1.0, 2.0, float("nan"), 3.0, -1.0, 4.0]),),
                         y_log=True)
    lay = xy_curve_layout(spec, 560, 300)
    assert [len(r) for r in lay.runs[0]] == [2, 1, 1]
    assert any("no finitas" in n for n in lay.notes) and any("≤ 0" in n for n in lay.notes)
    root = ET.fromstring(export_xy_curves_svg(spec))
    assert len(_curves(root, 0)) == 1 and len(find(root, "data-point")) == 2
    assert find(root, "note")


def test_out_of_fixed_range_is_announced_and_clipped():
    spec = CurvePlotSpec("t", "x", "y", (curve_series("s", [0.0, 0.5, 1.0], [0.2, 1.4, 0.8]),),
                         x_range=(0.0, 1.0), y_range=(0.0, 1.0))
    lay = xy_curve_layout(spec, 560, 300)
    assert lay.y_hi == 1.0 and any("fuera del rango" in n for n in lay.notes)
    svg = export_xy_curves_svg(spec)
    assert 'clip-path="url(#xy-clip)"' in svg


@pytest.mark.parametrize("spec,reason", [
    (CurvePlotSpec("t", "x", "y"), "Sin datos"),
    (CurvePlotSpec("t", "x", "y", (curve_series("s", [0, 1], [float("nan"), float("inf")]),)), "Sin datos finitos"),
    (CurvePlotSpec("t", "x", "y", (curve_series("s", [1, 2], [-1.0, 0.0]),), y_log=True), "Sin datos finitos"),
])
def test_degenerate_specs_render_reason(spec, reason):
    svg = export_xy_curves_svg(spec)
    assert_contract(svg)
    assert reason in svg
    assert xy_curve_layout(spec, 560, 300).empty_reason == reason


def test_constant_series_gets_non_degenerate_axis():
    lay = xy_curve_layout(CurvePlotSpec("t", "x", "y", (curve_series("s", [0, 1, 2], [3.0, 3.0, 3.0]),)), 560, 300)
    assert lay.y_hi > lay.y_lo and lay.y_lo <= 3.0 <= lay.y_hi


def test_legend_lists_every_series_with_distinct_dash():
    spec = CurvePlotSpec("t", "x", "y", tuple(curve_series(f"s{k}", [0, 1], [k, k + 1.0]) for k in range(3)))
    root = ET.fromstring(export_xy_curves_svg(spec))
    items = find(root, "legend-item")
    assert [el.get("data-slot") for el in items] == ["0", "1", "2"]
    dashes = {_curves(root, k)[0].get("stroke-dasharray") for k in range(3)}
    assert len(dashes) == 3  # not distinguished by colour alone


def test_widget_and_svg_share_the_layout(qapp):
    spec = CurvePlotSpec("t", "x", "y", (curve_series("s", [0, 1, 2], [0.0, 1.0, 4.0]),))
    w = XYCurvePlotWidget()
    w.resize(560, 300)
    w.set_spec(spec)
    lw = w.layout_for_size()
    ls = xy_curve_layout(spec, 560, 300)
    assert (lw.x_lo, lw.x_hi, lw.y_lo, lw.y_hi, lw.plot) == (ls.x_lo, ls.x_hi, ls.y_lo, ls.y_hi, ls.plot)
    # widget pixel of (2, 4) equals the SVG pixel of the same sample
    root = ET.fromstring(export_xy_curves_svg(spec))
    px, py = points(_curves(root, 0)[0])[-1]
    assert lw.sx_fn(False)(2.0) == pytest.approx(px, abs=0.01)
    assert lw.sy_fn(False)(4.0) == pytest.approx(py, abs=0.01)


# ---------------------------------------------------------------------------
# 3. Engine-fed §19 curves against independent oracles
# ---------------------------------------------------------------------------

def _qfunc(x):
    return 0.5 * math.erfc(x / math.sqrt(2))


def _qinv(p):
    lo, hi = -40.0, 40.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if _qfunc(mid) > p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def test_roc_curve_matches_q_function_oracle():
    from academic_core.application.signals_service import SignalsService as S

    sigma = 1.0
    pfa = [1e-4, 1e-3, 0.01, 0.1, 0.3, 0.6, 0.9]
    spec = cs.roc_curve_spec(S.roc_binary([0.0] * 8, [1.0] * 8, sigma, pfa))
    d = math.sqrt(8) / sigma  # ‖s1 - s0‖/σ
    roc = spec.series[0]
    for x, y in zip(roc.xs, roc.ys):
        assert y == pytest.approx(_qfunc(_qinv(x) - d), abs=1e-6)
    root = ET.fromstring(export_xy_curves_svg(spec))
    _, xv, _ = axis_map(root, "tick-x", "x")
    _, yv, _ = axis_map(root, "tick-y", "y")
    for (px, py), x, y in zip(points(_curves(root, 0)[0]), roc.xs, roc.ys):
        assert (xv(px), yv(py)) == (pytest.approx(x, abs=0.01), pytest.approx(y, abs=0.01))
    assert spec.series[1].ys == (0.0, 1.0)


def test_welch_psd_peak_at_sine_frequency():
    from academic_core.application.signals_service import SignalsService as S
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    fm, f0 = 1000.0, 125.0
    vals = tuple(math.cos(2 * PI * f0 * n / fm) for n in range(1024))
    sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1 / fm, count=len(vals), unit="s"), values=vals, fm=fm)
    spec = cs.welch_psd_spec(S.estimate_psd_welch(sig, segment_length=128))
    s = spec.series[0]
    k = max(range(len(s.ys)), key=lambda i: s.ys[i])
    assert s.xs[k] == pytest.approx(f0, abs=fm / 128)
    assert spec.x_label == "f [Hz]" and spec.y_label == "PSD [dB/Hz]"


def test_nlms_learning_curve_floor_matches_misadjustment_oracle():
    """NLMS steady state ≈ σ_v² (1 + μ/(2-μ)) for white input (textbook result)."""
    import random
    from academic_core.application.signals_service import SignalsService as S

    rng = random.Random(3)
    h = [0.8, -0.4, 0.2, 0.1]
    sv = 0.05
    x = [rng.gauss(0, 1) for _ in range(6000)]
    d = [sum(h[k] * (x[n - k] if n - k >= 0 else 0.0) for k in range(4)) + rng.gauss(0, sv) for n in range(6000)]
    mu = 0.1
    res = S.adaptive_lms(x, d, 4, mu, algorithm="nlms")
    mse = S.learning_curve_mse(res.error, window=2000)
    expected = sv * sv * (1 + mu / (2 - mu))
    assert mse[-1] == pytest.approx(expected, rel=0.25)
    spec = cs.learning_curve_spec({"NLMS": mse}, reference=(sv * sv, "σ_v²"))
    assert spec.y_log and spec.ref_lines[0].value == sv * sv
    early = S.learning_curve_mse(res.error, window=50)[49]
    assert early > 10 * mse[-1]  # it does converge (curve falls)


def test_estimator_variance_tracks_crb():
    from academic_core.application.signals_service import SignalsService as S

    template = [1.0] * 8
    for sigma in (0.3, 1.0, 3.0):
        crb = S.crlb_amplitude(template, sigma)
        assert crb == pytest.approx(sigma * sigma / 8)  # σ²/‖s‖², by hand
        rep = S.amplitude_estimation_mc(template, 1.0, sigma, 2000, seed=11)
        assert rep.variance == pytest.approx(crb, rel=0.15)  # efficient estimator; MC tolerance ~ 3·√(2/2000)


def test_iq_and_ber_specs_are_exact_reshapes():
    xs = [complex(0.5, -1.0), complex(-0.25, 0.75), 1j]
    spec = cs.iq_time_spec(xs)
    assert spec.series[0].ys == (0.5, -0.25, 0.0) and spec.series[1].ys == (-1.0, 0.75, 1.0)
    ber = cs.ber_vs_snr_spec([0, 5, 10], [0.1, 1e-3, 0.0], "x")
    lay = xy_curve_layout(ber, 560, 300)
    assert any("≤ 0" in n for n in lay.notes)  # BER = 0 cannot sit on a log axis: announced
    assert cs.snr_grid(-10, 20, 5) == [-10, -5, 0, 5, 10, 15, 20]


def test_group_delay_spec_from_engine():
    f, gd, _ = group_delay([1, 3, 3, 1], [1.0], num_points=32)
    spec = cs.group_delay_spec({"FIR": (f, gd)})
    assert spec.x_range == (0.0, 0.5) and spec.y_label == "τ_g [muestras]"
    root = ET.fromstring(export_xy_curves_svg(spec))
    _, yv, _ = axis_map(root, "tick-y", "y")
    assert all(yv(py) == pytest.approx(1.5, abs=0.02) for _, py in points(_curves(root, 0)[0]))


# ---------------------------------------------------------------------------
# 4. UI SVG export (every plot widget of the panel)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def panel(qapp):
    from academic_core.ui.signals_lab import SignalsLabPanel

    p = SignalsLabPanel()
    p.resize(1400, 900)
    return p


def test_every_plot_widget_type_in_panel_has_export_action(panel):
    from academic_core.ui.plot_svg_export import EXPORT_ACTION_TEXT, plot_widget_types

    types = plot_widget_types()
    assert len(types) == 23
    ws = panel.svg_export_widgets
    assert {type(w) for w in ws} == set(types), "cada tipo de gráfica del panel debe exportar"
    from PySide6.QtWidgets import QWidget

    all_plots = [w for w in panel.findChildren(QWidget) if isinstance(w, types)]
    assert len(all_plots) == len(ws)
    for w in ws:
        assert [a.text() for a in w.actions()].count(EXPORT_ACTION_TEXT) == 1


def test_plot_widgets_have_unique_accessible_names_and_descriptions(panel):
    """Assistive-technology text (names/descriptions) present on every plot.
    A screen reader itself was not run; only the exposed strings are checked."""
    ws = panel.svg_export_widgets
    names = [w.accessibleName() for w in ws]
    assert all(names) and len(set(names)) == len(names)
    assert all(w.accessibleDescription() for w in ws)
    roc = panel.plot_stochastic_roc.accessibleDescription()
    assert "P_FA" in roc and "serie «ROC (teórica)»" in roc
    # seeds/parameters of the Monte Carlo curves are exposed (reproducibility), even if the badge is elided
    for w, needle in ((panel.plot_stochastic_crb, "semilla 7"), (panel.plot_ofdm_ber, "semilla 5"),
                      (panel.plot_wiener_learning, "semilla 8")):
        assert needle in w.accessibleDescription() and needle in w.toolTip()


def test_install_is_idempotent(panel):
    from academic_core.ui.plot_svg_export import EXPORT_ACTION_TEXT, install_svg_export

    install_svg_export(panel)
    assert all([a.text() for a in w.actions()].count(EXPORT_ACTION_TEXT) == 1 for w in panel.svg_export_widgets)


def test_exported_widget_svg_is_valid_and_draws(panel, qapp):
    from PySide6.QtCore import QByteArray, QSize
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from academic_core.ui.plot_svg_export import widget_to_svg

    seen = set()
    for w in panel.svg_export_widgets:
        if type(w) in seen:
            continue
        seen.add(type(w))
        svg = widget_to_svg(w, QSize(560, 300))
        vb = ET.fromstring(svg.encode("utf-8")).get("viewBox").split()
        ww, hh = int(float(vb[2])), int(float(vb[3]))
        # regression: inside a layout the widget is re-sized at render time; the
        # document must declare the size actually painted (was 560×300 vs 354×279)
        assert (ww, hh) == (w.width(), w.height()), type(w).__name__
        r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        assert r.isValid(), type(w).__name__
        img = QImage(ww, hh, QImage.Format.Format_ARGB32)
        img.fill(QColor(255, 0, 255))
        p = QPainter(img)
        r.render(p)
        p.end()
        px = [img.pixel(x, y) for x in range(0, ww, 7) for y in range(0, hh, 7)]
        assert len(set(px)) > 4, f"{type(w).__name__}: SVG exportado sin contenido"
        magenta = QColor(255, 0, 255).rgba()
        assert sum(1 for c in px if c == magenta) / len(px) < 0.05, f"{type(w).__name__}: área sin pintar"
        assert "<path" in svg or "<polyline" in svg, type(w).__name__  # vectors, not just a bitmap
    assert len(seen) == 23


def test_save_widget_svg_writes_file(panel, tmp_path):
    from academic_core.ui.plot_svg_export import save_widget_svg

    out = tmp_path / "g.svg"
    save_widget_svg(panel.plot_group_delay, str(out))
    assert ET.parse(out).getroot().tag.endswith("svg")


# ---------------------------------------------------------------------------
# 5. Contrast (WCAG 2.x) of plot tokens in the 8 accessibility variants
# ---------------------------------------------------------------------------

def _lum(hexc):
    h = hexc.lstrip("#")[:6]
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


VARIANTS = [(m, c, v) for m in ("light", "dark") for c in ("normal", "high") for v in ("normal", "daltonismo")]
TEXT_TOKENS = ["ink", "secondary", "accent_text", "error_ink", "warning_ink", "success_ink"]


@pytest.mark.parametrize("variant", VARIANTS, ids=lambda t: "-".join(t))
def test_plot_text_and_series_tokens_meet_wcag(variant):
    from academic_core.ui.theme import tokens_de

    tk = tokens_de(*variant)
    text_min = 7.0 if variant[1] == "high" else 4.5
    for bg in ("card", "field"):
        for t in TEXT_TOKENS:
            r = _ratio(getattr(tk, t), getattr(tk, bg))
            assert r >= text_min, f"{variant}: {t} sobre {bg} = {r:.2f} < {text_min}"
        assert len(tk.series) == 6
        for k in range(6):
            r = _ratio(tk.series[k], getattr(tk, bg))
            assert r >= 3.0, f"{variant}: series{k} sobre {bg} = {r:.2f} < 3 (WCAG 1.4.11)"


PLOT_MODULES = sorted(pathlib.Path(__file__).resolve().parents[1].joinpath("src/academic_core/ui").glob("*plots*.py"))


def test_no_hard_coded_colours_in_plot_modules():
    """Plot code paints with theme tokens only (hex/QColor literals would ignore the variant)."""
    assert len(PLOT_MODULES) >= 22
    bad = []
    pat = re.compile(r"""(QColor\(\s*["']#|QColor\(\s*\d|Qt\.GlobalColor\.(?!transparent)|["']#[0-9a-fA-F]{3,8}["'])""")
    for p in PLOT_MODULES:
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if pat.search(line):
                bad.append(f"{p.name}:{i}: {line.strip()}")
    assert not bad, "\n".join(bad)


# ---------------------------------------------------------------------------
# 6. Size sweep: widgets and exporters at small / default / large sizes
# ---------------------------------------------------------------------------

SIZES = [(320, 200), (560, 300), (1200, 700)]


@pytest.fixture()
def theme_settings(monkeypatch):
    from PySide6.QtCore import QSettings
    from academic_core.ui import theme as T

    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    st = QSettings(T.ORG, T.APP)
    yield st
    st.clear()
    st.sync()


@pytest.mark.parametrize("size", SIZES, ids=lambda s: f"{s[0]}x{s[1]}")
@pytest.mark.parametrize("name", __import__("test_signals_widget_render_audit").CASE_NAMES)
def test_widget_paints_at_every_size(qapp, theme_settings, name, size):
    from PySide6.QtGui import QColor
    from test_signals_widget_render_audit import _cases, render

    factory, variants = _cases()[name]
    img, errors, tk = render(qapp, factory, variants["normal"], "light", theme_settings, size=size)
    assert not errors, f"{name}@{size}: excepción en paintEvent"
    # widgets may impose a minimum size (e.g. 240 px high): never smaller than that
    assert img.width() >= size[0] and img.height() >= size[1]
    assert img.width() == size[0] or img.height() == size[1] or size[0] < 400
    probe = QColor(img.pixel(img.width() // 2, 3)).getRgb()[:3]
    assert probe == QColor(tk.card).getRgb()[:3]
    cols = {img.pixel(x, y) for x in range(0, size[0], 5) for y in range(0, size[1], 5)}
    assert len(cols) > 4, f"{name}@{size}: vacío"


@pytest.mark.parametrize("size", SIZES, ids=lambda s: f"{s[0]}x{s[1]}")
def test_xy_exporter_scales_with_size(size):
    spec = CurvePlotSpec("t", "x", "y", (curve_series("s", [0, 1, 2, 3], [0.0, 1.0, 4.0, 9.0]),))
    svg = export_xy_curves_svg(spec, *size)
    assert_contract(svg)
    root = ET.fromstring(svg)
    assert (root.get("width"), root.get("height")) == (str(size[0]), str(size[1]))
    _, xv, _ = axis_map(root, "tick-x", "x")
    _, yv, _ = axis_map(root, "tick-y", "y")
    for (px, py), x, y in zip(points(_curves(root, 0)[0]), [0, 1, 2, 3], [0, 1, 4, 9]):
        assert (xv(px), yv(py)) == (pytest.approx(x, abs=0.05), pytest.approx(y, abs=0.1))
    assert_visible(root, "xy-clip", xs=[p[0] for p in points(_curves(root, 0)[0])], what="curve")


@pytest.mark.parametrize("size", SIZES, ids=lambda s: f"{s[0]}x{s[1]}")
@pytest.mark.parametrize("name", sorted(CONSUMER_CASES))
def test_exporter_output_renders_at_every_size(qapp, name, size):
    """Each exporter's document, drawn by QSvgRenderer into a target of each size."""
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    r = QSvgRenderer(QByteArray(CONSUMER_CASES[name]().encode("utf-8")))
    assert r.isValid()
    img = QImage(size[0], size[1], QImage.Format.Format_ARGB32)
    img.fill(QColor(255, 0, 255))
    p = QPainter(img)
    r.render(p)
    p.end()
    cols = {img.pixel(x, y) for x in range(0, size[0], 4) for y in range(0, size[1], 4)}
    assert len(cols) > 3, f"{name}@{size}"


def test_numerically_constant_series_does_not_get_a_micro_axis():
    """Regression: τ_g = 1.5 ± 1e-7 produced an axis whose labels all printed «1.5»."""
    spec = CurvePlotSpec("t", "x", "y", (curve_series("s", [0, 1, 2], [1.5 - 1e-7, 1.5, 1.5 + 1e-7]),))
    lay = xy_curve_layout(spec, 560, 300)
    assert lay.y_hi - lay.y_lo >= 1.0
    assert len(set(lay.y_labels)) == len(lay.y_labels) >= 2


def test_ref_label_is_drawn_over_the_data_on_an_opaque_box():
    """Regression: «MMSE Wiener = …» was printed under the learning curves (illegible)."""
    svg = export_xy_curves_svg(CurvePlotSpec("t", "n", "MSE", (curve_series("s", [0, 1, 2], [1.0, 0.2, 0.2]),),
                                             y_log=True, ref_lines=(RefLine("y", 0.2, "MMSE = 0.2"),)))
    order = [m.group(1) for m in re.finditer(r'class="(data-curve|ref-label)"', svg)]
    assert order == ["data-curve", "ref-label"]
    root = ET.fromstring(svg)
    (g,) = find(root, "ref-label")
    rect = [c for c in g if c.tag.endswith("rect")][0]
    from academic_core.ui.theme import live as _C
    assert rect.get("fill") == _C.card and "MMSE = 0.2" in "".join(g.itertext())


@pytest.mark.parametrize("y_log", [False, True])
def test_axes_point_up_and_right(y_log):
    """Label inversion is self-consistent even for a flipped axis: check the
    orientation itself (larger y is higher on screen, larger x further right)."""
    spec = CurvePlotSpec("t", "x", "y", (curve_series("s", [1.0, 10.0], [1.0, 100.0]),), y_log=y_log)
    lay = xy_curve_layout(spec, 560, 300)
    x0, y0, pw, ph = lay.plot
    sx, sy = lay.sx_fn(False), lay.sy_fn(y_log)
    assert sy(lay.y_hi) == pytest.approx(y0) and sy(lay.y_lo) == pytest.approx(y0 + ph)
    assert sx(lay.x_lo) == pytest.approx(x0) and sx(lay.x_hi) == pytest.approx(x0 + pw)
    root = ET.fromstring(export_xy_curves_svg(spec))
    (a, b) = points(_curves(root, 0)[0])
    assert b[0] > a[0] and b[1] < a[1]


# ---------------------------------------------------------------------------
# 7. §19.2 «superficies de error» and «histogramas» (engine + renderer)
# ---------------------------------------------------------------------------

def test_error_surface_contours_satisfy_cost_identity():
    """Contours come from the eigen-decomposition; J is evaluated independently
    by the quadratic form: every contour point must give J(w) = level."""
    from academic_core.domain.signals.error_surface import error_surface_contours, wiener_cost

    R = [[1.1, 0.5], [0.5, 1.1]]
    p = [0.5272, -0.4458]
    rdd = 0.9486
    # hand-derived: w_o = R⁻¹p, J_min = r_dd - pᵀw_o
    det = 1.1 * 1.1 - 0.25
    wo = ((1.1 * p[0] - 0.5 * p[1]) / det, (-0.5 * p[0] + 1.1 * p[1]) / det)
    jmin = rdd - (p[0] * wo[0] + p[1] * wo[1])
    surf = error_surface_contours(R, p, rdd, [jmin * 0.5, jmin, 0.3, 0.6, 1.2], num_points=64)
    assert surf.w_opt == (pytest.approx(wo[0], abs=1e-12), pytest.approx(wo[1], abs=1e-12))
    assert surf.j_min == pytest.approx(jmin, abs=1e-12)
    assert [c.level for c in surf.contours] == [0.3, 0.6, 1.2]  # levels ≤ J_min omitted, not clamped
    assert sorted(surf.eigenvalues) == [pytest.approx(0.6), pytest.approx(1.6)]
    for c in surf.contours:
        assert c.points[0] == c.points[-1]
        for w in c.points:
            assert wiener_cost(w, R, p, rdd) == pytest.approx(c.level, rel=1e-10)


@pytest.mark.parametrize("R,msg", [([[1.0, 0.2], [0.3, 1.0]], "simétrica"), ([[1.0, 2.0], [2.0, 1.0]], "definida positiva")])
def test_error_surface_rejects_invalid_R(R, msg):
    from academic_core.domain.signals.error_surface import error_surface_contours
    from academic_core.domain.signals.errors import SignalsError

    with pytest.raises(SignalsError, match=msg):
        error_surface_contours(R, [0.1, 0.2], 1.0, [2.0])


def test_sample_statistics_minimum_is_the_empirical_wiener_filter():
    """Identity: the surface built from the data has its minimum at
    design_wiener_filter's coefficients and J(w_o) equals its empirical MMSE."""
    import random
    from academic_core.application.signals_service import SignalsService as S
    from academic_core.domain.signals.error_surface import wiener_cost

    rng = random.Random(4)
    s = S.generate_ar1(0.7, 1.0, 3000, seed=8)
    x = [v + rng.gauss(0, 0.5) for v in s]
    R, p, rdd = S.sample_mse_statistics(x, s, 2)
    surf = S.error_surface(R, p, rdd, [])
    wien = S.design_wiener(x, s, 2)
    assert surf.w_opt == (pytest.approx(wien.coeffs[0], abs=1e-9), pytest.approx(wien.coeffs[1], abs=1e-9))
    assert wiener_cost(list(surf.w_opt), R, p, rdd) == pytest.approx(wien.mmse_empirical, rel=1e-9)
    traj = S.adaptive_lms_trajectory(x, s, 2, 0.01, algorithm="lms", snapshot_every=16)
    end = traj.weight_snapshots[-1]
    assert math.hypot(end[0] - surf.w_opt[0], end[1] - surf.w_opt[1]) < 0.15  # LMS converges near w_o


def test_error_surface_plot_has_equal_axes_and_inverts():
    from academic_core.domain.signals.error_surface import error_surface_contours

    surf = error_surface_contours([[2.0, 0.9], [0.9, 1.0]], [1.0, 0.3], 2.0, [1.0, 2.0])
    spec = cs.error_surface_spec(surf, [[0.0, 0.0], [0.3, 0.1], [0.5, 0.0]])
    root = ET.fromstring(export_xy_curves_svg(spec))
    _, xv, kx = axis_map(root, "tick-x", "x")
    _, yv, ky = axis_map(root, "tick-y", "y")
    assert kx == pytest.approx(ky, rel=0.01), "ejes de igual escala: la elipse no se deforma"
    pts = points(_curves(root, 0)[0])
    for (px, py), w in zip(pts, surf.contours[0].points):
        assert (xv(px), yv(py)) == (pytest.approx(w[0], abs=0.02), pytest.approx(w[1], abs=0.02))
    centre = [el for el in find(root, "data-point")]
    assert len(centre) == 1  # w_o marker (markers-only series)


def test_histogram_density_counts_and_normalisation():
    from academic_core.domain.signals.empirical_distribution import gaussian_pdf, histogram_density

    h = histogram_density([0.0, 0.1, 0.5, 0.99, 1.0, 1.5, -0.1, float("nan")], 4, 0.0, 1.0)
    assert h.counts == [2, 0, 1, 2]  # 1.0 falls in the last (closed) bin
    assert (h.n_in, h.n_out_of_range, h.n_nonfinite) == (5, 2, 1)
    assert sum(d * 0.25 for d in h.density) == pytest.approx(1.0)
    assert gaussian_pdf(0.0, 0.0, 1.0) == pytest.approx(1 / math.sqrt(2 * math.pi))
    assert gaussian_pdf(1.0, 1.0, 4.0) == pytest.approx(1 / math.sqrt(8 * math.pi))


def test_histogram_plot_staircase_inverts_and_announces_rejects():
    from academic_core.domain.signals.empirical_distribution import histogram_density

    h = histogram_density([0.1, 0.2, 0.3, 0.6, 0.7, 2.0], 2, 0.0, 1.0)
    spec = cs.histogram_spec(h, ([0.0, 0.5, 1.0], [1.0, 1.0, 1.0], "U(0,1)"))
    assert "1 fuera de rango" in spec.status
    root = ET.fromstring(export_xy_curves_svg(spec))
    _, xv, _ = axis_map(root, "tick-x", "x")
    _, yv, _ = axis_map(root, "tick-y", "y")
    got = [(round(xv(px), 2), round(yv(py), 2)) for px, py in points(_curves(root, 0)[0])]
    # 3 of 5 in [0, .5) → 1.2; 2 of 5 in [.5, 1] → 0.8
    assert got == [(0.0, 0.0), (0.0, 1.2), (0.5, 1.2), (0.5, 0.8), (1.0, 0.8), (1.0, 0.0)]


def test_panel_wires_histogram_surface_and_operating_point(panel):
    roc = panel.plot_stochastic_roc.spec
    assert any(not s.line and len(s.xs) == 1 for s in roc.series), "punto de operación en la ROC"
    hist = panel.plot_stochastic_hist.spec
    assert hist.series[0].name.startswith("Histograma") and "semilla 12345" in hist.status
    surf = panel.plot_wiener_surface.spec
    assert surf.equal_aspect and any(s.name == "Trayectoria LMS" for s in surf.series)


def test_ui_svg_physical_size_is_one_css_px_per_widget_px(qapp):
    """Regression (found with the Cairo consumer): QSvgGenerator wrote
    width/height in mm at 72 dpi, so SVG/CSS consumers (96 px/in) showed the
    exported plot 4/3 too large. Then (found with librsvg and the PDF
    consumers): six-digit mm (148.167mm = 560.0012 px) rounded up to 561 px,
    so the root size is now written in exact px."""
    from PySide6.QtCore import QSize
    from academic_core.ui.plot_svg_export import widget_to_svg
    from academic_core.ui.xy_curve_plots import XYCurvePlotWidget

    w = XYCurvePlotWidget("t")
    root = ET.fromstring(widget_to_svg(w, QSize(560, 300)).encode("utf-8"))
    vb = [float(v) for v in root.get("viewBox").split()]
    for attr, n in (("width", vb[2]), ("height", vb[3])):
        v = root.get(attr)
        assert v == str(int(n)), (attr, v, n)
    assert (int(vb[2]), int(vb[3])) == (w.width(), w.height())
