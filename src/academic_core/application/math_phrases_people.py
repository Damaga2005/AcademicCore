# SPDX-License-Identifier: MIT
"""«Juan tiene 5 cromos más que Ana y entre los dos tienen 25»: dos o tres personas y lo que tiene cada una, también sus edades.

Cada persona es una incógnita y cada trozo de frase tiene que dar una ecuación. Si un trozo no se entiende, si se mezclan cosas distintas o si
no salen tantas ecuaciones como personas, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import num

_N = r"\d+(?:[.,]\d+)?"
_TIMES = {"doble": "2", "triple": "3", "cuadruple": "4", "mitad": "1/2", "tercera parte": "1/3", "cuarta parte": "1/4"}
_K = "|".join(_TIMES)
_HAS = r"(?:tiene|tenia|tendra|posee|lleva|gana|cobra|pesa|mide|ha (?:leido|ganado|ahorrado|marcado|comprado|recogido))"
_ALL = r"(?:entre (?:los|las) (?:dos|tres)|entre ambos|entre ambas|entre todos|entre todas|junt[oa]s|en total|los dos juntos|las dos juntas|ambos|ambas)"
_NOT_NAMES = {"calcula", "halla", "determina", "averigua", "cuantos", "cuantas", "cuanto", "cuanta", "que", "entre", "la", "el", "los", "las", "dentro", "hace", "si", "sabiendo", "se", "en", "juntos", "juntas", "ambos", "ambas", "ahora", "hoy", "actualmente", "un", "una", "y", "su", "sus", "cual", "encuentra", "di", "dos", "tres", "tiene", "hay"}


class _Unread(Exception):
    pass


def _people(said: str) -> list[str]:
    found = []
    for w in re.findall(r"(?<![\w])[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+(?![\w])", said):
        if plain(w) not in _NOT_NAMES and w not in found:
            found.append(w)
    return found


class _Reader:
    def __init__(self, people: list[str]) -> None:
        self.letters = {plain(p): v for p, v in zip(people, "xyz", strict=False)}
        self.who = "|".join(map(re.escape, self.letters))
        self.equations: list[str] = []
        self.things: set[str] = set()
        self.last = ""
        self.pair: tuple[str, str] | None = None

    def thing(self, w: str | None) -> None:
        for k in (w or "").split():
            k = "euro" if k in ("dinero", "€") else k
            if k not in ("de", "edad", "la", "que", "su", "sus", "edades"):
                self.things.add(re.sub(r"(?:es|s)$", "", k))

    def then(self, name: str, shift: str) -> str:
        return f"({self.letters[name]} {shift})" if shift else self.letters[name]

    def clause(self, s: str) -> None:
        """Un trozo con un solo dato; ``shift`` son los años de «dentro de 5 años»."""
        shift = ""
        if m := re.match(r"(?P<w>dentro de|hace) (?P<k>\d+) anos,? ", s):
            shift, s = f"{'+' if m['w'] != 'hace' else '-'} {m['k']}", s[m.end():]
        elif m := re.search(r",? (?P<w>dentro de|hace) (?P<k>\d+) anos$", s):
            shift, s = f"{'+' if m['w'] != 'hace' else '-'} {m['k']}", s[:m.start()]
        tense = {t for t, w in (("+", r"\b(?:tendran?|seran?)\b"), ("-", r"\b(?:tenian?|eran?)\b")) if re.search(w, s)}
        if tense and (len(tense) > 1 or not shift or shift[0] not in tense) or shift and not tense:
            raise _Unread                                                            # «tenía» sin decir cuándo
        s = re.sub(rf"^(?:que |y |ademas |hoy |ahora |actualmente |(?:la )?edad de (?={self.who}))", "", s)
        s = re.sub(rf"^(?={_HAS} )", f"{self.last} ", s) if self.last else s          # «Ana tiene 5 y … »: sigue hablando de ella
        W = rf"(?P<a>{self.who})"
        B = rf"(?:de |la edad de |la de |la que (?:tiene|tenia|tendra) |los que tiene |las que tiene |lo que (?:tiene|gana|cobra|pesa|mide) )*(?P<b>{self.who})(?: (?:tenia|tendra|tiene))?"
        if self.pair and (m := re.fullmatch(rf"(?:{self.pair[0]} )?(?:{_HAS}|es|sera|era) (?:el |la )?(?P<k>{_K}|\d+ veces)(?: que (?:el|ella|la suya|la del otro|la de la otra))?", s)):
            k = _TIMES.get(m["k"]) or m["k"].split()[0]       # «y dentro de 10 años será el doble»: de los mismos dos
            self.equations.append(f"{self.then(self.pair[0], shift)} = {k}*{self.then(self.pair[1], shift)}")
        elif m := re.fullmatch(rf"{W} (?:{_HAS}|es) (?P<n>{_N}) ?(?P<t>[a-zñ€]+)? (?P<s>mas|menos|mayor|menor) que {B}", s):
            sign = "+" if m["s"] in ("mas", "mayor") else "-"
            self.add(m, f"{self.then(m['a'], shift)} = {self.then(m['b'], shift)} {sign} {num(m['n'])}")
        elif m := re.fullmatch(rf"{W} (?:{_HAS}|es) (?:el |la )?(?P<k>{_K}|\d+ veces)(?: de)?(?P<t> (?:la )?[a-zñ]+)?(?: que| de)? {B}", s):
            k = _TIMES.get(m["k"]) or m["k"].split()[0]
            self.add(m, f"{self.then(m['a'], shift)} = {k}*{self.then(m['b'], shift)}")
        elif m := re.fullmatch(rf"{W} {_HAS} (?:tant[oa]s|l[oa]s mism[oa]s)(?P<t> [a-zñ]+)? (?:como|que) {B}", s):
            self.add(m, f"{self.letters[m['a']]} = {self.letters[m['b']]}")
        elif m := re.fullmatch(rf"{W} (?:{_HAS}|es de) (?P<n>{_N}) ?(?P<t>[a-zñ€]+)?", s):
            self.add(m, f"{self.then(m['a'], shift)} = {num(m['n'])}")
        elif not shift and (m := re.fullmatch(rf"(?:{_ALL},? (?:tienen|suman|reunen|poseen|ganan|pesan|cobran|hay|llevan)|(?:la suma de )?(?:sus|las) edades (?:es|suman?|son)|la suma de sus edades es(?: de)?|suman|tienen {_ALL}|tienen) (?P<n>{_N}) ?(?P<t>[a-zñ€]+)?(?: {_ALL})?", s)):
            if re.match(r"tienen \d", s) and not re.search(_ALL, s):
                raise _Unread                                                        # «tienen 5 años»: ¿cada uno?
            if re.search(r"\b(?:dos|ambos|ambas)\b", s) and len(self.letters) != 2 or re.search(r"\btres\b", s) and len(self.letters) != 3:
                raise _Unread
            self.thing(m["t"])
            self.equations.append(" + ".join(self.letters.values()) + f" = {num(m['n'])}")
        else:
            raise _Unread

    def add(self, m: re.Match, equation: str) -> None:
        g = m.groupdict()
        if g.get("b") == m["a"]:
            raise _Unread
        self.last = m["a"]
        if g.get("b"):
            self.pair = (m["a"], g["b"])
        self.thing(g.get("t"))
        self.equations.append(equation)


_KIN = re.compile(r"\b(?:un|una|el|la|su|mi) (padre|madre|hij[oa]|abuel[oa]|niet[oa]|herman[oa]|ti[oa]|sobrin[oa])\b", re.IGNORECASE)


def people(g: dict) -> list[Guess]:
    said = re.sub(r"\s+", " ", g["all"]).strip()
    if len({m[1].lower() for m in _KIN.finditer(said)}) == 2 and not _people(said):      # «un padre… su hijo»: los dos hacen de nombre
        said = _KIN.sub(lambda m: m[1].capitalize(), said)
    names = _people(said)
    t = plain(said)
    if not 2 <= len(names) <= 3 or len(t) != len(said):
        return []
    ask = re.search(rf"(?:^|[.;,] ?|\s)¿?\s*(?:(?:calcula|halla|determina|averigua|encuentra|di) )?(?:cuant[oa]s? (?P<t>[a-zñ]+ )?{_HAS[:-1]}|tienen) cada (?:uno|una)|(?:que|cual es la|la|las) edad(?:es)?(?: (?:tienen?|de))?(?: cada (?:uno|una)| (?:los|las) (?:dos|tres)| ambos)?|cuant[oa]s? (?P<t2>[a-zñ]+ )?{_HAS} (?P<one>[a-zñ]+))\s*[?.]*$", t)
    if not ask:
        return []
    r = _Reader(names)
    r.thing(ask["t"] or ask["t2"])
    if ask["one"] and ask["one"] not in r.letters:
        return []
    before = re.sub(r"\b(?:calcula|halla|determina|averigua|encuentra|di)\s*$", "", t[:ask.start()].rstrip(" ¿")).strip(" .,;")
    pieces = [p for s in re.split(r"[.;]\s+", before) for p in re.split(rf",? (?:y|pero|mientras que) (?!(?:{r.who})(?: (?:juntos|suman|tienen)|$))|, (?=(?:{r.who}|{_ALL}|la suma|suman|dentro|hace)\b)(?<!anos, )", re.sub(r"^(?:sabemos |se sabe )?(?:que )?", "", s)) if p.strip()]
    try:
        for p in pieces:
            r.clause(p.strip(" ,"))
    except _Unread:
        return []
    if len(set(r.equations)) != len(r.letters) or len(r.equations) != len(r.letters) or len(r.things) > 1:
        return []
    money = r.things & {"euro", "€", "kg", "kilo", "cm", "metro"}
    entry = {"ecuaciones": "; ".join(r.equations), "nombres": dict(zip(r.letters.values(), names, strict=True))} | ({} if money else {"enteras": True})
    return [Guess("resolver", entry, "Una ecuación por cada dato, con lo de cada persona como incógnita")]


RULES = ((rf"(?P<all>(?=.*\b(?:{_HAS}|tienen)\b)(?=.*(?:\bcuant|\bedad)).*\d.*)", people),)

__all__ = ["RULES", "people"]
