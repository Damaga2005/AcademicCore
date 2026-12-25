# SPDX-License-Identifier: MIT
"""Que al menos dos coincidan: cumpleaños, números elegidos al azar. n personas y d días igual de probables."""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.trace import Trace

MAX = 2000


def calcula(personas: object, dias: object, trace: Trace) -> dict[str, str]:
    try:
        n, d = int(str(personas)), int(str(365 if dias in (None, "") else dias))
    except ValueError as e:
        raise C.error("BAD_INPUT", "las personas y los días se cuentan con números enteros") from e
    if not 1 <= n <= MAX or not 1 <= d <= 10**6:
        raise C.error("BAD_INPUT", f"de 1 a {MAX} personas, y hasta un millón de días")
    trace.metodo("coincidencias.contrario", "Se cuenta lo contrario: que todos sean distintos", why="«al menos dos iguales» reúne muchos casos; «todos distintos» es uno solo")
    distintos = Fraction(1)
    for k in range(n):
        distintos *= Fraction(max(d - k, 0), d)
    trace.regla("coincidencias.producto", f"Todos distintos: {d}/{d} · {d - 1}/{d} · … ({'un factor' if n == 1 else f'{n} factores'}) ≈ {float(distintos):.10g}", why="cada uno tiene un día menos para elegir que el anterior")
    # segundo camino: variaciones entre todas las listas posibles
    if distintos != Fraction(math.perm(d, n), d**n):
        raise C.error("DISCREPANT", "contando las listas no sale lo mismo")
    trace.verificacion("coincidencias.listas", f"Contando todas las listas de {n} días posibles sale lo mismo")
    p = 1 - distintos
    def coma(v: Fraction) -> str:
        return str(v) if len(str(v)) <= 20 else f"≈ {float(v):.10g}".replace(".", ",")
    mitad, falta = 1, Fraction(1)
    while falta > Fraction(1, 2):
        falta *= Fraction(d - mitad, d)
        mitad += 1
        if mitad > MAX:
            break
    out = {"Al menos dos coinciden": coma(p), "Todos distintos": coma(distintos)}
    return out | ({"Con más de la mitad de probabilidad, desde": f"{mitad} personas"} if d > 1 and mitad <= MAX and falta < Fraction(1, 2) else {})


__all__ = ["calcula"]
