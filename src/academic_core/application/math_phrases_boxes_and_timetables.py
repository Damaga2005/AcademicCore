# SPDX-License-Identifier: MIT
"""Cajas y depósitos (volumen, litros, superficie), la hipotenusa de un triángulo contado, y de qué hora a qué hora: cuánto dura y cuánto se recorre."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_daily_measures import _L, _N, _in, _v

_BOX = r"(?:una |un |el |la |cierta )?(?:piscina|deposito|acuario|caja|tanque|pecera|cisterna|aljibe|habitacion|ladrillo|prisma|ortoedro|contenedor|zanja|armario)(?: rectangular| de carton)?"
_SIDE = r"({n}) ?({u})?(?: de (?:largo|ancho|alto|fondo|profundidad|altura|longitud|anchura))?".format(n=_N, u=_L)
_SIZE = rf"{_SIDE}(?:, | por | x | × ){_SIDE}(?:, | por | x | × |,? y ){_SIDE}"
_VERB = r"(?:(?:calcul|hall|determin|encuentr|encontrar|obt|averigu|dime|di)\w* |cual es |que |cuanto (?:vale|mide|es) )?"
_WHAT = {"volumen": rf"{_VERB}(?:el |su )?volumen(?: tiene| ocupa)?", "litros": r"cuant[oa]s litros(?: de agua)? (?:caben|tiene|hacen falta para llenarl[oa]|se necesitan para llenarl[oa]|contiene)|(?:que|cual es su) capacidad(?: tiene)?(?: en litros)?",
         "superficie": rf"{_VERB}(?:el |la |su )?(?:area|superficie)(?: total)?(?: tiene)?", "diagonal": rf"{_VERB}(?:la |su )?diagonal(?: tiene| mide)?"}


def _box(t: str) -> list[Guess]:
    """«Una caja de 20 cm x 30 cm x 40 cm. ¿Qué volumen tiene?» y «¿Cuántos litros caben en un depósito de 2 m x 1 m x 50 cm?»"""
    for what, words in _WHAT.items():
        m = re.fullmatch(rf"{_BOX} (?:de|mide|tiene|que mide|con) {_SIZE}[.,;] (?:{words})(?: en (?:ella|el))?", t) or \
            re.fullmatch(rf"(?:{words})(?: en| de| del?)? {_BOX} (?:de|que mide|con) {_SIZE}", t)
        if not m:
            continue
        values, units = m.groups()[0:6:2], list(m.groups()[1:6:2])
        if units[2] is None or (any(u is None for u in units[:2]) and any(units[:2])):
            return []
        units = [u or units[2] for u in units]
        to = "dm" if what == "litros" else units[0]
        a, b, c = (f"({s})" if re.search(r"\D", s := _in(v, u, to)) else s for v, u in zip(values, units, strict=True))
        if what == "diagonal":
            return [Guess("simplificar", f"sqrt({a}^2 + {b}^2 + {c}^2)", f"La diagonal de una caja, por Pitágoras dos veces; en {to}")]
        if what == "superficie":
            return [Guess("evaluar", f"2*({a}*{b} + {a}*{c} + {b}*{c})", f"Las seis caras, iguales de dos en dos; en {to}²")]
        return [Guess("evaluar", f"{a}*{b}*{c}", "Con las medidas en decímetros, cada dm³ es un litro" if what == "litros" else f"Largo por ancho por alto; en {to}³")]
    return []


def _right_triangle(t: str) -> list[Guess]:
    """«La hipotenusa de un triángulo de catetos 3 cm y 4 cm»."""
    ask = rf"{_VERB}(?:la |su )?hipotenusa"
    legs = rf"(?:(?:sus |los |cuyos |con |de |y )*catetos (?:miden |mide |son |de |valen )?)({_N}) ?({_L})? (?:y|e) (?:de )?({_N}) ?({_L})?"
    m = re.fullmatch(rf"{ask} (?:de|del) (?:un )?triangulo(?: rectangulo)? {legs}", t) or re.fullmatch(rf"(?:en )?(?:un |los catetos de un )?triangulo rectangulo,? (?:tiene )?{legs}[.,;] {ask}", t) or \
        re.fullmatch(rf"los catetos de un triangulo rectangulo (?:miden |son )()?({_N}) ?({_L})? (?:y|e) (?:de )?({_N}) ?({_L})?[.,;] {ask}", t)
    if not m:
        return []
    a, u, b, w = [g for k, g in enumerate(m.groups()) if len(m.groups()) == 4 or k]
    if w is None and u is not None:
        return []
    a, b = (f"({s})" if re.search(r"\D", s) else s for s in ((_in(a, u or w, w), _v(b)) if w else (_v(a), _v(b))))
    return [Guess("simplificar", f"sqrt({a}^2 + {b}^2)", "La hipotenusa, por Pitágoras" + (f"; en {w}" if w else ""))]


def _timetable(t: str) -> list[Guess]:
    """«Sale a las 10:30 y llega a las 12:00 a 90 km/h. ¿Qué distancia recorre?»"""
    hour = r"(\d{1,2})[:.](\d{2})(?: ?h(?:oras)?)?"
    m = re.search(rf"\b(?:sale|salio|salgo|parte|empieza|comienza|despega) (?:de [\w ]{{1,30}} )?a las {hour}\b(?P<mid>[^.;?]*?)\b(?:y |, ?)?(?:llega|llego|termina|acaba|aterriza) (?:a [a-zñ]+ )?a las {hour}(?P<end>[^?]*)", t)
    if not m:
        return []
    h1, m1, h2, m2 = int(m[1]), int(m[2]), int(m[4]), int(m[5])
    if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59 or 60 * h2 + m2 <= 60 * h1 + m1:
        return []                                                 # «sale a las 23:00 y llega a las 1:00»: ¿del día siguiente?
    rest = t[:m.start()] + " " + m["mid"] + " " + m["end"]
    minutes = f"60*({h2} - {h1}) + {m2} - {m1}"
    speeds, far = re.findall(rf"({_N}) ?km ?/ ?h\b", rest), re.findall(rf"({_N}) ?(km|kilometros)\b(?! ?/)", rest)
    left = len(re.findall(r"\d+(?:[.,]\d+)?", rest))
    if re.search(r"\b(?:que distancia|cuantos (?:km|kilometros)|que espacio)\b", rest) and len(speeds) == 1 and left == 1:
        return [Guess("evaluar", f"{_v(speeds[0])}*({minutes})/60", "La velocidad por el tiempo que va de una hora a la otra; en km")]
    if re.search(r"\bvelocidad\b", rest) and len(far) == 1 and left == 1:
        return [Guess("evaluar", f"{_v(far[0][0])}/(({minutes})/60)", "La distancia entre el tiempo que va de una hora a la otra; en km/h")]
    if re.search(r"\bcuanto (?:tarda|ha tardado|tardo|dura|duro|tiempo)\b", rest) and not left:
        return [Guess("evaluar", minutes, "De una hora a la otra; en minutos")]
    return []


def boxes_and_timetables(text: str) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r"\s*[?!] *", ". ", t).replace("¿", "").replace("  ", " ")
    if len(t) > 300:
        return []
    return _box(t) or _right_triangle(t) or _timetable(t)


__all__ = ["boxes_and_timetables"]
