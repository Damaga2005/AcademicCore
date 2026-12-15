# SPDX-License-Identifier: MIT
"""Calculadoras de ieee754, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_ieee754.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: ieee754, ieee754_operacion.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _finalizar,
    _num_campo,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _ieee754_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import ieee754 as IE

    e = _diccionario(peticion.entrada, "ieee754") if isinstance(peticion.entrada, dict) \
        else {"numero": peticion.entrada}
    calc = str(e.get("calculo", peticion.operacion))
    trace = Trace()
    prec = str(e.get("precision", "single"))

    if calc in ("ieee754", "ieee754_bits") and "op" not in e and "operacion" not in e:
        if "bits" in e or "hex" in e:
            s = str(e.get("bits", e.get("hex", "0x3F800000")))
            val = IE.desde_ieee754(s, precision=prec, trace=trace)
            r = IE.a_ieee754(val, precision=prec, trace=trace)
            return _finalizar(peticion, trace, r.resumen(), aproximado=val, sello=r.sello)
        else:
            num = e.get("numero", e.get("x", 0.0))
            if not isinstance(num, str):
                num = _num_campo(num, "numero")
            r = IE.a_ieee754(num, precision=prec, trace=trace)
            return _finalizar(peticion, trace, r.resumen(), aproximado=r.valor, sello=r.sello)
    elif calc in ("ieee754_operacion", "operacion_ieee754") or "op" in e:
        a = _num_campo(e.get("a", 0.0), "a")
        b = _num_campo(e.get("b", 0.0), "b")
        op = str(e.get("op", e.get("operacion", "+")))
        r_op = IE.operacion_ieee754(a, b, op=op, precision=prec, trace=trace)
        return _finalizar(peticion, trace, r_op.resumen(), aproximado=r_op.resultado, sello=r_op.sello)
    else:
        raise C.error("BAD_INPUT", f"cálculo de IEEE 754 desconocido «{calc}»")


C.registrar("ieee754", _ieee754_calc)
C.registrar("ieee754_operacion", _ieee754_calc)
