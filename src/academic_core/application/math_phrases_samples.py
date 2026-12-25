# SPDX-License-Identifier: MIT
"""«El 82,5 % de los hogares lo hace de forma adecuada; se miran diez»: una muestra de gente que hace algo bien o mal.

Bien y mal son lo contrario, así que vale preguntar por los que se equivocan cuando se da el porcentaje de los que aciertan. También se
lee la condición «si el porcentaje de los que cometen errores es superior o igual al 10 %, el barrio es penalizado», que hay que pasar a
cuántos son de la muestra.
"""

from __future__ import annotations

import re
from dataclasses import replace
from fractions import Fraction
from math import ceil, floor

from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import ASK, content, num, stem

_WORDS = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "doce": 12, "quince": 15, "veinte": 20}
_K = rf"(?:\d+|{'|'.join(_WORDS)})"
_WRONG = re.compile(r"\b(?:incorrectamente|inadecuadamente|mal|(?:de (?:forma|manera) )(?:incorrecta|inadecuada|erronea)|(?:comet\w+|con|hac\w+|tien\w+) (?:algun |algunos )?error(?:es)?)\b")
_RIGHT = re.compile(r"\b(?:correctamente|adecuadamente|bien|(?:de (?:forma|manera) )(?:correcta|adecuada)|sin (?:cometer )?(?:ningun )?error(?:es)?)\b")
_CONSEQUENCE = (r"penaliz\w+|sancion\w+|multa\w*|castig\w+", r"rechaz\w+|devuel\w+|devolv\w+", r"premi\w+|recompens\w+")
_OVER = {"superior o igual": ">=", "mayor o igual": ">=", "inferior o igual": "<=", "menor o igual": "<=", "superior": ">", "mayor": ">", "inferior": "<", "menor": "<"}
_NOT = {">=": "<", ">": "<=", "<=": ">", "<": ">="}
_SAID = {">=": "o más", ">": "o más", "<=": "o menos", "<": "o menos"}


def _well(text: str) -> tuple[bool, str] | None:
    """(si lo hacen bien, la frase sin eso); None si no se dice o se dice dos veces."""
    hits = [(ok, m) for ok, p in ((True, _RIGHT), (False, _WRONG)) for m in p.finditer(text)]
    noes = len(re.findall(r"\bno\b", text))
    if len(hits) != 1 or noes > 1:
        return None
    ok, m = hits[0]
    return ok != bool(noes), re.sub(r"\bno\b", " ", text[:m.start()] + " " + text[m.end():])


def _count(asked: str, n: int, known: set[str]) -> tuple[str, bool] | None:
    """(el suceso, si habla de los que lo hacen bien) de «a lo sumo uno de ellos no clasifique correctamente»."""
    from academic_core.application.math_phrases_chance import _event

    if re.search(r"\bno\b\W+(?:\w+\W+){0,3}(?:mas|menos|al menos|como)\b", asked) or (e := _event(asked, True, n)) is None or re.search(r"\d", e[1]):
        return None
    well = _well(e[1])
    return (e[0], well[0]) if well and content(well[1]) - {"ello", "ella"} <= known else None


def _limit(t: str, asked: str, n: int, noun: str) -> tuple[str, bool, str] | None:
    """La condición sobre el porcentaje de la muestra: (el suceso, si cuenta a los que lo hacen bien, cómo se explica)."""
    rule = re.search(rf"\bsi (?:el|la) (?:porcentaje|proporcion) de (?:los |las )?(?P<who>[a-zñ]+) que (?P<does>[^.%]+?) (?:es|sea|resulta) (?P<op>{'|'.join(_OVER)}) (?:al?|que|del?) (?:el |un )?(?P<r>\d+(?:[.,]\d+)?)\s*%\s*,?\s*(?P<then>[^.]+)\.", t)
    if not rule or (well := _well(rule["does"])) is None:
        return None
    kind = [p for p in _CONSEQUENCE if re.search(rf"\b(?:{p})\b", rule["then"])]
    noes = len(re.findall(r"\bno\b", asked)), len(re.findall(r"\bno\b", rule["then"]))
    if len(kind) != 1 or not re.search(rf"\b(?:{kind[0]})\b", asked) or noes[0] > 1 or noes[1] or re.search(r"\d|%", asked):
        return None
    edge = Fraction(num(rule["r"])) * n / 100
    op = _OVER[rule["op"]]
    whole = {">=": ceil(edge), ">": floor(edge) + 1, "<=": floor(edge), "<": ceil(edge) - 1}[op]
    written = f"{float(edge):g}".replace(".", ",")
    why = f"El {rule['r'].replace('.', ',')} % de {n} es {written}: pasa con {whole} {_SAID[op]}"
    if noes[0]:                                              # lo contrario de «20 o más» es «19 o menos»
        return (f"X<={whole - 1}" if op[0] == ">" else f"X>={whole + 1}"), well[0], why
    return (f"X>={whole}" if op[0] == ">" else f"X<={whole}"), well[0], why


