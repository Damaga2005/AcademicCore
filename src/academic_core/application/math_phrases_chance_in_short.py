# SPDX-License-Identifier: MIT
"""Probabilidad contada en corto: piezas defectuosas en una caja, llegadas por minuto, una prueba médica con sus tres porcentajes en cualquier orden, Bayes con símbolos, cumpleaños que coinciden y comités."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_chance import _K, _V, _event, _int, _law_guess, _question
from academic_core.application.math_phrases_simple_chance import READERS
from academic_core.application.math_phrases_teams_and_tables import READERS as MORE
from academic_core.application.math_phrases_teams_and_tables import lettered_triangle, turned
from academic_core.application.math_phrases_words import num


def _share(text: str) -> Fraction:
    return Fraction(num(text)) / 100


def _written(p: Fraction) -> str:
    short = f"{float(p):.10g}"
    return short if Fraction(short) == p else str(p)


_FILL = frozenset("de del la el los las un una en a al que se y haya hayan hay sea sean salga salgan salir tenga tengan tener encontrar encontremos contenga contengan obtener obtenga exactamente justo solo solamente mas menos caja lote paquete muestra bolsa grupo partida total mismo misma elegidas elegidos tomadas tomados".split())


def _nothing_new(asked: str, data: str) -> bool:
    """¿Lo que se pregunta habla solo de lo que ya se ha dicho? «alguna azul» entre bombillas defectuosas, no."""
    known = {w[:5] for w in re.findall(r"[a-zñ]+", data)}
    return all(w in _FILL or w[:5] in known or re.fullmatch(_BAD, w) or re.match(r"(?:lleg|entr|recib|llam|pas|acud)", w) for w in re.findall(r"[a-zñ]+", asked))


_BAD = r"(?:defectuos[oa]s?|defecto|fallos?|estropead[oa]s?|rot[oa]s?)"


def _defective(t: str) -> list[Guess]:
    """Un tanto por ciento de defectuosas (o su probabilidad) y cuántas se miran."""
    asked = re.search(r"\bprobabilidad (?:de |que |hay )*(?:que )?(?P<q>(?:(?!probabilidad).)*)$", t)
    if not asked or not re.search(rf"\b{_BAD}\b", t) or re.search(r"\b(?:sabiendo|sin (?:reemplaz|devol)\w*|maquinas|fabricas|respectivamente|urna|baraja|normal|poisson)\b", t):
        return []
    rate = re.search(rf"({_V}) ?(?:%|por ciento)", t) or re.search(rf"\bprobabilidad (?:de |que )+[^.,;]*?\b{_BAD}[^.,;\d]*? (?:es|=|sea) (?:de |del )?({_V})", t)
    if not rate or rate.end() > asked.start():
        return []
    p = _share(rate[1]) if "%" in rate[0] or "ciento" in rate[0] else Fraction(num(rate[1]))
    said = t[: asked.start()][: rate.start()] + " # " + t[rate.end(): asked.start()]
    if re.search(rf"\b(?:no|sin)\b[^.;,]*\b{_BAD}\b", t) or not 0 < p < 1:
        return []
    size = r"\b(?:en|de)\s+(?:una? )?(?:(?:caja|lote|paquete|muestra|bolsa|grupo|partida|total) (?:de |con ))?(?P<n>\d+)\b"
    q, n = asked["q"], None
    for where in ("q", "said"):
        if m := re.search(size, q if where == "q" else said):
            if where == "q" and re.search(r"(?:mas|menos)\s*$", q[: m.start()]):
                continue
            n = int(m["n"])
            if where == "q":
                q = q[: m.start()] + " " + q[m.end():]
            else:
                said = said[: m.start()] + " " + said[m.end():]
            break
    if not n or re.search(r"\d", said):
        return []
    e = _event(q, True, n)
    if e is None or re.search(r"\d", e[1]) or re.search(r"\b(?:no|primer[oa]?|ultim[oa]|consecutiv\w*|segund[oa])\b", e[1]) or not _nothing_new(e[1], t[: asked.start()]):
        return []
    return _law_guess("binomial", {"n": n, "p": _written(p)}, e[0], f"{n} piezas, cada una defectuosa con probabilidad {_written(p).replace('.', ',')}: una binomial")


_SECONDS = {"segundo": 1, "minuto": 60, "hora": 3600, "dia": 86400, "semana": 604800}
_UNIT = r"(segundo|minuto|hora|dia|semana)s?"


def _arrivals(t: str) -> list[Guess]:
    split = _question(t)
    if split is None or not re.search(r"\b(?:recibe|reciben|llegan?|entran?|pasan?|llaman?|atiende|se reciben|hay|acuden)\b", split[0]) or re.search(r"\b(?:sabiendo|exponencial|normal|entre llegadas|cada llegada)\b", t):
        return []
    data, asked = split
    rate = re.fullmatch(rf"[^\d]*?(?P<m>{_V}) (?P<what>[a-zñ]+) (?:por|cada|al|a la) {_UNIT}\b[^\d]*", data)
    if not rate:
        return []
    span = re.search(rf"\b(?:en|durante|por|al|a la)\s+(?:(?P<k>{_K}|media) )?(?:mism[oa] )?{_UNIT}\b", asked)
    if not span:
        return []
    k = Fraction(1, 2) if span["k"] == "media" else Fraction(_int(span["k"]) if span["k"] else 1)
    mean = Fraction(num(rate["m"])) * k * _SECONDS[span[2]] / _SECONDS[rate[3]]
    rest = asked[: span.start()] + " " + asked[span.end():]
    e = _event(rest, True)
    if e is None or re.search(r"\d", e[1]) or re.search(r"\bno\b", re.sub(r"\bno\b(?=.*\b(?:ningun[oa]?|nadie)\b)", "", rest)) or not _nothing_new(e[1], data):
        return []
    return _law_guess("poisson", {"lambda": _written(mean)}, e[0], f"Suponiendo que llegan sin depender unas de otras, con media {_written(mean).replace('.', ',')} en ese tiempo: una Poisson")


_ROLES = ((r"falsos? positivos?", "fp"), (r"falsos? negativos?", "fn"), (r"especificidad", "spec"), (r"sensibilidad|detecta|acierta con l[oa]s enferm\w+", "sens"), (r"prevalencia|padecen?|afecta|sufren?|tienen? la enfermedad|estan? enferm\w+|enferm\w+", "prior"))


def _medical_short(t: str) -> list[Guess]:
    """Cada porcentaje, con la palabra que dice qué es; se piden tres distintos que basten."""
    split = re.split(r"\b(?:si (?:la prueba |el test |una persona |alguien |un paciente )?(?:da|sale|resulta)|ha dado|sabiendo que)\b", t, maxsplit=1)
    if len(split) != 2 or not re.search(r"\b(?:test|prueba|analisis)\b", t) or not re.search(r"probabilidad", split[1]) or re.search(r"\d", split[1]):
        return []
    found: dict[str, Fraction] = {}
    pieces = [p for p in re.split(r"[;.](?!\d)|,(?!\d)|\s(?:y|e)\s", split[0]) if re.search(r"\d", p)]
    for piece in pieces:
        shares = re.findall(rf"({_V}) ?(?:%|por ciento)", piece)
        role = next((r for w, r in _ROLES if re.search(rf"\b(?:{w})\b", piece)), None)
        if len(shares) != 1 or role is None or role in found or len(re.findall(r"\d+(?:[.,]\d+)?", piece)) != 1 or re.search(r"\bno\b|san[oa]s", piece):
            return []
        found[role] = _share(shares[0])
    sens = found.get("sens", 1 - found["fn"] if "fn" in found else None)
    wrong = found.get("fp", 1 - found["spec"] if "spec" in found else None)
    if len(found) != 3 or sens is None or wrong is None or "prior" not in found or not all(0 <= v <= 1 for v in found.values()):
        return []
    if re.search(r"\bno\b|\bsan[oa]\b", split[1]):
        return []
    positive = bool(re.match(r"[^.,;]*positiv", split[1]))
    if not positive and not re.match(r"[^.,;]*negativ", split[1]):
        return []
    result = "da positivo" if positive else "da negativo"
    like = {"enfermo": _written(sens if positive else 1 - sens), "sano": _written(wrong if positive else 1 - wrong)}
    return [Guess("probabilidad", {"calculo": "bayes", "previas": {"enfermo": _written(found["prior"]), "sano": _written(1 - found["prior"])}, "verosimilitudes": like, "evidencia": result, "pide": f"P(enfermo | {result})"}, "Probabilidad total y Bayes: por qué grupo ha podido venir")]


def bayes_symbols(raw: str) -> list[Guess]:
    """P(E)=0.01, P(+|E)=0.99, P(+|no E)=0.05: lo que se sabe de un suceso y de su contrario."""
    given = {re.sub(r"\s+", "", k): v for k, v in re.findall(r"[pP]\(([^()=]+)\)\s*=\s*(\d+(?:[.,]\d+)?(?:/\d+)?)", re.sub(r"\b[nN][oO]\s+|¬\s*", "¬", raw))}
    left = re.sub(r"[pP]\([^()=]+\)\s*=\s*\d+(?:[.,]\d+)?(?:/\d+)?", " ", raw)
    single = [k for k in given if "|" not in k]
    if len(given) != 3 or len(single) != 1 or single[0].startswith("¬") or not re.fullmatch(r"(?:\s|[,;.:¿?]|\by\b|\bbayes\b|\bteorema de\b|\bcalcula\b|\bhalla\b|[pP]\([^()]*\))*", left, re.IGNORECASE):
        return []
    a = single[0]
    seen = {k.split("|")[0] for k in given if "|" in k}
    if len(seen) != 1 or a in ("A", "B") and seen <= {"A", "B"}:                # con A y B ya hay otra lectura
        return []
    b = seen.pop()
    if b.startswith("¬") or f"{b}|{a}" not in given or f"{b}|¬{a}" not in given:
        return []
    asked = re.findall(r"[pP]\(([^()]*)\)", left)
    if asked and [re.sub(r"\s", "", x) for x in asked] != [f"{a}|{b}"]:
        return []
    prior = Fraction(num(given[a]))
    if not 0 < prior < 1:
        return []
    return [Guess("probabilidad", {"calculo": "bayes", "previas": {a: _written(prior), f"no {a}": _written(1 - prior)}, "verosimilitudes": {a: num(given[f"{b}|{a}"]), f"no {a}": num(given[f"{b}|¬{a}"])}, "evidencia": b, "pide": f"P({a} | {b})"}, "Probabilidad total y Bayes")]


def _birthdays(t: str) -> list[Guess]:
    m = re.search(r"(?:de|entre|en un grupo de|en una clase de|hay|con) (\d+) (?:personas|alumnos|amigos|estudiantes)?", t)
    if not m or "cumpl" not in t or not re.search(r"mismo dia|coincid|compart", t) or len(re.findall(r"\d+", t)) != 1 or re.search(r"\b(?:tres|cuatro|que yo|que tu|no|ningun\w*)\b", t) or not re.search("probabilidad", t):
        return []
    n = int(m[1])
    if not 2 <= n <= 100:
        return []
    return [Guess("probabilidad", {"calculo": "coincidencias", "n": n, "dias": 365}, "Uno menos la probabilidad de que sean todos distintos, con 365 días igual de probables")]


def _birthdays_half(t: str) -> list[Guess]:
    """«¿cuántas personas hacen falta para que coincidan dos cumpleaños con más del 50 %?»: lo dice el mismo cálculo."""
    if not re.search(r"\bcuantas personas\b", t) or "cumpl" not in t or not re.search(r"mismo dia|coincid|compart|repet", t) or not re.search(r"\b50 ?(?:%|por ciento)|\bla mitad\b", t) or len(re.findall(r"\d+", t)) > 1 or re.search(r"\b(?:tres|cuatro|que yo|conmigo|no)\b", t):
        return []
    return [Guess("probabilidad", {"calculo": "coincidencias", "n": 23, "dias": 365}, "Con 23 personas ya se pasa de la mitad; se ve en la última línea, con 365 días igual de probables")]


def _committees(t: str) -> list[Guess]:
    if not re.search(r"\bcuant[oa]s? (?:comites?|comisiones|grupos|equipos|parejas|trios)\b", t) or re.search(r"cargo|president|orden|hombre|mujer|chic[oa]s|distint[oa]s? (?:de|funcion)|al menos|como mucho|partid", t):
        return []
    n = re.search(r"(?:de|con|entre|a partir de|hay|tenemos) (\d+) (?:personas|alumnos|estudiantes|jugadores|amigos|candidatos|socios)", t.replace("# ", ""))
    k = re.search(rf"\b(?:comites?|comisiones|grupos|equipos) (?:distintos |diferentes )?de ({_K})\b|\b(parejas|trios)\b", t)
    if not k:
        return []
    size = _int(k[1]) if k[1] else {"parejas": 2, "trios": 3}[k[2]]
    others = [int(v) for v in re.findall(r"\d+", t[: k.start()] + " " + t[k.end():])]
    if not n or len(others) != 1 or not 0 < size <= others[0]:
        return []
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "combinaciones", "n": others[0], "k": size}, "Un recuento: importa quiénes son, no en qué orden")]


def chance_in_short(raw: str, clean) -> list[Guess]:  # noqa: ARG001 - la misma forma que las otras lecturas del texto original
    t = re.sub(r"\s+", " ", plain(raw).replace("¿", " ")).strip(" ?.!")
    if len(t) > 500:
        return []
    for read in (_defective, _arrivals, _medical_short, _birthdays, _birthdays_half, _committees, *READERS, *MORE):
        if found := read(t):
            return found
    return lettered_triangle(raw) or turned(raw)


__all__ = ["bayes_symbols", "chance_in_short"]
