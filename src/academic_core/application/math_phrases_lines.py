# SPDX-License-Identifier: MIT
"""Rectas del espacio en palabras: «posición relativa de la recta que pasa por (1, 2, −5) y (2, 4, −11) y la recta x − 2y + 3z = 3, x − y = 0»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, vector
from academic_core.domain.circuits.mathlab import geometria_analitica, rectas_del_espacio
from academic_core.errors import AcademicCoreError

_BEFORE = re.compile(r"(?:(?:de|del|entre|que|forman?|las|los|el|la|sus?|rectas?|planos?|puntos?|a|al|y|e|esta|dada|dado|definida|determinada|por|cortes?|interseccion|ecuacion(?:es)?|parametricas?|pasa|une|con)\b\s*|[:,]\s*)+")
_NAME = re.compile(r"(?:[rstπ]\d?|pi)\s*(?:≡|:|=(?=\s*\())\s*")


def _clean(text: str) -> tuple[str, str]:
    """(las palabras de delante, lo que queda)."""
    text = text.strip(" ,;.")
    m = _BEFORE.match(plain(text))
    words = plain(text)[:m.end()] if m else ""
    rest = text[len(words):]
    return words, _NAME.sub("", rest, count=1) if _NAME.match(rest) else rest


def _what(text: str) -> tuple[str, object] | None:
    """("recta" | "plano" | "punto", lo escrito); None si no es nada de eso."""
    words, rest = _clean(text)
    if re.fullmatch(r"origen(?: de coordenadas)?", plain(rest).strip()):
        return "punto", [0, 0, 0]
    if re.fullmatch(r"(?:[A-Z]\s*)?\([^()=]+,[^()=]+,[^()=]+\)", rest) and "recta" not in words and ("punto" in words or not re.search(r"(?<![a-z])[e-zλμ](?![a-z])", rest)):
        return ("punto", [int(c) if re.fullmatch(r"-?\d+", c.strip()) else c.strip() for c in rest[rest.index("(") + 1:-1].split(",")])
    try:
        rectas_del_espacio.lee(rest)
        return "recta", rest
    except (AcademicCoreError, ValueError, IndexError):
        pass
    if "recta" in words or rest.count("=") != 1:
        return None
    try:
        geometria_analitica.ecuacion(rest, 3)
        return ("plano", rest) if re.search(r"z", rest) or "plano" in words else None
    except (AcademicCoreError, ValueError):
        return None


def _two(g: dict) -> list[Guess]:
    text = g["t"]
    low = plain(text)
    if len(low) != len(text):
        text = low
    for m in re.finditer(r"\s+(?:y|e|a|al|con|sobre|respecto (?:a|de|del?))\s+|\s*[;,]\s*", text):
        one, two = _what(text[:m.start()]), _what(text[m.end():])
        kinds = {k[0]: k[1] for k in (one, two) if k}
        if not one or not two or "recta" not in kinds:
            continue
        if one[0] == two[0]:
            return [Guess("geometria", {"calculo": "rectas_espacio", "recta": one[1], "recta2": two[1]}, "Dos rectas del espacio: posición, distancia y ángulo")]
        if "plano" in kinds:
            return [Guess("geometria", {"calculo": "recta_plano", "recta": kinds["recta"], "plano": kinds["plano"]}, "Una recta y un plano: posición, corte y ángulo")]
        return [Guess("geometria", {"calculo": "punto_recta_espacio", "P": kinds["punto"], "recta": kinds["recta"]}, "Un punto y una recta del espacio: distancia, proyección y planos")]
    return []


_ASKS = re.compile(r"(?P<inside>(?:que )?(?:conten[a-z]+|contien[ea])(?: (?:a|al))?|contenid[ao] en)|(?P<point>pas[ae] por|por)|(?P<cross>cort[ae] (?:perpendicularmente|ortogonalmente|en perpendicular)(?: (?:a|al))?)|(?P<perp>(?:es |sea )?(?:perpendicular|ortogonal)(?:es)? (?:al?|con))|(?P<par>(?:es |sea )?paralel[oa] al?)")


def _each(piece: str) -> list[str]:
    """«la recta r y la recta s», «las rectas r y s»: cada una por su lado."""
    for m in re.finditer(r"\s+(?:y|e)\s+", piece):
        if all((w := _what(p)) and w[0] != "punto" or "vector" in p for p in (piece[:m.start()], piece[m.end():])):
            return [piece[:m.start()], piece[m.end():]]
    return [piece]


def _nearest(g: dict) -> list[Guess]:
    return _two({"t": f"{g['p']} y la recta {g['r']}"})


def _built(g: dict) -> list[Guess]:
    """«el plano que contiene a r y es paralelo a s», «la recta que pasa por P y es perpendicular a π»."""
    text, low = g["t"], plain(g["t"])
    if len(low) != len(text):
        text = low
    marks = list(_ASKS.finditer(low))
    if not marks or re.sub(r"\b(?:que|y|e|es|sea|la|el)\b", " ", low[:marks[0].start()]).strip(" ,"):
        return []
    entry: dict[str, object] = {"calculo": "construye", "que": plain(g["what"])}
    line = entry["que"] == "recta"
    for i, m in enumerate(marks):
        piece = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        piece = re.sub(r"(?:\s*(?:,|\by\b|\be\b|\bque\b|\bes\b|\bsea\b|\btambien\b|\bademas\b))+\s*$", "", piece).strip(" ,.;")
        key = {"inside": "contenida" if "contenid" in m[0] else "contiene", "point": "pasa", "cross": "corta", "perp": "perpendicular", "par": "paralelo"}[m.lastgroup]
        if key == "contiene" and re.fullmatch(r"(?:al? |los |el )*(?:puntos? )?(?:[A-Z]\s*=?\s*)?\([^()=]*\)(?:\s*(?:,|y)\s*(?:[A-Z]\s*=?\s*)?\([^()=]*\))*", piece) and not re.search(r"[a-z]", piece.split("(", 1)[1].replace(" y ", "")):
            key = "pasa"
        if key == "pasa":
            points = [[int(c) if re.fullmatch(r"-?\d+", c.strip()) else c.strip() for c in p.split(",")] for p in re.findall(r"\(([^()=]+)\)", piece)]
            if re.search(r"\borigen\b", plain(piece)):
                points.append([0, 0, 0])
            left = re.sub(r"\([^()=]+\)|\b(?:el|los|puntos?|origen|de|coordenadas|y|e)\b|(?<![a-zA-Z])[A-Z]\s*=?", " ", piece)
            if not points or left.strip(" ,") or any(len(p) != 3 for p in points):
                return []
            entry.setdefault("pasa", []).extend(points)
            continue
        found = []
        for one in _each(piece):
            if key in ("perpendicular", "paralelo") and (v := re.fullmatch(r"(?:el |los )?(?:vector(?:es)? )(?:[a-z]\s*=\s*)?\(([^()]+)\)", plain(one).strip())):
                found.append([c.strip() for c in v[1].split(",")])
                continue
            what = _what(one)
            if what is None or what[0] == "punto":
                return []
            found.append(what[1])
        if key == "contiene" and line:
            return []
        entry.setdefault(key, []).extend(found)
    if not entry.get("pasa") and not entry.get("contiene"):
        return []
    return [Guess("geometria", entry, f"{'La recta' if line else 'El plano'} que cumple esas condiciones")]


def _mixed(g: dict) -> list[Guess]:
    vs = [vector(v) for v in re.findall(VEC, g["vs"])]
    if len(vs) != 3 or any(len(v) != 3 for v in vs):
        return []
    return [Guess("vectores", {"calculo": "mixto", "u": vs[0], "v": vs[1], "w": vs[2]}, "El producto mixto: el volumen, con signo, del paralelepípedo")]


def _parallelogram(g: dict) -> list[Guess]:
    vs = [vector(v) for v in re.findall(VEC, g["vs"])]
    return [Guess("vectores", {"calculo": "area_paralelogramo", "u": vs[0], "v": vs[1]}, "El área de un paralelogramo: el módulo del producto vectorial")] if len(vs) == 2 and all(len(v) == 3 for v in vs) else []


RULES = (
    (r"(?:(?:estudia|calcula|halla|determina|di|cual es|la|el|un|una)\s+)*(?:posicion(?: relativa)?|distancia|(?:coseno del? )?angulo|punto de corte|corte|interseccion|punto comun|perpendicular comun|proyeccion|simetrico|punto simetrico|punto mas cercano)\s+(?P<t>.+)", _two),
    (r"(?:(?:halla|calcula|determina|escribe|di)\s+)?(?:(?:la )?ecuacion (?:general |continua |parametricas? )?(?:de la|del?)\s+|las ecuaciones de la\s+|(?:la|el|un|una)\s+)*(?P<what>recta|plano)\s*,?\s+(?P<t>(?:que |perpendicular |paralel[oa] |por ).+)", _built),
    (r"(?:(?:halla|calcula|determina|di)\s+)?(?:el |que )?punto\s+(?:de |del? |que esta en )?(?:la )?recta\s+(?P<r>.+?)\s+(?:(?:que )?(?:esta |es )?(?:el )?mas (?:cercano|proximo|cerca)|a (?:menor|minima) distancia)\s+(?:al?|del?)\s+(?P<p>.+)", _nearest),
    (rf"(?:producto mixto|volumen del paralelepipedo)\s*(?:de |del? |con |formado por |determinado por |que forman |aristas )*(?:los vectores )?(?P<vs>{VEC}(?:\s*(?:,|;|y|e)?\s*{VEC}){{2}})", _mixed),
    (rf"area del? (?:un )?(?:paralelogramo|romboide)\s*(?:de |del? |con |formado por |determinado por |que forman |lados )*(?:los vectores )?(?P<vs>{VEC}\s*(?:,|;|y|e)?\s*{VEC})", _parallelogram),
)

__all__ = ["RULES"]