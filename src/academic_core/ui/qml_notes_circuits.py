# SPDX-License-Identifier: MIT
"""«Al documento» en «Transformar»: los cambios uno a uno, el circuito de antes y el de después, y lo que sale."""

from __future__ import annotations

from academic_core.application.circuit_scene import svg
from academic_core.application.lab_note import LabNote, Picture, Step

from . import theme
from .digital_imagen import svg_a_png
from .note_parts import table, tiles

_ROLES = ("ink", "secondary", "accent", "accent_soft", "card", "info_bg", "info_ink", "border_control", "success_bg", "success_ink")


def _drawing(title: str, drawn: dict | None) -> tuple[Picture, ...]:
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
                   tables=tuple(table(t["title"], t["heads"], t["rows"]) for t in r.get("tables", [])), pictures=(*_drawing("El circuito", b._picture(0)), *_drawing("El circuito que queda", b._left())),
                   listings=(("El circuito, en texto", b.bench.text), ("El que queda, en texto", s.text)),
                   steps=tuple(Step(x.title, (x.why, f"Regla: {x.rule}" if x.rule else ""), (f"{x.was}  →  {x.becomes}" if x.was and x.becomes else x.was or x.becomes,)) for x in s.steps),
                   formula="\n".join(r.get("formulas", [])), checks=((True, s.checked),) if s.checked else (), remarks=tuple(s.notes))


SOURCES = {"turn": _turn}

__all__ = ["SOURCES"]
