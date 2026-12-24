"""What assistive technology receives from the SignalsLab plots
(SIG-GAP-01, §19.7, 2026-12-18): the Qt accessibility tree (QAccessible),
which is the interface Qt's platform bridges (AT-SPI on Linux, UIA on
Windows, NSAccessibility on macOS) forward to screen readers.

Evidence:
* every plot widget of the panel exposes a non-empty, unique name and a
  description through QAccessible, is keyboard-focusable and carries the
  context actions (export SVG/PNG/CSV, value table);
* the value table exposes Table role, ColumnHeader children with the column
  names and Cell children with the displayed values, row by row;
* the XY description announces cursor read-outs and the zoomed view.

Not covered (no screen reader can run in this headless container): the
speech output of a specific screen reader (Orca, NVDA, VoiceOver) through
the platform bridge.
"""
from __future__ import annotations

import pytest

from academic_core.ui.plot_data_tables import ValueTableDialog, widget_data_table
from academic_core.ui.plot_svg_export import PLOT_ACTION_TEXTS


@pytest.fixture(scope="module")
def panel():
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.signals_lab import SignalsLabPanel

    QApplication.instance() or QApplication([])
    p = SignalsLabPanel()
    p.resize(1400, 900)
    p._run_convolution()
    p._run_radar_detection()
    return p


def _iface(w):
    from PySide6.QtGui import QAccessible

    i = QAccessible.queryAccessibleInterface(w)
    assert i is not None and i.isValid()
    return i


def test_every_plot_is_named_described_focusable_and_actionable(panel):
    from PySide6.QtGui import QAccessible

    names = []
    for w in panel.svg_export_widgets:
        i = _iface(w)
        name, desc = i.text(QAccessible.Text.Name), i.text(QAccessible.Text.Description)
        assert name.strip() and desc.strip(), type(w).__name__
        assert i.state().focusable, type(w).__name__
        assert [a.text() for a in w.actions()][-4:] == list(PLOT_ACTION_TEXTS)
        names.append(name)
    assert len(names) == len(set(names)), [n for n in names if names.count(n) > 1]


def test_value_table_tree_has_headers_and_cells(panel):
    from PySide6.QtGui import QAccessible

    w = panel.plot_stochastic_crb
    t = widget_data_table(w)
    dlg = ValueTableDialog(w)
    dlg.show()
    i = _iface(dlg.table)
    assert i.role() == QAccessible.Role.Table
    assert i.text(QAccessible.Text.Name) == dlg.table.accessibleName()
    kids = [i.child(k) for k in range(i.childCount())]
    heads = [c.text(QAccessible.Text.Name) for c in kids if c.role() == QAccessible.Role.ColumnHeader]
    assert tuple(heads) == t.columns
    cells = [c.text(QAccessible.Text.Name) for c in kids if c.role() == QAccessible.Role.Cell]
    assert len(cells) == len(t.rows) * len(t.columns)
    for r in range(len(t.rows)):
        for c in range(len(t.columns)):
            assert cells[r * len(t.columns) + c] == dlg.table.item(r, c).text()
    dlg.close()


def test_xy_description_announces_cursors_and_view(panel):
    from PySide6.QtGui import QAccessible

    w = panel.plot_radar_psd
    w.resize(560, 300)
    lo, hi = w.current_x_range()
    w.zoom_x(2.0)
    w.set_cursor(0, (lo + hi) / 2)
    d = _iface(w).text(QAccessible.Text.Description)
    assert "Cursores: A: x=" in d and "Vista x:" in d
    w.set_x_view(None)


