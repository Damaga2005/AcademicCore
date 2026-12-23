"""Editable text from a PDF page, keeping what text cannot say as exact crops.

A PDF only says where each glyph sits. Prose lines become paragraphs (with
their exponents and indices); formulas, figures and tables stay as pictures cut
from the page, so nothing is guessed. Pure layout logic: the glyphs come from
``pdf.pdfium.layout`` and the caller renders the crops.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

from academic_core.documents import ast as A
from academic_core.documents.pdf_text import repair

#: fonts that only typeset mathematics
_MATH_FONT = re.compile(r"CM(MI|SY|EX|BSY|MIB)|MSAM|MSBM|EUFM|EUSM|RSFS|Math|Symbol|MTEX|MTMI|MTSY", re.I)
_EXTENSIBLE = re.compile(r"CMEX|MTEX|txex|pxex", re.I)
_MATH_CHAR = re.compile("[=<>+±×÷∑∏∫∮√∞∂∇≤≥≠≈≡∈∉⊂⊆∪∩→←↔⇒⇔⟶⟹⟺∀∃·∘|^−]")
#: symbol fonts whose character codes do not say what they draw
_UNMAPPED = re.compile(r"CorePI|MathematicalPi|(Accent|Optr|Grk|PBB)2k|MT-?Extra|Wingdings", re.I)
_PROSE_WORD = re.compile(r"[^\W\d_]{3,}")
_MARKER = re.compile(r"^(\(?[a-z0-9]{1,2}\)|\d{1,2}\.|[•▪‣-])\s")
_UP = str.maketrans("0123456789+-−=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ⁿⁱ")
_DOWN = str.maketrans("0123456789+-−=()aehiklmnoprstx", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢₖₗₘₙₒₚᵣₛₜₓ")


@dataclass
class Glyph:
    char: str
    left: float
    bottom: float
    right: float
    top: float
    size: float = 0.0
    baseline: float = 0.0
    font: str = ""


@dataclass
class Region:
    """A horizontal slice of the page: a text line or a picture."""

    left: float
    bottom: float
    right: float
    top: float
    picture: bool = False
    glyphs: list = field(default_factory=list)  # in reading order, spaces included

    def absorb(self, other: "Region") -> None:
        self.left, self.bottom = min(self.left, other.left), min(self.bottom, other.bottom)
        self.right, self.top = max(self.right, other.right), max(self.top, other.top)
        self.picture = self.picture or other.picture
        self.glyphs += other.glyphs


def body_size(glyphs) -> float:
    sizes = [g.size for g in glyphs if not g.char.isspace() and g.size > 1]
    return statistics.mode(round(s, 1) for s in sizes) if sizes else 10.0


def _bands(glyphs) -> list[Region]:
    """Group glyphs whose boxes overlap vertically."""
    inked = sorted((i for i, g in enumerate(glyphs) if not g.char.isspace() and g.top > g.bottom),
                   key=lambda i: -glyphs[i].top)
    groups: list[list[int]] = []
    floor = None
    for i in inked:
        g = glyphs[i]
        if floor is not None and g.top > floor + 0.5:
            groups[-1].append(i)
            floor = min(floor, g.bottom)
        else:
            groups.append([i])
            floor = g.bottom
    bands = []
    for members in groups:
        chosen = set(members)
        # spaces belong to the band when both neighbours do
        for i, g in enumerate(glyphs):
            if g.char.isspace() and i - 1 in chosen:
                chosen.add(i)
        inside = [glyphs[i] for i in sorted(chosen)]
        ink = [g for g in inside if not g.char.isspace()]
        bands.append(Region(min(g.left for g in ink), min(g.bottom for g in ink),
                            max(g.right for g in ink), max(g.top for g in ink), False, inside))
    return bands


def _needs_picture(band: Region, size: float) -> bool:
    ink = [g for g in band.glyphs if not g.char.isspace()]
    if any(_EXTENSIBLE.search(g.font) for g in ink):
        return True  # big operators, tall brackets, roots
    if any(_UNMAPPED.search(g.font) or g.char == "\ufffd" or "\ue000" <= g.char <= "\uf8ff" for g in ink):
        return True  # arrows, hats and operators that would come out as letters
    full = sorted({round(g.baseline, 1) for g in ink if g.size >= 0.85 * size})
    if full and full[-1] - full[0] > 0.55 * size:
        return True  # stacked: fraction, matrix, system
    math = sum(1 for g in ink if _MATH_FONT.search(g.font) or _MATH_CHAR.match(g.char))
    words = _PROSE_WORD.findall("".join(g.char for g in band.glyphs if not _MATH_FONT.search(g.font)))
    return len(words) < 3 and math >= 1 and math >= 0.15 * len(ink)


def _gutter(bands, size: float, width: float) -> float | None:
    """The x of the white strip between two columns, if the page has one."""
    votes: dict[int, int] = {}
    for band in bands:
        ink = sorted((g for g in band.glyphs if not g.char.isspace()), key=lambda g: g.left)
        edge = ink[0].right
        for g in ink[1:]:
            middle = (edge + g.left) / 2
            if g.left - edge > 1.2 * size and 0.35 * width < middle < 0.65 * width:
                for x in range(int(edge) + 3, int(g.left) - 2):
                    votes[x] = votes.get(x, 0) + 1
            edge = max(edge, g.right)
    if not votes:
        return None
    x = max(votes, key=votes.get)
    wide = [b for b in bands if sum(not g.char.isspace() for g in b.glyphs) >= 10]
    split = [b for b in wide
             if b.left < x < b.right and not any(g.left < x + 2 and g.right > x - 2
                                                 for g in b.glyphs if not g.char.isspace())]
    if len(wide) < 10 or len(split) < 0.35 * len(wide):
        return None
    # both halves must read as prose: a table or aligned equations are not columns
    prose = sum(1 for b in split if all(
        _PROSE_WORD.search("".join(g.char for g in b.glyphs if (g.left >= x) == side))
        for side in (False, True)))
    return float(x) if prose >= 0.6 * len(split) else None


def regions(glyphs, boxes=()) -> list[Region]:
    """Text lines and pictures of one page, top to bottom.

    ``boxes`` are drawings and images ``(left, bottom, right, top)``.
    """
    size = body_size(glyphs)
    found = _bands(glyphs)
    for band in found:
        band.picture = _needs_picture(band, size)
    for left, bottom, right, top in boxes:
        found.append(Region(left, bottom, right, top, True))
    found.sort(key=lambda r: -r.top)
    merged: list[Region] = []
    for region in found:
        last = merged[-1] if merged else None
        if last is not None:
            gap = last.bottom - region.top
            touching = gap < -0.5
            # limits, numerators and rows of one formula sit close to each other
            close = last.picture and region.picture and gap < 0.7 * size
            if close or (touching and (last.picture or region.picture)):
                last.absorb(region)
                continue
        merged.append(region)
    return merged


def line_text(region: Region, size: float) -> str:
    """The characters of a prose line, with raised and lowered ones marked."""
    full = [g.baseline for g in region.glyphs if not g.char.isspace() and g.size >= 0.85 * size]
    base = statistics.median(full) if full else 0.0
    out: list[str] = []
    run, direction = "", 0

    def flush() -> None:
        nonlocal run
        if not run:
            return
        while out and out[-1] == " ":  # "R ²" is one symbol
            out.pop()
        if run.strip() in ("′", "″", "‴"):
            out.append(run.strip())
            run = ""
            return
        table = _UP if direction > 0 else _DOWN
        converted = run.translate(table)
        if all(a != b or a.isspace() for a, b in zip(run, converted)):
            out.append(converted)
        else:
            mark = "^" if direction > 0 else "_"
            out.append(f"{mark}{run}" if len(run.strip()) == 1 else f"{mark}({run.strip()})")
        run = ""

    for g in region.glyphs:
        now = 0
        if full and not g.char.isspace() and g.size < 0.85 * size:
            now = 1 if g.baseline > base + 0.15 * size else -1 if g.baseline < base - 0.05 * size else 0
        if now != direction:
            flush()
            direction = now
        if now:
            run += g.char
        else:
            out.append("\n" if g.char in "\r\n" else g.char)
    flush()
    return re.sub(r"\s+", " ", repair("".join(out))).strip()


def page_blocks(glyphs, boxes=(), found=None) -> list[tuple[str, object]]:
    """``("text", str)``, ``("heading", str)`` and ``("picture", Region)`` in order."""
    size = body_size(glyphs)
    blocks: list[tuple[str, object]] = []
    previous: Region | None = None
    right_edge = max((g.right for g in glyphs if not g.char.isspace()), default=0.0)
    for region in regions(glyphs, boxes) if found is None else found:
        if region.picture:
            blocks.append(("picture", region))
            previous = None
            continue
        text = line_text(region, size)
        if not any(c.isalnum() for c in text):  # a stray accent or rule
            continue
        heading = statistics.median(g.size for g in region.glyphs if not g.char.isspace()) >= 1.15 * size
        joins = (previous is not None and blocks and blocks[-1][0] == "text" and not heading
                 and previous.bottom - region.top < 0.6 * size
                 and previous.right > right_edge - 4 * size and not _MARKER.match(text))
        if joins:
            before = str(blocks[-1][1])
            before = before[:-1] if before.endswith("-") and text[:1].islower() else before + " "
            blocks[-1] = ("text", before + text)
        else:
            blocks.append(("heading" if heading else "text", text))
        previous = region
    return blocks


def build(pages, title: str = "") -> A.Document:
    """``pages`` yields ``(glyphs, boxes, (width, height))``; crops are ``crop:`` images.

    A page without text (a scan, a full drawing) is kept whole, and so is a
    two-column one.
    """
    children: list = []
    for number, (glyphs, boxes, (width, height)) in enumerate(pages):
        if not any(not g.char.isspace() for g in glyphs):
            children.append(_crop(number, (0, 0, width, height)))
            continue
        if _gutter(_bands(glyphs), body_size(glyphs), width) is not None:
            children.append(_crop(number, (0, 0, width, height)))  # reordering would cut it up
            continue
        found = regions(glyphs, boxes)
        for kind, value in page_blocks(glyphs, boxes, found):
            if kind == "picture":
                # a little margin, but never into the lines above or below
                above = min((r.bottom for r in found if r.bottom >= value.top - 0.5), default=height)
                below = max((r.top for r in found if r.top <= value.bottom + 0.5), default=0.0)
                box = (max(value.left - 2, 0), max(value.bottom - 2, min(below + 0.3, value.bottom), 0),
                       min(value.right + 2, width), min(value.top + 2, max(above - 0.3, value.top), height))
                if box[2] - box[0] > 4 and box[3] - box[1] > 4:
                    children.append(_crop(number, box))
            elif kind == "heading":
                children.append(A.heading(2, [A.text(str(value))]))
            else:
                children.append(A.paragraph((A.text(str(value)),)))
    return A.Document(A.Metadata(title=title), children=tuple(children))


def _crop(number: int, box) -> A.Node:
    left, bottom, right, top = box
    ref = f"crop:{number}:{left:.2f}:{bottom:.2f}:{right:.2f}:{top:.2f}"
    # shown at its printed size (CSS pixels are 96 per inch, PDF points 72)
    shown = A.image(ref, f"Fragmento de la página {number + 1}",
                    width=round((right - left) * 4 / 3), height=round((top - bottom) * 4 / 3))
    return A.paragraph((shown,))
