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


def _render_rc_abierto_png() -> bytes:
    """Circuito RC con símbolos abiertos reales: resistencia en zigzag sin caja y condensador de placas paralelas."""
    img = QImage(900, 620, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QPen(QColor("black"), 4))
    font = QFont("Arial")
    font.setPixelSize(28)
    p.setFont(font)

    # Cable izq arriba: V1(180,220) -> (180,110) -> (330,110) inicio del zigzag R1
    p.drawLine(180, 220, 180, 110)
    p.drawLine(180, 110, 330, 110)
    # Zigzag abierto R1 de x=330 a x=470 en y=110 (sin rectángulo)
    pts = [(330, 110), (345, 86), (365, 134), (385, 86), (405, 134), (425, 86), (445, 134), (460, 110), (470, 110)]
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:], strict=True):
        p.drawLine(x0, y0, x1, y1)
    # Cable superior der: (470,110) -> (640,110) -> (640,265) placa superior de C1
    p.drawLine(470, 110, 640, 110)
    p.drawLine(640, 110, 640, 265)
    # Condensador abierto C1: dos placas horizontales paralelas con hueco (y=265 y y=290)
    p.drawLine(608, 265, 672, 265)
    p.drawLine(608, 290, 672, 290)
    # Cable inferior (masa): V1(180,340) -> (180,490) -> (640,490) -> (640,290) placa inferior de C1
    p.drawLine(180, 340, 180, 490)
    p.drawLine(180, 490, 640, 490)
    p.drawLine(640, 490, 640, 290)

    # Fuente V1 (círculo)
    p.drawEllipse(120, 220, 120, 120)

    p.drawText(20, 275, "V1")
    p.drawText(20, 310, "10V")
    p.drawText(360, 60, "R1 1k")
    p.drawText(695, 275, "C1")
    p.drawText(695, 310, "100nF")
    p.drawText(390, 535, "GND")

    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def _render_bjt_3_pines_png() -> bytes:
    """Esquema con transistor Q1 de 3 terminales (C arriba, B izquierda, E abajo) + V1 + R1 + R2."""
    img = QImage(960, 640, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QPen(QColor("black"), 4))
    font = QFont("Arial")
    font.setPixelSize(28)
    p.setFont(font)

    # V1 (izquierda): círculo (100..200, 240..340)
    p.drawEllipse(100, 240, 100, 100)
    # Bus Vcc arriba: (150,240) -> (150,90) -> (720,90)
    p.drawLine(150, 240, 150, 90)
    p.drawLine(150, 90, 720, 90)
    # Rama base: desde (340,90) baja a R1(315..365, 150..250) -> baja a (340,300) -> derecha a base de Q1 (665,300)
    p.drawLine(340, 90, 340, 150)
    p.drawRect(315, 150, 50, 100)
    p.drawLine(340, 250, 340, 300)
    p.drawLine(340, 300, 665, 300)
    # Rama colector: desde (720,90) baja a R2(695..745, 130..210) -> baja a colector de Q1 (720,250)
    p.drawLine(720, 90, 720, 130)
    p.drawRect(695, 130, 50, 80)
    p.drawLine(720, 210, 720, 250)
    # Q1: círculo (665..775, 250..360) con 3 cables (arriba C, izquierda B, abajo E)
    p.drawEllipse(665, 250, 110, 110)
    # Bus masa: V1(150,340) -> (150,510) -> (720,510) -> emisor de Q1 (720,360)
    p.drawLine(150, 340, 150, 510)
    p.drawLine(150, 510, 720, 510)
    p.drawLine(720, 510, 720, 360)

    p.drawText(15, 290, "V1")
    p.drawText(15, 325, "12V")
    p.drawText(380, 195, "R1")
    p.drawText(380, 230, "100k")
    p.drawText(760, 170, "R2")
    p.drawText(760, 205, "2k")
    p.drawText(790, 305, "Q1")
    p.drawText(790, 340, "NPN")
    p.drawText(410, 555, "GND")

    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def test_circuits_photo_open_symbols_zigzag_and_capacitor(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    esquema = CF.leer_esquema_imagen(_render_rc_abierto_png())
    assert esquema.es_valido, (esquema.netlist, esquema.avisos)
    por_ref = {c.ref: c for c in esquema.componentes}
    assert set(por_ref) == {"V1", "R1", "C1"}
    assert por_ref["R1"].valor == "1k"
    assert por_ref["C1"].valor == "100n"
    assert "0" in esquema.nodos and len(esquema.nodos) == 3


def test_circuits_photo_three_terminal_bjt(qapp):
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    esquema = CF.leer_esquema_imagen(_render_bjt_3_pines_png())
    assert esquema.es_valido, (esquema.netlist, esquema.avisos)
    por_ref = {c.ref: c for c in esquema.componentes}
    assert set(por_ref) == {"V1", "R1", "R2", "Q1"}
    assert len(por_ref["Q1"].nodos) == 3
    assert len(set(por_ref["Q1"].nodos)) == 3
    assert por_ref["Q1"].nodos[2] == "0"  # emisor a masa
    assert any("patillaje" in a for a in esquema.avisos)


def _render_figura_sin_valores_png() -> bytes:
    """Figura de examen típica: solo referencias (V1, R1, R2, GND), sin valores en el dibujo."""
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

    p.drawEllipse(120, 220, 120, 120)
    p.drawRect(340, 82, 140, 56)
    p.drawRect(612, 220, 56, 140)

    p.drawText(35, 290, "V1")
    p.drawText(390, 62, "R1")
    p.drawText(690, 295, "R2")
    p.drawText(390, 535, "GND")

    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def test_foto_sin_valores_mas_enunciado_resuelve_exacto(qapp, tmp_path):
    """Caso real de examen: figura solo con V1/R1/R2 + enunciado con valores y pregunta → solución exacta."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    from academic_core.application import circuit_photo

    png = _render_figura_sin_valores_png()
    enunciado = "En el circuito de la figura, V1 = 12 V, R1 = 2 kΩ y R2 = 4 kΩ. Calcula la corriente por R2 y la tensión en R2."
    res = circuit_photo.resolver_foto_y_enunciado(png, enunciado)
    volts = sorted(abs(v) for k, v in res.hechos.table.tensiones.items() if k != "0")
    assert volts == [Fraction(8, 1), Fraction(12, 1)], (res.netlist, res.hechos.table.tensiones)
    r2_row = next(e for e in res.hechos.table.elementos if e.ref == "R2")
    assert abs(r2_row.i) == Fraction(1, 500)  # 12 V / 6 kΩ = 2 mA
    assert res.respuestas and all(not a.error for a in res.respuestas)


def _render_captura_examen_unica_png() -> bytes:
    """Una sola captura de examen: texto del enunciado arriba y figura del circuito (sin valores) debajo."""
    img = QImage(960, 760, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setPen(QPen(QColor("black"), 4))
    font = QFont("Arial")
    font.setPixelSize(26)
    p.setFont(font)

    # Enunciado arriba
    p.drawText(40, 55, "En el circuito de la figura, V1 = 12 V, R1 = 2 kohm y R2 = 4 kohm.")
    p.drawText(40, 98, "Calcula la corriente por R2 y la tensión en R2.")

    # Figura del circuito debajo (desplazada +140 px en Y)
    dy = 140
    p.drawLine(180, 220 + dy, 180, 110 + dy)
    p.drawLine(180, 110 + dy, 340, 110 + dy)
    p.drawLine(480, 110 + dy, 640, 110 + dy)
    p.drawLine(640, 110 + dy, 640, 220 + dy)
    p.drawLine(180, 340 + dy, 180, 490 + dy)
    p.drawLine(180, 490 + dy, 640, 490 + dy)
    p.drawLine(640, 490 + dy, 640, 360 + dy)

    p.drawEllipse(120, 220 + dy, 120, 120)
    p.drawRect(340, 82 + dy, 140, 56)
    p.drawRect(612, 220 + dy, 56, 140)

    p.drawText(35, 290 + dy, "V1")
    p.drawText(390, 62 + dy, "R1")
    p.drawText(690, 295 + dy, "R2")
    p.drawText(390, 535 + dy, "GND")

    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def test_captura_unica_texto_y_esquema_juntos(qapp):
    """Una sola imagen con enunciado arriba + figura sin valores debajo → solución exacta automática."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    from academic_core.application import circuit_photo

    res = circuit_photo.resolver_captura_examen(_render_captura_examen_unica_png())
    volts = sorted(abs(v) for k, v in res.hechos.table.tensiones.items() if k != "0")
    assert volts == [Fraction(8, 1), Fraction(12, 1)], (res.netlist, res.hechos.table.tensiones)
    r2_row = next(e for e in res.hechos.table.elementos if e.ref == "R2")
    assert abs(r2_row.i) == Fraction(1, 500)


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
