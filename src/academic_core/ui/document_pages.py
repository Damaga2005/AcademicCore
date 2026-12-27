# SPDX-License-Identifier: MIT
"""Un documento en páginas A4, iguales en la vista previa y en el PDF. Sin navegador: texto con ``QTextDocument`` y las
fórmulas con ``ui/formula.py``; la que no se entiende sale como se escribió."""

from __future__ import annotations

from collections.abc import Callable
from html import escape

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QRectF, QSizeF, Qt, QUrl
from PySide6.QtGui import (
    QAbstractTextDocumentLayout, QColor, QFont, QImage, QPageLayout, QPageSize, QPainter, QPalette, QPdfWriter, QTextBlockFormat,
    QTextCursor, QTextDocument, QTextFormat, QTextFrameFormat, QTextLength, QTextTable,
)

from academic_core.application.documents import html_of

from .formula import layout
from .theme import PAPER_INK as INK, PAPER_LINK, PAPER_RULE as RULE, PAPER_SHADE, PAPER_SOFT as SOFT

WIDTH, HEIGHT = 794, 1123          # A4 a 96 puntos por pulgada
MARGIN, FOOT = 76, 40
SHARP = 4                          # puntos de fórmula por punto de página: 384 por pulgada en el papel
BODY, LEAD = 15, 135
_CSS = f"""
h1 {{ font-size: 27px; font-weight: 600; margin-top: 0; margin-bottom: 14px; }}
h2 {{ font-size: 20px; font-weight: 600; margin-top: 20px; margin-bottom: 8px; }}
h3 {{ font-size: 17px; font-weight: 600; margin-top: 16px; margin-bottom: 6px; }}
h4, h5, h6 {{ font-size: 15px; font-weight: 600; margin-top: 12px; margin-bottom: 4px; }}
p {{ margin-top: 0; margin-bottom: 9px; }}
pre, code {{ font-family: 'Consolas', 'DejaVu Sans Mono', monospace; font-size: 13px; }}
pre {{ background-color: {PAPER_SHADE}; margin-top: 0; margin-bottom: 9px; }}
blockquote {{ color: {SOFT}; margin-left: 24px; margin-right: 24px; }}
a {{ color: {PAPER_LINK}; }}
th {{ font-weight: 600; background-color: {PAPER_SHADE}; }}
"""


