# SPDX-License-Identifier: MIT
"""Proporciones de cada día (recetas, mapas, sombras, un depósito a medias, el mismo viaje a otra velocidad, ángulos proporcionales) y sucesos que se repiten (al menos un día, ninguna pieza)."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_daily_measures import _K, _L, _LONG, _N, _in, _v

_FEW = rf"(?:\d+|{'|'.join(w for w in _K if w not in ('un', 'una'))})"
_PARTS = {"un tercio": "1/3", "la mitad": "1/2", "un cuarto": "1/4", "un quinto": "1/5", "dos tercios": "2/3", "tres cuartos": "3/4", "la tercera parte": "1/3", "la cuarta parte": "1/4", "la quinta parte": "1/5", "el doble": "2", "el triple": "3"}


def _recipe(t: str) -> list[Guess]:
    """«Una receta para 4 personas lleva 300 g de harina. ¿Cuánta harina para 6?»"""
    m = re.fullmatch(rf"(?:una |la )?receta (?:de [a-zñ ]+ )?(?:para|de) ({_FEW}) (?:personas|raciones|comensales) (?:lleva|necesita|usa|pide|tiene) ({_N}) ?(g|gramos|kg|kilos|ml|cl|l|litros|huevos) ?(?:de ([a-zñ]+))?[.,;] cuant[oa]s? ?(?:([a-zñ]+) )?(?:hace falta |hacen falta |necesito |se necesita |se necesitan |lleva )?(?:(?:de )?([a-zñ]+) )?para ({_FEW})(?: personas| raciones| comensales)?", t)
    if not m or not {x for x in (m[5], m[6]) if x} <= {m[4], m[3], "gramos", "litros", "kilos"} - {None}:
        return []
    return [Guess("evaluar", f"{_v(m[2])}/{_v(m[1])}*{_v(m[7])}", f"Lo de una persona, por las que son; en {m[3]}")]


def _map(t: str) -> list[Guess]:
    """«Un mapa a escala 1:50000. ¿Cuántos km son 4 cm?»"""
    m = re.fullmatch(rf"(?:en )?(?:un |el )?(?:mapa|plano) (?:a |de |con |tiene (?:una )?|esta a )?escala (?:de )?1 ?[:/] ?([\d. ]+)[.,;] (?:cuant[oa]s ({_L}) (?:reales |en la realidad )?(?:son|representan|equivalen a)|(?:cuanto|que distancia(?: real)?) (?:son|representan|es)) ({_N}) ?({_L})(?: (?:en el|del) (?:mapa|plano))?", t)
    if not m:
        return []
    scale, to = re.sub(r"[. ]", "", m[1]), {"kilometros": "km", "metros": "m", "metro": "m"}.get(m[2] or "km", m[2] or "km")
    f = Fraction(_LONG[m[4]], _LONG[to])
    return [Guess("evaluar", f"{_v(m[3])}*{scale}*{f.numerator}/{f.denominator}", f"Lo del mapa por la escala; en {to}")]


def _shadow(t: str) -> list[Guess]:
    """«Un árbol da una sombra de 6 m y un palo de 1 m da una sombra de 1,5 m. ¿Cuánto mide el árbol?»"""
    gives = r"(?:da|proyecta|hace|tiene) (?:una )?sombra de"
    m = re.fullmatch(rf"(?:un |una |el |la )(?P<w>[a-zñ]+) {gives} (?P<s>{_N}) ?(?P<su>{_L})(?:,? y (?:a la vez |en ese (?:mismo )?momento |a la misma hora )?|,? (?:mientras|cuando) (?:que )?)(?:un |una |el |la )[a-zñ]+ de (?P<h>{_N}) ?(?P<hu>{_L})(?: de alt[oa]| de altura)? {gives} (?P<r>{_N}) ?(?P<ru>{_L})[.,;] (?:cuanto mide|que altura tiene|cual es la altura del?|que alto tiene|como de alto es) ?(?:el |la )?(?P<q>[a-zñ]+)", t)
    if not m or m["q"] != m["w"] or not Fraction(_v(m["r"])):
        return []
    to = m["hu"]
    return [Guess("evaluar", f"{_v(m['h'])}*({_in(m['s'], m['su'], to)})/({_in(m['r'], m['ru'], to)})", f"A la misma hora, alturas y sombras son proporcionales; en {to}")]


def _tank(t: str) -> list[Guess]:
    """«Un depósito está lleno hasta 2/3 y caben 90 litros. ¿Cuántos litros tiene?»"""
    part = rf"(?:hasta )?(?:los |las |el |la )?(\d+/\d+|{'|'.join(_PARTS)})(?: de su capacidad| partes)?"
    m = re.fullmatch(rf"(?:un |el )?(?:deposito|bidon|tanque|estanque)(?: que)? (?:esta lleno|esta|tiene lleno|lleno) (?:a )?{part},? (?:y (?:en total )?(?:le )?caben|y su capacidad es de|y tiene una capacidad de) ({_N}) ?(?:litros|l|m³)(?: en total)?[.,;] cuant[oa]s (?:litros|l|m³)(?: de [a-zñ]+)? (?:tiene|hay|contiene|(faltan|caben|hacen falta)(?: para llenarlo)?)", t)
    if not m:
        return []
    p = _PARTS.get(m[1], m[1])
    if Fraction(p) > 1:
        return []
    return [Guess("evaluar", f"{_v(m[2])}*({'1 - ' if m[3] else ''}{p})", "La parte que falta de la capacidad" if m[3] else "La parte llena de la capacidad")]


def _same_trip(t: str) -> list[Guess]:
    """«Un tren tarda 3 horas a 80 km/h. ¿Cuánto tardaría a 120 km/h?»: el mismo camino."""
    speed = rf"({_N}) ?(?:km/h|m/s)"
    m = re.fullmatch(rf"(?:un |una |el |la )?[a-zñ]+ (?:tarda|ha tardado|tardo) ({_N}|{'|'.join(_K)}) ?(h|horas?|min|minutos|dias)(?: en (?:un |hacer (?:un |el )|llegar)[a-zñ ]*)? (?:a|yendo a|si va a|a una velocidad de) {speed}[.,;] cuanto (?:tiempo )?(?:tardaria|tardara|tarda)(?: (?:si va|si fuera|yendo))? a {speed}", t)
    if not m or t.count("km/h") not in (0, 2) or not Fraction(_v(m[4])):
        return []
    return [Guess("evaluar", f"{_v(m[1])}*{_v(m[3])}/{_v(m[4])}", f"El mismo camino: a más velocidad, menos tiempo; en {m[2]}")]


def _angles(t: str) -> list[Guess]:
    """«Los ángulos de un triángulo son proporcionales a 1, 2 y 3. ¿Cuánto miden?»"""
    m = re.fullmatch(rf"los angulos de un (triangulo|cuadrilatero) (?:son|estan) (?:directamente )?(?:proporcionales a|en (?:la )?(?:proporcion|razon)) ((?:{_N}(?:, | y |:)?)+)[.,;] (?:cuanto (?:miden|mide cada uno|valen)|(?:halla|calcula)(?:los| los angulos| cada angulo)|cuales son)", t)
    if not m:
        return []
    parts = re.findall(_N, m[2])
    if len(parts) != (3 if m[1] == "triangulo" else 4):
        return []
    return [Guess("porcentajes", {"calculo": "reparto", "total": "180" if m[1] == "triangulo" else "360", "partes": [_v(p) for p in parts], "inverso": False}, "Los ángulos suman " + ("180°" if m[1] == "triangulo" else "360°") + ", y se reparten según esos números")]


def _greetings(t: str) -> list[Guess]:
    """«¿Cuántos apretones de manos hay si 8 personas se saludan entre sí?»"""
    how = r"(?:apretones de manos|saludos|abrazos)"
    m = re.fullmatch(rf"cuantos {how} (?:hay|se dan|habra|se daran) (?:si|cuando|entre) ({_FEW}) (?:personas|amigos|invitados)(?: que)?(?: (?:se (?:saludan|dan la mano|abrazan))(?: (?:todas |todos )?entre (?:si|ellas|ellos)| todos con todos| una vez)?)?", t) or \
        re.fullmatch(rf"({_FEW}) (?:personas|amigos|invitados) se (?:saludan|dan la mano|abrazan)(?: (?:todas |todos )?entre (?:si|ellas|ellos)| todos con todos)[.,;] cuantos {how} (?:hay|se dan|son)", t)
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "combinaciones", "n": int(_v(m[1])), "k": 2}, "Cada saludo es una pareja, sin orden")] if m else []


def _missing_one(t: str) -> list[Guess]:
    """«La media de 5 números es 8. Si cuatro son 6, 7, 9 y 10, ¿cuál es el quinto?»"""
    m = re.fullmatch(rf"la media de ({_FEW}) (?:numeros|notas|datos|examenes) es (?:de )?({_N})[.,;] (?:si )?({_FEW}) (?:de ellos |de ellas )?(?:son|valen) ((?:{_N}(?:, | y )?)+)[.,;] (?:cual es|cuanto vale|calcula|halla) (?:el|la) (?:otr[oa]|que falta|ultim[oa]|quint[oa]|cuart[oa]|tercer[oa]?|sext[oa])(?: (?:numero|nota|dato))?", t)
    if not m:
        return []
    known = re.findall(_N, m[4])
    if len(known) != int(_v(m[3])) or len(known) + 1 != int(_v(m[1])):
        return []
    return [Guess("evaluar", f"{_v(m[1])}*{_v(m[2])} - ({' + '.join(map(_v, known))})", "Lo que suman todos, n·media, menos los que se saben")]


def _halving(t: str) -> list[Guess]:
    """«Una cantidad se reduce a la mitad cada 5 años. ¿Cuánto queda de 80 g a los 20 años?»"""
    unit = r"(segundos|minutos|horas|dias|semanas|meses|anos)"
    m = re.fullmatch(rf"(?:una |la )?(?:cantidad|sustancia|muestra|poblacion|masa)(?: (?:de|radiactiva)[a-zñ ]*)? se (?:reduce|queda) (?:a|en) la mitad cada ({_N}) {unit}[.,;] (?:cuanto|cuantos gramos) queda(?:n|ra|ran)? de ({_N}) ?(g|gramos|kg|mg)? ?(?:a los|al cabo de|despues de|en) ({_N}) {unit}", t)
    if not m or m[2] != m[6] or not Fraction(_v(m[1])):
        return []
    return [Guess("evaluar", f"{_v(m[3])}*(1/2)^({_v(m[5])}/{_v(m[1])})", "La mitad, tantas veces como cabe el plazo" + (f"; en {m[4]}" if m[4] else ""))]


def _again_and_again(t: str) -> list[Guess]:
    """«La probabilidad de lluvia es 0,3 cada día: que llueva al menos un día de tres» y «falla el 2 %; en 100, que no falle ninguna»: las veces, independientes."""
    chance = r"(?P<p>\d+(?:[.,]\d+)?)(?P<pc> ?(?:%|por ciento))?"
    ask = r"(?:cual es |calcula |halla |que )?(?:la )?probabilidad (?:hay )?(?:de )?que"
    m = re.fullmatch(rf"la probabilidad de (?:lluvia|que llueva)(?: (?:cada dia|un dia(?: cualquiera)?|en un dia))? es (?:de |del )?{chance}(?: cada dia)?[.,;] {ask} (?P<no>no )?llueva (?P<some>al menos un dia|algun dia|ningun dia|todos los dias|los (?:dos|tres|cuatro|cinco) dias)(?: (?:de|en|de los) (?:los )?(?P<n>{_FEW})(?: dias)?)?", t) or \
        re.fullmatch(rf"(?:una |la )(?:maquina|fabrica) (?:falla|estropea|hace defectuos[oa]s|produce defectuosas?) (?:el|un) {chance} de las piezas[.,;] (?:si se (?:cogen|toman) |en |de |entre )(?P<n>{_FEW})(?: piezas)?[.,;]? {ask} (?P<no>no )?(?:falle|haya|salga|sea defectuosa) (?P<some>ninguna|alguna|al menos una)(?: defectuosa)?", t)
    if not m:
        return []
    some, no = m["some"], bool(m["no"])
    every = re.fullmatch(r"los (\w+) dias", some)
    n = int(_v(m["n"])) if m["n"] else int(_v(every[1])) if every else 0
    p = Fraction(_v(m["p"])) / (100 if m["pc"] else 1)
    if not n or not 0 < p < 1 or not m["pc"] and "." not in _v(m["p"]):
        return []
    good = f"{p.numerator}/{p.denominator}"
    if some.startswith("ning") and (no or "ningun dia" in some):
        return [Guess("evaluar", f"(1 - {good})^{n}", "Que no pase ninguna de las veces, si no dependen unas de otras")]
    if some.startswith(("al menos", "algun")) and not no:
        return [Guess("evaluar", f"1 - (1 - {good})^{n}", "Lo contrario de que no pase nunca, si las veces no dependen unas de otras")]
    if (every or some.startswith("todos")) and not no:
        return [Guess("evaluar", f"({good})^{n}", "Que pase todas las veces, si no dependen unas de otras")]
    return []


def _parts_of_a_number(t: str) -> list[Guess]:
    """«Un tercio de un número más su mitad es 25. ¿Qué número es?»"""
    piece = "|".join(_PARTS)
    m = re.fullmatch(rf"({piece}) de un numero (mas|menos) (?:su |{'(?:la |el )?'})?((?:{piece}|mitad|tercio|cuarto|quinto|tercera parte|cuarta parte|quinta parte|doble|triple))(?: del mismo)? (?:es|da|son|vale)(?: igual a)? ({_N})[.,;] (?:que numero es|cual es (?:el|ese) numero|cuanto vale(?: el numero)?)", t)
    if not m:
        return []
    second = _PARTS.get(m[3]) or {"mitad": "1/2", "tercio": "1/3", "cuarto": "1/4", "quinto": "1/5", "tercera parte": "1/3", "cuarta parte": "1/4", "quinta parte": "1/5", "doble": "2", "triple": "3"}[m[3]]
    return [Guess("resolver", f"({_PARTS[m[1]]})*x {'+' if m[2] == 'mas' else '-'} ({second})*x = {_v(m[4])}", "Una ecuación: x es el número que se busca")]


_READERS = (_recipe, _map, _shadow, _tank, _same_trip, _angles, _greetings, _missing_one, _halving, _again_and_again, _parts_of_a_number)


def proportions(text: str) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r"\s*[?!] *", ". ", t).replace("¿", "").replace("  ", " ")
    if len(t) > 300:
        return []
    for read in _READERS:
        if out := read(t):
            return out
    return []


__all__ = ["proportions"]
