# SPDX-License-Identifier: MIT
"""Calculadoras de trayectorias, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_trayectorias.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: trayectorias_ortogonales, trayectorias.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _finalizar,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _trayectorias_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import trayectorias as TR

    e = _diccionario(peticion.entrada, "trayectorias") if isinstance(peticion.entrada, dict) \
        else {"ecuacion": peticion.entrada}
    ec = str(e.get("ecuacion", e.get("familia", e.get("expr", "x^2 + y^2 = 2*c*x"))))
    c_const = str(e.get("c", e.get("constante", "")))
    coord = str(e.get("coord", e.get("tipo", "polares" if re.match(r"\s*r\b", ec) and "x" not in ec.replace("exp", "") else "cartesianas")))
    vx = str(e.get("x", e.get("var_x", "x")))
    vy = str(e.get("y", e.get("var_y", "y")))
    trace = Trace()

    r = TR.trayectorias_ortogonales(ec, constante=c_const, coord=coord, var_x=vx, var_y=vy, trace=trace)
    return _finalizar(peticion, trace, r.resumen(), sello=r.sello)


C.registrar("trayectorias_ortogonales", _trayectorias_calc)
C.registrar("trayectorias", _trayectorias_calc)
