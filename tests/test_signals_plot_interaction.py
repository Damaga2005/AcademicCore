"""§19.3 interaction (SIG-GAP-01, 2026-12-18): zoom, pan, two cursors with
Δ read-out and synchronised axes between views.

Evidence:
* pure range/cursor functions against closed forms (centre preserved,
  span ÷ factor, decades kept on log axes, exact linear interpolation,
  None outside data or across NaN);
* the XY widget reacts to keys/wheel/mouse, and after a zoom its *painted*
  tick labels (read back from the recorded paintEvent) map to the new view;
* the spectrogram frequency view is painted (labels and pixels) as asked;
* tab 5: a zoom of the Welch PSD moves the spectrogram frequency axis and
  vice versa, with no feedback loop; new data resets both.

* y-axis zoom/pan (Ctrl+«+»/«−», Ctrl+wheel, ↑/↓): span ÷ factor around the
  centre, painted y labels follow, samples outside are clipped and announced.

Not covered here: animation (test_signals_convolution_animation.py). The y view
is not linked between views (the synchronised axes are time/frequency).
"""
from __future__ import annotations

import math

import pytest

from academic_core.ui.plot_interaction import (
    AxisLink,
    cursor_readout,
    interp_at,
    pan_range,
    zoom_range,
)

from test_signals_widget_label_inversion import Doc, axis, num


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------- pure functions

@pytest.mark.parametrize("r,f", [((0.0, 10.0), 2.0), ((-3.0, 5.0), 4.0), ((1.0, 2.0), 0.5)])
def test_zoom_keeps_centre_and_divides_span(r, f):
    lo, hi = zoom_range(r, f)
    assert math.isclose((lo + hi) / 2, (r[0] + r[1]) / 2, abs_tol=1e-12)
    assert math.isclose(hi - lo, (r[1] - r[0]) / f, rel_tol=1e-12)


def test_zoom_around_point_keeps_its_relative_position():
    r, c = (0.0, 10.0), 2.5
    lo, hi = zoom_range(r, 2.0, c)
    assert math.isclose((c - lo) / (hi - lo), (c - r[0]) / (r[1] - r[0]), rel_tol=1e-12)


def test_log_zoom_and_pan_work_in_decades():
    lo, hi = zoom_range((1.0, 1e4), 2.0, log=True)
    assert math.isclose(lo, 10.0, rel_tol=1e-12) and math.isclose(hi, 1e3, rel_tol=1e-12)
    lo, hi = pan_range((10.0, 1e3), 0.5, log=True)
    assert math.isclose(lo, 100.0, rel_tol=1e-12) and math.isclose(hi, 1e4, rel_tol=1e-12)


def test_pan_shifts_by_fraction_of_span():
    assert pan_range((0.0, 10.0), 0.1) == (1.0, 11.0)
    assert pan_range((0.0, 10.0), -0.1) == (-1.0, 9.0)


@pytest.mark.parametrize("bad", [(1.0, 1.0), (2.0, 1.0), (float("nan"), 1.0)])
def test_invalid_ranges_fail_closed(bad):
    with pytest.raises(ValueError):
        zoom_range(bad, 2.0)
    with pytest.raises(ValueError):
        pan_range(bad, 0.1)
    with pytest.raises(ValueError):
        zoom_range((0.0, 1.0), 0.0)
    with pytest.raises(ValueError):
        zoom_range((0.0, 1.0), 2.0, log=True)


def test_interpolation_is_exact_for_linear_data_and_conservative_elsewhere():
    xs = [0, 1, 2, 3, 4]
    ys = [2 * x + 1 for x in xs]
    for x in (0.0, 0.25, 1.5, 3.999, 4.0):
        assert math.isclose(interp_at(xs, ys, x), 2 * x + 1, rel_tol=1e-12)
    assert interp_at(xs, ys, -0.1) is None and interp_at(xs, ys, 4.1) is None
    assert interp_at([0, 1, 2], [0.0, float("nan"), 2.0], 0.5) is None
    assert interp_at([3, 1, 2], [9.0, 1.0, 4.0], 1.5) == 2.5  # unsorted input
    assert interp_at([], [], 0.0) is None


