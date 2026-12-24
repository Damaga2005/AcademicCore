# SPDX-License-Identifier: MIT
"""Cómo se escribe una transformada: N(s)/D(s) en potencias decrecientes, con coeficientes
enteros y con las potencias sin desarrollar: ``3/(s^2 + 9)``, ``2/(s + 1)^3``.

Solo cambia la forma. Los polinomios son listas de coeficientes de grado bajo a alto:
``Fraction`` o expresiones constantes respecto a la variable.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import algebra_lineal as AL
from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.laplace_base import _como_q, _p_mul, _p_suma, _racional, limpio


def suma(fracciones: list[tuple[list, list[Fraction]]]) -> tuple[list, list[Fraction]]:
    """N y D de la suma, con el mínimo común múltiplo de los denominadores."""
    D = [Fraction(1)]
    for _n, d in fracciones:
        D = AL._p_recorta(AL._p_divmod(AL._p_mul(D, d), AL._p_gcd(D, d))[0])
    N = [mx.Num(Fraction(0))]
    for n, d in fracciones:
        N = _p_suma(N, _p_mul(n, [Q.num(c) for c in AL._p_recorta(AL._p_divmod(D, d)[0])]))
    return N, D


def entera(N: list, D: list[Fraction], ambos: bool = True) -> tuple[list, list[Fraction]] | None:
    """Sin factores comunes, con D de coeficientes enteros y líder positivo; ``None`` si N = 0.

    Con ``ambos``, también N si es racional: 1/(2·s) y no ½/s."""
    Nq = _como_q(N)
    if Nq is not None:
        if all(c == 0 for c in Nq):
            return None
        Nq = AL._p_recorta(Nq)
        g = AL._p_gcd(Nq, D)
        if len(g) > 1:
            Nq = AL._p_recorta(AL._p_divmod(Nq, g)[0])
            D = AL._p_recorta(AL._p_divmod(D, g)[0])
        N = [Q.num(c) for c in Nq]
    escala = Fraction(math.lcm(*[c.denominator for c in D]))
    if ambos and Nq is not None:
        escala *= math.lcm(*[(c * escala).denominator for c in Nq])
    if D[-1] < 0:
        escala = -escala
    D = [c * escala for c in D]
    N = [limpio(mx.Mul(c, Q.num(escala))) for c in N]
    comun = math.gcd(*[int(c) for c in D if c])
    Nq = _como_q(N)
    if Nq is not None and all(c.denominator == 1 for c in Nq) and any(Nq):
        comun = math.gcd(comun, *[int(c) for c in Nq if c])
    if comun > 1:
        D = [c / comun for c in D]
        N = [limpio(mx.Div(c, mx.Num(Fraction(comun)))) for c in N]
    return N, D


def _numero(c) -> Fraction | None:
    if isinstance(c, Fraction):
        return c
    v = mx.exact_value(c)
    return Fraction(v) if v is not None and not mx.variables(c) else None


def _sumandos(c: mx.Expr) -> list[tuple[Fraction, mx.Expr | None]]:
    """c = Σ q·x, con q racional y x sin números sueltos (``None`` si es solo un número)."""
    if isinstance(c, (mx.Add, mx.Sub)):
        menos = -1 if isinstance(c, mx.Sub) else 1
        return _sumandos(c.left) + [(menos * q, x) for q, x in _sumandos(c.right)]
    if isinstance(c, mx.Neg):
        return [(-q, x) for q, x in _sumandos(c.arg)]
    v = _numero(c)
    if v is not None:
        return [(v, None)] if v else []
    if isinstance(c, mx.Mul):
        a, b = _sumandos(c.left), _sumandos(c.right)
        if len(a) == len(b) == 1:
            (p, x), (q, y) = a[0], b[0]
            return [(p * q, y if x is None else x if y is None else mx.Mul(x, y))]
    if isinstance(c, mx.Div) and (v := _numero(c.right)):
        return [(q / v, x) for q, x in _sumandos(c.left)]
    return [(Fraction(1), c)]


def _une(total: mx.Expr | None, menos: bool, m: mx.Expr) -> mx.Expr:
    if total is None:
        return mx.Neg(m) if menos else m
    return mx.Sub(total, m) if menos else mx.Add(total, m)


def _coeficiente(c) -> tuple[bool, mx.Expr | None]:
    """(si lleva un menos delante, lo demás); ``None`` si es un 1. Los menos, detrás: b − a y no −a + b."""
    partes = [(c, None)] if isinstance(c, Fraction) else _sumandos(c)
    menos = all(q < 0 for q, _x in partes)
    out = None
    for q, x in sorted(partes, key=lambda p: (p[0] < 0) != menos):
        num = mx.Num(abs(q))
        out = _une(out, (q < 0) != menos, num if x is None else x if abs(q) == 1 else mx.Mul(num, x))
    return menos, None if out == mx.Num(Fraction(1)) else out


def polinomio(p: list, var: str) -> mx.Expr:
    """En potencias decrecientes y sin unos ni ceros a la vista."""
    total = None
    for k in range(len(p) - 1, -1, -1):
        if _nulo(p[k]):
            continue
        menos, c = _coeficiente(p[k])
        pot = None if k == 0 else mx.Sym(var) if k == 1 else mx.Pow(mx.Sym(var), mx.Num(Fraction(k)))
        if pot is None and c is not None and isinstance(c, (mx.Add, mx.Sub)) and not menos:
            for q, x in _sumandos(c):                       # el término independiente, sin paréntesis
                n = mx.Num(abs(q))
                total = _une(total, q < 0, n if x is None else x if abs(q) == 1 else mx.Mul(n, x))
            continue
        total = _une(total, menos, (c or mx.Num(Fraction(1))) if pot is None else pot if c is None else mx.Mul(c, pot))
    return total if total is not None else mx.Num(Fraction(0))


def _nulo(c) -> bool:
    v = _numero(c)
    return v == 0 or (v is None and (Q.es_cero(c) or not _sumandos(c)))


def _resta(a: list, b: list) -> list:
    n = max(len(a), len(b))
    cero = mx.Num(Fraction(0))
    return [_racional(mx.Sub(a[i] if i < len(a) else cero, b[i] if i < len(b) else cero)) for i in range(n)]


def _raiz(D: list, k: int) -> list | None:
    """El polinomio mónico P con P^k = D, o ``None``. D es mónico, con coeficientes expresión."""
    d = len(D) - 1
    e = d // k
    P = [mx.Num(Fraction(0))] * e + [mx.Num(Fraction(1))]

    def potencia() -> list:
        out = P
        for _ in range(k - 1):
            out = _p_mul(out, P)
        return out
    for i in range(1, e + 1):
        P[e - i] = _racional(mx.Div(_resta(D, potencia())[d - i], mx.Num(Fraction(k))))
    return P if all(_numero(c) == 0 for c in _resta(D, potencia())) else None


def denominador(D: list, var: str) -> mx.Expr:
    """D con la variable y las potencias sacadas: ``s·(s^2 + 4)``, ``(2·z - 1)^2``."""
    fuera = next(i for i, c in enumerate(D) if not _nulo(c))
    resto = list(D[fuera:])
    factores = []
    if fuera:
        factores.append(mx.Sym(var) if fuera == 1 else mx.Pow(mx.Sym(var), mx.Num(Fraction(fuera))))
    grado = len(resto) - 1
    lider = _numero(resto[-1])
    base, k = None, 1
    if grado >= 2 and lider:
        expr = [mx.Div(Q.num(c) if isinstance(c, Fraction) else c, Q.num(lider)) for c in resto]
        expr = [limpio(c) for c in expr]
        for k in (j for j in range(grado, 1, -1) if grado % j == 0):
            base = _raiz(expr, k)
            if base is not None:
                break
    if base is not None:
        bq = [_numero(c) for c in base]
        escala = math.lcm(*[c.denominator for c in bq]) if None not in bq else 1
        base = [c * escala for c in bq] if None not in bq else base
        delante = lider / Fraction(escala) ** k
        factores.append(mx.Pow(polinomio(base, var), mx.Num(Fraction(k))))
        if delante != 1:
            factores.insert(0, Q.num(delante))
    elif grado:
        numeros = [_numero(c) for c in resto]
        comun = math.gcd(*[int(c) for c in numeros]) if None not in numeros and all(c.denominator == 1 for c in numeros) else 1
        if comun > 1:                                       # 2·(z² − z + 1)
            resto = [c / comun for c in numeros]
            factores.insert(0, Q.num(comun))
        factores.append(polinomio(resto, var))
    elif not factores or lider != 1:
        factores.insert(0, polinomio(resto, var))
    out = factores[0]
    for f in factores[1:]:
        out = mx.Mul(out, f)
    return out


def cociente(N: list, D: list, var: str = "s") -> mx.Expr:
    """N/D escrito como en un libro."""
    N = [_racional(Q.sin_ceros(c)) if mx.variables(c) else c for c in N]
    if all(isinstance(c, Fraction) for c in D):
        par = entera(N, D)
        if par is None:
            return mx.Num(Fraction(0))
        N, D = par
        medios = math.lcm(*[q.denominator for c in N for q, _x in _sumandos(c)])
        if medios > 1:                                      # √3·z/(2·…) y no ½·√3·z/(…)
            N, D = [limpio(mx.Mul(c, Q.num(medios))) for c in N], [c * medios for c in D]
    else:
        D = [_racional(Q.sin_ceros(c)) for c in D]
        if _numero(D[-1]) is not None and _numero(D[-1]) < 0:
            N, D = [[_racional(mx.Neg(c)) for c in p] for p in (N, D)]
    n = polinomio(N, var)
    if len(D) == 1 and _numero(D[0]) == 1:
        return n
    if isinstance(n, mx.Neg):
        return mx.Neg(mx.Div(n.arg, denominador(D, var)))
    return mx.Div(n, denominador(D, var))


__all__ = ["cociente", "denominador", "entera", "polinomio", "suma"]
