# SPDX-License-Identifier: MIT
"""«Al documento» en «Tabla de verdad → circuito»: la tabla, el mapa, los grupos, la función mínima y el circuito."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote, Picture, Step, Table

from . import theme
from .note_parts import table, tiles
from .qml_gates import picture

#: con más entradas, la tabla entera no cabe en una hoja y basta con los minitérminos
_ROWS = 5


def _maps(chart: dict) -> tuple[Table, ...]:
    if not chart.get("maps"):
        return ()
    corner = f"{chart['rowVars']} \\ {chart['colVars']}"
    return tuple(table("Mapa de Karnaugh" + (f", {m['title']}" if m["title"] else ""), [corner, *chart["cols"]], [[head, *(chart["values"][cell] for cell in row)] for head, row in zip(chart["rows"], m["cells"], strict=True)])
                 for m in chart["maps"])


def _truth(b, _data) -> LabNote | None:
    v, t = b.view, b.table
    if not v["ready"] or v["error"] or t["error"]:
        return None
    circuit = b.circuit
    colors = {"ink": theme.LIGHT.ink, "wire": theme.LIGHT.secondary, "high": theme.LIGHT.ink, "low": theme.LIGHT.tertiary, "card": theme.LIGHT.card}
    drawn = (Picture(f"Circuito de {v['name']}", picture(circuit, colors, v["iec"])),) if circuit["items"] else ()
    rows = [[r["m"], *r["bits"], *r["values"]] for r in t["rows"]] if t["size"] <= _ROWS else []
    form = next(f for f in v["short"] if f["id"] == v["form"])
    return LabNote(f"Función {v['name']}({', '.join(t['names'])})", "Lógica digital", f"Es {v['known']}." if v["known"] else "",
                   data=(("Función", t["text"]) if t["text"] else ("Función", "la tabla"), ("Minitérminos", v["sigma"]), ("Maxitérminos", v["pi"])),
                   results=(*((f["name"], f"{f['text']} ({f['count']})") for f in v["short"]), *(("Circuito · " + k, text) for k, text in tiles(circuit["facts"]))),
                   tables=(*((table("Tabla de verdad", ["Fila", *t["names"], *t["outs"]], rows),) if rows else ()), *_maps(v["chart"]),
                           *((table(f"Los grupos de {form['text']}", ["Término", "Casillas", "Por qué", "Esencial"], [[g["term"], g["cells"], g["why"], "sí" if g["essential"] else "no"] for g in v["groups"]]),) if v["groups"] else ())),
                   steps=(Step("Quine-McCluskey", mono=(v["steps"],)),) if v["steps"] else (), pictures=drawn, checks=((v["sure"] or None, v["seal"].lstrip("✔ ")),) if v["seal"] else (),
                   remarks=(*([v["idle"]] if v["idle"] else []), *([circuit["error"]] if circuit["error"] else []), *(f"Al cambiar {g['name']} con {g['others']} puede salir un pulso falso." for g in v["glitches"])))


SOURCES = {"logictable": _truth}

__all__ = ["SOURCES"]
