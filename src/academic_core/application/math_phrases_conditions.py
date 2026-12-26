# SPDX-License-Identifier: MIT
"""«Halla a y b para que f pase por un punto y tenga un máximo en otro», «el límite sea 3», «los puntos con tangente horizontal», «f si f'(x) = 2x y f(0) = 1»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, body, letters, var
from academic_core.application.math_phrases_numbers import _zero as _side
from academic_core.application.math_phrases_unknown_letter import _HEAD, _IS

_HEADS = r"(?:(?:halla|calcula|encuentra|determina|di|cuanto (?:vale|valen))\s+)?(?:los |el )?(?:valor(?:es)? )?(?:reales )?(?:del? )?(?:los )?(?:parametros |coeficientes )?(?P<k>[a-z](?:\s*(?:,|y|e)\s*[a-z])*)\s*,?\s*(?:para que|tal(?:es)? que|de (?:forma|modo|manera) que|sabiendo que|si)\s+"
_NUM = r"-?\s*[^\s,;()]+(?:\([^()]*\))?"
_POINT = r"\(\s*[^()]+?\s*[,;]\s*[^()]+?\s*\)"


# -- las condiciones de una función con letras
def _one_by_one(t: str) -> str:
    """«extremos en x = 1 y x = 3», «un extremo en x = 1 y otro en x = 3» → «extremo en 1 y extremo en 3»."""
    place = r"(?:x\s*=\s*)?(-?\s*[\w./]+)"
    kinds = r"(maximo|minimo|extremo|punto de inflexion|inflexion)"
    more = r"(?: (?:relativo|local|absoluto)(?:s|es)?)?"
    t = re.sub(r"\bpuntos de inflexion\b", "inflexions", re.sub(r"\binflexiones\b", "inflexions", t))
    t = re.sub(rf"\b{kinds}s{more} en {place} (?:y|e) (?:en )?{place}(?![\w(])", r"\1 en \2 y \1 en \3", t)
    return re.sub(rf"\b{kinds}{more} en {place} (?:y|e) otro{more} en {place}(?![\w(])", r"\1 en \2 y \1 en \3", t)


def _conditions(text: str) -> str | None:
    """«pase por (1,2), tenga un máximo en x = 3 y f'(0) = 1» → «pasa por (1,2); máximo en 3; f'(0) = 1». None si algo no se entiende."""
    out: list[str] = []
    rest = " " + _one_by_one(plain(text).replace("′", "'").strip(" .?¿")) + " "
    link = r"^[\s,;.]*(?:(?:y|e|ademas|que|tambien)\s+)*"
    x = r"(?:x\s*=\s*)?"
    while rest.strip(" ,;.?"):
        r = re.sub(link, "", rest)
        if m := re.match(rf"(?:su grafica |la grafica |la curva |la funcion )?(?:pas[ae] por|contenga (?:a )?|contiene (?:a )?)\s*(?:el |los )?(?:puntos? )?(?:[a-z]\s*=?\s*)?(?P<ps>{_POINT}(?:\s*(?:,|y|e)\s*(?:por )?(?:el )?(?:punto )?(?:[a-z]\s*=?\s*)?{_POINT})*)", r):
            out += [f"pasa por {p}" for p in re.findall(_POINT, m["ps"])]
        elif m := re.match(r"(?:pas[ae] por|contenga|contiene) (?:el )?origen(?: de coordenadas)?", r):
            out.append("pasa por (0,0)")
        elif m := re.match(r"(?P<n>[a-z]'{0,2}\(\s*[^()]+\s*\))\s*=\s*(?P<v>[^\s,;]+)", r):
            out.append(f"{m['n']} = {m['v']}")
        elif m := re.match(rf"(?:(?:tenga|tiene|presente|presenta|alcance|alcanza|haya|hay)\s+)?(?:un |una |su |extremos? )?(?P<w>maximo|minimo|extremo|punto de inflexion|inflexion)(?: (?:relativo|local|absoluto))?(?: de valor (?P<alto>{_NUM}))?\s+(?:en|para|cuando)\s+(?:el )?(?:punto )?(?:de abscisa )?(?:[a-z]\s*(?=\())?(?P<p>{_POINT}|{x}{_NUM})(?:\s+(?:de valor|que vale|que valga|y vale|con valor)\s+(?P<alto2>{_NUM}))?", r):
            w = m["w"].replace("punto de ", "")
            p, high = m["p"].strip(), m["alto"] or m["alto2"]
            if high and not p.startswith("("):
                p = f"({p.split('=')[-1].strip()}, {high})"
            out.append(f"{w} en {p}")
        elif m := re.match(rf"(?:(?:tenga|tiene)\s+)?(?:una |la )?(?:recta )?tangente horizontal\s+(?:en|para)\s+(?:el punto )?(?:de abscisa )?{x}(?P<p>{_NUM})", r):
            out.append(f"tangente horizontal en {m['p']}")
        elif m := re.match(rf"(?:(?:tenga|tiene)\s+)?(?:la |una )?(?:recta )?tangente\s+(?:en|para)\s+(?:el punto )?(?:de abscisa )?{x}(?P<p>{_NUM})\s+(?:es|sea|sera|de ecuacion)?\s*(?:la recta )?(?P<r>y\s*=\s*[^,;]+?)(?=\s*(?:[,;.]|\sy\s|$))", r):
            out.append(f"tangente {m['r'].replace(' ', '')} en {m['p']}")
        elif m := re.match(rf"(?:(?:la recta )?(?P<r>y\s*=\s*[^,;]+?)\s+(?:es|sea)\s+(?:la |su )?(?:recta )?tangente\s+(?:a (?:la|su) (?:grafica|curva)\s+)?(?:en|para)\s+(?:el punto )?(?:de abscisa )?{x}(?P<p>{_NUM}))", r):
            out.append(f"tangente {m['r'].replace(' ', '')} en {m['p']}")
        elif m := re.match(rf"(?:(?:tenga|tiene)\s+)?(?:una |la )?(?:recta tangente (?:de |con )|la tangente (?:de |con ))?pendiente\s+(?P<m>{_NUM})\s+(?:en|para)\s+(?:el punto )?(?:de abscisa )?{x}(?P<p>{_NUM})", r):
            out.append(f"pendiente {m['m']} en {m['p']}")
        else:
            return None
        rest = r[m.end():]
    return "; ".join(out)


def _with_conditions(g: dict) -> list[Guess]:
    f, v = body(g["f"]), g.get("x") or "x"
    asked = set(re.findall(r"[a-z]", re.sub(r"\b[ye]\b", ",", g["k"]))) if g.get("k") else None
    found = _conditions(g["c"])
    if not found or v not in letters(f) or not set(letters(f)) - {v} or asked is not None and not asked <= set(letters(f)) - {v}:
        return []
    return [Guess("estudio", {"expr": f, "var": v, "condiciones": found}, "Una función con letras que tiene que cumplir unas condiciones")]


# -- un límite que tiene que valer algo
def _limit(g: dict) -> list[Guess]:
    f, k = body(g["f"]), g["k"]
    if k not in letters(f) or k == g["v"] or g["v"] not in letters(f):
        return []
    point = {"infinito": "oo", "∞": "oo", "+infinito": "oo", "+∞": "oo", "-infinito": "-oo", "-∞": "-oo", "−∞": "-oo", "mas infinito": "oo", "menos infinito": "-oo"}.get(plain(g["p"]).strip(), g["p"].strip())
    return [Guess("limite", {"expr": f, "var": g["v"], "punto": point, "vale": g["w"].strip(" .?"), "letra": k}, f"El valor de {k} con el que el límite vale lo que se dice")]


# -- los puntos con una pendiente
def _slope(g: dict) -> list[Guess]:
    f = body(g["f"])
    v = var(f) if len(letters(f)) == 1 else "x"
    if v not in letters(f):
        return []
    why = "Los puntos donde la derivada vale lo que la pendiente"
    if g.get("line"):
        line = re.sub(r"^\s*y\s*=", "", g["line"]).strip(" .?")
        return [Guess("derivar", {"expr": f, "var": v, g["how"]: f"y = {line}"}, why)]
    return [Guess("derivar", {"expr": f, "var": v, "pendiente": g.get("m") or "0"}, why)]


# -- la función que tiene una derivada
def _from_derivative(g: dict) -> list[Guess]:
    f, v = g["f"].strip(" ,;"), g["v"]
    data = [re.sub(r"\s+", " ", d) for d in re.findall(r"[a-zA-Z]'{0,2}\(\s*[^()]+\)\s*=\s*[^\s,;]+", g["d"].replace("′", "'").replace("″", "''"))]
    left = re.sub(r"[a-zA-Z]'{0,2}\(\s*[^()]+\)\s*=\s*[^\s,;]+", " ", g["d"].replace("′", "'").replace("″", "''"))
    if not data or re.sub(r"\b(?:y|e|con|que|sabiendo|ademas)\b", " ", plain(left)).strip(" ,;.?") or letters(f) and v not in letters(f):
        return []
    order = len(g["p"].replace("″", "''"))
    return [Guess("primitiva", {"expr": f, "var": v, "datos": "; ".join(data), **({"orden": order} if order > 1 else {})}, "La función que tiene esa derivada y cumple los datos")]


def _through(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("primitiva", {"expr": f, "var": "x" if "x" in letters(f) else var(f), "datos": f"F({g['a'].strip()}) = {g['b'].strip()}"}, "La primitiva que pasa por un punto")] if len(letters(f)) <= 1 or "x" in letters(f) else []


def _only_root(g: dict) -> list[Guess]:
    f = g["f"].strip()
    return [Guess("soluciones", {"expr": _side({"f": f})}, "Cuántas soluciones tiene la ecuación, y por qué")] if len(letters(f)) == 1 else []


_F = r"(?:la )?(?:funcion |curva |grafica (?:de )?|parabola )*(?P<f>(?:[a-z]\s*\(\s*(?P<x>[a-z])\s*\)\s*=|y\s*=)?\s*[^=;]+?)"
_START = r"(?=(?:pas[ae] por|contenga|contiene|tenga|tiene|presente|presenta|alcance|alcanza|su grafica|la recta y|y\s*=|[a-z]'{0,2}\(\s*[^()]+\)\s*=)\s*)"
_LIM = r"(?:el )?(?:limite|lim)\s*"
_TO = r"(?:cuando\s+)?(?P<v>[a-z])\s*(?:→|->|tiende (?:a|hacia))\s*(?P<p>(?:mas |menos )?[^\s,]+)"
_DOS = r"(?:(?:halla|calcula|encuentra|determina|di|cuales son)\s+)?(?:(?:los |en que |el )?puntos?\s+)"
_CUR = r"(?:de |en )?(?:la )?(?:curva |grafica (?:de )?|funcion |parabola )*(?P<f>(?:[a-z]\([a-z]\)\s*=|y\s*=)?\s*[^=]+?)"
_THAT = r"\s*,?\s+(?:donde|en (?:los |el )?(?:que|cuales|cual)|cuya|con|que tienen?)\s+(?:la |una )?(?:recta )?(?:tangente\s+)?(?:(?:es|sea|tiene|tenga|de|con)\s+)?"
_SLOPES = (r"horizontal", r"pendiente\s+(?:igual a\s+)?(?P<m>[^\s=]+)", r"(?P<how>paralela|perpendicular)\s+a\s+(?:la )?(?:recta )?(?P<line>y\s*=\s*[^=]+)")
_POINT_FIRST = r"(?:(?:halla|calcula|encuentra|determina|di|cuales son)\s+)?(?:los |en (?:que|cuales) |el )?puntos?\s+(?:en (?:los |el )?(?:que|cual|cuales)|donde)?\s*(?:la )?(?:recta )?tangente a (?:la )?(?:curva |grafica (?:de )?|funcion |parabola )*(?P<f>(?:[a-z]\([a-z]\)\s*=|y\s*=)?\s*[^=]+?)\s+(?:es|sea|tiene|tenga)\s+"
_ALWAYS = r"(?:sea |dada |si )?(?:la )?(?:funcion |curva )?(?P<f>[a-z]\s*\(\s*x\s*\)\s*=\s*[^=.;¿?]+?)\s*[.;,]\s*(?:¿\s*)?(?:es (?:cierto|verdad) que |justifica (?:que |si )|comprueba (?:que |si ))?para (?:cualquier|todo) (?:valor de )?(?P<k>[a-z]) (?:existe|hay|se puede encontrar) (?:alguna |una )?(?:recta )?tangente a la (?:grafica|curva)(?: de)?(?: la)?(?: funcion)?(?: [a-z]\s*\(\s*x\s*\))? (?:que (?:sea|es) )?(?P<how>paralela|perpendicular) a (?:la )?(?:recta )?(?P<line>y\s*=\s*[^=?]+?)\s*\??(?:\s*\.?\s*(?:justifi\w+|razon\w+)(?: (?:la|tu|su) respuesta)?)?\.?"
_DER = r"(?P<n>[a-z])(?P<p>['′]{1,3}|″)\(\s*(?P<v>[a-z])\s*\)\s*=\s*(?P<f>[^=]+?)"
_SUCH = r"(?:que (?:cumpl[ae]|verifi(?:ca|que)|satisfa(?:ce|ga))(?: que)?|tal que|con|sabiendo que|si)"
_AT_POINT = r"[a-z]\s*\(\s*(?P<a>[^()=]+)\s*\)\s*=\s*(?P<b>[^\s=]+)"
RULES = (
    (rf"{_HEADS}{_F}\s*,?\s+{_START}(?P<c>.+)", _with_conditions),
    (rf"(?:sea |si |dada )?{_F}\s*[,;.]\s*(?:(?:halla|calcula|encuentra|determina)\s+)?(?:los |el )?(?:valor(?:es)? )?(?:de )?(?P<k>[a-z](?:\s*(?:,|y|e)\s*[a-z])*)\s+(?:para que|si|sabiendo que|tal(?:es)? que)\s+(?P<c>.+)", _with_conditions),
    (rf"{_HEAD}{_LIM}(?:de )?(?P<f>.+?)\s*,?\s+{_TO}\s*,?\s*{_IS}\s*(?P<w>[^=]+)", _limit),
    (rf"{_HEAD}{_LIM}{_TO}\s+(?:de )?(?P<f>.+?)\s*,?\s*{_IS}\s*(?P<w>[^=]+)", _limit),
    *((rf"{_DOS}{_CUR}{_THAT}{s}", _slope) for s in _SLOPES),
    *((rf"{_POINT_FIRST}{s}", _slope) for s in _SLOPES),
    *((rf"(?:ecuacion(?:es)? de )?(?:la |las )?rectas? tangentes? {_CUR.replace('(?:de |en )?', '(?:a |de )', 1)}\s*,?\s+(?:(?:que (?:es|sea|sean|son|tienen?|tenga)|con|de)\s+)?{s.replace('horizontal', 'horizontal(?:es)?').replace('paralela|perpendicular)', 'paralela|perpendicular)s?')}", _slope) for s in _SLOPES),
    (_ALWAYS, lambda g: _slope(g) if g["k"] in letters(body(g["f"])) else []),
    (rf"(?:(?:halla|calcula|encuentra|determina)\s+)?(?:la )?(?:funcion )?(?:[a-z](?:\(\s*[a-z]\s*\))?\s*)?,?\s*(?:si|sabiendo que|tal que|que cumple(?: que)?|con|que verifica)\s+{_DER}\s*(?:,|;|\sy\s|\sque\s)\s*(?P<d>.+)", _from_derivative),
    (rf"{_DER}\s*(?:,|;|\sy\s)\s*(?P<d>.+)", _from_derivative),
    (r"(?:(?:halla|calcula|encuentra|determina)\s+)?(?:la |una )?(?:primitiva|integral)\s+(?:de )?(?P<f>[^=]*?(?:[a-z]\([a-z]\)\s*=\s*)?[^=]+?)\s*,?\s+(?:cuya grafica |que |tal que )+(?:pas[ae] por)\s+(?:el )?(?:punto )?\(\s*(?P<a>[^(),;]+)\s*[,;]\s*(?P<b>[^(),;]+)\s*\)", _through),
    (r"(?:(?:halla|calcula|encuentra|determina)\s+)?(?:la |una )?(?:primitiva)\s+(?:de )?(?P<f>[^=]+?)\s*,?\s+(?:que )(?:valga|vale|se anula|se anule)\s*(?P<b>[^\s]+)?\s+(?:en|para|cuando)\s+(?:x\s*=\s*)?(?P<a>[^\s]+)", lambda g: _through({**g, "b": g.get("b") or "0"})),
    (rf"(?:[a-z]\(\s*[a-z]\s*\)\s*,\s*)?(?:la |una )?primitiva\s+(?:[a-z]\(\s*[a-z]\s*\)\s*)?(?:de )?(?P<f>[^=]+?)\s*,?\s+{_SUCH}\s+{_AT_POINT}", _through),
    (rf"(?:la |una )?primitiva\s+(?:[a-z]\(\s*[a-z]\s*\)\s*)?{_SUCH}\s+{_AT_POINT}\s+de\s+(?P<f>[^=]+)", _through),
    (r"(?:demuestra|prueba|comprueba|justifica|razona|ver|demostrar)\s+que\s+(?:la )?(?:ecuacion |funcion |polinomio )?(?P<f>[^<>]+?)\s+(?:tiene|posee|se anula en|corta al eje x en)\s+(?:exactamente |solo |solamente )?(?:una|un)\s+(?:sola |unica |unico |solo )?(?:solucion|raiz|punto)(?: (?:real|unica|unico))*", _only_root),
    (r"(?:cuantas (?:soluciones|raices)(?: reales)? (?:tiene|hay en)|(?:el )?numero de (?:soluciones|raices)(?: reales)? (?:de|que tiene))\s+(?:la )?(?:ecuacion |funcion |polinomio )?(?P<f>[^<>]+=[^<>=]+?)", _only_root),
)

__all__ = ["RULES"]
