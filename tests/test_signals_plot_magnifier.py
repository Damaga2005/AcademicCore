"""Magnifier and data cursors of the 21 legacy plot widgets (SIG-GAP-01, §19.3).

Evidence:
* pure geometry: the point under the pointer stays put, the view stays inside
  the widget, display→widget mapping inverts the paint transform;
* each legacy widget magnified ×2 about its centre equals an independent
  oracle — Qt's own 2× render of the unmagnified widget, cropped to the centre
  — within the DPI test's bound (≤ 4 % strongly different pixels) and with
  the best 2-D shift between them equal to (0, 0) (negative control: a 3 px
  offset is found as 3);
* data cursors read the rows of the widget's value table, with Δ, and the
  accessible description carries them without piling up;
* mouse events reach the widget in its own coordinates while magnified;
* exports show the magnified view and follow data changes.

Not proven: the magnifier does not re-tick axes (labels grow with the marks,
and deep zooms leave the axes out of view); cursors are not drawn on the marks
(only the read-out box), because the legacy painters expose no data→pixel map.
"""
from __future__ import annotations

import math

import pytest

from academic_core.ui.plot_magnifier import (
    MAX_ZOOM,
    MagnifierState,
    clamp_origin,
    cursor_text,
    display_to_widget,
    zoom_about,
)

from test_signals_plot_dpi import SIZE, _paint
from test_signals_widget_render_audit import CASE_NAMES, _cases


@pytest.fixture(scope="module")
def cases():
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    return _cases()


def _legacy_names(cases):
    from academic_core.ui.plot_svg_export import _AXIS_ZOOM_TYPES

    out = []
    for n in CASE_NAMES:
        w = cases[n][0]()
        if not isinstance(w, _AXIS_ZOOM_TYPES()):
            out.append(n)
    return out


# ------------------------------------------------------------------ geometry

def test_zoom_about_keeps_the_point_under_the_pointer():
    q = (130.0, 70.0)
    z, o = zoom_about(1.0, (0.0, 0.0), q, 2.0, 560, 300)
    st = MagnifierState(zoom=z, origin=o)
    assert display_to_widget(st, q) == pytest.approx(display_to_widget(MagnifierState(), q))
    z2, o2 = zoom_about(z, o, q, 4.0, 560, 300)
    assert display_to_widget(MagnifierState(zoom=z2, origin=o2), q) == pytest.approx(q)


def test_view_stays_inside_and_zoom_is_bounded():
    z, o = zoom_about(1.0, (0.0, 0.0), (559.0, 299.0), 2.0, 560, 300)
    assert 0 <= o[0] <= 560 - 560 / z and 0 <= o[1] <= 300 - 300 / z
    assert zoom_about(8.0, (0, 0), (0, 0), 1000.0, 560, 300)[0] == MAX_ZOOM
    assert zoom_about(2.0, (100, 50), (0, 0), 0.1, 560, 300) == (1.0, (0.0, 0.0))
    assert clamp_origin((-5.0, 999.0), 2.0, 560, 300) == (0.0, 150.0)


def test_display_to_widget_inverts_the_paint_transform(cases):
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QWidget

    from academic_core.ui.plot_magnifier import PlotMagnifier

    m = PlotMagnifier()
    w = QWidget(); w.resize(*SIZE)
    m.zoom(w, 4.0, (100.0, 60.0))
    t = m.transform(w)
    for q in [(0.0, 0.0), (100.0, 60.0), (559.0, 299.0)]:
        u = display_to_widget(m.state(w), q)
        back = t.map(QPointF(*u))
        assert (back.x(), back.y()) == pytest.approx(q)


# ------------------------------------------------------------------ installation

def test_installed_on_exactly_the_21_legacy_types_of_the_panel(cases):
    from academic_core.ui.plot_svg_export import _AXIS_ZOOM_TYPES, plot_widget_types
    from academic_core.ui.signals_lab import SignalsLabPanel

    legacy = [t for t in plot_widget_types() if not issubclass(t, _AXIS_ZOOM_TYPES())]
    assert len(legacy) == 21
    p = SignalsLabPanel()
    seen = set()
    for w in p.findChildren(type(p).__mro__[-3]):  # QWidget
        if isinstance(w, plot_widget_types()):
            has = bool(w.property("_plot_magnifier"))
            assert has == (not isinstance(w, _AXIS_ZOOM_TYPES())), type(w).__name__
            if has:
                seen.add(type(w).__name__)
    assert len(seen) == 21


# ------------------------------------------------------------------ oracle per widget

