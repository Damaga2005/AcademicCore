# SPDX-License-Identifier: MIT
"""Utilidades de construcción de circuitos y medida con el MNA de producción (uso interno de los cálculos AN)."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.ac import magnitude, solve_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.units import Quantity, parse_unit

_U = {"R": "ohm", "C": "F", "L": "H", "V": "V", "I": "A", "G": "S", "H": "ohm", "E": "1", "F": "1"}


def q(x, u):
    return Quantity(Decimal(x), parse_unit(u))


_ALIAS: dict = {}
_CONTADOR = 1000


def add(c: Circuit, tipo: str, alias: str, val, pins: dict, **params):
    """Añade un componente con un nombre legible (``alias``); la referencia real es ``<tipo><número>``.

    ``control_ref`` puede darse por alias. Los alias se resuelven también en ``dc`` (corrientes de rama).
    """
    global _CONTADOR
    mapa = _ALIAS.setdefault(id(c), {"_c": c})
    if mapa["_c"] is not c:                       # id reutilizado por otro objeto: se reinicia
        mapa.clear(); mapa["_c"] = c
    _CONTADOR += 1                                # contador global: las referencias nunca chocan entre circuitos
    ref = f"{tipo}{_CONTADOR}"
    mapa[alias] = ref
    if "control_ref" in params:
        params["control_ref"] = mapa.get(params["control_ref"], params["control_ref"])
    c.add(Component(ref, tipo, None if tipo in ("O", "D", "Q", "M") else q(val, _U[tipo]), pins,
                    parameters=dict(params)))
    return ref


def dc(c: Circuit):
    r = solve_linear_dc(c)
    if r.status.name != "SOLVED":
        raise RuntimeError(f"el MNA no resolvió el circuito: {r.status.name}")
    v = {n.node: n.voltage.value for n in r.node_voltages}
    i = {b.ref: b.current.value for b in r.branch_currents}
    for alias, ref in _ALIAS.get(id(c), {}).items():
        if not alias.startswith("_") and ref in i:
            i.setdefault(alias, i[ref])
    return v, i


def ac_mag(c: Circuit, f, nodo: str) -> Decimal:
    return magnitude(solve_ac(c, q(f, "Hz")).voltage_of(nodo))


def menos3db(c: Circuit, nodo: str, f_ref, f_lo, f_hi, bajo: bool, iters: int = 70):
    """Frecuencia de −3 dB respecto de ``|V_nodo(f_ref)|`` por bisección geométrica sobre ``solve_ac``.

    ``bajo``: el módulo crece con la frecuencia en ``[f_lo, f_hi]`` (corte inferior); si no, decrece.
    """
    ref = ac_mag(c, f_ref, nodo)
    if ref == 0:                       # sin señal, la bisección devolvía un extremo del intervalo como si fuera el corte
        raise ValueError(f"la salida {nodo} es nula a {f_ref} Hz: no hay un corte que buscar")
    objetivo = ref / Decimal(2).sqrt()
    lo, hi = Decimal(f_lo), Decimal(f_hi)
    for _ in range(iters):
        mid = (lo * hi).sqrt()
        g = ac_mag(c, mid, nodo)
        if (g < objetivo) == bajo:
            lo = mid
        else:
            hi = mid
    return (lo * hi).sqrt()
