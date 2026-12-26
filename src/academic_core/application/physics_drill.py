# SPDX-License-Identifier: MIT
"""Ejercicios de Física: el enunciado con sus datos, la corrección y la solución. La cuenta la hace siempre el motor
(``physics_desk``); aquí solo se eligen los datos y se compara lo contestado."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import re
from dataclasses import dataclass, field

from academic_core.application import physics_desk as P
from academic_core.application.physics_drill_forms import FORMS, LEVELS, TOPICS, Form
from academic_core.errors import AcademicCoreError, ValidationError

#: Lo que se admite de diferencia con el motor. Los datos se dan con dos o tres cifras y se contesta con tres.
CLOSE = 0.01
SIGN = "Repasa el signo."


@dataclass
class Drill:
    topic: str
    level: str
    seed: int
    ask: str
    tex: str
    write: str
    hints: list[str]
    subject: str
    op: str
    case: str
    entry: dict
    asked: str                                              # la clave del resultado
    given: list[dict] = field(default_factory=list)         # los datos como se dan: {path, text, unit}


@dataclass(frozen=True)
class Mark:
    right: bool
    title: str
    text: str


def _parts(spec: str) -> tuple[list[tuple[str, int]], str, list[str]]:
    """«-a|m/s²|4 5» → dónde va cada uno con su signo, la unidad y los valores."""
    where, unit, values = spec.split("|")
    return [(p.lstrip("-"), -1 if p.startswith("-") else 1) for p in where.split(",")], unit, values.split()


def _units(op: str, entry: dict, case: str) -> dict[str, str]:
    return {f["path"]: f["unit"] for f in P.fields(op, entry, case)}


def _place(entry: dict, path: str, value: object) -> None:
    *way, last = path.split(".")
    box = P.at(entry, ".".join(way)) if way else entry
    key = int(last) if last.isdigit() else last
    old = box[key]
    box[key] = int(value) if isinstance(value, float) and isinstance(old, int) and value.is_integer() else value


def _fix(form: Form, entry: dict) -> None:
    for item in form.fixed.split():
        path, value = item.split("=")
        if value == "*":                                    # sobra de la lista del ejemplo
            way, last = path.rsplit(".", 1)
            del P.at(entry, way)[int(last):]
        else:
            old = P.at(entry, path)
            _place(entry, path, value if isinstance(old, str) else value == "1" if isinstance(old, bool) else float(value))


def build(form: Form, picked: dict[str, str]) -> tuple[dict, list[dict], str]:
    """La entrada del motor, los datos como se dan y el enunciado, con el valor elegido para cada dato."""
    entry = copy.deepcopy(P.datos(form.op, form.case))
    _fix(form, entry)                                       # antes: hay casillas que cambian la unidad de los datos
    units, given, words = _units(form.op, entry, form.case), [], {}
    for name, spec in form.data.items():
        paths, unit, _ = _parts(spec)
        text = P.shown(float(picked[name]))
        words[name] = P.with_unit(text, unit)
        for path, sign in paths:
            own = units.get(path) or units.get(path.rsplit(".", 1)[0], "")
            said = unit if own and not unit.startswith("líneas") else ""
            _place(entry, path, sign * P.quantity(f"{text} {said}".strip(), own, "el dato", path.rsplit(".", 1)[-1]))
            given.append({"path": path, "sign": sign, "text": text, "unit": said, "own": own})
    return entry, given, form.text.format(**words)


def _row(solved: P.Solved, key: str) -> P.Row | None:
    return next((r for r in solved.rows if r.key == key and r.value is not None), None)


def make(topic: str, level: str, seed: int) -> Drill:
    if (topic, level) not in FORMS:
        raise ValidationError("BAD_INPUT: no hay ejercicios de ese tema o dificultad")
    forms = FORMS[topic, level]
    form = forms[(seed - 1) % len(forms)]
    dice = random.Random(f"{topic}|{level}|{seed}")
    for _ in range(40):                                     # hay combinaciones sin sentido: el motor las rechaza
        entry, given, text = build(form, {n: dice.choice(_parts(s)[2]) for n, s in form.data.items()})
        try:
            row = _row(P.solve(form.op, entry, form.case), form.asked)
        except AcademicCoreError:
            continue
        if row is not None and row.value:
            unit = f"un número en {row.unit}, con tres cifras" if row.unit else "un número, con tres cifras"
            return Drill(topic, level, seed, text, "", unit, list(form.hints), "Física", form.op, form.case, entry, form.asked, given)
    raise ValidationError("BAD_INPUT: no se ha podido preparar este ejercicio")


def _solution(drill: Drill) -> tuple[P.Solved, P.Row]:
    solved = P.solve(drill.op, drill.entry, drill.case)
    row = _row(solved, drill.asked)
    if row is None:
        raise ValidationError("BAD_INPUT: este ejercicio ya no se puede corregir")
    return solved, row


def read(drill: Drill, text: str) -> float:
    """Lo contestado, en la unidad del resultado. Vale «v = 25 m/s», «90 km/h» o «25»."""
    if not text.strip():
        raise ValidationError("BAD_INPUT: escribe tu respuesta")
    unit = _solution(drill)[1].unit
    said = re.sub(r"^\s*[^=]*=\s*", "", text).replace("''", "″").replace('"', "″")
    return P.quantity(re.sub(r"(?<=MeV)$", "/nucleón", said.strip()) if unit == "MeV/nucleón" else said, unit, "la respuesta", drill.asked)


def shown(drill: Drill, text: str) -> str:
    """Lo contestado, como se entiende."""
    return P.with_unit(P.shown(read(drill, text), 6), _solution(drill)[1].unit)


def _near(a: float, b: float, much: float = CLOSE) -> bool:
    return abs(a - b) <= much * abs(b)


def check(drill: Drill, text: str) -> Mark:
    """Corrige. Lo que no se entiende es un error, no un fallo."""
    mine = read(drill, text)
    solved, row = _solution(drill)
    if _near(mine, row.value):
        exact = _near(mine, row.value, 1e-4)
        return Mark(True, "Correcto", "" if exact else f"Con más cifras: {P.with_unit(row.text, row.unit)}.")
    return Mark(False, "No es correcto", _why(drill, mine, solved, row))


def _other(drill: Drill, given: dict, value: float) -> float | None:
    """Lo que saldría si ese dato valiera ``value``."""
    entry = copy.deepcopy(drill.entry)
    _place(entry, given["path"], given["sign"] * value)
    try:
        row = _row(P.solve(drill.op, entry, drill.case), drill.asked)
    except (AcademicCoreError, ArithmeticError, ValueError):
        return None
    return row.value if row is not None else None


def _why(drill: Drill, mine: float, solved: P.Solved, row: P.Row) -> str:
    """Qué ha podido pasar, sin descubrir la solución: se repite la cuenta con el despiste y se mira si sale lo contestado."""
    good = row.value
    if _near(-mine, good):
        return SIGN
    if not mine:
        return "No sale cero."
    for g in drill.given:
        if g["unit"] and g["unit"] != g["own"]:
            raw = P.quantity(g["text"], "", "el dato")
            got = _other(drill, g, raw)
            if got is not None and _near(mine, got):
                return f"Parece que no has pasado {P.with_unit(g['text'], g['unit'])} a {g['own']}."
    for g in drill.given:
        if g["own"] == "°":
            angle = P.quantity(g["text"], "", "el dato")
            got = _other(drill, g, 90 - angle)
            if got is not None and _near(mine, got):
                return "Revisa el ángulo: parece que has cambiado el seno por el coseno."
            got = _other(drill, g, math.degrees(angle))
            if got is not None and _near(mine, got):
                return "Parece que tienes la calculadora en radianes."
    ratio = abs(mine / good)
    power = round(math.log10(ratio))
    if power and _near(ratio, 10.0**power):
        return f"Las cifras están bien, pero te has ido en un factor {P.shown(10.0 ** abs(power))}: revisa las unidades y los prefijos."
    for r in solved.rows:
        if r.key != drill.asked and r.value and not r.given and r.unit == row.unit and _near(mine, r.value, 0.005) and not _near(r.value, good, 0.02):
            return f"Eso es otra cosa del mismo problema: {r.name[:1].lower() + r.name[1:]}."
    for factor, name in ((2.0, "dos"), (0.5, "dos"), (math.pi, "π"), (1 / math.pi, "π"), (2 * math.pi, "2π"), (1 / (2 * math.pi), "2π")):
        if _near(ratio, factor):
            return f"Te {'sobra' if factor > 1 else 'falta'} un factor {name}: repasa la fórmula."
    if mine > 0 and good > 0 and _near(math.sqrt(mine), good):
        return "Te falta hacer la raíz cuadrada."
    if _near(mine, good, 0.05):
        return "Estás muy cerca: puede que hayas redondeado demasiado pronto."
    return "Ese no es el valor. Repasa qué ley une los datos con lo que se pide."


def _line(row: P.Row) -> str:
    return f"{row.name} = {P.with_unit(row.text, row.unit)}"


def answer(drill: Drill) -> list[dict]:
    return [{"tex": "", "text": _line(_solution(drill)[1])}]


def steps(drill: Drill) -> list[dict]:
    """El desarrollo del motor, con sus fórmulas."""
    out = []
    for s in _solution(drill)[0].steps:
        lines = [{"tex": t, "show": ""} for t in s["lines"]] or [{"tex": "", "show": s["after"]}]
        out.append({"title": s["title"], "lines": lines, "why": s["why"]})
    return out


def told(drill: Drill) -> list[str]:
    """La solución en texto, para el cuaderno: las ideas de las pistas y el resultado."""
    return [*drill.hints, said(drill)]


def said(drill: Drill) -> str:
    return answer(drill)[0]["text"]


def pack(drill: Drill) -> dict:
    """El ejercicio entero: si mañana cambian los enunciados, este sigue siendo el mismo."""
    return json.loads(json.dumps({"tema": drill.topic, "nivel": drill.level, "semilla": drill.seed, "enunciado": drill.ask, "escribe": drill.write, "pistas": drill.hints, "op": drill.op, "caso": drill.case, "entrada": drill.entry,
                                  "pide": drill.asked, "datos": drill.given}, ensure_ascii=False))


def unpack(kept: dict) -> Drill:
    return Drill(kept["tema"], kept["nivel"], kept["semilla"], kept["enunciado"], "", kept["escribe"], list(kept["pistas"]), "Física", kept["op"], kept["caso"], copy.deepcopy(kept["entrada"]), kept["pide"], list(kept["datos"]))


def digest(kept: dict) -> str:
    return hashlib.sha256(json.dumps([kept["enunciado"], kept["pide"]], ensure_ascii=False).encode()).hexdigest()


__all__ = ["CLOSE", "LEVELS", "SIGN", "TOPICS", "Drill", "Mark", "answer", "check", "digest", "make", "pack", "read", "said", "shown", "steps", "told", "unpack"]
