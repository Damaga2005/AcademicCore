# SPDX-License-Identifier: MIT
"""Las áreas como las escribe un examen: «área del recinto delimitado por la gráfica de y = x², el eje de abscisas y las rectas x = 1 y x = 3»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, body, letters, readable

_AXIS = r"(?:el )?eje (?:de (?:las )?)?(?:abscisas?|ox|x|horizontal)\b"
_LINE = r"(?:las? )?(?:rectas? )?(?:verticales )?(?:de ecuacion(?:es)? )?x\s*=\s*"
_END = r"[^\s,=]+(?:\s*[-+*/]\s*[^\s,=]+)*?"
#: las palabras que solo sitúan: «del recinto delimitado por la gráfica de la función»
_FILLER = r"(?:(?:de|del|la|el|las|los|un|una|entre|bajo|por|que|hay|encierran?|recinto|region|superficie|plano|plana|finita|acotad[oa]|delimitad[oa]|limitad[oa]|encerrad[oa]|comprendid[oa]|determinad[oa]|formad[oa]|graficas?|curvas?|funcion(?:es)?|parabolas?|rectas?)\s+)*"
_LIMITS = (
    rf"\s*,?\s*(?:entre|desde|(?<!graficas )(?<!curvas )(?<!funciones )(?<!parabolas )(?<!rectas )de|para x (?:entre|de|desde)|en (?:el )?(?:intervalo )?)\s*(?:los puntos )?(?:{_LINE})?[\[(]?(?P<a>{_END})\s*(?:,|\by\b|\be\b|\bhasta\b|\ba\b)\s*(?:{_LINE})?(?P<b>{_END})[\])]?\s*$",
    rf"\s*(?:,|\by\b|\be\b)?\s*(?:,\s*)?(?:y\s+)?(?:por\s+)?{_LINE}(?P<a>{_END})\s*(?:,|\by\b|\be\b)\s*(?:{_LINE})(?P<b>{_END})\s*$",
)


def _area(g: dict) -> list[Guess]:
    text = g["t"].strip(" .?¿")
    ends: tuple[str, str] | None = None
    for pattern in _LIMITS:
        if m := re.search(pattern, plain(text)):
            ends = text[m.start("a"):m.end("a")], text[m.start("b"):m.end("b")]
            if ends[1][-1:] in ("]", ")") and ends[1].count(")") + ends[1].count("]") > ends[1].count("(") + ends[1].count("["):      # «[0, 3]»: el corchete no es del 3
                ends = ends[0], ends[1][:-1]
            text = text[:m.start()]
            break
    one = None
    if ends is None and (m := re.search(rf"\s*(?:,|\by\b|\be\b)\s*(?:por )?{_LINE}(?P<b>{_END})\s*$", plain(text))):
        one, text = text[m.start("b"):m.end("b")], text[:m.start()]
    pieces = []
    for piece in re.split(r"\s*,\s*(?:(?:y|e)\s+)?|\s+(?:y|e)\s+(?!=)(?=\S)", text):
        low = plain(piece)
        if re.fullmatch(rf"(?:con |por )?{_AXIS}", low):
            pieces.append("0")
            continue
        piece = piece[re.match(_FILLER, low + " ").end():].strip() if low else ""
        if not piece:
            return []
        pieces.append(body(piece))
    curves = [p for p in pieces if p != "0"]
    if not 1 <= len(curves) <= 2 or len(pieces) > 2 or any("=" in c or not readable(c) or set(letters(c)) - {"x", *"abkmnλμαβ"} for c in curves):
        return []
    if one:
        if len(pieces) != 2 or set("".join(letters("".join(curves)))) - {"x"}:
            return []
        f, h = pieces if pieces[0] != "0" else pieces[::-1]
        return [Guess("aplicacion_integral", {"tipo": "area", "f": f, "g": h, "b": one}, "El área entre una curva y el eje, del corte a la recta" if h == "0" else "El área entre dos curvas, del corte a la recta")]
    if len(pieces) == 1 and not ends:                       # una curva sola no encierra nada
        return []
    entry: dict[str, object] = {"tipo": "area", "f": pieces[0], "g": pieces[1] if len(pieces) == 2 else "0"}
    if pieces[0] == "0":
        entry |= {"f": pieces[1], "g": "0"}
    why = "El área entre una curva y el eje" if entry["g"] == "0" else "El área entre dos curvas"
    if ends:
        return [Guess("aplicacion_integral", entry | {"a": ends[0], "b": ends[1]}, why)]
    return [Guess("aplicacion_integral", entry, f"{why}, entre los puntos donde se cortan")]


def _polar(g: dict) -> list[Guess]:
    """«área de la cardioide r = 1 + cos θ», «r² = 4·cos 2θ», entre dos ángulos o la curva entera."""
    f = re.sub(r"(?<![\w])([a-z])(?=\()", r"\1*", body(g["f"]))      # «a(1 + cos θ)»: aquí a no es una función
    x = next((v for v in ("θ", "φ", "t", "x") if v in letters(f)), "")
    if not x and letters(f) or not x and not g.get("a") and not re.search(r"polar", plain(g["all"])):
        return []
    if g.get("long"):
        if g.get("sq"):
            return []
        return [Guess("aplicacion_integral", {"tipo": "longitud_polar", "f": f, "var": x or "θ"} | ({"a": body(g["a"]), "b": body(g["b"])} if g.get("a") else {}), "Lo que mide una curva en polares")]
    entry = {"tipo": "area_polar_cuadrado" if g.get("sq") else "area_polar", "f": f, "var": x or "θ"}
    if g.get("a"):
        entry |= {"a": body(g["a"]), "b": body(g["b"])}
    return [Guess("aplicacion_integral", entry, "El área que encierra una curva en polares: la mitad de la integral de r²")]


def _petal(g: dict) -> list[Guess]:
    """Un pétalo de r = k·cos(nθ) o k·sen(nθ): entre dos ángulos seguidos donde r vale 0."""
    n = int(g["n"])
    if n < 2:
        return []
    ends = (f"-pi/{2 * n}", f"pi/{2 * n}") if plain(g["w"]) == "cos" else ("0", f"pi/{n}")
    v = g["v"]
    return [Guess("aplicacion_integral", {"tipo": "area_polar", "f": f"{g.get('k') or 1}*{'cos' if plain(g['w']) == 'cos' else 'sen'}({n}*{v})", "var": v, "a": ends[0], "b": ends[1]}, "Un pétalo va de un ángulo en que r vale 0 al siguiente")]


_POLAR = r"(?:(?:la |el |una? )?(?:curva|cardioide|rosa(?: de \w+ petalos)?|lemniscata|limacon|caracol|circunferencia|espiral|region|grafica|recinto)(?: polar| en polares| limitad[ao] por| de ecuacion)? (?:de |en polares )?)"
RULES = (
    (r"(?:(?:calcula|halla|determina) )?(?:el )?area (?:encerrada |limitada )?(?:de |por )(?:un(?: solo)?|cada|uno de los) (?:petalo|lazo|hoja)s? (?:de |de la )(?:la )?(?:rosa |curva )?(?:polar )?(?:de ecuacion )?r ?= ?(?P<k>\d+)? ?\*?·? ?(?P<w>cos|sen|sin) ?\(? ?(?P<n>\d) ?\*?·?(?P<v>[θφt])\)?", _petal),
    (rf"(?P<all>(?:(?:el )?area (?:encerrada |limitada |interior |que encierra |dentro )?|(?:la )?(?P<long>longitud|perimetro) )(?:por |a |de |del )?(?:arco de )?{_POLAR}*r(?P<sq> ?(?:²|\^2))?(?: ?\([θφtx]\))? ?= ?(?P<f>.+?)(?:,? (?:en|entre|desde|de|para) (?:[θφt] ?= ?)?(?P<a>[^\s,]+) (?:y|a|hasta) (?:[θφt] ?= ?)?(?P<b>[^\s,]+))?(?: en (?:coordenadas )?polares)?)", _polar),
    (r"(?:calcula |halla |encuentra |determina )?(?:el )?area\s+(?P<t>.+)", _area),)

__all__ = ["RULES"]
