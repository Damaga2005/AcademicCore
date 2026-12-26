# SPDX-License-Identifier: MIT
"""Problemas cortos: un precio que se rebaja o sube, algo que pierde valor cada año, cosas que vuelven a coincidir, un número de dos cifras,
dentro de cuántos años una edad será el triple de otra, y la letra que hace que un polinomio sea divisible o deje un resto.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, letters
from academic_core.application.math_phrases_multiples_and_repeats import READERS as REPEATS

_N = r"\d+(?:[.,]\d+)?"
_EUR = r"(?:€|euros?)"
_PC = r"(?:%|por ciento)"
_DOWN = r"rebaj\w*|descuent\w*|descont\w*|baj\w+|reduc\w+|disminu\w+|depreci\w*|pierde|devalu\w*|menos"
_UP = r"sub\w+|aument\w*|increment\w*|encarec\w*|revaloriz\w*|crece\w*|gana|iva|mas"


def _f(x: str) -> str:
    return x.replace(",", ".")


def _sign(t: str) -> str:
    """«−» si se dice una bajada, «+» si una subida, y nada si se dicen las dos o ninguna."""
    down, up = (bool(re.search(rf"\b(?:{w})\b", t)) for w in (_DOWN, _UP))
    return "-" if down and not up else "+" if up and not down else ""


def _paid(price: str, changes: list[str], why: str, before: bool = False) -> list[Guess]:
    return [Guess("porcentajes", {"calculo": "precio", "precio": price, "porcentajes": changes, "antes": before}, why)]


def _price(t: str) -> list[Guess]:
    """Un precio y un solo tanto por ciento: el de después, o el de antes si es lo que se pregunta."""
    money, rate = re.findall(rf"({_N}) ?{_EUR}", t), re.findall(rf"({_N}) ?{_PC}", t)
    if len(money) != 1 or len(rate) != 1 or len(re.findall(_N, t)) != 2 or not (s := _sign(t)):
        return []
    if re.search(r"\b(?:cada|anual\w*|mensual\w*|anos?|mes(?:es)?|interes\w*|beneficio|ganancia|margen|propina|comision|unidades|cuantos|vender|venta)\b", t):
        return []
    a, p = _f(money[0]), _f(rate[0])
    if s == "-" and Fraction(p) >= 100:
        return []
    asked = re.split(r"¿|\b(?=cuanto|cual|que precio|calcula|halla)", t)[-1]
    if "iva" in t and re.search(r"iva incluido|incluido el iva", t) and re.search(r"\bsin (?:el )?iva\b", asked):
        return _paid(a, [p], f"El precio sin IVA, por 1 + {rate[0]}/100, da el que lleva IVA", True)
    after = re.search(rf"\b(?:tras|despues de|con)\b[^.?]*{_PC}[^.?]*\b(?:cuesta|vale|queda|paga\w*|pago|se vende|cost[oa])\b", t.split("¿")[0])
    if re.search(r"\b(?:costaba|valia|antes|original|inicial|sin (?:la rebaja|el descuento|iva))\b", asked):
        return _paid(a, [s.strip("+") + p], f"El precio de antes, por 1 {s.replace('-', '−')} {rate[0]}/100, da el de ahora", True) if after or re.search(r"\bahora\b", t) else []
    if after or not re.search(r"\b(?:cuanto (?:cuesta|vale|hay que pagar|se paga|pagare|pago|costara|valdra|es|queda)|precio (?:final|rebajado|nuevo|con)|nuevo precio|cual es (?:el|su) precio|que precio)\b", asked):
        return []
    return _paid(a, [s.strip("+") + p], f"El precio por 1 {s.replace('-', '−')} {rate[0]}/100")


def _price_twice(t: str) -> list[Guess]:
    """«Vale 50 €, sube un 10 % y luego baja un 10 %. ¿Cuánto cuesta?»: cada tanto por ciento, sobre lo que ya vale."""
    money, rates = re.findall(rf"({_N}) ?{_EUR}", t), list(re.finditer(rf"({_N}) ?{_PC}", t))
    if len(money) != 1 or not 2 <= len(rates) <= 4 or len(re.findall(_N, t)) != 1 + len(rates) or re.search(r"interes|\bcada\b|anual|porcentaje|\ben total\b|\bcostaba\b[^.]*\?|\bantes\b|de (?:los|las) ", t):
        return []
    if not re.search(r"\bcuanto (?:cuesta|vale|hay que pagar|se paga|pagare|pago|costara|valdra|queda)|precio (?:final|nuevo)|nuevo precio", t):
        return []
    changes, start = [], 0
    for m in rates:
        s = _sign(t[start:m.start()])
        if not s or s == "-" and Fraction(_f(m[1])) >= 100:
            return []
        changes.append(s.strip("+") + _f(m[1]))
        start = m.end()
    return _paid(_f(money[0]), changes, "Cada tanto por ciento se aplica sobre el precio que ya hay")


def _two_prices(t: str) -> list[Guess]:
    """«Costaba 80 € y ahora cuesta 60 €. ¿Qué descuento tiene?»"""
    m = re.search(rf"\b(?:costaba|valia|(?:pasa(?:do)?|baja(?:do)?|sub(?:e|ido)) de)\b (?:a )?({_N}) ?{_EUR}?[^\d]*?\b(?:ahora|a|cuesta|vale)\b[^\d]*?({_N}) ?{_EUR}", t)
    if not m or len(re.findall(_N, t)) != 2 or not re.search(r"(?:que|cual|calcula|halla)[^.]*(?:descuento|rebaja|subida|tanto por ciento|porcentaje)", t[m.end():]):
        return []
    a, b = (float(_f(x)) for x in m.groups())
    return [Guess("porcentajes", {"calculo": "variacion", "inicial": a, "final": b}, "Lo que cambia entre lo que costaba al principio")] if a > 0 else []


def _every_year(t: str) -> list[Guess]:
    """«Pierde un 15 % de su valor cada año. Costó 20000 €. ¿Cuánto vale a los 4 años?»"""
    rate = re.findall(rf"({_N}) ?{_PC}", t)
    m = re.search(r"\b(?:a los|al cabo de|dentro de|despues de|pasados|tras|en) (\d+) (ano|mes|dia|hora)(?:e?s)?\b", t)
    if len(rate) != 1 or not m or len(re.findall(_N, t)) != 3 or not (s := _sign(re.sub(r"\bmas\b|\bmenos\b", " ", t))) or not re.search(rf"\b(?:cada {m[2]}|{dict(ano='anual', mes='mensual', dia='diari', hora='por hora')[m[2]]}\w*|al {m[2]})\b", t):
        return []
    if re.search(r"interes|\bsimple\b|capital|banco|invier|deposit", t) or not re.search(r"\b(?:cuant[oa]s?|que valor|que poblacion|calcula|halla)\b", t):
        return []
    start = [x for x in re.findall(_N, t.replace(m[0], " ")) if x != rate[0]]
    if len(start) != 1 or s == "-" and Fraction(_f(rate[0])) >= 100:
        return []
    factor = 1 + (1 if s == "+" else -1) * Fraction(_f(rate[0])) / 100
    return [Guess("porcentajes", {"calculo": "crecimiento", "inicial": _f(start[0]), "factor": f"{float(factor):.12g}", "cada": "1", "tiempo": m[1]}, f"Cada {m[2].replace('ano', 'año')} se multiplica por 1 {s.replace('-', '−')} {rate[0]}/100")]


def _together_again(t: str) -> list[Guess]:
    """«Salen cada 12 y cada 18 minutos y coinciden a las 8:00. ¿Cuándo vuelven a coincidir?»: el mínimo común múltiplo."""
    if not re.search(r"\b(?:coincid\w*|a la vez|juntos|juntas|simultaneamente|al mismo tiempo)\b", t) or not re.search(r"\bcada\b", t) or not re.search(r"\b(?:cuando|cuanto tiempo|cada cuanto|a que hora|cuantos (?:dias|minutos|segundos|horas)|dentro de cuant)", t):
        return []
    clock = re.search(r"\ba las (\d{1,2})(?::(\d\d))?\b", t)
    rest = t.replace(clock[0], " ") if clock else t
    unit = {u for u in re.findall(r"\b(segundo|minuto|hora|dia|semana|mes)(?:e?s)?\b", rest)}
    every = [int(x) for x in re.findall(r"\b\d+\b", rest)]
    if len(unit) != 1 or not 2 <= len(every) <= 5 or min(every) < 1 or re.search(rf"{_N} ?{_PC}|\bentre las\b|\bhasta\b|cuantas veces", rest):
        return []
    f = str(every[-1])
    for n in reversed(every[:-1]):
        f = f"mcm({n}, {f})"
    u = unit.pop()
    return [Guess("simplificar", f, f"Vuelven a coincidir a los {dict(dia='días', mes='meses').get(u, u + 's')} que diga el mínimo común múltiplo" + (f", contados desde las {clock[1]}:{clock[2] or '00'}" if clock else ""))]


def _two_digits(t: str) -> list[Guess]:
    """«Un número de dos cifras suma 9 y si se invierte aumenta en 27»: 10·x + y."""
    if not re.search(r"\bnumero de dos cifras\b", t) or len(re.findall(r"\d+", t)) != 2:
        return []
    total = re.search(r"\b(?:cifras[a-z ]*? (?:suman|suma)|suma(?: de)? (?:(?:de )?sus (?:dos )?cifras (?:es )?)?|suman) ?(\d+)", t)
    turned = re.search(r"\b(?:invert\w*|inviert\w*|al reves|cambia\w* (?:el orden|de orden)|permut\w*|intercambi\w*)\b(?P<w>[^\d]*)(?P<n>\d+)(?P<after>[^.?]*)", t)
    if not total or not turned or total.start(1) == turned.start("n"):
        return []
    said = turned["w"] + " " + turned["after"]
    more, less = bool(re.search(r"aumenta|crece|mayor|\bmas\b", said)), bool(re.search(r"disminuye|baja|menor|\bmenos\b", said))
    if more == less:
        return []
    return [Guess("resolver", {"ecuaciones": f"x + y = {total[1]}; 10*y + x = 10*x + y {'+' if more else '-'} {turned['n']}; n = 10*x + y", "nombres": {"n": "El número", "x": "Decenas", "y": "Unidades"}, "enteras": True}, "El número es 10·x + y, y al revés, 10·y + x")]


def _years_until(t: str) -> list[Guess]:
    """«Un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años tendrá el triple?»; «¿hace cuántos años…?»"""
    m = re.search(r"\b(dentro de|hace) cuant[oa]s anos\b(?P<rest>.*)", t)
    times = re.search(r"\b(doble|triple|cuadruple|quintuple)\b", m["rest"]) if m else None
    ages = [int(x) for x in re.findall(r"\b\d+\b", t[: m.start()])] if m else []
    who = r"\b(?:abuel[oa]|padre|madre|hij[oa]|herman[oa]|ti[oa]|prim[oa]|niet[oa]|sobrin[oa]|vecin[oa]|amig[oa]|espos[oa]|profesor[a]?)\b"
    if m and not set(re.findall(who, m["rest"])) <= set(re.findall(who, t[: m.start()])):
        return []                                           # se pregunta por la edad de alguien de quien no se ha dicho nada
    if not times or len(ages) != 2 or ages[0] == ages[1] or re.search(r"\d|\bsuma|\bentre los dos|\bmas\b|\bmenos\b", m["rest"]):
        return []
    a, b, s = max(ages), min(ages), "+" if m[1] == "dentro de" else "-"
    n = dict(doble=2, triple=3, cuadruple=4, quintuple=5)[times[1]]
    return [Guess("resolver", f"{a} {s} x = {n}*({b} {s} x)", f"{'Dentro de' if s == '+' else 'Hace'} x años; si x sale negativo, es {'hace' if s == '+' else 'dentro de'} esos años")]


def remainders(raw: str, clean) -> list[Guess]:
    """«Halla k para que x³ + kx² − 5x + 6 sea divisible por x − 1», «… que el resto al dividir P entre x − 2 sea 7»: P(a) vale el resto."""
    t = re.sub(r"\s+", " ", raw).strip(" ¿?¡!.")
    who = r"(?:(?:el )?polinomio )?(?:[A-Za-z]\(x\) ?= ?)?(?P<p>[-+*/^().\d\sa-zA-Z²³⁴·−]*?x[-+*/^().\d\sa-zA-Z²³⁴·−]*?)"
    by = r"\(?(?P<q>x ?[-+−] ?\d+(?:/\d+)?)\)?"
    m = re.search(rf"\bpara que {who} (?:sea )?(?:divisible|m[uú]ltiplo) (?:por|entre|de) {by}$", t) or \
        re.search(rf"\bpara que (?:el resto (?:de|al) (?:la divisi[oó]n (?:de )?|dividir )){who} (?:entre|por) {by} (?:sea|es|valga) (?P<r>-?\d+)$", t) or \
        re.search(rf"\bpara que (?:al dividir ){who} (?:entre|por) {by} (?:el resto sea|d[eé] (?:de )?resto) (?P<r>-?\d+)$", t) or \
        re.search(rf"\bpara que {by} sea (?:un )?(?:factor|divisor) de {who}$", t)
    if not m or not re.match(r"(?:halla|calcula|determina|encuentra|obt[eé]n|cu[aá]nto (?:vale|debe valer)|qu[eé] valor)", t, re.IGNORECASE):
        return []
    p = clean(m["p"])
    others = set(letters(p)) - {"x"}
    if len(others) != 1 or "x" not in letters(p):
        return []
    a = -Fraction(re.sub(r"[x\s]", "", m["q"].replace("−", "-")))
    k = others.pop()
    p = re.sub(rf"(?<![A-Za-z])(?:{k}\s?x|x\s?{k})(?![A-Za-z])", f"{k}*x", p)
    value = re.sub(r"(?<![A-Za-z])x(?![A-Za-z])", f"({a})", p)
    left = m.groupdict().get("r") or "0"
    return [Guess("resolver", f"{value} = {left}", f"El resto de dividir entre x − c es lo que vale el polinomio en c: aquí, en {a}")]


READERS = (_price, _price_twice, _two_prices, _every_year, _together_again, _two_digits, _years_until)


def short_problems(raw: str, clean) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(raw)).strip(" ?¡!.").lstrip("¿ ")
    if len(t) > 300 or not re.search(r"\d|\bhasta (?:que|sacar|obtener|conseguir)\b", t):
        return []
    for read in (*READERS, *REPEATS):
        if found := read(t):
            return found
    return remainders(raw, clean)


__all__ = ["READERS", "remainders", "short_problems"]
