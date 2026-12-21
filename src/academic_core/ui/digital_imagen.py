# SPDX-License-Identifier: MIT
"""DL-10: el esquema del editor digital en PNG y PDF (con Qt).

Los dos salen del SVG de :mod:`academic_core.ui.digital_svg` dibujado con ``QSvgRenderer``:
PNG rasterizado a ``escala`` píxeles por píxel del SVG (fondo blanco) y PDF vectorial de una
página del tamaño del dibujo (1 px del SVG = 0,75 pt). Se genera en memoria y se devuelven
los bytes; escribir el fichero es cosa de quien llama (``escribe_fichero``).
"""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QMarginsF, QRectF, QSizeF
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
)
from PySide6.QtSvg import QSvgRenderer

from academic_core.ui import textos_digital as TX
from academic_core.ui.digital_svg import esquema_svg

MAX_PIXELES = 40_000_000


def _renderizador(svg: str) -> QSvgRenderer:
    if QGuiApplication.instance() is None:      # uso sin interfaz: hace falta para las fuentes
        _renderizador.app = QGuiApplication([])
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not r.isValid():
        raise ValueError(TX.t("imagen.svg_esquema_no_valido"))
    return r


def svg_a_png(svg: str, escala: float = 2.0) -> bytes:
    r = _renderizador(svg)
    tam = r.defaultSize()
    w, h = max(1, round(tam.width() * escala)), max(1, round(tam.height() * escala))
    if w * h > MAX_PIXELES:
        raise ValueError(TX.t("imagen.imagen_demasiado_grande_pixeles", w=w, h=h))
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r.render(p, QRectF(0, 0, w, h))
    p.end()
    buf = QBuffer()
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    if not img.save(buf, "PNG"):
        raise ValueError(TX.t("imagen.no_pudo_codificar_png"))
    return bytes(buf.data())


def svg_a_pdf(svg: str, titulo: str | None = None) -> bytes:
    r = _renderizador(svg)
    tam = r.defaultSize()
    buf = QBuffer()
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    pdf = QPdfWriter(buf)
    pdf.setResolution(96)
    pdf.setTitle(TX.t("imagen.esquema") if titulo is None else titulo)
    ancho, alto = max(tam.width(), 1), max(tam.height(), 1)
    pdf.setPageLayout(QPageLayout(
        QPageSize(QSizeF(ancho * 72 / 96, alto * 72 / 96), QPageSize.Unit.Point),
        QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
    p = QPainter(pdf)
    r.render(p, QRectF(0, 0, ancho, alto))
    p.end()
    return bytes(buf.data())


def esquema_png(design, escala: float = 2.0, estilo: str = "iec") -> bytes:
    return svg_a_png(esquema_svg(design, estilo=estilo), escala)


def esquema_pdf(design, estilo: str = "iec") -> bytes:
    return svg_a_pdf(esquema_svg(design, estilo=estilo), design.name)


__all__ = ["esquema_pdf", "esquema_png", "svg_a_pdf", "svg_a_png"]