def test_shift_f10_opens_the_plot_context_menu_like_the_menu_key():
    """Regression (found with Orca on AT-SPI): Shift+F10 on a plot did
    nothing; only the Menu key opened the context menu."""
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMenu, QVBoxLayout, QWidget
    from academic_core.ui.plot_svg_export import PLOT_ACTION_TEXTS, install_svg_export
    from academic_core.ui.stem_plots import StemPlotWidget

    QApplication.instance() or QApplication([])
    root = QWidget(); lay = QVBoxLayout(root)
    st = StemPlotWidget(); lay.addWidget(st)
    st.set_discrete_series("x[n]", [0, 1], [1.0, 0.5])
    install_svg_export(root); install_svg_export(root)  # idempotent filter
    root.show(); st.setFocus()
    seen = []

    def grab():
        m = QApplication.activePopupWidget()
        if isinstance(m, QMenu):
            seen.append([a.text() for a in m.actions()])
            m.close()
        elif len(seen) == 0 and grab.tries < 50:
            grab.tries += 1
            QTimer.singleShot(20, grab)
    grab.tries = 0
    QTimer.singleShot(20, grab)
    QTest.keyClick(st, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    assert seen == [list(PLOT_ACTION_TEXTS)]
    # plain F10 and Ctrl+F10 are not context-menu keys
    for mods in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier):
        grab.tries = 0
        QTimer.singleShot(20, grab)
        QTest.keyClick(st, Qt.Key.Key_F10, mods)
        QTest.qWait(150)
    assert len(seen) == 1
    root.close()


def test_every_tab_reachable_control_of_the_20_pages_has_a_name():
    """Regression (found with Orca + the Qt tree): 53 of 265 controls had no
    accessible name (results browsers, graph tabs, label-less spin boxes)."""
    from PySide6.QtWidgets import QApplication
    from academic_core.ui.signals_accessibility import accessible_name, tab_reachable_controls
    from academic_core.ui.signals_lab import SignalsLabPanel

    QApplication.instance() or QApplication([])
    p = SignalsLabPanel()
    assert p.tabs.count() == 20
    total, unnamed = 0, []
    for i in range(p.tabs.count()):
        for w in tab_reachable_controls(p.tabs.widget(i)):
            total += 1
            if not accessible_name(w):
                unnamed.append((p.tabs.tabText(i), type(w).__name__, w.objectName()))
    assert total >= 250  # the inventory is not trivially empty
    assert unnamed == []
    # names come from the visible labels, not invented text
    assert accessible_name(p.spin_trs_ptx) == "Potencia Tx (dBm)"
    assert p.spin_trs_ptx.parentWidget() is not None
    assert accessible_name(p.spin_dtmf_tone_dur) == "Duración de tono / pausa (ms) (1 de 2)"
    assert accessible_name(p.spin_dtmf_pause_dur) == "Duración de tono / pausa (ms) (2 de 2)"
    names = {accessible_name(w) for w in tab_reachable_controls(p.tabs.widget(12))}
    assert "Resultados — Procesos, Deteccion y Estimacion" in names
    assert "Gráficas — Procesos, Deteccion y Estimacion" in names


def test_label_becomes_buddy_and_named_controls_are_untouched():
    from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget
    from academic_core.ui.signals_accessibility import accessible_name, name_page_controls

    QApplication.instance() or QApplication([])
    page = QWidget(); lay = QVBoxLayout(page)
    l1 = QLabel("Ganancia (dB):"); s1 = QDoubleSpinBox()
    l2 = QLabel("Otro:"); s2 = QDoubleSpinBox(); s2.setAccessibleName("ya nombrado")
    s3 = QDoubleSpinBox()  # no label before it
    row = QHBoxLayout(); a = QDoubleSpinBox(); b = QDoubleSpinBox()
    l3 = QLabel("Min / max:")
    for w in (l1, s1, l2, s2, s3, l3):
        lay.addWidget(w)
    row.addWidget(a); row.addWidget(b); lay.addLayout(row)
    name_page_controls(page, "7. Página")
    assert accessible_name(s1) == "Ganancia (dB)" and l1.buddy() is s1
    assert accessible_name(s2) == "ya nombrado" and l2.buddy() is None
    assert accessible_name(s3) == ""  # never invented
    assert (accessible_name(a), accessible_name(b)) == ("Min / max (1 de 2)", "Min / max (2 de 2)")
    assert l3.buddy() is a
