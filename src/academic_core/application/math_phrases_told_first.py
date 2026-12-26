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

    if "exp" in m["to"].lower():
        return _exponential(f"{m['z'].strip()} {m['to']}")
    return math_detect._read(f"escribe {m['z'].strip()} {re.sub('^a ', 'en ', m['to'].lower())}")


def _exponential(raw: str) -> list[Guess]:
    """«1 + i en forma exponencial», «forma exponencial de 1 + i»."""
    from academic_core.application.math_phrases_base import readable

    number = r"(?:el n[uú]mero (?:complejo )?|el complejo )?(?P<{0}>[^=]*(?<![^\W\d_])i(?![^\W\d_])[^=]*?)"
    m = re.fullmatch(rf"\s*(?:(?:pasa|escribe|pon|expresa|convierte)\s+)?{number.format('z')}\s+(?:a|en)\s+(?:su )?forma exponencial|\s*(?:(?:halla|calcula|escribe|cu[aá]l es)\s+)?(?:la )?forma exponencial del? {number.format('w')}", raw.strip(" .?¿"), re.IGNORECASE)
    z = m and (m["z"] or m["w"])
    return [Guess("complejo", {"z": z.strip(), "forma": "exponencial"}, "Un número complejo en forma exponencial, r·e^(iθ)")] if z and readable(z) else []


def _rectangle(t: str) -> list[Guess]:
    """«El perímetro de un rectángulo es 40 cm y la base mide el triple que la altura. ¿Cuánto mide cada lado?»"""
    side = {"base": "base", "largo": "base", "longitud": "base", "ancho": "altura", "anchura": "altura", "altura": "altura", "alto": "altura"}
    s = "|".join(side)
    m = re.fullmatch(rf"(?:el (?P<w>perimetro|area) de un (?:rectangulo|terreno rectangular|campo rectangular) (?:es|mide|vale)|un (?:rectangulo|terreno rectangular|campo rectangular) (?:tiene|mide) (?:un )?(?:de )?(?P<w2>perimetro|area)(?: de)?)"
                     rf" (?:de )?(?P<v>{_N})(?: ?(?P<u>mm|cm|dm|m|km)[²2]?)?\s*(?:y|,|\.)\s*(?:si )?(?:(?:el|la|su) )?(?P<a>{s}) (?:mide |es |tiene )?"
                     rf"(?:(?:el |la )?(?P<k>{'|'.join(_TIMES)}|mitad)|(?P<d>{_N})(?: ?(?:mm|cm|dm|m|km))? (?P<more>mas|menos)) (?:que|de)(?:l| el| la| su)? (?P<b>{s})"
                     rf"\s*[.,;]\s*(?:¿\s*)?(?:cuanto miden? (?:cada lado|cada uno|sus lados|los lados)|cuales son sus (?:dimensiones|medidas|lados)|(?:halla|calcula|determina|encuentra) (?:las |sus |los )?(?:dimensiones|medidas|lados)(?: del rectangulo)?|que dimensiones tiene)", t)
    if not m or side[m["a"]] == side[m["b"]]:
        return []
    x, y = ("x", "y") if side[m["a"]] == "base" else ("y", "x")
    link = (f"{x} = {y}/2" if m["k"] == "mitad" else f"{x} = {_TIMES[m['k']]}*{y}") if m["k"] else f"{x} = {y} {'+' if m['more'] == 'mas' else '-'} {_v(m['d'])}"
    whole = f"2*x + 2*y = {_v(m['v'])}" if (m["w"] or m["w2"]) == "perimetro" else f"x*y = {_v(m['v'])}"
    return [Guess("resolver", {"ecuaciones": f"{whole}; {link}"}, "x es la base e y la altura" + (f", en {m['u']}" if m["u"] else ""))]


