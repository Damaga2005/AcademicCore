# SPDX-License-Identifier: MIT
"""Programación lineal escrita en una frase: «minimiza 3y − x/2 con x ≤ 6, 3y ≥ 2 − 2x», «vértices de la región…», y el enunciado entero de un examen.

Las desigualdades se sacan de donde estén; la pregunta es lo que queda. La función puede venir con palabras («el triple de y menos la mitad de x»).
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, body

_NUM = r"\d+(?:\.\d+)?(?:/\d+)?"
_TERM = rf"(?:(?:{_NUM}(?:\s*[*·]\s*)?)?(?:\([^()<>=≤≥]*\)|(?<![a-z])[a-z](?![a-z(]))(?:\s*/\s*\d+)?|{_NUM})"
_FORM = rf"[-+]?\s*{_TERM}(?:\s*[-+]\s*{_TERM})*"
_END = r"(?!\w|\.\d|\s*[-+*·/^(<>≤≥=])"
_OP = r"(?:<=|>=|≤|≥|<|>|=)"
_INEQ = re.compile(rf"(?:(?P<w>[a-z]) ?(?:,| y| e) ?(?=[a-z] ?{_OP}))?(?P<i>{_FORM}(?:\s*{_OP}\s*{_FORM}){{1,2}}){_END}")
_TIMES = (("doble", "2"), ("triple", "3"), ("cuadruple", "4"), ("quintuple", "5"), ("mitad", "1/2"), ("tercera parte", "1/3"), ("cuarta parte", "1/4"), ("quinta parte", "1/5"))
_MAX = r"\b(?:maximi[cz]\w*|maxim[oa]s?|optimi[cz]\w*)\b"
_MIN = r"\b(?:minimi[cz]\w*|minim[oa]s?|optimi[cz]\w*)\b"
#: «optimiza» no dice cuál: se dan los dos
_REGION = r"\b(?:vertices?|region (?:factible|del plano)|recinto|region)\b"


def _worded(text: str) -> str:
    """«el triple de y menos la mitad de x» → «3*y - 1/2*x»."""
    t = plain(text)
    for word, k in _TIMES:
        t = re.sub(rf"\b(?:el |la )?{word} de (?:la |el )?([a-z])\b", rf"{k}*\1", t)
    t = re.sub(r"\bmas\b", "+", re.sub(r"\bmenos\b", "-", t))
    return re.sub(r"\s+", " ", t).strip()


def _clean(text: str) -> str:
    """Comas decimales como puntos, y «3 x» como «3x», sin tocar la «y» que une dos desigualdades."""
    t = re.sub(r"\s+", " ", plain(text).replace("−", "-"))
    t = re.sub(r"(?<=\d),(?=\d)", "." if ";" in t or ", " in t or re.search(r"\by\b [a-z\d(][^<>≤≥=,;]*[<>≤≥]", t) else "; ", t)
    t = re.sub(r"(?<=\d) (?=[a-z]\b(?!\s+[\da-z(]))", "", t)
    return re.sub(r"([-+*] ?\d+(?:\.\d+)?) (?=[a-z]\b(?! (?:[\d(]|\d*[a-z]\b)))", r"\1", t)


def _limits(text: str) -> tuple[list[str], str] | None:
    """(las desigualdades, lo demás); None si queda un signo sin leer o una desigualdad empieza a medias."""
    out, rest, last = [], "", 0
    for m in _INEQ.finditer(text):
        before = text[last:m.start()]
        if re.search(r"(?:[-+*·/^=<>≤≥(]|\d)\s*$", before):
            return None
        if m["w"]:
            sign = re.search(rf"{_OP}.*", m["i"])
            out.append(f"{m['w']} {sign[0]}" if sign else "")
        out.append(m["i"].strip())
        rest, last = rest + before + " ; ", m.end()
    rest += text[last:]
    return None if re.search(r"[<>≤≥=]", rest) else (out, rest)


def _goal(t: str) -> tuple[str, str]:
    """(la función objetivo, el texto sin ella): «f(x, y) = …» o lo que va detrás de «minimiza»."""
    ask = rf"(?:{_MAX}|{_MIN})(?: y (?:el )?(?:{_MAX}|{_MIN}))?"
    given = rf"(?:\b[a-z] ?\( ?[a-z] ?, ?[a-z] ?\) ?= ?|(?:{ask}|\bfuncion\b)[^<>≤≥=.;]*?\b[a-z] ?= ?)(?P<f>{_FORM}){_END}"
    plainly = rf"{ask} (?:el valor )?(?:de |del )?(?:la )?(?:funcion )?(?P<f>{_FORM}){_END}"
    times = "|".join(w for w, _k in _TIMES)
    piece = rf"(?:(?:el |la )?(?:{times}) de (?:la |el )?[a-z]\b|{_TERM})"
    worded = rf"{ask} (?:el valor de )?(?P<f>{piece}(?: (?:mas|menos) {piece})+)"
    for pattern in (given, worded, plainly):
        if m := re.search(pattern, t):
            return _worded(m["f"]), f"{t[:m.start()]} {re.sub(r'=.*', '', m[0][:m.start('f') - m.start()])} ; {t[m.end():]}"
    return "", t


def programming(g: dict) -> list[Guess]:
    t = _clean(g["all"])
    wanted = re.search(_MAX, t) or re.search(_MIN, t)
    goal, t = _goal(t) if wanted else ("", t)
    read = _limits(t)
    if not read or len(read[0]) < 2 or wanted and not goal:
        return []
    found, rest = read
    letters = {v for f in found for v in re.findall(r"[a-z]", f)}
    if len(letters) != 2 or wanted and not re.search(r"[a-z]", goal) or set(re.findall(r"[a-z]+", goal)) - letters or re.search(r"\b(?:integra|area|volumen|probabilidad|lagrange)\w*", rest):
        return []
    limits = "; ".join(f.replace("·", "*") for f in found)
    if not wanted:
        return [Guess("programacion_lineal", {"restricciones": limits}, "Una región con lados rectos y sus vértices")] if re.search(_REGION, rest) else []
    up, down = re.search(_MAX, rest), re.search(_MIN, rest)
    entry: dict[str, object] = {"objetivo": body(goal), "restricciones": limits}
    if bool(up) != bool(down):
        entry["pide"] = "maximo" if up else "minimo"
    if re.search(r"\benter[oa]s?\b", rest):
        entry["enteros"] = True
    return [Guess("programacion_lineal", entry, "Programación lineal: la región, sus vértices y dónde la función vale más o menos")]


RULES = ((r"(?P<all>(?=.*[<>≤≥])(?=.*(?:maxim|minim|vertices?\b|region|recinto|optimi)).*)", programming),)

__all__ = ["RULES", "programming"]
