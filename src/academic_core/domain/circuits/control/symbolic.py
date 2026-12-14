# SPDX-License-Identifier: MIT
"""F8-P1 CI-CT-12: linealización simbólica exacta (motor de ``mathlab``).

El repo ya tiene un motor simbólico exacto: ``mathlab/mvexpr.py`` (parser de
expresiones, con las transcendendentales como **expresiones exactas** —``sen(1)``
no es un decimal, es el valor exacto) y ``mathlab/derive_mv.py`` (derivadas
exactas). Este módulo los reutiliza para linealizar sistemas no lineales
escritos como expresiones:

    ẋ = f(x, u)   ->   A = ∂f/∂x,  B = ∂f/∂u,  f(x₀, u₀)

todo evaluado **en el punto de operación** y sin redondear: la respuesta es una
expresión exacta (``cos(1)``, ``1/2·sen(3)``) o su valor racional cuando existe.

Sin ``float`` en ninguna parte.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Sequence

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus


@dataclass(frozen=True)
class SymbolicLinearization:
    """Linealización exacta de un sistema escrito con expresiones.

    ``a``/``b``/``values`` son **textos de expresiones exactas** (o su valor
    racional cuando lo hay) y ``numeric`` lleva esos valores racionales cuando
    existen, para poder trabajar con ellos.
    """

    a: tuple
    b: tuple
    values: tuple
    numeric: tuple
    detail: str = ""
    status: ControlStatus = ControlStatus.COMPLETED

    def to_dict(self) -> dict:
        return {
            "a": [[str(v) for v in fila] for fila in self.a],
            "b": [[str(v) for v in fila] for fila in self.b],
            "values": [str(v) for v in self.values],
            "numeric": [[str(v) for v in fila] for fila in self.numeric],
            "detail": self.detail,
            "status": self.status.value,
        }


def _simplificar(expresion):
    """Simplifica una expresión con el motor de ``mathlab`` (si puede)."""
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas
    try:
        return limites_pliega_tasas._limpio(expresion)
    except Exception:
        return expresion


def _texto(expresion) -> str:
    """Texto de una expresión exacta (o su valor racional si lo hay)."""
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
    from academic_core.domain.circuits.mathlab import mvexpr_walk
    expresion = _simplificar(expresion)
    exacto = mvexpr_valor_exacto.exact_value(expresion)
    if exacto is not None:
        return str(exacto)
    return mvexpr_presentacion.pretty(expresion)


def _racional(expresion):
    """El valor racional de una expresión, si lo tiene."""
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
    from academic_core.domain.circuits.mathlab import mvexpr_walk
    return mvexpr_valor_exacto.exact_value(_simplificar(expresion))


def linearize_expresion(expresiones: Sequence[str], x0: Sequence[object],
                        u0: Sequence[object],
                        variables_estado: Sequence[str] = ("x",),
                        variables_entrada: Sequence[str] = ("u",)) -> SymbolicLinearization:
    """Linealiza ``ẋ = f(x, u)`` con el motor simbólico exacto.

    ``expresiones`` es un texto por ecuación de estado, en las variables de
    estado y de entrada; ``x0`` y ``u0`` son los puntos de operación.  El
    resultado son expresiones **exactas** evaluadas en el punto: el motor no
    redondea ni declara por inability de representar.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
    from academic_core.domain.circuits.mathlab import mvexpr_walk

    if not isinstance(expresiones, (tuple, list)) or not expresiones:
        raise ControlError(ControlStatus.INVALID,
                           "expressions must be a non-empty sequence")
    if not isinstance(variables_estado, (tuple, list)) or not variables_estado:
        raise ControlError(ControlStatus.INVALID, "the state variables are required")
    if len(x0) != len(variables_estado):
        raise ControlError(ControlStatus.INVALID,
                           "one operating point per state is required")
    if len(u0) != len(variables_entrada):
        raise ControlError(ControlStatus.INVALID,
                           "one operating point per input is required")

    def _punto(valor) -> object:
        if isinstance(valor, Fraction):
            return expresiones_ast.Num(valor)
        if isinstance(valor, Decimal):
            return expresiones_ast.Num(Fraction(valor))
        if isinstance(valor, int) and not isinstance(valor, bool):
            return expresiones_ast.Num(Fraction(valor))
        return mvexpr_parser.parse(str(valor))

    punto = {}
    for nombre, valor in zip(variables_estado, x0):
        punto[nombre] = _punto(valor)
    for nombre, valor in zip(variables_entrada, u0):
        punto[nombre] = _punto(valor)

    filas_a = []
    filas_b = []
    valores = []
    numericos = []
    for texto in expresiones:
        try:
            expresion = mvexpr_parser.parse(str(texto))
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID,
                               "the expression does not parse: " + str(exc)) from exc
        fila_a = []
        fila_b = []
        for nombre in variables_estado:
            derivada = DM.differentiate(expresion, nombre)
            evaluada = mvexpr_walk.substitute(derivada, nombre, punto[nombre])
            fila_a.append(_texto(evaluada))
        for nombre in variables_entrada:
            derivada = DM.differentiate(expresion, nombre)
            evaluada = mvexpr_walk.substitute(derivada, nombre, punto[nombre])
            fila_b.append(_texto(evaluada))
        valor = expresion
        for nombre,Replacement in punto.items():
            valor = mvexpr_walk.substitute(valor, nombre, Replacement)
        valores.append(_texto(valor))
        filas_a.append(tuple(fila_a))
        filas_b.append(tuple(fila_b))
        numericos.append(tuple(_racional(mvexpr_parser.parse(v)) for v in fila_a + fila_b))
    detalle = ("linealización simbólica exacta en el punto de trabajo; "
               "las expresiones no se redondean")
    return SymbolicLinearization(a=tuple(filas_a), b=tuple(filas_b),
                                 values=tuple(valores), numeric=tuple(numericos),
                                 detail=detalle)