def _ladder(t: str) -> list[Guess]:
    """«Una escalera de 5 m se apoya en una pared a 3 m del suelo. ¿A qué distancia está el pie?»: la escalera es la hipotenusa."""
    m = re.fullmatch(rf"una escalera de (?P<c>{_N}) ?(?P<u>m|cm)(?: de (?:largo|longitud))? (?:se apoya|esta apoyada|apoyada|llega|alcanza)[a-zñ ]*? (?:a |una altura de )+(?P<h>{_N}) ?(?P<u2>m|cm)(?: (?:del suelo|de altura|de alto))?\s*[.,;]\s*(?:¿\s*)?"
                     r"(?:a (?:que|cuanta) distancia (?:de la pared )?(?:esta|queda)[a-zñ ]*?(?:el )?(?:pie|base)[a-zñ ]*|(?:cuanto|que distancia) (?:hay|separa)[a-zñ ]*(?:pie|base)[a-zñ ]*)", t)
    if not m or m["u"] != m["u2"] or not re.search(r"suelo|altura|alto|llega|alcanza", t) or float(_v(m["c"])) <= float(_v(m["h"])):
        return []
    return [Guess("evaluar", f"sqrt({_v(m['c'])}^2 - {_v(m['h'])}^2)", f"La escalera es la hipotenusa: por Pitágoras, en {m['u']}")]


def _class(t: str) -> list[Guess]:
    """«En una clase de 30 hay 18 chicas. Si elijo dos al azar, ¿qué probabilidad hay de que sean dos chicas?»: sin devolver."""
    m = re.fullmatch(rf"en una? (?:clase|grupo|equipo|curso|reunion|empresa|caja|lote) (?:de|con) (?P<t>\d+)(?: (?:alumnos|personas|estudiantes|trabajadores|piezas|bombillas))? hay (?P<a>\d+) (?P<w>[a-zñ]+)\s*[.,;]\s*(?:si )?(?:se )?(?:elijo|elegimos|eligen|elige|escogen|escojo|cojo|cogen|sacan|saco|tomo|toman)(?: al azar)?(?: a)? (?P<n>{_COUNT})(?: (?:alumnos|personas|estudiantes|trabajadores|piezas|bombillas))?(?: al azar)?"
                     rf"\s*[.,;]\s*(?:¿\s*)?(?:que|cual es la|calcula la|halla la) probabilidad (?:hay (?:de )?|tengo (?:de )?|de )?que (?:las |los )?(?:(?P<q>{_COUNT}|ambas|ambos|todas|todos) )?(?:(?:sean|son) )?(?:(?P<q2>{_COUNT}) )?(?P<w2>[a-zñ]+)", t)
    if not m or m["w"] != m["w2"]:
        return []
    total, good, n = int(m["t"]), int(m["a"]), _int(m["n"])
    said = m["q2"] or m["q"]
    k = n if said in ("ambas", "ambos", "todas", "todos") else _int(said) if said else 0
    if not 0 < k <= n <= total or not good <= total or "sean" not in t and "son" not in t:
        return []
    if m["q2"] and m["q"] and _K.get(m["q"], m["q"]) != n and m["q"] not in ("ambas", "ambos", "todas", "todos"):
        return []
    from academic_core.application.math_phrases_draws_and_tests import _law_guess

    return _law_guess("hipergeometrica", {"N": total, "K": good, "n": n}, f"X={k}", f"Se eligen {n} de {total} sin devolver: una hipergeométrica con {good} {m['w']}")


def _one_to(t: str) -> list[Guess]:
    """«¿Cuánto suman los números del 1 al 100?»"""
    m = re.fullmatch(r"(?:cuanto suman|(?:calcula |halla |cuanto (?:es|vale) |cual es )?(?:la )?suma de) (?:todos )?(?:los )?(?:numeros )?(?:(?P<kind>pares|impares|enteros|naturales) )?(?:que hay )?(?:del?|desde(?: el)?) (?P<a>\d+) (?:al?|hasta(?: el)?) (?P<b>\d+)", t)
    if not m or int(m["b"]) <= int(m["a"]):
        return []
    a, b, step = int(m["a"]), int(m["b"]), 1
    if m["kind"] in ("pares", "impares"):
        odd, step = m["kind"] == "impares", 2
        a, b = a + (a % 2 != odd), b - (b % 2 != odd)
    n = (b - a) // step + 1
    return [Guess("evaluar", f"({a} + {b})*{n}/2", f"Son {n} números de {step} en {step}: el primero más el último, por la mitad de cuántos hay")] if n > 1 else []


