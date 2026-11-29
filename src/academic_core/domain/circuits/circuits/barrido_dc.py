# SPDX-License-Identifier: MIT
"""La entrada de continua que da una salida pedida (2026-11-29).

Pregunta típica de examen de polarización: «¿qué V_GG hace V_OUT = 0?». El motor resuelve el
punto de trabajo (``solve_nonlinear_dc``) para cada valor de la fuente y busca por bisección el
valor que da la tensión pedida en el nodo. Exige un único cruce en el intervalo dado (muestreo de
41 puntos): si hay varios o ninguno, falla cerrado. Segundo camino: el punto de trabajo con la
entrada hallada se vuelve a resolver desde cero y debe dar la salida pedida a ``tol``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import Quantity, parse_unit


@dataclass(frozen=True)
class EntradaHallada:
    valor: Decimal              # V (o A) de la fuente
    salida: Decimal             # tensión del nodo con ese valor
    comprobacion: str


def _con(circuito: Circuit, ref: str, valor: Decimal) -> Circuit:
    nuevo = Circuit(circuito.name)
    for c in circuito.components:
        if c.ref == ref:
            nuevo.add(Component(c.ref, c.type, Quantity(valor, parse_unit(c.value.unit.base)),
                                dict(c.pins), dict(c.parameters or {})))
        else:
            nuevo.add(c)
    return nuevo


def tension_dc(circuito: Circuit, nodo: str) -> Decimal:
    """Tensión de continua de ``nodo`` (punto de trabajo con ``limit_junctions``)."""
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    r = solve_nonlinear_dc(circuito, limit_junctions=True)
    if r.status.name != "CONVERGED":
        raise EntradaInvalida(f"el punto de trabajo no converge: {r.status.name}")
    v = next((nv.voltage.value for nv in r.node_voltages if nv.node == nodo), None)
    if v is None:
        raise EntradaInvalida(f"no hay nodo {nodo}")
    return Decimal(v)


def entrada_para_salida(circuito: Circuit, fuente: str, nodo: str, objetivo, *, desde, hasta,
                        tol="1e-9") -> EntradaHallada:
    """Valor de la fuente ``fuente`` que pone ``nodo`` a ``objetivo`` (V), buscado en ``[desde, hasta]``."""
    if not any(c.ref == fuente and c.type.upper() in ("V", "I") for c in circuito.components):
        raise EntradaInvalida(f"no hay fuente independiente {fuente}")
    obj, a, b, t = (Decimal(str(x)) for x in (objetivo, desde, hasta, tol))
    if not a < b:
        raise EntradaInvalida("desde < hasta")
    f = lambda x: tension_dc(_con(circuito, fuente, x), nodo) - obj  # noqa: E731
    muestras = [a + (b - a) * k / 40 for k in range(41)]
    signos = [f(x) > 0 for x in muestras]
    cruces = sum(1 for p, q in zip(signos, signos[1:]) if p != q)
    if cruces != 1:
        raise EntradaInvalida(f"en [{a}, {b}] hay {cruces} cruces con {obj} V: da un intervalo con uno solo")
    i = next(k for k in range(40) if signos[k] != signos[k + 1])
    lo, hi, s_lo = muestras[i], muestras[i + 1], signos[i]
    for _ in range(80):
        m = (lo + hi) / 2
        if (f(m) > 0) == s_lo:
            lo = m
        else:
            hi = m
    x = (lo + hi) / 2
    salida = tension_dc(_con(circuito, fuente, x), nodo)
    if abs(salida - obj) > t * max(Decimal(1), abs(obj)):
        raise EntradaInvalida("la bisección no alcanzó la salida pedida")
    return EntradaHallada(x, salida, f"punto de trabajo con {fuente} = {x}: {nodo} = {salida} V; un único cruce en 41 muestras")


__all__ = ["EntradaHallada", "entrada_para_salida", "tension_dc"]
