"""SIG-GAP-03 (2026-12-20, fourth pass): every value that leaves a Signals
widget module (sink kind D of ``signals_ui_audit.WidgetModule.sinks``) is
reviewed at the place where it leaves.

``signals_ui_audit.widget_d_endpoints`` lists, for each outermost arithmetic
expression whose value is handed on, the endpoints where it leaves its
module: a call to code outside the module, a return to a caller outside it,
an attribute or object field stored for other code, or a function handed to
another helper by name. ``HANDOFF_REVIEW`` gives, for each endpoint (module,
kind, target), what the value is, and an existing test that exercises that
endpoint. The match is exact: a new endpoint fails until it is reviewed, and
a stale entry fails too.

The review is one entry per endpoint (38), not one per expression (125).
Every expression is listed in ``widget_d_endpoints`` and reaches only
reviewed endpoints. The evidence named for each endpoint is a test that
drives that hand-off and checks the result: an oracle, a round trip or a
closed form. Three endpoints had no such test (the real pole-zero mouse
drag, the double-click insertion and the ROC operating point); they get one
here. One value was stored and never read (``SpectrogramWidget._color_scale_db``)
and was removed.

What this does not establish: the review checks that each hand-off point
exists, has a stated meaning and has a test; the named test covers the
inputs it uses, not every input.
"""
from __future__ import annotations

import ast
import math
from collections import Counter
from pathlib import Path

import pytest

import signals_ui_audit as A

ROOT = Path(__file__).resolve().parents[1]

PZ = "test_signals_widget_handoff_values.py::test_pole_zero_drag_round_trip_moves_the_root_under_the_pointer"
PZ2 = "test_signals_widget_handoff_values.py::test_pole_zero_double_click_inserts_a_conjugate_pair"

