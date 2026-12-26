# SPDX-License-Identifier: MIT
"""¿Es continua y derivable f en x = a? Lo decide el estudio del punto, por la definición, y se compara con el de toda la recta."""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import estudio_diferenciabilidad as DF
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab.contrato import error
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

_SALE = {True: "sí", False: "no", None: "no decidido"}


def estudia(f: A.Expr, var: str, donde: str, trace: Trace) -> tuple[dict[str, str], DF.EstudioPunto, bool]:
    a = mvexpr_parser.parse(donde)
    if mvexpr_walk.variables(a):
        raise error("BAD_INPUT", f"«{donde}» tiene que ser un número")
    r = DF.estudio_punto(f, [var], {var: donde}, None, trace)
    for m in r.motivos:
        trace.regla("dif.conclusion", m)
    try:
        g = DF.estudio_global_1v(f, var, Trace())
    except (UnsupportedError, ValidationError):
        g = None
    lugar = f"{var} = {mvexpr_presentacion.pretty(a)}"
    x = mvexpr_evaluacion_especiales.valor_real(a, {})

    def tipo(puntos) -> str:
        return next((p.tipo for p in puntos if abs(mvexpr_evaluacion_especiales.valor_real(p.x, {}) - x) < 1e-12 * (1 + abs(x))), "")
    salta, pico = (tipo(g.discontinuidades), tipo(g.no_derivable)) if g else ("", "")
    por = "f no está definida ahí" if r.f_a is None and not salta.startswith("evitable") else "discontinuidad " + salta if salta else next((m.replace(": no existe:", ":") for m in r.motivos if "límite" in m), "")
    filas = {f"Continua en {lugar}": _SALE[r.continua] + (f": {por}" if r.continua is False and por else "")}
    derivada = r.parciales[var]
    if r.diferenciable and derivada.existe:
        filas[f"Derivable en {lugar}"] = f"sí, y la derivada vale {mvexpr_presentacion.pretty(limpio(derivada.valor))}"
    else:
        filas[f"Derivable en {lugar}"] = _SALE[r.diferenciable] + (": no es continua" if r.continua is False else f": {pico}" if pico and r.diferenciable is False else "")
    if g:
        for trozo in g.texto().split("; no derivable en: "):
            nombre, _, resto = trozo.partition("discontinuidades: ")
            filas["Discontinuidades" if resto else "No derivable en"] = resto or nombre
    de_acuerdo = g is None or not g.completo or None in (r.continua, r.diferenciable) or (r.continua is not bool(salta) and r.diferenciable is not bool(salta or pico))
    return filas, r, de_acuerdo


__all__ = ["estudia"]
