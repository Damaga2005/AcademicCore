"""A Word file that looks like the PDF and can still be edited.

One Word section per PDF page, with its size and margins; paragraphs keep the
font family, size, weight, colour, alignment and indents read from the page;
formulas and figures are exact crops placed where they were.
"""
from __future__ import annotations

import io
import re
import statistics
import zipfile
from xml.sax.saxutils import escape

from academic_core.documents import math_omml, pdf_math
from academic_core.documents import pdf_hybrid as H
from academic_core.documents.render_docx import _CONTENT_TYPES, _DOC_RELS, _FECHA, _ILEGAL, _RELS, _W, _core

_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
_EMU = 12700  # per point
_WPS = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"

#: PDF font names (TeX, PostScript) to the families Word machines have
_FAMILIES = (
    (r"cmtt|courier|consol|mono", "Courier New"),
    (r"cmss|arial|helvet|univers|nimbussan|liberationsans|dejavusans|sans", "Arial"),
    (r"calibri|carlito", "Calibri"),
    (r"cambria|caladea", "Cambria"),
    (r"times|nimbusrom|liberationserif|tex.?gyretermes", "Times New Roman"),
    (r"palatino|pagella", "Cambria"),  # its stand-ins set far wider and would overlap
    (r"verdana", "Verdana"),
    (r"georgia", "Georgia"),
    (r"tahoma", "Tahoma"),
    (r"trebuchet", "Trebuchet MS"),
    (r"aptos", "Aptos"),
)
_BOLD = re.compile(r"bold|cmbx|cmb\d|black|semib|demi|[-,]bd\b", re.I)
_ITALIC = re.compile(r"italic|oblique|cm(ti|sl|mi|bxti|itt)|[-,]it\b", re.I)


#: advance widths of ASCII 32..126 in thousandths of an em (Times and Helvetica)
_SERIF = tuple(map(int, (
    "250 333 408 500 500 833 778 180 333 333 500 564 250 333 250 278 500 500 500 500 500 500 500 500 500 "
    "500 278 278 564 564 564 444 921 722 667 667 722 611 556 722 722 333 389 722 611 889 722 722 556 722 667 556 611 722 722 944 722 722 611 333 278 333 469 500 333 444 500 444 500 444 333 500 500 278 278 500 278 778 500 500 500 500 333 389 278 500 500 722 500 500 444 480 200 480 541").split()))
_SANS = tuple(map(int, (
    "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 "
    "556 278 278 584 584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 667 944 667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 556 556 333 500 278 556 500 722 500 500 500 334 260 334 584").split()))
#: how wide a family sets compared with that base (approximate for those not metric twins)
_WIDER = {"Palatino Linotype": 1.1, "Verdana": 1.16, "Georgia": 1.1, "Tahoma": 1.03, "Courier New": 0.0}


def _width(text: str, font: str, points: float, bold: bool) -> float:
    table = _SANS if font in ("Arial", "Calibri", "Verdana", "Tahoma", "Trebuchet MS", "Aptos") else _SERIF
    units = sum(table[ord(c) - 32] if 32 <= ord(c) <= 126 else 500 for c in text)
    if font == "Courier New":
        return 0.6 * points * len(text)
    scale = _WIDER.get(font, 0.9 if font == "Calibri" else 1.0) * (1.05 if bold else 1.0)
    return units * points * scale / 1000


def family(name: str) -> str:
    plain = name.split("+")[-1].lower().replace(" ", "")
    for pattern, word in _FAMILIES:
        if re.search(pattern, plain):
            return word
    return "Cambria"  # an unknown face is most often a book serif


def _run(text: str, glyph: H.Glyph, level: int, size: float, squeeze: int = 100) -> str:
    if not text:
        return ""
    font = family(glyph.font)
    # Word shrinks raised text itself, so it takes the size of the line
    points = size if level else glyph.size
    properties = f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
    if _BOLD.search(glyph.font):
        properties += "<w:b/>"
    if _ITALIC.search(glyph.font):
        properties += "<w:i/>"
    if glyph.colour:
        properties += f'<w:color w:val="{glyph.colour:06X}"/>'
    if squeeze != 100:
        properties += f'<w:w w:val="{squeeze}"/>'
    half = max(int(round(points * 2)), 2)
    properties += f'<w:sz w:val="{half}"/><w:szCs w:val="{half}"/>'
    if level:
        properties += f'<w:vertAlign w:val="{"superscript" if level > 0 else "subscript"}"/>'
    content = "<w:tab/>".join(f'<w:t xml:space="preserve">{escape(part)}</w:t>' for part in text.split("\t"))
    return f"<w:r><w:rPr>{properties}</w:rPr>{content}</w:r>"


