"""Rebuild the LaTeX of a typeset formula from where its glyphs sit.

Strict on purpose: fractions, roots, scripts, big operators and plain rows of
TeX fonts. Anything else (matrices, systems, accents, an unknown glyph, two
lines) returns ``None`` and the caller keeps the picture of the formula.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

from academic_core.documents.math_omml import to_omml
from academic_core.documents.math_tex import MathError

_ITALIC = re.compile(r"CMMI|CMMIB|KaTeX_Math", re.I)
_UPRIGHT = re.compile(r"CMR|CMBX|CMTI|CMSS|KaTeX_Main", re.I)
_SYMBOLS = re.compile(r"CMSY|CMBSY|CMEX|MSAM|MSBM|KaTeX_(Size|AMS|Caligraphic)", re.I)
_LARGE = re.compile(r"CMEX|KaTeX_Size", re.I)

#: what TeX fonts without a Unicode table mean by the letter a reader reports
_CMEX = {"P": "∑", "X": "∑", "Q": "∏", "Y": "∏", "R": "∫", "Z": "∫", "I": "∮", "J": "∮"}
_CMSY = {"0": "′", "h": "⟨", "i": "⟩", "k": "‖", "f": "{", "g": "}", "j": "|", "?": "⋆", "!": "→"}
#: most letters of running words a formula may hold; more is a sentence, kept as it is
_PROSE_LIMIT = 4
_MAX_GLYPHS = 320


def _codes(table: str) -> dict:
    return {int(code, 16): kind for kind, codes in (part.split(":") for part in table.split()) for code in codes.split(",")}


#: cmex10 slots of the delimiters, whole (four sizes) and as stacked pieces
_DELIMITERS = _codes("(:00,10,12,20,30,40,42 ):01,11,13,21,31,41,43 [:02,68,14,22,32,34,36 "
                     "]:03,69,15,23,33,35,37 {:08,6e,1a,28,38,3a,3c }:09,6f,1b,29,39,3b,3d "
                     "|:0c ‖:0d ~:3e")
#: the same pieces when the PDF does say Unicode (Adobe's private use names)
_PIECES = _codes("(:f8eb,f8ec,f8ed ):f8f6,f8f7,f8f8 [:f8ee,f8ef,f8f0 ]:f8f9,f8fa,f8fb "
                 "{:f8f1,f8f2,f8f3 }:f8fc,f8fd,f8fe ~:f8f4")
_PAIR = {"(": ")", "[": "]", "{": "}", "|": "|", "‖": "‖"}
_LATEX_DELIMITER = {"(": "(", ")": ")", "[": "[", "]": "]", "{": r"\{", "}": r"\}", "|": "|", "‖": r"\|"}
_MATRIX = {"(": "pmatrix", "[": "bmatrix", "|": "vmatrix", "‖": "Vmatrix", "{": "Bmatrix"}
_ACCENT_MARKS = {"ˆ": r"\hat", "^": r"\hat", "˜": r"\tilde", "~": r"\tilde", "¯": r"\bar", "ˉ": r"\bar", "˙": r"\dot",
                 "¨": r"\ddot"}

_GREEK = dict(zip("αβγδϵεζηθϑικλμνξπρϱσςτυϕφχψωΓΔΘΛΞΠΣΥΦΨΩ", (
    r"\alpha \beta \gamma \delta \epsilon \varepsilon \zeta \eta \theta \vartheta \iota \kappa \lambda \mu "
    r"\nu \xi \pi \rho \varrho \sigma \varsigma \tau \upsilon \phi \varphi \chi \psi \omega \Gamma \Delta "
    r"\Theta \Lambda \Xi \Pi \Sigma \Upsilon \Phi \Psi \Omega").split()))
_SIGNS = {
    "+": "+", "−": "-", "-": "-", "=": "=", "<": "<", ">": ">", "/": "/", ",": ",", ".": ".", ";": ";",
    ":": ":", "!": "!", "?": "?", "(": "(", ")": ")", "[": "[", "]": "]", "|": "|", "{": r"\{", "}": r"\}",
    "′": "'", "∞": r"\infty", "∂": r"\partial", "∇": r"\nabla", "±": r"\pm", "∓": r"\mp", "×": r"\times",
    "÷": r"\div", "·": r"\cdot", "⋅": r"\cdot", "≤": r"\leq", "≥": r"\geq", "≠": r"\neq", "≈": r"\approx",
    "≡": r"\equiv", "∼": r"\sim", "≃": r"\simeq", "∝": r"\propto", "∈": r"\in", "∉": r"\notin",
    "⊂": r"\subset", "⊆": r"\subseteq", "∪": r"\cup", "∩": r"\cap", "∧": r"\wedge", "∨": r"\vee",
    "∀": r"\forall", "∃": r"\exists", "→": r"\to", "←": r"\leftarrow", "↔": r"\leftrightarrow",
    "⇒": r"\Rightarrow", "⇐": r"\Leftarrow", "⇔": r"\Leftrightarrow", "⟶": r"\longrightarrow",
    "⋆": r"\star", "⟨": r"\langle", "⟩": r"\rangle", "⟹": r"\Longrightarrow", "⟺": r"\Longleftrightarrow", "∘": r"\circ", "∗": "*", "∗": "*",
    "∅": r"\emptyset", "⊥": r"\perp", "∥": r"\parallel", "‖": r"\|", "°": r"^{\circ}", "%": r"\%",
}
_OPERATORS = {"∑": r"\sum", "∏": r"\prod", "∫": r"\int", "∬": r"\iint", "∭": r"\iiint", "∮": r"\oint"}
_NAMED = {"sen", "tg", "cotg", "cotan", "cosec", "arctg", "arcsen", "arccotg", "senh", "tgh", "Re", "Im"}
_FUNCTIONS = {"sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh",
              "tanh", "ln", "log", "exp", "lim", "max", "min", "det", "arg", "sup", "inf", "gcd", "dim"}
_JOINED = ((r"\Leftarrow \Rightarrow", r"\Longleftrightarrow"), (r"= \Rightarrow", r"\Longrightarrow"),
           (r"- \to", r"\longrightarrow"), (r"\leftarrow -", r"\longleftarrow"))


class _Unknown(Exception):
    pass


@dataclass
class _Atom:
    left: float
    right: float
    bottom: float
    top: float
    baseline: float
    size: float
    latex: str = ""
    word: str = ""  # an upright letter, to be read with its neighbours


def _atom(glyph, body: float) -> _Atom:
    char, font = glyph.char, glyph.font
    if not (_ITALIC.search(font) or _UPRIGHT.search(font) or _SYMBOLS.search(font)):
        raise _Unknown  # not a TeX face: its codes cannot be trusted
    if "CMEX" in font and char not in _OPERATORS and char not in "()[]{}":
        char = _CMEX.get(char)
        if char is None:
            raise _Unknown  # a brace or bracket this cannot name
    elif "CMSY" in font and char.isascii() and not char.isupper() and char not in "{}|":
        char = _CMSY.get(char)
        if char is None:
            raise _Unknown
    atom = _Atom(glyph.left, glyph.right, glyph.bottom, glyph.top, glyph.baseline, glyph.size)
    if _LARGE.search(font) or char in _OPERATORS or char == "√":
        # extension glyphs hang from odd origins: place them by their middle
        atom.size = body
        atom.baseline = (glyph.bottom + glyph.top) / 2 - 0.25 * body
    if char in _OPERATORS:
        atom.latex = _OPERATORS[char]
    elif char == "√":
        atom.latex = "√"
    elif char in _GREEK:
        atom.latex = _GREEK[char] + " "
    elif char.isascii() and char.isdigit():
        atom.latex = char
    elif char.isascii() and char.isalpha():
        if "MSBM" in font or "AMS" in font:
            atom.latex = rf"\mathbb{{{char}}}"
        elif "CMSY" in font or "Caligraphic" in font:
            atom.latex = rf"\mathcal{{{char}}}"
        elif "CMBX" in font or "Bold" in font:
            atom.latex = rf"\mathbf{{{char}}}"
        elif _ITALIC.search(font):
            atom.latex = char
        else:
            atom.word = char
    elif _UPRIGHT.search(font) and char.isalpha():
        atom.word = char
    elif char in _SIGNS:
        atom.latex = _SIGNS[char]
    else:
        raise _Unknown
    return atom


def _inside(atom: _Atom, left: float, right: float) -> bool:
    return left - 0.5 <= (atom.left + atom.right) / 2 <= right + 0.5


@dataclass
class _Fence:
    left: float
    right: float
    bottom: float
    top: float
    kind: str


def _delimiter_kind(glyph) -> str | None:
    code = ord(glyph.char)
    if code in _PIECES:
        return _PIECES[code]
    if "KaTeX_Size" in glyph.font and glyph.char in "()[]{}":
        return glyph.char
    if "CMEX" not in glyph.font and "MTEX" not in glyph.font:
        return None
    if 0xE000 <= code <= 0xE0FF:
        code -= 0xE000
    return _DELIMITERS.get(code)


def _fences(glyphs, body: float) -> tuple[list[_Fence], list]:
    """Join delimiter pieces into whole delimiters; the rest of the glyphs apart."""
    pieces, others = [], []
    for g in glyphs:
        kind = _delimiter_kind(g)
        if kind is None:
            others.append(g)
        else:
            pieces.append(_Fence(g.left, g.right, g.bottom, g.top, kind))
    fences: list[_Fence] = []
    for piece in sorted(pieces, key=lambda p: -p.top):
        for fence in fences:
            if (piece.left < fence.right + 0.5 and piece.right > fence.left - 0.5
                    and fence.bottom - piece.top < 0.8 * body
                    and (piece.kind in (fence.kind, "~") or fence.kind == "~")):
                fence.bottom, fence.top = min(fence.bottom, piece.bottom), max(fence.top, piece.top)
                fence.left, fence.right = min(fence.left, piece.left), max(fence.right, piece.right)
                if fence.kind == "~":
                    fence.kind = piece.kind
                break
        else:
            fences.append(piece)
    if any(f.kind == "~" for f in fences):
        raise _Unknown  # an extension with nothing to extend
    return fences, others


def _within(item, left: float, right: float, bottom: float, top: float) -> bool:
    middle, level = (item[0] + item[1]) / 2, (item[2] + item[3]) / 2
    return left < middle < right and bottom < level < top


def _fenced(atoms: list, fences: list, rules: list, body: float) -> tuple[list, list]:
    """Replace the outermost delimiters and what they hold by one atom each."""
    fences = sorted(fences, key=lambda f: (-(f.top - f.bottom), f.left))
    while fences:
        opening = fences.pop(0)
        if opening.kind not in _PAIR:
            # the closing one was met first: take its partner from the rest
            partners = [f for f in fences if _PAIR.get(f.kind) == opening.kind and f.right <= opening.left + 0.5]
            if not partners:
                raise _Unknown
            closing, opening = opening, max(partners, key=lambda f: f.left)
            fences.remove(opening)
        else:
            partners = [f for f in fences if f.kind == _PAIR[opening.kind] and f.left >= opening.right - 0.5
                        and abs(f.top - opening.top) < 0.6 * body and abs(f.bottom - opening.bottom) < 0.6 * body]
            closing = min(partners, key=lambda f: f.left) if partners else None
            if closing is None and (opening.kind != "{" or any(
                    f.kind == "{" and f.left > opening.right
                    and abs((f.top + f.bottom) - (opening.top + opening.bottom)) < 2 * body for f in fences)):
                raise _Unknown  # two systems side by side: where the first ends is a guess
            if closing is not None:
                fences.remove(closing)
        bottom, top = opening.bottom - 0.4 * body, opening.top + 0.4 * body
        end = closing.left + 0.5 if closing else float("inf")

        def held(item) -> bool:
            return _within(item, opening.right - 0.5, end, bottom, top)

        inner = [a for a in atoms if held((a.left, a.right, a.bottom, a.top))]
        inner_fences = [f for f in fences if held((f.left, f.right, f.bottom, f.top))]
        inner_rules = [r for r in rules if held((r[0], r[2], r[1], r[3]))]
        if closing is None and inner:
            last = max(inner, key=lambda a: a.right)
            if last.latex in (".", ",") and abs(last.baseline + 0.25 * body - (opening.bottom + opening.top) / 2) < body:
                inner = [a for a in inner if a is not last]  # the stop of the sentence, not a row
        if not inner:
            raise _Unknown
        atoms = [a for a in atoms if all(a is not i for i in inner)]
        fences = [f for f in fences if f not in inner_fences]
        rules = [r for r in rules if r not in inner_rules]
        content, rows = _block(inner, inner_fences, inner_rules, body)
        if closing is None:
            latex = rf"\begin{{cases}} {content} \end{{cases}}"
            if rows < 2:
                raise _Unknown
        elif rows > 1:
            name = _MATRIX[opening.kind]
            latex = rf"\begin{{{name}}} {content} \end{{{name}}}"
        else:
            latex = rf"\left{_LATEX_DELIMITER[opening.kind]} {content} \right{_LATEX_DELIMITER[closing.kind]}"
        right = closing.right if closing else max(a.right for a in inner)
        atoms.append(_Atom(opening.left, right, opening.bottom, opening.top,
                           (opening.bottom + opening.top) / 2 - 0.25 * body, body, latex))
    return atoms, rules


def _block(atoms: list, fences: list, rules: list, body: float) -> tuple[str, int]:
    """What sits between delimiters: one row, or the cells of a matrix."""
    atoms, rules = _fenced(atoms, fences, rules, body)
    atoms = _stacks(atoms, rules, body)
    size = max(a.size for a in atoms)
    full = sorted((a for a in atoms if a.size >= 0.85 * size), key=lambda a: -a.baseline)
    levels: list[float] = []
    for atom in full:
        if not levels or levels[-1] - atom.baseline > 0.6 * size:
            levels.append(atom.baseline)
    if len(levels) == 1:
        return _row(atoms, [], body), 1
    rows: list[list] = [[] for _ in levels]
    for atom in atoms:
        rows[min(range(len(levels)), key=lambda i: abs(levels[i] - atom.baseline))].append(atom)
    # column borders are the gaps every row leaves free
    spans = sorted((a.left, a.right) for a in atoms)
    borders, reach = [], spans[0][1]
    for left, right in spans[1:]:
        if left - reach > 0.75 * size:
            borders.append((reach + left) / 2)
        reach = max(reach, right)
    edges = [float("-inf"), *borders, float("inf")]
    lines = []
    for row in rows:
        cells = []
        for low, high in zip(edges, edges[1:]):
            cell = [a for a in row if low <= (a.left + a.right) / 2 < high]
            cells.append(_row(cell, [], body) if cell else "")
        lines.append(" & ".join(cells))
    return r" \\ ".join(lines), len(rows)


def _accents(glyphs, body: float) -> tuple[list, list]:
    """``(other glyphs, [(mark command, glyph under it)])``."""
    rest = list(glyphs)
    marked = []
    for g in glyphs:
        vector = g.char == "~" and "CMMI" in g.font
        mark = r"\vec" if vector else _ACCENT_MARKS.get(g.char) if g.char != "~" or "CMR" in g.font else None
        if mark is None or g not in rest:
            continue
        middle = (g.left + g.right) / 2
        under = [h for h in rest if h is not g and h.char.isalpha() and h.left - 1 <= middle <= h.right + 1.5
                 and -0.8 * body <= g.bottom - h.top <= 0.5 * body]
        if not under:
            if g.char == "~":
                continue  # an ordinary tilde
            raise _Unknown
        rest = [h for h in rest if h is not g]
        marked.append((mark, min(under, key=lambda h: g.bottom - h.top)))
    return rest, marked


def _stacks(atoms: list[_Atom], rules: list[tuple], body: float) -> list[_Atom]:
    """Turn every rule, widest first, into a fraction, a root or an overline."""
    rules = sorted(rules, key=lambda r: r[0] - r[2])
    while rules:
        left, bottom, right, top = rules.pop(0)
        y = (bottom + top) / 2
        within = [r for r in rules if left - 0.5 <= (r[0] + r[2]) / 2 <= right + 0.5]
        rules = [r for r in rules if r not in within]
        root = next((a for a in atoms if a.latex == "√" and abs(a.right - left) < 2.0
                     and abs(a.top - y) < 2.5), None)
        span = [a for a in atoms if a is not root and _inside(a, left, right)
                and abs((a.bottom + a.top) / 2 - y) < 2.6 * body]
        above = [a for a in span if (a.bottom + a.top) / 2 > y]
        below = [a for a in span if (a.bottom + a.top) / 2 < y]
        covers = bool(below) and not above and min(a.left for a in below) - left < 2 and right - max(
            a.right for a in below) < 2
        if root is not None or covers:
            if above or not below:
                raise _Unknown
            inside = _row(below, within, body)
            baseline = statistics.median(a.baseline for a in below if a.size >= 0.85 * max(b.size for b in below))
            made = _Atom(root.left if root else left, right, min(a.bottom for a in below), top, baseline,
                         max(a.size for a in below), rf"\sqrt{{{inside}}}" if root else rf"\overline{{{inside}}}")
            used = [root, *below] if root else below
        else:
            if not above or not below:
                raise _Unknown  # a table edge, an underline...
            size = max(a.size for a in span)
            numerator = _row(above, [r for r in within if r[1] > y], body)
            denominator = _row(below, [r for r in within if r[1] < y], body)
            made = _Atom(left, right, min(a.bottom for a in below), max(a.top for a in above),
                         y - 0.25 * body, max(size, body), rf"\frac{{{numerator}}}{{{denominator}}}")
            used = span
        atoms = [a for a in atoms if all(a is not u for u in used)] + [made]
    return atoms


def _row(atoms: list, rules: list, body: float) -> str:
    """LaTeX of atoms sharing one baseline, with their scripts and limits."""
    atoms = _stacks(list(atoms), list(rules), body)
    size = max(a.size for a in atoms)
    # limits set above and below a sum or product belong to it
    for op in [a for a in atoms if a.latex in (r"\sum", r"\prod")]:
        middle = (op.bottom + op.top) / 2
        small = [a for a in atoms if a is not op and a.size < 0.85 * size
                 and op.left - 0.6 * size <= (a.left + a.right) / 2 <= op.right + 0.6 * size]
        low = [a for a in small if a.top < middle]
        high = [a for a in small if a.bottom > middle]
        if low:
            op.latex += f"_{{{_row(low, [], body)}}}"
        if high:
            op.latex += f"^{{{_row(high, [], body)}}}"
        atoms = [a for a in atoms if all(a is not u for u in (*low, *high))]
    full = [a for a in atoms if a.size >= 0.85 * size]
    base = statistics.median(a.baseline for a in full)
    if any(abs(a.baseline - base) > 0.2 * size for a in full):
        raise _Unknown  # two lines, a matrix, a system
    atoms.sort(key=lambda a: a.left)
    out: list[list] = []  # [latex, raised atoms, lowered atoms, word, left, right]
    for atom in atoms:
        if atom.size < 0.85 * size:
            if not out:
                raise _Unknown
            # a script starts where its base ends: anything underneath is a limit
            reach = 0.9 if out[-1][0] in _OPERATORS.values() else 0.3
            if not out[-1][1] and not out[-1][2] and atom.left < out[-1][5] - reach * size:
                raise _Unknown
            if atom.baseline > base + 0.15 * size:
                out[-1][1].append(atom)
            elif atom.baseline < base - 0.05 * size:
                out[-1][2].append(atom)
            else:
                raise _Unknown
            out[-1][5] = max(out[-1][5], atom.right)
            continue
        if out and not out[-1][1] and not out[-1][2]:
            overlap = out[-1][5] - atom.left
            narrow = min(atom.right - atom.left, out[-1][5] - out[-1][4])
            if overlap > 0.5 * max(narrow, 0.1) and atom.latex not in (r"\to", r"\Rightarrow", "="):
                raise _Unknown  # drawn on top of each other: an accent or a strike
        gap = atom.left - out[-1][5] if out else 0.0
        if out and atom.word and out[-1][3] and not out[-1][1] and not out[-1][2]:
            out[-1][3] += (" " if gap > 0.2 * size else "") + atom.word
            out[-1][5] = atom.right
            continue
        if out and gap > 0.9 * size:
            out.append([r"\quad ", [], [], "", out[-1][5], atom.left])
        out.append([atom.latex, [], [], atom.word, atom.left, atom.right])
    parts = []
    for latex, raised, lowered, word, _left, _right in out:
        if word:
            if word in _FUNCTIONS:
                latex = "\\" + word + " "
            elif word in _NAMED:
                latex = rf"\operatorname{{{word}}}"
            else:
                latex = rf"\text{{{word}}}"
        if lowered:
            latex += f"_{{{_row(lowered, [], body)}}}"
        if raised:
            if all(a.latex == "'" for a in raised):
                latex += "'" * len(raised)
            else:
                latex += f"^{{{_row(raised, [], body)}}}"
        parts.append(latex)
    text = " ".join(part.strip() for part in parts)
    for two, one in _JOINED:
        text = text.replace(two, one)
    return text


def to_latex(glyphs, drawings=()) -> str | None:
    """The formula these glyphs and horizontal rules set, or ``None``.

    ``drawings`` is everything painted there that is not text: only thin
    horizontal rules can be explained (fraction and root bars). A drawn radical,
    arrow or brace would be lost, so it refuses the whole formula.
    """
    rules = [d for d in drawings if d[3] - d[1] < 1.5]
    if len(rules) != len(list(drawings)):
        return None
    ink = [g for g in glyphs if not g.char.isspace()]
    if not ink or len(ink) > _MAX_GLYPHS:
        return None
    body = max(statistics.mode(round(g.size, 1) for g in ink), 1.0)
    try:
        fences, others = _fences(ink, body)
        others, marked = _accents(others, body)
        atoms = [_atom(g, body) for g in others]
        for mark, under in marked:
            atom = atoms[next(i for i, g in enumerate(others) if g is under)]
            atom.latex, atom.word = rf"{mark}{{{atom.latex or atom.word}}}", ""
        if not fences and not any(_ITALIC.search(g.font) or g.char in _SIGNS or g.char in _OPERATORS for g in ink):
            return None  # only words
        atoms, rules = _fenced(atoms, fences, rules, body)
        latex = _row(atoms, rules, body)
        if "√" in latex:
            return None
        if sum(len(w) for w in re.findall(r"\\text\{([^}]*)\}", latex) if len(w) > 1) > _PROSE_LIMIT:
            return None
        to_omml(latex, True)
    except (_Unknown, MathError, statistics.StatisticsError, StopIteration, KeyError):
        return None
    return latex
