# SPDX-License-Identifier: MIT
"""AST → DOCX (WordprocessingML) renderer: stdlib only, deterministic bytes.

Writes the minimal OOXML package Word, LibreOffice and python-docx open:
``[Content_Types].xml``, ``_rels/.rels``, ``word/document.xml`` and
``word/styles.xml`` (Title, Heading1-6, Code and a grid table style). Headings
map to ``Heading{level}``, sections to a ``Heading2`` with their title, tables
to ``w:tbl`` with the header row repeated, code blocks to one ``Code``
paragraph per line, lists to paragraphs with a bullet or number prefix. Images
are written as their alt text (the AST stores a blob reference, not bytes).
Equations become native Word equations (OMML); one the converter does not
understand is written as its LaTeX source in ``Code`` style, never guessed.

Determinism: fixed member order and a fixed ZIP timestamp, so the same AST
gives the same bytes (the digest of an exported report is reproducible).
"""

from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape

from academic_core.documents import math_omml
from academic_core.documents.math_tex import MathError

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_FECHA = (2000, 1, 1, 0, 0, 0)
_INLINE = {"text", "emphasis", "strong", "link", "inline_code", "image", "equation"}

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
    'officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-'
    'officedocument.wordprocessingml.styles+xml"/>'
    '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-'
    'package.core-properties+xml"/>'
    '</Types>')
_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/officeDocument" Target="word/document.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/'
    'relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    '</Relationships>')
_DOC_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/styles" Target="styles.xml"/>'
    '</Relationships>')


def _estilo(sid: str, nombre: str, tam: int, negrita: bool = False, fuente: str = "",
            nivel: int | None = None) -> str:
    ppr = (f'<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/>'
           f'<w:outlineLvl w:val="{nivel}"/></w:pPr>' if nivel is not None else "")
    rpr = ("<w:b/>" if negrita else "") + (
        f'<w:rFonts w:ascii="{fuente}" w:hAnsi="{fuente}" w:cs="{fuente}"/>' if fuente else "")
    return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{nombre}"/>'
            f'<w:basedOn w:val="Normal"/>{ppr}<w:rPr>{rpr}<w:sz w:val="{tam}"/></w:rPr></w:style>')


_STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    f'<w:styles xmlns:w="{_W}">'
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
    '<w:rPr><w:sz w:val="22"/></w:rPr></w:style>'
    + _estilo("Title", "Title", 40, True)
    + "".join(_estilo(f"Heading{i}", f"heading {i}", 34 - 3 * i, True, nivel=i - 1)
              for i in range(1, 7))
    + _estilo("Code", "Code", 18, fuente="Courier New")
    + '<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr>'
    '<w:tblBorders>' + "".join(
        f'<w:{b} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
        for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    + '</w:tblBorders></w:tblPr></w:style>'
    '</w:styles>')


def _run(texto: str, *, negrita=False, cursiva=False, codigo=False) -> str:
    if texto == "":
        return ""
    rpr = ("<w:b/>" if negrita else "") + ("<w:i/>" if cursiva else "") + (
        '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/>' if codigo else "")
    return (f"<w:r>{'<w:rPr>' + rpr + '</w:rPr>' if rpr else ''}"
            f'<w:t xml:space="preserve">{escape(texto)}</w:t></w:r>')


def _inline(n, *, negrita=False, cursiva=False) -> str:
    k, a = n.kind, n.attrs
    if k == "text":
        return _run(a["value"], negrita=negrita, cursiva=cursiva)
    if k == "strong":
        return "".join(_inline(c, negrita=True, cursiva=cursiva) for c in n.children)
    if k == "emphasis":
        return "".join(_inline(c, negrita=negrita, cursiva=True) for c in n.children)
    if k == "inline_code":
        return _run(a["code"], codigo=True)
    if k == "link":
        inner = "".join(_inline(c, negrita=negrita, cursiva=cursiva) for c in n.children)
        return inner + _run(f" ({a['target']})", cursiva=True)
    if k == "image":
        return _run(f"[imagen: {a.get('alt', '') or a.get('title', '')}]", cursiva=True)
    if k == "equation":
        return _equation(a)
    return "".join(_inline(c, negrita=negrita, cursiva=cursiva) for c in n.children)


