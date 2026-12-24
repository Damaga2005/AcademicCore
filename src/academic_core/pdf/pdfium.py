"""PDFium (optional, BSD/Apache): better text than pypdf, and page rendering.

PDFium is not thread safe, so every call here holds one lock.
"""

from __future__ import annotations

import ctypes
import io
import re
import threading
from collections import Counter

from academic_core.documents import symbol_font
from academic_core.documents.pdf_text import repair

_LOCK = threading.Lock()
OCR_DPI = 200
#: largest rendered side in pixels, so a huge page cannot exhaust memory
_MAX_SIDE = 3500
_PRIVATE = re.compile("[\uf000-\uf0ff]")
_TEX_CONTROL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f]")


def _recover_tex_controls(textpage, raw, text: str) -> str:
    """Recover TeX control-code glyphs (CMSY minus, CMMI Greek, etc.) in running text.

    In PDFs produced by TeX without a ToUnicode table, slot 0 of CMSY (``−``) and
    slots 0..31 of CMMI/CMR arrive as raw ASCII control characters in
    ``get_text_range()``, which ``pdf_text.repair`` would otherwise strip.
    Fast-path: pages without control characters return immediately.
    """
    if not _TEX_CONTROL.search(text) or len(text) != textpage.count_chars():
        return text
    handle = textpage.raw
    buf, flags = ctypes.create_string_buffer(128), ctypes.c_int()
    box = [ctypes.c_double() for _ in range(4)]
    chars = list(text)
    for match in _TEX_CONTROL.finditer(text):
        index = match.start()
        code = ord(chars[index])
        generated = raw.FPDFText_IsGenerated(handle, index)
        raw.FPDFText_GetFontInfo(handle, index, buf, 128, ctypes.byref(flags))
        font = buf.value.decode("utf-8", "replace").split("+")[-1]
        height = 10.0
        if raw.FPDFText_GetCharBox(handle, index, *(ctypes.byref(b) for b in box)):
            height = abs(box[3].value - box[2].value)
        recovered = _slot(font, code, generated, height)
        if recovered and not (0xE000 <= ord(recovered) <= 0xF8FF):
            chars[index] = recovered
    return "".join(chars)


def _module():
    try:
        import pypdfium2
    except ImportError:
        return None
    return pypdfium2


def available() -> bool:
    return _module() is not None


def _private_use(textpage, raw) -> list[tuple[int, str]]:
    """``(code, font name)`` of each U+F0xx character, in text order."""
    found = []
    for index in range(textpage.count_chars()):
        code = raw.FPDFText_GetUnicode(textpage.raw, index)
        if 0xF000 <= code <= 0xF0FF:
            buffer, flags = ctypes.create_string_buffer(128), ctypes.c_int()
            raw.FPDFText_GetFontInfo(textpage.raw, index, buffer, 128, ctypes.byref(flags))
            found.append((code, buffer.value.decode("utf-8", "replace").split("+")[-1]))
    return found


def _loose_box(textpage, raw, index: int) -> tuple[float, float, float, float] | None:
    rect = raw.FS_RECTF()
    if not raw.FPDFText_GetLooseCharBox(textpage.raw, index, ctypes.byref(rect)):
        return None
    return rect.left, rect.bottom, rect.right, rect.top


def _same_line(before: tuple, after: tuple) -> str | None:
    """How to join two boxes split by a line break, or ``None`` to keep the break.

    Only text that continues to the right at the same height is joined (exponents,
    subscripts, formula pieces); fractions, new lines and new columns are not.
    """
    height = max(before[3] - before[1], after[3] - after[1], 1.0)
    overlap = min(before[3], after[3]) - max(before[1], after[1])
    gap = after[0] - before[2]
    if overlap < 0.35 * min(before[3] - before[1], after[3] - after[1]) or not -0.3 * height <= gap <= 2.5 * height:
        return None
    return " " if gap > 0.12 * height else ""


def _join_fragments(textpage, raw, text: str) -> str:
    """``text`` without the line breaks that fall inside one visual line."""
    # character indexes of the page only line up with the string without surrogates
    if len(text) != textpage.count_chars():
        return text
    lines = text.split("\r\n")
    out, position, previous = [lines[0]], len(lines[0]), lines[0]
    for line in lines[1:]:
        start = position + 2
        joint = None
        head, tail = out[-1].rstrip(), line.lstrip()
        if head and tail:
            left = _loose_box(textpage, raw, position - (len(previous) - len(previous.rstrip())) - 1)
            right = _loose_box(textpage, raw, start + (len(line) - len(tail)))
            if left and right:
                joint = _same_line(left, right)
        if joint is None:
            out.append(line)
        else:
            out[-1] = head + joint + tail
        position, previous = start + len(line), line
    return "\r\n".join(out)


