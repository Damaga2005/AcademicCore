# SPDX-License-Identifier: MIT
"""«Un touchdown vale 6 puntos, un field goal 3… ¿Cuántos de cada?»: problemas de sistemas en los que se cuentan cosas con nombre.

Las incógnitas son lo que se pregunta. Cada frase con un número o con «el doble», «tantos como», «la suma de» tiene que dar una ecuación:
si una no se entiende, o si no salen tantas ecuaciones como incógnitas, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import num

_N = r"\d+(?:[.,]\d+)?"
_WORDS = {"dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10"}
_TIMES = {"doble": "2", "triple": "3", "cuadruple": "4", "quintuple": "5", "mitad": "1/2", "tercio": "1/3", "tercera parte": "1/3", "cuarta parte": "1/4", "quinta parte": "1/5"}
_UNIT = r"(?:€|euros?|centimos?|puntos?|kg|kilos?|gramos?|litros?|metros?|minutos?|horas?|plazas?|personas?|ruedas?|patas?)"
_LOSE = r"(?:restan?|quitan?|descuentan?)"
_WORTH = rf"(?:{_LOSE}|suman?|valen?|cuestan?|costaba|costaban|costo|costaron|pesan?|tienen?|dan?|se (?:pagan?|venden?|vendieron)(?: a)?|a|con|de|son)"
#: lo que sabe cualquiera y el enunciado no dice
_LIMBS = {"pata": {2: "gallina gallo pollo pato pavo avestruz oca ganso paloma pajaro ave", 4: "conejo vaca oveja cabra caballo cerdo perro gato burro cordero elefante leon"},
          "rueda": {2: "moto bicicleta bici motocicleta", 3: "triciclo", 4: "coche automovil turismo"}}
_IS = r"(?:es|son|fue|fueron|era|eran|coincide con|coincidio con|coinciden con|es igual a|fue igual a|equivale a|hay)"
_HINT = re.compile(rf"\d|\b(?:{'|'.join(_TIMES)}|suma|veces|tant[oa]s|mism[oa] (?:numero|cantidad)|mas que|menos que|mas .{{1,40}} que|menos .{{1,40}} que)\b")


def _one(w: str) -> str:
    """La raíz con la que se comparan: «field goals» y «field goal», «coches» y «coche»."""
    return " ".join(re.sub(r"(?<=[^aeiou])es?$|s$", "", p) if len(p) > 3 else p for p in w.split())


def _names(t: str) -> tuple[list[str], str] | None:
    """(las incógnitas, lo que va delante de la pregunta)."""
    q = None
    for q in re.finditer(r"(?:^|[.;,?] ?|\s)(?:(?:hall\w+|calcul\w+|determin\w+|averigu\w+|encuentr\w+|di|obten\w*|indi\w+)\s+)?(?:el numero de|la cantidad de|cuant[oa]s)\s+(?P<all>[^.?;]+)[.?;]?\s*$", t):
        pass
    if q is None:
        return None
    all_ = re.split(r"\s+(?:hay|habia|tiene|tenia|ha|han|se|son|compr\w+|vend\w+|anotad\w+|vendid\w+|comprad\w+|conseguid\w+|de cada|que|por|en)\b", q["all"])[0]
    names = [_one(re.sub(r"^(?:cuant[oa]s|el numero de|de|los|las) ", "", w.strip())) for w in re.split(r"\s*,\s*(?:y |e )?|\s+(?:y|e)\s+", all_) if w.strip()]
    if not 2 <= len(names) <= 4 or len(set(names)) != len(names) or any(len(n) < 3 or len(n.split()) > 4 for n in names):
        return None
    return names, t[:q.start() + 1]


def _times(k: str, inner: str) -> str:
    return f"{k}*{inner}" if len(inner) == 1 else f"{k}*({inner})"


class _Reader:
    def __init__(self, names: list[str]) -> None:
        self.letters = dict(zip(names, "xyzw", strict=False))
        self.worth: dict[str, tuple[str, str]] = {}
        self.equations: list[str] = []
        self.totals: list[tuple[str, str]] = []

    def name(self, text: str) -> str | None:
        """De qué incógnita habla un trozo que solo la nombra."""
        text = re.sub(r"\b(?:numero|cantidad|de|del|los|las|el|la|entradas?|billetes?|monedas?|anotad[oa]s|conseguid[oa]s|vendid[oa]s|comprad[oa]s|obtenid[oa]s|marcad[oa]s|hay|que)\b", " ", text)
        text = _one(re.sub(r"\s+", " ", text).strip())
        hits = [v for n, v in self.letters.items() if text == n or text == self.short(n)]
        return hits[0] if len(hits) == 1 else None

    def short(self, name: str) -> str:
        return _one(re.sub(r"^(?:entradas?|billetes?|monedas?) (?:de )?|^de ", "", name))

    def quantity(self, text: str) -> str | None:
        """«el doble de field goals», «la suma de A y B», «cuatro veces el número de C», «5»."""
        text = text.strip(" ,")
        if m := re.fullmatch(rf"(?:el |la |un |una )?(?P<k>{'|'.join(_TIMES)}) (?:de |del )?(?P<r>.+)", text):
            inner = self.quantity(m["r"])
            return _times(_TIMES[m["k"]], inner) if inner else None
        if m := re.fullmatch(rf"(?P<k>{_N}|{'|'.join(_WORDS)}) veces (?P<r>.+)", text):
            inner = self.quantity(m["r"])
            return _times(_WORDS.get(m["k"]) or num(m["k"]), inner) if inner else None
        if m := re.fullmatch(r"(?:la suma (?:de |del )|entre )?(?P<a>.+?) (?:y|e|mas) (?P<b>.+)", text):
            both = [self.quantity(p) for p in (*m["a"].split(","), m["b"])]
            return " + ".join(b for b in both if b) if all(both) else None
        return num(text) if re.fullmatch(_N, text) else self.name(text)

    def relation(self, s: str) -> str | None:
        many = rf"(?P<n>{_N}|{'|'.join(_WORDS)}|un|una)"
        if m := re.fullmatch(rf"(?:hay|habia|tiene|tenia|se han \w+|ha \w+|han \w+)?\s*{many} (?P<a>.+?) (?P<s>mas|menos) que (?P<b>.+)", s):
            a, b = self.name(m["a"]), self.name(m["b"])
            return f"{a} = {b} {'+' if m['s'] == 'mas' else '-'} {self.count(m['n'])}" if a and b and a != b else None
        if m := re.fullmatch(r"(?:hay|habia|tiene|tenia|se han \w+|ha \w+|han \w+)?\s*(?:tant[oa]s|(?:el mismo numero|la misma cantidad) de) (?P<a>.+?) (?:como|que) (?:de )?(?P<b>.+)", s):
            a, b = self.name(m["a"]), self.name(m["b"])
            return f"{a} = {b}" if a and b and a != b else None
        if m := re.fullmatch(rf"(?:hay|habia|tiene|tenia|se han \w+|ha \w+|han \w+)?\s*(?:el |la )?(?P<k>{'|'.join(_TIMES)}|{_N} veces|(?:{'|'.join(_WORDS)}) veces) (?:(?:mas|menos) )?(?:de )?(?P<a>.+?) que (?:de )?(?P<b>.+)", s):
            a, b = self.name(m["a"]), self.name(m["b"])
            k = _TIMES.get(m["k"]) or _WORDS.get(m["k"].split()[0]) or num(m["k"].split()[0])
            return f"{a} = {k}*{b}" if a and b and a != b and not re.search(r"veces (?:mas|menos)", s) else None
        for m in re.finditer(rf"\s{_IS}\s", s):
            a, b = self.quantity(s[:m.start()]), self.quantity(s[m.end():])
            if a and b and (a in "xyzw" or "x" in a + b or "y" in a + b):
                return f"{a} = {b}"
        return None

    def count(self, w: str) -> str:
        return _WORDS.get(w) or ("1" if w in ("un", "una") else num(w))

    def prices(self, s: str) -> bool:
        """«un touchdown vale 6 puntos, un field goal 3 puntos y un extra point 1 punto»."""
        found, unit, last = {}, "", 0
        for n in sorted(self.letters, key=len, reverse=True):
            short = re.escape(self.short(n))
            m = re.search(rf"\b(?:(?:cada|un|una|los|las|el|la|de) )*(?:(?:entradas?|billetes?|monedas?) (?:de )?)?{short}(?:e?s)?(?: {_WORTH})* (?P<v>{_N}) ?(?P<u>{_UNIT})?(?![a-zñ])", s)
            if m is None:
                return False
            found[n], unit, last = "-" * bool(re.search(rf"\b{_LOSE}\b", m[0])) + num(m["v"]), m["u"] or unit, max(last, m.end())
        if len(re.findall(_N, s)) != len(found) or not re.search(rf"\b{_WORTH}\b", s) or not unit:
            return False
        self.worth = {n: (v, unit) for n, v in found.items()}
        return True

    def total(self, s: str) -> bool:
        """«ha anotado 63 puntos», «en total hay 20»."""
        m = re.fullmatch(rf"(?:.*\b(?:ha|han|se|en total|total|recaud\w+|gast\w+|pag\w+|cuestan?|suman?|hay|habia|tiene|tenia|vend\w+|compr\w+|obten\w+|obtuv\w+|consigu\w+|pesan?|son|entre)\b.*?|)\s*(?:de )?(?P<v>{_N}) ?(?P<u>[a-zñ€]+)?(?P<rest>.*)", s)
        if not m or re.search(r"\d|\b(?:mas|menos|al menos|como maximo|como minimo)\b", s.replace(m["v"], "", 1)):
            return False
        self.totals.append((num(m["v"]), _one(m["u"] or "")))
        return True


def counted(g: dict) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(g["all"]).replace("¿", " ")).strip()
    asked = _names(t)
    if asked is None or re.search(r"\b(?:probabilidad|edad|anos|ecuacion|matriz|vector|funcion|%|por ciento|maxim\w+|minim\w+)\b|%|=", t):
        return []
    names, before = asked
    written = re.sub(r"\s+", " ", g["all"].replace("¿", " ")).strip()

    def shown(name: str, one: bool = False) -> str:
        """El nombre como está escrito, con sus acentos."""
        found = re.findall(rf"(?<![a-zñ]){re.escape(name).replace(chr(92) + ' ', '[a-z]* ')}(?:e?s?)(?![a-zñ])", t)
        word = (min if one else max)(found, key=len) if found else name
        at = t.rfind(word)
        word = written[at:at + len(word)] if len(written) == len(t) and at >= 0 else word
        if one:
            return re.sub("s$", "", word)
        head = names[0].split(" de ")[0]                     # «entradas de adulto y de niño»: las segundas también son entradas
        return f"{shown(names[0]).split(' de ')[0].lower()} de {word}" if " de " in names[0] and name != names[0] and not name.startswith(head) else word

    r = _Reader(names)
    coins = [re.fullmatch(rf"(?:(?:moneda|billet) de )?(?P<v>{_N}) ?(?P<u>€|euros?|centimos?)", n) for n in names]
    if all(coins) and len({c["u"] for c in coins}) == 1:     # «30 monedas de 1 € y de 2 €»: el valor va en el nombre
        r.worth = {n: (num(c["v"]), c["u"]) for n, c in zip(names, coins, strict=True)}
        before = re.sub(r"\b(monedas|billetes) de " + r" ?(?:,|y|e) ?(?:monedas |billetes )?de ".join(rf"{re.escape(c['v'])} ?(?:€|euros?|centimos?)" for c in coins), r"\1", before)
    pieces = [p.strip(" ,") for p in re.split(r"[.;:](?!\d)", before) if p.strip(" ,")]
    pieces = [re.sub(r"^(?:ademas|tambien|y|se sabe que|sabiendo que|si|segun [^,]*,|en total,)\s+", "", re.sub(r"^(?:ademas|tambien),? ", "", p)) for p in pieces]
    for p in pieces:
        if not _HINT.search(p):
            continue
        for q in [p] if r.prices(p) or r.relation(p) else re.split(r",? (?:y|pero|con un total de) (?=(?:en total|ha |han |se |hay |tiene |el doble|el triple|la suma|\d))|, (?=(?:en total|se |hay |ha |han |\d))", p):
            q = re.sub(rf"^(?:{_NOISE} )+", "", q.strip(" ,"))
            if r.worth and q == p and r.prices(p):
                continue
            if eq := r.relation(q):
                r.equations.append(eq)
            elif not (r.prices(q) or r.total(q)):
                return []
    letters, known = r.letters, ""
    if sum(not re.fullmatch(_UNIT, u or "-") or u == "persona" for _v, u in r.totals) > 1:
        return []                                            # «50 habitaciones y 87 camas»: una de las dos no cuenta cosas
    if not r.worth and (limb := next((_one(u) for _v, u in r.totals if _one(u) in _LIMBS), None)):
        each = {n: next((str(k) for k, who in _LIMBS[limb].items() if n in map(_one, who.split())), "") for n in names}
        if not all(each.values()):
            return []
        r.worth = {n: (k, limb + "s") for n, k in each.items()}
        known = " Se cuenta con que " + " y ".join(f"cada {shown(n, one=True)} tiene {k} {limb}s" for n, k in each.items()) + "."
    for v, unit in r.totals:
        if r.worth and unit and unit == _one(next(iter(r.worth.values()))[1].replace("euros", "euro")) or unit == "€" and r.worth:
            r.equations.append(" + ".join(x if r.worth[n][0] == "1" else f"{r.worth[n][0]}*{x}" for n, x in letters.items()).replace("+ -1*", "- ").replace("+ -", "- ") + f" = {v}")
        elif unit in {_one(n) for n in names} or re.fullmatch(_UNIT, unit or "-") and unit != "persona":
            return []
        else:
            r.equations.append(" + ".join(letters.values()) + f" = {v}")
    if any(u == _one("preguntas") for _v, u in r.totals) and not re.search(r"\btod[oa]s\b", t):
        known += " Se cuenta con que no se deja ninguna en blanco."
    if len(r.equations) != len(names) or len(set(r.equations)) != len(names):
        return []
    return [Guess("resolver", {"ecuaciones": "; ".join(r.equations), "nombres": {x: shown(n)[:1].upper() + shown(n)[1:] for n, x in letters.items()}, "enteras": True} | ({"se_supone": known.strip()} if known else {}), f"Una ecuación por cada dato.{known}")]


_NOISE = r"(?:ademas|se sabe que|tambien|que|de uno de los dos equipos)"
RULES = ((r"(?P<all>.*\b(?:cuant[oa]s|el numero de|la cantidad de) .+\b(?:y|e)\b.+)", counted),)

__all__ = ["RULES"]