def linearize_taylor(expresiones: Sequence[str], x0: Sequence[object],
                     u0: Sequence[object],
                     variables_estado: Sequence[str] = ("x",),
                     variables_entrada: Sequence[str] = ("u",),
                     orden: int = 2) -> SymbolicLinearization:
    """Linealización por **series de Taylor** exactas (``mathlab.serie_formal``).

    Es la vía alternativa a las derivadas: da la misma matriz de derivadas
    parciales evaluada en el
    punto, con las series del motor (que sabe componer e invertir).
    """
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
    from academic_core.domain.circuits.mathlab import mvexpr_walk

    if not isinstance(expresiones, (tuple, list)) or not expresiones:
        raise ControlError(ControlStatus.INVALID,
                           "expressions must be a non-empty sequence")
    if len(x0) != len(variables_estado) or len(u0) != len(variables_entrada):
        raise ControlError(ControlStatus.INVALID,
                           "one operating point per variable is required")

    def _punto(valor) -> object:
        if isinstance(valor, Fraction):
            return expresiones_ast.Num(valor)
        if isinstance(valor, Decimal):
            return expresiones_ast.Num(Fraction(valor))
        if isinstance(valor, int) and not isinstance(valor, bool):
            return expresiones_ast.Num(Fraction(valor))
        return mvexpr_parser.parse(str(valor))

    punto = {}
    for nombre, valor in zip(variables_estado, x0):
        punto[nombre] = _punto(valor)
    for nombre, valor in zip(variables_entrada, u0):
        punto[nombre] = _punto(valor)

    filas_a = []
    filas_b = []
    valores = []
    for texto in expresiones:
        try:
            expresion = mvexpr_parser.parse(str(texto))
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID,
                               "the expression does not parse: " + str(exc)) from exc
        fila_a = []
        fila_b = []
        for nombre in variables_estado:
            fila_a.append(_texto(_coeficiente_en_punto(expresion, nombre, punto,
                                                        variables_estado, variables_entrada)))
        for nombre in variables_entrada:
            fila_b.append(_texto(_coeficiente_en_punto(expresion, nombre, punto,
                                                        variables_estado, variables_entrada)))
        valor = expresion
        for nombre, replacement in punto.items():
            valor = mvexpr_walk.substitute(valor, nombre, replacement)
        valores.append(_texto(valor))
        filas_a.append(tuple(fila_a))
        filas_b.append(tuple(fila_b))
    return SymbolicLinearization(
        a=tuple(filas_a), b=tuple(filas_b), values=tuple(valores), numeric=(),
        detail="linealización por series de Taylor exactas (mathlab.serie_formal)")


def _coeficiente_en_punto(expresion, nombre, punto, variables_estado,
                           variables_entrada):
    """El coeficiente lineal de la serie de ``expresion`` en ``nombre``, en el punto.

    Las demás variables se sustituyen por su valor de operación y la serie se
    expande alrededor del punto de ``nombre``: su coeficiente de primer grado es
    la derivada parcial evaluada allí.
    """
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
    from academic_core.domain.circuits.mathlab import mvexpr_walk
    from academic_core.domain.circuits.mathlab import coeficientes_taylor_formal as SF

    base = expresion
    for otro, valor in punto.items():
        if otro != nombre:
            base = mvexpr_walk.substitute(base, otro, valor)
    coefs = SF.coeficientes(base, nombre, punto[nombre], 2)
    if len(coefs) < 2:
        raise ControlError(ControlStatus.UNSUPPORTED, "the series is too short")
    return coefs[1]