def _best_shift_2d(a, b, m=4, step=3):
    """(dx, dy) minimising the mean lightness difference b(x, y) vs a(x+dx, y+dy);
    ties go to the smaller shift, so (0, 0) wins on flat images."""
    from PySide6.QtGui import QColor

    W, H = a.width(), a.height()
    la = [[QColor.fromRgb(a.pixel(x, y)).lightness() for x in range(W)] for y in range(H)]
    lb = [[QColor.fromRgb(b.pixel(x, y)).lightness() for x in range(W)] for y in range(H)]
    best = None
    for dx, dy in sorted(((i, j) for i in range(-m, m + 1) for j in range(-m, m + 1)),
                         key=lambda s: abs(s[0]) + abs(s[1])):
        err = sum(abs(lb[y][x] - la[y + dy][x + dx])
                  for y in range(m, H - m, step) for x in range(m, W - m, step))
        if best is None or err < best[0]:
            best = (err, (dx, dy))
    return best[1]


def _crop_centre_2x(w):
    from PySide6.QtCore import QRect

    hi = _paint(w, 2.0)
    hi.setDevicePixelRatio(1.0)
    W, H = SIZE
    return hi.copy(QRect(W // 2, H // 2, W, H))


#: the 21 legacy widget types (XYCurve and Spectrogram re-tick their axes)
LEGACY_CASES = [n for n in CASE_NAMES if n not in ("XYCurve", "Spectrogram")]


def test_legacy_case_list_matches_the_installed_types(cases):
    assert len(LEGACY_CASES) == 21 and len(_legacy_names(cases)) == 21
    assert set(LEGACY_CASES) == set(_legacy_names(cases))


@pytest.mark.parametrize("name", LEGACY_CASES)
def test_magnified_view_equals_qt_scaled_render(cases, name):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QPainter

    from academic_core.ui.plot_magnifier import PlotMagnifier
    from academic_core.ui.plot_svg_export import _AXIS_ZOOM_TYPES

    factory, variants = cases[name]
    w = factory()
    assert not isinstance(w, _AXIS_ZOOM_TYPES())
    w.resize(*SIZE)
    variants["normal"](w)
    oracle = _crop_centre_2x(w)
    m = PlotMagnifier()
    w.installEventFilter(m)
    m.zoom(w, 2.0)  # about the centre: view (W/4, H/4) – (3W/4, 3H/4)
    assert m.state(w).origin == (SIZE[0] / 4, SIZE[1] / 4)
    got = _paint(w, 1.0)
    # the badge (top-right) is the magnifier's own: copy the oracle there
    p = QPainter(got)
    badge = QRect(SIZE[0] - 200, 0, 200, 26)
    p.drawImage(badge.topLeft(), oracle.copy(badge))
    p.end()

    def px(img, x, y):
        return QColor.fromRgb(img.pixel(x, y)).getRgb()[:3]

    diffs = [max(abs(a - b) for a, b in zip(px(oracle, x, y), px(got, x, y)))
             for x in range(1, SIZE[0] - 1, 4) for y in range(1, SIZE[1] - 1, 4)]
    strong = sum(d > 80 for d in diffs) / len(diffs)
    assert strong < 0.04, f"{name}: {strong:.1%} de píxeles muy distintos"
    assert _best_shift_2d(oracle, got) == (0, 0), name
    w.removeEventFilter(m)


def test_oracle_comparison_detects_a_wrong_centre(cases):
    """Negative control: a view off by 3 widget px is found as a 6 px shift
    of the ×2 image... clamped to the ±4 search: so use 1.5 px → 3 px."""
    from academic_core.ui.plot_magnifier import PlotMagnifier

    factory, variants = cases["Bode"]
    w = factory(); w.resize(*SIZE); variants["normal"](w)
    oracle = _crop_centre_2x(w)
    m = PlotMagnifier(); w.installEventFilter(m)
    m.zoom(w, 2.0)
    st = m.state(w)
    st.origin = (st.origin[0] + 1.5, st.origin[1])
    m.refresh(w)
    got = _paint(w, 1.0)
    assert _best_shift_2d(oracle, got) == (3, 0)
    w.removeEventFilter(m)


# ------------------------------------------------------------------ data cursors

def test_cursor_text_reads_rows_and_differences():
    from academic_core.ui.plot_data_tables import DataTable

    t = DataTable("t", ("serie", "n", "valor"), [("x", 0, 1.0), ("x", 1, 0.5), ("x", 2, 0.25)])
    assert cursor_text(t, [0, None]) == "A (fila 1): serie=x, n=0, valor=1"
    s = cursor_text(t, [0, 2])
    assert s.endswith("Δn=2, Δvalor=-0.75")
    assert "Δserie" not in s


def _stem_root():
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    from academic_core.ui.plot_svg_export import install_svg_export
    from academic_core.ui.stem_plots import StemPlotWidget

    root = QWidget(); QVBoxLayout(root)
    st = StemPlotWidget("x[n]"); root.layout().addWidget(st)
    st.set_discrete_series("x[n]", list(range(16)), [0.9 ** k for k in range(16)])
    st.set_status("demo, semilla 1")
    install_svg_export(root); install_svg_export(root)
    root.resize(*SIZE)
    root.show()  # lay out: the widget keeps one size during the test
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    return root, st


def test_keyboard_cursors_walk_the_value_table(cases):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from academic_core.ui.plot_data_tables import widget_data_table
    from academic_core.ui.plot_magnifier import plot_magnifier

    root, st = _stem_root()
    m = plot_magnifier()
    t = widget_data_table(st)
    base = st.accessibleDescription()
    QTest.keyClick(st, Qt.Key.Key_A)
    assert m.state(st).cursors == [8, None]
    QTest.keyClick(st, Qt.Key.Key_B)
    QTest.keyClick(st, Qt.Key.Key_Period)
    QTest.keyClick(st, Qt.Key.Key_Period)
    assert m.state(st).cursors == [8, 10]
    ro = m.readout(st)
    assert f"valor={0.9 ** 8:.6g}" in ro and f"valor={0.9 ** 10:.6g}" in ro
    assert t.rows[8][1] == 8 and t.rows[10][1] == 10
    assert f"Δvalor={0.9 ** 10 - 0.9 ** 8:.6g}" in ro
    QTest.keyClick(st, Qt.Key.Key_End)
    assert m.state(st).cursors[1] == 15
    QTest.keyClick(st, Qt.Key.Key_Period)  # clamped at the last row
    assert m.state(st).cursors[1] == 15
    QTest.keyClick(st, Qt.Key.Key_Home)
    assert m.state(st).cursors[1] == 0
    d = st.accessibleDescription()
    assert d.startswith(base) and d.count("Cursores:") == 1 and "fila 1" in d
    st.set_status("otra, semilla 2")  # the widget rewrites its own part
    QTest.keyClick(st, Qt.Key.Key_Comma)
    assert st.accessibleDescription().count("Cursores:") == 1
    assert "semilla 2" in st.accessibleDescription()


def test_zoom_keys_arrows_and_reset(cases):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from academic_core.ui.plot_magnifier import plot_magnifier

    root, st = _stem_root()
    m = plot_magnifier()
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(st, ev)  # not zoomed: arrows are left to the widget
    assert not ev.isAccepted()
    assert m.state(st).zoom == 1.0 and m.state(st).origin == (0.0, 0.0)
    QTest.keyClick(st, Qt.Key.Key_Plus)
    W, H = st.width(), st.height()
    assert m.state(st).zoom == 2.0 and m.state(st).origin == pytest.approx((W / 4, H / 4))
    ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(st, ev)  # zoomed: the magnifier takes them
    assert ev.isAccepted()
    assert m.state(st).origin[0] == pytest.approx(W / 4 + 0.1 * W / 2)
    QTest.keyClick(st, Qt.Key.Key_Up)
    assert m.state(st).origin[1] == pytest.approx(H / 4 - 0.1 * H / 2)
    assert "Lupa ×2" in st.accessibleDescription()
    QTest.keyClick(st, Qt.Key.Key_Minus)
    assert m.state(st).zoom == 1.0
    QTest.keyClick(st, Qt.Key.Key_Plus)
    QTest.keyClick(st, Qt.Key.Key_0)
    assert m.state(st).zoom == 1.0 and "Lupa" not in st.accessibleDescription()


def test_mouse_events_are_mapped_to_widget_coordinates(cases):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QWidget

    from academic_core.ui.plot_magnifier import PlotMagnifier

    got = []

    class Rec(QWidget):
        def mousePressEvent(self, ev):  # noqa: N802
            got.append((ev.position().x(), ev.position().y()))

    w = Rec(); w.resize(*SIZE)
    m = PlotMagnifier(); w.installEventFilter(m)
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, pos=QPointF(100, 60).toPoint())
    assert got[-1] == (100.0, 60.0)  # not magnified: untouched
    m.zoom(w, 4.0, (0.0, 0.0))
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, pos=QPointF(100, 60).toPoint())
    assert got[-1] == pytest.approx((25.0, 15.0))


def test_exports_show_the_magnified_view_and_follow_new_data(cases):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from academic_core.ui.plot_magnifier import plot_magnifier
    from academic_core.ui.plot_svg_export import widget_to_svg

    root, st = _stem_root()
    QTest.keyClick(st, Qt.Key.Key_Plus)
    QTest.keyClick(st, Qt.Key.Key_A)
    svg = widget_to_svg(st)
    assert "Lupa ×2" in svg and "fila 9" in svg
    before = bytes(plot_magnifier().state(st).picture.data())
    st.set_discrete_series("y", [0, 1, 2, 3], [1.0, 2.0, 3.0, 4.0])  # fewer rows
    svg = widget_to_svg(st)
    # the export re-records the widget first (no event loop ran meanwhile)
    assert bytes(plot_magnifier().state(st).picture.data()) != before
    assert "fila 9" not in svg  # cursor beyond the new data dropped
    assert plot_magnifier().state(st).cursors == [None, None]
    assert "Cursores" not in st.accessibleDescription()
    assert "Lupa ×2" in svg
