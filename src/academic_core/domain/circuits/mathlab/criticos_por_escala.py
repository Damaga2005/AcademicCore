# SPDX-License-Identifier: MIT
"""Puntos críticos con una letra cuando cambiarla solo cambia la escala: x³ + y³ − 3a·x·y, x³ − 3a·x + y², x⁴ + y⁴ − 4a·x·y.

Si f(tⁱ·x, tʲ·y, tᵏ·a) = t·f(x, y, a), los puntos con a > 0 son los de a = 1 estirados: x = X·a^(i/k), y = Y·a^(j/k), y su clase es la
misma. Igual con a < 0 y a = −1. Se comprueba con otros valores de la letra.
"""

from __future__ import annotations

import itertools
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.criticos_con_letras import _con
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_PRUEBAS = (Fraction(4), Fraction(-4), Fraction(9, 4), Fraction(-9, 4), Fraction(2), Fraction(-3))


def _pesos(*grupos: list[tuple[int, int, int]]) -> tuple[Fraction, Fraction] | None:
    """(i/k, j/k) con los que los monomios xᵐyⁿaᵖ de cada grupo (lo de arriba y lo de abajo) crecen lo mismo; None si no los hay o hay varios."""
    vistos = set()
    for i, j, k in itertools.product(range(1, 13), repeat=3):
        if all(len({m * i + n * j + p * k for m, n, p in g}) == 1 for g in grupos):
            vistos.add((Fraction(i, k), Fraction(j, k)))
    return next(iter(vistos)) if len(vistos) == 1 else None


def _expr(c: object) -> A.Expr:
    return c if isinstance(c, A.Expr) else A.Num(Fraction(c))


def _coordenada(c: A.Expr, letra: str, e: Fraction, positiva: bool) -> A.Expr:
    v = valor_real(c, {})
    if v is None:
        raise UnsupportedError("una coordenada no es un número")
    if abs(v) < 1e-14:
        return A.Num(Fraction(0))
    base: A.Expr = A.Sym(letra) if positiva else A.Neg(A.Sym(letra))
    if e.denominator == 1:
        n = e.numerator
        menos = not positiva and n % 2 == 1                   # (−a)³ = −a³
        potencia: A.Expr = A.Sym(letra) if n == 1 else A.Pow(A.Sym(letra), A.Num(Fraction(n)))
        c = A.Neg(c) if menos else c
    else:
        entera, resto = divmod(e.numerator, e.denominator)
        raiz = A.Root(e.denominator, base if resto == 1 else A.Pow(base, A.Num(Fraction(resto))))
        potencia = raiz if not entera else A.Mul(base if entera == 1 else A.Pow(base, A.Num(Fraction(entera))), raiz)
    return _por(c, potencia)


def _por(c: A.Expr, q: A.Expr) -> A.Expr:
    """c·q sin escribir el 1 y con el signo delante."""
    v = valor_real(c, {})
    if v < 0:
        dentro = c.arg if isinstance(c, A.Neg) else A.Num(-c.value) if isinstance(c, A.Num) else A.Neg(c)
        return A.Neg(_por(dentro, q))
    return q if abs(v - 1) < 1e-14 else A.Mul(c, q)


def criticos(f: A.Expr, x: str, y: str, trace: Trace) -> dict[str, str] | None:
    """Las filas de la respuesta por casos, o None si la función no es de esta forma."""
    from academic_core.domain.circuits.mathlab import calculo_hessiano

    letras = sorted(mvexpr_walk.variables(f) - {x, y})
    if len(letras) != 1:
        return None
    a, = letras
    if (partes := calculo_hessiano._fraccion(f)) is None:
        return None
    arriba, abajo = ([(P.mono_exp(m, x), P.mono_exp(m, y), P.mono_exp(m, a)) for m in p] for p in partes)
    if all(t[:2] == (0, 0) for t in abajo):                  # un sumando sin x ni y no mueve los puntos
        arriba = [t for t in arriba if t[:2] != (0, 0)]
    if not any(t[2] for t in arriba + abajo) or (pesos := _pesos(arriba, abajo)) is None:
        return None
    trace.regla("escala.pesos", f"Al cambiar {a} solo cambia la escala: x crece como {a}^({pesos[0]}) e y como {a}^({pesos[1]})", why=f"todos los sumandos con {x} o {y} crecen entonces lo mismo; basta resolver {a} = 1, {a} = −1 y {a} = 0")

    def con(v: Fraction) -> list[tuple[tuple, str]]:
        return calculo_hessiano.puntos_criticos(_con(f, {a: v}), [x, y])

    casos: dict[int, list[tuple[tuple[A.Expr, A.Expr], str]]] = {}
    for signo in (1, -1):
        puntos = con(Fraction(signo))
        if any(isinstance(c, float) for q, _k in puntos for c in q):
            raise UnsupportedError("las coordenadas no salen exactas")
        trace.regla("escala.caso", f"Con {a} = {signo}", after="; ".join(f"({', '.join(pres.pretty(_expr(c)) for c in q)}): {k}" for q, k in puntos) or "no hay puntos críticos")
        casos[signo] = [((_coordenada(_expr(q[0]), a, pesos[0], signo > 0), _coordenada(_expr(q[1]), a, pesos[1], signo > 0)), k) for q, k in puntos]
    try:
        en_cero = "; ".join(f"{k} en ({', '.join(pres.pretty(_expr(c)) for c in q)})" for q, k in con(Fraction(0))) or "no hay puntos críticos"
    except UnsupportedError:
        en_cero = ""
    for v in _PRUEBAS:                                       # otros números en la letra: tienen que salir los mismos puntos
        def cerca(u: tuple, w: tuple, v: Fraction = v) -> bool:
            return all(abs((valor_real(_con(s, {a: v}), {}) or 0.0) - float(valor_real(_expr(t), {}))) < 1e-7 * (1 + abs(float(v))) ** 2 for s, t in zip(u, w, strict=True))

        suyos, mios = con(v), casos[1 if v > 0 else -1]
        if len(suyos) != len(mios) or not all(any(cerca(u, w) and k == h for w, h in suyos) for u, k in mios):
            raise UnsupportedError("al poner números en la letra no salen los mismos puntos")
    filas = {}
    for signo, dice in ((1, ">"), (-1, "<")):
        filas[f"Si {a} {dice} 0"] = "; ".join(f"{k} en ({', '.join(pres.pretty(c) for c in q)})" for q, k in sorted(casos[signo], key=lambda s: "silla" in s[1])) or "no hay puntos críticos"
    if en_cero:
        filas[f"Si {a} = 0"] = en_cero
    return filas


__all__ = ["criticos"]
