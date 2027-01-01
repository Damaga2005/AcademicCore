# SPDX-License-Identifier: MIT
"""Recorrido, variables y sustitucion, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``mvexpr_walk.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: variables, depends, constants, substitute.
"""

from __future__ import annotations

import functools

from academic_core.domain.circuits.mathlab.expresiones_ast import (Add, Call, Const, Derivative, Div, Expr, Integral, Limit, Mul, Neg, Num, Pow, RealRoot, Root, RootSum, Sub, Sum, Sym)
from academic_core.domain.circuits.mathlab.mvexpr_parser import (_make_pow)


_ATOMS = (Sym, Num, Const)
_BINARIES = (Add, Sub, Mul, Div)
_BINDERS = (Integral, Sum, Derivative, RootSum, RealRoot)


def _walk(e: Expr, bound: frozenset[str] = frozenset()):
    """Yield every node. ``bound`` holds the variables captured by a calculus
    object: the ``x`` of ``∫x²dx`` or of ``d/dx`` is bound, not free."""
    yield e
    t = type(e)
    if t is Sym or t is Num or t is Const:
        return
    if t is Add or t is Sub or t is Mul or t is Div:
        yield from _walk(e.left, bound)
        yield from _walk(e.right, bound)
    elif t is Neg:
        yield from _walk(e.arg, bound)
    elif t is Pow:
        yield from _walk(e.base, bound)
        yield from _walk(e.exponent, bound)
    elif t is Call:
        for a in e.args:
            yield from _walk(a, bound)
    elif t is Root:
        yield from _walk(e.radicand, bound)
    elif t is Integral:
        # the differential binds the variable in the integrand only
        yield from _walk(e.integrand, bound | {e.var})
        if e.lower is not None:
            yield from _walk(e.lower, bound)
        if e.upper is not None:
            yield from _walk(e.upper, bound)
    elif t is Limit:
        yield from _walk(e.expr, bound)
        yield from _walk(e.point, bound)
    elif t is Sum:
        yield from _walk(e.body, bound | {e.var})
        yield from _walk(e.lower, bound)
        yield from _walk(e.upper, bound)
    elif t is RootSum:
        # the polynomial is written in the bound variable too (P(r))
        yield from _walk(e.poli, bound | {e.var})
        yield from _walk(e.cuerpo, bound | {e.var})
    elif t is RealRoot:
        yield from _walk(e.poli, bound | {e.var})
    elif t is Derivative:
        yield from _walk(e.expr, bound | {e.var})


_EMPTY_FS: frozenset[str] = frozenset()


@functools.lru_cache(maxsize=32768)
def _bound_names_frozen(e: Expr) -> frozenset[str]:
    bound: set[str] = set()
    for node in _walk(e):
        if type(node) in _BINDERS:
            bound.add(node.var)
    return frozenset(bound)


@functools.lru_cache(maxsize=32768)
def _variables_libres(e: Expr) -> frozenset[str]:
    t = type(e)
    if t is Num or t is Const:
        return _EMPTY_FS
    if t is Sym:
        return frozenset((e.name,))
    if t is Neg:
        return _variables_libres(e.arg)
    if t is Add or t is Sub or t is Mul or t is Div:
        a = _variables_libres(e.left)
        b = _variables_libres(e.right)
        if not a:
            return b
        if not b or a is b:
            return a
        return a | b
    if t is Pow:
        a = _variables_libres(e.base)
        b = _variables_libres(e.exponent)
        if not a:
            return b
        if not b or a is b:
            return a
        return a | b
    if t is Root:
        return _variables_libres(e.radicand)
    if t is Call:
        args = e.args
        if len(args) == 1:
            return _variables_libres(args[0])
        res = _EMPTY_FS
        for a in args:
            va = _variables_libres(a)
            if va:
                res = va if not res else (res | va)
        return res
    syms: set[str] = set()
    bound: set[str] = set()
    for node in _walk(e):
        nt = type(node)
        if nt is Sym:
            syms.add(node.name)
        elif nt in _BINDERS:
            bound.add(node.var)
    if bound:
        syms -= bound
    return frozenset(syms)


def variables(e: Expr) -> set[str]:
    """Free variable names (calculus bindings excluded), sorted for determinism.

    Cache estructural (lru_cache) sobre expresiones inmutables: el estudio de una
    funcion pedia esto cientos de miles de veces sobre los mismos arboles,
    incluidos arboles iguales pero distintos como objetos."""
    t = type(e)
    if t is Num or t is Const:
        return set()
    if t is Sym:
        return {e.name}
    return set(_variables_libres(e))


def _bound_names(e: Expr) -> set[str]:
    return set(_bound_names_frozen(e))


def depends(e: Expr, var: str) -> bool:
    """Does ``var`` appear anywhere, *including* as a calculus binding?

    Unlike ``variables``, this is a raw mention: ``depends(integral(x, x), "x")``
    is ``True``. Use it to ask "where does this name show up at all".
    """
    t = type(e)
    if t is Num or t is Const:
        return False
    if t is Sym:
        return e.name == var
    return any(type(n) is Sym and n.name == var for n in _walk(e))


def constants(e: Expr) -> set[str]:
    return {n.name for n in _walk(e) if isinstance(n, Const)}


def substitute(e: Expr, var: str, value: Expr, *, inside: str = "") -> Expr:
    """Replace free occurrences of ``var`` by ``value`` (no evaluation, no rule).

    ``inside`` names the calculus binding we are inside, so that substituting
    ``x`` never rewrites the ``x`` of a nested ``d/dx`` or ``∫…dx``.
    """
    if isinstance(e, Sym):
        return value if e.name == var and var != inside else e
    if isinstance(e, (Num, Const)):
        return e
    if isinstance(e, Neg):
        return Neg(substitute(e.arg, var, value, inside=inside))
    if isinstance(e, Call):
        return Call(e.name, tuple(substitute(a, var, value, inside=inside) for a in e.args))
    if isinstance(e, Pow):
        return _make_pow(substitute(e.base, var, value, inside=inside),
                         substitute(e.exponent, var, value, inside=inside))
    if isinstance(e, Root):
        return Root(e.degree, substitute(e.radicand, var, value, inside=inside))
    if isinstance(e, Integral):
        return Integral(substitute(e.integrand, var, value, inside=e.var), e.var,
                        substitute(e.lower, var, value, inside=inside) if e.lower is not None else None,
                        substitute(e.upper, var, value, inside=inside) if e.upper is not None else None)
    if isinstance(e, Limit):
        return Limit(substitute(e.expr, var, value, inside=inside), e.var,
                     substitute(e.point, var, value, inside=inside), e.side)
    if isinstance(e, Sum):
        return Sum(substitute(e.body, var, value, inside=e.var), e.var,
                   substitute(e.lower, var, value, inside=inside),
                   substitute(e.upper, var, value, inside=inside))
    if isinstance(e, RootSum):
        return RootSum(substitute(e.poli, var, value, inside=e.var), e.var,
                       substitute(e.cuerpo, var, value, inside=e.var))
    if isinstance(e, RealRoot):
        return RealRoot(substitute(e.poli, var, value, inside=e.var), e.var, e.indice)
    if isinstance(e, Derivative):
        return Derivative(substitute(e.expr, var, value, inside=e.var), e.var, e.order)
    return type(e)(substitute(e.left, var, value, inside=inside),
                   substitute(e.right, var, value, inside=inside))
