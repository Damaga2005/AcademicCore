# SPDX-License-Identifier: MIT
"""Problemas de letra cortos: dos números de los que se sabe la suma y la diferencia, un rectángulo por su perímetro, una media a la que se añade un dato, el precio antes del descuento y un capital a interés compuesto."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?(?:/\d+)?"
_FAR = {"doble": "2", "triple": "3", "cuadruple": "4", "mitad": "1/2"}
_EUR = r" ?(?:€|euros?)?"


def _v(text: str) -> str:
    return text.replace(",", ".")


def _pair(equations: list[str], names: dict[str, str], why: str) -> list[Guess]:
    return [Guess("resolver", {"ecuaciones": "; ".join(equations), "nombres": names}, why)]


def _two_numbers(t: str) -> list[Guess]:
    """«Dos números suman 35 y se diferencian en 7»; «la suma es 35 y uno es el doble del otro»."""
    m = re.fullmatch(r"(?:halla |calcula |encuentra |busca )?(?:la suma de )?dos numeros (?:que |cuya |tales que |naturales )*(?P<rest>.+?)(?:\W+(?:cuales son|que numeros son|halla\w*|calcula\w*|cuanto vale cada uno)(?: los numeros| dichos numeros| esos numeros)?)?", t)
    if not m:
        return []
    equations = []
    for piece in re.split(r",? (?:y|e|pero) (?:que |cuya |su |la )*|, ", m["rest"]):
        p = piece.strip(" .,:")
        if s := re.fullmatch(rf"(?:suman|suma (?:es|sea|vale)|es|sumen) ({_N})", p):
            equations.append(f"x + y = {_v(s[1])}")
        elif s := re.fullmatch(rf"(?:se (?:diferencian|llevan|diferencien)(?: en)?|(?:la |su )?diferencia (?:es|sea|vale)(?: de)?|restan) ({_N})", p):
            equations.append(f"x - y = {_v(s[1])}")
        elif s := re.fullmatch(rf"(?:producto (?:es|sea|vale)|multiplicados dan) ({_N})", p):
            equations.append(f"x*y = {_v(s[1])}")
        elif s := re.fullmatch(rf"(?:uno (?:es|sea|vale)|el mayor es) (?:el |la )?({'|'.join(_FAR)}) (?:que el|del) (?:otro|menor)", p):
            equations.append(f"x = {_FAR[s[1]]}*y")
        else:
            return []
    if len(equations) != 2 or len({e.split("=")[0] for e in equations}) != 2:
        return []
    return _pair(equations, {"x": "Uno", "y": "El otro"}, "Una ecuación por cada dato: x e y son los dos números")


def _rectangle(t: str) -> list[Guess]:
    if not re.search(r"\brectang", t) or not re.search(r"\b(?:dimensiones|cuanto miden?|medidas|longitud de (?:sus|los) lados|sus lados|area|ancho y (?:el )?largo|largo y (?:el )?ancho)\b", t) or re.search(r"\b(?:triangulo|diagonal|cuadrado|inscrit|prisma|aumenta|disminuye|valla|maxim|minim)", t):
        return []
    p = re.search(rf"(?:perimetro (?:es |mide |vale |de )*({_N})|({_N}) ?(?:cm|m|metros|centimetros|dm|km) de perimetro)", t)
    d = re.search(rf"({_N}) ?(?:cm|m|metros|centimetros|dm|km) mas (?:de )?(?P<a>largo|ancho|alto) que (?:de )?(?P<b>largo|ancho|alto)\b|(?:el )?(?P<c>largo|ancho|alto|base|altura)(?: (?:de|en) (?:un|el) rectangulo)? (?:es|mide) (?:el )?(?P<k>doble|triple)(?: de largo)? (?:que|de|del) (?:el |la |su |de )*(?P<e>largo|ancho|alto|base|altura)|(?P<f>largo|ancho|alto) (?:es|mide) ({_N}) ?(?:cm|m|metros|centimetros) mas que (?:el |la |su )?(?P<g>largo|ancho|alto)", t)
    if not p or not d or len(re.findall(_N, t)) != 1 + (d["k"] is None):
        return []
    big, small = (d["a"], d["b"]) if d["a"] else (d["c"], d["e"]) if d["c"] else (d["f"], d["g"])
    if big == small:
        return []
    far = f"x = {_FAR[d['k']]}*y" if d["k"] else f"x = y + {_v(d[1] or d[8])}"
    return _pair([f"2*x + 2*y = {_v(p[1] or p[2])}", far], {"x": big.capitalize(), "y": small.capitalize()}, "El perímetro es la suma de los cuatro lados")


def _new_average(t: str) -> list[Guess]:
    m = re.fullmatch(rf"la media (?:aritmetica )?de (\d+) (?:numeros|datos|notas|examenes|valores) es (?:de )?({_N})\W+(?:si )?(?:se |le )?(?P<w>anad\w+|agreg\w+|quit\w+|elimin\w+) (?:un |el |una |la |otro |otra |uno )*(?:numero |dato |nota |valor )?(?:que (?:es|vale) |de |igual a )?({_N}),?\W+(?:calcula |halla )?(?:cual (?:es|sera)|cuanto (?:es|vale|sera)|como queda|que media queda)?(?: ahora)?(?: la)?(?: nueva)?(?: media)?(?: ahora| nueva)?", t)
    if not m:
        return []
    more = m["w"][0] == "a"
    n = int(m[1])
    if not more and n < 2:
        return []
    return [Guess("evaluar", f"({n}*{_v(m[2])} {'+' if more else '-'} {_v(m[4])})/({n} {'+' if more else '-'} 1)", f"Los {n} suman {n}·{m[2]}; se {'añade' if more else 'quita'} {m[4]} y se reparte entre {n + 1 if more else n - 1}")]


def _paid(t: str) -> list[Guess]:
    """«He pagado 45 € por una camisa con un descuento del 25 %. ¿Cuánto costaba?»"""
    m = re.fullmatch(rf"(?:he pagado|pague|pago|pagamos|hemos pagado|me ha costado|se paga|ha costado) ({_N}){_EUR} (?:por |en )?(?:un|una|unos|unas|el|la) [^\d.;]*?\b(?P<w>rebajad[oa]|rebaja|descuento)[^\d.;]*?({_N}) ?(?:%|por ciento)\W+(?:cuanto|que precio|cual era)[^.\d]*\b(?:costaba|valia|era|tenia|antes|original|inicial|sin)\b[^\d]*", t)
    if not m or not 0 < float(_v(m[3])) < 100 or "iva" in t.split():
        return []
    return [Guess("evaluar", f"{_v(m[1])}/(1 - {_v(m[3])}/100)", f"El precio de antes, por 1 − {m[3]}/100, da lo que se paga")]


def _compound(t: str) -> list[Guess]:
    m = re.search(rf"\b(?:pone|pongo|deposit\w+|inviert\w+|ingres\w+|mete|meto|colocan?) (?:un capital de )?({_N}){_EUR}\b[^\d]*?({_N}) ?(?:%|por ciento)(?P<how>[^\d.;?]*)", t) or re.search(rf"\b(?:pone|pongo|deposit\w+|inviert\w+|ingres\w+|mete|meto|colocan?) (?:un capital de )?({_N}) ?€[^\d]*?({_N}) ?(?:%|por ciento)(?P<how>[^\d.;?]*)", t)
    years = re.search(r"\b(\d+) anos?\b", t)
    if not m or not years or len(re.findall(_N, t)) != 3 or not re.search(r"\bcuanto (?:dinero )?(?:tendra|tendre|habra|tiene|hay|recibira|obtendra)", t) or re.search(r"\b(?:mensual|trimestral|semestral|cada mes|cada ano|inflacion|retencion|comision)", t):
        return []
    kinds = {k for k in ("simple", "compuesto") if k in t.split()}
    if len(kinds) != 1:                                          # si no se dice cuál, no se elige
        return []
    kind = kinds.pop()
    rate = Fraction(_v(m[2])) / 100
    return [Guess("finanzas", {"calculo": "interes", "C0": _v(m[1]), "r": f"{float(rate):.10g}", "t": years[1], "modo": kind}, f"Interés {kind}, anual")]


READERS = (_two_numbers, _rectangle, _new_average, _paid, _compound)

__all__ = ["READERS"]
