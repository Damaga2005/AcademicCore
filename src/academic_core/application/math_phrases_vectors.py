# SPDX-License-Identifier: MIT
"""Las frases de vectores, campos e integrales en varias variables: «son independientes (1, 2), (2, 4)», «integral doble de x·y en [0, 1]×[0, 2]», «potencial de (2xy, x²)»."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import VEC, Guess, body, letters, vector

_LIST = rf"(?P<vs>{VEC}(?:\s*(?:,|;|y|e)?\s*{VEC})+)"
_BOX = r"\[\s*[^\[\],]+,\s*[^\[\],]+\]"


def _vectors(g: dict) -> list[list[object]]:
    vs = [vector(v) for v in re.findall(VEC, g["vs"])]
    return vs if len({len(v) for v in vs}) == 1 and len(vs[0]) > 1 else []


_PLAIN_VEC = r"\(\s*[-−]?[\w./√]+(?:\s*,\s*[-−]?[\w./√]+)+\s*\)"


def by_hand(raw: str) -> list[Guess]:
    """«(1, 2)·(3, 4)», «(1, 2, 3)×(4, 5, 6)», «2(1, 2) − (3, 4)»: sin esto, (1,2) se leía como el decimal 1,2."""
    t = re.sub(r"^\s*(?:calcula |halla |cu[aá]nto (?:es|vale) |suma de vectores |resta de vectores )?", "", raw, flags=re.IGNORECASE).strip(" =.")
    if not re.search(_PLAIN_VEC, t):
        return []
    comma = [Guess("simplificar", raw.strip(), "Si la coma es de decimales, es una cuenta con números")] if not re.search(r"\([^()]*,[^()]*,|\([^()]*[a-z][^()]*,|, ", t) else []
    if m := re.fullmatch(rf"({_PLAIN_VEC})\s*([·*.×xX∧])\s*({_PLAIN_VEC})", t):
        u, v = vector(m[1]), vector(m[3])
        if len(u) != len(v):
            return []
        if m[2] in "×xX∧" and len(u) == 3:
            return [Guess("vectores", {"calculo": "vectorial", "u": u, "v": v}, "Un producto vectorial")]
        return [Guess("vectores", {"calculo": "escalar", "u": u, "v": v}, "Un producto escalar"), *comma]
    term = rf"([-+−]?)\s*([\d./]*|\([-−\d./]+\))\s*[·*]?\s*({_PLAIN_VEC})\s*"
    if re.fullmatch(rf"{term}(?:[-+−]\s*(?:[\d./]*|\([-−\d./]+\))\s*[·*]?\s*{_PLAIN_VEC}\s*)*", t):
        parts = re.findall(term, t)
        ks = [("-" if s in "-−" and s else "") + (k.strip("()").replace("−", "-") or "1") for s, k, _v in parts]
        ks = [k.replace("--", "") for k in ks]
        vs = [vector(v) for _s, _k, v in parts]
        if len({len(v) for v in vs}) == 1 and (len(vs) > 1 or ks != ["1"]):
            return [Guess("vectores", {"calculo": "combinacion", "coeficientes": ks, "vectores": vs}, "Una suma de vectores"), *comma]
    return []


def _independent(g: dict) -> list[Guess]:
    vs = _vectors(g)
    return [Guess("lineal", {"calculo": "independencia", "vectores": vs}, "Si unos vectores son independientes")] if vs else []


def _gram_schmidt(g: dict) -> list[Guess]:
    vs = _vectors(g)
    return [Guess("lineal", {"calculo": "gram_schmidt", "vectores": vs}, "Una base ortogonal, por Gram y Schmidt")] if vs else []


def _orthonormal(g: dict) -> list[Guess]:
    vs = _vectors(g)
    return [Guess("lineal", {"calculo": "base_ortonormal", "vectores": vs}, "Una base ortonormal: Gram y Schmidt, y se divide entre los módulos")] if vs else []


def _box(g: dict) -> list[Guess]:
    """La primera pareja es la de x, la segunda la de y: se integra de dentro afuera, empezando por la última."""
    f = body(re.sub(r"(?:\s*\*?\s*d\s?[xyz])+\s*$", "", g["f"]))
    boxes = [vector(b) for b in re.findall(_BOX, g["box"])]
    names = [v for v in "xyz" if v in letters(f)]
    names = list("xyz")[:len(boxes)] if len(names) <= len(boxes) and set(names) <= set("xyz"[:len(boxes)]) else letters(f)
    if len(names) != len(boxes) or len(boxes) not in (2, 3):
        return []
    limits = [[v, str(a), str(b)] for v, (a, b) in zip(names, boxes, strict=True)]
    return [Guess("multiple", {"calculo": "iterada", "expr": f, "limites": limits[::-1]}, f"Una integral {'doble' if len(boxes) == 2 else 'triple'} en un recinto con lados rectos")]


def _triangle(g: dict) -> list[Guess]:
    f = body(re.sub(r"(?:\s*\*?\s*d\s?[xy])+\s*$", "", g["f"]))
    ps = [vector(p) for p in re.findall(VEC, g["ps"])]
    return [Guess("multiple", {"calculo": "triangulo", "expr": f, "vertices": ps}, "Una integral doble en un triángulo")] if len(ps) == 3 and all(len(p) == 2 for p in ps) else []


def _ball(g: dict) -> str:
    return f"x^2+y^2+z^2 < ({body(g['r'])})^2"


def _over_ball(g: dict) -> list[Guess]:
    return [Guess("multiple", {"calculo": "iterada", "expr": body(g["f"]), "region": {"desigualdades": [_ball(g)]}}, "Una integral triple en una esfera con centro en el origen")]


def _over_disc(g: dict) -> list[Guess]:
    return [Guess("multiple", {"calculo": "coordenadas", "sistema": "polares", "expr": body(g["f"]), "limites": [["r", "0", body(g["r"])], ["t", "0", "2*pi"]]}, "Una integral doble en un círculo con centro en el origen, en polares")]


def _through_sphere(g: dict) -> list[Guess]:
    f = vector(g["f"])
    return [Guess("vectorial", {"calculo": "gauss", "campo": f, "region": {"desigualdades": [_ball(g)]}}, "El flujo hacia fuera por una esfera con centro en el origen, con el teorema de Gauss")] if len(f) == 3 else []


def _field(which: str, why: str):
    def build(g: dict) -> list[Guess]:
        f = vector(g["f"])
        return [Guess("vectorial", {"calculo": which, "campo": f}, why)] if len(f) in (2, 3) else []
    return build


def _segment(g: dict) -> list[Guess]:
    """La integral de línea por el segmento que une dos puntos."""
    f, a, b = vector(g["f"]), vector(g["a"]), vector(g["b"])
    if not len(f) == len(a) == len(b):
        return []
    r = [f"({p})+t*(({q})-({p}))" for p, q in zip(a, b, strict=True)]
    return [Guess("vectorial", {"calculo": "circulacion", "campo": f, "curva": {"r": r, "t": "t", "a": 0, "b": 1}}, "Una integral de línea, por el segmento que une los dos puntos")]


def _jacobian(g: dict) -> list[Guess]:
    fs = vector(g["f"])
    names = letters("+".join(str(f) for f in fs), "rxyzuvwt")
    return [Guess("multivar", {"calculo": "jacobiana", "fs": [str(f) for f in fs], "vars": names}, "La matriz jacobiana")] if names else []


def _partial(g: dict) -> list[Guess]:
    return [Guess("derivar", {"expr": body(g["f"]), "var": g["v"]}, "Una derivada parcial")]


_SEG = r"(?:entre|desde|de)\s+(?:el punto )?(?P<a>{V})\s*(?:y|a|hasta)\s*(?:el punto )?(?P<b>{V})".replace("{V}", VEC)
RULES = (
    (rf"(?:son |estudia si son |comprueba si son )?(?:linealmente )?(?:in)?dependientes\s*(?:los vectores )?:?\s*{_LIST}", _independent),
    (rf"(?:son |estudia si )?(?:los vectores )?{_LIST}\s*(?:son )?(?:linealmente )?(?:in)?dependientes", _independent),
    (rf"(?:(?:in)?dependencia lineal)\s*(?:de |entre )?(?:los vectores )?{_LIST}", _independent),
    (rf"(?:base ortonormal|ortonormaliza(?:r)?)\s*(?:de |a |con |para |a partir de |del? )*(?:los vectores |la base )?:?\s*{_LIST}", _orthonormal),
    (rf"(?:base ortogonal|gram[- ]?schmidt|ortogonaliza(?:r)?)\s*(?:de |a |con |para |a partir de |del? )*(?:los vectores |la base )?:?\s*{_LIST}", _gram_schmidt),
    (rf"(?:integral (?:doble|triple)\s*(?:de |del )?|∫∫∫?\s*)(?P<f>.+?),?\s+(?:en|sobre)\s+(?:el rectangulo |el recinto |la caja )?(?P<box>{_BOX}(?:\s*[x×*]\s*{_BOX})+)", _box),
    (rf"(?:integral doble\s*(?:de |del )?|∫∫\s*)(?P<f>.+?),?\s+(?:en|sobre)\s+el triangulo\s+(?:de vertices |con vertices (?:en )?)?(?P<ps>{VEC}(?:\s*(?:,|;|y)?\s*{VEC}){{2}})", _triangle),
    (r"(?:integral triple\s*(?:de |del )?|∫∫∫\s*)(?P<f>.+?),?\s+(?:en|sobre)\s+(?:la esfera|la bola)\s+(?:de |con )?radio\s+(?P<r>[^ ]+)", _over_ball),
    (r"(?:integral doble\s*(?:de |del )?|∫∫\s*)(?P<f>.+?),?\s+(?:en|sobre)\s+(?:el circulo|el disco)\s+(?:de |con )?radio\s+(?P<r>[^ ]+)", _over_disc),
    (rf"flujo\s+(?:de |del )?(?:campo )?(?P<f>{VEC})\s+(?:a traves de|por|sobre|que atraviesa)\s+(?:la )?(?:superficie de la )?esfera\s+(?:de |con )?radio\s+(?P<r>[^ ]+)", _through_sphere),
    (rf"(?:funcion )?potencial\s+(?:de |del )?(?:campo )?(?P<f>{VEC})", _field("potencial", "La función potencial de un campo")),
    (rf"(?:es conservativo|es conservativo el campo)\s+(?P<f>{VEC})", _field("potencial", "Si un campo es conservativo, y su potencial")),
    (rf"(?:integral de linea|trabajo|circulacion)\s+(?:de |del )?(?:campo )?(?P<f>{VEC})\s*(?:por el segmento |a lo largo del segmento )?{_SEG}", _segment),
    (rf"(?:matriz )?(?:jacobian[oa])\s+(?:de |del )?(?P<f>{VEC})", _jacobian),
    (r"derivada (?:parcial )?(?:con )?respecto (?:de|a|del|al)\s+(?P<v>[a-z])\s+(?:de |a )(?P<f>.+)", _partial),
)

__all__ = ["RULES"]
