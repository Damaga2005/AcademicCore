# SPDX-License-Identifier: MIT
"""UI-15: el informe como una página web que se puede editar o imprimir.

Lleva el mismo contenido y numeración que el PDF, seguido: las páginas las hace el navegador al imprimir, así
que el índice enlaza a los apartados en vez de dar números de página, y no hay cabecera ni pie.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from html import escape

from academic_core.domain import reports as R
from academic_core.domain.report_document import Block, Entry

_TAGS = {"b": "b", "i": "i", "m": "code"}


def data_uri(kind: str, data: bytes) -> str:
    return f"data:{kind};base64,{base64.b64encode(data).decode('ascii')}"


def _runs(runs) -> str:
    out = []
    for text, style in runs:
        tag = _TAGS.get(style)
        out.append(f"<{tag}>{escape(text)}</{tag}>" if tag else
                   f'<span class="{style}">{escape(text)}</span>' if style else escape(text))
    return "".join(out)


def _css(style: dict) -> str:
    s, ink = style, R.INK
    families = ", ".join(f if f in ("serif", "sans-serif") else f'"{f}"' for f in R.FONTS[s["font"]][1])
    mono = ", ".join(f if f == "monospace" else f'"{f}"' for f in R.MONO)
    grid = {"grid": ("grid", "th"), "gridgray": ("grid_gray", "th_gray")}.get(s["table"])
    if grid:
        table = f"th,td{{border:1px solid {ink[grid[0]]}}}th{{background:{ink[grid[1]]}}}"
    elif s["table"] == "booktabs":
        table = (f"table{{border-top:1.6px solid {ink['text']};border-bottom:1.6px solid {ink['text']}}}"
                 f"th{{border-bottom:1px solid {ink['text']}}}")
    else:
        table = f"th{{border-bottom:1.5px solid {ink['soft_head']}}}td{{border-bottom:1px solid {ink['soft_row']}}}"
    code = {"box": f"pre{{border:1px solid {ink['rule']};padding:9px 12px}}",
            "gray": f"pre{{background:{ink['gray']};border:1px solid {ink['gray_line']};padding:9px 12px}}",
            "plain": ""}[s["code"]]
    colors = "".join(f".{k}{{color:{ink[k]}}}" for k in ("kw", "ty", "st", "cm")) if s["codeCol"] else ""

    def caption(key):
        return f"font-size:{s['size'] - 2}px;font-style:{'normal' if s[key] == 'normal' else 'italic'}"

    def label(key):
        return "700" if s[key] == "bolditalic" else "inherit"
    return f"""@page{{size:A4;margin:{s['mt']}px {s['ms']}px {s['mb']}px}}
