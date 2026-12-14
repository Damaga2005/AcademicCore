# SPDX-License-Identifier: MIT
"""Cambio general de variables, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: cambio_variables.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.multiple_aplicaciones import _d1
from academic_core.domain.circuits.mathlab.multiple_base import (
    Resultado,
    _error,
    _no,
    _norm_limites,
    leer,
)
from academic_core.domain.circuits.mathlab.multiple_cuadratura import compilar
from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio
from academic_core.domain.circuits.mathlab.multiple_iterada_coordenadas import iterada
from academic_core.domain.circuits.mathlab.trace import Trace


def _det(M: list[list[expresiones_ast.Expr]]) -> expresiones_ast.Expr:
    if len(M) == 2:
        return _limpio(expresiones_ast.Sub(expresiones_ast.Mul(M[0][0], M[1][1]), expresiones_ast.Mul(M[0][1], M[1][0])))
    a = M
    t1 = expresiones_ast.Mul(a[0][0], expresiones_ast.Sub(expresiones_ast.Mul(a[1][1], a[2][2]), expresiones_ast.Mul(a[1][2], a[2][1])))
    t2 = expresiones_ast.Mul(a[0][1], expresiones_ast.Sub(expresiones_ast.Mul(a[1][0], a[2][2]), expresiones_ast.Mul(a[1][2], a[2][0])))
    t3 = expresiones_ast.Mul(a[0][2], expresiones_ast.Sub(expresiones_ast.Mul(a[1][0], a[2][1]), expresiones_ast.Mul(a[1][1], a[2][0])))
    return _limpio(expresiones_ast.Add(expresiones_ast.Sub(t1, t2), t3))


def _signos_region(g: expresiones_ast.Expr, L) -> set[int]:
    """Signos de g en el INTERIOR de la región (rejilla sin los extremos)."""
    nombres = [v for v, _, _ in L]
    gc = compilar(g, nombres)
    lims = [(compilar(lo, nombres), compilar(hi, nombres)) for _, lo, hi in L]
    if gc is None or any(a is None or b is None for a, b in lims):
        raise _no("el jacobiano o la región no se pueden evaluar numéricamente")
    out: set[int] = set()
    v = [0.0] * len(L)

    def rec(k: int):
        if k < 0:
            try:
                x = gc(v)
            except (ValueError, ZeroDivisionError, OverflowError):
                out.add(2)          # no definido
                return
            out.add(0 if abs(x) < 1e-12 else (1 if x > 0 else -1))
            return
        a, b = lims[k][0](v), lims[k][1](v)
        for i in range(1, 16):
            v[k] = a + (b - a) * i / 16
            rec(k - 1)
    rec(len(L) - 1)
    return out


def _inyectiva_muestreo(mapa: list[expresiones_ast.Expr], L) -> tuple[bool, str]:
    nombres = [v for v, _, _ in L]
    comp = [compilar(m, nombres) for m in mapa]
    lims = [(compilar(lo, nombres), compilar(hi, nombres)) for _, lo, hi in L]
    if any(c is None for c in comp) or any(a is None or b is None for a, b in lims):
        return True, "no muestreable"
    vistos: dict[tuple, tuple] = {}
    v = [0.0] * len(L)
    malo: list = []

    def rec(k: int):
        if malo:
            return
        if k < 0:
            try:
                img = tuple(c(v) for c in comp)
            except (ValueError, ZeroDivisionError, OverflowError):
                return
            clave = tuple(round(z, 7) for z in img)
            if clave in vistos and max(abs(a - b) for a, b in zip(vistos[clave], v)) > 1e-6:
                malo.append((vistos[clave], tuple(v), img))
            vistos.setdefault(clave, tuple(v))
            return
        a, b = lims[k][0](v), lims[k][1](v)
        for i in range(1, 12):
            v[k] = a + (b - a) * i / 12
            rec(k - 1)
    rec(len(L) - 1)
    if malo:
        p, q, img = malo[0]
        return False, (f"({', '.join(f'{z:.4g}' for z in p)}) y ({', '.join(f'{z:.4g}' for z in q)}) "
                       f"van al mismo punto ({', '.join(f'{z:.4g}' for z in img)})")
    return True, "sin coincidencias en una rejilla interior"


def cambio_variables(f, transformacion: dict, limites, trace: Trace | None = None) -> Resultado:
    """∫_D f(x) dx = ∫_{D′} f(T(u))·|det DT(u)| du con T dada por ``transformacion``
    ({"x": X(u, v), "y": Y(u, v)[, "z": Z]}) y D′ por ``limites`` en (u, v[, w]).

    Se comprueba: det DT de signo constante en el interior de D′ (si cambia de
    signo, T no es inyectiva o invierte la orientación en parte: se pide partir la
    región), no idénticamente nulo, y la inyectividad en una rejilla interior (un
    contraejemplo la refuta; su ausencia no la prueba)."""
    trace = trace if trace is not None else Trace()
    if not isinstance(transformacion, dict) or len(transformacion) not in (2, 3):
        raise _error("BAD_INPUT", "la transformación es {'x': X(u, v), 'y': Y(u, v)[, 'z': ...]}")
    f = leer(f)
    viejas = list(transformacion)
    T = [leer(transformacion[k]) for k in viejas]
    L = _norm_limites(limites)
    nuevas = [v for v, _, _ in L]
    if len(nuevas) != len(viejas):
        raise _error("BAD_INPUT", f"{len(viejas)} variables viejas y {len(nuevas)} nuevas")
    libres = set().union(*(mvexpr_walk.variables(e) for e in T)) - set(nuevas)
    if libres:
        raise _error("BAD_INPUT", f"la transformación usa {', '.join(sorted(libres))}, que no "
                     "son las variables nuevas")
    if mvexpr_walk.variables(f) - set(viejas):
        raise _error("BAD_INPUT", "el integrando tiene variables que no son las viejas")
    J = [[_d1(Ti, u) for u in nuevas] for Ti in T]
    det = _det(J)
    trace.metodo("multiple.cambio_variables", "∫ f(T(u))·|det DT(u)| du",
                 why="T difeomorfismo (C¹, inyectiva, det DT ≠ 0) del interior de D′ en el de D")
    trace.regla("multiple.jacobiano", f"det ∂({', '.join(viejas)})/∂({', '.join(nuevas)}) = "
                f"{mvexpr_presentacion.text(det)}", why="jacobiano de la transformación")
    signos = _signos_region(det, L)
    if 2 in signos:
        raise _error("HYPOTHESIS", "el jacobiano no está definido en puntos interiores de la "
                     "región: T no es C¹ en ella")
    if signos <= {0}:
        raise _error("HYPOTHESIS", "det DT ≡ 0 en la región: T no es un cambio de variables "
                     "(colapsa la región en un conjunto de medida nula)")
    if {1, -1} <= signos:
        raise _error("HYPOTHESIS", "det DT cambia de signo en el interior de la región: T no es "
                     "inyectiva o invierte la orientación en una parte; parte la región donde "
                     "det DT = 0 y aplica el cambio en cada trozo")
    if 0 in signos:
        trace.aviso("multiple.jacobiano_cero", "det DT se anula en algunos puntos interiores "
                    "muestreados: si es un conjunto de medida nula el cambio sigue valiendo")
    absj = det if 1 in signos else _limpio(expresiones_ast.Neg(det))
    trace.regla("multiple.abs_jacobiano", f"|det DT| = {mvexpr_presentacion.text(absj)} (signo "
                f"{'positivo' if 1 in signos else 'negativo'} en el interior)",
                why="el teorema usa el valor ABSOLUTO del jacobiano")
    iny, razon = _inyectiva_muestreo(T, L)
    if not iny:
        raise _error("HYPOTHESIS", f"T no es inyectiva en el interior de la región: {razon}; "
                     "la integral contaría dos veces parte de D")
    trace.hipotesis("multiple.inyectiva", "T inyectiva en el interior de D′", razon +
                    " (muestreo: refuta, no prueba)")
    g = f
    tmp = {v: f"__{v}" for v in viejas}
    for v, s in tmp.items():
        g = mvexpr_walk.substitute(g, v, expresiones_ast.Sym(s))
    for (v, s), Ti in zip(tmp.items(), T):
        g = mvexpr_walk.substitute(g, s, Ti)
    integrando = _limpio(expresiones_ast.Mul(g, absj))
    trace.regla("multiple.integrando_nuevo", f"f(T)·|J| = {mvexpr_presentacion.text(integrando)}")
    return iterada(integrando, [[v, lo, hi] for v, lo, hi in L], trace)
