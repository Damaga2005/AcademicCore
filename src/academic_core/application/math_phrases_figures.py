# SPDX-License-Identifier: MIT
"""«Un rectángulo tiene perímetro 20 y base 4, halla el área», «el área de un círculo es 25π, halla su longitud»: una figura y sus medidas.

Se quita lo leído; si queda un número o una palabra que no se conoce, o faltan datos, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_measures import _tidy
from academic_core.domain.circuits.mathlab.figuras_y_cuerpos import FIGURAS

_V = r"(?:\d+(?:[.,]\d+)?(?:/\d+)?\s*\*?\s*(?:(?:√|sqrt)\(?\s*\d+\)?)?\s*(?:pi\b|π)?|(?:√|sqrt)\(?\s*\d+\)?|π|pi\b)"
_NOUNS = (
    (r"triangulo (?:rectangulo isosceles|isosceles rectangulo)", ""),                       # con otra fórmula: no
    (r"triangulo equilatero", "triángulo equilátero"), (r"triangulo isosceles", "triángulo isósceles"), (r"triangulo rectangulo", "triángulo rectángulo"),
    (r"hexagono(?: regular)?", "hexágono regular"), (r"piramide(?: recta| regular)? de base cuadrada|piramide cuadrangular(?: regular)?", "pirámide de base cuadrada"),
    (r"prisma(?: recto)? de base cuadrada", "prisma de base cuadrada"), (r"circulo|circunferencia", "círculo"), (r"cuadrado", "cuadrado"), (r"rectangulo", "rectángulo"),
    (r"rombo", "rombo"), (r"cubo", "cubo"), (r"esfera|bola", "esfera"), (r"cilindro", "cilindro"), (r"cono", "cono"),
)
_ALSO = {
    "círculo": {"perimetro": "longitud", "superficie": "área", "longitud de la circunferencia": "longitud"}, "rectángulo": {"largo": "base", "longitud": "base", "ancho": "altura", "anchura": "altura", "alto": "altura"}, "cubo": {"lado": "arista", "superficie": "área", "area total": "área"},
    "triángulo isósceles": {"lados iguales": "lado igual", "altura sobre la base": "altura"}, "triángulo rectángulo": {"catetos": "cateto", "el otro cateto": "otro cateto"},
    "rombo": {"diagonales": "diagonal", "la otra diagonal": "otra diagonal"}, "pirámide de base cuadrada": {"apotema": "altura de una cara", "arista de la base": "lado de la base", "lado": "lado de la base"},
    "prisma de base cuadrada": {"arista de la base": "lado de la base", "lado": "lado de la base"},
}
_NOTHING = re.compile(
    r"\b(?:un|una|unos|el|la|los|las|de|del|al|y|e|o|que|con|cuy[oa]s?|su|sus|es|son|sea|tiene|tienen|tenga|mide|miden|mida|vale|valen|si|cuanto|cuanta|cual|cuales|sabiendo|se|sabe|dato|datos|dad[oa]|sera|seran|"
    r"halla\w*|calcul\w*|encuentr\w*|determin\w*|averigu\w*|di|dame|obten\w*|ocupa|hay|igual|a|entonces|cada|uno|en|figura|medidas?|longitud(?:es)?|valor|exacta?|exactamente|total|otro|otra)\b|[.,;:¿?=()]")


def _names(figure: str) -> dict[str, str]:
    """Cómo se puede llamar cada medida, sin acentos."""
    f = FIGURAS[figure]
    out = {plain(n): n for n in (*f.basicas.values(), *f.medidas)} | _ALSO.get(figure, {})
    if figure in ("cilindro", "cono"):
        out["diametro"] = "radio"                                                           # vale la mitad: se divide al leerlo
    return out | ({"superficie": "área", "area total": "área"} if "área" in f.medidas else {})


def _flat(g: dict) -> list[Guess]:
    """El área de un triángulo o de un trapecio, con las medidas en cualquier orden: «6 cm de base y 4 cm de altura»."""
    tidy = _tidy(re.sub(r"\s+", " ", plain(g["all"])).strip())
    if tidy is None:
        return []
    t, unit = tidy
    t = t.strip(" .?¿")
    high = re.search(rf"\baltura (?:de |= ?)?({_V})(?![\d/*^])|({_V}) de altura\b", t)
    if not high or re.search(r"rectangulo|isosceles|equilatero|\blados?\b|catet|angulo\b(?<!triangulo)|volumen|piramide|prisma", t):
        return []
    rest = f"{t[:high.start()]} {t[high.end():]}"
    if "trapecio" in t:
        base = re.search(rf"\bbases (?:de |que miden |miden |son )?({_V}) (?:y|e) (?:de )?({_V})(?![\d/*^])", rest)
        pide, form = "del trapecio", "({b}+{c})*{h}/2"
    else:
        base = re.search(rf"\bbase (?:de |= ?)?({_V})(?![\d/*^])()|({_V}) de base\b()", rest)
        pide, form = "del triángulo", "{b}*{h}/2"
    if not base or not re.search(r"\barea\b", rest):
        return []
    left = f"{rest[:base.start()]} {rest[base.end():]}"
    left = re.sub(r"\b(?:area|triangulo|trapecio)\b", " ", left)
    if re.search(r"\d", left) or _NOTHING.sub(" ", left).strip():
        return []
    found = [x.replace(",", ".").strip() for x in base.groups() if x]
    values = dict(zip(("b", "c"), found, strict=False)) | {"h": (high[1] or high[2]).replace(",", ".").strip()}
    return [Guess("simplificar", {"expr": form.format(**{k: f"({v})" for k, v in values.items()})}, f"El área {pide}" + (f", en {unit}²" if unit else ""))]


def _figures(g: dict) -> list[Guess]:
    said = re.sub(r"\s+", " ", plain(g["all"])).strip()
    if not re.search(r"\b(?:volumen|capacidad|area|superficie)\b", said):      # «un cilindro de 100 cm³»: los cm³ ya dicen que es el volumen
        said = re.sub(rf"\b(?:de |con )({_V}) ?(mm|cm|dm|m|km)(?:³|3| ?\^3| cubicos)(?![\w])", r"de volumen \1 \2", said, count=1)
        said = re.sub(rf"\b(?:de |con )({_V}) ?(mm|cm|dm|m|km)(?:²|2| ?\^2| cuadrados)(?![\w])", r"de area \1 \2", said, count=1)
    tidy = _tidy(said)
    if tidy is None:
        return []
    t, unit = tidy
    found = next(((name, m) for noun, name in _NOUNS if (m := re.search(rf"\b(?:{noun})\b", t))), None)
    if not found or not found[0]:
        return []
    figure, noun = found
    names = _names(figure)
    t = re.sub(r"\bun[oa]? de (?:sus|los|las) (catetos?|diagonal(?:es)?)\b", r"\1", t)
    t = re.sub(r"\b(catetos|diagonales)\b", lambda m: "cateto" if m[1] == "catetos" else "diagonal", t)
    t = re.sub(r"\bcircunferencia (?=(?:que )?(?:mide|de longitud))", "circunferencia , longitud ", t)
    t = re.sub(rf"\b(area|perimetro|volumen|superficie|longitud|diagonal|radio|diametro|lado|base|altura|arista|hipotenusa)( total| lateral)? (?:del?|de (?:un|una|el|la|este|dicho)) {noun[0]}\b", lambda m: f"{noun[0]} , {m[1]}{m[2] or ''}", t)
    if m := re.search(rf"\b(cateto|diagonal)\b(?: (?:de|miden|que miden|son|valen|iguales a|=))* ({_V}) y ({_V})(?![\d.,]*\d)", t):      # «catetos 3 y 4»
        t = f"{t[:m.start()]} {m[1]} {m[2]} {'otro cateto' if m[1] == 'cateto' else 'otra diagonal'} {m[3]} {t[m.end():]}"
    t = t.replace(noun[0], " ", 1) if figure != "círculo" else re.sub(r"\b(?:circulo|circunferencia)\b", " ", t)
    words = sorted(names, key=len, reverse=True)
    also = rf"(?!\s*de (?:{'|'.join(map(re.escape, words))})\b(?! (?:de |= ?)?\d))"      # «volumen de una esfera de 3 de radio»: el 3 es del radio
    data: dict[str, str] = {}
    for word in words:
        w = re.escape(word)
        m = re.search(rf"\b{w}\b(?: (?:de|es|es de|mide|vale|igual a|es igual a|sea))* ?=? ?(?P<v>{_V})(?![\d/*^]|\s*[+*/^]){also}", t) or re.search(rf"(?<![\d.,/])(?P<v>{_V}) de {w}\b", t)
        if m:
            name = names[word]
            if name in data:
                return []
            data[name] = re.sub(r"\s+", "", m["v"]).replace(",", ".") + ("/2" if word == "diametro" and name == "radio" else "")
            t = f"{t[:m.start()]} . {t[m.end():]}"
    asked = []
    for word in words:
        if m := re.search(rf"\b{re.escape(word)}\b", t):
            if word == "diametro" and names[word] == "radio":
                asked.append("diámetro")
            elif names[word] not in asked:
                asked.append(names[word])
            t = f"{t[:m.start()]} , {t[m.end():]}"
    if re.search(r"\d|π|\bpi\b", t) or _NOTHING.sub(" ", t).strip() or set(asked) & set(data) or len(data) != len(FIGURAS[figure].basicas):
        return []
    if not asked and set(data) <= set(FIGURAS[figure].basicas.values()):
        return []                                             # solo la figura, sin pregunta ni nada que despejar
    entry = {"calculo": "figura", "figura": figure, "datos": "; ".join(f"{k} = {v}" for k, v in data.items())} | ({"pide": asked[0]} if asked else {})
    return [Guess("geometria", entry, f"Las medidas de {'una' if figure.split()[0] in ('esfera', 'pirámide') else 'un'} {figure} con los datos que hay" + (f", en {unit}" if unit else ""))]


RULES = ((r"(?P<all>.*\b(?:triangulo (?:equilatero|isosceles|rectangulo)|hexagono|piramide|prisma|circulo|circunferencia|cuadrado|rectangulo|rombo|cubo|esfera|bola|cilindro|cono)\b.*)", _figures),
         (r"(?P<all>.*\b(?:triangulo|trapecio)\b.*)", _flat))

__all__ = ["RULES"]
