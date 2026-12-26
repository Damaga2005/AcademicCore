# SPDX-License-Identifier: MIT
"""Intervalos de confianza y tamaños de muestra contados en cualquier orden: «¿a cuántas personas hay que encuestar para un error del 3 % con una confianza del 95 %?».

Se lee cada número con lo que lo nombra. Si sobra uno sin nombre, o falta un dato, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?"
_PC = r"\s*(?P<pc>%|por ciento)?"
_IS = r"\s*(?:(?:de|del|es|sea|fue|ha sido|igual|a|al|resulta|obtenida|conocida|vale)\s+(?:un |el )?|= ?|, ?)*"
_NAMED = {
    "nivel": (rf"\b(?:nivel de )?confianza{_IS}(?P<v>{_N}){_PC}", rf"\b(?:al |del |el |un )*(?P<v>{_N}){_PC} de (?:nivel de )?confianza", r"\bal (?P<v>(?:8|9)\d(?:[.,]\d+)?)\s*(?P<pc>%|por ciento)"),
    "alfa": (rf"\b(?:nivel de )?significacion{_IS}(?P<v>{_N}){_PC}",),
    "error": (rf"\berror\b(?:(?!confianza|desviacion|sigma|varianza)[^\d;?¿])*?(?P<v>{_N}){_PC}",),
    "sigma": (rf"(?:\bdesviacion(?: tipica| estandar)?(?: poblacional| de la poblacion| conocida)*|\bsigma\b|σ){_IS}(?P<v>{_N})",),
    "varianza": (rf"\bvarianza(?: poblacional| de la poblacion| conocida)*{_IS}(?P<v>{_N})",),
    "n": (r"\bmuestra (?:aleatoria |simple )*(?:de )?(?:tamano )?(?:n ?= ?)?(?P<v>\d+)\b(?!\s*%)", rf"\btamano(?: muestral)?{_IS}(?P<v>\d+)\b(?!\s*%)", r"\bn ?= ?(?P<v>\d+)\b", r"\b(?P<v>\d+) (?:datos|observaciones|medidas|mediciones|individuos|personas|alumnos|alumnas|piezas|pacientes|clientes)\b"),
    "media": (rf"\b(?:media(?: muestral| de la muestra| aritmetica)?|promedio){_IS}(?P<v>{_N})",),
    "p": (rf"\bproporcion(?: muestral| estimada| previa)*{_IS}(?:p ?= ?)?(?P<v>{_N}){_PC}",),
}


def _read(text: str, keys: tuple[str, ...]) -> dict[str, str] | None:
    """{dato: valor}; None si queda algún número sin nombre o un dato sale dos veces."""
    t, found = text, {}
    for key in keys:
        for pattern in _NAMED[key]:
            if m := re.search(pattern, t):
                v = m["v"].replace(",", ".")
                if "pc" in m.groupdict() and m["pc"]:
                    v = f"{float(v) / 100:.10g}"
                found[key] = v
                t = t[:m.start()] + " ; " + t[m.end():]
                break
    if re.search(r"\d", t):
        return None
    if "alfa" in found:
        if "nivel" in found:
            return None
        found["nivel"] = f"{1 - float(found.pop('alfa')):.10g}"
    if "varianza" in found:
        if "sigma" in found:
            return None
        found["sigma"] = f"{float(found.pop('varianza')) ** 0.5:.12g}"
    return found if 0 < float(found.get("nivel", "0.95")) < 1 else None


_WORDED = {"un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


def _points(t: str) -> str:
    """«cinco puntos porcentuales», «3 puntos» → «5 %»."""
    return re.sub(rf"\b({'|'.join(_WORDED)}|{_N}) puntos? porcentual(?:es)?\b", lambda m: f"{_WORDED.get(m[1], m[1])} %", t)


def _no_ages(t: str) -> str:
    """Sin las edades ni las fechas: sus números no son datos."""
    return re.sub(r"\b(?:de |entre )?(?:los )?\d+ (?:y|a) (?:los )?\d+ anos\b|\b(?:en|de) (?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)(?: de(?:l)?)? \d{4}\b|\b(?:en|del ano) (?:19|20)\d\d\b", " ", t)


def _size(g: dict) -> list[Guess]:
    t = _no_ages(_points(plain(g["all"])))
    d = _read(t, ("nivel", "alfa", "error", "sigma", "varianza", "p"))
    if not d or "error" not in d or float(d["error"]) <= 0 or "sigma" in d and "p" in d:
        return []
    level = {"nivel": d.get("nivel", "0.95")}
    said = "" if "nivel" in d else "; con una confianza del 95 %, porque no se dice otra"
    if "sigma" in d:
        return [Guess("intervalo_confianza", {"parametro": "tamano_media", "sigma": d["sigma"], "error": d["error"]} | level, "El tamaño de la muestra para estimar una media con ese error" + said)]
    if re.search(r"\bmedia\b", t) or not 0 < float(d["error"]) < 1:                       # para una media hace falta la desviación
        return []
    return [Guess("intervalo_confianza", {"parametro": "tamano_proporcion", "error": d["error"]} | ({"p": d["p"]} if "p" in d else {}) | level, "El tamaño de la muestra para estimar una proporción con ese error" + ("" if "p" in d else "; sin saber nada de ella se toma p = 1/2, el peor caso") + said)]


def _interval(g: dict) -> list[Guess]:
    t = plain(g["all"])
    d = _read(t, ("nivel", "alfa", "sigma", "varianza", "n", "media"))
    if not d or not {"n", "media", "sigma"} <= set(d) or re.search(r"\bproporcion\b", t):
        return []
    own = re.search(r"desviacion[a-z ]*(?:muestral|de la muestra)|cuasidesviacion", t)
    said = "" if "nivel" in d else "; al 95 %, porque no se dice otra confianza"
    if not own and re.search(r"\b(?:datos|observaciones|medidas|mediciones) (?:con|de|cuya|que tienen)\b", t) and not re.search(r"poblacion|conocida|\bsigma\b|σ|normal|varianza", t):      # la desviación de unos datos es la de la muestra
        base = {"parametro": "media", "n": d["n"], "media": d["media"], "nivel": d.get("nivel", "0.95")}
        return [Guess("intervalo_confianza", base | {"s": d["sigma"]}, "El intervalo de confianza de una media, con la desviación de esos datos: usa la t de Student" + said),
                Guess("intervalo_confianza", base | {"sigma": d["sigma"]}, "Lo mismo, si la desviación es la de toda la población (o por aproximación, con muchos datos): usa la normal" + said)]
    return [Guess("intervalo_confianza", {"parametro": "media", "n": d["n"], "media": d["media"], "s" if own else "sigma": d["sigma"], "nivel": d.get("nivel", "0.95")}, ("El intervalo de confianza de una media, con la desviación de la muestra: usa la t de Student" if own else "El intervalo de confianza de una media, con la desviación de la población: usa la normal") + said)]


def _survey(g: dict) -> list[Guess]:
    """El intervalo de una proporción contado: «de los 333 entrevistados, un 35,5 % mencionan la vivienda… Intervalo al 95 % para la proporción que…».

    El porcentaje y el número de personas tienen que salir en la misma frase, y el porcentaje, junto a lo que nombra la pregunta."""
    t = _points(plain(g["all"]))
    t = _no_ages(t)
    asks = list(re.finditer(r"\bintervalo de confianza\b", t))
    cut = max(t.rfind(". ", 0, asks[-1].start()), t.rfind("? ", 0, asks[-1].start())) if asks else -1
    if cut < 0 or not re.search(r"\bproporcion\b|\bporcentaje\b", t[cut:]):
        return []
    question, told = t[cut:], t[:cut]
    d = _read(question, ("nivel", "alfa"))
    if d is None or "nivel" not in d and re.search(r"\d", question):
        return []
    about = re.search(r"\b(?:proporcion|porcentaje)\b(.*)", question)[1]                     # type: ignore[index]
    asked = {w for w in re.findall(r"[a-zñ]{5,}", about)}
    found = []
    for sentence in re.split(r"(?<!\d)[.;?](?=\s|$)|(?<=\d)[.;](?=\s)", told):
        people = re.findall(r"(?<![\d.,])(\d{2,6})(?![\d.,]*\d)(?! ?(?:%|por ciento|anos|euros|horas|minutos|dias))(?= [a-zñ])", sentence)
        marks = list(re.finditer(rf"(?P<v>{_N}) ?(?:%|por ciento)|(?<![\d.,])(?P<k>\d+)(?= (?:de ellos|de ellas|dicen|afirman|declaran|prefieren|respond\w+|contest\w+|han|estan|son|tienen|usan|utilizan))", sentence))
        for i, m in enumerate(marks):
            piece = sentence[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(sentence)]
            found.append((len(marks), m, [q for q in people if q != m["k"]], {w for w in re.findall(r"[a-zñ]{5,}", piece)}))
    every = [f for f in found if f[2]]
    shared = {w for i, f in enumerate(every) for w in f[3] if any(w in h[3] for j, h in enumerate(every) if j != i)}       # «problemas» sale en dos: no distingue
    near = every if len(every) == 1 else [f for f in every if asked & (f[3] - shared)]
    if len(near) != 1 or len(set(near[0][2])) != 1:
        return []
    _k, m, people, _w = near[0]
    n = int(people[0])
    p = f"{float(m['v'].replace(',', '.')) / 100:.10g}" if m["v"] else f"{int(m['k'])}/{n}"
    if m["k"] and int(m["k"]) > n:
        return []
    said = "" if "nivel" in d else "; al 95 %, porque no se dice otra confianza"
    return [Guess("intervalo_confianza", {"parametro": "proporcion", "n": str(n), "p": p, "nivel": d.get("nivel", "0.95")}, "El intervalo de confianza de una proporción, por la aproximación normal" + said)]


RULES = (
    (r"(?P<all>(?=.*\berror\b)(?=.*(?:\btamano\b|\bcuant[oa]s\b|\bnumero (?:minimo )?de\b)).*)", _size),
    (r"(?P<all>(?=.*\bintervalo\b.*\bconfianza\b).*\d.*)", _interval),
    (r"(?P<all>.*\d.*\bintervalo de confianza\b.*)", _survey),
)

__all__ = ["RULES"]
