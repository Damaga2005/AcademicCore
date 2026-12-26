# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _num, _fn, _is_call, _arg, _doble, _signo, _escalar, _entero, _terminos, _multiplo_de_pi, _factores, _desde_factores, _coef_de_pi, _medio, _potencia_de, _escala_potencia, _medio_angulo, _uno_mas_f, _doble_argumento, _por_dos, _dos_angles.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx

MAX_PASSES = 12

#: bound on the recursion of the rewrite traversal. ``mvexpr`` already caps text
#: input at 512 characters and evaluation at ``MAX_DEPTH``, so nothing a student
#: can type comes near this; it exists for trees that arrive already built (a
#: chain of ``substitute``, the E0.1 bridge). Two Python frames are used per
#: level of expression, hence 200 rather than a bigger number: the point is to
#: refuse in Spanish (§5.4, D2) instead of letting a ``RecursionError`` escape.
MAX_REWRITE_DEPTH = 200


# ---------------------------------------------------------------------------
# vocabulary
# ---------------------------------------------------------------------------

#: the four primitives and their period, in units of ``pi``. ``sec`` and ``csc``
#: are deliberately absent: they are the reciprocals of ``cos`` and ``sin``, so
#: they need no rule of their own. §5.5b — one family fewer to keep correct.
_PERIODO: dict[str, Fraction] = {
    "sin": Fraction(2),
    "cos": Fraction(2),
    "tan": Fraction(1),
    "cot": Fraction(1),
}

#: the functions whose exact value at a notable angle this engine knows
_CON_NOTABLES = frozenset({"sin", "cos", "tan", "cot", "sec", "csc"})

#: odd under ``x → -x``
_IMPARES = frozenset({"sin", "tan", "cot", "csc", "asin", "atan",
                      "sinh", "tanh", "coth", "csch", "asinh", "atanh"})

#: even under ``x → -x``; the rewrite is the same one with an empty sign
_PARES = frozenset({"cos", "sec", "acos", "cosh", "sech", "acosh"})


# ---------------------------------------------------------------------------
# small builders
# ---------------------------------------------------------------------------


def _num(n) -> mx.Num:
    return mx.Num(Fraction(n))


def _fn(name: str, arg: mx.Expr) -> mx.Call:
    return mx.Call(name, (arg,))


def _is_call(e: mx.Expr, name: str) -> bool:
    return isinstance(e, mx.Call) and e.name == name and len(e.args) == 1


def _arg(e: mx.Expr, name: str) -> mx.Expr | None:
    return e.args[0] if _is_call(e, name) else None


def _doble(u: mx.Expr) -> mx.Expr:
    return mx.Mul(_num(2), u)


def _signo(s: int, e: mx.Expr) -> mx.Expr:
    return e if s >= 0 else mx.Neg(e)


def _escalar(v: mx.Expr, k: int) -> mx.Expr:
    """``k·v`` with an exact integer ``k``, without a factor of 1 showing up."""
    if k < 0:
        return mx.Neg(_escalar(v, -k))
    if k == 1:
        return v
    return mx.Mul(_num(k), v)


def _entero(e: mx.Expr) -> int | None:
    """The exact integer value of ``e``, or ``None`` when it is not one."""
    return mx.exact_integer(e)


# ---------------------------------------------------------------------------
# flattened views of the AST
#
# The rewrites below must see *through* the association the parser happened to
# produce: ``2·sin·cos`` may be ``Mul(Mul(2,sin),cos)`` or ``Mul(2,Mul(sin,cos))``
# and both have to match the same rule. Two views are enough for every family.
# ---------------------------------------------------------------------------


def _terminos(e: mx.Expr) -> list[tuple[int, mx.Expr]]:
    """The summands of ``e`` as ``(sign, term)`` pairs, the sign being ±1."""
    if isinstance(e, mx.Add):
        return _terminos(e.left) + _terminos(e.right)
    if isinstance(e, mx.Sub):
        return _terminos(e.left) + [(-s, t) for s, t in _terminos(e.right)]
    if isinstance(e, mx.Neg):
        return [(-s, t) for s, t in _terminos(e.arg)]
    return [(1, e)]


def _multiplo_de_pi(e: mx.Expr) -> Fraction | None:
    """``c`` when ``e`` is exactly ``c·pi``, and ``None`` when it is not.

    ``_factores`` splits products and never splits ``pi/3``: it hands that back
    as ONE factor, so a reader that only compares against ``[Const(pi)]``
    answers «not a multiple of pi» for ``pi/3``. Every value that reaches the
    period reduction is written this way once it has been shifted, which is why
    ``5·sen(x + pi/3)`` came out with no zeros at all instead of with 2pi/3.

    It belongs here, beside ``_factores`` and ``_terminos``, because both the
    equation solver and the inequality module need it and either one importing
    the other would be a circle.
    """
    if e == mx.ZERO:
        return Fraction(0)
    terminos = _terminos(e)
    if len(terminos) != 1:
        return None
    signo, termino = terminos[0]
    coeficiente, factores = _factores(termino)
    if factores == [mx.Const("pi")]:
        return coeficiente * signo
    if isinstance(termino, mx.Div) and isinstance(termino.right, mx.Num) \
            and termino.right.value != 0:
        # Recurse rather than match one shape. «-pi/2» is Div(Neg(pi), 2) with the
        # sign INSIDE the numerator, «3pi/4» is Div(Mul(3, pi), 4) with a
        # coefficient there too, and a test written for «the left side is pi»
        # misses every negative angle and every fraction other than pi/n.
        dentro = _multiplo_de_pi(termino.left)
        if dentro is not None:
            return signo * dentro / termino.right.value
    return None


