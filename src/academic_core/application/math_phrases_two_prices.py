# SPDX-License-Identifier: MIT
"""Lo que se compra y lo que queda: «100 entradas a 8 € y a 5 € por 680 €», «dos bolígrafos y un cuaderno cuestan 5 €, y un bolígrafo…», «los 3/4 de los alumnos son 21», «con 12 litros recorre 200 km».

Cada número del enunciado tiene que tener su sitio; si sobra uno o una palabra que cambia las cuentas, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?"
_K = {"un": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10"}
_COUNT = rf"(?:{_N}|{'|'.join(_K)})"
_EUR = r"(?:€|euros?)"
_END = r"(?:\s*[.,;]\s*(?:¿\s*)?(?P<ask>(?:cuant|cual|calcul|hall|que precio|que numero|determin|averigu|encuentr)[^\d]*))"
_FRACTIONS = {"la mitad": "1/2", "un tercio": "1/3", "la tercera parte": "1/3", "dos tercios": "2/3", "las dos terceras partes": "2/3", "un cuarto": "1/4", "la cuarta parte": "1/4", "tres cuartos": "3/4", "tres cuartas partes": "3/4",
              "las tres cuartas partes": "3/4", "un quinto": "1/5", "la quinta parte": "1/5", "dos quintos": "2/5", "las dos quintas partes": "2/5", "tres quintos": "3/5", "las tres quintas partes": "3/5", "cuatro quintos": "4/5", "la decima parte": "1/10"}
_F = rf"(?:los |las )?(?P<f>\d+/\d+|{'|'.join(sorted(_FRACTIONS, key=len, reverse=True))})"
_KEEPS = r"(?:me |le |nos |les )?(?:quedan?|quedaban?|sobran?|faltan?)"


def _num(w: str) -> str:
    return _K.get(w, w).replace(",", ".")


def _one(w: str) -> str:
    return re.sub(r"(?<=[^aeiou])es$|s$", "", w)


def _written(word: str, text: str, folded: str) -> str:
    """La palabra como está en el enunciado, con sus acentos."""
    at = folded.find(word)
    return text[at:at + len(word)] if at >= 0 and len(text) == len(folded) else word


def _name(w: str) -> str:
    return w[:1].upper() + w[1:]


def _tickets(t: str, raw: str) -> list[Guess]:
    """Cuántas cosas en total, dos precios y el dinero: x + y = N, p·x + q·y = T."""
    money = rf"(?:por|que suman|suman|y (?:se )?(?:recaud\w+|ingres\w+|gan\w+|gast\w+|pag\w+|cobr\w+|obtien\w+|obtuv\w+|saca\w*)|recaudando|que hacen|en total)(?: un total de| en total)? (?P<T>{_N}) ?{_EUR}(?: en total)?"
    bought = r"(?:se (?:han |ha )?(?:vend\w+|compr\w+|pag\w+)|he comprado|compro|compre|hay|tengo|tiene|han vendido|vendo|vendi|vende|venden|vendieron)"
    a = re.fullmatch(rf"(?:[a-zñ ]*?)?{bought} (?P<N>\d+) (?P<w>[a-zñ]+),? (?:un[oa]s )?(?:de|a) (?P<p>{_N}) ?{_EUR} (?:y|e) (?:otr[oa]s )?(?:(?:de|a) )?(?P<q>{_N}) ?{_EUR},? {money}{_END}", t)
    if a:
        names = {"x": f"De {a['p']} €", "y": f"De {a['q']} €"}
        n, p, q, total = a["N"], a["p"], a["q"], a["T"]
    else:
        b = re.fullmatch(rf"(?:(?:el precio de )?(?:una|la|cada|un|el) )?(?P<w>entrada|billete|pase|plaza) (?:de |para )?(?P<A>[a-zñ]+) (?:cuesta|vale|es de|son) (?P<p>{_N}) ?{_EUR},? (?:y|e) (?:(?:una|la|cada|un|el) )?(?:entrada |billete |pase |plaza )?(?:(?:de |para )?(?P<B>[a-zñ]+))(?: cuesta| vale| son)? (?P<q>{_N}) ?{_EUR}"
                         rf"\s*[.,;]\s*(?:si )?(?:se |han |hemos )*(?:ha |han )?(?:vend\w+) (?P<N>\d+)(?: (?:entradas|billetes|pases|plazas))?,? {money}{_END}", t)
        if not b or b["A"] == b["B"]:
            return []
        names = {"x": _name(_written(b["A"], raw, t)), "y": _name(_written(b["B"], raw, t))}
        n, p, q, total = b["N"], b["p"], b["q"], b["T"]
        a = b
    if _num(p) == _num(q) or not re.search(r"\bcuant[oa]s\b|de cada", a["ask"]):
        return []
    return [Guess("resolver", {"ecuaciones": f"x + y = {n}; {_num(p)}*x + {_num(q)}*y = {_num(total)}", "nombres": names, "enteras": True}, f"Una ecuación cuenta {'cuántas' if a['w'].endswith(('as', 'a', 'e')) else 'cuántos'} hay y la otra, el dinero")]


def _baskets(t: str, raw: str) -> list[Guess]:
    """«Dos bolígrafos y un cuaderno cuestan 5 €, y un bolígrafo y tres cuadernos, 10 €»."""
    def basket(i: int, verb: str) -> str:
        return rf"(?P<a{i}>{_COUNT}) (?:kg de |kilos? de |litros? de )?(?P<A{i}>[a-zñ]+) (?:y|mas) (?P<b{i}>{_COUNT}) (?:kg de |kilos? de |litros? de )?(?P<B{i}>[a-zñ]+)(?: (?:me |nos )?(?:cuestan|valen|costaron|han costado|son)){verb},? (?P<T{i}>{_N}) ?{_EUR}"

    m = re.fullmatch(rf"(?:si |por )?{basket(1, '')}\s*(?:,|\.|;)?\s*(?:y |mientras que |pero |por )?{basket(2, '?')}{_END}", t)
    if not m:
        return []
    names = [_one(m["A1"]), _one(m["B1"])]
    second = {_one(m["A2"]): _num(m["a2"]), _one(m["B2"]): _num(m["b2"])}
    if names[0] == names[1] or set(second) != set(names) or not re.search(r"cuanto|precio|cuesta|vale", m["ask"]):
        return []
    if re.search(r"\b(?:diferencia|juntos|en total)\b", m["ask"]):
        return []
    show = [_name(re.sub(r"(?<=[^aeiouáéíóú])es$|s$", "", _written(m[k], raw, t))) for k in ("A1", "B1")]
    return [Guess("resolver", {"ecuaciones": f"{_num(m['a1'])}*x + {_num(m['b1'])}*y = {_num(m['T1'])}; {second[names[0]]}*x + {second[names[1]]}*y = {_num(m['T2'])}", "nombres": {"x": show[0], "y": show[1]}},
                  "Cada compra es una ecuación, con el precio de cada cosa por incógnita")]


def _part(t: str, raw: str) -> list[Guess]:
    """La parte que se sabe, entre la fracción: «los 3/4 de los alumnos son 21», «gasto 2/5 y me quedan 30»."""
    unit = rf"(?: ?(?:{_EUR}|kg|g|km|m|l|litros|kilos|metros|kilometros|[a-zñ]+))?"
    whole = _END.replace("(?P<ask>", "(?:")
    known = re.fullmatch(rf"(?:si )?{_F} (?:del? |de los |de las |de la |de mi |de su |de un |de una )(?P<w>[a-zñ]+)(?: (?:de|del|de la|de un|de una) [a-zñ]+)? (?:son|es|vale|valen|mide|miden|equivalen? a) (?P<v>{_N}){unit}{whole}", t)
    verb = re.fullmatch(rf"{_F} (?:de los |de las |de mis |de sus )(?P<w>[a-zñ]+)(?: de (?:un|una|la|el|mi) [a-zñ]+)? (?P<v1>[a-zñ]+(?: (?:en|el|la|al) [a-zñ]+){{0,2}})\s*[.,;]\s*si (?P<v2>[a-zñ]+(?: (?:en|el|la|al) [a-zñ]+){{0,2}}) (?P<v>{_N})(?: [a-zñ]+)?{whole}", t)
    left = re.fullmatch(rf"(?:si )?(?:me |he |ha |se |ana |luis |juan |una persona |un hombre |una mujer )*(?:he |ha )?(?:gast|perd|pierd|us|consum|vend|com|bebi|regal|lei|leo|recorr)[a-zñ]*,? {_F} (?:de (?:mi|su|un|una|la|el) |de lo que |del )[a-zñ ]+? y (?:aun |todavia )?{_KEEPS}(?: por [a-zñ]+)? (?P<v>{_N}){unit}{whole}", t)
    m = known or verb or left
    if not m or re.search(r"\b(?:resto|despues|luego|otr[oa]s?|mas|menos|probabilidad)\b", t):
        return []
    if verb and verb["v1"].split()[0] != verb["v2"].split()[0]:
        return []
    f = _FRACTIONS.get(m["f"], m["f"])
    up, down = map(int, f.split("/"))
    if not 0 < up < down:
        return []
    if left:
        return [Guess("resolver", f"x - {f}*x = {_num(m['v'])}", "x es lo que había al principio: se le quita la parte y queda lo que se dice")]
    return [Guess("resolver", f"{f}*x = {_num(m['v'])}", "x es el total: su parte vale lo que se dice")]


_STUFF = r"(?:kg|kilos?|g|gramos|l|litros?|ml|metros|m|€|euros?|botes?|latas?|sacos?|cajas?|paquetes?|tazas?|vasos|huevos)"


def _with(t: str, raw: str) -> list[Guess]:
    """«Con 12 litros un coche recorre 200 km. ¿Cuántos litros necesita para 350 km?»: a más de una cosa, más de la otra."""
    m = re.fullmatch(rf"(?:si )?con (?P<a>{_N}) ?(?P<u>{_STUFF})(?: de [a-zñ]+)?,? (?:un |una |el |la |mi )?[a-zñ ]*? ?(?P<b>{_N}) ?(?P<w>[a-zñ€²]+)(?: de [a-zñ]+)?\s*[.,;]\s*(?:¿\s*)?(?P<q>.+)", t)
    if not m or re.search(r"\b(?:horas?|dias?|minutos?|obrer\w+|personas|velocidad|probabilidad|descuento|%|mas|menos|cada)\b", t):
        return []
    u, w = _one(m["u"]), _one(m["w"])
    q = re.fullmatch(rf"cuant[oa]s? (?P<k>[a-zñ€²]+)(?: de [a-zñ]+)? [a-zñ ]*?(?:con|para|por|en)? ?(?:hacer |recorrer |pintar |fabricar |preparar )?(?P<c>{_N}) ?(?P<s>[a-zñ€²]+)(?: de [a-zñ]+)?", m["q"])
    if not q or u == w:
        return []
    asked, given = _one(q["k"]), _one(q["s"])
    if (asked, given) == (w, u):
        a, b = m["a"], m["b"]
    elif (asked, given) == (u, w):
        a, b = m["b"], m["a"]
    else:
        return []
    return [Guess("porcentajes", {"calculo": "regla_tres", "a": _num(a), "b": _num(b), "c": _num(q["c"])}, "Una regla de tres directa")]


def two_prices(text: str) -> list[Guess]:
    raw = re.sub(r"\s+", " ", text).strip(" .?!¿")
    raw = re.sub(r"[?!] *", ". ", raw)
    t = plain(raw)
    if len(t) > 400:
        return []
    for read in (_tickets, _baskets, _part, _with):
        if found := read(t, raw):
            return found
    return []


__all__ = ["two_prices"]
