# SPDX-License-Identifier: MIT
"""Diagrama de experimento (§9.15.3) y redes extendidas: banco lineal
editable y superceldas NxNxN de la red cristalina cúbica."""

from __future__ import annotations

import pytest

from academic_core.ui import physics_lab as PL


def test_lienzo_experimento_validacion_y_render(qtbot):
    lienzo = PL.LienzoExperimento()
    qtbot.addWidget(lienzo)
    lienzo.resize(460, 260)
    lienzo.show()
    qtbot.wait(60)
    for tipo in PL.LienzoExperimento.TIPOS:
        lienzo.anadir_elemento(tipo, tipo)
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    with pytest.raises(ValueError):
        lienzo.anadir_elemento("robot_inventado", "R2")
    lienzo.eliminar_elemento(0)
    assert len(lienzo.elementos) == len(PL.LienzoExperimento.TIPOS) - 1
    lienzo.deleteLater()


def test_cristal_supercelda_2x2x2_conteo_independiente(qtbot):
    lienzo = PL.LienzoRedCristalina()
    qtbot.addWidget(lienzo)
    lienzo.fijar_estructura("fcc", 2)
    # Oraculo independiente: enrejado fcc de la caja [0,2]^3 sin duplicados
    base = [(x, y, z) for x in (0.0, 1.0) for y in (0.0, 1.0) for z in (0.0, 1.0)] + \
        [(0.5, 0.5, 0.0), (0.5, 0.0, 0.5), (0.0, 0.5, 0.5),
         (0.5, 0.5, 1.0), (0.5, 1.0, 0.5), (1.0, 0.5, 0.5)]
    esperados = {(x + i, y + j, z + k) for (x, y, z) in base
                 for i in range(2) for j in range(2) for k in range(2)}
    assert set(lienzo.atomos) == esperados
    assert lienzo.celdas == 2
    with pytest.raises(ValueError):
        lienzo.fijar_estructura("fcc", 0)
    with pytest.raises(ValueError):
        lienzo.fijar_estructura("fcc", 5)
    lienzo.deleteLater()


def test_panel_experimento_preset_y_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert [e[0] for e in panel.lienzo_experimento.elementos] == [
        "fuente", "muestra", "detector"]
    panel.combo_tipo_experimento.setCurrentText("lente")
    panel.edit_etiqueta_experimento.setText("L1")
    panel.btn_anadir_elemento_exp.click()
    assert panel.lienzo_experimento.elementos[-1] == ("lente", "L1")
    panel.lista_experimento.setCurrentRow(0)
    panel.btn_eliminar_elemento_exp.click()
    assert panel.lienzo_experimento.elementos[0][0] == "muestra"
    panel.deleteLater()


def test_panel_cristal_supercelda_desde_spin(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    n_base = len(panel.lienzo_cristal.atomos)
    panel.spin_celdas_cristal.setValue(2.0)
    assert panel.lienzo_cristal.celdas == 2
    assert len(panel.lienzo_cristal.atomos) > n_base
    panel.deleteLater()