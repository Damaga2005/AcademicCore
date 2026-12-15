# SPDX-License-Identifier: MIT
"""Selección por clic en Campo 3D (§9.72): clic sin arrastre selecciona
el vértice visible más cercano (snap declarado); el arrastre rota."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt

from academic_core.domain.circuits.physics.graficas import malla_esfera_equipotencial
from academic_core.ui import physics_lab as PL

KE_LIT = 8.9875517923e9


def _proyeccion(vista, pt):
    los, his = vista._marco()
    centro = [(a + b) / 2 for a, b in zip(los, his)]
    radio = max([b - a for a, b in zip(los, his)] + [1e-9]) / 2
    escala = min(vista.width(), vista.height() - 30) / 2 / max(radio, 1e-9) * 0.85
    ox, oy = vista.width() / 2, 30 + (vista.height() - 30) / 2
    sx, sy, _ = vista._proyecta(pt, centro, radio, escala, ox, oy)
    return sx, sy


def test_clic_selecciona_vertice_mas_cercano(qtbot):
    vista = PL.VistaCampo3DConClic("prueba")
    qtbot.addWidget(vista)
    vista.resize(420, 340)
    vista.set_datos([], [malla_esfera_equipotencial(2.0, n_lat=8, n_lon=12)])
    vista.show()
    qtbot.wait(80)
    capturado = []
    vista.al_seleccionar_punto = capturado.append
    objetivo = vista.mallas[0][3][20]
    sx, sy = _proyeccion(vista, objetivo)
    qtbot.mouseClick(vista, Qt.MouseButton.LeftButton,
                     pos=QPoint(int(round(sx)), int(round(sy))))
    assert len(capturado) == 1
    assert capturado[0] == pytest.approx(objetivo)
    vista.deleteLater()


def test_arrastre_rota_y_no_selecciona(qtbot):
    vista = PL.VistaCampo3DConClic("prueba")
    qtbot.addWidget(vista)
    vista.resize(420, 340)
    vista.set_datos([], [malla_esfera_equipotencial(2.0, n_lat=8, n_lon=12)])
    vista.show()
    qtbot.wait(80)
    capturado = []
    vista.al_seleccionar_punto = capturado.append
    yaw0 = vista.yaw
    centro = QPoint(vista.width() // 2, vista.height() // 2)
    qtbot.mousePress(vista, Qt.MouseButton.LeftButton, pos=centro)
    qtbot.mouseMove(vista, QPoint(centro.x() + 80, centro.y()))
    qtbot.mouseRelease(vista, Qt.MouseButton.LeftButton,
                       pos=QPoint(centro.x() + 80, centro.y()))
    assert capturado == []
    assert vista.yaw != yaw0
    vista.deleteLater()


def test_panel_integra_seleccion_con_consulta(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert isinstance(panel.vista3d, PL.VistaCampo3DConClic)
    panel._seleccionar_punto_campo3d((1.5, 0.0, 0.0))
    assert panel.spin_punto_x.value() == pytest.approx(1.5)
    esperado = KE_LIT * 10e-9 / 1.5  # V a 1.5 m de la carga por defecto (10 nC)
    assert f"V={esperado:.6g} V" in panel.lbl_punto_campo.text()
    panel.deleteLater()