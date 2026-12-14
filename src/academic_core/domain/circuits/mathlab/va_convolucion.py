# SPDX-License-Identifier: MIT
"""Maximos, minimos y convolucion, en el bloque escindido de ``va_continua.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``va_convolucion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: maximo_minimo, convolucion, densidad_de_tramos.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.va_bidimensional import _mayor, _menor
from academic_core.domain.circuits.mathlab.va_continua_base import Tramo, _error, _no
from academic_core.domain.circuits.mathlab.va_densidad import (
    MUESTRAS_PARAMETRO,
    Densidad,
    F_por_tramos,
    _comprueba_densidad,
    _sustituye,
    instancias_parametros,
    muestreador,
)
from academic_core.domain.circuits.mathlab.va_expresiones import (
    _f_num,
    _num_integral,
    integra,
    simplifica,
)


def maximo_minimo(d: Densidad, n: int, trace: Trace) -> dict:
    piezas = F_por_tramos(d, Trace())
    maxi, mini = [], []
    for a, b, F in piezas:
        Fm = simplifica(mx.Pow(F, mx.num(Fraction(n))))
        Fn = simplifica(mx.Sub(mx.ONE, mx.Pow(mx.Sub(mx.ONE, F), mx.num(Fraction(n)))))
        maxi.append((a, b, Fm))
        mini.append((a, b, Fn))
    trace.regla("orden.maximo", f"F_max(x) = F(x)^{n}",
                why="el máximo es ≤ x si y solo si las n son ≤ x (independientes)")
    trace.regla("orden.minimo", f"F_min(x) = 1 − (1 − F(x))^{n}",
                why="el mínimo es > x si y solo si las n son > x")
    # segundo camino: simulación
    muestra = muestreador(d)
    a, b = d.soporte()
    for a_, b_, F in maxi:
        if a_ is not None and b_ is not None:
            xm = (float(a_) + float(b_)) / 2
            objetivo = float(mx.valor_real(F, {d.var: xm}))
            sim = probabilidad_intervalos.simula(lambda g: 1.0 if max(muestra(g) for _ in range(n)) <= xm else 0.0,
                           8000)
            if not sim.dentro(objetivo):
                raise _error("DISCREPANT", f"F_max({xm}) = {objetivo} frente a {sim.texto()}")
            trace.verificacion("orden.simulacion", f"F_max({xm:.4g}) = {objetivo:.6g} y la "
                                                   f"simulación da {sim.texto()}")
            break
    return {"max": maxi, "min": mini}


def convolucion(d1: Densidad, d2: Densidad, trace: Trace, z: str = "z") -> list:
    """``f_Z(z) = ∫ f_X(x)·f_Y(z − x) dx``; tramos de z por las sumas de extremos."""
    v = d1.var
    puntos = set()
    for t1 in d1.tramos:
        for t2 in d2.tramos:
            for p in (t1.a, t1.b):
                for q in (t2.a, t2.b):
                    if p is not None and q is not None:
                        puntos.add(p + q)
    ext_inf = any(t.a is None for t in d1.tramos + d2.tramos)
    ext_sup = any(t.b is None for t in d1.tramos + d2.tramos)
    zs = sorted(puntos)
    intervalos = []
    if not zs:
        if not (ext_inf and ext_sup):
            raise _no("convolución sin extremos finitos")
        # soportes (−∞, +∞) los dos (p. ej. dos normales): un único tramo en z
        intervalos.append((None, None))
    if ext_inf and zs:
        intervalos.append((None, zs[0]))
    intervalos += list(zip(zs, zs[1:]))
    if ext_sup and zs:
        intervalos.append((zs[-1], None))
    resultado = []
    for z0, z1 in intervalos:
        if z0 is None and z1 is None:
            zm = 0.0
        elif z0 is None:
            zm = float(z1) - 1.0
        elif z1 is None:
            zm = float(z0) + 1.0
        else:
            zm = (float(z0) + float(z1)) / 2
        total: mx.Expr = mx.ZERO
        hay = False
        for t1 in d1.tramos:
            for t2 in d2.tramos:
                # x ∈ [t1.a, t1.b] ∩ [z − t2.b, z − t2.a]
                cand_lo = [(t1.a, None)] + [(None, t2.b)]
                lo = _mayor(t1.a, t2.b, zm, z)
                hi = _menor(t1.b, t2.a, zm, z)
                lo_v = -math.inf if lo is None else float(mx.valor_real(lo, {z: zm}))
                hi_v = math.inf if hi is None else float(mx.valor_real(hi, {z: zm}))
                if hi_v <= lo_v:
                    continue
                del cand_lo
                g = mx.Mul(t1.expr, mx.substitute(t2.expr, d2.var, mx.Sub(mx.Sym(z), mx.Sym(v))))
                total = mx.Add(total, integra(g, v, "-oo" if lo is None else lo,
                                              "oo" if hi is None else hi))
                hay = True
        if hay:
            resultado.append((z0, z1, simplifica(total)))
    trace.regla("convolucion.tramos", "; ".join(
        f"f_Z(z) = {mx.text(e)} en [{'−∞' if a is None else a}, {'+∞' if b is None else b}]"
        for a, b, e in resultado),
                why="f_Z(z) = ∫ f_X(x)·f_Y(z − x) dx; los límites de x cambian cuando z cruza "
                    "una suma de extremos")
    # segundo camino: convolución numérica en el punto medio de cada tramo, con
    # cada muestra de los parámetros simbólicos (si los hay). Un valor exacto que
    # no se evalúa es un fallo, nunca un 0 (antes del 2026-12-07 lo era).
    parametros = set(d1.parametros) | set(d2.parametros)
    for valores in instancias_parametros(parametros):
        _contrasta_convolucion(resultado, d1.instancia(valores), d2.instancia(valores),
                               valores, v, z)
    trace.verificacion("convolucion.cuadratura", "f_Z en el punto medio de cada tramo frente "
                                                 "a la integral numérica (coinciden"
                       + (f"; con {', '.join(sorted(parametros))} ∈ "
                          f"{{{', '.join(str(x) for x in MUESTRAS_PARAMETRO)}}}"
                          if parametros else "") + ")")
    return resultado


def _contrasta_convolucion(resultado, d1: Densidad, d2: Densidad, valores: dict,
                           v: str, z: str) -> None:
    for a, b, e in resultado:
        zm = (0.7 if a is None and b is None else
              (float(a) + float(b)) / 2 if a is not None and b is not None else
              (float(b) - 0.5 if a is None else float(a) + 0.5))
        val = mx.valor_real(_sustituye(e, valores), {z: zm})
        if val is None:
            raise _error("DISCREPANT", f"f_Z = {mx.text(e)} no se evalúa en z = {zm}")
        exacto = float(val)
        num = 0.0
        for t1 in d1.tramos:
            f1 = _f_num(t1.expr, v)
            for t2 in d2.tramos:
                f2 = _f_num(t2.expr, d2.var)
                lo = max(-math.inf if t1.a is None else float(t1.a),
                         -math.inf if t2.b is None else zm - float(t2.b))
                hi = min(math.inf if t1.b is None else float(t1.b),
                         math.inf if t2.a is None else zm - float(t2.a))
                if hi > lo:
                    num += _num_integral(lambda x, f1=f1, f2=f2: f1(x) * f2(zm - x),
                                         None if lo == -math.inf else lo,
                                         None if hi == math.inf else hi)
        if abs(exacto - num) > 1e-6 * max(1, abs(num)):
            raise _error("DISCREPANT", f"f_Z({zm}) exacta {exacto} frente a cuadratura {num}"
                         + (f" con {valores}" if valores else ""))


def densidad_de_tramos(tramos: list, var: str = "z", parametros=()) -> Densidad:
    """La densidad de Z = X + Y como objeto ``Densidad`` (para sus momentos),
    a partir de la salida de ``convolucion``; comprueba que integra 1."""
    d = Densidad([Tramo(e, a, b) for a, b, e in tramos], var, None, None,
                 tuple(sorted(parametros)))
    _comprueba_densidad(d, Trace())
    return d
