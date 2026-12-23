# SPDX-License-Identifier: MIT
"""Diagramas §9.15.3 editables: secciones por capas y niveles de energía
con transiciones (lienzo vectorial + pestañas Secciones/Niveles)."""

from __future__ import annotations

import pytest

from academic_core.ui import physics_lab as PL


def test_lienzo_secciones_validacion_y_render(qtbot):
    lienzo = PL.LienzoSeccionCapas()
    qtbot.addWidget(lienzo)
    lienzo.resize(420, 280)
    lienzo.show()
    qtbot.wait(60)
    with pytest.raises(ValueError):
        lienzo.anadir_capa("X", 0.0)
    lienzo.anadir_capa("SiO2", 1.0)
    lienzo.anadir_capa("Si", 5.0)
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    lienzo.eliminar_capa(0)
    assert lienzo.capas == [("Si", 5.0)]
    lienzo.deleteLater()


def test_lienzo_niveles_validacion_remapeo_y_render(qtbot):
    lienzo = PL.LienzoNivelesEnergia()
    qtbot.addWidget(lienzo)
    lienzo.resize(420, 280)
    lienzo.show()
    qtbot.wait(60)
    for e in (-13.6, -3.4, -1.5):
        lienzo.anadir_nivel(e)
    with pytest.raises(ValueError):
        lienzo.anadir_transicion(0, 0)
    with pytest.raises(ValueError):
        lienzo.anadir_transicion(0, 7)
    lienzo.anadir_transicion(0, 2)
    lienzo.anadir_transicion(1, 2)
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    lienzo.eliminar_nivel(0)  # cae (0,2); (1,2) se remapea a (0,1)
    assert lienzo.niveles == [-3.4, -1.5]
    assert lienzo.transiciones == [(0, 1)]
    lienzo.deleteLater()


def test_panel_secciones_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert panel.lienzo_seccion.capas[0][0] == "SiO2"  # preset de construcción
    panel.edit_nombre_capa.setText("Al2O3")
    panel.spin_espesor_capa.setValue(2.0)
    panel.btn_anadir_capa.click()
    assert ("Al2O3", 2.0) in panel.lienzo_seccion.capas
    n_antes = len(panel.lienzo_seccion.capas)
    panel.tabla_capas.selectRow(n_antes - 1)
    panel.btn_eliminar_capa.click()
    assert len(panel.lienzo_seccion.capas) == n_antes - 1
    assert ("Al2O3", 2.0) not in panel.lienzo_seccion.capas
    panel.deleteLater()


def test_panel_niveles_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert panel.lienzo_niveles.niveles == [-3.4, -1.5]  # preset
    panel.spin_nivel_energia.setValue(0.0)
    panel.btn_anadir_nivel_energia.click()
    assert panel.lienzo_niveles.niveles[-1] == 0.0
    assert panel.combo_trans_desde.count() == 3
    panel.combo_trans_desde.setCurrentIndex(0)
    panel.combo_trans_hasta.setCurrentIndex(2)
    panel.btn_anadir_transicion.click()
    assert panel.lienzo_niveles.transiciones == [(0, 2)]
    panel.lista_niveles_e.setCurrentRow(0)
    panel.btn_eliminar_nivel_energia.click()
    assert panel.lienzo_niveles.niveles == [-1.5, 0.0]
    assert panel.lienzo_niveles.transiciones == []  # la (0,2) quedó eliminada con su nivel
    panel.deleteLater()