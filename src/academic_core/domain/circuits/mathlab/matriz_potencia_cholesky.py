# SPDX-License-Identifier: MIT
"""Aⁿ con n una letra, a partir de los autovalores, y A = L·Lᵀ (Cholesky) con las raíces sin sacar decimales."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import autovalores_exactos, mvexpr_presentacion, numeros_con_raices
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab.propiedades_matriz import _por, signo
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

Matriz = list[list[Fraction]]


def enesima(a: Matriz, trace: Trace, letra: str = "n") -> tuple[list[list[A.Expr]], int]:
    """(Aⁿ, desde qué n vale). Cada casilla es una suma de polinomio(n)·λⁿ, y se busca la que acierta las primeras potencias."""
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factores_q

    N = len(a)
    p = autovalores_exactos.polinomio_caracteristico(a, trace)
    factores = _factores_q(p)[1]
    if any(len(f) != 2 for f, _m in factores):
        raise UnsupportedError("UNSUPPORTED: algún autovalor no es una fracción: la potencia n solo se da con autovalores racionales")
    lambdas = [(-f[0] / f[1], m) for f, m in factores]
    desde = next((m for v, m in lambdas if v == 0), 0)
    terminos = [(v, j) for v, m in lambdas if v != 0 for j in range(m)]
    potencias = [[[Fraction(i == j) for j in range(N)] for i in range(N)]]
    for _ in range(desde + len(terminos) + 4):
        potencias.append(_por(potencias[-1], a))
    ns = range(desde, desde + len(terminos))
    sistema = [[Fraction(n) ** j * v**n for v, j in terminos] for n in ns]
    Q = L.cuerpo("Q")
    coefs = [[(L.resolver_sistema(sistema, [potencias[n][i][j] for n in ns], Q).particular if terminos else []) for j in range(N)] for i in range(N)]
    for n in range(desde, len(potencias)):
        for i in range(N):
            for j in range(N):
                if sum((c * Fraction(n) ** k * v**n for c, (v, k) in zip(coefs[i][j], terminos, strict=True)), Fraction(0)) != potencias[n][i][j]:
                    raise ValidationError("DISCREPANT: la fórmula no da las primeras potencias")
    trace.regla("potencia.forma", "Cada casilla es una suma de " + ", ".join(dict.fromkeys(_mono(Fraction(1), v, k, letra) for v, k in terminos)) + " con números delante" if terminos else "Todos los autovalores son 0: las potencias acaban siendo 0", why="con autovalores repetidos aparecen también n, n²…; los números salen de las primeras potencias")
    minimo = next(n for n in range(desde + 1) if all(_valor(coefs[i][j], terminos, m) == potencias[m][i][j] for m in range(n, desde + 1) for i in range(N) for j in range(N)))
    return [[_suma(coefs[i][j], terminos, letra) for j in range(N)] for i in range(N)], minimo


def _valor(coefs, terminos, n: int) -> Fraction:
    return sum((c * Fraction(n) ** k * v**n for c, (v, k) in zip(coefs, terminos, strict=True)), Fraction(0))


def _expr(c: Fraction, v: Fraction, k: int, letra: str) -> A.Expr:
    n = A.Sym(letra)
    partes: list[A.Expr] = []
    if k:
        partes.append(n if k == 1 else A.Pow(n, A.Num(Fraction(k))))
    if v == -1:
        partes.append(A.Pow(A.Num(Fraction(-1)), n))
    elif v != 1:
        partes.append(A.Pow(A.Num(v), n))
    if c != 1 or not partes:
        partes.insert(0, A.Num(c))
    out = partes[0]
    for x in partes[1:]:
        out = A.Mul(out, x)
    return out


def _mono(c: Fraction, v: Fraction, k: int, letra: str) -> str:
    return mvexpr_presentacion.pretty(_expr(c, v, k, letra))


def _suma(coefs, terminos, letra: str) -> A.Expr:
    total: A.Expr | None = None
    for c, (v, k) in sorted(((c, t) for c, t in zip(coefs, terminos, strict=True) if c), key=lambda x: (x[0] < 0, -abs(x[1][0]), -x[1][1])):
        t = _expr(abs(c), v, k, letra)
        total = (A.Neg(t) if c < 0 else t) if total is None else A.Sub(total, t) if c < 0 else A.Add(total, t)
    return total if total is not None else A.Num(Fraction(0))


def cholesky(a: Matriz, trace: Trace) -> list[list[A.Expr]]:
    n = len(a)
    if a != [list(f) for f in zip(*a, strict=True)]:
        raise ValidationError("BAD_INPUT: la matriz no es simétrica: no tiene factorización de Cholesky")
    if (clase := signo(a)) != "definida positiva":
        raise ValidationError(f"BAD_INPUT: la matriz es {clase}: solo las definidas positivas son L·Lᵀ")
    # A = l·D·lᵀ con fracciones, y L = l·√D
    low = [[Fraction(0)] * n for _ in range(n)]
    d: list[Fraction] = []
    for j in range(n):
        d.append(a[j][j] - sum((low[j][k] ** 2 * d[k] for k in range(j)), Fraction(0)))
        for i in range(j, n):
            low[i][j] = (a[i][j] - sum((low[i][k] * low[j][k] * d[k] for k in range(j)), Fraction(0))) / d[j]
    raices = [numeros_con_raices.leer(A.Root(2, A.Num(x))) for x in d]
    if any(r is None for r in raices):
        raise UnsupportedError("UNSUPPORTED: los números son demasiado grandes")
    casillas = [[numeros_con_raices.por({1: low[i][j]} if low[i][j] else {}, raices[j]) for j in range(n)] for i in range(n)]
    for i in range(n):
        for j in range(n):
            s: dict[int, Fraction] = {}
            for k in range(n):
                s = numeros_con_raices.mas(s, numeros_con_raices.por(casillas[i][k], casillas[j][k]))
            if s != ({1: a[i][j]} if a[i][j] else {}):
                raise ValidationError("DISCREPANT: L·Lᵀ no da la matriz")
    trace.regla("cholesky.diagonal", "En la diagonal: " + ", ".join(f"√{x}" if x.denominator == 1 else f"√({x})" for x in d), why="de cada elemento de la diagonal se resta lo que ya ponen las columnas anteriores, y se saca la raíz")
    return [[numeros_con_raices.expresion(x) for x in f] for f in casillas]


__all__ = ["cholesky", "enesima"]
