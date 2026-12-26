# SPDX-License-Identifier: MIT
"""Los problemas de siempre: gallinas y conejos, dos grifos, trenes que se cruzan o se alcanzan, mezclas, la sombra de un árbol, un radio que se duplica, rebajas seguidas y cuántos términos hay que sumar.

Cada uno se lee entero: si sobra un número que no se ha usado, no se propone nada.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, letters
from academic_core.application.math_phrases_prices_ages_and_remainders import short_problems
from academic_core.application.math_phrases_two_unknowns import READERS
from academic_core.application.math_phrases_words import num
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.errors import AcademicCoreError

_WORDS = {"un": "1", "una": "1", "uno": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10", "doce": "12", "media": "0.5"}
_N = r"\d+(?:[.,]\d+)?"
_K = rf"(?:{_N}|{'|'.join(_WORDS)})\b"


def _v(t: str) -> str:
    return _WORDS.get(t) or str(num(t))


def _numbers(t: str) -> list[str]:
    return re.findall(rf"(?<![\w.,]){_N}(?!\w)", t)


def _system(equations: list[str], names: dict[str, str], why: str, **more) -> list[Guess]:
    return [Guess("resolver", {"ecuaciones": "; ".join(equations), "nombres": names, **more}, why)]


# -- cabezas y patas, coches y motos
_LEGS = {"gallina": 2, "pollo": 2, "pato": 2, "pavo": 2, "ganso": 2, "avestruz": 2, "paloma": 2, "persona": 2, "conejo": 4, "vaca": 4, "cerdo": 4, "oveja": 4, "cabra": 4, "caballo": 4, "perro": 4, "gato": 4, "cordero": 4, "ternero": 4, "arana": 8, "escarabajo": 6, "hormiga": 6}
_WHEELS = {"coche": 4, "camioneta": 4, "furgoneta": 4, "moto": 2, "motocicleta": 2, "bicicleta": 2, "bici": 2, "triciclo": 3, "quad": 4, "patinete": 2}
_SHOWN = {"arana": "Arañas", "avestruz": "Avestruces"}


def _legs(t: str) -> list[Guess]:
    of, limbs = (_LEGS, r"patas") if "patas" in t else (_WHEELS, r"ruedas")
    if not re.search(limbs, t):
        return []
    kinds = list(dict.fromkeys(w for m in re.finditer(r"[a-z]+", t) for w in of if m[0] in (w, w + "s", w + "es") or w == "avestruz" and m[0] == "avestruces"))
    ends = re.search(rf"({_N}) {limbs}", t)
    heads = re.search(rf"({_N}) (?:cabezas|animales|vehiculos|en total)", t) or re.search(rf"(?:hay|tiene|tengo|son|suman|total de|total) ({_N})(?! {limbs})", t)
    if len(kinds) != 2 or not ends or not heads or len(_numbers(t)) != 2 or of[kinds[0]] == of[kinds[1]]:
        return []
    names = {v: _SHOWN.get(k) or k.capitalize() + "s" for v, k in zip("xy", kinds)}
    return _system([f"x + y = {_v(heads[1])}", f"{of[kinds[0]]}*x + {of[kinds[1]]}*y = {_v(ends[1])}"], names, f"Se cuentan las cabezas y las {limbs}" if limbs == "patas" else "Se cuentan los vehículos y las ruedas", enteras=True)


# -- grifos y trabajos entre varios
_HOURS = r"(?:horas?|h|minutos?|min|dias?)"


def _taps(t: str) -> list[Guess]:
    if not re.search(r"\b(?:grifos?|canos?|bombas?|tuberias?|obreros?|pintor(?:es|a)?|albaniles?|personas?|maquinas?|impresoras?|jardiner[oa]s?)\b", t) or not re.search(r"junt[oa]s|a la vez|al mismo tiempo|entre l[oa]s (?:dos|tres)|abiert[oa]s|(?:llenar|llena)ra? (?:con|si)|los dos|las dos", t):
        return []
    ask = re.search(r"(?:en )?cuant[oa]s? (?:tiempo|horas|minutos|dias|tarda)", t)
    if not ask:
        return []
    said = t[: ask.start()]
    unit = re.findall(rf"\b({_HOURS})\b", said)
    base = {("hora" if u.startswith("h") else "minuto" if u.startswith("min") else "dia") for u in unit}
    if len(base) != 1:
        return []
    drain = re.search(rf"(?:desague|vacia|se vacia|sumidero)[^\d]*?({_K})", said)
    rates = [m[1] for m in re.finditer(rf"\ben ({_K})", said)]
    if drain and drain[1] in rates:
        rates.remove(drain[1])
    if len(rates) < 2 or len(rates) > 4 or len(_numbers(said)) > len(rates) + bool(drain):
        return []
    values = [Fraction(_v(r)) for r in rates]
    total = sum(1 / v for v in values) - (1 / Fraction(_v(drain[1])) if drain else 0)
    if total <= 0:
        return []
    name = {"hora": "Horas", "minuto": "Minutos", "dia": "Días"}[base.pop()]
    sums = " + ".join(f"1/{v}" if v.denominator == 1 else f"1/({v})" for v in values) + (f" - 1/{_v(drain[1])}" if drain else "")
    tail = ["m = 60*x"] if name == "Horas" and (1 / total).denominator != 1 else []
    each = f"Parte hecha en {dict(Horas='una hora', Minutos='un minuto').get(name, 'un día')}"
    return _system([f"{sums} = 1/x", *tail, "y = 1/x"], {"x": name} | ({"m": "En minutos"} if tail else {}) | {"y": each}, "En una unidad de tiempo cada uno hace la parte 1/t: se suman las partes")


# -- móviles
_THING = r"(?:coches?|tren(?:es)?|ciclistas?|camion(?:es)?|motos?|autobus(?:es)?|corredor(?:es)?|avion(?:es)?|barcos?|moviles|movil|vehiculos?|personas?|amigos?)"


def _movers(t: str) -> list[Guess]:
    if not re.search(rf"\b{_THING}\b", t):
        return []
    speeds = re.findall(rf"({_N}) ?(?:km/h|km por hora|kilometros por hora)", t)
    rest = re.sub(rf"{_N} ?(?:km/h|km por hora|kilometros por hora)", " ", t)
    if len(speeds) != 2 or "mismo sentido" in rest and "alcanz" not in rest:
        return []
    a, b = (_v(s) for s in speeds)
    if re.search(r"encuentr|cruz|sentidos? (?:contrari|opuest)", rest) and re.search(r"cuando|cuanto (?:tiempo )?tarda|en cuanto tiempo|a que distancia|donde", rest):
        away = re.findall(rf"({_N}) ?(?:km|kilometros)\b", rest)
        if len(away) != 1 or len(_numbers(rest)) != 1 or re.search(r"despues|mas tarde|antes", rest):
            return []
        return _system([f"{a}*t + {b}*t = {_v(away[0])}", f"x = {a}*t"], {"t": "Horas", "x": "Kilómetros del primero"}, "Van el uno hacia el otro: las dos distancias suman la que los separa")
    if "alcanz" in rest:
        late = re.search(rf"({_K}) (horas?|minutos?|min|h) (?:despues|mas tarde)|(?:al cabo de|tras|despues de) ({_K}) (horas?|minutos?|min|h)", rest)
        ahead = re.search(rf"({_N}) ?(?:km|kilometros) (?:por delante|de ventaja|mas adelante|delante)|(?:ventaja|separad[oa]s) (?:de |por )?({_N}) ?(?:km|kilometros)", rest)
        if bool(late) == bool(ahead):
            return []
        if late:
            if len(_numbers(rest)) > 1 or Fraction(b) <= Fraction(a):
                return []
            when = Fraction(_v(late[1] or late[3])) / (60 if (late[2] or late[4]).startswith("min") else 1)
            return _system([f"{a}*(t + {when}) = {b}*t", f"x = {b}*t"], {"t": "Horas desde que sale el segundo", "x": "Kilómetros recorridos"}, "Cuando lo alcanza, los dos han recorrido lo mismo")
        fast, slow = max(a, b, key=Fraction), min(a, b, key=Fraction)
        if len(_numbers(rest)) != 1 or fast == slow:
            return []
        return _system([f"{fast}*t = {slow}*t + {_v(ahead[1] or ahead[2])}", f"x = {fast}*t"], {"t": "Horas", "x": "Kilómetros que recorre el más rápido"}, "Cuando lo alcanza, ha recorrido lo mismo que el otro y la ventaja")
    return []


# -- mezclas
_AMOUNT = r"(?:litros?|l|kg|kilos?|gramos?|g|ml|cl)"


def _mixtures(t: str) -> list[Guess]:
    if not re.search(r"mezcl|anad|disolucion|solucion|aleacion", t):
        return []
    parts = re.findall(rf"({_N}) ?{_AMOUNT} (?:de [a-z ]+? )?(?:al|del|con un|con|de) ({_N}) ?(?:%|por ciento)", t)
    prices = re.findall(rf"({_N}) ?{_AMOUNT} (?:de [a-z ]+? )?(?:a|de) ({_N}) ?(?:€|euros)(?:/{_AMOUNT}| el {_AMOUNT}| por {_AMOUNT})?", t)
    if want := re.search(rf"cuant[oa]s ({_AMOUNT})\b[^\d]*?\b(?:al|del) ({_N}) ?(?:%|por ciento).*?(?:mezcla|obtener|conseguir|quede|resulte|sea)[^\d]*?\b(?:al|del) ({_N}) ?(?:%|por ciento)", t):
        fixed = re.search(rf"({_N}) ?{_AMOUNT}\b[^\d]*?\b(?:al|del) ({_N}) ?(?:%|por ciento)", t)
        if not fixed or len(_numbers(t)) != 4:
            return []
        c, p, q, r = (_v(x) for x in (fixed[1], fixed[2], want[2], want[3]))
        if not min(Fraction(p), Fraction(q)) < Fraction(r) < max(Fraction(p), Fraction(q)):
            return []
        return _system([f"{c}*{p} + x*{q} = ({c} + x)*{r}", f"y = {c} + x"], {"x": "Hay que añadir", "y": "Cantidad total"}, "Lo que hay de sustancia en cada parte suma lo que hay en la mezcla")
    if out := re.search(rf"\b(?:sale|salen|queda|quedan|resulta|resultan|obtien\w+|obtenemos|consig\w+|obtener|conseguir|la mezcla)\b[^\d?]*?\b(?:a|al|de|del) ({_N}) ?(%|por ciento|€|euros)", t):
        # «20 l de 4 € con otros 10 l y sale a 5 €»: ese 5 es de la mezcla, no del segundo; lo que falta es lo del otro
        first = re.search(rf"({_N}) ?{_AMOUNT} (?:de [a-z ]+? )?(?:al|del|con un|con|a|de) ({_N}) ?(?:%|por ciento|€|euros)", t[:out.start()])
        other = re.search(rf"\b(?:con|y|a) (?:otr[oa]s )?({_N}) ?{_AMOUNT}\b", t[first.end():out.start()]) if first else None
        if not other or len(_numbers(t)) != 4:
            return []
        c, p, d, r = (_v(x) for x in (first[1], first[2], other[1], out[1]))
        if (Fraction(c) + Fraction(d)) * Fraction(r) < Fraction(c) * Fraction(p):
            return []
        what = "Precio" if out[2] in ("€", "euros") else "Concentración (%)"
        return _system([f"{c}*{p} + {d}*x = ({c} + {d})*{r}", f"y = {c} + {d}"], {"x": f"{what} de la otra parte", "y": "Cantidad total"}, "Lo que aporta cada parte suma lo de la mezcla")
    for found, unit, why in ((parts, "Concentración (%)", "La media de las concentraciones, pesada por la cantidad de cada una"), (prices, "Precio de la mezcla", "La media de los precios, pesada por la cantidad de cada uno")):
        if len(found) > 1 and len(_numbers(t)) == 2 * len(found):
            top = " + ".join(f"{_v(c)}*{_v(p)}" for c, p in found)
            return _system([f"x = ({top})/({' + '.join(_v(c) for c, _p in found)})", f"y = {' + '.join(_v(c) for c, _p in found)}"], {"x": unit, "y": "Cantidad total"}, why)
    return []


# -- la sombra
def _shadow(t: str) -> list[Guess]:
    if "sombra" not in t or not re.search(r"altura|alto|alta|mide", t):
        return []
    long = re.search(rf"sombra[^\d]*?({_N}) ?(m|metros|cm)\b", t)
    angle = re.search(rf"({_N}) ?(?:°|º|grados)", t)
    if not long or not angle or len(_numbers(t)) != 2 or not 0 < Fraction(_v(angle[1])) < 90:
        return []
    return [Guess("simplificar", f"{_v(long[1])}*tan({_v(angle[1])}*pi/180)", "La altura es la sombra por la tangente del ángulo del sol con el suelo")]


# -- si se duplica un lado
_TIMES = {"duplica": "2", "dobla": "2", "triplica": "3", "cuadruplica": "4", "reduce a la mitad": "1/2"}
_POWER = {"perimetro": 1, "longitud": 1, "diagonal": 1, "area": 2, "superficie": 2, "volumen": 3, "capacidad": 3}


def _scaled(t: str) -> list[Guess]:
    m = re.search(rf"(?:el|la|los|las) (?:radio|lados?|aristas?|diametro|dimensiones|medidas) (?:de (?:un|una|la|el) [a-z]+(?: regular)? )?se (?P<k>{'|'.join(_TIMES)})n?\b|se (?P<k2>{'|'.join(_TIMES)})n? (?:el|la|los|las) (?:radio|lados?|aristas?|diametro|dimensiones|medidas)", t)
    if not m or _numbers(t):
        return []
    asked = [w for w in _POWER if re.search(rf"\b{w}\b", t)]
    if len(asked) != 1:
        return []
    k = _TIMES[m["k"] or m["k2"]]
    return [Guess("evaluar", f"({k})^{_POWER[asked[0]]}", f"Por cuánto se multiplica: {'el' if asked[0] in ('perimetro', 'volumen', 'area') else 'la'} {asked[0].replace('perimetro', 'perímetro').replace('area', 'área')} va con {'la medida' if _POWER[asked[0]] == 1 else 'el cuadrado de la medida' if _POWER[asked[0]] == 2 else 'el cubo de la medida'}")]


# -- rebajas seguidas
def _discounts(t: str) -> list[Guess]:
    if not re.search(r"\btotal\b|en conjunto|equivale|unico|al final|ha (?:subido|bajado|variado)", t) or re.search(r"euros|€", t):
        return []
    found = list(re.finditer(rf"({_N}) ?(?:%|por ciento)", t))
    if len(found) < 2 or len(_numbers(t)) != len(found):
        return []
    signs, last, start = [], 0, 0
    for m in found:                                          # el verbo que va delante de cada tanto por ciento; si no hay, el del anterior
        said = re.findall(r"\b(?:(rebaj|descuent|baj|reduc|dismin)|sub|aument|increment|encarec)", t[start:m.start()])
        last, start = (-1 if said[-1] else 1) if said else last, m.end()
        signs.append(last)
    return [Guess("porcentajes", {"calculo": "encadenadas", "porcentajes": [(int(v) if (v := float(_v(m[1]))) == int(v) else v) * s for s, m in zip(signs, found)]}, "Unos tantos por ciento seguidos: se multiplican los factores, no se suman")] if all(signs) else []


# -- cuántos términos
def _how_many_terms(t: str) -> list[Guess]:
    m = re.search(r"cuant[oa]s (?:terminos|numeros|sumandos) (?:(?:hay que sumar|se suman|se necesitan|hacen falta|tiene) )?(?:de |en )?(?:la (?:suma|serie|progresion|sucesion) )?(?P<l>-?\d+(?:\s*[+,]\s*-?\d+)+)\s*(?:\+|,)?\s*(?:\.\.\.|…)?[^\d]*?(?P<s>\d+)\s*$", t)
    if not m:
        return []
    terms = [int(x) for x in re.findall(r"-?\d+", m["l"])]
    d = terms[1] - terms[0]
    if len(terms) < 3 or d == 0 or any(b - a != d for a, b in zip(terms, terms[1:])):
        return []
    a = terms[0]
    return _system([f"n*(2*({a}) + (n - 1)*({d}))/2 = {m['s']}", f"u = {a} + (n - 1)*({d})"], {"n": "Términos", "u": "El último"}, "La suma de una progresión aritmética, con el número de términos por hallar", enteras=True, **({"positivas": True} if a > 0 and d > 0 else {}))


# -- tres cifras
_DIGIT = {"unidades": "z", "decenas": "y", "centenas": "x"}


def _three_digits(t: str) -> list[Guess]:
    if not re.search(r"numero de tres cifras", t):
        return []
    t = t.split("numero de tres cifras", 1)[1]
    t = re.sub(r"¿.*$|\b(?:halla|calcula|averigua|que numero es|cual es el numero).*$", "", t)
    equations = []

    def take(pattern: str, build) -> None:
        nonlocal t
        if m := re.search(pattern, t):
            equations.append(build(m))
            t = t[: m.start()] + " # " + t[m.end():]
    side = r"(?:la(?: cifra)?|las?) (?:de las )?(unidades|decenas|centenas)"
    take(rf"(?:(?:cuyas|sus|las) cifras )?suman? ({_N})|la suma de (?:sus|las) (?:tres )?cifras es ({_N})", lambda m: f"x + y + z = {m[1] or m[2]}")
    for _ in range(2):
        take(rf"{side} (?:es|son) (?:el |la )?(doble|triple|mitad) (?:que |de |del? )?{side}", lambda m: f"{_DIGIT[m[1]]} = {dict(doble='2*', triple='3*', mitad='1/2*')[m[2]]}{_DIGIT[m[3]]}")
        take(rf"{side} (?:es|son) (?:igual a |la suma de )?{side} y {side}", lambda m: f"{_DIGIT[m[1]]} = {_DIGIT[m[2]]} + {_DIGIT[m[3]]}")
        take(rf"{side} (?:es|son|tiene) ({_K}) (?:unidades )?(mas|menos|mayor|menor)(?: que| de)? {side}", lambda m: f"{_DIGIT[m[1]]} = {_DIGIT[m[4]]} {'+' if m[3] in ('mas', 'mayor') else '-'} {_v(m[2])}")
    take(rf"(?:al invertir(?:lo| el orden de (?:sus|las) cifras| sus cifras)?|si se invierte[a-z ]*?|al cambiar[a-z ]*?)[ ,]*(?:el numero |se )?(aumenta|disminuye) (?:en )?({_N})(?: unidades)?", lambda m: f"100*z + 10*y + x = 100*x + 10*y + z {'+' if m[1] == 'aumenta' else '-'} {m[2]}")
    left = re.sub(r"[#.,;:]|\b(?:y|e|que|si|cumple|ademas|tal|sabiendo|es)\b", " ", t)
    if len(equations) != 3 or left.strip():
        return []
    return _system([*equations, "n = 100*x + 10*y + z"], {"x": "Centenas", "y": "Decenas", "z": "Unidades", "n": "El número"}, "Cada cifra es una letra y el número es 100·x + 10·y + z", enteras=True)


# -- cuentas dichas con palabras
def _plain_sums(t: str, clean) -> list[Guess]:
    m = re.fullmatch(r"(?:suma|resta|multiplica|divide|opera|haz(?: la cuenta)?|cuanto (?:es|vale|da)|la suma de|el resultado de)\s*:?\s*([-+*/^().,\d\s·×:÷√]+)", t)
    if not m or not re.search(r"\d\s*[-+*/·×:÷]\s*[-(√]?\s*\d", m[1]):
        return []
    f = clean(m[1].replace("÷", "/").replace(":", "/"))
    return [Guess("evaluar", f, "Una cuenta")]


def _value_of(raw: str, clean) -> list[Guess]:
    """«valor de log₂(32)», «cuánto vale √16 + 2»: solo si no queda ninguna letra."""
    m = re.match(r"^\s*[¿]?\s*(?:(?:halla|calcula|di|cu[aá]l es)\s+)?(?:(?:el )?valor(?: exacto)? de|cu[aá]nto (?:vale|es|da))\s+(.+?)\s*[?.]*\s*$", raw, re.IGNORECASE)
    if not m:
        return []
    f = clean(m[1])
    if re.search(r"[a-záéíóúñ]{2,}\s+\w|[=<>;,]", re.sub(r"log\(\d+, ", "log(", f), re.IGNORECASE) or letters(f):
        return []
    try:
        mvexpr_parser.parse(f)
    except AcademicCoreError:
        return []
    return [Guess("simplificar", f, "Una cuenta")]


def _before_the_change(t: str) -> list[Guess]:
    """Lo que se paga ya rebajado (o subido), y se pregunta lo de antes."""
    m = re.search(rf"({_N}) ?(?:€|euros)\b[^\d]*?(?:despues de|tras|con|ya con|aplicado)[^\d]*?\b(?P<w>rebaja|descuento|subida|aumento|incremento)[^\d]*?({_N}) ?(?:%|por ciento)", t)
    if not m or len(_numbers(t)) != 2 or not re.search(r"(?:cuanto|que precio|cual era)[^.]*\b(?:costaba|valia|era|tenia|antes|original|inicial|sin)\b", t[m.end():]) or "iva" in t:
        return []
    down = m["w"] in ("rebaja", "descuento")
    p = Fraction(_v(m[3]))
    if down and p >= 100:
        return []
    return [Guess("evaluar", f"{_v(m[1])}/(1 {'-' if down else '+'} {_v(m[3])}/100)", f"El precio de antes, por 1 {'−' if down else '+'} {m[3]}/100, da el de ahora")]


def _floors(t: str) -> list[Guess]:
    m = re.fullmatch(r".*\b(sube|baja|va)\b (?:del?|desde el) (sotano|piso|planta)? ?(-?\d+) (?:al|hasta el) (sotano|piso|planta)? ?(-?\d+)[ ,.;]*(?:¿ ?)?cuant[oa]s (?:pisos|plantas) (?:ha |se )?(?:subid[oa]|bajad[oa]|sube|baja|recorre|recorrido|mueve)", t)
    if not m:
        return []
    a, b = (-int(n) if w == "sotano" else int(n) for w, n in ((m[2], m[3]), (m[4], m[5])))
    if m[1] == "sube" and b <= a or m[1] == "baja" and b >= a:
        return []
    return [Guess("evaluar", f"{max(a, b)} - ({min(a, b)})", "Los sótanos cuentan como negativos: se resta el de salida")]


_CLOCK = r"(?:(\d+) ?(?:h|horas?))?(?: ?(?:y )?(\d+) ?(?:min|minutos?|'))?(?: ?(?:y )?(\d+) ?(?:s|segundos?))?"


def _clock(t: str) -> list[Guess]:
    m = re.fullmatch(r"(?:suma |resta |calcula |cuanto (?:es|suman) )?(?P<a>\d[\w' ]*?) ?(?P<s>\+|-|mas|menos|y) ?(?P<b>\d[\w' ]*)", t)
    if not m or m["s"] == "y" and not t.startswith(("suma", "cuanto suman")):
        return []
    sides = [re.fullmatch(_CLOCK, m[k].strip()) for k in "ab"]
    if not all(sides) or not all(any(s.groups()) for s in sides):
        return []
    a, b = (sum(int(v or 0) * k for v, k in zip(s.groups(), (3600, 60, 1))) for s in sides)
    minus = m["s"] in ("-", "menos") or t.startswith("resta")
    if minus and b > a:
        return []
    return [Guess("evaluar", {"calculo": "tiempo", "segundos": [a, -b if minus else b]}, "Horas, minutos y segundos: cada 60 pasan al de delante")]


_PAIRS = {"chico": "chica", "chica": "chico", "nino": "nina", "nina": "nino", "hombre": "mujer", "mujer": "hombre", "aprobado": "suspenso", "suspenso": "aprobado"}


def _the_others(t: str) -> list[Guess]:
    """De un grupo partido en dos se da el tanto por ciento de una parte y se pregunta por la otra, o por la misma."""
    m = re.search(rf"(?P<n>\d+) (?:alumnos|estudiantes|personas|trabajadores|empleados|socios)\b.*?({_N}) ?(?:%|por ciento) (?:son |es |de (?:ellos |los alumnos )?(?:son )?)?(?P<a>[a-z]+?)(?:e?s)?\b.*?cuant[oa]s (?P<b>[a-z]+?)(?:e?s)?\b", t)
    if not m or len(_numbers(t)) != 2 or _PAIRS.get(m["a"]) is None or m["b"] not in (m["a"], _PAIRS[m["a"]]):
        return []
    p, n = Fraction(_v(m[2])), int(m["n"])
    share = p if m["a"] == m["b"] else 100 - p
    if not 0 <= p <= 100 or (share * n / 100).denominator != 1:
        return []
    return [Guess("evaluar", f"{n}*{_v(m[2])}/100" if m["a"] == m["b"] else f"{n}*(100 - {_v(m[2])})/100", "Los que quedan hasta el 100 %" if m["a"] != m["b"] else "El tanto por ciento de una cantidad")]


_AGES = {"doble": 2, "triple": 3, "cuadruple": 4}


def _ages(t: str) -> list[Guess]:
    k1 = rf"(?:(?P<{{0}}n>{_K}) veces|(?:el )?(?P<{{0}}w>doble|triple|cuadruple)(?: de)?)"
    m = re.fullmatch(rf"(?:la edad de (?:un |una |el |la )?|(?:un |una |el |la )?)(?P<x>padre|madre|abuel[oa]|ti[oa]|herman[oa] mayor) (?:es |tiene ){k1.format('a')} (?:que )?(?:la (?:edad )?(?:de |del )?)?(?:su |la de su )?(?P<y>hij[oa]|niet[oa]|sobrin[oa]|herman[oa](?: menor| pequen[oa])?),? (?:y |pero )?(?P<when>dentro de|hace) (?P<t>\d+) anos (?:sera|tendra|era|tenia) (?:solo )?{k1.format('b')}(?P<rest>[^\d]*)", t)
    if not m or re.search(r"\b(?:suma|entre|mas|menos)\b", m["rest"]):
        return []
    a, b = (_v(m[f"{c}n"]) if m[f"{c}n"] else str(_AGES[m[f"{c}w"]]) for c in "ab")
    s = "+" if m["when"] == "dentro de" else "-"
    return _system([f"x = {a}*y", f"x {s} {m['t']} = {b}*(y {s} {m['t']})"], {"x": m["x"].capitalize(), "y": m["y"].capitalize()}, "Los años pasan igual para los dos", positivas=True)


def _primes_between(t: str) -> list[Guess]:
    m = re.fullmatch(r"(?:(?:cuales son|di|halla|escribe|cuant[oa]s) )?(?:los )?(?:numeros )?primos (?:hay )?(?:(?:que hay )?entre (?:el )?(?P<a>\d+) y (?:el )?(?P<b>\d+)|(?:menores que|hasta(?: el)?) (?P<c>\d+))", t)
    if not m:
        return []
    if m["c"]:
        return [Guess("modular", {"calculo": "primos", "n": int(m["c"]) - ("menores" in t)}, "Los primos hasta un número, por la criba")]
    return [Guess("modular", {"calculo": "primos", "desde": int(m["a"]), "n": int(m["b"])}, "Los primos entre dos números, por la criba")] if int(m["a"]) < int(m["b"]) else []


def _rounded(t: str) -> list[Guess]:
    m = re.fullmatch(rf"(?:redondea(?:r)?|redondeo de|aproxima|trunca(?:r)?)\s+(?:el numero )?(?P<n>-?\d*[.,]?\d+)\s+(?:a|hasta|con)\s+(?:(?:las?|los?)\s+)?(?:(?P<w>unidades|decimas|centesimas|milesimas|diezmilesimas|decenas|centenas|millares)|(?P<k>{_K}) (?:cifras )?(?P<u>decimales|decimal|cifras significativas))", t)
    if not m:
        return []
    if m["w"]:
        places = {"unidades": 0, "decimas": 1, "centesimas": 2, "milesimas": 3, "diezmilesimas": 4, "decenas": -1, "centenas": -2, "millares": -3}[m["w"]]
        kind = {"decimales": places}
    else:
        kind = {"significativas" if "signif" in m["u"] else "decimales": int(_v(m["k"]))}
    return [Guess("evaluar", {"calculo": "redondeo", "numero": m["n"].replace(",", "."), **kind, **({"truncar": True} if t.startswith("trunca") else {})}, "Truncar un número" if t.startswith("trunca") else "Redondear un número")]


def classic_problems(raw: str, clean) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(raw)).strip(" ¿?¡!.")
    if len(t) > 500 or not re.search(r"\d|duplica|dobla|triplica|mitad|\bhasta (?:que|sacar|obtener|conseguir)\b", t):
        return []
    for read in (_legs, _taps, _movers, _mixtures, _shadow, _scaled, _discounts, _how_many_terms, _three_digits, _rounded, _before_the_change, _floors, _clock, _the_others, _ages, _primes_between, *READERS):
        if found := read(t):
            return found
    return _plain_sums(t, clean) or _value_of(raw, clean) or short_problems(raw, clean)


__all__ = ["classic_problems"]