def test_readout_deltas():
    ro = cursor_readout([("lin", [0, 10], [1.0, 21.0]), ("short", [0, 1], [0.0, 1.0])], 2.0, 7.0)
    assert ro.dx == 5.0
    lin, short = ro.rows
    assert lin.y_a == 5.0 and lin.y_b == 15.0 and lin.dy == 10.0
    assert short.y_a is None and short.dy is None
    assert "Δx=5" in ro.text() and "—" in ro.text()


def test_axis_link_propagates_without_feedback():
    calls = []
    link = AxisLink()

    class V:
        def __init__(self, name):
            self.name = name

        def set(self, r):
            calls.append((self.name, r))
            link.changed(self, r)  # a naive view re-emitting must not loop

    a, b, c = V("a"), V("b"), V("c")
    for v in (a, b, c):
        link.add(v, v.set)
    link.changed(a, (1.0, 2.0))
    assert calls == [("b", (1.0, 2.0)), ("c", (1.0, 2.0))]


# ---------------------------------------------------------------- XY widget

def _xy(qapp):
    from academic_core.ui.xy_curve_plots import CurvePlotSpec, XYCurvePlotWidget, curve_series

    w = XYCurvePlotWidget("t")
    w.set_spec(CurvePlotSpec("lin", "x [s]", "y", (curve_series("y=2x+1", range(0, 101), [2 * k + 1 for k in range(101)]),)))
    w.resize(560, 300)
    return w


def _doc(w):
    from academic_core.ui.plot_svg_export import widget_to_svg

    return Doc(widget_to_svg(w))


def test_keyboard_zoom_pan_reset(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    w = _xy(qapp)
    seen = []
    w.x_view_changed.connect(seen.append)
    assert w.current_x_range() == (0.0, 100.0)
    QTest.keyClick(w, Qt.Key.Key_Plus)
    assert w.view_x == (25.0, 75.0)
    QTest.keyClick(w, Qt.Key.Key_Right)
    assert w.view_x == (30.0, 80.0)
    QTest.keyClick(w, Qt.Key.Key_Minus)
    assert w.view_x == (5.0, 105.0)
    QTest.keyClick(w, Qt.Key.Key_0)
    assert w.view_x is None and w.current_x_range() == (0.0, 100.0)
    assert seen == [(25.0, 75.0), (30.0, 80.0), (5.0, 105.0), None]


def test_painted_labels_follow_the_zoomed_view(qapp):
    w = _xy(qapp)
    w.set_x_view((20.0, 40.0))
    d = _doc(w)
    xv, _, sx = axis(d, "x")
    x0, _, pw, _ = w.layout_for_size().plot
    assert abs(xv(x0) - 20.0) <= 1 / sx and abs(xv(x0 + pw) - 40.0) <= 1 / sx
    xs = [num(t) for t, x, y, rot in d.texts if num(t) is not None and y > 262 and x > x0]
    assert xs and min(xs) >= 20.0 and max(xs) <= 40.0
    assert "Vista x: 20 a 40" in w.accessibleDescription()


def test_wheel_zoom_keeps_data_under_pointer(qapp):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent

    w = _xy(qapp)
    px = 200.0
    x_before = w.x_at_pixel(px)
    ev = QWheelEvent(QPointF(px, 150), QPointF(px, 150), QPoint(0, 0), QPoint(0, 240),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    w.wheelEvent(ev)
    lo, hi = w.view_x
    assert math.isclose(hi - lo, 50.0, rel_tol=1e-9)
    assert math.isclose(w.x_at_pixel(px), x_before, rel_tol=1e-9, abs_tol=1e-9)


def test_mouse_and_key_cursors_with_readout(qapp):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    w = _xy(qapp)
    x0, _, pw, _ = w.layout_for_size().plot
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(x0 + pw * 0.25), 150))
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(int(x0 + pw * 0.75), 150))
    a, b = w.cursors
    assert abs(a - 25.0) < 0.5 and abs(b - 75.0) < 0.5
    ro = w.cursor_readout()
    (row,) = ro.rows
    assert math.isclose(row.dy, 2 * ro.dx, rel_tol=1e-12)  # slope of y = 2x + 1
    assert math.isclose(row.y_a, 2 * a + 1, rel_tol=1e-12)
    QTest.keyClick(w, Qt.Key.Key_A)
    assert w.cursors[0] == 50.0
    QTest.keyClick(w, Qt.Key.Key_Period)
    assert math.isclose(w.cursors[0], 51.0)
    QTest.keyClick(w, Qt.Key.Key_Comma)
    QTest.keyClick(w, Qt.Key.Key_Comma)
    assert math.isclose(w.cursors[0], 49.0)
    assert "Cursores:" in w.accessibleDescription() and "Δx=" in w.accessibleDescription()
    d = _doc(w)
    texts = " ".join(t for t, *_ in d.texts)
    # read-out painted (QSvgGenerator may split "Δx" into separate glyph runs)
    flat = texts.replace(" ", "")
    assert "A:x=49" in flat and "B:x=75" in flat and "Δx=26" in flat and "y(A)=99" in flat


