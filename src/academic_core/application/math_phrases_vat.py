# SPDX-License-Identifier: MIT
"""Precios con IVA y sin IVA: primero se mira cuál de los dos se da y cuál se pide, porque la cuenta es otra."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?"
_PRICE = re.compile(rf"(?P<n>{_N}) ?(?:€|euros?\b)")
_TAX = re.compile(rf"(?P<p>{_N}) ?(?:%|por ciento)")
_WITHOUT = r"\bsin (?:(?:incluir|contar|aplicar|sumar|anadir|tener en cuenta|ningun)(?:le)? )?(?:el )?iva\b|\bantes del? (?:impuestos?|iva)\b|\bbase imponible\b"
_WITH = r"\b(?:con|incluye|incluid[oa]|incluyendo) (?:el |un )?(?:\d+(?:[.,]\d+)? ?(?:%|por ciento) de )?iva\b|\biva(?: del?)?(?: el)?[ (]*(?:\d+(?:[.,]\d+)? ?(?:%|por ciento))?[ )]*inclui\w+"
_ADDED = rf"\bmas (?:el |un )?(?:iva\b|{_N} ?(?:%|por ciento) de iva)|\b(?:anad|sum|aplic)\w* (?:el |un )?(?:iva\b|{_N} ?(?:%|por ciento) de iva)"
_AMOUNT = r"\b(?:cuanto iva|cuanto (?:es|supone|se paga|pago|pagas|corresponde)(?: de| por)?(?: el)? iva|cuanto hay de iva|importe del iva|que iva se paga)\b"


def vat(raw: str) -> list[Guess] | None:
    """None si no va de esto; [] si va de esto, pero no se sabe si el precio que se da lleva ya el IVA."""
    t = re.sub(r"\s+", " ", plain(raw)).strip(" .?!¿")
    if len(t) > 300 or not re.search(r"\biva\b", t):
        return None
    prices, taxes = list(_PRICE.finditer(t)), list(_TAX.finditer(t))
    if len(prices) != 1 or len(taxes) != 1 or re.search(r"\d\.\d{3}(?!\d)", t) or re.search(r"\b(?:rebaj|descuent|beneficio|unidades|cada un[oa])\w*", t):
        return None
    price, tax = prices[0]["n"].replace(",", "."), taxes[0]["p"].replace(",", ".")
    entry = {"calculo": "precio", "precio": price, "porcentajes": [tax]}
    off = [Guess("porcentajes", entry | {"antes": True}, f"El precio que se da ya lleva el IVA: se divide entre 1 + {tax}/100; la diferencia es el IVA")]
    on = [Guess("porcentajes", entry | {"antes": False}, f"El precio que se da no lleva IVA: se multiplica por 1 + {tax}/100; la diferencia es el IVA")]
    if re.match(r"(?:quita|quitar|descuenta|resta|elimina)\w* (?:el )?iva\b", t):
        return off
    if re.match(r"(?:el )?iva (?:de|para) [^.;?]*$", t) and not re.search(_WITH, t):
        return on
    if re.match(r"(?:anade|anadir|suma|sumar|aplica|aplicar|pon|calcula) (?:el )?iva\b", t):
        return on
    m = re.match(r"(?:calcula |halla |cual es )?(?:el )?precio (?P<w>sin|con|antes del?) (?:el )?iva\b", t)
    cut = t.rfind("¿")
    if m:
        asked, told = t[:m.end()], t[m.end():]
    elif beside := re.match(r"[^.;?¿\d]{0,12}?\b(?P<w>sin|antes del?) (?:el )?iva\b", t[prices[0].end():]):       # «¿cuánto cuesta con el 21 % de IVA algo de 100 € sin IVA?»: el precio dice de sí mismo que no lo lleva
        rest = t[:prices[0].start()] + t[prices[0].end() + beside.end():]
        return None if re.search(_WITHOUT, rest) else on
    elif (first := t.find("?")) > 0 and re.search(r"[a-z]", t[first:]) and cut <= 0:      # la pregunta va delante
        asked, told = t[:first], t[first:]
    elif cut > 0:
        asked, told = t[cut:], t[:cut]
    elif q := re.search(r"\b(?:cuanto|cual es|que precio|calcula|halla)\b(?!.*\b(?:cuanto|cual es|que precio|calcula|halla)\b)", t):
        asked, told = (t[q.start():], t[:q.start()]) if q.start() else (t, "")
    else:
        return None
    told = told or t
    free, full = bool(re.search(_WITHOUT, told)), bool(re.search(_WITH, told))
    if re.search(_WITHOUT, asked):
        return [] if free and told is not t else off
    if re.match(r"(?:cual es|cuanto (?:es|vale)|halla|calcula)?(?: ?el)? ?iva (?:que corresponde a|de(?:l| un| una)?) (?!\d+ ?(?:%|por))", asked) and told is t:
        return off if full else on
    if re.search(_AMOUNT, asked):
        return off if full and not free else on if (free or re.search(_ADDED, told)) and not full else None
    return None


__all__ = ["vat"]
