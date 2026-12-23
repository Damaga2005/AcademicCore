"""Self-contained exports of a document: nothing in them points back into the app."""

from __future__ import annotations

import base64
import re
import struct
from collections.abc import Callable
from html import escape

from academic_core.documents import render_html

#: ``(blob_ref) -> bytes``; returns ``None`` for what it does not hold
Images = Callable[[str], "bytes | None"]

_CSS = """
body{font-family:'Segoe UI',system-ui,sans-serif;line-height:1.55;max-width:46rem;margin:2rem auto;padding:0 1rem;
color:#111;background:#fff}
h1,h2,h3,h4{line-height:1.25;break-after:avoid}
pre{background:#f4f4f4;padding:.75rem;overflow-x:auto;white-space:pre-wrap}
table{border-collapse:collapse;margin:1rem 0}th,td{border:1px solid #999;padding:.3rem .6rem}
img{max-width:100%;height:auto}
blockquote{border-left:4px solid #bbb;margin-left:0;padding-left:1rem}
math{font-family:'Cambria Math','STIX Two Math','STIX Math','Latin Modern Math',math}
.math-display{display:block;text-align:center;margin:.8rem 0;overflow-x:auto}
.math-source code{background:#fff3cd}
p,li,blockquote{overflow-wrap:anywhere}
"""


def image_type(data: bytes) -> tuple[str, str, int, int] | None:
    """``(extension, mime, width, height)`` of a PNG, JPEG or GIF; else ``None``."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return ("png", "image/png", *struct.unpack(">II", data[16:24]))
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return ("gif", "image/gif", *struct.unpack("<HH", data[6:10]))
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data) and data[i] == 0xFF:
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                height, width = struct.unpack(">HH", data[i + 5:i + 9])
                return "jpg", "image/jpeg", width, height
            i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


def _inline_images(body: str, images: Images) -> str:
    def swap(match: re.Match) -> str:
        data = images(match.group(1))
        kind = image_type(data) if data else None
        if not kind:
            return match.group(0)
        return f'src="data:{kind[1]};base64,{base64.b64encode(data).decode("ascii")}"'

    return re.sub(r'src="((?:cas|crop):[0-9a-f:.]+)"', swap, body)


def page(doc, body: str, head: str = "") -> str:
    title = escape(doc.meta.title or "Documento")
    language = escape(doc.meta.language or "es")
    return (f'<!DOCTYPE html>\n<html lang="{language}">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{title}</title>\n<style>{_CSS}</style>\n{head}</head>\n<body>\n{body}\n</body>\n</html>\n")


def standalone_html(doc, images: Images) -> str:
    """One file, no scripts: MathML formulas and embedded images."""
    return page(doc, _inline_images(render_html.render(doc), images))


def print_html(doc, images: Images, assets: str) -> str:
    """The page to print to PDF: formulas typeset by the bundled KaTeX.

    ``assets`` is the ``file:`` URL of the folder holding ``katex.min.js``.
    """
    body = render_html.render(doc, equation=_tex_holder)
    head = f'<link rel="stylesheet" href="{escape(assets)}/katex.min.css">\n'
    script = (f'<script src="{escape(assets)}/katex.min.js"></script>\n'
              '<script>for (const n of document.querySelectorAll("[data-tex]"))'
              ' katex.render(n.dataset.tex, n, {displayMode: n.dataset.display === "1", throwOnError: false,'
              ' strict: "ignore", trust: false, maxExpand: 500});</script>')
    return page(doc, _inline_images(body, images) + "\n" + script, head)


def _tex_holder(attrs) -> str:
    display = "1" if attrs.get("display") else "0"
    cls = "math-display" if attrs.get("display") else "math-inline"
    source = escape(attrs["source"])
    return f'<span class="{cls}" data-display="{display}" data-tex="{source}">{source}</span>'
