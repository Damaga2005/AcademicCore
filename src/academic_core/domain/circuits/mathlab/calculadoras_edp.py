# SPDX-License-Identifier: MIT
"""Calculadoras de edp, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_edp.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: edp.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _finalizar,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _edp_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import edp as EDP

    e = _diccionario(peticion.entrada, "edp")
    tipo = str(e.get("tipo", e.get("calculo", "laplace")))
    trace = Trace()
    a = float(e.get("a", 1.0))
    b = float(e.get("b", 1.0))

    if tipo in ("laplace", "laplace_2d"):
        f_arriba = str(e.get("f_arriba", e.get("u_arriba", "sin(pi*x)")))
        modos = int(e.get("modos", 5))
        r = EDP.laplace_rectangulo(a=a, b=b, f_arriba=f_arriba, n_modos=modos, trace=trace)
        return _finalizar(peticion, trace, r.solucion_texto, sello=r.sello)
    elif tipo in ("calor", "calor_2d"):
        k = float(e.get("k", e.get("difusividad", 1.0)))
        u0 = str(e.get("u0", "sin(pi*x)*sin(pi*y)"))
        t = float(e.get("t", 0.1))
        r = EDP.calor_2d(a=a, b=b, difusividad=k, u0_expr=u0, t_val=t, trace=trace)
        return _finalizar(peticion, trace, r.solucion_texto, sello=r.sello)
    elif tipo in ("ondas", "ondas_2d"):
        c = float(e.get("c", 1.0))
        u0 = str(e.get("u0", "sin(pi*x)*sin(pi*y)"))
        t = float(e.get("t", 0.1))
        r = EDP.ondas_2d(a=a, b=b, c=c, u0_expr=u0, t_val=t, trace=trace)
        return _finalizar(peticion, trace, r.solucion_texto, sello=r.sello)
    else:
        raise C.error("BAD_INPUT", f"tipo de EDP desconocido «{tipo}»")


C.registrar("edp", _edp_calc)