#: (module, kind, target) -> (what the value is, evidence "file::test")
HANDOFF_REVIEW = {
    ("icons", "call", "svg.replace('currentColor', color).replace"): (
        "stroke width scaled to the pixmap size, substituted into the icon SVG (style)",
        "test_icons_present.py::test_make_icon_is_not_null_and_paints_the_token"),
    ("plot_animation", "call", "self.frame_changed.emit"): (
        "last frame index (n_frames - 1) emitted when the animator jumps to the end",
        "test_signals_convolution_animation.py::test_animator_play_pause_step"),
    ("plot_data_tables", "call", "QLabel"): (
        "list concatenation of the table description and its notes, shown under the value table",
        "test_signals_plot_data_tables.py::test_shape_specific_tables"),
    ("plot_data_tables", "call", "SignalsService.sampled_spectrum_replicas"): (
        "span of the sampling table (1.8·fs, 2.5·f_max), handed to the engine that enumerates the replicas",
        "test_signals_widget_engine_moves.py::test_sampling_widget_table_uses_engine_replicas"),
    ("plot_data_tables", "return", "_audio_osc"): (
        "time of sample k (k / fs) in the oscilloscope value table",
        "test_signals_plot_data_tables.py::test_table_matches_plotted_inputs"),
    ("plot_data_tables", "return", "_ber"): (
        "row tuple assembly (series name + values) of the BER table",
        "test_signals_plot_data_tables.py::test_table_matches_plotted_inputs"),
    ("plot_data_tables", "return", "_eye"): (
        "row tuple assembly (trace index + values) of the eye table",
        "test_signals_plot_data_tables.py::test_table_matches_plotted_inputs"),
    ("plot_data_tables", "return", "_stem"): (
        "row tuple assembly (series name + values) of the stem table",
        "test_signals_plot_data_tables.py::test_table_matches_plotted_inputs"),
    ("plot_data_tables", "return", "_xy"): (
        "row tuple assembly (series name + values) of the XY table",
        "test_signals_plot_data_tables.py::test_table_matches_plotted_inputs"),
    ("plot_interaction", "call", "CursorRow"): (
        "linear interpolation of the series at the cursor x, shown in the cursor read-out",
        "test_signals_plot_interaction.py::test_interpolation_is_exact_for_linear_data_and_conservative_elsewhere"),
    ("plot_interaction", "return", "dx"): (
        "cursor difference x_b - x_a for the read-out",
        "test_signals_plot_interaction.py::test_readout_deltas"),
    ("plot_interaction", "return", "dy"): (
        "cursor difference y_b - y_a for the read-out",
        "test_signals_plot_interaction.py::test_readout_deltas"),
    ("plot_interaction", "return", "pan_range"): (
        "view range shifted by a fraction of its span (linear or in decades)",
        "test_signals_plot_interaction.py::test_pan_shifts_by_fraction_of_span"),
    ("plot_interaction", "return", "zoom_range"): (
        "view range divided by the zoom factor around a centre (linear or in decades)",
        "test_signals_plot_interaction.py::test_zoom_keeps_centre_and_divides_span"),
    ("plot_magnifier", "call", "_display"): (
        "difference of the two cursor rows, formatted for the magnifier read-out",
        "test_signals_plot_magnifier.py::test_cursor_text_reads_rows_and_differences"),
    ("plot_magnifier", "store", "st.cursors"): (
        "cursor row index clamped to the last table row",
        "test_signals_plot_magnifier.py::test_keyboard_cursors_walk_the_value_table"),
    ("plot_magnifier", "store", "st.origin"): (
        "magnified-view origin (pixels) after zoom/pan, clamped inside the widget",
        "test_signals_plot_magnifier.py::test_view_stays_inside_and_zoom_is_bounded"),
    ("plot_magnifier", "store", "st.zoom"): (
        "magnification factor after a zoom step, bounded",
        "test_signals_plot_magnifier.py::test_zoom_about_keeps_the_point_under_the_pointer"),
    ("pole_zero_plots", "attr", "poles"): (
        "pole moved/added by the mouse: inverse of the paint mapping (pixels -> plane)", PZ),
    ("pole_zero_plots", "attr", "roc_radius"): (
        "ROC radius = max |pole| after a mouse edit", PZ),
    ("pole_zero_plots", "attr", "zeros"): (
        "zero added by shift + double click: inverse of the paint mapping", PZ2),
    ("pole_zero_plots", "call", "SignalsService.poles_are_stable"): (
        "edited poles handed to the engine's stability verdict at the next paint", PZ),
    ("pole_zero_plots", "call", "SignalsService.root_multiplicities"): (
        "edited roots handed to the engine's multiplicity grouping at the next paint", PZ),
    ("pole_zero_plots", "call", "self.pole_zero_changed.emit"): (
        "edited pole/zero lists emitted to the tab (which re-runs the engine)", PZ),
    ("sampling_spectrum_plots", "call", "SignalsService.sampled_spectrum_replicas"): (
        "drawn span (1.8·fs, 2.5·f_max) handed to the engine that enumerates the replicas",
        "test_signals_widget_engine_moves.py::test_replicas_match_brute_force_enumeration"),
    ("signals_curve_specs", "call", "CurvePlotSpec"): (
        "axis ranges with padding and concatenated status/series of the §19 curve specs",
        "test_signals_curve_renderers.py::test_linear_axes_invert_every_vertex"),
    ("signals_curve_specs", "call", "curve_series"): (
        "histogram staircase closure and detection-density sample grid, as curve vertices",
        "test_signals_detection_densities.py::test_spec_tails_start_at_the_threshold_and_are_shaded"),
    ("signals_curve_specs", "call", "pdf"): (
        "variance σ² handed to the engine's Gaussian pdf",
        "test_signals_detection_densities.py::test_laws_and_areas_match_integration"),
    ("signals_curve_specs", "call", "replace"): (
        "ROC series plus the operating point (P_FA, P_D)",
        "test_signals_widget_handoff_values.py::test_roc_operating_point_is_the_given_point_on_the_engine_roc"),
    ("signals_curve_specs", "return", "snr_grid"): (
        "SNR grid lo + i·step",
        "test_signals_curve_renderers.py::test_iq_and_ber_specs_are_exact_reshapes"),
    ("signals_plot_common", "return", "_rgb_viridis"): (
        "viridis interpolation in linear light (sRGB transfer functions)",
        "test_signals_spectrogram_colormaps.py::test_viridis_equals_matplotlib_exactly"),
    ("signals_plot_common", "return", "nice_ticks"): (
        "tick step and tick values (1-2-2.5-5 rule)",
        "test_signals_widget_handoff_values.py::test_nice_ticks_are_round_ordered_and_cover_the_range"),
    ("spectrogram_plots", "call", "cmap"): (
        "dB value normalised to the 80 dB display range, handed to the colour map",
        "test_signals_spectrogram_colormaps.py::test_svg_cells_and_colourbar_use_selected_map"),
    ("spectrogram_plots", "call", "zoom_range"): (
        "inverse zoom factor for the zoom-out key",
        "test_signals_plot_interaction.py::test_spectrogram_keyboard_zoom"),
    ("theme", "call", "img.save"): (
        "file path of the cached glyph PNG (Path / operator, not a number)",
        "test_ux_polish.py::test_theme_draws_its_own_arrows_and_tick_and_fixes_contrast"),
    ("xy_curve_plots", "call", "CurveLayout"): (
        "axis limits, decade ticks and margins of the XY layout shared by widget and SVG",
        "test_signals_curve_renderers.py::test_widget_and_svg_share_the_layout"),
    ("xy_curve_plots", "call", "getattr"): (
        "series colour slot k mod 6 (style)",
        "test_signals_curve_renderers.py::test_legend_lists_every_series_with_distinct_dash"),
    ("xy_curve_plots", "call", "self.zoom_y if ctrl else self.zoom_x"): (
        "inverse zoom factor for the zoom-out key",
        "test_signals_plot_interaction.py::test_keyboard_zoom_pan_reset"),
}


