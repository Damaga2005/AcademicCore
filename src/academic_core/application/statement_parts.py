# SPDX-License-Identifier: MIT
"""Un ejercicio pegado entero, con sus apartados a), b), c): cada apartado con lo que es común a todos."""

from __future__ import annotations

import re
from dataclasses import dataclass

_ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii")
_ROMAN_IDX = {r: idx for idx, r in enumerate(_ROMAN)}

_MARK = re.compile(
    r"(?:(?<=^)|(?<=[\s:;.]))"
    r"(?:(?:apartado|apartat|parte|part)\s+)?"
    r"\(?(?P<k>xii|xi|ix|viii|vii|vi|iv|iii|ii|[a-zA-Z]|[1-9]\d?)\s?"
    r"(?P<sep>\)|\.-|:)\s*(?=\S)",
    re.I,
)
_TAIL = re.compile(r"(?:(?<=^)|(?<=[\s.;]))(?:Datos?|DATOS?|Constantes)\s*:")
#: «como en el apartado b)» nombra un apartado, no lo empieza
_NAMED = re.compile(r"(?:apartados?|\bdel?|\ben(?: el)?|caso|pregunta|resultado|valor)\s*$", re.I)
#: Evitar que un número en una fórmula («+ 1. a)») se tome como apartado «1.»
_MATH_OP_BEFORE = re.compile(r"[\+\-\*/=^]\s*$")


@dataclass(frozen=True)
class Part:
    label: str                                              # «a», «1», «i»
    asks: str                                               # lo que dice solo ese apartado
    text: str                                               # el enunciado entero, como si solo tuviera ese apartado


def _collect_sequence(text: str, kind: str) -> list[re.Match]:
    marks: list[re.Match] = []
    for m in _MARK.finditer(text):
        k, before = m["k"].lower(), text[:m.start()]
        if m["sep"] == ":" and not re.match(r"(?:apartado|apartat|parte|part)\s+", m.group(0), re.I):
            continue
        if m["sep"] == "." and _MATH_OP_BEFORE.search(before):
            continue
        if _NAMED.search(before[-18:]) or before.count("(") > before.count(")"):
            continue
        if not marks:
            if (kind == "alpha" and k == "a") or (kind == "num" and k == "1") or (kind == "roman" and k == "i"):
                marks.append(m)
        else:
            prev_k = marks[-1]["k"].lower()
            if kind == "alpha" and len(k) == 1 and k.isalpha() and ord(k) == ord(prev_k) + 1:
                marks.append(m)
            elif kind == "num" and k.isdigit() and int(k) == int(prev_k) + 1:
                marks.append(m)
            elif kind == "roman" and k in _ROMAN_IDX and _ROMAN_IDX[k] == _ROMAN_IDX[prev_k] + 1:
                marks.append(m)
    return marks


def parts(text: str) -> tuple[Part, ...]:
    """Los apartados, en orden (a..z, 1..99 o i..xii), o nada si no hay al menos dos seguidos."""
    text = re.sub(r"\s+", " ", text).strip()
    candidates = [_collect_sequence(text, k) for k in ("alpha", "num", "roman")]
    valid = [c for c in candidates if len(c) >= 2]
    if not valid:
        return ()
    # Elegir la secuencia más larga (en empate, la que empiece antes)
    marks = max(valid, key=lambda c: (len(c), -c[0].start()))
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
