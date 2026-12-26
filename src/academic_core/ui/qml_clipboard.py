# SPDX-License-Identifier: MIT
"""Extrae una imagen PNG del portapapeles del sistema (p. ej. tras Win+Shift+S) para OCR local."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication


def clipboard_image_png() -> bytes | None:
    """Devuelve los bytes PNG de la imagen del portapapeles, o ``None`` si no hay ninguna."""
    cb = QGuiApplication.clipboard()
    if cb is None:
        return None
    img = cb.image()
    if img.isNull():
        return None
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not img.save(buf, "PNG"):
        return None
    return bytes(buf.data())


__all__ = ["clipboard_image_png"]
