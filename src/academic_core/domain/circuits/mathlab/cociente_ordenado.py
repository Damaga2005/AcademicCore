# SPDX-License-Identifier: MIT
"""Cómo se escribe una transformada: N(s)/D(s) en potencias decrecientes, con coeficientes
enteros y D en factores: ``3/(s^2 + 9)``, ``2/(s + 1)^3``, ``1/((s + 1)·(s + 2))``.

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

MAYOR_COEFICIENTE, MAS_CANDIDATAS = 10**8, 2000             # hasta aquí se buscan raíces racionales
MAS_LETRAS = 80                                             # y estas, con letras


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


def _divisores(n: int) -> list[int]:
    n = abs(n)
    bajos = [d for d in range(1, math.isqrt(n) + 1) if n % d == 0]
    return sorted({*bajos, *(n // d for d in bajos)})


def _reparte(D: list[int]) -> tuple[list[tuple[Fraction, int]], list[int]]:
    """Las raíces racionales de D, con sus veces, y lo que queda al quitarlas. D: enteros, D(0) ≠ 0.

    Con números demasiado grandes no se buscan: D queda entero, que también es correcto."""
    if len(D) < 3 or max(abs(D[0]), abs(D[-1])) > MAYOR_COEFICIENTE:
        return [], D
    raices = []
    candidatas = sorted({Fraction(signo * p, q) for p in _divisores(D[0]) for q in _divisores(D[-1]) for signo in (1, -1)}, key=lambda r: (abs(r), -r))
    if len(candidatas) > MAS_CANDIDATAS:
        return [], D
    for r in candidatas:
        veces = 0
        while len(D) > 1:                                   # D = (q·x − p)·cociente, exacto en enteros
            baja, resto = [0] * (len(D) - 1), 0
            for k in range(len(D) - 1, 0, -1):
                alto = D[k] + (baja[k] * r.numerator if k < len(baja) else 0)
                if alto % r.denominator:
                    resto = 1
                    break
                baja[k - 1] = alto // r.denominator
            if resto or D[0] + baja[0] * r.numerator:
                break
            D, veces = baja, veces + 1
        if veces:
            raices.append((r, veces))
    return raices, D


def _piezas(x: mx.Expr | None) -> list[tuple[mx.Expr, int]]:
    """Un monomio como base y veces: 2·a²·b → [(a, 2), (b, 1)]. Una exponencial es una pieza."""
    if x is None:
        return []
    if isinstance(x, mx.Mul):
        out = dict(_piezas(x.left))
        for b, n in _piezas(x.right):
            out[b] = out.get(b, 0) + n
        return list(out.items())
    if isinstance(x, mx.Pow) and isinstance(x.exponent, mx.Num) and x.exponent.value.denominator == 1 and 0 < x.exponent.value <= 6:
        return [(b, n * int(x.exponent.value)) for b, n in _piezas(x.base)]
    return [(x, 1)]


def _candidatas(D: list) -> list[mx.Expr]:
    """Las raíces que puede tener D (mónico) si es un producto de cosas como z − a, z + 2b o z − a·b: dividen al término independiente o son un sumando del segundo coeficiente."""
    fijo = _sumandos(D[0]) if isinstance(D[0], mx.Expr) else [(D[0], None)]
    letras: list[mx.Expr | None] = [None]
    if len(fijo) == 1:
        for b, n in _piezas(fijo[0][1]):
            letras = [x if k == 0 else p if x is None else mx.Mul(x, p) for x in letras for k in range(n + 1) for p in [_elevado(b, max(k, 1))]]
        q = fijo[0][0]
        numeros = {Fraction(1), *(Fraction(p, d) for p in _divisores(q.numerator) for d in _divisores(q.denominator))} if max(abs(q.numerator), q.denominator) <= 1000 else {Fraction(1)}
    else:
        numeros = {Fraction(1)}
    pares = sorted(((v, x) for x in letras[:MAS_LETRAS] for v in numeros), key=lambda p: (0 if p[1] is None else len(mx.text(p[1])), "" if p[1] is None else mx.text(p[1]), p[0] != 1, p[0]))[:MAS_LETRAS]
    pares = [(signo * v, x) for v, x in pares for signo in (1, -1)]
    pares += [(-q, x) for q, x in _sumandos(_expr(D[-2]))]   # el segundo coeficiente es la suma de las raíces: si son distintas, están ahí
    return [Q.num(v) if x is None else x if v == 1 else mx.Neg(x) if v == -1 else mx.Mul(Q.num(v), x) for v, x in pares]


def _con_letras(D: list) -> tuple[list[tuple[mx.Expr, int]], list]:
    """Lo mismo cuando hay letras: z² − (a + b)·z + a·b = (z − a)·(z − b). Cada raíz se comprueba dividiendo."""
    raices = []
    if _numero(D[-1]) != 1:
        return raices, D
    for r in _candidatas(D):
        veces = 0
        while len(D) > 1:
            baja = [D[-1]]                                  # Ruffini, del coeficiente alto al bajo
            for c in reversed(D[:-1]):
                baja.append(_racional(mx.Add(_expr(c), mx.Mul(r, _expr(baja[-1])))))
            if not _nulo(baja.pop()):
                break
            D, veces = baja[::-1], veces + 1
        if veces:
            raices.append((r, veces))
    return raices, D


def _expr(c) -> mx.Expr:
    return Q.num(c) if isinstance(c, Fraction) else c


def _elevado(e: mx.Expr, k: int) -> mx.Expr:
    return e if k == 1 else mx.Pow(e, mx.Num(Fraction(k)))


def denominador(D: list, var: str) -> mx.Expr:
    """D en factores: ``s·(s^2 + 4)``, ``(2·z - 1)^2``, ``(s + 1)·(s + 2)``. Con raíces que no son racionales, sin partir; ``s^2 - 4``, tampoco."""
    fuera = next(i for i, c in enumerate(D) if not _nulo(c))
    resto = list(D[fuera:])
    factores = [_elevado(mx.Sym(var), fuera)] if fuera else []
    delante = Fraction(1)
    numeros = [_numero(c) for c in resto]
    if None not in numeros and len(resto) > 1:
        delante = 1 / Fraction(math.lcm(*[c.denominator for c in numeros]))
        enteros = [int(c / delante) for c in numeros]
        comun = math.gcd(*enteros) * (-1 if enteros[-1] < 0 else 1)
        delante, enteros = delante * comun, [c // comun for c in enteros]
        raices, queda = ([], enteros) if len(enteros) == 3 and enteros[1] == 0 else _reparte(enteros)
        factores += [_elevado(polinomio([Fraction(-r.numerator), Fraction(r.denominator)], var), k) for r, k in raices]
        resto = [Fraction(c) for c in queda]
    elif len(resto) > 2:
        raices, resto = _con_letras(resto)
        factores += [_elevado(polinomio([_racional(mx.Neg(r)), Fraction(1)], var), k) for r, k in raices]
    grado = len(resto) - 1
    lider = _numero(resto[-1])
    base, k = None, 1
    if grado >= 2 and lider:
        expr = [limpio(mx.Div(_expr(c), Q.num(lider))) for c in resto]
        for k in (j for j in range(grado, 1, -1) if grado % j == 0):
            base = _raiz(expr, k)
            if base is not None:
                break
    if base is not None:
        bq = [_numero(c) for c in base]
        escala = math.lcm(*[c.denominator for c in bq]) if None not in bq else 1
        base = [c * escala for c in bq] if None not in bq else base
        factores.append(_elevado(polinomio(base, var), k))
        delante *= lider / Fraction(escala) ** k
    elif grado:
        factores.append(polinomio(resto, var))
    elif lider is not None:
        delante *= lider
    else:
        factores.insert(0, polinomio(resto, var))
    if delante != 1 or not factores:
        factores.insert(0, Q.num(delante))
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
