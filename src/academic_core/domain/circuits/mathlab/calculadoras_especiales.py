# SPDX-License-Identifier: MIT
"""Calculadoras de especiales, legendre, armonicos y bessel, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_especiales.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: especiales, legendre, armonicos, bessel.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _ent_campo,
    _finalizar,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _especiales_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import especiales as ES

    e = _diccionario(peticion.entrada, "especiales") if isinstance(peticion.entrada, dict) \
        else {"n": peticion.entrada}
    calc = str(e.get("calculo", peticion.operacion))
    trace = Trace()

    if calc in ("legendre", "legendre_p", "especiales") and "m" not in e:
        n = _ent_campo(e.get("n", 0), "n")
        var = str(e.get("var", "x"))
        r = ES.legendre_p(n=n, var=var, trace=trace)
        return _finalizar(peticion, trace, r.texto(), sello=r.sello)
    elif calc in ("legendre_asociado",) or (calc in ("legendre", "especiales") and "m" in e):
        n = _ent_campo(e.get("n", 1), "n")
        m = _ent_campo(e.get("m", 0), "m")
        var = str(e.get("var", "x"))
        r = ES.legendre_asociado(n=n, m=m, var=var, trace=trace)
        return _finalizar(peticion, trace, r.texto(), sello=r.sello)
    elif calc in ("armonico", "armonicos", "armonico_esferico"):
        l = _ent_campo(e.get("l", 0), "l")
        m = _ent_campo(e.get("m", 0), "m")
        th = str(e.get("theta", "theta"))
        ph = str(e.get("phi", "phi"))
        r = ES.armonico_esferico(l=l, m=m, theta=th, phi=ph, trace=trace)
        return _finalizar(peticion, trace, r.texto(), sello=r.sello)
    elif calc in ("bessel", "bessel_j"):
        n = _ent_campo(e.get("n", 0), "n")
        k = _ent_campo(e.get("k", e.get("terminos", 5)), "k")
        var = str(e.get("var", "x"))
        r = ES.bessel_j(n=n, var=var, k_terminos=k, trace=trace)
        return _finalizar(peticion, trace, r.texto(), sello=r.sello)
    else:
        raise C.error("BAD_INPUT", f"cálculo de función especial desconocido «{calc}»")


C.registrar("especiales", _especiales_calc)
C.registrar("legendre", _especiales_calc)
C.registrar("armonicos", _especiales_calc)
C.registrar("bessel", _especiales_calc)
