# SPDX-License-Identifier: MIT
"""AST → DOCX (WordprocessingML) renderer: stdlib only, deterministic bytes.

Writes the minimal OOXML package Word, LibreOffice and python-docx open:
``[Content_Types].xml``, ``_rels/.rels``, ``word/document.xml`` and
``word/styles.xml`` (Title, Heading1-6, Code and a grid table style). Headings
map to ``Heading{level}``, sections to a ``Heading2`` with their title, tables
to ``w:tbl`` with the header row repeated, code blocks to one ``Code``
paragraph per line, lists to paragraphs with a bullet or number prefix. Images
are embedded when ``render`` is given their bytes, else written as alt text.
Equations become native Word equations (OMML); one the converter does not
understand is written as its LaTeX source in ``Code`` style, never guessed.

Determinism: fixed member order and a fixed ZIP timestamp, so the same AST
gives the same bytes (the digest of an exported report is reproducible).
"""

from __future__ import annotations

import io
import re
import zipfile
from contextvars import ContextVar
from xml.sax.saxutils import escape

from academic_core.documents import math_omml
from academic_core.documents.ast import section_title
from academic_core.documents.export import image_type
from academic_core.documents.math_tex import MathError

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_FECHA = (2000, 1, 1, 0, 0, 0)
# declared only when there are pictures: the circuit report adds its own
_RELATIONSHIPS_NS = ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
_INLINE = {"text", "emphasis", "strong", "link", "inline_code", "image", "equation"}

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '{images}'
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
        media = _MEDIA.get()
        drawing = media.add(a) if media is not None else ""
        return drawing or _run(f"[imagen: {a.get('alt', '') or a.get('title', '')}]", cursiva=True)
    if k == "equation":
        return _equation(a)
    return "".join(_inline(c, negrita=negrita, cursiva=cursiva) for c in n.children)


#: usable width of the A4 page set below, in EMU (914400 per inch)
_PAGE_EMU = int((11906 - 2 * 1134) / 1440 * 914400)


class _Media:
    def __init__(self, images):
        self.images, self.parts = images, []

    def add(self, attrs) -> str:
        data = self.images(attrs.get("blob_ref", ""))
        kind = image_type(data) if data else None
        if not kind or not kind[2] or not kind[3]:
            return ""
        extension, mime, width, height = kind
        number = len(self.parts) + 1
        self.parts.append((f"image{number}.{extension}", mime, data))
        shown = int(attrs.get("width") or 0) or width  # the printed size wins over the pixels
        cx = min(shown * 9525, _PAGE_EMU)  # 96 dpi, never wider than the page
        cy = int(cx * height / width)
        alt = escape(attrs.get("alt", ""), {'"': "&quot;"})
        a = "http://schemas.openxmlformats.org/drawingml/2006/main"
        pic = "http://schemas.openxmlformats.org/drawingml/2006/picture"
        return (f'<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/'
                f'wordprocessingDrawing"><wp:extent cx="{cx}" cy="{cy}"/>'
                f'<wp:docPr id="{number}" name="Imagen {number}" descr="{alt}"/>'
                f'<a:graphic xmlns:a="{a}"><a:graphicData uri="{pic}"><pic:pic xmlns:pic="{pic}">'
                f'<pic:nvPicPr><pic:cNvPr id="{number}" name="image{number}.{extension}"/><pic:cNvPicPr/>'
                '</pic:nvPicPr><pic:blipFill>'
                f'<a:blip r:embed="rIdImg{number}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData>'
                '</a:graphic></wp:inline></w:drawing></w:r>')


_MEDIA: ContextVar[_Media | None] = ContextVar("docx_media", default=None)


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
            sangria = prefijo if prefijo.isspace() else ""      # dentro de otra lista
            marca = sangria + (f"{i + 1}. " if a.get("ordered") else "• ")
            hijos = list(item.children)
            for j, c in enumerate(hijos):
                out.extend(_bloques(c, marca if j == 0 else sangria + "   "))
        return out
    if k == "list_item":
        return [x for c in n.children for x in _bloques(c, prefijo)]
    if k == "table":
        return [_tabla(n)] + ([_p(_run(a["caption"], cursiva=True))] if a.get("caption") else [])
    if k == "section":
        propio = section_title(n)
        cab = [_p(_run(propio), "Heading2")] if propio else []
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


def render(doc, images=None) -> bytes:
    """The document as DOCX bytes (deterministic); ``images(blob_ref) -> bytes``."""
    media = _Media(images) if images is not None else None
    token = _MEDIA.set(media)
    try:
        return _package(doc, media)
    finally:
        _MEDIA.reset(token)


def _package(doc, media) -> bytes:
    cuerpo = []
    if doc.meta.title and not (doc.children and doc.children[0].kind == "heading"):
        cuerpo.append(_p(_run(doc.meta.title), "Title"))
    for c in doc.children:
        cuerpo.extend(_bloques(c))
    documento = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                 f'<w:document xmlns:w="{_W}" xmlns:m="{math_omml.NAMESPACE}"'
                 f'{_RELATIONSHIPS_NS if media is not None and media.parts else ""}><w:body>{"".join(cuerpo)}'
                 '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                 '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/>'
                 '</w:sectPr></w:body></w:document>')
    parts = media.parts if media is not None else []
    extensions = {name.rsplit(".", 1)[1]: mime for name, mime, _ in parts}
    types = _CONTENT_TYPES.replace("{images}", "".join(
        f'<Default Extension="{ext}" ContentType="{mime}"/>' for ext, mime in sorted(extensions.items())))
    links = "".join(
        f'<Relationship Id="rIdImg{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        f'relationships/image" Target="media/{name}"/>' for i, (name, _, _) in enumerate(parts, 1))
    members = [("[Content_Types].xml", types), ("_rels/.rels", _RELS), ("docProps/core.xml", _core(doc.meta.title)),
               ("word/_rels/document.xml.rels", _DOC_RELS.replace("</Relationships>", links + "</Relationships>")),
               ("word/document.xml", documento), ("word/styles.xml", _STYLES)]
    members = [(name, _ILEGAL.sub("", text).encode("utf-8")) for name, text in members]
    members += [(f"word/media/{name}", data) for name, _, data in parts]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members:
            info = zipfile.ZipInfo(name, _FECHA)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return buf.getvalue()


__all__ = ["render"]
