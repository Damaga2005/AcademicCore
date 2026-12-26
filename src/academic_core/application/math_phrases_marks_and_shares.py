# SPDX-License-Identifier: MIT
"""La nota media, la que cuenta por partes y la que falta; velocidad media de dos tramos; subir y bajar un precio; repartos; un rectángulo por su perímetro; y cuentas dichas con «más» y «entre»."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_daily_measures import _COUNT, _L, _N, _v

_MARK = rf"(?:(?:un|una|el) )?({_N})(?! ?%)"
_PC = rf"({_N}) ?(?:%|por ciento)"
_ASK_MARK = r"(?:que|cual es (?:la|mi)|cuanto es (?:la|mi)|calcula (?:la|mi)|halla (?:la|mi)) (?:nota )?(?:media|nota)(?: final)?(?: (?:tengo|tiene|me queda|le queda|saco|saca|he sacado|sale|me sale))?|cual es mi media|cuanto me queda(?: de (?:nota|media))?"


def _average(t: str) -> list[Guess]:
    """«He sacado un 6, un 7 y un 9. ¿Qué media tengo?»"""
    m = re.fullmatch(rf"(?:si )?(?:he sacado|tengo|saco|ha sacado|mis notas son|las notas son|mis notas han sido)(?: notas de)? (?P<l>{_MARK}(?:(?:, | y | e |, y ){_MARK})+)(?: en [a-zñ ]+)?[.,;:] (?:{_ASK_MARK})", t)
    if not m:
        return []
    marks = [_v(x) for x in re.findall(_N, m["l"])]
    return [Guess("evaluar", f"({' + '.join(marks)})/{len(marks)}", "Se suman y se divide entre las que son; todas cuentan igual")]


def _weighted(t: str) -> list[Guess]:
    """«Si el examen vale el 70 % y el trabajo el 30 %, y tengo un 5 y un 9, ¿qué nota me queda?»"""
    m = re.fullmatch(rf"(?:si )?(?:el|la|los|las) (?P<w>[a-zñ ]+? (?:vale|cuenta|valen|cuentan|pesa|es) (?:un |el )?{_PC}(?:(?:, | y |, y )(?:el|la|los|las) [a-zñ ]+?(?: (?:vale|cuenta|valen|cuentan|pesa|es))? (?:un |el )?{_PC})+)[.,;]? (?:y )?(?:si )?(?:he sacado|tengo|saco|ha sacado) (?P<l>{_MARK}(?:(?:, | y |, y ){_MARK})+)(?: respectivamente)?[.,;] (?:{_ASK_MARK})", t)
    if not m:
        return []
    weights, marks = re.findall(rf"({_N}) ?(?:%|por ciento)", m["w"]), re.findall(_N, m["l"])
    if len(weights) != len(marks) or sum(Fraction(_v(w)) for w in weights) != 100:
        return []
    return [Guess("evaluar", "(" + " + ".join(f"{_v(w)}*{_v(x)}" for w, x in zip(weights, marks, strict=True)) + ")/100", "Cada nota por lo que cuenta, en el orden en que se dicen")]


def _needed(t: str) -> list[Guess]:
    """«¿Qué nota necesito en el final si vale el 60 % y tengo un 4 en el parcial para aprobar con un 5?»"""
    m = re.fullmatch(rf"(?:que|cuanto) (?:nota )?(?:necesito|tengo que sacar|debo sacar|he de sacar) en el (?:examen )?(?:final|segundo|examen)(?: examen)?,? si (?:vale|cuenta|pesa) (?:un |el )?{_PC},? y (?:tengo|he sacado|saque) {_MARK} en (?:el|la|lo) [a-zñ ]+?,? para (?:aprobar|sacar|tener)(?: (?:con |de media )?{_MARK})?(?: de media| en total)?", t) 
    if not m:
        return []
    if m[3] is None and "aprobar" not in t:
        return []
    goal = _v(m[3]) if m[3] else "5"
    w, have = _v(m[1]), _v(m[2])
    if not 0 < Fraction(w) < 100:
        return []
    return [Guess("evaluar", f"(100*{goal} - (100 - {w})*{have})/{w}", "Lo que falta para llegar, entre lo que cuenta el que queda" + ("" if m[3] else "; se aprueba con un 5"))]


def _two_legs(t: str) -> list[Guess]:
    """«Hace 100 km en 1 h y luego 50 km en 1 h. ¿Velocidad media?»: todo el camino entre todo el tiempo."""
    leg = rf"({_N}) ?(?:km|kilometros) (?:en|durante) (?:los |las )?({_N}|una|dos|tres|media) ?(h|horas?|min|minutos)"
    m = re.fullmatch(rf"(?:un |una |el |la )?[a-zñ]+ (?:hace|recorre|ha hecho|ha recorrido|recorrio|hizo|va) (?:primero )?{leg}(?:,? y (?:luego |despues |a continuacion )?|, (?:luego |despues ))(?:otros |recorre |hace )?{leg}[.,;] (?:(?:que|cual es su|cual es la|cual fue su|cual ha sido su|calcula su|calcula la|halla su|halla la) )?velocidad media(?: (?:lleva|ha llevado|llevo|total|de todo el (?:viaje|recorrido|trayecto)|del (?:viaje|recorrido|trayecto)))?", t)
    if not m:
        return []
    a, ta, ua, b, tb, ub = m.groups()
    hours = [("1/2" if x == "media" else _v(x)) + ("/60" if u.startswith("min") else "") for x, u in ((ta, ua), (tb, ub))]
    if "media" in (ta, tb) and any(x == "media" and u.startswith("min") for x, u in ((ta, ua), (tb, ub))):
        return []
    return [Guess("evaluar", f"({_v(a)} + {_v(b)})/({hours[0]} + {hours[1]})", "Todo el camino entre todo el tiempo, no la media de las dos velocidades; en km/h")]


_UP, _DOWN = r"(?:sub\w+|aument\w+|increment\w+|encarec\w+)", r"(?:baj\w+|rebaj\w+|disminu\w+|descuent\w+|reduc\w+|abarat\w+)"


def _up_and_down(t: str) -> list[Guess]:
    """«Subo el precio un 10 % y luego lo bajo un 10 %. ¿Cómo queda?»"""
    m = re.fullmatch(rf"(?:si )?(?:se |me )?(?P<a>{_UP}|{_DOWN}) (?:el|un) (?:precio|sueldo|valor)(?: de [a-zñ ]+?)? (?:un |el )?{_PC}(?:,)? y (?:luego|despues|a continuacion|mas tarde) (?:se )?(?:lo |le )?(?P<b>{_UP}|{_DOWN}) (?:un |el |otro )?{_PC}[.,;] (?:como queda(?: al final)?|que (?:variacion|cambio)(?: total)?(?: hay| tiene| ha tenido)?|cuanto ha (?:cambiado|variado)(?: en total)?|queda (?:igual|como al principio))", t)
    if not m:
        return []
    signs = [(-1 if re.fullmatch(_DOWN, m[k]) else 1) for k in "ab"]
    return [Guess("porcentajes", {"calculo": "encadenadas", "porcentajes": [f"{'-' if s < 0 else ''}{_v(p)}" for s, p in zip(signs, (m[2], m[4]), strict=True)]}, "Los porcentajes no se suman: el segundo se aplica a lo que ya ha cambiado")]


def _shares(t: str) -> list[Guess]:
    """«Tres amigos se reparten 120 € en proporción a 2, 3 y 5» y «reparte 100 caramelos entre 3 hijos y sobra 1»."""
    who = rf"(?P<n>{_COUNT}) [a-zñ]+"
    m = re.fullmatch(rf"{who} se reparten ({_N}) ?(?:€|euros|[a-zñ]+) (?:en proporcion|proporcionalmente|en partes proporcionales) a (?P<l>{_N}(?:, {_N})*(?: y {_N}))[.,;] cuanto (?:le )?(?:toca|corresponde|recibe|se lleva)(?: a)? cada uno", t)
    if m:
        parts = re.findall(_N, m["l"])
        return [Guess("porcentajes", {"calculo": "reparto", "total": _v(m[2]), "partes": [_v(p) for p in parts], "inverso": False}, "Cada uno según su parte")] if str(len(parts)) == _v(m["n"]) else []
    m = re.fullmatch(rf"(?:un|una|el|la) [a-zñ]+ reparte (\d+) [a-zñ]+ entre (?:sus )?{who} y (?:le )?sobran? (\d+|uno|una|dos|tres)[.,;] cuant[oa]s (?:[a-zñ]+ )?(?:le )?(?:toca|tocan|corresponden|recibe|da)(?: a)? cada uno", t)
    if m:
        total, n, rest = int(m[1]), int(_v(m["n"])), int({"uno": "1"}.get(m[3], _v(m[3])))
        return [Guess("evaluar", f"({total} - {rest})/{n}", "Lo repartido, sin lo que sobra, entre los que son")] if n and rest < n and (total - rest) % n == 0 else []
    return []


def _rectangle(t: str) -> list[Guess]:
    """«Un rectángulo tiene 24 m de perímetro y mide el doble de largo que de ancho. ¿Qué área tiene?»"""
    size = rf"(?:tiene |mide |con |de )?(?:un perimetro de ({_N}) ?({_L})|({_N}) ?({_L}) de perimetro)"
    ratio = r"(?:y |que )?(?:mide |es |tiene )?el (doble|triple) (?:de )?(?:largo|base|alto) que (?:de )?(?:ancho|altura|alto|base)"
    m = re.fullmatch(rf"(?:un |el )?(?:rectangulo|campo rectangular|terreno rectangular|jardin rectangular) {size},? {ratio}[.,;] (?P<ask>(?:que|cual es (?:el|la|su)|calcula (?:el|la|su)|halla (?:el|la|su)) (?:area|superficie)(?: tiene)?|cuanto miden? (?:sus lados|de largo y de ancho|cada lado)|(?:cuales son )?sus (?:medidas|dimensiones)|que (?:medidas|dimensiones) tiene)", t)
    if not m:
        return []
    p, u = (m[1], m[2]) if m[1] else (m[3], m[4])
    k = {"doble": "2", "triple": "3"}[m[5]]
    if re.search(r"area|superficie", m["ask"]):
        return [Guess("evaluar", f"{k}*({_v(p)}/(2*({k} + 1)))^2", f"El ancho sale del perímetro, y el área es {k} veces su cuadrado; en {u}²")]
    return [Guess("resolver", {"ecuaciones": f"x = {k}*y; 2*x + 2*y = {_v(p)}"}, f"x es el largo e y el ancho; en {u}")]


_NUMBER = r"[-−]?\d+(?:[.,]\d+)?(?:/\d+)?"
_BETWEEN = {"mas": "+", "menos": "-", "por": "*", "entre": "/", "dividido entre": "/", "dividido por": "/", "multiplicado por": "*"}


def _said_sum(t: str) -> list[Guess]:
    """«¿Cuánto es 3/4 más 2/5?»"""
    op = "|".join(sorted(_BETWEEN, key=len, reverse=True))
    m = re.fullmatch(rf"(?:cuanto (?:es|son|da|vale)|calcula|haz|resuelve) ({_NUMBER}(?: (?:{op}) {_NUMBER})+)", t)
    if not m:
        return []
    pieces = re.split(rf" ({op}) ", m[1])
    numbers = [f"({p.replace(',', '.').replace('−', '-')})" if re.search(r"[/\-−]", p) else p.replace(",", ".") for p in pieces[::2]]
    return [Guess("simplificar", numbers[0] + "".join(f" {_BETWEEN[o]} {n}" for o, n in zip(pieces[1::2], numbers[1:], strict=True)), "La cuenta que se dice, con sus prioridades: primero «por» y «entre»")]


def marks_and_shares(text: str) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r"\s*[?!] *", ". ", t).replace("¿", "").replace("  ", " ")
    if len(t) > 300:
        return []
    for read in (_average, _weighted, _needed, _two_legs, _up_and_down, _shares, _rectangle, _said_sum):
        if out := read(t):
            return out
    return []


__all__ = ["marks_and_shares"]
