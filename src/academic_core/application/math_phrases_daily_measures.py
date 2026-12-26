# SPDX-License-Identifier: MIT
"""Las cuentas de todos los días: la compra y el cambio, baldosas, piscinas, caminos alrededor, mapas a escala, vueltas de una rueda, la nota que falta, matrículas.

La cuenta se escribe con los números del enunciado, sin nada hecho aparte; si las unidades no casan o sobra un número, no se propone.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?"
_EUR = r"(?:€|euros?)"
_K = {"un": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10"}
_COUNT = rf"(?:\d+|{'|'.join(_K)})"
_LONG = {"mm": 1, "cm": 10, "dm": 100, "m": 1000, "metros": 1000, "metro": 1000, "centimetros": 10, "milimetros": 1, "km": 1000000, "kilometros": 1000000}
_N_G = rf"({_N})"
_L = rf"(?:{'|'.join(sorted(_LONG, key=len, reverse=True))})"
_SHORT = {1: "mm", 10: "cm", 100: "dm", 1000: "m", 1000000: "km"}
_Q = r"\s*[.,;]\s*(?:¿\s*)?"


def _v(w: str) -> str:
    return _K.get(w, w).replace(",", ".")


def _in(value: str, unit: str, to: str) -> str:
    """La medida escrita en la otra unidad: «20 cm» en metros es 20/100."""
    f = Fraction(_LONG[unit], _LONG[to])
    return _v(value) + (f"*{f.numerator}" if f.numerator != 1 else "") + (f"/{f.denominator}" if f.denominator != 1 else "")


def _shopping(t: str) -> list[Guess]:
    """«Compro 3 camisetas a 12 € y 2 pantalones a 25 €. ¿Cuánto pago?»"""
    item = rf"{_COUNT} (?:kg |kilos? |litros? |l )?(?:de )?[a-zñ]+(?: de [a-zñ]+)? (?:a|de|que cuestan) {_N} ?{_EUR}(?: ?(?:/ ?(?:kg|l|kilo|litro)|(?:el|cada) (?:kg|kilo|litro|un[oa]|unidad)|cada un[oa]))?"
    m = re.fullmatch(rf"(?:[a-zñ]+ )?(?:he comprado|ha comprado|compro|compre|compra|compramos|si compro|se compran) (?P<list>{item}(?:(?:, | y |, y ){item})*)(?:(?:{_Q}|,? )(?:y )?(?:pag[oa]|pague|doy|entrego) con (?:un billete de |una? de )?(?P<b>{_N})(?: ?{_EUR})?)?{_Q}(?P<ask>[^\d]+)", t)
    if not m:
        return []
    pairs = re.findall(rf"({_COUNT}) (?:kg |kilos? |litros? |l )?(?:de )?[a-zñ]+(?: de [a-zñ]+)? (?:a|de|que cuestan) ({_N}) ?{_EUR}", m["list"])
    total = " + ".join(f"{_v(n)}*{_v(p)}" for n, p in pairs)
    change = re.fullmatch(r"cuanto (?:(?:me|le|nos) (?:devuelven|devolveran|dan de vuelta|sobra|queda)|es el cambio|cambio (?:me dan|recibo))", m["ask"])
    if m["b"]:
        return [Guess("evaluar", f"{_v(m['b'])} - ({total})", "Lo que se entrega menos lo que cuesta todo")] if change else []
    if not re.fullmatch(r"cuanto (?:pago|he pagado|ha pagado|paga|pagare|cuesta(?: todo)?|me cuesta|gasto|gasta|he gastado|ha gastado|vale todo|es en total|pagamos|tengo que pagar|debo pagar|se paga)(?: en total)?", m["ask"]):
        return []
    return [Guess("evaluar", total, "Cada cosa por su precio, y se suma")] if pairs else []


def _change(t: str) -> list[Guess]:
    m = re.fullmatch(rf"(?:si )?(?:pago|compro algo de|una compra de|gasto) (?P<a>{_N}) ?{_EUR} (?:y pago )?con (?:un billete de |uno de )?(?P<b>{_N})(?: ?{_EUR})?{_Q}cuanto (?:me |le )?(?:devuelven|devolveran|dan de vuelta|es el cambio|sobra)", t)
    return [Guess("evaluar", f"{_v(m['b'])} - {_v(m['a'])}", "Lo que se entrega menos lo que cuesta")] if m and Fraction(_v(m["b"])) >= Fraction(_v(m["a"])) else []


def _wheel(t: str) -> list[Guess]:
    """«Una rueda de 30 cm de radio da 100 vueltas. ¿Qué distancia recorre?»"""
    m = re.fullmatch(rf"(?:una |la )?rueda (?:de (?P<a>{_N}) ?(?P<u>{_L}) de (?P<k>radio|diametro)|(?:de |con |tiene (?:un )?)(?P<k2>radio|diametro) (?:de )?(?P<a2>{_N}) ?(?P<u2>{_L})),? (?:y )?(?:da|gira|si da) (?P<n>\d+) vueltas(?: completas)?{_Q}(?:que distancia|cuantos metros|cuanto|que espacio) (?:recorre|ha recorrido|avanza|ha avanzado)", t)
    if not m:
        return []
    radius = (m["k"] or m["k2"]) == "radio"
    size = _in(m["a"] or m["a2"], m["u"] or m["u2"], "m")
    return [Guess("evaluar", f"{'2*' if radius else ''}pi*{size}*{m['n']}", "En cada vuelta avanza lo que mide su circunferencia; en metros")]


def _path(t: str) -> list[Guess]:
    """Un camino alrededor de un rectángulo: el grande menos el pequeño."""
    m = re.fullmatch(rf"(?:un |una )?(?:jardin|parque|piscina|terreno|huerto|patio|cuadro|foto)(?: rectangular)? (?:de|que mide|mide) (?P<a>{_N}) ?(?P<u>{_L})? ?(?:por|x|×) ?(?P<b>{_N}) ?(?P<v>{_L}) (?:se rodea|esta rodead[oa]|rodead[oa]|tiene alrededor|y se rodea) (?:con |de |por )?(?:un |una )?(?:camino|acera|pasillo|marco|borde|paseo|sendero)(?: alrededor)? de (?P<w>{_N}) ?(?P<z>{_L})(?: de (?:ancho|anchura))?{_Q}"
                     r"(?:que (?:area|superficie) (?:tiene|ocupa) (?:el |la )(?:camino|acera|pasillo|marco|borde|paseo|sendero)|(?:halla|calcula|cual es) (?:el area|la superficie) del? (?:la )?(?:camino|acera|pasillo|marco|borde|paseo|sendero))", t)
    if not m or m["u"] and m["u"] != m["v"]:
        return []
    a, b, w = _v(m["a"]), _v(m["b"]), _in(m["w"], m["z"], m["v"])
    return [Guess("evaluar", f"({a} + 2*{w})*({b} + 2*{w}) - {a}*{b}", f"El rectángulo de fuera, con el camino a los dos lados, menos el de dentro; en {m['v']}²")]


def _tiles(t: str) -> list[Guess]:
    """«¿Cuántas baldosas de 20 cm de lado hacen falta para cubrir un suelo de 4 m por 3 m?»"""
    m = re.fullmatch(rf"cuant[oa]s (?:baldosas|losetas|azulejos|losas)(?: cuadrad[oa]s)? de (?P<a>{_N}) ?(?P<u>{_L})(?: de lado| ?(?:por|x|×) ?(?P<b>{_N}) ?(?P<v>{_L})) (?:hacen falta|se necesitan|necesito|harian falta) para (?:cubrir |embaldosar |poner en |alicatar )?(?:un |una |el |la )?(?:suelo|habitacion|pared|salon|patio|terraza|cocina)(?: rectangular)? de (?P<c>{_N}) ?(?P<w>{_L})?(?: de largo)? ?(?:por|x|×|y) ?(?P<d>{_N}) ?(?P<z>{_L})(?: de ancho)?", t)
    if not m:
        return []
    to = m["u"]
    side = _v(m["a"])
    other = _in(m["b"], m["v"], to) if m["b"] else side
    long, wide = _in(m["c"], m["w"] or m["z"], to), _in(m["d"], m["z"], to)
    exact = [Fraction(_v(p)) * _LONG[q] / (Fraction(_v(r)) * _LONG[s]) for p, q, r, s in ((m["c"], m["w"] or m["z"], m["a"], m["u"]), (m["d"], m["z"], m["b"] or m["a"], m["v"] or m["u"]))]
    if any(x.denominator != 1 for x in exact):
        return []                                             # habría que cortar piezas: depende de cómo se aprovechen
    return [Guess("evaluar", f"({long})*({wide})/({side}*({other}))", "El área del suelo entre la de una pieza; caben enteras en los dos sentidos")]


def _litres(t: str) -> list[Guess]:
    """«Una piscina de 10 m de largo, 5 m de ancho y 2 m de profundidad, ¿cuántos litros caben?»"""
    size = rf"({_N}) ?({_L})?(?: de (?:largo|ancho|alto|fondo|profundidad|profundo|altura|longitud|anchura))?"
    m = re.fullmatch(rf"(?:una |un |el |la )?(?:piscina|deposito|acuario|caja|tanque|pecera|cisterna|aljibe)(?: rectangular)? (?:de|mide|tiene|que mide) {size}(?:, | por | x | × ){size}(?:, | por | x | × | y ){size}{_Q}(?:cuantos litros (?:de agua )?(?:caben|tiene|hacen falta para llenarl[oa]|se necesitan para llenarl[oa]|contiene|puede contener)|(?:que|cual es su) capacidad(?: tiene)?(?: en litros)?|cuantos litros son)(?: en (?:ella|el))?", t)
    if not m:
        return []
    values, units = m.groups()[0:6:2], list(m.groups()[1:6:2])
    if units[2] is None or any(u is None for u in units[:2]) and any(units[:2]):
        return []
    units = [u or units[2] for u in units]
    if re.search(r"capacidad", t) and "litros" not in t:
        why = "El volumen, con las medidas en decímetros: cada dm³ es un litro"
    else:
        why = "Con las medidas en decímetros, cada dm³ es un litro"
    return [Guess("evaluar", "*".join(f"({_in(v, u, 'dm')})" for v, u in zip(values, units, strict=True)), why)]


def _map(t: str) -> list[Guess]:
    """Escala 1:n: lo real es n veces lo dibujado."""
    m = re.fullmatch(rf"(?:en )?(?:un |el )?(?:mapa|plano|dibujo|maqueta)(?: esta)?(?: hecho)? a escala 1 ?: ?(?P<s>\d{{1,3}}(?:\.\d{{3}})+|\d+)[,.]? (?P<rest>.+)", t)
    if not m:
        return []
    s, rest = m["s"].replace(".", ""), m["rest"]
    drawn = re.fullmatch(rf"(?:marca|mide|dos (?:ciudades|pueblos|puntos) (?:estan a|distan|estan separad[oa]s)|la distancia (?:entre [a-zñ ]+ )?es(?: de)?|una? [a-zñ]+ mide|hay|medimos|mido)(?: una distancia de)? (?P<v>{_N}) ?(?P<u>mm|cm){_Q}(?:que|cual es la|cuanto|a que) (?:es la )?(?:distancia |mide |miden )?(?:real )?(?:es|hay|hay en realidad|en realidad|separa[a-zñ ]*|estan(?: en realidad)?|distancia real|en la realidad)?(?: en realidad)?", rest)
    if drawn:
        long = Fraction(_v(drawn["v"])) * int(s) * _LONG[drawn["u"]]
        to = "km" if long >= 1000000 else "m"
        return [Guess("evaluar", _in(f"{_v(drawn['v'])}*{s}", drawn["u"], to), f"Lo real es {s} veces lo del dibujo; en {to}")]
    real = re.fullmatch(rf"(?:a )?cuantos (?P<u>mm|cm|centimetros|milimetros) (?:equivalen|miden|son|mediran|representan|corresponden)(?: a)? (?:una distancia de )?(?P<v>{_N}) ?(?P<w>{_L})(?: reales| de la realidad)?", rest)
    return [Guess("evaluar", f"{_in(real['v'], real['w'], real['u'])}/{s}", f"Lo del dibujo es lo real entre {s}; en {_SHORT[_LONG[real['u']]]}")] if real else []


def _mark(t: str) -> list[Guess]:
    """La nota que falta para llegar a una media, con todas valiendo igual."""
    if re.search(r"%|por ciento|peso|vale el|cuenta (?:el|un)", t):
        weights = re.findall(rf"({_N})[ (,]*(?:(?:con |de )?(?:un )?(?:peso|que cuenta|que vale)(?: de| del| el| un)*) ({_N}) ?%?\)?", t)
        rest = re.sub(rf"({_N})[ (,]*(?:(?:con |de )?(?:un )?(?:peso|que cuenta|que vale)(?: de| del| el| un)*) ({_N}) ?%?\)?", " ", t)
        if len(weights) < 2 or re.search(r"\d", rest) or not re.search(r"\bque (?:nota )?media (?:tengo|tiene|sale|me queda|queda|obtengo)\b|\b(?:halla|calcula|cual es) (?:la|mi) (?:nota )?media\b", rest):
            return []
        return [Guess("estadistica", {"datos": [_v(a) for a, _ in weights], "pesos": [_v(b) for _, b in weights]}, "Cada nota cuenta según su peso")]
    want = re.search(rf"\b(?:para que (?:la|mi) media (?:sea|salga|de|me de)(?: de)?(?: un)?|para (?:tener|sacar|llegar a|conseguir)(?: una| un)?(?: media)?(?: de)?) (?P<m>{_N})", t)
    if not want or not re.search(r"\bque nota (?:necesito|tengo que sacar|debo sacar|he de sacar|necesita|tiene que sacar|debe sacar|me hace falta)\b", t):
        return []
    rest = t[:want.start()] + " " + t[want.end():]
    if re.search(r"\b(?:al menos|dos examenes mas|los otros|los que faltan|respectivamente)\b", rest):
        return []
    got = [_v(x) for x in re.findall(_N, rest)]
    if not 1 <= len(got) <= 8 or not re.search(r"\b(?:saqu\w+|sac\w+|tengo|llevo|he sacado|obtuv\w+|notas?)\b", rest):
        return []
    named = re.search(r"\b(?P<k>segundo|tercer|cuarto|quinto)\b", rest)
    if named and {"segundo": 1, "tercer": 2, "cuarto": 3, "quinto": 4}[named["k"]] != len(got):
        return []
    return [Guess("resolver", f"({' + '.join(got)} + x)/{len(got) + 1} = {_v(want['m'])}", "x es la nota que falta; todas cuentan lo mismo")]


def _plates(t: str) -> list[Guess]:
    """«¿Cuántas matrículas hay con 4 números y 3 letras?»: 10 cifras y 27 letras, que se pueden repetir."""
    m = re.fullmatch(rf"cuant[oa]s (?P<w>matriculas|contrasenas|claves|codigos)(?: distint[oa]s| diferentes)? (?:hay|se pueden (?:hacer|formar)|puede haber|pueden hacerse|existen) (?:con|de|que tengan) (?P<a>{_COUNT}) (?:numeros|cifras|digitos) (?:y|seguid[oa]s de) (?P<b>{_COUNT}) (?P<x>letras|vocales|consonantes)(?P<r>(?: del alfabeto)?(?: de (?P<l>\d+) letras)?)", t)
    if not m:
        return []
    letters = m["l"] or {"letras": "27", "vocales": "5", "consonantes": "22"}[m["x"]]
    return [Guess("evaluar", f"10^{_v(m['a'])}*{letters}^{_v(m['b'])}", f"Cada cifra tiene 10 posibilidades y cada letra {letters}, y se pueden repetir" + ("" if m["l"] or m["x"] == "vocales" else "; si no valen todas (como en las matrículas de coche, que no llevan vocales ni Ñ ni Q), son menos"))]


def _choose(t: str) -> list[Guess]:
    m = re.fullmatch(rf"de cuantas (?:formas|maneras)(?: distintas| diferentes)? (?:puedo |se pueden? |podemos )?(?:elegir|escoger|seleccionar|tomar) (?P<k>{_COUNT}) (?P<w>[a-zñ]+) (?:de|entre|de entre|de un total de|de un grupo de) (?P<n>\d+)(?: [a-zñ]+)?", t)
    if not m or int(_v(m["k"])) > int(m["n"]):
        return []
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "combinaciones", "n": int(m["n"]), "k": int(_v(m["k"]))}, "El orden no importa: combinaciones")]


def _three_sides(t: str) -> list[Guess]:
    """«Un triángulo tiene lados 5, 6 y 7. Halla sus ángulos»."""
    sides = rf"(?:de )?({_N})(?: ?{_L})?(?:, | y ){_N_G}(?: ?{_L})?(?:,? y |, ){_N_G}(?: ?{_L})?"
    m = re.fullmatch(rf"(?:un |el )?triangulo (?:tiene |cuyos |de |con |mide )?(?:sus |los )?(?:tres )?lados (?:miden |son )?{sides}(?:{_Q}|,? )(?P<ask>.+)", t)
    b = None if m else re.fullmatch(rf"(?:halla |calcula |cuanto miden |determina |cuales son )?(?P<ask>(?:los |sus )?angulos|(?:el )?perimetro|(?:el )?area) (?:del|de un) triangulo (?:de|con|cuyos) lados (?:miden |son )?{sides}", t)
    found = m or b
    if not found:
        return []
    a, c, d = (_v(x) for x in (found.groups()[:3] if m else found.groups()[1:4]))
    long = sorted(map(Fraction, (a, c, d)))
    if long[0] + long[1] <= long[2]:
        return []
    if re.fullmatch(r"(?:halla |calcula |cuanto (?:miden|valen) |determina |cuales son )?(?:los |sus )?(?:tres )?angulos", found["ask"]):
        return [Guess("triangulo", {"a": a, "b": c, "c": d}, "Los tres lados: cada ángulo, por el teorema del coseno")]
    if re.fullmatch(r"(?:halla |calcula |cuanto (?:mide|vale) |determina |cual es )?(?:el |su )?perimetro", found["ask"]):
        return [Guess("evaluar", f"{a} + {c} + {d}", "El perímetro: la suma de los lados")]
    return []


def daily_measures(text: str) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r"[?!] *", ". ", t).replace("¿", "").replace("  ", " ")
    if len(t) > 400:
        return []
    for read in (_shopping, _change, _wheel, _path, _tiles, _litres, _map, _mark, _plates, _choose, _three_sides):
        if found := read(t):
            return found
    return []


__all__ = ["daily_measures"]
