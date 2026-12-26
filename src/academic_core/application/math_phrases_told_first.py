# SPDX-License-Identifier: MIT
"""Primero los datos y luego la pregunta, dichos como en la calle: «las notas son 5, 6, 7. Calcula la media», «3 pantalones y 5 camisas, ¿de cuántas maneras…?», «si quito uno, la media es 10», «se vacía a 5 litros por minuto»."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_statistics import _ONE, _summary

_N = r"\d+(?:[.,]\d+)?"
_ITEM = r"-?\d+(?:[.,]\d+)?"
_K = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
_COUNT = rf"(?:\d+|{'|'.join(_K)})"
_PART = {"mitad": 2, "tercera parte": 3, "tercio": 3, "cuarta parte": 4, "cuarto": 4, "quinta parte": 5, "sexta parte": 6, "septima parte": 7, "octava parte": 8, "novena parte": 9, "decima parte": 10}
_TIMES = {"doble": 2, "triple": 3, "cuadruple": 4, "quintuple": 5}


def _int(w: str) -> int:
    return _K.get(w) or int(w)


def _v(w: str) -> str:
    return w.replace(",", ".")


def _data(t: str) -> list[Guess]:
    """«Las notas son 5, 6, 7, 7, 9. Calcula media, mediana y moda»."""
    if back := re.fullmatch(rf"(?P<order>[^\d]*?\b{_ONE}) de (?:los |las |estos |estas )?(?:siguientes )?(?:numeros |datos |valores |notas )?:?\s*(?P<data>{_ITEM}(?:(?:, |; | y | e ){_ITEM}){{2,}})", t):
        t = f"datos {back['data']}. {back['order']}"
    m = re.fullmatch(rf"(?P<said>[^\d]*?)(?P<data>{_ITEM}(?:(?:, |; | y | e ){_ITEM}){{2,}})(?: [a-zñ€]+)?\s*[.:;]\s*(?P<order>[^\d]+)", t)
    if not m or re.search(r"\b(?:frecuencias?|probabilidad\w*|respectivamente|peso|pesos ponderad\w*|sucesion|progresion|termino|vector|regresion|poblacion y|polinomio|raices|muestra)\b", m["said"] + m["order"]):
        return []
    asked = re.findall(rf"\b{_ONE}\b", m["order"])
    rest = re.sub(r"\b(?:calcul\w*|hall\w*|determin\w*|obten\w*|encuentr\w*|di|dime|cual|cuales|cuanto|vale|es|son|sera|la|el|los|las|su|sus|de|del|y|e|estos|esos|datos|valores|notas|numeros)\b|[.,?¿]", " ", re.sub(rf"\b{_ONE}\b", " ", m["order"]))
    if not asked or rest.strip():
        return []
    data = "; ".join(re.findall(_ITEM, m["data"]))
    found = _summary({"what": " y ".join(asked), "data": data})
    from academic_core.application import math_detect

    return found or [g for g in math_detect._read(f"{asked[0]} de {data}") if g.op in ("estadistica", "simplificar")]


def _clothes(t: str) -> list[Guess]:
    """«3 pantalones y 5 camisas. ¿De cuántas maneras me puedo vestir?»: uno de cada."""
    m = re.fullmatch(rf"[a-zñ ]*?(?P<list>{_COUNT} [a-zñ]+(?: [a-zñ]+)?(?:(?:, | y | e |, y ){_COUNT} [a-zñ]+(?: [a-zñ]+)?)+)\s*[.,;]\s*(?:¿\s*)?(?:de |en )?cuant[oa]s (?:maneras|formas|modos|combinaciones|menus|conjuntos)(?: distint[oa]s| diferentes)?(?: [a-zñ ]*)?", t)
    if not m or not re.search(r"\b(?:vestir\w*|conjuntos?|combin\w+|menus?|eleg\w+ un[oa]? de cada|comer|un[oa] de cada)\b", t) or re.search(r"\b(?:sentar\w*|colocar\w*|orden\w*|repetir|fila|grupo)\b", t):
        return []
    n = [_int(w) for w in re.findall(rf"\b({_COUNT}) [a-zñ]+", m["list"])]
    return [Guess("evaluar", "*".join(map(str, n)), "Por cada cosa de una clase vale cualquiera de las otras: se multiplican")] if 2 <= len(n) <= 6 else []


def _one_less(t: str) -> list[Guess]:
    """«La media de 5 números es 12. Si quito uno, la media es 10. ¿Cuál he quitado?»"""
    m = re.fullmatch(rf"[a-zñ ]*?media de (?:las notas de |las edades de |los pesos de )?(?P<n>{_COUNT}) [a-zñ]+ es (?:de )?(?P<a>{_N})(?: [a-zñ]+)?\s*[.,;]\s*(?:y )?(?:si |al |cuando )?(?:se |le )?(?P<w>quit|elimin|retir|suprim|anad|agreg|incorpor|lleg|entr|sale|se va)\w* (?:se )?(?:un[oa]|otr[oa])(?: [a-zñ]+)?,? (?:y )?(?:la (?:nueva )?media (?:es|pasa a ser|pasa a|queda en|sube a|baja a|sera))(?: de)? (?P<b>{_N})(?: [a-zñ]+)?\s*[.,;]\s*(?:¿\s*)?(?:que (?:numero|nota|edad|peso)|cual|cuanto|que)\b[^\d]*", t)
    if not m or (n := _int(m["n"])) < 2:
        return []
    less = m["w"] in ("quit", "elimin", "retir", "suprim", "sale", "se va")
    a, b, k = _v(m["a"]), _v(m["b"]), n - 1 if less else n + 1
    return [Guess("evaluar", f"{n}*{a} - {k}*{b}" if less else f"{k}*{b} - {n}*{a}", f"La suma es la media por cuántos son: {'antes' if less else 'después'} {n if less else k} × {a if less else b}, {'después' if less else 'antes'} {k if less else n} × {b if less else a}, y se restan")]


def _plus_its_part(t: str) -> list[Guess]:
    """«¿Qué número sumado a su quinta parte da 36?»"""
    m = re.fullmatch(rf"(?:halla |calcula |busca )?(?:que|un|el) numero (?:que )?(?P<w>sumado (?:a|con)|mas|menos|aumentado en|disminuido en) su (?P<p>{'|'.join([*_PART, *_TIMES, 'cuadrado'])}) (?:da|es|es igual a|vale|suma|resulta) (?P<v>{_N})", t)
    if not m:
        return []
    p = m["p"]
    other = f"x/{_PART[p]}" if p in _PART else f"{_TIMES[p]}*x" if p in _TIMES else "x^2"
    return [Guess("resolver", f"x {'-' if m['w'].startswith(('menos', 'dism')) else '+'} {other} = {_v(m['v'])}", "x es el número que se busca")]


def _ages(t: str) -> list[Guess]:
    """«Un padre tiene 40 años y su hijo 10. ¿Cuándo tendrá el padre el triple que el hijo?»"""
    m = re.fullmatch(rf"(?:(?:un|una|el|la) )?(?P<a>[a-zñ]+) tiene (?P<x>\d+)(?: anos)? y (?:(?:su|un|una|el|la) )?(?P<b>[a-zñ]+)(?: tiene)? (?P<y>\d+)(?: anos)?\s*[.,;]\s*(?:¿\s*)?(?P<when>cuando|dentro de cuantos anos|en cuantos anos|hace cuantos anos|cuantos anos (?:tienen que|deben|han de) pasar para que) (?P<verb>tendra|tenia|tuvo|tenga) (?:el |la |su )?(?P<c>[a-zñ]+) (?:el (?P<k>{'|'.join(_TIMES)}))(?: de)?(?: anos| edad| la edad)? (?:que|de|del)(?: la de)? ?(?:el |la |su )?(?P<d>[a-zñ]+)", t)
    if not m or (m["c"], m["d"]) not in ((m["a"], m["b"]), (m["b"], m["a"])):
        return []
    old, young = (m["x"], m["y"]) if m["c"] == m["a"] else (m["y"], m["x"])
    return [Guess("resolver", f"{old} + x = {_TIMES[m['k']]}*({young} + x)", "x son los años que faltan; si sale negativo, ya pasó: fue hace esos años")]


def _tank(t: str) -> list[Guess]:
    """«Un depósito tiene 200 litros y se vacía a 5 litros por minuto. ¿Cuánto tarda en vaciarse?»"""
    m = re.fullmatch(rf"(?:un |una |el |la )?(?:deposito|tanque|piscina|bidon|cisterna|banera|aljibe) (?:tiene|contiene|con|de) (?P<v>\d{{1,3}}(?:\.\d{{3}})+|{_N}) ?(?P<u>litros|l|m3|m³)(?: de [a-zñ]+)? (?:y |que |,)? ?(?:se )?(?P<w>vacia|llena|pierde|gasta)(?: con un grifo)? (?:a (?:razon de )?|de )?(?P<r>{_N}) ?(?P=u) (?:por|cada|al|a la) (?P<t>segundo|minuto|hora|dia)\s*[.,;]\s*(?:¿\s*)?(?:cuanto(?: tiempo)? tarda(?:ra)? en|en cuanto(?: tiempo)?|cuando) (?:se )?(?:vaciarse|llenarse|quedar(?:se)? vacio|estar vacio|vacia\w*|llena\w*)", t)
    if not m or float(_v(m["r"])) == 0:
        return []
    volume = m["v"].replace(".", "") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", m["v"]) else _v(m["v"])
    return [Guess("evaluar", f"{volume}/{_v(m['r'])}", f"En {'días' if m['t'] == 'dia' else m['t'] + 's'}: lo que hay entre lo que {'entra' if m['w'] == 'llena' else 'sale'} en cada {'día' if m['t'] == 'dia' else m['t']}")]


def _multiples(t: str) -> list[Guess]:
    m = re.fullmatch(rf"(?:calcula |halla |cuanto (?:es|vale) |cual es )?(?:la )?suma de los (?:primeros (?P<n>\d+)|(?P<n2>\d+) primeros) multiplos (?:positivos )?de (?P<k>\d+)", t)
    if not m:
        return []
    n, k = int(m["n"] or m["n2"]), int(m["k"])
    return [Guess("evaluar", f"{k}*{n}*({n} + 1)/2", f"{k} + {2 * k} + … + {n * k}: es {k} veces 1 + 2 + … + {n}")] if n > 0 else []


def _splits(t: str) -> list[Guess]:
    """«Una bacteria se divide cada 20 minutos. Si hay 100, ¿cuántas habrá en 3 horas?»"""
    m = re.fullmatch(rf"(?:una |las |cada |cierta )?(?:bacterias?|celulas?|amebas?|levaduras?) se (?:divide|duplica|reproduce|dividen|duplican)n? (?:en dos )?cada (?P<c>{_N})? ?(?P<u>minuto|hora|dia)s?\s*[.,;]\s*(?:si |con )?(?:al principio |inicialmente )?(?:hay|habia|tenemos|partimos de|se parte de|empezamos con) (?P<n>{_COUNT})(?: [a-zñ]+)?,?\s*[.,;]?\s*(?:¿\s*)?cuantas (?:[a-zñ]+ )?(?:habra|hay|tendremos|seran) (?:[a-zñ]+ )?(?:en|al cabo de|dentro de|despues de|tras|a las?|pasad[oa]s) (?P<t>{_N}) (?P<w>minuto|hora|dia)s?", t)
    if not m:
        return []
    size = {"minuto": 1, "hora": 60, "dia": 1440}
    each, total = Fraction(_v(m["c"] or "1")) * size[m["u"]], Fraction(_v(m["t"])) * size[m["w"]]
    if not each:
        return []
    return [Guess("evaluar", f"{_int(m['n'])}*2^({total / each})", f"Se dobla cada vez que se divide, y eso pasa {str(total / each).replace('/', ' entre ')} veces")]


#: lo que se pide y el principio de su fila en el estudio
_LOOKS = {"vertice": "extremos", "cortes": "cortes", "puntos de corte": "cortes", "dominio": "dominio", "recorrido": "recorrido", "extremos": "extremos", "maximos": "extremos", "minimos": "extremos", "asintotas": "asíntotas",
          "monotonia": "crec|decrec", "curvatura": "cóncav", "simetria": "simetría", "puntos de inflexion": "puntos de inflexión|inflexión|punto"}


def several_things_of_f(raw: str) -> list[Guess]:
    """«Dado f(x) = x² − 4x + 3, halla el vértice y los cortes con los ejes»: el estudio lo dice todo."""
    m = re.fullmatch(r"\s*(?:[Dd]ad[oa] |[Ss]ea )?(?:la (?:funci[oó]n|par[aá]bola) )?(?:[a-z]\s*\(\s*(?P<v>[a-z])\s*\)|y)\s*=\s*(?P<f>[^,;¿]*?)\s*[,;.]\s*(?:¿\s*)?(?P<ask>(?:[Hh]all|[Cc]alcul|[Ee]ncuentr|[Dd]etermin|[Oo]bt[eé]n)[^\d=]*)", raw)
    if not m or not m["f"]:
        return []
    ask = plain(m["ask"]).strip(" .?")
    named = [w for w in _LOOKS if re.search(rf"\b{w}\b", ask)]
    rest = re.sub(rf"\b(?:{'|'.join(_LOOKS)})\b|\b(?:con los ejes|relativos|de corte|(?:hall|calcul|encuentr|determin|obten)\w*|el|la|los|las|sus?|y|e|de|puntos?|funcion|parabola)\b|[,.]", " ", ask)
    if len(named) < 2 or rest.strip():
        return []
    from academic_core.application.math_phrases_base import readable, var

    return [Guess("estudio", {"expr": m["f"], "var": m["v"] or var(m["f"]), "pide": "|".join(dict.fromkeys(_LOOKS[w] for w in named))}, "El estudio de la función: ahí está todo lo que se pide")] if readable(m["f"]) else []


def _polar(raw: str) -> list[Guess]:
    """«Pasa a forma polar 1 + i»: lo mismo que «pasa 1 + i a forma polar»."""
    m = re.fullmatch(r"\s*(?:pasa|escribe|pon|expresa|convierte)\s+(?P<to>(?:a|en)\s+(?:forma\s+)?(?:polar|exponencial|trigonom[eé]trica|bin[oó]mica))\s*:?\s+(?P<z>(?:el n[uú]mero (?:complejo )?)?[^a-hj-z]+)", raw.strip(" ."), re.IGNORECASE)
    if not m:
        return []
    from academic_core.application import math_detect

    return math_detect._read(f"escribe {m['z'].strip()} {re.sub('^a ', 'en ', m['to'].lower())}")


def told_first(text: str) -> list[Guess]:
    if found := _polar(text):
        return found
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r"\? *", ". ", t)
    if len(t) > 400:
        return []
    for read in (_data, _clothes, _one_less, _plus_its_part, _ages, _tank, _multiples, _splits):
        if found := read(t):
            return found
    return []


__all__ = ["several_things_of_f", "told_first"]