def _read(data: bytes, limit: int | None = None) -> tuple[list[str], list[list[bool]], list, int]:
    """Raw text of each page and, for its private-use characters, the accent flags."""
    pdfium = _module()
    from pypdfium2 import raw

    texts, glyphs = [], []
    with _LOCK:
        document = pdfium.PdfDocument(data)
        try:
            total, count = 0, len(document)
            for number in range(count):
                page = document[number]
                textpage = page.get_textpage()
                try:
                    raw_text = _recover_tex_controls(textpage, raw, textpage.get_text_range())
                    text = _join_fragments(textpage, raw, raw_text)
                    text = text.replace("\r\n", "\n").replace("\r", "\n")
                    glyphs.append(_private_use(textpage, raw) if _PRIVATE.search(text) else [])
                    texts.append(text)
                finally:
                    textpage.close()
                    page.close()
                total += len(text)
                if limit is not None and total >= limit:
                    break
        finally:
            document.close()
    profile: dict[str, Counter] = {}
    for page_glyphs in glyphs:
        for code, font in page_glyphs:
            profile.setdefault(font, Counter())[code] += 1
    accent_fonts = {font for font, codes in profile.items() if symbol_font.is_accent_font(font, codes)}
    flags = [[font in accent_fonts for _code, font in page_glyphs] for page_glyphs in glyphs]
    return texts, flags, glyphs, count


def page_texts(data: bytes, limit: int | None = None) -> list[str]:
    """Running text of each page; stops early once ``limit`` characters are reached."""
    return texts_and_count(data, limit)[0]


def texts_and_count(data: bytes, limit: int | None = None) -> tuple[list[str], int]:
    """:func:`page_texts` plus the page count of the file, opening it once."""
    texts, flags, _glyphs, count = _read(data, limit)
    return [repair(symbol_font.accents(text, page)) for text, page in zip(texts, flags)], count


def _layout(page) -> list[tuple]:
    """Text boxes of a page as ``(bottom, top, left, right, text)``."""
    text = page.get_textpage()
    try:
        boxes = []
        for index in range(text.count_rects()):
            left, bottom, right, top = text.get_rect(index)
            value = " ".join(text.get_text_bounded(left, bottom, right, top).split())
            if value:
                boxes.append((bottom, top, left, right, value))
        return boxes
    finally:
        text.close()


def _lines(boxes: list[tuple], accent_codes: set[int]) -> str:
    """Lines rebuilt from text boxes: wide horizontal gaps stay wide."""
    boxes = sorted(boxes, key=lambda b: (-b[0], b[2]))
    lines: list[list] = []
    for box in boxes:
        height = max(box[1] - box[0], 1.0)
        if lines and abs(lines[-1][0][0] - box[0]) < 0.45 * height:
            lines[-1].append(box)
        else:
            lines.append([box])
    drop = {code: None for code in accent_codes}
    out = []
    for line in lines:
        line.sort(key=lambda b: b[2])
        parts, edge = [], None
        for bottom, top, left, right, value in line:
            if edge is not None:
                parts.append("    " if left - edge > 1.2 * max(top - bottom, 1.0) else " ")
            parts.append(value)
            edge = right
        value = "".join(parts).translate(drop)
        if value.strip():
            out.append(repair(value))
    return "\n".join(out)


def page_layouts(data: bytes) -> list[str]:
    _texts, flags, glyphs, _count = _read(data)
    pdfium = _module()
    out = []
    with _LOCK:
        document = pdfium.PdfDocument(data)
        try:
            for number in range(len(document)):
                page = document[number]
                try:
                    # codes that on this page are only ever accents
                    pairs = list(zip(glyphs[number], flags[number]))
                    only = {code for (code, _), flag in pairs if flag}
                    only -= {code for (code, _), flag in pairs if not flag}
                    out.append(_lines(_layout(page), only))
                finally:
                    page.close()
        finally:
            document.close()
    return out


