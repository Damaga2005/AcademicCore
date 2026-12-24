"""Editable text from a PDF page, keeping what text cannot say as exact crops.

A PDF only says where each glyph sits. Prose lines become paragraphs (with
their exponents and indices); formulas, figures and tables stay as pictures cut
from the page, so nothing is guessed. Pure layout logic: the glyphs come from
``pdf.pdfium.layout`` and the caller renders the crops.
"""
from __future__ import annotations

import bisect
import re
import statistics
import unicodedata
from dataclasses import dataclass, field

from academic_core.documents import ast as A
from academic_core.documents import pdf_math
from academic_core.documents.pdf_text import repair

#: fonts that only typeset mathematics
_MATH_FONT = re.compile(r"CM(MI|SY|EX|BSY|MIB)|MSAM|MSBM|EUFM|EUSM|RSFS|Math|Symbol|MTEX|MTMI|MTSY", re.I)
_FUNCTION_WORDS = {"sin", "cos", "tan", "sen", "log", "lim", "exp", "max", "min"}
_VECTOR_FONT = re.compile(r"BoldItalic|BoldIt\b|BXTI|CMMI", re.I)
_EXTENSIBLE = re.compile(r"CMEX|MTEX|txex|pxex", re.I)
_MATH_CHAR = re.compile("[=<>+±×÷∑∏∫∮√∞∂∇≤≥≠≈≡∈∉⊂⊆∪∩→←↔⇒⇔⟶⟹⟺∀∃·∘|^−]")
#: symbol fonts whose character codes do not say what they draw
_UNMAPPED = re.compile(r"CorePI|MathematicalPi|(Accent|Optr|Grk|PBB)2k|MT-?Extra|Wingdings", re.I)
#: spacing accents TeX prints on their own, and the mark each one stands for
_ACCENTS = {"´": "\u0301", "`": "\u0300", "¨": "\u0308", "ˆ": "\u0302", "˜": "\u0303", "¯": "\u0304"}
_BLACKBOARD = str.maketrans("CHNPQRZ", "ℂℍℕℙℚℝℤ")
_SCRIPT = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "𝒜ℬ𝒞𝒟ℰℱ𝒢ℋℐ𝒥𝒦ℒℳ𝒩𝒪𝒫𝒬ℛ𝒮𝒯𝒰𝒱𝒲𝒳𝒴𝒵")
#: arrows TeX builds by overlapping two glyphs
_JOINED = (("⇐⇒", "⟺"), ("=⇒", "⟹"), ("⇐=", "⟸"), ("−→", "⟶"), ("←−", "⟵"))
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
    colour: int = 0  # 0xRRGGBB
    obj: int = 0  # text object it was drawn by; -1 when it cannot be taken out (rotated)
    x: float = 0.0  # origin, which with the baseline identifies the glyph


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


def compose(glyphs: list) -> list:
    """Put loose accents back on their letter ("`" over "A" reads "À")."""
    out, merged = list(glyphs), set()
    for i, g in enumerate(glyphs):
        mark = _ACCENTS.get(g.char)
        if not mark:
            continue
        middle = (g.left + g.right) / 2
        # usually the next glyph, but accents on capitals can be drawn much later: look by place
        near = (i + 1, i + 2, i - 1)
        for j in (*near, *(k for k in range(len(glyphs)) if k not in near and k != i)):
            if not 0 <= j < len(glyphs) or j in merged:
                continue
            letter = glyphs[j]
            if g.char in "ˆ˜^~" and _VECTOR_FONT.search(letter.font):
                continue  # a unit vector's hat is mathematics, not spelling
            if (letter.char.isalpha() and not _MATH_FONT.search(letter.font) and letter.left - 0.5 <= middle <= letter.right + 0.5
                    and -0.7 * letter.size <= g.bottom - letter.top <= 0.4 * letter.size):
                base = "i" if letter.char == "ı" else letter.char
                whole = unicodedata.normalize("NFC", base + mark)
                if len(whole) != 1:
                    continue
                out[j] = Glyph(whole, letter.left, letter.bottom, letter.right, max(letter.top, g.top),
                               letter.size, letter.baseline, letter.font, letter.colour,
                               letter.obj, letter.x)
                out[i] = None
                merged.add(j)
                break
    return [g for g in out if g is not None]


