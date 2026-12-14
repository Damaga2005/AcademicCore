# SPDX-License-Identifier: MIT
"""Calculadoras de matlab y octave, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_matlab.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: matlab, octave.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _finalizar,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _matlab_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import matlab_compat as MC

    e = _diccionario(peticion.entrada, "matlab") if isinstance(peticion.entrada, dict) \
        else {"codigo": peticion.entrada}
    codigo = str(e.get("codigo", e.get("script", e.get("expr", ""))))
    trace = Trace()

    r = MC.evaluar_matlab(codigo, trace=trace)
    return _finalizar(peticion, trace, r.resumen(), aproximado=None, sello=r.sello)


C.registrar("matlab", _matlab_calc)
C.registrar("octave", _matlab_calc)
