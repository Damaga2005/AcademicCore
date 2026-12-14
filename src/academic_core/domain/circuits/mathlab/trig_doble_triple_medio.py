# SPDX-License-Identifier: MIT
"""Angulos doble, triple y medio inversos, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _r_doble_doblado, _dos_trigonometricas, _r_suma_diferencia_inversa, _termino_potencia, _r_triple_doblado, _r_medio_angulo_lineal, _r_medio_angulo_doblado.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trig_base import (
    _TWO,
    _arg,
    _doble,
    _entero,
    _escala_potencia,
    _factores,
    _fn,
    _medio_angulo,
    _num,
    _potencia_de,
    _signo,
    _terminos,
    _uno_mas_f,
)


def _r_doble_doblado(e: mx.Expr) -> mx.Expr | None:
    """Fold a double angle written as products back into one call (T-05)."""
    if isinstance(e, mx.Sub):
        izquierda, derecha = e.left, e.right
        if izquierda == mx.ONE:  # 1 - 2·sin²(x) = cos(2x)
            x = _escala_potencia(derecha, Fraction(2), "sin", 2)
            if x is not None:
                return _fn("cos", _doble(x))
        if derecha == mx.ONE:  # 2·cos²(x) - 1 = cos(2x)
            x = _escala_potencia(izquierda, Fraction(2), "cos", 2)
            if x is not None:
                return _fn("cos", _doble(x))
        for primero, segundo, signo in (("cos", "sin", 1), ("sin", "cos", -1)):
            # cos²-sin² = cos(2x) ; sin²-cos² = -cos(2x)
            x = _potencia_de(izquierda, primero, 2)
            y = _potencia_de(derecha, segundo, 2)
            if x is not None and y is not None and x == y:
                return _signo(signo, _fn("cos", _doble(x)))
    elif isinstance(e, mx.Mul):  # 2·sin(x)·cos(x) = sin(2x)
        coeficiente, factores = _factores(e)
        if coeficiente == 2 and len(factores) == 2:
            a, b = _arg(factores[0], "sin"), _arg(factores[1], "cos")
            if a is None or b is None or a != b:
                a, b = _arg(factores[0], "cos"), _arg(factores[1], "sin")
            if a is not None and b is not None and a == b:
                return _fn("sin", _doble(a))
    elif isinstance(e, mx.Div):  # 2·tan(x)/(1 - tan²(x)) = tan(2x)
        denominador = e.right
        if not (isinstance(denominador, mx.Sub) and denominador.left == mx.ONE):
            return None
        x = _escala_potencia(e.left, Fraction(2), "tan", 1)
        y = _potencia_de(denominador.right, "tan", 2)
        return _fn("tan", _doble(x)) if x is not None and y == x else None
    return None


def _dos_trigonometricas(termino: mx.Expr) -> tuple[str, mx.Expr, str, mx.Expr] | None:
    """``sin(a)·cos(b)`` → ``("sin", a, "cos", b)``; anything else → ``None``."""
    if not isinstance(termino, mx.Mul):
        return None
    coeficiente, factores = _factores(termino)
    if coeficiente != 1 or len(factores) != 2:
        return None
    a, b = factores
    if not (isinstance(a, mx.Call) and isinstance(b, mx.Call)):
        return None
    if a.name not in {"sin", "cos"} or b.name not in {"sin", "cos"}:
        return None
    return a.name, a.args[0], b.name, b.args[0]


def _r_suma_diferencia_inversa(e: mx.Expr) -> mx.Expr | None:
    """Recognise the expansion of ``sin(a±b)`` and ``cos(a±b)`` (T-04 inverso).

    It is a *reduction*: four calls and two products collapse into one call,
    which is why it belongs to ``simplify`` and not to ``expand``.
    """
    if not isinstance(e, (mx.Add, mx.Sub)):
        return None
    terminos = _terminos(e)
    if len(terminos) != 2:
        return None
    (s1, t1), (s2, t2) = terminos
    p1, p2 = _dos_trigonometricas(t1), _dos_trigonometricas(t2)
    if p1 is None or p2 is None:
        return None
    for (f1, u1, f2, u2), (f3, u3, f4, u4) in ((p1, p2), (p2, p1)):
        if u1 != u3 or u2 != u4:
            continue
        if (f1, f2, f3, f4) == ("sin", "cos", "cos", "sin"):
            if u1 == u2:
                return _fn("sin", _doble(u1))
            return _fn("sin", mx.Add(u1, u2) if s2 >= 0 else mx.Sub(u1, u2))
        if (f1, f2, f3, f4) == ("cos", "cos", "sin", "sin"):
            return mx.ONE if u1 == u2 else _fn(
                "cos", mx.Sub(u1, u2) if s2 >= 0 else mx.Add(u1, u2))
    return None


#: ``función → {exponente: coeficiente con signo}`` del ángulo triple:
#: sin(3x) = 3·sin(x) − 4·sin(x)³ y cos(3x) = 4·cos(x)³ − 3·cos(x).
_TERCIO = {"sin": {1: 3, 3: -4}, "cos": {1: -3, 3: 4}}


def _termino_potencia(signo: int, termino: mx.Expr, nombre: str):
    """``(coeficiente con signo, exponente, argumento)`` de un término ``c·f(u)^n``.

    The sign travels *with* the coefficient: ``− 4·sin(x)³`` arrives as sign
    ``−1`` and coefficient ``4``, and confusing the two is exactly how a rule
    ends up accepting ``3·sin(x) − 4·cos(x)³`` as a triple angle.
    """
    coeficiente, factores = _factores(termino)
    if len(factores) != 1:
        return None
    factor = factores[0]
    if isinstance(factor, mx.Pow):
        n = _entero(factor.exponent)
        u = _arg(factor.base, nombre)
        return None if (n is None or u is None) else (signo * coeficiente, n, u)
    u = _arg(factor, nombre)
    return None if u is None else (signo * coeficiente, 1, u)


def _r_triple_doblado(e: mx.Expr) -> mx.Expr | None:
    """Recognise the triple angle written in powers (T-06 inverso).

    ``3·sin(x) − 4·sin(x)³`` and ``4·cos(x)³ − 3·cos(x)`` are ``sin(3x)`` and
    ``cos(3x)``, so folding them back *is* a reduction, while the other way round
    is not. That asymmetry is why T-06 lives half in each objective.
    """
    if not isinstance(e, (mx.Add, mx.Sub)):
        return None
    terminos = _terminos(e)
    if len(terminos) != 2:
        return None
    for nombre, esperado in _TERCIO.items():
        Powers: dict[int, mx.Expr] = {}
        for signo, termino in terminos:
            medido = _termino_potencia(signo, termino, nombre)
            if medido is None:
                continue
            coeficiente, n, u = medido
            if esperado.get(n) == coeficiente and n not in Powers:
                Powers[n] = u
        if len(Powers) == 2 and Powers[1] == Powers[3]:
            return _fn(nombre, mx.Mul(_num(3), Powers[1]))
    return None






def _r_medio_angulo_lineal(e: mx.Expr) -> mx.Expr | None:
    """``sen(x)/(1+cos(x)) = tg(x/2)`` and its sign-flipped sibling (T-07).

    The squared member of the family was here and the linear ones were not, which
    is the worst kind of half-finished: ``(1−cos x)/(1+cos x)`` folded to
    ``tg(x/2)²`` while ``sen(x)/(1+cos x)`` — the same identity without the square
    on either side — went through untouched.

    **Only two of the six linear spellings are here, and the reason is measured.**
    These two keep the domain exactly:

    ==================  ==========================  =========================
    original            nuevo                      dominio
    ==================  ==========================  =========================
    ``sen/(1+cos x)``   ``tg(x/2)``                el mismo
    ``sen/(1−cos x)``   ``cotg(x/2)``              el mismo
    ``(1−cos x)/sen``   ``tg(x/2)``                **cambia**: pierde 0 y 2π
    ``(1+cos x)/sen``   ``cotg(x/2)``              **cambia**: pierde π
    ==================  ==========================  =========================

    The two that change it are cheaper than what they replace, so cost alone would
    have let them in, and it did on the first attempt. They are not here because
    ``simplify`` is what the solvers read, and an expression that gains a point in
    its domain hands the inequality solver a solution at a point where the original
    is undefined: ``(1−cos x)/sen x`` is not defined at ``x = 0`` and ``tg(x/2)``
    is ``0`` there. A gain is the dangerous direction — a hole that disappears
    becomes a false solution. They live in :func:`medio_angulo` instead, which is
    asked for on purpose.

    The sign is read off the node by :func:`_uno_mas_f`, never off a ``Neg``:
    ``1 − cos(x)`` is a ``Sub``, and taking the wrong one silently swaps
    ``tg(x/2)`` for ``cotg(x/2)`` — which is what happened first time.
    """
    if not isinstance(e, mx.Div):
        return None
    u = _arg(e.left, "sin")
    if u is None:
        return None
    pareja = _uno_mas_f(e.right, "cos")
    if pareja is None or pareja[0] != u:
        return None
    # sen/(1+cos) = tg(x/2) y sen/(1−cos) = cotg(x/2): el signo del denominador
    # va al revés aquí que en la rama de (1∓cos)/sen
    return _fn("tan" if pareja[1] > 0 else "cot", _medio_angulo(u))


def _r_medio_angulo_doblado(e: mx.Expr) -> mx.Expr | None:
    """Recognise the half angle written in full angles (T-07 inverso).

    ``(1−cos x)/2``, ``(1+cos x)/2`` and ``(1−cos x)/(1+cos x)`` are
    ``sin²(x/2)``, ``cos²(x/2)`` and ``tan²(x/2)``. Only the *squares* are folded
    back, never a bare square root: ``√((1−cos x)/2) = sin(x/2)`` holds on
    ``[0, 2π]`` and fails outside it, and §5.7 wants that hypothesis written down
    rather than assumed away.
    """
    if not isinstance(e, mx.Div):
        return None
    numerador, denominador = e.left, e.right
    if denominador == _TWO:  # (1 ∓ cos x)/2
        for nombre, signo in (("cos", -1), ("cos", 1)):
            pareja = _uno_mas_f(numerador, nombre)
            if pareja is not None and pareja[1] == signo:
                destino = "sin" if signo < 0 else "cos"
                return mx.Pow(_fn(destino, _medio_angulo(pareja[0])), _num(2))
        return None
    arriba = _uno_mas_f(numerador, "cos")
    abajo = _uno_mas_f(denominador, "cos")
    if arriba is None or abajo is None or arriba[0] != abajo[0] or arriba[1] == abajo[1]:
        return None
    destino = "tan" if arriba[1] < 0 else "cot"
    return mx.Pow(_fn(destino, _medio_angulo(arriba[0])), _num(2))
