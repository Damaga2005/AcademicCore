# SPDX-License-Identifier: MIT
"""CI-4 §7.9: el informe de práctica a PDF con el motor de texto de Qt.

El HTML lo hace el dominio (`salidas.render_informe(..., "html")`); aquí solo
se pagina con `QTextDocument` y se escribe con `QPdfWriter` (A4). Vive en la UI
porque es Qt; no hace falta `pdflatex`. No es el PDF del LaTeX: la tipografía
es la de Qt y las fórmulas salen como texto.
"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QFontDatabase, QPageLayout, QPageSize, QPdfWriter, QTextDocument

# Fuentes de Windows que se registran si Qt arranca sin ninguna.
_FUENTES_WINDOWS = ("arial.ttf", "arialbd.ttf", "times.ttf", "cour.ttf", "consola.ttf")


def _asegura_fuentes() -> None:
    """Garantiza que Qt tiene alguna fuente antes de pintar texto.

    Con `QT_QPA_PLATFORM=offscreen` en Windows, Qt arranca con 0 familias y
    `QTextDocument` pinta sin glifos: el PDF sale con páginas pero sin texto, y
    nada avisa. Se registran unas fuentes del sistema; si aun así no hay
    ninguna, se lanza `RuntimeError` en vez de escribir un PDF vacío.
    """
    if QFontDatabase.families():
        return
    carpeta = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for nombre in _FUENTES_WINDOWS:
        if (carpeta / nombre).is_file():
            QFontDatabase.addApplicationFont(str(carpeta / nombre))
    if not QFontDatabase.families():
        raise RuntimeError("Qt no tiene ninguna fuente disponible: el PDF saldría sin texto")


def html_a_pdf(html: str, ruta: str | Path, titulo: str = "") -> Path:
    """Escribe `html` paginado en A4 como PDF en `ruta` y la devuelve."""
    _asegura_fuentes()
    ruta = Path(ruta)
    escritor = QPdfWriter(str(ruta))
    escritor.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4),
                                       QPageLayout.Orientation.Portrait,
                                       QMarginsF(18, 18, 18, 18)))
    escritor.setResolution(150)
    escritor.setTitle(titulo)
    escritor.setCreator("AcademicCore")
    doc = QTextDocument()
    doc.setHtml(html)
    doc.print_(escritor)
    return ruta


__all__ = ["html_a_pdf"]