def _factores(e: mx.Expr) -> tuple[Fraction, list[mx.Expr]]:
    """The numeric coefficient of ``e`` and its non-numeric factors."""
    if isinstance(e, mx.Mul):
        c1, f1 = _factores(e.left)
        c2, f2 = _factores(e.right)
        return c1 * c2, f1 + f2
    if isinstance(e, mx.Num):
        return e.value, []
    return Fraction(1), [e]


def _desde_factores(coef: Fraction, factores: list[mx.Expr]) -> mx.Expr:
    """Rebuild ``c·f1·f2…`` without leaving a factor of 1 lying around."""
    if not factores:
        return mx.Num(coef)
    out = factores[0]
    for f in factores[1:]:
        out = mx.Mul(out, f)
    if coef == 1:
        return out
    if coef > 0:
        return mx.Mul(mx.Num(coef), out)
    return mx.Neg(mx.Mul(mx.Num(-coef), out))


def _cociente(e: mx.Expr) -> Fraction | None:
    """El valor de un número escrito con signo o como fracción."""
    if isinstance(e, mx.Num):
        return e.value
    if isinstance(e, mx.Neg):
        v = _cociente(e.arg)
        return None if v is None else -v
    if isinstance(e, mx.Div):
        a, b = _cociente(e.left), _cociente(e.right)
        return a / b if a is not None and b else None
    return None


def _coef_de_pi(termino: mx.Expr) -> Fraction | None:
    """How many times ``pi`` this summand is, or ``None`` when it is not one.

    Recognises ``pi``, ``n·pi``, ``pi/n`` and their negations exactly. A summand
    that merely *contains* a ``pi`` (``pi·x``) gives ``None``, so it counts as
    part of the variable argument and no periodicity rule is applied to it.
    """
    if isinstance(termino, mx.Neg):
        k = _coef_de_pi(termino.arg)
        return None if k is None else -k
    if isinstance(termino, mx.Const):
        return Fraction(1) if termino.name == "pi" else None
    if isinstance(termino, mx.Num):
        return None
    if isinstance(termino, mx.Mul):
        coeficiente, factores = _factores(termino)
        if factores == [mx.Const("pi")]:
            return coeficiente
        # «(-2)/3·π»: el número viene como cociente o con el signo dentro
        for numero, resto in ((termino.left, termino.right), (termino.right, termino.left)):
            q = _cociente(numero)
            if q is not None and (k := _coef_de_pi(resto)) is not None:
                return q * k
        return None
    if isinstance(termino, mx.Div):
        arriba = _coef_de_pi(termino.left)
        if arriba is not None and isinstance(termino.right, mx.Num):
            return None if termino.right.value == 0 else arriba / termino.right.value
        return None
    return None


# ---------------------------------------------------------------------------
# exact values of the notable angles (T-21, the part this engine needs)
# ---------------------------------------------------------------------------

_TWO = mx.Num(Fraction(2))
_RAIZ2 = mx.Root(2, mx.Num(Fraction(2)))
_RAIZ3 = mx.Root(2, mx.Num(Fraction(3)))


def _medio(v: mx.Expr) -> mx.Expr:
    return mx.Div(v, _TWO)


