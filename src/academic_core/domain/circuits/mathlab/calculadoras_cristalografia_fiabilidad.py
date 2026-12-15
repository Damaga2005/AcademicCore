# SPDX-License-Identifier: MIT
"""Calculadoras de cristalografia, bragg y fiabilidad, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_cristalografia_fiabilidad.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: cristalografia, bragg, fiabilidad.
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


def _fiabilidad_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import cristalografia, fiabilidad

    e = _diccionario(peticion.entrada, "fiabilidad") if isinstance(peticion.entrada, dict) \
        else {"h": peticion.entrada}
    calc = str(e.get("calculo", peticion.operacion))
    trace = Trace()

    if calc in ("bragg", "cristalografia", "difraccion"):
        lam = _num_campo(e.get("lambda", e.get("longitud_onda", 1.54)), "lambda")
        h = _ent_campo(e.get("h", 1), "h")
        k = _ent_campo(e.get("k", 0), "k")
        l = _ent_campo(e.get("l", 0), "l")
        a = _num_campo(e.get("a", 1.0), "a")
        b = _num_campo(e["b"], "b") if "b" in e else None
        c = _num_campo(e["c"], "c") if "c" in e else None
        orden = _ent_campo(e.get("orden", e.get("n", 1)), "orden")
        red = str(e.get("red", e.get("tipo_red", "cubica")))
        r_bragg = cristalografia.bragg(lam, h, k, l, a=a, b=b, c=c, orden=orden, tipo_red=red, trace=trace)
        return _finalizar(peticion, trace, r_bragg.resumen(), aproximado=r_bragg.angulo_dos_theta_deg, sello=r_bragg.sello)
    elif calc in ("fiabilidad", "fiabilidad_sistema"):
        top = str(e.get("topologia", "serie"))
        comps = e.get("componentes", [])
        t = _num_campo(e.get("tiempo", e.get("t", 1.0)), "tiempo")
        k_min = _ent_campo(e["k_min"], "k_min") if "k_min" in e else (_ent_campo(e["k"], "k") if "k" in e else None)
        r_fiab = fiabilidad.fiabilidad_sistema(top, comps, tiempo=t, k_min=k_min, trace=trace)
        return _finalizar(peticion, trace, r_fiab.resumen(), aproximado=r_fiab.fiabilidad_r, sello=r_fiab.sello)
    else:
        raise C.error("BAD_INPUT", f"cálculo de fiabilidad / cristalografía desconocido «{calc}»")


C.registrar("cristalografia", _fiabilidad_calc)
C.registrar("bragg", _fiabilidad_calc)
C.registrar("fiabilidad", _fiabilidad_calc)
