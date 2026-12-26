# SPDX-License-Identifier: MIT
"""Pruebas reales de la Ola 3: polaridad invertida (+/-) en fuentes, anotación visual PNG sobre foto y op-amp."""

from __future__ import annotations

from fractions import Fraction

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen

from academic_core.application import circuit_desk
from academic_core.infrastructure import circuits_foto_esquema as CF
from academic_core.infrastructure import vision


def _render_fuente_invertida_png() -> bytes:
    """Divisor de tensión con fuente V1 invertida: signo '−' arriba y signo '+' abajo dentro del círculo."""
    img = QImage(900, 620, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QPen(QColor("black"), 4))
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

    # Círculo V1 (120..240, 220..340) con '−' arriba (y=252) y '+' abajo (y=308)
    p.drawEllipse(120, 220, 120, 120)
    p.drawLine(166, 252, 194, 252)  # '−' arriba
    p.drawLine(166, 308, 194, 308)  # '+' barra horizontal abajo
    p.drawLine(180, 294, 180, 322)  # '+' barra vertical abajo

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
    return bytes(buf.data())


def test_inverted_voltage_source_polarity_gives_negative_voltages(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    png = _render_fuente_invertida_png()
    esquema = CF.leer_esquema_imagen(png)
    assert esquema.es_valido, (esquema.netlist, esquema.avisos)
    assert any("invertida" in a for a in esquema.avisos)
    ans = circuit_desk.study(esquema.netlist)
    assert not ans.error
    volts = sorted(v for k, v in ans.table.tensiones.items() if k != "0")
    assert volts == [Fraction(-12, 1), Fraction(-6, 1)], (esquema.netlist, ans.table.tensiones)

    # Verificar generación de vista previa anotada en PNG
    annotated = CF.anotar_esquema_png(png, esquema)
    assert annotated.startswith(b"\x89PNG") and len(annotated) > 1000
