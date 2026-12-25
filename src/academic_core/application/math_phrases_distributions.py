# SPDX-License-Identifier: MIT
"""Una distribución dada entera: «P(X=0)=0,2, P(X=1)=0,5…», «f(x) = kx entre 0 y 2 es de densidad», «varianza de 3X+2 si Var(X)=4», tablas para χ² y el paso de la binomial a la normal.

Si sobra un número o una palabra que no se sabe qué dice, no se propone nada.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_V = r"\d+(?:[.,]\d+)?(?:/\d+)?"
_ASKING = re.compile(r"\b(?:calcul\w*|hall\w*|determin\w*|obten\w*|encuentr\w*|cual(?:es)?|cuanto|vale|es|son|el|la|los|las|su|sus|de|del|para|que|y|e|sea|valor|constante|entonces|si|con|tiene|una?|viene|dada|por)\b|[\s,.;:?¿!=]")
_ASKED = r"\b(?:media|esperanza|varianza|desviacion(?: tipica| estandar)?|valor esperado|e\s*[(\[]\s*x\s*[)\]]|var\s*\(\s*x\s*\))"


def _n(text: str) -> str:
    return text.replace(",", ".")


def _only_asks(text: str, *words: str) -> bool:
    """Lo que queda solo pregunta por la media, la varianza, la desviación o lo que se diga."""
    left = re.sub("|".join((_ASKED, *words)), " ", text)
    return not _ASKING.sub("", left)


def _table(t: str) -> list[Guess]:
    cell = rf"p\s*\(\s*x\s*=\s*(-?{_V})\s*\)\s*=\s*({_V}|[a-z]\b)"
    rows = re.findall(cell, t)
    if len(rows) < 2 or len({x for x, _p in rows}) != len(rows):
        return []
    left, event = re.sub(cell, " ", t), ""
    if m := re.search(rf"p\s*\(\s*x\s*(<=|>=|<|>|≤|≥)\s*(-?{_V})\s*\)", left):
        event, left = f"P(X{m[1].replace('≤', '<=').replace('≥', '>=')}{_n(m[2])})", left[:m.start()] + left[m.end():]
    letters = {p for _x, p in rows if p.isalpha()}
    if not _only_asks(left, r"\bprobabilidad(?:es)?\b", r"\bvariable(?: aleatoria| discreta)*\b", *(rf"\b{p}\b" for p in letters)) or len(letters) > 1:
        return []
    entry = {"valores": [_n(x) for x, _p in rows], "probabilidades": [_n(p) for _x, p in rows]}
    return [Guess("variable_aleatoria", entry | ({"suceso": event} if event else {}), "Una variable que toma unos pocos valores")]


_CUMULATIVE = re.compile(r"\bfuncion de distribucion\b(?: acumulada)?")


def _density(t: str) -> list[Guess]:
    m = re.search(rf"f\s*\(\s*x\s*\)\s*=\s*(?P<f>[^=;,]+?)(?:\s*,\s*|\s+)(?:(?:si|para|con|en|entre|cuando)\s+)*(?:x\s+)?(?:(?:entre|en)\s+)*(?:\[\s*(?P<a>-?{_V})\s*[,;]\s*(?P<b>-?{_V})\s*\]|(?P<c>-?{_V})\s*(?:y|a|hasta)\s*(?P<d>-?{_V})|(?P<e>-?{_V})\s*(?:<=|<|≤)\s*x\s*(?:<=|<|≤)\s*(?P<g>-?{_V}))", t)
    if not m or "densidad" not in t or re.search(r"[a-z]{3,}", re.sub(r"\b(?:sin|sen|cos|exp|sqrt)\b", "", m["f"])):
        return []
    a, b = next(((m[p], m[q]) for p, q in (("a", "b"), ("c", "d"), ("e", "g")) if m[p]))
    letters = {c for c in re.findall(r"(?<![a-z])[a-z](?![a-z])", m["f"])} - {"x", "e"}
    if len(letters) > 1 or not _only_asks(_CUMULATIVE.sub(" ", t[:m.start()] + " " + t[m.end():]), r"\b(?:una |la )?funcion(?: de densidad)?\b", r"\bdensidad(?: de probabilidad)?\b", r"\bprobabilidad\b", r"\bvariable(?: aleatoria| continua)*\b", r"\bx\b", r"\b(?:y )?(?:0|cero) (?:en )?(?:el resto|fuera|otro caso)\b", *(rf"\b{k}\b" for k in letters)):
        return []
    entry = {"densidad": [[m["f"].strip(), _n(a), _n(b)]]}
    if _CUMULATIVE.search(t):
        return [Guess("variable_aleatoria", {**entry, "calculo": "F"}, "La función de distribución: el área de la densidad acumulada hasta x")]
    return [Guess("variable_aleatoria", entry, "Una función de densidad: el área total tiene que ser 1")]


def _linear(t: str) -> list[Guess]:
    """E[aX + b] = a·E[X] + b; Var(aX + b) = a²·Var(X)."""
    names = {"v": r"(?:la )?(?:varianza de|var)\s*\(?\s*", "s": r"(?:la )?(?:desviacion(?: tipica| estandar)? de|sigma)\s*\(?\s*", "e": r"(?:la )?(?:media de|esperanza de|e)\s*[(\[]?\s*"}
    for kind, name in names.items():
        m = re.fullmatch(rf"(?:(?:calcula|halla|cual es|cuanto vale)\s+)?{name}(?P<a>-?\s*\d*(?:[.,]\d+)?)\s*\*?\s*x\s*(?P<b>[+-]\s*{_V})?\s*[)\]]?\s*,?\s*(?:si|con|sabiendo que|cuando)\s+(?:(?:{name}x\s*[)\]]?)|(?:la )?(?:{ {'v': 'varianza', 's': 'desviacion(?: tipica)?', 'e': 'media|esperanza'}[kind]}) (?:de x )?)\s*(?:=|es|vale)\s*(?P<v>-?{_V})", t)
        if m and (m["a"] or m["b"]):
            a, b, v = (re.sub(r"\s", "", _n(x or "")) for x in (m["a"], m["b"], m["v"]))
            a = {"": "1", "-": "-1"}.get(a, a)
            if kind != "e" and Fraction(v) < 0:
                return []
            text = {"v": f"({a})^2*{v}", "s": f"abs({a})*{v}", "e": f"({a})*({v}){b}"}[kind]
            why = {"v": "Al multiplicar por un número la varianza se multiplica por su cuadrado; sumar no la cambia", "s": "La desviación se multiplica por el número, sin signo; sumar no la cambia", "e": "La media hace lo mismo que la variable: se multiplica y se suma"}[kind]
            return [Guess("evaluar", text, why)]
    return []


def _chi_table(t: str) -> list[Guess]:
    m = re.fullmatch(r"(?:(?:contraste|test|prueba|estadistico)\s+)?(?:de |del )?(?:la )?(?:chi[- ]?cuadrado|ji[- ]?cuadrado|chi2|χ²|χ\^?2|independencia)(?: de independencia)?\s*(?:de |con |para |en )*(?:la )?(?:tabla(?: de contingencia)?|matriz)?\s*:?\s*(?P<m>\[.+\])", t)
    rows = [re.findall(r"\d+", r) for r in re.split(r"[;\n]|\]\s*,?\s*\[", m["m"].strip("[] "))] if m and not re.search(r"[^\d\s,;\[\]]", m["m"]) else []
    if len(rows) < 2 or len({len(r) for r in rows}) != 1 or len(rows[0]) < 2:
        return []
    return [Guess("contraste", {"tipo": "independencia", "tabla": [[int(v) for v in r] for r in rows]}, "Si las filas y las columnas tienen que ver entre sí")]


def _by_normal(t: str) -> list[Guess]:
    m = re.search(rf"\bb(?:in(?:omial)?)?\s*\(\s*(?P<n>\d+)\s*[,;]\s*(?P<p>{_V})\s*\)", t)
    e = re.search(r"\bp\s*\(\s*x\s*(?P<s><=|>=|<|>|≤|≥|=)\s*(?P<k>\d+)\s*\)", t)
    if not m or not e or not re.search(r"\baproxim\w+", t) or "normal" not in t:
        return []
    left = re.sub(r"\b(?:aproxim\w+|(?:por|mediante|a|usando) (?:una |la )?(?:distribucion )?normal|binomial|x|sigue|~|una|probabilidad)\b|~", " ", " ".join((t[:min(m.start(), e.start())], t[min(m.end(), e.end()):max(m.start(), e.start())], t[max(m.end(), e.end()):])))
    if not _only_asks(left):
        return []
    sign = e["s"].replace("≤", "<=").replace("≥", ">=")
    return [Guess("aproximacion_normal", {"dist": "binomial", "parametros": {"n": int(m["n"]), "p": _n(m["p"])}, "suceso": f"P(X{sign}{e['k']})"}, "Una binomial con muchas tiradas se parece a una normal")]


def _value_with(t: str) -> list[Guess]:
    """«calcula a para que P(X<a) = 0,9 con X ~ N(0,1)»."""
    m = re.fullmatch(rf"(?:(?:calcula|halla|encuentra|determina|busca|obten)\s+)?(?:el valor de |el valor |cuanto vale )?(?P<l>[a-wyz])\s+(?:para que|tal que|si|con)\s+p\s*\(\s*(?P<x>[xz])\s*(?P<s><=|>=|<|>|≤|≥)\s*(?P=l)\s*\)\s*=\s*(?P<p>{_V})\s*,?\s*(?:con|si|donde|siendo|cuando|y)?\s*(?P=x)\s*(?:~|∼|sigue una|es una|es)\s*n(?:ormal)?\s*\(\s*(?P<m>-?{_V})\s*[,;]\s*(?P<d>{_V})\s*\)", t)
    if not m:
        return []
    sign = m["s"].replace("≤", "<=").replace("≥", ">=")
    return [Guess("variable_aleatoria", {"dist": "normal", "parametros": {"mu": _n(m["m"]), "sigma": _n(m["d"])}, "busca": f"P(X{sign}{m['l']})={_n(m['p'])}", "letra": m["l"]}, "El valor que deja esa probabilidad a un lado. El segundo número se toma como la desviación típica, no la varianza")]


_READERS = (_table, _density, _linear, _chi_table, _by_normal, _value_with)


def _read(g: dict) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(g["all"]).replace("¿", " ")).strip(" .?")
    return next((out for read in _READERS if (out := read(t))), [])


RULES = ((r"(?P<all>.*(?:p\s*\(|\bdensidad\b|\bvar\b|\bvarianza\b|\bdesviacion\b|\bmedia de\b|\besperanza\b|\be\s*[(\[]|chi|\bji\b|χ|independencia).*)", _read),)

__all__ = ["RULES"]
