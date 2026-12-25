# SPDX-License-Identifier: MIT
"""Polinomios con letras en los coeficientes: división, máximo común divisor y completar el cuadrado."""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.contrato import error, unsupported
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, no_cero, reducida
from academic_core.domain.circuits.mathlab.laplace_inversa_con_letras import _coeficientes
from academic_core.domain.circuits.mathlab.trace import Trace

_CERO, _UNO = A.Num(Fraction(0)), A.Num(Fraction(1))


def _poli(e: A.Expr) -> P.Polynomial:
    p = P.as_poly(e)
    if P.atoms_of(p):
        raise error("BAD_INPUT", f"{mvexpr_presentacion.pretty(e)} no es un polinomio")
    return p


def _escribe(cs: list[A.Expr], x: A.Expr) -> A.Expr:
    out: A.Expr = _CERO
    for k in range(len(cs) - 1, -1, -1):
        c = cs[k]
        if c == _CERO:
            continue
        negado = isinstance(c, A.Neg)
        m = c.arg if negado else c
        pot = x if k == 1 else A.Pow(x, A.Num(Fraction(k)))
        t = m if k == 0 else pot if m == _UNO else A.Mul(m, pot)
        out = (A.Neg(t) if negado else t) if out == _CERO else A.Sub(out, t) if negado else A.Add(out, t)
    return out


def divide(p: A.Expr, q: A.Expr, var: str, trace: Trace) -> tuple[A.Expr, A.Expr, list[str], bool]:
    """(cociente, resto, condiciones, cociente·q + resto = p)."""
    for e in (p, q):
        _poli(e)
    if var not in mvexpr_walk.variables(q):
        raise error("BAD_INPUT", f"el divisor no lleva {var}: di respecto a qué letra se divide")
    a, b = _coeficientes(p, var), _coeficientes(q, var)
    if len(a) > 13:
        raise unsupported("con letras, la división llega a grado 12")
    c = [_CERO] * max(1, len(a) - len(b) + 1)
    while len(a) >= len(b):
        k = len(a) - len(b)
        c[k] = _CERO if a[-1] == _CERO else reducida(A.Div(a[-1], b[-1]))
        if c[k] != _CERO:
            trace.regla("polinomios.division", f"grado {len(a) - 1}: se resta {mvexpr_presentacion.pretty(_escribe([_CERO] * k + [c[k]], A.Sym(var)))} por el divisor")
            for i, y in enumerate(b):
                if y != _CERO:
                    a[k + i] = reducida(A.Sub(a[k + i], A.Mul(c[k], y)))
        a.pop()
    x = A.Sym(var)
    if isinstance(b[-1], A.Num):         # sin fracciones de letras: se escribe ordenado
        cociente, resto = P.ordenado(P.as_poly(_escribe(c, x))), P.ordenado(P.as_poly(_escribe(a, x))) if a else _CERO
    else:
        cociente, resto = _escribe(c, x), _escribe(a, x)
    try:
        sobra, _d = _lee(A.Sub(A.Add(A.Mul(cociente, q), resto), p), [])
    except _NoEs:
        return cociente, resto, [], False
    return cociente, resto, no_cero(b[-1]), P.is_zero(sobra)


def mcd(p: A.Expr, q: A.Expr, trace: Trace) -> tuple[A.Expr, bool]:
    """El producto de los factores comunes; el segundo valor dice si divide a los dos exactamente."""
    a, b = _poli(p), _poli(q)
    if P.is_zero(a) or P.is_zero(b):
        raise error("BAD_INPUT", "uno de los dos es 0")
    letras = sorted(P.all_vars(a) | P.all_vars(b))
    fa, fb = _parte(a, letras)[1], _parte(b, letras)[1]
    for nombre, fs in (("el primero", fa), ("el segundo", fb)):
        trace.regla("polinomios.factores", f"{nombre}: " + ("·".join(f"({mvexpr_presentacion.pretty(f)})" + (f"^{k}" if k > 1 else "") for f, k in fs.items()) or "un número"))
    comunes = {f: min(k, fb[f]) for f, k in fa.items() if f in fb}
    producto = {(): Fraction(1)}
    for f, k in comunes.items():
        for _ in range(k):
            producto = P.mul(producto, P.as_poly(f))
    g = P.ordenado(producto)
    bien = True
    for e in (p, q):                                        # segundo camino: dividir de verdad por el mcd
        if comunes:
            v = next(iter(sorted(mvexpr_walk.variables(g))))
            _c, r, _n, exacta = divide(e, g, v, Trace())
            bien = bien and exacta and r == _CERO
    return g, bien


