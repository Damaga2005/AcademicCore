# SPDX-License-Identifier: MIT
"""«Al documento» en los bancos de Electrónica: dispositivos, filtros, control, convertidores, incertidumbre y Smith.

Se lleva la gráfica elegida en la pantalla, no todas."""

from __future__ import annotations

from collections.abc import Callable

from academic_core.application.lab_note import LabNote, Step, Table

from .note_parts import pictures_of, table, tiles


def _given(*groups) -> tuple[tuple[str, str], ...]:
    """Los campos escritos, con su símbolo y su unidad; una elección, con su texto."""
    out = []
    for f in (f for rows in groups for f in rows):
        value = ("sí" if f["value"] == "True" else "no") if f.get("kind") == "switch" else next((o["text"] for o in f.get("options", ()) if o["id"] == f["value"]), f["value"])
        out.append((f["symbol"] + (f" ({f['unit']})" if f["unit"] else ""), value))
    return tuple(out)


def _pick(rows: list[dict], key: str) -> str:
    return next((r["text"] for r in rows if r["id"] == key), "")


def _checks(rows: list[dict]) -> tuple:
    return tuple((c["ok"], c["text"] + (f": {c['detail']}" if c["detail"] else "")) for c in rows)


def _table(title: str, heads: list[str], rows: list) -> tuple[Table, ...]:
    return (table(title, heads, rows),) if rows else ()


def _plot(b, v: dict) -> tuple:
    return pictures_of((_pick(v["plots"], v["plot"]), b.figure, None))


def _curves(b, v: dict) -> LabNote:
    name = _pick(b.modes, v["mode"])
    return LabNote(name, "Dispositivos", v["about"], data=_given(v["fields"]), results=tiles(v["kpi"]), checks=((True, v["checks"]),) if v["checks"] else (), remarks=tuple(v["notes"]),
                   pictures=pictures_of((name, b.figure, None)))


def _filters(b, v: dict) -> LabNote:
    kind = _pick(v["kinds"], v["kind"])
    return LabNote(f"Filtro {_pick(b.modes, v['mode']).lower()} de {kind}", "Analógico y filtros", v["about"], data=(("Aproximación", kind), *_given(v["fields"])), results=tiles(v["kpi"]),
                   tables=(*_table("Lo pedido y lo que sale", ["Circuito", "Máx. al pasar", "Pico", "Mín. al rechazar", "Cumple"], v["meets"]), *(table(f"{s['title']} ({s['note']})", s["heads"], s["rows"]) for s in v["stages"]),
                           *_table("Las aproximaciones, comparadas", ["Aproximación", "Orden", "Etapas", "Q máximo", "GBW", "Rechazo", "Sobreimpulso", "Establec."], v["compared"]),
                           *_table("Con las tolerancias", ["", "Valor"], tiles(v["batch"]["kpi"]))),
                   checks=_checks(v["checks"]), remarks=(*v["notes"], *v["tips"]), pictures=_plot(b, v))


def _loop(b, v: dict) -> LabNote:
    c, routh = v["choice"], v["routh"]
    return LabNote("Lazo de control", "Control", data=(("Controlador", _pick(v["kinds"], c["kind"])), *_given(v["fields"])), results=(*((f["name"], f["text"]) for f in v["formulas"]), *tiles(v["kpi"]), *tiles(v["tuned"])),
                   tables=(*_table("Polos del lazo cerrado", ["Polo (rad/s)", "ω_n", "ζ", "τ"], v["poles"]), *_table("Tabla de Routh de 1 + L(s)", ["Potencia", *[""] * (len(routh[0]) - 1 if routh else 0)], routh),
                           *_table("En régimen permanente", ["Entrada de valor 1", "Constante", "Queda"], v["errors"]), *_table("En un micro", ["", "Valor"], tiles(v["digital"]["kpi"]))),
                   listings=(("La ecuación que se programa", v["digital"]["recursion"]),), steps=tuple(Step(s["title"], mono=(s["text"],)) for s in v["steps"]),
                   checks=_checks(v["checks"]), remarks=tuple(v["notes"]), pictures=(*_plot(b, v), *pictures_of(("Fase", b.second, None))))


