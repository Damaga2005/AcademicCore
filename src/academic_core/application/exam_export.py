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


def _collect_verified_quantities(sol: ExamSolution) -> list[tuple[str, str, str]]:
    """Mejora 44: recopila todas las magnitudes verificadas para la tabla resumen."""
    rows: list[tuple[str, str, str]] = []
    for p in sol.parts:
        if not p.solved:
            continue
        origin = f"Apartado {p.label})" if p.label else "Resolución"
        for q in p.values:
            rows.append((q.label, q.formatted(), q.source or origin))
    return rows


def solution_to_latex(
    sol: ExamSolution,
    statement: str = "",
    title: str = "",
    figure_paths: tuple[str, ...] | list[str] = (),
) -> str:
    """Genera un documento LaTeX completo y compilable (con figuras opcionales y tabla resumen)."""
    dom_name = _DOMAIN_TITLES.get(sol.domain, sol.domain)
    doc_title = _tex_escape(title or f"Resolución de examen — {dom_name}")
    today = datetime.now().strftime("%d/%m/%Y")
    valid_figs = [Path(fp) for fp in figure_paths if fp and Path(fp).is_file()]

    out: list[str] = [
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage[spanish]{babel}",
        r"\usepackage{amsmath,amssymb,booktabs,graphicx}",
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

    if valid_figs:
        out.append(r"\section*{Figura detectada}")
        for fp in valid_figs[:2]:
            posix = fp.as_posix()
            out.append(f"\\begin{{center}}\\includegraphics[width=0.72\\linewidth]{{{posix}}}\\end{{center}}")
        out.append("")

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

    qrows = _collect_verified_quantities(sol)
    if qrows:
        out.extend([
            r"\section*{Resumen de magnitudes verificadas}",
            r"\begin{tabular}{lll}",
            r"\toprule",
            r"\textbf{Magnitud} & \textbf{Valor} & \textbf{Origen} \\",
            r"\midrule",
        ])
        for lbl, val, org in qrows[:24]:
            out.append(f"{_tex_escape(lbl)} & {_tex_escape(val)} & {_tex_escape(org)} \\\\")
        out.extend([r"\bottomrule", r"\end{tabular}", ""])

    out.append(r"\end{document}")
    return "\n".join(out)


def export_solution_latex(
    sol: ExamSolution,
    dest_path: str | Path,
    statement: str = "",
    title: str = "",
    figure_paths: tuple[str, ...] | list[str] = (),
) -> Path:
    """Guarda la resolución en un fichero ``.tex`` UTF-8."""
    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(solution_to_latex(sol, statement=statement, title=title, figure_paths=figure_paths), encoding="utf-8")
    return dst


def _build_solution_html(
    sol: ExamSolution,
    statement: str = "",
    title: str = "",
    figure_paths: tuple[str, ...] | list[str] = (),
) -> tuple[str, str]:
    import base64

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

    for fp in figure_paths[:2]:
        p_img = Path(fp)
        if p_img.is_file():
            b64 = base64.b64encode(p_img.read_bytes()).decode("ascii")
            blocks.append(f"<div class='fig'><img src='data:image/png;base64,{b64}' style='max-width:420px;max-height:220px;'/></div>")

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

    qrows = _collect_verified_quantities(sol)
    if qrows:
        trs = "".join(
            f"<tr><td>{html.escape(lbl)}</td><td><b>{html.escape(val)}</b></td><td>{html.escape(org)}</td></tr>"
            for lbl, val, org in qrows[:24]
        )
        blocks.append(
            "<h2>Resumen de magnitudes verificadas</h2>"
            "<table><thead><tr><th>Magnitud</th><th>Valor</th><th>Origen</th></tr></thead>"
            f"<tbody>{trs}</tbody></table>"
        )

    css = """
    body { font-family: sans-serif; font-size: 10.5pt; color: #111827; line-height: 1.45; max-width: 780px; margin: 0 auto; }
    h1 { font-size: 16pt; color: #0f172a; margin-bottom: 4pt; }
    h2 { font-size: 12.5pt; color: #1d4ed8; margin-top: 14pt; margin-bottom: 4pt; }
    .meta { font-size: 9pt; color: #475569; margin-top: 0; }
    .stmt { background: #f8fafc; padding: 8pt; border-left: 3pt solid #94a3b8; }
    .fig { text-align: center; margin: 8pt 0; }
    .asks { font-style: italic; color: #334155; margin-top: 2pt; }
    .inh { font-size: 9pt; color: #64748b; }
    .resbox { background: #eff6ff; border-left: 3pt solid #2563eb; padding: 7pt 9pt; margin: 6pt 0; }
    .errbox { background: #fef2f2; border-left: 3pt solid #dc2626; padding: 7pt 9pt; margin: 6pt 0; }
    .pre { font-size: 8.5pt; color: #1d4ed8; font-weight: bold; }
    code { font-family: monospace; background: #f1f5f9; padding: 1pt 3pt; }
    ol { margin-top: 4pt; padding-left: 18pt; }
    li { margin-bottom: 4pt; }
    table { width: 100%; border-collapse: collapse; margin-top: 6pt; font-size: 9.5pt; }
    th, td { border: 1px solid #cbd5e1; padding: 4pt 6pt; text-align: left; }
    th { background: #f1f5f9; }
    """
    return "<html><head><meta charset='utf-8'/></head><body>" + "\n".join(blocks) + "</body></html>", css


def export_solution_html(
    sol: ExamSolution,
    dest_path: str | Path,
    statement: str = "",
    title: str = "",
    figure_paths: tuple[str, ...] | list[str] = (),
) -> Path:
    """Mejora 45: genera un HTML autónomo imprimible con figuras incrustadas y tabla resumen."""
    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    body_html, css = _build_solution_html(sol, statement=statement, title=title, figure_paths=figure_paths)
    full = body_html.replace("</head>", f"<style>{css}</style></head>")
    dst.write_text(full, encoding="utf-8")
    return dst


def export_solution_json(sol: ExamSolution, dest_path: str | Path, statement: str = "", title: str = "") -> Path:
    """Mejora 46: exporta un JSON trazable completo para auditoría y verificación Regla 11."""
    import json

    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "academiccore-exam-solution/1",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "title": title or f"Resolución ({sol.domain})",
        "domain": sol.domain,
        "statement": statement,
        "all_solved": sol.all_solved,
        "solved_count": sol.solved_count,
        "total_count": len(sol.parts),
        "parts": [
            {
                "label": p.label,
                "asks": p.asks,
                "solved": p.solved,
                "summary": p.summary,
                "error": p.error,
                "inherited": list(p.inherited),
                "values": [{"key": q.key, "label": q.label, "value": q.value, "unit": q.unit, "source": q.source} for q in p.values],
                "steps": [{"title": st.title, "formula": st.formula, "substitution": st.substitution, "result": st.result, "source": st.source} for st in p.steps],
            }
            for p in sol.parts
        ],
    }
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return dst