def page_count(data: bytes) -> int:
    pdfium = _module()
    with _LOCK:
        document = pdfium.PdfDocument(data)
        try:
            return len(document)
        finally:
            document.close()


def render_png(data: bytes, number: int, dpi: int = OCR_DPI, *, colour: bool = False,
               marks=None) -> bytes:
    """PNG of one page (needs Pillow); grayscale unless ``colour``.

    ``marks(page_text) -> [(start, end)]`` highlights those characters on the image.
    """
    pdfium = _module()
    with _LOCK:
        document = pdfium.PdfDocument(data)
        try:
            page = document[number]
            scale = min(dpi / 72, _MAX_SIDE / max(page.get_size()))
            image = page.render(scale=scale, grayscale=not colour and marks is None).to_pil()
            if marks is not None:
                image = _highlight(page, image, marks)
            page.close()
        finally:
            document.close()
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def _highlight(page, image, marks):
    from PIL import Image, ImageChops, ImageDraw

    textpage = page.get_textpage()
    try:
        text = textpage.get_text_range()
        # indexes only line up with characters when there are no surrogates
        spans = marks(text) if len(text) == textpage.count_chars() else []
        width, height = page.get_size()
        image = image.convert("RGB")
        overlay = Image.new("RGB", image.size, (255, 255, 255))
        draw = ImageDraw.Draw(overlay)
        fx, fy = image.width / width, image.height / height
        for start, end in spans:
            for index in range(start, end):
                left, bottom, right, top = textpage.get_charbox(index, loose=True)
                if right > left and top > bottom:
                    draw.rectangle((left * fx, (height - top) * fy, right * fx, (height - bottom) * fy),
                                   fill=(255, 224, 80))
        return ImageChops.multiply(image, overlay) if spans else image
    finally:
        textpage.close()


#: what the first slots of the TeX fonts hold, for PDFs that do not say Unicode
_OT1 = "ΓΔΘΛΞΠΣΥΦΨΩ"
_TEX_SLOTS = {
    "CMSY": "−⋅×∗÷⋄±∓⊕⊖⊗⊘⊙◯∘∙≍≡⊆⊇≤≥⪯⪰∼≈⊂⊃≪≫≺≻←",
    "CMMI": _OT1 + "αβγδϵζηθικλμνξπρστυϕχψ",
    "CMR": _OT1, "CMBX": _OT1, "CMTI": _OT1,
}


def _slot(font: str, code: int, generated: int, height: float = 10.0) -> str | None:
    """The character a control code stands for in a TeX font, None when unknown."""
    if generated == 1:
        return None  # a space the reader made up
    name = font.split("+")[-1].upper().replace("CMBSY", "CMSY").replace("CMMIB", "CMMI")
    if name.startswith(("CMEX", "MSAM", "MSBM", "MTEX")):
        return chr(0xE000 + code)  # a drawn symbol known only by its TeX code
    if code == 2 and height < 1.5 and not name.startswith("CMSY"):
        return "-"  # the reader's mark for a word broken at the end of a line
    table = _TEX_SLOTS.get(name.rstrip("0123456789"), "")
    return table[code] if code < len(table) else None


