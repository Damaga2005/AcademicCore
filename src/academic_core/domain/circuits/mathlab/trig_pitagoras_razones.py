# SPDX-License-Identifier: MIT
"""Identidades de pitagoras y razones, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _r_pitagoras, _cos, _r_razones, _r_reciprocas.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trig_base import (
    _arg,
    _desde_factores,
    _factores,
    _fn,
    _num,
    _potencia_de,
)


def _r_pitagoras(e: mx.Expr) -> mx.Expr | None:
    """``sin²+cos² = 1`` and its solved forms, recognised by structure (T-02)."""
    if isinstance(e, mx.Add):
        izquierda, derecha = e.left, e.right
        for a, b in ((izquierda, derecha), (derecha, izquierda)):
            x, y = _potencia_de(a, "sin", 2), _potencia_de(b, "cos", 2)
            if x is not None and y is not None and x == y:
                return mx.ONE
        for constante, nombre, recíproca in ((izquierda, "tan", "sec"),
                                            (izquierda, "cot", "csc"),
                                            (derecha, "tan", "sec"),
                                            (derecha, "cot", "csc")):
            otro = derecha if constante is izquierda else izquierda
            if constante != mx.ONE:
                continue
            x = _potencia_de(otro, nombre, 2)
            if x is not None:
                return mx.Pow(_fn(recíproca, x), _num(2))
    elif isinstance(e, mx.Sub):
        izquierda, derecha = e.left, e.right
        if izquierda == mx.ONE:  # 1 - sin² = cos² ; 1 - cos² = sin²
            for nombre, resto in (("sin", "cos"), ("cos", "sin")):
                x = _potencia_de(derecha, nombre, 2)
                if x is not None:
                    return mx.Pow(_fn(resto, x), _num(2))
        if derecha == mx.ONE:  # sec² - 1 = tan² ; csc² - 1 = cot²
            for nombre, resto in (("sec", "tan"), ("csc", "cot")):
                x = _potencia_de(izquierda, nombre, 2)
                if x is not None:
                    return mx.Pow(_fn(resto, x), _num(2))
        for nombre, resto in (("sec", "tan"), ("csc", "cot")):
            # sec² - tan² = 1 ; csc² - cot² = 1
            x, y = _potencia_de(izquierda, nombre, 2), _potencia_de(derecha, resto, 2)
            if x is not None and y is not None and x == y:
                return mx.ONE
    return None


def _cos(u: mx.Expr, potencia: int) -> mx.Expr:
    base = _fn("cos", u)
    return base if potencia == 1 else mx.Pow(base, mx.Num(potencia))


#: (arriba, el denominador en forma de cociente, el socio en forma de producto,
#: lo que queda). ``None`` means the product spelling has nothing to recognise:
#: the reciprocal of ``sec`` is ``cos``, so ``cos/sec`` read as a product is
#: ``cos·cos``, which needs no rule.
#:
#: The product column is written out instead of derived from the quotient one,
#: because deriving it is wrong and was: taking «the reciprocal of the
#: denominator» to mean ``csc`` turns ``cos·csc`` into ``cos^2``, and
#: ``cos(x)·cosec(x)`` is ``cotg(x)``, not ``cos^2(x)``. A sampling check caught it
#: on 398 of 399 points; the table and the reasoning behind it are both wrong in
#: the same direction, which is the sort of mistake that reads like a derivation.
_RACIONALES_DE_UN_MISMO_ARGUMENTO = (
    ("sin", "tan", "cot", lambda u: _fn("cos", u)),                  # sen/tg = cos
    ("cos", "sec", None, lambda u: _cos(u, 2)),                      # cos/sec = cos²
    ("tan", "sin", "csc", lambda u: mx.Div(mx.Num(1), _fn("cos", u))),
    ("sec", "cos", None, lambda u: mx.Div(mx.Num(1), _cos(u, 2))),
    ("cos", None, "csc", lambda u: _fn("cot", u)),                   # cos·cosec = cot
)


def _r_razones(e: mx.Expr) -> mx.Expr | None:
    """``sen(u)/tg(u) = cos(u)`` and its siblings, all of the same argument.

    These are the two identities T-02 asks for and they are **not** in
    :data:`_REGLAS`, on purpose. ``sen(x)/tg(x)`` and ``cos(x)`` are not the same
    function: the first does not exist at ``pi/2`` and the second does. Putting
    this in the default simplification changes the domain of the expression, and
    the domain is what the solvers read — measured, it moved 193 of 383 answers to
    the wrong side of an inequality. So it lives in an objective of its own, which
    a caller asks for on purpose and can refuse.

    What the rule does NOT do is pretend the identity holds everywhere. It is a
    trigonometric step, and the step says where it holds.
    """
    coeficiente = Fraction(1)
    if isinstance(e, mx.Div):
        izquierda, derecha = e.left, e.right
        forma = "cociente"
        coeficiente, factores = _factores(izquierda)
        # `1/(...)` has no factor to the left of the bar, and a numerator with two
        # of them is a product the rule has no opinion about
        if len(factores) != 1:
            return None
        izquierda = factores[0]
    elif isinstance(e, mx.Mul):
        propio, factores = _factores(e)
        if len(factores) != 2:
            return None
        coeficiente, izquierda, derecha = propio, factores[0], factores[1]
        forma = "producto"
    else:
        return None

    for arriba, abajo, socio, resultado in _RACIONALES_DE_UN_MISMO_ARGUMENTO:
        u = _arg(izquierda, arriba)
        if u is None:
            continue
        nombre = abajo if forma == "cociente" else socio
        if nombre is None or _arg(derecha, nombre) != u:
            continue
        salida = resultado(u)
        return salida if coeficiente == 1 else _desde_factores(coeficiente, [salida])
    return None


def _r_reciprocas(e: mx.Expr) -> mx.Expr | None:
    """``tan = sin/cos`` and every reciprocal form of the same relation (T-02)."""
    if isinstance(e, mx.Div):
        izquierda, derecha = e.left, e.right
        for numerador, denominador, nombre in (("sin", "cos", "tan"),
                                              ("cos", "sin", "cot")):
            a, b = _arg(izquierda, numerador), _arg(derecha, denominador)
            if a is not None and b is not None and a == b:
                return _fn(nombre, a)
        if izquierda == mx.ONE:  # 1/cos = sec ; 1/sin = csc ; 1/tan = cot
            for fuente, destino in (("cos", "sec"), ("sin", "csc"), ("tan", "cot")):
                u = _arg(derecha, fuente)
                if u is not None:
                    return _fn(destino, u)
    elif isinstance(e, mx.Mul):
        coeficiente, factores = _factores(e)
        if coeficiente == 1 and len(factores) == 2:  # cos·sec = 1 and its two kin
            for p, q in (("cos", "sec"), ("sin", "csc"), ("tan", "cot")):
                u, v = _arg(factores[0], p), _arg(factores[1], q)
                if u is not None and v is not None and u == v:
                    return mx.ONE
                u, v = _arg(factores[0], q), _arg(factores[1], p)
                if u is not None and v is not None and u == v:
                    return mx.ONE
    return None
