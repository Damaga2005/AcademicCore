# SPDX-License-Identifier: MIT
"""En qué zona está cada diodo y cada transistor según lo que vale una fuente.

Se resuelve el circuito (:func:`tramos_bjt.solve_piecewise_bjt`: MOS con su OP de nivel 1, diodos y BJT a tramos) en puntos
repartidos por el recorrido, y donde el conjunto de estados cambia se parte el hueco hasta ``tolerancia``. Es numérico, no exacto:
un tramo más estrecho que el paso del muestreo puede perderse. Los puntos que el motor no resuelve, o resuelve de dos maneras, se
devuelven aparte y no cuentan para ningún tramo.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.tramos import EntradaInvalida, ModeloInconsistente, _con_entrada
from academic_core.domain.circuits.circuits.tramos_bjt import solve_piecewise_bjt


@dataclass(frozen=True)
class EstadosBarrido:
    fuente: str
    tramos: tuple                                 # ((desde, hasta, {ref: estado}), ...); las fronteras, a ``tolerancia``
    muestras: int
    tolerancia: Fraction
    puntos_sin_resolver: tuple = ()


def estados_en_barrido(circuito, modelos: dict, fuente: str, desde, hasta, muestras: int = 61, tolerancia=None) -> EstadosBarrido:
    """Los tramos de ``fuente`` en ``[desde, hasta]`` y el estado de cada pieza en cada uno. MOS: ``cutoff``, ``triode``, ``saturation``."""
    desde, hasta = Fraction(desde), Fraction(hasta)
    if hasta <= desde:
        raise EntradaInvalida("el intervalo de la entrada debe tener desde < hasta")
    if muestras < 2:
        raise EntradaInvalida("hacen falta al menos 2 muestras")
    if not any(c.ref.upper() == fuente.upper() for c in circuito.components):
        raise EntradaInvalida(f"no hay ninguna fuente {fuente} en {circuito.name}")
    tolerancia = (hasta - desde) / 10 ** 6 if tolerancia is None else Fraction(tolerancia)
    if tolerancia <= 0:
        raise EntradaInvalida("la tolerancia tiene que ser positiva")
    perdidos = []

    def estado(x: Fraction) -> tuple | None:
        try:
            s = solve_piecewise_bjt(_con_entrada(circuito, fuente, Decimal(x.numerator) / Decimal(x.denominator)), modelos)
        except ModeloInconsistente:
            s = None
        if s is None or s.sin_resolver or s.alternativas:
            perdidos.append(x)
            return None
        return tuple(sorted({**{r: m["region"] for r, m in s.mos.items()}, **s.estados}.items()))

    def fronteras(a, ea, b, eb) -> list:
        """``[(x, estado desde x)]`` de los cambios que hay entre a y b."""
        if ea == eb:
            return []
        if b - a <= tolerancia:
            return [((a + b) / 2, eb)]
        for k in (8, 9, 7, 11, 5):
            m = a + (b - a) * k / 16
            em = estado(m)
            if em is not None:
                return fronteras(a, ea, m, em) + fronteras(m, em, b, eb)
        return [((a + b) / 2, eb)]

    puntos = [(x, e) for x, e in ((x, estado(x)) for x in (desde + (hasta - desde) * k / (muestras - 1) for k in range(muestras))) if e is not None]
    if len(puntos) < 2:
        raise ModeloInconsistente("el motor no resuelve el circuito en este recorrido", ())
    cambios = [(puntos[0][0], puntos[0][1])]
    for (a, ea), (b, eb) in zip(puntos, puntos[1:]):
        cambios += fronteras(a, ea, b, eb)
    fines = [x for x, _e in cambios[1:]] + [puntos[-1][0]]
    tramos: list = []
    for (x, e), fin in zip(cambios, fines):
        if fin - x <= 4 * tolerancia:                       # el punto justo de una frontera no es una zona
            continue
        if tramos and tramos[-1][2] == dict(e):
            tramos[-1] = (tramos[-1][0], fin, dict(e))
        else:
            tramos.append((x, fin, dict(e)))
    return EstadosBarrido(fuente.upper(), tuple(tramos), muestras, tolerancia, tuple(perdidos))


__all__ = ["EstadosBarrido", "estados_en_barrido"]