def mcm(p: A.Expr, q: A.Expr, trace: Trace) -> tuple[A.Expr, bool]:
    """Todos los factores de los dos, con el mayor exponente; el segundo valor dice si los dos lo dividen y si mcm·mcd es p·q salvo un número."""
    a, b = _poli(p), _poli(q)
    if P.is_zero(a) or P.is_zero(b):
        raise error("BAD_INPUT", "uno de los dos es 0")
    letras = sorted(P.all_vars(a) | P.all_vars(b))
    fa, fb = _parte(a, letras)[1], _parte(b, letras)[1]
    todos = {f: max(fa.get(f, 0), fb.get(f, 0)) for f in (*fa, *fb)}
    trace.regla("polinomios.factores", "Los factores, con el mayor exponente: " + "·".join(f"({mvexpr_presentacion.pretty(f)})" + (f"^{k}" if k > 1 else "") for f, k in todos.items()))
    g: A.Expr | None = None
    producto = {(): Fraction(1)}
    for f, k in todos.items():
        trozo = f if k == 1 else A.Pow(f, A.Num(Fraction(k)))
        g = trozo if g is None else A.Mul(g, trozo)
        for _ in range(k):
            producto = P.mul(producto, P.as_poly(f))
    bien = True
    entero = P.ordenado(producto)
    for e in (p, q):
        if vs := sorted(mvexpr_walk.variables(e)):
            _c, r, _n, exacta = divide(entero, e, vs[0], Trace())
            bien = bien and exacta and r == _CERO
    comun = P.as_poly(mcd(p, q, Trace())[0])
    uno, otro = P.mul(producto, comun), P.mul(a, b)
    bien = bien and set(uno) == set(otro) and len({otro[m] / uno[m] for m in uno}) == 1
    enteros = [v for e in (a, b) for v in e.values()]
    if all(v.denominator == 1 for v in enteros):             # 2x y 3x² → 6x²: también el de los números
        n = math.lcm(*(math.gcd(*(int(v) for v in e.values())) for e in (a, b)))
        if g is None or n > 1:
            g = A.Num(Fraction(n)) if g is None else A.Mul(A.Num(Fraction(n)), g)
    return g if g is not None else A.Num(Fraction(1)), bien


def completa_cuadrado(e: A.Expr, var: str, trace: Trace) -> tuple[A.Expr, list[str]]:
    """a·x² + b·x + c → a·(x + b/(2a))² + c − b²/(4a)."""
    _poli(e)
    cs = _coeficientes(e, var)
    if len(cs) != 3:
        raise error("BAD_INPUT", f"hace falta un polinomio de segundo grado en {var}")
    c, b, a = cs
    h = _CERO if b == _CERO else reducida(A.Div(b, A.Mul(A.Num(Fraction(2)), a)))
    k = c if h == _CERO else reducida(A.Sub(c, A.Mul(a, A.Mul(h, h))))
    trace.regla("cuadrado.mitad", f"la mitad del coeficiente de {var}, entre el de {var}², es {mvexpr_presentacion.pretty(h)}; se suma y se resta su cuadrado", why=f"({var} + h)² = {var}² + 2h{var} + h²")
    x = A.Sym(var)
    dentro = x if h == _CERO else A.Sub(x, h.arg) if isinstance(h, A.Neg) else A.Add(x, h)
    out: A.Expr = A.Pow(dentro, A.Num(Fraction(2)))
    if a != _UNO:
        out = A.Neg(out if a.arg == _UNO else A.Mul(a.arg, out)) if isinstance(a, A.Neg) else A.Mul(a, out)
    if k != _CERO:
        out = A.Sub(out, k.arg) if isinstance(k, A.Neg) else A.Add(out, k)
    return out, no_cero(a)


__all__ = ["completa_cuadrado", "divide", "mcd"]