def layout(data: bytes):
    """Per page: ``(glyphs, drawing boxes, size)`` for ``documents.pdf_hybrid``.

    Coordinates are those of the visible page. A rotated page comes without
    glyphs, so that it is kept as a picture.
    """
    import ctypes

    from academic_core.documents.pdf_hybrid import Glyph

    pdfium = _module()
    raw = pdfium.raw
    pages = []
    with _LOCK:
        document = pdfium.PdfDocument(data)
        try:
            for number in range(len(document)):
                page = document[number]
                width, height = page.get_size()
                if page.get_rotation():
                    pages.append(([], [], (width, height)))
                    page.close()
                    continue
                x0, y0 = page.get_cropbox()[:2]
                textpage = page.get_textpage()
                handle = textpage.raw
                glyphs, fonts = [], {}
                objects = 0
                name, flags = ctypes.create_string_buffer(128), ctypes.c_int()
                x, y = ctypes.c_double(), ctypes.c_double()
                box = [ctypes.c_double() for _ in range(4)]
                rgba = [ctypes.c_uint() for _ in range(4)]
                matrix = raw.FS_MATRIX()
                for index in range(textpage.count_chars()):
                    code = raw.FPDFText_GetUnicode(handle, index)
                    if 0xD800 <= code <= 0xDFFF:
                        continue
                    raw.FPDFText_GetCharBox(handle, index, *box)
                    left, right, bottom, top = (value.value for value in box)
                    raw.FPDFText_GetCharOrigin(handle, index, x, y)
                    # one look per text object: font, size and colour are shared
                    item = raw.FPDFText_GetTextObject(handle, index)
                    key = ctypes.addressof(item.contents) if item else None
                    style = fonts.get(key) if key else None
                    if style is None:
                        raw.FPDFText_GetFontInfo(handle, index, name, 128, ctypes.byref(flags))
                        size = raw.FPDFText_GetFontSize(handle, index)
                        if raw.FPDFText_GetMatrix(handle, index, matrix):
                            size *= (matrix.c ** 2 + matrix.d ** 2) ** 0.5 or 1.0
                        colour = 0
                        if raw.FPDFText_GetFillColor(handle, index, *rgba):
                            colour = (rgba[0].value << 16) | (rgba[1].value << 8) | rgba[2].value
                        objects += 1
                        upright = abs(matrix.b) < 1e-3 and abs(matrix.c) < 1e-3
                        style = (name.value.decode("latin-1"), size, colour, objects if upright else -1)
                        if key:
                            fonts[key] = style
                    char = chr(code) if code >= 32 else " "
                    if code <= 32 and code not in (10, 13) and (right - left > 1 or top - bottom > 2):
                        # TeX fonts that do not say Unicode: the code is the slot in the font
                        slot = _slot(style[0], code, raw.FPDFText_IsGenerated(handle, index), top - bottom)
                        if slot is None and code != 32 and code != 9:
                            continue
                        char = slot or " "
                    elif code < 32 and code not in (9, 10, 13):
                        continue
                    elif not code:
                        continue
                    glyphs.append(Glyph(char, left - x0, bottom - y0,
                                        right - x0, top - y0, style[1], y.value - y0, style[0], style[2],
                                        style[3], x.value - x0))
                boxes = []
                for item in page.get_objects():
                    if item.type not in (raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_IMAGE,
                                         raw.FPDF_PAGEOBJ_SHADING, raw.FPDF_PAGEOBJ_FORM):
                        continue
                    if item.type == raw.FPDF_PAGEOBJ_PATH:
                        fill, stroke = ctypes.c_int(), ctypes.c_int()
                        raw.FPDFPath_GetDrawMode(item.raw, fill, stroke)
                        if not fill.value and not stroke.value:
                            continue  # a clipping path draws nothing
                        if not stroke.value and raw.FPDFPageObj_GetFillColor(item.raw, *rgba) and all(
                                c.value >= 250 for c in rgba[:3]):
                            continue  # nor does a white background
                    # named get_bounds from pypdfium2 5, get_pos before
                    where = getattr(item, "get_bounds", None) or item.get_pos
                    left, bottom, right, top = where()
                    left, bottom = max(left - x0, 0.0), max(bottom - y0, 0.0)
                    right, top = min(right - x0, width), min(top - y0, height)
                    area = max(right - left, 0) * max(top - bottom, 0)
                    if right >= left and top >= bottom and area < 0.9 * width * height:
                        boxes.append((left, bottom, right, top))
                pages.append((glyphs, boxes, (width, height)))
                textpage.close()
                page.close()
        finally:
            document.close()
    return pages


