# SPDX-License-Identifier: MIT
"""T6-2: solver independiente del ``TransformedGraph`` (segundo camino).

Resuelve el circuito representado por un :class:`GrafoTransformado` por análisis
nodal modificado (MNA) **sin** pasar por ``Circuit`` ni por el solver original:
construye la matriz ``A x = z`` a partir de los ``elementos`` del grafo (sus
``params`` y sus ``pins`` a ids de nodo) y la resuelve con
``solve_exact_denso`` (Gauss-Jordan exacto y denso sobre ``Fraction``); desde
el 2026-11-12 el motor usa la eliminación dispersa (``solve_exact``), así que
los dos caminos ya no comparten tampoco el álgebra lineal.

Sirve como **segundo camino** del invariante de §6.4: el resultado debe
coincidir con el del solver original (p. ej. ``solve_linear_dc``) dentro de la
tolerancia declarada. Lo que no se cubre se **declara** (no se aproxima):

- Elementos no lineales (D, Q, M, J) y variantes.
- AC (fasores), transitorio, Laplace.
- Fuentes dependientes (E, G, H, F), op-amp (O), transformador (T), inductor
  como fuente auxiliar.
- Elementos reactivos (C, L) en DC: se asume que el transformado ya los ha
  sustituido (abierto/corto) —el grafo no los contiene en esos modos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from decimal import Decimal

from academic_core.domain.circuits.circuits.grafo_transformado import (
    GrafoTransformado,
)
from academic_core.domain.circuits.mna.linear import (
    solve_exact_denso as solve_exact, LinearSolveStatus,
)
from academic_core.domain.circuits.units import parse_quantity


@dataclass
class ResultadoGrafoDC:
    ok: bool
    motivo: str
    # net -> Fraction (tensión de nodo; la referencia va a 0)
    voltajes: dict = field(default_factory=dict)


_TIERRA = ("0", "GND")


def _a_fraction(cantidad_str: str) -> Fraction:
    q = parse_quantity(cantidad_str)
    base = q.to_base()
    return Fraction(base)


def _referencia(g: GrafoTransformado) -> str | None:
    for n in g.nodos:
        if n.net.upper() in _TIERRA or n.role in ("ground_ac",):
            return n.net
    # virtual ground no es referencia
    return None


def resuelve_dc(g: GrafoTransformado) -> ResultadoGrafoDC:
    """Resuelve el grafo en DC lineal (R, V, I). Devuelve tensiones de nodo."""
    ref = _referencia(g)
    if ref is None:
        return ResultadoGrafoDC(False, "sin nudo de referencia (tierra)")

    net_of_node = {n.id: n.net for n in g.nodos}
    node_ids = [n.id for n in g.nodos if n.net != ref]
    node_index = {nid: i for i, nid in enumerate(node_ids)}

    # fuentes de tensión -> auxiliares
    vsources = [e for e in g.elementos if e.kind.upper() == "V"]
    vsrc_index = {e.id: i for i, e in enumerate(vsources)}

    n = len(node_ids) + len(vsources)
    # matriz A (n x n) y rhs z
    A = [[Fraction(0) for _ in range(n)] for _ in range(n)]
    z = [Fraction(0) for _ in range(n)]

    def idx(nid: str) -> int | None:
        if nid not in net_of_node:
            return None
        net = net_of_node[nid]
        if net == ref:
            return None
        return node_index[nid]

    def stamp_conductance(a: str, b: str, gval: Fraction) -> None:
        ia, ib = idx(a), idx(b)
        if ia is not None:
            A[ia][ia] += gval
        if ib is not None:
            A[ib][ib] += gval
        if ia is not None and ib is not None:
            A[ia][ib] -= gval
            A[ib][ia] -= gval

    for e in g.elementos:
        kind = e.kind.upper()
        if kind == "R":
            try:
                r = _a_fraction(e.params.get("value", ""))
            except Exception as exc:
                return ResultadoGrafoDC(False, f"R {e.id}: {exc}")
            if r == 0:
                return ResultadoGrafoDC(False, f"R {e.id}: valor cero")
            gval = Fraction(1, 1) / r
            a = e.pins.get("1") or e.pins.get("+")
            b = e.pins.get("2") or e.pins.get("-")
            if a is None or b is None:
                return ResultadoGrafoDC(False, f"R {e.id}: pines incompletos")
            stamp_conductance(a, b, gval)

        elif kind == "V":
            # fuente de tensión: V(a)-V(b) = V; auxiliar I
            vval = _a_fraction(e.params.get("value", "0 V"))
            a = e.pins.get("+")
            b = e.pins.get("-")
            if a is None or b is None:
                return ResultadoGrafoDC(False, f"V {e.id}: pines incompletos")
            k = len(node_ids) + vsrc_index[e.id]
            # fila de restricción: V(a)-V(b)-I*k? convención: V(a)-V(b)=V, I aux
            ia, ib = idx(a), idx(b)
            if ia is not None:
                A[k][ia] += Fraction(1)
            if ib is not None:
                A[k][ib] -= Fraction(1)
            z[k] += vval
            # estampado de corriente auxiliar en nodos
            if ia is not None:
                A[ia][k] += Fraction(1)
            if ib is not None:
                A[ib][k] -= Fraction(1)

        elif kind == "I":
            ival = _a_fraction(e.params.get("value", "0 A"))
            a = e.pins.get("+")
            b = e.pins.get("-")
            if a is None or b is None:
                return ResultadoGrafoDC(False, f"I {e.id}: pines incompletos")
            # convención: corriente sale del + y entra por el -
            ia, ib = idx(a), idx(b)
            if ia is not None:
                z[ia] += ival
            if ib is not None:
                z[ib] -= ival

        else:
            return ResultadoGrafoDC(
                False, f"elemento no soportado en el solver del grafo: "
                       f"{e.id} ({kind})")

    # resolver
    sol = solve_exact(A, z)
    if sol.status != LinearSolveStatus.UNIQUE or sol.solution is None:
        return ResultadoGrafoDC(False, f"sistema: {sol.status}")
    x = sol.solution

    # mapear
    voltajes = {ref: Fraction(0)}
    for nid in node_ids:
        net = net_of_node[nid]
        voltajes[net] = Fraction(x[node_index[nid]])
    return ResultadoGrafoDC(True, "ok", voltajes)
