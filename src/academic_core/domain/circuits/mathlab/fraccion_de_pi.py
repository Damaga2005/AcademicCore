# SPDX-License-Identifier: MIT
"""Un número hecho solo de fracciones y π multiplicando o dividiendo, sin fracciones dentro de fracciones: 1/(π/2) → 2/π."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A


def _monomio(e: A.Expr) -> tuple[Fraction, int] | None:
    """(q, k) con e = q·πᵏ, o None si hay algo más."""
    if isinstance(e, A.Num):
        return Fraction(e.value), 0
    if isinstance(e, A.Const) and e.name == "pi":
        return Fraction(1), 1
    if isinstance(e, A.Neg):
        return None if (m := _monomio(e.arg)) is None else (-m[0], m[1])
    if isinstance(e, (A.Mul, A.Div)):
        a, b = _monomio(e.left), _monomio(e.right)
        if a is None or b is None or isinstance(e, A.Div) and not b[0]:
            return None
        return (a[0] * b[0], a[1] + b[1]) if isinstance(e, A.Mul) else (a[0] / b[0], a[1] - b[1])
    if isinstance(e, A.Pow) and isinstance(e.exponent, A.Num) and Fraction(e.exponent.value).denominator == 1 and abs(e.exponent.value) <= 50:
        n, m = int(e.exponent.value), _monomio(e.base)
        return None if m is None or not m[0] and n <= 0 else (m[0] ** n, m[1] * n)
    return None


def sin_pisos(e: A.Expr) -> A.Expr:
    """La misma cantidad con π una sola vez abajo; si no hay π dividiendo, se deja como está."""
    m = _monomio(e)
    if m is None or m[1] >= 0 or not m[0]:
        return e
    q, k = m
    potencia: A.Expr = A.Const("pi") if k == -1 else A.Pow(A.Const("pi"), A.Num(Fraction(-k)))
    abajo = potencia if q.denominator == 1 else A.Mul(A.Num(Fraction(q.denominator)), potencia)
    sin_signo = A.Div(A.Num(Fraction(abs(q.numerator))), abajo)
    return A.Neg(sin_signo) if q < 0 else sin_signo


def una_vez(e: A.Expr) -> A.Expr:
    """200·π/(25·π) → 8; 3·π·2 → 6·π. Con π una sola vez, arriba o abajo; lo que no es fracción por potencia de π se deja como está."""
    m = _monomio(e)
    if m is None or m[0] and m[1] < 0:
        return sin_pisos(e)
    q, k = m
    if not q or not k:
        return A.Num(q)
    potencia: A.Expr = A.Const("pi") if k == 1 else A.Pow(A.Const("pi"), A.Num(Fraction(k)))
    return potencia if q == 1 else A.Neg(potencia) if q == -1 else A.Mul(A.Num(q), potencia)


__all__ = ["sin_pisos", "una_vez"]
