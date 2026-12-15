# SPDX-License-Identifier: MIT
"""Amplitud, extremos y comparacion, en el bloque escindido de ``graficas.py``.

Procedencia: escisión por tema de ``graficas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``graficas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-23, características exactas de gráficas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: amplitud_estimada, Extremo, extremos, Comparacion, comparar.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import inf as math_inf

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import (
    inequaciones_base,
    inequaciones_resolucion,
    trig_motor_reglas,
)
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.graficas_base import (
    MUESTRAS_POR_PERIODO,
    PERIODOS_MUESTREADOS,
    PI,
)


def _coordenada(punto: D.Punto) -> float:
    """The real number a ``Punto`` names.

    A π-point stores the COEFFICIENT of π, so ``1/4·π`` is stored as ``1/4`` and
    has to be multiplied before it can be handed to ``evaluate``. Sampling at the
    stored value puts the probe three radians from the pole it is testing. A point
    stored as an EXPRESSION (``x = 3`` of ``1/(x − 3)``) has coefficient 0, and
    reading the coefficient put the probe at 0 and lost the vertical asymptote
    (auditoría 2026-10-17).
    """
    if punto.expresion is not None:
        v = mx.valor_real(punto.expresion, {})
        if v is not None:
            return float(v)
    return float(punto.coeficiente) * (PI if punto.es_pi else 1.0)


# ---------------------------------------------------------------------------
# amplitude
# ---------------------------------------------------------------------------


def amplitud_estimada(expresion: mx.Expr, periodo: Fraction,
                      var: str = "x") -> float | None:
    """Half the largest sampled swing, or ``None`` when there is no maximum.

    Half the *swing*, not half the maximum: ``3·sin(2x)`` has an amplitude of 3 and
    a largest value of 3, so halving the maximum gives 1.5 and is simply wrong for
    every function not centred on zero. ``sin(x) + 1`` swings from 0 to 2 and has
    an amplitude of 1, which is the half of the swing and not of the maximum.

    A pole anywhere in the sampled window makes the swing unbounded, and there the
    answer is ``None``: ``1/tan(x)`` does not have a small amplitude, it has none.
    """
    paso = 2 * PI * float(periodo) / MUESTRAS_POR_PERIODO
    alto = -math_inf
    bajo = math_inf
    for k in range(MUESTRAS_POR_PERIODO * PERIODOS_MUESTREADOS + 1):
        valor = mx.evaluate(expresion, {var: k * paso})
        if valor is None or valor.imag != 0 or abs(valor.real) > 1e12:
            return None
        alto = max(alto, valor.real)
        bajo = min(bajo, valor.real)
    return (alto - bajo) / 2.0


def _amplitud(expresion: mx.Expr, sinusoidal: tuple[float, mx.Expr] | None,
              periodo: Fraction | None,
              var: str) -> tuple[float | None, bool]:
    """``(amplitude, is_it_exact)``.

    Exact for a sinusoid, because there the coefficient in front of the call *is*
    the amplitude: ``5·sen(x + π/3)`` has an amplitude of 5 and sampling the
    maximum returns 4.989, a fact about the grid and not about the function.
    Estimated for everything else, and ``None`` when the function is unbounded.
    """
    if sinusoidal is not None:
        return sinusoidal[0], True
    if periodo is None:
        return None, False
    return amplitud_estimada(expresion, periodo, var), False


# ---------------------------------------------------------------------------
# critical points and extrema
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Extremo:
    punto: D.Punto
    tipo: str          # "maximo" | "minimo" | "sin clasificar"
    valor: float | None


def extremos(expresion: mx.Expr, var: str = "x") -> tuple[Extremo, ...]:
    """Critical points and what kind they are, from the sign of the derivative.

    The classification is done by sampling the derivative on both sides, not by
    the second derivative: both are legitimate, and the first does not need a
    second differentiation of an expression that may not have one.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as Dv

    derivada = Dv.differentiate(expresion, var)
    ceros = inequaciones_resolucion.ceros(derivada, var)
    if ceros is None:
        return ()
    salida: list[Extremo] = []
    for cero in ceros:
        punto = inequaciones_base._a_punto(cero)
        if punto is None:
            continue
        # The SIGNS are compared, not the values. At 1e-6 from a critical point of
        # 3*sen(2x) the derivative is about 6e-6 on one side and -6e-6 on the
        # other, and a chain of "> 0 >" tests returns False for both signs when the
        # magnitudes happen to be tiny.
        # At 1/4·pi the point stores the COEFFICIENT 1/4, and evaluating there
        # means evaluating at 1/4 — three radians from the critical point. That is
        # why every classification used to come out «sin clasificar».
        centro = _coordenada(punto)
        salto = 1e-4
        antes = mx.evaluate(derivada, {var: centro - salto})
        despues = mx.evaluate(derivada, {var: centro + salto})
        if antes is None or despues is None:
            continue
        arriba = antes.real > 1e-12
        abajo = despues.real < -1e-12
        tipo = ("maximo" if arriba and abajo
                else "minimo" if antes.real < -1e-12 and despues.real > 1e-12
                else "sin clasificar")
        valor = mx.evaluate(expresion, {var: centro})
        salida.append(Extremo(punto, tipo, valor.real if valor is not None else None))
    return tuple(sorted(salida, key=lambda e: e.punto.coeficiente))


