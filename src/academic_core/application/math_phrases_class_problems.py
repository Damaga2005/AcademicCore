# SPDX-License-Identifier: MIT
"""Problemas cortos de clase, con los datos por delante: el 20 % del 50 % de 300, bolsas iguales, autobuses que vuelven a coincidir, la última cifra de una potencia, la valla, la pelota que rebota, sectores, alturas y diagonales."""

from __future__ import annotations

import re
from fractions import Fraction
from math import lcm

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?"
_L = r"(?: ?(?:mm|cm|dm|m|km|metros|centimetros))?"
_ASK = r"(?:calcul\w+|hall\w+|determin\w+|cual es|cuanto (?:mide|vale)|que)"
_ANGLE = r"(?: ?°| ?º| grados)"
_LIST = r"\d+(?:(?:, | y | e |, y )\d+)+"
_PART = {"la mitad": Fraction(1, 2), "un tercio": Fraction(1, 3), "la tercera parte": Fraction(1, 3), "dos tercios": Fraction(2, 3), "un cuarto": Fraction(1, 4), "la cuarta parte": Fraction(1, 4), "tres cuartos": Fraction(3, 4), "tres cuartas partes": Fraction(3, 4)}


def _v(w: str) -> str:
    return w.replace(",", ".")


def _nested_percent(t: str) -> list[Guess]:
    """«¿Cuál es el 20 % del 50 % de 300?»"""
    m = re.fullmatch(rf"(?:(?:cuanto|cual) es |calcula )?(?P<p>(?:(?:el )?{_N} ?% del? ?)+)(?P<v>{_N})(?: (?:euros|€|alumnos|personas|kg|m))?", t)
    ps = re.findall(rf"({_N}) ?%", m["p"]) if m else []
    return [Guess("evaluar", "*".join([f"{_v(p)}/100" for p in ps] + [_v(m["v"])]), "Un tanto por ciento de otro: se multiplican")] if len(ps) > 1 else []


def _taken_off(t: str) -> list[Guess]:
    """«Si a un número le quito el 30 % queda 140»."""
    m = re.fullmatch(rf"(?:si )?a un (?:numero|precio) (?:se )?le (?P<w>quit\w+|rest\w+|sum\w+|anad\w+|aument\w+) (?:el|un|su) (?P<p>{_N}) ?%,? (?:queda|quedan|da|sale|resulta|obtengo|se obtiene)(?: en)? (?P<v>{_N})(?:[.,;] (?:¿ ?)?(?:que|cual es(?: el)?|halla el|de que) (?:numero|precio)(?: (?:es|era|inicial|original|se trata))*)?", t)
    if not m:
        return []
    return [Guess("resolver", f"x*(1 {'-' if m['w'].startswith(('quit', 'rest')) else '+'} {_v(m['p'])}/100) = {_v(m['v'])}", "x es el número del principio")]


def _mixed(t: str) -> list[Guess]:
    """«2 1/2 más 3/4»: dos y medio."""
    n = r"\d+ \d+/\d+|\d+/\d+|\d+"
    m = re.fullmatch(rf"(?:(?:cuanto|cual) es |calcula )?(?P<a>{n}) ?(?P<o>\+|-|mas|menos|por|entre) ?(?P<b>{n})", t)
    if not m or not re.search(r"\d \d+/\d", t):
        return []

    def one(x: str) -> str | None:
        whole, _, part = x.rpartition(" ")
        if whole:
            up, down = map(int, part.split("/"))
            return f"({whole} + {part})" if 0 < up < down else None
        return f"({part})"

    a, b = one(m["a"]), one(m["b"])
    return [Guess("evaluar", f"{a} {({'mas': '+', 'menos': '-', 'por': '*', 'entre': '/'}).get(m['o'], m['o'])} {b}", "Un número mixto es el entero más la fracción")] if a and b else []


def _last_digit(t: str) -> list[Guess]:
    """«¿En qué cifra acaba 7^2023?», «resto de 2^100 entre 7»."""
    m = re.fullmatch(r"(?:(?:en que (?:cifra|numero) (?:acaba|termina)|(?:halla |calcula |cual es )?(?:la (?:ultima cifra|cifra de las unidades)|el (?:ultimo digito|digito de las unidades)) de) |(?P<r>(?:(?:halla |calcula |cual es )?el )?resto (?:de|al) (?:dividir )?))(?P<b>\d+) ?(?:\^|elevado a) ?\(?(?P<e>\d+)\)?(?: (?:entre|dividido (?:entre|por)|por) (?P<k>\d+))?", t)
    if not m or bool(m["r"]) != bool(m["k"]):
        return []
    from academic_core.application.math_phrases_numbers import power_remainder

    return power_remainder(int(m["b"]), int(m["e"]), int(m["k"] or 10))


