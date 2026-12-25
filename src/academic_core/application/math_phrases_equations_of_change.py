# SPDX-License-Identifier: MIT
"""Problemas contados que salen de una ecuación diferencial o de un teorema de cálculo vectorial: «una taza a 90 grados en una sala a 20…», «una población crece un 3 % anual…», «teorema de Green con P = −y, Q = x en el círculo unidad»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, body
from academic_core.application.math_phrases_words import num

_N = r"-?\d+(?:[.,]\d+)?"
_DEG = r"\s*(?:º ?c|° ?c|ºc|°|º|grados(?: centigrados| celsius)?|c\b)"
_T = r"(?:segundos?|s|minutos?|min|horas?|h|dias?)"
_UNITS = {"s": "s", "segundo": "s", "min": "min", "minuto": "min", "h": "h", "hora": "h", "dia": "d"}


# -- enfriamiento
def _cooling(t: str) -> list[Guess]:
    """Cuatro números con grados y tiempos: el del ambiente lleva su palabra; el primero es el de partida; los otros, según vayan con un tiempo o con «¿cuánto tarda en…?»."""
    if not re.search(r"enfri|calient|ambiente", t):
        return []
    around = re.search(rf"(?:ambiente|habitacion|sala|cocina|exterior|aire|nevera|horno|agua)[^\d¿?.;,]*?(?:de |a |esta a |es |es de |: ?)?({_N})(?:{_DEG})?", t)
    if not around:
        return []
    rest = t[: around.start()] + " # " + t[around.end():]
    # si la frase del ambiente se ha comido la primera temperatura («una taza de agua a 90 grados en una sala a 20»), se busca otra vez más adelante
    ask = re.search(rf"(?:que temperatura|temperatura|a cuanto esta(?:ra)?|cuanto marca(?:ra)?)[^\d]*?(?:a los |al cabo de |tras |despues de |dentro de |pasad[oa]s |en )({_N}) ?({_T})\b[^\d]*$", rest)
    reach = re.search(rf"(?:cuanto (?:tiempo )?(?:tarda(?:ra)?|falta|ha de pasar|tiene que pasar)|cuando)[^\d]*?({_N})(?:{_DEG})?[^\d]*$", rest)
    last = ask or reach
    if not last:
        return []
    head = rest[: last.start()]
    k = re.search(r"\bk ?= ?(\d+(?:[.,]\d+)?)", head)
    if k:
        head = head[: k.start()] + head[k.end():]
    when = re.search(rf"({_N}) ?({_T})\b", head)
    unit = None
    if when:
        unit = _UNITS.get(when[2].rstrip("s") if when[2] != "s" else "s")
        head = head[: when.start()] + " " + head[when.end():]
    degrees = [num(v) for v in re.findall(_N, head)]
    if len(degrees) != (1 if k else 2) or bool(k) == bool(when):
        return []
    if ask:
        asked = _UNITS.get(ask[2].rstrip("s") if ask[2] != "s" else "s")
        if unit and asked != unit:
            return []
    entry = {"calculo": "enfriamiento", "inicial": str(degrees[0]), "ambiente": str(num(around[1]))}
    entry |= {"k": str(num(k[1]))} if k else {"momento": str(num(when[1])), "temperatura": str(degrees[1])}
    entry |= {"tiempo": str(num(ask[1]))} if ask else {"final": str(num(reach[1]))}
    return [Guess("porcentajes", entry, "La ley de enfriamiento de Newton" + (f"; el tiempo, en {when[2]}" if when else ""))]


# -- crece un tanto por ciento
_TIMES = {"duplica": "2", "dobla": "2", "triplica": "3", "cuadruplica": "4"}


def _percent_growth(t: str) -> list[Guess]:
    m = re.search(r"(?P<how>crece|aumenta|sube|disminuye|decrece|baja|se reduce|cae|pierde)[a-z]* (?:a (?:un|una) (?:ritmo|tasa) del? |en |un |el |al |a razon de(?:l)? (?:un )?)*(?P<r>\d+(?:[.,]\d+)?) ?%(?: de su valor)?(?: (?:anual(?:mente)?|cada ano|al ano|por ano|mensual(?:mente)?|cada mes|al mes|diari[oa]|cada dia|al dia|cada hora|por hora))", t)
    if not m or "interes" in t:
        return []
    from fractions import Fraction

    down = m["how"] in ("disminuye", "decrece", "baja", "se reduce", "cae", "pierde")
    rate = Fraction(m["r"].replace(",", ".")) / 100
    factor = 1 - rate if down else 1 + rate
    if factor <= 0:
        return []
    rest = t[: m.start()] + " # " + t[m.end():]
    period = "mes" if re.search(r"mes|mensual", m[0]) else "dia" if "di" in m[0].split("%")[1] else "hora" if "hora" in m[0] else "ano"
    entry = {"calculo": "crecimiento", "factor": f"{float(factor):.12g}", "cada": "1"}
    numbers = re.findall(rf"(?<![\w.,]){_N}(?![\w])", rest)
    if q := re.search(r"cuant[oa]s? (?:tiempo |anos |meses |dias |horas )?(?:tarda(?:ra)?|tardan|necesita|pasan?|pasaran)[^\d]*?en (duplica|dobla|triplica|cuadruplica|reduc\w* a la mitad|ser la mitad)", rest):
        what = _TIMES.get(q[1], "1/2")
        if len(numbers) > 1 or (what == "1/2") != down:
            return []
        return [Guess("porcentajes", entry | {"inicial": "1", "final": what.replace("1/2", "0.5")}, f"El tiempo, en {({'ano': 'años', 'mes': 'meses', 'dia': 'días', 'hora': 'horas'})[period]}, que tarda en llegar ahí")]
    plural = {"ano": "anos?", "mes": "mes(?:es)?", "dia": "dias?", "hora": "horas?"}[period]
    if q := re.search(rf"(?:dentro de|al cabo de|en|tras|despues de|a los|pasad[oa]s) ({_N}) {plural}\b", rest):
        if len(numbers) != 2 or not re.search(r"cuant|que (?:poblacion|valor|cantidad|precio)|halla|calcula", rest):
            return []
        first = next(v for v in numbers if v != q[1]) if numbers[0] != numbers[1] else numbers[0]
        return [Guess("porcentajes", entry | {"inicial": first.replace(",", "."), "tiempo": q[1].replace(",", ".")}, "Una cantidad que cambia siempre en la misma proporción")]
    return []


# -- Green en un disco o un rectángulo
def _green(raw: str) -> list[Guess]:
    low = plain(raw)
    if "green" not in low:
        return []
    m = re.search(r"\bp\s*=\s*(?P<p>[^=,;]+?)\s*(?:,|;|\sy\s)\s*q\s*=\s*(?P<q>[^=,;]+?)\s+(?:en|sobre|para|a lo largo de|alrededor de)\s+(?P<w>.+)$", low) or re.search(r"(?:campo|f\s*=|de|a|para|con)\s*\(\s*(?P<p>[^,()]*(?:\([^()]*\)[^,()]*)*),\s*(?P<q>[^,()]*(?:\([^()]*\)[^,()]*)*)\)\s+(?:en|sobre|para|a lo largo de|alrededor de)\s+(?P<w>.+)$", low)
    if not m:
        return []
    field, where = [body(m["p"]), body(m["q"])], m["w"].strip(" .?")
    disc = re.fullmatch(r"(?:el |la )?(?:circulo|circunferencia|disco)\s+(?:unidad|(?:de )?(?:centro (?:el origen|\(0, ?0\)) y )?radio (?P<r>\d+))|x\^?2 ?\+ ?y\^?2 ?(?:<=|≤|=) ?(?P<r2>\d+)", where)
    if disc:
        r = disc["r"] or (str(int(int(disc["r2"]) ** 0.5)) if disc["r2"] and int(int(disc["r2"]) ** 0.5) ** 2 == int(disc["r2"]) else f"sqrt({disc['r2']})" if disc["r2"] else "1")
        times = "" if r == "1" else f"{r}*"
        return [Guess("vectorial", {"calculo": "green", "campo": field, "region": [["r", 0, r], ["t", 0, "2*pi"]], "sistema": "polares", "borde": {"r": [f"{times}cos(t)", f"{times}sin(t)"], "t": "t", "a": 0, "b": "2*pi"}}, "El teorema de Green, por los dos lados, con el borde recorrido en sentido antihorario")]
    return []


def _orthogonal(raw: str, clean) -> list[Guess]:
    m = re.match(r"^\s*¿?\s*(?:(?:halla|calcula|determina|encuentra|obt[eé]n|cu[aá]les son)\s+)?(?:las? )?(?:trayectorias?|curvas?|familia) ortogonal(?:es)?\s+(?:de|del|a|al|para)\s+(?:(?:la|las|los|el)\s+)?(?:familia\s+(?:de\s+)?)?(?:(?:curvas|par[aá]bolas|circunferencias|hip[eé]rbolas|elipses|rectas)\s+)?([^=]+=[^=]+?)\s*[?.]*\s*$", raw, re.IGNORECASE)
    return [Guess("trayectorias", {"ecuacion": re.sub(r"\b([ck])\s*\(", r"\1*(", clean(m[1]))}, "Las curvas que cortan a todas en ángulo recto; la letra que sobra es la constante de la familia")] if m else []


def equations_of_change(raw: str, clean) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(raw)).strip()
    if len(t) > 500:
        return []
    return _cooling(t) or _percent_growth(t) or _green(raw) or _orthogonal(raw, clean)


__all__ = ["equations_of_change"]