#: ``k·pi`` → the exact value of each of the six circular functions, for the
#: angles a technical course uses: 0°, 30°, 45°, 60°, 90°, 120°, 135°, 150° and
#: 180°. Anything else is left as a symbol, which §5.4 asks for in place of a
#: decimal pretending to be exact.
#:
#: The six values are written out rather than derived by dividing: a table that
#: can be read is worth more here than an algebra that could be wrong, and a
#: ``None`` is exactly the angle where the function does not exist.
_NOTABLES: dict[Fraction, dict[str, mx.Expr | None]] = {
    Fraction(0): {"sin": mx.ZERO, "cos": mx.ONE, "tan": mx.ZERO,
                  "cot": None, "sec": mx.ONE, "csc": None},
    Fraction(1, 6): {"sin": _medio(mx.ONE), "cos": _medio(_RAIZ3),
                     "tan": mx.Div(mx.ONE, _RAIZ3), "cot": _RAIZ3,
                     "sec": mx.Div(_TWO, _RAIZ3), "csc": _TWO},
    Fraction(1, 4): {"sin": _medio(_RAIZ2), "cos": _medio(_RAIZ2),
                     "tan": mx.ONE, "cot": mx.ONE,
                     "sec": _RAIZ2, "csc": _RAIZ2},
    Fraction(1, 3): {"sin": _medio(_RAIZ3), "cos": _medio(mx.ONE),
                     "tan": _RAIZ3, "cot": mx.Div(mx.ONE, _RAIZ3),
                     "sec": _TWO, "csc": mx.Div(_TWO, _RAIZ3)},
    Fraction(1, 2): {"sin": mx.ONE, "cos": mx.ZERO, "tan": None,
                     "cot": mx.ZERO, "sec": None, "csc": mx.ONE},
    Fraction(2, 3): {"sin": _medio(_RAIZ3), "cos": mx.Neg(_medio(mx.ONE)),
                     "tan": mx.Neg(_RAIZ3), "cot": mx.Neg(mx.Div(mx.ONE, _RAIZ3)),
                     "sec": mx.Num(Fraction(-2)), "csc": mx.Div(_TWO, _RAIZ3)},
    Fraction(3, 4): {"sin": _medio(_RAIZ2), "cos": mx.Neg(_medio(_RAIZ2)),
                     "tan": mx.Num(Fraction(-1)), "cot": mx.Num(Fraction(-1)),
                     "sec": mx.Neg(_RAIZ2), "csc": _RAIZ2},
    Fraction(5, 6): {"sin": _medio(mx.ONE), "cos": mx.Neg(_medio(_RAIZ3)),
                     "tan": mx.Neg(mx.Div(mx.ONE, _RAIZ3)), "cot": mx.Neg(_RAIZ3),
                     "sec": mx.Neg(mx.Div(_TWO, _RAIZ3)), "csc": _TWO},
    Fraction(1): {"sin": mx.ZERO, "cos": mx.Num(Fraction(-1)), "tan": mx.ZERO,
                  "cot": None, "sec": mx.Num(Fraction(-1)), "csc": None},
}


def _potencia_de(e: mx.Expr, nombre: str, n: int) -> mx.Expr | None:
    """``f(u)^n`` → ``u``, when ``e`` is exactly that."""
    if not (isinstance(e, mx.Pow) and e.exponent == _num(n)):
        return None
    return _arg(e.base, nombre)


def _escala_potencia(e: mx.Expr, coeficiente: Fraction,
                     nombre: str, n: int) -> mx.Expr | None:
    """``c·f(u)^n`` → ``u``, which is how ``1 - 2·sin²(x)`` gets recognised."""
    c, factores = _factores(e)
    if c != coeficiente or len(factores) != 1:
        return None
    factor = factores[0]
    if isinstance(factor, mx.Pow):
        return _arg(factor.base, nombre) if factor.exponent == _num(n) else None
    return _arg(factor, nombre) if n == 1 else None


def _medio_angulo(x: mx.Expr) -> mx.Expr:
    """``x/2``, written the way it is written in the half-angle identities."""
    return mx.Div(x, _TWO)


def _uno_mas_f(e: mx.Expr, nombre: str) -> tuple[mx.Expr, int] | None:
    """``1 ± cos(u)`` → ``(u, signo)``, where the sign belongs to the ``f(u)``.

    The sign comes from the *node*, not from a ``Neg`` inside it: ``1 - cos(x)``
    is a ``Sub``, and the coseno that comes out of it carries ``−1``. Reading the
    sign off a ``Neg`` instead gets ``1 − cos(x)`` confused with ``1 + cos(x)``
    and silently swaps ``sin²(x/2)`` for ``cos²(x/2)``.
    """
    if isinstance(e, mx.Sub):
        if e.left != mx.ONE:
            return None
        if isinstance(e.right, mx.Neg):  # 1 - (-cos u) written out: really a sum
            u = _arg(e.right.arg, nombre)
            return None if u is None else (u, +1)
        u = _arg(e.right, nombre)
        return None if u is None else (u, -1)
    if isinstance(e, mx.Add):
        if isinstance(e.left, mx.Num) and e.left.value == 1:
            u = _arg(e.right, nombre)
            return None if u is None else (u, +1)
        if isinstance(e.right, mx.Num) and e.right.value == 1:
            u = _arg(e.left, nombre)
            return None if u is None else (u, +1)
    return None


def _doble_argumento(argumento: mx.Expr) -> mx.Expr | None:
    """``2·x`` written as ``2*x`` → ``x``."""
    coeficiente, factores = _factores(argumento)
    if coeficiente != 2 or len(factores) != 1:
        return None
    return factores[0]


def _por_dos(primero: mx.Expr, segundo: mx.Expr) -> mx.Expr:
    """``2·primero·segundo``, written so that a factor of 1 does not show up."""
    if segundo == mx.ONE:
        return _escalar(primero, 2)
    return mx.Mul(_num(2), mx.Mul(primero, segundo))


def _dos_angles(a: mx.Expr, b: mx.Expr) -> tuple[mx.Expr, mx.Expr]:
    return mx.Div(mx.Add(a, b), _TWO), mx.Div(mx.Sub(a, b), _TWO)
