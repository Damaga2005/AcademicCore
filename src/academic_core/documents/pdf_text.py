"""Repairs for text extracted from PDFs (mostly TeX fonts).

TeX draws an accented letter as an accent glyph followed by the letter, so the
extracted text reads "integraci´ o" and no search can match it.
"""

from __future__ import annotations

import re
import unicodedata

from academic_core.documents import symbol_font

_COMBINING = {"´": "\u0301", "`": "\u0300", "¨": "\u0308", "˜": "\u0303"}
# accent, optional gap, letter that takes it (dotless i included)
_ACCENTED = re.compile(r"([´¨˜]) ?([aeiouıAEIOUnN])|(`) ?([aeouıAEOU])(?![\w`])|(?<=[^\W\d_’'])(`) ?([aeiouıAEIOU])")
_CEDILLA = re.compile(r"¸ ?([cC])|([cC]) ?¸")
# `code` spans keep their backticks (a TeX accent sits right after a letter)
_CODE = re.compile(r"((?<![^\W\d_])`[^`\s](?:[^`\n]*[^`\s])?`(?![^\W\d_]))")
# PDFium puts the accent of a final capital or word after its letter
_TRAILING = re.compile(r"([aeiouAEIOU])([´`¨])(?![\w`])")
_HYPHEN_BREAK = re.compile(r"(?<=[^\W\d_])[\ufffe\x02\xad]\s*")
_JUNK = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\ue000-\uf8ff\ufffe\ufffd\xad]|/H\d{4,6}|\(cid:\d+\)")
# pieces of tall brackets that PDFium reports as form feeds, alone on their lines
_FORMFEED_LINES = re.compile(r"^[ \t]*\x0c[\x0c \t]*(?:\n|\Z)", re.MULTILINE)
# leftovers of an accent already applied or drawn apart from its letter
_IS = re.compile(r"(?<!\w)([Ee])s ?´(?!\w)")
# Catalan "són", whose accent the text layer places after the word
_SON = re.compile(r"(?<!\w)([Ss]) ?on ?´")
_STRAY = re.compile(r"(?<=[áéíóúàèìòùïü])[´¨]|(?<!\S)[´¨](?!\S)", re.IGNORECASE)
# Catalan geminated l split over two lines, raised exponents and orphan punctuation
_GEMINATED = re.compile(r"(?<=[^\W\d_]l)\.\s*\n\s*(?=l[aeiouàèéíòóú])|(?<=[^\W\d_]l)\.(?=l[aeiouàèéíòóú])")
_EXPONENT = re.compile(r"(?<![^\W\d_])([a-zA-Z]|\))\s*\n\s*(?=\d{1,2}(?:[ \t]*[+−\-=,)]|[ \t]*$))", re.MULTILINE)
_ORPHAN = re.compile(r"[ \t]*\n[ \t]*(?=[,;](?:\s|$))")
_LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}


def _compose(match: re.Match) -> str:
    accent, letter = (g for g in match.groups() if g)
    letter = "i" if letter == "ı" else letter
    return unicodedata.normalize("NFC", letter + _COMBINING[accent])


def _clean(text: str) -> str:
    text = _IS.sub(lambda m: ("É" if m.group(1) == "E" else "é") + "s", text)
    text = _SON.sub(lambda m: m.group(1) + "ón", text)
    text = _ACCENTED.sub(_compose, _STRAY.sub("", text))
    text = _TRAILING.sub(lambda m: unicodedata.normalize("NFC", m.group(1) + _COMBINING[m.group(2)]), text)
    return _STRAY.sub("", text)


def repair(text: str) -> str:
    for ligature, plain in _LIGATURES.items():
        text = text.replace(ligature, plain)
    text = symbol_font.translate(_HYPHEN_BREAK.sub("", text))
    text = _JUNK.sub("", _FORMFEED_LINES.sub("", text).replace("\x0c", ""))
    text = _ORPHAN.sub("", _EXPONENT.sub(r"\1", _GEMINATED.sub("·", text)))
    text = _CEDILLA.sub(lambda m: "ç" if (m.group(1) or m.group(2)) == "c" else "Ç", text)
    parts = _CODE.split(text)
    parts[::2] = [_clean(part) for part in parts[::2]]
    return "".join(parts)