def _same_rest(t: str) -> list[Guess]:
    """«El menor número que dividido entre 4, 5 y 6 da resto 1»."""
    m = re.fullmatch(rf"(?:cual es |halla |calcula |busca )?el (?:menor|numero mas pequeno|primer) (?:numero )?(?:natural )?(?P<than>mayor que (?:1|el resto) )?(?:que )?(?:al )?(?:dividi\w+|se divide) (?:entre|por) (?P<l>{_LIST}) (?:da|deja|se obtiene|tiene)(?: siempre)?(?: de| como)? resto (?P<r>\d+)", t)
    if not m or (r := int(m["r"])) >= min(ns := [int(x) for x in re.findall(r"\d+", m["l"])]):
        return []
    k = str(ns[-1])
    for n in ns[-2::-1]:
        k = f"mcm({n}, {k})"
    return [Guess("evaluar", f"{k} + {r}", f"El mínimo común múltiplo es el primero que da resto 0 (sin contar el 0), y {r} más allá da resto {r}")]


def _bags(t: str) -> list[Guess]:
    """«Tengo 24 caramelos y 36 chicles. ¿Cuántas bolsas iguales puedo hacer como máximo?»"""
    m = re.fullmatch(r"(?:[a-zñ]+ )?(?:tengo|tiene|tenemos|hay|quiero repartir|se tienen) (?P<l>\d+ [a-zñ]+(?: [a-zñ]+)?(?:(?:, | y |, y )\d+ [a-zñ]+(?: [a-zñ]+)?)+)[.,;] (?:¿ ?)?cuant[oa]s (?:bolsas|lotes|cajas|paquetes|grupos|equipos|ramos|cestas|bandejas) iguales (?:puedo|puede|podemos|se pueden?) (?:hacer|formar|preparar)(?: como maximo)?(?:,? sin que (?:sobre|quede) (?:nada|ningun[oa]?))?", t)
    if not m:
        return []
    ns = [int(x) for x in re.findall(r"\d+", m["l"])]
    k = str(ns[-1])
    for n in ns[-2::-1]:
        k = f"mcd({n}, {k})"
    return [Guess("evaluar", k, "El mayor número de bolsas que divide a todas las cantidades: el máximo común divisor")]


def _together_again(t: str) -> list[Guess]:
    """«Salen cada 12, 15 y 20 minutos. Si salen juntos a las 8:00, ¿a qué hora vuelven a coincidir?»"""
    m = re.fullmatch(rf"[a-zñ ]*? cada (?P<l>{_LIST}) (?P<u>minutos|horas)(?: respectivamente)?[.,;] (?:si )?(?:todos |los (?:dos|tres|cuatro) )?(?:salen|coinciden|suenan|han (?:salido|coincidido|sonado)|pasan)(?: (?:todos|todas))? (?:juntos |juntas |a la vez )?a las (?P<h>\d{{1,2}})(?::(?P<m>\d\d))?[.,;] (?:¿ ?)?a que hora (?:vuelven|volveran|vuelve|volvera) a (?:coincidir|salir juntos|sonar juntas|salir a la vez|sonar a la vez)", t)
    if not m or int(m["h"]) > 24 or int(m["m"] or 0) > 59:
        return []
    step = lcm(*(int(x) for x in re.findall(r"\d+", m["l"]))) * (60 if m["u"] == "horas" else 1)
    at = int(m["h"]) * 60 + int(m["m"] or 0) + step
    if at >= 24 * 60:
        return []
    ns = re.findall(r"\d+", m["l"])
    return [Guess("evaluar", {"calculo": "tiempo", "segundos": [at * 60]}, f"La hora de antes más el mínimo común múltiplo de {', '.join(ns[:-1])} y {ns[-1]} {m['u']}")]


def _fence(t: str) -> list[Guess]:
    """«Con 100 m de valla quiero cercar el mayor rectángulo posible»."""
    if not re.search(r"\brectang\w+", t) or re.search(r"\b(?:rio|pared|muro|division|dividid\w*|precio|cuesta|euros|doble|semicirc\w*|triang\w*|lado comun|sin valla)\b", t):
        return []
    m = re.fullmatch(rf"(?:con|se dispone de|tenemos|tengo|dispongo de|disponemos de) (?P<p>{_N}) ?(?:m|metros) de (?:valla|alambrada|alambre|cuerda|cerca|verja)[,.;]? (?:para |y )?(?:se quiere|quiero|queremos|hay que|vamos a|voy a)? ?(?:cercar|vallar|rodear|formar|hacer|construir) (?P<r>[a-zñ ,]*?)[.,;]? ?(?:¿ ?)?(?:que (?:medidas|dimensiones|lados)(?: (?:tiene|tendra|debe tener|ha de tener|dan|hacen))?|cuales son (?:sus|las) (?:medidas|dimensiones)|cual es (?:el|su) area maxima|(?:halla|calcula) (?:sus|las) (?:medidas|dimensiones))(?P<z>[a-zñ ,]*)", t)
    if not m or not re.search(r"\b(?:mayor|maxim[oa]s?|mas grande)\b", t):
        return []
    p = _v(m["p"])
    return [Guess("estudio", {"expr": f"x*({p}/2 - x)", "var": "x", "pide": "extremos"}, f"x es un lado y el otro es {p}/2 − x: el área es máxima en el vértice")]


