# SPDX-License-Identifier: MIT
"""Dos o tres puntos y lo que se pide de ellos («mediatriz del segmento de extremos (1, 2) y (3, 6)», «¿están alineados?»), las razones de un ángulo desde una y cantidades que se duplican cada cierto tiempo."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, body, letters, vector

_ASK = r"(?:¿\s*)?(?:(?:halla|calcula|encuentra|determina|di|dame|cual (?:es|son)|cuanto (?:vale|mide)|comprueba|estudia|averigua)\s+)?(?:si\s+)?"
_JOIN = r"\s*(?:,|;|y|e|a|hasta)\s*(?:(?:el )?(?:punto )?)"
_NAME = r"(?:[a-z]\s*=?\s*)?"
_TWO = rf"(?P<ps>{_NAME}{VEC}{_JOIN}{_NAME}{VEC})"
_THREE = rf"(?P<ps>{_NAME}{VEC}{_JOIN}{_NAME}{VEC}{_JOIN}{_NAME}{VEC})"
_TWO_ROWS = {"mediatriz": "Mediatriz", "punto medio": "Punto medio", "pendiente": "Pendiente", "distancia": "Distancia", "longitud": "Distancia", "recta": "Recta", "vector": "Vector AB"}
_THREE_ROWS = {"baricentro": "Baricentro", "circuncentro": "Circuncentro", "ortocentro": "Ortocentro", "incentro": "Incentro", "circunferencia inscrita": "Radio de la inscrita", "medianas": "Medianas", "rectas de las alturas": "Rectas de las alturas", "altura": "Alturas", "area": "Área del triángulo", "perimetro": "Perímetro", "lados": "Lados", "circunferencia": "Circunferencia por los tres", "radio": "Radio", "plano": "Plano"}


def _points(g: dict) -> list[list[object]]:
    return [vector(v) for v in re.findall(VEC, g["ps"])]


def _two(g: dict) -> list[Guess]:
    a, b = _points(g)
    if len(a) != len(b):
        return []
    word = next(w for w in _TWO_ROWS if w in plain(g["w"]))
    if len(a) == 3 and word in ("mediatriz", "pendiente"):
        return []
    return [Guess("geometria", {"calculo": "dos_puntos", "A": a, "B": b, "pide": _TWO_ROWS[word]}, "Dos puntos: su recta, la distancia, el punto medio y la mediatriz")]


def _three(g: dict) -> list[Guess]:
    ps = _points(g)
    if len({len(p) for p in ps}) != 1:
        return []
    word = next(w for w in _THREE_ROWS if w in plain(g["w"]))
    if word == "plano" and len(ps[0]) != 3 or word in ("circuncentro", "ortocentro", "circunferencia", "radio") and len(ps[0]) != 2:
        return []
    return [Guess("geometria", {"calculo": "tres_puntos"} | dict(zip("ABC", ps, strict=True)) | {"pide": _THREE_ROWS[word]}, "Tres puntos: " + ("el plano que pasa por ellos" if len(ps[0]) == 3 else "su triángulo y la circunferencia que pasa por ellos"))]


def _aligned(g: dict) -> list[Guess]:
    ps = _points(g)
    if len({len(p) for p in ps}) != 1:
        return []
    used = {n for p in ps for c in p for n in letters(str(c))}
    if g.get("k") and used == {g["k"]}:
        return [Guess("geometria", {"calculo": "letra", "que": "alineados", "puntos": ps, "letra": g["k"]}, "El valor de una letra para que tres puntos estén en la misma recta")]
    if used or g.get("k"):
        return []
    return [Guess("geometria", {"calculo": "tres_puntos"} | dict(zip("ABC", ps, strict=True)) | {"pide": "¿Alineados?"}, "Si tres puntos están en la misma recta")]


# -- razones de un ángulo
_R = {"sen": "sen", "sin": "sen", "seno": "sen", "cos": "cos", "coseno": "cos", "tan": "tan", "tg": "tan", "tangente": "tan", "cotg": "cotg", "cot": "cotg", "cotangente": "cotg", "sec": "sec", "secante": "sec", "cosec": "cosec", "csc": "cosec", "cosecante": "cosec"}
_RATIO = r"(?:cosecante|cotangente|tangente|secante|coseno|seno|cosec|cotg|sen|sin|cos|tan|tg|cot|sec|csc)"
_ANGLE = r"\(?\s*(?:[a-zα-ω]|alfa|beta|theta)\s*\)?"
_Q = {"primer": 1, "primero": 1, "1": 1, "i": 1, "segundo": 2, "2": 2, "ii": 2, "tercer": 3, "tercero": 3, "3": 3, "iii": 3, "cuarto": 4, "4": 4, "iv": 4}
_RANGES = ((r"0\s*<=?\s*{x}\s*<=?\s*(?:pi/2|π/2|90)", 1), (r"(?:pi/2|π/2|90)\s*<=?\s*{x}\s*<=?\s*(?:pi|π|180)", 2), (r"(?:pi|π|180)\s*<=?\s*{x}\s*<=?\s*(?:3\*?(?:pi|π)/2|270)", 3), (r"(?:3\*?(?:pi|π)/2|270)\s*<=?\s*{x}\s*<=?\s*(?:2\*?(?:pi|π)|360)", 4))


def _ratios(g: dict) -> list[Guess]:
    x = g["x"].strip(" ()")
    where, q = plain(g.get("where") or "").strip(" ,.;"), None
    if where:
        w = re.sub(r"^(?:y |con |siendo |sabiendo que |donde )+", "", where)
        if re.fullmatch(rf"(?:(?:el angulo )?{re.escape(x)} (?:es |un )*|un angulo |angulo )?agudo", w):
            q = 1
        elif re.fullmatch(rf"(?:(?:el angulo )?{re.escape(x)} (?:es |un )*|un angulo |angulo )?obtuso", w):
            q = 2
        elif m := re.fullmatch(rf"(?:(?:el angulo )?{re.escape(x)} )?(?:esta |pertenece |es |se encuentra )*(?:en |al? |del? )*(?:el |l )?(?P<q>\w+?)(?:er|º|o)?\.? cuadrante", w):
            q = _Q.get(m["q"]) or _Q.get(m["q"] + "o") or _Q.get(m["q"] + "er")
        else:
            q = next((n for p, n in _RANGES if re.fullmatch(p.replace("{x}", re.escape(x)), w.replace("°", ""))), None)
        if q is None:
            return []
    asked = []
    for m in re.finditer(rf"({_RATIO})\s*(?:de |del )?(\(?\s*2\s*\*?\s*{re.escape(x)}\s*\)?|\(?\s*{re.escape(x)}\s*\)?|(?=\s*(?:,|y\b|e\b|$)))", plain(g["ask"])):
        name = _R[m[1]]
        double = "2" in (m[2] or "")
        if double and name not in ("sen", "cos", "tan"):
            return []
        asked.append(f"{name} {'2x' if double else 'x'}")
    left = re.sub(rf"{_RATIO}\s*(?:de |del )?(?:\(?\s*2?\s*\*?\s*{re.escape(x)}\s*\)?)?|\b(?:el|la|los|las|y|e|de|del|angulo|doble|valor|valores)\b|[,.\s?]", "", plain(g["ask"]))
    if re.search(r"\b(?:demas|otras|resto)\b.*\brazones\b|\brazones trigonometricas\b", plain(g["ask"])):
        asked, left = [], ""
    elif left or not asked:
        return []
    entry = {"calculo": "razones", "dato": f"{_R[plain(g['r'])]} x", "vale": body(g["v"]).strip()} | ({"cuadrante": q} if q else {}) | ({"pide": ", ".join(asked)} if asked else {})
    return [Guess("triangulo", entry, f"Las razones de un ángulo desde una de ellas; x es {x}" if x != "x" else "Las razones de un ángulo desde una de ellas")]


# -- lo que se multiplica por lo mismo cada cierto tiempo
_N = r"\d+(?:[.,]\d+)?"
_TIME = r"(?:segundos?|minutos?|min|horas?|h|dias?|semanas?|meses|mes|a[nñ]os?|s)"
_TIMES = {"duplica": "2", "dobla": "2", "divide": "2", "triplica": "3", "cuadruplica": "4"}


def _unit(u: str) -> str:
    u = plain(u)
    return {"h": "hora", "dia": "día", "dias": "día", "ano": "año", "anos": "año", "min": "minuto", "s": "segundo", "meses": "mes"}.get(u, u.rstrip("s") if u != "mes" else u)


def _dot(v: str) -> str:
    return v.replace(".", "").replace(",", ".") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", v) else v.replace(",", ".")


def _growth(g: dict) -> list[Guess]:
    unit = _unit(g["u"])
    if g.get("u2") and _unit(g["u2"]) != unit:
        return []
    factor = _TIMES[g["k"]] if g.get("k") else "1/2"
    entry = {"calculo": "crecimiento", "inicial": _dot(g["c"]), "factor": factor, "cada": _dot(g.get("cada") or "1")}
    entry |= {"tiempo": _dot(g["t"])} if g.get("t") else {"final": _dot(g["f"])}
    return [Guess("porcentajes", entry, f"Se {'multiplica por ' + factor if factor != '1/2' else 'queda en la mitad'} cada {g.get('cada') or 1} {unit}{'' if (g.get('cada') or '1') == '1' else 'es' if unit == 'mes' else 's'}; el tiempo, en {'meses' if unit == 'mes' else unit + 's'}")]


def _capital(g: dict) -> list[Guess]:
    rate = str(1 + float(g["r"].replace(",", ".")) / 100)
    rate = f"{float(rate):.10g}"
    if g.get("t"):
        from decimal import Decimal

        mode = "simple" if "simple" in plain(g["all"]) else "compuesto"
        return [Guess("finanzas", {"calculo": "interes", "C0": _dot(g["c"]), "r": str(Decimal(g["r"].replace(",", ".")) / 100), "t": _dot(g["t"]), "modo": mode}, f"Interés {mode}, anual")]
    if "simple" in plain(g["all"]):
        return []
    start, end = (_dot(g["c"]), _dot(g["f"])) if g.get("f") else ("1", _TIMES.get(re.sub(r"rse$", "", plain(g["k"])), ""))
    return [Guess("porcentajes", {"calculo": "crecimiento", "inicial": start, "factor": rate, "cada": "1", "final": end}, "Los años que tarda un capital, con interés compuesto anual")] if end else []


def _mean_rate(g: dict) -> list[Guess]:
    """(f(b) − f(a))/(b − a), escrita con los números puestos."""
    f = body(g["f"])
    if len(letters(f)) != 1:
        return []
    v = letters(f)[0]
    at = lambda q: re.sub(rf"(?<![a-zA-Zα-ωΑ-Ω]){v}(?![a-zA-Zα-ωΑ-Ω])", f"({q})", re.sub(rf"(?<=\d){v}(?![a-zA-Zα-ωΑ-Ω])", f"*({q})", f))  # noqa: E731
    if v in at("0"):
        return []
    a, b = g["a"].strip(" .?"), g["b"].strip(" .?")
    return [] if a == b else [Guess("simplificar", f"(({at(b)}) - ({at(a)}))/(({b}) - ({a}))", "La variación media: lo que cambia la función entre lo que cambia la variable")]


def _top(g: dict) -> list[Guess]:
    f = body(g["f"])
    if len(letters(f)) != 1 or g.get("v") and letters(f) != [g["v"]]:
        return []
    return [Guess("estudio", {"expr": f, "var": letters(f)[0], "pide": "extremos"}, "Un máximo: dónde se alcanza y cuánto vale")]


def _chain(g: dict) -> list[Guess]:
    steps = re.findall(rf"\b(sube|aumenta|se incrementa|crece|baja|disminuye|se rebaja|se reduce|cae)\s+(?:en )?(?:un |el )?({_N})\s*(?:%|por ciento)", plain(g["all"]))
    left = re.sub(rf"\b(?:sube|aumenta|se incrementa|crece|baja|disminuye|se rebaja|se reduce|cae)\s+(?:en )?(?:un |el )?{_N}\s*(?:%|por ciento)", " ", plain(g["all"]))
    if len(steps) < 2 or re.search(r"\d", left):
        return []
    up = ("sube", "aumenta", "se incrementa", "crece")
    return [Guess("porcentajes", {"calculo": "encadenadas", "porcentajes": [("" if w in up else "-") + n.replace(",", ".") for w, n in steps]}, "Varios cambios seguidos: se multiplican los factores")]


_LINK = r"(?:del segmento |que une |de la recta |de |del |entre |los puntos |el punto |los extremos |de extremos |con extremos |que pasa por |por |desde |cuyos extremos son |que va |determinado por |que determinan |que forman )*"
_TRI = r"(?:de |del |que pasa |por |los puntos |triangulo |con |sus |vertices |en |de vertices |cuyos vertices son |formado |circunscrita |al |a |determinado |tres |que forman )*"
RULES = (
    (rf"{_ASK}(?:la |el |las |los )?(?:ecuacion(?:es)? de |coordenadas de)?(?:la |l |el )?(?P<w>mediatriz|punto medio|pendiente|distancia|longitud|recta|vector)\s+{_LINK}{_TWO}", _two),
    (rf"{_ASK}(?:la |el |los )?(?:ecuacion de(?:l)? |coordenadas del )?(?:la |el )?(?P<w>baricentro|circuncentro|ortocentro|incentro|(?:radio de la )?circunferencia inscrita(?: en el)?|medianas|rectas de las alturas|alturas?|area|perimetro|lados|circunferencia|radio|plano)\s+{_TRI}{_THREE}(?:\s+desde (?:el (?:vertice|punto) )?(?P<from>[abc]|{VEC}))?", _three),
    (rf"{_ASK}(?:estan alineados )?(?:los puntos |los tres puntos )?{_THREE}\s*(?:estan|son|esten)?\s*(?:alineados|colineales|en la misma recta)?", _aligned),
    (rf"(?:(?:halla|calcula|encuentra|determina|para que valores? de)\s+)?(?:el valor de |los valores de )?(?P<k>[a-z])\s*,?\s*(?:para que|tal que|estan)?\s+(?:los )?(?:puntos )?{_THREE}\s*(?:esten|estan|sean)\s+(?:alineados|colineales|en la misma recta)", _aligned),
    (rf"(?:si |sabiendo que |dado que |se sabe que )?(?:el |la )?(?P<r>{_RATIO})\s*(?:de )?(?P<x>{_ANGLE})\s*(?:=|es|vale)\s*(?P<v>[^\s,;]+?)\s*(?P<where>(?:,|;|\s(?:y|con|siendo|donde)\s)[^¿]*?(?:cuadrante|agudo|obtuso|<[^,;]*))?\s*[,;.]?\s*(?:¿\s*)?(?:halla|calcula|determina|encuentra|cual es|cuanto (?:vale|valen|es))\s+(?P<ask>.+)", _ratios),
    (rf"(?:un[ao]? |el |la )?[a-zñ ]*?(?:de |con |hay )?(?P<c>{_N}) (?:[a-zñ]+ )?(?:que )?se (?P<k>duplica|dobla|divide|triplica|cuadruplica)n? cada (?:(?P<cada>{_N}) )?(?P<u>{_TIME})\s*[.,;]?\s*(?:¿\s*)?(?:cuant[oa]s (?:[a-zñ]+ )?(?:habra|hay|quedan|tendra|seran)|que (?:cantidad|poblacion) (?:habra|hay))(?: [a-zñ]+)? (?:a las?|al cabo de|dentro de|despues de|tras|en|pasad[oa]s) (?P<t>{_N}) (?P<u2>{_TIME})", _growth),
    (rf"(?:un[ao]? |el |la )?[a-zñ ]*?(?:de |con |hay )?(?P<c>{_N}) (?:[a-zñ]+ )?(?:que )?se (?P<k>duplica|dobla|divide|triplica|cuadruplica)n? cada (?:(?P<cada>{_N}) )?(?P<u>{_TIME})\s*[.,;]?\s*(?:¿\s*)?(?:cuanto (?:tiempo )?tarda(?:ra|ran|n)? en (?:llegar a|alcanzar|ser|haber)|(?:en|dentro de|al cabo de) cuant[oa]s? (?:tiempo|[a-zñ]+) (?:habra|hay|seran|llega(?:ra)? a|alcanza(?:ra)?)) (?:los |las )?(?P<f>{_N})(?: [a-zñ]+)?", _growth),
    (rf"(?P<all>(?:un[ao]? )?(?:capital|inversion|deposito|prestamo) de (?P<c>{_N})\s*(?:€|euros)?\s*(?:,|se (?:pone|invierte|coloca|deposita)|colocado|invertido|puesto)?\s*al (?P<r>{_N})\s*(?:%|por ciento)(?: anual)?(?: de)?(?: interes)?(?: (?:compuesto|simple))?(?: anual)? (?:durante|en|a|dentro de) (?P<t>{_N}) a[nñ]os(?:\s*[.,;]?\s*(?:¿\s*)?(?:cual es|cual sera|halla|calcula) (?:el )?(?:capital|valor) final)?)", _capital),
    (rf"(?P<all>(?:en )?(?:cuanto(?: tiempo)?|cuantos a[nñ]os) (?:tarda(?:ra)?|necesita|se tarda|hacen falta) (?:en |para )(?P<k>duplicar(?:se)?|doblar(?:se)?|triplicar(?:se)?|cuadruplicar(?:se)?) (?:un |el )?capital\s*,?\s*(?:colocado |invertido )?al (?P<r>{_N})\s*(?:%|por ciento)(?: anual)?(?: de)?(?: interes)?(?: compuesto)?(?: anual)?)", lambda g: _capital(g | {"k": re.sub(r"r(?:se)?$", "", plain(g["k"]))})),
    (rf"{_ASK}(?:la )?(?:velocidad media|tasa de variacion media|variacion media|tvm)\s+(?:de |del movil |en )?(?:la )?(?:funcion )?(?P<f>[^=]*=?[^=]+?)\s+(?:entre|en el intervalo|en|desde)\s+\[?(?:[a-z]\s*=\s*)?(?P<a>[^\s,;\[\]]+)\s*(?:y|e|a|hasta|,|;)\s*(?:[a-z]\s*=\s*)?(?P<b>[^\s,;\[\]]+)\]?", _mean_rate),
    (r"(?:¿\s*)?(?:(?:halla|calcula|determina|encuentra|cual es)\s+)?(?:el |la )?(?:valor|altura) (?:maxim|minim)[oa] (?:de |que alcanza )(?:la )?(?:funcion )?(?P<f>(?:[a-z]\s*\([a-z]\)\s*=\s*)?[^=]+)", _top),
    (r"(?:(?:la )?(?:altura|posicion|beneficio|temperatura|velocidad|funcion|el beneficio)[a-zñ ]*? (?:es|viene dad[ao] por)\s+)?[a-z]\s*\(\s*(?P<v>[a-z])\s*\)\s*=\s*(?P<f>[^=,;.]+?)\s*[.,;]\s*(?:¿\s*)?(?:halla|calcula|determina|encuentra|cual es|cuando alcanza)\s+(?:el |la |su )?(?:altura|beneficio|temperatura|velocidad|valor)? ?maxim[oa](?: (?:altura|beneficio|temperatura|velocidad|valor))?", _top),
    (rf"(?P<all>.*(?:sube|aumenta|baja|disminuye|crece|cae|incrementa|rebaja|reduce) (?:en )?(?:un |el )?{_N}\s*(?:%|por ciento).*(?:variacion|cambio|porcentaje|total|final|ha (?:subido|bajado)).*)", _chain),
)

__all__ = ["RULES"]
