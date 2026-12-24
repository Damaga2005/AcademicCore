# SPDX-License-Identifier: MIT
"""Sumas con letras: Σ rᵏ = (rⁿ⁺¹ − 1)/(r − 1), Σ a·rⁿ = a/(1 − r) si |r| < 1, Σ (a + b·k)."""

from __future__ import annotations

import math
from fractions import Fraction
from math import comb

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limite_con_letras as L
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.contrato import unsupported
from academic_core.domain.circuits.mathlab.fracciones_con_letras import no_cero, presentable, reducida
from academic_core.domain.circuits.mathlab.laplace_inversa_con_letras import _coeficientes
from academic_core.domain.circuits.mathlab.trace import Trace

_CERO, _UNO = A.Num(Fraction(0)), A.Num(Fraction(1))


def _factores(e: A.Expr, signo: int = 1) -> list[tuple[A.Expr, int]]:
    if isinstance(e, A.Mul):
        return _factores(e.left, signo) + _factores(e.right, signo)
    if isinstance(e, A.Div):
        return _factores(e.left, signo) + _factores(e.right, -signo)
    if isinstance(e, A.Neg):
        return [(A.Num(Fraction(-1)), 1), *_factores(e.arg, signo)]
    return [(e, signo)]


def _por(a: A.Expr, b: A.Expr) -> A.Expr:
    return b if a == _UNO else a if b == _UNO else A.Mul(a, b)


def _separa(termino: A.Expr, k: str) -> tuple[list[A.Expr], A.Expr]:
    """término = P(k)·Rᵏ: (coeficientes de P, R)."""
    fuera: A.Expr = _UNO
    poli: A.Expr = _UNO
    base: A.Expr = _UNO
    for f, s in _factores(termino):
        if k not in mvexpr_walk.variables(f):
            fuera = _por(fuera, f) if s > 0 else A.Div(fuera, f)
            continue
        if isinstance(f, A.Pow) and k not in mvexpr_walk.variables(f.base) and k in mvexpr_walk.variables(f.exponent):
            cs = _coeficientes(f.exponent, k)
            if len(cs) != 2:
                raise unsupported("en el exponente el índice tiene que ir sin elevar")
            m = cs[1]
            menos = isinstance(m, A.Neg) or isinstance(m, A.Num) and m.value < 0
            m = m.arg if isinstance(m, A.Neg) else A.Num(abs(m.value)) if isinstance(m, A.Num) else m
            r = f.base if m == _UNO else A.Pow(f.base, m)
            base = _por(base, r) if menos == (s < 0) else A.Div(base, r)
            if cs[0] != _CERO:
                q = A.Pow(f.base, cs[0])
                fuera = _por(fuera, q) if s > 0 else A.Div(fuera, q)
            continue
        if s < 0:
            raise unsupported("con letras se suman polinomios del índice por potencias rᵏ")
        poli = _por(poli, f)
    if k in {v for a in P.atoms_of(P.as_poly(poli)) for v in mvexpr_walk.variables(mvexpr_parser.parse(a))}:
        raise unsupported("con letras se suman polinomios del índice por potencias rᵏ")
    cs = _coeficientes(poli, k)
    if len(cs) > 5:
        raise unsupported("con letras, el polinomio del índice llega a grado 4")
    return [c if c == _CERO else reducida(_por(fuera, c)) for c in cs], base if base == _UNO else reducida(base)


def _antidiferencia(ps: list[A.Expr], r: A.Expr) -> list[A.Expr]:
    """Q con r·Q(k + 1) − Q(k) = P(k)."""
    def resta(p: A.Expr, ts: list[A.Expr]) -> A.Expr:
        for t in ts:
            p = A.Neg(t) if p == _CERO else A.Sub(p, t)
        return p
    if r == _UNO:
        q = [_CERO] * (len(ps) + 1)
        for j in range(len(ps) - 1, -1, -1):
            x = resta(ps[j], [_por(A.Num(Fraction(comb(i, j))), q[i]) for i in range(j + 2, len(q)) if q[i] != _CERO])
            q[j + 1] = _CERO if x == _CERO else reducida(A.Div(x, A.Num(Fraction(j + 1))))
        return q
    q = [_CERO] * len(ps)
    for j in range(len(ps) - 1, -1, -1):
        x = resta(ps[j], [_por(r, _por(A.Num(Fraction(comb(i, j))), q[i])) for i in range(j + 1, len(q)) if q[i] != _CERO])
        q[j] = _CERO if x == _CERO else reducida(A.Div(x, A.Sub(r, _UNO)))
    return q


