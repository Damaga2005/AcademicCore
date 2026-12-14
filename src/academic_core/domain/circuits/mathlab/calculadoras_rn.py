# SPDX-License-Identifier: MIT
"""Calculadoras de rn, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_rn.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: rn.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace


def _rn(peticion: C.Peticion) -> C.Resultado:
    """M-06, capítulos 0–1: ℝⁿ vectorial y topológico.

    ``{"calculo": "vectores"|"aplicacion_lineal"|"punto_conjunto"|"conjunto"|
    "sucesion", "u", "v", "matriz", "conjunto": ["x^2+y^2<1", ...], "punto",
    "vars", "componentes", "n"}``.
    """
    from academic_core.domain.circuits.mathlab import rn as RN

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: vectores, "
                      "aplicacion_lineal, punto_conjunto, conjunto, sucesion")
    calculo = str(e["calculo"])
    trace = Trace()

    def dato(k):
        if k not in e:
            raise C.error("BAD_INPUT", f"falta '{k}' para «{calculo}»")
        return e[k]
    vars = [str(v) for v in e["vars"]] if isinstance(e.get("vars"), list) else None
    indeciso = False
    if calculo == "vectores":
        r = RN.vectores(dato("u"), dato("v"), trace)
    elif calculo == "aplicacion_lineal":
        r = RN.aplicacion_lineal(dato("matriz"), trace)
    elif calculo == "punto_conjunto":
        r = RN.punto_conjunto(dato("conjunto"), dato("punto"), vars, trace)
        indeciso = r.clase == "no decidido"
    elif calculo == "conjunto":
        r = RN.conjunto(dato("conjunto"), vars, trace)
        indeciso = None in (r.abierto, r.cerrado, r.acotado)
    elif calculo == "sucesion":
        r = RN.sucesion(dato("componentes"), str(e.get("n", "n")), trace)
        indeciso = r.converge is None
    elif calculo == "preimagen":
        expr = dato("expr")
        cond = e.get("condicion") or e.get("intervalo")
        if cond is None:
            raise C.error("BAD_INPUT", "falta 'condicion' o 'intervalo' para preimagen")
        r = RN.preimagen(expr, cond, vars, trace)
        indeciso = None in (r.abierto, r.cerrado)
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    texto = r.texto()
    if indeciso:
        sello = V.Seal(V.NUMERIC_ONLY, "parte del resultado no está decidida", texto)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello,
                          avisos=("lo marcado «no decidido» no se afirma ni se niega",))
    sello = V.Seal(V.VERIFIED, "aritmética exacta y criterios con prueba", texto)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


C.registrar("rn", _rn)