class DocumentPages:
    def __init__(self, doc, images: Callable[[str], bytes | None]) -> None:
        self._formulas = 0
        self.text = QTextDocument()
        self.text.setDocumentMargin(0)
        font = QFont()
        font.setFamilies(["Segoe UI", "Inter", "Noto Sans", "DejaVu Sans"])
        font.setPixelSize(BODY)
        self.text.setDefaultFont(font)
        self.text.setDefaultStyleSheet(_CSS)
        self.text.setPageSize(QSizeF(WIDTH - 2 * MARGIN, HEIGHT - 2 * MARGIN))
        self._add_pictures(doc.children, images)
        self.text.setHtml(html_of(doc, equation=self._formula))
        self._finish()
        self._keep_titles()
        self.count = max(1, self.text.pageCount())
        self.title = doc.meta.title

    def _keep(self, name: str, image: QImage) -> None:
        self.text.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), image)

    def _formula(self, attrs: dict) -> str:
        source, display = attrs["source"], bool(attrs.get("display"))
        try:
            drawn = layout(source, BODY * (1.25 if display else 1.1), WIDTH - 2 * MARGIN - 20)
        except ValueError:
            return f"<code>{escape(source)}</code>"
        w, h = max(1, round(drawn.width + 2)), max(1, round(drawn.height + 2))
        image = QImage(w * SHARP, h * SHARP, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        try:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
            p.scale(SHARP, SHARP)
            p.translate(1, 1)
            drawn.paint(p, QColor(INK))
        finally:
            p.end()
        self._formulas += 1
        name = f"formula:{self._formulas}"
        self._keep(name, image)
        return f'<img src="{name}" width="{w}" height="{h}" style="vertical-align: middle"/>'

    def _add_pictures(self, nodes, images) -> None:
        """Las imágenes, a lo ancho de la página como mucho; la que falta deja su nombre en un recuadro."""
        for n in nodes:
            if n.kind == "image" and (ref := n.attrs.get("blob_ref") or n.attrs.get("title") or ""):
                data = images(ref) if ref.startswith("cas:") else None
                image = QImage.fromData(data) if data else QImage()
                self._keep(ref, _missing(n.attrs.get("alt") or "imagen") if image.isNull() else image)
            self._add_pictures(n.children, images)

    def _finish(self) -> None:
        """Lo que el HTML de Qt no sabe: interlineado, tablas con raya fina e imágenes que quepan."""
        room = WIDTH - 2 * MARGIN
        block = self.text.begin()
        while block.isValid():
            cursor = QTextCursor(block)
            fmt = QTextBlockFormat()
            pieces, sizes, centred = [], [], True
            it = block.begin()
            while not it.atEnd():
                piece = it.fragment()
                form = piece.charFormat()
                if form.isImageFormat():
                    pieces.append((piece.position(), piece.length(), form.toImageFormat()))
                elif piece.text().strip():
                    centred = False
                it += 1
            for at, long, form in pieces:
                name = form.name()
                if not name.startswith("formula:"):
                    image = self.text.resource(QTextDocument.ResourceType.ImageResource, QUrl(name))
                    own_w, own_h = (image.width(), image.height()) if isinstance(image, QImage) else (0, 0)
                    w, h = form.width(), form.height()
                    if not (w and h) and own_w and own_h:       # con una sola medida, la otra guarda la proporción
                        w, h = (w, w * own_h / own_w) if w else (h * own_w / own_h, h) if h else (own_w, own_h)
                    shrink = min(1.0, room / w, (HEIGHT - 2 * MARGIN - 40) / h) if w and h else 1.0
                    form.setWidth(w * shrink)
                    form.setHeight(h * shrink)
                    pick = QTextCursor(self.text)
                    pick.setPosition(at)
                    pick.setPosition(at + long, QTextCursor.MoveMode.KeepAnchor)
                    pick.setCharFormat(form)
                sizes.append(form.height())
            if pieces and centred and block.textList() is None and cursor.currentTable() is None:
                fmt.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            elif not sizes and not block.blockFormat().hasProperty(QTextFormat.Property.BlockNonBreakableLines):
                fmt.setLineHeight(LEAD, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            if block.blockFormat().nonBreakableLines():         # un renglón de código más largo que la página se cortaba
                fmt.setNonBreakableLines(False)
            if block.textList() is not None:
                fmt.setBottomMargin(3)
            cursor.mergeBlockFormat(fmt)
            block = block.next()
        for frame in self.text.rootFrame().childFrames():
            if isinstance(frame, QTextTable):
                fmt = frame.format()
                fmt.setBorder(1)
                fmt.setBorderCollapse(True)
                fmt.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
                fmt.setBorderBrush(QColor(RULE))
                fmt.setCellPadding(5)
                fmt.setCellSpacing(0)
                fmt.setTopMargin(4)
                fmt.setBottomMargin(0)          # el hueco lo pone lo que sigue: si no cabe al pie, Qt repite la cabecera sola en la otra hoja
                after = frame.lastCursorPosition().block().next()
                if after.isValid() and after.text() and QTextCursor(after).currentTable() is None:
                    split = QTextCursor(after)          # si la última casilla está vacía Qt no lo deja, y entonces no cuenta el margen de lo que sigue
                    split.insertBlock()
                    after = frame.lastCursorPosition().block().next()
                    QTextCursor(after).setBlockFormat(QTextBlockFormat())
                while after.isValid() and not after.text() and after.next().isValid():      # Qt deja un párrafo vacío detrás
                    after = after.next()
                if after.isValid():
                    gap = QTextBlockFormat()
                    gap.setTopMargin(max(12.0, after.blockFormat().topMargin()))
                    QTextCursor(after).mergeBlockFormat(gap)
                if frame.columns() > 6:
                    fmt.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
                frame.setFormat(fmt)

    def _keep_titles(self) -> None:
        """Un título no se queda solo al pie, ni una imagen sin su leyenda: pasan a la página de lo que sigue."""
        room, layout_ = HEIGHT - 2 * MARGIN, self.text.documentLayout()

        def page(block) -> int:
            return int(_top(layout_, block) // room)
        layout_.documentSize()                          # obliga a colocarlo todo antes de mirar
        titles, block = [], self.text.begin()
        while block.isValid():
            ended = QTextCursor(block.previous()).currentTable() if block.previous().isValid() and QTextCursor(block).currentTable() is None else None
            if ended is not None and ended.format().topMargin() < 60 and layout_.frameBoundingRect(ended).bottom() // room > layout_.blockBoundingRect(block.previous()).bottom() // room:
                fmt = ended.format()                    # la última fila roza el pie: que pase entera a la otra hoja, y no solo la cabecera
                fmt.setTopMargin(fmt.topMargin() + 16)
                ended.setFormat(fmt)
                self.text.markContentsDirty(0, self.text.characterCount())
                block, titles = ended.firstCursorPosition().block().previous(), []      # se vuelve a mirar el título de esa tabla
                while block.previous().isValid() and _heads(block):
                    block = block.previous()
                block = block if block.isValid() else self.text.begin()
                continue
            if _heads(block) or _captioned(block):
                titles.append(block)
            else:
                if titles and page(block) > page(titles[0]) == page(titles[-1]) and page(titles[0].previous()) == page(titles[0]):
                    fmt = QTextBlockFormat()
                    # con un salto de página, si delante hay una tabla que acaba justo al pie, Qt deja una hoja en blanco
                    top = layout_.blockBoundingRect(titles[0]).top()
                    fmt.setTopMargin(titles[0].blockFormat().topMargin() + (page(titles[0]) + 1) * room - top)
                    QTextCursor(titles[0]).mergeBlockFormat(fmt)
                    # Qt solo recoloca lo cambiado: sin esto, lo de detrás se queda donde estaba y faltan páginas
                    self.text.markContentsDirty(0, self.text.characterCount())
                titles = []
            block = block.next()

    def paint(self, painter: QPainter, index: int) -> None:
        """La página en ``WIDTH`` × ``HEIGHT``, con el ``painter`` ya escalado."""
        painter.save()
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                               | QPainter.RenderHint.SmoothPixmapTransform)
        tall = HEIGHT - 2 * MARGIN
        painter.save()
        painter.translate(MARGIN, MARGIN - index * tall)
        look = QAbstractTextDocumentLayout.PaintContext()
        look.palette.setColor(QPalette.ColorRole.Text, QColor(INK))
        look.clip = QRectF(0, index * tall, WIDTH - 2 * MARGIN, tall)
        painter.setClipRect(look.clip)
        self.text.documentLayout().draw(painter, look)
        painter.restore()
        if self.count > 1:
            font = QFont(self.text.defaultFont())
            font.setPixelSize(12)
            painter.setFont(font)
            painter.setPen(QColor(SOFT))
            painter.drawText(QRectF(MARGIN, HEIGHT - FOOT - 16, WIDTH - 2 * MARGIN, 18), Qt.AlignmentFlag.AlignCenter, f"{index + 1} / {self.count}")
        painter.restore()

    def image(self, index: int, width: int) -> QImage:
        big = max(width, 2 * WIDTH)     # reducir de golpe las fórmulas las deja a trozos: se pinta en grande y se encoge
        image = QImage(big, round(big * HEIGHT / WIDTH), QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        try:
            painter.scale(big / WIDTH, big / WIDTH)
            self.paint(painter, index)
        finally:
            painter.end()
        return image if big == width else image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)

    def pdf(self) -> bytes:
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        writer = QPdfWriter(buffer)
        writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
        writer.setResolution(300)
        writer.setTitle(self.title)
        writer.setCreator("AcademicCore")
        painter = QPainter()
        if not painter.begin(writer):
            raise OSError("no se pudo generar el PDF")
        try:
            painter.scale(writer.width() / WIDTH, writer.width() / WIDTH)
            for n in range(self.count):
                if n:
                    writer.newPage()
                self.paint(painter, n)
        finally:
            painter.end()
        del writer
        buffer.close()
        return bytes(data)


def _top(layout_, block) -> float:
    """Dónde empieza el primer renglón: si no cabe al pie pasa a la otra hoja, aunque el párrafo se cuente desde esta."""
    first = block.layout().lineAt(0).y() if block.layout().lineCount() else 0.0
    return layout_.blockBoundingRect(block).top() + first + 1


def _captioned(block) -> bool:
    """Una imagen sola en su párrafo, con la leyenda en cursiva detrás."""
    def pieces(b) -> list:
        it, out = b.begin(), []
        while not it.atEnd():
            if it.fragment().text().strip():
                out.append(it.fragment().charFormat())
            it += 1
        return out
    after = pieces(block.next()) if block.next().isValid() else []
    own = pieces(block)
    return bool(own and after) and all(f.isImageFormat() for f in own) and all(f.fontItalic() and not f.isImageFormat() for f in after)


def _heads(block) -> bool:
    """Un título, o un párrafo entero en negrita, fuera de tablas y listas."""
    if block.textList() is not None or QTextCursor(block).currentTable() is not None or not block.text().strip():
        return False
    if block.blockFormat().headingLevel():
        return True
    it, bold = block.begin(), True
    while not it.atEnd():
        bold = bold and it.fragment().charFormat().fontWeight() >= QFont.Weight.DemiBold
        it += 1
    return bold


def _missing(name: str) -> QImage:
    image = QImage(360, 60, QImage.Format.Format_RGB32)
    image.fill(QColor(PAPER_SHADE))
    p = QPainter(image)
    p.setPen(QColor(SOFT))
    p.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, f"Falta la imagen: {name[:40]}")
    p.end()
    return image


__all__ = ["DocumentPages", "HEIGHT", "WIDTH"]
