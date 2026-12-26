# SPDX-License-Identifier: MIT
"""La energía de enlace de un núcleo del que se da la masa: «El núcleo de He-4 tiene una masa de 4,0015 u. ¿Energía de enlace por nucleón?».

El elemento dice cuántos protones hay, y el número que lleva al lado, cuántos nucleones. Si la masa es la del átomo, se le quitan los
electrones; si no se dice cuál de las dos es, se toma la del núcleo solo cuando el enunciado habla del núcleo.
"""

from __future__ import annotations

import re

from academic_core.application import physics_detect as D

OP, CASE = "calculadora_fisica_nuclear_i_particules", "defecto_masa"
#: símbolo, nombre y protones de los que salen en los problemas
_ELEMENTS = tuple((sym, name, int(z)) for sym, name, z in (row.split() for row in """H hidrogeno 1|He helio 2|Li litio 3|Be berilio 4|B boro 5|C carbono 6|N nitrogeno 7|O oxigeno 8|F fluor 9|Ne neon 10|Na sodio 11|Mg magnesio 12|Al aluminio 13|Si silicio 14|P fosforo 15|S azufre 16|Cl cloro 17|Ar argon 18|K potasio 19|Ca calcio 20|Cr cromo 24|Mn manganeso 25|Fe hierro 26|Co cobalto 27|Ni niquel 28|Cu cobre 29|Zn cinc 30|Kr cripton 36|Sr estroncio 38|Mo molibdeno 42|Tc tecnecio 43|Ag plata 47|I yodo 53|Xe xenon 54|Cs cesio 55|Ba bario 56|Au oro 79|Hg mercurio 80|Pb plomo 82|Bi bismuto 83|Po polonio 84|Rn radon 86|Ra radio 88|Th torio 90|U uranio 92|Pu plutonio 94|Am americio 95""".split("|")))
_HYDROGENS = {"deuterio": 2, "deuteron": 2, "tritio": 3}
_UP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")
_ELECTRON_U = 5.48579909065e-4
_ASKS = (("energia_enlace_por_nucleon_MeV", r"enlace[^.?]{0,20} por (?:cada )?nucleon"), ("defecto_masa_u", r"defecto (?:de masa|masico)"), ("energia_enlace_total_MeV", r"energia (?:total )?de enlace(?!(?: media)? por (?:cada )?nucleon)|energia de ligadura|se (?:libera|desprende)[^.?]{0,40}(?:form|un)"))
#: las masas de los sueltos, que se dan aparte y no son la del núcleo
_LOOSE = re.compile(r"(?:(?<=[,;y(] )(?:el |del? )?(?:proton|neutron|electron)(?:es)?|\bm\s?_?\s?\(?[pne]\)?|masas? del? (?:proton|neutron|electron)(?:es)?)\s*(?:=|es|de|:)*\s*\d+(?:[.,]\d+)?(?:\s?·\s?10\S+)?\s*(?:u|uma|kg)?\b")


def _which(text: str) -> set[tuple[int, int]]:
    """{(protones, nucleones)} de los núcleos que se nombran."""
    plain, found = D.fold(text), set()
    for sym, name, z in _ELEMENTS:
        for m in re.finditer(rf"(?<![A-Za-z]){sym}\s?[-–]\s?(\d{{1,3}})\b|(?<![\d.,A-Za-z])(\d{{1,3}}){sym}(?![A-Za-z])", text):
            found.add((z, int(m[1] or m[2])))
        for m in re.finditer(rf"\b{name}\s?[-–]?\s?(\d{{1,3}})\b(?![.,]\d)", plain):
            found.add((z, int(m[1])))
    return found | {(1, a) for w, a in _HYDROGENS.items() if re.search(rf"\b{w}\b", plain)}


def nucleus(text: str) -> D.Reading | None:
    said = re.sub(r"\s+", " ", D.fold(text))
    asked = sorted((m.start(), key) for key, how in _ASKS if (m := re.search(how, said)))
    if not asked or re.search(r"fision|fusion|reaccion|bombarde|desintegra|q de la|cuantos (?:kg|gramos)|kwh|potencia", said):
        return None
    marks = "⁰¹²³⁴⁵⁶⁷⁸⁹"
    raw = re.sub(rf"(?:([{marks}]+)\s?[₀-₉]+|[₀-₉]+\s?([{marks}]+))(?=[A-Z])", lambda m: m[1] or m[2], text)      # ⁴₂He: el de abajo son los protones
    which = {(z, a) for z, a in _which(raw.translate(_UP)) if a >= z}
    if len(which) != 1:
        return None
    (z, a), = which
    masses = {float(m[1].replace(",", ".")) for m in re.finditer(r"(\d+(?:[.,]\d+)?) ?(?:u|uma)\b", _LOOSE.sub(" ", said))}
    if len(masses) != 1 or not abs((mass := masses.pop()) - a) < 0.6 or re.search(r"\b(?:kg|g)\b", _LOOSE.sub(" ", said)):
        return None
    atom = bool(re.search(r"masa atomica|masa del (?:atomo|isotopo)|\batomo", said))
    if not atom and not re.search(r"nucle(?:o|ar)(?!n)", said):
        return None
    entry = {"modo": CASE, "Z_protones": z, "A_nucleones": a, "masa_nucleo_u": mass - z * _ELECTRON_U if atom else mass, "pide": ",".join(dict.fromkeys(k for _i, k in asked))}
    name = next(n for _s, n, k in _ELEMENTS if k == z)
    taken = (D.Taken("Z_protones", "Número de protones", f"{z}, porque es {name}", float(z)), D.Taken("A_nucleones", "Número másico", str(a), float(a), True),
             D.Taken("masa_nucleo_u", "Masa del núcleo", f"{mass:.10g} u".replace(".", ",") + (f", la del átomo, menos sus {z} electrones" if atom else ""), entry["masa_nucleo_u"], True))
    return D.Reading(OP, CASE, "la masa que le falta a un núcleo", entry, taken, (), ())


__all__ = ["nucleus"]
