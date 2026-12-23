"""RTF -> Document AST: the running text only; pictures and objects are skipped."""

from __future__ import annotations

import re

from academic_core.documents import ast as A
from academic_core.errors import ValidationError

PARSER_NAME = "rtf"
PARSER_VERSION = "1.0"
_TOKEN = re.compile(rb"\\([a-zA-Z]{1,32})(-?\d{1,10})?[ ]?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|[\r\n]+|([^\\{}\r\n]+)",
                    re.DOTALL)
#: destinations whose content is not document text
_IGNORED = {b"fonttbl", b"colortbl", b"stylesheet", b"info", b"pict", b"object", b"themedata", b"datastore",
            b"header", b"footer", b"headerl", b"headerr", b"footerl", b"footerr", b"listtable",
            b"listoverridetable", b"generator", b"fldinst", b"xmlnstbl", b"latentstyles", b"rsidtbl"}
_WORDS = {b"par": "\n", b"line": "\n", b"sect": "\n", b"page": "\n", b"row": "\n", b"tab": " ", b"cell": "  ",
          b"emdash": "—", b"endash": "–", b"lquote": "‘", b"rquote": "’", b"ldblquote": "“",
          b"rdblquote": "”", b"bullet": "•"}


def rtf_text(data: bytes) -> str:
    if not data.lstrip().startswith(b"{\\rtf"):
        raise ValidationError("MALFORMED_RTF: missing header", code="AC-VAL-238")
    codepage = "cp1252"
    out: list[str] = []
    pending = bytearray()
    stack: list[tuple[bool, int]] = []
    skipping, uc, to_skip = False, 1, 0

    def flush():
        if pending:
            out.append(pending.decode(codepage, errors="replace"))
            pending.clear()

    for match in _TOKEN.finditer(data):
        word, number, hexa, symbol, brace, plain = match.groups()
        if brace == b"{":
            stack.append((skipping, uc))
        elif brace == b"}":
            if stack:
                skipping, uc = stack.pop()
        elif word:
            if word == b"bin" and number:  # raw bytes: nothing after it can be trusted as RTF
                break
            if word in _IGNORED:
                skipping = True
            elif word == b"ansicpg" and number:
                try:
                    "".encode(f"cp{int(number)}")
                    codepage = f"cp{int(number)}"
                except LookupError:
                    pass
            elif word == b"uc" and number:
                uc = max(int(number), 0)
            elif not skipping and word == b"u" and number:
                flush()
                out.append(chr(int(number) % 0x10000))
                to_skip = uc
            elif not skipping and word in _WORDS:
                flush()
                out.append(_WORDS[word])
        elif symbol == b"*":
            skipping = True
        elif skipping:
            continue
        elif hexa:
            if to_skip:
                to_skip -= 1
            else:
                pending.append(int(hexa, 16))
        elif symbol:
            if symbol in b"\\{}":
                pending.extend(symbol)
            elif symbol == b"~":
                pending.extend(b" ")
        elif plain:
            if to_skip:
                dropped = min(to_skip, len(plain))
                plain, to_skip = plain[dropped:], to_skip - dropped
            pending.extend(plain)
    flush()
    return "".join(out).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def parse_rtf(data: bytes, put=None, filename: str = "") -> tuple[A.Document, list[str]]:
    lines = [" ".join(line.split()) for line in rtf_text(data).split("\n")]
    blocks = tuple(A.paragraph((A.text(line),)) for line in lines if line)
    warnings = ["pictures in the RTF are not read"] if b"\\pict" in data else []
    history = [{"parser": PARSER_NAME, "version": PARSER_VERSION, "source": filename, "warnings": warnings}]
    return A.Document(A.Metadata(origin="rtf"), tuple(history), blocks), warnings
