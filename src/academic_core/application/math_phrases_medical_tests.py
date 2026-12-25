# SPDX-License-Identifier: MIT
"""«El 1 % de la población tiene una enfermedad; el test da positivo en el 99 % de los enfermos y en el 5 % de los sanos…».

Aquí solo se dice un grupo, el de los enfermos, y el otro es el resto. Se leen tres porcentajes: cuántos hay enfermos y qué hace el test con unos y con otros,
también dicho con «sensibilidad», «especificidad», «falso positivo» y «falso negativo». Si sobra o falta un número, o una frase no se sabe de quién habla, no se propone nada.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_tree import _share, _tree

_PC = r"(\d+(?:[.,]\d+)?)\s*(?:%|por ciento)"
_ILL = r"enferm[oa]s?|infectad[oa]s?|contagiad[oa]s?"
_HAS = r"(?:tien|ten|padec|padezc|sufr)\w*"
_THING = r"(?:(?:la|esa|esta|dicha|una|el|ese|este)\s+)?(?:enfermedad|virus|infeccion|dolencia)"
_HEALTHY = re.compile(rf"\bsan[oa]s?\b|\b(?:sin|no (?:la |lo )?{_HAS}) {_THING}\b|\bno (?:la|lo) {_HAS}\b|\bno (?:(?:est[ae]n?|estar) )?(?:{_ILL})\b|\bno enferm[oa]s?\b")
_SICK = re.compile(rf"\b(?:{_ILL})\b|\b(?:con|{_HAS}) {_THING}\b|\b(?:la|lo) {_HAS}\b|\b{_HAS}la\b")
_NAMED = ((r"\bfals[oa]s? positiv[oa]s?\b", False, True), (r"\bfals[oa]s? negativ[oa]s?\b", True, False), (r"\bsensibilidad\b", True, True), (r"\bespecificidad\b", False, False))
_RIGHT = r"\b(?:aciert|acert|detect|diagnostica (?:bien|correctamente)|identific)\w*"


def _who(text: str) -> bool | None:
    """Si habla de los enfermos (True) o de los sanos (False); None si de nadie o de los dos."""
    healthy = bool(_HEALTHY.search(text))
    sick = bool(_SICK.search(_HEALTHY.sub(" ", text)))
    return sick if healthy != sick else None


def _result(text: str) -> bool | None:
    plus, minus = bool(re.search(r"\bpositiv[oa]s?\b", text)), bool(re.search(r"\bnegativ[oa]s?\b", text))
    return plus if plus != minus else None


def medical_test(t: str) -> list[Guess]:
    marks = list(re.finditer(_PC, t))
    if len(marks) != 3 or len(re.findall(r"\d+(?:[.,]\d+)?", t)) != 3 or not re.search(r"\b(?:test|prueba|analisis|diagnostico)\b", t):
        return []
    clauses, start = [], 0
    for i, m in enumerate(marks):
        after = t[m.end():marks[i + 1].start() if i + 1 < 3 else len(t)]
        stop = re.search(r"[.;,](?=\s)|\s(?:y|mientras que|pero)\s", after)
        if i == 2 and not stop:
            return []
        cut = m.end() + (stop.start() if stop else len(after))
        clauses.append(t[start:m.start()] + " " + t[m.end():cut])
        start = cut
    tail = t[start:]
    if not re.search(rf"\b(?:{_ILL}|enfermedad|virus|infeccion|dolencia)\b", clauses[0]) or _HEALTHY.search(clauses[0]) or re.search(r"positiv|negativ|test|sensibilidad|especificidad", clauses[0]):
        return []
    ill = _share(marks[0][1])
    positive: dict[bool, Fraction] = {}
    said: bool | str | None = None
    for m, text in zip(marks[1:], clauses[1:]):
        p = _share(m[1])
        name = next((x for x in _NAMED if re.search(x[0], text)), None)
        if name:
            who, plus = name[1], name[2]
            if (other := _who(text)) is not None and other != who:
                return []
        else:
            who, own = _who(text), _result(text)
            said = own if own is not None else "right" if re.search(_RIGHT, text) else said
            if who is None or said is None:
                return []
            plus = who if said == "right" else bool(said)
        if who in positive or not 0 <= p <= 1:
            return []
        positive[who] = p if plus else 1 - p
    asked = _asked(tail)
    if asked is None or len(positive) != 2 or not 0 < ill < 1:
        return []
    return _tree({"enfermo": ill, "sano": 1 - ill}, {"enfermo": positive[True], "sano": positive[False]}, "da positivo", "da negativo", asked)


def _asked(tail: str) -> tuple[str, str, bool] | None:
    m = re.search(r"\bprobabilidad (?:de |hay de )", tail)
    if not m or len(re.findall(r"\bprobabilidad\b", tail)) != 1:
        return None
    before, after = tail[:m.start()], tail[m.end():]
    cut = re.search(r"\s(?:si|sabiendo que|dado que|habiendo|cuando)\s", after)
    what, given = (after[:cut.start()], after[cut.start():]) if cut else (after, before if re.search(r"\b(?:si|sabiendo|da|ha dado|sale)\b", before) else "")
    who, result = _who(what), _result(what)
    given_who, given_result = _who(given), _result(given)
    if who is not None and result is None and given_result is not None and given_who is None:
        return "grupo", "enfermo" if who else "sano", given_result
    if who is None and result is not None and given_result is None:
        return ("total", "", result) if given_who is None else ("dentro", "enfermo" if given_who else "sano", result)
    return ("ambas", "enfermo" if who else "sano", result) if who is not None and result is not None and not given.strip(" .,¿?") else None


__all__ = ["medical_test"]
