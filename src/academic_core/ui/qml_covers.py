# SPDX-License-Identifier: MIT
"""Miniaturas de archivos para ``AcFolderCard``: la parte de arriba de la primera página o de la foto, con esquinas redondas, y sus tres colores."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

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


def _sample_rgb(image: QImage) -> Any:
    """Matriz (36, 48, 3) uint8 de la miniatura escalada para _blank y _colours."""
    import numpy as np

    small = image.scaled(
        48, 36, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    ).convertToFormat(QImage.Format.Format_RGBA8888)
    arr = np.frombuffer(small.constBits(), dtype=np.uint8, count=36 * 48 * 4).reshape(36, 48, 4)
    return arr[:, :, :3].copy()


def _blank(image: QImage, rgb: Any = None) -> bool:
    """Casi toda igual: un escaneado en blanco o una portada sin nada dentro de lo que se ve."""
    import numpy as np

    if rgb is None:
        rgb = _sample_rgb(image)
    # QColor.lightness() == (max(r, g, b) + min(r, g, b)) // 2
    hi = rgb.max(axis=2).astype(np.int16)
    lo = rgb.min(axis=2).astype(np.int16)
    greys = (hi + lo) // 2
    usual = int(np.sort(greys.ravel())[greys.size // 2])
    return int(np.count_nonzero(np.abs(greys - usual) > 12)) < 0.02 * greys.size


def _colours(image: QImage, rgb: Any = None) -> list[str]:
    """El color de cada tercio, sin que lo aclare el papel: cada punto cuenta según lo vivo que es. Una hoja de texto no da ninguno: lo pone el tema."""
    import numpy as np

    if rgb is None:
        rgb = _sample_rgb(image)
    rgb_f = rgb.astype(np.float64)
    chroma = rgb_f.max(axis=2) - rgb_f.min(axis=2) - 20.0
    weight = np.maximum(0.0, chroma) ** 2  # (36, 48)
    # 3 tercios horizontales de 16 columnas cada uno
    sums = np.zeros((3, 4), dtype=np.float64)
    for t in range(3):
        w_t = weight[:, t * 16:(t + 1) * 16]
        r_t = rgb_f[:, t * 16:(t + 1) * 16, :]
        sums[t, :3] = (w_t[:, :, None] * r_t).sum(axis=(0, 1))
        sums[t, 3] = w_t.sum()
    total = sums.sum(axis=0)
    if total[3] < 0.02 * 48 * 36 * 60 ** 2:                 # menos de un 2 % de la hoja con color claro de ver
        return []
    parts = [s if s[3] > 0.05 * total[3] else total for s in sums]
    return [QColor(*(round(s[k] / s[3]) for k in range(3))).name() for s in parts]


def cover(raw: bytes, name: str) -> Cover:
    full = _top(raw, name)
    if full.isNull():
        return Cover()
    wide = full.scaled(SIZE, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    seen = wide.copy((wide.width() - SIZE.width()) // 2, 0, SIZE.width(), SIZE.height())          # de una página, lo de arriba
    rgb = _sample_rgb(seen)
    if _blank(seen, rgb):
        return Cover()
    out = QImage(SIZE, QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(0, 0, SIZE.width(), SIZE.height()), RADIUS, RADIUS)
    painter.setClipPath(shape)
    painter.drawImage(0, 0, seen)
    painter.end()
    return Cover(out, _colours(seen, rgb))


def tone(name: str) -> str:
    """Con qué par de colores del tema se pinta la portada de un archivo sin miniatura."""
    low = name.lower()
    return "pdf" if low.endswith(".pdf") else "image" if low.endswith(IMAGES) else "text" if low.endswith(TEXTS) else ""


class Covers(QQuickImageProvider):
    """``image://covers/<clave>``."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.made: dict[str, Cover] = {}
        self.last: dict[str, str] = {}          # de cada archivo, la última versión vista

    @staticmethod
    def plain(title: str, name: str) -> dict:
        """Una hoja de ``AcFolderCard.sheets`` sin miniatura: la portada con su nombre y su tipo."""
        ending = name.rsplit(".", 1)[-1].upper() if "." in name else "Archivo"
        return {"title": title, "kind": ending, "tone": tone(name), "picture": "", "colors": []}

    def ready(self, file_id: str, title: str, name: str) -> dict:
        """Lo que ya se tenga hecho, sin leer nada."""
        return self._dress(self.last.get(file_id, ""), title, name)

    def sheet(self, file_id: str, version: str, title: str, name: str, read: Callable[[], bytes]) -> dict:
        """La misma hoja con su miniatura, si se puede sacar. Solo se lee el archivo la primera vez."""
        key = self.last[file_id] = f"{file_id}/{version}"
        if key not in self.made:
            self.made[key] = cover(read(), name) if name.lower().endswith((".pdf", *IMAGES)) else Cover()
        return self._dress(key, title, name)

    def _dress(self, key: str, title: str, name: str) -> dict:
        c = self.made.get(key) or Cover()
        return self.plain(title, name) | {"picture": "" if c.image.isNull() else f"image://covers/{key}", "colors": c.colors}

    def requestImage(self, key: str, size: QSize, _wanted: QSize) -> QImage:  # noqa: N802 - Qt override
        image = self.made[key].image if key in self.made else QImage()
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image


__all__ = ["Cover", "Covers", "cover", "tone"]
