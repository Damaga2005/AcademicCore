# SPDX-License-Identifier: MIT
"""UI-15: el informe en páginas A4. Las mismas páginas van a la vista previa y al PDF.

``domain/report_document`` dice qué hay y con qué número; aquí se reparte en páginas y se pinta. Todo se mide
en píxeles de 96 ppp del A4 (794 × 1123) multiplicados por ``K`` para que la letra no se redondee.
Un título no se queda solo al pie; las tablas y el código largos siguen en la página siguiente (la tabla,
repitiendo su cabecera).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen,
                           QTextCharFormat, QTextLayout, QTextOption)

from academic_core.domain import reports as R
from academic_core.domain.report_document import Block, Entry

K = 10
WIDTH, HEIGHT = R.PAGE
ALIGN = {"left": Qt.AlignmentFlag.AlignLeft, "center": Qt.AlignmentFlag.AlignHCenter,
         "right": Qt.AlignmentFlag.AlignRight, "justify": Qt.AlignmentFlag.AlignJustify}
CODE_SIZE = 11.5
MAX_FIGURE = 400
SHORT = 14                    # código y tablas de menos renglones no se parten entre páginas


@dataclass
class Atom:
    """Lo que no se parte: un renglón, una fila, una figura."""
    height: float
    draw: Callable                # (painter, y)
    gap: float = 0                # hueco antes; no cuenta al principio de una página
    keep: bool = False            # no separar de lo siguiente
    anchor: str = ""
    head: "Atom | None" = None    # cabecera de su tabla, para repetirla al cambiar de página


@dataclass
class Page:
    kind: str                     # cover | toc | body
    draws: list = field(default_factory=list)  # [(dibujo, y)]
    number: int = 0


class _Lines:
    """Un párrafo ya partido en renglones."""

    def __init__(self, runs, width: float, size: float, families, *, bold=False, italic=False, color="", align="left",
                 lh=1.45, mono=False) -> None:
        self.font = QFont()
        self.font.setFamilies(list(R.MONO if mono else families))
        self.font.setPixelSize(max(1, round(size * K)))
        self.font.setBold(bold)
        self.font.setItalic(italic)
        self.color = QColor(color or R.INK["text"])
        text, formats = "", []
        for value, style in runs:
            value = value.replace("\t", "    ").replace("\n", "\u2028")
            if style:
                form = QTextCharFormat()
                if style == "b":
                    form.setFontWeight(QFont.Weight.Bold)
                elif style == "i":
                    form.setFontItalic(True)
                elif style == "m":
                    form.setFontFamilies(list(R.MONO))
                else:
                    form.setForeground(QColor(R.INK[style]))
                span = QTextLayout.FormatRange()
                span.start, span.length, span.format = _units(text), _units(value), form
                formats.append(span)
            text += value
        self.layout = QTextLayout(text, self.font)
        option = QTextOption(ALIGN[align])
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.layout.setTextOption(option)
        self.layout.setFormats(formats)
        self.height = lh * size
        self.layout.beginLayout()
        while (line := self.layout.createLine()).isValid():
            line.setLineWidth(width * K)
            line.setPosition(QPointF(0, 0))
        self.layout.endLayout()
        self.count = self.layout.lineCount()

    def draw(self, painter: QPainter, n: int, x: float, y: float) -> None:
        line = self.layout.lineAt(n)
        painter.setPen(self.color)
        line.draw(painter, QPointF(x * K, y * K + (self.height * K - line.height()) / 2))


def _units(text: str) -> int:
    """Longitud en unidades UTF-16, que es como cuenta Qt."""
    return len(text.encode("utf-16-le")) // 2


def _line(painter: QPainter, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 1,
          style=Qt.PenStyle.SolidLine) -> None:
    pen = QPen(QColor(color), width * K, style)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    painter.setPen(pen)
    painter.drawLine(QPointF(x1 * K, y1 * K), QPointF(x2 * K, y2 * K))


def _rect(x: float, y: float, w: float, h: float) -> QRectF:
    return QRectF(x * K, y * K, w * K, h * K)


class Pages:
    def __init__(self, report: R.Report, blocks: list[Block], toc: list[Entry],
                 picture: Callable[[str], QImage | None]) -> None:
        self.r, self.s, self.picture = report, report.style, picture
        self.t = R.TEXTS[report.lang]
        self.families = R.FONTS[self.s["font"]][1]
        self.x, self.top = self.s["ms"], self.s["mt"]
        self.width = WIDTH - 2 * self.x
        self.bottom = HEIGHT - self.s["mb"]
        self.pages: list[Page] = []
        where: dict[str, int] = {}
        body = self._paginate(self._atoms(blocks), "body", where)
        shown = [e for e in toc if e.level == 1 or report.toc2]
        index = self._paginate(self._toc(shown, {}), "toc", {}) if report.toc else []
        before = (1 if report.cover and self.s["coverCounts"] else 0) + len(index)
        for n, page in enumerate(body):
            page.number = before + n + 1
        numbers = {anchor: before + n + 1 for anchor, n in where.items()}
        if index:
            index = self._paginate(self._toc(shown, numbers), "toc", {})
            for n, page in enumerate(index):
                page.number = before - len(index) + n + 1
        self.numbers = numbers
        self.pages = ([Page("cover")] if report.cover else []) + index + body
        self.total = before + len(body)

    # -- reparto ---------------------------------------------------------------------------------
    def _paginate(self, atoms: list[Atom], kind: str, where: dict[str, int]) -> list[Page]:
        pages, y = [Page(kind)], float(self.top)
        n = 0
        while n < len(atoms):
            end = n
            while atoms[end].keep and end + 1 < len(atoms):
                end += 1
            group = atoms[n:end + 1]
            need = sum(a.height + a.gap for a in group) - (group[0].gap if y == self.top else 0)
            if y + need > self.bottom and y > self.top:
                pages.append(Page(kind))
                y = float(self.top)
                if group[0].head is not None:
                    pages[-1].draws.append((group[0].head.draw, y))
                    y += group[0].head.height
            for a in group:
                if y > self.top:
                    y += a.gap
                if y + a.height > self.bottom and y > self.top:  # un grupo que no cabe entero en una página
                    pages.append(Page(kind))
                    y = float(self.top)
                pages[-1].draws.append((a.draw, y))
                if a.anchor:
                    where[a.anchor] = len(pages) - 1
                y += a.height
            n = end + 1
        return pages

    def _text(self, runs, *, x: float = 0, width: float | None = None, gap: float = 0, keep=False, anchor="",
              **look) -> list[Atom]:
        look = {"size": self.s["size"], "lh": self.s["lh"], **look}
        lines = _Lines(runs, width or self.width - x, look.pop("size"), self.families, **look)
        return [Atom(lines.height, lambda p, y, n=n: lines.draw(p, n, self.x + x, y), gap if n == 0 else 0, keep,
                     anchor if n == 0 else "") for n in range(lines.count)]

    # -- bloques -----------------------------------------------------------------------------------
    def _atoms(self, blocks: list[Block]) -> list[Atom]:
        out: list[Atom] = []
        for n, b in enumerate(blocks):
            made = getattr(self, f"_{b.kind}")(b)
            after = blocks[n + 1] if n + 1 < len(blocks) else None
            if b.kind == "h" and (after is None or after.kind == "h" and after.level <= b.level):
                made[-1].keep = False  # apartado vacío: no hay nada debajo con lo que ir junto
            if b.kind in ("code", "table") and len(made) <= SHORT:
                for a in made[:-1]:
                    a.keep = True
            out += made
        return out

    def _h(self, b: Block) -> list[Atom]:
        first = b.level == 1
        size, color = self.s["h1" if first else "h2"], self.s["hcol" if first else "h2col"]
        text = [((b.label + "  " if b.label else ""), "")] + b.runs
        out = self._text(text, size=size, lh=1.3, bold=True, color=color, gap=22 if first else 16, keep=True,
                         anchor=b.anchor)
        if first and self.s["hrule"]:
            out.append(Atom(4, lambda p, y: _line(p, self.x, y + 3, self.x + self.width, y + 3, color, 1.5), keep=True))
        out.append(Atom(8 if first else 5, lambda p, y: None, keep=True))
        return out

    def _p(self, b: Block) -> list[Atom]:
        return self._text(b.runs, gap=9, align="justify" if self.s["just"] else "left")

    def _list(self, b: Block) -> list[Atom]:
        out: list[Atom] = []
        for n, runs in enumerate(b.items, 1):
            item = self._text(runs or [("", "")], x=28, gap=5 if n > 1 else 9, align="justify" if self.s["just"] else "left")
            mark = _Lines([(f"{n}." if b.ordered else "•", "")], 22, self.s["size"], self.families,
                          align="right", lh=self.s["lh"])
            text = item[0].draw
            item[0].draw = lambda p, y, text=text, mark=mark: (mark.draw(p, 0, self.x, y), text(p, y))
            out += item
        return out

    def _code(self, b: Block) -> list[Atom]:
        box = self.s["code"]
        pad = 0 if box == "plain" else 12
        runs = b.runs if self.s["codeCol"] else [(t, "") for t, _s in b.runs]
        lines = _Lines(runs, self.width - 2 * pad, CODE_SIZE, self.families, mono=True, lh=1.35)
        side = R.INK["rule" if box == "box" else "gray_line"]

        def band(p, y, h, top, bottom):
            if box == "gray":
                p.fillRect(_rect(self.x, y, self.width, h + 0.2), QColor(R.INK["gray"]))
            if box != "plain":
                right = self.x + self.width
                _line(p, self.x, y, self.x, y + h, side)
                _line(p, right, y, right, y + h, side)
                if top:
                    _line(p, self.x, y, right, y, side)
                if bottom:
                    _line(p, self.x, y + h, right, y + h, side)

        def draw(p, y, n):
            band(p, y, lines.height, False, False)
            lines.draw(p, n, self.x + pad, y)
        out = [Atom(lines.height, lambda p, y, n=n: draw(p, y, n), 10 if n == 0 else 0) for n in range(lines.count)]
        if box != "plain":
            out[0].gap = 0
            out = [Atom(9, lambda p, y: band(p, y, 9, True, False), 10, keep=True), *out,
                   Atom(9, lambda p, y: band(p, y, 9, False, True))]
            out[-2].keep = True
        return out

    def _caption(self, caption: tuple[str, str], kind: str, above: bool) -> list[Atom]:
        look = self.s["figSt" if kind == "fig" else "tabSt"]
        label, text = caption
        return self._text([(label + " ", "b" if look == "bolditalic" else ""), (text, "")], size=self.s["size"] - 2,
                          lh=1.35, italic=look != "normal", align="center" if kind == "fig" else "left",
                          gap=10 if above else 6, keep=above)

    def _table(self, b: Block) -> list[Atom]:
        columns = max([len(b.head)] + [len(r) for r in b.rows] + [1])
        size, look = self.s["size"] * 0.92, self.s["table"]
        pad_x, pad_y, lh = 8, 5, 1.35
        widths = self._columns(b, columns, size, pad_x)
        starts = [self.x + sum(widths[:c]) for c in range(columns)]
        right = self.x + self.width
        room = self.bottom - self.top

        def row(cells, head: bool, last: bool, first: bool) -> list[Atom]:
            made = [_Lines(cells[c] if c < len(cells) else [], max(12, widths[c] - 2 * pad_x), size, self.families,
                           bold=head, lh=lh) for c in range(columns)]
            count = max(m.count for m in made)
            step = max(1, int((room * 0.9 - 2 * pad_y) / made[0].height))  # una fila más alta que la página se parte

            def draw(p, y, a, z, h):
                if head and look in ("grid", "gridgray"):
                    p.fillRect(_rect(self.x, y, self.width, h), QColor(R.INK["th" if look == "grid" else "th_gray"]))
                for c, m in enumerate(made):
                    for n in range(a, min(z, m.count)):
                        m.draw(p, n, starts[c] + pad_x, y + pad_y + (n - a) * m.height)
                if look in ("grid", "gridgray"):
                    color = R.INK["grid" if look == "grid" else "grid_gray"]
                    for x in (*starts, right):
                        _line(p, x, y, x, y + h, color)
                    _line(p, self.x, y, right, y, color)
                    _line(p, self.x, y + h, right, y + h, color)
                elif look == "booktabs":
                    if first:
                        _line(p, self.x, y, right, y, R.INK["text"], 1.6)
                    if head or last:
                        _line(p, self.x, y + h, right, y + h, R.INK["text"], 1 if head else 1.6)
                else:
                    _line(p, self.x, y + h, right, y + h, R.INK["soft_head" if head else "soft_row"], 1.5 if head else 1)
            out = []
            for a in range(0, count, step):
                z = min(count, a + step)
                h = max(1, z - a) * made[0].height + 2 * pad_y
                out.append(Atom(h, lambda p, y, a=a, z=z, h=h: draw(p, y, a, z, h)))
            return out
        out = []
        above = b.caption is not None and self.s["tabPos"] == "above"
        if above:
            out += self._caption(b.caption, "tab", True)
        head = row(b.head, True, not b.rows, True) if b.head else []
        for a in head:
            a.keep = bool(b.rows)
        body = [a for n, r in enumerate(b.rows) for a in row(r, False, n == len(b.rows) - 1, n == 0 and not head)]
        for a in body:
            a.head = head[0] if len(head) == 1 else None
        rows = head + body
        if rows:
            rows[0].gap = 4 if above else 10
        if b.caption is not None and not above:
            if rows:
                rows[-1].keep = True
            rows += self._caption(b.caption, "tab", False)
        return out + rows

    def _columns(self, b: Block, columns: int, size: float, pad: float) -> list[float]:
        """Cada columna, lo que pide su texto; si no caben, las largas ceden y las cortas no."""
        font = QFont()
        font.setFamilies(list(self.families))
        font.setPixelSize(round(size * K))
        font.setBold(True)
        measure = QFontMetricsF(font)
        want = [max([measure.horizontalAdvance("".join(t for t, _s in r[c])[:400]) / K for r in [b.head, *b.rows]
                     if c < len(r)] + [20]) + 2 * pad + 2 for c in range(columns)]
        if sum(want) <= self.width:
            return [w * self.width / sum(want) for w in want]
        out, left, open_ = [0.0] * columns, float(self.width), sorted(range(columns), key=lambda c: want[c])
        for n, c in enumerate(open_):  # de la más corta a la más larga
            out[c] = min(want[c], left / (columns - n))
            left -= out[c]
        return out

    def _figure(self, b: Block) -> list[Atom]:
        above = self.s["figPos"] == "above"
        image = self.picture(b.image) if b.image else None
        if image is None or image.isNull():
            box = self._missing(b.missing or "—")
        else:
            limit = min(MAX_FIGURE, self.bottom - self.top - 60)
            size = image.deviceIndependentSize()
            scale = min(self.width / size.width(), limit / size.height(), 1.0)
            w, h = size.width() * scale, size.height() * scale
            box = Atom(h, lambda p, y: p.drawImage(_rect(self.x + (self.width - w) / 2, y, w, h), image))
        box.gap = 8 if above else 12
        caption = self._caption(b.caption, "fig", above) if b.caption else []
        box.keep = not above and bool(caption)
        for a in caption[:-1]:
            a.keep = True
        return [*caption, box] if above else [box, *caption]

    def _missing(self, text: str) -> Atom:
        w, h = self.width * 0.8, 74
        x = self.x + (self.width - w) / 2
        lines = _Lines([(text, "")], w - 20, 12, ("Arial", "Liberation Sans"), italic=True, color=R.INK["missing"],
                       align="center")

        def draw(p, y):
            p.setPen(QPen(QColor(R.INK["missing"]), 1.5 * K, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(_rect(x, y, w, h))
            for n in range(min(lines.count, 3)):
                lines.draw(p, n, x + 10, y + (h - lines.count * lines.height) / 2 + n * lines.height)
        return Atom(h, draw)

    # -- índice ------------------------------------------------------------------------------------
    def _toc(self, entries: list[Entry], numbers: dict[str, int]) -> list[Atom]:
        rule = self.s["tocRule"]
        out = self._text([(self.t["idx"], "")], size=self.s["h1"], lh=1.3, bold=True, color=self.s["hcol"], keep=True)
        out.append(Atom(26 if entries else 6, lambda p, y: rule and _line(
            p, self.x, y + 5, self.x + self.width, y + 5, R.INK["text"], 1.5), keep=bool(entries)))
        dots = self.s["tocDots"]
        for e in entries:
            main = e.level == 1
            x = 0 if main else 24
            lines = _Lines([(e.text, "")], self.width - x - 50, self.s["size"], self.families, bold=main, lh=1.4)
            page = _Lines([(str(numbers.get(e.anchor, "")), "")], 40, self.s["size"], self.families, bold=main,
                          align="right", lh=1.4)

            def draw(p, y, lines=lines, page=page, x=x):
                for n in range(lines.count):
                    lines.draw(p, n, self.x + x, y + n * lines.height)
                base = y + (lines.count - 1) * lines.height
                page.draw(p, 0, self.x + self.width - 40, base)
                begin = self.x + x + lines.layout.lineAt(lines.count - 1).naturalTextWidth() / K + 6
                end = self.x + self.width - 6 - page.layout.lineAt(0).naturalTextWidth() / K
                if dots != "none" and end > begin:
                    _line(p, begin, base + lines.height * 0.7, end, base + lines.height * 0.7,
                          R.INK["dots" if dots == "dense" else "dots_fine"], 1.6 if dots == "dense" else 1,
                          Qt.PenStyle.DotLine)
            out.append(Atom(lines.count * lines.height, draw, 9 if main else 3))
        return out

    # -- portada -------------------------------------------------------------------------------------
    def _cover(self, p: QPainter) -> None:
        look, y = self.s["cover"], 0.0
        colors = {**R.INK, "title": self.s["hcol"]}
        if look == "izquierda":
            p.fillRect(_rect(0, 0, 14, HEIGHT), QColor(self.s["hcol"]))
        for what, top, left, right, size, bold, italic, color, align in R.COVERS[look]:
            y = max(y, top)
            width = WIDTH - left - right
            if what == "table":
                y = self._cover_table(p, y, left, width, size)
                continue
            text = R.cover_text(self.r, what)
            if not text:
                continue
            lines = _Lines([(text, "")], width, size, self.families, bold=bold, italic=italic, color=colors[color],
                           align=align, lh=1.8 if what == "authors" else 1.2 if size > 20 else 1.4)
            for n in range(lines.count):
                lines.draw(p, n, left, y)
                y += lines.height
            y += 8
        if look == "lliurament" and self.r.box_on and self.r.box.strip():
            lines = _Lines([(self.t["box"], "b"), (" " + self.r.box, "")], WIDTH - 80 - 46 - 40, 13.5, self.families,
                           align="justify")
            h = min(lines.count * lines.height + 24, HEIGHT - 60 - y - 10)
            box = HEIGHT - 60 - h
            p.setPen(QPen(QColor(R.INK["box_line"]), K))
            p.setBrush(QColor(R.INK["box"]))
            p.drawRoundedRect(_rect(80, box, WIDTH - 126, h), 6 * K, 6 * K)
            for n in range(min(lines.count, int((h - 24) / lines.height + 0.01))):
                lines.draw(p, n, 100, box + 12 + n * lines.height)

    def _cover_table(self, p: QPainter, y: float, x: float, width: float, size: float) -> float:
        _line(p, x, y, x + width, y, R.INK["text"], 1.6)
        for label, value in R.cover_rows(self.r):
            name = _Lines([(label, "")], 172, size, self.families, bold=True)
            text = _Lines([(value, "")], width - 180, size, self.families)
            name.draw(p, 0, x, y + 4)
            for n in range(text.count):
                text.draw(p, n, x + 180, y + 4 + n * text.height)
            y += max(1, text.count) * text.height + 8
        _line(p, x, y, x + width, y, R.INK["text"], 1.6)
        return y

    # -- pintar ---------------------------------------------------------------------------------------
    def _edge(self, p: QPainter, text: str, y: float, align: str, color: str) -> None:
        font = QFont()
        font.setFamilies(list(self.families))
        font.setPixelSize(round(12.5 * K))
        p.setFont(font)
        p.setPen(QColor(R.INK[color]))
        shown = QFontMetricsF(font).elidedText(text, Qt.TextElideMode.ElideRight, self.width * K)
        p.drawText(_rect(self.x, y, self.width, 18), int(ALIGN[align] | Qt.AlignmentFlag.AlignVCenter), shown)

    def paint(self, painter: QPainter, index: int) -> None:
        """La página ``index`` en 794 × 1123 unidades (el ``painter`` ya escalado)."""
        page = self.pages[index]
        painter.save()
        painter.scale(1 / K, 1 / K)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                               | QPainter.RenderHint.SmoothPixmapTransform)
        if page.kind == "cover":
            self._cover(painter)
        else:
            for draw, y in page.draws:
                draw(painter, y)
            if self.s["hdr"] and self.r.meta.get("header"):
                y = max(18, self.top - 52)
                self._edge(painter, self.r.meta["header"], y, self.s["hdrAlign"], "header")
                if self.s["hdrRule"]:
                    _line(painter, self.x, y + 22, self.x + self.width, y + 22, R.INK["rule"])
            foot = self.s["foot"]
            for key, value in (("{pag}", self.t["pag"]), ("{n}", str(page.number)), ("{tot}", str(self.total)),
                               ("{title}", self.r.meta.get("footTitle") or self.r.meta.get("title", ""))):
                foot = foot.replace(key, value)
            self._edge(painter, foot, self.bottom + self.s["mb"] - max(18, self.s["mb"] - 56) - 18,
                       self.s["footAlign"], "foot")
        painter.restore()

    def image(self, index: int, width: int) -> QImage:
        image = QImage(width, round(width * HEIGHT / WIDTH), QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        try:
            painter.scale(width / WIDTH, width / WIDTH)
            self.paint(painter, index)
        finally:
            painter.end()
        return image

    def pdf(self, title: str) -> bytes:
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        writer = QPdfWriter(buffer)
        writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                         QMarginsF(0, 0, 0, 0)))
        writer.setResolution(300)
        writer.setTitle(title)
        writer.setCreator("AcademicCore")
        painter = QPainter()
        if not painter.begin(writer):
            raise OSError("no se pudo generar el PDF")
        try:
            painter.scale(writer.width() / WIDTH, writer.width() / WIDTH)
            for n in range(len(self.pages)):
                if n:
                    writer.newPage()
                self.paint(painter, n)
        finally:
            painter.end()
        del writer
        buffer.close()
        return bytes(data)
