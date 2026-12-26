# SPDX-License-Identifier: MIT
"""Probabilidad total y Bayes con dos o más grupos contados frase a frase.

«El 3 % tiene un defecto grave, el 7 % un defecto leve y el resto ninguno. Si es grave, el test da positivo el 98 % de las veces; si es
leve, el 80 %…». Primero van los porcentajes de cada grupo (suman 100 o hay «resto»); después, uno por grupo, lo que pasa dentro de él.
Cada grupo se reconoce por las palabras que los demás no tienen; el que no tiene ninguna es el del «no», «sin» o «ninguno».
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_tree import _asked, _same, _sense, _share, _tree
from academic_core.application.math_phrases_words import ASK, content, stem

_PC = r"(\d+(?:[.,]\d+)?)\s*(?:%|por ciento)"
_NONE = r"(?:no|sin|ningun[oa]?)"
_LINK = r"(?:(?:de|del|en|a|al|por|los|las|el|la|lo|que|si|es|son|sea|sean|fue|era|un|una|unos|unas|con|tiene|tienen|tenga|tengan|tenia|presenta|presentan|presente|pertenec\w+|procede\w*|proced\w+|viene\w*|corresponde\w*)\s+)"
_LEAD = r"(?:y|e|pero|mientras que|ademas|asimismo|por otro lado|se sabe que|se estima que|por estudios anteriores|por experiencia|de estos|de estas)"


def _shares(t: str) -> tuple[list[tuple[Fraction, str]], int] | None:
    """[(parte, lo que se dice de ella)] hasta completar el 100 %, y dónde acaba."""
    out: list[tuple[Fraction, str]] = []
    marks = list(re.finditer(rf"{_PC}|\b(?:el resto|los demas|las demas|los restantes|las restantes)\b", t))
    total = Fraction(0)
    for i, m in enumerate(marks):
        stop = marks[i + 1].start() if i + 1 < len(marks) else len(t)
        piece = t[m.end():stop]
        rest = m[1] is None
        part = 1 - total if rest else _share(m[1])
        total += part
        if part <= 0 or total > 1:
            return None
        if total == 1 or rest:
            end = re.search(r"\.(?=\s|$)|;", piece)
            cut = end.start() if end else re.search(r",|$", piece).start()
            out.append((part, piece[:cut]))
            return (out, m.end() + cut) if len(out) > 1 else None
        if re.search(r"\.\s", piece):                                                # otra frase antes de llegar al 100 %
            return None
        out.append((part, re.sub(r"(?:[,;]|\b(?:y|e|un|el|otro|la)\b|\s)+$", "", piece)))
    return None


def _names(parts: list[tuple[Fraction, str]]) -> list[tuple[str, str]] | None:
    """(nombre, patrón) de cada grupo, por las palabras que solo tiene él."""
    if all(m := [re.search(r"\b([a-f])\s*$", p) for _s, p in parts]) and len({x[1] for x in m}) == len(m):       # type: ignore[index]
        kind = r"(?:la|el|maquina|fabrica|planta|linea|proveedor|taller|empresa|cadena|tipo|grupo|clase|caja|urna)"
        return [(x[1].upper(), rf"\b{_LINK}*{kind}(?:\s+{kind})*\s+{x[1]}\b") for x in m]     # type: ignore[index]
    words = [[w for w in re.findall(r"[a-zñ]{3,}", p) if stem(w) in content(p) or len(w) == 3] for _s, p in parts]
    out: list[tuple[str, str]] = []
    empty = 0
    for i, mine in enumerate(words):
        others = {stem(w) for j, ws in enumerate(words) if j != i for w in ws}
        own = [w for w in mine if stem(w) not in others and w not in ("resto", "ninguno", "ninguna", "ningun", "sin", "los", "las", "del", "una", "con", "que")]
        shared = [re.sub(r"(?:es|s)$", "", w) for w in mine if stem(w) in others]
        if re.search(rf"\b{_NONE}\b", parts[i][1]):
            common = "|".join(dict.fromkeys(re.sub(r"(?:es|s)$", "", w) for ws in words for w in ws if sum(stem(w) in {stem(x) for x in xs} for xs in words) > 1 and not re.match(r"presen|tien|tene", w)))
            out.append(("sin " + (common.split("|")[0] if common else "nada"), rf"\b{_LINK}*(?:{_NONE}\s+(?:\w+\s+)?(?:ningun\s+)?(?:{common or 'nada'})\w*|ninguno|ninguna)\b"))
            empty += 1
        elif own:
            word = own[-1]
            root = re.sub(r"(?:es|s)$", "", word)
            before = "|".join(dict.fromkeys(shared + [re.sub(r"(?:es|s)$", "", w) for w in own[:-1]]))
            out.append((word, rf"\b{_LINK}*(?:(?:{before or 'xxx'})\w*\s+{_LINK}*)*{re.escape(root)}(?:es|s)?\b"))
        else:
            return None
    return out if empty < 2 and len({n for n, _p in out}) == len(out) else None


def several_groups(t: str) -> list[Guess]:
    first = re.search(_PC, t)
    head = _shares(t[first.start():]) if first else None
    if not head:
        return []
    parts, end = head
    names = _names(parts)
    ask = next((m for m in re.finditer(rf"(?:\bsi [^.;¿]*)?(?:¿[^.]*?)?(?:\b(?:cual es|cuanto vale) (?:la )?)?(?:\b(?:calcul|hall|determin|obten|averigu|encuentr)\w*[^.;]*?)?{ASK}", t[first.start() + end:])), None)
    if not names or not ask:
        return []
    middle, tail = t[first.start() + end:][:ask.start()], t[first.start() + end:][ask.start():]
    known = content(" ".join(p for _s, p in parts) + " " + middle)
    marks = list(re.finditer(_PC, middle))
    if len(marks) != len(names) or re.search(_PC, tail):
        return []
    happens: dict[str, Fraction] = {}
    what = None
    said, label = [], ""
    start = 0
    for i, m in enumerate(marks):
        nxt = marks[i + 1].start() if i + 1 < len(marks) else len(middle)
        after = middle[m.end():nxt]
        stop = re.search(r"[.;]|,(?=\s)|\s(?:y|mientras que|pero)\s", after)
        cut = m.end() + (stop.start() if stop else len(after))
        if i + 1 == len(marks) and re.search(r"[a-zñ]{4,}", middle[cut:]):
            return []                                                               # algo más que no se ha leído
        clause = middle[start:m.start()] + " " + middle[m.end():cut]
        start = cut
        hits = [(n, p) for n, p in names if re.search(p, clause)]
        if len(hits) > 1:                                                            # «sin defecto» también nombra el defecto
            hits = [h for h in hits if h[0].startswith("sin ")] or hits
        if len(hits) != 1 or hits[0][0] in happens:
            return []
        rest = re.sub(hits[0][1], " ", clause, count=1)
        rest = re.sub(rf"\b(?:de|en) (?:las|los|el) (?:veces|casos|ocasiones)\b|\b{_LEAD}\b|[.,;:]", " ", rest)
        rest = re.sub(r"\s+", " ", re.sub(r"\b(?:el|un|una|la|los|las|de|en|del|si|producto|al)\b(?=\s|$)", " ", rest)).strip()
        sense = _sense(rest) if rest else None
        if rest and sense is None:
            return []
        if sense:
            if what is not None and not (_same(what, sense[0]) or _same(sense[0], what)):
                return []
            what = what if what is not None else sense[0]
            label = label or re.sub(r"^(?:no )?(?:da |dan |es |son |sale |resulta )?", "", re.sub(r"^.*?\b(?=(?:da|dan|es|son|sale|resulta|aprueba\w*|suspende\w*|utiliza\w*|usa\w*|tiene\w*) )", "", rest)) if sense[1] else label
        elif i == 0:
            return []
        said.append(sense[1] if sense else said[-1])
        happens[hits[0][0]] = _share(m[1]) if said[-1] else 1 - _share(m[1])
    if what is None:
        return []
    asked = _asked(tail, dict(names), what, known)
    prior = {n: s for (n, _p), (s, _d) in zip(names, parts, strict=True)}
    yes = label or "pasa"
    no = re.sub("positiv", "negativ", yes) if "positiv" in yes else f"no {yes}"
    return _tree(prior, happens, yes, no, asked) if asked else []


__all__ = ["several_groups"]
