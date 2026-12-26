# SPDX-License-Identifier: MIT
"""Escribir la solución de x′ = A·x incógnita a incógnita: «x = C₁·e^(3t) − C₂·e^(−t)», con los vectores propios o, si no son bonitos, con los valores en t = 0."""

from __future__ import annotations

import re
from fractions import Fraction
from math import lcm

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import expresiones_ast as A_
from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab.discreta_base import _error
from academic_core.domain.circuits.mathlab.edo_sistemas import _leverrier
from academic_core.domain.circuits.mathlab.trace import Trace

_SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _racionales(p: list[Fraction]) -> list[Fraction]:
    """Las raíces racionales de p (de grado bajo a alto), sin repetir."""
    n = lcm(*(c.denominator for c in p))
    enteros = [int(c * n) for c in p]
    out = [Fraction(0)] if enteros[0] == 0 else []
    while enteros[0] == 0:
        enteros = enteros[1:]
    if max(abs(enteros[0]), abs(enteros[-1])) > 10**6:
        return out
    div = lambda v: [d for d in range(1, abs(v) + 1) if v % d == 0]  # noqa: E731
    for a in div(enteros[0]):
        for b in div(enteros[-1]):
            for x in (Fraction(a, b), Fraction(-a, b)):
                if x not in out and sum(c * x**i for i, c in enumerate(enteros)) == 0:
                    out.append(x)
    return out


def _exp(lam: Fraction, t: str) -> str:
    if lam == 0:
        return ""
    vez = {1: "", -1: "-"}.get(lam, f"{lam}·" if lam.denominator == 1 else f"({lam})·")
    return f"e^({vez}{t})" if vez or len(t) > 1 else f"e^{t}"


def _suma(terminos: list[tuple[Fraction, str]]) -> str:
    out = ""
    for c, letra in terminos:
        if c:
            cuanto = "" if abs(c) == 1 else f"{abs(c)}·" if c.denominator == 1 else f"({abs(c)})·"
            out += (" - " if c < 0 else " + ") + cuanto + letra
    return (out[3:] if out.startswith(" + ") else "-" + out[3:]) if out else "0"


def escribe(matriz: list, exponencial: list, letras: list[str], t: str, trace: Trace) -> dict[str, str]:
    A = [[Fraction(str(v)) for v in fila] for fila in matriz]
    n = len(A)
    if len(letras) != n or len(set(letras)) != n:
        raise _error("BAD_INPUT", "hace falta un nombre distinto para cada incógnita")
    K, modos = L.Racionales(), []
    for lam in sorted(_racionales(_leverrier(A)[0]), reverse=True):
        for v in L.nucleo([[A[i][j] - (lam if i == j else 0) for j in range(n)] for i in range(n)], K, Trace()):
            m = lcm(*(Fraction(x).denominator for x in v))
            v = [Fraction(x) * m for x in v]
            if next(x for x in v if x) < 0:
                v = [-x for x in v]
            if any(sum(A[i][j] * v[j] for j in range(n)) != lam * v[i] for i in range(n)):
                raise _error("DISCREPANT", "un vector propio no lo es")
            modos.append((lam, v))
    if len(modos) == n:
        trace.regla("sistema.modos", "; ".join(f"λ = {lam}: v = ({', '.join(map(str, v))})" for lam, v in modos), why="cada vector propio da una solución v·e^(λt), y la general es la suma de todas, cada una con su constante")
        partes = [f"C{str(k + 1).translate(_SUB)}" + (f"·{e}" if (e := _exp(lam, t)) else "") for k, (lam, _v) in enumerate(modos)]
        return {f"{x}({t})": _suma([(v[i], partes[k]) for k, (_lam, v) in enumerate(modos)]) for i, x in enumerate(letras)}
    trace.regla("sistema.desde_cero", "la solución es e^(At) por los valores en t = 0", why="los autovalores no son fracciones, o faltan vectores propios")
    out = {}
    for i, x in enumerate(letras):
        suma = []
        for j, y in enumerate(letras):
            if exponencial[i][j]:
                e = Q.a_expr(exponencial[i][j], t)
                texto = mvexpr_presentacion.pretty(e)
                suma.append(f"{y}(0)" if texto == "1" else f"{y}(0)·{texto}" if not isinstance(e, (A_.Add, A_.Sub, A_.Neg)) and texto[0] != "-" else f"{y}(0)·({texto})")
        texto = " + ".join(suma) or "0"
        out[f"{x}({t})"] = re.sub(r" \+ (\w+\(0\))·\(-([^()+]*(?:\([^()]*\)[^()+]*)*)\)(?= \+ |$)", r" - \1·\2", texto)       # + y(0)·(−sen t) → − y(0)·sen t
    return out


__all__ = ["escribe"]
