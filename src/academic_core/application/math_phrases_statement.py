# SPDX-License-Identifier: MIT
"""«Sea f(x) = …, donde λ es un número. Halle …»: el enunciado define la función y la pregunta la nombra.

Se pone la fórmula en el sitio donde la pregunta dice f(x), f o «la función», y se vuelve a leer como una frase corta («asíntotas de …»).
Aquí no se decide nada más: si la frase corta no se entiende, no hay propuesta. Con varias preguntas, tienen que entenderse todas.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, body, letters

_HEAD = r"(?:(?:sean?|dad[oa]s?|considera|considere|consideramos|se considera|tenemos|si|para|con|definimos|se define|estudia|estudie)\s+)?(?:la |las |una )?(?:siguientes? )?(?:funci(?:on|ones) )?(?:de (?:costes?|beneficios?|ingresos?) )?(?:real(?:es)? )?(?:de variable real )?(?:definidas? (?:por|como|en r por) )?:?\s*"
_VERB = (r"(?:calcul(?:a|e|ar|en|ad)|hall(?:a|e|ar|en|ad)|determin(?:a|e|ar|en|ad)|obten(?:er|ga|gan)?|encuentr(?:a|e|en)|encontrar|estudi(?:a|e|ar|en|ad)|di|diga|dime|escrib(?:a|e|ir)|busc(?:a|que|ar)|indi(?:ca|que|car)|"
         r"averigu(?:a|e|ar)|deduzca|deduce|cual(?:es)? (?:es|son)|cuanto vale|represent(?:a|e|ar)|se pide(?: calcular| hallar)?|pide)")
_STARTS = re.compile(rf"(?:[¿(]\s*)?(?:[a-e]\)\s*)?(?:¿\s*)?(?:{_VERB}\b|para que\b|en que\b|donde\b|tiene\b|es\b|cuant[oa]s\b)")
_LETTER_IS = r"\s*,?\s*(?:donde|siendo|con|y)\s+[a-zα-ω](?:\s*(?:,|y|e)\s*[a-zα-ω])*\s+(?:es|son|un|una|numeros?|parametros?)\b[^.;?¿]*"


def _after_formula(low: str, start: int) -> int | None:
    """Dónde acaba la fórmula: en el primer punto, coma o interrogación de fuera de paréntesis detrás del que empieza una pregunta."""
    deep = 0
    for i in range(start, len(low)):
        c = low[i]
        deep += (c in "([{") - (c in ")]}")
        if deep:
            continue
        if c in ".,;:" and (i + 1 == len(low) or low[i + 1] in " ¿") or c == "¿":
            rest = re.sub(rf"^{_LETTER_IS}", "", low[i:])
            rest = rest.lstrip(" .,;:")
            if _STARTS.match(rest) or re.match(r"a\)\s", rest) or re.match(r"(?:su|sus|el|la|los|las)\s+[a-z]{4,}", rest):
                return i
    return None


def _questions(q: str) -> list[str]:
    """«a) … b) …», o una por frase."""
    low = plain(q)
    marks = [m.start() for m in re.finditer(r"(?:^|(?<=[\s.;,]))[a-e]\)\s", low)]
    if marks and not low[:marks[0]].strip(" .,:;"):
        cuts = [*marks, len(q)]
        return [re.sub(r"^\s*[a-eA-E]\)\s*", "", q[a:b]).strip() for a, b in zip(cuts, cuts[1:])]
    parts = [p.strip() for p in re.split(rf"(?<=[.?;])\s+(?=[¿A-Za-z])(?=(?:¿\s*)?(?:{_VERB})\b)", q, flags=re.IGNORECASE) if p.strip()]
    return parts


_ASKED = (r"(?:derivada|integral|primitiva|dominio|asintotas?|extremos|maximos|minimos|area|limite|monotonia|curvatura|recta tangente|puntos? de inflexion|recorrido|simetria|puntos de corte|cortes|"
          r"intervalos? de (?:crecimiento|concavidad))")


def _listed(q: str) -> list[str]:
    """«la derivada, los extremos y la integral de f(x)»: cada cosa por su lado."""
    low, out, start = plain(q), [], 0
    for m in re.finditer(rf"\s*(?:,|\s(?:y|e))\s+(?=(?:(?:la|el|los|las|sus?)\s+)?(?P<w>{_ASKED})\b)", low):
        left = low[start:m.start()]
        if (re.search(rf"\b{_ASKED}\b", left) or re.search(r"[a-z]['′]+\s*\([a-z]\)$", left)) and not (m["w"].startswith("minim") and re.search(r"maximos?$", left)):
            out.append(q[start:m.start()])
            start = m.end()
    return [*out, q[start:]]


def _halves(q: str, name: str, x: str) -> list[str]:
    """«la derivada de f(x) en x = 3 y la integral de f(x) entre 0 y 3», «los máximos de f(x) y sus puntos de inflexión»: son dos."""
    for m in re.finditer(r"\s+(?:y|e|,)\s+(?=(?:la|el|los|las|sus?)\s)", q):
        a, b = q[:m.start()], q[m.end():]
        said = rf"(?<![\w'′]){name}(?:['′]*\s*\(\s*{x}\s*\)|(?![\w'′(]))"
        if re.search(said, a) and (re.search(said, b) or re.match(r"sus?\s", b)):
            return [a, *_halves(b, name, x)]
    return [q]


def _put(question: str, name: str, x: str, f: str) -> str:
    """La pregunta con la fórmula en su sitio y sin el «calcule razonadamente» de delante."""
    q = question.strip(" .?¿")
    low = plain(q)
    if len(low) != len(q):
        q = low
    if m := re.match(rf"(?:{_VERB})\s+(?:razonadamente\s+|justificadamente\s+|analiticamente\s+|tambien\s+)?", low):
        q = q[m.end():]
    if m := re.match(rf"es (?:{name}\s*(?:\(\s*{x}\s*\))? )?(continua|derivable)(?P<where> en .+)?$", low):
        return f"{'continuidad' if m[1] == 'continua' else 'derivabilidad'} de {f}{m['where'] or ''}"
    if m := re.match(r"(?:para )?(?:cuant[oa]s [a-z]+|que (?:cantidad|numero|produccion)[a-z ]*?|que valor de [a-z]) (?:hacen?|dan?|minimizan?|maximizan?|se obtiene)\s*(?:que )?(?P<k>[a-z ]*)$", low):
        which = {k for k in ("minim", "maxim") if k in low}
        return f"{'mínimo' if which == {'minim'} else 'máximo'} de {f}" if len(which) == 1 else q
    if m := re.match(r"[a-z](?:\s*(?:,|y|e)\s*[a-z])*\s+para que\s+(?=(?:pas|teng|cumpl|verifi|alcan)[a-z]*\s)", plain(q)):
        return f"{q[:m.end()]}{f} {q[m.end():]}"
    q = re.sub(r"^(?:el |los )?(?:valor(?:es)? )?(m[aá]ximo|m[ií]nimo)s?( y )(?:el |los )?(?:valor(?:es)? )?(m[aá]ximo|m[ií]nimo)s?\b", r"\1\2\3", q, flags=re.IGNORECASE) if re.search(r"\[|intervalo", q) else q
    q = re.sub(r"^(?:cu[aá]l(?:es)? (?:es|son)\s+)?", "", q, flags=re.IGNORECASE)
    if m := re.fullmatch(rf"{name}\s*\((?P<v>[^()]*(?:\([^()]*\)[^()]*)*)\)", q.strip()):
        if m["v"].strip() != x:                              # «f(2)»
            return f"valor de {f} en {x} = {m['v'].strip()}"
    q, n = re.subn(rf"(?<![\w'′]){name}\s*\(\s*{x}\s*\)", lambda _m: f, q)
    if m := re.search(rf"(?<![\w'′])({name}['′]{{1,3}}|{name}″)\s*\(\s*([^()]+)\s*\)", q):
        return f"{f} \0 {x} \0 {q}"
    if not n:
        q, n = re.subn(rf"(?<![\w'′=(]){name}(?![\w'′(=])", lambda _m: f, q)
    if not n:
        q, n = re.subn(r"\b(?:dicha|esta|esa|la|de la anterior) (?:funcion|función|curva)(?: anterior| dada)?\b(?! (?:sea|es|tenga|que))", lambda _m: f, q)
    if not n:
        q = re.sub(r"^sus? ", "", q, flags=re.IGNORECASE)
        cut = re.search(r"\s+(?:en(?: el (?:punto|intervalo))?|entre|cuando|tal que|para)\s", q)
        q = f"{q[:cut.start()]} de {f}{q[cut.start():]}" if cut else f"{q} de {f}"
    return re.sub(r"\s+", " ", q).strip()


_BOTH = re.compile(rf"(?:{_VERB} )?(?:el )?area (?:del? (?:la )?(?:recinto|region) )?(?:plan[oa] )?(?:(?:limitad|encerrad|comprendid|acotad)[oa] )?(?:por|entre|de|que encierran) (?:las (?:graficas|curvas) de )?(?:ambas|las dos|ellas)(?: (?:graficas|curvas|funciones|lineas))?")


def rewritten(text: str) -> list[str]:
    """Las preguntas del enunciado, cada una con la fórmula dentro; ninguna si no es de esta forma."""
    t = re.sub(r"\s+", " ", text).strip()
    low = plain(t)
    if len(low) != len(t):
        t = low
    m = re.match(rf"{_HEAD}(?P<n>[a-zA-Z])\s*\(\s*(?P<x>[a-z])\s*\)\s*=\s*", low)
    if not m:
        return []
    end = _after_formula(low, m.end())
    if end is None:
        return []
    known = {m["n"]: t[m.end():end].strip()}
    while more := re.search(rf"\s*(?:,|\sy)\s+(?:la (?:funcion|recta|curva) )?(?P<n>[a-z])\s*\(\s*{m['x']}\s*\)\s*=\s*", plain(whole := known[list(known)[-1]])):      # «f(x) = x² y g(x) = 2x»
        if more["n"] in known or more["n"] == m["x"]:
            return []
        known[list(known)[-1]], known[more["n"]] = whole[:more.start()].strip(), whole[more.end():].strip()
    if len(known) == 1 and (line := re.search(r"\s+(?:y|e)\s+(?:a |de )?(?:la |el )?(?:recta|curva|parabola|eje)\s+(?:de ecuacion\s+)?y\s*=\s*(?P<g>[^=]+)$", plain(known[m["n"]]))):      # «f(x) = x² y la recta y = 2x»
        whole = known[m["n"]]
        known = {m["n"]: whole[:line.start()].strip()}
        asks = _questions(t[end:].strip(" .,;:"))
        if len(asks) == 1 and _BOTH.fullmatch(plain(asks[0]).strip(" .?¿")):
            return [f"área entre {known[m['n']]} y {whole[line.start('g'):].strip()}"]
        return []
    if any(not f or "=" in f or re.search(r"[<>≤≥]|\b(?:si|para)\b", plain(f)) for f in known.values()):
        return []
    rest = t[end:]
    if d := re.match(_LETTER_IS, plain(rest)):
        rest = rest[d.end():]
    asks = _questions(rest.strip(" .,;:"))
    if len(known) > 1:
        out = []
        for q in asks:
            if len(known) == 2 and _BOTH.fullmatch(plain(q).strip(" .?¿")):
                out.append("área entre " + " y ".join(known.values()))
                continue
            for n, f in known.items():
                q, hits = re.subn(rf"(?<![\w'′]){n}\s*\(\s*{m['x']}\s*\)", lambda _m, f=f: f, q)
                if not hits:                                 # la pregunta no las nombra a todas: no se sabe de cuál habla
                    return []
            out.append(re.sub(rf"^[\s¿]*(?:{_VERB})\s+", "", q.strip(" .?"), flags=re.IGNORECASE))
        return out
    f = known[m["n"]]
    return [_put(h, m["n"], m["x"], f) for q in asks for p in _listed(q) for h in _halves(p, m["n"], m["x"])]


_SIGN = {"positiva": "> 0", "negativa": "< 0", "nula": "= 0", "cero": "= 0", "no negativa": ">= 0", "no positiva": "<= 0"}
_REL = r"(?:<=|>=|≤|≥|<|>|=)"


def at_a_point(q: str) -> list[Guess]:
    """«f′(0)», «para qué valores de λ es f′(0) positiva», «valor de a para que f″(1) = 3»."""
    if q.count("\0") != 2:
        return []
    f, x, ask = (p.strip() for p in q.split("\0"))
    low = plain(ask).replace("′", "'").replace("″", "''")
    m = re.search(r"\b[a-z]('{1,3})\s*\(\s*([^()]+)\s*\)", low)
    if not m:
        return []
    order, point = len(m[1]), m[2].strip()
    if point == x:
        return [Guess("derivar", {"expr": body(f), "var": x} | ({"orden": order} if order > 1 else {}), "Una derivada")] if not low[:m.start()].strip(" ,") and not low[m.end():].strip(" .?,") else []
    before, after = low[:m.start()].strip(" ,"), low[m.end():].strip(" .?,")
    base: dict[str, object] = {"expr": body(f), "var": x, "punto": point} | ({"orden": order} if order > 1 else {})
    if re.fullmatch(r"(?:el |la )?(?:valor de |derivada )?", before + " " if before else "") and not after:
        return [Guess("derivar", base, "La derivada en un punto")] if order == 1 and letters(body(f)) == [x] else []
    asks = re.fullmatch(r"(?:(?:para|con|en) )?(?:que |los |el |todos los )?(?:valor(?:es)?|numeros?)(?: reales?)?(?: del parametro| de)? (?P<k>[a-zα-ω])(?: (?:para|con|en|de) (?:los |el )?(?:que|cuales|cual)| hace[n]? que| tal(?:es)? que)?(?: (?:es|sea|se cumple(?: que)?|se tiene(?: que)?|vale))?", before)
    said = re.sub(r"^(?:(?:es|sea|vale|valga) )", "", after)
    rule = _SIGN.get(said) or (re.sub(r"\s+", " ", said) if re.fullmatch(rf"{_REL}\s*[^=<>≤≥]+", said) else f"= {said}" if re.fullmatch(r"-?[\d./]+", said) else "")
    if not asks or not rule or asks["k"] not in letters(body(f)) or asks["k"] == x:
        return []
    return [Guess("derivar", base | {"letra": asks["k"], "condicion": rule}, f"Para qué valores de {asks['k']} la derivada en ese punto cumple lo que se dice")]


__all__ = ["at_a_point", "rewritten"]
