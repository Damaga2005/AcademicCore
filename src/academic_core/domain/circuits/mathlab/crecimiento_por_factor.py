# SPDX-License-Identifier: MIT
"""Cantidades que se multiplican por lo mismo cada cierto tiempo: bacterias que se duplican, una semivida, un capital al 5 %.

N(t) = N₀·k^(t/T). Se da la cantidad en un momento, o el tiempo que tarda en llegar a otra.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.trace import Trace


def _q(v: object, que: str) -> Fraction:
    try:
        return Fraction(str(v).replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise C.error("BAD_INPUT", f"«{que}» tiene que ser un número") from None


def _n(x: Fraction | float, cifras: int = 8) -> str:
    if isinstance(x, Fraction) and x.denominator == 1:
        return str(x.numerator)
    if isinstance(x, Fraction) and len(t := f"{float(x):.10g}") < 10 and Fraction(t) == x:
        return t.replace(".", ",")
    return "≈ " + f"{float(x):.{cifras}g}".replace(".", ",")


def _s(x: Fraction) -> str:
    return _n(x).removeprefix("≈ ") if _n(x)[0] != "≈" else f"{x.numerator}/{x.denominator}"


def calcula(inicial: object, factor: object, cada: object, tiempo: object, final: object, trace: Trace) -> dict[str, str]:
    c0, k, cada_ = _q(inicial, "cantidad inicial"), _q(factor, "por cuánto se multiplica"), _q(cada, "cada cuánto")
    if c0 <= 0 or k <= 0 or k == 1 or cada_ <= 0:
        raise C.error("BAD_INPUT", "la cantidad inicial, el factor y el tiempo tienen que ser positivos, y el factor distinto de 1")
    if (tiempo in (None, "")) == (final in (None, "")):
        raise C.error("BAD_INPUT", "hace falta el tiempo o la cantidad final, y solo uno de los dos")
    exponente = "t" if cada_ == 1 else f"(t/{_s(cada_)})"
    ley = f"N(t) = {_s(c0)}·{_s(k) if '/' not in _s(k) else f'({_s(k)})'}^{exponente}"
    trace.metodo("factor.ley", f"Cada {_s(cada_)} de tiempo se multiplica por {_s(k)}", why="tras t, ha pasado eso t/T veces")
    trace.regla("factor.ley", ley)
    if tiempo not in (None, ""):
        t = _q(tiempo, "tiempo")
        veces = t / cada_
        cantidad: Fraction | float = c0 * k ** veces.numerator if veces.denominator == 1 and abs(veces) <= 400 else float(c0) * float(k) ** float(veces)
        vuelta = math.log(float(cantidad) / float(c0)) / math.log(float(k)) * float(cada_)
        if abs(vuelta - float(t)) > 1e-7 * (1 + abs(float(t))):
            raise C.error("DISCREPANT", "al deshacer la cuenta no sale el tiempo")
        trace.regla("factor.cantidad", f"t = {_s(t)}: se multiplica {_s(veces)} veces", after=_n(cantidad))
        return {"Cantidad": _n(cantidad), "Ley": ley}
    fin = _q(final, "cantidad final")
    if fin <= 0 or (fin > c0) != (k > 1) and fin != c0:
        raise C.error("BAD_INPUT", f"{'creciendo' if k > 1 else 'decreciendo'} desde {_s(c0)} no se llega a {_s(fin)}")
    t = math.log(float(fin / c0)) / math.log(float(k)) * float(cada_)
    if abs(float(c0) * float(k) ** (t / float(cada_)) - float(fin)) > 1e-9 * float(fin):
        raise C.error("DISCREPANT", "al poner el tiempo no sale la cantidad")
    redondo = Fraction(round(t * 1000), 1000)
    veces = redondo / cada_
    exacto = veces.denominator == 1 and abs(veces) < 400 and c0 * k ** veces.numerator == fin
    trace.regla("factor.logaritmo", f"{_s(c0)}·{_s(k)}^{exponente} = {_s(fin)}: se toman logaritmos", after=f"t = {'' if cada_ == 1 else _s(cada_) + '·'}ln({_s(fin / c0)})/ln({_s(k)})")
    formula = f"{'' if cada_ == 1 else _s(cada_) + '·'}ln({_s(fin / c0)})/ln({_s(k)})"
    return {"Tiempo": _n(redondo) if exacto else f"{formula} ≈ {f'{t:.8g}'.replace('.', ',')}", "Ley": ley}


__all__ = ["calcula"]
