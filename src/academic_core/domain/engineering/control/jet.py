# SPDX-License-Identifier: MIT
"""F8-P1 CI-CT-12: linealización con series de Taylor exactas (jets).

El motor de :mod:`control.nonlinear` cubre las no linealidades **racionales**.
Este módulo cubre las **trascendentales** (``sin``, ``cos``, ``tan``, ``exp``,
``log1p``) sin abandonar la aritmética exacta: se representa la función por su
**serie de Taylor** en los incrementos del punto de operación, con coeficientes
racionales.

La clave es *dónde* se expande. La serie de ``sin`` que el motor conoce es la de
su centro (el 0), así que una función ``sin(g(x))`` solo es exacta si **``g`` se
anula en el punto de operación**: entonces la composición de las series es
exacta en ese punto (el valor y la derivada). Si ``g`` no se anula, el motor
**declara** ``UNSUPPORTED`` en vez de devolver una aproximación.

Un :class:`Jet` es un polinomio de Taylor multivariable en los incrementos
``(δx…, δu…)`` con coeficientes racionales; las operaciones (``+``, ``-``, ``×``,
``1/·``, potencias y las trascendentales) se hacen con series truncadas, todo
exacto.

Sin ``float`` en ninguna parte.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.nonlinear import Linearization

#: Orden de truncación por defecto de las series (bastan dos para linealizar).
JET_ORDER = 3


@dataclass(frozen=True)
class Jet:
    """Serie de Taylor multivariable en los incrementos, con coeficientes exactos.

    ``terms`` is a tuple of ``(exponents, coefficient)`` with the exponents over
    the increment variables and the coefficient a ``Fraction``; ``order`` is the
    truncation order.
    """

    terms: tuple
    order: int = JET_ORDER

    def to_dict(self) -> dict:
        return {
            "terms": [[list(powers), str(coeff)] for powers, coeff in self.terms],
            "order": self.order,
        }


def _frac(value: object, label: str = "coefficient") -> Fraction:
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    try:
        return Fraction(str(value))
    except Exception as exc:
        raise ControlError(ControlStatus.INVALID, label + " must be rational") from exc


def _norm(terms, order: int) -> tuple:
    limpio = {}
    for powers, coeff in terms:
        if coeff == 0:
            continue
        if _grado(powers) > order:
            continue
        limpio[tuple(powers)] = limpio.get(tuple(powers), Fraction(0)) + coeff
    return tuple(sorted((p, c) for p, c in limpio.items() if c != 0))


def _grado(powers) -> int:
    """Grado total de un monomio (suma de sus exponentes)."""
    return sum(exponente for _, exponente in powers)


def _suma_potencias(powers_a, powers_b) -> tuple:
    """Suma de dos monomios (exponentes por variable)."""
    mapa = dict(powers_a)
    for indice, exponente in powers_b:
        mapa[indice] = mapa.get(indice, 0) + exponente
    return tuple(sorted((i, e) for i, e in mapa.items() if e != 0))


def _anchura(jet: Jet) -> int:
    """Número de variables que usa una serie (índice mayor + 1)."""
    ancho = 0
    for powers, _ in jet.terms:
        for indice, _ in powers:
            ancho = max(ancho, indice + 1)
    return ancho


def _factorial(m: int) -> int:
    total = 1
    for k in range(2, m + 1):
        total *= k
    return total


def jet_const(c: object, order: int = JET_ORDER) -> Jet:
    """Constante exacta."""
    return Jet((((), _frac(c, "constant")),), order)


def jet_var(i: int, order: int = JET_ORDER) -> Jet:
    """El incremento de la variable ``i`` (``δx_i`` o ``δu_i``)."""
    if not isinstance(i, int) or isinstance(i, bool) or i < 0:
        raise ControlError(ControlStatus.INVALID,
                           "variable index must be a non-negative int")
    return Jet(((((i, 1),), Fraction(1)),), order)


def _constante(jet: Jet) -> Fraction:
    for powers, coeff in jet.terms:
        if not powers:
            return coeff
    return Fraction(0)


def jet_add(a: Jet, b: Jet, order: int | None = None) -> Jet:
    """Suma de dos series."""
    limite = a.order if order is None else min(a.order, b.order, order)
    return Jet(_norm(list(a.terms) + list(b.terms), limite), limite)


def jet_sub(a: Jet, b: Jet, order: int | None = None) -> Jet:
    """Resta de dos series."""
    limite = a.order if order is None else min(a.order, b.order, order)
    return Jet(_norm(list(a.terms) + [(p, -c) for p, c in b.terms], limite), limite)


def jet_scale(a: Jet, c: object, order: int | None = None) -> Jet:
    """Escala por un racional exacto."""
    limite = a.order if order is None else order
    factor = _frac(c, "factor")
    return Jet(_norm([(p, coeff * factor) for p, coeff in a.terms], limite), limite)


def jet_mul(a: Jet, b: Jet, order: int | None = None) -> Jet:
    """Producto de dos series (truncado)."""
    limite = a.order if order is None else min(a.order, b.order, order)
    salida = []
    for powers_a, coeff_a in a.terms:
        for powers_b, coeff_b in b.terms:
            powers = _suma_potencias(powers_a, powers_b)
            if _grado(powers) > limite:
                continue
            salida.append((powers, coeff_a * coeff_b))
    return Jet(_norm(salida, limite), limite)


def jet_pow(a: Jet, k: int, order: int | None = None) -> Jet:
    """Potencia entera de una serie."""
    if not isinstance(k, int) or isinstance(k, bool) or k < 0:
        raise ControlError(ControlStatus.INVALID,
                           "the exponent must be a non-negative int")
    limite = a.order if order is None else order
    if k == 0:
        return jet_const(Fraction(1), limite)
    resultado = a
    for _ in range(k - 1):
        resultado = jet_mul(resultado, a, limite)
    return resultado


def _por_grado(jet: Jet) -> dict:
    grados = {}
    for powers, coeff in jet.terms:
        grados.setdefault(_grado(powers), []).append((powers, coeff))
    return grados


def jet_inv(a: Jet, order: int | None = None) -> Jet:
    """Inversa de una serie (el término constante debe ser distinto de cero)."""
    limite = a.order if order is None else order
    constante = _constante(a)
    if constante == 0:
        raise ControlError(ControlStatus.SINGULAR,
                           "the series has no constant term to invert")
    grados_a = _por_grado(a)
    salida = {(): Fraction(1) / constante}
    grados_b = {0: [((), Fraction(1) / constante)]}
    for n in range(1, limite + 1):
        acumulado = {}
        for k in range(1, n + 1):
            for (powers_a, coeff_a) in grados_a.get(k, []):
                for (powers_b, coeff_b) in grados_b.get(n - k, []):
                    powers = _suma_potencias(powers_a, powers_b)
                    acumulado[powers] = acumulado.get(powers, Fraction(0)) + coeff_a * coeff_b
        nuevo = {p: -c / constante for p, c in acumulado.items()}
        salida.update(nuevo)
        grados_b.setdefault(n, []).extend(nuevo.items())
    return Jet(_norm(list(salida.items()), limite), limite)


def jet_div(a: Jet, b: Jet, order: int | None = None) -> Jet:
    """Cociente de dos series."""
    return jet_mul(a, jet_inv(b, order), order)


def jet_rational(num: Jet, den: Jet, order: int | None = None) -> Jet:
    """Cociente de dos series con el denominador invertido por series."""
    return jet_div(num, den, order)


def _exigir_anula(jet: Jet, nombre: str) -> None:
    """Las trascendentales solo son exactas si su argumento se anula."""
    if _constante(jet) != 0:
        raise ControlError(
            ControlStatus.UNSUPPORTED,
            "the transcendental expansion is exact only where its argument "
            "vanishes; the argument does not vanish at the operating point ("
            + nombre + ")")


def jet_exp(a: Jet, order: int = JET_ORDER) -> Jet:
    """Serie de ``exp`` (exacta donde el argumento se anula)."""
    _exigir_anula(a, "exp")
    limite = order
    total = jet_const(Fraction(1), limite)
    potencia = a
    for m in range(1, limite + 1):
        total = jet_add(total, jet_scale(potencia, Fraction(1, _factorial(m)), limite),
                        limite)
        potencia = jet_mul(potencia, a, limite)
    return total


def jet_sin(a: Jet, order: int = JET_ORDER) -> Jet:
    """Serie de ``sin`` (exacta donde el argumento se anula)."""
    _exigir_anula(a, "sin")
    limite = order
    total = Jet((), limite)
    potencia = a
    for m in range(limite // 2 + 1):
        signo = 1 if m % 2 == 0 else -1
        total = jet_add(total,
                        jet_scale(potencia, Fraction(signo, _factorial(2 * m + 1)), limite),
                        limite)
        potencia = jet_mul(potencia, jet_mul(a, a, limite), limite)
    return total


def jet_cos(a: Jet, order: int = JET_ORDER) -> Jet:
    """Serie de ``cos`` (exacta donde el argumento se anula)."""
    _exigir_anula(a, "cos")
    limite = order
    total = Jet((), limite)
    potencia = jet_const(Fraction(1), limite)
    for m in range(limite // 2 + 1):
        signo = 1 if m % 2 == 0 else -1
        total = jet_add(total,
                        jet_scale(potencia, Fraction(signo, _factorial(2 * m)), limite),
                        limite)
        potencia = jet_mul(potencia, jet_mul(a, a, limite), limite)
    return total


def jet_tan(a: Jet, order: int = JET_ORDER) -> Jet:
    """Serie de ``tan`` (exacta donde el argumento se anula)."""
    return jet_div(jet_sin(a, order), jet_cos(a, order), order)


def jet_log1p(a: Jet, order: int = JET_ORDER) -> Jet:
    """Serie de ``log(1 + t)`` (exacta donde el argumento se anula)."""
    _exigir_anula(a, "log1p")
    limite = order
    total = Jet((), limite)
    potencia = a
    for m in range(1, limite + 1):
        signo = 1 if m % 2 == 1 else -1
        total = jet_add(total, jet_scale(potencia, Fraction(signo, m), limite), limite)
        potencia = jet_mul(potencia, a, limite)
    return total


def jet_linear(jet: Jet) -> Jet:
    """Parte lineal de una serie (los términos de grado 1)."""
    return Jet(_norm([(p, c) for p, c in jet.terms if _grado(p) == 1], jet.order),
               jet.order)


def jet_value_grad(jet: Jet, variables: int) -> tuple:
    """``(valor, gradiente)`` de la serie en el punto de operación.

    The value is the constant term and the gradient the coefficients of the
    linear terms; both are exact.
    """
    valor = _constante(jet)
    gradiente = [Fraction(0)] * variables
    for powers, coeff in jet.terms:
        grado = _grado(powers)
        if grado == 0:
            continue
        if grado != 1:
            continue        # los términos de grado >= 2 no aportan a la linealización
        for indice, exponente in powers:
            if indice >= variables:
                raise ControlError(ControlStatus.INVALID,
                                   "the series uses more variables than declared")
            gradiente[indice] += coeff
    return valor, tuple(gradiente)


def linearize_jets(equations: Sequence[Jet], x0: Sequence[object],
                   u0: Sequence[object]) -> Linearization:
    """Linealiza ``ẋ = f(x, u)`` con las series dadas (derivadas parciales exactas).

    Each equation is a :class:`Jet` in the increments; the value at the
    operating point and the partial derivatives come from its constant and linear
    terms.
    """
    if not isinstance(equations, (tuple, list)) or not equations:
        raise ControlError(ControlStatus.INVALID, "equations must be a non-empty sequence")
    if not isinstance(x0, (tuple, list)) or not x0:
        raise ControlError(ControlStatus.INVALID, "x0 must be a non-empty sequence")
    if not isinstance(u0, (tuple, list)):
        raise ControlError(ControlStatus.INVALID, "u0 must be a sequence")
    variables = len(x0) + len(u0)
    filas_a = []
    filas_b = []
    valores = []
    for ecuacion in equations:
        if not isinstance(ecuacion, Jet):
            raise ControlError(ControlStatus.INVALID, "equations must be Jet")
        valor, gradiente = jet_value_grad(ecuacion, variables)
        valores.append(valor)
        filas_a.append(tuple(gradiente[:len(x0)]))
        filas_b.append(tuple(gradiente[len(x0):]))
    equilibrio = all(valor == 0 for valor in valores)
    detalle = ("punto de equilibrio (f = 0)" if equilibrio
               else "el punto no es un equilibrio: f(x0, u0) = "
               + ", ".join(str(v) for v in valores))
    return Linearization(a=tuple(filas_a), b=tuple(filas_b), values=tuple(valores),
                         equilibrium=equilibrio, detail=detalle)
