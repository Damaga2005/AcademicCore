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

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac,
)
from academic_core.domain.circuits.circuits.pasos import Traza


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
    from academic_core.domain.circuits.units import Quantity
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


_DEPENDIENTES = ("E", "F", "G", "H")


def que_se_anula(circuito: Circuit, activa: str) -> str:
    """CI-14 (§16.1): qué fuentes se anulan en el subcircuito de `activa`, en qué se convierten
    y por qué; las dependientes se nombran como activas."""
    partes = []
    for c in circuito.components:
        t = c.type.upper()
        if c.ref.upper() == activa.upper():
            continue
        if t == "V":
            partes.append(f"{c.ref} se anula: 0 V es un cortocircuito (fija tensión nula entre sus bornes)")
        elif t == "I":
            partes.append(f"{c.ref} se anula: 0 A es un circuito abierto (no deja pasar corriente)")
    dep = [c.ref for c in circuito.components if c.type.upper() in _DEPENDIENTES]
    if dep:
        partes.append(f"{', '.join(dep)} siguen activas: una dependiente no es una excitación, "
                      "responde a la red")
    return "; ".join(partes) if partes else "no hay otras fuentes que anular"


def ejecuta(circuito: Circuit, perfil, traza: Traza,
             metodo: str = "SUPERPOSICION") -> SolucionDC:
    from academic_core.domain.circuits.circuits import metodo_mna
    fuentes = sorted(perfil.refs_v + perfil.refs_i)
    parciales: list[SolucionDC] = []
    for f in fuentes:
        sub = _anulado(circuito, f)
        # 2026-11-27 (CI-14): antes cada aporte salía del Decimal de 28 cifras del motor y la
        # suma no era exacta (V(C) = 6818…819/10²⁷ en vez de 75/11); el MNA exacto de
        # `metodo_mna` devuelve las fracciones que el motor ya calcula
        res = metodo_mna.ejecuta(sub, perfil, Traza(), metodo=f"{metodo}+{f}")
        traza.anade("SOLVE", metodo, f"subcircuito solo con {f}",
                    antes=f"solo {f} activa; {que_se_anula(circuito, f)}",
                    despues="; ".join(
                        f"V({k})={fmt_frac(v, 'V')}"
                        for k, v in sorted(res.tensiones.items()) if k != perfil.ref),
                    motivo="linealidad: cada fuente aporta lo suyo")
        parciales.append(res)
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
