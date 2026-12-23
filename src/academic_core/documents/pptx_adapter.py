"""PPTX -> Document AST: one section per slide, in presentation order.

Text, tables and speaker notes. Drawings, charts and images are not read.
"""

from __future__ import annotations

import posixpath
import re

from academic_core.documents import ast as A
from academic_core.documents import limits as L
from academic_core.documents import xml_safe as X
from academic_core.documents.office_security import read_zip_member, safe_open_zip
from academic_core.errors import ValidationError

PARSER_NAME = "pptx"
PARSER_VERSION = "1.0"
_SLIDE = re.compile(r"ppt/slides/slide(\d+)\.xml$")


def _paragraph_text(p) -> str:
    out = []
    for el in p.iter():
        name = X.local(el.tag)
        if name == "t":
            out.append(el.text or "")
        elif name in ("br", "tab"):
            out.append(" ")
    return "".join(out).strip()


def _rels(zf, part: str) -> dict[str, str]:
    folder, name = posixpath.split(part)
    try:
        root = X.parse(read_zip_member(zf, f"{folder}/_rels/{name}.rels"), kind="pptx")
    except ValidationError:
        return {}
    return {r.get("Id", ""): posixpath.normpath(posixpath.join(folder, r.get("Target", "")))
            for r in root.iter() if X.local(r.tag) == "Relationship"}


def _slide_order(zf) -> list[str]:
    names = set(zf.namelist())
    if "ppt/presentation.xml" in names:
        rels = _rels(zf, "ppt/presentation.xml")
        root = X.parse(read_zip_member(zf, "ppt/presentation.xml"), kind="pptx")
        ordered = []
        for el in root.iter():
            if X.local(el.tag) == "sldId":
                rid = next((v for k, v in el.attrib.items() if X.local(k) == "id" and "}" in k), "")
                if rels.get(rid) in names:
                    ordered.append(rels[rid])
        if ordered:
            return ordered
    return sorted((n for n in names if _SLIDE.match(n)), key=lambda n: int(_SLIDE.match(n).group(1)))


def _shape_blocks(root) -> tuple[str, list]:
    title, blocks = "", []
    tree = next((e for e in root.iter() if X.local(e.tag) == "spTree"), root)
    stack = list(tree)
    while stack:
        el = stack.pop(0)
        name = X.local(el.tag)
        if name == "grpSp":
            stack[:0] = list(el)
        elif name == "sp":
            placeholder = next((e.get("type", "") for e in el.iter() if X.local(e.tag) == "ph"), None)
            if placeholder in ("sldNum", "dt", "ftr"):
                continue
            lines = [t for p in el.iter() if X.local(p.tag) == "p" for t in [_paragraph_text(p)] if t]
            if placeholder in ("title", "ctrTitle") and lines and not title:
                title = " ".join(lines)
            else:
                blocks.extend(A.paragraph((A.text(t),)) for t in lines)
        elif name == "graphicFrame":
            for table in (e for e in el.iter() if X.local(e.tag) == "tbl"):
                rows = []
                for tr in (e for e in table if X.local(e.tag) == "tr"):
                    cells = [A.table_cell((A.text(" ".join(
                        _paragraph_text(p) for p in tc.iter() if X.local(p.tag) == "p").strip()),))
                        for tc in tr if X.local(tc.tag) == "tc"]
                    if cells:
                        rows.append(A.table_row(tuple(cells)))
                if rows:
                    blocks.append(A.table(None, tuple(rows)))
    return title, blocks


def parse_pptx(data: bytes, put=None, filename: str = "") -> tuple[A.Document, list[str]]:
    warnings: list[str] = []
    with safe_open_zip(data, kind="pptx") as zf:
        order = _slide_order(zf)
        if not order:
            raise ValidationError("MALFORMED_PPTX: no slides", code="AC-VAL-237")
        sections = []
        for number, part in enumerate(order, 1):
            title, blocks = _shape_blocks(X.parse(read_zip_member(zf, part), kind="pptx"))
            for target in _rels(zf, part).values():
                if "/notesSlides/" in target and target in zf.namelist():
                    _, notes = _shape_blocks(X.parse(read_zip_member(zf, target), kind="pptx"))
                    if notes:
                        blocks.append(A.quote(tuple(notes)))
            sections.append(A.section(f"{number}. {title}" if title else f"Slide {number}", tuple(blocks)))
            if len(sections) >= L.MAX_DOCUMENT_NODES // 100:
                warnings.append("presentation truncated")
                break
    history = [{"parser": PARSER_NAME, "version": PARSER_VERSION, "source": filename, "slides": len(order)}]
    return A.Document(A.Metadata(origin="pptx"), tuple(history), tuple(sections)), warnings