def _stops(first: H.Region, page_left: float, size: float) -> str:
    """Tab stops where the first line has wide holes, so columns stay put."""
    ink = [g for g in first.glyphs if not g.char.isspace()]
    places, edge = [], None
    for g in ink:
        if edge is not None and g.left - edge > 1.5 * size:
            places.append(g.left - page_left)
        edge = g.right
    tabs = "".join(f'<w:tab w:val="left" w:pos="{int(round(x * 20))}"/>' for x in places if x > 0)
    return f"<w:tabs>{tabs}</w:tabs>" if tabs else ""


def _lines_runs(lines: list[H.Region], size: float) -> str:
    """The runs of a paragraph, its lines joined and end-of-line hyphens removed."""
    pieces: list[list] = []
    stop = min((r.left for r in lines[1:]), default=None)
    for index, region in enumerate(lines):
        hanging = index == 0 and stop is not None and stop - region.left > 2
        runs = [list(run) for run in H.line_runs(region, size, stop if hanging else None)]
        if not runs:
            continue
        runs[0][0], runs[-1][0] = runs[0][0].lstrip(), runs[-1][0].rstrip()
        if pieces:
            before = pieces[-1][0]
            if before.endswith("-") and runs[0][0][:1].islower():
                pieces[-1][0] = before[:-1]
            else:
                pieces[-1][0] = before + " "
        pieces += runs
    return "".join(_run(text, glyph, level, size) for text, glyph, level in pieces)


class _Page:
    """Where the text of one page sits, to turn positions into indents."""

    def __init__(self, blocks, width: float, height: float):
        parts = [region for _, lines in blocks for region in lines]
        self.width, self.height = width, height
        self.left = max(min((r.left for r in parts), default=36.0), 0.0)
        self.right = min(max((r.right for r in parts), default=width - 36.0), width)
        self.top = max(height - max((r.top for r in parts), default=height - 36.0), 0.0)
        self.bottom = max(min((r.bottom for r in parts), default=36.0), 0.0)

    @property
    def content(self) -> float:
        return max(self.right - self.left, 72.0)

    def section(self) -> str:
        twips = lambda points: int(round(max(points, 0.0) * 20))  # noqa: E731
        orient = ' w:orient="landscape"' if self.width > self.height else ""
        # room to spare below and at the right: the Word fonts are not the PDF's
        return (f'<w:sectPr><w:pgSz w:w="{twips(self.width)}" w:h="{twips(self.height)}"{orient}/>'
                f'<w:pgMar w:top="{twips(self.top - 2)}" w:left="{twips(self.left)}" '
                f'w:right="{twips(self.width - self.right - 8)}" '
                f'w:bottom="{twips(min(self.bottom, 24.0))}" w:header="0" w:footer="0" w:gutter="0"/>'
                "</w:sectPr>")


def _placement(left: float, right: float, page: _Page) -> str:
    """``w:jc`` and ``w:ind`` for something spanning ``left``..``right``."""
    before, after = left - page.left, page.right - right
    if before > 20 and abs(before - after) < 6:
        return '<w:jc w:val="center"/>'
    if after < 3 and before > 0.4 * page.content:
        return '<w:jc w:val="right"/>'
    return f'<w:ind w:left="{int(round(before * 20))}"/>' if before > 2 else ""


def _text_height(lines: list[H.Region], size: float) -> float:
    """Height Word needs for these lines (its fonts leave ~1.2 em per line)."""
    total = 0.0
    for previous, region in zip([None, *lines], lines):
        own = max((g.size for g in region.glyphs if not g.char.isspace()), default=size)
        pitch = previous.bottom - region.bottom if previous else 0.0
        total += max(min(pitch, 2.5 * size), 1.2 * own)
    return total