class Cutter:
    """Pieces of the pages as PNG; the last page drawn is kept."""

    def __init__(self, data: bytes, dpi: int = 200):
        self.data, self.dpi, self._page = data, dpi, None

    def _render(self, number: int, hide=None):
        key = (number, hide)
        if self._page is None or self._page[0] != key:
            pdfium = _module()
            with _LOCK:
                document = pdfium.PdfDocument(self.data)
                try:
                    page = document[number]
                    scale = min(self.dpi / 72, _MAX_SIDE / max(page.get_size()))
                    if hide is not None:
                        _hide_text(pdfium.raw, page, hide)
                    self._page = (key, page.render(scale=scale).to_pil(), scale, page.get_size()[1])
                    page.close()
                finally:
                    document.close()
        return self._page[1:]

    def cut(self, number: int, box, *, trim: bool = False, hide=None, erase=()):
        """``(png, box)``; with ``trim`` the box shrinks to the ink it holds.

        ``hide`` (glyph origins) is left out, to lay editable text over the piece.
        """
        from PIL import Image, ImageChops

        image, scale, height = self._render(number, hide)
        left, bottom, right, top = box
        area = (int(left * scale), int((height - top) * scale),
                int(right * scale) + 1, int((height - bottom) * scale) + 1)
        piece = image.crop(area).convert("RGB")
        if erase:
            from PIL import ImageDraw

            draw = ImageDraw.Draw(piece)
            for a, b, c, d, paper in erase:  # points of the page, and the colour around them
                draw.rectangle((a * scale - area[0], (height - d) * scale - area[1],
                                c * scale - area[0], (height - b) * scale - area[1]), fill=paper)
        if trim:
            ink = ImageChops.difference(piece, Image.new("RGB", piece.size, (255, 255, 255))).getbbox()
            if ink:
                piece = piece.crop(ink)
                left, top = (area[0] + ink[0]) / scale, height - (area[1] + ink[1]) / scale
                right, bottom = left + piece.width / scale, top - piece.height / scale
        red, green, blue = piece.split()
        if max(ImageChops.difference(red, green).getextrema()[1],
               ImageChops.difference(green, blue).getextrema()[1]) <= 12:
            piece = green  # black on white: one channel says it all, a third of the bytes
        buffer = io.BytesIO()
        piece.save(buffer, "PNG", compress_level=4)
        return buffer.getvalue(), (left, bottom, right, top)


def _hide_text(raw, page, wanted: frozenset) -> None:
    """Make invisible the text objects whose every glyph is in ``wanted``.

    ``wanted`` holds glyph origins of the visible page, rounded to a tenth.
    """
    import ctypes

    x0, y0 = page.get_cropbox()[:2]
    textpage = page.get_textpage()
    handle = textpage.raw
    x, y = ctypes.c_double(), ctypes.c_double()
    hidden: dict[int, list] = {}  # object address -> [object, every glyph wanted]
    try:
        for index in range(textpage.count_chars()):
            code = raw.FPDFText_GetUnicode(handle, index)
            item = raw.FPDFText_GetTextObject(handle, index)
            if code <= 32 or not item:
                continue
            raw.FPDFText_GetCharOrigin(handle, index, x, y)
            entry = hidden.setdefault(ctypes.addressof(item.contents), [item, True])
            entry[1] = entry[1] and (round(x.value - x0, 1), round(y.value - y0, 1)) in wanted
        for item, every in hidden.values():
            if every:
                raw.FPDFTextObj_SetTextRenderMode(item, raw.FPDF_TEXTRENDERMODE_INVISIBLE)
    finally:
        textpage.close()


def crops(data: bytes, dpi: int = 200):
    """``picture(ref)`` cutting ``crop:page:left:bottom:right:top`` out of the pages."""
    cutter = Cutter(data, dpi)

    def picture(ref: str) -> bytes:
        _, number, *box = ref.split(":")
        return cutter.cut(int(number), tuple(map(float, box)))[0]

    return picture


def scan_lines(cutter: "Cutter", number: int, size, read) -> list[tuple]:
    """``(text, left, bottom, right, top, paper, ink)`` for the surely read lines of a page image.

    ``paper`` is the colour around the line and ``ink`` that of its letters (as
    ``0xRRGGBB``); lines on an uneven background are skipped.
    """
    from PIL import Image, ImageStat

    width, height = size
    png, _ = cutter.cut(number, (0, 0, width, height))
    image = Image.open(io.BytesIO(png)).convert("RGB")
    scale = image.width / width
    found = []
    for text, left, top, right, bottom in read(png):
        pad = 4
        ring = image.crop((max(left - pad, 0), max(top - pad, 0), right + pad, top))
        if ring.width < 1 or ring.height < 1:
            continue
        stats = ImageStat.Stat(ring)
        if max(stats.stddev) > 18:
            continue  # not plain paper: erasing would leave a patch
        paper = tuple(int(v) for v in stats.median)
        pixels = image.crop((left, top, right, bottom)).getdata()
        letters = sorted((p for p in pixels if sum(paper) - sum(p) > 120), key=sum)
        ink = letters[len(letters) // 4] if letters else (0, 0, 0)
        found.append((text, left / scale, height - (bottom + 1) / scale, right / scale, height - (top - 1) / scale,
                      paper, (ink[0] << 16) | (ink[1] << 8) | ink[2]))
    return found
