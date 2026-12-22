# SPDX-License-Identifier: MIT
"""Del informe a bloques numerados, listos para pintar: la numeración, las leyendas y el índice salen de aquí.

Lo usan igual la vista previa, el PDF y el HTML.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from academic_core.documents import ast as A
from academic_core.domain.reports import ENGINE_CA, TEXTS, Report

# un texto es una lista de tramos ``(texto, estilo)``; estilo: "", "b", "i", "m" (monoespaciada) o, en código,
# "kw", "ty", "st", "cm"


@dataclass
class Block:
    kind: str                     # h | p | list | table | figure | code
    runs: list = field(default_factory=list)
    level: int = 1
    label: str = ""               # «1.», «2.1»: número del título
    anchor: str = ""
    ordered: bool = False
    items: list = field(default_factory=list)     # de una lista: [tramos, …]
    head: list = field(default_factory=list)      # de una tabla: [tramos, …]
    rows: list = field(default_factory=list)
    image: str = ""               # file:<id> | circuit; vacía: falta
    missing: str = ""
    caption: tuple[str, str] | None = None        # («Figura 1:», texto)


@dataclass(frozen=True)
class Entry:
    level: int
    text: str
    anchor: str


@dataclass
class Source:
    """Lo del proyecto que entra en el informe."""
    files: list = field(default_factory=list)     # ProjectFile
    tasks: list = field(default_factory=list)     # ProjectTask
    checks: tuple = ()
    texts: dict = field(default_factory=dict)     # id de archivo → contenido
    engine: A.Document | None = None              # informe del motor
    circuit_name: str = ""


def plain(runs) -> str:
    return "".join(t for t, _s in runs)


def _bold(text: str) -> list:
    """``**negrita**``."""
    return [(t, "b" if n % 2 else "") for n, t in enumerate(re.split(r"\*\*(.+?)\*\*", text)) if t]


# -- del documento del motor ------------------------------------------------------------------------
def _inline(nodes, style: str = "") -> list:
    out = []
    for n in nodes:
        if n.kind == "text":
            out.append((n.attrs["value"], style))
        elif n.kind == "inline_code":
            out.append((n.attrs["code"], "m"))
        elif n.kind == "equation":
            out.append((n.attrs["source"], "m"))
        else:
            out += _inline(n.children, {"strong": "b", "emphasis": "i"}.get(n.kind, style))
    return out


def _engine_blocks(nodes) -> list[Block]:
    out = []
    for n in nodes:
        if n.kind == "heading":
            out.append(Block("h", _inline(n.children), level=2))
        elif n.kind == "section":
            out.append(Block("h", [(n.attrs["title"], "")], level=2))
            out += _engine_blocks(n.children)
        elif n.kind == "list":
            out.append(Block("list", ordered=bool(n.attrs.get("ordered")), items=[
                [run for c in item.children for run in (_inline(c.children) if c.children else _inline([c]))]
                for item in n.children]))
        elif n.kind == "table":
            rows = [([_inline(c.children) for c in r.children], any(c.attrs.get("header") for c in r.children))
                    for r in n.children]
            head = rows[0][0] if rows and rows[0][1] else []
            out.append(Block("table", head=head, rows=[r for r, _h in (rows[1:] if head else rows)]))
        elif n.kind == "code_block":
            out.append(Block("code", [(n.attrs["code"].rstrip("\n"), "")]))
        elif n.kind == "quote":
            out += _engine_blocks(n.children)
        elif n.kind != "thematic_break" and (runs := _inline(n.children) if n.children else _inline([n])):
            out.append(Block("p", runs))
    return out


def engine_sections(doc: A.Document) -> list[tuple[str, list[Block]]]:
    """``[(título, bloques)]``, tanto si el documento va por secciones como por títulos de nivel 2."""
    out: list[tuple[str, list]] = []
    for n in doc.children:
        if n.kind == "section":
            out.append((n.attrs["title"], list(n.children)))
        elif n.kind == "heading" and n.attrs["level"] <= 2:
            if n.attrs["level"] == 2:
                out.append((plain(_inline(n.children)), []))
        elif out:
            out[-1][1].append(n)
    return [(title, _engine_blocks(nodes)) for title, nodes in out]


# -- código -----------------------------------------------------------------------------------------
_VHDL = (("cm", r"--[^\n]*"), ("st", r'"[01]+"'),
         ("ty", r"\b(?i:std_logic_vector|std_logic|integer|unsigned|signed|boolean)\b"),
         ("kw", r"\b(?i:library|use|entity|is|port|in|out|inout|end|architecture|of|signal|begin|when|else|process|if|"
                r"then|elsif|case|others|downto|to|component|map|all)\b"))
_PYTHON = (("cm", r"#[^\n]*"), ("st", r"\"[^\"\n]*\"|'[^'\n]*'"),
           ("kw", r"\b(?:def|return|import|from|for|in|if|else|elif|as|with|while|lambda|class|try|except|not|and|or|"
                  r"None|True|False)\b"))


def highlight(name: str, text: str) -> list:
    end = name.rpartition(".")[2].lower()
    rules = _VHDL if end in ("vhd", "vhdl") else _PYTHON if end == "py" else ()
    if not rules:
        return [(text, "")]
    out, at = [], 0
    for m in re.finditer("|".join(f"(?P<{k}>{rx})" for k, rx in rules), text):
        if m.start() > at:
            out.append((text[at:m.start()], ""))
        out.append((m[0], m.lastgroup))
        at = m.end()
    return out + ([(text[at:], "")] if at < len(text) else [])


# -- el informe -------------------------------------------------------------------------------------
class _Builder:
    def __init__(self, report: Report, source: Source) -> None:
        self.r, self.src = report, source
        self.s, self.t = report.style, TEXTS[report.lang]
        self.blocks: list[Block] = []
        self.toc: list[Entry] = []
        self.count = {"h1": 0, "h2": 0, "fig": 0, "tab": 0}
        self.dot = "." if self.s["num"] == "1." else ""
        self.numbered = self.s["num"] != "none"
        # con la numeración del enunciado, lo que no sale de él va sin número
        self.like = report.like_statement and report.statement is not None \
            and any(s.from_statement for s in report.sections)

    def head(self, level: int, text: str, label: str = "") -> None:
        anchor = f"h{len(self.toc)}"
        self.toc.append(Entry(level, f"{label} {text}".strip(), anchor))
        self.blocks.append(Block("h", [(text, "")], level=level, label=label, anchor=anchor))

    def h1(self, text: str, numbered: bool = True) -> None:
        if not (numbered and self.numbered) or self.like:
            self.head(1, text)
            return
        self.count["h1"] += 1
        self.count["h2"] = 0
        self.head(1, text, f"{self.count['h1']}{self.dot}")

    def h2(self, text: str) -> None:
        self.count["h2"] += 1
        self.head(2, text, f"{self.count['h1']}.{self.count['h2']}"
                  if self.numbered and not self.like and self.count["h1"] else "")

    def caption(self, kind: str, text: str) -> tuple[str, str]:
        self.count[kind] += 1
        n, form = self.count[kind], self.s["figLbl" if kind == "fig" else "tabLbl"]
        if form == "short":
            return f"{'Fig.' if kind == 'fig' else 'Tab.'} {n}.", text
        return f"{self.t[kind]} {n}{':' if form == 'colon' else '.'}", text

    def table(self, block: Block, text: str) -> None:
        if self.s["tabPos"] != "none":
            block.caption = self.caption("tab", text)
        self.blocks.append(block)

    def engine(self) -> None:
        if self.src.engine is None:
            return
        options = self.r.engine
        if options.get("scheme"):
            self.h1(self.t["scheme"])
            self.blocks.append(Block("figure", image="circuit", caption=self.caption("fig", self.src.circuit_name)))
        for title, blocks in engine_sections(self.src.engine):
            title = ENGINE_CA.get(title, title) if self.r.lang == "ca" else title
            self.h1(title)
            for b in blocks:
                if b.kind == "table":
                    self.table(b, title)
                elif b.kind == "h":
                    self.h2(plain(b.runs))
                else:
                    self.blocks.append(b)

    def part(self, p) -> None:
        file = next((f for f in self.src.files if f.id == p.file), None)
        if p.kind == "p":
            self.blocks += [Block("p", _bold(" ".join(par.split("\n")).strip()))
                            for par in re.split(r"\n\s*\n", p.text) if par.strip()]
        elif p.kind == "h2":
            if self.like:
                label = p.origin
                if re.search(r"\.[a-h]$", label):
                    label = label.rpartition(".")[2] + ")"
                self.head(2, p.text, label)
            else:
                self.h2(p.text)
        elif p.kind == "li":
            items = [_bold(re.sub(r"^[-•]\s*", "", x.strip())) for x in p.text.split("\n") if x.strip()]
            if items:
                self.blocks.append(Block("list", items=items))
        elif p.kind == "tbl":
            head = [[(name + (f" ({unit})" if unit else ""), "")] for name, unit in p.head]
            rows = [[[(str(first), "")]] + [[(str(p.cells.get(f"{r},{c}", "")), "")] for c in range(1, len(p.head))]
                    for r, first in enumerate(p.rows)]
            self.table(Block("table", head=head, rows=rows), p.caption)
        elif p.kind == "fig":
            if file is not None and file.kind == "img":
                self.blocks.append(Block("figure", image=f"file:{file.id}", caption=self.caption(
                    "fig", p.caption or file.caption or file.name)))
            elif p.need or p.file:  # pedida y sin poner, o el archivo se ha borrado
                what = p.need or ("la imagen" if self.r.lang == "es" else "la imatge")
                self.blocks.append(Block("figure", missing=f"{self.t['missing']} {what}"
                                         + (f" ({p.origin})" if p.origin else ""),
                                         caption=self.caption("fig", p.caption)))
        elif p.kind == "code" and file is not None and file.id in self.src.texts:
            self.blocks.append(Block("code", highlight(file.name, self.src.texts[file.id].rstrip("\n"))))

    def section(self, s) -> None:
        if s.kind == "eng":
            self.engine()
        elif s.kind == "cus":
            if self.like and s.origin:
                self.head(1, s.title, s.origin + self.dot)
            else:
                self.h1(s.title)
            for p in s.parts:
                self.part(p)
        elif s.kind == "evid":
            self.h1(self.t["evid"], numbered=False)
            self.blocks.append(Block("list", items=[
                [(f.name + (f" — {f.caption}" if f.caption else ""), "")] for f in self.src.files] or [[("—", "")]]))
        elif s.kind == "ob":
            self.h1(self.t["ob"], numbered=False)
            todo = [t for t in self.src.tasks if t.state != "done"]
            self.blocks.append(Block("list", ordered=True, items=[
                [(t.title + (f" ({t.day:%d/%m/%Y})" if t.day else ""), "")] for t in todo] or [[("—", "")]]))
            if left := [c.text for c in self.src.checks if not c.done]:
                self.blocks.append(Block("p", [(self.t["pend"] + ":", "b"), (" " + "; ".join(left) + ".", "")]))
        elif refs := [x.strip() for x in self.r.bibliography if x.strip()]:
            self.h1(self.t["bib"], numbered=False)
            self.blocks.append(Block("list", ordered=True, items=[
                [(t, "m" if n % 2 else "") for n, t in enumerate(re.split(r"(doi:\S+|https?://\S+)", x)) if t]
                for x in refs]))


def build(report: Report, source: Source) -> tuple[list[Block], list[Entry]]:
    b = _Builder(report, source)
    for s in report.sections:
        if s.on:
            b.section(s)
    return b.blocks, b.toc
