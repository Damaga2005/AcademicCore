"""Structure from PDF running text: repeated headers, paragraphs, headings, lists.

Heuristics over plain lines. They never drop a sentence: only lines that repeat
at the top or bottom of most pages, and lone page numbers, are removed.
"""

from __future__ import annotations

import re
from collections import Counter

from academic_core.documents import ast as A

_EDGE = 2
_PAGE_NUMBER = re.compile(r"^(p[áà]g(ina|\.)?|page)?\s*\d{1,4}(\s*(/|de|of)\s*\d{1,4})?$", re.IGNORECASE)
_NUMBERED = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,3})\.?\s+(\S.{0,78})$")
_BULLET = re.compile(r"^(?:[•·▪‣◦●\-–*]|\(?[a-z]\))\s+(\S.*)$")
_END = (".", ":", "?", "!", ";")
# contents-page entry: "Title ........ 34"
_LEADER = re.compile(r"^(.*?)\s*(?:\.\s?){5,}\s*(\d{1,4})$")
_WORD = re.compile(r"[^\W\d_]{4}")
_TRAILING_PAGE = re.compile(r"\s\d{1,4}$")


def _key(line: str) -> str:
    return re.sub(r"\d+", "#", " ".join(line.split()).lower())


def strip_running(pages: list[str]) -> tuple[list[str], int]:
    """Pages without repeated headers/footers and page numbers, and lines removed."""
    split = [page.splitlines() for page in pages]

    def edges(lines):
        used = [i for i, line in enumerate(lines) if line.strip()]
        return set(used[:_EDGE]) | set(used[-_EDGE:])

    seen: Counter = Counter()
    for lines in split:
        seen.update({_key(lines[i]) for i in edges(lines)})
    need = max(3, (len(split) * 3 + 4) // 5)
    repeated = {k for k, n in seen.items() if n >= need}
    out, removed = [], 0
    for lines in split:
        at_edge = edges(lines) if len(split) > 1 else set()
        kept = [line for i, line in enumerate(lines)
                if not (i in at_edge and (_key(line) in repeated or _PAGE_NUMBER.match(line.strip())))]
        removed += len(lines) - len(kept)
        out.append("\n".join(kept))
    return out, removed


def _heading_level(lines: list[str], i: int) -> int:
    line = lines[i]
    if line.endswith(_END) or any(c in line for c in "=+<>_/\\") or not _WORD.search(line):
        return 0
    match = _NUMBERED.match(line)
    if match and match.group(2)[0].isupper():
        number, title = match.group(1), match.group(2)
        depth = number.count(".")
        if _TRAILING_PAGE.search(title) or int(number.split(".")[0]) > 40:
            return 0  # a running header carrying the page number
        if depth == 0 and not title.isupper() and (len(title.split()) > 6 or "," in title):
            return 0  # a numbered statement or list entry, not a chapter title
        for near in (i - 1, i + 1):  # consecutive numbers at one depth are a list
            other = _NUMBERED.match(lines[near]) if 0 <= near < len(lines) else None
            if other and other.group(1).count(".") == depth:
                return 0
        return min(depth + 2, 6)
    words = line.split()
    if len(line) <= 60 and line.isupper() and not any(c.isdigit() for c in line) \
            and (len(words) > 1 or 8 <= len(line) <= 14):
        return 2
    return 0


def blocks(text: str) -> list[A.Node]:
    """Heading, list and paragraph nodes for one page or text run."""
    lines = [line.strip() for line in text.splitlines()]
    full = sorted(len(line) for line in lines if line)
    width = full[int(len(full) * 0.9)] if full else 0
    out: list[A.Node] = []
    para: list[str] = []
    items: list[str] = []

    def close():
        if para:
            joined = para[0]
            for line in para[1:]:
                if joined.endswith("-") and len(joined) > 1 and joined[-2].isalpha() and line[:1].islower():
                    joined = joined[:-1] + line
                else:
                    joined += " " + line
            out.append(A.paragraph((A.text(joined),)))
            para.clear()
        if items:
            out.append(A.bullet_list(tuple(A.list_item((A.paragraph((A.text(x),)),)) for x in items)))
            items.clear()

    for i, line in enumerate(lines):
        if not line:
            close()
            continue
        entry = _LEADER.match(line)
        if entry:
            if para:
                close()
            items.append(f"{entry.group(1)} … {entry.group(2)}")
            continue
        level = _heading_level(lines, i)
        bullet = _BULLET.match(line)
        if level:
            close()
            out.append(A.heading(level, (A.text(line),)))
        elif bullet:
            if para:
                close()
            items.append(bullet.group(1))
        elif items and not items[-1].endswith(_END) and " … " not in items[-1] and line[:1].islower():
            items[-1] += " " + line
        else:
            if items:
                close()
            para.append(line)
            if line.endswith(_END) and len(line) < 0.75 * width:
                close()
    close()
    return out