def _hours(t: str) -> list[Guess]:
    """«3,75 horas en horas y minutos»: lo que pasa de la hora, por 60."""
    m = re.fullmatch(rf"(?:(?:cuanto|cuantas horas y minutos|que hora) (?:es|son) |pasa |convierte |expresa )?(?P<h>{_N}) (?P<u>horas?|minutos?) (?:(?:a|en) (?:horas y minutos|horas, minutos y segundos|minutos y segundos)|son cuantas horas y minutos)", t)
    if not m or "a minutos y segundos" in t and m["u"].startswith("hora"):
        return []
    seconds = Fraction(_v(m["h"])) * (3600 if m["u"].startswith("hora") else 60)
    return [Guess("evaluar", {"calculo": "tiempo", "segundos": [int(seconds)]}, "Lo que pasa de cada hora, por 60, son minutos; y lo que pasa del minuto, por 60, segundos")] if seconds.denominator == 1 else []


def _which_k(raw: str) -> list[Guess]:
    """«¿Para qué valor de k tiene x² + kx + 9 = 0 solución única?»: lo mismo que «halla k para que… tenga solución única»."""
    m = re.fullmatch(r"\s*¿?\s*[Pp]ara qu[eé] valor(?:es)? de (?P<k>[a-z]) (?P<h>tiene|admite|es|son) (?P<e>.+?=\s*-?[\w^²+*/ ()-]+?) (?P<w>(?:una |dos |infinitas )?(?:[uú]nica )?(?:soluci[oó]n|ra[ií]z|ra[ií]ces|soluciones)\b.*)", raw.strip(" .?"))
    if not m or m["h"] in ("es", "son"):
        return []
    from academic_core.application import math_detect

    return math_detect._read(f"halla {m['k']} para que {m['e']} tenga {m['w']}")


def _taylor(raw: str) -> list[Guess]:
    """«Desarrolla e^x en serie de Taylor hasta orden 4»: lo mismo que «Taylor de e^x en 0 de orden 4»."""
    how = r"en (?:serie|polinomio) de (?:[Tt]aylor|[Mm]ac ?[Ll]aurin)"
    m = re.fullmatch(rf"\s*(?:[Dd]esarrolla|[Ee]scribe|[Ee]xpresa) (?:(?:la )?funci[oó]n )?(?:{how} (?:(?:de )?(?:la )?funci[oó]n )?(?P<f>.+?)|(?P<g>.+?) {how})(?:,? (?:en|alrededor de|en torno a|centrad[oa] en)(?: el punto)? (?:x ?= ?)?(?P<c>-?[\w./]+))?,? (?:hasta (?:el )?|de |con )(?:orden|grado|t[eé]rminos? de (?:orden|grado)) (?P<n>\d+)(?:,? (?:en|alrededor de|en torno a|centrad[oa] en)(?: el punto)? (?:x ?= ?)?(?P<c2>-?[\w./]+))?", raw.strip(" ."))
    if not m:
        return []
    from academic_core.application import math_detect

    f = re.sub(r"^(?:[a-z]\s*\([a-z]\)|y)\s*=\s*", "", (m["f"] or m["g"]).strip(" ,"))
    return math_detect._read(f"taylor de {f} en {m['c'] or m['c2'] or 0} de orden {m['n']}")


def told_first(text: str) -> list[Guess]:
    if found := _which_k(text) or _taylor(text):
        return found
    if found := _exponential(text) or _polar(text):
        return found
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r"\? *", ". ", t)
    if len(t) > 400:
        return []
    for read in (_data, _clothes, _one_less, _plus_its_part, _ages, _tank, _multiples, _splits, _rectangle, _ladder, _class, _one_to, _hours):
        if found := read(t):
            return found
    return []


__all__ = ["several_things_of_f", "told_first"]
