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
_CMSY = {"0": "′", "h": "⟨", "i": "⟩", "k": "‖", "f": "{", "g": "}", "j": "|"}
#: most letters of running words a formula may hold; more is a sentence, kept as it is
_PROSE_LIMIT = 4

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
    "⟨": r"\langle", "⟩": r"\rangle", "⟹": r"\Longrightarrow", "⟺": r"\Longleftrightarrow", "∘": r"\circ", "∗": "*", "∗": "*",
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
    elif "CMSY" in font and char.isascii() and char.isalnum() and not char.isupper():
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


def _stacks(atoms: list[_Atom], rules: list[tuple], body: float) -> list[_Atom]:
    """Turn every rule, widest first, into one fraction or root atom."""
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
        if root is not None:
            if above or not below:
                raise _Unknown
            made = _Atom(root.left, right, min(a.bottom for a in below), top,
                         statistics.median(a.baseline for a in below if a.size >= 0.85 * max(
                             b.size for b in below)), max(a.size for a in below),
                         rf"\sqrt{{{_row(below, within, body)}}}")
            used = [root, *below]
        else:
            if not above or not below:
                raise _Unknown  # an overline, a table edge...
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
    if not ink or len(ink) > 160:
        return None
    body = max(statistics.mode(round(g.size, 1) for g in ink), 1.0)
    try:
        atoms = [_atom(g, body) for g in ink]
        if not any(_ITALIC.search(g.font) or g.char in _SIGNS or g.char in _OPERATORS for g in ink):
            return None  # only words
        latex = _row(atoms, list(rules), body)
        if "√" in latex:
            return None
        if sum(len(w) for w in re.findall(r"\\text\{([^}]*)\}", latex) if len(w) > 1) > _PROSE_LIMIT:
            return None
        to_omml(latex, True)
    except (_Unknown, MathError, statistics.StatisticsError):
        return None
    return latex
