"""SIG-GAP-03 (2026-12-20): inventory of the drawing arithmetic of the Signals widgets.

Every outermost arithmetic expression in the widget modules reachable from
the SignalsLab tabs (``signals_ui_audit.signals_widget_modules``) is
classified, by rules that do not read a label, according to where its value
goes (``signals_ui_audit.WidgetModule.sinks``):

* G: pixel geometry, style or control (QPainter/Qt geometry and style calls,
  SVG attribute values, conditions, indices, value->pixel mappings);
* T: an axis tick label (``fmt_tick``, ``nice_ticks``, ``svg_x_ticks`` ...);
* X: other visible text (``drawText`` text, SVG ``<text>`` content, tool
  tips, accessible names);
* D: a value handed on (to another call, returned or stored for code outside
  the module: data tables, curve specs).

Rules checked here:

1. Nothing is unresolved, and the per-module counts are pinned: a new or
   removed expression fails until the inventory is updated.
2. A value shown as text (X) is unit scaling, index arithmetic, a tick
   variable, or one of the reviewed axis/probe/count expressions in
   ``REVIEWED_TEXT`` (exact match: new ones fail, stale ones fail). The
   subject computations that were here (Gibbs bound, Γ/VSWR, decision
   boundaries, root multiplicities, quantizer Δ/SQNR, sampling replicas and
   Nyquist verdict, pole stability, Z = z·Z0) moved to the engine on
   2026-12-20 and have oracle tests in test_signals_widget_engine_moves.py.
3. Every painting widget class is listed in the SIG-GAP-01 label-inversion or
   geometric-invariant tests (where drawn marks are inverted through the
   widget's own tick labels back to engine values), and every SVG exporter is
   called by a test.

What this does not establish: the pixel arithmetic (G) is classified by
destination, not checked value by value; whether what is drawn matches the
engine is the job of the label-inversion tests named in rule 3, which cover
the cases they render, not every input. D values are classified, not
reviewed for meaning.
"""
from __future__ import annotations

import ast
import importlib.util
import re
from collections import Counter
from pathlib import Path

import pytest

import signals_ui_audit as A

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_catalogue_w", ROOT / "tests" / "test_signals_ui_tab_catalogue.py")
CAT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CAT)

#: module -> number of outermost arithmetic expressions (all categories)
WIDGET_ARITHMETIC_COUNTS = {
    "audio_oscilloscope_plots": 39, "audio_spectrum_plots": 58, "ber_waterfall_plots": 76, "bode_plots": 90,
    "convolution_regime_plots": 45, "dtmf_power_plots": 35, "eye_diagram_plots": 92, "fdm_spectrum_plots": 38,
    "frequency_response_plots": 46, "gibbs_oscilloscope_plots": 35, "icons": 6, "iq_constellation_plots": 81,
    "link_budget_plots": 91, "plot_animation": 6, "plot_data_tables": 13, "plot_interaction": 10,
    "plot_magnifier": 32, "plot_svg_export": 1, "pole_zero_plots": 114, "quantization_plots": 66,
    "radar_plots": 50, "s_parameter_plots": 88, "sampling_spectrum_plots": 55, "signals_accessibility": 1,
    "signals_curve_specs": 30, "signals_plot_common": 42, "smith_chart_plots": 103, "spectrogram_plots": 65,
    "stem_plots": 53, "theme": 8, "windowed_spectrum_plots": 40, "workspace": 18, "xy_curve_plots": 137,
}

