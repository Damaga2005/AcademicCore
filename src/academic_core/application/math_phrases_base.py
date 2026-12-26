# SPDX-License-Identifier: MIT
"""Las piezas de las reglas de «Detectar»: lo que proponen (:class:`Guess`), cómo se recorta una fórmula de una frase y :func:`readable`."""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.application.math_catalog import plain
from academic_core.application.math_entry import split
from academic_core.domain.circuits.mathlab import mvexpr_parser


@dataclass(frozen=True)
class Guess:
    op: str
    entry: object
    why: str


_WORDS = {w.lower() for w in mvexpr_parser._SPELLING_TO_NAME} | {
    "pi", "oo", "inf", "infinito", "u", "delta", "dirac", "escalon", "heaviside", "mod", "sgn", "rect", "tri", "sinc", "alpha", "beta", "gamma", "theta", "omega", "lambda", "sigma",
    "epsilon", "mu", "rho", "tau", "phi", "psi", "xi", "eta", "zeta", "kappa", "nu", "chi", "euler_gamma"}
_GLUED = re.compile(r"([a-z]{0,2}?)(?:cosec|cotg|sec|csc|cot|arcsen|arcsin|arccos|arctan|arctg|sqrt|sen|sin|cos|tan|exp|log|tg|ln)([a-z]|pi|π)?")
_MANY = re.compile(r"(?:[a-z]{0,2}?(?:cosec|cotg|sec|csc|cot|sen|sin|cos|tan|exp|log|tg|ln)[a-z]){2,3}")
#: palabras cortas que nadie escribe como un producto de letras
_SHORT = {"eje", "de", "del", "el", "la", "las", "lo", "los", "en", "con", "que", "es", "si", "un", "una", "al", "por", "para", "su", "son", "sus", "se", "da", "mas", "hasta", "and", "of", "the", "to", "for"}
_MATH_KEYS = {"expr", "recta", "recta2", "plano", "plano2", "plano3", "z", "coef", "ecuaciones", "integrando", "f", "g", "F", "ecuacion", "inequacion", "termino", "desde", "hasta", "a", "b", "p", "q", "V", "campo", "x", "X", "polo", "punto", "centro", "u", "v", "w", "ligadura", "valores", "iniciales", "limites", "ca", "cb"}


def readable(value: object, joined: bool = False) -> bool:
    """Si todo lo escrito son fórmulas: ninguna palabra que el motor leería como un producto de letras."""
    if isinstance(value, dict):
        if value.get("calculo") == "lugar_geometrico":        # ya se ha leído entera, con su propia gramática (conj, arg, Re…)
            return True
        return all(readable(v, k == "ecuaciones") for k, v in value.items() if k in _MATH_KEYS)
    if isinstance(value, (list, tuple)):
        return all(readable(v) for v in value)
    if not isinstance(value, str):
        return True
    if re.search(r"[∫∑→~≡?]" if joined else r"[;∫∑→~≡?]", value):
        return False
    text = plain(value)
    if re.search(r"[\w)\]] (?:a|e|o|y) [\w(]", text) and re.search(r"\d (?:a|e|o|y) [\w(]", text):      # «0 a pi»: la a es una palabra
        return False
    for w in re.findall(r"[^\W\d_]+", re.sub("[⁰¹²³⁴-⁹₀-₉]", " ", text)):
        if w in _WORDS or len(w) == 1 or _GLUED.fullmatch(w) or _MANY.fullmatch(w) or re.fullmatch(r"[a-z]{0,3}(?:π|pi)[a-z]{0,3}", w):
            continue
        if w in _SHORT or len(w) > 3 and not any(w.startswith(f) and len(w) - len(f) <= 1 for f in _WORDS if len(f) > 2):
            return False
    return True


# -- piezas
VEC = r"[(\[<]\s*[^()\[\]<>]*(?:\([^()]*\)[^()\[\]<>]*)*[)\]>]"
AND = r"\s*(?:,|;|\be\b|\by\b|\bpor\b|\bx\b)\s*"
CURVE = r"(?:la |el )?(?:curva |funcion |grafica de |parabola )?"


def vector(text: str) -> list[object]:
    return [int(c) if re.fullmatch(r"-?\d+", c) else c for c in split(text.strip()[1:-1], ",")]


def letters(text: str, most: str = "xyztuvwabcrsnkpqm") -> list[str]:
    """Las letras sueltas de una fórmula, en el orden de siempre. Para Python ² también es una letra: x² no daba ninguna."""
    text = re.sub("[⁰¹²³⁴-⁹₀-₉]", " ", text)
    seen = {w for w in re.findall(r"(?<![^\W\d_])[^\W\d_](?![^\W\d_])", _split_products(text))} - {"e", "i"}
    return sorted(seen, key=lambda w: (most.find(w) if w in most else 99, w))


def coordinates(text: str) -> list[str]:
    """Las variables de una función de varias: en ax² + by² son x e y, y a y b son números. Sin dos de x, y, z, todas."""
    seen = letters(text)
    usual = [v for v in seen if v in "xyz"]
    return usual if len(usual) > 1 else seen


def _split_products(text: str) -> str:
    """«xy» → «x y»; las funciones, quitadas, también pegadas: «xlnx» → «x x»."""
    def split_(m: re.Match) -> str:
        if m[0].lower() in _WORDS:
            return " "
        if _MANY.fullmatch(m[0]):
            return " ".join("".join(a + b for a, b in _GLUED.findall(m[0])))
        g = _GLUED.fullmatch(m[0])
        return " ".join((g[1] + (g[2] if len(g[2] or "") == 1 else "")) if g else m[0].replace("π", " "))
    return re.sub(r"[^\W\d_]{2,}", split_, text)


def var(text: str) -> str:
    found = letters(text)
    return found[0] if found else "x"


def body(text: str) -> str:
    """La fórmula, sin «la función» ni «f(x) =» delante."""
    t = re.sub(r"^(?:(?:la|el|de|del|funci[oó]n|curva|expresi[oó]n|polinomio)\s+)+", "", text.strip(), flags=re.IGNORECASE)
    return re.sub(r"^(?:[a-zA-Z]\s*\(\s*\w(?:\s*[,;]\s*\w){0,3}\s*\)|y)\s*=\s*", "", t).strip(" ,.;:")


def number(text: str) -> int | None:
    return int(text) if re.fullmatch(r"\s*-?\d+\s*", text) else None


def counter(text: str, end: object = "") -> str:
    """La letra que cuenta en una suma: en «r^k de 0 a n» es la k, no la r."""
    found = [v for v in letters(text) if v != str(end)]
    up = re.findall(r"\^\(?[^()+\-*/ ]*?([knijm])", text)
    return next((v for v in up if v in found), next((v for v in "knijm" if v in found), var(text)))


__all__ = ["AND", "CURVE", "Guess", "VEC", "body", "coordinates", "counter", "letters", "number", "readable", "var", "vector"]
