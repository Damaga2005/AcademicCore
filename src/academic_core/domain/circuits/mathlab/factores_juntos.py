# SPDX-License-Identifier: MIT
"""Un producto con sus números juntos y delante: 5·(2x + 1)⁴·2 = 10·(2x + 1)⁴, √2·√3 = √6, x/√x = √x. No desarrolla ni reordena letras."""

from __future__ import annotations

from dataclasses import fields, replace
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A


def _factores(e: A.Expr) -> tuple[Fraction, list[A.Expr]]:
    if isinstance(e, A.Num):
        return Fraction(e.value), []
    if isinstance(e, A.Neg):
        k, fs = _factores(e.arg)
        return -k, fs
    if isinstance(e, A.Mul):
        (a, u), (b, v) = _factores(e.left), _factores(e.right)
        return a * b, u + v
    return Fraction(1), [e]


def _raices(fs: list[A.Expr]) -> tuple[Fraction, list[A.Expr]]:
    """√2·√3 → √6 y √2·√2 → 2; solo raíces cuadradas de enteros."""
    suelto = lambda f: isinstance(f, A.Root) and f.degree == 2 and isinstance(f.radicand, A.Num) and f.radicand.value > 0 and Fraction(f.radicand.value).denominator == 1  # noqa: E731
    nums = [f for f in fs if suelto(f)]
    if len(nums) < 2:
        return Fraction(1), fs
    dentro = 1
    for f in nums:
        dentro *= int(f.radicand.value)
    if dentro > 10**9:
        return Fraction(1), fs
    fuera, d = 1, 2
    while d * d <= dentro:
        while dentro % (d * d) == 0:
            dentro //= d * d
            fuera *= d
        d += 1
    raiz = [A.Root(2, A.Num(Fraction(dentro)))] if dentro > 1 else []
    return Fraction(fuera), raiz + [f for f in fs if not suelto(f)]


def _monta(k: Fraction, fs: list[A.Expr]) -> A.Expr:
    a = abs(k)
    if not fs:
        return A.Num(k)
    e = fs[0] if a == 1 else A.Mul(A.Num(a), fs[0])
    for f in fs[1:]:
        e = A.Mul(e, f)
    return A.Neg(e) if k < 0 else e


def junta(e: A.Expr) -> A.Expr:
    """La misma expresión, con cada producto así por dentro y por fuera."""
    if isinstance(e, (A.Num, A.Sym, A.Const)):
        return e
    cambios = {}
    for c in fields(e):
        v = getattr(e, c.name)
        nuevo = junta(v) if isinstance(v, A.Expr) else tuple(junta(x) if isinstance(x, A.Expr) else x for x in v) if isinstance(v, tuple) else v
        if nuevo != v:
            cambios[c.name] = nuevo
    e = replace(e, **cambios) if cambios else e
    if isinstance(e, A.Pow) and isinstance(e.exponent, A.Num) and e.exponent.value == 1:
        return e.base
    if isinstance(e, A.Mul):
        k, fs = _factores(e)
        if k == 0:
            return e                                        # 0·ln(x) no es 0 donde ln(x) no existe
        q, fs = _raices(fs)
        return _monta(k * q, fs)
    if isinstance(e, A.Div) and isinstance(e.right, A.Root) and e.right.degree == 2:
        k, fs = _factores(e.left)
        if e.right.radicand in fs and not isinstance(e.right.radicand, A.Num):
            fs[fs.index(e.right.radicand)] = e.right
            return _monta(k, fs)
    return e


__all__ = ["junta"]
