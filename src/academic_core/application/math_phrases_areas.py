# SPDX-License-Identifier: MIT
"""Las áreas como las escribe un examen: «área del recinto delimitado por la gráfica de y = x², el eje de abscisas y las rectas x = 1 y x = 3»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, body, letters, readable

_AXIS = r"(?:el )?eje (?:de (?:las )?)?(?:abscisas?|ox|x|horizontal)\b"
_LINE = r"(?:las? )?(?:rectas? )?(?:verticales )?(?:de ecuacion(?:es)? )?x\s*=\s*"
_END = r"[^\s,=]+(?:\s*[-+*/]\s*[^\s,=]+)*?"
#: las palabras que solo sitúan: «del recinto delimitado por la gráfica de la función»
_FILLER = r"(?:(?:de|del|la|el|las|los|un|una|entre|bajo|por|que|hay|encierran?|recinto|region|superficie|plano|plana|finita|acotad[oa]|delimitad[oa]|limitad[oa]|encerrad[oa]|comprendid[oa]|determinad[oa]|formad[oa]|graficas?|curvas?|funcion(?:es)?|parabolas?|rectas?)\s+)*"
_LIMITS = (
    rf"\s*,?\s*(?:entre|desde|de|para x (?:entre|de|desde)|en (?:el )?(?:intervalo )?)\s*(?:los puntos )?(?:{_LINE})?[\[(]?(?P<a>{_END})\s*(?:,|\by\b|\be\b|\bhasta\b|\ba\b)\s*(?:{_LINE})?(?P<b>{_END})[\])]?\s*$",
    rf"\s*(?:,|\by\b|\be\b)?\s*(?:,\s*)?(?:y\s+)?(?:por\s+)?{_LINE}(?P<a>{_END})\s*(?:,|\by\b|\be\b)\s*(?:{_LINE})(?P<b>{_END})\s*$",
)


def _area(g: dict) -> list[Guess]:
    text = g["t"].strip(" .?¿")
    ends: tuple[str, str] | None = None
    for pattern in _LIMITS:
        if m := re.search(pattern, plain(text)):
            ends = text[m.start("a"):m.end("a")], text[m.start("b"):m.end("b")]
            text = text[:m.start()]
            break
    pieces = []
    for piece in re.split(r"\s*,\s*(?:(?:y|e)\s+)?|\s+(?:y|e)\s+(?!=)(?=\S)", text):
        low = plain(piece)
        if re.fullmatch(rf"(?:con |por )?{_AXIS}", low):
            pieces.append("0")
            continue
        piece = piece[re.match(_FILLER, low + " ").end():].strip() if low else ""
        if not piece:
            return []
        pieces.append(body(piece))
    curves = [p for p in pieces if p != "0"]
    if not 1 <= len(curves) <= 2 or len(pieces) > 2 or any("=" in c or not readable(c) or set(letters(c)) - {"x", *"abkmn"} for c in curves):
        return []
    if len(pieces) == 1 and not ends:                       # una curva sola no encierra nada
        return []
    entry: dict[str, object] = {"tipo": "area", "f": pieces[0], "g": pieces[1] if len(pieces) == 2 else "0"}
    if pieces[0] == "0":
        entry |= {"f": pieces[1], "g": "0"}
    why = "El área entre una curva y el eje" if entry["g"] == "0" else "El área entre dos curvas"
    if ends:
        return [Guess("aplicacion_integral", entry | {"a": ends[0], "b": ends[1]}, why)]
    return [Guess("aplicacion_integral", entry, f"{why}, entre los puntos donde se cortan")]


RULES = ((r"(?:calcula |halla |encuentra |determina )?(?:el )?area\s+(?P<t>.+)", _area),)

__all__ = ["RULES"]
