# SPDX-License-Identifier: MIT
"""«Halla k para que los vectores (1, k, 2) y (3, 1, −1) sean perpendiculares», «…para que las rectas y = kx + 1 e y = 2x − 3 sean paralelas», y la posición de tres planos."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import VEC, Guess, letters, vector

_WHICH = r"(?P<w>perpendiculares|ortogonales|paralel[oa]s|proporcionales|coincidentes|secantes|(?:linealmente )?(?:in)?dependientes)"
_HEAD = r"(?:(?:halla|calcula|encuentra|determina|di|cual(?:es)? (?:es|son))\s+)?(?:el |los )?(?:valor(?:es)? )?(?:real(?:es)? )?(?:de |del )?(?:parametro )?(?:para que valor(?:es)? de )?(?P<k>[a-z])\s*,?\s*(?:para (?:que|los que|el que)|tal(?:es)? que|que hacen? que|si|hace que)?\s+"
_SAME = {"ortogonales": "perpendiculares", "paralelas": "paralelos", "proporcionales": "paralelos", "linealmente dependientes": "dependientes", "linealmente independientes": "independientes"}
_EQ = r"[^=,;]+=[^=,;]+?"


def _named(k: str, *texts: str) -> bool:
    return all(set(letters(t)) - set("xyz") <= {k} for t in texts) and any(k in letters(t) for t in texts)


def _vectors(g: dict) -> list[Guess]:
    vs = [vector(v) for v in re.findall(VEC, g["vs"])]
    left = re.sub(VEC, "", g["vs"])
    which = _SAME.get(g["w"], g["w"])
    if len({len(v) for v in vs}) != 1 or re.sub(r"[\s,;=]|\b[a-w]\b|\by\b|\be\b", "", left) or which in ("coincidentes", "secantes"):
        return []
    if not _named(g["k"], *(str(c) for v in vs for c in v)) or which in ("perpendiculares", "paralelos") and len(vs) != 2:
        return []
    return [Guess("vectores", {"calculo": "letra", "que": which, "vectores": vs, "letra": g["k"]}, "El valor de una letra para que los vectores cumplan lo que se pide")]


def _length(g: dict) -> list[Guess]:
    v = vector(g["v"])
    return [Guess("vectores", {"calculo": "letra", "que": "modulo", "vectores": [v], "letra": g["k"], "vale": g["n"]}, "El valor de una letra para que el vector mida lo que se pide")] if _named(g["k"], *map(str, v)) else []


def _objects(g: dict) -> list[Guess]:
    which = _SAME.get(g["w"], g["w"]) if g.get("w") else "secantes"
    if which in ("dependientes", "independientes") or not _named(g["k"], g["r"], g["s"]):
        return []
    planes = g["o"] == "planos"
    if planes != any(re.search(r"(?<![a-z])z\b|\dz\b", e) for e in (g["r"], g["s"])):
        return []
    clean = lambda e: re.sub(r"^\s*(?:de ecuacion(?:es)? |[r-t]\s*[:≡]\s*|[π]\s*[:≡]\s*)", "", e).strip()  # noqa: E731
    return [Guess("geometria", {"calculo": "letra", "que": which, "ecuaciones": f"{clean(g['r'])}; {clean(g['s'])}", "letra": g["k"]}, f"El valor de una letra para que {'los planos' if planes else 'las rectas'} cumplan lo que se pide")]


def _from_origin(g: dict) -> list[Guess]:
    plane = g["o"] == "plano"
    if not plane and "z" in letters(g["r"]):
        return []
    return [Guess("geometria", {"calculo": "punto_plano", "P": [0, 0, 0], "plano": g["r"]} if plane else {"calculo": "punto_recta", "P": [0, 0], "recta": g["r"]}, "La distancia del origen a " + ("un plano" if plane else "una recta"))]


def _three_planes(g: dict) -> list[Guess]:
    es = [g[k].strip() for k in ("a", "b", "c")]
    if set(letters(" ".join(es))) - set("xyz"):
        return []
    return [Guess("geometria", {"calculo": "tres_planos"} | dict(zip(("plano", "plano2", "plano3"), es, strict=True)), "Cómo están colocados tres planos")]


RULES = (
    (rf"{_HEAD}(?:los )?(?:vectores\s+)?(?P<vs>(?:[a-w]\s*=\s*)?\(.+?)\s*,?\s*(?:sean|son|sea|formen vectores)\s+{_WHICH}", _vectors),
    (rf"{_HEAD}(?:el )?vector\s+(?:[a-z]\s*=\s*)?(?P<v>{VEC})\s+(?:tenga|tiene|tenga por|sea de)\s+(?:modulo|longitud|norma)\s*(?:=\s*|igual a\s+)?(?P<n>[\d./]+)", _length),
    (rf"{_HEAD}(?:sean|son)\s+{_WHICH}\s+(?:los )?vectores\s+(?P<vs>.+)", _vectors),
    (rf"{_HEAD}(?:el )?(?:modulo|la longitud|la norma)\s+(?:del?\s+)?(?:vector\s+)?(?:[a-z]\s*=\s*)?(?P<v>{VEC})\s+(?:sea|es|valga|vale|sea igual a)\s*(?:=\s*)?(?P<n>[\d./]+)", _length),
    (rf"{_HEAD}(?:las |los )?(?P<o>rectas|planos)\s+(?P<r>{_EQ})\s*(?:,|;|\by\b|\be\b)\s*(?P<s>{_EQ})\s*,?\s*(?:sean|son)\s+{_WHICH}", _objects),
    (rf"{_HEAD}(?:las |los )?(?P<o>rectas|planos)\s+(?P<r>{_EQ})\s*(?:,|;|\by\b|\be\b)\s*(?P<s>{_EQ})\s*,?\s*(?:se corten|se cortan)(?: en un punto| en una recta)?", _objects),
    (rf"{_HEAD}(?:sean|son)\s+{_WHICH}\s+(?:las |los )?(?P<o>rectas|planos)\s+(?P<r>{_EQ})\s*(?:,|;|\by\b|\be\b)\s*(?P<s>{_EQ})", _objects),
    (rf"(?:(?:halla|calcula|cual es|cuanto vale)\s+)?(?:la )?distancia (?:del|desde el) origen(?: de coordenadas)? (?:a la |al |hasta la |hasta el )(?P<o>recta|plano)\s+(?:de ecuacion |[r-tπ]\s*[:≡]\s*)?(?P<r>{_EQ})", _from_origin),
    (rf"(?:(?:estudia|halla|calcula|determina|di)\s+)?(?:la )?posicion(?: relativa)?\s+(?:de |entre )?(?:los )?(?:tres |3 )?planos\s*:?\s*(?P<a>{_EQ})\s*[,;]\s*(?P<b>{_EQ})\s*(?:,|;|\by\b|\be\b)\s*(?P<c>{_EQ})", _three_planes),
)

__all__ = ["RULES"]
