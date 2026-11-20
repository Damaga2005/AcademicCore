"""F15 Virtual Lab widget regression: the real "Añadir y ejecutar" button path.

Earlier F15 tests exercised ``LabService`` directly, never the widget. Two
defects hid there:

1. ``_build_definition`` used ``ExperimentDefinition`` without importing it
   (``NameError`` on every click).
2. ``_on_result`` read ``summary.run.*``, but ``LabRunSummary`` exposes the
   fields directly (``AttributeError``).

These tests click the button, let the F15 ``ServiceWorker`` run, and check
the rendered result for every supported analysis. They also check that
replay reports ``EQUIVALENT``.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QLabel

from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.ui.virtual_lab import VirtualLabPanel

CASES = [(0, "OP"), (0, "DC_SWEEP"), (1, "TRANSIENT"), (2, "AC_POINT"), (2, "AC_SWEEP")]


@pytest.fixture()
def panel(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    shown = []
    from academic_core.ui import dialogs as ui_dialogs
    monkeypatch.setattr(ui_dialogs, "show_message",
                        lambda parent, level, title, body: shown.append((level, title, body)))
    widget = VirtualLabPanel(core)
    qtbot.addWidget(widget)
    widget.dialogs = shown
    return widget


@pytest.mark.parametrize("circuit, kind", CASES)
def test_f15_vl_add_run_button_end_to_end(qtbot, panel, circuit, kind):
    panel.circuit.setCurrentIndex(circuit)
    panel.btn_new.click()
    panel.analysis.setCurrentText(kind)
    panel.btn_run.click()
    qtbot.waitUntil(lambda: panel.state.value != "RUNNING", timeout=60000)
    assert panel.state.value == "SUCCESS", (kind, panel.status.text(), panel.dialogs)
    text = panel.output.toPlainText()
    assert text.startswith("ejecución: exp-") and "estado: COMPLETED" in text and "digest: " in text
    assert panel.last_run_id and panel.dialogs == []
    panel.btn_replay.click()
    assert panel.dialogs and "resultado idéntico" in panel.dialogs[-1][2]
    assert f"repetición {panel.last_run_id}: EQUIVALENT" in panel.output.toPlainText()


def test_f15_vl_incompatible_analysis_is_unselectable(qtbot, panel):
    """H-07: incompatible analyses are absent and circuit changes update availability."""
    def names():
        return [panel.analysis.itemText(i) for i in range(panel.analysis.count())]

    panel.circuit.setCurrentIndex(0)  # divider -> only OP / DC_SWEEP are selectable
    assert names() == ["OP", "DC_SWEEP"]
    assert panel.analysis.currentText() == "OP"

    # Changing the circuit updates the selectable set and moves an out-of-date
    # selection to a valid entry, rather than producing an error dialog.
    panel.circuit.setCurrentIndex(1)  # rc-step -> only TRANSIENT
    assert names() == ["TRANSIENT"]
    assert panel.analysis.currentText() == "TRANSIENT"

    panel.circuit.setCurrentIndex(2)  # rc-ac -> AC_POINT / AC_SWEEP
    assert names() == ["AC_POINT", "AC_SWEEP"]
    assert panel.analysis.currentText() == "AC_POINT"

    panel.circuit.setCurrentIndex(0)  # back to divider -> OP again
    assert names() == ["OP", "DC_SWEEP"]
    assert panel.analysis.currentText() == "OP"
    assert panel.dialogs == []  # no error dialog on any of these selections


def test_f15_vl_defensive_valueerror_survives_for_programmatic_calls(qtbot, panel):
    """H-07: the run-time guard stays as a defensive invariant for non-UI callers."""
    panel.circuit.setCurrentIndex(0)  # divider
    panel.analysis.addItem("TRANSIENT")  # force a combination the UI never offers
    panel.analysis.setCurrentText("TRANSIENT")
    with pytest.raises(ValueError, match="necesita el circuito rc-step"):
        panel._build_definition()


def test_f15_exercise_math_syntax_caption_is_visible(qtbot, tmp_path, monkeypatch):
    """S-05: the expression syntax is a visible caption, not only a tooltip."""
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    from academic_core.ui.exercises import ExercisePanel
    panel = ExercisePanel(core)
    qtbot.addWidget(panel)
    captions = [w for w in panel.findChildren(QLabel)
                if "Productos explícitos" in w.text()]
    assert captions, "falta el rótulo visible con la sintaxis de expresiones"
    text = captions[0].text()
    assert "Productos explícitos: 2*x." in text
    assert "Funciones: sin, cos, tan, exp, log, sqrt, abs." in text
    assert captions[0].objectName() == "CardStatus"  # reuses the existing caption style
