# SPDX-License-Identifier: MIT
"""Sucesos con letras cuando la fórmula de siempre no basta: tres o cuatro, datos que son un producto («P(A∩B|C) = P(A|C)·P(B|C)») o dichos con palabras.

Los datos y la pregunta se separan; si en los datos queda algo sin entender, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_P = r"[Pp]\s*\((?:[^()=]|\([^()]*\))*\)"
_NUM = r"\d+(?:[.,]\d+)?(?:\s*%|\s*/\s*\d+)?"
_FACT = re.compile(rf"({_P})\s*=\s*({_NUM}|{_P}(?:\s*[·*×]?\s*{_P})*)")
_LIST = r"[A-D](?:\s*,\s*[A-D])*\s+(?:y|e)\s+[A-D]"
_SAID = re.compile(rf"\b({_LIST})\s+(?:(?:son|siendo|sucesos)\s+)*(independientes|incompatibles|disjuntos)\b|\b(?:siendo|con|sucesos|dos|tres|son)\s+(?:sucesos\s+)?(independientes|incompatibles|disjuntos)\b|(?:^|[,;]\s*|(?<=\s\s))(independientes|incompatibles|disjuntos)\b")
_FILLER = (r"\b(?:sean?|los|las|el|la|de|del|que|se|sabe(?:mos)?|conocen?|conoce|sabiendo|siguiente|informacion|datos?|sucesos?|tres|dos|cuatro|cumplen?|verifican?|con|tal(?:es)?|tienen?|siendo|un|unos|experimento|aleatorio|probabilidades|"
           r"donde|y|e|si|son|en|cuales|dados?|dadas?|considera(?:mos|n)?|quienes|adem[aá]s|tambien|para)\b")
_ASK = re.compile(r"¿|\b(?:calcul|hall|determin|obten|encuentr|estudi|di\b|se pide|averigu|comprueb|justifi)\w*", re.IGNORECASE)
_ASKING = r"\b(?:calcul\w*|hall\w*|determin\w*|obten\w*|encuentr\w*|estudi\w*|di|diga|pide|averigu\w*|comprueb\w*|justifi\w*|razonadamente|respuesta|valor(?:es)?|independientes|no|o|a|b|c|d|cuanto|vale[n]?)\b"
_HAPPENS = r"\b(?:ocurr\w+|pas[ae]\w*|suced\w+|sucedi\w+|cumpl\w+|verifi\w+|ha|han|haya|hayan|ambos|a la vez|simultaneamente|que|se|el|los|suceso|sucesos)\b"


def _event(text: str) -> str | None:
    """«A y B ocurrieron» → «A∩B»; «no ocurra C» → «no C»; None si queda alguna palabra."""
    t = re.sub(r"\s+", " ", re.sub(_HAPPENS, " ", plain(text).replace("ni ", "no "))).strip(" .,?¿")
    keep = re.sub(r"\b([a-d])\b", lambda m: m[1].upper(), t)
    if m := re.fullmatch(r"no ([A-D]) (?:y )?no ([A-D])", keep):
        return f"no {m[1]}∩no {m[2]}"
    if not re.fullmatch(r"(?:no )?[A-D](?: ?(?:y|e|o|u|,|∩|∪) ?(?:no )?[A-D])*", keep) or re.match(r"no [A-D] ", keep) or re.search(r" (?:y|e|,|∩) .* (?:o|u|∪) | (?:o|u|∪) .* (?:y|e|,|∩) ", keep):
        return None
    return re.sub(r" ?(?:y|e|,|∩) ?", "∩", re.sub(r" ?(?:o|u|∪) ?", "∪", keep))


def _wanted(ask: str) -> list[str]:
    if named := re.findall(rf"{_P}", ask):
        other = plain(re.sub(_P, " ", ask))
        also = ["independientes"] if re.search(r"\bindependientes\b", other) else []
        if re.search(r"[a-zñ\d]", re.sub(_ASKING, " ", re.sub(_FILLER, " ", other))):      # «… y la probabilidad de que no ocurra ninguno»: hay otra pregunta
            return []
        return [re.sub(r"^[Pp]\s*\(|\)$", "", w).strip() for w in named] + also
    low = plain(ask)
    if re.search(r"\bindependientes\b", low):
        m = re.search(rf"({_LIST})", ask)
        return ["independientes " + re.sub(r"\s+(?:y|e)\s+", ", ", m[1])] if m else ["independientes"]
    m = re.search(r"probabilidad de (?P<a>.+?)(?:,? (?:sabiendo|dado|si|cuando)(?: que)? (?P<b>.+?))?\s*[.?]*\s*$", low)
    if not m:
        return []
    a, b = _event(m["a"]), _event(m["b"]) if m["b"] else ""
    return [] if a is None or b is None else [f"{a}|{b}" if b else a]


def events(g: dict) -> list[Guess]:
    t = g["all"]
    facts = list(_FACT.finditer(t))
    if len(facts) < 2:
        return []
    cut = next((m for m in _ASK.finditer(t) if m.start() >= facts[-1].end()), None)
    if cut is None:                                          # «P(A)=0,4 y P(B)=0,5, independientes. P(A∪B)»
        cut = next((m for m in re.finditer(rf"(?<=[.;,])\s*{_P}\s*[.?]?\s*$", t) if m.start() >= facts[-1].end()), None)
    tail = t[cut.start():] if cut else ""
    head = t[:cut.start()] if cut else t
    data = [re.sub(r"\s+", " ", f"{m[1]} = {m[2]}") for m in facts]
    names = sorted({c for m in facts for c in re.findall(r"\b[A-D]\b", m[0])})
    rest = _FACT.sub(" ", head)
    for m in _SAID.finditer(rest):
        who = m[1] or (" y ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "")
        data.append(f"{who} {m[2] or m[3] or m[4]}")
    rest = plain(re.sub(r"\b[A-D]\b", " ", _SAID.sub(" ", rest)))
    if re.search(r"[a-zñ\d=%]", re.sub(_FILLER, " ", rest)) or len(names) < 2 or set(re.findall(r"\b[A-Z]\b", re.sub(r"\bP\b", "", " ".join(data)))) - set(names):
        return []
    wanted = _wanted(tail)
    return [Guess("probabilidad", {"calculo": "sucesos", "datos": "; ".join(data), "pide": "; ".join(wanted)}, "Las probabilidades de varios sucesos, a partir de los datos que hay")] if wanted else []


_THREE = r"(?=.*p ?\([^()]*\bc\b)"
RULES = (
    (rf"(?P<all>(?:{_THREE}|(?=.*p ?\([^()]*\) ?= ?p ?\()|(?=.*\b(?:incompatibles|disjuntos)\b)).*p ?\(.*)", events),
)
#: con dos sucesos, solo si las formas de siempre no lo han leído
LATE = ((r"(?P<all>(?=.*p ?\(.*= ?\d).*\b(?:independientes|incompatibles|disjuntos|ocurr\w*)\b.*)", events),)

__all__ = ["LATE", "RULES", "events"]
