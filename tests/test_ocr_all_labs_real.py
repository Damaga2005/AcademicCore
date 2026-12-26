# SPDX-License-Identifier: MIT
"""Pruebas reales de extremo a extremo con Tesseract + OpenCV sobre imágenes y PDFs escaneados en todos los laboratorios."""

from __future__ import annotations

from decimal import Decimal

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from academic_core.application import statement_ocr
from academic_core.domain.circuits.units import parse_quantity
from academic_core.infrastructure import circuits_enunciado_archivos as AR
from academic_core.infrastructure import vision


def _render_png(lineas: list[str], *, font_px: int = 34, bg: str = "#ffffff", angle: float = 0.0) -> bytes:
    img = QImage(1200, 120 + 70 * len(lineas), QImage.Format.Format_ARGB32)
    img.fill(QColor(bg))
    painter = QPainter(img)
    painter.setPen(QColor("#111111"))
    if angle:
        painter.translate(600, img.height() / 2)
        painter.rotate(angle)
        painter.translate(-600, -img.height() / 2)
    font = QFont("Arial")
    font.setPixelSize(font_px)
    painter.setFont(font)
    y = 85
    for linea in lineas:
        painter.drawText(60, y, linea)
        y += 68
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def _scanned_pdf_from_png(png: bytes) -> bytes:
    fitz = pytest.importorskip("fitz")
    doc = fitz.open()
    page = doc.new_page(width=595, height=420)
    page.insert_image(fitz.Rect(20, 40, 575, 360), stream=png)
    data = doc.tobytes()
    doc.close()
    return data


def test_vision_finds_tesseract_and_reads_small_tilted_shadowed_image(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    png = _render_png(["R1 = 10 kohm", "R2 = 20 kohm", "Vs = 12 V"], font_px=18, bg="#e4e4e4", angle=2.0)
    txt = vision.texto_documento(png, preprocesar=True)
    norm = statement_ocr.normalizar_texto_cientifico(txt)
    assert "10" in norm and "20" in norm and "12" in norm


def test_circuits_scanned_pdf_falls_back_to_ocr(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    png = _render_png(["R1 = 4.7 kohm", "R2 = 2.2 kohm", "Vs = 12 V", "Calcula Vout"])
    pdf = _scanned_pdf_from_png(png)
    borr = AR.analiza_pdf(pdf)
    datos = {d.nombre.upper(): d for d in borr.datos}
    assert "R1" in datos and "R2" in datos and "VS" in datos
    assert parse_quantity(datos["R1"].texto).to_base() == Decimal("4700")
    assert parse_quantity(datos["R2"].texto).to_base() == Decimal("2200")
    assert all(d.fuente.startswith("pdf-ocr") for d in borr.datos)


@pytest.mark.parametrize("lineas, expected_prefixes", [
    (["Pasa 45 a binario"], ("tell:digital|", "do:learn/math|say|")),
    (["Una señal de 7 kHz se muestrea a 10 kHz,", "¿qué alias aparece?"], ("tell:alias|",)),
    (["Un LED de 2 V y 20 mA se alimenta con 5 V.", "¿Qué resistencia hace falta?"], ("tell:tool|",)),
    (["Un coche parte del reposo con aceleración de 4 m/s2", "durante 5 s. ¿Qué velocidad alcanza?"], ("do:learn/physics|say|", "tell:physics|")),
    (["El triple de un número menos 5 es 16,", "¿cuál es el número?"], ("do:learn/math|say|", "tell:maths|")),
])
def test_statement_ocr_routes_all_labs_from_real_images(qapp, lineas, expected_prefixes):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    png = _render_png(lineas)
    res = statement_ocr.leer_enunciado_imagen(png)
    assert res.fuente == "ocr"
    assert res.entradas, f"OCR leyó {res.texto!r} pero no enrutó ninguna entrada"
    assert any(e.go.startswith(expected_prefixes) for e in res.entradas), (res.texto, [e.go for e in res.entradas])
