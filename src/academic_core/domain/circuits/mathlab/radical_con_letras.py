# SPDX-License-Identifier: MIT
"""√(A(x)) = B(x) con letras: se eleva al cuadrado y cada solución vale solo cuando B, puesta en ella, no es negativa."""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import valores_exactos
from academic_core.domain.circuits.mathlab.estudio_diferenciabilidad import _mapea
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.valor_absoluto_con_letras import _coef, _entre
from academic_core.errors import AcademicCoreError

_W = "w__"


def _signo(c: A.Expr) -> float | None:
    """1 si se ve que c nunca es negativo (½·√(4a + 1) + ½), −1 si se ve que siempre lo es; None si depende."""
    try:
        p = P.as_poly(c)
    except AcademicCoreError:
        return None
    if not p or any(e % 2 and not (P.is_atom(n) and isinstance(mx.parse(P.atom_text(n)), A.Root)) for m in p for n, e in m):
        return None
    if all(k > 0 for k in p.values()):
        return 1.0
    return -1.0 if all(k < 0 for k in p.values()) and p.get((), 0) < 0 else None


def resuelve(f: A.Expr, x: str, despeja, trace: Trace) -> tuple[dict[str, str], tuple[str, ...], int] | None:
    """(las filas «Si B ≥ 0» → «x = …», avisos, cuántas comprobaciones), o None si no es de esta forma."""
    raices = {n for n in mvexpr_walk._walk(f) if isinstance(n, A.Root) and n.degree == 2 and x in mvexpr_walk.variables(n)}
    raices |= {n for n in mvexpr_walk._walk(f) if isinstance(n, A.Call) and n.name == "sqrt" and x in mvexpr_walk.variables(n)}
    if len(raices) != 1:
        return None
    raiz, = raices
    dentro = raiz.radicand if isinstance(raiz, A.Root) else raiz.args[0]
    try:
        kr = _coef(P.as_poly(_mapea(f, lambda n: A.Sym(_W) if n == raiz else n)), _W)
        grado = P.degree_in(P.as_poly(dentro), x)
    except AcademicCoreError:
        return None
    if kr is None or grado > 2 or any(P.mono_exp(m, x) for m in kr[0]) or max((P.mono_exp(m, x) for m in kr[1]), default=0) != 1:
        return None
    otro = _entre(P.scale(kr[1], -1), kr[0])
    trace.regla("radical.sola", f"Se deja sola la raíz: {pres.pretty(raiz)} = {pres.pretty(otro)}", why="una raíz cuadrada nunca es negativa: lo de la derecha tampoco puede serlo")
    al_cuadrado = A.Sub(dentro, A.Pow(otro, A.Num(Fraction(2))))
    trace.regla("radical.cuadrado", f"Se eleva al cuadrado: {pres.pretty(dentro)} = ({pres.pretty(otro)})²", why="elevar puede añadir soluciones que no lo son: hay que comprobar el signo")
    sale = despeja(al_cuadrado, x, trace)
    if sale is None or not isinstance(sale[0], list):
        return None
    try:
        soluciones = [mx.parse(t.split("=", 1)[1].strip()) for t in sale[0]]
    except (AcademicCoreError, IndexError):
        return None
    letras = sorted(mvexpr_walk.variables(f) - {x})
    condiciones = [valores_exactos.en_corto(mvexpr_walk.substitute(otro, x, s)) for s in soluciones]
    bien = 0
    for i in range(60):
        en = {v: float(Fraction((-1) ** ((i >> j) & 1) * (3 * i + 5 * j + 1), 7 + 2 * j)) for j, v in enumerate(letras)}
        for s, c in zip(soluciones, condiciones, strict=True):
            xv, cv = valor_real(s, en), valor_real(c, en)
            if xv is None or cv is None or abs(cv) < 1e-9:
                continue
            resto = valor_real(f, en | {x: xv})
            if (resto is not None and abs(resto) < 1e-7 * max(1.0, abs(xv), abs(cv))) != (cv > 0):
                return None
            bien += 1
        # ninguna solución se escapa: se buscan cambios de signo sin elevar nada
        antes = None
        for j in range(-400, 401):
            z = j * 0.05 + 0.013
            v = valor_real(f, en | {x: z})
            if v is not None and antes is not None and v * antes[1] < 0:
                cerca = [valor_real(s, en) for s, c in zip(soluciones, condiciones, strict=True) if (valor_real(c, en) or -math.inf) >= -1e-9]
                if not any(q is not None and antes[0] - 1e-6 <= q <= z + 1e-6 for q in cerca):
                    return None
            antes = None if v is None else (z, v)
    if bien < 10:
        return None
    filas: dict[str, str] = {}
    for s, c in zip(soluciones, condiciones, strict=True):
        n = valor_real(c, {}) if not mvexpr_walk.variables(c) else _signo(c)
        if n is not None and n < 0:
            continue
        clave = "" if n is not None else f"Si {pres.pretty(c)} ≥ 0"
        filas[clave] = (f"{filas[clave]}; " if clave in filas else "") + f"{x} = {pres.pretty(s)}"
        trace.regla("radical.signo", f"{x} = {pres.pretty(s)} vale si {pres.pretty(c)} ≥ 0")
    return filas or {"": "ninguna solución"}, tuple(sale[2]), bien


__all__ = ["resuelve"]
