# SPDX-License-Identifier: MIT
"""«Al documento» en «Resolver», «Simular y medir» y «Transformar»: el circuito dibujado, lo que sale y los pasos."""

from __future__ import annotations

from academic_core.application.circuit_scene import svg
from academic_core.application.lab_note import LabNote, Picture, Step

from . import theme
from .digital_imagen import svg_a_png
from .note_parts import pictures_of, table, tiles

_ROLES = ("ink", "secondary", "accent", "accent_soft", "card", "info_bg", "info_ink", "border_control", "success_bg", "success_ink")


STEMS = {"marks": {str(n): "stem" for n in range(5)}}


def drawing(title: str, drawn: dict | None) -> tuple[Picture, ...]:
    if not drawn or not drawn["drawn"]:
        return ()
    return (Picture(title, svg_a_png(svg(drawn, {k: getattr(theme.LIGHT, k) for k in _ROLES}), 3.0)),)


def _given(asked: dict, choices: dict) -> list[tuple[str, str]]:
    """Lo elegido en «Datos» (``TurnChoices.qml``), con sus mismos nombres."""
    def pair(a: str, b: str) -> str:
        return " y ".join("masa (0)" if asked[k] == "0" else asked[k] for k in (a, b))
    out = []
    if choices.get("port"):
        out.append(("Bornes", pair("a", "b")))
    if choices.get("ports"):
        out += [("Entrada", pair("a1", "b1")), ("Salida", pair("a2", "b2")), ("Parámetros", next((f["text"] for f in choices.get("families", []) if f["id"] == asked["family"]), asked["family"]))]
    if choices.get("f"):
        out.append(("Frecuencia (Hz)", asked["f"] or "continua"))
    if choices.get("load"):
        out.append(("Carga de prueba (Ω)", asked["load"]))
    out += [(f"{x['ref']} justo antes de t = 0 ({x['unit']})", asked["initial"].get(x["ref"], "")) for x in choices.get("initial", [])]
    if choices.get("bjt"):
        out += [("Modelo del BJT", "En T" if asked["model"] == "T" else "Híbrido-π"), ("Tensión de Early VA (V)", asked["early"])]
    if asked.get("open"):
        out.append(("Abiertos a media banda", ", ".join(asked["open"])))
    if choices.get("states"):
        out.append(("Un diodo al conducir", "Caída de 0,7 V" if asked["ideal"] == "0" else "Ideal (0 V)"))
        out += [(ref, "Cortado" if state == "OFF" else "Conduce") for ref, state in asked["states"].items()]
    return out


def _turn(b, _data) -> LabNote | None:
    v, s = b.view, b._story
    if not v["ready"] or v["error"] or not s.steps:
        return None
    r = s.result
    mode = next((m["text"] for m in v["modes"] if m["id"] == v["mode"]), "")
    return LabNote(f"{v['name']}: {mode[:1].lower() + mode[1:]}", "Transformar un circuito", v["about"], data=tuple(_given(v["asked"], v["choices"])), results=tiles(r.get("kpi", [])),
                   tables=tuple(table(t["title"], t["heads"], t["rows"]) for t in r.get("tables", [])), pictures=(*drawing("El circuito", b._picture(0)), *drawing("El circuito que queda", b._left())),
                   listings=(("El circuito, en texto", b.bench.text), ("El que queda, en texto", s.text)),
                   steps=tuple(Step(x.title, (x.why, f"Regla: {x.rule}" if x.rule else ""), (f"{x.was}  →  {x.becomes}" if x.was and x.becomes else x.was or x.becomes,)) for x in s.steps),
                   formula="\n".join(r.get("formulas", [])), checks=((True, s.checked),) if s.checked else (), remarks=tuple(s.notes))


_SAID = {"what": "Se barre", "from": "De", "to": "A", "entry": "Entrada", "end": "Duración (s)", "start": "Empieza en", "target": "Se mide", "n": "Muestras", "law": "Reparto", "versus": "La nube, según", "amp": "Op-amp", "vos": "V_os (V)", "ib": "I_b (A)", "ios": "I_os (A)", "top": "Salida, como mucho (V)", "bottom": "Salida, como poco (V)", "a0": "A_0", "gbw": "GBW (Hz)", "ro": "R_o (Ω)", "tolR": "Resistencias, ± (%)",
         "tolC": "Condensadores, ± (%)", "tolL": "Bobinas, ± (%)", "values": "Valores", "view": "Se ve", "ppm": "Resistencias (ppm/°C)", "low": "Mínimo", "high": "Máximo", "inputs": "Entradas", "out": "Salida", "limit": "Es un 1 desde (V)", "beta": "β", "vbe": "V_BE (V)", "vce": "V_CE,sat (V)", "vd": "V_D (V)"}
_WORDS = {"start": {"rest": "reposo", "op": "punto de trabajo", "steady": "régimen permanente"}, "law": {"uniform": "uniforme", "normal": "normal (3σ)"}, "what": {"TEMP": "temperatura"}}


