# SPDX-License-Identifier: MIT
"""Isosuperficies generales (§9.15.4): ray-casting sobre el potencial de
cargas puntuales arbitrarias, niveles por capas en Campo 3D y consulta
de punto en modo de dos cargas."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics.graficas import (
    campo_cargas_en,
    isosuperficie_potencial_cargas,
    potencial_cargas_en,
)
from academic_core.ui import physics_lab as PL

KE_LIT = 8.9875517923e9


def test_potencial_y_campo_dos_cargas_centro():
    cargas = [(1e-9, (-0.5, 0.0, 0.0)), (1e-9, (0.5, 0.0, 0.0))]
    assert potencial_cargas_en(cargas, (0.0, 0.0, 0.0)) == pytest.approx(
        2 * KE_LIT * 1e-9 / 0.5)
    _v, campo, modulo = campo_cargas_en(cargas, (0.0, 0.0, 0.0))
    assert modulo == pytest.approx(0.0, abs=1e-18)  # simetria exacta en el centro
    assert campo == pytest.approx((0.0, 0.0, 0.0), abs=1e-9)


def test_isosuperficie_una_carga_recupera_esfera():
    q = 1e-9
    radio = KE_LIT * q / 10.0
    nombre, nu, nv, pts = isosuperficie_potencial_cargas(
        [(q, (0.0, 0.0, 0.0))], 10.0, n_theta=10, n_phi=16)
    assert nombre == "equipotencial V=10 V"
    assert len(pts) == nu * nv == 170
    for p in pts:
        assert math.dist(p, (0.0, 0.0, 0.0)) == pytest.approx(radio, rel=1e-4)


def test_isosuperficie_dos_cargas_cumple_V0_en_cada_punto():
    cargas = [(1e-9, (-0.5, 0.0, 0.0)), (1e-9, (0.5, 0.0, 0.0))]
    _n, _nu, _nv, pts = isosuperficie_potencial_cargas(
        cargas, 20.0, n_theta=12, n_phi=18, n_muestras=200)
    finitos = [p for p in pts if p[0] == p[0]]
    assert len(finitos) > 100
    for p in finitos:
        assert abs(potencial_cargas_en(cargas, p) - 20.0) < 1e-4


def test_panel_modos_niveles_y_consulta(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.combo_modo_campo.setCurrentText("Dos cargas iguales")
    qtbot.wait(120)
    assert panel.vista3d.curvas == []
    assert [n for n, *_ in panel.vista3d.mallas] == ["equipotencial V=10 V"]
    panel.spin_nivel.setValue(20.0)
    panel.btn_anadir_nivel.click()
    assert len(panel.vista3d.mallas) == 2
    assert panel.lista_niveles.count() == 2
    panel.lista_niveles.setCurrentRow(1)
    panel.btn_quitar_nivel.click()
    assert len(panel.vista3d.mallas) == 1
    # Consulta en el centro (carga por defecto 10 nC, separacion 1 m)
    panel.spin_punto_x.setValue(0.0)
    panel.spin_punto_y.setValue(0.0)
    panel.spin_punto_z.setValue(0.0)
    panel._consultar_punto_campo()
    esperado = 2 * KE_LIT * 10e-9 / 0.5
    assert f"V={esperado:.6g} V" in panel.lbl_punto_campo.text()
    panel.deleteLater()