# ---------------------------------------------------------------------------
# comparison of two expressions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Comparacion:
    identicas: bool
    se_cortan_en: tuple[D.Punto, ...]
    diferencia: mx.Expr
    hipotesis: tuple[str, ...] = ()


def _es_cero(expresion: mx.Expr) -> bool:
    """Whether the expression is the constant zero, exactly.

    Asked through the rational normal form rather than by comparing to
    ``mx.ZERO``: ``Sub(sen(x), sen(x))`` is a node that *is* zero and no rule in
    the trigonometric engine folds a difference of two identical calls.
    """
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if expresion == mx.ZERO:
        return True
    try:
        q = P.as_poly(expresion)
    except Exception:
        return False
    return q is not None and all(c == 0 for c in q.values())


def comparar(una: mx.Expr, otra: mx.Expr, var: str = "x") -> Comparacion:
    """Where two functions are equal, and whether that is everywhere.

    By subtraction: the zeros of ``f - g`` are exactly the points where they meet.
    Sampling near them and reporting «they cross around here» would replace an
    exact answer with a guess, and a graph tool is exactly where that guess is
    hardest to notice.
    """
    # Simplified first: ``Sub(sen(x), sen(x))`` is a Sub node that *is* zero, and
    # comparing it against ``mx.ZERO`` without normalising is how two identical
    # functions came out as «they might cross somewhere».
    diferencia = trig_motor_reglas.simplify(mx.Sub(una, otra))
    hipotesis = ["los puntos de corte son los ceros de la diferencia, que es un "
                 "problema de ecuaciones y no de muestreo"]
    if _es_cero(diferencia):
        # The difference is identically zero. Asking the zero-solver about it gets
        # «no lo sé» — every point is a zero and it declines to enumerate an
        # infinite set — which would report two identical functions as unknown
        # about whether they cross. They never cross: they are the same function.
        return Comparacion(True, (), diferencia,
                           (hipotesis[0] + ", y aquí la diferencia es "
                            "idénticamente cero: las dos son la misma función "
                            "en todas partes",))
    c = inequaciones_resolucion.ceros(diferencia, var)
    if c is None:
        return Comparacion(False, (), diferencia,
                           ("no se saben los ceros de la diferencia, así que no se "
                            "puede decir dónde se cortan: eso NO es «no se cortan» "
                            "(§5.4)",))
    puntos = tuple(sorted({p for p in (inequaciones_base._a_punto(v) for v in c) if p is not None},
                         key=lambda p: p.coeficiente))
    identicas = not puntos
    if identicas:
        hipotesis.append("no hay ceros de la diferencia, así que las dos funciones "
                          "son iguales en todo su dominio común")
    return Comparacion(identicas, puntos, diferencia, tuple(hipotesis))
