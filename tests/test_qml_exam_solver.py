# SPDX-License-Identifier: MIT
"""Pruebas de pantalla QML para el resolutor unificado tipo examen (`labs/exam`, ExamSolver.qml)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures


def _wait_done(bridge, limit_ms: int = 12000) -> None:
    for _ in range(limit_ms // 20):
        QTest.qWait(20)
        if not bridge.view["busy"] and (bridge.view["hasResult"] or bridge.view["error"]):
            return
    raise AssertionError(f"ExamSolverBridge no terminó a tiempo: {bridge.view}")


@pytest.mark.parametrize("w, h, mode", [(1440, 900, "light"), (390, 844, "dark")])
def test_exam_solver_screen_loads_and_has_no_overflow(screen, w, h, mode):
    widget, _nav = screen("labs/exam", w, h, mode=mode)
    assert _all(widget, "examSolverPage")
    assert _all(widget, "examStatementInput")
    assert _all(widget, "examSolveButton")
    assert not _overflowing(_page(widget))


def test_exam_solver_runs_chained_example_and_shows_steps(screen):
    widget, _nav = screen("labs/exam", 1440, 900, mode="dark")
    bridge = widget.rootContext().contextProperty("examsolver")
    # Ejemplo 5: Aeroespacial (3 apartados encadenados: órbita -> Hohmann -> FSPL)
    bridge.useExample(5)
    _wait_done(bridge)
    v = bridge.view
    assert v["hasResult"] is True
    assert v["allSolved"] is True
    assert v["solvedCount"] == 3 and v["totalCount"] == 3
    assert len(v["parts"]) == 3
    assert any(st["isPre"] for st in v["parts"][1]["steps"])
    QTest.qWait(60)
    assert _all(widget, "examPartCard_0")
    assert _all(widget, "examPartCard_2")
    assert not _overflowing(_page(widget))


def test_exam_solver_opens_from_labs_banner_and_fails_closed(screen):
    widget, nav = screen("labs", 1440, 900, mode="light")
    assert _all(widget, "openExamSolver")
    nav.go("labs/exam")
    QTest.qWait(100)
    bridge = widget.rootContext().contextProperty("examsolver")
    bridge.solve("Calcula el color del caballo blanco de Santiago.", "circuits")
    _wait_done(bridge)
    v = bridge.view
    assert v["hasResult"] is True
    assert v["allSolved"] is False
    assert v["parts"][0]["solved"] is False
    assert v["parts"][0]["error"] != ""


def test_exam_solver_editable_netlist_re_solves_circuit(qapp):
    from academic_core.ui.qml_exam_solver import ExamSolverBridge

    bridge = ExamSolverBridge()
    bridge.setDomain("circuits")
    bridge.setText("a) Calcula las tensiones en los nodos.\nb) Calcula las corrientes de rama.")
    bridge.setNetlist("V1 1 0 12\nR1 1 2 1k\nR2 2 0 2k")
    assert bridge.view["hasFigureEditor"] is True
    bridge.reSolveWithNetlist()
    _wait_done(bridge)
    v = bridge.view
    assert v["allSolved"] is True
    assert "8 V" in v["parts"][0]["summary"]
    assert "4 mA" in v["parts"][1]["summary"]
