# SPDX-License-Identifier: MIT
"""A = Q·R y A = P·D·Pᵀ con las raíces escritas (1/√2, 2/√5) en vez de decimales."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import autovalores_exactos
from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import numeros_con_raices as NR
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

Matriz = list[list[Fraction]]
Raices = list[list[NR.Numero]]


def _punto(u, v) -> Fraction:
    return sum((x * y for x, y in zip(u, v, strict=True)), Fraction(0))


def _ortogonales(vectores: Matriz) -> Matriz:
    out: Matriz = []
    for v in vectores:
        w = list(v)
        for u in out:
            k = _punto(v, u) / _punto(u, u)
            w = [x - k * y for x, y in zip(w, u, strict=True)]
        if not any(w):
            raise ValidationError("BAD_INPUT: las columnas son dependientes: no hay una Q con todas las columnas")
        out.append(w)
    return out


def _unitario(w: list[Fraction]) -> list[NR.Numero]:
    raiz = NR.leer(NR.A.Root(2, NR.A.Num(_punto(w, w))))
    if raiz is None:
        raise UnsupportedError("UNSUPPORTED: los números son demasiado grandes")
    inv = NR.inverso(raiz)
    return [NR.por({1: x} if x else {}, inv) for x in w]


def _por(a: Raices, b: Raices) -> Raices:
    out = []
    for f in a:
        fila = []
        for c in zip(*b, strict=True):
            s: NR.Numero = {}
            for x, y in zip(f, c, strict=True):
                s = NR.mas(s, NR.por(x, y))
            fila.append(s)
        out.append(fila)
    return out


def _racional(a: Matriz) -> Raices:
    return [[{1: x} if x else {} for x in f] for f in a]


def _t(a):
    return [list(c) for c in zip(*a, strict=True)]


def _escrita(a: Raices) -> str:
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion

    return "[" + "; ".join(", ".join(mvexpr_presentacion.pretty(NR.expresion(x)) for x in f) for f in a) + "]"


def qr(a: Matriz, trace: Trace) -> dict[str, str]:
    if len(a) < len(a[0]):
        raise ValidationError("BAD_INPUT: hacen falta al menos tantas filas como columnas")
    w = _ortogonales(_t(a))
    for i, u in enumerate(w, 1):
        trace.regla("qr.columna", f"w{i} = ({', '.join(map(str, u))}), de módulo √{_punto(u, u)}" if _punto(u, u).denominator == 1 else f"w{i} = ({', '.join(map(str, u))}), de módulo √({_punto(u, u)})", why="a cada columna se le quita lo que ya va en la dirección de las anteriores")
    Q = _t([_unitario(u) for u in w])
    R = _por(_t(Q), _racional(a))
    if _por(Q, R) != _racional(a) or any(R[i][j] for i in range(len(R)) for j in range(i)):
        raise ValidationError("DISCREPANT: Q·R no da la matriz")
    return {"Q": _escrita(Q), "R": _escrita(R)}


def espectral(a: Matriz, trace: Trace) -> dict[str, str]:
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factores_q

    n = len(a)
    if a != _t(a):
        raise ValidationError("BAD_INPUT: la matriz no es simétrica")
    factores = _factores_q(autovalores_exactos.polinomio_caracteristico(a, trace))[1]
    if any(len(f) != 2 for f, _m in factores):
        raise UnsupportedError("UNSUPPORTED: algún autovalor no es una fracción")
    Qc = L.cuerpo("Q")
    columnas, diagonal = [], []
    for v, m in sorted(((-f[0] / f[1], m) for f, m in factores), reverse=True):
        base = _ortogonales(L.nucleo([[x - (v if i == j else 0) for j, x in enumerate(f)] for i, f in enumerate(a)], Qc))
        if len(base) != m:
            raise ValidationError("DISCREPANT: faltan autovectores")
        trace.regla("espectral.autovector", f"λ = {v}: " + ", ".join("(" + ", ".join(map(str, u)) + ")" for u in base), why="autovectores de cada autovalor, perpendiculares entre sí")
        columnas += [_unitario(u) for u in base]
        diagonal += [v] * m
    P = _t(columnas)
    D = [[diagonal[i] if i == j else Fraction(0) for j in range(n)] for i in range(n)]
    if _por(_por(P, _racional(D)), _t(P)) != _racional(a) or _por(_t(P), P) != _racional([[Fraction(i == j) for j in range(n)] for i in range(n)]):
        raise ValidationError("DISCREPANT: P·D·Pᵀ no da la matriz")
    return {"P": _escrita(P), "D": _escrita(_racional(D))}


__all__ = ["espectral", "qr"]
