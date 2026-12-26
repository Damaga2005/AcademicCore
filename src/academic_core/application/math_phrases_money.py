# SPDX-License-Identifier: MIT
"""Dinero: «VAN de 1000 con flujos 500, 400, 300 al 10 %», «cuota de una hipoteca de 150.000 € a 30 años al 3 %», «TAE de un 6 % nominal mensual», interés durante unos meses."""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
_PC = rf"(?:al|a un|a|del|de un|de|con un|un)?\s*(?:interes |tipo |tasa )*(?:de |del |anual )*(?P<r>{_NUM})\s*(?:%|por ciento)\s*(?P<nom>(?:de )?(?:interes )?(?:nominal|anual|nominal anual|compuesto|tin|fijo)?)"
_EUR = r"(?:\s*(?:€|euros?))?"
_ASK = r"(?:¿\s*)?(?:(?:cual es|cuanto (?:vale|es|sale|sera)|calcula|halla|di|dame|determina)\s+)?(?:(?:el|la)\s+)?"
_TIMES = {"mensual": 12, "trimestral": 4, "semestral": 2, "bimestral": 6, "cuatrimestral": 3, "diari": 365, "semanal": 52, "anual": 1}
_PERIOD = {"ano": 1, "mes": 12, "trimestre": 4, "semestre": 2, "dia": 365}


def _n(text: str) -> str:
    t = text.strip()
    return t.replace(".", "").replace(",", ".") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", t) else t.replace(",", ".")


def _rate(text: str) -> str:
    return format((Decimal(_n(text)) / 100).normalize(), "f")


def _list(text: str) -> list[str]:
    """«500, 400, 300», «500; 400,5; 300» o «500 400 y 300»; una coma sin espacio entre dos números se deja como decimal."""
    parts = [p for p in re.split(r"\s*;\s*|\s*,\s+|\s+y\s+|\s+", text.strip(" .")) if p]
    sign = [re.fullmatch(rf"([-−+]?)\s*({_NUM}){_EUR}", p) for p in parts if p not in ("€", "euros")]
    return [("-" if m[1] in ("-", "−") else "") + _n(m[2]) for m in sign] if all(sign) else []


def _times(word: str) -> int:
    return next((m for k, m in _TIMES.items() if word.startswith(k)), 0)


