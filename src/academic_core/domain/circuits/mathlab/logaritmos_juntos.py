# SPDX-License-Identifier: MIT
"""Sumas y cocientes de logaritmos de fracciones, juntos: ln 8 − ln 2 = 2·ln 2, (ln 8 − ln 2)/ln 2 = 2, 2·ln 2/ln 4 = 1."""

from __future__ import annotations

from fractions import Fraction
from functools import reduce
from math import gcd, lcm

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion

Suma = dict[int, Fraction]                                  # {primo: coeficiente de su logaritmo}


def _primos(n: int) -> dict[int, int]:
    out: dict[int, int] = {}
    p = 2
    while p * p <= n:
        while n % p == 0:
            out[p] = out.get(p, 0) + 1
            n //= p
        p += 1
    if n > 1:
        out[n] = out.get(n, 0) + 1
    return out


def _numero(e: A.Expr) -> Fraction | None:
    if isinstance(e, A.Num):
        return Fraction(e.value)
    if isinstance(e, A.Neg):
        return None if (v := _numero(e.arg)) is None else -v
    if isinstance(e, A.Div):
        a, b = _numero(e.left), _numero(e.right)
        return a / b if a is not None and b else None
    return None


def leer(e: A.Expr) -> Suma | None:
    """La suma de logaritmos que es ``e``, o None si lleva cualquier otra cosa."""
    if isinstance(e, A.Call) and e.name == "ln" and len(e.args) == 1:
        v = _numero(e.args[0])
        if v is None or v <= 0 or max(v.numerator, v.denominator) > 10**9:
            return None
        s = {p: Fraction(k) for p, k in _primos(v.numerator).items()}
        for p, k in _primos(v.denominator).items():
            s[p] = s.get(p, Fraction(0)) - k
        return s
    if isinstance(e, A.Neg):
        s = leer(e.arg)
        return None if s is None else {p: -k for p, k in s.items()}
    if isinstance(e, (A.Add, A.Sub)):
        a, b = leer(e.left), leer(e.right)
        if a is None or b is None:
            return None
        signo = 1 if isinstance(e, A.Add) else -1
        return {p: k for p in {**a, **b} if (k := a.get(p, Fraction(0)) + signo * b.get(p, Fraction(0)))}
    if isinstance(e, A.Mul):
        for u, v in ((e.left, e.right), (e.right, e.left)):
            if (k := _numero(u)) is not None and (s := leer(v)) is not None:
                return {p: k * x for p, x in s.items() if k}
    if isinstance(e, A.Div) and (k := _numero(e.right)) and (s := leer(e.left)) is not None:
        return {p: x / k for p, x in s.items()}
    return None


def _uno(s: Suma) -> tuple[Fraction, Fraction] | None:
    """(c, r) con s = c·ln r, r > 1."""
    abajo = reduce(lcm, (k.denominator for k in s.values()), 1)
    arriba = reduce(gcd, (int(k * abajo) for k in s.values()), 0)
    c, r = Fraction(arriba, abajo), Fraction(1)
    if sum(abs(int(k / c)) * p.bit_length() for p, k in s.items()) > 64:
        return None
    for p, k in s.items():
        r *= Fraction(p) ** int(k / c)
    return (c, r) if r > 1 else (-c, 1 / r)


def _ln(r: Fraction) -> A.Expr:
    n = A.Num(Fraction(r.numerator))
    return A.Call("ln", (n if r.denominator == 1 else A.Div(n, A.Num(Fraction(r.denominator))),))


def _por(c: int, x: A.Expr) -> A.Expr:
    return x if c == 1 else A.Mul(A.Num(Fraction(c)), x)


def _fraccion(c: Fraction, arriba: A.Expr, abajo: A.Expr | None) -> A.Expr:
    num = _por(abs(c.numerator), arriba)
    den = abajo and _por(c.denominator, abajo) or (A.Num(Fraction(c.denominator)) if c.denominator > 1 else None)
    e = A.Div(num, den) if den is not None else num
    return A.Neg(e) if c < 0 else e


def junta(e: A.Expr) -> A.Expr:
    """La misma cuenta escrita con un logaritmo arriba y, si hace falta, otro abajo; ``e`` si no es de esta forma o no queda más corta."""
    abajo = leer(e.right) if isinstance(e, A.Div) else None
    s, t = (leer(e.left), abajo) if abajo else (leer(e), None)
    if s is None:
        return e
    if not s:
        return A.Num(Fraction(0))
    if t:
        q = {s.get(p, Fraction(0)) / t[p] if p in t else None for p in {**s, **t}}
        if len(q) == 1 and None not in q:
            v = q.pop()
            return A.Num(v)
    a, b = _uno(s), _uno(t) if t else (Fraction(1), None)
    if a is None or b is None:
        return e
    nueva = _fraccion(a[0] / b[0], _ln(a[1]), None if b[1] is None else _ln(b[1]))
    return nueva if len(mvexpr_presentacion.text(nueva)) < len(mvexpr_presentacion.text(e)) else e


__all__ = ["junta", "leer"]
