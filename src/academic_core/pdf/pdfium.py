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
                    text = textpage.get_text_range().replace("\r\n", "\n").replace("\r", "\n")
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


def render_png(data: bytes, number: int, dpi: int = OCR_DPI) -> bytes:
    """Grayscale PNG of one page (needs Pillow)."""
    pdfium = _module()
    with _LOCK:
        document = pdfium.PdfDocument(data)
        try:
            page = document[number]
            scale = min(dpi / 72, _MAX_SIDE / max(page.get_size()))
            image = page.render(scale=scale, grayscale=True).to_pil()
            page.close()
        finally:
            document.close()
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()
