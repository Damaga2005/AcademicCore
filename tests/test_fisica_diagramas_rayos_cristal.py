# SPDX-License-Identifier: MIT
"""Diagramas §9.15.3 restantes: red cristalina cúbica (celda convencional)
y diagrama de rayos de lente delgada con imagen por 1/s+1/s'=1/f."""

from __future__ import annotations

import pytest

from academic_core.ui import physics_lab as PL


def test_cristal_conteos_por_estructura(qtbot):
    lienzo = PL.LienzoRedCristalina()
    qtbot.addWidget(lienzo)
    lienzo.resize(420, 300)
    lienzo.show()
    qtbot.wait(60)
    for tipo, n_atomico in (("sc", 8), ("bcc", 9), ("fcc", 14), ("diamante", 18)):
        lienzo.fijar_estructura(tipo)
        assert len(lienzo.atomos) == n_atomico, tipo
        assert lienzo.enlaces, tipo
    with pytest.raises(ValueError):
        lienzo.fijar_estructura("hcp")
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    lienzo.deleteLater()


def test_rayos_imagen_convergente_divergente_y_foco():
    lienzo = PL.LienzoRayosOptica()
    lienzo.fijar(0.30, 0.10, 0.04)
    img = lienzo.imagen()
    assert img["distancia_imagen_m"] == pytest.approx(0.15)
    assert img["aumento"] == pytest.approx(-0.5)
    assert img["altura_imagen_m"] == pytest.approx(-0.02)
    lienzo.fijar(0.30, -0.10, 0.04)  # divergente: imagen virtual
    img2 = lienzo.imagen()
    assert img2["distancia_imagen_m"] == pytest.approx(-0.075)
    assert img2["aumento"] == pytest.approx(0.25)
    lienzo.fijar(0.10, 0.10, 0.04)  # s == f: sin imagen
    assert lienzo.imagen() is None
    with pytest.raises(ValueError):
        lienzo.fijar(0.0, 0.1, 0.04)
    with pytest.raises(ValueError):
        lienzo.fijar(0.3, 0.0, 0.04)


def test_panel_cristal_y_rayos(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.combo_estructura_cristal.setCurrentText("bcc")
    assert panel.lienzo_cristal.estructura == "bcc"
    assert len(panel.lienzo_cristal.atomos) == 9
    assert "15 cm" in panel.lbl_rayos_imagen.text()  # s=0.30, f=0.10 -> s'=15 cm
    panel.spin_focal_rayos.setValue(0.30)  # f == s
    assert "sin imagen" in panel.lbl_rayos_imagen.text()
    panel.deleteLater()