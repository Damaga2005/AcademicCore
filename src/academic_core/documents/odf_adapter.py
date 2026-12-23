"""OpenDocument (ODT, ODP, ODS) -> Document AST: headings, paragraphs, tables."""

from __future__ import annotations

from academic_core.documents import ast as A
from academic_core.documents import xml_safe as X
from academic_core.documents.office_security import read_zip_member, safe_open_zip

PARSER_NAME = "odf"
PARSER_VERSION = "1.0"
_MAX_REPEAT = 50
#: slide furniture, not content
_FURNITURE = ("page-number", "date-time", "footer", "header")


def _text(el) -> str:
    out = [el.text or ""]
    for child in el:
        name = X.local(child.tag)
        if name in ("tab", "line-break", "s"):
            out.append(" ")
        elif name != "annotation":
            out.append(_text(child))
        out.append(child.tail or "")
    return "".join(out)


def _table(el) -> A.Node | None:
    rows = []
    for row in (e for e in el.iter() if X.local(e.tag) == "table-row"):
        cells: list[str] = []
        for cell in (e for e in row if X.local(e.tag) == "table-cell"):
            value = " ".join(_text(p).strip() for p in cell if X.local(p.tag) == "p").strip()
            repeat = next((v for k, v in cell.attrib.items() if X.local(k) == "number-columns-repeated"), "1")
            cells.extend([value] * (min(int(repeat), _MAX_REPEAT) if repeat.isdigit() else 1))
        while cells and not cells[-1]:
            cells.pop()
        if cells:
            rows.append(A.table_row(tuple(A.table_cell((A.text(c),)) for c in cells)))
    return A.table(None, tuple(rows)) if rows else None


def _walk(el, out: list) -> None:
    for child in el:
        name = X.local(child.tag)
        if name == "frame" and any(X.local(k) == "class" and v in _FURNITURE for k, v in child.attrib.items()):
            continue
        if name == "page":  # one section per slide
            inside: list = []
            _walk(child, inside)
            number = 1 + sum(n.kind == "section" for n in out)
            out.append(A.section(f"Slide {number}", tuple(inside)))
        elif name == "table":
            node = _table(child)
            if node is not None:
                out.append(node)
        elif name in ("h", "p"):
            value = _text(child).strip()
            if not value:
                continue
            if name == "h":
                level = next((v for k, v in child.attrib.items() if X.local(k) == "outline-level"), "1")
                out.append(A.heading(min(max(int(level) if level.isdigit() else 1, 1), 6), (A.text(value),)))
            else:
                out.append(A.paragraph((A.text(value),)))
        else:
            _walk(child, out)


def parse_odf(data: bytes, put=None, filename: str = "") -> tuple[A.Document, list[str]]:
    with safe_open_zip(data, kind="odf") as zf:
        root = X.parse(read_zip_member(zf, "content.xml"), kind="odf")
    blocks: list = []
    body = next((e for e in root.iter() if X.local(e.tag) == "body"), root)
    _walk(body, blocks)
    history = [{"parser": PARSER_NAME, "version": PARSER_VERSION, "source": filename}]
    return A.Document(A.Metadata(origin="odf"), tuple(history), tuple(blocks)), []