def test_new_data_resets_view_and_cursors(qapp):
    w = _xy(qapp)
    w.set_x_view((10.0, 20.0))
    w.set_cursor(0, 15.0)
    seen = []
    w.x_view_changed.connect(seen.append)
    w.set_spec(w.spec)
    assert w.view_x is None and w.cursors == [None, None] and seen == [None]


# ---------------------------------------------------------------- spectrogram view

def _spec_widget(qapp):
    from academic_core.ui.spectrogram_plots import SpectrogramPlotWidget

    w = SpectrogramPlotWidget("s")
    freqs = [k * 100.0 for k in range(20)]  # cell edges −50 … 1950
    w.set_spectrogram([0.0, 0.1, 0.2], freqs, [[-80.0 + 4 * k] * 3 for k in range(20)], layout="freq_time")
    w.resize(560, 300)
    return w


def test_spectrogram_frequency_view_is_painted(qapp):
    w = _spec_widget(qapp)
    w.set_freq_view((450.0, 1050.0))
    d = _doc(w)
    yv, _, sy = axis(d, "y", keep=lambda t: "s" not in t and t not in ("dB",) and (num(t) or 0) >= 100)
    ml, mt, mb = 56, 32, 28
    ph = 300 - mt - mb
    assert abs(yv(mt + ph) - 450.0) <= 1 / sy and abs(yv(mt) - 1050.0) <= 1 / sy
    # pixel probe: bin k = 10 (f = 1000 Hz) sits just under the top edge
    from PySide6.QtGui import QImage

    from academic_core.ui.signals_plot_common import spectrogram_colormap

    img = QImage(w.size(), QImage.Format.Format_RGB32)
    w.render(img)
    _, fn = spectrogram_colormap("inferno")
    y = int(mt + (1050.0 - 1000.0) / 600.0 * ph) + 1
    got = img.pixelColor(100, y)
    exp = fn((-40.0 - (-4.0 - 80.0)) / 80.0)  # level −40 dB on the scale [max−80, max] = [−84, −4]
    assert max(abs(got.red() - exp.red()), abs(got.green() - exp.green()), abs(got.blue() - exp.blue())) <= 3


