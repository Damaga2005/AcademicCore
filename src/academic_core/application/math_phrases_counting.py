# SPDX-License-Identifier: MIT
"""«¿De cuántas formas…?» con palabras: mesas redondas, podios, comités, claves y números con unas cifras."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_WORDS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12}
_K = r"(?:\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
_WAYS = r"(?:¿\s*)?(?:calcula |halla |di )?(?:de )?(?:cuant[oa]s (?:formas|maneras|modos)|formas|maneras|modos)(?: distint[oa]s| diferentes| posibles)?(?: hay)?(?: de)?(?: se)?(?: pueden?| podemos| podran?)?"


def _int(text: str) -> int:
    return _WORDS.get(text) or int(text)


def _count(kind: str, why: str, **fixed):
    def build(g: dict) -> list[Guess]:
        n, k = _int(g["n"]), _int(g["k"]) if g.get("k") else None
        if k is not None and k > n:
            return []
        return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": kind, "n": n} | ({} if k is None else {"k": k}) | fixed, why)]
    return build


def _podium(g: dict) -> list[Guess]:
    g = g | {"what": plain(g["what"])}
    prizes = len(re.findall(r"\b(?:oro|plata|bronce|primero|segundo|tercero|primer|tercer|presidente|vicepresidente|secretario|tesorero|vocal)\b", g["what"]))
    left = re.sub(r"\b(?:oro|plata|bronce|primero|segundo|tercero|primer|tercer|presidente|vicepresidente|secretario|tesorero|vocal|medallas?|premios?|puestos?|cargos?|de|el|la|los|las|un|una|y|e)\b|[,:?.]", " ", g["what"]).split()
    n = _int(g["n"])
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "variaciones", "n": n, "k": prizes}, "Repartir puestos distintos: importa el orden y nadie ocupa dos")] if 2 <= prizes <= n and not left else []


def _numbers(g: dict) -> list[Guess]:
    t = plain(g["rest"])
    digits = list(range(10))
    if m := re.search(r"\b(?:con|usando|utilizando)\s+(?:(?:las|los)\s+)?(?:(?:cifras|digitos|numeros)\s*:?\s*)?(?P<list>\d(?:\s*(?:,|y|e)\s*\d)+)", t):
        digits, t = [int(d) for d in re.findall(r"\d", m["list"])], t[:m.start()] + t[m.end():]
    elif m := re.search(r"\b(?:con|usando|utilizando)\s+(?:las\s+)?(?:cifras|digitos|numeros)\s+del\s+(?P<a>\d)\s+al\s+(?P<b>\d)\b", t):
        digits, t = list(range(int(m["a"]), int(m["b"]) + 1)), t[:m.start()] + t[m.end():]
    if len(set(digits)) != len(digits):
        return []
    # ¿se pueden repetir? si no se dice, sí
    once = re.compile(r"\b(?:distint[oa]s|diferentes|sin (?:que se )?repet\w+(?: (?:ninguna |las )?cifras?| ninguna)?|que no se repitan?(?: las cifras| ninguna cifra)?|si no se (?:pueden )?rep\w+(?: las cifras)?|todas distintas)\b")
    many = re.compile(r"\b(?:(?:pudiendo|pudiendose|se pueden|si se pueden|con) repe\w+(?: las)?(?: cifras)?|repitiendo(?: cifras)?|si se (?:pueden|permite) repetir(?: las)?(?: cifras)?)\b")
    apart = bool(once.search(t))
    t = many.sub(" ", once.sub(" ", t))
    end = re.search(r"\b(impares|pares|multiplos de (?:5|cinco))\b", t)
    if end:
        t = t[:end.start()] + " " + t[end.end():]
    left = re.sub(r"\b(?:se|pueden?|podemos|formar|escribir|hacer|obtener|hay|existen|tienen|que|sean|son|con|sus|las|cifras|y|de|numeros|todas)\b|[¿?.,;:]", " ", t).split()
    if left:
        return []
    entry = {"calculo": "numeros", "cifras": digits, "largo": _int(g["k"]), "repite": not apart, "condicion_final": (end[1].replace("cinco", "5") if end else "")}
    return [Guess("probabilidad", entry, "Contar números: cifras distintas" if apart else "Contar números: las cifras se pueden repetir")] if entry["largo"] <= 6 else []


def _codes(g: dict) -> list[Guess]:
    """Claves de cifras y letras: cada sitio se rellena por separado. Cuántas letras hay lo dice el enunciado (¿26?, ¿27?)."""
    apart = re.search(r"\bsin (?:repet\w+|que se repitan)\b|\b(?:distint|diferent)[oae]s\b", plain(g["all"]))
    k, m = _int(g["k"]), _int(g["m"]) if g.get("m") else 0
    of = _int(g["of"]) if g.get("of") else 0
    left = re.sub(r"\b(?:sin (?:repet\w+|que se repitan)|(?:cifras|letras)? ?(?:distint|diferent)[oae]s|si (?:no )?se pueden repetir|pudiendo(?:se)? repetir|(?:las )?(?:cifras|letras)|hay|existen|se|pueden|podemos|formar|hacer|y|e|pueden repetirse)\b|[¿?.,]", " ", plain(g["rest"])).strip()
    if left or m and not of or k > 12 or m > 12 or apart and (k > 10 or m > of) or re.search(r"no se pueden repetir", plain(g["all"])):
        return []
    made = [*([str(10 - i) for i in range(k)] + [str(of - i) for i in range(m)])] if apart else [f"10^{k}", *([f"{of}^{m}"] if m else [])]
    return [Guess("evaluar", "*".join(made), "Se multiplican las posibilidades de cada sitio: " + ("sin repetir" if apart else "las cifras y las letras se pueden repetir"))]


RULES = (
    (rf"(?P<all>(?:¿\s*)?(?:calcula |halla |di )?(?:cuant[oa]s )(?:claves|contrasenas|codigos|matriculas|placas)(?: distint[oa]s| diferentes)? (?:hay |existen |se pueden (?:formar|hacer) )?(?:de|con|que (?:tengan|tienen)) (?P<k>{_K}) (?:cifras|digitos|numeros)(?: distintas?| diferentes)?"
     rf"(?:,? (?:y|seguid[oa]s de) (?P<m>{_K}) letras(?: distintas| diferentes)?,?(?: (?:elegidas |escogidas )?(?:de|entre)(?: las?| un alfabeto de| un total de)? (?P<of>\d+)(?: letras)?(?: posibles)?)?)?(?P<rest>.*))", _codes),
    (rf"{_WAYS} (?:sentar(?:se)?|colocar(?:se)?|ordenar)\s+(?:a )?(?P<n>{_K})\s+\w+\s+(?:en|alrededor de|en torno a)\s+(?:una )?mesa (?:redonda|circular)\??", _count("circulares", "Alrededor de una mesa redonda")),
    (rf"permutaciones circulares (?:de )?(?P<n>{_K})(?: elementos)?", _count("circulares", "Alrededor de una mesa redonda")),
    (rf"{_WAYS} (?:elegir(?:se)?|escoger|seleccionar|formar|hacer)\s+(?:un |una )?(?:comite|comision|grupo|equipo|delegacion|pareja)s?\s+(?:de )?(?P<k>{_K})\s*\w*\s+(?:de|entre|con|de entre)\s+(?:un (?:grupo|total) de )?(?P<n>{_K})(?: \w+)?\??", _count("combinaciones", "Las maneras de elegir, sin que importe el orden")),
    (rf"(?:en una (?:carrera|competicion|final|prueba) (?:de|con)|(?:en|entre) (?:un grupo de )?|con )\s*(?P<n>{_K}) \w+\s*,?\s+(?:¿\s*)?{_WAYS} (?:repartir(?:se)?|otorgar|dar|elegir|asignar|quedar)\s+(?P<what>.+)", _podium),
    (rf"{_WAYS} (?:repartir(?:se)?|otorgar|dar|elegir|asignar)\s+(?P<what>.+?)\s+(?:entre|en una carrera (?:de|con)|en un grupo de) (?P<n>{_K})(?: \w+)?\??", _podium),
    (rf"(?:¿\s*)?(?:calcula |halla |di )?(?:cuantos )?numeros (?P<even>pares |impares )?(?:distintos )?(?:de|con) (?P<k>{_K}) cifras?(?P<rest>.*)", lambda g: _numbers(g | {"rest": f"{g.get('even') or ''} {g['rest']}"})),
    (r"(?:¿\s*)?(?:de )?(?:cuant[oa]s (?:formas|maneras|modos)) (?:distint[oa]s )?(?:se pueden |pueden )?(?:ordenar(?:se)?|colocar|reordenar) las letras de (?:la palabra )?(?P<w>[a-zñ]+)\??", lambda g: _letters(g["w"])),
)


def _letters(word: str) -> list[Guess]:
    from academic_core.application.math_phrases_discrete import _anagrams

    return _anagrams({"w": word})


__all__ = ["RULES"]
