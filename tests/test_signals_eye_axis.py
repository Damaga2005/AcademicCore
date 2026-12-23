"""Eye-diagram time axis from the data (SIG-GAP-01, residual «eje x simbólico»).

Before 2026-12-19 the five x labels were fixed text (−Tb … +Tb) whatever the
time span of the traces: correct only because the tab feeds t ∈ [−Tb, Tb]
with Tb = 1. Now each tick is labelled t/Tb from the data. Evidence: the label
function on exact and non-exact multiples; painted labels at three spans and
two units, each label at the pixel of its time (linear map through the plot
area); the tab's engine traces span exactly [−Tb, Tb].
"""
from __future__ import annotations

import pytest

from academic_core.ui.eye_diagram_plots import EyeDiagramPlotWidget, tb_label

from test_signals_widget_label_inversion import Doc


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("v,lbl", [
    (0.0, "0"), (0.5, "+Tb/2"), (-0.5, "-Tb/2"), (1.0, "+Tb"), (-1.0, "-Tb"),
    (1.5, "+3Tb/2"), (-2.0, "-2Tb"), (0.37, "+0.37Tb"), (-1.25, "-1.25Tb"),
])
def test_tb_label(v, lbl):
    assert tb_label(v) == lbl


def _x_labels(w):
    from academic_core.ui.plot_svg_export import widget_to_svg

    d = Doc(widget_to_svg(w))
    return sorted(((x, t) for t, x, y, _ in d.texts if "Tb" in t or t == "0"), key=lambda e: e[0])


@pytest.mark.parametrize("span,t_sym,want", [
    ((-1.0, 1.0), 1.0, ["-Tb", "-Tb/2", "0", "+Tb/2", "+Tb"]),
    ((-2.0, 2.0), 1.0, ["-2Tb", "-Tb", "0", "+Tb", "+2Tb"]),
    ((-1e-3, 1e-3), 1e-3, ["-Tb", "-Tb/2", "0", "+Tb/2", "+Tb"]),
])
def test_painted_labels_follow_the_data(qapp, span, t_sym, want):
    w = EyeDiagramPlotWidget()
    w.resize(560, 320)
    lo, hi = span
    t = [lo + (hi - lo) * k / 32 for k in range(33)]
    w.t_sym = t_sym
    w.set_eye_data(t, [[0.8 * (1 if k % 2 else -1) for k in range(33)]], 0.35, 0.8, 0.7, 0.1)
    labs = _x_labels(w)
    assert [lbl for _, lbl in labs] == want, labs
    # each label is centred under its grid line, and the lines are equally spaced
    from academic_core.ui.plot_svg_export import widget_to_svg

    d = Doc(widget_to_svg(w))
    verticals = sorted({round(pts[0][0], 1) for _s, pts in d.polys
                        if len(pts) == 2 and abs(pts[0][0] - pts[1][0]) < 0.01 and abs(pts[0][1] - pts[1][1]) > 100})
    grid = [x for x in verticals if any(abs(x - lx) < 30 for lx, _ in labs)]
    assert len(grid) >= 5
    steps = [b - a for a, b in zip(grid[:5], grid[1:5])]
    assert max(steps) - min(steps) <= 0.5
    for (lx, _), gx in zip(labs, grid[:5]):
        assert lx < gx < lx + 40  # the label box (40 px) straddles its line


def test_tab9_engine_traces_span_one_bit_each_side(qapp):
    from academic_core.ui.signals_lab import SignalsLabPanel

    p = SignalsLabPanel()
    t = p.plot_trs_eye.t_trace
    assert t and min(t) == pytest.approx(-1.0) and max(t) == pytest.approx(1.0)
    assert p.plot_trs_eye.t_sym == 1.0
