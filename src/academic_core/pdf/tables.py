"""Tables in layout-preserving PDF text: aligned columns separated by wide gaps.

A heuristic, not a layout analyser: it only accepts blocks that look like data
(3+ rows, same column count, short cells, digits below the header), so prose in
columns is left as text. Callers must say the tables were detected this way.
"""

from __future__ import annotations

import re

from academic_core.documents import ast as A

_GAP = re.compile(r"\s{2,}")
MAX_CELL = 40
_FORMULA = re.compile(r"[∫∂∑∏√{}⎛⎜⎝⎡⎢⎣⎧⎨⎩⎪⎞⎟⎠⎤⎥⎦⎫⎬⎭]|B@|CCA")
_WORD = re.compile(r"[^\W\d_]{3}")
_NUMBER = re.compile(r"^[-+−±]?\s?\d[\d.,·]*(\s?[^\d\s]{1,8})?$")


def _cells(line: str) -> list[str]:
    return [c for c in _GAP.split(line.strip()) if c]


def _looks_like_table(rows: list[list[str]]) -> bool:
    if len(rows) < 3 or any(len(c) > MAX_CELL for r in rows for c in r):
        return False
    # data has at least one column of figures; prose beside a drawing, lettered
    # options or code in two columns do not
    body = rows[1:]
    if any(_FORMULA.search(c) for r in rows for c in r):
        return False  # a displayed equation spread over several lines
    if not any(_WORD.search(c) for c in rows[0]):
        return False  # no heading words: matrix entries or labels of a drawing
    for i in range(len(rows[0])):
        if sum(len(r[i]) > 12 and r[i][:1].islower() for r in rows) * 2 > len(rows):
            return False  # a column of running prose beside a figure
    return any(sum(bool(_NUMBER.match(r[i])) for r in body) * 3 >= len(body) * 2 for i in range(len(rows[0])))


def split_blocks(layout_text: str) -> list[tuple[str, object]]:
    """``[("text", str) | ("table", rows)]`` in reading order."""
    blocks: list[tuple[str, object]] = []
    plain: list[str] = []
    run: list[tuple[str, list[str]]] = []

    def close_run():
        rows = [cells for _line, cells in run]
        if _looks_like_table(rows):
            if "".join(plain).strip():
                blocks.append(("text", "\n".join(plain).strip()))
            plain.clear()
            blocks.append(("table", rows))
        else:
            plain.extend(line.strip() for line, _cells_ in run)
        run.clear()

    for line in layout_text.splitlines():
        cells = _cells(line)
        if len(cells) >= 2 and (not run or len(cells) == len(run[0][1])):
            run.append((line, cells))
            continue
        close_run()
        if len(cells) >= 2:
            run.append((line, cells))
        else:
            plain.append(line.strip())
    close_run()
    if "".join(plain).strip():
        blocks.append(("text", "\n".join(plain).strip()))
    return blocks


def table_node(rows: list[list[str]]) -> A.Node:
    header = A.table_row(tuple(A.table_cell((A.text(c),), header=True) for c in rows[0]))
    body = tuple(A.table_row(tuple(A.table_cell((A.text(c),)) for c in row)) for row in rows[1:])
    return A.table(header, body)
