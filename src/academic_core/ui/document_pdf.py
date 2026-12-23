"""Print a document page to PDF with Chromium (QtWebEngine), fully offline."""

from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import QEventLoop, QMarginsF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize

from academic_core import runtime

TIMEOUT_MS = 90_000


def katex_url() -> str:
    return QUrl.fromLocalFile(str(Path(str(runtime.resource_path("resources", ""))) / "katex")).toString()


def html_to_pdf(html: bytes, target: str | Path, timeout_ms: int = TIMEOUT_MS) -> None:
    """Write ``target`` (A4). Raises ``RuntimeError`` with a readable reason."""
    try:
        from PySide6.QtWebEngineCore import QWebEnginePage
    except ImportError as exc:
        raise RuntimeError("Para exportar a PDF hace falta QtWebEngine; exporta a HTML e imprímelo "
                           f"desde el navegador ({exc})") from None
    with tempfile.TemporaryDirectory(prefix="acore-pdf-") as folder:
        source = Path(folder) / "page.html"
        source.write_bytes(html)
        page = QWebEnginePage()
        loop = QEventLoop()
        result: list = []

        def done(data) -> None:
            result.append(bytes(data))
            loop.quit()

        def loaded(ok: bool) -> None:
            if not ok:
                loop.quit()
                return
            layout = QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                 QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter)
            # web fonts arrive after "loaded": give them a moment before printing
            QTimer.singleShot(400, lambda: page.printToPdf(done, layout))

        page.loadFinished.connect(loaded)
        QTimer.singleShot(timeout_ms, loop.quit)
        page.load(QUrl.fromLocalFile(str(source)))
        loop.exec()
        page.deleteLater()
    if not result or not result[0].startswith(b"%PDF"):
        raise RuntimeError("No se pudo generar el PDF")
    Path(target).write_bytes(result[0])
