# SPDX-License-Identifier: MIT
"""Problemas de ecuaciones contados: «el triple de un número menos 5 es 16», edades, números consecutivos, proporciones y repartos."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, vector

_WORDS = {"un": "1", "una": "1", "uno": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10"}
_N = r"\d+(?:[.,]\d+)?(?:/\d+)?"
_K = rf"(?:{_N}|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)"
_TIMES = {"doble": "2", "triple": "3", "cuadruple": "4", "quintuple": "5", "mitad": "1/2", "tercio": "1/3", "tercera parte": "1/3", "cuarta parte": "1/4", "quinta parte": "1/5", "decima parte": "1/10"}
_MANY = "|".join(_TIMES)
_X = r"(?:un numero|dicho numero|ese numero|el numero|el mismo numero|el mismo|si mismo)"


def _num(text: str) -> str:
    return _WORDS.get(text, text.replace(",", "."))


def _side(t: str) -> str | None:
    """«el doble de un número más 3» → 2*x + 3. Cada trozo, entre «más» y «menos», tiene que entenderse entero."""
    out = ""
    for sign, piece in re.findall(r"(?:^|\b(mas|menos|sumado con|sumado a|aumentado en|disminuido en|y)\b)\s*((?:(?!\b(?:mas|menos|sumado|aumentado|disminuido)\b|\by (?=su|el|la)).)+)", t.strip()):
        p = re.sub(r"^(?:a|al)\s+", "", piece.strip())
        if re.fullmatch(_K, p):
            term = _num(p)
        elif re.fullmatch(_X, p):
            term = "x"
        elif m := re.fullmatch(rf"(?:el |la |su |un )?(?P<k>{_MANY})(?: (?:de |del )(?:{_X[3:-1]}|numero))?", p):
            term = f"({_TIMES[m['k']]})*x"
        elif re.fullmatch(rf"(?:el |su )?cuadrado(?: (?:de |del )(?:{_X[3:-1]}|numero))?", p):
            term = "x^2"
        elif m := re.fullmatch(rf"(?P<k>{_K}) veces (?:{_X[3:-1]})", p):
            term = f"({_num(m['k'])})*x"
        else:
            return None
        minus = sign in ("menos", "disminuido en")
        out += f" {'-' if minus else '+'} {term}" if out else ("-" if minus else "") + term
    return out or None


def _number(g: dict) -> list[Guess]:
    left, right = _side(plain(g["a"])), _side(plain(g["b"]))
    if left is None or right is None or "x" not in left + right:
        return []
    return [Guess("resolver", f"{left} = {right}", "Una ecuación: x es el número que se busca")]


def _consecutive(g: dict) -> list[Guess]:
    n, kind = int(_num(g["n"])), g.get("kind") or ""
    how = plain(g.get("how0") or g["how"])
    if how in ("es", "vale") or g.get("how0") and plain(g["how"]) not in ("es", "vale"):
        return []
    step = 2 if kind.startswith(("par", "impar")) else 1
    terms = ["x"] + [f"(x + {step * k})" for k in range(1, n)]
    if not 2 <= n <= 12 or how.startswith("pro") and n > 3:
        return []
    joined = (" * " if how.startswith("pro") else " + ").join(terms)
    rest = f"{'par' if kind.startswith('par') else 'impar'}" if step == 2 else "entero"
    equation = f"{joined} = {_num(g['s'])}"
    return [Guess("resolver", {"ecuacion": equation, "desde": "0", "hasta": _num(g["s"])} if g.get("natural") else equation, f"x es el primero y los demás van de {step} en {step}; si x no sale {rest}, no los hay")]


def _ages(g: dict) -> list[Guess]:
    if "q1" not in g or "q2" not in g:                      # no dice la edad de quién
        return []
    old, young, k = _num(g["a"]), _num(g["b"]), _TIMES.get(g.get("k") or "") or _num(g["times"])
    same = lambda w: re.sub(r"^(?:el|la|su|mi|un|una) ", "", plain(w)).strip()  # noqa: E731
    who = [same(g[w]) for w in ("w1", "w2", "q1", "q2")]
    if who[0] == who[2] and who[1] == who[3]:
        pass
    elif who[0] == who[3] and who[1] == who[2]:
        old, young = young, old
    else:
        return []
    past = "hace" in plain(g["when"])
    s = "-" if past else "+"
    return [Guess("resolver", f"{old} {s} x = {k}*({young} {s} x)", f"x son los años que {'hace' if past else 'faltan'}; si sale negativo, fue al revés")]


def _together(g: dict) -> list[Guess]:
    a, b, k = g["a"], g["b"], _TIMES.get(g.get("k") or "") or _num(g["times"])
    if plain(a) == plain(b):
        return []
    return [Guess("resolver", {"ecuaciones": f"x = {k}*y; x + y = {_num(g['s'])}"}, f"Dos ecuaciones: x es {a} e y es {b}")]


_INVERSE = r"(?:obreros?|trabajador(?:es)?|operarios?|pintor(?:es)?|albanil(?:es)?|grifos?|maquinas?|jardineros?|personas?|camiones?|excavadoras?)"


def _three(kind: str, why: str):
    return lambda g: [Guess("porcentajes", {"calculo": "regla_tres", "a": _num(g["a"]), "b": _num(g["b"]), "c": _num(g["c"])} | ({"tipo": "inversa"} if kind == "inversa" else {}), why)]


def _shares(g: dict) -> list[Guess]:
    parts = [_num(p) for p in re.findall(_N, g["ps"])]
    return [Guess("porcentajes", {"calculo": "reparto", "total": _num(g["t"]), "partes": parts, "inverso": bool(g.get("inv"))}, "Un reparto " + ("inversamente proporcional" if g.get("inv") else "proporcional"))] if len(parts) > 1 else []


def _through(g: dict) -> list[Guess]:
    points = [vector(v) for v in re.findall(VEC, g["ps"])]
    if len(points) < 2 or any(len(p) != 2 for p in points) or len({str(p[0]) for p in points}) != len(points):
        return []
    return [Guess("metodo_numerico", {"metodo": "interpolacion", "puntos": points}, f"El polinomio de grado {len(points) - 1} o menos que pasa por esos {len(points)} puntos")]


def _written(template: str, why: str):
    return lambda g: [Guess("simplificar", template.format(**{k: f"({_num(v)})" for k, v in g.items()}), why)]


_ASK = r"(?:¿\s*)?(?:halla |calcula |encuentra |cual es |di |obten )?"
_IS = r"(?:es igual a|es|da|dan|son|vale|resulta|se obtiene|obtengo|suman)"
_TOLD = rf"(?:(?:el|la) (?P<k>{_MANY})|(?P<times>{_K}) veces)"
RULES = (
    (rf"{_ASK}(?:un numero (?:tal que|cuyo|que cumple que)\s+)?(?P<a>(?:el |la )?(?:{_MANY}|cuadrado) (?:de |del )?(?:un )?numero.*?|(?:un|el) numero (?:mas|menos|aumentado|disminuido|sumado)\b.*?|{_K} (?:mas|menos|veces) .*?numero.*?)\s+{_IS}\s+(?P<b>.+?)(?:\s*[.,]\s*(?:¿\s*)?(?:cual es|halla|calcula|que numero|di)[^\d]*)?\??", _number),
    (rf"{_ASK}(?:(?:la )?(?P<how0>suma|producto) de )?(?P<n>dos|tres|cuatro|cinco|seis|\d+) numeros (?:(?:enteros|(?P<natural>naturales|positivos)) )?(?:(?P<kind>pares|impares) )?consecutivos,?\s+(?:que |cuya |cuyo |y su |su )?(?P<how>suma|sumen|suman|producto|es|vale)(?: (?:es|sea|da|vale))?\s+(?P<s>\d+)(?:\s*[.,].*?(?:cuales son|hallalos|calculalos))?\??", _consecutive),
    (rf"(?P<w1>(?:un |una |el |la )?[a-zñ]+) tiene (?P<a>\d+) anos y (?P<w2>(?:su |el |la )?[a-zñ]+)(?: tiene)? (?P<b>\d+)(?: anos)?\s*[.,;]?\s*(?:¿\s*)?(?P<when>(?:dentro de|en|hace) cuantos anos) (?:la edad de(?: |l )(?P<q1>(?:la )?[a-zñ]+)|xxx) (?:sera|era|fue) {_TOLD} (?:de la|que la|la)(?: edad)? de(?: |l )(?P<q2>(?:la |su )?[a-zñ]+)\??", _ages),
    (rf"(?:(?:la )?edad de )?(?P<a>[a-zñ]+) (?:es|tiene) {_TOLD} (?:que la de|de la de|de anos que|años que|que|de la edad de|de) (?P<b>[a-zñ]+)\s*(?:,|y|e|\.)\s*(?:y )?(?:juntos|entre los dos|entre ambos|entre las dos|las dos edades|sus edades) (?:suman|tienen) (?P<s>\d+)(?: anos)?(?:\s*[.,].*)?", _together),
    (rf"(?:regla de tres:?\s*)?(?:si )?(?P<a>{_N}) (?P<u>[a-zñ/]+)(?: de [a-zñ]+)? (?:cuestan?|valen?|pesan?|son) (?P<b>{_N})\s*(?:€|euros?|kg|g|kilos?|gramos?)?\s*[.,;]?\s*(?:¿\s*)?cuanto (?:cuestan?|valen?|pesan?|costaran|son) (?P<c>{_N}) (?P=u)(?: de [a-zñ]+)?\??", _three("directa", "Una regla de tres directa")),
    (rf"(?:si )?(?P<a>{_K}) (?P<u>{_INVERSE}) (?:tardan?|acaban? en|hacen? (?:un|una|el|la) [a-zñ]+ en|terminan? en|necesitan?) (?P<b>{_N}) (?P<w>dias|horas|minutos|semanas|meses)(?: en [a-zñ ]+?)?\s*[.,;]?\s*(?:¿\s*)?(?:y )?(?:cuanto|cuantos dias|cuantas horas|cuantos minutos|cuantas semanas|cuantos meses|en cuanto tiempo)(?: tiempo)? (?:tardan?|tardaran|tardarian|necesitan|lo haran) (?P<c>{_K})(?: (?:{_INVERSE}))?\??", _three("inversa", "Una regla de tres inversa: a más manos, menos tiempo")),
    (rf"(?:un |el )?(?:coche|tren|ciclista|avion|movil|camion|autobus|barco)[a-zñ ]*? a (?P<v>{_N}) ?km/h\s*[.,;]?\s*(?:¿\s*)?(?:cuanto(?: tiempo)?|cuantas horas) tarda(?:ra)? en (?:recorrer|hacer) (?P<d>{_N}) ?km\??", _written("{d}/{v}", "El tiempo, en horas: la distancia entre la velocidad")),
    (rf"(?:un |el )?(?:coche|tren|ciclista|avion|movil|camion|autobus|barco)[a-zñ ]*? a (?P<v>{_N}) ?km/h\s*[.,;]?\s*(?:¿\s*)?(?:cuanto|que distancia|cuantos (?:km|kilometros)) (?:recorre|recorrera|hace) en (?P<h>{_N}) ?(?:h|horas?)\??", _written("{v}*{h}", "La distancia, en kilómetros: la velocidad por el tiempo")),
    (rf"(?:reparte|repartir|reparto de|dividir|divide)\s+(?P<t>{_N})\s*(?:€|euros)? (?:en partes |de forma |de manera )?(?P<inv>inversamente )?(?:directamente )?proporcional(?:es|mente)? a (?P<ps>{_N}(?:\s*(?:,|y|e)\s*{_N})+)", _shares),
    (rf"{_ASK}(?:interpola(?:r)? )?(?:el |un )?(?:polinomio(?: interpolador)?|parabola|recta) (?:de grado (?:dos|tres|\d) )?(?:que (?:pasa|pase) por|por|de)\s+(?:los puntos )?(?P<ps>{VEC}(?:\s*(?:,|y|;)?\s*{VEC}){{2,}})", _through),
    (rf"{_ASK}(?:el )?resto (?:de|al) (?:la division de |dividir )?(?P<a>\d+)\s*\^\s*(?P<e>\d+) (?:entre|por) (?P<n>\d+)", lambda g: [Guess("modular", {"calculo": "potencia", "a": int(g["a"]), "e": int(g["e"]), "n": int(g["n"])}, "El resto de una potencia")]),
    (rf"{_ASK}(?:el )?resto (?:de|al) (?:la division de |dividir )?(?P<a>\d+) (?:entre|por) (?P<n>\d+)", lambda g: [Guess("modular", {"calculo": "potencia", "a": int(g["a"]), "e": 1, "n": int(g["n"])}, "El resto de una división")]),
    (rf"(?:aumenta|incrementa|sube|aumentar|incrementar|subir)\s+(?P<a>{_N})\s*(?:€|euros)?\s+(?:en )?(?:un |el )?(?P<p>{_N})\s*(?:%|por ciento)", _written("{a}*(1+{p}/100)", "Un número más un tanto por ciento")),
    (rf"(?:disminuye|rebaja|baja|disminuir|rebajar|bajar|reduce|reducir)\s+(?P<a>{_N})\s*(?:€|euros)?\s+(?:en )?(?:un |el )?(?P<p>{_N})\s*(?:%|por ciento)", _written("{a}*(1-{p}/100)", "Un número menos un tanto por ciento")),
    (rf"{_ASK}(?:la )?altura del? (?:un )?triangulo equilatero (?:de |con )lado (?P<a>{_N})", _written("sqrt(3)/2*{a}", "La altura de un triángulo equilátero, por Pitágoras")),
    (rf"{_ASK}(?:el )?area lateral del? (?:un )?cono (?:de |con )radio (?P<r>{_N}) (?:y |, )?(?:de )?altura (?P<h>{_N})", _written("pi*{r}*sqrt({r}^2+{h}^2)", "El área lateral de un cono: π·radio·generatriz")),
    (rf"{_ASK}(?:el )?area (?:de (?:la superficie de )?)?(?:una )?esfera (?:de |con )radio (?P<r>{_N})", _written("4*pi*{r}^2", "El área de una esfera, 4·π·r²")),
    (r"(?:¿\s*)?cuant[oa]s (?:claves|codigos|contrasenas|pines) de (?P<k>\d+) (?:cifras|digitos)(?: (?:hay|existen|se pueden (?:hacer|formar)))?\??", lambda g: [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "variaciones_rep", "n": 10, "k": int(g["k"])}, "Cada puesto, cualquiera de las 10 cifras")]),
)

__all__ = ["RULES"]
