# SPDX-License-Identifier: MIT
"""DL-10: informe de un diseño del editor digital (Markdown, LaTeX o HTML).

Contenido, en este orden:

1. Resumen: entradas, salidas y elementos por tipo.
2. Problemas del DRC (si hay, el análisis lógico no se hace y se dice por qué).
3. Variables: qué letra usa el análisis para cada entrada del esquema.
4. Combinacional (sin biestables ni tres estados, y hasta ``MAX_VARIABLES`` entradas): la
   tabla de verdad (la de ``tabla_de_verdad``) y, por salida, la suma de productos canónica
   y una mínima de Quine-McCluskey (``quine_mccluskey``; se dice si está certificada).
5. Secuencial: los biestables con su tipo, flanco y valor inicial.
6. Esquema: en Markdown y LaTeX, una referencia al fichero de imagen que se pase
   (``figura``); en HTML, el SVG que se pase, en línea.

Todo lo que viene del usuario (nombres, notas) se escapa para el formato de salida. El
informe no inventa nada: lo que no se puede calcular se dice («omitida: …»).
"""

from __future__ import annotations

import html as _html
from collections import Counter

from academic_core.application.digital_design import (
    FLIPFLOPS,
    INPUT,
    OUTPUT,
    DigitalDesign,
)
from academic_core.domain.digital.boolean.canonical import sop_canonica
from academic_core.domain.digital.boolean.expr import to_text
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.informe.formato_md_tex_html": "formato {formato}: md, tex o html",
    "app.informe.informe_circuito": "Informe del circuito «{name}»",
    "app.informe.hay_errores_drc": "hay errores del DRC",
    "app.informe.circuito_tiene_biestables_no": "el circuito tiene biestables (no es una función de las entradas)",
    "app.informe.usa_tres_estados_drenador": "usa tres estados o drenador abierto",
    "app.informe.omitida_variables_informe_llega": "Omitida: {n} variables (el informe llega a {max_variables}).",
    "app.informe.entrada_esquema": "Entrada del esquema",
    "app.informe.figura_svg_no_puede": "la figura SVG no puede llevar scripts",
}
registrar(TEXTOS)

MAX_VARIABLES = 8
FORMATOS = ("md", "tex", "html")


def _tex(s: str) -> str:
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
           "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
           "^": r"\textasciicircum{}"}
    return "".join(rep.get(c, c) for c in str(s))


def _md(s: str) -> str:
    return "".join("\\" + c if c in "\\`*_[]|<>" else c for c in str(s))


def _expr_tex(e) -> str:
    return to_text(e, "ascii").replace("*", r"\cdot ").replace(" ^ ", r" \oplus ")


class _Doc:
    def __init__(self, formato: str):
        self.f = formato
        self.l: list[str] = []

    def esc(self, s):
        return {"md": _md, "tex": _tex, "html": _html.escape}[self.f](s)

    def titulo(self, s, nivel=1):
        if self.f == "md":
            self.l += ["#" * nivel + " " + self.esc(s), ""]
        elif self.f == "tex":
            cmd = {1: "section*", 2: "subsection*", 3: "subsubsection*"}[nivel]
            self.l.append(f"\\{cmd}{{{self.esc(s)}}}")
        else:
            self.l.append(f"<h{nivel}>{self.esc(s)}</h{nivel}>")

    def parrafo(self, s, crudo=False):
        t = s if crudo else self.esc(s)
        self.l += [t, ""] if self.f != "html" else [f"<p>{t}</p>"]

    def lista(self, items):
        if self.f == "md":
            self.l += [f"- {self.esc(x)}" for x in items] + [""]
        elif self.f == "tex":
            self.l += ["\\begin{itemize}"] + [f"\\item {self.esc(x)}" for x in items] \
                + ["\\end{itemize}"]
        else:
            self.l += ["<ul>"] + [f"<li>{self.esc(x)}</li>" for x in items] + ["</ul>"]

    def tabla(self, cab, filas):
        if self.f == "md":
            self.l.append("| " + " | ".join(self.esc(c) for c in cab) + " |")
            self.l.append("|" + "---|" * len(cab))
            self.l += ["| " + " | ".join(self.esc(c) for c in f) + " |" for f in filas]
            self.l.append("")
        elif self.f == "tex":
            self.l.append(f"\\begin{{tabular}}{{{'c' * len(cab)}}}")
            self.l.append(" & ".join(self.esc(c) for c in cab) + r" \\ \hline")
            self.l += [" & ".join(self.esc(c) for c in f) + r" \\" for f in filas]
            self.l.append("\\end{tabular}")
            self.l.append("")
        else:
            self.l.append("<table border=\"1\" cellspacing=\"0\" cellpadding=\"3\">")
            self.l.append("<tr>" + "".join(f"<th>{self.esc(c)}</th>" for c in cab) + "</tr>")
            self.l += ["<tr>" + "".join(f"<td>{self.esc(c)}</td>" for c in f) + "</tr>"
                       for f in filas]
            self.l.append("</table>")

    def expr(self, nombre, e):
        if self.f == "md":
            self.l += [f"- `{nombre} = {to_text(e, 'ascii')}`"]
        elif self.f == "tex":
            self.l.append(f"\\[ \\text{{{self.esc(nombre)}}} = {_expr_tex(e)} \\]")
        else:
            self.l.append(f"<p><code>{self.esc(nombre)} = {self.esc(to_text(e, 'ascii'))}"
                          "</code></p>")


