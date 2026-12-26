# SPDX-License-Identifier: MIT
"""«Al documento» en el logigrama, los transistores, el consumo y los circuitos asíncronos."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote, Table

from .item_picture import colors, drawn
from .note_parts import pictures_of, some, tiles
from .plot_picture import png_bytes
from .qml_cmos_item import CmosItem
from .qml_notes_machines import picture, waves
from .qml_notes_recall import MOST

_WIDE = 640


def grid(title: str, board: dict, bad: str = "!") -> tuple[Table, ...]:
    """Una tabla de casillas: entre paréntesis las quietas, con ! las que pueden acabar mal y con * las de carrera sin peligro."""
    def cell(c: dict) -> str:
        sign = {"bad": bad, "race": "*"}.get(c["tone"], "")
        return (f"({c['text']})" if c["stable"] else c["text"]) + (f" {sign}" if sign and sign != c["text"] else "")
    if not board or not board.get("rows"):
        return ()
    last, wide = board.get("last", ""), len(board["heads"])
    return some(title, [board["corner"], *board["heads"], *([last] if last else [])], [[r["name"], *([*map(cell, r["cells"])] + [""] * wide)[:wide], *([r["note"]] if last else [])] for r in board["rows"]])


def _power(b, _data) -> LabNote | None:
    v, a, j = b.view, b.ask, b.job
    if not v["ready"] or a["wrong"]:
        return None
    idles = {i["id"]: i["text"] for i in a["idles"]}
    ready = j["ready"] and not j["wrong"]
    given = (("Tensión (V)", a["volts"]), ("Reloj", a["freq"]), *((("Célula de parar", a["cell"]),) if a["gated"] else ()), *((("λ (µm)", a["lam"]), ("fF por µm", a["per"])) if a["sized"] else ()), *((("Ciclos de la tarea", a["cycles"]), ("Plazo", a["limit"]), ("Umbral (V)", a["vt"])) if ready else ()))
    return LabNote("Consumo de un circuito digital", "Lógica digital, tiempos", data=given, results=tiles(v["kpis"]),
                   tables=(*some("Los bloques", ["Bloque", "Capacidad", "Actividad", "Su reloj", "Fugas", "Trabaja (%)", "Al parar"], [[r["name"], r["size"], r["act"], r["clock"], r["leak"], r["busy"], idles[r["idle"]]] for r in a["rows"]]),
                           *some("En qué se va", ["", "Lógica", "Reloj", "Fugas", "Total"], v["rows"]), *(some("La tarea con plazo", ["", "Reloj", "Tensión", "Energía"], j["rows"]) if ready else ())),
                   listings=(("Las cuentas", "\n".join(v["steps"])),), remarks=(j["least"],) if ready and j["least"] else (), pictures=pictures_of(("Energía de la tarea según la frecuencia, apagando al acabar", b.figure, {})) if ready else ())


def _async(b, _data) -> LabNote | None:
    v, a, w = b.view, b.ask, b.walk
    if not v["ready"] or a["wrong"]:
        return None
    about = "Entre paréntesis, las casillas quietas."
    if a["way"] == "circuit":
        return LabNote("Análisis de un circuito asíncrono", "Lógica digital, circuitos asíncronos", results=tiles(v["facts"]), listings=(("El circuito", a["circuit"]), *((("Ecuaciones de estado", "\n".join(v["next"])),) if v["next"] else ())),
                       tables=(*grid("A dónde va cada casilla", w["grid"]), *some("Cambios que no van directos", v["heads"], v["troubles"])), checks=((not v["clash"], v["forbidden"]),) if v["forbidden"] else (),
                       remarks=tuple(t for t in (about + " Con ! puede acabar mal u oscilar; con * hay una carrera sin peligro.", v["empty"], "" if v["troubles"] else "Todos los cambios van directos: no hay carreras ni oscilaciones.", w["text"]) if t), pictures=waves(b.waves))
    late = v.get("late", {}) if v["built"] else {}
    checks = ((v["works"], "Con cada cambio acaba donde dice la tabla" if v["works"] else "Con algún cambio no acaba donde dice la tabla"), *((({"good": True, "bad": False}.get(late["tone"]), late["text"].removeprefix("✓ ")),) if late.get("text") else ())) if v["built"] else ()
    return LabNote("Diseño de un circuito asíncrono", "Lógica digital, circuitos asíncronos", data=(("Entradas", a["inputs"]), ("Salidas", a["outputs"]), *((("Códigos", " ".join(v["codes"].split("    ")).replace(" = ", "=").replace(" ", ", ")),) if v["built"] else ())), results=tiles(v["facts"]),
                   tables=(*some("La tabla de partida", a["heads"], a["rows"]), *grid("Qué filas se pueden juntar", v["stairs"], "✕"), *grid("La tabla con la que se sigue", v["small"]), *(grid("Con sus códigos", v["coded"]) if v["built"] else ())),
                   listings=(("Ecuaciones", "\n".join(v["equations"])),) if v["built"] else (), checks=checks,
                   remarks=tuple(t for t in (about, v["gone"], v["most"], v["groups"], *v["merged"], "" if v["sure"] else "Hay demasiadas combinaciones: puede haber una forma con menos filas.", v["refused"], *(f"Riesgo esencial. {h}" for h in v["hazards"])) if t))


def _transistors(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["error"] or a["now"] == "hand":          # en «Completar una red» está la solución: no se lleva
        return None
    t, now = colors(), a["now"]
    pair = tuple((name, ", ".join(f"{x['id']} = {x['value']}" for x in row)) for name, row in zip(("Entradas, antes", "Entradas, después"), v.get("pair", ()), strict=False))
    shown = (("Entradas en el dibujo", ", ".join(f"{x['id']} = {x['value']}" for x in v["inputs"])),) if now == "see" else ()
    table = v["table"]
    own = {"see": some("Tabla", table["heads"], table["rows"]) if table else (), "delay": some("Cada nodo", ["Nodo", "Cambia", "Resistencia", "Capacidad", "Empieza en", "Acaba en"], v.get("steps")), "power": some("En qué nodos se gasta", ["Nodo", "Subidas", "Capacidad", "Potencia"], v.get("spent")),
           "size": some("Medidas (µm)", ["Etapa", "W_N", "W_P", "NMOS en serie", "PMOS en serie", "W_P para igualar", "Como un inversor"], v.get("sizes")), "waves": ()}[now]
    tech = tuple((x["label"], f"{x['value']} {x['unit']}".strip()) for x in a["data"]) if now in ("delay", "power", "size") else ()
    drawing = () if now == "waves" else picture("El circuito", drawn(CmosItem, b.plot | {"picked": {}}, _WIDE, colors=t | {"off": t["grid"], "hot": t["output"], "bad": t["badInk"]}))
    return LabNote("Circuito con transistores", "Lógica digital, transistores", data=(*shown, *pair, *((("Idas y vueltas por segundo", f"{a['f']} Hz"),) if now == "power" else ()), *tech), results=(*tiles(v["facts"]), *tiles(v.get("tiles", ())), *((("Suma de W·L", v["area"]),) if now == "size" else ())),
                   listings=(("Escrito", a["text"]),), tables=own, remarks=tuple(x for x in (*v["notes"], *v["states"], *v.get("warn", ()), *v.get("caps", ()), *(w["text"] for w in v.get("worst", ())), v.get("burnt", "")) if x), pictures=(*drawing, *(waves(b.waves) if now == "waves" else ())))


def _drawing(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if a["empty"] or not v["ready"]:
        return None
    t, s = v["table"], v["states"]
    truth, rows = t.get("rows", []), s.get("rows", [])
    heads = [s["flips"], *([" ".join(s["inputs"])] if s["inputs"] else []), "Siguiente", *([" ".join(s["outs"])] if s["outs"] else [])] if rows else []
    kept = [[r[0], *([r[1]] if s["inputs"] else []), r[2], *([r[3]] if s["outs"] else [])] for r in rows]
    cut = [f"En la {name} van {MOST} de {len(x)} filas." for name, x in (("tabla de verdad", truth), ("tabla de estados", rows)) if len(x) > MOST]
    return LabNote("Logigrama", "Lógica digital, logigrama", results=tiles(v["facts"]), tables=(*some("Tabla de verdad", [*t.get("inputs", []), *t.get("outs", [])], truth[:MOST]), *some("Tabla de estados", heads, kept[:MOST])),
                   checks=tuple((False if f["grave"] == "error" else None, f["text"]) for f in v["findings"]), remarks=tuple(x for x in (v["problem"], v["refused"], *(f"{r['name']}: {r['text']}" for r in v["risks"]), *cut) if x), pictures=picture("El circuito", png_bytes(b.picture(1600))))


SOURCES = {"logicpower": _power, "logicasync": _async, "cmos": _transistors, "logicdraw": _drawing}

__all__ = ["SOURCES", "grid"]
