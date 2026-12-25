# SPDX-License-Identifier: MIT
"""√4,1, ln 1,05, e^0,1 o 2,03⁵ con la diferencial: f(a + h) ≈ f(a) + f′(a)·h, con a un número cercano donde f sale exacta."""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab.contrato import error, unsupported
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.derive_mv import derivada_directa
from academic_core.domain.circuits.mathlab.trace import Trace

_X = A.Sym("x")
_p = mvexpr_presentacion.pretty


def _numero(e: A.Expr) -> Fraction | None:
    e = limpio(e)
    if isinstance(e, A.Num):
        return Fraction(e.value)
    return -Fraction(e.arg.value) if isinstance(e, A.Neg) and isinstance(e.arg, A.Num) else None


def _cerca_potencia(q: Fraction, k: int) -> Fraction:
    """La potencia k más cercana: de un entero o, por debajo de 1, de una fracción de denominador pequeño."""
    candidatas = {Fraction(n, d) ** k for d in ((1,) if q >= 1 else range(1, 11)) for n in range(max(0, int(float(q) ** (1 / k) * d) - 1), int(float(q) ** (1 / k) * d) + 3)}
    return min((c for c in candidatas if c > 0), key=lambda c: (abs(c - q), c.denominator))


def _lee(e: A.Expr) -> tuple[A.Expr, Fraction, Fraction]:
    """La función f(x), el número y el a cercano."""
    if isinstance(e, A.Root):
        if isinstance(e.radicand, A.Const) and e.radicand.name == "e":      # e^0,1 se lee como la raíz décima de e
            return A.Call("exp", (_X,)), Fraction(1, e.degree), Fraction(0)
        if (q := _numero(e.radicand)) and q > 0:
            return A.Root(e.degree, _X), q, _cerca_potencia(q, e.degree)
    if isinstance(e, A.Pow):
        base, exponente = _numero(e.base), _numero(e.exponent)
        if isinstance(e.base, A.Const) and e.base.name == "e" and exponente is not None:
            return A.Call("exp", (_X,)), exponente, Fraction(0)
        if base is not None and base > 0 and exponente is not None:
            k = exponente.denominator
            return A.Pow(_X, A.Num(exponente)), base, _cerca_potencia(base, k) if k > 1 else Fraction(round(base) or 1)
    if isinstance(e, A.Call) and len(e.args) == 1 and (q := _numero(e.args[0])) is not None:
        f = A.Call(e.name, (_X,))
        if e.name == "ln" and q > 0:
            return f, q, Fraction(1)
        if e.name in ("exp", "sin", "cos", "tan", "atan", "asin", "sinh", "tanh"):
            return f, q, Fraction(0)
    if isinstance(e, A.Div) and _numero(e.left) == 1 and (q := _numero(e.right)) and q > 0:
        return A.Div(A.Num(Fraction(1)), _X), q, Fraction(round(q) or 1)
    raise unsupported("la aproximación con la diferencial sirve para una raíz, una potencia, un logaritmo, una exponencial o una razón de un número")


def aproxima(e: A.Expr, trace: Trace) -> tuple[dict[str, str], bool]:
    """El segundo valor dice si el error cabe en la cota |f″|·h²/2."""
    if mvexpr_walk.variables(e):
        raise error("BAD_INPUT", "tiene que ser un número, como sqrt(4.1)")
    f, q, a = _lee(e)
    h = q - a
    if not h:
        raise error("BAD_INPUT", f"en x = {a} ya sale exacta: no hace falta aproximar")
    if abs(h) > (Fraction(1, 2) if a == 0 else abs(a) / 2):
        raise unsupported(f"el punto cómodo más cercano, x = {a}, queda demasiado lejos para que la recta tangente sirva")
    df = limpio(derivada_directa(f, "x"))
    fa, dfa = (limpio(mvexpr_walk.substitute(g, "x", A.Num(a))) for g in (f, df))      # en a, las dos salen exactas
    vale = lambda g, x: mvexpr_evaluacion_especiales.valor_real(g, {"x": x})  # noqa: E731
    aprox = float(vale(fa, 0)) + float(vale(dfa, 0)) * float(h)
    real = float(vale(f, float(q)))
    trace.metodo("diferencial.punto", f"Se busca cerca de {q} un número donde la función sea fácil: x = {a}", why=f"f(x) = {_p(f)}, y h = {q} − {a} = {h}")
    trace.regla("diferencial.derivada", f"f′(x) = {_p(df)}; f({a}) = {_p(fa)} y f′({a}) = {_p(dfa)}")
    trace.regla("diferencial.suma", f"f({q}) ≈ {_p(fa)} + ({_p(dfa)})·({h}) = {aprox:.10g}", why="la curva se cambia por su recta tangente")
    d2 = limpio(derivada_directa(df, "x"))
    puntos = [float(a) + float(h) * i / 200 for i in range(201)]
    segunda = [vale(d2, x) for x in puntos]
    cota = max(abs(s) for s in segunda) * float(h) ** 2 / 2 if None not in segunda else math.inf
    cabe = abs(real - aprox) <= cota * (1 + 1e-6) + 1e-15
    if math.isfinite(cota):
        trace.verificacion("diferencial.error", f"El error, {abs(real - aprox):.3g}, cabe en |f″|·h²/2 = {cota:.3g}")
    fa_n, dfa_n = _numero(fa), _numero(dfa)
    exacta = f" = {fa_n + dfa_n * h}" if fa_n is not None and dfa_n is not None else ""
    return {"Con la diferencial": f"≈ {aprox:.10g}", "Cuenta": f"{_p(fa)} + ({_p(dfa)})·({h}){exacta}", "Con la calculadora": f"≈ {real:.10g}", "Error": f"≈ {abs(real - aprox):.3g}"}, cabe


__all__ = ["aproxima"]
