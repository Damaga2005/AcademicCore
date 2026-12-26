# SPDX-License-Identifier: MIT
"""«Al documento» en los bancos de Electrónica: dispositivos, filtros, control, convertidores, incertidumbre y Smith.

Se lleva la gráfica elegida en la pantalla, no todas."""

from __future__ import annotations

from collections.abc import Callable

from academic_core.application.lab_note import LabNote, Step

from .note_parts import pictures_of, some, table, tiles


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


def _plot(b, v: dict) -> tuple:
    return pictures_of((_pick(v["plots"], v["plot"]), b.figure, None))


def _curves(b, v: dict) -> LabNote:
    name = _pick(b.modes, v["mode"])
    return LabNote(name, "Dispositivos", v["about"], data=_given(v["fields"]), results=tiles(v["kpi"]), checks=((True, v["checks"]),) if v["checks"] else (), remarks=tuple(v["notes"]),
                   pictures=pictures_of((name, b.figure, None)))


def _filters(b, v: dict) -> LabNote:
    kind = _pick(v["kinds"], v["kind"])
    return LabNote(f"Filtro {_pick(b.modes, v['mode']).lower()} de {kind}", "Analógico y filtros", v["about"], data=(("Aproximación", kind), *_given(v["fields"])), results=tiles(v["kpi"]),
                   tables=(*some("Lo pedido y lo que sale", ["Circuito", "Máx. al pasar", "Pico", "Mín. al rechazar", "Cumple"], v["meets"]), *(table(f"{s['title']} ({s['note']})", s["heads"], s["rows"]) for s in v["stages"]),
                           *some("Las aproximaciones, comparadas", ["Aproximación", "Orden", "Etapas", "Q máximo", "GBW", "Rechazo", "Sobreimpulso", "Establec."], v["compared"]),
                           *some("Con las tolerancias", ["", "Valor"], tiles(v["batch"]["kpi"]))),
                   checks=_checks(v["checks"]), remarks=(*v["notes"], *v["tips"]), pictures=_plot(b, v))


def _loop(b, v: dict) -> LabNote:
    c, routh = v["choice"], v["routh"]
    return LabNote("Lazo de control", "Control", data=(("Controlador", _pick(v["kinds"], c["kind"])), *_given(v["fields"])), results=(*((f["name"], f["text"]) for f in v["formulas"]), *tiles(v["kpi"]), *tiles(v["tuned"])),
                   tables=(*some("Polos del lazo cerrado", ["Polo (rad/s)", "ω_n", "ζ", "τ"], v["poles"]), *some("Tabla de Routh de 1 + L(s)", ["Potencia", *[""] * (len(routh[0]) - 1 if routh else 0)], routh),
                           *some("En régimen permanente", ["Entrada de valor 1", "Constante", "Queda"], v["errors"]), *some("En un micro", ["", "Valor"], tiles(v["digital"]["kpi"]))),
                   listings=(("La ecuación que se programa", v["digital"]["recursion"]),), steps=tuple(Step(s["title"], mono=(s["text"],)) for s in v["steps"]),
                   checks=_checks(v["checks"]), remarks=tuple(v["notes"]), pictures=(*_plot(b, v), *pictures_of(("Fase", b.second, None))))


def _identify(b, v: dict) -> LabNote:
    step = (("Tamaño del escalón", v["amp"]), ("Entra en (s)", v["at"]))
    return LabNote("Modelo a partir de una medida", "Control", v["read"], data=(*((("Datos", "simulados: " + v["truth"]),) if v["truth"] else ()), *step), results=(("Modelo", _pick(v["shapes"], v["shape"])), ("Función de transferencia", v["formula"]), *tiles(v["kpi"])),
                   tables=(*some("Las formas, comparadas", ["Forma", "Se separa", "R²", "ΔAICc"], [f["cells"] for f in v["fits"]]), *some("Con las fórmulas de clase", ["", "Fórmulas", "Este ajuste"], v["classic"]),
                           *some("Primer ajuste del controlador (Ziegler-Nichols)", ["", "K_p", "T_i", "T_d"], v["tuning"])),
                   remarks=tuple(v["notes"]), pictures=_plot(b, v))


def _linearize(b, v: dict) -> LabNote:
    known = (("Punto de trabajo", v["point"]),) if v["point"] else ()
    return LabNote("Linealización", "Control", data=(("El sistema", v["text"].replace("\n", "; ")), *known, ("El salto", v["usual"])), results=(("Equilibrio", _pick(v["rests"], v["pick"])), *tiles(v["kpi"])),
                   steps=tuple(Step(s["title"], said=(s["text"],) if s["text"] else (), tex=tuple(s["lines"])) for s in v["steps"]), checks=_checks(v["checks"]), remarks=tuple(v["notes"]), pictures=_plot(b, v))