def _bounces(t: str) -> list[Guess]:
    """«Una pelota cae desde 10 m y rebota la mitad cada vez. ¿Qué distancia recorre en total?»"""
    m = re.fullmatch(rf"(?:se deja caer una pelota|una pelota (?:cae|se deja caer|se suelta)) desde (?:una altura de )?(?P<h>{_N}) ?(?:m|metros)(?: de altura)?[.,;]?(?: y)? (?:en )?(?:cada (?:bote|rebote|vez) )?(?:rebota|sube|bota)(?: hasta| a)? (?P<k>{'|'.join(_PART)}|(?:el|un) {_N} ?%)(?: de (?:la altura(?: anterior)?|lo que cae))?(?: (?:cada|en cada) (?:vez|bote|rebote))?[.,;] (?:¿ ?)?que distancia (?:total )?(?:recorre|recorrera)(?: en total)?(?: hasta (?:pararse|que se para))?", t)
    if not m:
        return []
    k = f"({_PART[m['k']]})" if m["k"] in _PART else f"({_v(re.search(_N, m['k'])[0])}/100)"
    h = _v(m["h"])
    return [Guess("evaluar", f"{h} + 2*{h}*{k}/(1 - {k})", "Cae una vez; cada rebote se sube y se baja, y esas alturas son una progresión geométrica infinita")]


def _sector(t: str) -> list[Guess]:
    """«Un sector circular de radio 6 cm y ángulo 60°. Halla su área», «un arco de 45° en una circunferencia de 8 cm de radio»."""
    m = re.fullmatch(rf"(?:un |una )?(?P<w>sector(?: circular)?|arco) (?:de |con )?(?P<d>.+?)(?:[.,;] (?:¿ ?)?{_ASK}(?: (?:el|la|su))?(?: (?P<ask>area|longitud|arco|longitud del arco))?(?: mide| tiene)?)?", t)
    if not m:
        return []
    ask = m["ask"] or ("longitud" if m["w"] == "arco" else "area")
    r = re.search(rf"(?:radio (?:de |= ?)?({_N}){_L}|({_N}){_L} de radio)(?![\w°])", m["d"])
    a = re.search(rf"({_N}){_ANGLE}", m["d"])
    if not r or not a or len(re.findall(_N, t)) != 2 or ask == "area" and m["w"] == "arco" or not 0 < float(_v(a[1])) <= 360:
        return []
    r, a = _v(r[1] or r[2]), _v(a[1])
    if ask == "area":
        return [Guess("simplificar", f"pi*({r})^2*{a}/360", "El área de un sector: la del círculo, por la parte de los 360° que ocupa")]
    return [Guess("simplificar", f"2*pi*({r})*{a}/360", "La longitud de un arco: la de la circunferencia, por la parte de los 360° que ocupa")]


def _box(t: str) -> list[Guess]:
    """«Halla el volumen de un ortoedro de 3, 4 y 5 cm»."""
    m = re.fullmatch(rf"(?:{_ASK} )?(?:el )?(?P<w>volumen|area|superficie|diagonal|area total|superficie total) de un(?:a)? (?:ortoedro|prisma rectangular|caja|paralelepipedo) (?:(?:rectangular|de (?:lados|aristas|dimensiones)|que mide|con (?:lados|aristas)|de) )*(?P<a>{_N}){_L}(?:,| x| por| ×) ?(?P<b>{_N}){_L}(?: y| x| por| ×|,) ?(?P<c>{_N}){_L}", t)
    if not m or len(set(re.findall(r"(?<=\d) ?(mm|cm|dm|m|km)\b", t))) > 1:
        return []
    a, b, c = (_v(m[k]) for k in "abc")
    if m["w"] == "volumen":
        return [Guess("evaluar", f"{a}*{b}*{c}", "El volumen, largo por ancho por alto")]
    if m["w"] == "diagonal":
        return [Guess("simplificar", f"sqrt({a}^2 + {b}^2 + {c}^2)", "La diagonal, con Pitágoras en el espacio")]
    return [Guess("evaluar", f"2*({a}*{b} + {a}*{c} + {b}*{c})", "Las seis caras, iguales dos a dos")]