def money(raw: str, clean) -> list[Guess]:  # noqa: ARG001, C901, PLR0911 - una forma por problema
    t = re.sub(r"\s+", " ", plain(raw)).strip(" .?¿")
    if not re.search(r"\b(?:van|tir|tae|hipoteca|prestamo|credito|interes(?:es)?|capital|cuota)\b", t):
        return []
    if m := re.fullmatch(rf"{_ASK}(?:tir|tasa interna de (?:retorno|rentabilidad))\s*(?:de |del |para |con )*(?:una inversion |un proyecto |los |flujos |el proyecto )*(?:de |con |:)*\s*(?P<f>.+)", t):
        text = m["f"]
        if s := re.fullmatch(rf"({_NUM}){_EUR}\s*,?\s*(?:con|que da|y)\s+(?:unos |los )?(?:flujos|cobros|ingresos)\s*(?:de |:)*\s*(.+)", text):
            text = f"-{s[1]} ; {s[2]}"
        flows = _list(text)
        return [Guess("finanzas", {"calculo": "tir", "flujos": flows}, "La TIR; el primer número es lo de hoy, y los demás, lo de cada año")] if len(flows) > 1 and flows[0].startswith("-") else []
    if m := re.fullmatch(rf"{_ASK}(?:van|valor actual neto)\s*(?:de |del |para |con )*(?:una inversion (?:inicial )?|un proyecto |el proyecto |los )*(?:de |con |:)*\s*(?P<c>[-−]?(?:{_NUM}))?{_EUR}\s*,?\s*(?:con|que da|y)?\s*(?:unos |los )?(?:flujos|cobros|ingresos)?\s*(?:de |:)*\s*(?P<f>.+?),?\s+{_PC}", t):
        rest = _list(m["f"])
        c = _n(m["c"].lstrip("-−")) if m["c"] else ""
        flows = [f"-{c}", *rest] if c else rest
        return [Guess("finanzas", {"calculo": "van", "flujos": flows, "r": _rate(m["r"])}, "El VAN: lo que se pone hoy va restando, y cada cobro se trae a hoy")] if len(flows) > 1 and rest and flows[0].startswith("-") else []
    if m := re.fullmatch(rf"{_ASK}tae\s*(?:de |del |para |que corresponde a |equivalente a )*(?:un |una |interes |tipo |tasa )*(?:nominal |tin )?(?:de |del )*(?P<r>{_NUM})\s*(?:%|por ciento)\s*(?:nominal|tin|de tin|de interes nominal|anual|nominal anual)?\s*,?\s*(?:con |de |capitalizado |pagos |capitalizacion |capitalizable )*(?P<w>[a-z]+)", t):
        k = _times(m["w"])
        return [Guess("finanzas", {"calculo": "tae", "r": _rate(m["r"]), "m": k}, f"La TAE: el {m['r']} % nominal se reparte en {k} veces al año")] if k > 1 else []
    if m := re.fullmatch(rf"{_ASK}(?:cuota|mensualidad|letra|pago mensual)\s*(?P<w>mensual|anual|trimestral|semestral)?\s*(?:de |del |para )*(?:una hipoteca|un prestamo|un credito|un prestamo hipotecario)\s+(?:de )?(?P<c>{_NUM}){_EUR}\s*,?\s*(?P<rest>.+)", t):
        years = re.fullmatch(rf"(?:a |en |durante )?(?P<n>\d+) (?P<u>anos|ano|meses)\s*,?\s*(?:y |con )?{_PC}", m["rest"]) or re.fullmatch(rf"{_PC}\s*,?\s*(?:a |en |durante |y )*(?P<n>\d+) (?P<u>anos|ano|meses)", m["rest"])
        if not years:
            return []
        k = _times(m["w"] or "mensual")
        n = years["n"] if years["u"].startswith("ano") else str(Fraction(int(years["n"]), 12))
        whole = (Fraction(n) * k).denominator == 1
        return [Guess("finanzas", {"calculo": "anualidad", "A": _n(m["c"]), "r": _rate(years["r"]), "n": n, "m": k}, f"Cuota fija (sistema francés), {m['w'] or 'mensual'}, con el {years['r']} % nominal al año")] if whole else []
    if m := re.fullmatch(rf"{_ASK}(?P<w>interes(?:es)?|capital(?: final)?)\s*(?P<k1>simple|compuesto)?\s*(?:de |que dan? |que se obtienen? (?:con|de) )*(?:un capital de )?(?P<c>{_NUM}){_EUR}\s*,?\s*(?:al|a un|con un)\s+(?:interes )?(?:de |del )?(?P<r>{_NUM})\s*(?:%|por ciento)\s*(?P<x>(?:de |interes |anual |simple |compuesto )*?)\s*(?:durante|en|a|por)\s+(?P<t>\d+(?:[.,]\d+)?)\s+(?P<u>anos?|mes(?:es)?|trimestres?|semestres?|dias?)", t + ""):
        kinds = {k for k in ("simple", "compuesto") if k in (m["k1"] or "") + (m["x"] or "")}
        per = next(v for k, v in _PERIOD.items() if m["u"].startswith(k))
        if len(kinds) != 1:
            return []
        kind = kinds.pop()
        time = str(Fraction(_n(m["t"])) / per)
        return [Guess("finanzas", {"calculo": "interes", "C0": _n(m["c"]), "r": _rate(m["r"]), "t": time, "modo": kind}, f"Interés {kind}, anual" + ("" if per == 1 else f"; {m['t']} {m['u']} son {time} de año" + (" (año de 365 días)" if per == 365 else "")))]
    return []


__all__ = ["money"]
