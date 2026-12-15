# SPDX-License-Identifier: MIT
"""Identidades hiperbolicas, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _r_hiberbolicas_relaciones, _r_hiberbolicas_doble_doblado, _r_hiberbolicas_inversa, _r_hiberbolicas_cero, _r_inversa_directa, _r_invierte, _r_unidad.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trig_base import (
    _arg,
    _doble,
    _escala_potencia,
    _factores,
    _fn,
    _is_call,
    _num,
    _potencia_de,
    _signo,
)

_HIPERBOLICAS = ("sinh", "cosh", "tanh")


#: ``f²(u) − 1 = g²(u)``. Only two pairs have this shape: ``cosh²−1 = sinh²`` and
#: ``coth²−1 = csch²``. ``tanh`` is *not* one of them (``1+tanh² = sech²+2``), and
#: neither is ``sinh`` — writing ``sinh²−1 = cosh²`` is a false identity, which is
#: exactly the sort of thing T-14 warns about and that the numeric check rejects.
_CUADRADO_MENOS_UNO = (("cosh", "sinh"), ("coth", "csch"))

#: ``1 − f²(u) = ±g²(u)``. The sign is hyperbolic, not cosmetic: ``1 − coth²`` is
#: ``−csch²``, and writing it as ``+csch²`` would be a false identity.
_UNO_MENOS_CUADRADO = (("tanh", "sech", 1), ("coth", "csch", -1))


def _r_hiberbolicas_relaciones(e: mx.Expr) -> mx.Expr | None:
    """``cosh²−sinh²=1``, ``1−tanh²=sech²`` and the reciprocals (T-14).

    There is deliberately no ``1 + f² = g²`` rule: no hyperbolic pair has that
    shape, and the only way to find out is to check.
    """
    if isinstance(e, mx.Sub):
        izquierda, derecha = e.left, e.right
        for nombre, recíproca, signo in _UNO_MENOS_CUADRADO:
            if izquierda == mx.ONE:
                x = _potencia_de(derecha, nombre, 2)
                if x is not None:
                    return _signo(signo, mx.Pow(_fn(recíproca, x), _num(2)))
        for nombre, recíproca in _CUADRADO_MENOS_UNO:
            if derecha == mx.ONE:
                x = _potencia_de(izquierda, nombre, 2)
                if x is not None:
                    return mx.Pow(_fn(recíproca, x), _num(2))
        # cosh²(u) − sinh²(u) = 1
        x, y = _potencia_de(izquierda, "cosh", 2), _potencia_de(derecha, "sinh", 2)
        if x is not None and y is not None and x == y:
            return mx.ONE
        # sinh²(u) − cosh²(u) = −1
        x, y = _potencia_de(izquierda, "sinh", 2), _potencia_de(derecha, "cosh", 2)
        if x is not None and y is not None and x == y:
            return mx.Num(Fraction(-1))
    elif isinstance(e, mx.Div):
        izquierda, derecha = e.left, e.right
        for numerador, denominador, nombre in (("sinh", "cosh", "tanh"),
                                              ("cosh", "sinh", "coth")):
            a, b = _arg(izquierda, numerador), _arg(derecha, denominador)
            if a is not None and b is not None and a == b:
                return _fn(nombre, a)
        if izquierda == mx.ONE:
            for fuente, destino in (("cosh", "sech"), ("sinh", "csch"),
                                    ("tanh", "coth")):
                u = _arg(derecha, fuente)
                if u is not None:
                    return _fn(destino, u)
    elif isinstance(e, mx.Mul):
        coeficiente, factores = _factores(e)
        if coeficiente == 1 and len(factores) == 2:
            for p, q in (("cosh", "sech"), ("sinh", "csch"), ("tanh", "coth")):
                u, v = _arg(factores[0], p), _arg(factores[1], q)
                if u is not None and v is not None and u == v:
                    return mx.ONE
                u, v = _arg(factores[0], q), _arg(factores[1], p)
                if u is not None and v is not None and u == v:
                    return mx.ONE
    return None


def _r_hiberbolicas_doble_doblado(e: mx.Expr) -> mx.Expr | None:
    """``cosh²+sinh² = cosh(2x)``, ``1+2·sinh² = cosh(2x)`` (T-14 inverso)."""
    if isinstance(e, mx.Add):
        for a, b in ((e.left, e.right), (e.right, e.left)):
            x = _potencia_de(a, "cosh", 2)
            y = _potencia_de(b, "sinh", 2)
            if x is not None and x == y:
                return _fn("cosh", _doble(x))
            x = _potencia_de(a, "sinh", 2)
            y = _potencia_de(b, "cosh", 2)
            if x is not None and x == y:
                return _fn("cosh", _doble(x))
        # 1 + 2·sinh²(u) = cosh(2u). It is a *sum*, not a difference: cosh(2x) =
        # cosh²+sinh² and cosh² = 1 + sinh², so the two 1's cancel in the middle.
        for uno, resto in ((e.left, e.right), (e.right, e.left)):
            if uno != mx.ONE:
                continue
            u = _escala_potencia(resto, Fraction(2), "sinh", 2)
            if u is not None:
                return _fn("cosh", _doble(u))
    elif isinstance(e, mx.Mul):
        coeficiente, factores = _factores(e)
        if coeficiente == 2 and len(factores) == 2:
            a, b = _arg(factores[0], "sinh"), _arg(factores[1], "cosh")
            if a is None or b is None or a != b:
                a, b = _arg(factores[0], "cosh"), _arg(factores[1], "sinh")
            if a is not None and b is not None and a == b:
                return _fn("sinh", _doble(a))
    return None


def _r_hiberbolicas_inversa(e: mx.Expr) -> mx.Expr | None:
    """``sinh(asinh(x)) = x`` and its two sisters (T-14).

    These are safe in *every* direction, unlike the circular ones: the hyperbolic
    functions are one-to-one on the whole real line, so there is no branch to
    get wrong. T-11 is exactly about the circular case where there is.
    """
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    for directa, inversa in (("sinh", "asinh"), ("cosh", "acosh"), ("tanh", "atanh")):
        if e.name == directa and _is_call(e.args[0], inversa):
            return e.args[0].args[0]
    return None


def _r_hiberbolicas_cero(e: mx.Expr) -> mx.Expr | None:
    """``sinh(0)=0``, ``cosh(0)=1``, ``tanh(0)=0`` — the only exact ones at zero."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1 and e.args[0] == mx.ZERO):
        return None
    if e.name in {"sinh", "tanh"}:
        return mx.ZERO
    if e.name == "cosh":
        return mx.ONE
    return None