def informe(diseno: DigitalDesign, formato: str = "md", figura: str | None = None) -> str:
    """Informe del diseño en ``formato`` (``md``, ``tex`` o ``html``). ``figura``: en md y
    tex, el nombre del fichero de imagen del esquema; en html, el texto SVG."""
    if formato not in FORMATOS:
        raise _err(ValidationError, "INVALID_REPORT", _m("app.informe.formato_md_tex_html", formato=repr(formato)))
    d = _Doc(formato)
    els = diseno.elements
    entradas = [e for e, x in els.items() if x["type"] == INPUT]
    salidas = [e for e, x in els.items() if x["type"] == OUTPUT]
    d.titulo(_m("app.informe.informe_circuito", name=_v(diseno.name)))
    d.titulo("Resumen", 2)
    tipos = Counter(x["type"] for x in els.values())
    d.lista([f"Entradas ({len(entradas)}): {', '.join(entradas) or '—'}",
             f"Salidas ({len(salidas)}): {', '.join(salidas) or '—'}",
             "Elementos: " + (", ".join(f"{t} × {n}" for t, n in sorted(tipos.items()))
                              or "ninguno")])
    problemas = diseno.problems()
    secuencial = diseno.es_secuencial()
    d.titulo("Comprobaciones (DRC)", 2)
    errores = [p for p in problemas if not p.startswith("tiene biestables")]
    d.lista(errores) if errores else d.parrafo("Sin errores.")
    if secuencial:
        d.titulo("Biestables", 2)
        filas = [(eid, x["type"], x.get("flanco", "asc"), str(x.get("inicial", 0)))
                 for eid, x in els.items() if x["type"] in FLIPFLOPS]
        d.tabla(("Biestable", "Tipo", "Flanco", "Inicial"), filas)
    analizable = not errores and not secuencial and not diseno.tiene_tres_estados()
    d.titulo("Función lógica", 2)
    if not analizable:
        motivo = (_m("app.informe.hay_errores_drc") if errores else
                  _m("app.informe.circuito_tiene_biestables_no")
                  if secuencial else _m("app.informe.usa_tres_estados_drenador"))
        d.parrafo(f"Omitida: {motivo}.")
    else:
        f = diseno.funcion()
        if len(f.variables) > MAX_VARIABLES:
            d.parrafo(_m("app.informe.omitida_variables_informe_llega", n=_v(len(f.variables)), max_variables=_v(MAX_VARIABLES)))
        else:
            t = f.tabla()
            d.titulo("Variables", 3)
            d.tabla(("Variable", _m("app.informe.entrada_esquema")), [(v, i) for i, v in f.variables])
            d.titulo("Tabla de verdad", 3)
            filas = [(str(i), *map(str, bits), *("X" if v is None else str(v) for v in vals))
                     for i, bits, vals in t.rows("binario")]
            d.tabla(("#", *t.variables, *t.outputs), filas)
            d.titulo("Expresiones", 3)
            for o in t.outputs:
                d.expr(f"{o} (canónica)", sop_canonica(t, o))
                r = quine_mccluskey(t.n, t.minterms(o), t.dont_cares(o), nombres=t.variables)
                if r.soluciones:
                    d.expr(f"{o} (mínima{'' if r.certificado else ', sin certificar'})",
                           r.soluciones[0].expr)
            if d.f == "md":
                d.l.append("")
    d.titulo("Esquema", 2)
    if figura is None:
        d.parrafo("(sin figura)")
    elif formato == "md":
        d.parrafo(f"![Esquema]({figura})", crudo=True)
    elif formato == "tex":
        d.parrafo(f"\\includegraphics[width=\\linewidth]{{{_tex(figura)}}}", crudo=True)
    else:
        if "<script" in figura.lower():
            raise _err(ValidationError, "INVALID_REPORT", _m("app.informe.figura_svg_no_puede"))
        d.l.append(figura)
    cuerpo = "\n".join(d.l).rstrip() + "\n"
    if formato == "tex":
        return ("\\documentclass{article}\n\\usepackage[utf8]{inputenc}\n"
                "\\usepackage[T1]{fontenc}\n\\usepackage{graphicx}\n\\usepackage{amsmath}\n"
                "\\begin{document}\n" + cuerpo + "\\end{document}\n")
    if formato == "html":
        return ("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>"
                + _html.escape(diseno.name) + "</title></head><body>\n" + cuerpo
                + "</body></html>\n")
    return cuerpo


__all__ = ["FORMATOS", "MAX_VARIABLES", "informe"]
