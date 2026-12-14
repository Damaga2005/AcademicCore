# SPDX-License-Identifier: MIT
"""Calculadoras de hilbert y proyeccion_l2, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_hilbert.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: hilbert, proyeccion_l2.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _ent_campo,
    _finalizar,
    _num_campo,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _hilbert_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import hilbert as HB

    e = _diccionario(peticion.entrada, "hilbert") if isinstance(peticion.entrada, dict) \
        else {"f": peticion.entrada}
    f_str = str(e.get("f", e.get("expr", e.get("funcion", "exp(x)"))))
    a = _num_campo(e.get("a", e.get("desde", 0.0)), "a")
    b = _num_campo(e.get("b", e.get("hasta", 1.0)), "b")
    grado = _ent_campo(e.get("grado", e.get("n", 2)), "grado")
    var = str(e.get("var", "x"))
    comparar_taylor = bool(e.get("taylor", e.get("comparar_taylor", True)))
    trace = Trace()

    r = HB.proyeccion_l2(f_str, a, b, grado=grado, var=var, comparar_taylor=comparar_taylor, trace=trace)
    return _finalizar(peticion, trace, r.resumen(), aproximado=r.error_cuadratico_medio, sello=r.sello)


C.registrar("hilbert", _hilbert_calc)
C.registrar("proyeccion_l2", _hilbert_calc)
