# SPDX-License-Identifier: MIT
"""CI-1 (M-SUP): superposición por linealidad, con cada aporte visible.

Cada fuente independiente resuelve su subcircuito (las demás anuladas a
cero SIN tocar la topología: V→0 V, I→0 A; las dependientes se conservan
activas, como manda la teoría) y la solución es la suma. Método didáctico:
solo se elige a petición o con objetivo APORTES.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac,
)
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.mna.solver import solve_linear_dc


def aplicable(circuito: Circuit, perfil) -> tuple[bool, str]:
    if perfil.reactivos or perfil.nolineales:
        return False, "no es lineal DC"
    n = perfil.n_fuentes_v + perfil.n_fuentes_i
    if n < 2:
        return (False, "con menos de dos fuentes independientes no hay "
                       "nada que superponer")
    return True, (f"{n} fuentes independientes: un subcircuito por fuente, "
                  f"las dependientes siempre activas")


def coste(perfil) -> int:
    n = perfil.n_fuentes_v + perfil.n_fuentes_i
    return n * perfil.coste_mna


def _anulado(circuito: Circuit, activa: str) -> Circuit:
    """Copia con las demás independientes a cero (topología intacta)."""
    from academic_core.domain.engineering.units import Quantity
    from decimal import Decimal
    copia = Circuit(f"{circuito.name}+{activa}")
    for c in circuito.components:
        t = c.type.upper()
        if c.ref.upper() == activa.upper():
            copia.add(c)
        elif t == "V":
            copia.add(replace(c, value=Quantity(Decimal(0), c.value.unit)))
        elif t == "I":
            copia.add(replace(c, value=Quantity(Decimal(0), c.value.unit)))
        else:
            copia.add(c)
    return copia


def ejecuta(circuito: Circuit, perfil, traza: Traza,
             metodo: str = "SUPERPOSICION") -> SolucionDC:
    fuentes = sorted(perfil.refs_v + perfil.refs_i)
    parciales: list[SolucionDC] = []
    for f in fuentes:
        sub = _anulado(circuito, f)
        res = solve_linear_dc(sub)
        traza.anade("SOLVE", metodo, f"subcircuito solo con {f}",
                    antes=f"solo {f} activa, resto a cero",
                    despues="; ".join(
                        f"V({v.node})={v.voltage.format()}"
                        for v in res.node_voltages if v.node != perfil.ref),
                    motivo="linealidad: cada fuente aporta lo suyo")
        parciales.append(SolucionDC(
            tensiones={v.node: a_fraccion(v.voltage)
                       for v in res.node_voltages},
            corrientes={b.ref.upper(): a_fraccion(b.current)
                        for b in res.branch_currents},
            metodo=f"{metodo}+{f}"))
    total_t: dict[str, Fraction] = {}
    total_c: dict[str, Fraction] = {}
    for p in parciales:
        for k, v in p.tensiones.items():
            total_t[k] = total_t.get(k, Fraction(0)) + v
        for k, v in p.corrientes.items():
            total_c[k] = total_c.get(k, Fraction(0)) + v
    traza.anade("SOLVE", metodo, "suma de aportes",
                despues="; ".join(
                    f"V({k})={fmt_frac(v, 'V')}" for k, v in
                    sorted(total_t.items()) if k != perfil.ref),
                motivo="la respuesta lineal es la suma de las respuestas")
    return SolucionDC(tensiones=total_t, corrientes=total_c, metodo=metodo)


__all__ = ["aplicable", "coste", "ejecuta"]