def _simulated(run) -> tuple:
    """Las tablas de cada análisis, con las cabeceras de su pantalla."""
    d, out = run.data, []
    if run.kind == "op":
        out = [table("Tensiones de los nodos", ["Nodo", "Tensión"], [[n, v] for n, v in d["volts"].items() if n != "0"]),
               table("Los componentes", ["Elemento", "Entre", "V", "I", "P absorbida", ""], [[r["ref"], r["nodes"], r["v"], r["i"], r["p"], "entrega" if r["gives"] else r["region"]] for r in d["rows"]])]
    elif run.kind == "tr" and d.get("measures"):
        cells = d["measures"][0]["cells"]
        out = [table("Medidas", ["", *(m["name"] for m in d["measures"])], [[c["label"], *(next((x["value"] for x in m["cells"] if x["label"] == c["label"]), "") for m in d["measures"])] for c in cells])]
    elif run.kind == "par":
        out = [table(f"Familia de {d['ref']}", ["", *(c["name"] for c in d["columns"])], [[r["name"], *r["cells"]] for r in d["rows"]])]
    elif run.kind == "gate":
        out = [table(d["verdict"] + (f". {d['formula']}" if d["formula"] else ""), d["heads"], d["rows"])]
    elif run.kind == "mc" and d.get("share"):
        out = [table("Quién manda en la dispersión", ["Pieza", "Parte"], [[s["name"], s["text"]] for s in d["share"]])]
    if d.get("real"):
        real = d["real"]
        if real["table"]:
            out.append(table(f"Con un {real['amp']}", real["table"]["heads"], real["table"]["rows"]))
        out.append(table("Lo que admite cada fuente", ["Fuente", "Sin que ninguno llegue a su tope"], [[x["name"], x["value"]] for x in real["limits"]]))
        out.append(table(f"Con un {real['amp']}", ["Sonda", "", ""], [[k["name"], k["value"], k["note"]] for k in real["kpi"]]))
    if d.get("zones"):
        out.append(table("En qué zona está cada pieza", d["zones"]["heads"], d["zones"]["rows"]))
    out += [table(t["title"], t["heads"], t["rows"]) for t in (d.get("model") or {}).get("tables", [])]
    return tuple(t for t in out if t.rows)


def _sim(b, _data) -> LabNote | None:
    v, run = b.view, b._run
    if not v["ready"] or v["error"]:
        return None
    d = run.data
    kind = next(k["text"] for k in b.kinds if k["id"] == run.kind)
    views = {x["id"]: x["text"] for x in d.get("views", [])}
    given = tuple((_SAID[k], views.get(x) or _WORDS.get(k, {}).get(x, x)) for k, x in (v["asked"] | run.used).items() if k in _SAID and x)
    drawn = b.sheet if run.kind == "op" else b.drawing
    return LabNote(f"{v['name']}: {kind[:1].lower() + kind[1:] if run.kind != 'mc' else kind}", "Simular y medir", data=given, results=tiles([*d.get("kpi", []), *(d.get("model") or {}).get("kpi", [])]), tables=_simulated(run),
                   pictures=(*drawing("El circuito", drawn), *pictures_of((kind, b.figure, None), ("Fase", b.phase, None), ("Espectro", b.spectrum, STEMS))),
                   listings=(("El circuito, en texto", b.bench.text),), checks=(*((c["ok"], f"{c['text']}: {c['tip']}") for c in d.get("checks", [])), *(((True, v["checked"]),) if v["checked"] else ())), remarks=tuple(v["notes"]))


def _solved(b, _data) -> LabNote | None:
    """Resolver: todas las respuestas que no estén tapadas, y los pasos de la elegida."""
    now = b._now()
    open_ = [a for a in b._answers if not b._hidden(a)]
    if now is None or not any(not a.error for a in open_):
        return None
    c, facts = b.circuit, b.about
    steps = [] if b._hidden(now) or now.error else now.steps
    drawn = b.drawing if c["drawn"] else None
    table_ = b.table
    return LabNote(f"Resolver: {', '.join(a.ask for a in open_)}", "Resolver un circuito", f"{facts['kind']}. {facts['note']}" if facts["kind"] else "", results=tuple((a.ask, a.text) for a in open_ if not a.error),
                   pictures=(*(drawing("El circuito", drawn | {"drawn": True}) if drawn and drawn["items"] else ()), *pictures_of((now.ask, b.figure, None))), listings=(("El circuito, en texto", b.text),),
                   tables=tuple(t for t in (table("Tensiones de los nodos", ["Nodo", "Tensión"], [[n["name"], n["v"]] for n in table_["nodes"]]),
                                            table("Los componentes", ["Elemento", "Entre", "V", "I", "P"], [[p["ref"], p["nodes"], p["v"], p["i"], p["p"]] for p in table_["parts"]])) if t.rows and len(open_) == len(b._answers)),
                   steps=tuple(Step(f"{now.ask}. {s['phase']}" + (f": {s['rule']}" if s["rule"] else ""), (*(f"Hipótesis: {x}" for x in s["assume"]), s["why"], s["check"]), ("\n".join(s["lines"]),)) for s in steps),
                   checks=((True, "Comprobado por dos caminos: " + ", ".join(a.ask for a in open_ if a.checked and not a.error)),) if any(a.checked and not a.error for a in open_) else (),
                   remarks=(*now.notes, *(f"{a.ask}, sin resolver: {a.error}" for a in open_ if a.error)))


SOURCES = {"turn": _turn, "sim": _sim, "bench": _solved}

__all__ = ["SOURCES", "drawing"]
