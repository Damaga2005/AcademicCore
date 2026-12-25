# SPDX-License-Identifier: MIT
"""«En una clase de 30, 18 estudian inglés, 15 francés y 8 los dos. ¿Cuántos no estudian ninguno?»: dos o tres grupos que se pisan, contados.

Cada número tiene que quedar con un nombre: el total, un grupo, los dos (o los tres) o ninguno. Si alguno no lo tiene, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_WHO = r"(?:alumn[oa]s|estudiantes|personas|soci[oa]s|niñ[oa]s|chic[oa]s|trabajador(?:es|as)|empleados|clientes|encuestad[oa]s|vecinos|turistas|deportistas|jovenes|familias|amig[oa]s|jugador(?:es|as)|viajeros|pacientes|espectadores)"
_ALL = r"(?:l[oa]s dos(?: cosas| idiomas| deportes| asignaturas)?|amb[oa]s(?: cosas| idiomas| deportes| asignaturas)?|l[oa]s tres(?: cosas| idiomas| deportes| asignaturas)?)"
_NONE = r"(?:ningun[oa]?(?: de (?:los|las|ell[oa]s)(?: dos| tres)?)?(?: idioma| deporte| asignatura| cosa)?|nada|ni un[oa] ni otr[oa])"
_VERB = r"(?:estudian?|juegan?|practican?|hablan?|leen?|tienen?|toman?|beben?|prefieren?|compran?|usan?|ven|hacen?|cursan?|eligen?|van|aprueban?|aprobaron|han aprobado|comen?|tocan?|(?:les )?gustan?)"
_GLUE = r"(?:(?:al?|en|de|el|la|los|las|tambien|se|que|les|le|solo) )*"


def _name(text: str) -> str | None:
    """El grupo en una o dos palabras: «juegan al fútbol» → «fútbol»."""
    low = plain(text)
    m = re.fullmatch(rf"(?:de ell[oa]s |{_WHO} )?(?:{_VERB} )?{_GLUE}(?P<n>[a-zñ]+(?: [a-zñ]+)?)", low.strip())
    if not m or re.search(rf"\b(?:no|solo|y|o|ni|mas|menos|{_ALL}|{_VERB})\b", m["n"]) or len(m["n"]) < 2:
        return None
    return text.strip()[-len(m["n"]):]


def _which(text: str, names: list[str]) -> str | None:
    """Qué trozo dice un pedazo de frase: «solo inglés», «inglés pero no francés», «los dos», «ninguno», «al menos uno»."""
    low = plain(text)
    said = [n for n in sorted(names, key=lambda n: low.find(plain(n))) if re.search(rf"\b{re.escape(plain(n))}\b", low)]
    left = re.sub("|".join([*(rf"\b{re.escape(plain(n))}\b" for n in names), rf"\b{_WHO}\b", rf"\b{_VERB}\b"]), " ", low)
    if re.search(rf"\b{_NONE}\b", left):
        return "ninguno" if not said else None
    if len(said) == 2 and re.search(r"\bni\b", left):
        return "ninguno" if len(names) == 2 else None
    if re.search(rf"\b{_ALL}\b", left):
        three = "tres" in left
        return ("todos" if three == (len(names) == 3) and not re.search(r"\b(?:solo|no)\b", left) else None) if not said else None
    if re.search(r"\b(?:al menos|como minimo|por lo menos) un[oa]?\b|\balgun[oa]?\b", left):
        return "alguno" if not said else None
    if re.search(r"\b(?:solo|solamente|unicamente|exactamente) un[oa]?\b", left):
        return "solo uno" if not said else None
    if re.search(r"\b(?:solo|solamente|unicamente|exactamente) dos\b", left):
        return "solo dos" if not said else None
    only, no, either = (len(re.findall(p, left)) for p in (r"\b(?:solo|solamente|unicamente)\b", r"\bno\b", r"\bo\b"))
    if not said or only > 1 or no > 1 or only and (no or either) or either and (no or len(said) != 2):
        return None
    if re.search(r"[a-zñ]{4,}", re.sub(r"\b(?:solo|solamente|unicamente|tambien|cuant[oa]s|pero|hay|que|estan|matriculad[oa]s)\b", " ", left)):
        return None
    if no:
        return f"{said[0]} y no {said[1]}" if len(said) == 2 and re.search(rf"{re.escape(plain(said[0]))}.*\bno\b.*{re.escape(plain(said[1]))}", low) else f"no {said[0]}" if len(said) == 1 else None
    return ("solo " if only else "") + (" o " if either else " y ").join(said)


def overlapping_groups(g: dict) -> list[Guess]:
    t = re.sub(r"\s+", " ", g["all"]).strip()
    low = plain(t)
    if len(low) != len(t) or re.search(r"\d\s*%|por ciento|probabilidad|\d[.,]\d", low):
        return []
    q = re.search(r"[.;,]?\s*¿?\s*cuant[oa]s\b", low)
    if not q:
        return []
    data, ask = t[:q.start()], t[q.end():].strip(" ?¿.")
    low = plain(data)
    total = re.match(rf"(?:en|de|entre|se (?:pregunta|encuesta|entrevista)(?: a)?|hay|se ha preguntado a|en una encuesta a)\s+(?:un[oa]? )?(?:(?:clase|grupo|encuesta|club|curso|empresa|total|instituto|gimnasio|academia)\s+)?(?:de |con |a |hay )*(?P<n>\d+)(?:\s+{_WHO})?\s*(?:,|:|\.|y se sabe que|se sabe que)?\s+", low)
    if not total:
        return []
    pieces = [(m[1], m[2].strip(" ,.;")) for m in re.finditer(r"(\d+)\s+([^\d]+)", data[total.end():])]
    if len(re.findall(r"\d+", low)) != len(pieces) + 1 or re.search(r"[a-zñ]{4,}", re.split(r"\d", low[total.end():], maxsplit=1)[0]):
        return []
    pieces = [(n, re.sub(r"(?:,?\s+(?:y|e|pero|mientras que|ademas))+$", "", p).strip(" ,.;")) for n, p in pieces]
    names = [name for _n, p in pieces if not re.search(rf"\b(?:{_ALL}|{_NONE}|solo|no)\b", plain(p)) and " y " not in plain(p) and (name := _name(p))]
    if len(names) not in (2, 3) or len({plain(n) for n in names}) != len(names):
        return []
    facts = [f"total = {total['n']}"]
    for n, p in pieces:
        if (what := _which(p, names)) is None:
            return []
        facts.append(f"{what} = {n}")
    wanted = [_which(p, names) for p in re.split(r"\s*(?:,|\?|¿|;)?\s*(?:\by\b\s*)?¿?\bcu[aá]nt[oa]s\b", ask)]
    if None in wanted or len({f.rpartition(" = ")[0] for f in facts}) != len(facts):
        return []
    return [Guess("discreta", {"calculo": "recuento", "grupos": "; ".join(names), "datos": "; ".join(facts), "pide": "; ".join(dict.fromkeys(map(str, wanted)))}, "Grupos que se pisan: se cuenta cada trozo por separado")]


def in_a_hundred(g: dict) -> list[Guess]:
    """Lo mismo dicho en tantos por ciento: se cuentan 100 personas, y lo que sale es el tanto por ciento."""
    t = re.sub(r"\s+", " ", g["all"]).strip()
    parts = r"\d+ ?(?:%|por ciento)"
    if len(re.findall(r"\d+(?:[.,]\d+)?", t)) != len(re.findall(parts, t)) or re.search(r"\d[.,]\d|probabilidad|\bde l[oa]s que\b|\bde es[oa]s\b|\bde ell[oa]s\b", plain(t)):
        return []                                           # «el 20 % de los que…» es otra cuenta
    whom = re.search(rf"\b{_WHO}\b", plain(t))
    said = re.sub(rf"^(?:en|de) (?:un|una|el|la|los|las) [a-zñ]+(?: de [a-zñ]+)?,? (?=el {parts})", "", t, flags=re.IGNORECASE)
    said = re.sub(rf"(?:\bel |\bun )?(\d+) ?(?:%|por ciento)(?: de (?:los|las) (?:{_WHO}|j[oó]venes))?", r"\1", said, flags=re.IGNORECASE)
    said, asked = re.subn(r"qu[eé] (?:porcentaje|tanto por ciento|parte)(?: de (?:los|las) [a-zñ]+)?", "cuántos", said, flags=re.IGNORECASE)
    found = overlapping_groups({"all": f"En un grupo de 100 {whom[0] if whom else 'personas'}, {said}"}) if asked == 1 else []
    return [Guess(x.op, x.entry, "De cada 100: lo que sale son tantos por ciento") for x in found]


RULES = ((r"(?P<all>.*\d.*\bcuant[oa]s\b.*)", overlapping_groups), (r"(?P<all>.*\d ?(?:%|por ciento).*\bque (?:porcentaje|tanto por ciento|parte)\b.*)", in_a_hundred))

__all__ = ["RULES"]
