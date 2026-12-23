# SPDX-License-Identifier: MIT
"""Prueba real de extremo a extremo de OCR con tesseract (CI-13 §15.7)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from academic_core.domain.circuits.units import parse_quantity
from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.infrastructure import circuits_enunciado_archivos as AR


def _render_enunciado_png(lineas: list[str]) -> bytes:
    img = QImage(1100, 420, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    painter = QPainter(img)
    painter.setPen(QColor("black"))
    font = QFont("Consolas")
    font.setPixelSize(36)
    painter.setFont(font)
    y = 80
    for linea in lineas:
        painter.drawText(50, y, linea)
        y += 80
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def test_ocr_real_con_tesseract_instalado(qapp):
    if AR._busca_tesseract() is None:
        pytest.skip("tesseract no disponible en este entorno")
    png = _render_enunciado_png([
        "R1 = 4.7 kohm",
        "R2 = 2.2 kohm",
        "Vs = 12 V",
        "Calcula Vout",
    ])
    borr = AR.analiza_imagen(png)
    datos = {d.nombre.upper(): d for d in borr.datos}
    assert "R1" in datos and "R2" in datos and "VS" in datos
    assert parse_quantity(datos["R1"].texto).to_base() == Decimal("4700")
    assert parse_quantity(datos["R2"].texto).to_base() == Decimal("2200")
    assert parse_quantity(datos["VS"].texto).to_base() == Decimal("12")
    assert all(d.fuente.startswith("ocr") for d in borr.datos)


def test_ocr_real_detecta_rc_y_frecuencia(qapp):
    if AR._busca_tesseract() is None:
        pytest.skip("tesseract no disponible en este entorno")
    png = _render_enunciado_png([
        "R1 = 10 kohm",
        "C1 = 100 nF",
        "f = 1 kHz",
        "Calcula la frecuencia de corte",
    ])
    borr = AR.analiza_imagen(png)
    datos = {d.nombre.upper(): d for d in borr.datos}
    assert parse_quantity(datos["R1"].texto).to_base() == Decimal("10000")
    assert parse_quantity(datos["C1"].texto).to_base() == Decimal("1e-7")
    assert parse_quantity(datos["F"].texto).to_base() == Decimal("1000")
    assert all(d.fuente.startswith("ocr") for d in borr.datos)