def export_solution_pdf(
    sol: ExamSolution,
    dest_path: str | Path,
    statement: str = "",
    title: str = "",
    figure_paths: tuple[str, ...] | list[str] = (),
) -> Path:
    """Genera un PDF A4 maquetado directamente (con figuras recortadas y tabla resumen, PyMuPDF Story)."""
    import fitz

    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    body_html, css = _build_solution_html(sol, statement=statement, title=title, figure_paths=figure_paths)
    story = fitz.Story(html=body_html, user_css=css)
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


def export_solution_docx(
    sol: ExamSolution,
    dest_path: str | Path,
    statement: str = "",
    title: str = "",
    figure_paths: tuple[str, ...] | list[str] = (),
) -> Path:
    """Genera un documento Word (.docx) maquetado con figuras incrustadas, paso a paso y tabla resumen."""
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor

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

    for fp in figure_paths[:2]:
        if Path(fp).is_file():
            try:
                doc.add_picture(str(fp), width=Inches(4.6))
            except Exception:  # noqa: BLE001
                pass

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
            for st in p.steps:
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

    qrows = _collect_verified_quantities(sol)
    if qrows:
        doc.add_heading("Resumen de magnitudes verificadas", level=1)
        tbl = doc.add_table(rows=1, cols=3)
        hdr = tbl.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text = "Magnitud", "Valor", "Origen"
        for lbl, val, org in qrows[:24]:
            row = tbl.add_row().cells
            row[0].text, row[1].text, row[2].text = lbl, val, org

    doc.save(str(dst))
    return dst


def export_solution_csv(sol: ExamSolution, dest_path: str | Path) -> Path:
    """Mejora 91: exporta todas las magnitudes verificadas a CSV UTF-8 (Excel/MATLAB/Python)."""
    import csv

    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["apartado", "clave", "magnitud", "valor", "unidad", "origen"])
        for p in sol.parts:
            if not p.solved:
                continue
            ap = p.label or "unico"
            for q in p.values:
                w.writerow([ap, q.key, q.label, q.value, q.unit, q.source])
    return dst


def export_solution_python_script(sol: ExamSolution, dest_path: str | Path, statement: str = "") -> Path:
    """Mejora 92: genera un script Python reproducible con los resultados y pasos verificados."""
    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# -*- coding: utf-8 -*-",
        f'"""Resolución reproducible exportada desde AcademicCore ({sol.domain})."""',
        "",
        f"STATEMENT = {statement!r}",
        f"DOMAIN = {sol.domain!r}",
        "RESULTS = {",
    ]
    for p in sol.parts:
        if not p.solved:
            continue
        ap = p.label or "main"
        vals = {q.key: q.value for q in p.values}
        lines.append(f"    {ap!r}: {vals!r},")
    lines.extend([
        "}",
        "",
        'if __name__ == "__main__":',
        "    for part, vals in RESULTS.items():",
        '        print(f"Apartado {part}):", vals)',
        "",
    ])
    dst.write_text("\n".join(lines), encoding="utf-8")
    return dst


def solution_to_slides_markdown(sol: ExamSolution, statement: str = "", title: str = "") -> str:
    """Mejora 93: genera una presentación en diapositivas Markdown (compatible con Marp)."""
    dom_name = _DOMAIN_TITLES.get(sol.domain, sol.domain)
    hdr = title or f"Resolución — {dom_name}"
    slides = [
        f"---\nmarp: true\npaginate: true\n---\n\n# {hdr}\n\n**{sol.solved_count}/{len(sol.parts)} apartados resueltos**",
    ]
    if statement.strip():
        slides.append(f"## Enunciado\n\n{statement.strip()}")
    for p in sol.parts:
        h = f"Apartado {p.label})" if p.label else "Resolución"
        body = [f"## {h}"]
        if p.asks:
            body.append(f"> {p.asks}")
        if p.solved:
            body.append(f"**Resultado:** `{p.summary}`")
            for st in p.steps[:6]:
                body.append(f"- **{st.title}**: {st.result}")
        else:
            body.append(f"*No resuelto:* {p.error}")
        slides.append("\n\n".join(body))
    return "\n\n---\n\n".join(slides)


__all__ = [
    "export_solution_csv",
    "export_solution_docx",
    "export_solution_html",
    "export_solution_json",
    "export_solution_latex",
    "export_solution_pdf",
    "export_solution_python_script",
    "solution_to_latex",
    "solution_to_markdown",
    "solution_to_slides_markdown",
]
