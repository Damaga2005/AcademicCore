# SPDX-License-Identifier: MIT
"""Calculadoras de gestion_proyectos, cpm, pert y evm, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_redes_gestion.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: gestion_proyectos, cpm, pert, evm.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _actividades,
    _diccionario,
    _finalizar,
    _num_campo,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _redes_gestion_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import redes_gestion as RG

    e = _diccionario(peticion.entrada, "redes_gestion") if isinstance(peticion.entrada, dict) \
        else {"actividades": peticion.entrada}
    calc = str(e.get("calculo", peticion.operacion))
    trace = Trace()

    if calc in ("cpm", "gestion_proyectos") and ("actividades" in e or isinstance(e, list)):
        acts = _actividades(e.get("actividades", e))
        r_cpm = RG.cpm(acts, trace=trace)
        return _finalizar(peticion, trace, r_cpm.resumen(), sello=r_cpm.sello)
    elif calc in ("pert",):
        acts = _actividades(e.get("actividades", []))
        plazo = _num_campo(e["plazo"], "plazo") if "plazo" in e else (_num_campo(e["plazo_objetivo"], "plazo_objetivo") if "plazo_objetivo" in e else None)
        r_pert = RG.pert(acts, plazo_objetivo=plazo, trace=trace)
        return _finalizar(peticion, trace, r_pert.resumen(), sello=r_pert.sello)
    elif calc in ("evm",):
        pv = _num_campo(e.get("pv", e.get("PV", 1.0)), "pv")
        ev = _num_campo(e.get("ev", e.get("EV", 1.0)), "ev")
        ac = _num_campo(e.get("ac", e.get("AC", 1.0)), "ac")
        bac = _num_campo(e["bac"], "bac") if "bac" in e else (_num_campo(e["BAC"], "BAC") if "BAC" in e else None)
        r_evm = RG.evm(pv=pv, ev=ev, ac=ac, bac=bac, trace=trace)
        return _finalizar(peticion, trace, r_evm.resumen(), sello=r_evm.sello)
    else:
        raise C.error("BAD_INPUT", f"cálculo de gestión de proyectos desconocido «{calc}»")


C.registrar("gestion_proyectos", _redes_gestion_calc)
C.registrar("cpm", _redes_gestion_calc)
C.registrar("pert", _redes_gestion_calc)
C.registrar("evm", _redes_gestion_calc)
