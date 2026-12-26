# SPDX-License-Identifier: MIT
"""«Al documento» en las demás partes de «Estados»: registros, memorias, control y datos, varias máquinas, procesador, interrupciones y la tabla de páginas."""

from __future__ import annotations

from html import escape

from academic_core.application.lab_note import LabNote, Step

from . import theme
from .digital_imagen import svg_a_png
from .note_parts import some, tiles
from .qml_notes_machines import charts, picture, waves

_WIDE = 640
#: con más filas la tabla llena varias hojas y ya no se lee; se dice cuántas quedan fuera
MOST = 64


def _cut(rows: list, what: str) -> tuple[str, ...]:
    return (f"En la tabla van {MOST} de {len(rows)} {what}, desde el principio.",) if len(rows) > MOST else ()


def _bases(a: dict) -> str:
    return next((b["text"].lower() for b in a["bases"] if b["id"] == a["base"]), "")


def _registers(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    kinds = {k["id"]: k["text"] for k in a["kinds"]}
    steps = [[str(i), *([s["comb"]] if a["controls"] else []), s["op"], s["right"] if s["asksRight"] else "", s["left"] if s["asksLeft"] else "", s["word"] if s["asksWord"] else "", after] for i, (s, after) in enumerate(zip(a["steps"], v["after"], strict=False), 1)]
    return LabNote(f"Registro de {a['bits']} bits", "Lógica digital, registros", data=(("Biestables", a["flip"]), ("Empieza en", a["start"]), *((("R, al desplazar a la derecha", a["right"]),) if a["right"] else ()), *((("L, al desplazar a la izquierda", a["left"]),) if a["left"] else ())),
                   results=((("Queda al final", v["after"][-1]),) if v["after"] else ()) + (("Coste", v["cost"]),),
                   tables=(*some("Qué hace" + (f" según {a['heads']}" if a["controls"] else ""), [a["heads"] if a["controls"] else "", "Hace"], [[o["comb"], kinds.get(o["op"], o["op"])] for o in a["ops"]]),
                           *some("Ciclo a ciclo", ["Ciclo", *([a["heads"]] if a["controls"] else []), "Hace", "Entra R", "Entra L", "Dato", "Queda"], steps), *some("Con otros biestables", ["Biestables", "Productos", "Literales"], v["rivals"])),
                   listings=(("Ecuaciones", "\n".join(v["equations"])),), steps=tuple(Step(x["title"], (x["path"], x["others"])) for x in v["loops"]), pictures=waves(b.waves))


def _ram(a: dict, v: dict, b) -> LabNote:
    m = a["ram"]
    kind = next(k["text"] for k in m["kinds"] if k["id"] == m["kind"])
    rows = [[str(i), "escribe" if s["write"] else "lee", s["where"], s["data"] if s["write"] else "", out] for i, (s, out) in enumerate(zip(m["steps"], v["outs"], strict=False), 1)]
    return LabNote("Leer y escribir en una RAM", "Lógica digital, memorias", v["facts"], data=(("Líneas de dirección", str(m["lines"])), ("Bits por palabra", str(m["width"])), ("Cómo se lee", kind)),
                   results=((f"Lo que sale en el acceso {len(rows)}", rows[-1][-1]),) if rows else (), tables=some("Los accesos, en hexadecimal", ["Ciclo", "Hace", "Dirección", "Dato", "Sale"], rows), pictures=waves(b.waves), remarks=("«?» es lo que no se ha escrito nunca.",))


def _queue(a: dict, v: dict, b) -> LabNote:
    q, d, burst = a["queue"], v.get("depth"), a["burst"]
    rows = [[str(i), "sí" if s["push"] else "", s["data"] if s["push"] else "", "sí" if s["pop"] else "", out, flag] for i, (s, out, flag) in enumerate(zip(q["steps"], v["outs"], v["flags"], strict=False), 1)]
    sized = bool(d) and not a["burstWrong"]
    return LabNote("Cola FIFO", "Lógica digital, memorias", data=(("Sitios", str(q["depth"])), ("Bits por dato", str(q["width"])), *((("Datos seguidos", burst["burst"]), ("Entran a (MHz)", burst["put"]), ("Salen a (MHz)", burst["take"])) if sized else ())),
                   results=(("Datos perdidos", str(v["lost"])), *((("Cola que hace falta para la ráfaga", f"{d['words']} sitios" + (f" ({d['round']} si ha de ser potencia de 2)" if d["round"] != d["words"] else "")),) if sized else ())),
                   tables=some("Ciclo a ciclo, en hexadecimal", ["Ciclo", "Mete", "Dato", "Saca", "Sale", "Aviso"], rows), steps=(Step("Cuánta cola hace falta", (), ("\n".join(d["steps"]),)),) if sized else (), pictures=waves(b.waves))


def _bus(a: dict, v: dict, _b) -> LabNote:
    return LabNote("Mapa de memoria", "Lógica digital, memorias", data=(("Líneas del bus", str(a["bus"]["lines"])),), results=tuple((name, f"{where}, con {select}" if select else where) for name, where, select in v["rows"]),
                   tables=some("El mapa, en hexadecimal", ["Desde", "Hasta", "Quién", "Tamaño", ""], [[z["first"], z["last"], z["name"], z["size"], "se pisan" if z["kind"] == "clash" else ""] for z in v["map"]]),
                   checks=tuple((False, n["text"]) for n in v["notes"] if n["bad"]), remarks=(*(n["text"] for n in v["notes"] if not n["bad"]), *([f"Y {v['more']} trozos más."] if v["more"] else []), *([v["who"]] if v["who"] and not a["bus"]["whereWrong"] else [])))


def _memory(b, _data) -> LabNote | None:
    a = b.ask
    make = {"ram": _ram, "queue": _queue, "bus": _bus}.get(a["part"])
    if make is None or a["wrong"]:
        return None
    v = getattr(b, a["part"])
    return make(a, v, b) if v and (v["rows"] if a["part"] == "bus" else v["outs"]) else None


def _asmd(b, _data) -> LabNote | None:
    v, a, m = b.view, b.ask, b.micro
    if not v["ready"] or a["wrong"]:
        return None
    rows = v["rows"]
    return LabNote("Un algoritmo con registros", "Lógica digital, control y datos", data=tuple((f"{i['name']} ({i['bits']} {'bit' if i['bits'] == 1 else 'bits'})", i["value"]) for i in a["inputs"]), results=(("Al final", v["end"].removeprefix("Al final, ")),),
                   listings=(("El algoritmo", a["text"]), ("El control: qué mira y qué órdenes da", "\n".join(v["legend"]))),
                   tables=(*some(f"Ciclo a ciclo, en {_bases(a)}", v["heads"], rows[:MOST]), *some("El circuito: qué carga cada registro", ["Registro", "Bits", "Lo que carga"], [[p["name"], p["bits"], p["text"]] for p in v["parts"]]),
                           *(some("El mismo control, en una memoria", m["heads"], m["rows"]) if m["ready"] else ())),
                   remarks=tuple(t for t in (*v["units"], v["status"], v["apart"], *((m["size"], m["less"], m["said"]) if m["ready"] else ()), a["unproven"], *_cut(rows, "ciclos")) if t), pictures=(*waves(b.waves), *charts(b.control())))


def _group(b, _data) -> LabNote | None:
    v, a, r = b.view, b.ask, b.report
    if not v["ready"] or a["wrong"]:
        return None
    rows = v["rows"]
    return LabNote("Varias máquinas a la vez", "Lógica digital, máquinas concurrentes", data=tuple((i["name"], i["value"]) for i in a["inputs"]), results=(("Al final", v["end"]),) if v["end"] else (("Ciclos", str(len(rows))),), listings=(("Las máquinas", a["text"]),),
                   tables=some("Ciclo a ciclo", v["heads"], rows[:MOST]), checks=tuple((f["good"], f["text"]) for f in r["facts"]) if r["ready"] else (),
                   remarks=tuple(t for t in ((r["count"], r["apart"]) if r["ready"] else (r["wrong"],)) if t) + _cut(rows, "ciclos"), pictures=waves(b.waves))


def _cpu(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    rows = b.past(MOST)
    return LabNote("Un programa en el procesador", "Lógica digital, procesador", results=(("Al final", v["end"]), ("Instrucciones ejecutadas", str(v["total"]))), listings=(("El programa", a["text"]),),
                   tables=(*some("En la memoria de programa", ["Dir.", "Etiqueta", "Instrucción", "Palabra"], v["program"]), *some("Paso a paso" + (", en hexadecimal" if a["base"] != "dec" else ""), ["Paso", "Instrucción", "R0", "R1", "R2", "R3", "Z", "C"], rows)),
                   remarks=(f"En la tabla van {len(rows)} de {v['total']} pasos, desde el principio.",) if v["total"] > len(rows) else ())


def lanes(v: dict) -> bytes:
    """Quién tiene el procesador en cada momento, como en la pantalla."""
    t, names, row = theme.LIGHT, 130, 34
    room, tall = _WIDE - names - 16, len(v["lanes"]) * row

    def text(x: float, y: float, words: str, size: int = 12, tone: str = t.ink, where: str = "start") -> str:
        return f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter" font-size="{size}" fill="{tone}" text-anchor="{where}">{escape(words)}</text>'
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{_WIDE}" height="{tall + 28}" viewBox="0 0 {_WIDE} {tall + 28}"><rect width="{_WIDE}" height="{tall + 28}" fill="{t.card}"/>']
    for m in v["marks"]:
        x = names + m["at"] * room
        out += [f'<path d="M{x:.1f} 0V{tall + 6}" stroke="{t.border_control}" stroke-width="0.5"/>', text(x, tall + 21, m["text"], 11, t.secondary, "middle")]
    for i, lane in enumerate(v["lanes"]):
        y = i * row
        out.append(text(0, y + 22, lane["name"] if len(lane["name"]) <= 19 else lane["name"][:18] + "…", tone=t.ink if lane["on"] else t.secondary))
        out += [f'<rect x="{names + p * room:.2f}" y="{y + 16}" width="{max(1, (q - p) * room):.2f}" height="3" fill="{t.warning_ink}" opacity="0.55"/>' for p, q in lane["waits"]]
        out += [f'<rect x="{names + p * room:.2f}" y="{y + 9}" width="{max(1.5, (q - p) * room):.2f}" height="18" rx="4" fill="{t.border_control if lane["prio"] < 0 else t.series[i % len(t.series)]}"/>' for p, q in lane["runs"]]
        for x in (names + p * room for p in lane["asks"]):
            out.append(f'<path d="M{x - 4:.1f} {y + 1}h8l-4 7z" fill="{t.ink}"/>')
        for x in (names + p * room for p in lane["lost"]):
            out.append(f'<path d="M{x - 4:.1f} {y + 1}l8 8m0 -8l-8 8" stroke="{t.error_ink}" stroke-width="2"/>')
    return svg_a_png("".join(out) + "</svg>", 2.5)


def _interrupts(b, _data) -> LabNote | None:
    v, a, w = b.view, b.ask, b.worst
    if not v["ready"] or a["wrong"]:
        return None
    fine = w["ready"] and not w["wrong"]
    given = (("Una que manda más corta a la que se atiende", "sí" if a["nested"] else "no"), ("Guardar el estado", a["enter"]), ("Recuperarlo", a["leave"]), ("Se mira hasta", a["until"]))
    return LabNote("Interrupciones", "Lógica digital, interrupciones", data=given, results=tiles(v["facts"]),
                   tables=(*some("Quién avisa", ["", "Prioridad", "Dura", "Llega", "Plazo", "Permitida"], [[r["name"], r["prio"], r["lasts"], r["comes"], r["limit"], "sí" if r["on"] else "no"] for r in a["rows"]]),
                           *some("Lo que ha pasado", ["", "Avisos", "Espera más larga", "Hasta acabar", "Pierde"], v["rows"]), *(some("Lo peor que puede pasar", ["", "Tarda", "Plazo", "Llega", w["other"]], w["rows"]) if fine else ())),
                   steps=(Step(f"Lo peor para {w['name']}", mono=("\n".join(w["steps"]),)),) if fine and w["steps"] else (), remarks=tuple(t for t in (w["load"] if fine else "", v["few"], "▼ avisa. La línea fina, desde que avisa hasta que acaba. × se pierde, porque su aviso anterior aún esperaba.") if t),
                   pictures=picture("Quién tiene el procesador", lanes(v)))


def _walk(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    given = (("Formato", next(f["text"] for f in a["formats"] if f["id"] == a["fmt"])), ("Orden de los bytes", next(o["text"] for o in a["orders"] if o["id"] == a["order"])), ("La tabla empieza en", a["root"]), ("Quién lo pide", "el sistema" if a["system"] else "un programa"))
    return LabNote("Recorrer la tabla de páginas", "Lógica digital, memoria virtual", data=given, results=tiles(v["facts"]), listings=(("La memoria", a["memory"]),),
                   tables=some("Todos los accesos (L: leer; E: escribir)", ["Acceso", "Dirección real", "Resultado"], v["rows"]), steps=(Step(f"{v['title']}: {v['result']}", (v["extra"],), ("\n".join(v["steps"]),)),))


SOURCES = {"logicregisters": _registers, "logicmemory": _memory, "logicasmd": _asmd, "logicgroup": _group, "logiccpu": _cpu, "logicirq": _interrupts, "logicwalk": _walk}

__all__ = ["MOST", "SOURCES", "lanes"]
