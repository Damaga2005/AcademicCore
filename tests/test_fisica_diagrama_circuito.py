# SPDX-License-Identifier: MIT
"""Esquema de circuito sencillo editable (§9.15.3): componentes en lazo
con simbolos vectoriales; el calculo electrico detallado es de CircuitsLab."""

from __future__ import annotations

import pytest

from academic_core.ui import physics_lab as PL


def test_lienzo_circuito_validacion_y_render(qtbot):
    lienzo = PL.LienzoCircuitoSimple()
    qtbot.addWidget(lienzo)
    lienzo.resize(440, 300)
    lienzo.show()
    qtbot.wait(60)
    for tipo in PL.TIPOS_COMPONENTE_CIRCUITO:
        lienzo.anadir_componente(tipo, tipo.upper(), 1.0)
    assert [c[0] for c in lienzo.componentes] == list(PL.TIPOS_COMPONENTE_CIRCUITO)
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    with pytest.raises(ValueError):
        lienzo.anadir_componente("diodo_inventado", "D1", 0.7)
    lienzo.eliminar_componente(0)
    assert lienzo.componentes[0][0] == "fuente"
    lienzo.deleteLater()


def test_panel_circuito_preset_y_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    # Preset de construccion: fuente V1 9 + resistencia R1 100
    assert panel.lienzo_circuito.componentes == [
        ("fuente", "V1", 9.0), ("resistencia", "R1", 100.0)]
    panel.combo_tipo_circuito.setCurrentText("condensador")
    panel.spin_valor_circuito.setValue(4.7)
    panel.edit_etiqueta_circuito.setText("C1")
    panel.btn_anadir_componente.click()
    assert ("condensador", "C1", 4.7) in panel.lienzo_circuito.componentes
    panel.tabla_circuito.selectRow(2)
    panel.btn_eliminar_componente.click()
    assert len(panel.lienzo_circuito.componentes) == 2
    panel.deleteLater()


def test_panel_circuito_fila_invalida_se_omite(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.tabla_circuito.item(0, 0).setText("inventado")
    panel._actualizar_circuito()
    assert all(c[0] != "inventado" for c in panel.lienzo_circuito.componentes)
    assert len(panel.lienzo_circuito.componentes) == 1  # solo queda R1
    panel.deleteLater()