AXIS = "axis extent, padding, tick step or tick value, drawn as a label at its own position"
#: X expressions that are neither U/I nor a tick variable, each reviewed:
#: (module, function, source) -> reason
REVIEWED_TEXT = {
    ("audio_oscilloscope_plots", "paintEvent", "(n_pts / float(self.sample_rate)) * 1000.0"):
        AXIS + " (time-axis length in ms; ticks inside it are nice_ticks)",
    ("bode_plots", "paintEvent", "min(gd_fin) - 0.5"): AXIS,
    ("bode_plots", "paintEvent", "max(gd_fin) + 0.5"): AXIS,
    ("bode_plots", "paintEvent", "span_gd / 4.0"): AXIS,
    ("bode_plots", "paintEvent", "math.ceil(min_gd / step_gd) * step_gd"): AXIS,
    ("convolution_regime_plots", "paintEvent", "max(self.y_vals) * 1.15"): AXIS,
    ("convolution_regime_plots", "paintEvent", "min_y + i * (max_y - min_y) / 3.0"): AXIS,
    ("convolution_regime_plots", "regime_interval", "float(s_idx) - 0.5"):
        "regime band edge half a sample outside the engine's inclusive index (drawing convention)",
    ("convolution_regime_plots", "regime_interval", "float(e_idx) + 0.5"):
        "regime band edge half a sample outside the engine's inclusive index (drawing convention)",
    ("eye_diagram_plots", "tb_label", "2 * v"): "tick label formatting in units of Tb/2",
    ("frequency_response_plots", "_db_axis_range", "max(fin) + 3.0"): AXIS,
    ("frequency_response_plots", "_db_axis_range", "min(fin) - 5.0"): AXIS,
    ("frequency_response_plots", "_db_axis_range", "max_db - 10.0"): AXIS,
    ("link_budget_plots", "paintEvent", "min(all_vals) - 10.0"): AXIS,
    ("link_budget_plots", "paintEvent", "math.ceil(min_p / step_grid) * step_grid"): AXIS,
    ("pole_zero_plots", "_screen_to_complex", "(pt.x() - self._last_cx) / max(1e-4, self._last_scale)"):
        "inverse pixel->plane mapping of the mouse position for the probe label",
    ("pole_zero_plots", "_screen_to_complex", "-(pt.y() - self._last_cy) / max(1e-4, self._last_scale)"):
        "inverse pixel->plane mapping of the mouse position for the probe label",
    ("pole_zero_plots", "paintEvent", "w / 2.0"): "plot centre (pixels), reused by the probe mapping",
    ("pole_zero_plots", "paintEvent", "h / 2.0 + 6.0"): "plot centre (pixels), reused by the probe mapping",
    ("pole_zero_plots", "paintEvent", "max(all_pts) * 1.25"): AXIS,
    ("pole_zero_plots", "paintEvent", "(side / 2.0) / max_coord"): "pixels per unit, reused by the probe mapping",
    ("quantization_plots", "paintEvent", "delta / 2.0"): AXIS + " (error axis at ±Δ/2; Δ from the engine)",
    ("quantization_plots", "paintEvent", "-delta / 2.0"): AXIS + " (error axis at ±Δ/2; Δ from the engine)",
    ("radar_plots", "paintEvent", "max(span_vals) * 1.15"): AXIS,
    ("radar_plots", "paintEvent", "min_c + i * (max_c - min_c) / 3.0"): AXIS,
    ("s_parameter_plots", "paintEvent", "f_min + 1.0"): AXIS + " (degenerate single-frequency span)",
    ("s_parameter_plots", "paintEvent", "f_min + frac * (f_max - f_min)"): AXIS,
    ("s_parameter_plots", "paintEvent", "f_curr / f_div"): AXIS + " (tick value in the axis unit Hz/kHz/MHz/GHz)",
    ("s_parameter_plots", "export_s_parameters_svg", "min(vals) - 5.0"): AXIS,
    ("spectrogram_plots", "paintEvent", "max_db - 80.0"): AXIS + " (colour-bar floor: 80 dB display range)",
    ("spectrogram_plots", "export_spectrogram_svg", "nf * nt - len(finite)"):
        "count of non-finite cells reported in a note",
    ("windowed_spectrum_plots", "paintEvent", "span_F / (num_ticks - 1)"): AXIS,
}


@pytest.fixture(scope="module")
def inventory():
    return A.widget_arithmetic()


def _shown_unreviewed(rows):
    return {(m, f, s) for m, f, s, sinks, tick, node in rows
            if "X" in sinks and not tick and not (CAT._is_unit_scaling(node) or CAT._is_index_or_assembly(node))}


def test_every_widget_expression_is_classified_and_counted(inventory):
    assert not [r[:4] for r in inventory if "?" in r[3] or not r[3]]
    assert all(r[3] <= {"G", "T", "X", "D"} for r in inventory)
    assert dict(Counter(r[0] for r in inventory)) == WIDGET_ARITHMETIC_COUNTS
    assert len(inventory) == sum(WIDGET_ARITHMETIC_COUNTS.values()) > 1500


def test_shown_widget_numbers_are_engine_values_ticks_or_reviewed(inventory):
    assert _shown_unreviewed(inventory) == set(REVIEWED_TEXT)


