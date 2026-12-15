# SPDX-License-Identifier: MIT
"""Casos directos y escalados, en el bloque escindido de ``ecuaciones.py``.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``ecuaciones.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _reconstruir, _desarrolla_angulos_multiples, _caso_directo, _caso_directo_escalado, _valor_exacto, _constante, _una_trig.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.ecuaciones_base import (
    _afine,
    _es_exacta,
    _soluciones_coseno,
    _soluciones_seno,
    _soluciones_tangente,
    _sumandos,
)
from academic_core.domain.circuits.mathlab.ecuaciones_verificacion import _comprobar

# --- case 1: sin(u) = c, cos(u) = c, tan(u) = c -----------------------------


#: How far a multiple angle is developed. Two is the one that matters and three is
#: free; past that the expression grows faster than the solving improves, which is
#: the trade §5.5b asks to be judged rather than assumed.
MAXIMO_ANGULO_MULTIPLE = 3


def _reconstruir(reescribe, e: mx.Expr) -> mx.Expr:
    """Rebuild ``e`` with the rewrite applied to its children."""
    if isinstance(e, mx.Call):
        args = tuple(reescribe(a) for a in e.args)
        return e if args == e.args else mx.Call(e.name, args)
    if isinstance(e, mx.Pow):
        base = reescribe(e.base)
        return e if base == e.base else mx.Pow(base, e.exponent)
    if isinstance(e, mx.Neg):
        return mx.Neg(reescribe(e.arg))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        izquierda, derecha = reescribe(e.left), reescribe(e.right)
        if (izquierda, derecha) == (e.left, e.right):
            return e
        if isinstance(e, mx.Add):
            return mx.Add(izquierda, derecha)
        if isinstance(e, mx.Sub):
            return mx.Sub(izquierda, derecha)
        if isinstance(e, mx.Mul):
            return mx.Mul(izquierda, derecha)
        return mx.Div(izquierda, derecha)
    return e


def _desarrolla_angulos_multiples(f: mx.Expr, var: str) -> mx.Expr:
    """``cos(2x)`` written as ``2cos²(x) - 1``, so the cases below can see it.

    A multiple angle NEXT TO another term is what no case could read. The analysis
    is good at ``a·cos(u) + b = c`` and at polynomials in ONE function, and
    ``cos(x) + cos(2x) = 0`` has neither shape: the second term is a cosine of a
    different argument, and no case was willing to call both of them ``cos``.

    Writing the multiple angle in powers of the same function costs nothing and is
    exact — ``cos(2x) = 2cos²(x) - 1``, ``sen(3x) = -4sen³(x) + 3sen(x)`` — and from
    there the path that already solved ``cos(x)² = 1/2`` solves these. The root
    finder then divides out the rational roots and closes the leftover quadratic,
    which is what turns ``-4u³ + 2u`` into ``0`` and ``±1/√2`` instead of ``0`` alone.

    Only the ARGUMENT of a sine or a cosine with slope ``>= 2`` is touched, and a
    slope of 1 is left alone: that case already worked, and rewriting it would be
    churn with a blast radius. A shift is left alone too, because ``cos(2x + 1)``
    has no such expansion.

    The expansion PRESERVES THE VALUE, so this can never answer a different
    equation. What it can do is answer it in a less clear form, which is why the
    original goes first and this only runs when the original produced nothing.
    """
    from academic_core.domain.circuits.mathlab import trig as T

    def reescribe(e: mx.Expr) -> mx.Expr:
        if isinstance(e, mx.Call) and e.name in ("sin", "cos") and len(e.args) == 1:
            a, b = _afine(e.args[0], var)
            if a is None or abs(a) < 2 or abs(a) > MAXIMO_ANGULO_MULTIPLE \
                    or b != mx.ZERO:
                return _reconstruir(reescribe, e)
            try:
                developed = T.multiple_angle(e.name, mx.Sym(var), int(abs(a)))
            except Exception:              # noqa: BLE001 — sin desarrollar, mejor
                return _reconstruir(reescribe, e)
            return mx.Neg(developed) if a < 0 else developed
        return _reconstruir(reescribe, e)

    return reescribe(f)


def _caso_directo(f: mx.Expr, var: str):
    """``sin(u) − c``, ``cos(u) − c`` and ``tan(u) − c``, with ``u`` affine in x."""
    if not isinstance(f, mx.Sub):
        return None
    cociente, resto = f.left, f.right
    # the right-hand side may be a rational *or* an exact surd: sin(x) = sqrt(2)/2
    # is a perfectly ordinary exercise, and refusing it because the value is
    # irrational would be refusing to be exact
    cte = _valor_exacto(resto)
    if cte is None:
        cociente, cte = resto, _valor_exacto(cociente)
    if cte is None:
        return _caso_directo_escalado(f, var)
    nombre, u = _una_trig(cociente)
    if u is None:
        return _caso_directo_escalado(f, var)
    if nombre == "sin":
        familias, hipotesis = _soluciones_seno(cte, u, var)
    elif nombre == "cos":
        familias, hipotesis = _soluciones_coseno(cte, u, var)
    else:
        familias, hipotesis = _soluciones_tangente(cte, u, var)
    if not familias:
        return None
    espurias = _comprobar(familias, f, var)
    return familias, hipotesis, espurias


def _caso_directo_escalado(f: mx.Expr, var: str):
    """``a·sin(u) + b = c`` with exact constants: the direct case after dividing.

    ``2·cos(x) = -sqrt(3)`` was refused as «ningún caso encaja» while
    ``cos(x) = -sqrt(3)/2`` was solved: the direct case only accepted the bare
    function, and the polynomial case reads ``sqrt(3)`` as an atom it cannot hold.
    (Found 2026-10-05 generating equations at random.) Only ONE term may contain
    the variable, and it must be a constant times one ``sin``/``cos``/``tan`` —
    anything else is a different case and goes to it.
    """
    from academic_core.domain.circuits.mathlab import trig as T

    con_variable, constantes = [], []
    for signo, termino in _sumandos(f):
        (con_variable if var in mx.variables(termino) else constantes).append(
            (signo, termino))
    if len(con_variable) != 1:
        return None
    signo, termino = con_variable[0]
    factor: mx.Expr = mx.Num(signo)
    while True:
        if isinstance(termino, mx.Neg):
            factor, termino = mx.Neg(factor), termino.arg
        elif isinstance(termino, mx.Mul) and var not in mx.variables(termino.left):
            factor, termino = mx.Mul(factor, termino.left), termino.right
        elif isinstance(termino, mx.Mul) and var not in mx.variables(termino.right):
            factor, termino = mx.Mul(factor, termino.right), termino.left
        elif isinstance(termino, mx.Div) and var not in mx.variables(termino.right):
            factor, termino = mx.Div(factor, termino.right), termino.left
        else:
            break
    nombre, u = _una_trig(termino)
    if u is None:
        return None
    suma = mx.ZERO
    for s_, t_ in constantes:
        suma = mx.Add(suma, t_) if s_ > 0 else mx.Sub(suma, t_)
    if mx.valor_real(factor, {}) in (None, 0.0):
        return None
    despejada = mx.Div(mx.Neg(suma), factor)
    try:
        # the ring normal form folds «-(0 - sqrt(2)/2)/2» into «1/4*sqrt(2)», so
        # the answer reads arccos(√2/4) and not arccos(-(0 - √2/2)/2)
        despejada = P.to_expr(P.as_poly(despejada))
    except Exception:  # noqa: BLE001 - the unfolded form is still exact
        pass
    cte = _valor_exacto(T.simplify(despejada))
    if cte is None:
        return None
    if nombre == "sin":
        familias, hipotesis = _soluciones_seno(cte, u, var)
    elif nombre == "cos":
        familias, hipotesis = _soluciones_coseno(cte, u, var)
    else:
        familias, hipotesis = _soluciones_tangente(cte, u, var)
    hipotesis = [f"se despeja {nombre}({mx.text(u)}) dividiendo entre "
                 f"{mx.text(T.simplify(factor))}"] + list(hipotesis)
    if not familias:
        # out of range is a real answer («no hay solución») and travels as one
        return [], hipotesis, []
    return familias, hipotesis, _comprobar(familias, f, var)


def _valor_exacto(e: mx.Expr):
    """The exact value of ``e``: a ``Fraction``, an exact surd as an expression,
    or ``None`` when it is neither."""
    racional = _constante(e)
    if racional is not None:
        return racional
    return e if _es_exacta(e) else None


def _constante(e: mx.Expr) -> Fraction | None:
    """The exact rational value of ``e``, or ``None`` when it is not one.

    ``mx.exact_value`` is the authority on what is exactly a rational, so the
    solver and the simplifier cannot disagree about ``1/2`` or about ``pi``.
    """
    valor = mx.exact_value(e)
    return valor if valor is not None else None


def _una_trig(e: mx.Expr) -> tuple[str, mx.Expr] | tuple[None, None]:
    if isinstance(e, mx.Call) and e.name in {"sin", "cos", "tan"} and len(e.args) == 1:
        return e.name, e.args[0]
    return None, None
