# SPDX-License-Identifier: MIT
"""Complejos con letras, como en un examen: «halla a para que (2 + ai)/(1 − i) sea real», «|a + bi|», «calcula x e y para que (x + yi)(2 − i) = 5»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_HALLA = r"(?:hall(?:a|ar|e|ad)|calcul(?:a|ar|e)|determin(?:a|ar|e)|encuentr(?:a|e)|obten(?:er|ga)?|busca|que|cuanto)"
_VALOR = r"(?:(?:el|los|que|cuales?|cuanto)?\s*valor(?:es)?\s+(?:reales?\s+)?(?:del?\s+)?(?:parametro\s+|numero\s+(?:real\s+)?)?|cuanto\s+(?:tiene que |debe )?valer?\s+)?"
_PARA = r"\s*(?:,?\s*(?:real(?:es)?\s*,?\s*)?(?:para que|tal(?:es)? que|de (?:modo|forma|manera) que|si|sabiendo que))\s+"
_ARTICULO = r"(?:(?:el |la |sea |al )?(?:numero |cociente |producto |expresion |resultado (?:de )?)*(?:complejo )?(?:de )?(?:z\s*=\s*)?)?"
_ES = r"\s*,?\s*(?:sea|es|resulte|de)\s+"


def _con_i(t: str) -> str:
    """bi, 2i, i: la i pegada a un número o a una letra es la unidad imaginaria."""
    return re.sub(r"\s+", " ", re.sub(r"(?<![a-zA-Z])(\d+|[a-hj-oq-z])\s*i(?![a-zA-Z])", r"\1*i", t.replace("−", "-").replace("·", "*"))).strip(" ,.;")


def _formula(t: str) -> str | None:
    f = _con_i(t)
    return f if re.search(r"(?<![a-zA-Z])i(?![a-zA-Z])", f) and not re.search(r"[a-z]{2,}", plain(f)) else None


_ESCRITO = {"real": "real", "imaginario": "imaginario puro", "modulo": "de módulo", "igual": "igual a"}


def _condicion(clave: str):
    def build(g: dict) -> list[Guess]:
        f = _formula(g["f"])
        if f is None:
            return []
        letra = plain(g["v"])
        if letra == "i" or not re.search(rf"(?<![a-z]){letra}(?![a-z])", f):
            return []
        entry = {"z": f, "para_que": _ESCRITO[clave], "letra": letra}
        if clave == "modulo":
            entry["valor"] = g["k"].strip(" ,.")
        if clave == "igual":
            entry["valor"] = _con_i(g["w"])
            if re.search(r"[a-z]{2,}", plain(entry["valor"])):
                return []
        return [Guess("complejo", entry, "Se separan la parte real y la imaginaria")]
    return build


def _two(g: dict) -> list[Guess]:
    f, w = _con_i(g["f"]), _con_i(g["w"])
    if not re.search(r"(?<![a-zA-Z])i(?![a-zA-Z])", f + " " + w) or re.search(r"[a-z]{2,}", plain(f + " " + w)):
        return []
    seen = set(re.findall(r"(?<![a-z])[a-z](?![a-z])", plain(f + " " + w))) - {"i", "e"}
    if seen != {plain(g["u"]), plain(g["v"])}:
        return []
    return [Guess("complejo", {"z": f, "para_que": "igual a", "valor": w}, "Parte real con parte real, imaginaria con imaginaria")]


def _angle(g: dict) -> list[Guess]:
    f = _formula(g["f"])
    if not f or not set(re.findall(r"(?<![a-z])[a-z](?![a-z])", plain(f))) - {"i", "e"}:       # con números ya se lee en otra parte
        return []
    return [Guess("complejo", {"z": f, "forma": "polar" if g.get("m") else "argumento"}, "El argumento de un número complejo con letras")]


def _modulus(g: dict) -> list[Guess]:
    f = _formula(g["f"])
    return [Guess("complejo", {"z": f, "forma": "modulo"}, "El módulo de un número complejo con letras")] if f and set(re.findall(r"(?<![a-z])[a-z](?![a-z])", plain(f))) - {"i", "e"} else []


_V = r"(?P<v>[a-hj-z])"
RULES = (
    (rf"(?:{_HALLA}\s+)?{_VALOR}{_V}{_PARA}{_ARTICULO}(?P<f>.+?){_ES}(?:un )?(?:numero )?real(?: puro)?", _condicion("real")),
    (rf"(?:{_HALLA}\s+)?{_VALOR}{_V}{_PARA}{_ARTICULO}(?P<f>.+?){_ES}(?:un )?(?:numero )?(?:imaginario(?: puro)?|complejo imaginario puro)", _condicion("imaginario")),
    (rf"(?:{_HALLA}\s+)?{_VALOR}{_V}{_PARA}{_ARTICULO}(?P<f>.+?)\s+(?:tenga|tiene|sea de)\s+(?:por )?modulo\s+(?:igual a )?(?P<k>[^a-z]+|(?:sqrt|raiz)\([\d.,/ ]+\))", _condicion("modulo")),
    (rf"(?:{_HALLA}\s+)?{_VALOR}{_V}{_PARA}(?:el )?modulo de (?P<f>.+?)\s*(?:sea|es|valga|=)\s*(?:igual a )?(?P<k>[^a-z=]+)", _condicion("modulo")),
    (rf"(?:{_HALLA}\s+)?{_VALOR}{_V}{_PARA}\|(?P<f>[^|]+)\|\s*(?:=|sea|valga)\s*(?P<k>[^a-z=]+)", _condicion("modulo")),
    (rf"(?:{_HALLA}\s+)?{_VALOR}{_V}{_PARA}(?P<f>[^=]+)=(?P<w>[^=]+)", _condicion("igual")),
    (rf"(?:{_HALLA}\s+)?(?:(?:los )?(?:numeros|valores) (?:reales )?(?:de )?)?(?P<u>[a-hj-z]) (?:e|y) {_V}{_PARA}(?:se cumpla (?:que )?)?(?P<f>[^=]+)=(?P<w>[^=]+)", _two),
    (r"(?:hall(?:a|ar)|calcul(?:a|ar)|simplifica(?:r)?)?\s*(?:el )?(?:modulo (?:de |del )(?:numero )?(?:complejo )?(?P<f>[^|=]+))", _modulus),
    (r"(?:hall(?:a|ar)|calcul(?:a|ar))?\s*(?:el )?(?P<m>modulo y (?:el )?)?(?:argumento) (?:de |del )(?:numero )?(?:complejo )?(?P<f>[^|=]+)", _angle),
    (r"(?:pasa |convierte |escribe )?(?P<f>[^|=]+?) (?:a|en) (?P<m>forma polar|polar(?:es)?)", _angle),
    (r"(?P<m>forma polar) (?:de |del )(?:numero )?(?:complejo )?(?P<f>[^|=]+)", _angle),
    (r"(?:hall(?:a|ar)|calcul(?:a|ar)|simplifica(?:r)?)?\s*(?:\|(?P<f>[^|=]+)\|)", _modulus),
)

__all__ = ["RULES"]