@pytest.mark.parametrize("body,expected", [
    ("p.drawLine(QPointF(x0 + w / 2.0, y0), QPointF(x0, y0))", {"G"}),
    ("vswr = (1 + g) / (1 - g)\n    p.drawText(QRectF(0, 0, 9, 9), 0, f'ROE {vswr:.2f}')", {"X"}),
    ("svg.append(f'<text x=\"{x + 4:.1f}\">{a / b:.2f}</text>')", {"G", "X"}),
    ("p.drawText(QRectF(0, 0, 9, 9), 0, fmt_tick(lo + i * step))", {"T"}),
    ("pairs = ' '.join(f'{sx(t) * 2:.1f}' for t in ts)\n    svg.append(f'<polyline points=\"{pairs}\"/>')", {"G"}),
    ("self.rate = fs * 1.25", {"D"}),
])
def test_sink_rules_on_known_examples(tmp_path, monkeypatch, body, expected):
    """Negative/positive controls of the classifier: a VSWR computed in the
    widget and drawn as text is X (and, not being U/I, would need review);
    an SVG coordinate is G."""
    (tmp_path / "zz_fake_plots.py").write_text(
        "def sx(t):\n    return t\n\ndef f(p, svg, x, a, b, lo, i, step, g, ts, fs, self, x0, y0, w):\n    "
        + body + "\n", encoding="utf-8")
    monkeypatch.setattr(A, "UI", tmp_path)
    rows = A.widget_arithmetic(["zz_fake_plots"])
    rows = [r for r in rows if r[1] == "f"]
    assert set().union(*(r[3] for r in rows)) == expected, [(r[2], r[3]) for r in rows]


def test_a_new_widget_formula_shown_as_text_is_caught(tmp_path, monkeypatch):
    (tmp_path / "zz_fake_plots.py").write_text(
        "class W:\n    def paintEvent(self, e):\n        delta = 2.0 * self.v / 2 ** self.b\n"
        "        p.drawText(r, 0, f'Δ={delta:.3f}')\n", encoding="utf-8")
    monkeypatch.setattr(A, "UI", tmp_path)
    assert _shown_unreviewed(A.widget_arithmetic(["zz_fake_plots"])) == {
        ("zz_fake_plots", "paintEvent", "2.0 * self.v / 2 ** self.b")}


# --- rule 3: every painting widget and exporter has a fidelity test ----------

FIDELITY_FILES = ("test_signals_widget_label_inversion.py", "test_signals_widget_render_audit.py")
#: painting classes that draw no data (workspace chrome)
NO_DATA = {"ElidedLabel", "HintList"}


def _painting_classes() -> dict[str, str]:
    out = {}
    for module in A.signals_widget_modules():
        tree = ast.parse((A.UI / f"{module}.py").read_text(encoding="utf-8"))
        for c in tree.body:
            if isinstance(c, ast.ClassDef) and any(isinstance(f, ast.FunctionDef) and f.name == "paintEvent"
                                                   for f in c.body):
                out[c.name] = module
    return out


def _fidelity_tests() -> dict[str, set[str]]:
    """test function -> widget case names it renders (doc_of("Name") or the class name)."""
    out = {}
    classes = _painting_classes()
    for fname in FIDELITY_FILES:
        src = (ROOT / "tests" / fname).read_text(encoding="utf-8")
        for fn in ast.parse(src).body:
            if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                seg = ast.get_source_segment(src, fn)
                names = set(re.findall(r'doc_of\("(\w+)"', seg)) | set(re.findall(r'_cases\(\)\["(\w+)"\]', seg))
                names |= {c for c in classes if c in seg}
                out[f"{fname}::{fn.name}"] = names
    return out


def test_every_painting_widget_has_a_label_inversion_or_geometry_test():
    classes = _painting_classes()
    assert len(classes) >= 23
    covered = set().union(*_fidelity_tests().values())

    def short(c):
        return {c, c.removesuffix("PlotWidget"), c.removesuffix("Widget")}
    missing = [c for c in classes if c not in NO_DATA and not short(c) & covered]
    assert missing == []


def test_every_svg_exporter_is_called_by_a_test():
    exporters = set()
    for module in A.signals_widget_modules():
        src = (A.UI / f"{module}.py").read_text(encoding="utf-8")
        exporters |= set(re.findall(r"^def (export_\w+_svg)\(", src, re.M))
    assert len(exporters) >= 17
    tests_src = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_signals_*.py"))
    uncalled = [e for e in exporters if not re.search(rf"\b{e}\(", tests_src)]
    assert uncalled == []
