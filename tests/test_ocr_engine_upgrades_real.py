# SPDX-License-Identifier: MIT
"""Pruebas reales de las mejoras del motor OCR multi-estrategia y normalizadores de los 6 laboratorios."""

from __future__ import annotations

from fractions import Fraction

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter

from academic_core.application import circuit_desk, statement_ocr
from academic_core.infrastructure import circuits_foto_esquema as CF
from academic_core.infrastructure import vision


def _render_shadowed_photo_png(lineas: list[str]) -> bytes:
    """Simula una foto de móvil con fuerte sombra diagonal y bajo contraste sobre papel grisáceo."""
    img = QImage(1150, 140 + 70 * len(lineas), QImage.Format.Format_ARGB32)
    grad = QLinearGradient(0, 0, 1150, img.height())
    grad.setColorAt(0.0, QColor("#f2efe6"))
    grad.setColorAt(0.55, QColor("#b8b2a6"))
    grad.setColorAt(1.0, QColor("#7a756c"))
    p = QPainter(img)
    p.fillRect(img.rect(), grad)
    p.setPen(QColor("#1a1a1a"))
    font = QFont("Arial")
    font.setPixelSize(34)
    p.setFont(font)
    for i, linea in enumerate(lineas):
        p.drawText(60, 90 + i * 68, linea)
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def test_multistrategy_ocr_recovers_shadowed_photo_with_confidence(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    png = _render_shadowed_photo_png([
        "Un LED de 2 V y 20 mA se alimenta con 5 V.",
        "¿Qué resistencia hace falta?",
    ])
    res = statement_ocr.leer_enunciado_imagen(png)
    assert res.confianza_media >= 60.0
    assert res.estrategia in ("limpia", "sombras_clahe", "nitidez")
    assert res.entradas and any(e.go.startswith("tell:tool|") for e in res.entradas), (res.texto, res.confianza_media, res.estrategia)


def test_all_six_lab_ocr_normalizers():
    assert "R1 = 10 kohm" in statement_ocr.normalizar_texto_cientifico("Rl = 10 k0hm", dominio="circuitos")
    assert "RL = 50 ohm" in statement_ocr.normalizar_texto_cientifico("RL = 50 Ω", dominio="circuitos")
    assert "m/s²" in statement_ocr.normalizar_texto_cientifico("a = 9.8 m/s2", dominio="fisica")
    assert "3·10^8" in statement_ocr.normalizar_texto_cientifico("c = 3 x 10^8 m/s", dominio="fisica")
    assert "ln(x) + cos(x)" in statement_ocr.normalizar_texto_cientifico("1n(x) + c0s(x)", dominio="matematicas")
    assert "10 kHz" in statement_ocr.normalizar_texto_cientifico("IO kH2 y 30 d8", dominio="senales")
    assert "30 dB" in statement_ocr.normalizar_texto_cientifico("IO kH2 y 30 d8", dominio="senales")
    assert "0x3F" in statement_ocr.normalizar_texto_cientifico("Pasa Ox3F a binario", dominio="digital")
    assert "0b1010" in statement_ocr.normalizar_texto_cientifico("Pasa Ob1010 a decimal", dominio="digital")
    assert "dBW" in statement_ocr.normalizar_texto_cientifico("E1RP = 50 d8W y C/NO = 80 d8Hz", dominio="aero")
    assert "EIRP" in statement_ocr.normalizar_texto_cientifico("E1RP = 50 d8W y C/NO = 80 d8Hz", dominio="aero")
    assert "C/N0" in statement_ocr.normalizar_texto_cientifico("E1RP = 50 d8W y C/NO = 80 d8Hz", dominio="aero")


def test_shadowed_circuit_schematic_photo_solved_exactly(qapp):
    """Esquema de divisor con sombra diagonal en el fondo → igualado automático + solución exacta."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    from PySide6.QtGui import QPen

    img = QImage(900, 620, QImage.Format.Format_ARGB32)
    grad = QLinearGradient(0, 0, 900, 620)
    grad.setColorAt(0.0, QColor("#f5f3ec"))
    grad.setColorAt(1.0, QColor("#a5a096"))
    p = QPainter(img)
    p.fillRect(img.rect(), grad)
    p.setPen(QPen(QColor("#111111"), 4))
    font = QFont("Arial")
    font.setPixelSize(28)
    p.setFont(font)

    p.drawLine(180, 220, 180, 110)
    p.drawLine(180, 110, 340, 110)
    p.drawLine(480, 110, 640, 110)
    p.drawLine(640, 110, 640, 220)
    p.drawLine(180, 340, 180, 490)
    p.drawLine(180, 490, 640, 490)
    p.drawLine(640, 490, 640, 360)
    p.drawEllipse(120, 220, 120, 120)
    p.drawRect(340, 82, 140, 56)
    p.drawRect(612, 220, 56, 140)
    p.drawText(20, 275, "V1")
    p.drawText(20, 310, "12V")
    p.drawText(365, 62, "R1 10k")
    p.drawText(690, 285, "R2")
    p.drawText(690, 320, "10k")
    p.drawText(390, 535, "GND")
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")

    esquema = CF.leer_esquema_imagen(bytes(buf.data()))
    assert esquema.es_valido, (esquema.netlist, esquema.avisos)
    ans = circuit_desk.study(esquema.netlist)
    volts = sorted(abs(v) for k, v in ans.table.tensiones.items() if k != "0")
    assert volts == [Fraction(6, 1), Fraction(12, 1)]


def test_osd_autorotates_upside_down_180_photo(qapp):
    """Una foto tomada boca abajo (180°) se endereza sola con Tesseract OSD y se lee bien."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    from PySide6.QtGui import QTransform

    img = QImage(1150, 320, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QColor("black"))
    font = QFont("Arial")
    font.setPixelSize(34)
    p.setFont(font)
    p.drawText(60, 100, "Un LED de 2 V y 20 mA se alimenta con 5 V.")
    p.drawText(60, 180, "¿Qué resistencia hace falta para encender el LED?")
    p.end()
    rotated = img.transformed(QTransform().rotate(180))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    rotated.save(buf, "PNG")

    res = vision.texto_documento_con_confianza(bytes(buf.data()))
    assert "LED" in res.texto and "20" in res.texto, (res.texto, res.angulo_deg)


def test_clipboard_image_png_roundtrip_to_ocr(qapp):
    """Pegar una captura desde el portapapeles (simulando Win+Shift+S) devuelve PNG válido y lo resuelve OCR."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    from PySide6.QtGui import QGuiApplication

    from academic_core.ui.qml_clipboard import clipboard_image_png

    img = QImage(900, 180, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QColor("black"))
    font = QFont("Arial")
    font.setPixelSize(34)
    p.setFont(font)
    p.drawText(50, 100, "Pasa 45 a binario")
    p.end()
    QGuiApplication.clipboard().setImage(img)
    png = clipboard_image_png()
    assert png is not None and png.startswith(b"\x89PNG")
    res = statement_ocr.leer_enunciado_imagen(png)
    assert "45" in res.texto and "binario" in res.texto.lower()