def _states(b, v: dict) -> LabNote:
    rows = [r for p in (*v["parts"], {"rows": v["forms"]}) for r in p["rows"]]
    return LabNote("Variables de estado", "Control", v["about"], data=(*_given(v["fields"]), ("Realimentación", _pick(b.ways, v["way"]))), results=tiles(v["kpi"]),
                   steps=(Step("El sistema", tex=tuple(v["model"])), *(Step(r["title"], said=(r["text"],) if r["text"] else (), tex=tuple(r["lines"])) for r in rows)), checks=_checks(v["checks"]), remarks=tuple(v["notes"]), pictures=_plot(b, v))


def _converter(b, v: dict) -> LabNote:
    choices = (("Convertidor", _pick(v["kinds"], v["top"])), ("Rectificador", _pick(v["rectifiers"], v["rect"])))
    return LabNote(_pick(v["kinds"], v["top"]), "Convertidores", data=(*choices, *_given(v["main"], *((v["loss"], v["switching"]) if v["lossy"] else ()))), results=tiles(v["kpi"]),
                   tables=(*some("Lo que aguanta cada pieza", ["Pieza", "V máxima", "I de pico", "I media", "I eficaz"], v["stress"]), *some("Dónde se pierde", ["Pieza", "De dónde sale", "Pérdida"], [[x["name"], x["note"], x["text"]] for x in v["losses"]]),
                           *some("Elegir L y C", ["", "Valor"], tiles(v["design"])), *some("Modelo para el lazo", ["", "Valor"], tiles(v["model"]))),
                   checks=((True, v["checked"]),) if v["checked"] else (), remarks=(*v["notes"], *([v["why"]] if v["why"] else [])), pictures=_plot(b, v))


def _cable(b, v: dict) -> LabNote:
    return LabNote("Sección de un cable", "Energía y tecnología", data=_given(v["main"], v["picks"], v["own"], v["fixes"], [f for f in v["fault"] if v["fault"][0]["value"]], v["line"]), results=tiles(v["kpi"]),
                   tables=(*some("Lo que pide cada condición", ["", "Sección"], tiles(v["asked"])), *some("Las secciones de al lado", ["Sección", "Caída", "Admite", ""], v["rows"])),
                   steps=tuple(Step(s["title"], mono=(s["text"],)) for s in v["steps"]), checks=((True, v["checked"]),) if v["checked"] else (), remarks=(v["why"], *v["notes"]), pictures=_plot(b, v))


def _budget(b, v: dict) -> LabNote:
    rows = [(f"{r['title']}: {f['symbol'].lower()}" + (f" ({f['unit']})" if f["unit"] else ""), next((o["text"] for o in f["options"] if o["id"] == f["value"]), f["value"]))
            for r in v["rows"] for f in (*r["first"][2:], *r["rest"]) if f["value"] and (f["value"] != f["usual"] or f in r["first"])]
    return LabNote("Presupuesto de incertidumbre", "Medida e incertidumbre", data=(*_given(v["model"], v["more"]), *rows), results=(("Resultado", v["said"]), *tiles(v["kpi"])),
                   tables=(*some("Quién pone la incertidumbre", ["Magnitud", "Causa", "Tipo", "u", "ν", "Sensibilidad", "|c·u|", "Varianza"], v["table"]), *some("Comprobación por sorteo (Monte Carlo)", ["", "Valor"], tiles(v["simulated"]))),
                   steps=tuple(Step(s["title"], mono=(s["text"],)) for s in v["steps"]), checks=((v["verdict"]["ok"], v["verdict"]["text"]),) if v["verdict"]["text"] else (), remarks=tuple(v["notes"]),
                   pictures=pictures_of(("El sorteo y los dos intervalos", b.figure, None)))


def _smith(b, v: dict) -> LabNote:
    nets = [[s["name"], s["band"], s["share"], s["swr"], s["dc"]] for s in v["solutions"]]
    return LabNote("Adaptar una carga", "Carta de Smith", data=(("Cómo se da la carga", _pick(v["ways"], v["way"])), *_given(v["fields"]), ("Red", _pick(v["families"], v["family"]))), results=tiles(v["kpi"]),
                   tables=(*some("La red, desde la carga", ["", "Pieza"], [["Después" if i else "Junto a la carga", f"{p['text']} ({p['note']})"] for i, p in enumerate(v["pieces"])]),
                           *some("Las redes posibles", ["Red", "Banda", "Ancho", "ROE", "Continua"], nets)),
                   steps=tuple(Step(s["title"], mono=(s["text"],)) for s in v["steps"]), checks=((True, v["checked"]),) if v["checked"] else (), remarks=(*v["notes"], *([v["why"]] if v["why"] else [])),
                   pictures=pictures_of((_pick(v["plots"], v["plot"]), b.figure, b.options or None)))


def _ready(make: Callable) -> Callable:
    def told(b, _data) -> LabNote | None:
        v = b.view
        return make(b, v) if v["ready"] and not v["error"] else None
    return told


SOURCES = {name: _ready(make) for name, make in (("curves", _curves), ("filters", _filters), ("loop", _loop), ("identify", _identify), ("linearize", _linearize), ("statelab", _states), ("converter", _converter), ("cable", _cable), ("gum", _budget), ("smith", _smith))}

__all__ = ["SOURCES"]
