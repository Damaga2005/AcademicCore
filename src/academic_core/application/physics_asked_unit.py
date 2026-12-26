# SPDX-License-Identifier: MIT
"""La unidad en la que se pide la respuesta: «¿cuál es su velocidad en km/h?», «¿cuántos litros…?», «exprésalo en minutos»."""

from __future__ import annotations

import re

from academic_core.application.physics_desk import Row, _say
from academic_core.domain.circuits.physics.unidades import convertir

#: cómo se escribe (sin acentos) → la unidad. Las compuestas, delante.
_SAID = tuple((re.compile(rf"(?:{how})(?![\w/·²³^]| (?:por|cuadrad|cubic))"), unit) for how, unit in (
    (r"km/h|kilometros por hora", "km/h"), (r"m/s|metros por segundo", "m/s"), (r"cm/s|centimetros por segundo", "cm/s"), (r"rad/s|radianes por segundo", "rad/s"), (r"rpm|(?:vueltas|revoluciones) por minuto", "rpm"),
    (r"(?:vueltas|revoluciones) por segundo", "rev/s"), (r"cm³|cm3|centimetros cubicos", "cm³"), (r"dm³|dm3|decimetros cubicos", "dm³"), (r"m³|m3|metros cubicos", "m³"), (r"cm²|cm2|centimetros cuadrados", "cm²"),
    (r"mm²|mm2|milimetros cuadrados", "mm²"), (r"litros?|l", "L"), (r"mililitros|ml", "mL"), (r"mmhg|milimetros de mercurio", "mmHg"), (r"gramos|g", "g"), (r"miligramos|mg", "mg"), (r"kilos|kilogramos|kg", "kg"), (r"toneladas", "t"),
    (r"nanometros|nm", "nm"), (r"micrometros|micras|[µμ]m", "µm"), (r"(?:milimetros|mm)(?! de (?:mercurio|agua))", "mm"), (r"(?:centimetros|cm)(?! de (?:mercurio|agua))", "cm"), (r"kilometros|km", "km"), (r"(?:metros|m)(?! de (?:mercurio|agua))", "m"), (r"segundos|s", "s"), (r"minutos|min", "min"), (r"horas|h", "h"),
    (r"dias", "días"), (r"años", "años"), (r"atmosferas|atm", "atm"), (r"milibares|mbar", "mbar"), (r"bares|bar", "bar"), (r"kilopascales|kpa", "kPa"), (r"pascales|pa", "Pa"), (r"kilovatios[- ]?hora|kwh", "kWh"), (r"kilovatios|kw", "kW"), (r"vatios|w", "W"),
    (r"caballos(?: de vapor)?|cv", "CV"), (r"kilocalorias|kcal", "kcal"), (r"calorias|cal", "cal"), (r"kilojulios|kj", "kJ"), (r"julios|j", "J"), (r"electronvoltios|electron-?voltios|ev", "eV"), (r"miliamperios|ma", "mA"),
    (r"microculombios|[µμ]c", "µC"), (r"nanoculombios|nc", "nC"), (r"microfaradios|[µμ]f", "µF"), (r"kelvin", "K"), (r"kilonewtons?|kn", "kN"), (r"megahercios|mhz", "MHz"), (r"kilohercios|khz", "kHz")))
_FOLD = str.maketrans("áéíóúÁÉÍÓÚ", "aeiouaeiou")
_ORDER = re.compile(r"\?|\b(?:calcul|hall|determin|expres|obten|averigu)\w*", re.IGNORECASE)


def asked_unit(text: str) -> str:
    """La unidad que se pide, o "" si no se dice ninguna (o se dicen varias)."""
    said = text.translate(_FOLD).lower()
    found = set()
    for piece in re.split(r"(?<=[.;?])\s+|(?=¿)", said):
        if not _ORDER.search(piece):
            continue
        for m in re.finditer(r"\bcuant[ao]s |\b(?:en|a) (?!el\b|la\b|los\b|las\b|un)", piece):      # «en 5 s» lleva número: es un dato
            unit = next((u for how, u in _SAID if how.match(piece, m.end())), "")
            if unit and (len(unit) > 1 or unit == "L" or m[0].startswith("cuant") or re.match(r"[a-z]{3}", piece[m.end():])):
                found.add(unit)
        if not found and re.search(r"\bcuant[ao]s (?:pasan|pasaran|han pasado|transcurren|duran)\b", piece):      # «pasan 3 años en la nave; ¿cuántos pasan en la Tierra?»
            found |= {u for w, u in (("años", "años"), ("dias", "días"), ("horas", "h"), ("minutos", "min")) if re.search(rf"\d {w}\b", said)}
    return found.pop() if len(found) == 1 else ""


def in_unit(row: Row, unit: str) -> str:
    """El resultado escrito en esa unidad, o "" si no es de esa magnitud o ya lo está."""
    if not unit or row.value is None or not row.unit or row.unit == unit:
        return ""
    x = convertir(row.value, row.unit, unit)
    return "" if x is None else f"{_say(x)} {unit}"


__all__ = ["asked_unit", "in_unit"]
