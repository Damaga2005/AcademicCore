# SPDX-License-Identifier: MIT
"""Lo que había antes de un tanto por ciento («rebajados un 20 % cuestan 40 €»), el total del que se sabe una parte y la parte que queda."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?"
_P = rf"(?P<p>{_N}) ?(?:%|por ciento)"
_DOWN = r"\b(?:rebaj|descuent|perd|pierd|baj|dismin|reduc|gast|encog|abarat|adelgaz)\w*"
_UP = r"\b(?:sub|aument|crec|increment|encarec|revaloriz|engord)\w*"
_BEFORE = (r"\b(?:costab|vali|er|cobrab|teni|habi|pesab|medi|gastab|pagab|viv)(?:a|an|ia|ian)\b", r"\bprecio (?:original|inicial|anterior|de antes|sin (?:el |la )?(?:descuento|rebaja))\b", r"\bantes\b")
_WAS = r"\b(?:costab|cobrab|pesab)\w*\b|\b(?:valia|tenia|habia|media|era)n?\b|\bcosto\b"


def _f(x: str) -> str:
    return x.replace(",", ".")


def _hundred(told: str) -> bool:
    return any(float(_f(m["p"])) >= 100 for m in re.finditer(_P, told))


def _split(t: str) -> tuple[str, str] | None:
    cut = t.rfind("¿")
    if cut >= 0:
        rest = t[cut + 1:]
        if "?" in rest and (after := rest.split("?", 1)[1].strip(" .,")):
            return after, rest.split("?", 1)[0]
        return t[:cut].strip(" .,;"), rest.strip(" ?.")
    m = list(re.finditer(r"\b(?:cuant[oa]s?|cual (?:es|era)|calcula|halla)\b", t))
    return (t[:m[-1].start()].strip(" .,;"), t[m[-1].start():].strip(" ?.")) if m and m[-1].start() else None


def _before(told: str, asked: str) -> list[Guess]:
    """La cantidad que se da es la de después del cambio, porque se pregunta por la de antes."""
    pct = list(re.finditer(_P, told))
    rest = re.sub(_P, " ", told)
    amounts = re.findall(rf"(?<![\w.,]){_N}", rest)
    if len(pct) != 1 or len(amounts) != 1 or not any(re.search(p, asked) for p in _BEFORE) or re.search(_WAS, told) or re.search(r"\d", asked):
        return []
    down, up = bool(re.search(_DOWN, told)), bool(re.search(_UP, told))
    if down == up or down and _hundred(told) or re.search(r"\b(?:iva|interes|gana|ganancia|beneficio|al (?:ano|mes|dia)|cada|anual)\b", told) or re.search(r"\b(?:cuanto|que cantidad)\b.*\b(?:rebaj|descont|perd|sub|ahorr)\w*", asked) and "antes" not in asked and not re.search(_BEFORE[1], asked):
        return []
    p, a = _f(pct[0]["p"]), _f(amounts[0])
    money = bool(re.search(r"€|\beuros?\b", told))
    return [Guess("porcentajes", {"calculo": "precio", "precio": a, "porcentajes": [f"-{p}" if down else p], "antes": True} | ({} if money else {"que": "cantidad"}),
                  f"{a} es lo que queda después de {'bajar' if down else 'subir'} el {p} %: para volver atrás se divide, no se {'suma' if down else 'resta'} el {p} %")]


def _whole(told: str, asked: str) -> list[Guess]:
    """«Si 30 es el 15 % de un número, ¿cuál es el número?», «El 20 % de los alumnos son 6. ¿Cuántos alumnos hay?»"""
    m = re.fullmatch(rf"(?:si |sabiendo que )?(?:el )?(?P<a>{_N}) (?:es|son|representan?) (?:el )?{_P} de (?:un|una|el|la|cierto|cierta) (?P<w>numero|cantidad)", told) or \
        re.fullmatch(rf"(?:si |sabiendo que )?(?:el )?{_P} de (?:un|una|cierto|cierta) (?P<w>numero|cantidad) (?:es|vale|son) (?P<a>{_N})", told) or \
        re.fullmatch(rf"(?:si |sabiendo que )?(?:el )?{_P} de (?:los|las|sus|mis) (?P<w>[a-zñ]+)(?: [a-zñ ]+?)? (?:son|es) (?P<a>{_N})(?: (?P=w))?", told)
    if not m or not re.search(rf"\b{m['w']}\b", asked) or not re.match(r"(?:cual|cuant[oa]s?|que|calcula|halla)\b", asked) or re.search(r"\d|\bno\b", asked):
        return []
    a, p = _f(m["a"]), _f(m["p"])
    return [Guess("simplificar", f"{a}/({p}/100)", f"{a} es el {p} % del total: se divide entre {p}/100")] if float(p) > 0 else []


_OTHERS = (("chicos", "chicas"), ("ninos", "ninas"), ("niños", "niñas"), ("hombres", "mujeres"), ("alumnos", "alumnas"), ("aprobados", "suspensos"), ("aprueban", "suspenden"), ("aprobaron", "suspendieron"), ("aprobado", "suspendido"))


def _part(told: str, asked: str) -> list[Guess]:
    """«En una clase de 30, el 40 % son chicos. ¿Cuántas chicas hay?»: la parte, o lo que falta hasta el 100 %."""
    m = re.fullmatch(rf"(?:en |de )?(?:una? |el |la |los |las )?(?:[a-zñ]+ (?:de|hay|con) )?(?P<n>\d+)(?: [a-zñ]+)?,? (?:y )?(?:el |un )?{_P} (?:son |ha |han )?(?P<w>[a-zñ]+)", told) or \
        re.fullmatch(rf"(?:en |de )?(?:una? |el |la |los |las )?(?:[a-zñ]+ (?:de|hay|con) )?(?P<n>\d+)(?: [a-zñ]+)?,? (?:ha |han )?(?P<w>aprobado|suspendido|aprueban|suspenden|aprobaron|suspendieron) (?:el |un )?{_P}", told)
    if not m or re.search(r"\d", asked) or not (q := re.match(r"cuant[oa]s\b(?P<rest>.*)", asked)):
        return []
    said, rest = m["w"], q["rest"]
    other = next((b if said == a else a for a, b in _OTHERS if said in (a, b)), None)
    has = lambda w: bool(w) and bool(re.search(rf"\b{w}\b", rest))  # noqa: E731
    if has(said) == has(other):
        return []
    n, p = m["n"], _f(m["p"])
    left = has(other) != bool(re.search(r"\bno\b", rest))
    if float(p) > 100:
        return []
    if abs((v := int(n) * float(p) / 100) - round(v)) > 1e-9:            # nadie es medio alumno: el enunciado no cuadra
        return []
    return [Guess("simplificar", f"{n}*(1 - {p}/100)" if left else f"{n}*{p}/100", f"Los demás son el {100 - float(p):g} %".replace(".", ",") if left else f"El {p} % de {n}")]


def _after(told: str, asked: str) -> list[Guess]:
    """«Costaban 50 € y se rebajan un 20 %. ¿Cuánto cuestan?», «9000 habitantes crece un 10 %. ¿Cuántos tendrá?»: una sola vez, sin plazos."""
    m = re.fullmatch(rf"(?P<a>[^\d%]*?(?P<n>{_N})[^\d%]*?)(?P<how>\b(?:se |le |les |han |ha )*[a-zñ]+(?: su precio| de precio| de valor)?) (?:en )?(?:un |el )?{_P}", told)
    if not m or not re.search(r"\b(?:cuesta|vale|costar|valdr|tendr|quedan?|habr|ser|medir|pesar|cobrar)\w*|\bahora\b|\bprecio (?:final|nuevo|rebajado)\b", asked) or any(re.search(p, asked) for p in _BEFORE) or re.search(r"\d|\bcada\b|\ban[oñ]os?\b|\bmes", asked):
        return []
    down, up = bool(re.search(_DOWN, m["how"])), bool(re.search(_UP, m["how"]))
    if down == up or down and _hundred(told) or re.search(r"\b(?:tras|despues|iva|interes|anual|cada|anos?|mes|mensual|diario|dia)\b", told):
        return []
    n, p, money = _f(m["n"]), _f(m["p"]), bool(re.search(r"€|\beuros?\b", told))
    return [Guess("porcentajes", {"calculo": "precio", "precio": n, "porcentajes": [f"-{p}" if down else p], "antes": False} | ({} if money else {"que": "cantidad"}), f"{'Bajar' if down else 'Subir'} el {p} % es quedarse con el {100 + (-1 if down else 1) * float(p):g} %")]


def backwards(raw: str) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(raw)).strip(" .!¡")
    if len(t) > 300 or not re.search(r"%|por ciento", t) or re.search(r"\d\.\d{3}(?!\d)", t) or not (parts := _split(t)):
        return []
    for read in (_whole, _part, _before, _after):
        if found := read(*parts):
            return found
    return []


__all__ = ["backwards"]
