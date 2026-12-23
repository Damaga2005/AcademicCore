"""Adobe Symbol font glyphs that PDFs expose in the private-use area (U+F020..U+F0FE).

The font has a fixed encoding, so each code point maps to one real character.
"""

from __future__ import annotations

import re
from collections import Counter

_LOW = " !∀#∃%&∋()∗+,−./0123456789:;<=>?≅ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖ[∴]⊥_‾αβχδεφγηιϕκλμνοπθρστυϖωξψζ{|}∼"
_HIGH = ("€ϒ′≤⁄∞ƒ♣♦♥♠↔←↑→↓°±″≥×∝∂•÷≠≡≈…⏐⎯↵ℵℑℜ℘⊗⊕∅∩∪⊃⊇⊄⊂⊆∈∉∠∇®©™∏√⋅¬∧∨⇔⇐⇑⇒⇓◊〈®©™∑"
         "⎛⎜⎝⎡⎢⎣⎧⎨⎩⎪ 〉∫⌠⎮⌡⎞⎟⎠⎤⎥⎦⎫⎬⎭")
_TABLE = {0xF020 + i: c for i, c in enumerate(_LOW)}
_TABLE.update({0xF0A0 + i: c for i, c in enumerate(_HIGH)})
# Wingdings list markers share the area: at the start of a line they are bullets
_BULLET = re.compile(r"^([ \t]*)[\uf06c\uf06e\uf071\uf076\uf0a7\uf0b7\uf0d8\uf0fc](?=[ \t]*\S)", re.MULTILINE)


def translate(text: str) -> str:
    return _BULLET.sub("\\1•", text).translate(_TABLE)


#: MT Extra (equation editor) reuses the same area for accents: vector arrow and hat
ACCENTS = {0xF072: "\u20d7", 0xF029: "\u0302"}
_SYMBOL_ONLY = {0xF03D, 0xF02D, 0xF02B, 0xF028}


def is_accent_font(name: str, codes: Counter) -> bool:
    """True when a font draws MT Extra accents rather than Symbol letters.

    Embedded fonts are often anonymous ("F4"): those count as MT Extra when
    most of their glyphs are arrows and hats and (nearly) none is an operator
    that Symbol has and MT Extra does not.
    """
    plain = name.lower().replace("-", "").replace(" ", "")
    if "mtextra" in plain:
        return True
    total = sum(codes.values())
    if "symbol" in plain or not total:
        return False
    return (sum(codes[c] for c in ACCENTS) >= 0.7 * total
            and sum(codes[c] for c in _SYMBOL_ONLY) <= 0.02 * total)


def accents(text: str, flags: list[bool]) -> str:
    """Rewrite the private-use characters that ``flags`` marks as accent glyphs.

    ``flags`` follows the order of the U+F0xx characters in ``text``. An accent
    right after a letter is kept as a combining mark; a detached one is dropped
    (it cannot be put back on its letter) instead of turning into a Greek letter.
    """
    if not any(flags):
        return text
    out, seen, previous = [], 0, ""
    emptied = "\x00"  # marks where an accent was dropped
    for char in text:
        if 0xF000 <= ord(char) <= 0xF0FF:
            flagged = seen < len(flags) and flags[seen]
            seen += 1
            if flagged:
                mark = ACCENTS.get(ord(char), "")
                out.append(mark if previous.isalpha() else emptied)
                continue
        out.append(char)
        previous = char
    # a line that only held accents would otherwise split the paragraph in two
    return "\n".join(line.replace(emptied, "") for line in "".join(out).split("\n")
                     if emptied not in line or line.replace(emptied, "").strip())
