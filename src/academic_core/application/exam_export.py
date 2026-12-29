# SPDX-License-Identifier: MIT
"""Exportación de resoluciones de examen a LaTeX (.tex), PDF A4 (.pdf), Word (.docx) y Markdown.

Genera documentos listos para entregar o compilar en Overleaf/pdflatex, PDF directo sin
dependencias externas (PyMuPDF Story) y documentos Word nativos (.docx con python-docx).
"""

from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path

from academic_core.application.exam_solver import ExamSolution

_DOMAIN_TITLES = {
    "physics": "Física / EAFO",
    "maths": "Matemáticas / PPE",
    "circuits": "Circuitos y Electrónica",
    "digital": "Lógica Digital",
    "signals": "Señales y Sistemas",
    "aerospace": "Ingeniería Aeroespacial",
}

_TEX_SYM_MAP = (
    ("Ω", r"$\Omega$"),
    ("Ω", r"$\Omega$"),
    ("µ", r"$\mu$"),
    ("μ", r"$\mu$"),
    ("λ", r"$\lambda$"),
    ("η", r"$\eta$"),
    ("θ", r"$\theta$"),
    ("Δ", r"$\Delta$"),
    ("Σ", r"$\Sigma$"),
    ("Π", r"$\Pi$"),
    ("π", r"$\pi$"),
    ("σ", r"$\sigma$"),
    ("α", r"$\alpha$"),
    ("β", r"$\beta$"),
    ("γ", r"$\gamma$"),
    ("ε", r"$\varepsilon$"),
    ("ρ", r"$\rho$"),
    ("ω", r"$\omega$"),
    ("Γ", r"$\Gamma$"),
    ("≤", r"$\leq$"),
    ("≥", r"$\geq$"),
    ("≠", r"$\neq$"),
    ("≈", r"$\approx$"),
    ("→", r"$\to$"),
    ("⇒", r"$\Rightarrow$"),
    ("·", r"$\cdot$"),
    ("×", r"$\times$"),
    ("−", "-"),
    ("√", r"$\sqrt{}$"),
    ("°", r"$^\circ$"),
    ("²", r"$^2$"),
    ("³", r"$^3$"),
    ("∞", r"$\infty$"),
    ("∈", r"$\in$"),
    ("∀", r"$\forall$"),
    ("∃", r"$\exists$"),
    ("∂", r"$\partial$"),
    ("∇", r"$\nabla$"),
    ("∫", r"$\int$"),
    ("∬", r"$\iint$"),
    ("∭", r"$\iiint$"),
    ("ℝ", r"$\mathbb{R}$"),
    ("ℂ", r"$\mathbb{C}$"),
    ("¬", r"$\neg$"),
    ("∩", r"$\cap$"),
    ("∪", r"$\cup$"),
)


