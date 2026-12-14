# SPDX-License-Identifier: MIT
"""Calculadoras de dimensional y comprobar_gradiente, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_dimensional.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: dimensional, comprobar_gradiente.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv as D
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _expresion_de,
    _finalizar,
    _presentable,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _dimensional(peticion: C.Peticion) -> C.Resultado:
    """ML-12: dimensional analysis (§5.10.5).

    ``{"ecuacion": "P = V^2/R", "dimensiones": {"P": "W", "V": "V", "R": "Ω"},
    "incognita": "G"}`` — without ``incognita`` it checks homogeneity; with it, it
    finds the dimension that constant must have.
    """
    from academic_core.domain.circuits.mathlab import dimensional as DM

    e = peticion.entrada
    if not isinstance(e, dict) or "ecuacion" not in e:
        raise C.error("BAD_INPUT", "se espera {'ecuacion': ..., 'dimensiones': {...}}")
    dims = {str(k): DM.leer(v) for k, v in (e.get("dimensiones") or {}).items()}
    trace = Trace()
    trace.metodo("dimensional.homogenea",
                 "se comprueba que los dos miembros de la ecuación tienen las "
                 "mismas dimensiones",
                 why="una ley física tiene que ser invariante al cambiar las "
                     "unidades, y eso equivale a que ambos miembros midan lo "
                     "mismo; por eso comparar las dimensiones detecta una "
                     "fórmula mal escrita antes de tocarla, sin resolver nada")
    for nombre, d in sorted(dims.items()):
        trace.hipotesis(f"dim.{nombre}", f"[{nombre}] = {d.texto()}", "declarada")
    if e.get("incognita"):
        d = DM.dimension_necesaria(str(e["ecuacion"]), str(e["incognita"]), dims, trace)
        texto = f"[{e['incognita']}] = {d.texto()}"
        sello = V.Seal(V.VERIFIED, "sustitución: la ecuación queda homogénea", texto)
    else:
        r = DM.comprobar(str(e["ecuacion"]), dims, trace)
        texto = r.texto()
        sello = V.Seal(V.VERIFIED, "recorrido de la expresión con exponentes exactos", texto)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello,
                      avisos=(DM.NO_SUFICIENTE,))


def _comprobar_gradiente(peticion: C.Peticion) -> C.Resultado:
    """ML-12: is this ∇f? (§5.10.4) — central differences at seeded points.

    ``{"f": "x^2*y", "gradiente": {"x": "2*x*y", "y": "x^2"}, "tolerancia": 1e-6}``.
    Without ``gradiente`` the symbolic gradient is computed and then checked.
    """
    from academic_core.domain.circuits.mathlab import gradientes as G

    e = peticion.entrada
    f = _expresion_de(e, "f", "expr", "expresion")
    trace = Trace()
    if isinstance(e, dict) and e.get("gradiente"):
        grad = {str(k): _expr(v) for k, v in e["gradiente"].items()}
        origen = "el gradiente dado"
    else:
        grad = {k: _presentable(v, trace) for k, v in D.gradient(f, trace).items()}
        origen = "el gradiente simbólico"
    tolerancia = float(e.get("tolerancia", G.TOLERANCIA)) if isinstance(e, dict) else G.TOLERANCIA
    informe = G.comprobar_expresion(f, grad, tolerancia, peticion.semilla, trace)
    texto = f"{origen}: " + informe.texto()
    if informe.fiables == 0:
        sello = V.Seal(V.NUMERIC_ONLY, "diferencias centrales", "sin puntos fiables")
    elif informe.ok:
        sello = V.Seal(V.VERIFIED, "diferencias centrales (Richardson) en puntos sembrados",
                       texto)
    else:
        sello = V.Seal(V.DISCREPANT, "diferencias centrales (Richardson)", texto)
    return _finalizar(peticion, trace, {k: mvexpr_presentacion.text(v) for k, v in grad.items()},
                      aproximado=None, sello=sello, avisos=(texto,))


C.registrar("dimensional", _dimensional)
C.registrar("comprobar_gradiente", _comprobar_gradiente)
