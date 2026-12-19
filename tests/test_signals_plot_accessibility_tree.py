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