*{{box-sizing:border-box}}
body{{font-family:{families};font-size:{s['size']}px;line-height:{s['lh']};color:{ink['text']};background:#fff;max-width:{R.PAGE[0]}px;margin:0 auto;padding:{s['mt']}px {s['ms']}px}}
h1{{color:{s['hcol']};font-size:{s['h1']}px;line-height:1.3;margin:22px 0 12px;break-after:avoid{f";border-bottom:1.5px solid {s['hcol']};padding-bottom:4px" if s['hrule'] else ''}}}
h2{{color:{s['h2col']};font-size:{s['h2']}px;line-height:1.3;margin:16px 0 8px;break-after:avoid}}
p,li{{text-align:{'justify' if s['just'] else 'left'}}}p{{margin:0 0 9px}}ul,ol{{padding-left:28px}}li{{margin-bottom:5px}}
table{{border-collapse:collapse;width:100%;margin:6px 0 12px;font-size:.92em}}th,td{{text-align:left;vertical-align:top;padding:5px 8px}}tr{{break-inside:avoid}}{table}
code,pre{{font-family:{mono}}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11.5px;line-height:1.35}}{code}{colors}
figure{{margin:10px 0;text-align:center;break-inside:avoid}}figure img{{max-width:100%;max-height:400px}}
figcaption{{{caption('figSt')}}}figcaption b{{font-weight:{label('figSt')}}}.tcap{{margin:6px 0;{caption('tabSt')}}}.tcap b{{font-weight:{label('tabSt')}}}
.missing{{border:1.5px dashed {ink['missing']};color:{ink['missing']};padding:28px 12px;font-style:italic}}
.cover{{min-height:930px;break-after:page;text-align:{'left' if s['cover'] == 'izquierda' else 'center'}}}.cover .title{{color:{ink['text'] if s['cover'] == 'izquierda' else s['hcol']};font-size:{40 if s['cover'] in ('lliurament', 'izquierda') else 34}px;font-weight:700;line-height:1.2;margin-top:200px}}
.cover .top{{color:{s['hcol']};font-weight:700}}.cover .sub{{font-size:20px;margin:12px 0 80px}}.cover table{{text-align:left}}.box{{background:{ink['box']};border:1px solid {ink['box_line']};border-radius:6px;padding:12px 20px;margin-top:80px;text-align:justify}}
.toc{{break-after:page}}.toc a{{color:inherit;text-decoration:none}}.toc .t1{{font-weight:700;margin-top:9px}}.toc .t2{{margin-left:24px}}"""


def _cover(report: R.Report) -> str:
    text, out = R.TEXTS[report.lang], []
    for what, *_place in R.COVERS[report.style["cover"]]:
        if what == "table":
            out.append("<table>" + "".join(f"<tr><th>{escape(a)}</th><td>{escape(b)}</td></tr>"
                                           for a, b in R.cover_rows(report)) + "</table>")
        elif value := R.cover_text(report, what):
            out.append(f'<div class="{what}">' + "<br>".join(escape(x) for x in value.split("\n")) + "</div>")
    if report.style["cover"] == "lliurament" and report.box_on and report.box.strip():
        out.append(f'<div class="box"><b>{escape(text["box"])}</b> {escape(report.box)}</div>')
    return '<section class="cover">' + "\n".join(out) + "</section>"


def _block(b: Block, style: dict, picture: Callable[[str], str]) -> str:
    if b.kind == "h":
        label = escape(b.label) + "&nbsp;&nbsp;" if b.label else ""
        return f'<h{b.level} id="{b.anchor}">{label}{_runs(b.runs)}</h{b.level}>'
    if b.kind == "p":
        return f"<p>{_runs(b.runs)}</p>"
    if b.kind == "list":
        tag = "ol" if b.ordered else "ul"
        return f"<{tag}>" + "".join(f"<li>{_runs(i)}</li>" for i in b.items) + f"</{tag}>"
    if b.kind == "code":
        return f"<pre>{_runs(b.runs)}</pre>"
    caption = f"<b>{escape(b.caption[0])}</b> {escape(b.caption[1])}" if b.caption else ""
    if b.kind == "table":
        head = "<tr>" + "".join(f"<th>{_runs(c)}</th>" for c in b.head) + "</tr>" if b.head else ""
        body = "".join("<tr>" + "".join(f"<td>{_runs(c)}</td>" for c in r) + "</tr>" for r in b.rows)
        caption = f'<div class="tcap">{caption}</div>' if caption else ""
        table = f"<table>{head}{body}</table>"
        return caption + table if style["tabPos"] == "above" else table + caption
    source = picture(b.image) if b.image else ""
    main = (f'<img src="{source}" alt="{escape(b.caption[1] if b.caption else "", quote=True)}">' if source else
            f'<div class="missing">{escape(b.missing or "—")}</div>')
    caption = f"<figcaption>{caption}</figcaption>"
    return "<figure>" + (caption + main if style["figPos"] == "above" else main + caption) + "</figure>"


def render(report: R.Report, blocks: list[Block], toc: list[Entry], picture: Callable[[str], str], title: str) -> str:
    """``picture(referencia)``: la imagen como URI ``data:``, o vacía si no está."""
    out = [_cover(report)] if report.cover else []
    if report.toc:
        out.append(f'<nav class="toc"><h1>{escape(R.TEXTS[report.lang]["idx"])}</h1>' + "".join(
            f'<div class="t{e.level}"><a href="#{e.anchor}">{escape(e.text)}</a></div>'
            for e in toc if e.level == 1 or report.toc2) + "</nav>")
    out += [_block(b, report.style, picture) for b in blocks]
    return (f'<!DOCTYPE html>\n<html lang="{report.lang}">\n<head>\n<meta charset="utf-8">\n<title>{escape(title)}'
            f"</title>\n<style>\n{_css(report.style)}\n</style>\n</head>\n<body>\n" + "\n".join(out)
            + "\n</body>\n</html>\n")
