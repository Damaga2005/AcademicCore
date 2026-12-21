# SPDX-License-Identifier: MIT
"""DL-10: el informe del diseño digital en PDF (Qt, sin ``pdflatex``).

El HTML lo hace :func:`academic_core.application.digital_informe.informe`; la figura es el
PNG del esquema (``digital_imagen``), registrado como recurso del ``QTextDocument`` (Qt no
pinta SVG en línea en el texto enriquecido). A4, paginado por Qt. Las expresiones salen como
texto, no como fórmulas compuestas.
"""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QMarginsF, QUrl
from PySide6.QtGui import (
    QGuiApplication,
    QImage,
    QPageLayout,
    QPageSize,
    QPdfWriter,
    QTextDocument,
)

from academic_core.application.digital_informe import informe
from academic_core.ui import textos_digital as TX
from academic_core.ui.digital_imagen import esquema_png
from academic_core.ui.informe_pdf import _asegura_fuentes

FIGURA = "esquema.png"


def informe_pdf(diseno) -> bytes:
    if QGuiApplication.instance() is None:
        informe_pdf.app = QGuiApplication([])
    _asegura_fuentes()
    png = esquema_png(diseno, 1.0)
    img = QImage.fromData(png, "PNG")
    html = informe(diseno, "html", f'<p><img src="{FIGURA}" width="{min(img.width(), 640)}"></p>',
                   TX.mensaje)
    doc = QTextDocument()
    doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(FIGURA), img)
    doc.setHtml(html)
    buf = QBuffer()
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    pdf = QPdfWriter(buf)
    pdf.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4),
                                  QPageLayout.Orientation.Portrait, QMarginsF(18, 18, 18, 18)))
    pdf.setResolution(150)
    pdf.setTitle(TX.t("informe_pdf.informe", name=diseno.name))
    pdf.setCreator("AcademicCore")
    doc.print_(pdf)
    return bytes(buf.data())


__all__ = ["informe_pdf"]
