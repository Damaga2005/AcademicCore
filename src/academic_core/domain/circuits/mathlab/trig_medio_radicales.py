# SPDX-License-Identifier: MIT
"""Medio angulo racional y radicales, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _r_medio_angulo_racional, _frac_medio_angulo, _raiz_cuadrada_racional, _r_reducir_radicales, _visita_radicales.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trig_base import (
    _arg,
    _fn,
    _medio_angulo,
    _num,
    _uno_mas_f,
)
from academic_core.domain.circuits.mathlab.trig_directas import _r_sustitucion_universal


def _r_medio_angulo_racional(e: mx.Expr) -> mx.Expr | None:
    """The other four of the half-angle family, the ones that COST more (T-07).

    ``cos(x)/(1+sen(x))`` and ``(1−sen x)/cos(x)`` are ``(1−t)/(1+t)`` with
    ``t = tg(x/2)``, and ``1/(1±sen(x))`` is ``(1∓sen x)/cos²(x)``. All four are
    what rationalising a denominator is made of, and all four are MORE expensive
    than what they replace: 7 nodes and 19 characters become 13 and 29, or 6 and
    14 become 9 and 21.

    So they do not go in the default simplification, where §5.5b accepts only
    strictly cheaper rewrites — a rule that can go either way is a rule that can
    undo itself, and the loop with it stops being well founded. They get their own
    objective, which is what ``rationalize`` already is for the t-substitution.

    All four keep the domain, and this one is worth checking rather than assuming.
    ``1/(1+sen x)`` is undefined where ``sen x = −1``, and there ``cos x`` is also
    zero, so ``(1−sen x)/cos²x`` is undefined at exactly the same points: 2/0 and
    1/0. The two are missing the same places, not different ones (§5.7).
    """
    if not isinstance(e, mx.Div):
        return None
    arriba, abajo = e.left, e.right

    # 1/(1 ± sen u)  ->  (1 ∓ sen u)/cos²(u)
    if arriba == mx.ONE:
        pareja = _uno_mas_f(abajo, "sin")
        if pareja is not None:
            u, signo = pareja
            # the CONJUGATE of the denominator: `1 + sen` has conjugate `1 − sen`,
            # and building it out of a sign helper gives `−sen`, which is not the
            # same expression and has a different value at every point
            seno = _fn("sin", u)
            conjugado = (mx.Sub(mx.ONE, seno) if signo > 0
                         else mx.Add(mx.ONE, seno))
            return mx.Div(conjugado, mx.Pow(_fn("cos", u), _num(2)))
        return None

    # cos(u)/(1 + sen u)  ->  (1 − tg(u/2))/(1 + tg(u/2))
    u = _arg(arriba, "cos")
    if u is not None:
        pareja = _uno_mas_f(abajo, "sin")
        if pareja is not None and pareja[0] == u and pareja[1] > 0:
            return _frac_medio_angulo(u)
        return None

    # (1 − sen u)/cos(u)  ->  (1 − tg(u/2))/(1 + tg(u/2))
    pareja = _uno_mas_f(arriba, "sin")
    if pareja is None:
        return None
    v = _arg(abajo, "cos")
    if v is None or v != pareja[0] or pareja[1] > 0:
        return None
    return _frac_medio_angulo(v)


def _frac_medio_angulo(u: mx.Expr) -> mx.Expr:
    """``(1 − tg(u/2))/(1 + tg(u/2))``, the half-angle as a tangent of a shift."""
    t = _fn("tan", _medio_angulo(u))
    return mx.Div(mx.Sub(mx.ONE, t), mx.Add(mx.ONE, t))


#: ``t = tan(x/2)`` lives in its own objective and never shares one with the
#: identities. It is a change of variable (§5.6), not an identity, and mixing the
#: two is not a matter of taste: the substitution *creates* ``tan(x/2)`` and the
#: half-angle rule *consumes* ``tan(x/2)²``, so inside a single loop they feed
#: each other and the expression grows without bound.
_REGLAS_SUSTITUCION: tuple[tuple[str, str, object], ...] = (
    ("sustitucion_universal",
     "con t = tan(x/2) toda expresión trigonométrica se vuelve racional, y una "
     "integral racional se sabe hacer: ese es el motivo del cambio de variable",
     _r_sustitucion_universal),
)


#: A separate objective on purpose - see :func:`_r_razones`. NOT part of
#: ``_REGLAS``: these identities do not hold on the whole domain of the expression
#: they rewrite, and the default simplification is read by the solvers, which then
#: solve a different problem from the one that was asked.
def _raiz_cuadrada_racional(e: mx.Expr):
    """``sqrt(r)`` for a positive rational ``r``, as ``(coefficient, squarefree)``.

    ``sqrt(8)`` is ``2*sqrt(2)`` and ``sqrt(1/8)`` is ``sqrt(2)/4``. Every radical the
    engine publishes comes out of a quadratic or a cubic formula in that shape, and
    the shape is unreadable: ``(-0 - sqrt(8))/2`` is ``-sqrt(2)``, which is the
    difference between a student recognising the value and not.

    ``r = c² * d`` with ``d`` squarefree, computed with ``Fraction`` throughout, so
    nothing here is a decimal in disguise (§5.4). ``None`` when the radicand is not
    a positive rational — an irrational or a variable stays as it was.
    """
    if not isinstance(e, mx.Root) or e.degree != 2:
        return None
    radicando = mx.exact_value(e.radicand)
    if radicando is None or radicando <= 0:
        return None
    p, q = radicando.numerator, radicando.denominator
    # sqrt(p/q) = sqrt(p*q)/q, and p*q is a square times a squarefree number
    producto = p * q
    cuadrado, libre = 1, 1
    primo = 2
    while primo * primo <= producto:
        while producto % (primo * primo) == 0:
            producto //= primo * primo
            cuadrado *= primo
        while producto % primo == 0:
            producto //= primo
            libre *= primo
        primo += 1
    if producto > 1:
        libre *= producto
    return mx.Num(Fraction(cuadrado, q)), mx.Num(libre)


def _r_reducir_radicales(e: mx.Expr) -> mx.Expr | None:
    """Every ``sqrt(rational)`` reduced, with its coefficient pulled out in front.

    NOT part of ``_REGLAS``, and that is the point. Those rules may only make an
    expression strictly cheaper or strictly dearer, and this one usually makes it
    LONGER character by character — ``sqrt(8)`` is five characters and ``2*sqrt(2)`` is
    eight — while making it shorter to read. «Strictly cheaper» is not the same
    question as «clearer», so this is an objective of its own (§5.5b), and the only
    thing that calls it is the solver on its way to publishing a root.
    """
    reducido = e
    for _ in range(3):
        siguiente = _visita_radicales(reducido)
        if siguiente == reducido:
            break
        reducido = siguiente
    return None if reducido == e else reducido


def _visita_radicales(e: mx.Expr) -> mx.Expr:
    """Rebuild ``e`` with each ``sqrt(rational)`` reduced and its coefficient out."""
    if isinstance(e, mx.Neg):
        # `-0` is not a number, it is a coefficient formula that came out zero, and
        # the quadratic formula builds one every time the middle coefficient is 0.
        # It prints as `-0` and the student reads it as a sign that means something.
        if isinstance(e.arg, mx.Num):
            return mx.Num(-e.arg.value)
        return mx.Neg(_visita_radicales(e.arg))
    if isinstance(e, mx.Add):
        izquierda, derecha = _visita_radicales(e.left), _visita_radicales(e.right)
        if izquierda == mx.Num(0):
            return derecha
        if derecha == mx.Num(0):
            return izquierda
        return mx.Add(izquierda, derecha)
    if isinstance(e, mx.Sub):
        izquierda, derecha = _visita_radicales(e.left), _visita_radicales(e.right)
        if izquierda == mx.Num(0):
            return mx.Neg(derecha)
        # `u - b/(3a)` is written with `b = 0` and prints `- 0`; the sign is part of
        # the formula and the zero is not part of the answer.
        if derecha == mx.Num(0):
            return izquierda
        return mx.Sub(izquierda, derecha)
    if isinstance(e, mx.Root):
        encontrado = _raiz_cuadrada_racional(e)
        if encontrado is None:
            return e
        coeficiente, libre = encontrado
        if libre == mx.Num(1):
            return coeficiente                    # it was a perfect square
        if coeficiente == mx.Num(1):
            return mx.Root(2, libre)
        return mx.Mul(coeficiente, mx.Root(2, libre))
    if isinstance(e, mx.Call):
        args = tuple(_visita_radicales(a) for a in e.args)
        return e if args == e.args else mx.Call(e.name, args)
    if isinstance(e, mx.Neg):
        if isinstance(e.arg, mx.Num):
            return mx.Num(-e.arg.value)
        return mx.Neg(_visita_radicales(e.arg))
    if isinstance(e, mx.Pow):
        base = _visita_radicales(e.base)
        return e if base == e.base else mx.Pow(base, e.exponent)
    if isinstance(e, mx.Add):
        izquierda, derecha = _visita_radicales(e.left), _visita_radicales(e.right)
        return mx.Add(izquierda, derecha)
    if isinstance(e, mx.Sub):
        izquierda, derecha = _visita_radicales(e.left), _visita_radicales(e.right)
        return mx.Sub(izquierda, derecha)
    if isinstance(e, mx.Div):
        izquierda, derecha = _visita_radicales(e.left), _visita_radicales(e.right)
        # Dividing by a NUMBER is distributing, and distributing is what turns
        # `(-0 - 2*sqrt(2))/2` into `-sqrt(2)`: the 2 cancels against the 2 the
        # radical brought out, and then nothing is left in front of it. Exact
        # throughout — `a/b` on Fractions is exact, and never a decimal (§5.4).
        if isinstance(derecha, mx.Num):
            if isinstance(izquierda, mx.Num):
                return mx.Num(izquierda.value / derecha.value)
            if isinstance(izquierda, mx.Mul):
                # Only a NUMERIC factor moves, and whichever child it is: dividing
                # `sqrt(2)*2/2` by moving the left child would put the radicand in
                # the denominator, which is a different number.
                if isinstance(izquierda.left, mx.Num):
                    return mx.Mul(mx.Div(izquierda.left, derecha),
                                  izquierda.right)
                if isinstance(izquierda.right, mx.Num):
                    return mx.Mul(izquierda.left, mx.Div(izquierda.right, derecha))
            if isinstance(izquierda, mx.Add):
                return mx.Add(mx.Div(izquierda.left, derecha),
                              mx.Div(izquierda.right, derecha))
            if isinstance(izquierda, mx.Sub):
                return mx.Sub(mx.Div(izquierda.left, derecha),
                              mx.Div(izquierda.right, derecha))
        return mx.Div(izquierda, derecha)
    if isinstance(e, mx.Mul):
        # `a * b` with both sides reduced: the two numbers multiply into one, which
        # is what turns `(2*sqrt(2))/2` into `sqrt(2)`, and a unit factor disappears.
        izquierda, derecha = _visita_radicales(e.left), _visita_radicales(e.right)
        if isinstance(izquierda, mx.Num) and isinstance(derecha, mx.Num):
            return mx.Num(izquierda.value * derecha.value)
        if izquierda == mx.Num(1):
            return derecha
        if derecha == mx.Num(1):
            return izquierda
        return mx.Mul(izquierda, derecha)
    return e


_REGLAS_RADICALES: tuple[tuple[str, str, object], ...] = (
    ("radical_reducido",
     "sqrt(8) se escribe 2*sqrt(2) y (-0 - sqrt(8))/2 se escribe -sqrt(2): la "
     "forma que sale de la f\u00f3rmula cuadr\u00e1tica o c\u00fabica es exacta pero ilegible, "
     "y el coeficiente se folding en el mismo sitio donde est\u00e1 la ra\u00edz",
     _r_reducir_radicales),
)
