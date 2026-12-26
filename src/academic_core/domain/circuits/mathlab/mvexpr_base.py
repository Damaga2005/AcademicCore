# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``mvexpr_base.py``; el código se mueve sin cambios.

Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from fractions import Fraction
from academic_core.domain.circuits.mathlab.expresiones_ast import (Const, Num)


MAX_SOURCE = 512
MAX_DEPTH = 64
# Techo de seguridad del texto impreso, no de corrección: una fuga combinatoria
# (mx no tiene álgebra y cada producto duplica) lo pasa de largo hacia 10⁴+ y
# sigue fallando igual. Estaba en 2000 y se midió que no llega: la primitiva
# exacta de 1/(x⁴+x³+1) por Ferrari —verificada por el sello y contra SymPy—
# ocupa 2183 caracteres, y la de (x³+x)/(x⁵+1) 2375. Son 9 racionales escritos
# con radicales anidados que se repiten sin poder compartirse (no hay Let), no
# una fuga. Como el 480→4000 de symbolic/expr.py por el crecimiento de derivar:
# un techo que rechaza trabajo honesto es tan malo como no tenerlo.
MAX_TEXT = 3000
MAX_CALL_ARGS = 4
MAX_ROOT_DEGREE = 64

#: constants recognised as names: pi/e/i (§5.1 exact numbers)
CONSTANTS = ("pi", "e", "i", "gamma")

#: canonical function names -> (accepted spellings, arity or None for variadic)
_FUNCTIONS: dict[str, tuple[tuple[str, ...], int | None]] = {
    "sin": (("sin", "sen"), 1),
    "cos": (("cos",), 1),
    "tan": (("tan", "tg"), 1),
    "cot": (("cot", "cotg", "ctg", "cotan"), 1),
    "sec": (("sec",), 1),
    "csc": (("csc", "cosec"), 1),
    "asin": (("asin", "arcsen", "arcsin"), 1),
    "acos": (("acos", "arccos", "arcos"), 1),
    "atan": (("atan", "arctan", "arctg"), 1),
    "sinh": (("sinh", "senh"), 1),
    "cosh": (("cosh",), 1),
    "tanh": (("tanh", "tgh"), 1),
    "coth": (("coth",), 1),
    "sech": (("sech",), 1),
    "csch": (("csch",), 1),
    "asinh": (("asinh", "arcsenh", "arsinh", "argsenh", "argsinh"), 1),
    "acosh": (("acosh", "arccosh", "argcosh"), 1),
    "atanh": (("atanh", "arctanh", "arctgh", "argtanh"), 1),
    "exp": (("exp",), 1),
    "ln": (("ln",), 1),
    "log10": (("log10",), 1),
    "log": (("log", "logb"), 2),
    "abs": (("abs", "valor_abs"), 1),
    "sign": (("sign", "signo"), 1),
    "floor": (("floor", "parte_entera"), 1),
    "ceil": (("ceil", "techo"), 1),
    # funciones especiales: forma cerrada de primitivas no elementales y de
    # ecuaciones como x·e^x = a (W de Lambert, ramas 0 y −1)
    "W": (("W", "lambertw", "LambertW"), 1),
    "Wm1": (("Wm1", "lambertwm1"), 1),
    "erf": (("erf",), 1),
    "gamma": (("gamma", "Gamma", "Γ"), 1),
    # aritmética entera (auditoría 2026-10-13): n!, C(n, k), mcd, mcm
    "factorial": (("factorial",), 1),
    "binomial": (("binomial", "binom", "comb"), 2),
    "gcd": (("gcd", "mcd"), 2),
    "lcm": (("lcm", "mcm"), 2),
    "erfi": (("erfi",), 1),
    "Si": (("Si",), 1),
    "Ci": (("Ci",), 1),
    "Ei": (("Ei",), 1),
    "FresnelS": (("FresnelS", "fresnels"), 1),
    "FresnelC": (("FresnelC", "fresnelc"), 1),
    # ML-8: escalón y delta (la delta no tiene valor numérico: ninguna comprobación
    # puede evaluarla por descuido)
    "heaviside": (("heaviside", "escalon", "Heaviside"), 1),
    "delta": (("delta", "dirac", "δ"), 1),
}

#: two-argument root written ``raiz(x, n)`` / ``root(x, n)`` -> n-th root of x
_ROOT_SPELLINGS = ("raiz", "raizn", "root")
_SQRT_SPELLINGS = ("sqrt", "raiz2", "sqr")

_SPELLING_TO_NAME: dict[str, str] = {
    spelling: name for name, (spellings, _) in _FUNCTIONS.items() for spelling in spellings
}
_SPELLING_TO_NAME.update({s: "sqrt" for s in _SQRT_SPELLINGS})
_SPELLING_TO_NAME.update({s: "root" for s in _ROOT_SPELLINGS})
_SPELLING_TO_NAME.update({s: "cbrt" for s in ("cbrt", "raiz3")})
#: sum over the roots ``raizsuma(poli, var, cuerpo)`` -> RootSum node, not a Call
_SPELLING_TO_NAME.update({s: "raizsuma" for s in ("raizsuma", "rootsum")})
#: k-th real root ``raizpol(poli, var, k)`` -> RealRoot node
_SPELLING_TO_NAME.update({s: "raizpol" for s in ("raizpol", "rootof")})

#: spellings that are never a variable and never an implicit product
_RESERVED = frozenset(_SPELLING_TO_NAME) | {"pi", "e", "i", "j"}


ZERO, ONE = Num(Fraction(0)), Num(Fraction(1))


ZERO, ONE = Num(Fraction(0)), Num(Fraction(1))


PI, E, I = Const("pi"), Const("e"), Const("i")


PI, E, I = Const("pi"), Const("e"), Const("i")


PI, E, I = Const("pi"), Const("e"), Const("i")
