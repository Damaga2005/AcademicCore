# SPDX-License-Identifier: MIT
"""Volumen de control y balance (§9.15.3): flujos y Q/W con signo
declarado, balance dE/dt, validacion y pestana editable."""

from __future__ import annotations

import math

import pytest

from academic_core.ui import physics_lab as PL


def test_volumen_control_balance_validacion_y_render(qtbot):
    lienzo = PL.LienzoVolumenControl()
    qtbot.addWidget(lienzo)
    lienzo.resize(460, 300)
    lienzo.show()
    qtbot.wait(60)
    # 5000 - 3000 + (-500) - 1000 = 500 W
    lienzo.fijar([("entrada", 5000.0)], [("salida", 3000.0)], -500.0, 1000.0)
    mags = lienzo.magnitudes()
    assert mags["entradas_W"] == pytest.approx(5000.0)
    assert mags["salidas_W"] == pytest.approx(3000.0)
    assert mags["balance_dEdt_W"] == pytest.approx(500.0)
    # Estacionario exacto: 4000 - 3000 + 0 - 1000 = 0
    lienzo.fijar([("a", 2500.0), ("b", 1500.0)], [("c", 3000.0)], 0.0, 1000.0)
    assert lienzo.magnitudes()["balance_dEdt_W"] == 0.0
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    with pytest.raises(ValueError):
        lienzo.fijar([], [], 0.0, 0.0)
    with pytest.raises(ValueError):
        lienzo.fijar([("x", -1.0)], [], 0.0, 0.0)
    with pytest.raises(ValueError):
        lienzo.fijar([("x", 1.0)], [], math.inf, 0.0)
    with pytest.raises(ValueError):
        lienzo.fijar([("  ", 1.0)], [], 0.0, 0.0)
    lienzo.deleteLater()


def test_panel_volumen_control_preset_y_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    # Preset: 5000 de entrada, 3000 de salida, Q=-500 entra, W=1000 sale -> 500 W
    assert panel.lienzo_volumen_control.magnitudes()["balance_dEdt_W"] == pytest.approx(500.0)
    assert "balance_dEdt_W" in panel.lbl_balance_vc.text()
    panel.spin_q_vc.setValue(500.0)
    assert panel.lienzo_volumen_control.magnitudes()["balance_dEdt_W"] == pytest.approx(1500.0)
    panel.line_etiqueta_flujo_vc.setText("extra")
    panel.spin_valor_flujo_vc.setValue(500.0)
    panel.combo_tipo_flujo_vc.setCurrentText("entrada")
    panel.btn_anadir_flujo_vc.click()
    assert len(panel.lienzo_volumen_control.entradas) == 2
    assert panel.lienzo_volumen_control.magnitudes()["balance_dEdt_W"] == pytest.approx(2000.0)
    panel.tabla_flujos_vc.selectRow(panel.tabla_flujos_vc.rowCount() - 1)
    panel.btn_eliminar_flujo_vc.click()
    assert len(panel.lienzo_volumen_control.entradas) == 1
    assert panel.lienzo_volumen_control.magnitudes()["balance_dEdt_W"] == pytest.approx(1500.0)
    panel.deleteLater()