# SPDX-License-Identifier: MIT
"""Una segunda lectura del enunciado, hecha por un modelo de lenguaje que corre en este equipo.

Sirve para dos cosas: leer lo que las reglas de ``physics_phrases`` no entienden y comprobar por otro camino lo que sí entienden.

El modelo **no calcula ni escribe ningún número**. Elige dos veces de una lista cerrada: de qué tema es el problema (entre los que tienen sitio para todas
las cantidades del enunciado) y qué variable es cada cantidad. Las cantidades las saca ``physics_detect.amounts`` y la cuenta la hace el motor, que la rechaza
si los datos no bastan o no casan entre sí. Además lee dos veces, con las listas en orden contrario, y si no coincide consigo mismo no dice nada. Aun así puede
equivocarse: lo que devuelve es una propuesta, no una respuesta comprobada.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.physics_phrases import assumed, tidied
from academic_core.application.physics_terms import BY_TOPIC, term
from academic_core.application.statement_text import whole_amounts
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.formulas_por_tema import Letra, temas
from academic_core.domain.circuits.physics.unidades import convertir

#: (instrucciones, mensaje, esquema JSON) → el objeto elegido. Lo pone la infraestructura.
Choose = Callable[[str, str, dict], dict]

#: temas entre los que se le deja elegir
MENU = 14
#: las dos lecturas dicen lo mismo si los resultados distan menos de esto (cada una con su redondeo de g, c o h)
ALIKE = 5e-3
_NONE, _NOWHERE, _OTHER = "ninguno", "no es de este tema", "otra cosa"
_G, _EARTH = "gravedad_m_s2", (9.8, "la gravedad en la Tierra")
_PICKS = ("Eres quien reconoce de qué tema es un problema de física de instituto. No resuelvas nada ni hagas cuentas. Elige el tema cuya situación es la del problema y que tiene como "
          "variable lo que se pregunta. Si ninguno describe esa situación o hay más de un tramo, objeto o paso que el tema no contempla, elige «ninguno».")
_PLACES = "Eres quien pone cada dato de un problema de física en su variable. No resuelvas nada ni hagas cuentas."
_PER_SECOND = re.compile(r"\b(\d+(?:[.,]\d+)?|una|dos|tres|cuatro|cinco|seis|diez) (?:vez|veces) (?:por|cada|al) segundo")
_SAID = {"una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "diez": "10"}


@dataclass(frozen=True)
class Second:
    """Lo que dice la segunda lectura de la primera."""
    state: str                                              # «same», «other» o «none»
    reading: D.Reading | None = None
    value: str = ""                                         # lo que le sale, con su unidad


def _fits(a: D.Amount, v: Letra) -> float | None:
    try:
        return D._fits(a, v.unidad, v.clave)
    except ValidationError:
        return None


def fits_all(rows: list[list[int]]) -> bool:
    """Cada fila, los sitios donde cabe una cantidad: ¿hay uno distinto para cada una?"""
    taken: dict[int, int] = {}

    def place(i: int, seen: set[int]) -> bool:
        for j in rows[i]:
            if j not in seen:
                seen.add(j)
                if j not in taken or place(taken[j], seen):
                    taken[j] = i
                    return True
        return False
    return all(place(i, set()) for i in range(len(rows)))


def _room(found: list[D.Amount], letters: tuple[Letra, ...]) -> bool:
    return fits_all([[i for i, v in enumerate(letters) if _fits(a, v) is not None] for a in found])


def roots(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z]{4,}", D.fold(text))}


def menu(text: str, found: list[D.Amount]) -> list[str]:
    """Los temas con sitio para todas las cantidades, primero los que comparten palabras con el enunciado."""
    words, scored = roots(text), []
    for name, topic in temas().items():
        if _room(found, topic.letras):
            own = roots(topic.titulo + " " + " ".join(v.nombre for v in topic.letras))
            scored.append((-len(words & own) / (1 + len(own)) ** 0.5, len(topic.letras), name))
    return [name for *_rest, name in sorted(scored)[:MENU]]


def _pick(choose: Choose, text: str, names: list[str]) -> str:
    rows = "\n".join(f"- {n}: {temas()[n].titulo}. Variables: {', '.join(v.nombre.lower() for v in temas()[n].letras)}" for n in names)
    schema = {"type": "object", "properties": {"se_pregunta": {"type": "string", "maxLength": 120}, "tema": {"enum": [*names, _NONE]}}, "required": ["se_pregunta", "tema"]}
    got = choose(_PICKS, f"Problema: {text}\n\nTemas:\n{rows}\n- {_NONE}: ninguno de los anteriores describe este problema\n\nPrimero di en pocas palabras qué se pregunta y luego el tema.", schema).get("tema")
    return got if got in names else ""


def _place(choose: Choose, text: str, name: str, found: list[D.Amount], turn=iter) -> tuple[dict[str, D.Amount], list[str], str] | None:
    """(clave → cantidad, claves que valen cero, clave que se pide), o ``None`` si algo no tiene sitio."""
    topic = temas()[name]
    by_name = {v.nombre: v for v in turn(topic.letras)}
    still = [v.nombre for v in turn(topic.letras) if v.signo in ("-", "0")]
    fields = {f"dato_{i}": {"enum": [n for n, v in by_name.items() if _fits(a, v) is not None] + [_NOWHERE]} for i, a in enumerate(found, 1)}
    fields |= {"valen_cero": {"type": "array", "items": {"enum": still or ["ninguna"]}, "maxItems": 2}, "se_pide": {"enum": [*by_name, _OTHER]}}
    rows = "\n".join(f"- {n} ({v.unidad or 'sin unidad'})" for n, v in by_name.items())
    data = "\n".join(f"- dato_{i}: {a.text}" for i, a in enumerate(found, 1))
    got = choose(_PLACES, f"Problema: {text}\n\nTema: {topic.titulo}.\nVariables:\n{rows}\n\nDatos del problema, en orden:\n{data}\n\nDi qué variable es cada dato; en «valen_cero», solo las que el enunciado dice que "
                 "son cero (parte del reposo, se detiene, se deja caer, está parado); y en «se_pide», la variable que pregunta.", {"type": "object", "properties": fields, "required": list(fields)})
    asked, placed = by_name.get(got.get("se_pide")), {}
    for i, a in enumerate(found, 1):
        v = by_name.get(got.get(f"dato_{i}"))
        if v is None or v.clave in placed or _fits(a, v) is None:
            return None
        placed[v.clave] = a
    if asked is None or asked.clave in placed:
        return None
    zeros = got.get("valen_cero")
    keys = [by_name[n].clave for n in zeros if n in still] if isinstance(zeros, list) else []
    return placed, [k for k in dict.fromkeys(keys) if k not in placed and k != asked.clave], asked.clave


def _solves(entry: dict, name: str) -> bool:
    try:
        return any(r.key == entry["pide"] and r.value is not None for r in P.solve(BY_TOPIC, entry, name).rows)
    except ValidationError:                                 # los datos no bastan o no casan entre sí
        return False


def read(choose: Choose, text: str, flip: bool = False) -> D.Reading | None:
    """Lo que el modelo entiende, ya aceptado por el motor; ``None`` si no lo entiende o no sale nada. ``flip``: con las listas al revés."""
    turn = reversed if flip else iter
    text = _PER_SECOND.sub(lambda m: f"{_SAID.get(m[1], m[1])} Hz", tidied(whole_amounts(re.sub(r"\s+", " ", text).strip())))
    found = D.amounts(text)
    names = list(turn(menu(text, found))) if found else []
    if not names or not (name := _pick(choose, text, names)) or (got := _place(choose, text, name, found, turn)) is None:
        return None
    placed, zeros, asked = got
    topic = temas()[name]
    letters = {v.clave: v for v in topic.letras}
    known = {k: v for k, v in assumed(name, text).items() if k not in placed and k not in zeros and k != asked}
    if _G in letters and _G not in placed and asked != _G:
        known.setdefault(_G, _EARTH)
    data = {k: _fits(a, letters[k]) for k, a in placed.items()}
    for still in [zeros, *([k] for k in zeros)] if len(zeros) > 1 else [zeros]:       # si dice que se anulan dos y no casa, cada una por su lado
        for more in ({}, known) if known else ({},):
            entry = {"tema": name, **{v.clave: None for v in topic.letras}, **data, **{k: 0.0 for k in still}, **{k: x for k, (x, _why) in more.items()}, "pide": asked}
            if _solves(entry, name):
                taken = [D.Taken(k, letters[k].nombre, a.text, data[k], True) for k, a in placed.items()]
                taken += [D.Taken(k, letters[k].nombre, "según el enunciado, vale cero", 0.0) for k in still] + [D.Taken(k, letters[k].nombre, why, x) for k, (x, why) in more.items()]
                return D.Reading(BY_TOPIC, name, "", entry, tuple(taken))
    return None


def result(reading: D.Reading) -> tuple[float, str, str] | None:
    """(valor, unidad, cómo se escribe) de lo primero que pide un tema."""
    try:
        rows = P.solve(reading.op, reading.entry, reading.case).rows
    except ValidationError:
        return None
    row = next((r for r in rows if r.key == str(reading.entry.get("pide", "")).split(",")[0]), None)
    return None if row is None or row.value is None else (row.value, row.unit, P.with_unit(row.text, row.unit))


def said(reading: D.Reading) -> tuple[str, str]:
    """(tema, qué se pide), como los llama la app."""
    topic = temas()[reading.case]
    asked = next(v.nombre for v in topic.letras if v.clave == reading.entry["pide"])
    return topic.titulo, asked[:1].lower() + asked[1:]


def _alike(a: tuple[float, str], b: tuple[float, str]) -> bool:
    (x, u), (y, w) = a, b
    if u != w:                                              # 19,6 m no son 19,6 m/s
        x = convertir(x, u, w) if u and w else None
    return x is not None and abs(x - y) <= ALIKE * max(abs(x), abs(y))


def agreed(choose: Choose, text: str) -> D.Reading | None:
    """Lo que lee dos veces igual, la segunda con las listas al revés: cuando duda, elige según el orden, y así se nota."""
    one = read(choose, text)
    if one is None or (got := result(one)) is None or (other := read(choose, text, flip=True)) is None:
        return None
    return one if (again := result(other)) and _alike(got[:2], again[:2]) else None


def second(choose: Choose, text: str, first: D.Reading) -> Second:
    """Lee el enunciado sin mirar la primera lectura y compara los resultados. Solo dice que no coinciden si lo lee dos veces igual."""
    if first.back:
        own = term(first.back.path, first.op).unit
        mine = [(v, own) for v in first.back.found]
    else:
        try:
            rows = P.solve(first.op, first.entry, first.case).rows
        except ValidationError:
            return Second("none")
        asked = str(first.entry.get("pide", "")).split(",") if first.op == BY_TOPIC else ()
        mine = [(r.value, r.unit) for r in rows if r.value is not None and not r.given and (not asked or r.key in asked)]
    before = None
    for flip in (False, True):
        other = read(choose, text, flip)
        got = result(other) if other else None
        if got and any(_alike(m, got[:2]) for m in mine):
            return Second("same", other, got[2])
        if got is None or before and not _alike(before, got[:2]):
            return Second("none")
        before = got[:2]
    return Second("other", other, got[2])


__all__ = ["Choose", "Second", "agreed", "fits_all", "menu", "read", "result", "roots", "said", "second"]
