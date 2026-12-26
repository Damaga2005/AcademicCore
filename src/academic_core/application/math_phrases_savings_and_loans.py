# SPDX-License-Identifier: MIT
"""Ahorros y préstamos dichos en cualquier orden: «pongo 5000 € al 3 % durante 4 años», «¿cuánto pago al mes?», «¿cuándo se duplica?», «¿a qué interés tengo que ponerlos para tener 6000?»."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
_MONEY = re.compile(rf"(?<![\w.,])({_N}) ?(?:€|euros?\b)")
_RATE = re.compile(rf"(?<![\w.,])({_N}) ?(?:%|por ciento)")
_TIME = re.compile(r"\b(\d+(?:,\d+)?|un|dos|tres|cuatro|cinco|diez) (anos?|mes(?:es)?|trimestres?|semestres?)\b")
_WORDS = {"un": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "diez": "10"}
_PER_YEAR = {"ano": 1, "mes": 12, "tri": 4, "sem": 2}
_TIMES = {"duplic": 2, "dobl": 2, "triplic": 3, "cuadruplic": 4}


def _number(text: str) -> str:
    return re.sub(r"\.(?=\d{3}(?:\D|$))", "", text).replace(",", ".") if "." in text and re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", text) else text.replace(",", ".")


def _share(text: str) -> str:
    return f"{float(_number(text)) / 100:.12g}"


def _times_as_much(t: str, rate: str) -> list[Guess]:
    """«crece un 5 % cada año. ¿Cuándo se duplica?»"""
    m = re.search(r"\b(?:cuando|cuant[oa]s? (?:tiempo|anos|meses)?)[^.]*?\b(?:se )?(duplic|dobl|triplic|cuadruplic)\w*", t)
    unit = re.search(r"\b(?:cada|al|por|de interes) (ano|mes|dia|hora|semana)\b|\b(anual|mensual)(?:es|mente)?\b", t)
    down = re.search(r"\b(?:pierde|baja|disminuye|decrece|cae|se reduce|se deprecia)\b", t)
    if not m or not unit or down or re.search(r"\bsimple\b", t):
        return []
    k, step = _TIMES[m[1]], unit[1] or {"anual": "ano", "mensual": "mes"}[unit[2]]
    word = {"ano": "años", "mes": "meses", "dia": "días", "hora": "horas", "semana": "semanas"}[step]
    return [Guess("evaluar", f"ln({k})/ln(1+{rate})", f"En {word}: cada vez se multiplica por 1 + {rate.replace('.', ',')}, y se busca cuántas veces hacen falta para llegar a {k}")]


def savings_and_loans(text: str) -> list[Guess]:  # noqa: C901, PLR0911 - una pregunta por salida
    t = " ".join(plain(text).replace("¿", " ").split())
    t = re.sub(r"[?!]", ".", t)
    if not re.search(r"%|por ciento", t) and not re.search(r"\b(?:interes|tipo|tanto por ciento|porcentaje)\b", t) or re.search(r"\b(?:iva|descuento|rebaj\w+|probabilidad|van|tir|tae|cancela\w*|amortiz\w+|aport\w+|ingres\w+ cada|cada (?:mes|ano) (?:pon|met|ahorr|ingres)\w+|inflacion)\b", t):
        return []
    money, rates, times = _MONEY.findall(t), _RATE.findall(t), _TIME.findall(t)
    if len(money) == 1 and (m := re.search(rf"\b(?:tener|obtener|conseguir|juntar|reunir|llegar a|convierten? en|convertirse en|sean) ({_N})(?! ?(?:€|euros?|%|por|anos?|mes))(?![\d.,]*\d)", t)):      # «para tener 1200 en 5 años»: también son euros
        t = f"{t[:m.end()]} €{t[m.end():]}"
        money = _MONEY.findall(t)
    rest = _TIME.sub(" ", _RATE.sub(" ", _MONEY.sub(" ", t)))
    if re.search(r"\d", rest) or len(rates) > 1 or len(times) > 1:
        return []
    rate = _share(rates[0]) if rates else ""
    if rate and not times and len(money) <= 1:
        return _times_as_much(t, rate)
    if rate and not times and len(money) == 2 and re.search(r"\b(?:cuant[oa]s? (?:anos|tiempo)|cuando)\b", t) and not re.search(r"\b(?:mensual|trimestral|semestral|simple|prestamo|hipoteca|credito|gan|produc|gener)\w*|(?<!tipo )\bde interes(?:es)?\b", t):
        start, end = sorted((_number(v) for v in money), key=float)
        return [Guess("evaluar", f"ln({end}/{start})/ln(1+{rate})", f"En años, a interés compuesto anual: de {start} a {end} €. Si solo se cobra al acabar cada año, hay que esperar al siguiente año entero")] if start != end else []
    if not times or not money:
        return []
    per = _PER_YEAR[times[0][1][:3]]
    years = Fraction(_WORDS.get(times[0][0], times[0][0]).replace(",", ".")) / per
    if years <= 0:
        return []
    if re.search(r"\b(?:prestamo|hipoteca|credito)\b", t):
        if len(money) != 1 or not rate or re.search(r"\bmensual(?:es)?\b(?! ?(?:de|es|son)?\b)|\binteres mensual\b|\bsimple\b", t) and re.search(r"% ?mensual", t) or not re.search(r"\bcuotas?\b|\bmensualidad|\bcuanto (?:pag|hay que pagar|tengo que pagar|se paga|devolv)\w*|\bletra\b", t):
            return []
        m = 12 if re.search(r"\b(?:al mes|mensual(?:es|idad|idades)?|cada mes)\b", t) else 1 if re.search(r"\b(?:cada ano|al ano|(?:cuotas?|pagos?) anual(?:es)?|anualidad)\b", t) else 0
        if not m or (years * m).denominator != 1:
            return []
        return [Guess("finanzas", {"calculo": "anualidad", "A": _number(money[0]), "r": rate, "n": str(years), "m": m}, f"Cuota fija (sistema francés), {'mensual' if m == 12 else 'anual'}, con el {rates[0]} % nominal al año")]
    kind = "compuesto" if re.search(r"\bcompuest[oa]\b|\bcapitaliza\w+|\blos intereses se (?:suman|acumulan)\b", t) else "simple" if re.search(r"\bsimple\b", t) else ""
    asks_rate = re.search(r"\b(?:a que|que|el|cual es el) (?:tipo|interes|tanto por ciento|porcentaje|redito)\b", t)
    if not kind and not rate and len(money) == 2 and asks_rate and years > 1 and re.search(r"\b(?:poner|pongo|pones|invertir|invierto|deposit\w+|ingres\w+)\b", t):
        kind = "either"
    if not kind or re.search(r"\b(?:mensual|trimestral|semestral|al mes|cada mes)\b", t):
        return []
    if rate and len(money) == 1:
        before = re.search(r"\bque capital (?:hay|habia|tengo|debo|inicial)|\bcuanto (?:hay|habia|tengo|debo) que (?:poner|invertir|depositar|ingresar)|\bcuanto (?:hay que|debo|tengo que) (?:poner|invertir|depositar|ingresar)", t)
        if before:
            return [Guess("evaluar", f"{_number(money[0])}/(1+{rate})^({years})" if kind == "compuesto" else f"{_number(money[0])}/(1+{rate}*({years}))", f"Lo que hay que poner hoy, en euros: se deshace el interés {kind}")]
        if re.search(r"\bpara (?:tener|obtener|conseguir|reunir|llegar a|juntar|acabar con)\b|\bcapital inicial\b", t):          # el dinero que se dice es el del final, y no se ha entendido qué se pide
            return []
        if not re.search(r"\bcuanto\b|\bcapital final\b|\binteres(?:es)?\b.*\b(?:produce|gana|genera)|\bque (?:capital|cantidad|dinero)\b|\b(?:calcula|halla)\b", t):
            return []
        return [Guess("finanzas", {"calculo": "interes", "C0": _number(money[0]), "r": rate, "t": str(years), "modo": kind}, f"Interés {kind}, anual" + ("" if per == 1 else f"; {times[0][0]} {times[0][1]} son {years} de año"))]
    if not rate and len(money) == 2 and re.search(r"\b(?:a que|que|el|cual es el) (?:tipo|interes|tanto por ciento|porcentaje|redito)\b", t):
        start, end = sorted((_number(v) for v in money), key=float)
        if start == end or re.search(r"\b(?:gan|produc|gener)\w+|(?<!tipo )\bde interes(?:es)?\b", t):       # «ha producido 300 €» no es lo que hay al final
            return []
        if kind == "either":
            return [Guess("evaluar", f"100*(({end}/{start})^(1/({years})) - 1)", f"El tanto por ciento anual para pasar de {start} a {end} €. No se dice si es compuesto o simple: se toma compuesto, que es lo corriente en más de un año"),
                    Guess("evaluar", f"100*({end}/{start} - 1)/({years})", "Lo mismo, si el interés es simple")]
        return [Guess("evaluar", f"100*(({end}/{start})^(1/({years})) - 1)" if kind == "compuesto" else f"100*({end}/{start} - 1)/({years})", f"El tanto por ciento anual, a interés {kind}, para pasar de {start} a {end} €")]
    return []


__all__ = ["savings_and_loans"]
