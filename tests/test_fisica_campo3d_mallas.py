# SPDX-License-Identifier: MIT
"""Mallas equipotenciales 3D (PHY-VIS-003): esferas V=cte de la carga
puntual en dominio y en la escena Campo 3D de la UI (PlotView3D.mallas)."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics.graficas import (
    malla_esfera_equipotencial,
    mallas_equipotenciales_carga,
)
from academic_core.ui import physics_lab as PL


def test_malla_esfera_geometria_y_costura():
    nombre, nu, nv, pts = malla_esfera_equipotencial(2.0, n_lat=6, n_lon=8,
                                                     centro=(1.0, 0.0, -1.0))
    assert nombre == "equipotencial r=2 m"
    assert len(pts) == nu * nv == 48
    for p in pts:
        assert math.dist(p, (1.0, 0.0, -1.0)) == pytest.approx(2.0)
    # Costura cerrada: primer y último meridiano de cada fila coinciden
    for i in range(nu):
        assert pts[i * nv] == pytest.approx(pts[i * nv + nv - 1])
    with pytest.raises(ValueError):
        malla_esfera_equipotencial(0.0)
    with pytest.raises(ValueError):
        malla_esfera_equipotencial(1.0, n_lat=1)


def test_mallas_carga_radios_y_cero():
    mallas = mallas_equipotenciales_carga(-2e-9)
    assert [m[0] for m in mallas] == [
        "equipotencial r=1.5 m", "equipotencial r=3 m",
        "equipotencial r=4.5 m"]
    for (nombre, _nu, _nv, pts), radio in zip(mallas, (1.5, 3.0, 4.5)):
        assert all(math.dist(p, (0.0, 0.0, 0.0)) == pytest.approx(radio)
                   for p in pts)
    assert mallas_equipotenciales_carga(0.0) == ()


def test_escena_campo3d_incluye_mallas(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.resize(1000, 720)
    panel.show()
    qtbot.wait(80)
    assert len(panel.vista3d.mallas) == 3
    assert all(n.startswith("equipotencial") for n, *_ in panel.vista3d.mallas)
    assert "equipotenciales" in panel.lbl_campo_desc.text()
    # El renderizador de mallas produce un pixmap no vacío sin fallos
    pix = panel.vista3d.grab()
    assert not pix.isNull() and pix.width() > 0
    panel.spin_carga.setValue(0.0)
    assert panel.vista3d.mallas == [] and panel.vista3d.curvas == []
    panel.spin_carga.setValue(-5.0)
    assert len(panel.vista3d.mallas) == 3
    assert "entrante" in panel.lbl_campo_desc.text()
    panel.deleteLater()