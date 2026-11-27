# SPDX-License-Identifier: MIT
"""CI-1 (M-MNA): el MNA certificado con pasos de formulación.

No resuelve de otra forma: envuelve `solve_linear_dc` y añade la capa de
pasos (incógnitas, tamaño del sistema, resultado). Es el método general
(dependientes, op-amp, trafo) y el segundo camino de los demás.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.metodo_comun import (
    SolucionDC, a_fraccion, paso_sistema,
)
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.mna.problem import build_mna_problem
from academic_core.domain.circuits.mna.solver import solve_linear_dc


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
                antes=f"{n} nodos + {nvs} corrientes de fuente V",
                despues=f"matriz {n + nvs}×{n + nvs}",
                sustitucion=f"nodos: {', '.join(problema.nodes)}"
                + (f"; fuentes V: {', '.join(problema.vsource_refs)}"
                   if nvs else ""),
                motivo="KCL + restricciones de fuente ideal")
    exacta: dict = {}

    class _Captura:
        """Toma la solución **exacta** (fracciones) que el motor ya calcula: el
        resultado público la redondea a Decimal de 28 cifras."""

        def mna_system(self, unknowns, matrix, rhs):
            exacta["sistema"] = (list(unknowns), [list(f) for f in matrix], list(rhs))

        def linear_outcome(self, status, rank, solution):
            exacta["x"] = solution

    res = solve_linear_dc(circuito, observer=_Captura())
    if "sistema" in exacta:                  # CI-14: las ecuaciones que se resuelven, no solo el tamaño
        inc, mat, z = exacta["sistema"]
        paso_sistema(traza, metodo, "ecuaciones del sistema MNA (A·x = z)", inc,
                     [[Fraction(v) for v in f] for f in mat], [Fraction(v) for v in z],
                     "una fila por KCL de nodo y una por restricción de fuente ideal")
    traza.anade("SOLVE", metodo, f"MNA exacto ({res.status.name})",
                motivo="eliminación exacta sobre racionales")
    if "x" not in exacta or exacta["x"] is None:
        tensiones = {v.node: a_fraccion(v.voltage) for v in res.node_voltages}
        corrientes = {b.ref.upper(): a_fraccion(b.current)
                      for b in res.branch_currents}
        return SolucionDC(tensiones=tensiones, corrientes=corrientes, metodo=metodo)
    # 2026-11-12 (CI-6): antes las tensiones y corrientes salían de ese Decimal de 28
    # cifras (−47/11 llegaba como −4272…273/10²⁷), y el sello las daba por exactas
    tensiones, corrientes = _exactas(problema, exacta["x"], circuito)
    for v in res.node_voltages:              # defensa: el redondeo de lo exacto es lo del motor
        if v.node in tensiones and abs(Fraction(v.voltage.to_base()) - tensiones[v.node]) \
                > Fraction(1, 10 ** 20) * (1 + abs(tensiones[v.node])):
            raise ValueError(f"MNA exacto: V({v.node}) no cuadra con el motor")
    return SolucionDC(tensiones=tensiones, corrientes=corrientes,
                      metodo=metodo)


def _exactas(problema, x, circuito: Circuit) -> tuple:
    """Tensiones y corrientes de rama exactas con los convenios de `mna/solver.py`."""
    def v(net):
        if net == problema.ground:
            return Fraction(0)
        return x[problema.node_index[net]]
    tensiones = {n: x[problema.node_index[n]] for n in problema.nodes}
    tensiones[problema.ground] = Fraction(0)
    por_ref = {c.ref.upper(): c for c in circuito.components}
    memo: dict = {}

    def corriente(ref):
        if ref in memo:
            return memo[ref]
        c = por_ref[ref]
        t = c.type.upper()
        if t == "R":
            i = (v(c.pins["1"]) - v(c.pins["2"])) / Fraction(c.value.to_base())
        elif t in ("V", "E", "H"):
            i = x[problema.vsource_index[c.ref]]
        elif t == "O":
            i = -x[problema.vsource_index[c.ref]]
        elif t == "I":
            i = -Fraction(c.value.to_base())
        elif t == "G":
            i = -(Fraction(c.value.to_base()) * (v(c.parameters["cp"]) - v(c.parameters["cn"])))
        elif t == "F":
            i = -(Fraction(c.value.to_base())
                  * corriente(str(c.parameters["control_ref"]).upper()))
        else:
            raise ValueError(f"{c.ref}: tipo {t!r} sin corriente de rama")
        memo[ref] = i
        return i
    corrientes = {}
    for c in circuito.components:
        if c.type.upper() == "T":
            for leg in ("1", "2"):
                corrientes[f"{c.ref.upper()}:{leg}"] = x[problema.vsource_index[f"{c.ref}:{leg}"]]
        else:
            corrientes[c.ref.upper()] = corriente(c.ref.upper())
    return tensiones, corrientes


__all__ = ["aplicable", "coste", "ejecuta"]
