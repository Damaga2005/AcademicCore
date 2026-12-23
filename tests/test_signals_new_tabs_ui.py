# SPDX-License-Identifier: MIT
"""Tests Qt offscreen para las nuevas pestañas 18 (Calculadoras), 19 (Ejercicios) y 20 (Prácticas)."""

from __future__ import annotations

import pytest
from academic_core.ui.signals_lab import SignalsLabPanel


def test_signals_panel_has_20_tabs_and_new_tabs_work(qtbot):
    panel = SignalsLabPanel()
    qtbot.addWidget(panel)
    assert panel.tabs.count() == 20
    assert panel.tabs.tabText(17) == "18. Calculadoras (C1-C25) y Prototipos"
    assert panel.tabs.tabText(18) == "19. Ejercicios y Correccion"
    assert panel.tabs.tabText(19) == "20. Practicas P0-P11 e Informes"

    # Tab 18: Calculators, analog prototype + realization, flat-top + sonification
    panel._run_calculators()
    assert "C1" in panel.txt_calculators_res.toPlainText()
    panel._run_analog_prototype_demo()
    assert "VERIFICADO" in panel.txt_calculators_res.toPlainText()
    panel._run_flattop_sonify_demo()
    assert "Flat-top" in panel.txt_calculators_res.toPlainText()

    # Tab 19: Exercises + grading + solution
    panel._run_exercises()
    ex = panel._current_exercise
    assert ex is not None
    panel.edit_ex_answer.setText(str(ex.expected_answer))
    panel._grade_current_exercise()
    assert "Correcto" in panel.txt_exercises_res.toPlainText()
    panel._show_exercise_solution()
    assert "Pistas" in panel.txt_exercises_res.toPlainText()

    # Tab 20: Practices P0-P11, MATLAB code, report, signals-lab/1, P0 dim check
    panel._run_practices()
    assert "P0" in panel.txt_practices_res.toPlainText()
    panel._generate_practice_matlab()
    assert ".m" in panel.txt_practices_res.toPlainText()
    panel._generate_practice_report()
    assert "Informe de práctica" in panel.txt_practices_res.toPlainText()
    panel._export_signals_project_doc()
    assert "signals-lab/1" in panel.txt_practices_res.toPlainText()
    panel._run_p0_dimension_check()
    assert "Producto matricial válido" in panel.txt_practices_res.toPlainText()
