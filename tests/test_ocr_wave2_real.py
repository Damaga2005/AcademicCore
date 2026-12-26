# SPDX-License-Identifier: MIT
"""Pruebas reales de la Ola 2: OCR de tablas numéricas (Física › Datos medidos), confianza en Ctrl+K y portapapeles."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen

from academic_core.application import physics_data, table_ocr
from academic_core.infrastructure import vision
from academic_core.ui.qml_palette import PaletteBridge


def _render_tabla_medidas_png() -> bytes:
    """Dibuja una tabla de medidas reales (t vs x con pendiente 2.0) como captura limpia."""
    img = QImage(680, 380, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QPen(QColor("black"), 2))
    font = QFont("Arial")
    font.setPixelSize(30)
    p.setFont(font)

    filas = [
        ("t", "x"),
        ("1.0", "2.0"),
        ("2.0", "4.0"),
        ("3.0", "6.0"),
        ("4.0", "8.0"),
    ]
    for i, (a, b) in enumerate(filas):
        y = 70 + i * 64
        p.drawText(110, y, a)
        p.drawText(390, y, b)
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def test_table_ocr_reads_measurements_and_fits_law_in_physics_data(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    png = _render_tabla_medidas_png()
    res = table_ocr.leer_tabla_imagen(png)
    assert len(res.filas) >= 4, res
    assert res.filas[0] == ("1.0", "2.0")
    assert res.filas[-1] == ("4.0", "8.0")
    # Pasar el CSV reconocido directamente a Física › Datos medidos
    study = physics_data.study(physics_data.Ask(res.csv_texto))
    assert study.formula and study.params
    assert study.params[0].value == pytest.approx(2.0, rel=1e-6)


def test_table_ocr_fails_closed_on_blank_image(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = QImage(300, 200, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    with pytest.raises(ValueError):
        table_ocr.leer_tabla_imagen(bytes(buf.data()))


def test_palette_ocr_confidence_note_formatting():
    low = SimpleNamespace(confianza_media=72.4, estrategia="sombras_clahe", palabras_baja_confianza=("kohm", "Vout"))
    note = PaletteBridge._format_ocr_note(low)
    assert "72 %" in note and "sombras_clahe" in note and "kohm" in note

    high = SimpleNamespace(confianza_media=96.0, estrategia="limpia", palabras_baja_confianza=())
    assert PaletteBridge._format_ocr_note(high) == ""
