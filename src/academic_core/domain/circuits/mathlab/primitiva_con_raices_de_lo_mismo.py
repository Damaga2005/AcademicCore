# SPDX-License-Identifier: MIT
"""∫ de una función racional de x y de raíces de una misma L = (ax + b)/(cx + d): 1/(√x + ∛x), √((1 + x)/(3 − x))…

Con u = L^(1/m), siendo m el mínimo común múltiplo de los índices, desaparecen todas las raíces: x = (d·uᵐ − b)/(a − c·uᵐ), y queda un cociente de polinomios en u.
"""

from __future__ import annotations

from dataclasses import fields, replace
from fractions import Fraction
from math import gcd, lcm

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_INDICE_MAX = 12


def _tex(raiz: mx.Expr, x_de_u: mx.Expr, en_u: mx.Expr, F: mx.Expr, var: str, letra: str) -> str:
    """``u = ⁿ√…,  x = …`` y la integral en ``u`` ya hecha (todo o nada)."""
    t, integral = [LX.latex_o_vacio(x) for x in (raiz, x_de_u)], LX.integral_igual(en_u, letra, F)
    if not all(t) or not integral:
        return ""
    return rf"{letra} = {t[0]},\quad {LX.latex_o_vacio(mx.Sym(var))} = {t[1]}\;:\;\;" + integral


def _raiz(e: mx.Expr) -> tuple[mx.Expr, Fraction] | None:
    """(L, 1/n) de una raíz; (L, p/q) de una potencia con exponente quebrado."""
    if isinstance(e, mx.Root):
        return e.radicand, Fraction(1, e.degree)
    if isinstance(e, mx.Pow) and isinstance(k := mx.exact_value(e.exponent), Fraction) and k.denominator > 1:
        return e.base, k
    return None


def _cambia(e: mx.Expr, regla) -> mx.Expr:
    if (nuevo := regla(e)) is not None:
        return nuevo
    campos = {}
    for c in fields(e):
        v = getattr(e, c.name)
        campos[c.name] = _cambia(v, regla) if isinstance(v, mx.Expr) else tuple(_cambia(a, regla) if isinstance(a, mx.Expr) else a for a in v) if isinstance(v, tuple) else v
    return replace(e, **campos)


def _num(v) -> mx.Expr:
    return mx.Num(Fraction(v))


def primitiva(f: mx.Expr, var: str, trace: Trace, profundidad: int = 0) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import integracion_metodos, mvexpr_walk
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab.impropias_exactas import _coeficientes
    from academic_core.domain.circuits.mathlab.integracion_base import _d, _limpio

    no = UnsupportedError("no es una función racional de x y de raíces de una misma expresión")
    raices = [r for n in mvexpr_walk._walk(f) if (r := _raiz(n)) is not None and mx.depends(r[0], var)]
    if not raices or len({mx.text(_limpio(L)) for L, _k in raices}) != 1 or mx.variables(f) != {var}:
        raise no
    L, m = raices[0][0], lcm(*(k.denominator for _L, k in raices))
    if isinstance(L, mx.Div):
        arriba, abajo = _coeficientes(L.left, var), _coeficientes(L.right, var)
    else:
        arriba, abajo = _coeficientes(L, var), [Fraction(1)]
    if m > _INDICE_MAX or not arriba or not abajo or max(len(arriba), len(abajo)) != 2:
        raise no
    (b, a), (d, c) = ([*p, Fraction(0)][:2] for p in (arriba, abajo))
    if a * d == b * c:
        raise no
    letra = next(n for n in "uwvtsz" if n != var)
    u = mx.Sym(letra)
    um = mx.Pow(u, _num(m))
    x_de_u = _limpio(mx.Div(mx.Sub(mx.Mul(mx.Num(d), um), mx.Num(b)), mx.Sub(mx.Num(a), mx.Mul(mx.Num(c), um))))

    def sin_raiz(e: mx.Expr) -> mx.Expr | None:
        r = _raiz(e)
        return mx.Pow(u, _num(r[1] * m)) if r is not None and mx.depends(e, var) else None
    en_u = _limpio(mx.Mul(mx.substitute(_cambia(f, sin_raiz), var, x_de_u), _d(x_de_u, letra)))
    if var in mx.variables(en_u) or P.as_ratio(en_u, letra) is None:
        raise no
    F = integracion_metodos.primitiva(en_u, letra, Trace(), profundidad + 1)

    def deshaz(e: mx.Expr) -> mx.Expr | None:
        if e == u:
            return mx.Root(m, L)
        if isinstance(e, mx.Pow) and e.base == u and isinstance(k := mx.exact_value(e.exponent), Fraction) and k.denominator == 1 and k > 0:
            g = gcd(int(k), m)
            raiz = L if m == g else mx.Root(m // g, L)
            return raiz if k == g else mx.Pow(raiz, _num(k / g))
        return None
    trace.regla("integral.raices_de_lo_mismo", f"u = {mx.pretty(mx.Root(m, L))}, {var} = {mx.pretty(x_de_u)}: ∫ {mx.pretty(en_u)} d{letra} = {mx.pretty(F)}",
                why=f"con u elevado a {m}, el mínimo común múltiplo de los índices, desaparecen todas las raíces y queda un cociente de polinomios",
                latex=_tex(mx.Root(m, L), x_de_u, en_u, F, var, letra))
    return _cambia(F, deshaz)


__all__ = ["primitiva"]
