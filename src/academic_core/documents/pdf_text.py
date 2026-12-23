"""Repairs for text extracted from PDFs (mostly TeX fonts).

TeX draws an accented letter as an accent glyph followed by the letter, so the
extracted text reads "integraci´ o" and no search can match it.
"""

from __future__ import annotations

import re
import unicodedata

_COMBINING = {"´": "\u0301", "`": "\u0300", "¨": "\u0308", "˜": "\u0303"}
# accent, optional gap, letter that takes it (dotless i included)
_ACCENTED = re.compile(r"([´¨˜]) ?([aeiouıAEIOUnN])|(`) ?([aeouıAEOU])(?![\w`])|(?<=[^\W\d_])(`) ?([aeiouıAEIOU])")
_CEDILLA = re.compile(r"¸ ?([cC])|([cC]) ?¸")
# `code` spans keep their backticks (a TeX accent sits right after a letter)
_CODE = re.compile(r"((?<![^\W\d_])`[^`\s](?:[^`\n]*[^`\s])?`(?![^\W\d_]))")
_LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}


def _compose(match: re.Match) -> str:
    accent, letter = (g for g in match.groups() if g)
    letter = "i" if letter == "ı" else letter
    return unicodedata.normalize("NFC", letter + _COMBINING[accent])


def repair(text: str) -> str:
    for ligature, plain in _LIGATURES.items():
        text = text.replace(ligature, plain)
    text = _CEDILLA.sub(lambda m: "ç" if (m.group(1) or m.group(2)) == "c" else "Ç", text)
    parts = _CODE.split(text)
    parts[::2] = [_ACCENTED.sub(_compose, part) for part in parts[::2]]
    return "".join(parts)
