# SPDX-License-Identifier: MIT
"""F8-P1 CI-CT-12: linealización de sistemas no lineales (spec 13.3.8).

El motor es exacto (``Fraction``), así que una no linealidad se declara con
**polinomios racionales exactos**: cada ecuación de estado es ``f(z) = N(z)/D(z)``
con ``z = (x..., u...)``. El Jacobiano sale de la regla del cociente, evaluada
en el punto de operación:

    ∂f/∂z_k = (∂N/∂z_k · D − N · ∂D/∂z_k) / D²

Con ``D = 1`` la no linealidad es la de un sistema LTI y la linealización
coincide con el sistema mismo. La no linealidad trivial (ganancia) y la
estática ``y = f(u)`` se obtienen con :func:`static_linearization`.

Las trascendentales (``sin``, ``exp``) no son representables con aritmética
exacta: quedan **fuera de alcance**, no se aproximan.

Sin ``float`` en ninguna parte.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Mapping, Sequence

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus

#: Polinomio multivariado: tupla de ``(exponentes, coeficiente)`` con el
#: coeficiente en ``Fraction`` y los exponentes en el orden de ``z``.
Poly = tuple


def _frac(value: object, label: str) -> Fraction:
    """``Decimal``/``int``/``str`` → ``Fraction`` exacto (rechaza ``bool``)."""
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ControlError(ControlStatus.INVALID, label + " must be finite")
        return Fraction(value)
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        try:
            return Fraction(Decimal(value.strip()))
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, label + " bad numeric string") from exc
    raise ControlError(ControlStatus.INVALID, label + " must be Fraction/Decimal/int/str")


def poly_from_dict(monomios: Mapping[Sequence[int], object]) -> Poly:
    """Polinomio a partir de ``{exponentes: coeficiente}`` (orden de ``z``)."""
    if not isinstance(monomios, Mapping):
        raise ControlError(ControlStatus.INVALID, "monomials must be a mapping")
    salida = []
    ancho = None
    for exponentes, coeficiente in monomios.items():
        if not isinstance(exponentes, (tuple, list)):
            raise ControlError(ControlStatus.INVALID, "exponents must be a sequence")
        if ancho is None:
            ancho = len(exponentes)
        if len(exponentes) != ancho:
            raise ControlError(ControlStatus.INVALID, "exponents must share the length")
        for exponente in exponentes:
            if not isinstance(exponente, int) or isinstance(exponente, bool) or exponente < 0:
                raise ControlError(ControlStatus.INVALID,
                                   "exponents must be non-negative ints")
        valor = _frac(coeficiente, "coefficient")
        if valor != 0:
            salida.append((tuple(exponentes), valor))
    if ancho is None:
        ancho = 0
    return tuple(sorted(salida))


def poly_from_coeffs(coeffs: Sequence[object]) -> Poly:
    """Polinomio univariable con coeficientes **descendentes** (``[a_n, …, a_0]``)."""
    if not isinstance(coeffs, (tuple, list)):
        raise ControlError(ControlStatus.INVALID, "coeffs must be a sequence")
    grado = len(coeffs) - 1
    salida = []
    for indice, coeficiente in enumerate(coeffs):
        valor = _frac(coeficiente, "coefficient")
        if valor != 0:
            salida.append(((grado - indice,), valor))
    return tuple(sorted(salida))


def poly_from_matrix(matriz: Sequence[Sequence[object]]) -> Poly:
    """Polinomio bivariado desde una matriz ``[i][j] = coef de x^i·u^j``."""
    if not isinstance(matriz, (tuple, list)) or not matriz:
        raise ControlError(ControlStatus.INVALID, "matrix must be non-empty rows")
    filas = []
    for fila in matriz:
        if not isinstance(fila, (tuple, list)) or not fila:
            raise ControlError(ControlStatus.INVALID, "matrix must be non-empty rows")
        filas.append(fila)
    ancho = len(filas[0])
    if any(len(fila) != ancho for fila in filas):
        raise ControlError(ControlStatus.INVALID, "matrix must be rectangular")
    salida = []
    for i, fila in enumerate(filas):
        for j, coeficiente in enumerate(fila):
            valor = _frac(coeficiente, "coefficient")
            if valor != 0:
                salida.append(((i, j), valor))
    return tuple(sorted(salida))


@dataclass(frozen=True)
class RationalEquation:
    """Ecuación ``f(z) = N(z)/D(z)`` con polinomios multivariados exactos."""

    num: Poly
    den: Poly

    def to_dict(self) -> dict:
        return {
            "num": [[list(powers), str(coeff)] for powers, coeff in self.num],
            "den": [[list(powers), str(coeff)] for powers, coeff in self.den],
        }


def rational(num: Poly, den: Poly = ()) -> RationalEquation:
    """Construye una :class:`RationalEquation`.

    ``den`` vacío significa ``D = 1`` y ``num`` vacío significa ``N = 0``.
    """
    numerador = tuple(num) if num else (((), Fraction(0)),)
    denominador = tuple(den) if den else (((), Fraction(1)),)
    return RationalEquation(num=numerador, den=denominador)


def _value_grad(poly: Poly, punto: Sequence[Fraction]) -> tuple:
    """``(valor, gradiente)`` del polinomio en el punto (exacto)."""
    total = Fraction(0)
    gradiente = [Fraction(0)] * len(punto)
    for exponentes, coeficiente in poly:
        if exponentes and len(exponentes) != len(punto):
            raise ControlError(ControlStatus.INVALID, "exponents length must match the point")
        termino = coeficiente
        for i, exponente in enumerate(exponentes):
            if exponente:
                termino *= punto[i] ** exponente
        total += termino
        for i, exponente in enumerate(exponentes):
            if not exponente:
                continue
            # d/dz_i [c·prod z_j^e_j] = c·e_i·z_i^{e_i-1}·prod_{j!=i} z_j^{e_j}
            parcial = coeficiente * exponente * (punto[i] ** (exponente - 1))
            for j, otro in enumerate(exponentes):
                if j != i and otro:
                    parcial *= punto[j] ** otro
            gradiente[i] += parcial
    return total, tuple(gradiente)


@dataclass(frozen=True)
class Linearization:
    """Linealización ``ẋ = A x + B u`` en el punto de operación.

    ``a`` y ``b`` son el Jacobiano respecto a ``x`` y a ``u``; ``values`` es
    ``f(x0, u0)`` (cero si el punto es un equilibrio) y ``equilibrium`` lo dice.
    """

    a: tuple
    b: tuple
    values: tuple
    equilibrium: bool
    detail: str = ""
    status: ControlStatus = ControlStatus.COMPLETED

    def to_dict(self) -> dict:
        return {
            "a": [[str(v) for v in fila] for fila in self.a],
            "b": [[str(v) for v in fila] for fila in self.b],
            "values": [str(v) for v in self.values],
            "equilibrium": self.equilibrium,
            "detail": self.detail,
            "status": self.status.value,
        }


def _punto(x0: Sequence[object], u0: Sequence[object]) -> tuple:
    if not isinstance(x0, (tuple, list)):
        raise ControlError(ControlStatus.INVALID, "x0 must be a sequence")
    if not isinstance(u0, (tuple, list)):
        raise ControlError(ControlStatus.INVALID, "u0 must be a sequence")
    if not x0:
        raise ControlError(ControlStatus.INVALID, "x0 must not be empty")
    punto = []
    for valor in list(x0) + list(u0):
        punto.append(_frac(valor, "operating point"))
    return tuple(punto)


def linearize(equations: Sequence[RationalEquation], x0: Sequence[object],
              u0: Sequence[object]) -> Linearization:
    """Linealiza ``ẋ = f(x, u)`` en el punto ``(x0, u0)`` (Jacobiano exacto).

    Cada ecuación es un :class:`RationalEquation`; el denominador debe ser
    distinto de cero en el punto, si no se declara ``SINGULAR``.
    """
    if not isinstance(equations, (tuple, list)) or not equations:
        raise ControlError(ControlStatus.INVALID, "equations must be a non-empty sequence")
    punto = _punto(x0, u0)
    n = len(x0)
    filas_a = []
    filas_b = []
    valores = []
    for ecuacion in equations:
        if not isinstance(ecuacion, RationalEquation):
            raise ControlError(ControlStatus.INVALID, "equations must be RationalEquation")
        valor_num, grad_num = _value_grad(ecuacion.num, punto)
        valor_den, grad_den = _value_grad(ecuacion.den, punto)
        if valor_den == 0:
            raise ControlError(ControlStatus.SINGULAR,
                               "the denominator vanishes at the operating point")
        valores.append(valor_num / valor_den)
        derivada = tuple(
            (grad_num[k] * valor_den - valor_num * grad_den[k]) / (valor_den * valor_den)
            for k in range(len(punto)))
        filas_a.append(tuple(derivada[:n]))
        filas_b.append(tuple(derivada[n:]))
    equilibrio = all(valor == 0 for valor in valores)
    detalle = ("punto de equilibrio (f = 0)" if equilibrio
               else "el punto no es un equilibrio: f(x0, u0) = "
               + ", ".join(str(v) for v in valores))
    return Linearization(a=tuple(filas_a), b=tuple(filas_b), values=tuple(valores),
                         equilibrium=equilibrio, detail=detalle)


def static_linearization(equation: RationalEquation, u0: object) -> tuple:
    """Ganancia ``df/du`` de una no linealidad estática ``y = f(u)`` en ``u0``.

    Devuelve ``(ganancia, valor)``; es el caso clásico de linealizar un
    saturador, un rectificador u otra no linealidad de entrada.
    """
    if not isinstance(equation, RationalEquation):
        raise ControlError(ControlStatus.INVALID, "equation must be RationalEquation")
    punto = (_frac(u0, "operating point"),)
    valor_num, grad_num = _value_grad(equation.num, punto)
    valor_den, grad_den = _value_grad(equation.den, punto)
    if valor_den == 0:
        raise ControlError(ControlStatus.SINGULAR,
                           "the denominator vanishes at the operating point")
    valor = valor_num / valor_den
    ganancia = (grad_num[0] * valor_den - valor_num * grad_den[0]) / (valor_den * valor_den)
    return (ganancia, valor)
