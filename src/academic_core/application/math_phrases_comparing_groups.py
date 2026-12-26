# SPDX-License-Identifier: MIT
"""Comparar grupos: «¿hay diferencia entre [5,1; 4,9; 5,6] y [6,0; 5,8; 6,3]?», «anova de […], […] y […]», «antes […], después […]», «n1=10, media1=5, s1=1…», «45 de 100 y 60 de 120».

Lo que se puede leer se va quitando del texto. Si queda algún número, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess

_N = r"-?\d+(?:[.,]\d+)?"
_ASKS = re.compile(r"\bcontrast|\bcompar|\bhay (?:alguna |una )?diferencias?\b|\bdiferencias? (?:significativ|de (?:las )?(?:medias|proporciones)|entre (?:las )?(?:medias|proporciones|varianzas))|\banova\b|analisis de (?:la )?varianza|\bt de student\b|\bt[- ]?test\b|\bwelch\b|\bemparejad|\bparead|\bmisma(?:s)? (?:media|varianza|proporcion)|\biguales\b|\bmedia\w* .*\b(?:mayor|menor)\b|\bantes\b.*\bdespues\b|\btest\b")
_RUN = rf"{_N}(?:(?:\s*;\s*|,\s+|\s+y\s+|\s+|,){_N}){{1,}}"


def _numbers(t: str) -> list[str]:
    """Con «;» o con «, », la coma pegada es la de los decimales: «5,1; 4,9», «5,1, 4,9», «5,1 4,9»."""
    t = re.sub(r"\s+y\s+", "; " if ";" in t else ", " if ", " in t else " ", t.strip(" .:,;"))
    parts = t.split(";") if ";" in t else re.split(r",\s+", t) if ", " in t else t.split() if " " in t else t.split(",")
    out = [p.strip().replace(",", ".") for p in parts if p.strip()]
    return out if len(out) > 1 and all(re.fullmatch(r"-?\d+(?:\.\d+)?", p) for p in out) else []


def _level(t: str) -> tuple[str | None, str]:
    for pattern, trust in ((r"(?:al |con (?:un )?|a un )?(?:nivel de )?(?:confianza del?\s*(\d+(?:[.,]\d+)?)\s*%|(\d+(?:[.,]\d+)?)\s*% de confianza)", True),
                           (r"(?:con (?:un )?|al |a un )?(?:nivel (?:de significacion )?(?:del? )?|alfa\s*=?\s*|α\s*=\s*|significacion del?\s*)(\d+(?:[.,]\d+)?)\s*(%?)", False), (r"\bal (\d+(?:[.,]\d+)?)\s*(%)", False)):
        if m := re.search(pattern, t):
            v = float((m[1] or m[2]).replace(",", "."))
            v = v / 100 if trust or m[2] or v >= 1 else v
            v = 1 - v if v > 0.5 else v
            return (f"{v:.10g}" if 0 < v < 0.5 else None), t[:m.start()] + " " + t[m.end():]
    return None, t


def _side(t: str, paired: bool) -> str | None:
    """Hacia dónde se pregunta. None si se dice un lado pero no se sabe de quién."""
    if paired:
        up, down = re.search(r"\baument|\bsub(?:e|en|ido)\b|\bcrec|\bmayor(?:es)? despues", t), re.search(r"\bbaj(?:a|an|ado)\b|\bdisminu|\breduc|\bmenor(?:es)? despues", t)
        return None if up and down else "mayor" if up else "menor" if down else "distinta"
    if not (m := re.search(r"\b(mayor|menor|superior|inferior|mas alt[oa]|mas baj[oa])\w*\b", t)):
        return "distinta"
    up = m[1] in ("mayor", "superior") or "alt" in m[1]
    who = re.search(r"(?:primer[oa]?|grupo (?:1|a)|segund[oa]|grupo (?:2|b))\b", t[:m.start()][::1])
    if who is None:
        return None
    first = who[0].startswith("primer") or who[0].endswith((" 1", " a"))
    return "mayor" if up == first else "menor"


def comparing_groups(text: str) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    t = " ".join(plain(text).replace("−", "-").split())
    if not _ASKS.search(t) or len(t) > 900 or re.search(r"\bconjunto|\bvector|\bmatri|\bsimetrica\b|\bpunto|\bintervalo", t):
        return []
    alfa, t = _level(t)
    paired = bool(re.search(r"\bemparejad|\bparead|\bantes\b.*\bdespues\b|\bmism[oa]s (?:personas|pacientes|alumnos|individuos|sujetos)", t))
    side = _side(t, paired)
    extra: dict = {"alfa": alfa} if alfa else {}
    lists = [_numbers(m) for m in re.findall(r"[\[({]\s*([^\[\](){}]*)[\])}]", t) if re.search(r"\d", m)]
    if lists:
        rest = re.sub(r"[\[({][^\[\](){}]*[\])}]", " ", t)
    else:
        runs = [m for m in re.finditer(rf"(?:grupo|muestra|tratamiento|metodo|antes|despues|clase|marca|maquina)\s*(?:\d|[a-z])?\s*[:=]\s*({_RUN})", t)]
        lists, rest = [_numbers(m[1]) for m in runs], t
        for m in reversed(runs):
            rest = rest[:m.start()] + " " + rest[m.end():]
    if lists:
        rest = re.sub(r"\b(?:grupo|muestra|tratamiento|metodo|clase|marca|maquina)s?\s*\d\b", " ", rest)
        if len(lists) < 2 or not all(lists) or re.search(r"\d", rest):
            return []
        if len(lists) > 2 or re.search(r"\banova\b|analisis de (?:la )?varianza", t):
            return [] if paired else [Guess("contraste", {"tipo": "anova", "grupos": lists, **extra}, "Si varias medias son iguales: ANOVA de un factor")]
        if side is None:
            return []
        extra["alternativa"] = side
        if paired:
            return [Guess("contraste", {"tipo": "pareadas", "antes": lists[0], "despues": lists[1], **extra}, "Los mismos medidos dos veces: un contraste sobre las diferencias")] if len(lists[0]) == len(lists[1]) else []
        g = {"grupo1": {"datos": lists[0]}, "grupo2": {"datos": lists[1]}}
        if re.search(r"varianzas?\b(?! (?:iguales|distintas|diferentes))", t) and not re.search(r"\bmedias?\b", t):
            return [Guess("contraste", {"tipo": "dos_varianzas", **g, **extra}, "Si dos varianzas son iguales: una F")]
        return [_means(g, t, extra)]
    if side is None:
        return []
    extra["alternativa"] = side
    if re.search(r"\bproporci|\bporcentaj", t) and len(pairs := re.findall(r"(\d+) (?:de|sobre|de cada) (\d+)", t)) == 2:
        if re.search(r"\d", re.sub(r"\d+ (?:de|sobre|de cada) \d+|grupo [12]", " ", t)):
            return []
        return [Guess("contraste", {"tipo": "dif_proporciones", "grupo1": {"exitos": int(pairs[0][0]), "n": int(pairs[0][1])}, "grupo2": {"exitos": int(pairs[1][0]), "n": int(pairs[1][1])}, **extra}, "Si dos proporciones son iguales")]
    given: dict = {"1": {}, "2": {}}
    pattern = rf"\b(n|medias?|x̄|x|s|sigma|σ|desviacion(?: tipica)?)\s*_?\s*([12₁₂])\s*(?:=|:|de)?\s*({_N})(?![\d])"
    for name, which, value in re.findall(pattern, t):
        key = "media" if name.startswith("media") or name[0] == "x" else "s" if name[0] in "sd" and name != "sigma" else "sigma" if name in ("sigma", "σ") else "n"
        given["12"["₁₂".find(which)] if which in "₁₂" else which][key] = value.replace(",", ".")
    if re.search(r"\d", re.sub(pattern, " ", t)) or set(given["1"]) != set(given["2"]):
        return []
    have = set(given["1"])
    g = {f"grupo{k}": {**v, "n": int(float(v["n"]))} for k, v in given.items()} if "n" in have else {}
    if have in ({"n", "media", "s"}, {"n", "media", "sigma"}):
        return [_means(g, t, extra)]
    return [Guess("contraste", {"tipo": "dos_varianzas", **g, **extra}, "Si dos varianzas son iguales: una F")] if have == {"n", "s"} and "varianza" in t else []


def _means(g: dict, t: str, extra: dict) -> Guess:
    if "sigma" in g["grupo1"]:
        return Guess("contraste", {"tipo": "dif_medias", **g, **extra}, "Si dos medias son iguales, con las desviaciones de las poblaciones: usa la normal")
    welch = bool(re.search(r"\bwelch\b|varianzas (?:distintas|diferentes|no iguales)|sin suponer", t))
    return Guess("contraste", {"tipo": "dif_medias", **g, **({"varianzas_iguales": False} if welch else {}), **extra}, "Si dos medias son iguales" + (", sin suponer que las varianzas lo sean (Welch)" if welch else ". Se supone que las varianzas son iguales; si no, di «con varianzas distintas»"))


__all__ = ["comparing_groups"]