def _en(q: list[A.Expr], x: A.Expr) -> A.Expr:
    out: A.Expr = _CERO
    for j, c in enumerate(q):
        if c == _CERO or x == _CERO and j:
            continue
        t = c if j == 0 else _por(c, x if j == 1 else A.Pow(x, A.Num(Fraction(j))))
        out = t if out == _CERO else A.Add(out, t)
    return out


def suma(termino: A.Expr, k: str, desde: int, hasta: A.Expr | None, trace: Trace) -> tuple[A.Expr, list[str]]:
    """``hasta`` None es infinito."""
    if hasta is not None and k in mvexpr_walk.variables(hasta):
        raise unsupported(f"el final de la suma no puede llevar el índice {k}")
    ps, r = _separa(termino, k)
    if hasta is None and (r == _UNO or not mvexpr_walk.variables(r) and abs(L._valor(r, {}) or 2) >= 1):
        raise unsupported("esa suma no se acerca a ningún número: los términos no se hacen pequeños")
    q = _antidiferencia(ps, r)
    trace.regla("suma.antidiferencia", f"se busca F({k}) con F({k} + 1) - F({k}) = término; la suma es la F del final menos la del principio" if r != _UNO or len(ps) > 1 else "todos los términos son iguales")
    inicio = _en(q, A.Num(Fraction(desde)))
    if inicio != _CERO and r != _UNO and desde:
        inicio = _por(inicio, r if desde == 1 else A.Pow(r, A.Num(Fraction(desde))))
    condiciones = [] if r == _UNO else no_cero(A.Sub(r, _UNO))
    if hasta is None:
        condiciones = [f"Si |{mvexpr_presentacion.pretty(r)}| < 1"] if mvexpr_walk.variables(r) else []
        return presentable(reducida(A.Neg(inicio))), condiciones
    otro = P.ordenado(P.as_poly(A.Add(hasta, _UNO)))
    final = _en(q, otro)
    if r != _UNO and final != _CERO:
        final = _por(final, A.Pow(r, otro))
    return reducida(final if inicio == _CERO else A.Sub(final, inicio)), condiciones


def comprueba(termino: A.Expr, k: str, desde: int, hasta: A.Expr | None, sale: A.Expr) -> bool:
    """La suma hecha término a término, con números en las letras."""
    fin = mvexpr_walk.variables(hasta) if hasta is not None else set()
    letras = sorted((mvexpr_walk.variables(termino) | mvexpr_walk.variables(sale)) - fin - {k})
    vistos = 0
    for vuelta, env in enumerate(L._entornos(letras)):
        for n in (desde, desde + 3, desde + 6) if hasta is not None else (0,):
            if hasta is None:
                env = {v: x / 4 for v, x in env.items()}
                tope = desde + 400
            else:
                env = {**env, **{v: float(n) for v in fin}}
                tope = L._valor(hasta, env)
                if tope is None or abs(tope - round(tope)) > 1e-9 or tope < desde or tope > desde + 400:
                    continue
            ts = [L._valor(termino, {**env, k: float(i)}) for i in range(desde, round(tope) + 1)]
            y = L._valor(sale, env)
            if y is None or None in ts or hasta is None and abs(ts[-1]) > 1e-12 * (1 + abs(y)):
                continue
            if abs(math.fsum(ts) - y) > 1e-8 * (1 + max(map(abs, ts))):
                return False
            vistos += 1
    return vistos >= 3


__all__ = ["comprueba", "suma"]
