# SPDX-License-Identifier: MIT
"""La serie de Laurent en una singularidad esencial del tipo z²·e^(1/z), sen(3/z): un cociente de z por una función entera de c/(z − z₀)ᵏ."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import factorial

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

_SERIES = {"exp": lambda j: 1, "sin": lambda j: 0 if j % 2 == 0 else (-1) ** (j // 2), "cos": lambda j: 0 if j % 2 else (-1) ** (j // 2), "sinh": lambda j: j % 2, "cosh": lambda j: 1 - j % 2}


@dataclass(frozen=True)
class Esencial:
    var: str
    centro: A.Expr
    coefs: dict[int, Fraction]              # todos los de grado ≥ −fondo
    residuo: Fraction
    acaba: int

    def texto(self) -> str:
        z = A.Sym(self.var)
        base = z if mvexpr_valor_exacto.exact_value(self.centro) == 0 else A.Add(z, self.centro.arg) if isinstance(self.centro, A.Neg) else A.Sub(z, self.centro)
        salida = ""
        for k in sorted(self.coefs, reverse=True):
            c = abs(self.coefs[k])
            potencia = base if abs(k) == 1 else A.Pow(base, A.Num(Fraction(abs(k))))
            if k < 0:
                e: A.Expr = A.Div(A.Num(Fraction(c.numerator)), potencia if c.denominator == 1 else A.Mul(A.Num(Fraction(c.denominator)), potencia))
            else:
                e = A.Num(c) if not k else potencia if c == 1 else A.Mul(A.Num(c), potencia)
            menos = self.coefs[k] < 0
            salida += (" - " if menos else " + ") + mvexpr_presentacion.pretty(e) if salida else ("-" if menos else "") + mvexpr_presentacion.pretty(e)
        return salida + " + …"


def _factores(e: A.Expr, arriba: bool = True) -> list[tuple[A.Expr, bool]]:
    if isinstance(e, A.Mul):
        return _factores(e.left, arriba) + _factores(e.right, arriba)
    if isinstance(e, A.Div):
        return _factores(e.left, arriba) + _factores(e.right, not arriba)
    if isinstance(e, A.Neg):
        return [(A.Num(Fraction(-1)), arriba), *_factores(e.arg, arriba)]
    return [(e, arriba)]


def _laurent_polinomio(e: A.Expr, u: str) -> dict[int, Fraction] | None:
    """Los coeficientes si es un polinomio en u entre una potencia de u."""
    r = P.as_ratio(e, u) if mvexpr_walk.depends(e, u) else None
    arriba, abajo = (P.to_expr(r.numerator), P.to_expr(r.denominator)) if r is not None else (e, A.Num(Fraction(1)))
    from academic_core.domain.circuits.mathlab import mvexpr

    num, den = mvexpr._coeficientes(arriba, u), mvexpr._coeficientes(abajo, u)
    if num is None or den is None:
        return None
    num, den = ([mvexpr_valor_exacto.exact_value(c) if isinstance(c, A.Expr) else Fraction(c) for c in v] for v in (num, den))
    if None in num or None in den or sum(map(bool, den)) != 1:
        return None
    m = next(i for i, c in enumerate(den) if c)
    return {i - m: c / den[m] for i, c in enumerate(num) if c}


def desarrolla(f: A.Expr, var: str, z0: A.Expr, trace: Trace, terminos: int = 6) -> Esencial | None:
    """None si no es de este tipo."""
    u = "u" if var != "u" else "w"
    g = mvexpr_walk.substitute(f, var, A.Add(z0, A.Sym(u)) if mvexpr_valor_exacto.exact_value(z0) != 0 else A.Sym(u))
    funcion, resto = None, A.Num(Fraction(1))
    for e, arriba in _factores(g):
        if isinstance(e, A.Pow) and isinstance(e.base, A.Const) and e.base.name == "e":
            e = A.Call("exp", (e.exponent,))
        if isinstance(e, A.Call) and mvexpr_walk.depends(e, u):
            if funcion is not None or not arriba or e.name not in _SERIES or len(e.args) != 1:
                return None
            funcion = e
        else:
            resto = A.Mul(resto, e) if arriba else A.Div(resto, e)
    if funcion is None:
        return None
    try:
        dentro, p = _laurent_polinomio(funcion.args[0], u), _laurent_polinomio(resto, u)
    except (ValidationError, ValueError):
        return None
    if not dentro or not p or len(dentro) != 1:
        return None
    (grado, c), = dentro.items()
    if grado >= 0:
        return None
    k, cima = -grado, max(p)
    trace.regla("laurent.esencial", f"{mvexpr_presentacion.pretty(funcion)} se desarrolla con la serie de siempre, poniendo {mvexpr_presentacion.pretty(funcion.args[0])} en lugar de x", why="esa serie vale para cualquier número, así que vale también para lo que crece sin límite cerca del punto: salen infinitas potencias negativas, y eso es una singularidad esencial")

    def coef(n: int) -> Fraction:
        return sum((b * _SERIES[funcion.name](j) * c**j / factorial(j) for i, b in p.items() if (i - n) % k == 0 and (j := (i - n) // k) >= 0), Fraction(0))
    salida: dict[int, Fraction] = {}
    n = cima
    while len(salida) < terminos and n > cima - 80:
        if v := coef(n):
            salida[n] = v
        n -= 1
    residuo = coef(-1)
    trace.regla("laurent.residuo", f"El coeficiente de 1/{'z' if mvexpr_valor_exacto.exact_value(z0) == 0 else '(z − z₀)'} es {residuo}: ese es el residuo")
    return Esencial(var, z0, salida, residuo, n)


__all__ = ["Esencial", "desarrolla"]
