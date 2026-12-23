# SPDX-License-Identifier: MIT
"""Diagrama de ciclo p-V (§9.15.3): estados suministrados, procesos
clasificados (isobaro/isocoro/isotermo/adiabatico) y cierre opcional."""

from __future__ import annotations

import pytest

from academic_core.ui import physics_lab as PL


def test_clasificacion_procesos(qtbot):
    lienzo = PL.LienzoCicloPV()
    qtbot.addWidget(lienzo)
    lienzo.fijar([("1", 100000.0, 0.001), ("2", 100000.0, 0.002),
                  ("3", 200000.0, 0.001)], 1.4, True)
    assert lienzo.procesos() == ["isobara", "isoterma", "isocora"]
    lienzo.fijar([("1", 200000.0, 0.001), ("2", 100000.0, 0.002)], 1.4, False)
    assert lienzo.procesos() == ["isoterma"]  # pV: 200000*0.001 == 100000*0.002
    lienzo.deleteLater()


def test_clasificacion_adiabatica_y_validacion(qtbot):
    lienzo = PL.LienzoCicloPV()
    qtbot.addWidget(lienzo)
    lienzo.resize(420, 280)
    lienzo.show()
    qtbot.wait(60)
    # Adiabatica: p2 = p1*(V1/V2)^gamma
    p2 = 200000.0 * (0.001 / 0.002) ** 1.4
    lienzo.fijar([("1", 200000.0, 0.001), ("2", p2, 0.002)], 1.4, False)
    assert lienzo.procesos() == ["adiabatica"]
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    with pytest.raises(ValueError):
        lienzo.fijar([("1", -5.0, 0.001), ("2", 100000.0, 0.002)], 1.4, False)
    with pytest.raises(ValueError):
        lienzo.fijar([("1", 100000.0, 0.001)], 1.4, False)
    lienzo.deleteLater()


def test_panel_ciclo_preset_y_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    # Preset 1->2 isobara, 2->3 isoterma, 3->1 isocora (cerrado)
    assert panel.lienzo_ciclo.procesos() == ["isobara", "isoterma", "isocora"]
    assert "isobara" in panel.lbl_ciclo_procesos.text()
    panel.spin_p_estado.setValue(50000.0)
    panel.spin_v_estado.setValue(0.004)
    panel.btn_anadir_estado.click()
    assert len(panel.lienzo_ciclo.estados) == 4
    panel.tabla_estados.selectRow(3)
    panel.btn_eliminar_estado.click()
    assert len(panel.lienzo_ciclo.estados) == 3
    panel.deleteLater()