# SPDX-License-Identifier: MIT
"""Física de una fórmula: «energía cinética de 2 kg a 10 m/s», «fuerza para acelerar 5 kg a 3 m/s²», «un cuerpo cae desde 20 m, ¿cuánto tarda?».

Las cantidades se reconocen por su unidad y se pasan a metros, kilos y segundos con su factor exacto. Solo se contesta si están
justo las que pide la fórmula y no queda ninguna palabra sin entender.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import num

_G = "9.8"
_UNIT = {"kg": ("M", 1), "g": ("M", Fraction(1, 1000)), "gramos": ("M", Fraction(1, 1000)), "kilos": ("M", 1), "toneladas": ("M", 1000), "t": ("M", 1000),
         "m/s2": ("A", 1), "km/h": ("V", Fraction(5, 18)), "m/s": ("V", 1), "km": ("L", 1000), "m": ("L", 1), "metros": ("L", 1), "cm": ("L", Fraction(1, 100)), "mm": ("L", Fraction(1, 1000)),
         "s": ("T", 1), "segundos": ("T", 1), "min": ("T", 60), "minutos": ("T", 60), "h": ("T", 3600), "horas": ("T", 3600), "n": ("F", 1), "newtons": ("F", 1), "kn": ("F", 1000),
         "j": ("E", 1), "julios": ("E", 1), "kj": ("E", 1000), "m2": ("S", 1), "cm2": ("S", Fraction(1, 10**4)), "m3": ("O", 1), "cm3": ("O", Fraction(1, 10**6)), "l": ("O", Fraction(1, 1000)), "litros": ("O", Fraction(1, 1000)), "n/m": ("K", 1)}
_QUANTITY = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s*(" + "|".join(sorted(_UNIT, key=len, reverse=True)) + r")(?![\w/])")
#: lo que se pide; las magnitudes que hacen falta; la cuenta; la unidad y de dónde sale
_ASKS = (
    (r"energia cinetica", "MV", "1/2*{M}*{V}^2", "En julios: E = ½·m·v²"),
    (r"energia potencial(?: gravitatoria)?", "LM", f"{{M}}*{_G}*{{L}}", "En julios: E = m·g·h, con g = 9,8 m/s²"),
    (r"(?:cantidad de movimiento|momento lineal)", "MV", "{M}*{V}", "En kg·m/s: p = m·v"),
    (r"fuerza (?:necesaria )?para acelerar|que fuerza (?:hace falta|se necesita|hay que hacer) para acelerar|fuerza", "AM", "{M}*{A}", "En newtons: F = m·a"),
    (r"(?:que |la )?aceleracion", "FM", "{F}/{M}", "En m/s²: a = F/m"),
    (r"(?:que |la )?aceleracion(?: media)?", "TV", "{V}/{T}", "En m/s²: a = v/t, saliendo parado"),
    (r"(?:cuanto pesa|peso|que peso tiene)", "M", f"{{M}}*{_G}", "En newtons: P = m·g, con g = 9,8 m/s²"),
    (r"(?:trabajo|energia(?: potencial)?(?: elastica)?)(?= .*muelle)", "KL", "1/2*{K}*{L}^2", "En julios: W = ½·k·x², desde que el muelle está sin estirar"),
    (r"trabajo", "FL", "{F}*{L}", "En julios: W = F·d, con la fuerza en la dirección en que se mueve"),
    (r"potencia", "ET", "{E}/{T}", "En vatios: P = W/t"),
    (r"presion", "FS", "{F}/{S}", "En pascales: p = F/S"),
    (r"densidad", "MO", "{M}/{O}", "En kg/m³: ρ = m/V"),
    (r"(?:periodo|cuanto tarda en oscilar)(?: de oscilacion)?(?= .*pendulo)", "L", f"2*pi*sqrt({{L}}/{_G})", "En segundos: T = 2π·√(L/g), para oscilaciones pequeñas y con g = 9,8 m/s²"),
    (r"periodo(?: de oscilacion)?(?= .*muelle)", "KM", "2*pi*sqrt({M}/{K})", "En segundos: T = 2π·√(m/k)"),
    (r"(?:que |la |cuanta )?(?:distancia|espacio)(?: que)?(?: ha)? recorr(?:e|ido|era)", "ATV", "{V}*{T} + 1/2*{A}*{T}^2", "En metros: x = v₀·t + ½·a·t²"),
    (r"(?:que |la |cual es la |con que )?velocidad(?: final| lleva| tiene| tendra| alcanza)+", "ATV", "{V} + {A}*{T}", "En m/s: v = v₀ + a·t"),
    (r"(?:que |la |hasta que |cual es la )?altura maxima(?: alcanza)?", "V", f"{{V}}^2/(2*{_G})", "En metros: h = v²/(2g), sin aire y con g = 9,8 m/s²"),
    (r"(?:cae|cayendo|se deja caer|se suelta)(?=.*(?:cuanto (?:tiempo )?tarda|que tiempo tarda))", "L", f"sqrt(2*{{L}}/{_G})", "En segundos: t = √(2h/g), saliendo parado, sin aire y con g = 9,8 m/s²"),
    (r"(?:cae|cayendo|se deja caer|se suelta)(?=.*(?:que velocidad|con que velocidad))", "L", f"sqrt(2*{_G}*{{L}})", "En m/s: v = √(2·g·h), saliendo parado, sin aire y con g = 9,8 m/s²"),
)
_OTHER = re.compile(r"\b(?:sale|parte|inicial|constante|acelera|aceleracion|movil|tren|recorre|hacia arriba|lanza|lanzada|lanzado|verticalmente|cabo|segundos|como|maxima|alcanza|un[oa]?|para|estirar|comprimir|estirarlo|comprimirlo|longitud|constante|k(?= ?=)|el|la|los|las|de|del|a|al|en|con|desde|por|que|se|es|si|tiene|y|calcula|halla|cual|cuanto|cuanta|tiempo|tarda|suelo|llega|llegar|toca|tocar|velocidad|impacta|cuerpo|objeto|piedra|pelota|bola|coche|moto|persona|caja|bloque|altura|"
                    r"masa|va|mueve|movil|pendulo|simple|longitud|largo|muelle|constante|mide|pesa|aplicar|aplica|sobre|para|fuerza|hace|realiza|realizado|lo|mueve|ocupa|superficie|volumen|como|alcanza|pasa|parado|reposo|partiendo|mover|recorre|recorrer|metros|durante|una)\b")


def physics(raw: str, clean) -> list[Guess]:  # noqa: ARG001 - la misma forma que las otras lecturas del texto original
    t = re.sub(r"\s+", " ", plain(raw).replace("²", "2").replace("³", "3").replace("^", "")).strip()
    found = list(_QUANTITY.finditer(t))
    if not found or len(found) > 3:
        return []
    values = {_UNIT[m[2]][0]: (num(m[1]), Fraction(_UNIT[m[2]][1])) for m in found}
    if len(values) != len(found):
        return []
    rest = _QUANTITY.sub(" ", t)
    for ask, needs, formula, why in _ASKS:
        m = re.search(rf"\b(?:{ask})\b", rest)
        if not m or "".join(sorted(values)) != "".join(sorted(needs)):
            continue
        left = _OTHER.sub(" ", rest[:m.start()] + " " + rest[m.end():])
        if re.search(r"\w", left):
            continue
        said = {k: v if f == 1 else f"({v}*{f})" for k, (v, f) in values.items()}
        return [Guess("simplificar" if "pi" in formula or "sqrt" in formula else "evaluar", formula.format(**said), why)]
    return []


__all__ = ["physics"]
