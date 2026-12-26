# SPDX-License-Identifier: MIT
"""Un paso a paso, fuera de la app: animación GIF, vídeo MP4, PDF con un paso por página o una imagen por paso.

Quien lo pide solo dice cómo se pinta cada paso (``Film``); aquí se fotografía y se escribe. Todo se prepara antes de tocar el disco.
El de Circuitos es anterior y va aparte (``exporta_pasos.py``); de él son el vídeo y las comprobaciones de los ficheros.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter
from PySide6.QtWidgets import QFileDialog

from academic_core.application.circuits_archivos import escribe_fichero
from academic_core.errors import ValidationError

from . import exporta_pasos as X
from . import gif_anim, theme
from .plot_picture import png_bytes

if TYPE_CHECKING:
    import numpy as np                      # al arrancar no hace falta: lo carga quien guarda

FORMATS = {"gif": "Animación (*.gif)", "mp4": "Vídeo (*.mp4)", "pdf": "PDF (*.pdf)", "png": "Una imagen por paso (*.png)"}


@dataclass(frozen=True)
class Film:
    width: int
    height: int
    ms: tuple[int, ...]                     # lo que dura cada paso
    draw: Callable[[QPainter, int], None]   # pinta el paso k en ``width`` × ``height``
    title: str = ""

    def frame(self, k: int, scale: float = 1.0) -> QImage:
        """El paso ``k``, sobre blanco; con medidas pares, que el vídeo las necesita."""
        w, h = (2 * round(x * scale / 2) for x in (self.width, self.height))
        image = QImage(w, h, QImage.Format.Format_RGB32)
        image.fill(QColor(theme.LIGHT.card))
        painter = QPainter(image)
        try:
            painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            painter.scale(w / self.width, h / self.height)
            self.draw(painter, k)
        finally:
            painter.end()
        return image


def _array(image: QImage) -> np.ndarray:
    """Un entero 0xRRGGBB por píxel, como copia: la imagen puede irse."""
    import numpy as np

    raw = np.frombuffer(bytes(image.constBits()), dtype="<u4").reshape(image.height(), image.bytesPerLine() // 4)
    return raw[:, :image.width()] & 0xFFFFFF


def palette(frames: list[np.ndarray]) -> np.ndarray:
    """Los colores del GIF: todos si caben en 256; si no, los 40 que más salen y 216 repartidos: así ninguno queda lejos."""
    import numpy as np

    count: dict[int, int] = {}
    for f in frames:
        for c, n in zip(*(x.tolist() for x in np.unique(f, return_counts=True)), strict=True):
            count[c] = count.get(c, 0) + n
    if len(count) > 256:
        steps = range(0, 256, 51)
        return np.array([*sorted(count, key=lambda c: -count[c])[:40], *(r << 16 | g << 8 | b for r in steps for g in steps for b in steps)], dtype=np.int64)
    return np.array(sorted(count), dtype=np.int64)


def _parts(c: np.ndarray) -> np.ndarray:
    import numpy as np

    return np.stack([c >> 16 & 255, c >> 8 & 255, c & 255], axis=-1).astype(np.int64)


def _indexed(frame: np.ndarray, colors: np.ndarray) -> np.ndarray:
    import numpy as np

    own, where = np.unique(frame, return_inverse=True)
    near = np.array([int(np.argmin(((_parts(colors) - p) ** 2).sum(axis=1))) for p in _parts(own.astype(np.int64))], dtype=np.uint8)
    return near[where].reshape(frame.shape)


def gif(film: Film, scale: float = 1.0) -> bytes:
    """De cada paso, solo el rectángulo que cambia respecto al anterior."""
    import numpy as np

    frames = [_array(film.frame(k, scale)) for k in range(len(film.ms))]
    colors = palette(frames)
    tall, wide = frames[0].shape
    zones, data, before = [], [], None
    for f in frames:
        now = _indexed(f, colors)
        x0, y0, x1, y1 = 0, 0, wide, tall
        if before is not None:
            rows, cols = np.nonzero((now != before).any(axis=1))[0], np.nonzero((now != before).any(axis=0))[0]
            x0, y0, x1, y1 = (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1) if len(rows) else (0, 0, 1, 1)
        zones.append((x0, y0, x1 - x0, y1 - y0))
        data.append(now[y0:y1, x0:x1].tobytes())
        before = now
    return gif_anim.codifica(wide, tall, [tuple(map(int, c)) for c in _parts(colors)], data, film.ms, zonas=zones)


def _rgb(image: QImage) -> bytes:
    import numpy as np

    a = _array(image)
    return _parts(a).astype(np.uint8).tobytes()


def pdf(film: Film) -> bytes:
    """Una página por paso, en vectorial."""
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Landscape if film.width > film.height else QPageLayout.Orientation.Portrait, QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter))
    writer.setResolution(300)
    writer.setTitle(film.title)
    painter = QPainter(writer)
    try:
        room = QRectF(writer.pageLayout().paintRectPixels(writer.resolution()))
        k = min(room.width() / film.width, room.height() / film.height)
        for i in range(len(film.ms)):
            if i:
                writer.newPage()
            painter.save()
            painter.translate((room.width() - k * film.width) / 2, 0)
            painter.scale(k, k)
            film.draw(painter, i)
            painter.restore()
    finally:
        painter.end()
    del painter, writer
    buffer.close()
    return bytes(data)


def series(path: str | Path, n: int) -> list[Path]:
    """``x.png`` → ``x_01.png``, ``x_02.png``…"""
    path = Path(path)
    return [path.with_name(f"{path.stem}_{k:0{max(2, len(str(n)))}d}.png") for k in range(1, n + 1)]


def save(film: Film, path: str | Path, kind: str) -> list[Path]:
    """Escribe el fichero, o la serie; el diálogo de guardar ya ha preguntado por ``path``, pero no por los de la serie."""
    if kind not in FORMATS or not film.ms:
        raise ValidationError("No hay ningún paso que guardar.")
    path = Path(path)
    if path.suffix.lower() != f".{kind}":
        path = path.with_name(f"{path.name}.{kind}")
    made = series(path, len(film.ms)) if kind == "png" else [path]
    if kind == "png" and (there := [p.name for p in made if p.exists()]):
        raise ValidationError(f"Ya hay imágenes con ese nombre, como «{there[0]}». Elige otro.")
    if kind == "mp4" and X.ffmpeg() is None:
        raise ValidationError("Para el vídeo hace falta el programa ffmpeg, que no está instalado. Guárdalo como animación GIF.")
    try:
        X.comprueba_destinos(made, True)
        if kind == "mp4":
            size = film.frame(0, 4 / 3)
            X.graba_mp4((_rgb(film.frame(k, 4 / 3)) for k in range(len(film.ms))), list(film.ms), path, size.width(), size.height())
            return made
        data = [gif(film)] if kind == "gif" else [pdf(film)] if kind == "pdf" else [png_bytes(film.frame(k, 2)) for k in range(len(film.ms))]
        for p, d in zip(made, data, strict=True):
            escribe_fichero(p, d, sobrescribir=True)
    except OSError as exc:
        raise ValidationError("No se ha podido guardar ahí.") from exc
    return made


#: Lo que se apila en cada paso: ancho, alto, escala y quién lo pinta.
Block = tuple[float, float, float, Callable[[QPainter, int], None]]


def stacked(blocks: list[Block], said: Callable[[int], tuple[str, str]], ms: tuple[int, ...], title: str) -> Film:
    """Dos renglones, ``said(k)``, y debajo los dibujos, uno encima de otro."""
    wide, side, gap = 960, 20, 12

    def draw(painter: QPainter, k: int) -> None:
        head, note = (t[:1].upper() + t[1:] for t in said(k))
        words(painter, QRectF(side, 10, wide - 2 * side, 25), head, 17, theme.LIGHT.ink)
        words(painter, QRectF(side, 36, wide - 2 * side, 21), note, 13, theme.LIGHT.secondary)
        y = 66.0
        for width, height, scale, paint in blocks:
            painter.save()
            painter.translate((wide - width * scale) / 2, y)
            painter.scale(scale, scale)
            paint(painter, k)
            painter.restore()
            y += round(height * scale) + gap
    return Film(wide, 66 + sum(round(h * s) + gap for _w, h, s, _p in blocks), ms, draw, title)


def ask(name: str, kind: str) -> str:
    """Dónde se guarda, preguntando; vacío si se cancela."""
    return QFileDialog.getSaveFileName(None, "Guardar el paso a paso", f"{name}.{kind}", FORMATS[kind])[0] if kind in FORMATS else ""


def save_as(make: Callable[[], Film], path: str, kind: str) -> tuple[str, str]:
    """Lo prepara y lo guarda, con el cursor de espera; devuelve lo que se dice y, si no ha podido ser, por qué."""
    QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        made = save(make(), path, kind)
    except ValidationError as exc:
        return "", str(exc)
    finally:
        QGuiApplication.restoreOverrideCursor()
    return f"Guardado «{made[0].name}»" if len(made) == 1 else f"Guardadas {len(made)} imágenes, de «{made[0].name}» a «{made[-1].name}»", ""


def words(painter: QPainter, room: QRectF, text: str, size: int, tone: str) -> None:
    """Un renglón que acaba en puntos suspensivos si no cabe."""
    font = QFont("Inter")
    font.setPixelSize(size)
    painter.setFont(font)
    painter.setPen(QColor(tone))
    painter.drawText(room, Qt.AlignmentFlag.AlignVCenter, painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, round(room.width())))


__all__ = ["FORMATS", "Film", "ask", "gif", "palette", "pdf", "save", "save_as", "series", "stacked", "words"]
