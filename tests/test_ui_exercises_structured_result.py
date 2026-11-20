"""U-04: the Exercises result area shows a structured summary above the certified text.

The plain-text output is the compatibility surface: many suites read
``panel.output.toPlainText()`` and assert exact strings. These tests add coverage for the
NEW structured widgets and assert, in each case, that the legacy text is still produced.
Follows the ``core``/tmp_path fixture pattern of test_e01_explainable_expansion.py.
"""

from __future__ import annotations

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.ui.workspace import Metric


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


@pytest.fixture
def no_dialog(monkeypatch):
    from academic_core.ui import dialogs
    monkeypatch.setattr(dialogs, "show_message", lambda *a, **k: None)


def facts(panel):
    return dict(panel.result_facts.rows)


# --------------------------------------------------------------------------- structure

def test_structured_widgets_exist_above_output_and_output_is_unchanged(panel):
    assert panel.result_metric is not None
    assert panel.result_facts is not None
    assert panel.output is not None

    result = panel.output.parent()                      # the "Resultado" Panel
    widgets = [result.body.itemAt(i).widget() for i in range(result.body.count())]
    assert widgets.index(panel.result_metric) < widgets.index(panel.output)
    assert widgets.index(panel.result_facts) < widgets.index(panel.output)

    # compatibility surface: object name, accessible name and placeholder are byte-identical
    assert panel.output.objectName() == "Output"
    assert panel.output.accessibleName() == "Resultado"
    assert panel.output.placeholderText() == (
        "Resuelve, explica o recorre el ejercicio paso a paso para ver aquí el resultado."
    )


def test_structured_widgets_have_accessible_names(panel):
    assert "Resultado" in panel.result_metric.accessibleName()
    assert panel.result_facts.accessibleName().strip()
    assert "resultado" in panel.result_facts.accessibleName().lower()


def test_structured_starts_neutral(panel):
    assert panel.result_metric.text() == Metric.EMPTY
    assert facts(panel) == {"Digest": "—", "Estado": "Sin ejecución", "Código": "—"}
    assert panel.output.toPlainText() == ""


# --------------------------------------------------------------------------- _on_result

def test_on_result_updates_structured_and_keeps_legacy_text(panel):
    result = SimpleNamespace(text="I = 5 mA · R = 1 kohm", digest="abcdef0123456789abcdef")
    panel._on_result(result)

    legacy = panel.output.toPlainText()
    assert legacy == "I = 5 mA · R = 1 kohm\ndigest abcdef0123456789"

    assert panel.result_metric.text() == "I = 5 mA · R = 1 kohm"
    assert facts(panel)["Estado"] == "ÉXITO"
    assert facts(panel)["Digest"].startswith("abcdef0123456789")
    assert facts(panel)["Código"] == "—"


def test_on_result_shortens_long_text_in_metric(panel):
    panel._on_result(SimpleNamespace(text=" ".join(["palabra"] * 40), digest="d" * 64))
    assert "…" in panel.result_metric.text()
    assert len(panel.result_metric.text()) <= 48
    assert facts(panel)["Digest"] == "d" * 47 + "…"


# --------------------------------------------------------------------------- _on_explanation

def test_on_explanation_updates_structured_and_keeps_legacy_text(panel, core):
    view = core.explain.explain_math("derivative", "x^3")
    panel._on_explanation(view)

    legacy = panel.output.toPlainText()
    assert "Paso a paso" in legacy
    assert legacy == core.explain.text(view)

    assert view.outcome == "SUCCESS"
    assert panel.result_metric.text() == "SUCCESS"
    assert facts(panel)["Estado"] == "SUCCESS · verificación PASS"
    assert facts(panel)["Digest"] == view.digest[:47] + "…"
    assert facts(panel)["Código"] == "—"


def test_on_explanation_warning_is_reflected_without_touching_legacy_text(panel, core):
    view = core.explain.explain_math("derivative", "x^x")
    panel._on_explanation(view)

    assert panel.output.toPlainText() == core.explain.text(view)
    assert panel.state.value == "WARNING"
    assert view.outcome == "FAILED"
    assert "FAILED" in facts(panel)["Estado"]
    assert panel.result_metric.text() == "FAILED"


# --------------------------------------------------------------------------- _on_error

def test_on_error_updates_structured_and_keeps_legacy_text(panel, no_dialog):
    from academic_core.errors import ValidationError

    panel._on_error(ValidationError("bad input"))

    legacy = panel.output.toPlainText()
    assert "(código AC-VAL-001)" in legacy
    assert "El valor no es válido" in legacy          # only UI-safe fields
    assert "bad input" not in legacy                  # raw exception text never reaches the output

    assert panel.result_metric.text() == "AC-VAL-001"
    assert facts(panel)["Estado"] == "ERROR"
    assert facts(panel)["Código"] == "AC-VAL-001"
    assert facts(panel)["Digest"] == "—"
    assert panel.state.value == "ERROR"


# --------------------------------------------------------------------------- robustness / reset

def test_missing_fields_cannot_crash_the_structured_summary(panel):
    panel._show_structured(value=None, estado=None, digest=None, codigo=None)
    assert panel.result_metric.text() == "—"
    assert facts(panel) == {"Digest": "—", "Estado": "—", "Código": "—"}

    panel._show_structured(value=SimpleNamespace(), estado="", digest=123, codigo=0)
    assert panel.result_metric.text() == "namespace()"       # stringified, never a crash
    assert set(facts(panel)) == {"Digest", "Estado", "Código"}
    assert facts(panel)["Digest"] == "123"
    assert facts(panel)["Estado"] == "—"
    assert facts(panel)["Código"] == "—"


def test_reset_restores_neutral_after_an_outcome(panel):
    panel._on_result(SimpleNamespace(text="ok", digest="a" * 32))
    assert facts(panel)["Estado"] == "ÉXITO"

    panel._reset_structured()
    assert panel.result_metric.text() == Metric.EMPTY
    assert facts(panel) == {"Digest": "—", "Estado": "Sin ejecución", "Código": "—"}
    # the legacy text is deliberately not cleared by the neutral-state helper
    assert "digest aaaaaaaa" in panel.output.toPlainText()


def test_real_solve_button_feeds_both_views(qtbot, panel):
    panel.selector.setCurrentText("ohm-v")
    panel.inputs.setPlainText("I=0.005 A; R=1000 ohm")
    panel.btn_run.click()
    qtbot.waitUntil(lambda: panel.state.value != "RUNNING", timeout=20000)

    assert panel.state.value == "SUCCESS"
    assert "digest" in panel.output.toPlainText()
    assert facts(panel)["Estado"] == "ÉXITO"
    assert facts(panel)["Digest"] != "—"
    assert panel.result_metric.text() != Metric.EMPTY
