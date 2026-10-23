# SPDX-License-Identifier: MIT
"""CI-12.1: la quinta vista «Control» del panel de ingeniería.

La página `ControlPage` ya está probada en `test_circuits_ci12_ola5_ui.py`;
aquí solo se comprueba que el panel la integra como una vista más, que no se
recalcula nada y que las vistas de circuito siguen funcionando.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def _panel(qtbot, tmp_path):
    from academic_core.ui.engineering import EngineeringPanel
    panel = EngineeringPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    return panel


def test_control_view_is_the_fifth_view(qtbot, tmp_path):
    from academic_core.ui.control import ControlPage
    panel = _panel(qtbot, tmp_path)
    assert isinstance(panel.control, ControlPage)
    assert panel.control is panel.control_page
    panel.btn_view_control.click()
    assert panel.btn_view_control.isChecked()
    assert panel.view_stack.currentWidget() is panel.control


def test_control_view_does_not_need_a_circuit(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    assert not panel.project and not panel.circuit_name
    panel.btn_view_control.click()
    assert panel.view_stack.currentWidget() is panel.control


def test_circuit_views_keep_working_with_control_present(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    eng = panel.eng
    eng.create_project("Demo")
    eng.save_circuit("Demo", eng.new_circuit("Divisor"))
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)

    panel.btn_view_control.click()
    assert panel.view_stack.currentWidget() is panel.control
    panel.btn_view_components.click()
    assert panel.view_stack.currentWidget() is panel.components_table
    panel.btn_view_netlist.click()
    assert panel.view_stack.currentWidget() is panel.detail
    panel.btn_view_control.click()
    assert panel.view_stack.currentWidget() is panel.control
