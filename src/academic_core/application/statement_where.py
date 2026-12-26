# SPDX-License-Identifier: MIT
"""Dónde se resuelve un enunciado escrito en el buscador general: en Física, en Matemáticas, en Circuitos o en el laboratorio que toque.

Solo cuenta lo que se ha leído entero: si faltan datos o sobran, no se ofrece, porque al abrirlo no saldría la respuesta.
"""

from __future__ import annotations

import re

from academic_core.application.palette import SOLVE, Entry
from academic_core.application.statement_labs import found

NOTE = "Resolver lo que has escrito · "


def _physics(text: str) -> Entry | None:
    from academic_core.application import physics_catalog as K
    from academic_core.application import physics_desk as P
    from academic_core.application.physics_detect import detect
    r = next(iter(detect(text)), None)
    if r is None or r.missing or r.spare:
        return None
    case = dict(P.casos(r.op)).get(r.case, "")
    name = K.TITLES[r.op]
    title = case if r.op == "despeje_de_formulas" and case else f"{name}: {case[:1].lower() + case[1:]}" if case else name
    return Entry(SOLVE, title, NOTE + "Física", f"do:learn/physics|say|{text}", "enunciado")


def _maths(text: str) -> Entry | None:
    from academic_core.application.math_detect import detect
    g = next(iter(detect(text)), None)
    return Entry(SOLVE, g.why, NOTE + "Matemáticas", f"do:learn/math|say|{text}", "enunciado") if g else None


def _circuits(text: str) -> Entry | None:
    from academic_core.application.physics_networks import is_circuit
    return Entry(SOLVE, "Un circuito, con su dibujo y sus pasos", NOTE + "Circuitos", f"do:engineering/circuits|say|{text}", "enunciado") if is_circuit(text) else None


def where(text: str) -> list[Entry]:
    """Las pantallas que saben resolver ``text``; ninguna si no trae ni un número ni una cuenta."""
    text = " ".join(text.split())
    if len(text) < 3 or not re.search(r"\d|[=^+*/∫√()⊕]|\b(?:AND|OR|XOR|NOT|NAND|NOR|XNOR)\b|\b[A-F]{2,}\b", text):
        return []
    own = list(found(text))
    said = [e for look in (_physics, _maths, _circuits) if (e := look(text))]
    if any(e.note == NOTE + "Matemáticas" for e in said):          # un cambio de base que Matemáticas ya lee, con sus pasos
        own = [e for e in own if not e.go.startswith('tell:digital|["bases"')]
    # «F = A·B» también se puede leer como una ecuación: primero, la pantalla que es suya
    return [*own, *(e for e in said if not (own and e.title == "Una ecuación"))]


def elsewhere(text: str, here: str) -> dict:
    """Para la pantalla ``here`` que no lo entiende: el primer laboratorio que sí, o ``{}``."""
    e = next((e for e in where(text) if e.note != NOTE + here), None)
    return {"lab": e.note.removeprefix(NOTE), "title": e.title[:1].lower() + e.title[1:], "go": e.go} if e else {}


__all__ = ["elsewhere", "where"]