def _converter(b, v: dict) -> LabNote:
    choices = (("Convertidor", _pick(v["kinds"], v["top"])), ("Rectificador", _pick(v["rectifiers"], v["rect"])))
    return LabNote(_pick(v["kinds"], v["top"]), "Convertidores", data=(*choices, *_given(v["main"], *((v["loss"], v["switching"]) if v["lossy"] else ()))), results=tiles(v["kpi"]),
                   tables=(*_table("Lo que aguanta cada pieza", ["Pieza", "V máxima", "I de pico", "I media", "I eficaz"], v["stress"]), *_table("Dónde se pierde", ["Pieza", "De dónde sale", "Pérdida"], [[x["name"], x["note"], x["text"]] for x in v["losses"]]),
                           *_table("Elegir L y C", ["", "Valor"], tiles(v["design"])), *_table("Modelo para el lazo", ["", "Valor"], tiles(v["model"]))),
                   checks=((True, v["checked"]),) if v["checked"] else (), remarks=(*v["notes"], *([v["why"]] if v["why"] else [])), pictures=_plot(b, v))


def _budget(b, v: dict) -> LabNote:
    rows = [(f"{r['title']}: {f['symbol'].lower()}" + (f" ({f['unit']})" if f["unit"] else ""), next((o["text"] for o in f["options"] if o["id"] == f["value"]), f["value"]))
            for r in v["rows"] for f in (*r["first"][2:], *r["rest"]) if f["value"] and (f["value"] != f["usual"] or f in r["first"])]
    return LabNote("Presupuesto de incertidumbre", "Medida e incertidumbre", data=(*_given(v["model"], v["more"]), *rows), results=(("Resultado", v["said"]), *tiles(v["kpi"])),
                   tables=(*_table("Quién pone la incertidumbre", ["Magnitud", "Causa", "Tipo", "u", "ν", "Sensibilidad", "|c·u|", "Varianza"], v["table"]), *_table("Comprobación por sorteo (Monte Carlo)", ["", "Valor"], tiles(v["simulated"]))),
                   steps=tuple(Step(s["title"], mono=(s["text"],)) for s in v["steps"]), checks=((v["verdict"]["ok"], v["verdict"]["text"]),) if v["verdict"]["text"] else (), remarks=tuple(v["notes"]),
                   pictures=pictures_of(("El sorteo y los dos intervalos", b.figure, None)))


def _smith(b, v: dict) -> LabNote:
    nets = [[s["name"], s["band"], s["share"], s["swr"], s["dc"]] for s in v["solutions"]]
    return LabNote("Adaptar una carga", "Carta de Smith", data=(("Cómo se da la carga", _pick(v["ways"], v["way"])), *_given(v["fields"]), ("Red", _pick(v["families"], v["family"]))), results=tiles(v["kpi"]),
                   tables=(*_table("La red, desde la carga", ["", "Pieza"], [["Después" if i else "Junto a la carga", f"{p['text']} ({p['note']})"] for i, p in enumerate(v["pieces"])]),
                           *_table("Las redes posibles", ["Red", "Banda", "Ancho", "ROE", "Continua"], nets)),
                   steps=tuple(Step(s["title"], mono=(s["text"],)) for s in v["steps"]), checks=((True, v["checked"]),) if v["checked"] else (), remarks=(*v["notes"], *([v["why"]] if v["why"] else [])),
                   pictures=pictures_of((_pick(v["plots"], v["plot"]), b.figure, b.options or None)))


def _ready(make: Callable) -> Callable:
    def told(b, _data) -> LabNote | None:
        v = b.view
        return make(b, v) if v["ready"] and not v["error"] else None
    return told


SOURCES = {name: _ready(make) for name, make in (("curves", _curves), ("filters", _filters), ("loop", _loop), ("converter", _converter), ("gum", _budget), ("smith", _smith))}

__all__ = ["SOURCES"]
