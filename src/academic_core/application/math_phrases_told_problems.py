# SPDX-License-Identifier: MIT
"""Problemas contados que se resuelven con una fórmula: grifos, encuentros, mezclas, descuentos e IVA, polígonos, alturas con un ángulo o con Pitágoras, interpolación entre dos puntos."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, vector

_N = r"\d+(?:[.,]\d+)?"
_L = r"(?:km|m|cm|mm|dm|metros?|centimetros?|kilometros?)"
_ASK = r"(?:¿\s*)?(?:(?:halla|calcula|encuentra|determina|di|cual es|cuanto (?:vale|mide|suman?))\s+)?"
_GAP = r"\s*[.,;]?\s*(?:¿\s*)?(?:y )?"
_TIMES = {"doble": "2", "triple": "3", "cuadruple": "4", "quintuple": "5", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5"}
_POLYGONS = {"triangulo": 3, "cuadrilatero": 4, "cuadrado": 4, "pentagono": 5, "hexagono": 6, "heptagono": 7, "octogono": 8, "octagono": 8, "eneagono": 9, "decagono": 10, "dodecagono": 12, "icosagono": 20}


def _n(text: str) -> str:
    return text.replace(",", ".")


def _made(template: str, why: str):
    def build(g: dict) -> list[Guess]:
        if g.get("u1") and g.get("u2") and _unit(g["u1"]) != _unit(g["u2"]):
            return []
        return [Guess("simplificar", template.format(**{k: f"({_n(v)})" for k, v in g.items() if v}), why)]
    return build


def _unit(u: str) -> str:
    u = plain(u).rstrip("s")
    return {"metro": "m", "centimetro": "cm", "kilometro": "km"}.get(u, u)


def _polygon(template: str, why: str):
    def build(g: dict) -> list[Guess]:
        n = int(g["n"]) if g.get("n") else _POLYGONS.get(plain(g["name"]).rstrip("s"), 0)
        return [Guess("simplificar", template.format(n=n), why)] if n >= 3 else []
    return build


def _ages(g: dict) -> list[Guess]:
    """La suma de hoy y cuántas veces será una la otra dentro de t años (o fue hace t)."""
    big, small = plain(g["p"]), plain(g["q"])
    who, whom = plain(g["w"]), plain(g["z"])
    if {who, whom} != {big, small}:
        return []
    k = _TIMES.get(plain(g["k"]), _n(g["k"]))
    sign = "-" if plain(g["when"]).startswith("hace") else "+"
    t = _n(g["t"])
    names = {big: "x", small: "y"}
    return [Guess("resolver", {"ecuaciones": f"x + y = {_n(g['s'])}; {names[who]} {sign} {t} = {k}*({names[whom]} {sign} {t})"}, f"Dos ecuaciones: x es la edad de {g['p']} e y la de {g['q']}")]


def _interpolated(g: dict) -> list[Guess]:
    a, b = (vector(v) for v in re.findall(VEC, g["ps"]))
    if len(a) != 2 or len(b) != 2 or a[0] == b[0]:
        return []
    return [Guess("simplificar", f"({a[1]}) + (({b[1]}) - ({a[1]}))/(({b[0]}) - ({a[0]}))*(({_n(g['x'])}) - ({a[0]}))", "La altura en ese punto de la recta que une los dos")]


def _vertex(g: dict) -> list[Guess]:
    a, b = (vector(v) for v in re.findall(VEC, g["ps"]))
    if len(a) != 2 or len(b) != 2 or a[0] == b[0]:
        return []
    (h, k), (p, q) = a, b
    return [Guess("simplificar", f"(({q}) - ({k}))/(({p}) - ({h}))^2*(x - ({h}))^2 + ({k})", "La parábola de eje vertical: y = a·(x − h)² + k, con el vértice en (h, k)")]


_WHO = r"(?:una? |el |la |su |mi )?"
def _similar(g: dict) -> list[Guess]:
    a, b = _n(g["a"]), _n(g["b"])
    return [Guess("simplificar", f"sqrt({b}/{a})" if plain(g["w"]).startswith("area") else f"cbrt({b}/{a})", "Las áreas van con el cuadrado de la razón, y los volúmenes con el cubo; del primero al segundo")]


def _endless(g: dict) -> list[Guess]:
    """La suma de todos los términos, si los que se dan van multiplicados por lo mismo."""
    from fractions import Fraction

    ts = [Fraction(t) for t in re.findall(r"-?\d+(?:/\d+)?", g["ts"].replace("−", "-"))]
    if len(ts) < 3 or 0 in ts or len({q / p for p, q in zip(ts, ts[1:], strict=False)}) != 1 or abs(ts[1] / ts[0]) >= 1:
        return []
    return [Guess("simplificar", f"({ts[0]})/(1 - ({ts[1] / ts[0]}))", f"Una progresión geométrica de razón {ts[1] / ts[0]}: la suma de todos es a₁/(1 − r)")]


def _error(g: dict) -> list[Guess]:
    good, used = (_n(plain(g[k])).replace("π", "pi") for k in ("v", "p"))
    top = f"abs({good} - {used})"
    return [Guess("simplificar", top if g["w"].startswith("absolut") else f"{top}/abs({good})", "La diferencia entre el valor y el aproximado" + ("" if g["w"].startswith("absolut") else ", entre el valor"))]


RULES = (
    (rf"(?:la )?suma de (?:las )?edades de {_WHO}(?P<p>[a-zñ]+) y (?:de )?{_WHO}(?P<q>[a-zñ]+) es (?:de )?(?P<s>\d+)(?: a[nñ]os)?\s*[.,;]?\s*(?:y )?(?P<when>dentro de|en|hace) (?P<t>\d+) a[nñ]os,?\s*(?:la edad de(?: |l )?)?{_WHO}(?P<w>[a-zñ]+) (?:tendra|tenia|sera|era) (?:el |la )?(?P<k>doble|triple|cuadruple|quintuple|\d+|dos|tres|cuatro|cinco)(?: veces)?(?: (?:de )?(?:la edad|a[nñ]os))?\s*(?:que |de |del )(?:la de )?(?:el |la |su )?(?P<z>[a-zñ]+)(?:{_GAP}(?:que edad(?:es)? tiene[n]?|cuantos a[nñ]os tiene[n]?|halla|calcula|cuales son)(?: (?:cada uno|sus edades|las edades|ahora|las dos edades))*)?", _ages),
    (rf"(?:un |el )?(?:primer )?(?:grifo|obrero|pintor|tubo|cano|desague|trabajador|albanil|bomba|maquina) (?:llena|hace|pinta|acaba|termina|tarda|construye|vacia)[a-zñ ]*? (?:en )?(?P<a>{_N}) (?P<u1>horas|minutos|dias|h|min)\s*(?:,|y|y el|e)\s*(?:y )?(?:el )?otro[a-zñ ]*? (?:en )?(?P<b>{_N}) (?P<u2>horas|minutos|dias|h|min){_GAP}(?:cuanto(?: tiempo)?|cuantas horas|cuantos (?:minutos|dias)) (?:tardan|tardaran|tardarian|tarda en llenarse|necesitan)(?: en llenarlo)?(?: los dos)?(?: juntos| a la vez)*(?: en [a-zñ ]+)?", _made("1/(1/{a} + 1/{b})", "En una unidad de tiempo hacen 1/a + 1/b del total; el tiempo es lo contrario")),
    (rf"(?:(?:dos|2) )?(?:coches|trenes|ciclistas|amigos|personas|moviles|barcos|vehiculos|autobuses|camiones) (?:salen|parten)[a-zñ ]*? (?:separad[oa]s|a|distantes|que distan)(?: por| una distancia de)? (?P<d>{_N}) ?km[a-zñ, ]*?\s*(?:,|\.|;)?\s*(?:uno )?a (?P<a>{_N}) ?km/h (?:y|,) (?:el )?(?:otro )?a (?P<b>{_N}) ?km/h{_GAP}(?:cuando|cuanto(?: tiempo)? tardan en|a que hora|en cuanto tiempo|al cabo de cuanto(?: tiempo)?) (?:se )?(?:encuentran|encontraran|encontrarse|cruzan|cruzaran|cruzarse|se encuentran)", _made("{d}/({a} + {b})", "Van uno hacia el otro: se acercan a la suma de las velocidades; el resultado, en horas")),
    (rf"(?:si )?(?:mezclo|mezclamos|se mezclan|mezcla de|mezclando|mezclar) (?P<a>{_N}) ?(?P<u1>kg|kilos?|l|litros?|g)(?: de [a-zñ ]+?)?,? (?:de |a )(?P<p>{_N}) ?(?:€|euros?)(?: ?/ ?(?:kg|l|g|kilo|litro)| el (?:kg|kilo|litro))? (?:con|y) (?P<b>{_N}) ?(?P<u2>kg|kilos?|l|litros?|g)(?: de (?:(?!mezcla|sale|queda|resulta|total)[a-zñ ])+?)?,? (?:de |a )(?P<q>{_N}) ?(?:€|euros?)(?: ?/ ?(?:kg|l|g|kilo|litro)| el (?:kg|kilo|litro))?{_GAP}(?:a que precio|a cuanto|cuanto cuesta|cual es el precio)[a-zñ ]*", _made("({a}*{p} + {b}*{q})/({a} + {b})", "Lo que cuesta todo entre lo que pesa todo")),
    (rf"{_ASK}(?:el )?precio (?:original|inicial|sin (?:el )?descuento|antes del descuento|de antes)\s*(?:de (?:un|una) [a-zñ ]+?)?\s*(?:si|que)?,? ?(?:tras|despues de|con|al aplicarle|rebajado) (?:un |una |el )?(?:rebaja del? |descuento del? )?(?P<p>{_N})\s*(?:%|por ciento)(?: de (?:descuento|rebaja))?,? (?:cuesta|vale|se paga|pago|queda en|sale por) (?P<a>{_N}) ?(?:€|euros)?", _made("{a}/(1 - {p}/100)", "Lo que se paga es el (100 − descuento) % del precio de antes")),
    (rf"{_ASK}(?:el )?precio sin (?:el )?iva\s*(?:de (?:un|una) [a-zñ ]+?)?\s*(?:si|que)?,? ?(?:con (?:el |un )?)?(?P<p>{_N})\s*(?:%|por ciento)(?: de iva)?(?: incluido)?,? (?:cuesta|vale|se paga|pago|sale por) (?P<a>{_N}) ?(?:€|euros)?", _made("{a}/(1 + {p}/100)", "Lo que se paga es el (100 + IVA) % del precio sin IVA")),
    (rf"(?:un |una |el |la )?[a-zñ ]+? (?:de|que (?:cuesta|vale)|cuesta|vale) (?P<a>{_N}) ?(?:€|euros)(?: sin iva)?,? (?:tiene|lleva|y se le (?:suma|anade)|mas|con|y) (?:un |el )?(?:iva del? )?(?P<p>{_N})\s*(?:%|por ciento)(?: de iva)?{_GAP}(?:cuanto (?:cuesta|vale|se paga|hay que pagar|pago)|cual es (?:el|su) precio(?: final| total)?|que precio tiene)(?! [a-zñ ]*\b(?:sin|antes|quit)\w*)[a-zñ ]*", lambda g: _made("{a}*(1 + {p}/100)", "Se suma el IVA")(g) if "iva" in plain(g.get("all") or "iva") else []),
    (rf"(?:{_ASK}(?:la )?suma de|(?:¿\s*)?cuanto suman) (?:los )?angulos (?:interiores )?(?:de |del )(?:un )?(?:poligono (?:regular )?(?:de |con )(?P<n>\d+) lados|(?P<name>[a-zñ]+agono|triangulo|cuadrilatero))", _polygon("({n} - 2)*180", "Un polígono de n lados se parte en n − 2 triángulos; el resultado, en grados")),
    (rf"{_ASK}(?:cuanto mide )?(?:el |cada )?angulo interior (?:de |del )(?:un )?(?:poligono regular (?:de |con )(?P<n>\d+) lados|(?P<name>[a-zñ]+agono) regular)", _polygon("({n} - 2)*180/{n}", "La suma de los ángulos entre los que hay; el resultado, en grados")),
    (r"(?:¿\s*)?(?:cuantas diagonales tiene|(?:halla |calcula )?(?:(?:el )?numero de )?diagonales (?:de|que tiene)) (?:un )?(?:poligono (?:de |con )(?P<n>\d+) lados|(?P<name>[a-zñ]+agono|cuadrilatero|triangulo))", _polygon("{n}*({n} - 3)/2", "De cada vértice salen n − 3 diagonales, y cada una se cuenta dos veces")),
    (rf"(?:si )?(?:desde |situad[oa]s? |me situo |estoy |estando )?(?:un punto |a una distancia )?(?:a |de )?(?P<d>{_N}) ?{_L} (?:de |del pie de )(?:un |una |la base de (?:un |una ))?(?P<t>[a-zñ]+)\s*,? (?:se ve|veo|vemos|se observa)[a-zñ ]*? (?:con|bajo|segun) (?:un )?angulo(?: de elevacion)? de (?P<k>{_N}) ?(?:º|°|grados){_GAP}(?:que altura tiene|cuanto mide|cual es (?:la|su) altura|halla (?:la|su) altura|calcula (?:la|su) altura)[a-zñ ]*", _made("{d}*tan({k}*pi/180)", "La altura es el cateto de enfrente: distancia por la tangente del ángulo")),
    (rf"(?:(?:si )?(?:la )?sombra de (?:un |una )(?P<t>[a-zñ]+) mide (?P<d>{_N}) ?{_L} cuando el sol (?:esta|se eleva|tiene una altura)(?: a| de| con un angulo de| sobre el horizonte)* (?P<k>{_N}) ?(?:º|°|grados)(?: sobre el horizonte)?{_GAP}(?:cuanto mide|que altura tiene|cual es la altura de)[a-zñ ]*)", _made("{d}*tan({k}*pi/180)", "La altura es el cateto de enfrente: sombra por la tangente del ángulo")),
    (rf"(?:una )?escalera de (?P<c>{_N}) ?(?P<u1>{_L}) (?:se apoya|esta apoyada|apoyada)[a-zñ ]*? (?:a|y su (?:pie|base) (?:esta a|dista)|con (?:el pie|la base) a) (?P<b>{_N}) ?(?P<u2>{_L})(?: de(?:l pie de)? (?:la |ella)?(?:base|pared|muro)?(?: de la pared)?)?{_GAP}(?:a que altura (?:llega|alcanza|de la pared llega)|que altura alcanza|hasta que altura llega)[a-zñ ]*", lambda g: _made("sqrt({c}^2 - {b}^2)", "La escalera es la hipotenusa, por Pitágoras")(g) if float(g["c"].replace(",", ".")) > float(g["b"].replace(",", ".")) else []),
    (rf"(?:interpola(?:cion)?(?: lineal(?:mente)?)?|(?:halla|calcula) por interpolacion lineal)\s+(?:el valor (?:en|para) )?(?:para |en )?(?:x\s*=\s*)?(?P<x>-?{_N})\s+(?:entre|con|de)\s+(?:los puntos )?(?P<ps>{VEC}\s*(?:,|y|e)\s*{VEC})", _interpolated),
    (rf"interpolacion lineal (?:de|entre|con)\s+(?:los puntos )?(?P<ps>{VEC}\s*(?:,|y|e)\s*{VEC})\s*(?:en|para)\s+(?:x\s*=\s*)?(?P<x>-?{_N})", _interpolated),
    (rf"{_ASK}(?:la )?(?:ecuacion de (?:la|una) )?parabola\s+(?:con |de |que tiene )(?:el )?vertice (?:en )?(?P<ps>{VEC}\s*(?:,|y|e)?\s*(?:que )?(?:pasa|pase) por (?:el punto )?{VEC})", _vertex),
    (rf"{_ASK}(?:la )?razon de semejanza (?:de|entre) (?:dos )?[a-zñ ]*?(?:de |con |cuy[oa]s )(?P<w>areas|volumenes) (?:son )?(?P<a>{_N}) y (?P<b>{_N})", _similar),
    (rf"{_ASK}(?:la )?suma de (?:los |todos los )?(?:infinitos )?terminos de (?:la (?:sucesion|progresion) )?(?P<ts>-?\d+(?:/\d+)?(?:\s*,\s*-?\d+(?:/\d+)?){{2,}})\s*(?:,?\s*(?:\.\.\.|…))", _endless),
    (rf"{_ASK}(?:la )?suma de (?:los |todos los )?infinitos terminos de (?:la (?:sucesion|progresion) )?(?P<ts>-?\d+(?:/\d+)?(?:\s*,\s*-?\d+(?:/\d+)?){{2,}})", _endless),
    (rf"{_ASK}(?:el )?error (?P<w>absoluto|relativo) (?:de |al |que se comete al )+(?:aproximar|redondear|tomar) (?P<v>pi|π|e|sqrt\(\d+\)|√\d+|{_N}(?:/\d+)?) (?:por|a|como) (?P<p>{_N}(?:/\d+)?)", _error),
    (rf"{_ASK}(?:el )?(?:mcd|maximo comun divisor) y (?:el )?(?:mcm|minimo comun multiplo) de (?P<a>\d+) y (?P<b>\d+)", lambda g: [Guess("modular", {"calculo": "euclides", "a": int(g["a"]), "b": int(g["b"]), "mcm": True}, "El máximo común divisor y el mínimo común múltiplo")]),
    (r"(?:¿\s*)?(?:cuantos divisores tiene(?: el (?:numero )?)?|(?:halla |calcula |di )?(?:el )?numero de divisores de)\s*(?P<n>\d+)", lambda g: [Guess("modular", {"calculo": "divisores", "n": int(g["n"])}, "Los divisores de un número")]),
)

__all__ = ["RULES"]