def body_size(glyphs) -> float:
    sizes = [g.size for g in glyphs if not g.char.isspace() and g.size > 1]
    return statistics.mode(round(s, 1) for s in sizes) if sizes else 10.0


def _bands(glyphs) -> list[Region]:
    """Group glyphs whose boxes overlap vertically."""
    inked = sorted((i for i, g in enumerate(glyphs) if g.top > g.bottom and not g.char.isspace()),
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
    spaces = [g.char.isspace() for g in glyphs]
    for members in groups:
        members.sort()
        chosen: list[int] = []
        for i in members:
            chosen.append(i)
            after = i + 1  # the spaces that follow a glyph travel with its band
            while after < len(glyphs) and spaces[after]:
                chosen.append(after)
                after += 1
        ink = [glyphs[i] for i in members]
        bands.append(Region(min(g.left for g in ink), min(g.bottom for g in ink),
                            max(g.right for g in ink), max(g.top for g in ink), False,
                            [glyphs[i] for i in chosen]))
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


def zones(glyphs, boxes, x: float) -> list[tuple]:
    """A two-column page top to bottom: ``("full", glyphs, boxes)`` and
    ``("columns", (glyphs, boxes), (glyphs, boxes))``; ``x`` is the gutter.

    A line or drawing that crosses the gutter ends both columns above it.
    """
    size = body_size(glyphs)
    order = {id(g): i for i, g in enumerate(glyphs)}
    taken: set[int] = set()
    items: list[tuple] = []  # (top, side or None for full width, glyphs, boxes)
    crossing = [b for b in boxes if b[0] < x - 2 and b[2] > x + 2]
    for box in crossing:
        held = [g for g in glyphs if id(g) not in taken and box[3] - box[1] > 3 * size
                and box[0] <= (g.left + g.right) / 2 <= box[2] and box[1] <= (g.bottom + g.top) / 2 <= box[3]]
        taken.update(id(g) for g in held)
        items.append((box[3], None, held, [box]))
    for box in boxes:
        if box not in crossing:
            items.append((box[3], int(box[0] >= x), [], [box]))
    for band in _bands([g for g in glyphs if id(g) not in taken]):
        ink = [g for g in band.glyphs if not g.char.isspace()]
        if any(g.left < x + 1 and g.right > x - 1 for g in ink):
            items.append((band.top, None, band.glyphs, []))
        else:
            for side in (0, 1):
                part = [g for g in band.glyphs if (g.left >= x) == bool(side)]
                if any(not g.char.isspace() for g in part):
                    items.append((band.top, side, part, []))
    out: list[list] = []
    for _top, side, part, drawings in sorted(items, key=lambda item: -item[0]):
        kind = "full" if side is None else "columns"
        if not out or out[-1][0] != kind:
            out.append([kind, [[], []]] if kind == "full" else [kind, [[], []], [[], []]])
        target = out[-1][1] if side is None else out[-1][1 + side]
        target[0] += part
        target[1] += drawings
    done = []
    for zone in out:
        for target in zone[1:]:
            target[0].sort(key=lambda g: order[id(g)])
        done.append((zone[0], *[(t[0], t[1]) for t in zone[1:]]))
    return done


def _is_math(g: Glyph) -> bool:
    return bool(_MATH_FONT.search(g.font) or _EXTENSIBLE.search(g.font) or _UNMAPPED.search(g.font)
                or g.char == "\ufffd" or "\ue000" <= g.char <= "\uf8ff")


def editable_pieces(glyphs, size: float) -> list[list[Glyph]]:
    """Plain-text line segments that can be lifted off the page and retyped on top of it.

    A segment ends wherever something else sits between its words (a symbol, a
    vector letter), so retyped words never cover what stays painted. An object
    can only be hidden whole, so it is lifted only if all of it is.
    """
    inked = sorted((g for g in glyphs if not g.char.isspace()), key=lambda g: g.left)
    lefts = [g.left for g in inked]

    def between_(a: Glyph, b: Glyph, own: set) -> bool:
        for other in inked[bisect.bisect_left(lefts, a.right - 2 * size):bisect.bisect_right(lefts, b.left)]:
            middle = (other.left + other.right) / 2
            if id(other) not in own and a.right - 0.5 < middle < b.left + 0.5 and abs(
                    other.baseline - a.baseline) < 0.8 * size:
                return True
        return False

    segments: list[list[Glyph]] = []
    for line in _bands(glyphs):
        current: list[Glyph] = []
        last: Glyph | None = None
        for g in line.glyphs:  # the order the PDF writes them in, spaces included
            if not g.char.isspace():
                if last is not None and (_is_math(g) != _is_math(last) or g.left - last.right > 1.5 * size
                                         or g.left < last.right - 0.5 * size or abs(g.baseline - last.baseline) > 0.6 * size
                                         or g.left - last.right > 0.2 * size and between_(last, g, {id(h) for h in current} | {id(g)})):
                    segments.append(current)
                    current = []
                last = g
            if current or not g.char.isspace():
                current.append(g)
        if current:
            segments.append(current)
    painted = {g.obj for s in segments for g in s if _is_math(g)} | {-1}
    mathematical = {id(g) for line in _bands(glyphs) if any(_is_math(g) for g in line.glyphs) for g in line.glyphs}
    for segment in segments:
        ink = [g for g in segment if not g.char.isspace()]
        if len(ink) < 3 and any(_VECTOR_FONT.search(g.font) for g in ink):
            painted |= {g.obj for g in ink}  # a vector letter: its arrow is drawn apart
        if not any(id(g) in mathematical for g in ink):
            continue
        # beside symbols only real prose is retyped: vectors, subscripts and hats stay painted
        sizes = [g.size for g in ink]
        if (min(sizes) < 0.85 * max(sizes) or any(g.char in "ˆ˜^~→" for g in ink)
                or not set(_PROSE_WORD.findall("".join(g.char for g in segment))) - _FUNCTION_WORDS):
            painted |= {g.obj for g in ink}
    while True:
        more = {g.obj for s in segments for g in s if not g.char.isspace()
                if any(h.obj in painted for h in s if not h.char.isspace())}
        if more <= painted:
            break
        painted |= more
    return [s for s in segments if not any(g.obj in painted for g in s if not g.char.isspace())]


def origins(pieces) -> frozenset:
    """The identity of every lifted glyph, to hide exactly those."""
    return frozenset((round(g.x, 1), round(g.baseline, 1)) for piece in pieces for g in piece
                     if not g.char.isspace())


def clean_columns(boxes) -> bool:
    """Columns can be rebuilt as cells only when nothing but thin rules is drawn."""
    return all(b[3] - b[1] < 3 or b[2] - b[0] < 3 for b in boxes)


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


def _letter(g: Glyph) -> str:
    if "MSBM" in g.font:
        return g.char.translate(_BLACKBOARD)
    if "CMSY" in g.font:
        return g.char.translate(_SCRIPT)
    return g.char


def _join_arrows(text: str) -> str:
    for parts, arrow in _JOINED:
        text = text.replace(parts, arrow)
    return text


def line_runs(region: Region, size: float, stop: float | None = None) -> list[tuple[str, Glyph, int]]:
    """``(text, first glyph, raised)`` pieces of a prose line; raised is 1, 0 or -1."""
    full = [g.baseline for g in region.glyphs if not g.char.isspace() and g.size >= 0.85 * size]
    base = statistics.median(full) if full else 0.0
    runs: list[list] = []
    edge: float | None = None
    for g in region.glyphs:
        if g.char.isspace():
            if runs and runs[-1][2] == 0:
                runs[-1][0] += " "
            elif runs:
                runs.append([" ", runs[-1][1], 0])
            continue
        # a wide hole, or the place where the following lines start, is a tab
        if runs and edge is not None and (g.left - edge > 1.5 * size
                                          or stop is not None and abs(g.left - stop) < 1.5
                                          and runs[-1][0].endswith(" ") and g.left - edge > 0.8 * size):
            runs[-1][0] = runs[-1][0].rstrip(" ") + "\t"
        edge = g.right
        level = 0
        if full and g.size < 0.85 * size:
            level = 1 if g.baseline > base + 0.15 * size else -1 if g.baseline < base - 0.05 * size else 0
        last = runs[-1] if runs else None
        if last and last[2] == level and (last[1].font, last[1].colour) == (g.font, g.colour) \
                and abs(last[1].size - g.size) < 0.6:
            last[0] += _letter(g)
        else:
            if level and last and last[2] == 0:
                last[0] = last[0].rstrip()  # "R ²" is one symbol
            runs.append([_letter(g), g, level])
    return [("\t".join(_join_arrows(repair(part)) if level == 0 else part for part in text.split("\t")),
             glyph, level) for text, glyph, level in runs]


def line_text(region: Region, size: float) -> str:
    """The characters of a prose line, with raised and lowered ones marked."""
    out: list[str] = []
    for text, _glyph, level in line_runs(region, size):
        if not level or text.strip() in ("′", "″", "‴"):
            out.append(text)
            continue
        converted = text.translate(_UP if level > 0 else _DOWN)
        if all(a != b or a.isspace() for a, b in zip(text, converted)):
            out.append(converted)
        else:
            mark = "^" if level > 0 else "_"
            out.append(f"{mark}{text}" if len(text.strip()) == 1 else f"{mark}({text.strip()})")
    return _join_arrows(re.sub(r"\s+", " ", "".join(out))).strip()


def grouped(glyphs, boxes=(), found=None) -> list[tuple[str, list[Region]]]:
    """``text``/``heading`` paragraphs (their lines), ``picture`` and ``rule`` blocks."""
    size = body_size(glyphs)
    found = regions(glyphs, boxes) if found is None else found
    blocks: list[tuple[str, list[Region]]] = []
    previous: Region | None = None
    right_edge = max((g.right for g in glyphs if not g.char.isspace()), default=0.0)
    for region in found:
        if region.picture:
            rule = region.top - region.bottom < 2.5 and region.right - region.left > 60 and not region.glyphs
            blocks.append(("rule" if rule else "picture", [region]))
            previous = None
            continue
        ink = [g for g in region.glyphs if not g.char.isspace()]
        if not any(g.char.isalnum() for g in ink):  # a stray accent or bullet
            continue
        big = statistics.median(g.size for g in ink)
        heading = big >= 1.15 * size
        text = line_text(region, size)
        joins = (previous is not None and blocks[-1][0] == "text" and not heading
                 and previous.bottom - region.top < 0.6 * size
                 and previous.right > right_edge - 4 * size and not _MARKER.match(text))
        if joins:
            blocks[-1][1].append(region)
        else:
            blocks.append(("heading" if heading else "text", [region]))
        previous = region
    return blocks


def paragraph_text(lines: list[Region], size: float) -> str:
    text = ""
    for region in lines:
        line = line_text(region, size)
        if text:
            text = text[:-1] if text.endswith("-") and line[:1].islower() else text + " "
        text += line
    return text


def page_blocks(glyphs, boxes=(), found=None) -> list[tuple[str, object]]:
    """``("text", str)``, ``("heading", str)`` and ``("picture", Region)`` in order."""
    size = body_size(glyphs)
    return [(kind, lines[0] if kind == "picture" else paragraph_text(lines, size))
            for kind, lines in grouped(glyphs, boxes, found) if kind != "rule"]


def picture_box(region: Region, found: list[Region], width: float, height: float):
    """The crop of a picture: a little margin, never into the lines above or below."""
    above = min((r.bottom for r in found if r.bottom >= region.top - 0.5), default=height)
    below = max((r.top for r in found if r.top <= region.bottom + 0.5), default=0.0)
    box = (max(region.left - 2, 0), max(region.bottom - 2, min(below + 0.3, region.bottom), 0),
           min(region.right + 2, width), min(region.top + 2, max(above - 0.3, region.top), height))
    return box if box[2] - box[0] > 4 and box[3] - box[1] > 4 else None


def stays_whole(glyphs, width: float) -> bool:
    """A page to keep as one picture: no text, or two columns (reordering would cut it up)."""
    return (all(g.char.isspace() for g in glyphs)
            or _gutter(_bands(glyphs), body_size(glyphs), width) is not None)


def _emit_blocks(children: list, number: int, glyphs, boxes, width: float, height: float) -> None:
    found = regions(glyphs, boxes)
    for kind, value in page_blocks(glyphs, boxes, found):
        if kind == "picture":
            inside = [d for d in boxes if d[0] >= value.left - 1 and d[2] <= value.right + 1
                      and d[1] >= value.bottom - 1 and d[3] <= value.top + 1]
            latex = pdf_math.to_latex(value.glyphs, inside) if value.glyphs else None
            if latex is not None:
                children.append(A.paragraph((A.equation(latex, display=True),)))
                continue
            box = picture_box(value, found, width, height)
            if box:
                children.append(_crop(number, box))
        elif kind == "heading":
            children.append(A.heading(2, [A.text(str(value))]))
        else:
            children.append(A.paragraph((A.text(str(value)),)))


def build(pages, title: str = "", scan=None) -> A.Document:
    """``pages`` yields ``(glyphs, boxes, (width, height))``; crops are ``crop:`` images.

    Reconstructs TeX equations into ``equation`` nodes, splits clean two-column
    pages in reading order via ``zones()``, and uses ``scan(number, size)`` on
    scanned/empty pages when provided (falling back to a whole-page crop).
    """
    children: list = []
    for number, (glyphs, boxes, (width, height)) in enumerate(pages):
        glyphs = compose(glyphs)
        if all(g.char.isspace() for g in glyphs):
            read = scan(number, (width, height)) if scan is not None else []
            if read:
                for text, *_ in read:
                    clean = text.strip()
                    if clean:
                        children.append(A.paragraph((A.text(clean),)))
            else:
                children.append(_crop(number, (0, 0, width, height)))
            continue
        x = _gutter(_bands(glyphs), body_size(glyphs), width)
        if x is not None and not clean_columns(boxes):
            children.append(_crop(number, (0, 0, width, height)))
            continue
        if x is not None:
            for zone_kind, *parts in zones(glyphs, boxes, x):
                if zone_kind == "full":
                    _emit_blocks(children, number, *parts[0], width, height)
                else:
                    for part_glyphs, part_boxes in parts:
                        _emit_blocks(children, number, part_glyphs, part_boxes, width, height)
        else:
            _emit_blocks(children, number, glyphs, boxes, width, height)
    return A.Document(A.Metadata(title=title), children=tuple(children))


def _crop(number: int, box) -> A.Node:
    left, bottom, right, top = box
    ref = f"crop:{number}:{left:.2f}:{bottom:.2f}:{right:.2f}:{top:.2f}"
    # shown at its printed size (CSS pixels are 96 per inch, PDF points 72)
    shown = A.image(ref, f"Fragmento de la página {number + 1}",
                    width=round((right - left) * 4 / 3), height=round((top - bottom) * 4 / 3))
    return A.paragraph((shown,))