def _fit(spaces: list[float], texts: float, pictures: float, room: float) -> tuple[float, float]:
    """``(space factor, picture factor)`` so the page does not spill onto the next."""
    excess = sum(spaces) + texts + pictures - room
    if excess <= 0:
        return 1.0, 1.0
    total = sum(spaces)
    gaps = max(0.0, 1.0 - excess / total) if total else 0.0
    excess -= total * (1.0 - gaps)
    shrink = max(0.6, 1.0 - excess / pictures) if excess > 0 and pictures else 1.0
    return gaps, shrink


def _text_properties(kind: str, lines: list[H.Region], page: _Page, size: float, space: float) -> str:
    first, rest = lines[0], lines[1:]
    spacing = _stops(first, page.left, size) + f'<w:spacing w:before="{int(round(space * 20))}" w:after="0"'
    if rest:
        pitch = statistics.median(a.bottom - b.bottom for a, b in zip(lines, rest))
        if 0.9 * size <= pitch <= 2.5 * size:
            spacing += f' w:line="{int(round(pitch * 20))}" w:lineRule="atLeast"'
    out = spacing + "/>"
    justified = bool(rest) and all(page.right - r.right < 4 for r in lines[:-1])
    if rest:
        body = min(r.left for r in rest)
        indent, hang = body - page.left, first.left - body
        attributes = f' w:left="{int(round(indent * 20))}"' if indent > 2 else ""
        if hang > 2:
            attributes += f' w:firstLine="{int(round(hang * 20))}"'
        elif hang < -2:
            attributes += f' w:hanging="{int(round(-hang * 20))}"'
        out += f"<w:ind{attributes}/>" if attributes else ""
        out += '<w:jc w:val="both"/>' if justified else ""
    else:
        out += _placement(first.left, first.right, page)
    if kind == "heading":
        big = statistics.median(g.size for g in first.glyphs if not g.char.isspace())
        level = 1 if big >= 1.6 * size else 2 if big >= 1.3 * size else 3
        return f'<w:pStyle w:val="Heading{level}"/><w:keepNext/>' + out
    return out


class _Pictures:
    def __init__(self):
        self.parts: list[tuple[str, bytes]] = []
        self.shapes = 0

    def drawing(self, data: bytes, width: float, height: float) -> str:
        number = len(self.parts) + 1
        self.parts.append((f"image{number}.png", data))
        cx, cy = int(width * _EMU), int(height * _EMU)
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                f'<wp:extent cx="{cx}" cy="{cy}"/>'
                f'<wp:docPr id="{number}" name="Recorte {number}" descr="Recorte del PDF"/>'
                f'<a:graphic><a:graphicData uri="{_PIC}"><pic:pic><pic:nvPicPr>'
                f'<pic:cNvPr id="{number}" name="image{number}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="rIdImg{number}"/><a:stretch><a:fillRect/></a:stretch>'
                f'</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/>'
                '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
                '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    def text_box(self, runs: str, x: float, y: float, width: float, height: float) -> str:
        """An editable label floating ``x``, ``y`` points from this column and paragraph."""
        self.shapes += 1
        number = 100000 + self.shapes
        cx, cy = int(width * _EMU), int(height * _EMU)
        return (f'<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                f'relativeHeight="{number}" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                f'<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>{int(x * _EMU)}'
                f'</wp:posOffset></wp:positionH><wp:positionV relativeFrom="paragraph"><wp:posOffset>'
                f'{int(y * _EMU)}</wp:posOffset></wp:positionV><wp:extent cx="{cx}" cy="{cy}"/><wp:wrapNone/>'
                f'<wp:docPr id="{number}" name="Texto {self.shapes}"/><a:graphic><a:graphicData uri="{_WPS}">'
                f'<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                f'<a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr><wps:txbx><w:txbxContent><w:p><w:pPr>'
                f'<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>{runs}</w:p>'
                f'</w:txbxContent></wps:txbx><wps:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0">'
                '<a:noAutofit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic></wp:anchor>'
                "</w:drawing></w:r>")


def _equation(latex: str, points: float) -> str:
    """The OMML of a rebuilt formula, at the size it was printed."""
    half = max(int(round(points * 2)), 2)
    omml = math_omml.to_omml(latex, False)
    return omml.replace("<m:t", f'<w:rPr><w:sz w:val="{half}"/></w:rPr><m:t')