def rightly(t: str) -> list[Guess]:
    """Una binomial de los que lo hacen bien, o de los que lo hacen mal si es por lo que se pregunta."""
    said = list(re.finditer(r"(?P<p>\d+(?:[.,]\d+)?)\s*(?:%|por ciento) de (?:los|las) (?P<noun>[a-zñ]+)(?P<does>[^.;%]*)[.;]", t))
    asks = list(re.finditer(ASK, t))
    if len(said) != 1 or not asks or asks[-1].start() < said[0].end() or (well := _well(said[0]["does"])) is None:
        return []
    m, start = said[0], asks[-1]
    noun = m["noun"]
    asked = re.split(r"[.;?](?!\d)", t[start.end():], maxsplit=1)
    middle = t[m.end():start.start()]
    sizes = re.findall(rf"\b({_K}) (?:de estos |de estas |de esos |de esas )?([a-zñ]+)\b", middle)
    sizes = [_WORDS.get(k) or int(k) for k, w in sizes if stem(w) == stem(noun)]
    if len(sizes) != 1 or len(asked) > 1 and asked[1].strip() or not 0 < (p := Fraction(num(m["p"])) / 100) < 1:
        return []
    n = sizes[0]
    numbers = len(re.findall(r"\d+(?:[.,]\d+)?", t[:start.start()])) - 1 - bool(re.search(rf"\b{n} ", middle))
    known = content(t[:start.start()])
    if limit := _limit(middle, asked[0], n, noun):
        event, right, why = limit
        numbers -= 1
    elif count := _count(asked[0], n, known):
        (event, right), why = count, ""
    else:
        return []
    if numbers:
        return []
    if right != well[0]:
        why = f"{why}. " * bool(why) + f"Se cuenta a los que lo hacen {'bien' if right else 'mal'}: su probabilidad es 1 − {float(p):.10g} = {float(1 - p):.10g}"
        p = 1 - p
    guess = Guess("variable_aleatoria", {"dist": "binomial", "parametros": {"n": n, "p": f"{float(p):.10g}"}, "suceso": f"P({event})"}, why or f"{n} veces lo mismo, cada una con probabilidad {float(p):.10g}: una binomial")
    if re.search(r"\b(?:aproxim\w+|usando|mediante|con) (?:por |a |con |mediante )?(?:la |una )?(?:distribucion )?normal\b", t):
        return [replace(guess, op="aproximacion_normal")]
    return [guess]


_MANY = {"un": 1, "una": 1, "uno": 1} | _WORDS
_KK = rf"(?:un|una|uno|{_K})"
_HAS = r"(?:tenga|tengan|contenga|contengan|haya|salga|salgan|lleve|lleven|tiene|contiene)"


def _inside(text: str, item: str, trait: set[str], size: int) -> str | None:
    """El suceso sobre un paquete: «no tenga aceitunas con la enfermedad», «tenga alguna mala», «al menos dos»."""
    from academic_core.application.math_phrases_chance import _event

    text = re.sub(rf"\b(?:(?:en|de) )?(?:una|un|la|el|cada) {item[0]}[a-z]*\b", " ", text)
    no = len(re.findall(r"\bno\b", text))
    rest = re.sub(rf"\b(?:no|{_HAS}|con|la|las|el|los|que|presenten?|{re.sub('s$', '', item[1])}s?)\b", " ", text)
    e = _event(rest, True, size)
    if e is None and no == 1 and not re.search(r"\d", rest):         # «no tenga aceitunas malas»: ninguna
        event, left = "X=0", rest
    elif e and (no == 0 or no == 1 and e[0] in ("X>=1", "X=0") and re.search(r"\b(?:ningun[oa]?|algun[oa]?)\b", rest)):
        event, left = ("X=0" if no else e[0]), e[1]
    else:
        return None
    said = {stem(w) for w in re.findall(r"[a-zñ]{4,}", left)}
    return event if said and said <= trait else None


