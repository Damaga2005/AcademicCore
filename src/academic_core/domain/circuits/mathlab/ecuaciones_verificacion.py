# SPDX-License-Identifier: MIT
"""Verificacion de miembros, en el bloque escindido de ``ecuaciones.py``.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``ecuaciones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: verifica_miembro.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.ecuaciones_base import (
    MIEMBROS_COMPROBADOS,
    TOLERANCIA,
    Familia,
)
from academic_core.domain.circuits.mathlab.ecuaciones_raices import _deduplica


def _deshacer(nombre: str, familias: list[Familia], var: str) -> list[Familia]:
    """Replace the ``u`` the polynomial was solved in by the real angle."""
    salida = []
    for familia in familias:
        base = _sustituir_u(familia.base, nombre)
        paso = _sustituir_u(familia.paso, nombre)
        salida.append(Familia(base, paso, familia.metodo, familia.hipotesis))
    return salida


def _sustituir_u(e: expresiones_ast.Expr, nombre: str) -> expresiones_ast.Expr:
    if isinstance(e, expresiones_ast.Sym) and e.name == "u":
        return expresiones_ast.Call(nombre, (expresiones_ast.Sym("x"),))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_sustituir_u(e.arg, nombre))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_sustituir_u(e.base, nombre), _sustituir_u(e.exponent, nombre))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_sustituir_u(a, nombre) for a in e.args))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_sustituir_u(e.left, nombre), _sustituir_u(e.right, nombre))
    return e


# ---------------------------------------------------------------------------
# verification: every solution goes back into the original equation
# ---------------------------------------------------------------------------


def verifica_miembro(familia: Familia, ecuacion: expresiones_ast.Expr, var: str = "x") -> bool:
    """Whether one family really solves ``ecuacion``, checked by substitution.

    Public because it is the check that gives T-12 its teeth, and the calculator
    runs it as its independent path: substituting a member back into the original
    equation never looks at how the family was derived, so it cannot inherit a
    mistake from the derivation.
    """
    return not _comprobar([familia], ecuacion, var)


def _comprobar(familias: list[Familia], ecuacion: expresiones_ast.Expr, var: str) -> list[str]:
    """Substitute members of each family; report the families that fail."""
    espurias: list[str] = []
    for familia in familias:
        peor = 0.0
        for k in range(-MIEMBROS_COMPROBADOS // 2, MIEMBROS_COMPROBADOS // 2 + 1):
            if k == 0:
                continue
            valor = familia.miembro(k, var)
            # No guard against a constant member: a solved family *is* a constant
            # for each k, and substituting it to get a residual is the whole
            # check. Skipping those members left _comprobar unable to flag
            # anything at all — it returned an empty list for every family,
            # including ones that do not satisfy the equation.
            resto = mvexpr_walk.substitute(ecuacion, var, valor)
            numerico = _evaluar(resto)
            if numerico is None:
                continue  # undefined there: not evidence either way
            if TOLERANCIA < numerico < 1e-3 and _es_redondeo(ecuacion, var, valor, numerico):
                continue
            escala = max(1.0, abs(numerico))
            peor = max(peor, abs(numerico) / escala)
        if peor > TOLERANCIA:
            espurias.append(f"{familia.texto(var)} no satisface la ecuación "
                            f"(residuo {peor:.3g}); se descarta como espuria")
    return espurias


def _es_redondeo(ecuacion: expresiones_ast.Expr, var: str, valor: expresiones_ast.Expr, residuo: float) -> bool:
    """El residuo es el de la última cifra de x: ``sen(x)·(x⁵ − x⁷ + 1)`` en 12π vale 6·10⁻⁷ y es cero.

    Se divide por la pendiente medida ahí: si la raíz está a menos de 10⁻¹³ (relativo) de x, es x."""
    x = mvexpr_evaluacion_especiales.valor_real(valor, {})
    if x is None:
        return False
    d = 1e-8 * max(1.0, abs(x))
    try:
        y = [mvexpr_evaluacion_especiales.valor_real(ecuacion, {var: x + s}) for s in (-d, d)]
    except (ValueError, ZeroDivisionError, OverflowError):
        return False
    return None not in y and y[0] * y[1] < 0 and residuo < 1e-13 * max(1.0, abs(x)) * abs(y[1] - y[0]) / (2 * d)


def _evaluar(e: expresiones_ast.Expr) -> float | None:
    """Best effort numeric value of a no-variable expression, with its error."""
    try:
        valor = mvexpr_evaluacion_especiales.evaluate(e)
    except Exception:
        return None
    if valor is None:
        return None
    if abs(valor.imag) > 1e-9:
        return None
    return abs(valor.real)


def _potencia_de_pitagoras(argumento, exponente: int, nombre: str):
    """``(1 - sen(u)**2)**k`` written out, as a sum of powers of ``sen(u)``.

    The expansion is done with ``Fraction`` arithmetic because a ``Pow`` of a ``Sub``
    is an ATOM to :func:`poly.as_poly`, and an atom is exactly what
    :func:`_como_polinomio` refuses: it cannot see that ``cos(x)**2`` and
    ``sen(x)**2`` are the same thing squared.

    Only even powers are rewritten, and only for the pair ``sen``/``cos``:
    ``cos**2 = 1 - sen**2`` holds everywhere, so this changes no domain at all.
    ``tg**2`` has no such form and is left alone.

    ``argumento`` is the symbol the trig function is applied to, and it has to be the
    one the caller already uses \u2014 ``x``, not ``u``. :func:`_como_polinomio` replaces
    ``nombre(·)`` by ``u`` and then hands back the argument it replaced, and
    :func:`_trasladar` undoes exactly that substitution afterwards. Writing ``cos(u)``
    here made the argument ``u`` before the substitution ever happened, so the undo
    step shifted every solution by ``u`` instead of by ``x`` and
    ``cos(x)**2 > 1/2`` lost its critical points.
    """
    base = expresiones_ast.Call(nombre, (argumento,))
    cociente = P.as_poly(expresiones_ast.Sub(expresiones_ast.Num(1), expresiones_ast.Pow(base, expresiones_ast.Num(2))))
    polinomio = cociente
    for _ in range(max(0, exponente - 1)):
        polinomio = P.mul(polinomio, cociente)
    return P.to_expr(polinomio)


def _pitagoras_para(f: expresiones_ast.Expr, nombre: str, var: str):
    """``cos(x)**2`` as ``1 - sen(x)**2``, so a SUM of two functions becomes a
    polynomial in one of them.

    ``sen(x) + cos**2(x) = 0`` has two functions in it and no case could read it,
    which is why ``tg(x) + cos(x) = 0`` refused: the quotient brings it to
    ``sen(x) + cos²(x) = 0`` and then it is stuck one step short. With Pythagoras it
    is ``sen²(x) - sen(x) - 1 = 0``, whose roots are ``(1 ± √5)/2`` \u2014 and only one of
    the two is a value of the sine.

    Written here and not added to ``trig.simplify`` because the solvers read that
    one, and this GROWS the expression: ``sen\u00b2x`` is five characters where ``cos\u00b2x``
    is six. A rewrite that makes the expression longer belongs to its own objective
    (\u00a75.5b), and the only thing that wants it is the solver.

    Returned **per candidate function**, and only tried when the plain reading of
    the same candidate has failed: ``1/cos(x)**4 = 16`` read as ``cos`` is
    ``cos**4 = 1/16`` and solved, and read as ``sen`` through Pythagoras it is
    ``(1 - sen**2)**2 = 1/16``, a quartic with no rational roots. A rewrite that
    helps in one place and hides the answer in another is worse than not having it.
    """
    if nombre not in ("sin", "cos"):
        return None
    otro = "cos" if nombre == "sin" else "sin"
    simbolo = expresiones_ast.Sym(var)

    def reescribe(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
        if isinstance(e, expresiones_ast.Call) and e.name == otro and len(e.args) == 1 \
                and e.args[0] == simbolo:
            return expresiones_ast.Call(otro, (simbolo,))
        if isinstance(e, expresiones_ast.Call):
            return expresiones_ast.Call(e.name, tuple(reescribe(a) for a in e.args))
        if isinstance(e, expresiones_ast.Neg):
            return expresiones_ast.Neg(reescribe(e.arg))
        if isinstance(e, expresiones_ast.Pow):
            base, exponente = reescribe(e.base), e.exponent
            if isinstance(base, expresiones_ast.Call) and base.name == otro \
                    and isinstance(exponente, expresiones_ast.Num) \
                    and exponente.value.denominator == 1 \
                    and exponente.value >= 2 and exponente.value % 2 == 0:
                # HALF the exponent: `cos**2 = 1 - sen**2`, so `cos**(2k)` is
                # `(1 - sen**2)**k`. Using the whole exponent gives `cos**4` the
                # value of `cos**8`, and `cos(x)**2 = 1/2` came out with no
                # solutions at all.
                #
                # And with the base's OWN argument. Writing `simbolo` here turned
                # `cos(x - pi/4)**2` into `1 - sen(x)**2`, a different equation:
                # `cos(x - pi/4)**2 = 1` published `x = 0 + 2k·pi` and `x = pi + 2k·pi`
                # where the answer is `x = pi/4 + k·pi` (found 2026-10-05).
                # `_como_polinomio` still demands ONE argument for every call, so
                # mixing `sen(x)` with `cos(2x)**2` is refused, not merged.
                return _potencia_de_pitagoras(base.args[0], int(exponente.value) // 2,
                                              nombre)
            return expresiones_ast.Pow(base, exponente)
        if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            izquierda, derecha = reescribe(e.left), reescribe(e.right)
            if isinstance(e, expresiones_ast.Add):
                return expresiones_ast.Add(izquierda, derecha)
            if isinstance(e, expresiones_ast.Sub):
                return expresiones_ast.Sub(izquierda, derecha)
            if isinstance(e, expresiones_ast.Mul):
                return expresiones_ast.Mul(izquierda, derecha)
            return expresiones_ast.Div(izquierda, derecha)
        return e

    resultado = reescribe(f)
    return None if resultado == f else resultado


def _publica_si_el_punto_existe(familias: list[Familia], original: expresiones_ast.Expr,
                                var: str):
    """Publish only if every point of every family is a point where ``original``
    exists.

    A family ``base + paso·k`` cannot express a hole, so a solution with holes in it
    cannot be published at all. Asked of the DOMAIN and never of the evaluator,
    which at ``x = pi/2`` sees ``cos = 6·10⁻¹⁷`` and calls the tangent a large
    ordinary number where there is nothing at all.
    """
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion

    try:
        dominio = inequaciones_resolucion.dominio(original, var)
    except Exception:                       # noqa: BLE001 «no lo sé» es respuesta
        return None
    for familia in familias:
        for k in range(-3, 4):
            valor = mvexpr_evaluacion_especiales.valor_real(familia.miembro(k, var), {})
            if valor is None:
                return None
            # The point has to be built the way the DOMAIN builds its own, or the two
            # are not the same kind of point and the comparison says nothing useful.
            # `Punto(expresion=Num(6.28...))` and `Punto(es_pi=True, coeficiente=2)`
            # are the same place and two different objects; asking a rational-expressed
            # point whether it is inside a domain whose holes are multiples of pi
            # answers the wrong question, and the answer was «yes».
            cociente = valor / math.pi
            racional = Fraction(cociente).limit_denominator(10 ** 6)
            candidatos = [D.Punto(
                expresion=expresiones_ast.Num(Fraction(valor).limit_denominator(10 ** 9)))]
            if abs(float(racional) - cociente) < 1e-9:
                candidatos.append(D.punto_pi(racional))
            for punto in candidatos:
                try:
                    dentro = dominio.contiene(punto)
                except Exception:       # noqa: BLE001 «no lo sé» es respuesta
                    return None
                if not dentro:
                    return None
    return _deduplica(familias)