def _labels(pieces, pictures: _Pictures, left: float, top: float, shift: float, scale: float) -> str:
    """Editable text over a picture whose corner is (``left``, ``top``) on the page."""
    out = ""
    for piece in pieces:
        ink = [g for g in piece if not g.char.isspace()]
        start, end = min(g.left for g in ink), max(g.right for g in ink)
        points = max(g.size for g in ink)
        region = H.Region(start, min(g.bottom for g in ink), end, max(g.top for g in ink), False, piece)
        runs = H.line_runs(region, points)
        estimate = sum(_width(t.replace("\t", " "), family(g.font), points * 0.65 if level else g.size,
                              bool(_BOLD.search(g.font))) for t, g, level in runs)
        # fit the retyped words into the room the printed ones had
        squeeze = min(max(int(98 * (end - start) / estimate), 65), 120) if estimate else 100
        content = "".join(_run(t, g, level, points, squeeze) for t, g, level in runs)
        baseline = statistics.median(g.baseline for g in ink)
        # one line of Word text reaches about 0.95 em above its baseline
        out += pictures.text_box(content, shift + (start - left) * scale,
                                 (top - baseline) * scale - 0.95 * points * scale,
                                 (end - start) * 1.2 + points, 1.35 * points)
    return out


class _Flow:
    """The blocks of one stretch of a page (the page, or one of its columns)."""

    def __init__(self, glyphs, boxes, page: _Page | None, width: float, height: float):
        self.size = H.body_size(glyphs)
        self.boxes = boxes
        self.width, self.height = width, height
        self.found = H.regions(glyphs, boxes)
        self.blocks = H.grouped(glyphs, boxes, self.found)
        self.page = page or _Page(self.blocks, width, height)

    def plan(self, floor: float) -> float:
        """Place the blocks under ``floor``; returns the bottom they reach."""
        self.placed = []  # (kind, lines, gap, crop box)
        for kind, lines in self.blocks:
            box = H.picture_box(lines[0], self.found, self.width, self.height) if kind == "picture" else None
            if kind == "picture" and not box:
                continue
            self.placed.append((kind, lines, max(floor - lines[0].top, 0.0), box))
            floor = min(floor, lines[-1].bottom)
        # part of each gap is already in the line height of the text
        self.spaces = [max(gap - 0.35 * self.size, 0.0) for _, _, gap, _ in self.placed]
        self.texts = sum(_text_height(lines, self.size) for kind, lines, _, _ in self.placed
                         if kind in ("text", "heading"))
        self.tall = sum(box[3] - box[1] + 1.0 for _, _, _, box in self.placed if box)
        return floor

    def emit(self, number: int, cut, pictures: _Pictures, closer: float, smaller: float) -> list[tuple]:
        out: list[tuple[str, str]] = []
        for (kind, lines, gap, box), space in zip(self.placed, self.spaces):
            first, space = lines[0], space * closer
            if kind == "rule":
                out.append((f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/></w:pBdr>'
                            f'<w:spacing w:before="0" w:after="0" w:line="{int(max(gap * closer, 2) * 20)}" '
                            f'w:lineRule="exact"/><w:ind w:left="{int(max(first.left - self.page.left, 0) * 20)}" '
                            f'w:right="{int(max(self.page.right - first.right, 0) * 20)}"/>', ""))
            elif kind == "picture":
                out.append(self._picture(first, box, space, number, cut, pictures, smaller))
            else:
                out.append((_text_properties(kind, lines, self.page, self.size, space),
                            _lines_runs(lines, self.size)))
        return out

    def _picture(self, region, box, space, number, cut, pictures, smaller) -> tuple[str, str]:
        """An equation when it can be rebuilt whole, editable labels over a drawing, or a crop."""
        before = f'<w:spacing w:before="{int(space * 20)}" w:after="0"/>'
        inside = [d for d in self.boxes if d[0] >= region.left - 1 and d[2] <= region.right + 1
                  and d[1] >= region.bottom - 1 and d[3] <= region.top + 1]
        latex = pdf_math.to_latex(region.glyphs, inside) if region.glyphs else None
        if latex is not None:
            ink = [g for g in region.glyphs if not g.char.isspace()]
            points = max(g.size for g in ink)
            return (before + _placement(region.left, region.right, self.page), _equation(latex, points))
        drawn = any(d[3] - d[1] >= 3 and d[2] - d[0] >= 3 for d in inside)
        pieces = H.editable_pieces(region.glyphs, self.size) if drawn and region.glyphs else []
        if pieces:
            data, _ = cut(number, box, hide=H.origins(pieces))
        else:
            data, box = cut(number, box, trim=True)
        wide, high = box[2] - box[0], box[3] - box[1]
        scale = min(smaller, (self.page.content + 8) / wide)
        picture = pictures.drawing(data, wide * scale, high * scale)
        if not pieces:
            return (before + _placement(box[0], box[2], self.page), picture)
        indent = max(box[0] - self.page.left, 0.0)
        return (before + f'<w:ind w:left="{int(indent * 20)}"/>',
                picture + _labels(pieces, pictures, box[0], box[3], indent, scale))


