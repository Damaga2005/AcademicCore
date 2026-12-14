# SPDX-License-Identifier: MIT
"""Expansion hiperbolica y exponencial, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: half_angle_forms.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trig_base import (
    _TWO,
    _doble_argumento,
    _escalar,
    _fn,
    _medio_angulo,
    _num,
    _por_dos,
)
from academic_core.domain.circuits.mathlab.trig_directas import (
    _r_doble_directo,
    _r_medio_angulo_directo,
    _r_multiplo_directo,
    _r_suma_diferencia,
    _r_triple_directo,
)


def half_angle_forms(x: mx.Expr) -> tuple[tuple[mx.Expr, str], ...]:
    """Every half-angle form of T-07 with the interval it is valid on.

    The interval is not decoration: ``√(1−cos x) = √2·|sin(x/2)|``, so the
    square root only equals the half angle where ``x/2 ≥ 0``. Returning the
    hypothesis with the identity is what §5.7 asks for, and it is why the engine
    itself refuses to do this rewrite.
    """
    medio = _medio_angulo(x)
    coseno = _fn("cos", x)
    seno_cuadrado = mx.Div(mx.Sub(mx.ONE, coseno), _TWO)
    coseno_cuadrado = mx.Div(mx.Add(mx.ONE, coseno), _TWO)
    tangente_cuadrada = mx.Div(mx.Sub(mx.ONE, coseno), mx.Add(mx.ONE, coseno))
    return (
        (seno_cuadrado, "siempre: es un cuadrado, no hay signo que decidir"),
        (coseno_cuadrado, "siempre: es un cuadrado, no hay signo que decidir"),
        (tangente_cuadrada, "siempre que 1+cos(x) ≠ 0, es decir x ≠ (2k+1)·pi"),
        (mx.Root(2, seno_cuadrado), "x/2 ≥ 0: fuera de ahí es |sin(x/2)|"),
        (mx.Root(2, coseno_cuadrado), "x/2 ≤ 0: fuera de ahí es |cos(x/2)|"),
        (mx.Root(2, mx.Call("abs", (tangente_cuadrada,))),
         "siempre, pero como valor absoluto"),
        (_fn("sin", medio), "definición; sin él no hay nada que decidir"),
        (_fn("cos", medio), "definición; sin él no hay nada que decidir"),
    )


_REGLAS_EXPANDIR: tuple[tuple[str, str, object], ...] = (
    ("suma_diferencia",
     "sin(a±b), cos(a±b) y tan(a±b) se desarrollan porque la forma desarrollada "
     "es la que pide una integral o una demostración, no la que se simplifica",
     _r_suma_diferencia),
    ("doble_directo",
     "el ángulo doble se desarrolla a productos porque 2·sin(x)·cos(x) se "
     "integra y cos(2x) no: la forma útil depende del objetivo (§5.5b)",
     _r_doble_directo),
    ("triple_directo",
     "el ángulo triple se baja a potencias porque de ahí salen las series de "
     "T-19 y porque 3·sin − 4·sin³ es la forma que se integra por partes",
     _r_triple_directo),
    ("multiplo_directo",
     "a partir de 4·x el ángulo múltiple se baja al polinomio cerrado en una "
     "sola función, que es la única forma que se integra o se resuelve",
     _r_multiplo_directo),
    ("medio_angulo_directo",
     "sin²(x/2) y cos²(x/2) se suben a ángulo completo porque el cuadrado quita "
     "el problema de signo que el seno y el coseno por sí solos sí tienen (T-07)",
     _r_medio_angulo_directo),
)


def _r_hiberbolicas_suma_diferencia(e: mx.Expr) -> mx.Expr | None:
    """``sinh(a±b)``, ``cosh(a±b)``, ``tanh(a±b)`` written out (T-14)."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    argumento = e.args[0]
    if not isinstance(argumento, (mx.Add, mx.Sub)):
        return None
    a, b = argumento.left, argumento.right
    diferencia = isinstance(argumento, mx.Sub)
    if e.name == "sinh":
        # sinh(a±b) = sinh(a)·cosh(b) ± cosh(a)·sinh(b)
        primero = mx.Mul(_fn("sinh", a), _fn("cosh", b))
        segundo = mx.Mul(_fn("cosh", a), _fn("sinh", b))
        return mx.Sub(primero, segundo) if diferencia else mx.Add(primero, segundo)
    if e.name == "cosh":
        # cosh(a±b) = cosh(a)·cosh(b) ± sinh(a)·sinh(b), with the SAME sign
        primero = mx.Mul(_fn("cosh", a), _fn("cosh", b))
        segundo = mx.Mul(_fn("sinh", a), _fn("sinh", b))
        return mx.Sub(primero, segundo) if diferencia else mx.Add(primero, segundo)
    if e.name == "tanh":
        numerador = mx.Sub(_fn("tanh", a), _fn("tanh", b)) if diferencia else \
            mx.Add(_fn("tanh", a), _fn("tanh", b))
        producto = mx.Mul(_fn("tanh", a), _fn("tanh", b))
        denominador = mx.Sub(mx.ONE, producto) if diferencia else mx.Add(mx.ONE, producto)
        return mx.Div(numerador, denominador)
    return None


def _r_hiberbolicas_doble_directo(e: mx.Expr) -> mx.Expr | None:
    """``sinh(2x)``, ``cosh(2x)``, ``tanh(2x)`` written out (T-14)."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    x = _doble_argumento(e.args[0])
    if x is None:
        return None
    if e.name == "sinh":
        return _por_dos(_fn("sinh", x), _fn("cosh", x))
    if e.name == "cosh":
        return mx.Add(mx.Pow(_fn("cosh", x), _num(2)), mx.Pow(_fn("sinh", x), _num(2)))
    if e.name == "tanh":
        return mx.Div(_escalar(_fn("tanh", x), 2),
                      mx.Add(mx.ONE, mx.Pow(_fn("tanh", x), _num(2))))
    return None


def _r_hiberbolicas_exponencial(e: mx.Expr) -> mx.Expr | None:
    """``sinh(x)`` and ``cosh(x)`` through ``e`` (T-14, conexión exponencial).

    Its own objective: inside ``expand`` this rule would drag every hyperbolic
    angle into exponentials that then have to be simplified back, and the student
    asked for a sum formula and got a change of base instead.
    """
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    x = e.args[0]
    if e.name == "sinh":
        return mx.Div(mx.Sub(mx.Call("exp", (x,)), mx.Call("exp", (mx.Neg(x),))), _TWO)
    if e.name == "cosh":
        return mx.Div(mx.Add(mx.Call("exp", (x,)), mx.Call("exp", (mx.Neg(x),))), _TWO)
    return None


_REGLAS_HIPERBOLICAS: tuple[tuple[str, str, object], ...] = (
    ("hiperbolicas_suma_diferencia",
     "las sumas hiperbólicas se desarrollan con las mismas fórmulas que las "
     "circulares pero con el signo del segundo término cambiado (T-14)",
     _r_hiberbolicas_suma_diferencia),
    ("hiperbolicas_doble_directo",
     "el ángulo doble hiperbólico se desarrolla a productos porque es la forma "
     "que se integra: ∫sinh² se hace con cosh(2x) (§5.5b)",
     _r_hiberbolicas_doble_directo),
)


_REGLAS_EXPONENCIAL: tuple[tuple[str, str, object], ...] = (
    ("hiperbolicas_exponencial",
     "sinh y cosh son la diferencia y la suma de dos exponenciales: es lo que "
     "convierte una ecuación diferencial hiperbólica en una de primer orden",
     _r_hiberbolicas_exponencial),
)