@pytest.fixture(scope="module")
def endpoints():
    return A.widget_d_endpoints()


def test_every_handoff_endpoint_is_reviewed(endpoints):
    found = {(m,) + e for m, _f, _s, eps in endpoints for e in eps}
    assert all(eps for *_x, eps in endpoints), "a D expression with no endpoint"
    assert found == set(HANDOFF_REVIEW), (sorted(found - set(HANDOFF_REVIEW)), sorted(set(HANDOFF_REVIEW) - found))


def test_handoff_counts_are_pinned(endpoints):
    assert len(endpoints) == 125 and len(HANDOFF_REVIEW) == 38
    kinds = Counter(k for _m, k, _t in HANDOFF_REVIEW)
    assert kinds == {"call": 20, "return": 12, "store": 3, "attr": 3}


def _tests_in(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def test_every_review_names_an_existing_test():
    missing = []
    for key, (what, ev) in HANDOFF_REVIEW.items():
        assert what.strip(), key
        file, _, name = ev.partition("::")
        path = ROOT / "tests" / file
        if not (path.exists() and name.startswith("test_") and name in _tests_in(path)):
            missing.append((key, ev))
    assert missing == []


@pytest.mark.parametrize("body,expected", [
    ("self.a[i] = x * 2\n    q = QPainter(self)", set()),  # storing in self.a[i] does not taint `self`
    ("buf = []\n    buf[i] = x * 2\n    emit(buf)", {("call", "emit")}),  # x[i] = v follows the container x
    ("def m(v):\n        return v * 2\n    svg_polylines(runs, m, m, '')", set()),  # mapper -> geometry
    ("out.cache = x * 2", {("store", "out.cache")}),
    ("self.total = x * 2", {("attr", "total")}),
    ("return x * 2", {("return", "f")}),
    ("emit(x * 2)", {("call", "emit")}),
])
def test_endpoint_rules_on_known_examples(tmp_path, monkeypatch, body, expected):
    (tmp_path / "zz_fake_plots.py").write_text(
        "def f(self, x, i, runs, out, emit):\n    " + body + "\n", encoding="utf-8")
    monkeypatch.setattr(A, "UI", tmp_path)
    rows = A.widget_d_endpoints(["zz_fake_plots"])  # nested helpers included
    assert set().union(*(r[3] for r in rows)) == expected, rows


# --- evidence added for endpoints that had none ------------------------------

@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _painted_pz(qapp, poles, zeros):
    from academic_core.ui.pole_zero_plots import PoleZeroPlotWidget
    w = PoleZeroPlotWidget()
    w.resize(360, 360)
    w.set_data(poles=list(poles), zeros=list(zeros), is_z_plane=True)
    w.interactive = True
    w.grab()  # paint: fixes the mapping the mouse handlers invert
    return w


def _to_px(w, z):
    return w._last_cx + z.real * w._last_scale, w._last_cy - z.imag * w._last_scale


@pytest.mark.parametrize("target", [complex(0.3, 0.6), complex(-0.55, 0.2), complex(0.7, 0.0)])
def test_pole_zero_drag_round_trip_moves_the_root_under_the_pointer(qapp, target):
    """A real press/move/release on a pole: the stored pole is the plane point
    under the pointer (to the widget's 1e-4 rounding and 1/scale pixel
    quantisation), its conjugate follows, the ROC radius is max |p|, the signal
    carries the new lists, and the next paint puts the pole at the pointer."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    w = _painted_pz(qapp, [complex(0.5, 0.5), complex(0.5, -0.5)], [complex(-1.0, 0.0)])
    got = []
    w.pole_zero_changed.connect(lambda p, z: got.append((list(p), list(z))))
    x0, y0 = _to_px(w, w.poles[0])
    x1, y1 = _to_px(w, target)
    QTest.mousePress(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x0), round(y0)))
    QTest.mouseMove(w, QPoint(round(x1), round(y1)))
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x1), round(y1)))
    tol = 0.75 / w._last_scale + 1e-4
    p0 = w.poles[0]
    assert abs(p0.real - target.real) <= tol and abs(p0.imag - target.imag) <= tol, (p0, target)
    if target.imag:
        assert w.poles[1] == p0.conjugate()
    else:
        assert p0.imag == 0.0  # snapped to the real axis (|im| < 0.04)
    assert w.roc_radius == max(abs(p) for p in w.poles)
    assert got and got[-1] == (w.poles, w.zeros)
    w.grab()
    px, py = _to_px(w, p0)
    assert abs(px - x1) <= 1.0 and abs(py - y1) <= 1.0


def test_pole_zero_double_click_inserts_a_conjugate_pair(qapp):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    w = _painted_pz(qapp, [complex(0.2, 0.0)], [])
    z = complex(-0.4, 0.45)
    x, y = _to_px(w, z)
    QTest.mouseDClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(round(x), round(y)))
    tol = 0.75 / w._last_scale + 1e-4
    assert len(w.zeros) == 2 and w.zeros[1] == w.zeros[0].conjugate()
    assert abs(w.zeros[0] - z) <= 2 * tol
    QTest.mouseDClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x), round(y)))
    assert len(w.poles) == 3 and w.roc_radius == max(abs(p) for p in w.poles)


def test_roc_operating_point_is_the_given_point_on_the_engine_roc():
    from academic_core.ui import signals_curve_specs as cs

    base = cs.curve_series("ROC", [0.0, 0.5, 1.0], [0.0, 0.8, 1.0])
    spec = cs.CurvePlotSpec(title="ROC", x_label="P_FA", y_label="P_D", series=(base,))
    out = cs.roc_operating_point(spec, 0.125, 0.75)
    assert out.series[:-1] == spec.series
    pt = out.series[-1]
    assert (pt.xs, pt.ys) == ((0.125,), (0.75,)) and not pt.line
    assert spec.series == (base,)  # the input spec is not modified


@pytest.mark.parametrize("lo,hi,target", [(0.0, 1.0, 5), (-3.7, 12.2, 6), (1e-3, 2.5e-3, 4), (-80.0, -1.0, 4),
                                          (5.0, 5.0, 4), (123.0, 9876.0, 8)])
def test_nice_ticks_are_round_ordered_and_cover_the_range(lo, hi, target):
    """Oracle: steps are 1, 2, 2.5 or 5 times a power of ten; ticks are increasing,
    equally spaced multiples of the step inside [lo, hi]."""
    from academic_core.ui.signals_plot_common import nice_ticks

    t = [float(v) for v in nice_ticks(lo, hi, target)]
    assert t, (lo, hi)
    assert all(lo - 1e-9 * max(1.0, abs(lo)) <= v <= hi + 1e-9 * max(1.0, abs(hi)) for v in t)
    if len(t) > 1:
        steps = [b - a for a, b in zip(t, t[1:])]
        step = steps[0]
        assert all(math.isclose(s, step, rel_tol=1e-9) for s in steps)
        mant = step / 10 ** math.floor(math.log10(step))
        assert any(math.isclose(mant, m, rel_tol=1e-9) for m in (1.0, 2.0, 2.5, 5.0, 10.0)), step
        assert all(math.isclose(v / step, round(v / step), abs_tol=1e-6) for v in t)
