# SPDX-License-Identifier: MIT
"""Problemas de curso de un solo dibujo: móviles, descuentos, interés, medias, cifras de un número, dimensiones de un rectángulo.

Cada forma se lee entera, palabra por palabra. Si las unidades no casan o el móvil de detrás no alcanza nunca al de delante, no se propone nada.
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import num

_WORDS = {"un": "1", "una": "1", "media": "0.5", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10"}
_W = "|".join(_WORDS)
_N = r"\d+(?:[.,]\d+)?"
_K = rf"(?:{_N}|{_W})"
_TIMES = {"doble": "2", "triple": "3", "cuadruple": "4", "mitad": "1/2"}
_PC = r"(?:%|por ciento)"
_EUR = r"(?:€|euros?)"
_THING = r"(?:coche|tren|ciclista|camion|moto|autobus|corredor|avion|barco|peaton|movil|vehiculo)"
_ASK = r"(?:calcula |halla |di |averigua |determina )?"


def _v(text: str) -> str:
    return _WORDS.get(text) or num(text)


def _count(template: str, why: str):
    return lambda g: [Guess("evaluar", template.format(**{k: _v(plain(v)) for k, v in g.items() if v}), why)]


def _names(equations: list[str], x: str, y: str, why: str, whole: bool = False) -> list[Guess]:
    return [Guess("resolver", {"ecuaciones": "; ".join(equations), "nombres": {"x": x, "y": y}} | ({"enteras": True} if whole else {}), why)]


def _chase(g: dict) -> list[Guess]:
    first, late, second = (float(_v(plain(g[k]))) for k in ("v", "h", "w"))
    if second <= first or not late:
        return []
    return [Guess("evaluar", f"{_v(g['v'])}*{_v(plain(g['h']))}/({_v(g['w'])} - {_v(g['v'])})", "Lo que lleva de ventaja entre lo que le recorta cada hora: horas desde que sale el segundo")]


def _price(g: dict) -> list[Guess]:
    down = not re.match(r"(?:sube|aumenta|se encarece|incrementa)", plain(g["w"]))
    if down and float(_v(g["p"])) >= 100:
        return []
    return [Guess("evaluar", f"{_v(g['f'])}/(1 {'-' if down else '+'} {_v(g['p'])}/100)", f"El precio de antes, por 1 {'−' if down else '+'} {g['p']}/100, da el de ahora")]


def _interest(g: dict) -> list[Guess]:
    t = plain(g["all"])
    kinds = [k for k in ("simple", "compuesto") if k in t]
    if len(kinds) != 1:
        return []
    return [Guess("finanzas", {"calculo": "interes", "C0": _v(g["c"]), "r": str(Decimal(_v(g["r"])) / 100), "t": _v(plain(g["n"])), "modo": kinds[0]}, f"Interés {kinds[0]}, anual")]


def _rectangle(g: dict) -> list[Guess]:
    t = {k: plain(v) if v else v for k, v in g.items()}
    if {t["one"], t["two"]} not in ({"base", "altura"}, {"largo", "ancho"}):
        return []
    x, y = t["one"].capitalize(), t["two"].capitalize()
    tie = f"x = {_TIMES[t['k']]}*y" if t.get("k") else f"x = y {'+' if t['s'] in ('mas', 'mayor') else '-'} {_v(t['n'])}"
    size = {"perimetro": "2*(x + y)", "area": "x*y", "superficie": "x*y"}[t["what"]] + f" = {_v(t['v'])}"
    entry = {"ecuaciones": f"{tie}; {size}", "nombres": {"x": x, "y": y}} | ({"positivas": True} if t["what"] != "perimetro" else {})
    return [Guess("resolver", entry, "Una ecuación por cada dato del rectángulo")]


def _two_digits(g: dict) -> list[Guess]:
    sign = "+" if plain(g["s"]) in ("mas", "mayor", "aumenta") else "-"
    return _names([f"x + y = {_v(g['sum'])}", f"10*y + x = 10*x + y {sign} {_v(g['d'])}"], "Decenas", "Unidades", "El número es 10·x + y, y al darle la vuelta, 10·y + x", True)


def _group(g: dict) -> list[Guess]:
    a, b = plain(g["a"]).strip(), plain(g["b"]).strip()
    asked = [w for w in re.split(r"\s+(?:y|e)\s+(?:cuant[oa]s )?", plain(g["ask"]).strip()) if w]
    if a == b or any(w not in (a, b) for w in asked):
        return []
    k = g.get("k")
    tie = f"x = {_TIMES.get(plain(k)) or _v(plain(k).split()[0])}*y" if k else f"x = y {'+' if plain(g['s']) == 'mas' else '-'} {_v(plain(g['n']))}"
    return _names([tie, f"x + y = {_v(g['t'])}"], g["a"].strip().capitalize(), g["b"].strip().capitalize(), "Una ecuación por cada dato", True)


_SECONDS = {"segundo": 1, "minuto": 60, "hora": 3600, "dia": 86400, "semana": 604800}
_TIME = r"(?:segundos?|minutos?|horas?|dias?|semanas?|mes(?:es)?|anos?)"
_FACTOR = {"duplica": "2", "dobla": "2", "triplica": "3", "cuadruplica": "4"}


def _doubling(g: dict) -> list[Guess]:
    """«Se duplica cada 20 minutos. Si hay 100, ¿cuántas habrá en 2 horas?»: los dos tiempos, en la misma unidad."""
    one = lambda u: "mes" if u.startswith("mes") else u.rstrip("s")  # noqa: E731
    every, unit, span, other = Fraction(_v(plain(g.get("e") or "1"))), one(plain(g["u"])), Fraction(_v(plain(g["t"]))), one(plain(g["u2"]))
    if unit != other:
        if unit not in _SECONDS or other not in _SECONDS:
            return []
        span = span * _SECONDS[other] / _SECONDS[unit]
    entry = {"calculo": "crecimiento", "inicial": _v(g["c"]), "factor": _FACTOR[plain(g["k"])], "cada": str(every), "tiempo": str(span)}
    return [Guess("porcentajes", entry, f"Se multiplica por {entry['factor']} cada {every} {plain(g['u'])}; el tiempo, en la misma unidad: {span}")]


def _until(g: dict) -> list[Guess]:
    rate = Decimal(_v(g["p"])) / 100
    down = plain(g["w"]) in ("baja", "disminuye", "decrece", "pierde", "cae")
    k = plain(g["k"])
    if down != (k == "se reduce a la mitad") or down and rate >= 1:
        return []
    entry = {"calculo": "crecimiento", "inicial": "1", "factor": str(1 - rate if down else 1 + rate), "cada": "1", "final": "1/2" if down else _FACTOR[k.removeprefix("se ")]}
    return [Guess("porcentajes", entry, f"Cada {plain(g['u']).rstrip('s').replace('ano', 'año')} se multiplica por {str(entry['factor']).replace('.', ',')}; {'se busca cuándo queda la mitad' if down else 'se busca cuándo hay ' + entry['final'] + ' veces lo de antes'}")]


def _limbs(g: dict) -> list[Guess]:
    from academic_core.application.math_phrases_counted_things import counted

    if plain(g["ask"]) not in (plain(g["a"]), plain(g["b"])):
        return []
    head = re.sub(rf"({g['a']} y {g['b']}),? (?:y )?(?:en total,? )?(?:hay )?(?=\d)", r"\1. Hay ", g["head"])
    return counted({"all": f"{head} ¿Cuántos {g['a']} y {g['b']} hay?"})


RULES = (
    (rf"(?P<all>(?:dos {_THING}e?s|un {_THING} y (?:un |otro )?{_THING}) (?:salen|parten) (?:a la vez |al mismo tiempo )?(?:de|desde) dos (?:ciudades|pueblos|puntos|estaciones|lugares) (?:separad[oa]s|que distan|a|que estan a)(?: por| entre si)? (?P<d>{_N}) ?km,? (?:uno|una) a (?P<v>{_N}) ?km/h y (?:el otro|la otra|otro|otra) a (?P<w>{_N}) ?km/h,? "
     r"(?:en sentidos? contrarios?|uno hacia el otro|al encuentro(?: uno del otro)?|en direccion contraria)[.,;]? ¿?(?:cuando|cuanto (?:tiempo )?tardan en|en cuanto tiempo|dentro de cuanto tiempo|al cabo de cuanto tiempo|a que hora) (?:se )?(?:encuentran|encontrarse|cruzan|cruzarse|encontraran)\??)",
     _count("{d}/({v} + {w})", "Se acercan a la suma de las dos velocidades: horas que tardan")),
    (rf"un[a]? {_THING} (?:sale|parte|circula) (?:de [a-zñ ]+ )?a (?P<v>{_N}) ?km/h,? y,? (?P<h>{_K}) horas? (?:despues|mas tarde),? (?:sale |parte )?(?:otr[oa]|un[a]?)(?: {_THING})?(?: sale| parte)?(?: del mismo (?:sitio|lugar|punto))? a (?P<w>{_N}) ?km/h[.,;]? ¿?(?:cuando|cuanto (?:tiempo )?tarda en|en cuanto tiempo) (?:lo |la )?(?:alcanza|alcanzarlo|alcanzarla|alcanzara)\??", _chase),
    (rf"(?:(?:el )?precio de )?(?:un |una )?[a-zñ]+(?: que)? (?P<w>baja|se rebaja|rebaja|sube|aumenta|tiene un descuento|se encarece|incrementa)(?: de| en)?(?: un| el| del)? (?P<p>{_N}) ?{_PC},? y (?:se )?(?:queda en|cuesta|pasa a costar|pasa a valer|vende por|vale|paga)(?: ahora)?(?: a)? (?P<f>{_N}) ?{_EUR}[.,;]? ¿?(?:cuanto (?:costaba|valia)(?: antes)?|cual era (?:el|su) precio(?: inicial| original| antes)?)\??", _price),
    (rf"(?P<all>{_ASK}(?:el capital final (?:de |si )|cuanto (?:da|se tiene con) )?(?:se (?:invierten|depositan|prestan) |un capital de |invierto |invertimos )?(?P<c>{_N}) ?{_EUR} al (?P<r>{_N}) ?{_PC}(?: anual| al ano)?,? (?:durante|en|a) (?P<n>{_K}) anos?,? (?:a|en|con|de)(?: un)? interes (?:simple|compuesto)(?: anual)?)", _interest),
    (rf"(?P<all>{_ASK}(?:un capital de )?(?P<c>{_N}) ?{_EUR} (?:a|en|con)(?: un)? interes (?:simple|compuesto)(?: anual)? (?:del|al) (?P<r>{_N}) ?{_PC}(?: anual)?,? (?:durante|en|a) (?P<n>{_K}) anos?)", _interest),
    (rf"(?:la |el )?(?P<one>base|altura|largo|ancho) de un rectangulo (?:es|mide) (?:(?:el |la )?(?P<k>doble|triple|cuadruple|mitad) (?:de |del )(?:la |lo que mide (?:la |el )|que (?:la |el ))?|(?P<n>{_N}) ?(?:cm |m |metros |unidades )?(?P<s>mas|menos|mayor|menor) que (?:la |el |su )?)(?P<two>base|altura|largo|ancho),? y (?:el |su |la )?(?P<what>perimetro|area|superficie) (?:es|mide|vale)(?: de)? (?P<v>{_N}) ?(?:cm²?|m²?|metros(?: cuadrados)?|unidades)?[.,;]?"
     r"(?: ¿?(?:halla|calcula|cuanto miden|cuales son|determina) (?:sus |las )?(?:dimensiones|medidas|lados|sus lados|la base y la altura)(?: del rectangulo)?\??)?", _rectangle),
    (rf"(?:la )?suma de las (?:dos )?cifras de un numero de dos cifras es (?P<sum>\d+),? y (?:al invertirlas|si se invierten(?: las cifras)?|al invertir(?: el orden de)? (?:las|sus) cifras|si (?:se )?cambia(?:mos)? el orden(?: de las cifras)?),? (?:sale|se obtiene|resulta|queda|el numero)(?: un numero)?(?: que es)? (?:(?P<d>\d+)(?: unidades)? (?P<s>mas|menos|mayor|menor)(?: que el (?:original|primero|inicial))?)[.,;]?"
     r"(?: ¿?(?:que numero es|cual es (?:el|ese) numero|halla (?:el|dicho|ese) numero|de que numero se trata)\??)?", _two_digits),
    (rf"un (?:deposito|bidon|tanque|estanque) tiene (?P<v>{_N}) litros y (?:pierde|gasta|se vacia a razon de|salen) (?P<r>{_K}) litros? (?:cada|por|a la) (?P<u>hora|minuto|dia)[.,;]? ¿?(?:cuando se (?:vacia|queda vacio)|cuanto (?:tiempo )?tarda en vaciarse|en cuanto tiempo se vacia)\??", lambda g: _count("{v}/{r}", {"hora": "Horas", "minuto": "Minutos", "dia": "Días"}[plain(g["u"])] + " que tarda: lo que hay entre lo que pierde")(g)),
    (rf"(?:pasa |convierte |cuantos (?:grados )?(?:fahrenheit|°?f) son )?(?P<c>[-−]?{_N}) ?(?:°|º|grados)? ?(?:c|celsius|centigrados)(?: (?:a|en) (?:°|º|grados )?(?:f|fahrenheit))", lambda g: [Guess("evaluar", f"({num(g['c']).replace('−', '-')})*9/5 + 32", "De Celsius a Fahrenheit: por 9/5, y más 32")]),
    (rf"(?:pasa |convierte |cuantos (?:grados )?(?:celsius|centigrados) son )?(?P<c>[-−]?{_N}) ?(?:°|º|grados)? ?(?:f|fahrenheit)(?: (?:a|en) (?:°|º|grados )?(?:c|celsius|centigrados))", lambda g: [Guess("evaluar", f"(({num(g['c']).replace('−', '-')}) - 32)*5/9", "De Fahrenheit a Celsius: menos 32, y por 5/9")]),
    (rf"(?:la )?media de (?P<n>{_K}) (?:numeros|notas|datos) es (?:de )?(?P<m>{_N})[.,;]? (?:y )?si se (?:anade|agrega|incluye) (?:el |un |otro |el numero |una nota de )?(?P<a>{_N}),? ¿?(?:cual es (?:la nueva|ahora la) media|que media queda|cuanto vale la nueva media)\??", _count("({n}*{m} + {a})/({n} + 1)", "La suma de antes, n·media, más el nuevo, entre uno más")),
    (rf"(?:(?:la )?media de (?P<n>{_K}) (?:notas|examenes|numeros) es|(?:tengo|tiene|llevo|lleva) (?:una )?media de (?P<m0>{_N}) en (?P<n0>{_K}) examenes)(?: de)? ?(?P<m>{_N})?[.,;]? ¿?(?:que (?:nota|numero)|cuanto) (?:hace falta|necesit[ao]|hay que sacar|tengo que sacar|tiene que sacar|debe sacar)(?: sacar)?(?: en (?:la|el) (?:siguiente|proxim[oa]|otr[oa]|segund[oa]|tercer[oa]?|cuart[oa]|quint[oa]|sext[oa]))?(?: examen| nota)? para que la media (?:sea|suba a|llegue a)(?: de)? (?P<t>{_N})\??",
     lambda g: _count("({n} + 1)*{t} - {n}*{m}", "La suma que hace falta menos la que ya hay")({"n": g.get("n") or g["n0"], "m": g.get("m") or g["m0"], "t": g["t"]}) if (g.get("n") and g.get("m")) or (g.get("n0") and not g.get("m")) else []),
    (rf"(?:un [a-zñ]+ (?:cuesta|vale) |precio de |cuanto (?:es|son|cuesta) )?(?P<c>{_N}) ?{_EUR} mas (?:el |un )?(?P<p>{_N}) ?{_PC} de iva[.,;]?(?: ¿?(?:cuanto (?:cuesta|vale|es)(?: en total)?|cual es (?:el|su) precio(?: final)?)\??)?", _count("{c}*(1 + {p}/100)", "El precio por 1 + IVA/100")),
    (rf"(?:un [a-zñ]+ (?:cuesta|vale) )?(?P<c>{_N}) ?{_EUR},? (?:con|incluido) (?:el |un )?(?P<p>{_N}) ?{_PC} de iva(?: incluido)?[.,;]? ¿?(?:cuanto (?:cuesta|vale|es)|cual es (?:el|su) precio) (?:sin iva|antes de(?:l iva| impuestos))\??", _count("{c}/(1 + {p}/100)", "El precio con IVA es el de antes por 1 + IVA/100")),
    (rf"(?:si )?(?:el )?(?P<p>{_N}) ?{_PC} de (?:un numero|una cantidad) es (?P<v>{_N})[.,;]? ¿?(?:cual es (?:el|ese|la|esa) (?:numero|cantidad)|que numero es|halla (?:el|ese) numero)\??", _count("{v}/({p}/100)", "La parte entre el tanto por uno da el total")),
    (rf"(?:un[ao]? |la |el |las |los )?[a-zñ]+(?: de [a-zñ ]+?)? se (?P<k>duplica|dobla|triplica|cuadruplica)n? cada (?:(?P<e>{_K}) )?(?P<u>{_TIME})[.,;]? ¿?(?:si (?:al principio |inicialmente |ahora )?(?:hay|habia|se empieza con|empezamos con|partimos de) (?P<c>{_N})(?: [a-zñ]+)?(?: al principio| inicialmente)?),? ¿?cuant[oa]s (?:[a-zñ]+ )?(?:habra|hay|habria|tendremos) (?:en|dentro de|al cabo de|despues de|a las|tras) (?P<t>{_K}) (?P<u2>{_TIME})\??", _doubling),
    (rf"(?:un[a]? |la |el )?(?:poblacion|ciudad|cantidad|precio|valor|colonia|consumo|produccion)(?: de [a-zñ ]+?)? (?P<w>crece|aumenta|sube|baja|disminuye|decrece|pierde|cae) (?:a razon de |a un ritmo del? )?(?:un |el )?(?P<p>{_N}) ?{_PC} (?:anual(?:mente)?|al ano|cada ano|por (?P<u0>ano))[.,;]? ¿?(?:en cuantos|dentro de cuantos|al cabo de cuantos|cuantos) (?P<u>anos) (?:tarda en )?(?P<k>se (?:duplica|triplica|cuadruplica|dobla|reduce a la mitad))(?:ra)?\??", _until),
    (rf"un numero es (?P<d>{_N}) (?:unidades )?(?P<s>mayor|menor|mas grande|mas pequeno) que otro,? y (?:suman|su suma es|la suma (?:de los dos |de ambos )?es|entre los dos suman) (?P<t>{_N})[.,;]?(?: ¿?(?:cuales son|halla(?:los)?|que numeros son|calculalos)(?: (?:los|esos|dichos) numeros)?\??)?",
     lambda g: _names([f"x = y {'+' if plain(g['s']) in ('mayor', 'mas grande') else '-'} {_v(g['d'])}", f"x + y = {_v(g['t'])}"], "El primero", "El otro", "Una ecuación por cada dato")),
    (rf"en (?:una?|la|el) [a-zñ]+ (?:de|con|hay) (?P<t>\d+) (?:alumn[oa]s|personas|estudiantes|soci[oa]s|animales|jugador[ea]s|trabajador[ea]s|vecin[oa]s)(?: en total)?,? (?:y )?(?:hay )?(?:(?:el |la )?(?P<k>doble|triple|cuadruple|mitad|{_K} veces mas|{_K} veces) (?:de )?|(?P<n>{_K}) )(?P<a>[a-zñ]+)(?: (?P<s>mas|menos))? que (?:de )?(?P<b>[a-zñ]+)[.,;]? ¿?cuant[oa]s (?P<ask>[a-zñ]+(?: y (?:cuant[oa]s )?[a-zñ]+)?) hay\??",
     lambda g: _group(g) if bool(g.get("k")) != bool(g.get("s")) and "mas" not in plain(g.get("k") or "") else []),
    (rf"(?P<head>(?:en (?:una?|la|el) [a-zñ]+ hay |tengo )(?:\d+ [a-zñ]+ entre )?(?P<a>[a-zñ]+) y (?P<b>[a-zñ]+)[^¿]*\d[^¿]*?)\s*¿cuant[oa]s (?P<ask>[a-zñ]+) hay\??", _limbs),
)

__all__ = ["RULES"]
