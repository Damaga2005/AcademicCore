# SPDX-License-Identifier: MIT
"""Puntos críticos de f(x, y) con senos, cosenos o exponenciales mezclados con potencias: cada derivada parcial se parte en factores y ∇f = 0 en casos.

En x·sen y es sen y = 0 y x·cos y = 0: o x = 0 y sen y = 0, o cos y = 0 y sen y = 0, que no puede ser. Cada caso son dos ecuaciones de una incógnita, una detrás
de otra; si en alguno no se puede despejar así, o una de las ecuaciones no se resuelve entera y con valores exactos, no se contesta (None).
"""

from __future__ import annotations

import itertools
import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_TOPE = 40


class _NoSale(Exception):
    pass


def periodicas(f: mx.Expr, vars: list[str]) -> list[str]:
    """Las variables que solo salen dentro de senos y cosenos, con un número entero delante: f se repite cada 2π en cada una."""
    def fuera(e: mx.Expr, v: str) -> bool:
        if not mx.depends(e, v):
            return False
        if isinstance(e, mx.Call) and e.name in ("sin", "cos"):
            try:
                p = PM.as_poly(e.args[0])
            except AcademicCoreError:
                return True
            return any(any(n == v or PM.is_atom(n) and v in n for n, _ in m) and (m != ((v, 1),) or c.denominator != 1) for m, c in p.items())
        hijos = [h for h in (getattr(e, c, None) for c in ("left", "right", "base", "exponent", "arg", "radicand")) if isinstance(h, mx.Expr)]
        return any(fuera(h, v) for h in [*hijos, *getattr(e, "args", ())]) if hijos or getattr(e, "args", ()) else True
    return [v for v in vars if mx.depends(f, v) and not fuera(f, v)]


def _factores(e: mx.Expr) -> list[mx.Expr]:
    """Los factores que se pueden anular."""
    if isinstance(e, mx.Mul):
        return [*_factores(e.left), *_factores(e.right)]
    if isinstance(e, mx.Div):
        return _factores(e.left)
    if isinstance(e, mx.Neg):
        return _factores(e.arg)
    if isinstance(e, mx.Pow) and (k := mx.exact_value(e.exponent)) is not None and k > 0:
        return _factores(e.base)
    if isinstance(e, mx.Call) and e.name == "exp" or (k := mx.exact_value(e)) is not None and k != 0:
        return []
    if isinstance(e, (mx.Add, mx.Sub)):
        try:
            p = PM.as_poly(e)
        except AcademicCoreError:
            return [e]
        comun = dict(next(iter(p), ()))
        for m in p:
            d = dict(m)
            comun = {n: min(k, d[n]) for n, k in comun.items() if n in d}
        if comun and len(p) > 1:
            g = tuple(sorted(comun.items()))
            sueltos = [PM.to_expr({((n, 1),): Fraction(1)}) for n in comun]
            return [h for s in sueltos for h in _factores(s)] + [PM.to_expr({PM.mono_div(m, g): c for m, c in p.items()})]
    return [e]


def _raices(e: mx.Expr, v: str, ciclica: bool) -> list[mx.Expr]:
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG
    from academic_core.domain.circuits.mathlab import ecuaciones as EC

    if not any(isinstance(n, mx.Call) and n.name in ("sin", "cos", "tan") for n in mx._walk(e)):
        g = EG.resolver(e, v)
        if not g.completo or any(s.exacta is None for s in g.soluciones):
            raise _NoSale
        return [s.exacta for s in g.soluciones]
    try:
        r = EC.resolver(f"{mx.text(e)} = 0", v)
    except AcademicCoreError as exc:
        raise _NoSale from exc
    if r.aproximadas or r.refusos or any(not f.en_x for f in r.familias):
        raise _NoSale
    fuera: list[mx.Expr] = []
    for f in r.familias:
        if f.es_punto_unico:
            fuera.append(f.base)
            continue
        a, paso = mx.valor_real(f.base, {}), mx.valor_real(f.paso, {})
        if not ciclica or a is None or not paso:
            raise _NoSale
        n = 2 * math.pi / abs(paso)
        if abs(n - round(n)) > 1e-9 or round(n) > _TOPE:
            raise _NoSale
        k0 = math.ceil(-a / abs(paso) - 1e-9)
        fuera += [mx.Add(f.base, mx.Mul(mx.Num(k * (1 if paso > 0 else -1)), f.paso)) for k in range(k0, k0 + round(n))]
    return fuera


def _nula(e: mx.Expr) -> bool | None:
    """¿Vale 0 un número?"""
    if (q := mx.exact_value(e)) is not None:
        return q == 0
    try:
        x = mx.valor_real(e, {})
    except AcademicCoreError:
        return None
    return None if x is None or not math.isfinite(x) else abs(x) < 1e-12


def puntos(f: mx.Expr, x: str, y: str, trace: Trace) -> list[tuple[tuple, str]] | None:
    from academic_core.domain.circuits.mathlab import calculo_hessiano as H
    from academic_core.domain.circuits.mathlab import multiple as MI

    ciclicas = periodicas(f, [x, y])
    grad = [MI._limpio(H._d(f, v, Trace())) for v in (x, y)]
    if any(mx.exact_value(g) == 0 for g in grad):
        return None
    vistos: dict[tuple[float, float], tuple[mx.Expr, mx.Expr]] = {}
    try:
        for a, b in itertools.product(*map(_factores, grad)):
            v = next((v for g in (a, b) for v in (x, y) if mx.depends(g, v) and not mx.depends(g, y if v == x else x)), None)
            if v is None:
                raise _NoSale
            otra = y if v == x else x
            uno, dos = (a, b) if mx.depends(a, v) and not mx.depends(a, otra) else (b, a)
            for r in _raices(uno, v, v in ciclicas):
                g = MI._limpio(mx.substitute(dos, v, r))
                if not mx.depends(g, otra):
                    if (cero := _nula(g)) is None or cero:
                        raise _NoSale                            # queda una recta entera, no un punto
                    continue
                for s in _raices(g, otra, otra in ciclicas):
                    p = {v: r, otra: s}
                    env = {k: mx.valor_real(e, {}) for k, e in p.items()}
                    if None in env.values():
                        raise _NoSale
                    if any((w := mx.valor_real(h, env)) is None or not math.isfinite(w) or abs(w) > 1e-8 for h in grad):
                        continue                                 # ahí un denominador se anula
                    vistos.setdefault((round(env[x], 9), round(env[y], 9)), (p[x], p[y]))
                    if len(vistos) > _TOPE:
                        raise _NoSale
    except (_NoSale, AcademicCoreError, ArithmeticError, ValueError):
        return None
    trace.metodo("mv.factores", "∇f = 0 por casos: un producto es 0 cuando lo es uno de sus factores",
                 why=f"∂f/∂{x} = {mx.text(grad[0])}; ∂f/∂{y} = {mx.text(grad[1])}")
    out = []
    for _, p in sorted(vistos.items()):
        limpio = tuple(q if (q := mx.exact_value(c)) is not None else MI._limpio(c) for c in p)
        clase = H._clasifica(f, [x, y], limpio, trace)
        trace.regla("mv.criticos", f"({', '.join(H.texto_coord(c) for c in limpio)}): {clase}")
        out.append((limpio, clase))
    return out


__all__ = ["periodicas", "puntos"]
