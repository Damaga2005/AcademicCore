# SPDX-License-Identifier: MIT
"""Enseña ``AcFolderCard`` con 0, 1 y 4 archivos, antes de ponerla en una pantalla.

    python tools/qml_folder_preview.py                       # ventana, con archivos de muestra
    python tools/qml_folder_preview.py --dark a.pdf b.png    # con los tuyos en la tercera carpeta (se leen, no se copian)
    python tools/qml_folder_preview.py --shots carpeta       # capturas en claro y oscuro, en reposo y abierta
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QMarginsF, QPoint, QPointF, QRectF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QMouseEvent, QPageSize, QPainter, QPdfWriter, QPen, QPolygonF  # noqa: E402
from PySide6.QtQuickWidgets import QQuickWidget  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from academic_core.ui import qml_base  # noqa: E402
from academic_core.ui.qml_covers import Covers  # noqa: E402


def _curve(p: QPainter, box: QRectF, f, colour: str, width: float) -> None:
    p.setPen(QPen(QColor(colour), width))
    p.drawPolyline(QPolygonF([QPointF(box.x() + box.width() * k / 240, box.center().y() - box.height() / 2 * f(k / 240)) for k in range(241)]))


def _square(t: float) -> float:
    return 0.75 * sum(math.sin(2 * math.pi * 2 * k * t) / k for k in (1, 3, 5, 7, 9))


def sample_pdf(title: str, lines: list[str], colour: str) -> bytes:
    """Una hoja de apuntes: título, texto y una gráfica."""
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pdf = QPdfWriter(buffer)
    pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    pdf.setPageMargins(QMarginsF(0, 0, 0, 0))
    pdf.setResolution(100)
    p = QPainter(pdf)
    p.fillRect(QRectF(0, 0, 827, 150), QColor(colour))
    p.setPen(QColor("white"))
    p.setFont(QFont("Inter", 30, QFont.Weight.Bold))
    p.drawText(QRectF(60, 70, 700, 70), title)
    p.setPen(QColor("#222222"))
    p.setFont(QFont("Inter", 17))
    for n, line in enumerate(lines):
        p.drawText(QRectF(60, 180 + 44 * n, 720, 44), line)
    _curve(p, QRectF(60, 400, 700, 180), _square, colour, 5)
    p.end()
    buffer.close()
    return bytes(data)


def sample_picture(kind: str) -> bytes:
    """Una pizarra o un espectrograma, dibujados aquí."""
    image = QImage(960, 720, QImage.Format.Format_RGB32)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if kind == "board":
        g = QLinearGradient(0, 0, 960, 720)
        g.setColorAt(0, QColor("#2F6B4F"))
        g.setColorAt(1, QColor("#173D2E"))
        p.fillRect(image.rect(), g)
        p.setPen(QColor("#F3F1E4"))
        p.setFont(QFont("Inter", 44))
        p.drawText(QPointF(70, 230), "y[n] = Σ x[k]·h[n−k]")
        _curve(p, QRectF(70, 290, 800, 260), lambda t: math.exp(-3 * t) * math.cos(26 * t), "#F2C94C", 9)
        _curve(p, QRectF(70, 290, 800, 260), lambda t: math.exp(-3 * t), "#F08A8A", 5)
    else:
        for x in range(0, 960, 12):
            for y in range(0, 720, 12):
                a = math.exp(-((y - 360 - 220 * math.sin(x / 150)) / 70) ** 2) + 0.7 * math.exp(-((y - 160 - 60 * math.cos(x / 90)) / 45) ** 2)
                p.fillRect(x, y, 12, 12, QColor.fromHsvF(0.78 - 0.66 * min(1.0, a), 0.85, 0.22 + 0.76 * min(1.0, a)))
    p.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def folders(covers: Covers, own: list[Path]) -> list[dict]:
    files = [(p.stem, p.name, p.read_bytes()) for p in own[:4]] or [
        ("Tema 2. Fourier", "fourier.pdf", sample_pdf("Series de Fourier", ["Toda señal periódica se puede escribir", "como suma de senos y cosenos.", "x(t) = a₀ + Σ aₖ cos(kω₀t) + bₖ sen(kω₀t)"], "#B4502A")),
        ("Final 24-25", "final.pdf", sample_pdf("Examen final", ["1. Calcula la potencia media de x(t).", "2. Dibuja el espectro de la salida.", "3. ¿Es estable el sistema?"], "#2B4C9B")),
        ("Espectrograma", "voz.png", sample_picture("spectrum")),
        ("Pizarra 12 nov", "pizarra.jpg", sample_picture("board"))]
    many = [covers.sheet(f"m{n}", "1", title, name, lambda raw=raw: raw) for n, (title, name, raw) in enumerate(files)]
    one = [covers.plain("Práctica 3. Memoria", "memoria.docx")]
    return [{"name": "Cálculo", "note": "Sin archivos", "sheets": []}, {"name": "Física", "note": "1 archivo", "sheets": one},
            {"name": "Señales y Sistemas", "note": f"{len(many)} archivos", "sheets": many}]


def build(mode: str, own: list[Path], contrast: str = "normal") -> QQuickWidget:
    widget = QQuickWidget()
    qml_base.install(widget.engine(), mode, contrast)
    covers = Covers()
    widget.engine().addImageProvider("covers", covers)
    widget.rootContext().setContextProperty("folders", folders(covers, own))
    widget.covers = covers                                             # Python no puede soltarlo antes que QML
    widget.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
    widget.resize(960, 480)
    widget.setSource(QUrl.fromLocalFile(str(qml_base.QML_DIR / "FolderPreview.qml")))
    return widget


def cards(widget: QQuickWidget) -> list:
    def walk(item):
        for child in item.childItems():
            yield child
            yield from walk(child)
    return [i for i in walk(widget.rootObject()) if i.objectName() == "folder"]


def point(widget: QQuickWidget, at: QPoint) -> None:
    """El ratón, ahí. Directo a la ventana: mover el cursor se queda en el borde de la pantalla."""
    where = QPointF(at)
    QApplication.sendEvent(widget, QMouseEvent(QEvent.Type.MouseMove, where, widget.mapToGlobal(where), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))


def main() -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("files", nargs="*", type=Path)
    ask.add_argument("--dark", action="store_true")
    ask.add_argument("--shots", type=Path)
    a = ask.parse_args()
    app = QApplication(sys.argv[:1])
    if a.shots is None:
        widget = build("dark" if a.dark else "light", a.files)
        widget.show()
        return app.exec()
    a.shots.mkdir(parents=True, exist_ok=True)
    for mode in ("light", "dark"):
        widget = build(mode, a.files)
        widget.show()
        point(widget, QPoint(4, 4))
        QTest.qWait(500)
        widget.grab().save(str(a.shots / f"{mode}-reposo.png"))
        at = cards(widget)[2].mapToScene(QPointF(110, 150)).toPoint()
        point(widget, at)
        QTest.qWait(500)
        widget.grab().save(str(a.shots / f"{mode}-abierta.png"))
        widget.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
