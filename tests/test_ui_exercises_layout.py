# SPDX-License-Identifier: MIT
"""U-10 (fixed pixel widths) + S-08 diagnostic for the Exercises panel.

U-10: the inputs/result body is a ``QSplitter`` with a *minimum* (not a fixed)
width on the inputs side and a stretchable result side. Every widget's text,
objectName, accessibleName and the U-04 structured result widgets are unchanged.

S-08 scope note: ``test_offscreen_small_window_900x600_...`` below is an
OFFSCREEN LAYOUT DIAGNOSTIC only. It does NOT verify real 125/150/200% DPI
scaling and no such verification is claimed by this module.
"""

from __future__ import annotations

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMainWindow, QSplitter


@pytest.fixture
def core(tmp_path, monkeypatch):
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    return AcademicApp(Settings.load())


@pytest.fixture
def panel(qtbot, core):
    from academic_core.ui.exercises import ExercisePanel
    p = ExercisePanel(core)
    qtbot.addWidget(p)
    return p


def facts(panel):
    return dict(panel.result_facts.rows)


# --------------------------------------------------------------------------- U-10 structure

def test_body_is_horizontal_splitter_with_two_widgets(panel):
    splitter = panel.body_splitter
    assert isinstance(splitter, QSplitter)
    assert splitter.orientation() == Qt.Orientation.Horizontal
    assert splitter.count() == 2
    assert splitter.widget(0) is not None  # inputs side
    assert splitter.widget(1) is not None  # result side
    # the result side absorbs the extra width; the inputs side does not
    # (QSplitter.setStretchFactor is implemented via the widget's size policy;
    # this PySide6 build has no stretchFactor() getter)
    assert splitter.widget(1).sizePolicy().horizontalStretch() >= 1
    # children cannot be collapsed away by dragging the handle
    assert splitter.childrenCollapsible() is False


def test_inputs_side_has_minimum_width_not_fixed(panel):
    left = panel.body_splitter.widget(0)
    # U-10: a sensible minimum replaced the fixed 400 px
    assert 280 <= left.minimumWidth() <= 320
    # setFixedWidth(400) used to make min == max == 400; now the max is unbounded
    assert left.minimumWidth() != 400
    assert left.maximumWidth() > 400


# --------------------------------------------------------------------------- unchanged result surface

def test_structured_result_and_legacy_output_survive_splitter(panel):
    result = panel.body_splitter.widget(1)
    assert panel.output.parent() is result

    widgets = [result.body.itemAt(i).widget() for i in range(result.body.count())]
    assert widgets.index(panel.result_metric) < widgets.index(panel.output)
    assert widgets.index(panel.result_facts) < widgets.index(panel.output)

    # compatibility surface: byte-identical names/placeholder, neutral summary
    assert panel.output.objectName() == "Output"
    assert panel.output.accessibleName() == "Resultado"
    assert panel.output.placeholderText() == (
        "Resuelve, explica o recorre el ejercicio paso a paso para ver aquí el resultado."
    )
    assert facts(panel) == {"Digest": "—", "Estado": "Sin ejecución", "Código": "—"}

    # legacy output plus structured summary are both still produced
    panel._on_result(SimpleNamespace(text="I = 5 mA", digest="abcdef0123456789abcdef"))
    assert "I = 5 mA" in panel.output.toPlainText()
    assert "digest abcdef0123456789" in panel.output.toPlainText()
    assert facts(panel)["Estado"] == "ÉXITO"
    assert panel.result_metric.text() == "I = 5 mA"


# --------------------------------------------------------------------------- resizing keeps both sides

def test_resize_and_set_sizes_keep_both_sides_visible(qtbot, panel):
    panel.resize(1000, 700)
    panel.show()
    qtbot.waitExposed(panel)
    QApplication.processEvents()

    splitter = panel.body_splitter
    splitter.resize(950, 600)
    left, right = splitter.widget(0), splitter.widget(1)

    # simulate the user dragging the handle to either extreme and to the middle
    for sizes in ([100, 900], [900, 100], [500, 500]):
        splitter.setSizes(sizes)
        QApplication.processEvents()
        assert left.isVisible() and right.isVisible()
        assert left.width() > 0 and right.width() > 0
        assert left.height() > 0 and right.height() > 0
        assert left.width() >= left.minimumWidth()
        assert panel.output.isVisible()
        assert panel.output.width() > 0 and panel.output.height() > 0
        assert splitter.sizes()[0] > 0 and splitter.sizes()[1] > 0


# --------------------------------------------------------------------------- S-08 diagnostic (offscreen)

def test_offscreen_small_window_900x600_keeps_both_sides_and_output_visible(qtbot, core):
    """S-08 offscreen layout diagnostic -- NOT real-DPI verification.

    Shows the panel inside a 900x600 host and checks that both splitter sides
    and the legacy output remain visible and positive-sized. This is a layout
    check against a small offscreen window only; real 125/150/200% DPI scaling
    was not verified.
    """
    from academic_core.ui.exercises import ExercisePanel

    panel = ExercisePanel(core)
    host = QMainWindow()
    host.setCentralWidget(panel)
    qtbot.addWidget(host)

    host.resize(900, 600)
    host.show()
    qtbot.waitExposed(host)
    QApplication.processEvents()

    splitter = panel.body_splitter
    left, right = splitter.widget(0), splitter.widget(1)
    assert left.isVisible() and left.width() > 0 and left.height() > 0
    assert right.isVisible() and right.width() > 0 and right.height() > 0
    assert left.width() >= left.minimumWidth()
    assert panel.output.isVisible()
    assert panel.output.width() > 0 and panel.output.height() > 0
    assert splitter.sizes()[0] > 0 and splitter.sizes()[1] > 0