def _tex_escape(text: str) -> str:
    """Escapa texto técnico a LaTeX conservando símbolos griegos/matemáticos en modo matemático."""
    s = str(text or "")
    # Escapar caracteres reservados de LaTeX primero
    s = s.replace("\\", r"\textbackslash{}")
    for ch, rep in (("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}"), ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")):
        s = s.replace(ch, rep)
    for uni, tex in _TEX_SYM_MAP:
        s = s.replace(uni, tex)
    return s


def _tex_math(expr: str) -> str:
    """Formatea una fórmula corta dentro de modo matemático LaTeX ``$...$``."""
    s = str(expr or "").strip()
    if not s:
        return ""
    repls = (
        ("Ω", r"\Omega "), ("Ω", r"\Omega "), ("µ", r"\mu "), ("μ", r"\mu "),
        ("λ", r"\lambda "), ("η", r"\eta "), ("θ", r"\theta "), ("Δ", r"\Delta "),
        ("Σ", r"\Sigma "), ("Π", r"\Pi "), ("π", r"\pi "), ("σ", r"\sigma "),
        ("α", r"\alpha "), ("β", r"\beta "), ("γ", r"\gamma "), ("ε", r"\varepsilon "),
        ("ρ", r"\rho "), ("ω", r"\omega "), ("Γ", r"\Gamma "),
        ("≤", r"\leq "), ("≥", r"\geq "), ("≠", r"\neq "), ("≈", r"\approx "),
        ("→", r"\to "), ("⇒", r"\Rightarrow "), ("·", r"\cdot "), ("×", r"\times "),
        ("−", "-"), ("°", r"^\circ "), ("²", "^2"), ("³", "^3"),
        ("∞", r"\infty "), ("∂", r"\partial "), ("∇", r"\nabla "),
        ("∫", r"\int "), ("ℝ", r"\mathbb{R}"), ("ℂ", r"\mathbb{C}"),
        ("¬", r"\neg "), ("∩", r"\cap "), ("∪", r"\cup "), ("%", r"\%"),
    )
    for u, t in repls:
        s = s.replace(u, t)
    s = re.sub(r"√\(([^)]+)\)", r"\\sqrt{\1}", s)
    return f"${s}$"


def solution_to_markdown(sol: ExamSolution, statement: str = "", title: str = "") -> str:
    """Genera un documento Markdown limpio con el desarrollo completo."""
    dom_name = _DOMAIN_TITLES.get(sol.domain, sol.domain)
    hdr = title or f"Resolución de examen ({dom_name})"
    lines = [f"# {hdr}", f"*{sol.solved_count}/{len(sol.parts)} apartados resueltos*", ""]
    if statement.strip():
        lines.extend(["## Enunciado", statement.strip(), ""])
    for p in sol.parts:
        heading = f"Apartado {p.label})" if p.label else "Resolución"
        lines.append(f"## {heading}")
        if p.asks:
            lines.append(f"> {p.asks}\n")
        if p.inherited:
            lines.append(f"*Datos heredados:* {'; '.join(p.inherited)}\n")
        if p.solved:
            lines.append(f"**Resultado:** {p.summary}\n")
            for st in p.steps:
                tag = " *(cálculo previo)*" if st.source == "cálculo previo" else ""
                row = f"- **{st.title}**{tag}"
                if st.formula:
                    row += f" · `{st.formula}`"
                if st.substitution:
                    row += f" · {st.substitution}"
                if st.result:
                    row += f" → **{st.result}**"
                lines.append(row)
            lines.append("")
        else:
            lines.append(f"*No resuelto:* {p.error}\n")
    return "\n".join(lines).strip()


def solution_to_latex(sol: ExamSolution, statement: str = "", title: str = "") -> str:
    """Genera un documento LaTeX completo y compilable (``pdflatex``/``xelatex``/Overleaf)."""
    dom_name = _DOMAIN_TITLES.get(sol.domain, sol.domain)
    doc_title = _tex_escape(title or f"Resolución de examen — {dom_name}")
    today = datetime.now().strftime("%d/%m/%Y")

    out: list[str] = [
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage[spanish]{babel}",
        r"\usepackage{amsmath,amssymb,booktabs}",
        r"\usepackage[margin=2.2cm]{geometry}",
        r"\usepackage{xcolor}",
        r"\definecolor{accent}{HTML}{2563EB}",
        r"\definecolor{okbg}{HTML}{EFF6FF}",
        r"\setlength{\parindent}{0pt}",
        r"\setlength{\parskip}{6pt}",
        "",
        f"\\title{{{doc_title}}}",
        r"\author{AcademicCore}",
        f"\\date{{{today}}}",
        "",
        r"\begin{document}",
        r"\maketitle",
        f"\\noindent\\textbf{{Laboratorio:}} {_tex_escape(dom_name)} \\hfill \\textbf{{Apartados resueltos:}} {sol.solved_count}/{len(sol.parts)}\\\\[4pt]",
        r"\hrule\vspace{10pt}",
    ]

    if statement.strip():
        out.extend([
            r"\section*{Enunciado}",
            _tex_escape(statement.strip()),
            "",
        ])

    for p in sol.parts:
        heading = f"Apartado {p.label})" if p.label else "Resolución"
        out.append(f"\\section*{{{_tex_escape(heading)}}}")
        if p.asks:
            out.append(f"\\textit{{{_tex_escape(p.asks)}}}\\\\[4pt]")
        if p.inherited:
            out.append(f"{{\\small\\color{{gray}}Datos heredados: {_tex_escape('; '.join(p.inherited))}}}\\\\[4pt]")
        if p.solved:
            out.append(
                f"\\noindent\\fcolorbox{{accent}}{{okbg}}{{\\parbox{{\\dimexpr\\linewidth-2\\fboxsep-2\\fboxrule}}{{\\textbf{{Resultado:}} {_tex_escape(p.summary)}}}}}\\\\[6pt]"
            )
            if p.steps:
                out.append(r"\begin{enumerate}")
                for st in p.steps:
                    pre = r" \textit{(cálculo previo)}" if st.source == "cálculo previo" else ""
                    parts_l = [f"\\textbf{{{_tex_escape(st.title)}}}{pre}"]
                    if st.formula:
                        parts_l.append(_tex_math(st.formula))
                    if st.substitution:
                        parts_l.append(_tex_escape(st.substitution))
                    if st.result:
                        parts_l.append(f"$\\Rightarrow$ \\textbf{{{_tex_escape(st.result)}}}")
                    out.append("  \\item " + " \\quad ".join(parts_l))
                out.append(r"\end{enumerate}")
        else:
            out.append(f"\\textbf{{No resuelto:}} {_tex_escape(p.error)}")
        out.append("")

    out.append(r"\end{document}")
    return "\n".join(out)


def export_solution_latex(sol: ExamSolution, dest_path: str | Path, statement: str = "", title: str = "") -> Path:
    """Guarda la resolución en un fichero ``.tex`` UTF-8."""
    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(solution_to_latex(sol, statement=statement, title=title), encoding="utf-8")
    return dst


def export_solution_pdf(sol: ExamSolution, dest_path: str | Path, statement: str = "", title: str = "") -> Path:
    """Genera un PDF A4 maquetado directamente sin requerir compilador LaTeX externo (PyMuPDF Story)."""
    import fitz

    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dom_name = _DOMAIN_TITLES.get(sol.domain, sol.domain)
    doc_title = html.escape(title or f"Resolución de examen — {dom_name}")
    today = datetime.now().strftime("%d/%m/%Y")

    blocks: list[str] = [
        f"<h1>{doc_title}</h1>",
        f"<p class='meta'><b>Laboratorio:</b> {html.escape(dom_name)} &nbsp;·&nbsp; "
        f"<b>Apartados resueltos:</b> {sol.solved_count}/{len(sol.parts)} &nbsp;·&nbsp; {today}</p><hr/>",
    ]
    if statement.strip():
        blocks.append(f"<h2>Enunciado</h2><p class='stmt'>{html.escape(statement.strip()).replace(chr(10), '<br/>')}</p>")

    for p in sol.parts:
        heading = f"Apartado {p.label})" if p.label else "Resolución"
        blocks.append(f"<h2>{html.escape(heading)}</h2>")
        if p.asks:
            blocks.append(f"<p class='asks'>{html.escape(p.asks)}</p>")
        if p.inherited:
            blocks.append(f"<p class='inh'>Datos heredados: {html.escape('; '.join(p.inherited))}</p>")
        if p.solved:
            blocks.append(f"<div class='resbox'><b>Resultado:</b> {html.escape(p.summary)}</div>")
            if p.steps:
                items = []
                for st in p.steps:
                    pre = " <span class='pre'>[cálculo previo]</span>" if st.source == "cálculo previo" else ""
                    line = f"<b>{html.escape(st.title)}</b>{pre}"
                    if st.formula:
                        line += f" &nbsp; <code>{html.escape(st.formula)}</code>"
                    if st.substitution:
                        line += f" &nbsp; {html.escape(st.substitution)}"
                    if st.result:
                        line += f" &nbsp; → <b>{html.escape(st.result)}</b>"
                    items.append(f"<li>{line}</li>")
                blocks.append("<ol>" + "".join(items) + "</ol>")
        else:
            blocks.append(f"<div class='errbox'><b>No resuelto:</b> {html.escape(p.error)}</div>")

    css = """
    body { font-family: sans-serif; font-size: 10.5pt; color: #111827; line-height: 1.45; }
    h1 { font-size: 16pt; color: #0f172a; margin-bottom: 4pt; }
    h2 { font-size: 12.5pt; color: #1d4ed8; margin-top: 14pt; margin-bottom: 4pt; }
    .meta { font-size: 9pt; color: #475569; margin-top: 0; }
    .stmt { background: #f8fafc; padding: 8pt; border-left: 3pt solid #94a3b8; }
    .asks { font-style: italic; color: #334155; margin-top: 2pt; }
    .inh { font-size: 9pt; color: #64748b; }
    .resbox { background: #eff6ff; border-left: 3pt solid #2563eb; padding: 7pt 9pt; margin: 6pt 0; }
    .errbox { background: #fef2f2; border-left: 3pt solid #dc2626; padding: 7pt 9pt; margin: 6pt 0; }
    .pre { font-size: 8.5pt; color: #1d4ed8; font-weight: bold; }
    code { font-family: monospace; background: #f1f5f9; padding: 1pt 3pt; }
    ol { margin-top: 4pt; padding-left: 18pt; }
    li { margin-bottom: 4pt; }
    """
    story = fitz.Story(html="<html><body>" + "\n".join(blocks) + "</body></html>", user_css=css)
    writer = fitz.DocumentWriter(str(dst))
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (48, 48, -48, -48)
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return dst


def export_solution_docx(sol: ExamSolution, dest_path: str | Path, statement: str = "", title: str = "") -> Path:
    """Genera un documento Word (.docx) maquetado con bloques de resultado y paso a paso."""
    from docx import Document
    from docx.shared import Pt, RGBColor

    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dom_name = _DOMAIN_TITLES.get(sol.domain, sol.domain)
    today = datetime.now().strftime("%d/%m/%Y")

    doc = Document()
    h = doc.add_heading(title or f"Resolución de examen — {dom_name}", level=0)
    if h.runs:
        h.runs[0].font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    meta = doc.add_paragraph()
    r_m = meta.add_run(f"Laboratorio: {dom_name}  ·  Apartados resueltos: {sol.solved_count}/{len(sol.parts)}  ·  {today}")
    r_m.font.size = Pt(9.5)
    r_m.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    if statement.strip():
        doc.add_heading("Enunciado", level=1)
        doc.add_paragraph(statement.strip())

    for p in sol.parts:
        heading = f"Apartado {p.label})" if p.label else "Resolución"
        doc.add_heading(heading, level=1)
        if p.asks:
            pa = doc.add_paragraph()
            ra = pa.add_run(p.asks)
            ra.italic = True
        if p.inherited:
            pi = doc.add_paragraph()
            ri = pi.add_run(f"Datos heredados: {'; '.join(p.inherited)}")
            ri.font.size = Pt(9)
            ri.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
        if p.solved:
            pr = doc.add_paragraph()
            r1 = pr.add_run("Resultado: ")
            r1.bold = True
            r1.font.color.rgb = RGBColor(0x1D, 0x4E, 0xD8)
            r2 = pr.add_run(p.summary)
            r2.bold = True
            for idx, st in enumerate(p.steps, start=1):
                ps = doc.add_paragraph(style="List Number")
                rt = ps.add_run(st.title)
                rt.bold = True
                if st.source == "cálculo previo":
                    rp = ps.add_run(" [cálculo previo]")
                    rp.italic = True
                    rp.font.color.rgb = RGBColor(0x1D, 0x4E, 0xD8)
                if st.formula:
                    rf = ps.add_run(f"  ·  {st.formula}")
                    rf.font.name = "Consolas"
                    rf.font.size = Pt(9.5)
                if st.substitution:
                    ps.add_run(f"  ·  {st.substitution}")
                if st.result:
                    ps.add_run("  →  ")
                    rr = ps.add_run(st.result)
                    rr.bold = True
        else:
            pe = doc.add_paragraph()
            re_ = pe.add_run(f"No resuelto: {p.error}")
            re_.font.color.rgb = RGBColor(0xDC, 0x26, 0x26)

    doc.save(str(dst))
    return dst


__all__ = [
    "export_solution_docx",
    "export_solution_latex",
    "export_solution_pdf",
    "solution_to_latex",
    "solution_to_markdown",
]
