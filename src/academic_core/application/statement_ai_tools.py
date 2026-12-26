# SPDX-License-Identifier: MIT
"""Lo mismo que ``statement_ai``, con las calculadoras de electrónica: el modelo elige la calculadora y la casilla de cada cantidad; la cuenta es de la calculadora.

Solo se le ofrecen las que tienen casilla para todas las cantidades del enunciado. También aquellas a las que les falta algún dato obligatorio: si elige una de
esas no sale nada, y si no estuvieran elegiría otra parecida y saldría un resultado que no es (el ciclo de trabajo de un reductor, con la de otro convertidor).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from academic_core.application import circuit_tools as T
from academic_core.application import physics_detect as D
from academic_core.application.statement_ai import MENU, Choose, fits_all, roots
from academic_core.application.statement_text import whole_amounts
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.unidades import convertir

_NONE, _NOWHERE, _OTHER = "ninguna", "no es de esta calculadora", "otra cosa"
_PICKS = ("Eres quien reconoce qué calculadora resuelve un problema de electrónica. No resuelvas nada ni hagas cuentas. Elige la calculadora cuya situación es la del problema y que da lo que se pregunta. "
          "Si ninguna es la de esa situación, elige «ninguna».")
_PLACES = "Eres quien pone cada dato de un problema de electrónica en su casilla. No resuelvas nada ni hagas cuentas."
#: el número de estos integrados es su nombre
_CHIPS = re.compile(r"\b(?:NE|LM|µA|uA)?(?:555|741|358|324|78\d\d|79\d\d|317|339)\b")


@dataclass(frozen=True)
class ToolReading:
    tool: str
    title: str
    texts: dict[str, str]                                   # lo que va en cada casilla
    asked: str                                              # la clave de lo que se pregunta
    name: str                                               # cómo se llama
    value: str                                              # lo que sale, con su unidad
    taken: tuple[tuple[str, str], ...]                      # (casilla, como lo dice el enunciado)


@lru_cache(maxsize=1)
def _forms() -> dict[str, tuple[dict, ...]]:
    """Las calculadoras que se rellenan casilla a casilla."""
    out = {}
    for area in T.AREAS:
        for group in T.groups(area):
            for t in group["tools"]:
                fields = tuple(T.form(area, t["id"]))
                if t["id"] not in out and not any(f["needed"] and (f["wide"] or f["kind"] == "lines") for f in fields):
                    out[t["id"]] = fields
    return out


def _label(f: dict) -> str:
    return f"{f['symbol']} ({f['note']})" if f["note"] else f["symbol"]


def _text(a: D.Amount, f: dict) -> str | None:
    """La cantidad como la espera la casilla, o ``None`` si no es de esa magnitud."""
    if f["kind"] != "text" or f["wide"]:
        return None
    unit = f["unit"]
    if a.unit == unit:
        x = a.value
    elif a.unit == "%" and not unit:
        x = a.value / 100
    elif not a.unit or not unit:
        return None
    else:
        try:
            x = convertir(a.value, a.unit, unit)
        except (ValidationError, ValueError):
            return None
        if x is None:
            return None
    return f"{x:.12g}"


def _room(found: list[D.Amount], fields: tuple[dict, ...]) -> bool:
    """¿Cabe cada cantidad en una casilla distinta?"""
    return fits_all([[i for i, f in enumerate(fields) if _text(a, f) is not None] for a in found])


def menu(text: str, found: list[D.Amount]) -> list[str]:
    """Las calculadoras con sitio para todo, primero las que comparten palabras con el enunciado."""
    words, scored = roots(text), []
    for tool, fields in _forms().items():
        if _room(found, fields):
            own = roots(T.full_title(tool) + " " + " ".join(f"{f['note']} " + " ".join(o["text"] for o in f["options"]) for f in fields))
            scored.append((-len(words & own) / (1 + len(own)) ** 0.5, len(fields), tool))
    return [tool for *_rest, tool in sorted(scored)[:MENU]]


@lru_cache(maxsize=None)
def _gives(tool: str) -> tuple[tuple[str, str], ...]:
    """(clave, cómo se llama) de lo que da la calculadora con su ejemplo."""
    return tuple((v["key"], f"{v['name']} ({v['note']})" if v["note"] else v["name"]) for v in T.run(tool, T.example(T.home(tool), tool)).values)


def read(choose: Choose, text: str, flip: bool = False) -> ToolReading | None:
    """La calculadora, sus casillas y lo que sale; ``None`` si el modelo no lo entiende o la calculadora no lo acepta. ``flip``: con las listas al revés."""
    text = whole_amounts(re.sub(r"\s+", " ", text).strip())
    found = D.amounts(_CHIPS.sub("", text))
    names = menu(text, found) if found else []
    if not names:
        return None
    turn = reversed if flip else iter
    names = list(turn(names))
    rows = "\n".join(f"- {n}: {T.full_title(n)}. Da: {', '.join(name for _k, name in _gives(n))[:160]}" for n in names)
    schema = {"type": "object", "properties": {"se_pregunta": {"type": "string", "maxLength": 120}, "calculadora": {"enum": [*names, _NONE]}}, "required": ["se_pregunta", "calculadora"]}
    tool = choose(_PICKS, f"Problema: {text}\n\nCalculadoras:\n{rows}\n- {_NONE}: ninguna de las anteriores es la de este problema\n\nPrimero di en pocas palabras qué se pregunta y luego la calculadora.", schema).get("calculadora")
    if tool not in names:
        return None
    fields = {_label(f): f for f in turn(_forms()[tool])}
    lists = {f["name"]: f for f in fields.values() if f["kind"] == "choice"}
    gives = {name: key for key, name in turn(_gives(tool))}
    asks = {f"dato_{i}": {"enum": [n for n, f in fields.items() if _text(a, f) is not None] + [_NOWHERE]} for i, a in enumerate(found, 1)}
    asks |= {f"elige_{name}": {"enum": [o["text"] for o in f["options"]]} for name, f in lists.items()}
    asks["se_pide"] = {"enum": [*gives, _OTHER]}
    boxes = "\n".join(f"- {n}{' en ' + f['unit'] if f['unit'] else ''}" for n, f in fields.items() if f["kind"] == "text")
    data = "\n".join(f"- dato_{i}: {a.sign + ' = ' if a.sign else ''}{a.text}" for i, a in enumerate(found, 1))
    got = choose(_PLACES, f"Problema: {text}\n\nCalculadora: {T.full_title(tool)}.\nCasillas:\n{boxes}\n\nDatos del problema, en orden:\n{data}\n\nDi qué casilla es la de cada dato{', las opciones' if lists else ''} y, en «se_pide», "
                 "el resultado que pregunta.", {"type": "object", "properties": asks, "required": list(asks)})
    texts, taken = {f["name"]: "" for f in fields.values()}, []
    for i, a in enumerate(found, 1):
        f = fields.get(got.get(f"dato_{i}"))
        if f is None or texts[f["name"]] or (value := _text(a, f)) is None:
            return None
        texts[f["name"]] = value
        taken.append((_label(f), a.text))
    for name, f in lists.items():
        texts[name] = next((o["id"] for o in f["options"] if o["text"] == got.get(f"elige_{name}")), "")
    if (asked := gives.get(got.get("se_pide"))) is None:
        return None
    out = T.run(tool, texts)
    row = next((v for v in out.values if v["key"] == asked), None)
    return None if out.error or row is None else ToolReading(tool, T.full_title(tool), texts, asked, row["name"], row["value"], tuple(taken))


def agreed(choose: Choose, text: str) -> ToolReading | None:
    """Lo que lee dos veces igual, la segunda con las listas al revés. Vale que elija otra calculadora si da lo mismo."""
    one = read(choose, text)
    other = read(choose, text, flip=True) if one else None
    return one if other and other.value == one.value else None


__all__ = ["ToolReading", "agreed", "menu", "read"]
