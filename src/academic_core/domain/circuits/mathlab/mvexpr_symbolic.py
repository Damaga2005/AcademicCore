# SPDX-License-Identifier: MIT
"""Puente con el motor simbolico e0.1, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``mvexpr_symbolic.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: to_symbolic, from_symbolic.
"""

from __future__ import annotations

from fractions import Fraction
from academic_core.domain.circuits.mathlab.mvexpr_base import (E, PI, _FUNCTIONS)
from academic_core.domain.circuits.mathlab.expresiones_ast import (Add, Call, Const, Div, Expr, Mul, Neg, Num, Pow, Root, Sub, Sym, no_rule)
from academic_core.domain.circuits.mathlab.mvexpr_parser import (_make_pow)
from academic_core.domain.circuits.mathlab.mvexpr_valor_exacto import (exact_value)
from academic_core.domain.circuits.mathlab.mvexpr_walk import (variables)


PI_SIMBOLICO = "pi"


def to_symbolic(e: Expr):
    """Convert to ``symbolic.expr.Expr`` to reuse derive/integrate/solve/normal.

    Only expressions that E0.1 can represent are accepted: one variable, no
    ``pi``/``e``/``i`` and no calculus object. Anything else raises
    ``UnsupportedError`` with a reason in Spanish, never a silent fallback.
    """
    from academic_core.domain.circuits.symbolic import expr as sx

    return _to_symbolic(e, sx, set())


def _to_symbolic(e: Expr, sx, seen: set[str]):
    if isinstance(e, Num):
        return sx.Num(e.value)
    if isinstance(e, Sym):
        return sx.Sym(e.name)
    if isinstance(e, Const):
        if e.name == "pi":
            # pi travels as a symbol: the rules treat it as the constant it is (it
            # does not depend on the variable), symbolic.numeric gives it its value,
            # and from_symbolic turns it back into the constant. The parser never
            # produces a VARIABLE called «pi», so the name cannot collide. Without
            # this, cos(x + pi/6) could be neither differentiated nor integrated
            # (found 2026-10-06).
            return sx.Sym(PI_SIMBOLICO)
        raise no_rule(
            f"«{e.name}» solo se puede pasar al motor de una variable dentro de una potencia "
            f"como e^x, no suelto"
        )
    if isinstance(e, Neg):
        return sx.Neg(_to_symbolic(e.arg, sx, seen))
    if isinstance(e, Add):
        return sx.Add(_to_symbolic(e.left, sx, seen), _to_symbolic(e.right, sx, seen))
    if isinstance(e, Sub):
        return sx.Sub(_to_symbolic(e.left, sx, seen), _to_symbolic(e.right, sx, seen))
    if isinstance(e, Mul):
        return sx.Mul(_to_symbolic(e.left, sx, seen), _to_symbolic(e.right, sx, seen))
    if isinstance(e, Div):
        return sx.Div(_to_symbolic(e.left, sx, seen), _to_symbolic(e.right, sx, seen))
    if isinstance(e, Pow):
        # e^u must become exp(u): E0.1 has no rule for exp(1)^u ("base y
        # exponente variables"), so a literal exp(1) would be a dead end.
        if isinstance(e.base, Const) and e.base.name == "e":
            return sx.Fn("exp", _to_symbolic(e.exponent, sx, seen))
        if isinstance(e.base, Const) and e.base.name == "pi" and variables(e.exponent):
            # pi^u = exp(u·ln pi): the a^x rule of E0.1 wants a numeric base
            return sx.Fn("exp", sx.Mul(_to_symbolic(e.exponent, sx, seen),
                                       sx.Fn("log", sx.Sym(PI_SIMBOLICO))))
        if isinstance(e.base, Const) and e.base.name != "pi":
            raise no_rule(f"«{e.base.name}» elevado a algo no tiene forma en el motor de una variable")
        return sx.Pow(_to_symbolic(e.base, sx, seen), _to_symbolic(e.exponent, sx, seen))
    if isinstance(e, Root):
        if e.degree == 2:
            return sx.Fn("sqrt", _to_symbolic(e.radicand, sx, seen))
        # an n-th root is the power 1/n, which the power rule already knows: x^(1/3)
        # could be neither derived nor integrated before (found 2026-10-06)
        return sx.Pow(_to_symbolic(e.radicand, sx, seen),
                      sx.Num(Fraction(1, e.degree)))
    if isinstance(e, Call):
        name = {"ln": "log", "log10": None, "log": None, "abs": "abs"}.get(e.name, e.name)
        if name is None or len(e.args) != 1:
            raise no_rule(f"«{e.name}» no se puede pasar al motor de una variable")
        return sx.Fn(name, _to_symbolic(e.args[0], sx, seen))
    raise no_rule(f"«{type(e).__name__}» no se puede pasar al motor de una variable")


def from_symbolic(sxe):
    """Convert an ``symbolic.expr.Expr`` back into the multivariate layer."""
    from academic_core.domain.circuits.symbolic import expr as sx

    _BINARY = {sx.Add: Add, sx.Sub: Sub, sx.Mul: Mul, sx.Div: Div}

    def conv(e):
        if isinstance(e, sx.Num):
            return Num(e.value)
        if isinstance(e, sx.Sym):
            return PI if e.name == PI_SIMBOLICO else Sym(e.name)
        if isinstance(e, sx.Neg):
            return Neg(conv(e.arg))
        if isinstance(e, sx.Fn):
            if e.name == "log":
                return Call("ln", (conv(e.arg),))
            if e.name == "sqrt":
                return Root(2, conv(e.arg))
            if e.name == "exp":
                return _exp_as_power(conv(e.arg))
            if e.name in _FUNCTIONS:
                return Call(e.name, (conv(e.arg),))
            raise no_rule(f"«{e.name}» no tiene equivalente en varias variables")
        if isinstance(e, sx.Pow):
            return _make_pow(conv(e.base), conv(e.exponent))
        return _BINARY[type(e)](conv(e.left), conv(e.right))

    return conv(sxe)


def _exp_as_power(arg: Expr) -> Expr:
    """``exp(u)`` came from ``e^u``; only ``exp(1)`` is a bare ``e``.

    A bare ``exp(2)`` from E0.1 is *not* re-read as ``e^2``: the two spellings
    mean different exact things and the honest form of ``exp(2)`` here is a
    call, not a power.
    """
    value = exact_value(arg)
    if value is not None and value == 1:
        return E
    return Call("exp", (arg,))
