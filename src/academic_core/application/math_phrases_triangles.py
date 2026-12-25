# SPDX-License-Identifier: MIT
"""Las frases de triángulos, rectas y parábolas: «teorema del coseno a=3 b=4 C=60°», «vértice de x² − 4x + 3», «pendiente de 2x + 3y = 6», «¿son perpendiculares (1, 2) y (2, −1)?»."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import VEC, Guess, body, var, vector

_N = r"\d+(?:[.,]\d+)?"


def _q(t: str) -> object:
    t = t.replace(",", ".")
    return int(t) if t.isdigit() else t


def _data(g: dict) -> list[Guess]:
    """Tres datos con su letra; los ángulos, en grados (o en radianes si llevan pi)."""
    out: dict[str, object] = {}
    rest = g["data"]
    for k, v, unit in re.findall(rf"\b([abcABC])\s*=\s*\(?({_N})(\s*(?:°|\*pi/180\)|grados|rad))?", rest):
        if k in out or unit.strip() == "rad" or unit and k.islower():
            return []
        out[k] = _q(v)
    if len(out) != 3 or not any(k.islower() for k in out) or re.search(r"pi(?!/180)|π", rest):
        return []
    why = "Un triángulo a partir de tres datos" + ("; los ángulos, en grados" if any(k.isupper() for k in out) else "")
    return [Guess("triangulo", out, why)]


def _heron(g: dict) -> list[Guess]:
    return [Guess("triangulo", {k: _q(g[k]) for k in "abc"}, "Un triángulo por sus tres lados")]


def _sas(g: dict) -> list[Guess]:
    return [Guess("triangulo", {"a": _q(g["a"]), "b": _q(g["b"]), "C": _q(g["w"])}, "Un triángulo por dos lados y el ángulo que forman, en grados")]


def _vertex(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("estudio", {"expr": f, "var": var(f), "pide": "extremos"}, "El vértice es el máximo o el mínimo de la parábola")] if re.search(r"\^\s*2|²", f) and not re.search(r"[=]|\^\s*[3-9]|[³-⁹]", f) else []


def _slope(g: dict) -> list[Guess]:
    """La pendiente se saca despejando y: queda y = m·x + n."""
    f = g["f"].strip()
    if re.fullmatch(r"\s*y\s*=.*", f) or not re.search(r"(?<![a-z])y(?![a-z])|\dy", f) or not re.search(r"(?<![a-z])x(?![a-z])|\dx", f) or f.count("=") != 1 or re.search(r"\^|²", f):
        return []
    return [Guess("resolver", {"ecuacion": f, "var": "y"}, "La recta con la y despejada: la pendiente es el número que multiplica a la x")]


def _crossing(g: dict) -> list[Guess]:
    def full(t: str) -> str:
        t = re.sub(r"^(?:la |el |las )?(?:recta |par[aá]bola |curva |funci[oó]n )?", "", t.strip(), flags=re.IGNORECASE)
        return t if "=" in t else f"y = {t}"
    a, b = full(g["f"]), full(g["g"])
    return [Guess("resolver", {"ecuaciones": [a, b]}, "Los puntos comunes: las dos ecuaciones a la vez")]


def _relation(g: dict) -> list[Guess]:
    u, v = vector(g["u"]), vector(g["v"])
    if len(u) != len(v):
        return []
    if g["w"].lower().startswith(("perp", "orto")):
        return [Guess("vectores", {"calculo": "escalar", "u": u, "v": v}, "Son perpendiculares si el producto escalar es 0")]
    return [Guess("lineal", {"calculo": "independencia", "vectores": [u, v]}, "Son paralelos si son dependientes: uno es un múltiplo del otro")]


def _dot(g: dict) -> list[Guess]:
    from academic_core.application.math_phrases_vectors import by_hand

    return by_hand(g["f"].replace("*", "·") if "*" in g["f"] else g["f"])


_TRI = r"(?:resuelve |resolver |calcula |halla |area del? )?(?:el |un )?(?:triangulo|(?:teorema|ley) (?:del?|de los?) (?:coseno|seno)s?)"
RULES = (
    (rf"{_TRI}\s*(?:con |de |si |para |en )?:?\s*(?P<data>[abc]\s*=.+)", _data),
    (rf"(?:es|son) (?P<w>rectangulo|acutangulo|obtusangulo) (?:el|un) triangulo de lados\s+(?P<a>{_N})\s*,\s*(?P<b>{_N})\s*(?:,|y)\s*(?P<c>{_N})\??", _heron),
    (rf"(?:un )?triangulo (?:tiene |de |con )lados\s+(?P<a>{_N})\s*,\s*(?P<b>{_N})\s*(?:,|y)\s*(?P<c>{_N})[.,;]? ¿?es (?P<w>rectangulo|acutangulo|obtusangulo)\??", _heron),
    (rf"{_TRI}\s+(?:de |con )?lados\s+(?P<a>{_N})\s*[, ]\s*(?P<b>{_N})\s*(?:,|y| )\s*(?P<c>{_N})", _heron),
    (rf"{_TRI}\s+(?:de |con )?lados\s+(?P<a>{_N})\s*(?:,|y)\s*(?P<b>{_N})\s*(?:,|y)?\s*(?:con |y )?(?:un )?angulo\s+(?:de |entre ellos )*\(?(?P<w>{_N})\s*(?:°|\*pi/180\)|grados)", _sas),
    (r"(?:el )?vertice\s+(?:de |del? la parabola |de la )*(?:y\s*=\s*)?(?P<f>.+)", _vertex),
    (r"(?:la )?pendiente\s+(?:de )?(?:la recta )?(?P<f>[^=]+=[^=]+)", _slope),
    (r"(?:la )?(?:interseccion|corte|puntos? de corte|puntos comunes)\s+(?:de |entre )?(?P<f>[^=]*(?:=[^=]+)?)\s+(?:y|e|con)\s+(?P<g>(?:la (?:recta|parabola|curva) |y\s*=\s*|[^=]*x)[^=]*(?:=[^=]+)?)", _crossing),
    (rf"¿?\s*(?:son )?(?P<w>perpendiculares|ortogonales|paralel[oa]s)\s*:?\s*(?:los vectores )?(?P<u>{VEC})\s*(?:y|,|con)\s*(?P<v>{VEC})\s*\??", _relation),
    (r"producto (?:escalar|vectorial)\s+(?:de )?(?P<f>.+)", _dot),
)

__all__ = ["RULES"]
