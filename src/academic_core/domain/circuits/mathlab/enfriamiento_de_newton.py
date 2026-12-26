# SPDX-License-Identifier: MIT
"""Ley de enfriamiento de Newton: T′ = −k·(T − A). Con la temperatura en dos momentos, o con k, la de otro momento o cuánto se tarda en llegar a una."""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.crecimiento_por_factor import _n, _q, _s
from academic_core.domain.circuits.mathlab.trace import Trace


def _integra(t0: float, ambiente: float, k: float, hasta: float) -> float:
    """La ecuación T′ = −k(T − A) paso a paso (Runge y Kutta), sin usar la solución."""
    pasos = max(200, min(20000, int(200 * abs(k * hasta)) + 1))
    h, T = hasta / pasos, t0
    f = lambda v: -k * (v - ambiente)  # noqa: E731
    for _ in range(pasos):
        a = f(T)
        b = f(T + h * a / 2)
        c = f(T + h * b / 2)
        T += h * (a + 2 * b + 2 * c + f(T + h * c)) / 6
    return T


def calcula(inicial: object, ambiente: object, trace: Trace, momento: object = None, temperatura: object = None, k: object = None, tiempo: object = None, final: object = None) -> dict[str, str]:
    t0, amb = _q(inicial, "temperatura inicial"), _q(ambiente, "temperatura del ambiente")
    if t0 == amb:
        raise C.error("BAD_INPUT", "si está a la temperatura del ambiente, no cambia")
    trace.metodo("newton.enfriamiento", "Lo que cambia es la diferencia con el ambiente", why="se enfría tanto más deprisa cuanto mayor es la diferencia: esa diferencia baja en la misma proporción en tiempos iguales")
    if k in (None, ""):
        if momento in (None, "") or temperatura in (None, ""):
            raise C.error("BAD_INPUT", "hace falta k, o la temperatura en otro momento")
        t1, T1 = _q(momento, "momento"), _q(temperatura, "temperatura")
        razon = (T1 - amb) / (t0 - amb)
        if t1 <= 0 or not 0 < razon < 1:
            raise C.error("BAD_INPUT", f"en ese momento la temperatura tiene que estar entre {_s(t0)} y {_s(amb)}, sin llegar a ninguna")
        k_ = -math.log(float(razon)) / float(t1)
        trace.regla("newton.razon", f"en {_s(t1)}, la diferencia pasa de {_s(t0 - amb)} a {_s(T1 - amb)}: se multiplica por {razon}")
        ley = f"T(t) = {_s(amb)} {'+' if t0 > amb else '-'} {_s(abs(t0 - amb))}·({razon})^(t/{_s(t1)})"
        veces = lambda t: razon ** int(t / t1) if (t / t1).denominator == 1 and t / t1 <= 200 else float(razon) ** float(t / t1)  # noqa: E731
        en_k = f"k = ln({1 / razon})/{_s(t1)} ≈ {f'{k_:.8g}'.replace('.', ',')}" if t1 != 1 else f"k = ln({1 / razon}) ≈ {f'{k_:.8g}'.replace('.', ',')}"
    else:
        kq = _q(k, "k")
        if kq <= 0:
            raise C.error("BAD_INPUT", "k tiene que ser positiva")
        k_, razon, t1 = float(kq), None, None
        ley = f"T(t) = {_s(amb)} {'+' if t0 > amb else '-'} {_s(abs(t0 - amb))}·e^(-{_s(kq)}·t)"
        veces = lambda t: math.exp(-k_ * float(t))  # noqa: E731
        en_k = f"k = {_s(kq)}"
    trace.regla("newton.ley", ley)
    out: dict[str, str] = {}
    if tiempo not in (None, ""):
        t = _q(tiempo, "tiempo")
        if t < 0:
            raise C.error("BAD_INPUT", "el tiempo no puede ser negativo")
        v = veces(t)
        T = amb + (t0 - amb) * v if isinstance(v, Fraction) else float(amb) + float(t0 - amb) * v
        out["Temperatura"] = _n(T) if not isinstance(T, Fraction) or T.denominator == 1 or not _n(T).startswith("≈") else f"{T} {_n(T)}"
        comprobado, espera = float(t), float(T)
    elif final not in (None, ""):
        fin = _q(final, "temperatura final")
        parte = (fin - amb) / (t0 - amb)
        if not 0 < parte <= 1:
            raise C.error("BAD_INPUT", f"entre {_s(t0)} y {_s(amb)} no se pasa por {_s(fin)}" + (": al ambiente no se llega nunca del todo" if parte == 0 else ""))
        t_ = -math.log(float(parte)) / k_
        out["Tiempo"] = (f"{'' if t1 == 1 else _s(t1) + '·'}ln({parte})/ln({razon})" if razon is not None else f"ln({1 / parte})/{_s(_q(k, 'k'))}") + f" ≈ {f'{t_:.8g}'.replace('.', ',')}" if parte != 1 else "0"
        comprobado, espera = t_, float(fin)
    else:
        comprobado, espera = 1 / k_, float(amb) + float(t0 - amb) / math.e
    if abs(_integra(float(t0), float(amb), k_, comprobado) - espera) > 1e-6 * (1 + abs(float(t0 - amb))):
        raise C.error("DISCREPANT", "integrando la ecuación paso a paso no sale lo mismo")
    trace.verificacion("newton.paso_a_paso", "integrando T′ = −k·(T − A) paso a paso sale lo mismo")
    return out | {"Ley": ley, "Constante": en_k}


__all__ = ["calcula"]
