# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``limites_termino_principal.py``.

Spec: MATH_LAB ML-2 (T3), límites (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``limites_termino_principal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: NoSe, NecesitaSigno, Termino, Acotada, Oscila.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.errors import UnsupportedError, ValidationError

W = "_w"              # the variable that runs to +∞
U = "_u"              # 1/w, for the Laurent fallback
MAX_LAURENT = 8       # u^k multipliers tried
TERMINOS = 7          # coefficients asked of the series engine


class NoSe(UnsupportedError):
    pass


class NecesitaSigno(Exception):
    """The sign of a coefficient that depends on a parameter decides the limit."""

    def __init__(self, coeficiente: expresiones_ast.Expr):
        super().__init__(mvexpr_presentacion.text(coeficiente))
        self.coeficiente = coeficiente


#: while a limit with parameters is computed: the parameters, and every coefficient
#: that was ASSUMED non-zero (its zeros are the special cases)
_PARAMETROS: set[str] = set()
_SUPUESTOS: list[expresiones_ast.Expr] = []


def _no(mensaje: str) -> NoSe:
    return NoSe(f"UNSUPPORTED: {mensaje}")


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


# ---------------------------------------------------------------------------
# the scale
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Termino:
    """c·w^p·e^(q·w)·(ln w)^r·(ln ln w)^s. ``c`` is an exact constant expression, never 0."""

    c: expresiones_ast.Expr
    p: Fraction = Fraction(0)
    q: Fraction = Fraction(0)
    r: Fraction = Fraction(0)
    #: ±1 for e^(±g) with g growing faster than linear (e^(−w²)): beyond every e^(qw)
    sup: int = 0
    #: exponent of ln ln w: ln ln grows slower than any (ln w)^r with r > 0
    s: Fraction = Fraction(0)

    @property
    def escala(self) -> tuple[Fraction, Fraction, Fraction, Fraction]:
        if self.sup:
            return (Fraction(self.sup * 10 ** 9), Fraction(0), Fraction(0), Fraction(0))
        return (self.q, self.p, self.r, self.s)

    @property
    def valor_c(self) -> float:
        if _PARAMETROS and mvexpr_walk.variables(self.c) & _PARAMETROS:
            raise NecesitaSigno(self.c)
        v = mvexpr_evaluacion_especiales.valor_real(self.c, {})
        if v is None:
            raise _no(f"el coeficiente {mvexpr_presentacion.text(self.c)} no es un número real")
        return float(v)

    def tiende(self) -> str:
        """«inf», «-inf», «0» or «finito»."""
        s = self.escala
        if s > (0, 0, 0, 0):
            return "inf" if self.valor_c > 0 else "-inf"
        if s < (0, 0, 0, 0):
            return "0"
        return "finito"


class Acotada:
    """A bounded factor without a limit (sin w, cos w): only a vanishing partner
    gives it one."""


ACOTADA = Acotada()


class Oscila(Acotada):
    """No limit and not necessarily bounded (w·cos w): nothing can dominate it.

    ``env`` es la envolvente (el término que multiplica a lo acotado), si se
    conoce: w²·cos w por w⁻² vuelve a ser acotada, no 0.
    """

    def __init__(self, env=None):
        self.env = env


OSCILA = Oscila()


def _pi_por(q: Fraction) -> expresiones_ast.Expr:
    pi = expresiones_ast.Const("pi")
    if q == 0:
        return expresiones_ast.Num(Fraction(0))
    base = pi if abs(q) == 1 else (expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(abs(q).denominator)))
                                     if abs(q).numerator == 1 else
                                     expresiones_ast.Mul(expresiones_ast.Num(abs(q)), pi))
    return expresiones_ast.Neg(base) if q < 0 else base


_NOTABLES = {
    "asin": {Fraction(1): _pi_por(Fraction(1, 2)), Fraction(-1): _pi_por(Fraction(-1, 2)),
             Fraction(1, 2): _pi_por(Fraction(1, 6)), Fraction(-1, 2): _pi_por(Fraction(-1, 6)),
             Fraction(0): expresiones_ast.Num(Fraction(0))},
    "acos": {Fraction(1): expresiones_ast.Num(Fraction(0)), Fraction(-1): _pi_por(Fraction(1)),
             Fraction(0): _pi_por(Fraction(1, 2)), Fraction(1, 2): _pi_por(Fraction(1, 3)),
             Fraction(-1, 2): _pi_por(Fraction(2, 3))},
    "atan": {Fraction(1): _pi_por(Fraction(1, 4)), Fraction(-1): _pi_por(Fraction(-1, 4)),
             Fraction(0): expresiones_ast.Num(Fraction(0))},
}


class _NoCuadratico(Exception):
    pass


_FIN: list = [None]


SEGUNDOS = 25.0
