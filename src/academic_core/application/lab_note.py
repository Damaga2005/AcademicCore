# SPDX-License-Identifier: MIT
"""Lo que ha salido en un laboratorio, como bloques de un documento: datos, resultados, desarrollo, comprobaciones y gráficas.

Aquí no se calcula nada: cada pantalla entrega los textos que ya enseña."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from academic_core.documents import ast as A


@dataclass(frozen=True)
class Step:
    title: str
    said: tuple[str, ...] = ()              # frases
    mono: tuple[str, ...] = ()              # renglones de una cuenta escrita en texto
    tex: tuple[str, ...] = ()


@dataclass(frozen=True)
class Table:
    title: str
    heads: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Picture:
    title: str
    png: bytes


@dataclass(frozen=True)
class LabNote:
    title: str
    lab: str                                # de dónde sale
    about: str = ""
    statement: str = ""                     # LaTeX
    data: tuple[tuple[str, str], ...] = ()
    results: tuple[tuple[str, str], ...] = ()
    formulas: tuple[tuple[str, str], ...] = ()      # (nombre, LaTeX) de los resultados que son fórmulas
    formula: str = ""                       # la que se usa, en texto
    tables: tuple[Table, ...] = ()
    steps: tuple[Step, ...] = ()
    checks: tuple[tuple[bool | None, str], ...] = ()      # sí, no, o sin comprobar
    remarks: tuple[str, ...] = ()
    pictures: tuple[Picture, ...] = ()
    listings: tuple[tuple[str, str], ...] = ()      # (título, texto a máquina): una netlist


def _p(*parts) -> A.Node:
    return A.paragraph([A.text(p) if isinstance(p, str) else p for p in parts])


def _tex(source: str) -> A.Node:
    return _p(A.equation(source, display=True))      # las fórmulas y las imágenes van dentro de un párrafo


def _head(text: str) -> A.Node:
    return A.heading(3, [A.text(text)])


def _table(heads, rows) -> A.Node:
    def cells(row, header=False):
        return A.table_row([A.table_cell([A.text(str(c))] if str(c) else [], header=header) for c in row])
    return A.table(cells(heads, True), [cells(r) for r in rows])


def _clean(rows) -> list[tuple[str, str]]:
    return [(" ".join(str(k).split()), " ".join(str(v).split())) for k, v in rows if str(v).strip()]


def blocks(note: LabNote, keep: Callable[[bytes], str]) -> list[A.Node]:
    """``keep`` guarda una imagen y devuelve su referencia."""
    out = [A.heading(2, [A.text(note.title)])]
    if note.about:
        out.append(_p(note.about))
    if note.statement:
        out.append(_tex(note.statement))
    if data := _clean(note.data):
        out += [_head("Datos"), _table(("Dato", "Valor"), data)]
    results = _clean(note.results)
    if results or note.formulas or any(t.rows for t in note.tables):
        out.append(_head("Resultados"))
        if results:
            out.append(_table(("Magnitud", "Valor"), results))
        for name, tex in note.formulas:
            out += [*([_p(name + ":")] if name else []), _tex(tex)]
    for t in note.tables:
        if t.rows:
            out += [*([_p(A.strong([A.text(t.title)]))] if t.title else []), _table(t.heads, t.rows)]
    for picture in note.pictures:
        out += [_p(A.image(keep(picture.png), alt=picture.title, width=560)), _p(A.emphasis([A.text(picture.title)]))]
    for title, text in note.listings:
        if text.strip():
            out += [_p(A.strong([A.text(title)])), A.code_block(text.strip("\n"))]
    if note.formula or note.steps:
        out.append(_head("Desarrollo"))
        if note.formula:
            out.append(A.code_block(note.formula))
        for i, s in enumerate(note.steps, 1):
            out.append(_p(A.strong([A.text(f"{i}. {s.title}")])))
            out += [_p(x) for x in s.said if x.strip()]
            if mono := "\n".join(x for x in s.mono if x.strip()):
                out.append(A.code_block(mono))
            out += [_tex(x) for x in s.tex if x.strip()]
    remarks = [*(f"{'≈' if ok is None else '✓' if ok else '✗'} {said}" for ok, said in note.checks), *(r for r in note.remarks if r.strip())]
    if remarks:
        out += [_head("Comprobaciones y avisos"), A.bullet_list([A.list_item([_p(r)]) for r in remarks])]
    out.append(_p(A.emphasis([A.text(f"Calculado con AcademicCore, {note.lab}.")])))
    return out


__all__ = ["LabNote", "Picture", "Step", "Table", "blocks"]
