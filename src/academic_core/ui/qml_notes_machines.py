# SPDX-License-Identifier: MIT
"""«Al documento» en «Máquinas de estados» y en «Tiempos» con un solo reloj."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote, Picture, Step

from . import asm_sheet
from .item_picture import drawn
from .note_parts import some, tiles
from .qml_path_items import EdgeItem, PathItem
from .qml_state_item import StateItem
from .qml_wave_item import WaveItem

_WIDE = 640


def picture(title: str, data: bytes) -> tuple[Picture, ...]:
    return (Picture(title, data),) if data else ()


def waves(plot: dict | None, marks: bool = False) -> tuple[Picture, ...]:
    """El cronograma, sin la marca del ciclo que se está mirando (en papel no señala nada); con ``marks``, con las que se han puesto."""
    return picture("Cronograma", drawn(WaveItem, plot | {"marks": plot.get("marks", []) if marks else []} if plot else plot, _WIDE))


def charts(plots: list[dict]) -> tuple[Picture, ...]:
    """La carta ASM, en las hojas que haga falta."""
    made = asm_sheet.pictures(plots, _WIDE) if plots else ()
    return tuple(Picture("Carta ASM" + (f", hoja {k} de {len(made)}" if len(made) > 1 else ""), data) for k, data in enumerate(made, 1))


def _states(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or not b._fits:
        return None
    plot = b.plot
    names = [n["name"] for n in plot.get("nodes", [])]
    given = [("Tipo", a["kind"].capitalize()), ("Entradas", a["inputs"]), ("Salidas", a["outputs"]), ("Empieza en", a["start"])]
    if a["way"] == "detector":
        given.insert(0, ("Secuencia que busca", a["det"]["pattern"]))
    built = v["synth"]
    choice = f"{next((c['text'] for c in a['codes'] if c['id'] == a['opt']['code']), '')}, {a['opt']['flip']}"
    run, now, chart = b.waves, b.now, b.charts
    # la misma máquina con otros códigos es una comparación aparte: aquí va solo la elegida
    return LabNote(f"Máquina de estados de {len(names)} {'estado' if len(names) == 1 else 'estados'}", "Lógica digital, máquinas de estados", data=tuple(given),
                   results=(*tiles(v["facts"]), *((("Código y biestable", choice),) if built else ()), *((("Códigos", ", ".join(v["codes"])),) if built and v["codes"] else ())),
                   tables=(*some("Tabla de estados", a["heads"], a["rows"]), *(some("Qué necesita cada biestable (X es «da igual»)", v["heads"], v["rows"]) if built and len(v["rows"]) <= 64 else ())),
                   listings=(*((("Ecuaciones", "\n".join(e["text"] for e in v["equations"])),) if built else ()), ("Sin los estados que sobran", v["small"]), *((("La carta ASM, escrita", b.written()),) if chart else ())),
                   steps=tuple(Step(f"Quitar estados, {s['name']}", tuple(s["why"]), (s["groups"],)) for s in v["splits"]),
                   checks=((v["checked"], "Con estas ecuaciones hace lo mismo que la tabla" if v["checked"] else "Estas ecuaciones no hacen lo mismo que la tabla"),) if built else (),
                   remarks=tuple(t for t in (v["lonely"], *v["same"], v["refused"], f"Si arranca en un código sin estado: {v['lost']}" if built and v["lost"] else "") if t),
                   pictures=(*(charts(chart) or picture("Diagrama de estados", drawn(StateItem, plot, 560, min(520, max(260, 200 + 34 * len(names))), now=now))), *waves(run)))


def _timing(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    hold = a["what"] == "hold"
    net = b.picture
    return LabNote("Tiempos de un circuito con registros", "Lógica digital, tiempos", data=tuple((k, t) for k, t in (("Entradas", a["inputs"]), ("Periodo", f"{a['period']} {a['unit']}" if a["period"] else "el mínimo"), ("Desfase entre relojes", f"{a['skew']} {a['unit']}" if a["skew"] else "")) if t),
                   results=tiles(v["facts"]),
                   tables=(*some(f"Registros ({a['unit']})", ["Nombre", "Le llega", "t_cq mín.", "t_cq máx.", "Setup", "Hold", "Desfase"], a["regs"]), *some(f"Lógica ({a['unit']})", ["Nombre", "Le llega", "Mín.", "Máx."], a["logic"]), *some("Salidas", ["Nombre", "Sale de"], a["outs"]),
                           *some("Caminos, " + ("hold" if hold else "setup"), v["heads"], v["rows"]), *some("Qué acelerar", ["Bloque", "Le sobra", "Periodo si no tardara"], v["blocks"]), *some("Lo que se pide a las entradas", ["Entrada", "Quieta desde antes", "Quieta hasta después"], v["ins"]),
                           *some("Cuándo cambian las salidas", ["Salida", "Como pronto", "Como tarde"], v["outs"]), *some("De entrada a salida, sin registros", ["De → a", "Mínimo", "Máximo"], v["through"])),
                   formula=v["steps"], checks=tuple((False, t) for t in (v["late"], v["broken"]) if t), remarks=tuple(t for t in (v["fixed"], b.edges.get("text", "")) if t),
                   pictures=(*picture("De registro a registro, con el camino elegido resaltado", drawn(PathItem, net, max(480, 110 * net.get("columns", 0)))), *picture("El camino elegido, en el tiempo", drawn(EdgeItem, b.edges, _WIDE))))


SOURCES = {"logicstates": _states, "logictimes": _timing}

__all__ = ["SOURCES", "charts", "picture", "waves"]
