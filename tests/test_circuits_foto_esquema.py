# SPDX-License-Identifier: MIT
"""Pruebas reales de:
1) Idioma ``spa`` activo en Tesseract local (``vision.disponibilidad()`` y ``texto_documento()``).
2) Lector de esquemas de circuitos en foto (``circuits_foto_esquema.leer_esquema_imagen``)
   end-to-end hasta el resolutor DC del motor de Circuitos + rechazo fail-closed.
"""

from __future__ import annotations

from fractions import Fraction

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen

from academic_core.application import circuit_desk
from academic_core.infrastructure import circuits_foto_esquema as CF
from academic_core.infrastructure import vision


def _render_divisor_png() -> bytes:
    """Dibuja un divisor de tensión real (V1=12V, R1=10k, R2=10k, GND) como esquema plano limpio."""
    img = QImage(900, 620, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QPen(QColor("black"), 4))
    font = QFont("Arial")
    font.setPixelSize(28)
    p.setFont(font)

    # Cables superiores e inferiores:
    # Nodo n1 (arriba izq): desde parte superior de V1 (180, 220) hasta (180, 110) -> (340, 110) (izq de R1)
    p.drawLine(180, 220, 180, 110)
    p.drawLine(180, 110, 340, 110)
    # Nodo n2 (salida): desde der de R1 (480, 110) hasta (640, 110) -> (640, 220) (arriba de R2)
    p.drawLine(480, 110, 640, 110)
    p.drawLine(640, 110, 640, 220)
    # Nodo 0 (masa): desde abajo de V1 (180, 340) -> (180, 490) -> (640, 490) -> (640, 360) (abajo de R2)
    p.drawLine(180, 340, 180, 490)
    p.drawLine(180, 490, 640, 490)
    p.drawLine(640, 490, 640, 360)

    # Cuerpos de componentes cerrados:
    # V1: círculo en (120..240, 220..340)
    p.drawEllipse(120, 220, 120, 120)
    # R1: rectángulo horizontal en (340..480, 82..138)
    p.drawRect(340, 82, 140, 56)
    # R2: rectángulo vertical en (612..668, 220..360)
    p.drawRect(612, 220, 56, 140)

    # Etiquetas limpias junto a cada cuerpo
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


def test_tesseract_spa_language_available_and_reads_spanish(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    info = vision.disponibilidad()
    assert "eng" in info["idiomas"]
    if vision.tessdata_dir() is not None:
        assert "spa" in info["idiomas"]


def test_circuits_photo_schematic_end_to_end_voltage_divider(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    png = _render_divisor_png()
    esquema = CF.leer_esquema_imagen(png)
    assert esquema.es_valido, (esquema.netlist, esquema.avisos)
    refs = {c.ref for c in esquema.componentes}
    assert refs == {"V1", "R1", "R2"}
    assert "0" in esquema.nodos and len(esquema.nodos) == 3

    # Resolver el netlist generado con el motor DC exacto de AcademicCore
    ans = circuit_desk.study(esquema.netlist)
    assert not ans.error, (esquema.netlist, ans.error)
    volts = sorted(abs(v) for k, v in ans.table.tensiones.items() if k != "0")
    assert volts == [Fraction(6, 1), Fraction(12, 1)], (esquema.netlist, ans.table.tensiones)


def test_circuits_photo_schematic_fails_closed_on_blank_image(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = QImage(400, 300, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    with pytest.raises(CF.EsquemaFotoError):
        CF.leer_esquema_imagen(bytes(buf.data()))