def _r_inversa_directa(e: mx.Expr) -> mx.Expr | None:
    """``sin(asin(u)) = u`` and its sisters, where they hold everywhere (T-11).

    Only the direction that is true wherever it is defined. The other one,
    ``asin(sin(x))``, is piecewise and the engine refuses it on purpose: the
    branches and their intervals live in :mod:`ramas`, with the reason in Spanish
    for the student (§5.4, §5.7).
    """
    from academic_core.domain.circuits.mathlab.ramas import INVERSAS

    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    inversa = INVERSAS.get(e.name)
    if inversa is None or not _is_call(e.args[0], inversa):
        return None
    return e.args[0].args[0]


def _r_invierte(e: mx.Expr) -> mx.Expr | None:
    """``1/(1/u) = u`` and ``u/(1/u) = u²``: a quotient of quotients.

    Not a rare shape. It is what appears the moment a reciprocal is written the
    long way — ``sec(x)`` as ``1/cos(x)``, or ``cos(x) = 1/sec(x)`` — and left
    unfolded it hides the very structure the equation solver looks for.
    """
    if not isinstance(e, mx.Div):
        return None
    if not (isinstance(e.right, mx.Div) and e.right.left == mx.ONE):
        return None
    u = e.right.right
    if e.left == mx.ONE:
        return u
    if e.left == u:
        return mx.Pow(u, _num(2))
    return None


def _r_unidad(e: mx.Expr) -> mx.Expr | None:
    """Fold ``1·u`` and ``u·1``, so a simplification is shown in its plain form.

    ``0`` is deliberately *not* folded: ``0·tan(x)`` is undefined wherever
    ``tan`` is, while the product is not, and §5.7 asks for the hypotheses of a
    step to be checked rather than assumed away.
    """
    if not isinstance(e, mx.Mul):
        return None
    if e.left == mx.ONE:
        return e.right
    if e.right == mx.ONE:
        return e.left
    return None
