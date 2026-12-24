# SPDX-License-Identifier: MIT
"""«Al documento» en «Averías», los cables que se tocan, lo que tarda el circuito del logigrama y lo leído en una foto."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote, Picture

from .note_parts import some, tiles
from .qml_notes_recall import MOST


def _cut(rows: list) -> tuple[str, ...]:
    return (f"En la tabla van {MOST} de {len(rows)} filas.",) if len(rows) > MOST else ()


def _faults(b, _data) -> LabNote | None:
    v, a, h = b.view, b.ask, b.hunt
    if not v["ready"] or a["wrong"]:
        return None
    read = [[r["bits"], r["good"], r["read"], "distinto" if r["off"] else "igual"] for r in h["rows"] if r["read"]]
    # con una avería escondida se lleva lo medido y lo que aún encaja, que ya se ve; cuál era, solo si se ha pedido
    return LabNote("Averías de un circuito", "Lógica digital, averías", results=tiles(v["facts"]), listings=(("El circuito", a["text"]), ("Puerta a puerta", "\n".join(v["lines"]))),
                   tables=(*some("Pruebas que bastan", v["heads"], v["tests"]), *some("Una a una", ["Avería", "Otras iguales", "Se nota con"], v["groups"][:MOST]), *some("Lo medido", [h["order"], "Sin avería", "Medido", ""], read)),
                   remarks=tuple(t for t in (v["least"], v["hidden"], *((h["said"], *h["left"], h["answer"]) if read else ()), *_cut(v["groups"])) if t))


def _bridges(b, _data) -> LabNote | None:
    v, f = b.view, b.fits
    if not v["ready"]:
        return None
    given = (("Si no coinciden", next(m["text"] for m in v["models"] if m["id"] == v["model"])), ("Parejas", next(x["text"] for x in v["lists"] if x["id"] == v["list"])), *((("Cable", v["only"]),) if v["only"] else ()))
    return LabNote("Dos cables que se tocan", "Lógica digital, averías", data=given, results=tiles(v["facts"]), listings=(("El circuito", b.faults.text),),
                   tables=some("Las parejas", ["Se tocan", "Por qué" if v["list"] == "hidden" else "Se nota con"], v["rows"][:MOST]),
                   remarks=tuple(t for t in (v["said"], v["supply"], v["why"], f.get("text", "") if f["on"] else "", *_cut(v["rows"]), f"Hay {v['more']} parejas más." if v["more"] else "") if t))


def _delay(b, _data) -> LabNote | None:
    v = b.view
    if not v["on"] or v["wrong"] or not v["rows"]:
        return None
    given = tuple((f"{k['name']} (ns)", (k["most"] or "1") + (f", mínimo {k['least']}" if k["least"] else "")) for k in v["kinds"])
    return LabNote("Cuánto tarda un circuito", "Lógica digital, logigrama", data=given, tables=some("Cada salida, en ns", ["Salida", "Camino largo", "De verdad", "Camino corto"], v["rows"]),
                   listings=(("Las cuentas", "\n".join(v["steps"])),) if v["steps"] else (), remarks=tuple(v["notes"]))


def _photo(b, _data) -> LabNote | None:
    v = b.view
    if not v["read"] or v["reading"] or v["wrong"] or not (v["text"] or v["grid"] or v["rows"]):
        return None
    kind = next(k["text"] for k in b.kinds if k["id"] == v["kind"])
    shown = (Picture("La imagen", b.picture),) if b.picture else ()
    return LabNote("Leído de una foto", "Lógica digital, desde una foto", data=(("Qué hay", kind),), results=tiles(v["facts"]), listings=tuple((t, x) for t, x in (("Lo leído, ya corregido", v["text"]), ("Funciones", "\n".join(f"{o['id']} = {o['text']}" for o in v["outs"])), ("Estados", v["states"])) if x),
                   tables=(*(some("Lo leído, ya corregido", v["grid"][0], v["grid"][1:]) if v["grid"] else ()), *some("Lo que sale de ahí", v["heads"], v["rows"][:MOST])), checks=((v["good"], v["verdict"]),) if v["verdict"] else (),
                   remarks=(*(n["text"] for n in v["notes"]), *_cut(v["rows"])), pictures=shown)


SOURCES = {"logicfaults": _faults, "logicbridges": _bridges, "logicdelay": _delay, "logicphoto": _photo}

__all__ = ["SOURCES"]
