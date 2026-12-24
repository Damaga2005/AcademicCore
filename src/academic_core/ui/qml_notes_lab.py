# SPDX-License-Identifier: MIT
"""«Al documento» en el Laboratorio virtual: el montaje, lo medido y la pantalla del osciloscopio."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote, Picture

from . import theme
from .digital_imagen import svg_a_png
from .note_parts import some, tiles
from .qml_notes_circuits import drawing

_W, _H = 600, 384


def screen(shot: dict) -> bytes:
    """Las diez por ocho divisiones, sobre blanco: impresa, la pantalla oscura gasta tinta y se lee peor."""
    if not shot["traces"]:
        return b""
    t, w, h = theme.LIGHT, _W / 10, _H / 8
    # lo que se sale por arriba o por abajo lo corta el borde de la imagen: el SVG de Qt no sabe recortar
    tone = {"1": t.series[0], "2": t.series[1], "m": t.series[2]}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{_W + 2}" height="{_H + 2}" viewBox="-1 -1 {_W + 2} {_H + 2}"><rect x="-1" y="-1" width="{_W + 2}" height="{_H + 2}" fill="{t.card}"/>']
    out += [f'<path d="M{i * w} 0V{_H}" stroke="{t.ink if i == 5 else t.border_control}" stroke-width="{0.8 if i == 5 else 0.5}"/>' for i in range(11)]
    out += [f'<path d="M0 {j * h}H{_W}" stroke="{t.ink if j == 4 else t.border_control}" stroke-width="{0.8 if j == 4 else 0.5}"/>' for j in range(9)]
    for trace in shot["traces"]:
        p = trace["points"]
        line = " ".join(f"{p[k] * w:.2f},{_H / 2 - p[k + 1] * h:.2f}" for k in range(0, len(p) - 1, 2))
        out.append(f'<polyline points="{line}" fill="none" stroke="{tone[trace["id"]]}" stroke-width="1.8" stroke-linejoin="round"/>')
    return svg_a_png("".join(out) + "</svg>", 2.5)


def _lab(b, _data) -> LabNote | None:
    v, n, m, s = b.view, b.notebook, b.meter, b.scope
    rows = list(reversed(n["rows"]))
    if v["error"] or not (rows or m["ready"] and not m["error"]):
        return None
    game = v["game"]
    pieces = "exactas, sin tolerancia" if v["exact"] else ", ".join(f"{k} ±{v['tolerance'][k]} %" for k in ("R", "C", "L") if k in v["kinds"]) or "exactas"
    mine, noted = any(r["mine"] for r in rows), any(r["note"] for r in rows)
    heads = ["Nº", "Medida", "Lectura", "Precisión", "En el papel", "Diferencia", *(["En mi laboratorio", "Diferencia"] if mine else []), *(["Nota"] if noted else [])]
    shown = [[r["n"], r["title"], r["shown"], r["bound"], r["expected"], r["off"], *([r["mine"], r["mineOff"]] if mine else []), *([r["note"]] if noted else [])] for r in rows]
    seen = screen(s)
    cells = s["measures"] if seen else []
    labels = [c["label"] for c in cells[0]["cells"]] if cells else []
    said = "; ".join(f"{t['name']}, {t['scale']}" for t in s["traces"]) + (f"; {s['time']}" if s["time"] else "")
    why = n["why"]
    return LabNote(f"{v['name']}: medidas", "Laboratorio virtual", "Medidas simuladas, con piezas y aparatos que no son perfectos. No son de un laboratorio de verdad" + (", salvo la columna «En mi laboratorio»." if mine else "."),
                   data=(("Piezas", pieces), *((("Juego de piezas", str(v["parts"])),) if not v["exact"] else ()), ("Aparatos", "reales, también cargan el circuito" if v["load"] else "ideales"),
                         *((("Generador de señal", "con 50 Ω de salida" if v["rout"] else "ideal"),) if any(x["shape"] != "dc" for x in v["signals"]) else ()), *((("Avería puesta", game["fault"]),) if game["fault"] else ())),
                   results=() if rows else tiles([{"name": m["title"], "value": m["shown"], "note": m["bound"]}, *([{"name": "En el papel", "value": m["expected"], "note": m["off"]}] if m["expected"] else [])]),
                   tables=(*some("Registro de medidas", heads, shown), *some("El osciloscopio", ["", *(c["name"] for c in cells)], [[k, *(next((x["value"] for x in c["cells"] if x["label"] == k), "") for c in cells)] for k in labels]),
                           *(some(f"De dónde sale la diferencia: {why['title']}", ["Causa", "Cuánto", ""], [[r["name"], r["value"], r.get("change") or ""] for r in why["rows"]]) if why else ())),
                   pictures=(*drawing("El circuito y dónde está cada punta", b.drawing), *((Picture(f"Pantalla del osciloscopio. {said}", seen),) if seen else ())), listings=(("El circuito, en texto", b.bench.text),),
                   checks=tuple((False, x["text"]) for x in b.board["hot"]), remarks=(*v["notes"], *(["El circuito medido tiene una avería escondida."] if game["hidden"] else []), *([s["phase"]] if seen and s["phase"] else [])))


SOURCES = {"lab": _lab}

__all__ = ["SOURCES", "screen"]
