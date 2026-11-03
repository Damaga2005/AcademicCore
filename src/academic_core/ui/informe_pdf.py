# SPDX-License-Identifier: MIT
"""CI-4 §7.9: el informe de práctica a PDF con el motor de texto de Qt.

El HTML lo hace el dominio (`salidas.render_informe(..., "html")`); aquí solo
se pagina con `QTextDocument` y se escribe con `QPdfWriter` (A4). Vive en la UI
porque es Qt; no hace falta `pdflatex`. No es el PDF del LaTeX: la tipografía
es la de Qt y las fórmulas salen como texto.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument


def html_a_pdf(html: str, ruta: str | Path, titulo: str = "") -> Path:
    """Escribe `html` paginado en A4 como PDF en `ruta` y la devuelve."""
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
