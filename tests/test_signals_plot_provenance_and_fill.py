"""§19.2 shaded areas and §19 reproducibility of the stem plots in tabs 13–17
(SIG-GAP-01, 2026-12-18).

Evidence:
* a ``fill`` series is shaded down to the baseline (y = 0 when visible,
  otherwise the nearest axis edge; bottom edge on log axes): the SVG
  polygon vertices invert, through the painted labels, to the run plus the
  baseline; the widget paints the same polygon (recorded paintEvent);
* the ROC and the histogram of tab 13 are shaded, the chance line is not;
* the five legacy stem plots of tabs 13–17 show their generation
  parameters and, where random numbers are drawn, the seed — in the
  header, tooltip and accessible description.
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET

import pytest

from academic_core.ui.xy_curve_plots import (
    CurvePlotSpec,
    XYCurvePlotWidget,
    curve_series,
    export_xy_curves_svg,
    fill_polygons,
    xy_curve_layout,
)

from test_signals_svg_renderer_contract import axis_map
from test_signals_widget_label_inversion import Doc, axis

SVGNS = "{http://www.w3.org/2000/svg}"


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _spec(**kw):
    xs = [k / 10 for k in range(11)]
    return CurvePlotSpec("f", "x", "y", (curve_series("a", xs, [math.sqrt(x) for x in xs], fill=True),
                                         curve_series("b", [0, 1], [0, 1])), **kw)


def test_fill_polygon_is_run_plus_baseline():
    spec = _spec(x_range=(0.0, 1.0), y_range=(0.0, 1.0))
    lay = xy_curve_layout(spec, 560, 300)
    (poly,) = fill_polygons(lay, spec, 0)
    assert poly[:-2] == lay.runs[0][0] and poly[-2:] == [(1.0, 0.0), (0.0, 0.0)]
    assert fill_polygons(lay, spec, 1) == []
    # baseline clamps to the visible range; log axes use the bottom edge
    lay2 = xy_curve_layout(_spec(y_range=(0.2, 1.0)), 560, 300)
    assert fill_polygons(lay2, _spec(y_range=(0.2, 1.0)), 0)[0][-1][1] == 0.2
    sl = CurvePlotSpec("l", "x", "y", (curve_series("a", [1, 2, 3], [1e-3, 1e-2, 1e-1], fill=True),), y_log=True)
    ll = xy_curve_layout(sl, 560, 300)
    assert fill_polygons(ll, sl, 0)[0][-1][1] == ll.y_lo


def test_svg_fill_inverts_through_axis_labels():
    spec = _spec(x_range=(0.0, 1.0), y_range=(0.0, 1.0))
    root = ET.fromstring(export_xy_curves_svg(spec))
    _, xv, kx = axis_map(root, "tick-x", "x")
    _, yv, ky = axis_map(root, "tick-y", "y")
    (poly,) = [p for p in root.iter(f"{SVGNS}polygon") if p.get("class") == "data-fill"]
    assert poly.get("data-slot") == "0" and float(poly.get("fill-opacity")) < 0.5
    pts = [tuple(map(float, q.split(","))) for q in poly.get("points").split()]
    want = [(k / 10, math.sqrt(k / 10)) for k in range(11)] + [(1.0, 0.0), (0.0, 0.0)]
    assert len(pts) == len(want)
    for (px, py), (x, y) in zip(pts, want):
        assert abs(xv(px) - x) <= 1.0 / kx and abs(yv(py) - y) <= 1.0 / ky


def test_widget_paints_the_same_fill(qapp):
    from academic_core.ui.plot_svg_export import widget_to_svg

    w = XYCurvePlotWidget("f")
    w.set_spec(_spec(x_range=(0.0, 1.0), y_range=(0.0, 1.0)))
    w.resize(560, 300)
    d = Doc(widget_to_svg(w))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    from academic_core.ui.theme import current_tokens

    col = current_tokens().series[0].lower()
    fills = [v for s, f, v in d.paths if f == col and len(v) >= 13] + [v for s, f, v in d.polygons if f == col and len(v) >= 13]
    assert fills, "sin polígono de relleno"
    v = fills[0]
    got = sorted((round(xv(px), 2), round(yv(py), 2)) for px, py in v)
    assert (0.0, 0.0) in got and (1.0, 0.0) in got
    assert any(abs(x - 0.5) < 0.02 and abs(y - math.sqrt(0.5)) < 0.02 for x, y in got)


@pytest.fixture(scope="module")
def panel(qapp):
    from academic_core.ui.signals_lab import SignalsLabPanel

    p = SignalsLabPanel()
    p.resize(1400, 900)
    return p


def test_tab13_roc_and_histogram_are_shaded(panel):
    roc = panel.plot_stochastic_roc.spec
    assert roc.series[0].fill and not roc.series[1].fill  # ROC shaded, chance line not
    hist = panel.plot_stochastic_hist.spec
    assert hist.series[0].fill and not hist.series[1].fill  # bars shaded, pdf not


@pytest.mark.parametrize("attr,must", [
    ("plot_stochastic", ["semilla 12345", "a=", "200 muestras"]),
    ("plot_wiener", ["semilla 8", "semilla 11", "L="]),
    ("plot_transforms", ["niveles", "fs 8000 Hz", "512 muestras"]),
    ("plot_ofdm", ["semilla 2", "CP 4", "16 subport."]),
    ("plot_sync", ["c=343 m/s", "fs 8000 Hz", "θ="]),
])
def test_legacy_stems_show_parameters_and_seed(panel, attr, must):
    from academic_core.ui.plot_svg_export import widget_to_svg

    w = getattr(panel, attr)
    for m in must:
        assert m in w.status and m in w.toolTip() and m in w.accessibleDescription(), (attr, m)
    w.resize(560, 300)  # typical plot width in the panel
    d = Doc(widget_to_svg(w))
    painted = " ".join(t for t, *_ in d.texts).replace(" ", "")
    for m in must:  # every key parameter is painted, not elided
        assert m.replace(" ", "") in painted, (attr, m, "no pintado")


def test_every_status_line_is_painted_unelided_at_560px(panel):
    """Regression: status and title shared one line and both were elided
    (tab 13 showed «semilla 1…»). Now the status has its own line."""
    from academic_core.ui.plot_svg_export import widget_to_svg
    from academic_core.ui.stem_plots import StemPlotWidget

    panel._run_convolution()
    panel._run_radar_detection()
    checked = 0
    for w in panel.svg_export_widgets:
        st = w.spec.status if isinstance(w, XYCurvePlotWidget) else getattr(w, "status", "") if isinstance(w, StemPlotWidget) else ""
        if not st:
            continue
        w.resize(560, 300)
        painted = " ".join(t for t, *_ in Doc(widget_to_svg(w)).texts).replace(" ", "")
        assert st.replace(" ", "") in painted, (w.accessibleName(), st)
        checked += 1
    # every XY curve and every stem of tabs 13–17 carries a status
    assert checked >= 16


def test_fill_baseline_is_zero_inside_a_signed_range():
    spec = _spec(x_range=(0.0, 1.0), y_range=(-0.5, 1.0))
    lay = xy_curve_layout(spec, 560, 300)
    assert lay.y_lo < 0.0 < lay.y_hi
    (poly,) = fill_polygons(lay, spec, 0)
    assert poly[-1][1] == 0.0 and poly[-2][1] == 0.0


def test_status_line_sits_above_the_plot_area(qapp):
    """The status has its own header line: it must not overlap the plot frame."""
    from academic_core.ui.plot_svg_export import widget_to_svg

    spec = CurvePlotSpec("t", "x", "y", (curve_series("a", [0, 1], [0, 1]),), status="semilla 42 · fs 8000 Hz")
    root = ET.fromstring(export_xy_curves_svg(spec))
    y0 = xy_curve_layout(spec, 560, 300).plot[1]
    (st,) = [t for t in root.iter(f"{SVGNS}text") if t.get("class") == "status"]
    assert float(st.get("y")) <= y0 - 6
    w = XYCurvePlotWidget("t")
    w.set_spec(spec)
    w.resize(560, 300)
    d = Doc(widget_to_svg(w))
    (ys,) = [y for t, x, y, _ in d.texts if t.replace(" ", "").startswith("semilla42")]
    assert ys <= w.layout_for_size().plot[1] - 2