def _height(t: str) -> list[Guess]:
    """«El área de un triángulo es 24 y la base mide 8. ¿Cuánto mide la altura?»"""
    sq = r"(?: ?(?:mm|cm|dm|m)²| (?:metros|centimetros) cuadrados)?"
    m = re.fullmatch(rf"el area de un (?P<w>triangulo|rectangulo|paralelogramo) (?:es|mide|vale)(?: de)? (?P<s>{_N}){sq} y (?:la|su) (?P<k>base|altura) (?:es|mide|vale)(?: de)? (?P<b>{_N}){_L}[.,;] (?:¿ ?)?{_ASK} (?:la|su) (?P<o>base|altura)", t)
    if not m or m["k"] == m["o"]:
        return []
    tri = m["w"] == "triangulo"
    return [Guess("evaluar", f"{'2*' if tri else ''}{_v(m['s'])}/{_v(m['b'])}", f"El área es base por altura{' entre dos' if tri else ''}: se despeja")]


def _by_diagonal(t: str) -> list[Guess]:
    """«La diagonal de un rectángulo mide 13 y un lado 5. Halla el área»."""
    m = re.fullmatch(rf"la diagonal de un rectangulo (?:mide|es|vale)(?: de)? (?P<d>{_N}){_L} y (?:un[oa]? (?:de sus )?lados?|un lado|la base|la altura)(?: mide| es)?(?: de)? (?P<a>{_N}){_L}[.,;] (?:¿ ?)?{_ASK} (?:el|su|la) (?P<o>area|perimetro|otro lado)", t)
    if not m or float(_v(m["a"])) >= float(_v(m["d"])):
        return []
    d, a = _v(m["d"]), _v(m["a"])
    other = f"sqrt({d}^2 - {a}^2)"
    return [Guess("simplificar", {"area": f"{a}*{other}", "perimetro": f"2*({a} + {other})", "otro lado": other}[m["o"]], "El otro lado sale por Pitágoras")]


_READERS = (_nested_percent, _taken_off, _mixed, _last_digit, _same_rest, _bags, _together_again, _fence, _bounces, _sector, _box, _height, _by_diagonal)


def _asked_the_other_way(text: str) -> list[Guess]:
    """Lo mismo que ya se entiende, dicho en otro orden: «¿para qué valor de a es continua f(x) = …?», «un cohete sigue h(t) = …», «al menos una vez en 5 lanzamientos», «halla m para que la recta y = …»."""
    from academic_core.application import math_detect

    t = text.strip(" ¿.")
    if m := re.fullmatch(r"[Pp]ara qu[eé] valor(?:es)? de (?P<k>[a-z](?: y (?:de )?[a-z])?) es (?P<w>continua|derivable)(?: la funci[oó]n)? (?P<f>[a-z]\(x\) ?=[^?¿]+)\??", t):
        return math_detect._read(f"Halla {m['k']} para que {m['f'].strip()} sea {m['w']}")
    if m := re.fullmatch(r"(?:Un|Una|El|La) [a-zñáéíóú]+ (?:sigue|cumple|tiene como altura|se mueve seg[uú]n|sube seg[uú]n)(?: la (?:ecuaci[oó]n|funci[oó]n|ley))? (?P<f>[a-zA-Z]\([a-z]\) ?= ?[^?¿]+?)[.,;] ¿?(?:[Cc]u[aá]l es (?:la|su)|[Hh]alla (?:la|su)|[Cc]alcula (?:la|su)|[Qq]u[eé]) altura m[aá]xima(?: alcanza)?\??", t):
        return math_detect._read(f"La altura es {m['f']}. ¿Cuál es la altura máxima?")
    if m := re.fullmatch(r"(?P<a>[Hh]alla|[Cc]alcula|[Dd]etermina) (?P<k>[a-z](?: y [a-z])?) para que la (?:recta|par[aá]bola|curva) (?P<f>y ?= ?[^?¿]+? pase por .+)", t):
        return math_detect._read(f"Halla {m['k']} para que {m['f']}")
    if m := re.fullmatch(r"(?:(?:[Hh]alla|[Cc]alcula|[Cc]u[aá]l es) la )?[Pp]robabilidad de (?:que salga|sacar|obtener) (?P<w>cara|cruz|un \d|un (?:uno|dos|tres|cuatro|cinco|seis)) al menos una vez (?:en|al lanzar) (?P<n>\d+) (?:lanzamientos|tiradas|veces)\??", t):
        coin = m["w"] in ("cara", "cruz")
        return math_detect._read(f"Se lanza {'una moneda' if coin else 'un dado'} {m['n']} veces. ¿Probabilidad de que salga al menos {'una ' if coin else ''}{m['w']}?")
    return []


def class_problems(text: str) -> list[Guess]:
    if found := _asked_the_other_way(text):
        return found
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r" ?\? *", ". ", t)
    if len(t) > 300:
        return []
    for read in _READERS:
        if found := read(t):
            return found
    return []


__all__ = ["class_problems"]
