# SPDX-License-Identifier: MIT
"""Tests UI de los tres huecos cerrados en ControlPage (CI-12.1): Jury, constantes de error y Nichols."""

from __future__ import annotations

from PySide6.QtGui import QImage, QPainter
from PySide6.QtCore import QRectF

from academic_core.ui.control import ControlPage, pinta_nichols


def test_control_page_expone_constantes_de_error_continuas(qtbot):
    pag = ControlPage()
    qtbot.addWidget(pag)
    # L(s) = 1 / (s^2 + 3s + 2) -> Tipo 0, Kp = 1/2, Kv = 0, Ka = 0
    pag.num_edit.setText("1")
    pag.den_edit.setText("1 3 2")
    pag._leer_edits()
    assert pag.ultimo_error_constantes is not None
    assert pag.ultimo_error_constantes.system_type == 0
    assert "Tipo 0" in pag.ultimo_veredicto
    assert "K_p=" in pag.ultimo_veredicto
    assert "K_v=" in pag.ultimo_veredicto
    assert "K_a=" in pag.ultimo_veredicto


def test_control_page_expone_criterio_de_jury_en_discretizacion(qtbot):
    pag = ControlPage()
    qtbot.addWidget(pag)
    pag.num_edit.setText("1")
    pag.den_edit.setText("1 2")
    pag._leer_edits()
    assert pag.ultimo_jury is not None
    texto = pag.disc_salida.toPlainText()
    assert "Criterio de Jury" in texto
    assert "F(1)" in texto
    assert "Tabla de Jury:" in texto


def test_control_page_expone_y_pinta_carta_de_nichols(qtbot):
    pag = ControlPage()
    qtbot.addWidget(pag)
    titulos = [pag.tabs.tabText(i) for i in range(pag.tabs.count())]
    assert "Carta de Nichols" in titulos
    pag.num_edit.setText("1")
    pag.den_edit.setText("1 3 2")
    pag._leer_edits()
    assert pag.ultimo_nichols is not None
    assert len(pag.ultimo_nichols.curva) > 0
    assert "Carta de Nichols" in pag.nichols_salida.toPlainText()
    assert pag.lienzo_nichols.pintor() is not None

    img = QImage(320, 220, QImage.Format.Format_ARGB32)
    img.fill(0xFFFFFFFF)
    painter = QPainter(img)
    pinta_nichols(
        painter,
        QRectF(10, 10, 300, 200),
        curva=pag.ultimo_nichols.curva,
        m_circulos=pag.ultimo_nichols.m_circulos,
        n_circulos=pag.ultimo_nichols.n_circulos,
        critico=pag.ultimo_nichols.critico,
    )
    painter.end()
