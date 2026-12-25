# SPDX-License-Identifier: MIT
"""Cuántos múltiplos hay entre dos números, algo que pasa (o no) varios días seguidos, y tirar hasta que sale."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_chance import _K, _int

_P = r"\d+(?:[.,/]\d+)?(?: ?(?:%|por ciento))?"


def _p(x: str) -> Fraction | None:
    percent = "%" in x or "por ciento" in x
    v = Fraction(re.sub(r" ?(?:%|por ciento)", "", x).replace(",", "."))
    v = v / 100 if percent else v
    return v if 0 < v < 1 else None


def _multiples(t: str) -> list[Guess]:
    m = re.fullmatch(r"(?:cuantos (?:numeros )?)?(?:multiplos de|(?:numeros )?divisibles (?:por|entre)) (?P<d>\d+)(?: hay| existen| son)?(?: (?:entre(?: el)? (?P<a>\d+) y(?: el)? (?P<b>\d+)|(?P<w>menores que|hasta(?: el)?) (?P<c>\d+)|(?P<n>de (?P<k>dos|tres|cuatro|cinco) cifras)))(?: hay)?", t)
    if not m or not (d := int(m["d"])) or not t.startswith("cuantos"):
        return []
    if m["n"]:
        k = _int(m["k"])
        a, b = 10 ** (k - 1), 10 ** k - 1
    else:
        a, b = (int(m["a"]), int(m["b"])) if m["a"] else (1, int(m["c"]) - ("menores" in m["w"]))
    if a > b or a < 1:
        return []
    return [Guess("simplificar", f"floor({b}/{d}) - floor({a - 1}/{d})", f"Los múltiplos de {d} hasta {b}, menos los que hay antes de {a}; {a} y {b} entran en la cuenta si lo son")]


def _in_a_row(t: str) -> list[Guess]:
    """«La probabilidad de que llueva es 0,3. ¿Y de que no llueva en 3 días seguidos?»: días independientes."""
    m = re.search(rf"\bprobabilidad de que (?P<what>[a-zñ ]+?) (?:un dia (?:cualquiera )?)?(?:es|sea)(?: de| del)? (?P<p>{_P})\s*[.,;]? ?¿?(?:cual es (?:la )?|calcula (?:la )?|halla (?:la )?|que )?(?:probabilidad (?:hay )?)?(?:de )?que (?P<no>no )?(?P<again>[a-zñ ]+?) (?:en |durante |los )?(?P<n>{_K}) (?P<unit>dias|veces|partidos|tiros|intentos|semanas|noches)(?: seguid[oa]s| consecutiv[oa]s)", t)
    if not m or t[m.end():].strip(" ?.") or (p := _p(m["p"])) is None or "no " in m["what"] + " " or m["what"].split()[0][:4] != m["again"].split()[0][:4]:
        return []
    n = _int(m["n"])
    q = 1 - p if m["no"] else p
    return [Guess("variable_aleatoria", {"dist": "binomial", "parametros": {"n": n, "p": str(q)}, "suceso": f"P(X={n})"}, f"Se supone que lo que pasa cada vez no depende de las demás: {q} multiplicado {n} veces")] if 2 <= n <= 1000 else []


_ORDER = {"primera": 1, "segunda": 2, "tercera": 3, "cuarta": 4, "quinta": 5, "sexta": 6, "septima": 7, "octava": 8, "novena": 9, "decima": 10}


def _until(t: str) -> list[Guess]:
    """«Se lanza un dado hasta que sale un 6. ¿Probabilidad de necesitar más de 3 tiradas?»: una geométrica."""
    m = re.search(rf"(?:\b(?:lanza|tira|lanzamos|tiramos)\w* )?(?:un |una )?\b(?P<w>moneda|dado)(?: (?!hasta)\w+){{0,3}}?(?: al aire)? hasta (?:que (?:sale|salga|sea|aparece|aparezca)|sacar|obtener|conseguir) (?:(?:la )?primera )?(?:un |una )?(?P<x>cara|cruz|par|impar|[1-6]|uno|dos|tres|cuatro|cinco|seis)\b", t)
    if not m or (m["w"] == "moneda") != (m["x"] in ("cara", "cruz")):
        return []
    p = "1/2" if m["x"] in ("cara", "cruz", "par", "impar") else "1/6"
    rest = t[m.end():]
    if not re.search(r"\bprobabilidad\b", rest) and not re.search(r"\bcuantas (?:tiradas|veces|lanzamientos)\b.*\b(?:media|esper|promedio)", rest):
        return []
    entry: dict = {"dist": "geometrica", "parametros": {"p": p}}
    if "probabilidad" in rest:
        if q := re.search(r"\ben (?:la|el) (primera|segunda|tercera|cuarta|quinta|sexta|septima|octava|novena|decima)\b", rest):
            event = f"X={_ORDER[q[1]]}"
        elif q := re.search(rf"\b(mas de|menos de|como mucho|como maximo|al menos|como minimo|exactamente|en) (?:en )?({_K}) (?:tiradas|veces|lanzamientos|intentos)\b", rest):
            event = "X" + {"mas de": ">", "menos de": "<", "como mucho": "<=", "como maximo": "<=", "al menos": ">=", "como minimo": ">=", "exactamente": "=", "en": "="}[q[1]] + str(_int(q[2]))
        else:
            return []
        entry["suceso"] = f"P({event})"
    return [Guess("variable_aleatoria", entry, f"Las tiradas hasta que sale: una geométrica con p = {p}; X cuenta también la última")]


READERS = (_multiples, _in_a_row, _until)

__all__ = ["READERS"]