def _paragraphs(items: list[tuple], section: str = "") -> str:
    items = items or [("", "")]
    return "".join(f"<w:p><w:pPr>{properties}{section if i == len(items) - 1 else ''}</w:pPr>{runs}</w:p>"
                   for i, (properties, runs) in enumerate(items))


def _columns_table(left: _Flow, right: _Flow, cells: tuple, page: _Page) -> str:
    """Two borderless cells: each column stays where it was and stays editable."""
    widths = [int(round((cells[0] - page.left) * 20)), int(round((page.right - cells[0]) * 20))]
    none = "".join(f'<w:{side} w:val="nil"/>' for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
    zero = "".join(f'<w:{side} w:w="0" w:type="dxa"/>' for side in ("top", "left", "bottom", "right"))
    cell = "".join(f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>{_paragraphs(content)}</w:tc>'
                   for width, content in zip(widths, cells[1:]))
    grid = "".join(f'<w:gridCol w:w="{width}"/>' for width in widths)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:tblBorders>{none}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/><w:tblCellMar>{zero}</w:tblCellMar></w:tblPr>'
            f"<w:tblGrid>{grid}</w:tblGrid><w:tr>{cell}</w:tr></w:tbl>")


def _page(number: int, glyphs, boxes, width: float, height: float, cut, pictures: _Pictures,
          closes: bool, scan=None) -> tuple[str, str]:
    """``(body XML, section properties)`` of one page."""
    glyphs = H.compose(glyphs)
    x = H._gutter(H._bands(glyphs), H.body_size(glyphs), width) if glyphs else None
    empty = all(g.char.isspace() for g in glyphs)
    if empty or x is not None and not H.clean_columns(boxes):
        # the page as designed; its plain text lifted off and retyped on top
        page = _Page([], width, height)
        page.left, page.right, page.top, page.bottom = 0.0, width, 0.0, 0.0
        pieces = [] if empty else H.editable_pieces(glyphs, H.body_size(glyphs))
        read = scan(number, (width, height)) if empty and scan is not None else []
        if read:
            data, _ = cut(number, (0, 0, width, height), erase=tuple(line[1:6] for line in read))
        else:
            data, _ = cut(number, (0, 0, width, height), hide=H.origins(pieces) if pieces else None)
        run = pictures.drawing(data, width * 0.985, height * 0.985)
        run += _labels(pieces, pictures, 0.0, height, 0.0, 0.985)
        for text, left, bottom, right, top, _paper, ink in read:
            points = max(min((top - bottom) * 0.82, 48.0), 5.0)
            estimate = _width(text, "Arial", points, False)
            squeeze = min(max(int(98 * (right - left) / estimate), 65), 130) if estimate else 100
            glyph = H.Glyph("x", left, bottom, right, top, points, bottom, "Arial", ink)
            run += pictures.text_box(_run(text, glyph, 0, points, squeeze), left * 0.985,
                                     (height - top) * 0.985, (right - left) * 1.2, 1.35 * points)
        properties = '<w:spacing w:before="0" w:after="0"/>'
        return _paragraphs([(properties, run)], page.section() if closes else ""), page.section()
    whole = _Page(H.grouped(glyphs, boxes), width, height)
    zones = H.zones(glyphs, boxes, x) if x is not None else [("full", (glyphs, boxes))]
    plans: list[tuple] = []
    floor = whole.height - whole.top
    for kind, *parts in zones:
        if kind == "full":
            flows = [_Flow(*parts[0], whole, width, height)]
        else:
            flows = []
            for side, (part, drawings) in enumerate(parts):
                cell = _Page(H.grouped(part, drawings), width, height)
                cell.left, cell.right = (whole.left, x) if side == 0 else (max(x, cell.left - 2), whole.right)
                flows.append(_Flow(part, drawings, cell, width, height))
        floor = min([flow.plan(floor) for flow in flows])
        plans.append((kind, flows))
    # a zone is as tall as its tallest column
    tallest = [max(flows, key=lambda f: sum(f.spaces) + f.texts + f.tall) for _, flows in plans]
    closer, smaller = _fit([s for f in tallest for s in f.spaces], sum(f.texts for f in tallest),
                           sum(f.tall for f in tallest), whole.height - whole.top - min(whole.bottom, 24.0) - 6)
    section = whole.section()
    body = ""
    for index, (kind, flows) in enumerate(plans):
        last = index == len(plans) - 1
        items = [flow.emit(number, cut, pictures, closer, smaller) for flow in flows]
        if kind == "full":
            body += _paragraphs(items[0], section if last and closes else "")
        else:
            body += _columns_table(flows[0], flows[1], (x, *items), whole)
            if last:  # a table cannot end a section: a hairline paragraph does
                body += _paragraphs([('<w:spacing w:line="20" w:lineRule="exact"/>', "")],
                                    section if closes else "")
    return body or _paragraphs([], section if closes else ""), section


_STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    f'<w:styles xmlns:w="{_W}">'
    '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Cambria" w:hAnsi="Cambria"/>'
    '<w:sz w:val="20"/><w:lang w:val="es-ES"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
    '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
    '</w:docDefaults>'
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
    + "".join(f'<w:style w:type="paragraph" w:styleId="Heading{i}"><w:name w:val="heading {i}"/>'
              f'<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
              f'<w:pPr><w:keepNext/><w:outlineLvl w:val="{i - 1}"/></w:pPr></w:style>' for i in (1, 2, 3))
    + "</w:styles>")


def render(pages, cut, title: str = "", scan=None) -> bytes:
    """DOCX bytes (deterministic) from ``pdfium.layout`` pages.

    ``scan(number, size)`` reads a page that has no text (``pdfium.scan_lines``).
    ``cut(number, box, trim=False, hide=None, erase=())`` returns ``(png, box)`` of a piece of a page.
    """
    pictures = _Pictures()
    body: list[str] = []
    last_section = '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
    for number, (glyphs, boxes, (width, height)) in enumerate(pages):
        content, last_section = _page(number, glyphs, boxes, width, height, cut, pictures,
                                      number < len(pages) - 1, scan)
        body.append(content)
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<w:document xmlns:w="{_W}" xmlns:r="{_R}" xmlns:wp="{_WP}" xmlns:a="{_A}" '
                f'xmlns:pic="{_PIC}" xmlns:wps="{_WPS}" xmlns:m="{math_omml.NAMESPACE}"><w:body>{"".join(body)}{last_section}</w:body></w:document>')
    links = "".join(f'<Relationship Id="rIdImg{i}" Type="{_R}/image" Target="media/{name}"/>'
                    for i, (name, _) in enumerate(pictures.parts, 1))
    types = _CONTENT_TYPES.replace("{images}", '<Default Extension="png" ContentType="image/png"/>')
    texts = [("[Content_Types].xml", types), ("_rels/.rels", _RELS), ("docProps/core.xml", _core(title)),
             ("word/_rels/document.xml.rels", _DOC_RELS.replace("</Relationships>", links + "</Relationships>")),
             ("word/document.xml", document), ("word/styles.xml", _STYLES)]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as package:
        members = [(name, _ILEGAL.sub("", text).encode("utf-8"), zipfile.ZIP_DEFLATED) for name, text in texts]
        # PNG is compressed already: storing it saves time and loses nothing
        members += [(f"word/media/{name}", data, zipfile.ZIP_STORED) for name, data in pictures.parts]
        for name, data, method in members:
            info = zipfile.ZipInfo(name, _FECHA)
            info.compress_type = method
            package.writestr(info, data)
    return out.getvalue()
