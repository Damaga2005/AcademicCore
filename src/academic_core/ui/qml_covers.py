# SPDX-License-Identifier: MIT
"""Miniaturas de archivos para ``AcFolderCard``: la parte de arriba de la primera página o de la foto, con esquinas redondas, y sus tres colores."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtQuick import QQuickImageProvider

from .qml_projects import _pdf, picture_of

SIZE = QSize(332, 252)          # el doble de lo que mide en pantalla
RADIUS = 20
IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg")
TEXTS = (".txt", ".md", ".docx", ".doc", ".odt", ".html", ".tex")


@dataclass
class Cover:
    image: QImage = field(default_factory=QImage)          # nula: se pinta una portada con el nombre
    colors: list[str] = field(default_factory=list)       # vacía: sin color propio


def _top(raw: bytes, name: str) -> QImage:
    """La primera página o la foto, al ancho de la miniatura."""
    if name.lower().endswith(IMAGES):
        return picture_of(raw, QSize(1600, 1600))
    opened = _pdf(raw) if name.lower().endswith(".pdf") else None
    if opened is None or not opened[0].pageCount():
        return QImage()
    pdf = opened[0]
    page = pdf.pagePointSize(0)
    if page.width() <= 0:
        return QImage()
    fit = QSize(SIZE.width(), max(1, min(4000, round(SIZE.width() * page.height() / page.width()))))
    shown = QImage(fit, QImage.Format.Format_ARGB32)
    shown.fill(Qt.GlobalColor.white)
    painter = QPainter(shown)
    painter.drawImage(0, 0, pdf.render(0, fit))
    painter.end()
    return shown


def _blank(image: QImage) -> bool:
    """Casi toda igual: un escaneado en blanco o una portada sin nada dentro de lo que se ve."""
    small = image.scaled(48, 36, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    greys = [QColor(small.pixel(x, y)).lightness() for x in range(48) for y in range(36)]
    usual = sorted(greys)[len(greys) // 2]
    return sum(abs(g - usual) > 12 for g in greys) < 0.02 * len(greys)


def cover(raw: bytes, name: str) -> Cover:
    full = _top(raw, name)
    if full.isNull():
        return Cover()
    wide = full.scaled(SIZE, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    seen = wide.copy((wide.width() - SIZE.width()) // 2, 0, SIZE.width(), SIZE.height())          # de una página, lo de arriba
    if _blank(seen):
        return Cover()
    strips = seen.scaled(3, 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    out = QImage(SIZE, QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(0, 0, SIZE.width(), SIZE.height()), RADIUS, RADIUS)
    painter.setClipPath(shape)
    painter.drawImage(0, 0, seen)
    painter.end()
    colours = [QColor(strips.pixel(x, 0)) for x in range(3)]
    grey = all(max(c.red(), c.green(), c.blue()) - min(c.red(), c.green(), c.blue()) < 24 for c in colours)
    return Cover(out, [] if grey else [c.name() for c in colours])          # una hoja de texto no da color: lo pone el tema


def tone(name: str) -> str:
    """Con qué par de colores del tema se pinta la portada de un archivo sin miniatura."""
    low = name.lower()
    return "pdf" if low.endswith(".pdf") else "image" if low.endswith(IMAGES) else "text" if low.endswith(TEXTS) else ""


class Covers(QQuickImageProvider):
    """``image://covers/<clave>``."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.made: dict[str, Cover] = {}

    @staticmethod
    def plain(title: str, name: str) -> dict:
        """Una hoja de ``AcFolderCard.sheets`` sin miniatura: la portada con su nombre y su tipo."""
        ending = name.rsplit(".", 1)[-1].upper() if "." in name else "Archivo"
        return {"title": title, "kind": ending, "tone": tone(name), "picture": "", "colors": []}

    def sheet(self, key: str, title: str, name: str, read: Callable[[], bytes]) -> dict:
        """La misma hoja con su miniatura, si se puede sacar. Solo se lee el archivo la primera vez."""
        if key not in self.made:
            self.made[key] = cover(read(), name) if name.lower().endswith((".pdf", *IMAGES)) else Cover()
        c = self.made[key]
        return self.plain(title, name) | {"picture": "" if c.image.isNull() else f"image://covers/{key}", "colors": c.colors}

    def requestImage(self, key: str, size: QSize, _wanted: QSize) -> QImage:  # noqa: N802 - Qt override
        image = self.made[key].image if key in self.made else QImage()
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image


__all__ = ["Cover", "Covers", "cover", "tone"]