def _equation(a) -> str:
    if a.get("format", "latex") == "latex":
        try:
            return math_omml.to_omml(a["source"], bool(a.get("display")))
        except MathError:
            pass
    return _run(a["source"], codigo=True)


#: characters XML 1.0 cannot carry: one of them would make Word refuse the file
_ILEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _p(runs: str, estilo: str = "") -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
    return f"<w:p>{ppr}{runs}</w:p>"


def _bloques(n, prefijo: str = "") -> list[str]:
    k, a = n.kind, n.attrs
    if k in _INLINE:
        return [_p(_run(prefijo) + _inline(n))]
    if k == "heading":
        return [_p("".join(_inline(c) for c in n.children), f"Heading{a['level']}")]
    if k == "paragraph":
        return [_p(_run(prefijo) + "".join(_inline(c) for c in n.children))]
    if k == "code_block":
        lineas = str(a.get("code", "")).split("\n")
        return [_p(_run(ln, codigo=True), "Code") for ln in lineas]
    if k == "thematic_break":
        return [_p(_run("———"))]
    if k == "quote":
        return [x for c in n.children for x in _bloques(c, "» ")]
    if k == "list":
        out = []
        for i, item in enumerate(n.children):
            marca = f"{i + 1}. " if a.get("ordered") else "• "
            hijos = list(item.children)
            for j, c in enumerate(hijos):
                out.extend(_bloques(c, marca if j == 0 else "   "))
        return out
    if k == "list_item":
        return [x for c in n.children for x in _bloques(c, prefijo)]
    if k == "table":
        return [_tabla(n)] + ([_p(_run(a["caption"], cursiva=True))] if a.get("caption") else [])
    if k == "section":
        cab = [_p(_run(a["title"]), "Heading2")] if a.get("title") else []
        return cab + [x for c in n.children for x in _bloques(c)]
    return [x for c in n.children for x in _bloques(c)]


def _tabla(n) -> str:
    filas = []
    for fila in n.children:
        cabecera = bool(fila.children) and all(c.attrs.get("header") for c in fila.children)
        trpr = "<w:trPr><w:tblHeader/></w:trPr>" if cabecera else ""
        celdas = []
        for c in fila.children:
            span = int(c.attrs.get("colspan", 1) or 1)
            tcpr = f'<w:tcPr><w:gridSpan w:val="{span}"/></w:tcPr>' if span > 1 else ""
            texto = "".join(_inline(x, negrita=cabecera) if x.kind in _INLINE
                            else "".join(_inline(y, negrita=cabecera) for y in x.children)
                            for x in c.children)
            celdas.append(f"<w:tc>{tcpr}{_p(texto)}</w:tc>")
        filas.append(f"<w:tr>{trpr}{''.join(celdas)}</w:tr>")
    return ('<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/>'
            f'</w:tblPr>{"".join(filas)}</w:tbl>')


def _core(titulo: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/'
            'metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{escape(titulo)}</dc:title></cp:coreProperties>")


def render(doc) -> bytes:
    """The document as DOCX bytes (deterministic)."""
    cuerpo = []
    if doc.meta.title and not (doc.children and doc.children[0].kind == "heading"):
        cuerpo.append(_p(_run(doc.meta.title), "Title"))
    for c in doc.children:
        cuerpo.extend(_bloques(c))
    documento = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                 f'<w:document xmlns:w="{_W}" xmlns:m="{math_omml.NAMESPACE}"><w:body>{"".join(cuerpo)}'
                 '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                 '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/>'
                 '</w:sectPr></w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, texto in (("[Content_Types].xml", _CONTENT_TYPES), ("_rels/.rels", _RELS),
                              ("docProps/core.xml", _core(doc.meta.title)),
                              ("word/_rels/document.xml.rels", _DOC_RELS),
                              ("word/document.xml", documento), ("word/styles.xml", _STYLES)):
            info = zipfile.ZipInfo(nombre, _FECHA)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, _ILEGAL.sub("", texto).encode("utf-8"))
    return buf.getvalue()


__all__ = ["render"]
