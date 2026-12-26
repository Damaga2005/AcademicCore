# SPDX-License-Identifier: MIT
"""Las frases de curvas y funciones que piden una cosa concreta: el recorrido, las asíntotas, la curvatura, el centro de masas, una recta con su pendiente, el trabajo de una fuerza."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import AND, CURVE, VEC, Guess, body, letters, var, vector

#: lo que se pide → por dónde empiezan sus filas en el estudio
_ASKED = (("extremos", ("maxim", "minim", "extremos", "optimiza")), ("recorrido", ("rango", "recorrido", "imagen")), ("dominio", ("dominio",)), ("asíntotas", ("asintota",)), ("puntos de inflexión|cóncava", ("inflexion", "punto de inflexion", "puntos de inflexion")),
          ("cóncava|puntos de inflexión", ("concavidad", "convexidad", "curvatura", "intervalos de concav", "intervalos de convex", "intervalos de curv")), ("crece|decrece", ("monotonia", "crecimiento", "intervalos de")), ("cortes", ("corte", "punto de corte", "puntos de corte")), ("simetría", ("simetria", "paridad")))


def _part(g: dict) -> list[Guess]:
    f, what = body(g["f"]), plain(g["what"])
    asks = [key for key, starts in _ASKED if what.startswith(starts)]
    if what == "dominio y recorrido":
        asks = ["dominio|recorrido"]
    if not asks or "=" in f or len(letters(f)) > 1 and not ("x" in letters(f) and all(v.isupper() or v in "abcdkmnpqrw" for v in letters(f) if v != "x")):
        return []
    return [Guess("estudio", {"expr": f, "var": var(f), "pide": asks[0]}, "Lo que se pide de una función, y el resto de su estudio")]


def _curvature(g: dict) -> list[Guess]:
    if g.get("r"):
        r, t = [str(c) for c in vector(g["r"])], "t"
        if len(r) not in (2, 3) or any(set(letters(c)) - {t} for c in r):
            return []
    else:
        f = body(g["f"])
        t = var(f)
        if "=" in f or len(letters(f)) > 1:
            return []
        r = [t, f]
    entry = {"calculo": "curvatura", "r": r, "var": t}
    return [Guess("vectorial", entry | ({"t0": g["a"]} if g.get("a") else {}), "La curvatura de una curva")]


def _centroid(g: dict) -> list[Guess]:
    entry = {"tipo": "centroide", "f": body(g["f"]), "g": body(g["g"]) if g.get("g") else "0", "a": g["a"], "b": g["b"]}
    return [Guess("aplicacion_integral", entry, "El centro de una placa, entre la curva y el eje" if not g.get("g") else "El centro de una placa entre dos curvas")]


def _centroid_between(g: dict) -> list[Guess]:
    f, h = body(g["f"]), body(g["g"])
    if "=" in f + h or not (letters(f) or letters(h)) or set(letters(f)) | set(letters(h)) != {"x"}:
        return []
    return [Guess("aplicacion_integral", {"tipo": "centroide", "f": f, "g": h}, "El centro de la placa que encierran dos curvas, de corte a corte")]


def _work(g: dict) -> list[Guess]:
    """El trabajo por el segmento que une los dos puntos (y así se dice)."""
    field, a, b = ([str(c) for c in vector(g[k])] for k in ("F", "a", "b"))
    if not len(field) == len(a) == len(b) or len(field) not in (2, 3):
        return []
    r = [f"({p}) + (({q}) - ({p}))*t" for p, q in zip(a, b, strict=True)]
    zero = ["0"] * (3 - len(field))
    return [Guess("vectorial", {"calculo": "circulacion", "campo": field + zero, "curva": {"r": r + zero, "a": 0, "b": 1}}, "El trabajo de una fuerza por el segmento recto que une los dos puntos")]


def _around(g: dict) -> list[Guess]:
    field = [str(c) for c in vector(g["F"])]
    if len(field) != 2:
        return []
    radius = "" if (r := g.get("r") or "1") == "1" else f"({r})*"
    return [Guess("vectorial", {"calculo": "circulacion", "campo": [*field, "0"], "curva": {"r": [f"{radius}cos(t)", f"{radius}sin(t)", "0"], "a": 0, "b": "2*pi"}}, "La circulación por una circunferencia, en sentido contrario a las agujas del reloj")]


def _slope(g: dict) -> list[Guess]:
    return [Guess("geometria", {"calculo": "punto_pendiente", "P": vector(g["p"]), "m": g["m"]}, "Una recta por un punto, con su pendiente")]


def _tetrahedron(g: dict) -> list[Guess]:
    points = [vector(p) for p in re.findall(VEC, g["ps"])]
    return [Guess("geometria", {"calculo": "cuatro_puntos"} | dict(zip("ABCD", points, strict=True)), "El volumen de un tetraedro")] if len(points) == 4 and all(len(p) == 3 for p in points) else []


def _parts(g: dict) -> list[Guess]:
    return [Guess("complejo", {"z": body(g["f"]), "forma": "partes"}, "La parte real y la imaginaria de un número complejo")]


def _wronskian(g: dict) -> list[Guess]:
    from academic_core.application.math_entry import split

    fs = [f for part in split(g["f"], ",") for f in re.split(r"\s+[ye]\s+", part) if f.strip()]
    v = var(" + ".join(fs))
    return [Guess("edo", {"calculo": "wronskiano", "funciones": fs} | ({"var": v} if v != "t" else {}), "El wronskiano de unas funciones")] if len(fs) > 1 else []


def _disc(g: dict) -> list[Guess]:
    """∬ en un círculo centrado en el origen: en polares."""
    f = body(g["f"])
    if set(letters(f)) - {"x", "y"}:
        return []
    return [Guess("multiple", {"calculo": "coordenadas", "sistema": "polares", "expr": f, "limites": [["r", "0", g["r"]], ["t", "0", "2*pi"]]}, "Una integral doble en un círculo, en polares")]


def _taylor_two(g: dict) -> list[Guess]:
    f = body(g["f"])
    names, at = letters(f), [str(c) for c in vector(g["p"])]
    return [Guess("multivar", {"calculo": "taylor2", "expr": f, "vars": names, "centro": dict(zip(names, at, strict=True))}, "Taylor de orden 2 en varias variables")] if len(names) == len(at) > 1 else []


def _implicit(g: dict) -> list[Guess]:
    left, _eq, right = g["f"].partition("=")
    return [Guess("multivar", {"calculo": "implicita", "expr": f"{body(left)}-({right.strip()})", "x": g["x"], "y": g["y"]}, "Una derivada implícita")] if g["x"] != g["y"] and {g["x"], g["y"]} <= set(letters(g["f"])) else []


_CALC = r"(?:calcula |halla |encuentra |determina |estudia |di )?(?:el |la |los |las )?"
_AT = r"\s*,?\s+(?:en|para)\s+(?:el punto )?(?:de abscisa )?(?:[a-z]\s*=\s*)?(?P<a>[^\s,()=]+)"
_FROM = r"\s*,?\s+(?:entre|desde|de|en|con x (?:de|entre))\s+[\[(]?\s*(?:x\s*=\s*)?(?P<a>[^\s,\[\]]+)\s*(?:,|a|y|hasta)\s*(?:x\s*=\s*)?(?P<b>[^\s,\[\]]+?)\s*[\])]?"
def _tangent_at(g: dict) -> list[Guess]:
    """«recta tangente a x² + y² = 25 en (3, 4)»; con y = x², la misma curva escrita y − x² = 0."""
    f, p = re.sub(r"^(?:la |el )?(?:curva |circunferencia |elipse |parabola |parábola |hiperbola |hipérbola |grafica de )?", "", g["f"].strip(), flags=re.IGNORECASE), vector(g["p"])
    left, right = f.split("=") if f.count("=") == 1 else ("y", f)
    left = "y" if re.fullmatch(r"\s*[a-z]\(x\)\s*", left) else left
    f = f"{left}={right}"
    if len(p) != 2 or "z" in letters(f) or not {"x", "y"} >= set(letters(f)):
        return []
    left = left.strip()
    right = right.strip()
    whole = left if right == "0" else f"{left}-{right}" if re.fullmatch(r"[\w.²³]+", right) else f"{left}-({right})"
    return [Guess("multivar", {"calculo": "tangente_implicita", "expr": whole, "x": "x", "y": "y", "punto": p}, "Las rectas tangente y normal a una curva en uno de sus puntos")]


RULES = (
    (rf"(?:ecuacion(?:es)? de )?(?:las? )?(?:rectas? )?(?:tangente|normal)(?: y (?:la )?(?:normal|tangente))?\s+(?:a |de |en )?(?P<f>[^\[\]]+?)\s*,?\s+(?:en|por)\s+(?:el punto )?(?P<p>{VEC})", _tangent_at),
    (rf"{_CALC}curvatura\s+(?:de |del )?(?:la curva |la helice )?(?:r\s*(?:\(t\))?\s*=\s*)?(?P<r>{VEC})(?:{_AT})?", _curvature),
    (rf"{_CALC}(?:radio de |centro de )?curvatura\s+(?:de |del )?{CURVE}(?P<f>[^=]*?(?:y\s*=\s*)?[^=]+?){_AT}", _curvature),
    (rf"{_CALC}(?:centro de (?:masas?|gravedad)|centroide|baricentro)\s+(?:de |del )?(?:la region |el area |la placa )?(?:entre |bajo )?{CURVE}(?P<f>.+?)(?:\s+(?:y|e)\s+(?P<g>[^\[\]]*[a-z][^\[\]]*?))?{_FROM}", _centroid),
    (rf"{_CALC}(?:centro de (?:masas?|gravedad)|centroide|baricentro)\s+(?:de |del )?(?:la region |el area |la placa |el recinto )?(?:que encierran |encerrad[ao] (?:entre|por) |limitad[ao] (?:entre|por) |entre )(?:las curvas )?{CURVE}(?:y\s*=\s*)?(?P<f>[^=]+?)\s+(?:y|e)\s+{CURVE}(?:y\s*=\s*)?(?P<g>[^=]+)", _centroid_between),
    (rf"{_CALC}(?P<what>rango|recorrido|imagen|dominio(?: y recorrido)?|asintotas?(?: (?:oblicuas?|verticales|vertical|horizontales|horizontal))?|(?:puntos? de )?inflexion|concavidad|convexidad|curvatura|monotonia|crecimiento(?: y (?:el )?decrecimiento)?|intervalos de \w+(?: y \w+)?|(?:puntos? de )?cortes?(?: con los ejes)?|simetria|paridad)\s+(?:de |del )?{CURVE}(?P<f>[^\[\]]+)", _part),
    (rf"{_CALC}trabajo\s+(?:de |realizado por |que hace )?(?:la fuerza |el campo |el campo de fuerzas )?(?:[fF]\s*=\s*)?(?P<F>{VEC})\s*,?\s+(?:de|desde|al ir de|entre)\s+(?P<a>{VEC})\s*(?:a|hasta|y)\s*(?P<b>{VEC})", _work),
    (rf"{_CALC}(?:integral de linea|circulacion|trabajo)\s+(?:de |del campo )?(?:[fF]\s*=\s*)?(?P<F>{VEC})\s+(?:por|en|a lo largo de|sobre|alrededor de)\s+(?:la )?circunferencia\s*(?:unidad|unitaria|(?:de )?radio\s+(?P<r>[^\s]+))", _around),
    (rf"(?:ecuacion (?:de )?)?(?:la )?recta\s+(?:que pasa )?(?:por )(?:el punto )?(?P<p>{VEC})\s*,?\s+(?:y )?(?:con |de |tiene )?pendiente\s*(?:=|de|es)?\s*(?P<m>[^\s]+)", _slope),
    (rf"(?:ecuacion (?:de )?)?(?:la )?recta\s+(?:de |con )pendiente\s*(?:=|de)?\s*(?P<m>[^\s]+)\s+(?:y )?(?:que pasa )?por\s+(?:el punto )?(?P<p>{VEC})", _slope),
    (rf"{_CALC}volumen del? (?:un )?tetraedro\s+(?:de |con )?(?:vertices )?(?P<ps>{VEC}(?:{AND}{VEC}){{3}})", _tetrahedron),
    (r"(?:la )?parte (?:real|imaginaria)(?: (?:y|e) (?:la )?(?:parte )?(?:real|imaginaria))?\s+(?:de |del numero )?(?P<f>[^=]+)", _parts),
    (r"(?:la )?(?:(?:serie|desarrollo) de )?laurent\s+(?:de )?(?P<f>.+?)(?:\s+(?:en|alrededor de|centrad[oa] en|en torno a)\s+(?:[a-z]\s*=\s*)?(?P<a>[^\s=]+))?", lambda g: [Guess("laurent", {"expr": body(g["f"]), "centro": g.get("a") or "0"}, "Un desarrollo de Laurent")]),
    (r"(?:el )?wronskiano\s+(?:de |entre )?(?P<f>.+)", _wronskian),
    (r"(?:cambio (?:de variable )?a? ?polares:?\s*)?(?:la )?integral(?: doble)?\s+(?:de )?(?P<f>.+?)\s+(?:en|sobre)\s+(?:el )?(?:circulo|disco)\s*(?:unidad|(?:de )?radio\s+(?P<r>[^\s]+))(?:\s+en polares)?", lambda g: _disc({"r": "1"} | g)),
    (rf"(?:el )?(?:polinomio de |desarrollo de )?taylor\s+(?:de )?(?:orden|grado)\s+(?:2|dos)\s+(?:de |para )?(?P<f>.+?)\s+en\s+(?:el punto )?(?P<p>{VEC})", _taylor_two),
    (r"(?:la )?derivada\s+(?:implicita )?de\s+(?P<y>[a-z])\s+(?:con )?respecto\s+(?:a|de)\s+(?P<x>[a-z])\s+(?:en|si|cuando|de|para)\s+(?P<f>[^=<>]+=[^=<>]+)", _implicit),
)

__all__ = ["RULES"]
