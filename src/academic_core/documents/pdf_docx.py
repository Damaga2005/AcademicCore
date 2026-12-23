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

from academic_core.documents import pdf_hybrid as H
from academic_core.documents.render_docx import _CONTENT_TYPES, _DOC_RELS, _FECHA, _ILEGAL, _RELS, _W, _core

_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
_EMU = 12700  # per point

#: PDF font names (TeX, PostScript) to the families Word machines have
_FAMILIES = (
    (r"cmtt|courier|consol|mono", "Courier New"),
    (r"cmss|arial|helvet|univers|nimbussan|liberationsans|dejavusans|sans", "Arial"),
    (r"calibri|carlito", "Calibri"),
    (r"cambria|caladea", "Cambria"),
    (r"times|nimbusrom|liberationserif|tex.?gyretermes", "Times New Roman"),
    (r"palatino|pagella", "Palatino Linotype"),
    (r"verdana", "Verdana"),
    (r"georgia", "Georgia"),
    (r"tahoma", "Tahoma"),
    (r"trebuchet", "Trebuchet MS"),
    (r"aptos", "Aptos"),
)
_BOLD = re.compile(r"bold|cmbx|cmb\d|black|semib|demi|[-,]bd\b", re.I)
_ITALIC = re.compile(r"italic|oblique|cm(ti|sl|mi|bxti|itt)|[-,]it\b", re.I)


def family(name: str) -> str:
    plain = name.split("+")[-1].lower().replace(" ", "")
    for pattern, word in _FAMILIES:
        if re.search(pattern, plain):
            return word
    return "Cambria"  # an unknown face is most often a book serif


def _run(text: str, glyph: H.Glyph, level: int, size: float) -> str:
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


def _page(number: int, glyphs, boxes, width: float, height: float, cut, pictures: _Pictures):
    """``(paragraphs as (properties, runs), page geometry)``."""
    glyphs = H.compose(glyphs)
    if H.stays_whole(glyphs, width):
        data, _ = cut(number, (0, 0, width, height))
        page = _Page([], width, height)
        page.left, page.right, page.top, page.bottom = 0.0, width, 0.0, 0.0
        run = pictures.drawing(data, width * 0.985, height * 0.985)
        return [('<w:spacing w:before="0" w:after="0"/><w:jc w:val="center"/>', run)], page
    size = H.body_size(glyphs)
    found = H.regions(glyphs, boxes)
    blocks = H.grouped(glyphs, boxes, found)
    page = _Page(blocks, width, height)
    placed: list[tuple] = []  # (kind, lines, gap, crop box)
    floor = page.height - page.top  # bottom of what has been placed
    for kind, lines in blocks:
        box = H.picture_box(lines[0], found, width, height) if kind == "picture" else None
        if kind == "picture" and not box:
            continue
        placed.append((kind, lines, max(floor - lines[0].top, 0.0), box))
        floor = min(floor, lines[-1].bottom)
    # part of each gap is already in the line height of the text
    spaces = [max(gap - 0.35 * size, 0.0) for _, _, gap, _ in placed]
    texts = sum(_text_height(lines, size) for kind, lines, _, _ in placed if kind in ("text", "heading"))
    tall = sum(box[3] - box[1] + 1.0 for _, _, _, box in placed if box)
    closer, smaller = _fit(spaces, texts, tall, page.height - page.top - min(page.bottom, 24.0) - 6)
    out: list[tuple[str, str]] = []
    for (kind, lines, gap, box), space in zip(placed, spaces):
        first = lines[0]
        space *= closer
        if kind == "rule":
            out.append((f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/></w:pBdr>'
                        f'<w:spacing w:before="0" w:after="0" w:line="{int(max(gap * closer, 2) * 20)}" '
                        f'w:lineRule="exact"/><w:ind w:left="{int(max(first.left - page.left, 0) * 20)}" '
                        f'w:right="{int(max(page.right - first.right, 0) * 20)}"/>', ""))
        elif kind == "picture":
            data, box = cut(number, box, trim=True)
            wide, high = box[2] - box[0], box[3] - box[1]
            scale = min(smaller, (page.content + 8) / wide)
            out.append((f'<w:spacing w:before="{int(space * 20)}" w:after="0"/>'
                        + _placement(box[0], box[2], page),
                        pictures.drawing(data, wide * scale, high * scale)))
        else:
            out.append((_text_properties(kind, lines, page, size, space), _lines_runs(lines, size)))
    return out, page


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


def render(pages, cut, title: str = "") -> bytes:
    """DOCX bytes (deterministic) from ``pdfium.layout`` pages.

    ``cut(number, box, trim=False)`` returns ``(png, box)`` of a piece of a page.
    """
    pictures = _Pictures()
    body: list[str] = []
    last_section = '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
    for number, (glyphs, boxes, (width, height)) in enumerate(pages):
        paragraphs, page = _page(number, glyphs, boxes, width, height, cut, pictures)
        if not paragraphs:
            paragraphs = [("", "")]
        for index, (properties, runs) in enumerate(paragraphs):
            closes = index == len(paragraphs) - 1 and number < len(pages) - 1
            section = page.section() if closes else ""
            body.append(f"<w:p><w:pPr>{properties}{section}</w:pPr>{runs}</w:p>")
        last_section = page.section()
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<w:document xmlns:w="{_W}" xmlns:r="{_R}" xmlns:wp="{_WP}" xmlns:a="{_A}" '
                f'xmlns:pic="{_PIC}"><w:body>{"".join(body)}{last_section}</w:body></w:document>')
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
