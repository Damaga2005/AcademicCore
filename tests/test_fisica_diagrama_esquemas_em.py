# SPDX-License-Identifier: MIT
"""Esquemas E/M (§9.15.3): condensador con dielectric, conductor, espira,
solenoide y fuente; magnitudes calculadas y validacion del lienzo/panel."""

from __future__ import annotations

import math

import pytest

from academic_core.ui import physics_lab as PL

MU0 = 4.0 * math.pi * 1e-7
EPS0 = 8.8541878128e-12


def test_esquemas_em_magnitudes_validacion_y_render(qtbot):
    lienzo = PL.LienzoEsquemasEM()
    qtbot.addWidget(lienzo)
    lienzo.resize(420, 280)
    lienzo.show()
    qtbot.wait(60)
    lienzo.fijar("condensador", tension_V=12.0, separacion_m=0.001, epsilon_r=4.0)
    mags = lienzo.magnitudes()
    assert mags["campo_E_V_m"] == pytest.approx(12000.0)
    assert mags["desplazamiento_D_C_m2"] == pytest.approx(EPS0 * 4.0 * 12000.0, rel=1e-9)
    lienzo.fijar("conductor", corriente_A=2.0, distancia_m=0.01)
    assert lienzo.magnitudes()["campo_B_T"] == pytest.approx(MU0 * 2.0 / (2.0 * math.pi * 0.01))
    lienzo.fijar("espira", corriente_A=2.0, radio_m=0.05)
    assert lienzo.magnitudes()["campo_B_centro_T"] == pytest.approx(MU0 * 2.0 / (2.0 * 0.05))
    lienzo.fijar("solenoide", corriente_A=2.0, vueltas_por_metro=1000.0)
    assert lienzo.magnitudes()["campo_B_interior_T"] == pytest.approx(MU0 * 1000.0 * 2.0)
    lienzo.fijar("fuente", tension_V=12.0)
    assert lienzo.magnitudes() == {"fem_V": 12.0}
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0
    with pytest.raises(ValueError):
        lienzo.fijar("imaginario")
    with pytest.raises(ValueError):
        lienzo.fijar("condensador", epsilon_r=0.5)
    with pytest.raises(ValueError):
        lienzo.fijar("conductor", corriente_A=-1.0)
    with pytest.raises(ValueError):
        lienzo.fijar("conductor", parametro_falso=1.0)
    lienzo.deleteLater()


def test_panel_esquemas_em_preset_y_edicion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert panel.lienzo_esquemas_em.tipo == "condensador"
    assert "campo_E_V_m" in panel.lbl_esquema_em.text()
    panel.combo_esquema_em.setCurrentText("solenoide")
    assert "campo_B_interior_T" in panel.lbl_esquema_em.text()
    assert panel.lienzo_esquemas_em.magnitudes()["campo_B_interior_T"] == pytest.approx(MU0 * 1000.0 * 2.0)
    panel.spin_vueltas_esq.setValue(500.0)
    assert panel.lienzo_esquemas_em.magnitudes()["campo_B_interior_T"] == pytest.approx(MU0 * 500.0 * 2.0)
    panel.combo_esquema_em.setCurrentText("conductor")
    assert panel.lienzo_esquemas_em.magnitudes()["campo_B_T"] == pytest.approx(
        MU0 * 2.0 / (2.0 * math.pi * 0.05))
    panel.deleteLater()