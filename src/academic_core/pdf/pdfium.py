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
                    text = _join_fragments(textpage, raw, textpage.get_text_range())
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


def layout(data: bytes):
    """Per page: ``(glyphs, drawing boxes, size)`` for ``documents.pdf_hybrid``."""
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
                textpage = page.get_textpage()
                width, height = page.get_size()
                glyphs = []
                name, flags = ctypes.create_string_buffer(128), ctypes.c_int()
                x, y = ctypes.c_double(), ctypes.c_double()
                for index in range(textpage.count_chars()):
                    code = raw.FPDFText_GetUnicode(textpage.raw, index)
                    if not code or 0xD800 <= code <= 0xDFFF:
                        continue
                    left, bottom, right, top = textpage.get_charbox(index)
                    raw.FPDFText_GetCharOrigin(textpage.raw, index, x, y)
                    raw.FPDFText_GetFontInfo(textpage.raw, index, name, 128, ctypes.byref(flags))
                    char = chr(code)
                    glyphs.append(Glyph(" " if code < 32 else char, left, bottom, right, top,
                                        raw.FPDFText_GetFontSize(textpage.raw, index), y.value,
                                        name.value.decode("latin-1")))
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
                        colour = [ctypes.c_uint() for _ in range(4)]
                        if not stroke.value and raw.FPDFPageObj_GetFillColor(item.raw, *colour) and all(
                                c.value >= 250 for c in colour[:3]):
                            continue  # nor does a white background
                    # named get_bounds from pypdfium2 5, get_pos before
                    where = getattr(item, "get_bounds", None) or item.get_pos
                    left, bottom, right, top = where()
                    left, bottom = max(left, 0.0), max(bottom, 0.0)
                    right, top = min(right, width), min(top, height)
                    area = max(right - left, 0) * max(top - bottom, 0)
                    if right >= left and top >= bottom and area < 0.9 * width * height:
                        boxes.append((left, bottom, right, top))
                pages.append((glyphs, boxes, (width, height)))
                textpage.close()
                page.close()
        finally:
            document.close()
    return pages


def crops(data: bytes, dpi: int = 200):
    """``picture(ref)`` cutting ``crop:page:left:bottom:right:top`` out of the pages."""
    pdfium = _module()
    rendered: dict[int, tuple] = {}

    def picture(ref: str) -> bytes:
        _, number, *box = ref.split(":")
        number, (left, bottom, right, top) = int(number), map(float, box)
        if number not in rendered:
            rendered.clear()  # pictures are asked for in page order: keep one page
            with _LOCK:
                document = pdfium.PdfDocument(data)
                try:
                    page = document[number]
                    scale = min(dpi / 72, _MAX_SIDE / max(page.get_size()))
                    rendered[number] = (page.render(scale=scale).to_pil(), scale, page.get_size()[1])
                    page.close()
                finally:
                    document.close()
        image, scale, height = rendered[number]
        buffer = io.BytesIO()
        image.crop((int(left * scale), int((height - top) * scale),
                    int(right * scale) + 1, int((height - bottom) * scale) + 1)).save(buffer, "PNG")
        return buffer.getvalue()

    return picture
