# SPDX-License-Identifier: MIT
"""CI-1 (M-MNA): el MNA certificado con pasos de formulación.

No resuelve de otra forma: envuelve `solve_linear_dc` y añade la capa de
pasos (incógnitas, tamaño del sistema, resultado). Es el método general
(dependientes, op-amp, trafo) y el segundo camino de los demás.
"""

from __future__ import annotations

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits.metodo_comun import (
    SolucionDC, a_fraccion,
)
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.mna.problem import build_mna_problem
from academic_core.domain.engineering.mna.solver import solve_linear_dc


def aplicable(circuito: Circuit, perfil) -> tuple[bool, str]:
    if perfil.reactivos or perfil.nolineales:
        return False, "no es lineal DC"
    return True, "general: siempre aplicable en lineal"


def coste(perfil) -> int:
    return perfil.coste_mna


def ejecuta(circuito: Circuit, perfil, traza: Traza,
             metodo: str = "MNA") -> SolucionDC:
    problema = build_mna_problem(circuito)
    n = len(problema.nodes)
    nvs = len(problema.vsource_refs)
    traza.anade("FORMULATE", metodo, "sistema MNA",
                antes=f"{n} nudos + {nvs} corrientes de fuente V",
                despues=f"matriz {n + nvs}×{n + nvs}",
                sustitucion=f"nudos: {', '.join(problema.nodes)}"
                + (f"; fuentes V: {', '.join(problema.vsource_refs)}"
                   if nvs else ""),
                motivo="KCL + restricciones de fuente ideal")
    res = solve_linear_dc(circuito)
    traza.anade("SOLVE", metodo, f"MNA exacto ({res.status.name})",
                motivo="eliminación exacta sobre racionales")
    tensiones = {v.node: a_fraccion(v.voltage) for v in res.node_voltages}
    corrientes = {b.ref.upper(): a_fraccion(b.current)
                  for b in res.branch_currents}
    return SolucionDC(tensiones=tensiones, corrientes=corrientes,
                      metodo=metodo)


__all__ = ["aplicable", "coste", "ejecuta"]
