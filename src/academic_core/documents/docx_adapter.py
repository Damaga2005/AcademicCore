# SPDX-License-Identifier: MIT
"""DOCX → Document AST adapter (F3.1 §28): stdlib-only, safe XML, no macros.

Pipeline: ZIP → safe XML → paragraphs/headings/tables/images/relationships/
OMML → AST. Heading styles map to levels 1-6 (off-by-one fixed).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from academic_core.documents import ast as A
from academic_core.documents import limits as L
from academic_core.documents import symbol_font
from academic_core.documents.office_security import read_zip_member, safe_open_zip
from academic_core.documents.omml import omml_to_latex
from academic_core.errors import AdapterError, ValidationError

PARSER_NAME = "docx-adapter"
PARSER_VERSION = "1.1"

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_HEADING = re.compile(r"(?:heading|t[ií]tulo|encabezado)\s*([1-6])", re.I)


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _text_of(p) -> str:
    return "".join(t.text or "" for t in p.iter() if _local(t.tag) == "t")


def _style_of(p) -> str:
    for c in p:
        if _local(c.tag) == "pPr":
            for g in c:
                if _local(g.tag) == "pStyle":
                    return g.get(f"{_W}val", "") or ""
    return ""


_SUPERSCRIPT = str.maketrans("0123456789+-−=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ⁿⁱ")
_SUBSCRIPT = str.maketrans("0123456789+-−=()aehiklmnoprstx", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢₖₗₘₙₒₚᵣₛₜₓ")
#: elements that only wrap runs and equations
_WRAPPERS = {"ins", "smartTag", "sdt", "sdtContent", "fldSimple", "customXml", "moveTo"}


def _run_text(r) -> str:
    out = []
    for c in r:
        name = _local(c.tag)
        if name == "t":
            out.append(c.text or "")
        elif name == "tab":
            out.append("\t")
        elif name in ("br", "cr"):
            out.append("\n")
        elif name == "noBreakHyphen":
            out.append("-")
        elif name == "sym":  # a character of a symbol font, e.g. Symbol
            try:
                out.append(symbol_font.translate(chr(int(c.get(f"{_W}char", ""), 16) | 0xF000)))
            except (ValueError, OverflowError):
                pass
    return "".join(out)


def _flag(properties, name: str) -> bool:
    element = properties.find(f"{_W}{name}") if properties is not None else None
    return element is not None and element.get(f"{_W}val", "true") not in ("0", "false", "off", "none")


def _run(r) -> list:
    text = _run_text(r)
    if not text:
        return []
    properties = r.find(f"{_W}rPr")
    raised = properties.find(f"{_W}vertAlign") if properties is not None else None
    position = raised.get(f"{_W}val", "") if raised is not None else ""
    if position in ("superscript", "subscript"):
        table = _SUPERSCRIPT if position == "superscript" else _SUBSCRIPT
        converted = text.translate(table)
        if all(a != b or a.isspace() for a, b in zip(text, converted)):
            text = converted
        else:  # no Unicode form for every character: keep it as math
            mark = "^" if position == "superscript" else "_"
            plain = "".join("\\" + c if c in "{}%#$&_" else c for c in text)
            return [A.equation(f"{mark}{{\\text{{{plain}}}}}", "latex", False)]
    node: A.Node = A.text(text)
    if _flag(properties, "i"):
        node = A.emphasis([node])
    if _flag(properties, "b"):
        node = A.strong([node])
    return [node]


class _Inline:
    """The content of a paragraph in reading order: text, equations, links, images."""

    def __init__(self, rels: dict, images: dict, warnings: list):
        self.rels, self.images, self.warnings = rels, images, warnings
        self.equations = 0

    def math(self, element, display: bool) -> list:
        try:
            latex = omml_to_latex(element).strip()
        except (AdapterError, ValidationError) as e:
            self.warnings.append(f"omml skipped: {e}")
            return []
        if not latex:
            return []
        self.equations += 1
        return [A.equation(latex, "latex", display)]

    def of(self, parent) -> list:
        out: list = []
        for child in parent:
            name = _local(child.tag)
            if child.tag == f"{_M}oMathPara":
                for math in child.findall(f"{_M}oMath"):
                    out.extend(self.math(math, True))
            elif child.tag == f"{_M}oMath":
                out.extend(self.math(child, False))
            elif name == "r":
                out.extend(_run(child))
                out.extend(self.picture(child))
            elif name == "hyperlink":
                inner = self.of(child)
                target = self.rels.get(next((v for k, v in child.attrib.items() if _local(k) == "id"), ""), "")
                if inner and target:
                    out.append(A.link(target, inner))
                else:
                    out.extend(inner)
            elif name in _WRAPPERS:
                out.extend(self.of(child))
        return out

    def picture(self, run) -> list:
        out = []
        for element in run.iter():
            if _local(element.tag) in ("blip", "imagedata"):
                key = next((v for k, v in element.attrib.items() if _local(k) in ("embed", "id")), "")
                blob = self.images.get(self.rels.get(key, "").split("/")[-1])
                if blob:
                    out.append(A.image(f"cas:{blob}", ""))
        return out


def parse_docx(data: bytes, put=None, filename: str = "") -> tuple[A.Document, list[str]]:
    """Parse DOCX bytes → (Document, warnings). `put(bytes)→hex` stores images."""
    warnings: list[str] = []
    zf = safe_open_zip(data, kind="docx")
    try:
        try:
            doc_xml = read_zip_member(zf, "word/document.xml")
        except ValidationError:
            raise
        if b"<!ENTITY" in doc_xml.upper() or b"<!DOCTYPE" in doc_xml.upper():
            raise AdapterError("SECURITY: DOCX XML with ENTITY/DOCTYPE rejected",
                               code="AC-ADP-236")
        try:
            root = ET.fromstring(doc_xml)
        except ET.ParseError as e:
            raise ValidationError(f"MALFORMED_DOCX: bad document.xml ({e})",
                                  code="AC-VAL-234") from None
        # relationships (links/images alt)
        rels: dict[str, str] = {}
        try:
            rels_xml = read_zip_member(zf, "word/_rels/document.xml.rels")
            for rel in ET.fromstring(rels_xml).iter():
                if _local(rel.tag) == "Relationship":
                    rels[rel.get("Id", "")] = rel.get("Target", "")
        except ValidationError:
            warnings.append("relationships unreadable; links kept as text")
        # core metadata
        meta = {"title": "", "author": ""}
        try:
            core_xml = read_zip_member(zf, "docProps/core.xml")
            for el in ET.fromstring(core_xml).iter():
                loc = _local(el.tag)
                if loc == "title" and el.text:
                    meta["title"] = el.text.strip()
                elif loc == "creator" and el.text:
                    meta["author"] = el.text.strip()
        except ValidationError:
            pass
        stored: dict[str, str] = {}
        images = 0
        for info in zf.infolist():  # word/media → CAS, before the text that shows them
            if info.filename.startswith("word/media/") and not info.is_dir():
                with zf.open(info.filename) as fh:
                    blob = fh.read(L.MAX_ASSET_BYTES + 1)
                if len(blob) > L.MAX_ASSET_BYTES:
                    warnings.append(f"asset skipped (oversize): {info.filename}")
                    continue
                if put is not None:
                    stored[info.filename.split("/")[-1]] = put(blob)
                images += 1
        body = None
        for c in root:
            if _local(c.tag) == "body":
                body = c
                break
        if body is None:
            raise ValidationError("MALFORMED_DOCX: no w:body", code="AC-VAL-235")
        inline = _Inline(rels, stored, warnings)
        blocks: list[A.Node] = []
        tables = 0
        for child in body:
            kind = _local(child.tag)
            if kind == "p":
                hm = _HEADING.search(_style_of(child))
                inlines = inline.of(child)
                if not inlines and not _text_of(child).strip():
                    continue
                if hm:
                    blocks.append(A.heading(int(hm.group(1)), inlines or [A.text(_text_of(child))]))
                else:
                    blocks.append(A.paragraph(inlines))
            elif kind == "tbl":
                tables += 1
                rows = []
                for tr in child:
                    if _local(tr.tag) != "tr":
                        continue
                    cells = []
                    for tc in tr:
                        if _local(tc.tag) != "tc":
                            continue
                        content: list = []
                        for p in tc:
                            if _local(p.tag) == "p":
                                part = inline.of(p)
                                content.extend(([A.text(" ")] if content and part else []) + part)
                        cells.append(A.table_cell(content or [A.text("")]))
                    if cells:
                        rows.append(A.table_row(cells))
                if rows:
                    header = None  # DOCX has no header flag; body only
                    blocks.append(A.table(header, rows))
            elif kind in ("sectPr",):
                continue
            if len(blocks) > L.MAX_DOCUMENT_NODES:
                raise AdapterError("TRACE_LIMIT: DOCX exceeds node budget",
                                   code="AC-ADP-237")
        math_count = inline.equations
        history = [{"parser": PARSER_NAME, "version": PARSER_VERSION, "source": filename,
                    "math_findings": math_count, "images": images, "tables": tables}]
        doc = A.Document(A.Metadata(title=meta["title"], author=meta["author"],
                                    origin="docx"), tuple(history), tuple(blocks))
        return doc, warnings
    finally:
        zf.close()


def parse_docx_path(path, put=None) -> tuple[A.Document, list[str]]:
    with open(path, "rb") as fh:
        return parse_docx(fh.read(), put, filename=str(path))