def test_spectrogram_keyboard_zoom(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    w = _spec_widget(qapp)
    seen = []
    w.f_view_changed.connect(seen.append)
    QTest.keyClick(w, Qt.Key.Key_Plus)
    assert w.view_f == (450.0, 1450.0)
    QTest.keyClick(w, Qt.Key.Key_Up)
    assert w.view_f == (550.0, 1550.0)
    QTest.keyClick(w, Qt.Key.Key_0)
    assert w.view_f is None and len(seen) == 3


# ---------------------------------------------------------------- tab 5 synchronisation

@pytest.fixture(scope="module")
def panel(qapp):
    from academic_core.ui.signals_lab import SignalsLabPanel

    p = SignalsLabPanel()
    p.resize(1400, 900)
    p._run_radar_detection()
    return p


def test_radar_psd_and_spectrogram_frequency_axes_are_synchronised(panel):
    psd, spg = panel.plot_radar_psd, panel.plot_spectrogram
    psd.resize(560, 300)
    lo, hi = psd.current_x_range()
    psd.zoom_x(2.0)
    assert spg.view_f == psd.view_x and psd.view_x[1] - psd.view_x[0] == pytest.approx((hi - lo) / 2)
    spg.set_freq_view((1000.0, 9000.0), notify=True)
    assert psd.view_x == (1000.0, 9000.0)
    spg.set_freq_view(None, notify=True)
    assert psd.view_x is None
    psd.zoom_x(4.0)
    panel._run_radar_detection()  # new data resets both views
    assert psd.view_x is None and spg.view_f is None


def test_readout_box_does_not_cover_the_note_and_edge_labels_stay_inside(qapp):
    """Regressions found in visual review: the cursor read-out covered the
    «fuera del rango» note; an x reference label at the right edge was clipped."""
    from academic_core.ui.xy_curve_plots import CurvePlotSpec, RefLine, curve_series

    w = _xy(qapp)
    w.set_spec(CurvePlotSpec("lin", "x", "y", w.spec.series, ref_lines=(RefLine("x", 99.0, "ruptura larga"),)))
    w.set_x_view((20.0, 99.5))  # points outside → note
    w.set_cursor(0, 30.0)
    d = _doc(w)
    x0, y0, pw, ph = w.layout_for_size().plot
    note = [(x, y) for t, x, y, _ in d.texts if "fuera del rango" in t]
    ro = [(x, y) for t, x, y, _ in d.texts if t.replace(" ", "").startswith("A:x=")]
    assert note and ro and ro[0][1] < note[0][1] - 10
    lbl = [x for t, x, y, _ in d.texts if t == "ruptura larga"]
    assert lbl and lbl[0] < x0 + pw


def test_y_zoom_pan_and_reset_from_the_keyboard(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    w = _xy(qapp)
    seen = []
    w.x_view_changed.connect(seen.append)
    lo, hi = w.current_y_range()
    QTest.keyClick(w, Qt.Key.Key_Plus, Qt.KeyboardModifier.ControlModifier)
    a, b = w.view_y
    assert math.isclose(b - a, (hi - lo) / 2, rel_tol=1e-12)
    assert math.isclose((a + b) / 2, (lo + hi) / 2, rel_tol=1e-12)
    assert w.view_x is None and seen == []  # x untouched, nothing linked
    QTest.keyClick(w, Qt.Key.Key_Up)
    assert math.isclose(w.view_y[0], a + 0.1 * (b - a), rel_tol=1e-12)
    QTest.keyClick(w, Qt.Key.Key_Down)
    assert math.isclose(w.view_y[0], a, rel_tol=1e-9)
    QTest.keyClick(w, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
    assert math.isclose(w.view_y[1] - w.view_y[0], hi - lo, rel_tol=1e-12)
    assert "Vista y:" in w.accessibleDescription()
    QTest.keyClick(w, Qt.Key.Key_Plus)  # plain + still zooms x only
    assert w.view_x == (25.0, 75.0)
    QTest.keyClick(w, Qt.Key.Key_0)
    assert w.view_x is None and w.view_y is None
    assert w.current_y_range() == (lo, hi)


def test_painted_y_labels_follow_the_y_view_and_outside_is_clipped(qapp):
    w = _xy(qapp)
    w.set_y_view((50.0, 100.0))
    d = _doc(w)
    yv, _, sy = axis(d, "y")
    _, y0, _, ph = w.layout_for_size().plot
    assert abs(yv(y0 + ph) - 50.0) <= 1 / sy and abs(yv(y0) - 100.0) <= 1 / sy
    # y = 2x+1 crosses the view for x in [24.5, 49.5]: the rest is clipped and said
    lay = w.layout_for_size()
    assert any("fuera del rango mostrado" in n for n in lay.notes)
    assert "Vista y: 50 a 100" in w.accessibleDescription()
    w.set_spec(w.spec)  # new data resets the y view too
    assert w.view_y is None


def test_ctrl_wheel_zooms_y_around_the_pointer(qapp):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent

    w = _xy(qapp)
    py = 120.0
    y_before = w.y_at_pixel(py)
    ev = QWheelEvent(QPointF(200, py), QPointF(200, py), QPoint(0, 0), QPoint(0, 240),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier, Qt.ScrollPhase.NoScrollPhase, False)
    w.wheelEvent(ev)
    assert w.view_x is None and w.view_y is not None
    assert math.isclose(w.y_at_pixel(py), y_before, rel_tol=1e-9)
