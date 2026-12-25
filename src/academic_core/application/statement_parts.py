# SPDX-License-Identifier: MIT
"""Un ejercicio pegado entero, con sus apartados a), b), c): cada apartado con lo que es común a todos."""

from __future__ import annotations

import re
from dataclasses import dataclass

_MARK = re.compile(r"(?:(?<=^)|(?<=[\s:;.]))\(?(?P<k>[a-hA-H]|[1-8])\s?(?:\)|\.-)\s*(?=\S)")
_TAIL = re.compile(r"(?:(?<=^)|(?<=[\s.;]))(?:Datos?|DATOS?|Constantes)\s*:")
#: «como en el apartado b)» nombra un apartado, no lo empieza
_NAMED = re.compile(r"(?:apartados?|\bdel?|\ben(?: el)?|caso|pregunta)\s*$", re.I)


@dataclass(frozen=True)
class Part:
    label: str                                              # «a»
    asks: str                                               # lo que dice solo ese apartado
    text: str                                               # el enunciado entero, como si solo tuviera ese apartado


def parts(text: str) -> tuple[Part, ...]:
    """Los apartados, en orden, o nada si no hay al menos dos seguidos desde el primero (a, b… o 1, 2…)."""
    text = re.sub(r"\s+", " ", text).strip()
    marks: list[re.Match] = []
    for m in _MARK.finditer(text):
        k, before = m["k"].lower(), text[:m.start()]
        if _NAMED.search(before[-14:]) or before.count("(") > before.count(")"):       # el punto «(b, a)» no es un apartado
            continue
        if k in "a1" and not marks or marks and ord(k) == ord(marks[-1]["k"].lower()) + 1:
            marks.append(m)
    if len(marks) < 2:
        return ()
    common = text[:marks[0].start()].strip()
    ends = [m.start() for m in marks[1:]] + [len(text)]
    said = [text[m.end():e].strip() for m, e in zip(marks, ends, strict=True)]
    tail = ""
    if t := _TAIL.search(said[-1]):                         # los datos del final son de todos
        said[-1], tail = said[-1][:t.start()].strip(), said[-1][t.start():]
    if not all(said):
        return ()
    return tuple(Part(m["k"].lower(), s, " ".join(p for p in (common, s, tail) if p)) for m, s in zip(marks, said, strict=True))


__all__ = ["Part", "parts"]
