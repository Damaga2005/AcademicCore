# SPDX-License-Identifier: MIT
"""«Una fábrica hace dos tipos de mesas. Cada mesa A necesita 2 horas de montaje…»: programación lineal contada.

Tiene que haber dos productos, lo que gasta (o aporta) cada uno, lo que hay (o hace falta) de cada cosa y el dinero de cada producto. Cada
número del enunciado se gasta en uno de esos sitios: si sobra alguno, si las unidades no casan o si aparece otra condición («el doble», «al
menos 5 mesas»), no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import num, stem

_N = r"\d+(?:[.,]\d+)?"
_MONEY = r"(?:euros?|€|dolares|pesos)"
_MEASURE = r"(?:horas?|minutos?|dias?|kg|kilos?|kilogramos?|gramos?|g|mg|miligramos?|toneladas?|litros?|l|ml|m2|m²|m|metros?(?: cuadrados)?|cm|unidades|piezas|gr)"
_PLAIN = {"kilo": "kg", "kilos": "kg", "kilogramo": "kg", "kilogramos": "kg", "gramo": "g", "gramos": "g", "gr": "g", "miligramo": "mg", "miligramos": "mg", "metro": "m", "metros": "m", "litro": "l", "litros": "l", "m²": "m2", "metros cuadrados": "m2", "metro cuadrado": "m2"}
_SAME = {"hora": ("minuto", "60"), "kg": ("g", "1000"), "g": ("mg", "1000"), "l": ("ml", "1000"), "tonelada": ("kg", "1000")}
_USES = r"(?:necesitan?|requieren?|precisan?|llevan?|consumen?|gastan?|utilizan?|contienen?|tienen?|aportan?|proporcionan?|supone|exigen?)"
_WORDS = {"un": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10", "media": "0.5", "medio": "0.5"}
_AMOUNT = re.compile(rf"(?P<n>{_N})\s*(?P<u>{_MEASURE}\b)?(?:\s*(?:de|del)\s+(?:la |el )?(?P<r>[a-zñ]+(?: [a-e]\b)?))?")
#: una condición que aquí no se lee
_MORE = r"\b(?:doble|triple|mitad|tercio|cuadruple|tant[oa]s|veces|igual numero|mism[oa] numero|superar|superior|inferior|mas .{1,40} que|menos .{1,40} que|porcentaje|proporcion|fij[oa]s?|descuento|impuestos?|respectivamente)\b|%"
_DULL = {"cada", "tipo", "tipos", "modelo", "clase", "unidad", "kilo", "litro", "kilogramo", "tonelada", "hectarea", "metro", "del", "los", "las", "para", "fabricar", "producir", "hacer", "elaborar", "una", "uno", "por"}


def _root(w: str) -> str:
    """«mesa» y «mesas», «pantalón» y «pantalones»."""
    return re.sub(r"[aeo]$", "", re.sub(r"(?:es|s)$", "", w)) if len(w) > 3 else w


def _words(phrase: str) -> set[str]:
    return {_root(w) for w in re.findall(r"[a-zñ]+", phrase) if (len(w) > 2 or re.fullmatch(r"[a-c]", w)) and w not in _DULL and not (w == "a" and not re.search(r"\ba$", phrase))}


def _unit(u: str | None) -> str:
    u = (u or "").strip()
    return _PLAIN.get(u, re.sub(r"s$", "", u) if len(u) > 2 else u)


def _amounts(part: str) -> list[tuple[str, str, str]] | None:
    """[(número, unidad, de qué)]; «2 horas de montaje y 1 de pintura» hereda las horas."""
    out: list[tuple[str, str, str]] = []
    for m in _AMOUNT.finditer(part):
        unit = _unit(m["u"]) or (out[-1][1] if out and m["r"] else "")
        thing = stem(m["r"]) if m["r"] and len(m["r"]) > 1 and " " not in m["r"] else (m["r"] or "")
        if not unit and not thing or re.match(rf"\s*{_MONEY}", part[m.end("n"):]):
            return None
        out.append((num(m["n"]), unit, thing))
    return out or None


def _products(t: str) -> list[tuple[re.Match, str]] | None:
    """Las dos frases que dicen lo que gasta cada producto."""
    found = [m for m in re.finditer(rf"\b(?P<each>cada|un|una|el|la|los|las|1)\s+(?P<who>(?:(?!\b(?:cada|un|una|el|los|las) )[a-zñ ])+?)\s+{_USES}\s+(?=(?:de )?{_N})", t)]
    return [(m, m["who"]) for m in found] if len(found) == 2 else None


_DO = r"(?:hacer|fabricar|producir|vender|elaborar|haber|ser)(?:se)?"
_MUST = rf"(?:ademas,? |por contrato,? |por la demanda,? )?(?:(?:se )?(?:debe|deben|tiene que|tienen que|ha de|han de|quiere|quieren|puede|pueden)(?: {_DO})?|hay que {_DO})"
_BOUND = {"al menos": ">=", "como minimo": ">=", "por lo menos": ">=", "como mucho": "<=", "como maximo": "<=", "a lo sumo": "<="}
_PAIRS = (
    (re.compile(rf"{_MUST} (?P<b>{'|'.join(_BOUND)}) (?:el |la )?(?P<k>doble|triple|mitad) (?:de )?(?P<p>[a-zñ ]+?) (?:que )?(?:de )?(?P<q>[a-zñ ]+)"), lambda m: (_BOUND[m["b"]], {"doble": "2", "triple": "3", "mitad": "0.5"}[m["k"]])),
    (re.compile(rf"{_MUST} (?P<b>al menos|como minimo|por lo menos) tant[oa]s (?P<p>[a-zñ ]+?) como (?P<q>[a-zñ ]+)"), lambda m: (">=", "1")),
    (re.compile(rf"no {_MUST} mas (?P<p>[a-zñ ]+?) que (?P<q>[a-zñ ]+)"), lambda m: ("<=", "1")),
    (re.compile(r"el numero de (?P<p>[a-zñ ]+?) no (?:puede|debe) (?:ser mayor que|superar(?: a)?) (?:el|al) (?:(?P<k>doble|triple) del? )?(?:numero )?(?:de )?(?P<q>[a-zñ ]+)"), lambda m: ("<=", {"doble": "2", "triple": "3"}.get(m["k"], "1"))),
)


def _pairs(t: str, mine: list[set[str]]) -> tuple[str, list[str]] | None:
    """El enunciado sin las condiciones entre los dos productos, y esas condiciones; None si una nombra otra cosa."""
    out, left = [], []
    for s in re.split(r"(?<=[.;])\s+", t):
        for rule, says in _PAIRS:
            if m := rule.fullmatch(s.strip(" .;")):
                p, q = ([i for i in (0, 1) if mine[i] & _words(m[k])] for k in ("p", "q"))
                if len(p) != 1 or len(q) != 1 or p == q:
                    return None
                rel, k = says(m)
                out.append(f"{'xy'[p[0]]} {rel} {'' if k == '1' else k + '*'}{'xy'[q[0]]}")
                break
        else:
            left.append(s)
    return " ".join(left), out


def production(g: dict) -> list[Guess]:
    said = re.sub(r"\s+", " ", g["all"])
    t = plain(said)
    both, between = _products(t), []
    if both:
        said_of = [_words(who) for _m, who in both]
        if (cut := _pairs(t, [said_of[0] - said_of[1], said_of[1] - said_of[0]])) is None:
            return []
        t, between = cut
    if re.search(_MORE, t):
        return []
    t = re.sub(rf"\b({'|'.join(_WORDS)})\s+(?={_MEASURE}\s+(?:de|del)\s+(?!\w+\s+[a-c]\b)[a-zñ]+)(?!kilos? |litros? de )", lambda m: _WORDS[m[1]] + " ", t)
    both = _products(t)
    if not both:
        return []
    (one, a), (two, b) = both
    mine = [_words(a) - _words(b), _words(b) - _words(a)]
    if not all(mine):
        return []
    stops = [two.start(), m.start() if (m := re.search(r"\.(?=\s|$)|;", t[two.end():])) else None]
    if stops[1] is None:
        return []
    parts = t[one.end():stops[0]], t[two.end():two.end() + stops[1]]
    cut = re.search(r"\.\s", parts[0])
    if cut and re.search(r"\d", parts[0][cut.end():]):
        return []
    uses = [_amounts(p) for p in parts]
    if None in uses:
        return []
    rest = [t[:one.start()], *re.split(r"(?<=[a-zñ\d€])[.;]\s+|¿|\?", t[two.end() + stops[1]:].lstrip(". "))]
    there: list[tuple[str, str, str, str]] = []
    bounds: list[str] = []
    money: dict[int, str] = {}
    kinds = set()
    for s in rest:
        if not re.search(r"\d", s):
            continue
        if re.search(rf"\d\s*{_MONEY}", s):
            pieces = re.split(r"\s+(?:y|mientras que|e)\s+|,\s+(?:y\s+)?(?=[a-zñ])", s)
            for p in (p for p in pieces if re.search(r"\d", p)):
                amount = re.findall(rf"({_N})(?!\s*{_MEASURE}\b)", p)               # «30 euros por mesa A y 50 por mesa B»
                who = [i for i in (0, 1) if mine[i] & {_root(w) for w in re.findall(r"[a-zñ]+", re.sub(r"\b(?:venden?|vende|a|es|son|sale)\s+(?=\d|de \d)|\ba (?=\d)", " ", p))}]
                if len(amount) != 1 or len(re.findall(_N, p)) != 1 or len(who) != 1 or who[0] in money:
                    return []
                money[who[0]] = num(amount[0])
            kinds |= {k for k, w in (("gana", r"benefici|gananci|ingres|vend|margen"), ("cuesta", r"cuest|coste|costo|precio de compra")) if re.search(w, s)}
            continue
        least = bool(re.search(r"\b(?:al menos|como minimo|minim[oa]s?|por lo menos|necesita|hacen falta)\b", s))
        most = bool(re.search(r"\b(?:dispon\w+|como maximo|maxim[oa]s?|cuenta con|cuentan con|hay(?! que)|quedan?|no mas de|a lo sumo|almacen\w*|existencias)\b", s))
        if least != most and (alone := re.fullmatch(r"[^\d]*?\b(?P<n>\d+) (?P<who>[a-zñ ]+?)\.?", s.strip())) and _PLAIN.get(alone["who"].split()[0], alone["who"].split()[0]) not in {u for x in uses for _q, u, _r in x} | {u + "s" for x in uses for _q, u, _r in x}:      # type: ignore[union-attr]
            who = [i for i in (0, 1) if mine[i] & _words(alone["who"]) and not mine[1 - i] & _words(alone["who"]) and _words(alone["who"]) <= _words((a, b)[i])]
            if len(who) != 1:
                return []
            bounds.append(f"{'xy'[who[0]]} {'>=' if least else '<='} {alone['n']}")      # «al menos 3 mesas»
            continue
        got = _amounts(s)
        if least == most or not got:
            return []
        there += [(*x, ">=" if least else "<=") for x in got]
    if set(money) != {0, 1} or len(kinds) != 1:
        return []
    ask = " ".join(s for s in rest if not re.search(r"\d", s))
    up, down = re.search(r"\bmaxim\w*", ask), re.search(r"\bminim\w*", ask)
    if bool(up) == bool(down) or bool(down) != (kinds == {"cuesta"}):                  # «el coste máximo» no es lo que se busca nunca
        return []
    if re.search(r"\b(?:al menos|como minimo|como mucho|a lo sumo|no (?:se )?(?:puede|debe|quiere)n?|obliga\w*|ambos|ningun\w*|solo|exactamente)\b", " ".join(s for s in rest if not re.search(r"\d", s))):
        return []                                                                    # una condición sin cifras
    limits, seen = [], set()
    for n, unit, thing, rel in there:
        if unit in _SAME and not any(u == unit and r == thing for x in uses for _q, u, r in x):      # type: ignore[union-attr]
            other, times = _SAME[unit]
            if any(u == other and r == thing for x in uses for _q, u, r in x):       # type: ignore[union-attr] # se gasta en minutos y hay horas
                unit, n = other, f"{n}*{times}"
        spent = [next((q for q, u, r in uses[i] if u == unit and r == thing), None) for i in (0, 1)]        # type: ignore[union-attr]
        if spent == [None, None] or (unit, thing) in seen:
            return []
        seen.add((unit, thing))
        limits.append(" + ".join(f"{q}*{v}" for q, v in zip(spent, "xy", strict=True) if q) + f" {rel} {n}")
    if any((u, r) not in seen for amounts in uses for _q, u, r in amounts) or any(len({(u, r) for _q, u, r in x}) != len(x) for x in uses):        # type: ignore[union-attr,arg-type]
        return []
    whole = one["each"] in ("cada", "un", "una") and not re.match(rf"{_MEASURE}\b|hectarea", a)
    low = plain(said)
    names = {v: (said[i:i + len(n)] if len(low) == len(said) and (i := next((m.start() for m in re.finditer(rf"\b{re.escape(n)}\b", low)), -1)) >= 0 else n) for v, n in zip("xy", (a, b), strict=True)}      # con sus acentos
    entry = {"objetivo": f"{money[0]}*x + {money[1]}*y", "restricciones": "; ".join([*limits, *bounds, *between, "x >= 0", "y >= 0"]), "pide": "minimo" if down else "maximo",
             "nombres": {v: n[:1].upper() + n[1:] for v, n in names.items()}} | ({"enteros": True} if whole else {})
    return [Guess("programacion_lineal", entry, f"Programación lineal: x es «{entry['nombres']['x']}», y es «{entry['nombres']['y']}»" + (", y se cuentan enteros" if whole else ""))]      # type: ignore[index]


RULES = ((rf"(?P<all>(?=.*\b{_USES}\b)(?=.*\d\s*{_MONEY})(?=.*\b(?:maxim|minim)).*)", production),)

__all__ = ["RULES", "production"]