def packs(t: str) -> list[Guess]:
    """«Bolsas con 12 aceitunas; una de cada veinte está mala»: cuántas hay en una bolsa, o en cuántas bolsas pasa."""
    asks = list(re.finditer(ASK, t))
    pack = re.search(rf"\b(?P<pack>bolsa|caja|paquete|lote|bote|cesta|sobre|estuche|saco|tableta|docena)s? (?:con|de|que contienen|contienen|tienen|llevan) (?P<k>{_K}) (?P<item>[a-zñ]+)", t)
    if not asks or not pack:
        return []
    start, item = asks[-1], pack["item"]
    share = re.search(rf"(?:\b(?P<a>{_KK}) de cada (?P<b>{_K}) {item}|(?P<p>\d+(?:[.,]\d+)?)\s*(?:%|por ciento) de (?:las|los|estas|estos) {item}) (?P<what>[^.;,\d]+)", t)
    end = re.split(r"[.;?](?!\d)", t[start.end():], maxsplit=1)
    if not share or share.start() > start.start() or len(end) > 1 and end[1].strip() or re.search(r"\bno\b", share["what"]):
        return []
    k = _WORDS.get(pack["k"]) or int(pack["k"])
    p = Fraction(num(share["p"])) / 100 if share["p"] else Fraction(_MANY.get(share["a"]) or int(share["a"]), _WORDS.get(share["b"]) or int(share["b"]))
    if not 0 < p < 1:
        return []
    trait = {stem(w) for w in re.findall(r"[a-zñ]{4,}", share["what"])}
    names = (pack["pack"], item)
    asked = re.sub(r"^\s*(?:que )?", " ", end[0])
    others = re.findall(rf"\b({_K}) {pack['pack']}s\b", t[pack.end():start.start()])
    used = [pack["k"], *others] + ([share["p"]] if share["p"] else [share["a"], share["b"]])
    many = re.search(rf"\b(?P<cmp>al menos|como minimo|como mucho|a lo sumo|mas de|menos de|mas del?|menos del?) (?:el |un )?(?P<r>\d+(?:[.,]\d+)?)(?P<pc>\s*%)?(?: de (?:las|los|estas|estos|esas|esos))? ?{pack['pack']}s\b(?P<rest>.*)", asked)
    if sum(u.isdigit() or "." in u or "," in u for u in used) != len(re.findall(r"\d+(?:[.,]\d+)?", t[:start.start()])):
        return []
    written = f"{p.numerator}/{p.denominator}"
    if many is None:                                         # una sola bolsa
        event = _inside(asked, names, trait, k) if not others else None
        return [Guess("variable_aleatoria", {"dist": "binomial", "parametros": {"n": k, "p": written}, "suceso": f"P({event})"}, f"Cada {pack['pack']} son {k} veces lo mismo, con probabilidad {written}: una binomial")] if event else []
    if len(others) != 1 or re.search(r"\d", many["rest"]) or re.search(r"\bno\b", asked[:many.start()]):
        return []
    event = _inside(re.sub(r"^ (?:distribuid|vendid|compr|repartid)[a-z]+", " ", many["rest"]), names, trait, k)
    if event not in ("X>=1", "X=0"):
        return []
    n = _WORDS.get(others[0]) or int(others[0])
    edge = Fraction(num(many["r"])) * (Fraction(n, 100) if many["pc"] else 1)
    which = many["cmp"]
    outer = f"X>={ceil(edge)}" if which in ("al menos", "como minimo") else f"X<={floor(edge)}" if which in ("como mucho", "a lo sumo") else f"X>={floor(edge) + 1}" if which.startswith("mas") else f"X<={ceil(edge) - 1}"
    none = f"({1 - p})^{k}"
    q = none if event == "X=0" else f"1-{none}"
    why = f"Que en una {pack['pack']} {'no haya ninguna' if event == 'X=0' else 'haya alguna'} tiene probabilidad {q}. Con {n}, una binomial"
    normal = re.search(r"\b(?:aproxim\w+|usando|mediante|con) (?:por |a |con |mediante )?(?:la |una )?(?:distribucion )?normal\b", t)
    return [Guess("aproximacion_normal" if normal else "variable_aleatoria", {"dist": "binomial", "parametros": {"n": n, "p": q}, "suceso": f"P({outer})"}, why)]


__all__ = ["packs", "rightly"]
